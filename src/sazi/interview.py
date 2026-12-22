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

# Step and end names are part of the development cases' format.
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

IMPLEMENTED_STEPS: frozenset[Step] = frozenset({"ask_name"})


@dataclass(frozen=True)
class Turn:
    """What the transcript needs from a turn."""

    pending_step: Step
    extraction_raw: str
    accepted: dict[str, Any]
    language: Language
    writing_instruction: str
    seconds: dict[str, float]


@dataclass(frozen=True, kw_only=True)
class Reply:
    """Sazi's message and the pending step; end and application only once the interview ends."""

    message: str
    step: Step
    end: End | None = None
    application: dict[str, Any] | None = None


@dataclass(frozen=True, kw_only=True)
class TurnReply(Reply):
    """The reply to a candidate's message, plus what the transcript needs."""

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
        # Empty: no name; one word: first name only; two or more: full name.
        self._name_words: list[str] = []
        self._conversation: list[Message] = []

    def start(self) -> Reply:
        """The fixed greeting, in English, sent as is without going through the model."""
        return Reply(message=prompts.GREETING, step=self._step)

    def respond(self, message: str) -> TurnReply:
        """Extracts, applies the rules and writes Sazi's reply."""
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

    # ------------------------------------------------------------ language

    def _take_language(self, data: dict[str, Any]) -> None:
        """Follows the last message with a clear language. With no words that show it, the language
        is `unknown` whatever the model says, and `unknown` doesn't change it."""
        language = data.get("language")
        if data.get("language_words") and language in ("en", "es"):
            self._language = language

    # ------------------------------------------------------------ name

    def _take_name(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """Applies the name and returns what was accepted; empty if there is no valid name."""
        name = data.get("full_name")
        if not isinstance(name, str):
            return {}
        name = _normalize(name).strip(_EDGE_PUNCTUATION)
        if not _looks_like_a_name(name):
            return {}
        known, words = self._name_words, name.split()
        if known and words[0].casefold() == known[0].casefold():
            words = words[1:]  # the model repeated the first name we already had
        # A name the candidate didn't write (taken from Sazi's message) doesn't count.
        if words and not _appears_in(words[0], message):
            return {}
        # Format the joined name, so particles in the middle come out right.
        self._name_words = _format_name(" ".join([*known, *words])).split()
        if len(self._name_words) == 1:
            return {"partial_name": self._name_words[0]}
        self._step = "ask_license"
        return {"full_name": " ".join(self._name_words)}

    def _situation(self, accepted: dict[str, Any]) -> Situation:
        """What Sazi must write, given the name so far and what this turn accepted."""
        if len(self._name_words) >= 2:
            return "ask_license"
        if not accepted:
            return "ask_last_name_again" if self._name_words else "ask_name_again"
        return "ask_last_name"

    # ------------------------------------------------------------ model

    def _last_sazi(self) -> str:
        for m in reversed(self._conversation):
            if m["role"] == "assistant":
                return m["content"]
        return prompts.GREETING

    def _extract(self, message: str) -> tuple[str, dict[str, Any], float]:
        """Returns the raw JSON, the same JSON as a dict, and the seconds the call took."""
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
        """The writing call's final system message: step, first name, language and reference
        question."""
        what_to_do, reference = prompts.SITUATIONS[situation]
        return prompts.WRITING_STEP.format(
            step=self._step,
            instruction=what_to_do,
            first_name=self._name_words[0] if self._name_words else "unknown",
            language=prompts.LANGUAGE_NAMES[self._language],
            reference=prompts.REFERENCE_QUESTIONS[reference][self._language],
        )

    def _write(self, instruction: str) -> tuple[str, float]:
        """Returns Sazi's message and the seconds the call took."""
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
    start = time.perf_counter()
    text = client.complete(messages, schema)
    return text, round(time.perf_counter() - start, 3)


def _normalize(text: str) -> str:
    return unicodedata.normalize("NFC", text).replace("’", "'")


# Punctuation that can surround the name in the message ("Mario López.", "¡Mario!").
_EDGE_PUNCTUATION = " .,;:!?¡¿\"«»“”()"

_NAME_SYMBOLS = frozenset(" -'")


def _looks_like_a_name(name: str) -> bool:
    """Letters (accents and ñ included), hyphens, apostrophes and spaces, with at least one letter."""
    return any(c.isalpha() for c in name) and all(c.isalpha() or c in _NAME_SYMBOLS for c in name)


def _appears_in(word: str, message: str) -> bool:
    """Whether the word appears as a whole word in the message, ignoring case."""
    words = re.findall(r"[\w'-]+", _normalize(message))
    return word.casefold() in {w.casefold() for w in words}


_PARTICLES = frozenset({"de", "del", "la", "y"})


def _format_name(name: str) -> str:
    """Capitalizes each word (also after a hyphen or apostrophe), except the particles "de",
    "del", "la" and "y" in the middle of the name: "María de la Cruz"."""
    words = name.split()
    formatted = []
    for i, word in enumerate(words):
        if 0 < i < len(words) - 1 and word.casefold() in _PARTICLES:
            formatted.append(word.lower())
        else:
            formatted.append(re.sub(r"[^\W\d_]+", lambda m: m.group().capitalize(), word))
    return " ".join(formatted)

