"""Interview tests with fake model clients and a fixed clock.

They only check what is visible from outside: Sazi's message, the step, what the code accepted
and what each model receives.
"""

import json
import uuid
import unicodedata
from dataclasses import replace
from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

import pytest

from sazi.interview import Interview, TurnReply
from sazi.models import ModelTimeout, ProviderError

from fakes import SAMPLE_CATALOG, FakeExtractor, FakeWriter, extraction

GREETING = (
    "Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the Delivery "
    "Driver position. I'll ask you a few questions to create your application; it takes about 3 "
    "minutes. What's your full name?"
)

TODAY = datetime(2027, 1, 13, 10, 0, tzinfo=ZoneInfo("America/Mexico_City"))


def make(*outputs: dict[str, Any]) -> tuple[Interview, FakeExtractor, FakeWriter]:
    extractor, writer = FakeExtractor(*outputs), FakeWriter()
    interview = Interview(
        extraction=extractor,
        writing=writer,
        zones=SAMPLE_CATALOG,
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


# ------------------------------------------------------------ happy path after the name


def test_a_yes_to_the_license_moves_on_to_the_zone_question() -> None:
    interview, _, writer = make(extraction(full_name="Mario López"), extraction(has_valid_license=True))
    interview.start()
    interview.respond("Mario López")

    reply = interview.respond("yes")

    assert reply.step == "ask_zone"
    assert reply.turn.accepted == {"has_valid_license": True}
    assert "Which neighborhood (colonia) and city do you live in?" in writer.last_instruction


# Candidate messages and their extraction, in the order of the happy path.
HAPPY_PATH: list[tuple[str, dict[str, Any]]] = [
    ("Mario López", extraction(full_name="Mario López")),
    ("yes", extraction(has_valid_license=True, language_words=["yes"], language="en")),
    ("I live in Coyoacán", extraction(zone_place="Coyoacán", zone_outside_mexico_city=False)),
    ("yes", extraction(confirmation="yes")),
    ("full-time", extraction(availability="full_time")),
    ("evenings", extraction(preferred_shift="evening")),
    (
        "yes, 4 years with Rappi and DiDi Food",
        extraction(has_delivery_experience=True, experience_years=4, experience_places=["Rappi", "DiDi Food"]),
    ),
    ("tomorrow", extraction(start_form="tomorrow")),
    ("yes", extraction(confirmation="yes")),
]


def walk(
    turns: int, *then: dict[str, Any], path: list[tuple[str, dict[str, Any]]] | None = None
) -> tuple[Interview, FakeExtractor, FakeWriter]:
    """An interview that already went through the first `turns` messages of the path (the happy
    path in English by default); the extractor then returns `then`."""
    done = (path or HAPPY_PATH)[:turns]
    interview, extractor, writer = make(*(e for _, e in done), *then)
    interview.start()
    for message, _ in done:
        interview.respond(message)
    return interview, extractor, writer


def test_the_zone_found_is_pending_until_the_candidate_confirms_it() -> None:
    interview, _, writer = walk(2, extraction(zone_place="Coyoacán", zone_outside_mexico_city=False))

    reply = interview.respond("I live in Coyoacán")

    assert reply.step == "confirm_zone"
    assert reply.turn.accepted == {"zone_to_confirm": "cdmx-coyoacan"}
    assert "Just to confirm: Coyoacán, Mexico City?" in writer.last_instruction


def test_confirming_the_zone_moves_on_to_availability_with_the_options_in_the_question() -> None:
    interview, _, writer = walk(3, extraction(confirmation="yes"))

    reply = interview.respond("yes")

    assert reply.step == "ask_availability"
    assert reply.turn.accepted == {"zone": "cdmx-coyoacan", "zone_raw": "I live in Coyoacán"}
    assert "full-time, part-time or weekends only" in writer.last_instruction


def test_a_no_to_the_zone_asks_for_it_again() -> None:
    interview, _, writer = walk(3, extraction(confirmation="no"))

    reply = interview.respond("no")

    assert reply.step == "ask_zone"
    assert "Which neighborhood (colonia) and city do you live in?" in writer.last_instruction


POSTAL_CODE_QUESTION = "What's your postal code? If you don't know it, which alcaldía do you live in?"


def test_a_place_not_in_the_catalog_asks_for_the_postal_code_or_the_alcaldia() -> None:
    interview, extractor, writer = walk(2, extraction(zone_place="near Viveros"), extraction())

    reply = interview.respond("near Viveros")

    assert reply.step == "ask_postal_code"
    assert reply.turn.accepted == {}
    assert POSTAL_CODE_QUESTION in writer.last_instruction
    assert "rephrasing" not in writer.last_instruction

    interview.respond("no idea")
    assert extractor.calls[-1][0][-1]["content"].startswith("Pending step: ask postal code or alcaldía\n")


def test_a_colonia_in_several_alcaldias_asks_for_the_postal_code() -> None:
    interview, _, writer = walk(2, extraction(zone_place="Del Carmen"))

    reply = interview.respond("Del Carmen")

    assert reply.step == "ask_postal_code"
    assert POSTAL_CODE_QUESTION in writer.last_instruction


def test_the_postal_code_gives_the_zone_and_its_message_is_the_raw_zone() -> None:
    interview, _, writer = walk(
        2, extraction(zone_place="near Viveros"), extraction(zone_place="04100"), extraction(confirmation="yes")
    )
    interview.respond("near Viveros")

    reply = interview.respond("it's 04100")

    assert reply.step == "confirm_zone"
    assert "Just to confirm: Del Carmen, Coyoacán?" in writer.last_instruction
    reply = interview.respond("yes")
    assert reply.turn.accepted == {"zone": "cdmx-coyoacan", "zone_raw": "it's 04100"}


def test_without_a_postal_code_sazi_asks_for_it_again_with_no_limit() -> None:
    interview, _, writer = walk(2, extraction(zone_place="near Viveros"), extraction(), extraction(), extraction())
    interview.respond("near Viveros")

    for _ in range(3):
        reply = interview.respond("I don't know")
        assert reply.step == "ask_postal_code"
        assert "rephrasing" in writer.last_instruction


def test_an_alcaldia_instead_of_the_postal_code_gives_the_zone() -> None:
    interview, _, writer = walk(2, extraction(zone_place="near Viveros"), extraction(zone_place="Tlalpan"))
    interview.respond("near Viveros")

    reply = interview.respond("Tlalpan")

    assert reply.step == "confirm_zone"
    assert reply.turn.accepted == {"zone_to_confirm": "cdmx-tlalpan"}
    assert "Just to confirm: Tlalpan, Mexico City?" in writer.last_instruction


def test_a_postal_code_that_does_not_exist_is_asked_again_rephrasing() -> None:
    interview, _, writer = walk(2, extraction(zone_place="04999"))

    reply = interview.respond("04999")

    assert reply.step == "ask_postal_code"
    assert POSTAL_CODE_QUESTION in writer.last_instruction
    assert "rephrasing" in writer.last_instruction


def test_only_the_city_asks_for_the_colonia() -> None:
    interview, _, writer = walk(2, extraction(zone_place="CDMX", zone_outside_mexico_city=False))

    reply = interview.respond("CDMX")

    assert reply.step == "ask_zone"
    assert reply.turn.accepted == {}
    assert "Which neighborhood (colonia) do you live in?" in writer.last_instruction


def test_a_place_outside_mexico_city_is_confirmed_as_written_and_kept_out_of_the_service_area() -> None:
    interview, _, writer = walk(
        2,
        extraction(zone_place="Monterrey", zone_outside_mexico_city=True),
        extraction(confirmation="yes"),
    )

    reply = interview.respond("I live in Monterrey")

    assert reply.turn.accepted == {"zone_to_confirm": "out_of_service_area"}
    assert "Just to confirm: Monterrey?" in writer.last_instruction
    reply = interview.respond("yes")
    assert reply.step == "ask_availability"
    assert reply.turn.accepted == {"zone": "out_of_service_area", "zone_raw": "I live in Monterrey"}


def test_the_outside_mark_is_ignored_without_a_place() -> None:
    interview, _, _ = walk(2, extraction(zone_outside_mexico_city=True))

    reply = interview.respond("far away")

    assert reply.step == "ask_zone"
    assert reply.turn.accepted == {}


def test_a_new_place_when_confirming_is_a_correction_that_replaces_the_raw_zone() -> None:
    interview, _, writer = walk(
        2,
        extraction(zone_place="Roma", zone_outside_mexico_city=False),
        extraction(confirmation="no", zone_place="Roma in Monterrey", zone_outside_mexico_city=True),
        extraction(confirmation="yes"),
    )
    interview.respond("Roma")
    assert "Just to confirm: Cuauhtémoc, Mexico City?" in writer.last_instruction

    reply = interview.respond("no, I mean Roma in Monterrey")

    assert reply.step == "confirm_zone"
    assert reply.turn.accepted == {"zone_to_confirm": "out_of_service_area"}
    assert "Just to confirm: Roma in Monterrey?" in writer.last_instruction
    reply = interview.respond("yes")
    assert reply.turn.accepted == {
        "zone": "out_of_service_area",
        "zone_raw": "no, I mean Roma in Monterrey",
    }


def test_a_correction_when_confirming_that_needs_the_postal_code_asks_for_it() -> None:
    interview, _, writer = walk(3, extraction(confirmation="no", zone_place="Del Carmen"))

    reply = interview.respond("no, Del Carmen")

    assert reply.step == "ask_postal_code"
    assert POSTAL_CODE_QUESTION in writer.last_instruction


def test_a_yes_that_repeats_the_place_of_the_same_zone_confirms_it() -> None:
    interview, _, _ = walk(3, extraction(confirmation="yes", zone_place="Coyoacán, Mexico City"))

    reply = interview.respond("yes, Coyoacán")

    assert reply.step == "ask_availability"
    assert reply.turn.accepted == {"zone": "cdmx-coyoacan", "zone_raw": "I live in Coyoacán"}


def test_a_no_to_the_zone_after_the_postal_code_asks_for_the_colonia_and_city_again() -> None:
    interview, _, writer = walk(
        2, extraction(zone_place="near Viveros"), extraction(zone_place="04100"), extraction(confirmation="no")
    )
    interview.respond("near Viveros")
    interview.respond("04100")

    reply = interview.respond("no")

    assert reply.step == "ask_zone"
    assert "Which neighborhood (colonia) and city do you live in?" in writer.last_instruction


def test_an_availability_option_moves_on_to_the_shift_with_the_options_in_the_question() -> None:
    interview, _, writer = walk(4, extraction(availability="part_time"))

    reply = interview.respond("part time")

    assert reply.step == "ask_schedule"
    assert reply.turn.accepted == {"availability": "part_time"}
    assert "morning, afternoon, evening or flexible" in writer.last_instruction


def test_a_shift_option_moves_on_to_the_experience_question() -> None:
    interview, _, writer = walk(5, extraction(preferred_shift="flexible"))

    reply = interview.respond("any shift works")

    assert reply.step == "ask_experience"
    assert reply.turn.accepted == {"preferred_shift": "flexible"}
    assert "Have you done delivery work before? If so, for how many years and where?" in (
        writer.last_instruction
    )


@pytest.mark.parametrize(("turns", "field"), [(4, "availability"), (5, "preferred_shift")])
def test_a_closed_option_without_an_answer_is_asked_again_rephrasing(turns: int, field: str) -> None:
    interview, _, writer = walk(turns, extraction(**{field: None}))

    reply = interview.respond("hmm")

    assert reply.step == ("ask_availability" if turns == 4 else "ask_schedule")
    assert reply.turn.accepted == {}
    assert "rephrasing" in writer.last_instruction
    assert "pick only one" not in writer.last_instruction


def test_an_unclear_availability_gets_the_options_clarified_and_asks_to_pick_one() -> None:
    interview, _, writer = walk(4, extraction(availability="unclear"))

    reply = interview.respond("part time, only weekends")

    assert reply.step == "ask_availability"
    assert reply.turn.accepted == {}
    assert "Clarify the three options and ask them to pick only one" in writer.last_instruction
    assert "rephrasing" not in writer.last_instruction
    assert "full-time, part-time or weekends only" in writer.last_instruction


def test_an_unclear_shift_gets_the_options_clarified_with_flexible_for_several() -> None:
    interview, _, writer = walk(5, extraction(preferred_shift="unclear"))

    reply = interview.respond("mornings and afternoons")

    assert reply.step == "ask_schedule"
    assert reply.turn.accepted == {}
    assert "Clarify the four options and ask them to pick only one" in writer.last_instruction
    assert "flexible" in writer.last_instruction
    assert "rephrasing" not in writer.last_instruction


def test_an_unclear_option_on_another_step_does_not_change_how_sazi_asks_again() -> None:
    interview, _, writer = walk(6, extraction(preferred_shift="unclear"))

    reply = interview.respond("hmm, mornings and afternoons")

    assert reply.step == "ask_experience"
    assert "rephrasing" in writer.last_instruction
    assert "Clarify" not in writer.last_instruction


def test_complete_experience_moves_on_to_the_start_question_with_the_years_rounded() -> None:
    interview, _, writer = walk(
        6, extraction(has_delivery_experience=True, experience_years=8 / 12, experience_places=["Rappi"])
    )

    reply = interview.respond("8 months with Rappi")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {
        "has_delivery_experience": True, "experience_years": 0.7, "experience_places": ["Rappi"]
    }
    assert "From what day could you start?" in writer.last_instruction


def test_no_experience_leaves_years_and_places_empty() -> None:
    interview, _, _ = walk(6, extraction(has_delivery_experience=False))

    reply = interview.respond("no, never")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {
        "has_delivery_experience": False, "experience_years": None, "experience_places": None
    }


@pytest.mark.parametrize(
    ("years", "places"), [(None, ["Rappi"]), (2, None), (2, []), (0.01, ["Rappi"]), (-1, ["Rappi"])]
)
def test_a_yes_without_valid_years_and_places_asks_for_the_missing_details(
    years: float | None, places: list[str] | None
) -> None:
    interview, _, _ = walk(
        6, extraction(has_delivery_experience=True, experience_years=years, experience_places=places)
    )

    reply = interview.respond("yes")

    assert reply.step == "ask_experience_details"


YES_WITHOUT_DETAILS = extraction(has_delivery_experience=True)


def test_a_bare_yes_to_experience_asks_for_the_years_and_the_places() -> None:
    interview, _, writer = walk(6, YES_WITHOUT_DETAILS)

    reply = interview.respond("yes")

    assert reply.step == "ask_experience_details"
    assert reply.turn.accepted == {
        "has_delivery_experience": True, "experience_years": None, "experience_places": None
    }
    assert "you still need to know for how many years and where" in writer.last_instruction
    assert "For how many years, and where?" in writer.last_instruction
    assert "Have you done delivery work before?" not in writer.last_instruction


def test_the_details_answer_moves_on_to_the_start_question() -> None:
    interview, extractor, writer = walk(
        6, YES_WITHOUT_DETAILS, extraction(experience_years=3, experience_places=["Rappi"])
    )
    interview.respond("yes")

    reply = interview.respond("3 years at Rappi")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {"experience_years": 3, "experience_places": ["Rappi"]}
    assert "From what day could you start?" in writer.last_instruction
    pending = extractor.calls[-1][0][-1]["content"]
    assert "Pending step: ask delivery experience details: for how many years and where" in pending


def test_with_the_places_given_sazi_asks_only_for_the_years_or_the_months() -> None:
    interview, _, writer = walk(6, extraction(has_delivery_experience=True, experience_places=["Rappi"]))

    reply = interview.respond("yes, with Rappi, less than a year")

    assert reply.step == "ask_experience_details"
    assert "you still need to know for how many years." in writer.last_instruction
    assert "Where did you do delivery work?" not in writer.last_instruction
    assert "less than a year, ask how many months" in writer.last_instruction
    assert "How many years have you done delivery work?" in writer.last_instruction


def test_with_the_years_given_sazi_asks_only_for_the_places() -> None:
    interview, _, writer = walk(6, extraction(has_delivery_experience=True, experience_years=2))

    reply = interview.respond("yes, 2 years")

    assert reply.step == "ask_experience_details"
    assert "you still need to know where (which apps or companies)." in writer.last_instruction
    assert "months" not in writer.last_instruction
    assert "Where did you do delivery work?" in writer.last_instruction


def test_months_given_for_the_missing_years_are_kept_in_years_rounded_to_one_decimal() -> None:
    interview, _, _ = walk(
        6,
        extraction(has_delivery_experience=True, experience_places=["Rappi"]),
        extraction(experience_years=8 / 12),
    )
    interview.respond("yes, with Rappi, less than a year")

    reply = interview.respond("8 months")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {"experience_years": 0.7}


@pytest.mark.parametrize(
    "details",
    [extraction(), extraction(experience_years=0), extraction(experience_places=[])],
)
def test_details_that_are_not_valid_are_asked_again_rephrasing(details: dict[str, Any]) -> None:
    interview, _, writer = walk(6, YES_WITHOUT_DETAILS, details)
    interview.respond("yes")

    reply = interview.respond("hmm")

    assert reply.step == "ask_experience_details"
    assert reply.turn.accepted == {}
    assert "rephrasing" in writer.last_instruction


def test_saying_no_when_asked_for_the_details_leaves_no_experience() -> None:
    interview, _, _ = walk(6, YES_WITHOUT_DETAILS, extraction(has_delivery_experience=False))
    interview.respond("yes")

    reply = interview.respond("actually no, I've never done it")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {
        "has_delivery_experience": False, "experience_years": None, "experience_places": None
    }


def test_a_no_that_comes_with_details_does_not_remove_the_experience() -> None:
    # Gemma has read a bare "3" as a no to yes/no fields (#16).
    interview, _, _ = walk(
        6,
        extraction(has_delivery_experience=True, experience_places=["Rappi"]),
        extraction(has_delivery_experience=False, experience_years=3),
    )
    interview.respond("yes, with Rappi")

    reply = interview.respond("3")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {"experience_years": 3}


def test_driving_work_counts_as_experience_in_the_summary() -> None:
    interview, _, _ = walk(
        6,
        extraction(has_delivery_experience=True),
        extraction(experience_years=1.5, experience_places=["una distribuidora de refrescos"]),
        extraction(start_form="tomorrow"),
    )
    interview.respond("yes")
    interview.respond("a year and a half as a driver for a soda distributor")

    reply = interview.respond("tomorrow")

    assert "- Delivery experience: Yes, 1.5 years (una distribuidora de refrescos)" in reply.message


def test_an_answer_that_does_not_say_whether_they_have_experience_is_asked_again() -> None:
    interview, _, writer = walk(6, extraction())

    reply = interview.respond("hmm")

    assert reply.step == "ask_experience"
    assert "rephrasing" in writer.last_instruction


SUMMARY = (
    "Here's your summary:\n"
    "- Name: Mario López\n"
    "- Driver's license: Yes\n"
    "- Zone: Coyoacán, Mexico City\n"
    "- Availability: Full-time\n"
    "- Preferred shift: Evening\n"
    "- Delivery experience: Yes, 4 years (Rappi, DiDi Food)\n"
    "- Start date: {start}\n"
    "Is everything correct?"
)


def test_the_start_date_and_the_summary_are_written_by_the_code_without_the_model() -> None:
    interview, _, writer = walk(7, extraction(start_form="tomorrow"))
    writing_calls = len(writer.calls)

    reply = interview.respond("tomorrow")

    assert reply.step == "show_summary"
    assert reply.turn.accepted == {"start_date": "2027-01-14"}
    assert reply.message == "Got it, from Thursday, January 14. " + SUMMARY.format(
        start="Thursday, January 14"
    )
    assert len(writer.calls) == writing_calls
    assert set(reply.turn.seconds) == {"extraction"}


def test_starting_right_away_is_acknowledged_as_today() -> None:
    interview, _, _ = walk(7, extraction(start_form="immediately"))

    reply = interview.respond("right away")

    assert reply.message.startswith("Got it, from today, Wednesday, January 13. Here's your summary:")


def test_a_start_answer_in_their_own_words_is_computed_by_the_code() -> None:
    interview, _, _ = walk(7, extraction(start_form="weekday", start_weekday="monday"))

    reply = interview.respond("next Monday")

    assert reply.step == "show_summary"
    assert reply.turn.accepted == {"start_date": "2027-01-18"}
    assert reply.message.startswith("Got it, from Monday, January 18. Here's your summary:")


def test_the_start_date_is_acknowledged_in_spanish_with_the_year_when_it_is_not_this_year() -> None:
    answer = extraction(
        start_form="amount", start_amount=12, start_unit="month",
        language_words=["en", "meses"], language="es",
    )
    interview, _, _ = walk(7, answer)

    reply = interview.respond("en 12 meses")

    assert reply.turn.accepted == {"start_date": "2028-01-08"}
    assert reply.message.startswith("Perfecto, a partir del sábado 8 de enero de 2028. Este es el resumen:")


@pytest.mark.parametrize(
    "answer",
    [
        extraction(start_form="none"),
        extraction(start_form="day_month", start_day=10, start_month=1),
        extraction(start_form="amount", start_amount=2, start_unit="year"),
        extraction(start_form="amount", start_amount=True, start_unit="week"),
        extraction(start_form="amount", start_amount=400, start_unit="day"),
    ],
    ids=["no shape", "day already passed", "unknown unit", "not a number", "over a year"],
)
def test_a_start_answer_without_a_valid_date_is_asked_again(answer: dict[str, Any]) -> None:
    interview, _, writer = walk(7, answer)

    reply = interview.respond("when I'm free")

    assert reply.step == "ask_start"
    assert reply.turn.accepted == {}
    assert "rephrasing" in writer.last_instruction


START_EXAMPLES = "right away, next Monday or in two weeks"


def test_from_the_second_attempt_sazi_adds_up_to_three_examples_to_the_start_question() -> None:
    interview, _, writer = walk(7, *[extraction(start_form="none")] * 3, extraction(start_form="tomorrow"))

    interview.respond("when I'm free")
    assert START_EXAMPLES not in writer.last_instruction

    interview.respond("after the holidays")
    assert START_EXAMPLES in writer.last_instruction

    interview.respond("I don't know")
    assert START_EXAMPLES in writer.last_instruction

    assert interview.respond("tomorrow").turn.accepted == {"start_date": "2027-01-14"}


def test_the_summary_mentions_no_experience_when_there_is_none() -> None:
    path = [*HAPPY_PATH[:6], ("no", extraction(has_delivery_experience=False))]
    interview, _, _ = make(*(e for _, e in path), extraction(start_form="tomorrow"))
    interview.start()
    for message, _ in path:
        interview.respond(message)

    reply = interview.respond("tomorrow")

    assert "- Delivery experience: No\n" in reply.message


def test_the_whole_happy_path_ends_in_the_application_with_the_system_data() -> None:
    # The candidate answers the start date late on January 13 and confirms after midnight.
    now = [datetime(2027, 1, 13, 23, 58, tzinfo=ZoneInfo("America/Mexico_City"))]
    extractor, writer = FakeExtractor(*(e for _, e in HAPPY_PATH)), FakeWriter()
    interview = Interview(
        extraction=extractor, writing=writer, zones=SAMPLE_CATALOG, clock=lambda: now[0],
        vacancy_id="test-vacancy",
    )
    greeting = interview.start()
    replies = [interview.respond(message) for message, _ in HAPPY_PATH[:-1]]
    now[0] = datetime(2027, 1, 14, 6, 5, tzinfo=ZoneInfo("UTC"))
    replies.append(interview.respond(HAPPY_PATH[-1][0]))

    steps = [greeting.step, *(r.step for r in replies)]
    assert steps == [
        "ask_name", "ask_license", "ask_zone", "confirm_zone", "ask_availability", "ask_schedule",
        "ask_experience", "ask_start", "show_summary", "show_summary",
    ]
    last = replies[-1]
    assert last.end == "application_created"
    assert all(r.end is None and r.application is None for r in replies[:-1])
    application = last.application
    assert application is not None
    application_id = application.pop("application_id")
    assert uuid.UUID(application_id).version == 4
    assert application == {
        "vacancy_id": "test-vacancy",
        "created_at": "2027-01-14T00:05:00-06:00",
        "language": "en",
        "full_name": "Mario López",
        "has_valid_license": True,
        "zone": "cdmx-coyoacan",
        "zone_raw": "I live in Coyoacán",
        "availability": "full_time",
        "preferred_shift": "evening",
        "has_delivery_experience": True,
        "experience_years": 4,
        "experience_places": ["Rappi", "DiDi Food"],
        "start_date": "2027-01-14",
    }


def test_confirming_the_summary_sends_the_fixed_closing_by_first_name() -> None:
    _, _, writer = walk(9)

    closing = (
        "Thanks, Mario! Your application has been sent. A recruiter from Grupo Sazón will contact you."
    )
    assert f'"{closing}"' in writer.last_instruction
    assert "exactly" in writer.last_instruction


def test_the_summary_without_a_yes_is_shown_again_and_creates_nothing() -> None:
    interview, _, writer = walk(8, extraction(confirmation=None))
    writing_calls = len(writer.calls)

    reply = interview.respond("hmm")

    assert reply.step == "show_summary"
    assert reply.end is None and reply.application is None
    assert reply.message == SUMMARY.format(start="Thursday, January 14")
    assert len(writer.calls) == writing_calls


def test_on_the_whole_path_only_the_summary_turn_skips_the_model() -> None:
    _, _, writer = walk(9)

    # 9 turns: every one writes with the model except the start date answer, which gets the summary.
    assert len(writer.calls) == 8
    history = [m["content"] for m in writer.calls[-1] if m["role"] == "assistant"]
    assert history[0] == GREETING
    assert history[-1].startswith("Got it, from Thursday, January 14. Here's your summary:")


def test_a_no_to_the_license_asks_to_confirm_it() -> None:
    interview, _, writer = walk(1, extraction(has_valid_license=False))

    reply = interview.respond("no")

    assert reply.step == "confirm_no_license"
    assert reply.turn.accepted == {"has_valid_license": False}
    assert "Just to confirm: you don't have a valid driver's license right now?" in writer.last_instruction


@pytest.mark.parametrize(
    ("turns", "pending"),
    [
        (0, "ask full name"),
        (1, "ask driver's license"),
        (2, "ask colonia and city"),
        (3, "confirm zone = Coyoacán, Mexico City"),
        (4, "ask availability"),
        (5, "ask preferred shift"),
        (6, "ask delivery experience"),
        (7, "ask start date"),
        (8, "confirm summary"),
    ],
)
def test_extraction_is_told_the_pending_step(turns: int, pending: str) -> None:
    interview, extractor, _ = walk(turns, HAPPY_PATH[turns][1])

    interview.respond(HAPPY_PATH[turns][0])

    user = extractor.calls[-1][0][-1]["content"]
    assert user.startswith(f"Pending step: {pending}\n")


# The happy path in Spanish: the language follows the last message with words that show it.
SPANISH_PATH: list[tuple[str, dict[str, Any]]] = [
    (
        "Hola, soy Mario López",
        extraction(full_name="Mario López", language_words=["Hola", "soy"], language="es"),
    ),
    ("sí, tengo", extraction(has_valid_license=True, language_words=["sí", "tengo"], language="es")),
    (
        "Vivo en Coyoacán",
        extraction(
            zone_place="Coyoacán", zone_outside_mexico_city=False, language_words=["Vivo", "en"],
            language="es",
        ),
    ),
    ("sí", extraction(confirmation="yes", language="es")),
    ("tiempo completo", extraction(availability="full_time", language_words=["tiempo", "completo"], language="es")),
    ("en la noche", extraction(preferred_shift="evening", language_words=["en", "la", "noche"], language="es")),
    (
        "sí, 4 años en Rappi y DiDi Food",
        extraction(
            has_delivery_experience=True, experience_years=4, experience_places=["Rappi", "DiDi Food"],
            language_words=["años", "en"], language="es",
        ),
    ),
    ("mañana", extraction(start_form="tomorrow", language_words=["mañana"], language="es")),
    ("sí, todo bien", extraction(confirmation="yes", language_words=["todo", "bien"], language="es")),
]


def walk_in_spanish(turns: int, *then: dict[str, Any]) -> tuple[Interview, FakeExtractor, FakeWriter]:
    return walk(turns, *then, path=SPANISH_PATH)


def test_the_summary_in_spanish_has_spanish_labels_and_an_intro_without_tu_or_usted() -> None:
    tomorrow = extraction(start_form="tomorrow", language_words=["mañana"], language="es")
    interview, _, _ = walk_in_spanish(7, tomorrow)

    reply = interview.respond("mañana")

    assert reply.message == (
        "Perfecto, a partir del jueves 14 de enero. Este es el resumen:\n"
        "- Nombre: Mario López\n"
        "- Licencia de conducir: Sí\n"
        "- Zona: Coyoacán, Ciudad de México\n"
        "- Disponibilidad: Tiempo completo\n"
        "- Turno de preferencia: Noche\n"
        "- Experiencia en reparto: Sí, 4 años (Rappi, DiDi Food)\n"
        "- Fecha de inicio: jueves 14 de enero\n"
        "¿Está todo correcto?"
    )


def test_sazi_goes_back_to_english_when_the_candidate_writes_in_english_again() -> None:
    interview, _, writer = walk_in_spanish(
        2, extraction(zone_place="Coyoacán", language_words=["sorry", "I", "live", "in"], language="en")
    )

    reply = interview.respond("sorry, I live in Coyoacán")

    assert reply.turn.language == "en"
    assert "Write in English." in writer.last_instruction
    assert "Just to confirm: Coyoacán, Mexico City?" in writer.last_instruction


@pytest.mark.parametrize(
    "unclear",
    [
        extraction(confirmation="yes", language_words=[], language="unknown"),
        extraction(confirmation="yes", language_words=["ok"], language="unknown"),
    ],
    ids=["empty words and unknown", "words but unknown"],
)
def test_a_message_without_a_clear_language_keeps_spanish(unclear: dict[str, Any]) -> None:
    interview, _, writer = walk_in_spanish(3, unclear)

    reply = interview.respond("ok")

    assert reply.turn.language == "es"
    assert "Write in Spanish." in writer.last_instruction
    assert "¿Buscas tiempo completo, medio tiempo o solo fines de semana?" in writer.last_instruction


def test_the_spanish_application_ends_with_the_spanish_fixed_closing() -> None:
    _, _, writer = walk_in_spanish(9)

    closing = (
        "¡Gracias, Mario! Tu solicitud fue enviada. Una persona del equipo de reclutamiento de "
        "Grupo Sazón se pondrá en contacto contigo."
    )
    assert f'"{closing}"' in writer.last_instruction
    assert "Write in Spanish." in writer.last_instruction


@pytest.mark.parametrize(
    ("confirmation", "language"),
    [
        (extraction(confirmation="yes", language_words=["todo", "bien"], language="es"), "es"),
        (extraction(confirmation="yes", language_words=[], language="es"), "es"),
        (extraction(confirmation="yes", language_words=["everything's", "right"], language="en"), "en"),
    ],
    ids=["spanish", "no clear language", "back to english"],
)
def test_the_application_keeps_the_language_of_the_moment_the_summary_is_confirmed(
    confirmation: dict[str, Any], language: str
) -> None:
    interview, _, _ = walk_in_spanish(8, confirmation)

    reply = interview.respond("sí")

    assert reply.end == "application_created"
    assert reply.application is not None and reply.application["language"] == language


# ------------------------------------------------------------ no to the license


LICENSE_CLOSING = (
    "Thanks for being upfront, Mario. A valid driver's license is required for this position, so "
    "we can't continue for now. We wish you the best!"
)


def test_confirming_the_no_to_the_license_closes_with_the_fixed_text_and_saves_nothing() -> None:
    interview, _, writer = walk(1, extraction(has_valid_license=False), extraction(confirmation="yes"))
    interview.respond("no")

    reply = interview.respond("that's right")

    assert reply.end == "closed_no_license"
    assert reply.application is None
    assert f'"{LICENSE_CLOSING}"' in writer.last_instruction
    assert "exactly" in writer.last_instruction


def test_correcting_the_no_to_a_yes_goes_on_with_the_first_missing_data() -> None:
    interview, _, writer = walk(1, extraction(has_valid_license=False), extraction(confirmation="no"))
    interview.respond("no")

    reply = interview.respond("no wait, I do")

    assert reply.step == "ask_zone"
    assert reply.end is None
    assert reply.turn.accepted == {"has_valid_license": True}
    assert "Which neighborhood (colonia) and city do you live in?" in writer.last_instruction


@pytest.mark.parametrize(
    ("answer", "end", "step"),
    [
        (extraction(has_valid_license=True, confirmation="yes"), None, "ask_zone"),
        (extraction(has_valid_license=False, confirmation="no"), "closed_no_license", "confirm_no_license"),
        (extraction(has_valid_license=None, confirmation="yes"), "closed_no_license", "confirm_no_license"),
    ],
    ids=["license yes wins over confirmation yes", "license no wins over confirmation no", "only confirmation"],
)
def test_when_confirming_the_license_in_the_message_wins_over_the_confirmation(
    answer: dict[str, Any], end: str | None, step: str
) -> None:
    interview, _, _ = walk(1, extraction(has_valid_license=False), answer)
    interview.respond("no")

    reply = interview.respond("yes I have one")

    assert reply.end == end
    assert reply.step == step


def test_an_answer_to_the_license_confirmation_without_a_yes_or_no_is_asked_again() -> None:
    interview, _, writer = walk(1, extraction(has_valid_license=False), extraction())
    interview.respond("no")

    reply = interview.respond("hmm")

    assert reply.step == "confirm_no_license"
    assert reply.end is None
    assert "rephrasing" in writer.last_instruction
    assert "Just to confirm: you don't have a valid driver's license right now?" in writer.last_instruction


def test_a_confirmation_is_ignored_when_sazi_is_not_waiting_for_one() -> None:
    interview, _, writer = walk(1, extraction(confirmation="no"))

    reply = interview.respond("no")

    assert reply.step == "ask_license"
    assert reply.turn.accepted == {}
    assert "rephrasing" in writer.last_instruction


def test_data_that_comes_with_the_correction_to_yes_is_saved() -> None:
    correction = extraction(
        has_valid_license=True, zone_place="Coyoacán", zone_outside_mexico_city=False,
        availability="part_time", preferred_shift="morning",
    )
    interview, _, writer = walk(1, extraction(has_valid_license=False), correction)
    interview.respond("no")

    reply = interview.respond("sorry, I do have one. I live in Coyoacán, part time, mornings")

    assert reply.step == "confirm_zone"
    assert reply.turn.accepted == {
        "has_valid_license": True,
        "zone_to_confirm": "cdmx-coyoacan",
        "availability": "part_time",
        "preferred_shift": "morning",
    }
    assert "Just to confirm: Coyoacán, Mexico City?" in writer.last_instruction


def test_a_license_corrected_to_no_in_the_summary_asks_to_confirm_it_and_back_to_the_summary() -> None:
    interview, _, writer = walk(
        8,
        extraction(confirmation="yes", has_valid_license=False),
        extraction(has_valid_license=True),
    )

    reply = interview.respond("actually I don't have a license")

    assert reply.step == "confirm_no_license"
    assert reply.end is None and reply.application is None
    assert reply.turn.accepted == {"has_valid_license": False}
    assert "Just to confirm: you don't have a valid driver's license right now?" in writer.last_instruction

    reply = interview.respond("sorry, yes I do")

    assert reply.step == "show_summary"
    assert reply.message == SUMMARY.format(start="Thursday, January 14")


def test_a_license_corrected_to_no_midway_keeps_the_answer_to_the_pending_step() -> None:
    interview, _, _ = walk(
        4, extraction(availability="part_time", has_valid_license=False), extraction(confirmation="yes")
    )

    reply = interview.respond("part time, and I just realized my license expired")

    assert reply.step == "confirm_no_license"
    assert reply.turn.accepted == {"availability": "part_time", "has_valid_license": False}
    assert interview.respond("right").end == "closed_no_license"


def test_the_license_closing_in_spanish_is_the_spanish_fixed_text() -> None:
    no = extraction(has_valid_license=False, language_words=["no", "tengo"], language="es")
    interview, extractor, writer = walk_in_spanish(1, no, extraction(confirmation="yes"))
    interview.respond("no tengo")

    reply = interview.respond("no")

    assert extractor.calls[-1][0][-1]["content"].startswith(
        "Pending step: confirm the candidate has no valid driver's license\n"
    )
    assert reply.end == "closed_no_license"
    closing = (
        "Gracias por tu sinceridad, Mario. Para este puesto la licencia de conducir es obligatoria, "
        "así que no podemos continuar por ahora. ¡Te deseamos mucho éxito!"
    )
    assert f'"{closing}"' in writer.last_instruction
    assert "Write in Spanish." in writer.last_instruction


def test_after_the_license_closing_the_interview_takes_no_more_messages() -> None:
    interview, extractor, _ = walk(1, extraction(has_valid_license=False), extraction(confirmation="yes"))
    interview.respond("no")
    interview.respond("right")
    calls = len(extractor.calls)

    with pytest.raises(RuntimeError):
        interview.respond("wait, I do have one")
    assert len(extractor.calls) == calls


def test_back_from_the_summary_the_corrections_with_the_yes_to_the_license_are_saved() -> None:
    back_to_yes = extraction(has_valid_license=True, zone_place="Roma", availability="part_time")
    interview, _, _ = walk(8, extraction(has_valid_license=False), back_to_yes)
    interview.respond("I don't have a license")

    reply = interview.respond("I do have one, and I moved to Roma, part time")

    assert reply.step == "show_summary"
    assert reply.turn.accepted == {
        "has_valid_license": True, "zone": "out_of_service_area",
        "zone_raw": "I do have one, and I moved to Roma, part time", "availability": "part_time",
    }
    assert "- Zone: Cuauhtémoc, Mexico City\n- Availability: Part-time\n" in reply.message


# ------------------------------------------------------------ withdrawal

WITHDRAWAL_QUESTION = "Just to confirm: do you want to stop the interview here?"


def test_wanting_to_quit_asks_to_confirm_it_and_ignores_the_rest_of_the_message() -> None:
    stop = extraction(wants_to_quit=True, zone_place="Coyoacán", zone_outside_mexico_city=False)
    interview, extractor, writer = walk(2, stop)

    reply = interview.respond("I live in Coyoacán but actually, stop")

    assert reply.step == "confirm_withdrawal"
    assert reply.end is None and reply.application is None
    assert reply.turn.accepted == {"wants_to_quit": True}
    assert "confirm_withdrawal" in writer.last_instruction
    assert WITHDRAWAL_QUESTION in writer.last_instruction


def test_confirming_the_withdrawal_closes_with_the_fixed_text_and_saves_nothing() -> None:
    interview, extractor, writer = walk(2, extraction(wants_to_quit=True), extraction(confirmation="yes"))
    interview.respond("stop")

    reply = interview.respond("yes")

    assert extractor.calls[-1][0][-1]["content"].startswith(
        "Pending step: confirm the candidate wants to stop the interview\n"
    )
    assert reply.end == "closed_withdrawal"
    assert reply.application is None
    assert '"No problem, Mario. Take care!"' in writer.last_instruction
    assert "exactly" in writer.last_instruction
    with pytest.raises(RuntimeError):
        interview.respond("wait")


def test_saying_again_that_they_want_to_stop_confirms_the_withdrawal() -> None:
    interview, _, _ = walk(2, extraction(wants_to_quit=True), extraction(wants_to_quit=True))
    interview.respond("stop")

    assert interview.respond("I said stop").end == "closed_withdrawal"


def test_not_wanting_to_stop_goes_back_to_the_pending_question() -> None:
    interview, _, writer = walk(2, extraction(wants_to_quit=True), extraction(confirmation="no"))
    interview.respond("stop")

    reply = interview.respond("no, let's go on")

    assert reply.step == "ask_zone"
    assert reply.end is None
    assert reply.turn.accepted == {"confirmation": "no"}
    assert "Which neighborhood (colonia) and city do you live in?" in writer.last_instruction
    assert "Going back to the previous question" in writer.last_instruction
    assert "rephrasing" not in writer.last_instruction


def test_an_answer_to_the_withdrawal_question_without_a_yes_or_no_is_asked_again() -> None:
    interview, _, writer = walk(2, extraction(wants_to_quit=True), extraction())
    interview.respond("stop")

    reply = interview.respond("hmm")

    assert reply.step == "confirm_withdrawal"
    assert reply.end is None
    assert "rephrasing" in writer.last_instruction
    assert WITHDRAWAL_QUESTION in writer.last_instruction


def test_data_that_comes_with_the_no_to_stopping_is_saved() -> None:
    back = extraction(confirmation="no", zone_place="Coyoacán", zone_outside_mexico_city=False)
    interview, _, writer = walk(2, extraction(wants_to_quit=True), back)
    interview.respond("stop")

    reply = interview.respond("no, sorry. I live in Coyoacán")

    assert reply.step == "confirm_zone"
    assert reply.turn.accepted == {"confirmation": "no", "zone_to_confirm": "cdmx-coyoacan"}
    assert "Just to confirm: Coyoacán, Mexico City?" in writer.last_instruction
    assert "Going back to the previous question" not in writer.last_instruction


def test_the_no_to_stopping_is_not_read_as_a_no_to_the_confirmation_that_was_pending() -> None:
    interview, _, _ = walk(3, extraction(wants_to_quit=True), extraction(confirmation="no"))
    interview.respond("stop")

    reply = interview.respond("no")

    assert reply.step == "confirm_zone"
    assert reply.turn.accepted == {"confirmation": "no"}


def test_stopping_before_giving_a_name_closes_without_a_name() -> None:
    interview, _, writer = make(extraction(wants_to_quit=True), extraction(confirmation="yes"))
    interview.start()
    interview.respond("stop")

    reply = interview.respond("yes")

    assert reply.end == "closed_withdrawal"
    assert '"No problem. Take care!"' in writer.last_instruction
    assert "first name: unknown." in writer.last_instruction


def test_from_the_license_confirmation_a_no_to_stopping_goes_back_to_it() -> None:
    stop = extraction(wants_to_quit=True, has_valid_license=True)
    interview, _, writer = walk(1, extraction(has_valid_license=False), stop, extraction(confirmation="no"))
    interview.respond("no")

    asked = interview.respond("I do have one... no, forget it, stop")
    reply = interview.respond("no")

    assert asked.step == "confirm_withdrawal"
    assert reply.step == "confirm_no_license"
    assert "Just to confirm: you don't have a valid driver's license right now?" in writer.last_instruction


def test_from_the_zone_confirmation_a_yes_in_the_stop_message_does_not_confirm_the_zone() -> None:
    stop = extraction(wants_to_quit=True, confirmation="yes")
    interview, _, writer = walk(3, stop, extraction(confirmation="no"))

    asked = interview.respond("yes, but I want to stop")
    reply = interview.respond("no")

    assert asked.step == "confirm_withdrawal"
    assert reply.step == "confirm_zone"
    assert "Just to confirm: Coyoacán, Mexico City?" in writer.last_instruction


def test_from_the_summary_stopping_creates_no_application_and_a_no_shows_the_summary_again() -> None:
    stop = extraction(wants_to_quit=True, confirmation="yes")
    interview, _, writer = walk(8, stop, extraction(confirmation="no"))

    asked = interview.respond("yes... no, actually stop")
    calls = len(writer.calls)
    reply = interview.respond("no")

    assert asked.step == "confirm_withdrawal"
    assert asked.end is None and asked.application is None
    assert reply.step == "show_summary"
    assert reply.message == SUMMARY.format(start="Thursday, January 14")
    assert len(writer.calls) == calls


def test_from_the_summary_confirming_the_withdrawal_creates_no_application() -> None:
    interview, _, _ = walk(8, extraction(wants_to_quit=True), extraction(confirmation="yes"))
    interview.respond("stop")

    reply = interview.respond("yes")

    assert reply.end == "closed_withdrawal"
    assert reply.application is None


def test_after_a_partial_name_a_no_to_stopping_asks_for_the_last_name_again() -> None:
    interview, _, writer = make(
        extraction(full_name="Mario"), extraction(wants_to_quit=True), extraction(confirmation="no")
    )
    interview.start()
    interview.respond("Mario")
    interview.respond("stop")

    reply = interview.respond("no")

    assert reply.step == "ask_name"
    assert "What's your last name?" in writer.last_instruction


def test_a_license_no_in_the_stop_message_is_ignored() -> None:
    stop = extraction(wants_to_quit=True, has_valid_license=False, availability="part_time")
    interview, _, writer = walk(4, stop, extraction(confirmation="no"))

    interview.respond("part time... no, I don't have a license anyway, stop")
    reply = interview.respond("no")

    assert reply.step == "ask_availability"
    assert reply.turn.accepted == {"confirmation": "no"}


def test_the_withdrawal_in_spanish_uses_the_spanish_question_and_closing() -> None:
    stop = extraction(wants_to_quit=True, language_words=["ya", "quiero"], language="es")
    yes = extraction(confirmation="yes", language_words=["sí"], language="es")
    interview, _, writer = walk_in_spanish(2, stop, yes)

    interview.respond("ya no quiero")
    assert "Solo para confirmar: ¿quieres dejar la entrevista aquí?" in writer.last_instruction

    reply = interview.respond("sí")

    assert reply.end == "closed_withdrawal"
    assert '"Sin problema, Mario. ¡Que te vaya bien!"' in writer.last_instruction
    assert "Write in Spanish." in writer.last_instruction


# ------------------------------------------------------------ several pieces of data in one message


def test_data_given_without_being_asked_is_saved_and_only_what_is_missing_is_asked() -> None:
    both = extraction(confirmation="yes", availability="weekends_only", preferred_shift="evening")
    interview, _, writer = walk(3, both)

    reply = interview.respond("yes. Also I can only work weekends, evenings")

    assert reply.step == "ask_experience"
    assert reply.turn.accepted == {
        "zone": "cdmx-coyoacan",
        "zone_raw": "I live in Coyoacán",
        "availability": "weekends_only",
        "preferred_shift": "evening",
    }
    assert "Have you done delivery work before?" in writer.last_instruction


def test_the_code_writes_the_acknowledgement_of_the_data_given_without_being_asked() -> None:
    both = extraction(confirmation="yes", availability="weekends_only", preferred_shift="evening")
    interview, _, writer = walk(3, both)

    interview.respond("yes. Also I can only work weekends, evenings")

    assert (
        '"Very good. Availability: weekends only. Preferred shift: evening."' in writer.last_instruction
    )


def test_the_acknowledgement_uses_the_summary_labels_in_spanish() -> None:
    both = extraction(
        confirmation="yes", availability="weekends_only", preferred_shift="evening",
        language_words=["sí", "solo"], language="es",
    )
    interview, _, writer = walk_in_spanish(3, both)

    interview.respond("sí. Solo puedo fines de semana, en la noche")

    assert (
        '"Muy bien. Disponibilidad: solo fines de semana. Turno de preferencia: noche."'
        in writer.last_instruction
    )


def test_without_data_given_unasked_there_is_no_fixed_acknowledgement() -> None:
    interview, _, writer = walk(4, extraction(availability="full_time"))

    interview.respond("full-time")

    assert "Very good." not in writer.last_instruction
    assert "acknowledgement, exactly" not in writer.last_instruction


def test_the_name_and_the_license_can_come_in_the_first_message() -> None:
    first = extraction(full_name="Mario López", has_valid_license=True, availability="part_time")
    interview, _, writer = make(first)
    interview.start()

    reply = interview.respond("I'm Mario López, I have my license and I want part-time")

    assert reply.step == "ask_zone"
    assert reply.turn.accepted == {
        "full_name": "Mario López", "has_valid_license": True, "availability": "part_time",
    }
    assert '"Very good. Driver\'s license: yes. Availability: part-time."' in writer.last_instruction


def test_a_start_date_given_early_is_acknowledged_with_the_date_and_not_asked_again() -> None:
    early = extraction(availability="full_time", start_form="tomorrow")
    path = [*HAPPY_PATH[:4], ("full-time, and I can start tomorrow", early), *HAPPY_PATH[5:7]]
    interview, _, writer = make(*(e for _, e in path), extraction(confirmation="yes"))
    interview.start()
    replies = [interview.respond(m) for m, _ in path]

    assert replies[4].turn.accepted == {"availability": "full_time", "start_date": "2027-01-14"}
    assert "Start date: Thursday, January 14." in writer.calls[4][-1]["content"]
    assert replies[-1].step == "show_summary"
    assert interview.respond("yes").end == "application_created"


def test_a_zone_given_with_another_answer_is_confirmed_before_the_first_missing_data() -> None:
    early = extraction(full_name="Mario López", zone_place="Coyoacán", zone_outside_mexico_city=False)
    interview, _, writer = make(early, extraction(confirmation="yes"))
    interview.start()

    reply = interview.respond("Mario López, from Coyoacán")

    assert reply.step == "confirm_zone"
    assert "Just to confirm: Coyoacán, Mexico City?" in writer.last_instruction
    assert interview.respond("yes").step == "ask_license"


def test_experience_given_early_is_saved_and_its_details_asked_when_missing() -> None:
    early = extraction(confirmation="yes", has_delivery_experience=True, experience_years=2)
    interview, _, _ = walk(3, early, extraction(availability="full_time"), extraction(preferred_shift="evening"))
    interview.respond("yes, and I did deliveries for 2 years")
    interview.respond("full-time")

    reply = interview.respond("evenings")

    assert reply.step == "ask_experience_details"


# ------------------------------------------------------------ corrections


def test_a_different_value_given_midway_replaces_the_saved_one_and_is_acknowledged() -> None:
    interview, _, writer = walk(6, extraction(availability="part_time"))

    reply = interview.respond("sorry, I meant part-time")

    assert reply.step == "ask_experience"
    assert reply.turn.accepted == {"availability": "part_time"}
    assert '"Very good. Availability: part-time."' in writer.last_instruction
    assert "rephrasing" not in writer.last_instruction


def test_the_same_value_given_again_is_not_a_correction() -> None:
    interview, _, writer = walk(6, extraction(availability="full_time"))

    reply = interview.respond("full-time, as I said")

    assert reply.turn.accepted == {}
    assert "Very good." not in writer.last_instruction


def test_a_different_full_name_given_midway_replaces_it() -> None:
    interview, _, writer = walk(4, extraction(full_name="Mario López García", availability="full_time"))

    reply = interview.respond("full-time. And my full name is Mario López García")

    assert reply.turn.accepted == {"availability": "full_time", "full_name": "Mario López García"}
    assert '"Very good. Name: Mario López García."' in writer.last_instruction


def test_a_new_zone_given_midway_is_confirmed_and_then_the_interview_goes_on() -> None:
    moved = extraction(preferred_shift="evening", zone_place="Tlalpan", zone_outside_mexico_city=False)
    interview, _, writer = walk(5, moved, extraction(confirmation="yes"))

    asked = interview.respond("evenings. Oh, and I live in Tlalpan now")
    reply = interview.respond("yes")

    assert asked.step == "confirm_zone"
    assert "Just to confirm: Tlalpan, Mexico City?" in writer.calls[-2][-1]["content"]
    assert reply.step == "ask_experience"
    assert reply.turn.accepted == {"zone": "cdmx-tlalpan", "zone_raw": "evenings. Oh, and I live in Tlalpan now"}


def test_midway_a_value_that_is_not_valid_keeps_the_saved_one() -> None:
    interview, _, _ = walk(6, extraction(availability="unclear", full_name="Mario"))

    reply = interview.respond("Mario, any time")

    assert reply.step == "ask_experience"
    assert reply.turn.accepted == {}


# ------------------------------------------------------------ corrections in the summary


def test_a_correction_in_the_summary_shows_the_summary_again_updated_without_the_model() -> None:
    interview, _, writer = walk(8, extraction(confirmation="no", preferred_shift="morning"))
    calls = len(writer.calls)

    reply = interview.respond("no, I prefer mornings")

    assert reply.step == "show_summary"
    assert reply.turn.accepted == {"preferred_shift": "morning"}
    assert reply.message == SUMMARY.format(start="Thursday, January 14").replace(
        "Preferred shift: Evening", "Preferred shift: Morning"
    )
    assert len(writer.calls) == calls


def test_a_yes_with_a_correction_in_the_summary_creates_nothing_and_shows_it_again() -> None:
    interview, _, _ = walk(8, extraction(confirmation="yes", availability="part_time"), extraction(confirmation="yes"))

    reply = interview.respond("yes, but part-time")

    assert reply.end is None and reply.application is None
    assert "- Availability: Part-time\n" in reply.message
    final = interview.respond("yes")
    assert final.application is not None and final.application["availability"] == "part_time"


def test_a_zone_corrected_in_the_summary_is_saved_without_confirming_it_apart() -> None:
    moved = extraction(confirmation="no", zone_place="04100", zone_outside_mexico_city=False)
    interview, _, _ = walk(8, moved, extraction(confirmation="yes"))

    reply = interview.respond("no, my postal code is 04100")

    assert reply.step == "show_summary"
    assert reply.turn.accepted == {"zone": "cdmx-coyoacan", "zone_raw": "no, my postal code is 04100"}
    assert "- Zone: Del Carmen, Coyoacán\n" in reply.message
    application = interview.respond("yes").application
    assert application is not None and application["zone_raw"] == "no, my postal code is 04100"


def test_a_corrected_start_date_in_the_summary_is_acknowledged_with_the_summary() -> None:
    later = extraction(confirmation="no", start_form="weekday", start_weekday="monday")
    interview, _, _ = walk(8, later)

    reply = interview.respond("no, I can start next Monday")

    assert reply.message.startswith("Got it, from Monday, January 18. Here's your summary:")


def test_an_unclear_option_in_the_summary_asks_only_for_it_and_goes_back_to_the_summary() -> None:
    interview, _, writer = walk(
        8, extraction(confirmation="no", availability="unclear"), extraction(availability="part_time")
    )

    asked = interview.respond("no, it's part-time and weekends")

    assert asked.step == "ask_availability"
    assert "pick only one" in writer.last_instruction
    reply = interview.respond("part-time")
    assert reply.step == "show_summary"
    assert "- Availability: Part-time\n" in reply.message


def test_a_one_word_name_in_the_summary_asks_only_for_the_name_and_goes_back_to_the_summary() -> None:
    interview, _, writer = walk(
        8, extraction(confirmation="no", full_name="Pérez"), extraction(full_name="Mario Pérez")
    )

    asked = interview.respond("no, it's Pérez")

    assert asked.step == "ask_name"
    assert "What's your full name?" in writer.last_instruction
    reply = interview.respond("Mario Pérez")
    assert reply.step == "show_summary"
    assert "- Name: Mario Pérez\n" in reply.message


def test_only_the_city_in_the_summary_asks_for_the_colonia_and_saves_it_without_confirming() -> None:
    interview, _, writer = walk(
        8,
        extraction(confirmation="no", zone_place="CDMX", zone_outside_mexico_city=False),
        extraction(zone_place="Roma", zone_outside_mexico_city=False),
    )

    asked = interview.respond("no, I live in CDMX")

    assert asked.step == "ask_zone"
    assert "Which neighborhood (colonia) do you live in?" in writer.last_instruction
    reply = interview.respond("Roma")
    assert reply.step == "show_summary"
    assert reply.turn.accepted == {"zone": "out_of_service_area", "zone_raw": "Roma"}
    assert "- Zone: Cuauhtémoc, Mexico City\n" in reply.message


def test_a_no_to_the_summary_without_saying_what_to_change_asks_which_data() -> None:
    interview, extractor, writer = walk(
        8, extraction(confirmation="no"), extraction(preferred_shift="morning")
    )

    asked = interview.respond("no")

    assert asked.step == "show_summary"
    assert asked.end is None
    assert "Which detail would you like to change?" in writer.last_instruction
    calls = len(writer.calls)
    reply = interview.respond("the shift, mornings")
    assert extractor.calls[-1][0][-1]["content"].startswith("Pending step: ask which data to correct\n")
    assert reply.step == "show_summary"
    assert "- Preferred shift: Morning\n" in reply.message
    assert len(writer.calls) == calls


def test_after_asking_which_data_an_answer_without_data_shows_the_summary_again() -> None:
    interview, _, _ = walk(8, extraction(confirmation="no"), extraction())
    interview.respond("no")

    reply = interview.respond("nothing, it's fine")

    assert reply.message == SUMMARY.format(start="Thursday, January 14")


# ------------------------------------------------------------ off-topic questions


def test_an_off_topic_question_is_answered_before_the_pending_question_in_the_same_message() -> None:
    interview, _, writer = walk(2, extraction(off_topic_question=True))

    reply = interview.respond("how much does it pay?")

    assert reply.step == "ask_zone"
    assert reply.end is None
    instruction = writer.last_instruction
    assert "don't have that information" in instruction
    assert instruction.index("don't have that information") < instruction.index("Going back to the previous question:")
    assert "Which neighborhood (colonia) and city do you live in?" in instruction
    assert "rephrasing" not in instruction


def test_an_off_topic_question_with_the_answer_moves_on_without_going_back() -> None:
    asked = extraction(off_topic_question=True, zone_place="Coyoacán", zone_outside_mexico_city=False)
    interview, _, writer = walk(2, asked)

    reply = interview.respond("Coyoacán. Do you give a motorcycle?")

    assert reply.step == "confirm_zone"
    assert "don't have that information" in writer.last_instruction
    assert "Going back to the previous question" not in writer.last_instruction


def test_an_off_topic_question_in_spanish_goes_back_with_the_spanish_phrase() -> None:
    asked = extraction(off_topic_question=True, language_words=["cuánto", "pagan"], language="es")
    interview, _, writer = walk_in_spanish(2, asked)

    interview.respond("¿cuánto pagan?")

    assert "Volviendo a la pregunta anterior:" in writer.last_instruction
    assert "Write in Spanish." in writer.last_instruction


def test_an_off_topic_question_in_the_summary_is_answered_by_the_code_before_the_summary() -> None:
    interview, _, writer = walk(8, extraction(off_topic_question=True))
    calls = len(writer.calls)

    reply = interview.respond("when do I get paid?")

    assert reply.message == (
        "I don't have that information right now, but the recruiter will be able to answer that "
        "later. " + SUMMARY.format(start="Thursday, January 14")
    )
    assert len(writer.calls) == calls


def test_wanting_to_quit_comes_before_an_off_topic_question() -> None:
    interview, _, writer = walk(2, extraction(wants_to_quit=True, off_topic_question=True))

    reply = interview.respond("how much does it pay? never mind, stop")

    assert reply.step == "confirm_withdrawal"
    assert "don't have that information" not in writer.last_instruction


def test_a_no_to_the_license_comes_before_an_off_topic_question_that_is_still_answered() -> None:
    interview, _, writer = walk(1, extraction(has_valid_license=False, off_topic_question=True))

    reply = interview.respond("no, is a license required?")

    assert reply.step == "confirm_no_license"
    assert "don't have that information" in writer.last_instruction
    assert "Just to confirm: you don't have a valid driver's license right now?" in writer.last_instruction


def test_an_off_topic_question_with_a_closing_gets_only_the_closing() -> None:
    interview, _, writer = walk(8, extraction(confirmation="yes", off_topic_question=True))

    reply = interview.respond("yes. When will they call me?")

    assert reply.end == "application_created"
    assert "don't have that information" not in writer.last_instruction


# ------------------------------------------------------------ priority


def test_a_no_to_the_license_is_confirmed_before_a_zone_given_in_the_same_message() -> None:
    first = extraction(
        full_name="Mario López", has_valid_license=False, zone_place="Coyoacán", zone_outside_mexico_city=False,
    )
    interview, _, _ = make(first, extraction(confirmation="no"))
    interview.start()

    asked = interview.respond("Mario López, no license, I live in Coyoacán")
    reply = interview.respond("no, I do have one")

    assert asked.step == "confirm_no_license"
    assert asked.turn.accepted == {
        "full_name": "Mario López", "has_valid_license": False, "zone_to_confirm": "cdmx-coyoacan",
    }
    assert reply.step == "confirm_zone"


def test_a_no_to_the_license_before_the_name_closes_with_the_license_text_without_a_name() -> None:
    interview, _, writer = make(extraction(has_valid_license=False), extraction(confirmation="yes"))
    interview.start()
    interview.respond("I don't have a driver's license, is that a problem?")

    reply = interview.respond("yes")

    assert reply.end == "closed_no_license"
    closing = (
        "Thanks for being upfront. A valid driver's license is required for this position, so we "
        "can't continue for now. We wish you the best!"
    )
    assert f'"{closing}"' in writer.last_instruction


def test_a_new_zone_midway_that_the_candidate_rejects_asks_for_the_zone_again() -> None:
    moved = extraction(preferred_shift="evening", zone_place="Tlalpan", zone_outside_mexico_city=False)
    interview, _, writer = walk(5, moved, extraction(confirmation="no"))
    interview.respond("evenings. Oh, and I moved to Tlalpan")

    reply = interview.respond("no")

    assert reply.step == "ask_zone"
    assert "Which neighborhood (colonia) and city do you live in?" in writer.last_instruction


def test_only_the_city_given_midway_asks_for_the_colonia() -> None:
    interview, _, writer = walk(6, extraction(zone_place="CDMX", zone_outside_mexico_city=False))

    reply = interview.respond("I moved, I'm in CDMX now")

    assert reply.step == "ask_zone"
    assert "Which neighborhood (colonia) do you live in?" in writer.last_instruction


def test_other_data_without_the_pending_answer_asks_the_question_again_without_rephrasing() -> None:
    interview, _, writer = walk(4, extraction(preferred_shift="evening"))

    reply = interview.respond("evenings")

    assert reply.step == "ask_availability"
    assert '"Very good. Preferred shift: evening."' in writer.last_instruction
    assert "rephrasing" not in writer.last_instruction


def test_a_no_to_stopping_while_asked_which_data_asks_it_again() -> None:
    interview, _, writer = walk(
        8, extraction(confirmation="no"), extraction(wants_to_quit=True), extraction(confirmation="no")
    )
    interview.respond("no")
    interview.respond("stop")

    reply = interview.respond("no")

    assert reply.step == "show_summary"
    assert "Which detail would you like to change?" in writer.last_instruction
    assert "Going back to the previous question" in writer.last_instruction


def test_with_an_off_topic_question_the_acknowledgement_goes_first() -> None:
    asked = extraction(off_topic_question=True, preferred_shift="evening")
    interview, _, writer = walk(4, asked)

    interview.respond("evenings. Is there a uniform?")

    assert "after the acknowledgement" in writer.last_instruction


# ------------------------------------------------------------ a failed model call


def comparable(reply: TurnReply) -> TurnReply:
    """The reply without what changes from one run to another: the seconds and the application id."""
    application = reply.application and {k: v for k, v in reply.application.items() if k != "application_id"}
    return replace(reply, application=application, turn=replace(reply.turn, seconds={}))


# The turn whose reply is the summary, which the code writes without the writing model: the
# answer to the start date, the last data asked for.
SUMMARY_TURN = next(turn for turn, (_, e) in enumerate(HAPPY_PATH) if e["start_form"])


@pytest.mark.parametrize(
    ("stage", "failing_turn"),
    [("extraction", turn) for turn in range(len(HAPPY_PATH))]
    + [("writing", turn) for turn in range(len(HAPPY_PATH)) if turn != SUMMARY_TURN],
)
def test_retrying_after_a_failed_model_call_gives_what_the_interview_gives_without_the_failure(
    stage: Literal["extraction", "writing"], failing_turn: int
) -> None:
    outputs = [e for _, e in HAPPY_PATH]
    expected, expected_extractor, expected_writer = make(*outputs)
    if stage == "writing":
        # The extraction worked the first time: the retry extracts the same message again.
        outputs.insert(failing_turn, outputs[failing_turn])
    interview, extractor, writer = make(*outputs)
    expected.start()
    interview.start()

    for turn, (message, _) in enumerate(HAPPY_PATH):
        if turn == failing_turn:
            (extractor if stage == "extraction" else writer).fail_next = True
            with pytest.raises(ModelTimeout):
                interview.respond(message)
        assert comparable(interview.respond(message)) == comparable(expected.respond(message))

    if stage == "writing":
        # Both extractions of the failing turn received the same thing.
        before_failure = extractor.calls.pop(failing_turn)
        assert before_failure == extractor.calls[failing_turn]
    assert extractor.calls == expected_extractor.calls
    assert writer.calls == expected_writer.calls
