import tomllib
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from collections.abc import Callable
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


def make_client(stage: StageConfig) -> ModelClient:
    client_class = _PROVIDERS[stage.provider]
    return client_class(stage)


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


_PROVIDERS: dict[str, Callable[[StageConfig], ModelClient]] = {"ollama": OllamaClient}
