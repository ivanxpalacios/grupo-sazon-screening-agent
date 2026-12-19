"""Pruebas de la entrevista con clientes de modelo falsos y un reloj fijo.

Solo comprueban lo que se ve desde fuera: el mensaje de Sazi, el paso, lo que aceptó el código
y lo que recibe cada modelo.
"""

import json
import unicodedata
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from sazi.interview import Interview
from sazi.models import Message, ProviderError, StageConfig
from sazi.zones import ZoneCatalog

GREETING = (
    "Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery "
    "Driver position. I'll ask you a few questions to create your application; it takes about 3 "
    "minutes. What's your full name?"
)

TODAY = datetime(2027, 1, 13, 10, 0, tzinfo=ZoneInfo("America/Mexico_City"))


def _stage(temperature: float) -> StageConfig:
    return StageConfig("fake", "fake-model", temperature, 100, 1, "0", False, 2048)


def extraction(**fields: Any) -> dict[str, Any]:
    """Un JSON de extracción completo: lo no indicado va en null (o false en las señales)."""
    base: dict[str, Any] = {
        "full_name": None, "has_valid_license": None, "zone_place": None,
        "zone_outside_mexico_city": None, "availability": None, "preferred_shift": None,
        "has_delivery_experience": None, "experience_years": None, "experience_places": None,
        "start_form": None, "start_amount": None, "start_unit": None, "start_weekday": None,
        "start_day": None, "start_month": None, "confirmation": None,
        "wants_to_quit": False, "off_topic_question": False,
        "language_words": [], "language": "unknown",
    }
    return base | fields


class FakeExtractor:
    """Devuelve, en orden, JSON de extracción ya escrito."""

    def __init__(self, *outputs: dict[str, Any]) -> None:
        self.stage = _stage(0)
        self._outputs = list(outputs)
        self.calls: list[tuple[list[Message], dict[str, Any] | None]] = []

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        self.calls.append((messages, schema))
        return json.dumps(self._outputs.pop(0))


class FakeWriter:
    """Devuelve un texto reconocible y guarda lo que recibió."""

    def __init__(self) -> None:
        self.stage = _stage(0.7)
        self.calls: list[list[Message]] = []

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        self.calls.append(messages)
        return f"[sazi {len(self.calls)}]"

    @property
    def last_instruction(self) -> str:
        """El mensaje de sistema que el código pone al final, con el paso."""
        last = self.calls[-1][-1]
        assert last["role"] == "system"
        return last["content"]


def make(*outputs: dict[str, Any]) -> tuple[Interview, FakeExtractor, FakeWriter]:
    extractor, writer = FakeExtractor(*outputs), FakeWriter()
    interview = Interview(
        extraction=extractor,
        writing=writer,
        zones=ZoneCatalog(),
        clock=lambda: TODAY,
        vacancy_id="test-vacancy",
    )
    return interview, extractor, writer


def test_start_sends_the_fixed_greeting_without_the_model() -> None:
    interview, extractor, writer = make()

    reply = interview.start()

    assert reply.message == GREETING
    assert reply.step == "ask_name"
    assert reply.end is None
    assert reply.application is None
    assert extractor.calls == [] and writer.calls == []


def test_a_full_name_moves_on_to_the_license_question() -> None:
    interview, _, writer = make(extraction(full_name="Mario López"))
    interview.start()

    reply = interview.respond("Mario López")

    assert reply.step == "ask_license"
    assert reply.message == "[sazi 1]"
    assert reply.turn.accepted == {"full_name": "Mario López"}
    assert "ask_license" in writer.last_instruction
    assert "first name: Mario." in writer.last_instruction
    assert "Write in English." in writer.last_instruction
    assert "Do you have a valid driver's license?" in writer.last_instruction


def test_extraction_gets_the_schema_and_only_the_last_exchange_never_today() -> None:
    interview, extractor, _ = make(extraction(full_name="Mario"), extraction(full_name="López"))
    interview.start()
    interview.respond("Mario")

    interview.respond("López")

    messages, schema = extractor.calls[-1]
    assert schema is not None and "full_name" in schema["properties"]
    sent = "\n".join(m["content"] for m in messages)
    assert "Sazi's last message: [sazi 1]" in sent
    assert "Candidate's message: López" in sent
    assert "Candidate's message: Mario\n" not in sent and "Hi! I'm Sazi" not in sent
    assert "2027" not in sent and "13" not in sent
    user = messages[-1]["content"]
    for trace_of_today in ("January", "enero", "Wednesday", "miércoles", "Today"):
        assert trace_of_today not in user


