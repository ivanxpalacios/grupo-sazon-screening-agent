import json
import re
import time
import uuid
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Literal, cast

from sazi import prompts
from sazi.models import Message, ModelClient, ProviderError
from sazi.prompts import Language, Situation
from sazi.start_date import (
    MEXICO_CITY,
    StartPhrase,
    compute_start_date,
    format_date,
    today_in_mexico_city,
)
from sazi.zones import ZoneCatalog, ZoneMatch, ZoneQuestion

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
End = prompts.Closing

AVAILABILITY = ("full_time", "part_time", "weekends_only")
SHIFTS = ("morning", "afternoon", "evening", "flexible")
# The closed options' steps and the extraction field each one reads.
OPTION_FIELDS: dict[Step, str] = {"ask_availability": "availability", "ask_schedule": "preferred_shift"}


@dataclass(frozen=True)
class FoundZone:
    match: ZoneMatch
    raw: str
    """The whole message the zone came from (zone_raw)."""


@dataclass(frozen=True)
class Experience:
    has: bool
    years: float | None = None
    places: list[str] | None = None

    @property
    def missing(self) -> list[Literal["years", "places"]]:
        """The details still missing; none when there is no experience."""
        missing: list[Literal["years", "places"]] = []
        if self.has and self.years is None:
            missing.append("years")
        if self.has and self.places is None:
            missing.append("places")
        return missing


