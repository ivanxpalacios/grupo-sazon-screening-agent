"""La entrevista: el estado y las reglas de Sazi (ADR 0001).

El modelo solo extrae y redacta; este módulo valida, guarda, lleva el estado y elige el paso.
"""

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sazi import prompts
from sazi.models import Message, ModelClient, ProviderError
from sazi.zones import ZoneCatalog

Clock = Callable[[], datetime]

# Por ahora solo funciona el paso del nombre; el resto del recorrido llega en el ticket siguiente.
IMPLEMENTED_STEPS = frozenset({"ask_name"})


@dataclass(frozen=True)
class Turn:
    """Lo que la transcripción necesita de un turno."""

    pending_step: str
    extraction_raw: str
    accepted: dict[str, Any]
    language: str
    writing_instruction: str
    seconds: dict[str, float]


@dataclass(frozen=True, kw_only=True)
class Reply:
    """Lo que devuelve la entrevista: el mensaje de Sazi, el paso pendiente y, si lo hubo, el
    final y la solicitud."""

    message: str
    step: str
    end: str | None = None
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
        self._step = "ask_name"
        self._language = "en"
        self._full_name: str | None = None
        self._partial_name: str | None = None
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
        seconds: dict[str, float] = {}

        raw, data = self._extract(message, seconds)
        accepted: dict[str, Any] = {}

        self._take_language(data)
        situation = self._take_name(data, message, accepted)

        instruction = self._instruction(situation)
        text = self._write(instruction, seconds)
        self._conversation.append({"role": "assistant", "content": text})
        turn = Turn(
            pending_step=pending,
            extraction_raw=raw,
            accepted=accepted,
            language=self._language,
            writing_instruction=instruction,
            seconds=seconds,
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

    def _take_name(self, data: dict[str, Any], message: str, accepted: dict[str, Any]) -> str:
        """Aplica el dato del nombre y devuelve la situación que tiene que redactar Sazi."""
        not_a_name = "ask_last_name_again" if self._partial_name else "ask_name_again"
        name = data.get("full_name")
        if not isinstance(name, str) or not _looks_like_a_name(name):
            return not_a_name
        words = _format_name(name).split()
        if self._partial_name is not None:
            if words[0].casefold() == self._partial_name.casefold():
                new_words = words[1:]  # el modelo repitió el nombre de pila que ya teníamos
            else:
                new_words, words = words, [self._partial_name, *words]
        else:
            new_words = words
        # Un nombre que el candidato no escribió (sacado del mensaje de Sazi) no vale.
        if new_words and not _appears_in(new_words[0], message):
            return not_a_name
        if len(words) == 1:
            self._partial_name = words[0]
            accepted["partial_name"] = self._partial_name
            return "ask_last_name"
        self._full_name = " ".join(words)
        self._partial_name = None
        accepted["full_name"] = self._full_name
        self._step = "ask_license"
        return "ask_license"

    # ------------------------------------------------------------ modelo

    def _last_sazi(self) -> str:
        for m in reversed(self._conversation):
            if m["role"] == "assistant":
                return m["content"]
        return prompts.GREETING

    def _extract(self, message: str, seconds: dict[str, float]) -> tuple[str, dict[str, Any]]:
        user = prompts.EXTRACTION_USER.format(
            pending="ask last name" if self._partial_name else "ask full name",
            last_sazi=self._last_sazi(), candidate=message
        )
        start = time.perf_counter()
        raw = self._extraction.complete(
            [
                {"role": "system", "content": prompts.EXTRACTION_SYSTEM},
                {"role": "user", "content": user},
            ],
            schema=prompts.EXTRACTION_SCHEMA,
        )
        seconds["extraction"] = round(time.perf_counter() - start, 3)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ProviderError(f"La extracción no devolvió un JSON válido: {raw[:200]!r}") from e
        if not isinstance(data, dict):
            raise ProviderError(f"La extracción no devolvió un objeto JSON: {raw[:200]!r}")
        return raw, data

    def _instruction(self, situation: str) -> str:
        """El mensaje de sistema final de la redacción: paso, nombre de pila, idioma y pregunta
        de referencia."""
        what_to_do, reference = _SITUATIONS[situation]
        name = self._full_name or self._partial_name
        return prompts.WRITING_STEP.format(
            step=self._step,
            instruction=what_to_do,
            first_name=name.split()[0] if name else "unknown",
            language=prompts.LANGUAGE_NAMES[self._language],
            reference=prompts.REFERENCE_QUESTIONS[reference][self._language],
        )

    def _write(self, instruction: str, seconds: dict[str, float]) -> str:
        messages: list[Message] = [
            {"role": "system", "content": prompts.WRITING_SYSTEM},
            {"role": "assistant", "content": prompts.GREETING},
            *self._conversation,
            {"role": "system", "content": instruction},
        ]
        start = time.perf_counter()
        text = self._writing.complete(messages).strip()
        seconds["writing"] = round(time.perf_counter() - start, 3)
        return text


_NAME_SYMBOLS = frozenset(" -'’")


def _looks_like_a_name(name: str) -> bool:
    """Letras (con acentos y ñ), guiones, apóstrofos y espacios, con al menos una letra."""
    return any(c.isalpha() for c in name) and all(c.isalpha() or c in _NAME_SYMBOLS for c in name)


def _appears_in(word: str, message: str) -> bool:
    """Si la palabra aparece como palabra completa en el mensaje, sin distinguir mayúsculas."""
    return word.casefold() in {w.casefold() for w in re.findall(r"[\w'’-]+", message)}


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


# Qué tiene que hacer el mensaje de Sazi en cada situación, y su pregunta de referencia.
_SITUATIONS: dict[str, tuple[str, str]] = {
    "ask_name_again": (
        "What they wrote is not their full name. Ask again for their full name, rephrasing the "
        "question. Never say the answer was wrong.",
        "full_name",
    ),
    "ask_last_name": ("You only have their first name. Ask for their last name.", "last_name"),
    "ask_last_name_again": (
        "You only have their first name, and what they wrote is not their last name. Ask again "
        "for their last name, rephrasing the question. Never say the answer was wrong.",
        "last_name",
    ),
    "ask_license": (
        "Thank them by their first name, then ask whether they have a valid driver's license.",
        "license",
    ),
}