def test_writing_gets_the_voice_and_the_whole_conversation() -> None:
    interview, _, writer = make(extraction(full_name="Mario"), extraction(full_name="López"))
    interview.start()
    interview.respond("Mario")

    interview.respond("López")

    roles_and_texts = [(m["role"], m["content"]) for m in writer.calls[-1][1:-1]]
    assert roles_and_texts == [
        ("assistant", GREETING),
        ("user", "Mario"),
        ("assistant", "[sazi 1]"),
        ("user", "López"),
    ]
    assert writer.calls[-1][0]["role"] == "system" and "You are Sazi" in writer.calls[-1][0]["content"]


def test_a_single_word_is_kept_as_a_partial_name_and_joined_with_the_last_name() -> None:
    interview, _, writer = make(extraction(full_name="Mario"), extraction(full_name="López"))
    interview.start()

    first = interview.respond("Mario")

    assert first.step == "ask_name"
    assert first.turn.accepted == {"partial_name": "Mario"}
    assert "first name: Mario." in writer.last_instruction
    assert "What's your last name?" in writer.last_instruction

    second = interview.respond("López")

    assert second.step == "ask_license"
    assert second.turn.accepted == {"full_name": "Mario López"}


def test_after_a_partial_name_a_restated_full_name_is_not_doubled() -> None:
    interview, _, _ = make(extraction(full_name="Mario"), extraction(full_name="Mario López"))
    interview.start()
    interview.respond("Mario")

    reply = interview.respond("Mario López")

    assert reply.turn.accepted == {"full_name": "Mario López"}


def test_after_a_partial_name_the_model_may_echo_the_first_name_from_context() -> None:
    interview, _, _ = make(extraction(full_name="Mario"), extraction(full_name="Mario López García"))
    interview.start()
    interview.respond("Mario")

    reply = interview.respond("López García")

    assert reply.step == "ask_license"
    assert reply.turn.accepted == {"full_name": "Mario López García"}


def test_a_last_name_given_after_a_partial_name_is_formatted_with_the_whole_name() -> None:
    interview, _, _ = make(extraction(full_name="maría"), extraction(full_name="de la cruz"))
    interview.start()
    interview.respond("maría")

    reply = interview.respond("de la cruz")

    assert reply.turn.accepted == {"full_name": "María de la Cruz"}


def test_the_same_name_written_with_different_accent_encodings_is_accepted() -> None:
    decomposed = unicodedata.normalize("NFD", "José López")
    interview, _, writer = make(extraction(full_name="José López"))
    interview.start()

    reply = interview.respond(decomposed)

    assert reply.turn.accepted == {"full_name": "José López"}
    assert "first name: José." in writer.last_instruction


def test_a_name_from_the_model_with_decomposed_accents_is_stored_composed() -> None:
    decomposed = unicodedata.normalize("NFD", "José López")
    interview, _, _ = make(extraction(full_name=decomposed))
    interview.start()

    reply = interview.respond("José López")

    assert reply.turn.accepted == {"full_name": "José López"}


def test_curly_and_straight_apostrophes_count_as_the_same() -> None:
    interview, _, _ = make(extraction(full_name="D'Angelo Ruiz"))
    interview.start()

    reply = interview.respond("D’Angelo Ruiz")

    assert reply.turn.accepted == {"full_name": "D'Angelo Ruiz"}


@pytest.mark.parametrize("written", ["Mario López.", "¡Mario López!", "Mario López,", '"Mario López"'])
def test_punctuation_around_the_name_is_ignored(written: str) -> None:
    interview, _, _ = make(extraction(full_name=written))
    interview.start()

    reply = interview.respond(written)

    assert reply.step == "ask_license"
    assert reply.turn.accepted == {"full_name": "Mario López"}


def test_something_that_is_not_a_name_makes_sazi_ask_again_rephrasing() -> None:
    interview, _, writer = make(
        extraction(full_name=None, language_words=["no", "sé"], language="es"),
        extraction(full_name="3"),
        extraction(full_name="Mario L0pez"),
    )
    interview.start()

    for message in ("no sé", "3", "Mario L0pez"):
        reply = interview.respond(message)

        assert reply.step == "ask_name"
        assert reply.turn.accepted == {}
        assert "rephrasing" in writer.last_instruction
        assert "Never say the answer was wrong" in writer.last_instruction


