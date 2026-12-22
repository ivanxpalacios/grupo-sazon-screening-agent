"""Tests of the Groq model client, with a fake OpenAI-compatible client: no network."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx2
import openai
import pytest

from sazi.models import (
    DEFAULT_RATE_LIMIT_WAIT_S, GPT_OSS_REASONING_TOKENS, MAX_RATE_LIMIT_RETRIES, MAX_RATE_LIMIT_WAIT_S, GroqClient,
    ConfigError, ModelTimeout, OllamaClient, ProviderError, RateLimited, StageConfig,
    load_models_config, make_clients,
)

MODELS_TOML = Path(__file__).resolve().parents[1] / "models.toml"

EXTRACTION = StageConfig("groq", "gpt-oss-120b", 0, 400, 90, "30m", False, 8192)
SCHEMA = {"type": "object", "properties": {"full_name": {"type": ["string", "null"]}}}
MESSAGES = [{"role": "system", "content": "rules"}, {"role": "user", "content": "Mario López"}]


class FakeOpenAI:
    """Stands in for `openai.OpenAI`: answers each call in order with a text or an exception."""

    def __init__(self, *answers: str | Exception, finish_reason: str = "stop") -> None:
        self._finish_reason = finish_reason
        self._answers = list(answers)
        self.calls: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        answer = self._answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        message = SimpleNamespace(content=answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=self._finish_reason)])


REQUEST = httpx2.Request("POST", "https://api.groq.com/openai/v1/chat/completions")


def rate_limit(retry_after: str | None) -> openai.RateLimitError:
    """The error the OpenAI-compatible client raises when Groq answers 429."""
    headers = {} if retry_after is None else {"retry-after": retry_after}
    response = httpx2.Response(429, headers=headers, request=REQUEST)
    return openai.RateLimitError("Rate limit reached", response=response, body=None)


class Sleeps:
    """Stands in for `time.sleep`: keeps the waits instead of waiting."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    def __call__(self, seconds: float) -> None:
        self.waits.append(seconds)


def groq(sdk: FakeOpenAI, stage: StageConfig = EXTRACTION, sleep: Sleeps | None = None) -> GroqClient:
    return GroqClient(stage, api_key="test-key", sdk=sdk, sleep=sleep or Sleeps())


def test_groq_imposes_the_schema_with_json_schema_and_limits_the_answer() -> None:
    sdk = FakeOpenAI('{"full_name": "Mario López"}')

    text = groq(sdk).complete(MESSAGES, SCHEMA)

    assert text == '{"full_name": "Mario López"}'
    (call,) = sdk.calls
    assert call["model"] == "openai/gpt-oss-120b"
    assert call["messages"] == MESSAGES
    assert call["temperature"] == 0
    # gpt-oss reasons before answering and its reasoning counts toward the limit: it gets room to
    # reason on top of `num_predict`, which keeps meaning the length of the answer.
    assert call["max_completion_tokens"] == 400 + GPT_OSS_REASONING_TOKENS
    assert call["timeout"] == 90
    assert call["response_format"] == {
        "type": "json_schema", "json_schema": {"name": "extraction", "schema": SCHEMA},
    }


def test_when_groq_runs_out_of_the_limit_the_client_waits_what_groq_says_and_retries() -> None:
    sdk = FakeOpenAI(rate_limit("7"), rate_limit("2.5"), "Hi, Mario!")
    sleeps = Sleeps()

    text = groq(sdk, sleep=sleeps).complete(MESSAGES)

    assert text == "Hi, Mario!"
    assert sleeps.waits == [7, 2.5]
    assert len(sdk.calls) == 3
    assert all(call["model"] == "openai/gpt-oss-120b" for call in sdk.calls)


def test_when_the_retries_run_out_the_client_raises_rate_limited() -> None:
    sdk = FakeOpenAI(*[rate_limit("1") for _ in range(MAX_RATE_LIMIT_RETRIES + 1)])
    sleeps = Sleeps()

    with pytest.raises(RateLimited):
        groq(sdk, sleep=sleeps).complete(MESSAGES)

    assert len(sdk.calls) == MAX_RATE_LIMIT_RETRIES + 1
    assert sleeps.waits == [1] * MAX_RATE_LIMIT_RETRIES