@dataclass(frozen=True)
class Turn:
    """What the transcript needs from a turn."""

    pending_step: Step
    extraction_raw: str
    accepted: dict[str, Any]
    language: Language
    writing_instruction: str | None
    """None when the code wrote Sazi's message without the model."""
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
        self._license: bool | None = None
        # The zone found, first to confirm, then confirmed.
        self._zone_to_confirm: FoundZone | None = None
        self._zone: FoundZone | None = None
        # What the last place without a zone made Sazi ask; None: the colonia and city.
        self._zone_question: ZoneQuestion | None = None
        self._availability: str | None = None
        self._shift: str | None = None
        self._experience: Experience | None = None
        self._start_date: date | None = None
        # Start answers that gave no valid date: from the second, Sazi adds examples.
        self._failed_start_answers = 0
        # The candidate said they want to stop: Sazi waits for them to confirm it.
        self._withdrawal_to_confirm = False
        self._application: dict[str, Any] | None = None
        self._end: End | None = None
        self._conversation: list[Message] = []

    def start(self) -> Reply:
        """The fixed greeting, in English, sent as is without going through the model."""
        return Reply(message=prompts.GREETING, step=self._step)

    def respond(self, message: str) -> TurnReply:
        """Extracts, applies the rules and writes Sazi's reply."""
        pending = self._step
        if self._end is not None:
            raise RuntimeError(f"The interview has already ended ({self._end}).")
        self._conversation.append({"role": "user", "content": message})

        raw, data, extraction_seconds = self._extract(message)
        self._take_language(data)
        if data.get("wants_to_quit") is True and pending != "confirm_withdrawal":
            # First priority: the rest of the message is ignored.
            self._withdrawal_to_confirm = True
            accepted: dict[str, Any] = {"wants_to_quit": True}
        elif pending == "confirm_withdrawal":
            accepted = self._take_withdrawal_confirmation(data, message)
        else:
            accepted = self._take_license_correction(data) | self._take(pending, data, message)
        self._step = self._next_step()

        seconds = {"extraction": extraction_seconds}
        instruction: str | None = None
        if self._end is not None:
            instruction = self._closing_instruction(self._end)
            text, seconds["writing"] = self._write(instruction)
        elif self._step == "show_summary":
            # Written by the code and sent as is.
            text = self._summary()
            if "start_date" in accepted:
                text = f"{self._start_acknowledgement()} {text}"
        else:
            again = not accepted and (
                self._step == pending or self._zone_question == "ask_postal_code_again"
            )
            going_back = pending == "confirm_withdrawal" and accepted == {"confirmation": "no"}
            option_field = OPTION_FIELDS.get(pending)
            unclear = again and option_field is not None and data.get(option_field) == "unclear"
            instruction = self._instruction(self._situation(), again, going_back, unclear)
            text, seconds["writing"] = self._write(instruction)
        self._conversation.append({"role": "assistant", "content": text})
        turn = Turn(
            pending_step=pending,
            extraction_raw=raw,
            accepted=accepted,
            language=self._language,
            writing_instruction=instruction,
            seconds=seconds,
        )
        return TurnReply(
            message=text, step=self._step, end=self._end, application=self._application, turn=turn
        )

    def _take(self, pending: Step, data: dict[str, Any], message: str) -> dict[str, Any]:
        """Applies the pending step's answer; returns what was accepted, empty if nothing valid."""
        match pending:
            case "ask_name":
                return self._take_name(data, message)
            case "ask_license":
                return self._take_license(data)
            case "confirm_no_license":
                return self._take_license_confirmation(data, message)
            case "ask_zone" | "ask_postal_code":
                return self._take_zone(data, message)
            case "confirm_zone":
                return self._take_zone_confirmation(data, message)
            case "ask_availability":
                self._availability = _option(data, "availability", AVAILABILITY)
                return {"availability": self._availability} if self._availability else {}
            case "ask_schedule":
                self._shift = _option(data, "preferred_shift", SHIFTS)
                return {"preferred_shift": self._shift} if self._shift else {}
            case "ask_experience":
                return self._take_experience(data)
            case "ask_experience_details":
                return self._take_experience_details(data)
            case "ask_start":
                return self._take_start(data)
            case "show_summary":
                return self._take_summary_confirmation(data)
        # confirm_withdrawal is answered before any other step, in respond.
        raise ValueError(f"Step {pending} is not answered here.")

    def _next_step(self) -> Step:
        """The withdrawal to confirm, if any; otherwise the first piece of data still missing, in
        the order of the flow."""
        if self._withdrawal_to_confirm:
            return "confirm_withdrawal"
        if len(self._name_words) < 2:
            return "ask_name"
        if self._license is None:
            return "ask_license"
        if not self._license:
            return "confirm_no_license"
        if self._zone_to_confirm is not None:
            return "confirm_zone"
        if self._zone is None:
            return "ask_zone" if self._zone_question in (None, "ask_colonia") else "ask_postal_code"
        if self._availability is None:
            return "ask_availability"
        if self._shift is None:
            return "ask_schedule"
        if self._experience is None:
            return "ask_experience"
        if self._experience.missing:
            return "ask_experience_details"
        if self._start_date is None:
            return "ask_start"
        return "show_summary"

    def _situation(self) -> Situation:
        """What Sazi must write for the step the code chose."""
        if self._step == "ask_name" and self._name_words:
            return "ask_last_name"
        if self._step == "ask_zone" and self._zone_question == "ask_colonia":
            return "ask_colonia"
        return cast(Situation, self._step)

    # ------------------------------------------------------------ withdrawal

    def _take_withdrawal_confirmation(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """A yes (or saying again that they want to stop) closes the interview. A no goes back to
        the question that was pending, and the data in the message is saved as an answer to it."""
        confirmation = data.get("confirmation")
        if confirmation is None and data.get("wants_to_quit") is True:
            confirmation = "yes"
        if confirmation == "yes":
            self._end = "closed_withdrawal"
            return {"confirmation": "yes"}
        if confirmation != "no":
            return {}
        self._withdrawal_to_confirm = False
        # The no answers the withdrawal question, not the confirmation that was pending before it.
        data = data | {"confirmation": None}
        pending = self._next_step()
        taken = self._take_license_correction(data) | self._take(pending, data, message)
        return {"confirmation": "no", **taken}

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
        return {"full_name": " ".join(self._name_words)}

    # ------------------------------------------------------------ license

    def _take_license(self, data: dict[str, Any]) -> dict[str, Any]:
        has_license = data.get("has_valid_license")
        if not isinstance(has_license, bool):
            return {}
        self._license = has_license
        return {"has_valid_license": has_license}

    def _take_license_correction(self, data: dict[str, Any]) -> dict[str, Any]:
        """A no to a license already given as yes: Sazi asks to confirm it."""
        if self._license is True and data.get("has_valid_license") is False:
            self._license = False
            return {"has_valid_license": False}
        return {}

    def _take_license_confirmation(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """A confirmed no closes the interview; a yes to the license goes on. The license in the
        message wins over the confirmation, which is read only when the license isn't there."""
        has_license = data.get("has_valid_license")
        if not isinstance(has_license, bool):
            # Sazi asked "you don't have a license?": a yes confirms the no.
            has_license = {"yes": False, "no": True}.get(str(data.get("confirmation")))
        if has_license is None:
            return {}
        self._license = has_license
        if not has_license:
            self._end = "closed_no_license"
            return {"has_valid_license": False}
        return {"has_valid_license": True, **self._take_later_data(data, message)}

    def _take_later_data(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """The data still missing after the license that came in the same message. Data already
        given is kept: changing it is a correction, which this step doesn't handle."""
        accepted: dict[str, Any] = {}
        if self._zone is None and self._zone_to_confirm is None:
            accepted |= self._take("ask_zone", data, message)
        if self._availability is None:
            accepted |= self._take("ask_availability", data, message)
        if self._shift is None:
            accepted |= self._take("ask_schedule", data, message)
        if self._experience is None:
            accepted |= self._take("ask_experience", data, message)
        # Only with a start answer: one without a date counts as a failed attempt.
        if self._start_date is None and data.get("start_form") is not None:
            accepted |= self._take("ask_start", data, message)
        return accepted

    # ------------------------------------------------------------ zone

    def _take_zone(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """Looks the place up: a zone is pending until confirmed; otherwise Sazi asks what the
        lookup says."""
        found = self._look_up_zone(data)
        if found is None:
            return {}
        if isinstance(found, str):
            self._zone_question = found
            return {}
        self._zone_to_confirm, self._zone_question = FoundZone(found, message), None
        return {"zone_to_confirm": found.zone}

    def _look_up_zone(self, data: dict[str, Any]) -> ZoneMatch | ZoneQuestion | None:
        """None when the message gives no place. The outside mark only counts with a place."""
        place = data.get("zone_place")
        if not isinstance(place, str) or not place.strip():
            return None
        return self._zones.look_up(place, data.get("zone_outside_mexico_city") is True)

    def _take_zone_confirmation(self, data: dict[str, Any], message: str) -> dict[str, Any]:
        """A new place is a correction; otherwise a yes confirms the zone and a no drops it, so
        Sazi asks for the colonia and city again."""
        pending = self._zone_to_confirm
        confirmation = data.get("confirmation")
        if pending is None:
            return {}
        found = self._look_up_zone(data)
        # A yes that repeats the place (copied from Sazi's message) is not a correction.
        repeated = isinstance(found, ZoneMatch) and found.zone == pending.match.zone
        if found is not None and found != pending.match and not (confirmation == "yes" and repeated):
            self._zone_to_confirm = None
            return self._take_zone(data, message)
        if confirmation == "no":
            self._zone_to_confirm = self._zone_question = None
            return {}
        if confirmation != "yes":
            return {}
        self._zone, self._zone_to_confirm = pending, None
        return {"zone": pending.match.zone, "zone_raw": pending.raw}

    def _missing_experience(self) -> str:
        missing = self._experience.missing if self._experience else []
        return " and ".join(prompts.EXPERIENCE_DETAILS[m] for m in missing)

    def _experience_details(
        self, reference: prompts.Reference, instruction: str
    ) -> tuple[prompts.Reference, str]:
        """Narrows ask_experience_details to the details still missing: the reference question for
        the years or the places alone, and the months when the years are missing."""
        missing = self._experience.missing if self._experience else []
        if "years" in missing:
            instruction += prompts.LESS_THAN_A_YEAR
        if missing == ["years"]:
            return "experience_years", instruction
        if missing == ["places"]:
            return "experience_places", instruction
        return reference, instruction

    def _place_to_confirm(self) -> str:
        if self._zone_to_confirm is None:
            return ""
        return self._place(self._zone_to_confirm.match)

    def _place(self, match: ZoneMatch) -> str:
        """How Sazi names the place: an alcaldía alone goes with the city."""
        if match.alcaldia_only:
            return prompts.ALCALDIA_PLACE[self._language].format(alcaldia=match.place)
        return match.place

    # ------------------------------------------------------------ experience

    def _take_experience(self, data: dict[str, Any]) -> dict[str, Any]:
        """A no leaves years and places empty; a yes keeps whatever valid details came with it."""
        has = data.get("has_delivery_experience")
        if not isinstance(has, bool):
            return {}
        self._experience = Experience(has=has)
        if has:
            self._experience = Experience(
                has=True,
                years=_valid_years(data.get("experience_years")),
                places=_valid_places(data.get("experience_places")),
            )
        return self._accepted_experience()

    def _accepted_experience(self) -> dict[str, Any]:
        e = self._experience
        assert e is not None
        return {
            "has_delivery_experience": e.has,
            "experience_years": e.years,
            "experience_places": e.places,
        }

    def _take_experience_details(self, data: dict[str, Any]) -> dict[str, Any]:
        """Keeps the valid details that were missing. A no without details means they have no
        experience after all; a no that comes with details is ignored (Gemma has read a bare "3"
        as a no)."""
        assert self._experience is not None
        years = _valid_years(data.get("experience_years"))
        places = _valid_places(data.get("experience_places"))
        if data.get("has_delivery_experience") is False and years is None and places is None:
            self._experience = Experience(has=False)
            return self._accepted_experience()
        accepted: dict[str, Any] = {}
        if years is not None:
            accepted["experience_years"] = years
        if places is not None:
            accepted["experience_places"] = places
        known = self._experience
        self._experience = Experience(
            has=True,
            years=known.years if years is None else years,
            places=known.places if places is None else places,
        )
        return accepted

    # ------------------------------------------------------------ start date

    def _take_start(self, data: dict[str, Any]) -> dict[str, Any]:
        """Computed with the clock at the turn the candidate answers; never recomputed."""
        start = compute_start_date(_start_phrase(data), self._clock())
        if start is None:
            self._failed_start_answers += 1
            return {}
        self._start_date = start
        return {"start_date": start.isoformat()}

    def _today(self) -> date:
        return today_in_mexico_city(self._clock())

    def _start_acknowledgement(self) -> str:
        assert self._start_date is not None
        today = self._today()
        if self._start_date == today:
            template = prompts.START_TODAY_ACKNOWLEDGEMENT
        else:
            template = prompts.START_ACKNOWLEDGEMENT
        date_text = format_date(self._start_date, today=today, language=self._language)
        return template[self._language].format(date=date_text)

    # ------------------------------------------------------------ summary

    def _summary(self) -> str:
        """The summary template: intro, labeled list and the closing question."""
        assert self._zone is not None and self._availability and self._shift
        assert self._experience is not None and self._start_date is not None
        lang = self._language
        values: dict[prompts.SummaryField, str] = {
            "full_name": " ".join(self._name_words),
            "license": prompts.YES[lang],
            "zone": self._place(self._zone.match),
            "availability": prompts.OPTION_NAMES[self._availability][lang],
            "preferred_shift": prompts.OPTION_NAMES[self._shift][lang],
            "experience": self._experience_text(),
            "start_date": format_date(self._start_date, today=self._today(), language=lang),
        }
        lines = [f"- {prompts.SUMMARY_LABELS[f][lang]}: {value}" for f, value in values.items()]
        return "\n".join([prompts.SUMMARY_INTRO[lang], *lines, prompts.SUMMARY_QUESTION[lang]])

    def _experience_text(self) -> str:
        e, lang = self._experience, self._language
        if e is None or not e.has or e.years is None or e.places is None:
            return prompts.NO[lang]
        one, many = prompts.YEARS[lang]
        years = (one if e.years == 1 else many).format(n=f"{e.years:g}")
        return prompts.EXPERIENCE_VALUE[lang].format(years=years, places=", ".join(e.places))

    def _take_summary_confirmation(self, data: dict[str, Any]) -> dict[str, Any]:
        """A yes creates the application; anything else shows the summary again. A license just
        corrected to no goes first to its confirmation, so the yes creates nothing."""
        if data.get("confirmation") != "yes" or not self._license:
            return {}
        self._application = self._create_application()
        self._end = "application_created"
        return {"confirmation": "yes"}

    def _create_application(self) -> dict[str, Any]:
        """The application: system data first, then the candidate's, as in campos-solicitud.md."""
        assert self._zone is not None and self._experience is not None and self._start_date
        return {
            "application_id": str(uuid.uuid4()),
            "vacancy_id": self._vacancy_id,
            "created_at": self._clock().astimezone(MEXICO_CITY).isoformat(timespec="seconds"),
            "language": self._language,
            "full_name": " ".join(self._name_words),
            "has_valid_license": True,
            "zone": self._zone.match.zone,
            "zone_raw": self._zone.raw,
            "availability": self._availability,
            "preferred_shift": self._shift,
            "has_delivery_experience": self._experience.has,
            "experience_years": self._experience.years,
            "experience_places": self._experience.places,
            "start_date": self._start_date.isoformat(),
        }

    # ------------------------------------------------------------ model

    def _last_sazi(self) -> str:
        for m in reversed(self._conversation):
            if m["role"] == "assistant":
                return m["content"]
        return prompts.GREETING

    def _pending_for_extraction(self) -> str:
        step = "ask_last_name" if self._step == "ask_name" and self._name_words else self._step
        return prompts.PENDING_STEPS[step].format(
            place=self._place_to_confirm(), missing=self._missing_experience()
        )

    def _extract(self, message: str) -> tuple[str, dict[str, Any], float]:
        """Returns the raw JSON, the same JSON as a dict, and the seconds the call took."""
        user = prompts.EXTRACTION_USER.format(
            pending=self._pending_for_extraction(),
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
            raise ProviderError(f"Extraction did not return valid JSON: {raw[:200]!r}") from e
        if not isinstance(data, dict):
            raise ProviderError(f"Extraction did not return a JSON object: {raw[:200]!r}")
        return raw, data, seconds

    def _first_name(self) -> str:
        """How the writing call names the candidate; "unknown" before they give a name."""
        return self._name_words[0] if self._name_words else "unknown"

    def _instruction(
        self, situation: Situation, again: bool, going_back: bool, unclear: bool
    ) -> str:
        """The writing call's final system message: situation, first name, language and reference
        question. `going_back`: the candidate chose not to stop, so Sazi goes back to the question
        that was pending. `unclear`: they answered a closed option with a combination or something
        vague, so Sazi clarifies the options instead of rephrasing."""
        what_to_do, reference = prompts.SITUATIONS[situation]
        instruction = what_to_do.format(missing=self._missing_experience())
        if situation == "ask_experience_details":
            reference, instruction = self._experience_details(reference, instruction)
        if going_back:
            instruction = prompts.BACK_AFTER_WITHDRAWAL[self._language] + instruction
        if again and unclear:
            instruction += prompts.CLARIFY_OPTIONS[situation]
        elif again:
            instruction += prompts.ASK_AGAIN
            if situation == "ask_start" and self._failed_start_answers >= 2:
                instruction += prompts.START_EXAMPLES[self._language]
        return prompts.WRITING_STEP.format(
            situation=situation,
            instruction=instruction,
            first_name=self._first_name(),
            write_in=prompts.WRITE_IN[self._language],
            wording=prompts.REFERENCE_WORDING.format(
                text=prompts.REFERENCE_QUESTIONS[reference][self._language].format(
                    place=self._place_to_confirm()
                )
            ),
        )

    def _closing_instruction(self, closing: prompts.Closing) -> str:
        """The writing call's final system message for a closing: the fixed text to copy."""
        what_to_do, texts = prompts.CLOSINGS[closing]
        if self._name_words:
            text = texts[self._language].format(name=self._name_words[0])
        else:
            # Only a withdrawal can come before the name.
            text = prompts.WITHDRAWAL_CLOSING_WITHOUT_NAME[self._language]
        return prompts.WRITING_STEP.format(
            situation=closing,
            instruction=what_to_do,
            first_name=self._first_name(),
            write_in=prompts.WRITE_IN[self._language],
            wording=prompts.FIXED_WORDING.format(text=text),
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


def _option(data: dict[str, Any], field: str, options: tuple[str, ...]) -> str | None:
    """The closed option's value if it is exactly one of the options; None otherwise."""
    value = data.get(field)
    return value if isinstance(value, str) and value in options else None


def _start_phrase(data: dict[str, Any]) -> StartPhrase:
    """The shape of the start answer, keeping only the fields with the right type."""

    def text(field: str) -> str | None:
        value = data.get(field)
        return value if isinstance(value, str) else None

    def number(field: str) -> int | None:
        value = data.get(field)
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    return StartPhrase(
        form=text("start_form"),
        amount=number("start_amount"),
        unit=text("start_unit"),
        weekday=text("start_weekday"),
        day=number("start_day"),
        month=number("start_month"),
    )


def _valid_years(value: Any) -> float | None:
    """Years rounded to one decimal; None unless the result is greater than 0."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    years = round(float(value), 1)
    return years if years > 0 else None


def _valid_places(value: Any) -> list[str] | None:
    """The non-empty places; None for an empty list."""
    if not isinstance(value, list):
        return None
    places = [p.strip() for p in value if isinstance(p, str) and p.strip()]
    return places or None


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