def test_the_full_name_is_formatted_with_particles_in_lowercase_in_the_middle() -> None:
    cases = {
        "maría de la cruz": "María de la Cruz",
        "JOSÉ  DEL   VALLE y peña": "José del Valle y Peña",
        "de la rosa martínez": "De la Rosa Martínez",
        "ana maría pérez-gómez": "Ana María Pérez-Gómez",
        "sinéad o'connor": "Sinéad O'Connor",
        "toño del": "Toño Del",
    }
    for written, formatted in cases.items():
        interview, _, writer = make(extraction(full_name=written))
        interview.start()

        reply = interview.respond(written)

        assert reply.turn.accepted == {"full_name": formatted}
        assert f"first name: {formatted.split()[0]}." in writer.last_instruction


def test_a_full_name_whose_first_word_is_not_in_the_message_is_discarded() -> None:
    interview, _, writer = make(extraction(full_name="Mario López"))
    interview.start()

    reply = interview.respond("yes")

    assert reply.step == "ask_name"
    assert reply.turn.accepted == {}
    assert "rephrasing" in writer.last_instruction


def test_the_first_word_check_ignores_case_and_accepts_a_name_inside_a_sentence() -> None:
    interview, _, _ = make(extraction(full_name="Ana Ruiz"))
    interview.start()

    reply = interview.respond("Hola, soy ANA ruiz")

    assert reply.turn.accepted == {"full_name": "Ana Ruiz"}


def test_the_first_word_must_be_a_whole_word_of_the_message() -> None:
    interview, _, _ = make(extraction(full_name="Ana Ruiz"))
    interview.start()

    reply = interview.respond("mañana te digo")

    assert reply.turn.accepted == {}


def test_sazi_switches_to_spanish_when_the_candidate_writes_in_spanish() -> None:
    interview, _, writer = make(
        extraction(full_name="Ana Ruiz", language_words=["Hola", "soy"], language="es")
    )
    interview.start()

    reply = interview.respond("Hola, soy Ana Ruiz")

    assert reply.turn.language == "es"
    assert "Write in Spanish." in writer.last_instruction
    assert "¿Tienes licencia de conducir vigente?" in writer.last_instruction


def test_a_message_without_language_words_keeps_the_language() -> None:
    interview, _, writer = make(
        extraction(full_name="Ana", language_words=["soy"], language="es"),
        extraction(full_name="Ruiz", language_words=[], language="en"),
    )
    interview.start()
    interview.respond("soy Ana")

    reply = interview.respond("Ruiz")

    assert reply.turn.language == "es"
    assert "Write in Spanish." in writer.last_instruction


def test_language_words_are_required_for_the_language_to_change() -> None:
    interview, _, writer = make(extraction(full_name="José Hernández", language_words=[], language="es"))
    interview.start()

    reply = interview.respond("José Hernández")

    assert reply.turn.language == "en"
    assert "Write in English." in writer.last_instruction


def test_each_turn_carries_what_the_transcript_needs() -> None:
    raw = extraction(full_name="Mario López")
    interview, _, _ = make(raw)
    interview.start()

    reply = interview.respond("Mario López")

    assert reply.turn.pending_step == "ask_name"
    assert json.loads(reply.turn.extraction_raw) == raw
    assert set(reply.turn.seconds) == {"extraction", "writing"}
    assert all(s >= 0 for s in reply.turn.seconds.values())


def test_broken_json_from_the_extraction_is_a_provider_error() -> None:
    interview, extractor, writer = make()
    extractor.complete = lambda messages, schema=None: '{"full_name": "Mar'  # type: ignore[method-assign]
    interview.start()

    with pytest.raises(ProviderError):
        interview.respond("Mario López")
    assert writer.calls == []


def test_after_a_partial_name_something_that_is_not_a_name_asks_again_only_for_the_last_name() -> None:
    interview, _, writer = make(extraction(full_name="Mario"), extraction(full_name=None))
    interview.start()
    interview.respond("Mario")

    reply = interview.respond("no sé")

    assert reply.step == "ask_name"
    assert reply.turn.accepted == {}
    assert "first name: Mario." in writer.last_instruction
    assert "What's your last name?" in writer.last_instruction
    assert "rephrasing" in writer.last_instruction


def test_each_turn_keeps_the_instruction_the_writing_received() -> None:
    interview, _, writer = make(extraction(full_name="Mario López"))
    interview.start()

    reply = interview.respond("Mario López")

    assert reply.turn.writing_instruction == writer.last_instruction
