import time
import tomllib
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from collections.abc import Callable, Mapping
from typing import Any, Protocol

Message = dict[str, str]


class ModelError(Exception):
    pass


class ModelTimeout(ModelError):
    pass


class RateLimited(ModelError):
    pass


class ProviderError(ModelError):
    """The provider failed or returned something unusable."""


@dataclass(frozen=True)
class StageConfig:
    provider: str
    model: str
    temperature: float
    num_predict: int
    timeout_s: float
    keep_alive: str
    think: bool
    num_ctx: int

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ModelClient(Protocol):
    stage: StageConfig

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        """Returns the model's text; with `schema`, the JSON the provider enforces."""
        ...


@dataclass(frozen=True)
class ModelsConfig:
    extraction: StageConfig
    writing: StageConfig


class ConfigError(Exception):
    pass


def load_models_config(
    path: Path, *, extraction: str | None = None, writing: str | None = None
) -> ModelsConfig:
    """Reads `models.toml` and applies each stage's `provider:model` from the command line."""
    with path.open("rb") as f:
        data = tomllib.load(f)
    stages = {}
    for name, override in (("extraction", extraction), ("writing", writing)):
        try:
            stage = StageConfig(**data[name])
        except (KeyError, TypeError) as e:
            raise ConfigError(f"Stage [{name}] in {path.name} is not valid: {e}") from e
        if override is not None:
            provider, model = _parse_provider_model(override)
            stage = replace(stage, provider=provider, model=model)
        if stage.provider not in _PROVIDERS:
            raise ConfigError(
                f"Unknown provider in stage {name}: {stage.provider!r}. "
                f"Available: {', '.join(_PROVIDERS)}."
            )
        stages[name] = stage
    if stages["extraction"].temperature != 0:
        raise ConfigError("Extraction always runs at temperature 0 (ADR 0001).")
    return ModelsConfig(**stages)


def _parse_provider_model(value: str) -> tuple[str, str]:
    """`ollama:gemma4:12b` → provider `ollama`, model `gemma4:12b` (split at the first `:`)."""
    provider, sep, model = value.partition(":")
    if not sep or not provider or not model:
        raise ConfigError(f"Expected provider:model, got {value!r}.")
    return provider, model


def make_clients(
    config: ModelsConfig, env: Mapping[str, str | None]
) -> tuple[ModelClient, ModelClient]:
    """The extraction and writing clients. Fails at startup, before any call, if a stage uses
    Groq and `env` has no `GROQ_API_KEY`."""
    return (
        _PROVIDERS[config.extraction.provider](config.extraction, env),
        _PROVIDERS[config.writing.provider](config.writing, env),
    )


class OllamaClient:
    def __init__(self, stage: StageConfig) -> None:
        from ollama import Client

        self.stage = stage
        self._client = Client(timeout=stage.timeout_s)

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        import httpx
        from ollama import ResponseError

        try:
            response = self._client.chat(
                model=self.stage.model,
                messages=messages,
                format=schema,
                think=self.stage.think,
                keep_alive=self.stage.keep_alive,
                options={
                    "temperature": self.stage.temperature,
                    "num_predict": self.stage.num_predict,
                    "num_ctx": self.stage.num_ctx,
                },
            )
        except httpx.TimeoutException as e:
            raise ModelTimeout(
                f"Ollama did not respond within {self.stage.timeout_s} s ({self.stage.model})."
            ) from e
        except ResponseError as e:
            raise ProviderError(f"Ollama returned an error: {e.error}") from e
        except (ConnectionError, httpx.HTTPError) as e:
            raise ProviderError(f"Could not reach Ollama: {e}") from e
        return response.message.content or ""


MAX_RATE_LIMIT_RETRIES = 3
"""How many times the Groq client retries after running out of the free limit."""
MAX_RATE_LIMIT_WAIT_S = 60
"""The longest wait the Groq client accepts; a longer one (the daily limit) is not waited out."""
DEFAULT_RATE_LIMIT_WAIT_S = 10
"""The wait when Groq does not say how long (no `retry-after` header)."""

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# Groq serves the gpt-oss models under the `openai/` prefix; `groq:gpt-oss-120b` is the same model.
_GPT_OSS = {"gpt-oss-120b", "gpt-oss-20b"}
GPT_OSS_REASONING_TOKENS = 1000
"""Room for gpt-oss to reason on top of `num_predict`: its reasoning counts toward the limit."""


