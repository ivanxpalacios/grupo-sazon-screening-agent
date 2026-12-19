"""Cliente de modelo: la pieza intermedia entre Sazi y los proveedores (Ollama; Groq más adelante).

Cada cliente está atado a una etapa (extracción o redacción) y a sus parámetros, que vienen de
`models.toml`. Recibe los mensajes y, si hace falta, el esquema JSON, y devuelve el texto.
"""

import tomllib
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from collections.abc import Callable
from typing import Any, Protocol

Message = dict[str, str]


class ModelError(Exception):
    """Cualquier fallo de una llamada al modelo."""


class ModelTimeout(ModelError):
    """Se agotó el tiempo máximo de espera."""


class RateLimited(ModelError):
    """El proveedor agotó el límite de peticiones (lo usará Groq)."""


class ProviderError(ModelError):
    """El proveedor falló o devolvió algo inservible."""


@dataclass(frozen=True)
class StageConfig:
    """Parámetros de una etapa. Toda llamada lleva `num_predict` y `timeout_s`."""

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
        """`proveedor:modelo`, como en la línea de comandos: `ollama:gemma4:12b`."""
        return f"{self.provider}:{self.model}"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class ModelClient(Protocol):
    stage: StageConfig

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        """Devuelve el texto del modelo; con `schema`, el JSON que impone el proveedor."""
        ...


@dataclass(frozen=True)
class ModelsConfig:
    extraction: StageConfig
    writing: StageConfig


class ConfigError(Exception):
    """La configuración de modelos o una opción de la línea de comandos no es válida."""


def load_models_config(
    path: Path, *, extraction: str | None = None, writing: str | None = None
) -> ModelsConfig:
    """Lee `models.toml` y aplica `proveedor:modelo` de la línea de comandos a cada etapa."""
    with path.open("rb") as f:
        data = tomllib.load(f)
    stages = {}
    for name, override in (("extraction", extraction), ("writing", writing)):
        try:
            stage = StageConfig(**data[name])
        except (KeyError, TypeError) as e:
            raise ConfigError(f"La etapa [{name}] de {path.name} no es válida: {e}") from e
        if override is not None:
            provider, model = _parse_provider_model(override)
            stage = replace(stage, provider=provider, model=model)
        if stage.provider not in _PROVIDERS:
            raise ConfigError(
                f"Proveedor desconocido en la etapa {name}: {stage.provider!r}. "
                f"Disponibles: {', '.join(_PROVIDERS)}."
            )
        stages[name] = stage
    if stages["extraction"].temperature != 0:
        raise ConfigError("La extracción va siempre con temperatura 0 (ADR 0001).")
    return ModelsConfig(**stages)


def _parse_provider_model(value: str) -> tuple[str, str]:
    """`ollama:gemma4:12b` → proveedor `ollama`, modelo `gemma4:12b` (se separa por el primer `:`)."""
    provider, sep, model = value.partition(":")
    if not sep or not provider or not model:
        raise ConfigError(f"Se esperaba proveedor:modelo, y llegó {value!r}.")
    return provider, model


def make_client(stage: StageConfig) -> ModelClient:
    return _PROVIDERS[stage.provider](stage)


class OllamaClient:
    """Implementación con la librería oficial de Ollama."""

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
                f"Ollama no respondió en {self.stage.timeout_s} s ({self.stage.model})."
            ) from e
        except ResponseError as e:
            raise ProviderError(f"Ollama devolvió un error: {e.error}") from e
        except (ConnectionError, httpx.HTTPError) as e:
            raise ProviderError(f"No se pudo hablar con Ollama: {e}") from e
        return response.message.content or ""


_PROVIDERS: dict[str, Callable[[StageConfig], ModelClient]] = {"ollama": OllamaClient}