def test_when_groq_asks_for_a_longer_wait_than_the_maximum_the_client_gives_up_without_waiting() -> None:
    """The daily limit: Groq says to come back much later."""
    sdk = FakeOpenAI(rate_limit(str(MAX_RATE_LIMIT_WAIT_S + 1)), "never reached")
    sleeps = Sleeps()

    with pytest.raises(RateLimited):
        groq(sdk, sleep=sleeps).complete(MESSAGES)

    assert sleeps.waits == []
    assert len(sdk.calls) == 1


def test_when_groq_does_not_say_how_long_to_wait_the_client_waits_a_default_time() -> None:
    sdk = FakeOpenAI(rate_limit(None), "Hi, Mario!")
    sleeps = Sleeps()

    assert groq(sdk, sleep=sleeps).complete(MESSAGES) == "Hi, Mario!"
    assert sleeps.waits == [DEFAULT_RATE_LIMIT_WAIT_S]


def test_a_groq_call_that_runs_out_of_time_is_a_timeout() -> None:
    sdk = FakeOpenAI(openai.APITimeoutError(request=REQUEST))

    with pytest.raises(ModelTimeout):
        groq(sdk).complete(MESSAGES)


@pytest.mark.parametrize("error", [
    openai.APIConnectionError(request=REQUEST),
    openai.AuthenticationError(
        "Invalid API Key", response=httpx2.Response(401, request=REQUEST), body=None
    ),
    openai.InternalServerError(
        "Service unavailable", response=httpx2.Response(503, request=REQUEST), body=None
    ),
])
def test_any_other_groq_failure_is_a_provider_error(error: Exception) -> None:
    with pytest.raises(ProviderError):
        groq(FakeOpenAI(error)).complete(MESSAGES)


def test_an_answer_cut_off_by_the_length_limit_is_a_provider_error() -> None:
    sdk = FakeOpenAI('{"full_name": "Mar', finish_reason="length")

    with pytest.raises(ProviderError, match="num_predict"):
        groq(sdk).complete(MESSAGES, SCHEMA)


@pytest.mark.parametrize(("think", "effort"), [(False, "low"), (True, "medium")])
def test_gpt_oss_cannot_stop_reasoning_so_think_sets_how_much_it_reasons(
    think: bool, effort: str
) -> None:
    sdk = FakeOpenAI("{}")

    groq(sdk, replace(EXTRACTION, think=think)).complete(MESSAGES, SCHEMA)

    assert sdk.calls[0]["reasoning_effort"] == effort


def test_a_model_other_than_gpt_oss_goes_to_groq_by_its_own_name_without_reasoning_effort() -> None:
    sdk = FakeOpenAI("Hi!")

    groq(sdk, replace(EXTRACTION, model="llama-3.3-70b-versatile")).complete(MESSAGES)

    assert sdk.calls[0]["model"] == "llama-3.3-70b-versatile"
    assert sdk.calls[0]["max_completion_tokens"] == 400
    assert "reasoning_effort" not in sdk.calls[0]


def test_a_stage_on_groq_without_groq_api_key_stops_the_program_at_startup() -> None:
    config = load_models_config(MODELS_TOML, extraction="groq:gpt-oss-120b")

    with pytest.raises(ConfigError, match="GROQ_API_KEY"):
        make_clients(config, env={})


def test_each_stage_gets_its_own_provider_and_model() -> None:
    config = load_models_config(MODELS_TOML, writing="groq:gpt-oss-120b")

    extraction, writing = make_clients(config, env={"GROQ_API_KEY": "test-key"})

    assert isinstance(extraction, OllamaClient)
    assert isinstance(writing, GroqClient)
    assert writing.stage.label == "groq:gpt-oss-120b"
    assert writing.stage.temperature == 0.7


def test_only_ollama_needs_no_groq_api_key() -> None:
    extraction, writing = make_clients(load_models_config(MODELS_TOML), env={})

    assert isinstance(extraction, OllamaClient) and isinstance(writing, OllamaClient)