class GroqClient:
    """Groq's free tier through the OpenAI-compatible client. When Groq runs out of the free limit,
    it waits what Groq says and retries the same model; it never switches to another one."""

    def __init__(
        self,
        stage: StageConfig,
        *,
        api_key: str,
        sdk: Any = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.stage = stage
        self._sleep = sleep
        if sdk is None:
            from openai import OpenAI

            # Without the client's own retries: this client waits for the rate limit itself.
            sdk = OpenAI(base_url=GROQ_BASE_URL, api_key=api_key, max_retries=0)
        self._sdk = sdk

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        request: dict[str, Any] = {
            "model": self.stage.model,
            "messages": messages,
            "temperature": self.stage.temperature,
            "max_completion_tokens": self.stage.num_predict,
            "timeout": self.stage.timeout_s,
        }
        if self.stage.model in _GPT_OSS:
            request["model"] = f"openai/{self.stage.model}"
            request["max_completion_tokens"] += GPT_OSS_REASONING_TOKENS
            # gpt-oss always reasons: `think` only chooses how much.
            request["reasoning_effort"] = "medium" if self.stage.think else "low"
        if schema is not None:
            request["response_format"] = {
                "type": "json_schema", "json_schema": {"name": "extraction", "schema": schema},
            }
        choice = self._create(request).choices[0]
        if choice.finish_reason == "length":
            raise ProviderError(
                f"Groq's answer was cut off at {request['max_completion_tokens']} tokens "
                f"({self.stage.model}); raise num_predict in models.toml."
            )
        content: str | None = choice.message.content
        return content or ""

    def _create(self, request: dict[str, Any]) -> Any:
        from openai import APIError, APITimeoutError, RateLimitError

        retries = 0
        while True:
            try:
                return self._sdk.chat.completions.create(**request)
            except RateLimitError as e:
                wait = _retry_after(e.response.headers)
                if wait > MAX_RATE_LIMIT_WAIT_S:
                    raise RateLimited(
                        f"Groq's free limit ran out and it asks to wait {wait:.0f} s, more than "
                        f"{MAX_RATE_LIMIT_WAIT_S} s ({self.stage.model})."
                    ) from e
                if retries == MAX_RATE_LIMIT_RETRIES:
                    raise RateLimited(
                        f"Groq's free limit ran out after {MAX_RATE_LIMIT_RETRIES} retries "
                        f"({self.stage.model})."
                    ) from e
                retries += 1
                self._sleep(wait)
            except APITimeoutError as e:
                raise ModelTimeout(
                    f"Groq did not respond within {self.stage.timeout_s} s ({self.stage.model})."
                ) from e
            except APIError as e:
                raise ProviderError(f"Groq returned an error: {e}") from e


def _retry_after(headers: Mapping[str, str]) -> float:
    """Seconds Groq asks to wait, from its `retry-after` header."""
    try:
        return float(headers["retry-after"])
    except (KeyError, ValueError):
        return DEFAULT_RATE_LIMIT_WAIT_S


def _ollama(stage: StageConfig, env: Mapping[str, str | None]) -> ModelClient:
    return OllamaClient(stage)


def _groq(stage: StageConfig, env: Mapping[str, str | None]) -> ModelClient:
    api_key = env.get("GROQ_API_KEY")
    if not api_key:
        raise ConfigError(
            f"{stage.label} needs GROQ_API_KEY, and it is missing. "
            "Put it in .env as GROQ_API_KEY=..."
        )
    return GroqClient(stage, api_key=api_key)


_PROVIDERS: dict[str, Callable[[StageConfig, Mapping[str, str | None]], ModelClient]] = {
    "ollama": _ollama,
    "groq": _groq,
}
