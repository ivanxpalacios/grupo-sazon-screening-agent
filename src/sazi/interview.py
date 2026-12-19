"""La entrevista: el estado y las reglas de Sazi (ADR 0001).

El modelo solo extrae y redacta; este módulo valida, guarda, lleva el estado y elige el paso.
"""

import json
import re
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from sazi import prompts
from sazi.models import Message, ModelClient, ProviderError
from sazi.prompts import Language, Situation
from sazi.zones import ZoneCatalog

Clock = Callable[[], datetime]

# Los nombres de los pasos y de los finales son parte del formato de los casos de desarrollo.
Step = Literal[
    "ask_name",
    "ask_license",
    "confirm_no_license",
    "ask_zone",
    "ask_postal_code",
    "confirm_zone",
    "ask_availability",
    "ask_schedule",
    "ask_experience",
    "ask_experience_details",
    "ask_start",
    "confirm_withdrawal",
    "show_summary",
]
End = Literal["application_created", "closed_no_license", "closed_withdrawal"]

# Por ahora solo funciona el paso del nombre; el resto del recorrido llega en el ticket siguiente.
IMPLEMENTED_STEPS: frozenset[Step] = frozenset({"ask_name"})


@dataclass(frozen=True)
class Turn:
    """Lo que la transcripción necesita de un turno."""

    pending_step: Step
    extraction_raw: str
    accepted: dict[str, Any]
    language: Language
    writing_instruction: str
    seconds: dict[str, float]


@dataclass(frozen=True, kw_only=True)
class Reply:
    """Lo que devuelve la entrevista: el mensaje de Sazi, el paso pendiente y, si lo hubo, el
    final y la solicitud."""

    message: str
    step: Step
    end: End | None = None
    application: dict[str, Any] | None = None


@dataclass(frozen=True, kw_only=True)
class TurnReply(Reply):
    """La respuesta a un mensaje del candidato, con lo que necesita la transcripción."""

    turn: Turn


class Interview:
    def __init__(
        self,
        *,
        extraction: ModelClient,
        writing: ModelClient,
        zones: ZoneCatalog,
        clock: Clock,
        vacancy_id: str,
    ) -> None:
        self._extraction = extraction
        self._writing = writing
        self._zones = zones
        self._clock = clock
        self._vacancy_id = vacancy_id
        self._step: Step = "ask_name"
        self._language: Language = "en"
        # Vacía: sin nombre; una palabra: nombre a medias; dos o más: nombre completo.
        self._name_words: list[str] = []
        self._conversation: list[Message] = []

    def start(self) -> Reply:
        """El saludo fijo, en inglés, enviado tal cual sin pasar por el modelo."""
        return Reply(message=prompts.GREETING, step=self._step)

    def respond(self, message: str) -> TurnReply:
        """Procesa un mensaje del candidato: extrae, aplica las reglas y redacta la respuesta."""
        pending = self._step
        if pending not in IMPLEMENTED_STEPS:
            raise NotImplementedError(f"El paso {pending} aún no está implementado.")
        self._conversation.append({"role": "user", "content": message})

        raw, data, extraction_seconds = self._extract(message)
        self._take_language(data)
        accepted = self._take_name(data, message)

        instruction = self._instruction(self._situation(accepted))
        text, writing_seconds = self._write(instruction)
        self._conversation.append({"role": "assistant", "content": text})
        turn = Turn(
            pending_step=pending,
            extraction_raw=raw,
            accepted=accepted,
            language=self._language,
            writing_instruction=instruction,
            seconds={"extraction": extraction_seconds, "writing": writing_seconds},
        )
        return TurnReply(message=text, step=self._step, turn=turn)

    # ------------------------------------------------------------ idioma

    def _take_language(self, data: dict[str, Any]) -> None:
        """Sigue al último mensaje con idioma claro. Sin palabras que lo muestren, es `unknown`
        diga lo que diga el modelo, y `unknown` no cambia el idioma."""
        language = data.get("language")
        if data.get("language_words") and language in ("en", "es"):
            self._language = language

    # ------------------------------------------------------------ nombre

    def _take_name(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """Aplica el dato del nombre y devuelve lo aceptado; vacío si no hay un nombre válido."""
        name = data.get("full_name")
        if not isinstance(name, str):
            return {}
        name = _normalize(name).strip(_EDGE_PUNCTUATION)
        if not _looks_like_a_name(name):
            return {}
        known, words = self._name_words, name.split()
        if known and words[0].casefold() == known[0].casefold():
            words = words[1:]  # el modelo repitió el nombre de pila que ya teníamos
        # Un nombre que el candidato no escribió (sacado del mensaje de Sazi) no vale.
        if words and not _appears_in(words[0], message):
            return {}
        # El formato va sobre el nombre ya unido, para que las partículas queden bien en medio.
        self._name_words = _format_name(" ".join([*known, *words])).split()
        if len(self._name_words) == 1:
            return {"partial_name": self._name_words[0]}
        self._step = "ask_license"
        return {"full_name": " ".join(self._name_words)}

    def _situation(self, accepted: dict[str, Any]) -> Situation:
        """Lo que tiene que redactar Sazi, según el nombre que ya hay y lo aceptado en el turno."""
        if len(self._name_words) >= 2:
            return "ask_license"
        if not accepted:
            return "ask_last_name_again" if self._name_words else "ask_name_again"
        return "ask_last_name"

    # ------------------------------------------------------------ modelo

    def _last_sazi(self) -> str:
        for m in reversed(self._conversation):
            if m["role"] == "assistant":
                return m["content"]
        return prompts.GREETING

    def _extract(self, message: str) -> tuple[str, dict[str, Any], float]:
        """Devuelve el JSON crudo, ese mismo JSON convertido en diccionario y los segundos que
        tardó la llamada."""
        user = prompts.EXTRACTION_USER.format(
            pending=prompts.PENDING_LAST_NAME if self._name_words else prompts.PENDING_FULL_NAME,
            last_sazi=self._last_sazi(),
            candidate=message,
        )
        raw, seconds = _timed_complete(
            self._extraction,
            [
                {"role": "system", "content": prompts.EXTRACTION_SYSTEM},
                {"role": "user", "content": user},
            ],
            schema=prompts.EXTRACTION_SCHEMA,
        )
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ProviderError(f"La extracción no devolvió un JSON válido: {raw[:200]!r}") from e
        if not isinstance(data, dict):
            raise ProviderError(f"La extracción no devolvió un objeto JSON: {raw[:200]!r}")
        return raw, data, seconds

    def _instruction(self, situation: Situation) -> str:
        """El mensaje de sistema final de la redacción: paso, nombre de pila, idioma y pregunta
        de referencia."""
        what_to_do, reference = prompts.SITUATIONS[situation]
        return prompts.WRITING_STEP.format(
            step=self._step,
            instruction=what_to_do,
            first_name=self._name_words[0] if self._name_words else "unknown",
            language=prompts.LANGUAGE_NAMES[self._language],
            reference=prompts.REFERENCE_QUESTIONS[reference][self._language],
        )

    def _write(self, instruction: str) -> tuple[str, float]:
        """Devuelve el mensaje de Sazi y los segundos que tardó la llamada."""
        messages: list[Message] = [
            {"role": "system", "content": prompts.WRITING_SYSTEM},
            {"role": "assistant", "content": prompts.GREETING},
            *self._conversation,
            {"role": "system", "content": instruction},
        ]
        text, seconds = _timed_complete(self._writing, messages)
        return text.strip(), seconds


def _timed_complete(
    client: ModelClient, messages: list[Message], schema: dict[str, Any] | None = None
) -> tuple[str, float]:
    """Llama al modelo y devuelve el texto y los segundos que tardó."""
    start = time.perf_counter()
    text = client.complete(messages, schema)
    return text, round(time.perf_counter() - start, 3)


def _normalize(text: str) -> str:
    """Una sola forma de escribir lo mismo: acentos compuestos («é» como un carácter, no «e» más
    el acento) y el apóstrofo recto en lugar del curvo."""
    return unicodedata.normalize("NFC", text).replace("’", "'")


# Puntuación que puede rodear el nombre en el mensaje («Mario López.», «¡Mario!»).
_EDGE_PUNCTUATION = " .,;:!?¡¿\"«»“”()"

_NAME_SYMBOLS = frozenset(" -'")


def _looks_like_a_name(name: str) -> bool:
    """Letras (con acentos y ñ), guiones, apóstrofos y espacios, con al menos una letra."""
    return any(c.isalpha() for c in name) and all(c.isalpha() or c in _NAME_SYMBOLS for c in name)


def _appears_in(word: str, message: str) -> bool:
    """Si la palabra aparece como palabra completa en el mensaje, sin distinguir mayúsculas."""
    words = re.findall(r"[\w'-]+", _normalize(message))
    return word.casefold() in {w.casefold() for w in words}


_PARTICLES = frozenset({"de", "del", "la", "y"})


def _format_name(name: str) -> str:
    """Mayúscula inicial en cada palabra (también tras guion o apóstrofo), salvo las partículas
    «de», «del», «la» e «y» en medio del nombre: «María de la Cruz»."""
    words = name.split()
    formatted = []
    for i, word in enumerate(words):
        if 0 < i < len(words) - 1 and word.casefold() in _PARTICLES:
            formatted.append(word.lower())
        else:
            formatted.append(re.sub(r"[^\W\d_]+", lambda m: m.group().capitalize(), word))
    return " ".join(formatted)

