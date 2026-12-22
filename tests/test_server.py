"""HTTP tests of the server, with FastAPI's test client, fake model clients and a fixed clock.

They send requests like the chat's and check the responses; the retry tests also count the
calls to the fake models, because «without calling the models again» is what they promise.
"""

import json
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx2
from fastapi.testclient import TestClient

from sazi.applications import save_application
from sazi.interview import Interview
from sazi.models import Message, ModelTimeout
from sazi.server import create_app

from fakes import SAMPLE_CATALOG, FakeExtractor, FakeWriter, extraction
from test_interview import HAPPY_PATH

TODAY = datetime(2027, 1, 13, 10, 0, tzinfo=ZoneInfo("America/Mexico_City"))


class FailingWriter(FakeWriter):
    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        raise ModelTimeout("the model took too long")


class BrokenExtractor(FakeExtractor):
    """Fails like a bug in the interview, not like a model."""

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        raise ValueError("a step the interview can't handle")


class HeldWriter(FakeWriter):
    """Holds each reply until the test lets it go, to catch a message while it is processed."""

    def __init__(self) -> None:
        super().__init__()
        self.writing, self.release = threading.Event(), threading.Event()

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        self.writing.set()
        assert self.release.wait(timeout=5)
        return super().complete(messages, schema)


def server(
    extractor: FakeExtractor, writer: FakeWriter | None = None, applications: Path | None = None
) -> TestClient:
    """A server whose interviews all use the same fake models; it saves the applications in
    `applications`, or in a new temporary folder."""
    writer = writer or FakeWriter()
    applications = applications or Path(tempfile.mkdtemp())

    def new_interview() -> Interview:
        return Interview(
            extraction=extractor,
            writing=writer,
            zones=SAMPLE_CATALOG,
            clock=lambda: TODAY,
            vacancy_id="test-vacancy",
        )

    return TestClient(create_app(new_interview, applications))


def start(client: TestClient) -> str:
    response = client.post("/conversations")
    assert response.status_code == 200
    conversation_id: str = response.json()["conversation_id"]
    return conversation_id


def send(client: TestClient, conversation_id: str, number: int, text: str) -> httpx2.Response:
    return client.post(
        f"/conversations/{conversation_id}/messages",
        json={"conversation_id": conversation_id, "message_number": number, "text": text},
    )


def test_creating_a_conversation_returns_its_id_and_the_greeting() -> None:
    client = server(FakeExtractor())

    response = client.post("/conversations")

    assert response.status_code == 200
    body = response.json()
    assert body.pop("conversation_id")
    assert body == {
        "message": (
            "Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. Thanks for your interest in the "
            "Delivery Driver position. I'll ask you a few questions to create your application; it "
            "takes about 3 minutes. What's your full name?"
        ),
        "quick_replies": [],
        "end": None,
    }


def test_a_candidate_message_gets_sazis_reply() -> None:
    client = server(FakeExtractor(extraction(full_name="Mario López")))
    conversation_id = start(client)

    response = send(client, conversation_id, 1, "Mario López")

    assert response.status_code == 200
    assert response.json() == {"message": "[sazi 1]", "quick_replies": ["Yes", "No"], "end": None}


def test_the_whole_happy_path_ends_with_the_application_created() -> None:
    client = server(FakeExtractor(*(e for _, e in HAPPY_PATH)))
    conversation_id = start(client)

    replies = [
        send(client, conversation_id, number, text).json()
        for number, (text, _) in enumerate(HAPPY_PATH, start=1)
    ]

    assert all(r["end"] is None for r in replies[:-1])
    assert replies[-1] == {"message": "[sazi 8]", "quick_replies": [], "end": "application_created"}


def saved_files(applications: Path) -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in applications.glob("*.json")]


def test_a_conversation_that_creates_the_application_saves_it(tmp_path: Path) -> None:
    client = server(FakeExtractor(*(e for _, e in HAPPY_PATH)), applications=tmp_path)
    conversation_id = start(client)

    for number, (text, _) in enumerate(HAPPY_PATH, start=1):
        send(client, conversation_id, number, text)

    [saved] = saved_files(tmp_path)
    assert (tmp_path / f"{saved['application_id']}.json").exists()
    assert saved | {"application_id": "…"} == {
        "application_id": "…",
        "vacancy_id": "test-vacancy",
        "created_at": "2027-01-13T10:00:00-06:00",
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


def test_a_conversation_closed_without_an_application_saves_nothing(tmp_path: Path) -> None:
    no = extraction(has_valid_license=False, language_words=["no"], language="en")
    confirmed = extraction(confirmation="yes")
    client = server(FakeExtractor(HAPPY_PATH[0][1], no, confirmed), applications=tmp_path)
    conversation_id = start(client)
    send(client, conversation_id, 1, "Mario López")
    send(client, conversation_id, 2, "no")

    last = send(client, conversation_id, 3, "I don't have one")

    assert last.json()["end"] == "closed_no_license"
    assert saved_files(tmp_path) == []


def test_a_failed_save_still_gives_the_candidate_the_closing_message(tmp_path: Path) -> None:
    not_a_folder = tmp_path / "applications"
    not_a_folder.write_text("a file where the folder should be", encoding="utf-8")
    client = server(FakeExtractor(*(e for _, e in HAPPY_PATH)), applications=not_a_folder)
    conversation_id = start(client)

    replies = [
        send(client, conversation_id, number, text)
        for number, (text, _) in enumerate(HAPPY_PATH, start=1)
    ]

    assert replies[-1].status_code == 200
    assert replies[-1].json()["end"] == "application_created"


def test_the_saved_applications_are_listed_from_the_most_recent(tmp_path: Path) -> None:
    older = {"application_id": "older", "created_at": "2026-12-15T19:42:10-06:00", "full_name": "A B"}
    newer = {"application_id": "newer", "created_at": "2026-12-21T09:05:00-06:00", "full_name": "C D"}
    save_application(tmp_path, older)
    save_application(tmp_path, newer)
    client = server(FakeExtractor(), applications=tmp_path)

    response = client.get("/applications")

    assert response.status_code == 200
    assert response.json() == [newer, older]


def test_without_saved_applications_the_list_is_empty(tmp_path: Path) -> None:
    client = server(FakeExtractor(), applications=tmp_path / "applications")

    response = client.get("/applications")

    assert response.status_code == 200
    assert response.json() == []


def test_an_application_created_in_a_conversation_is_listed(tmp_path: Path) -> None:
    client = server(FakeExtractor(*(e for _, e in HAPPY_PATH)), applications=tmp_path)
    conversation_id = start(client)
    for number, (text, _) in enumerate(HAPPY_PATH, start=1):
        send(client, conversation_id, number, text)

    assert client.get("/applications").json() == saved_files(tmp_path)


def test_a_message_after_the_end_is_out_of_order() -> None:
    client = server(FakeExtractor(*(e for _, e in HAPPY_PATH)))
    conversation_id = start(client)
    for number, (text, _) in enumerate(HAPPY_PATH, start=1):
        send(client, conversation_id, number, text)

    response = send(client, conversation_id, len(HAPPY_PATH) + 1, "one more thing")

    assert response.status_code == 409
    assert response.json() == {"error": "message_out_of_order"}


def test_an_unknown_conversation_is_not_found() -> None:
    client = server(FakeExtractor())

    response = send(client, "does-not-exist", 1, "hi")

    assert response.status_code == 404
    assert response.json() == {"error": "conversation_not_found"}


def test_a_model_failure_is_model_failed_and_the_server_keeps_going() -> None:
    client = server(FakeExtractor(extraction(full_name="Mario López")), FailingWriter())
    conversation_id = start(client)

    response = send(client, conversation_id, 1, "Mario López")

    assert response.status_code == 502
    assert response.json() == {"error": "model_failed"}
    assert client.post("/conversations").status_code == 200


def test_resending_an_answered_number_returns_the_saved_reply_without_the_models() -> None:
    extractor = FakeExtractor(extraction(full_name="Mario López"))
    writer = FakeWriter()
    client = server(extractor, writer)
    conversation_id = start(client)
    first = send(client, conversation_id, 1, "Mario López")

    again = send(client, conversation_id, 1, "Mario López")

    assert again.status_code == 200
    assert again.json() == first.json()
    assert (len(extractor.calls), len(writer.calls)) == (1, 1)


def test_after_model_failed_the_same_number_goes_on_as_if_nothing_had_failed() -> None:
    name, license_yes = extraction(full_name="Mario López"), extraction(has_valid_license=True)
    # The failed try already used up one extraction, so the retry gets its own.
    extractor, writer = FakeExtractor(name, license_yes, license_yes), FakeWriter()
    client = server(extractor, writer)
    conversation_id = start(client)
    send(client, conversation_id, 1, "Mario López")
    writer.fail_next = True

    failed = send(client, conversation_id, 2, "yes")
    retried = send(client, conversation_id, 2, "yes")

    clean_writer = FakeWriter()
    clean = server(FakeExtractor(name, license_yes), clean_writer)
    clean_id = start(clean)
    send(clean, clean_id, 1, "Mario López")
    assert failed.status_code == 502
    assert failed.json() == {"error": "model_failed"}
    assert retried.status_code == 200
    assert retried.json() == send(clean, clean_id, 2, "yes").json()
    assert writer.calls[-1] == clean_writer.calls[-1]


def test_a_number_that_is_neither_the_last_nor_the_next_is_out_of_order() -> None:
    extractor = FakeExtractor(extraction(full_name="Mario López"), extraction(full_name="x"))
    client = server(extractor)
    conversation_id = start(client)
    skipped = send(client, conversation_id, 2, "Mario López")
    send(client, conversation_id, 1, "Mario López")

    for number in (0, 3):
        response = send(client, conversation_id, number, "yes")
        assert response.status_code == 409
        assert response.json() == {"error": "message_out_of_order"}
    assert skipped.status_code == 409
    assert skipped.json() == {"error": "message_out_of_order"}
    assert len(extractor.calls) == 1


def test_a_number_still_being_processed_is_busy() -> None:
    extractor, writer = FakeExtractor(extraction(full_name="Mario López")), HeldWriter()
    client = server(extractor, writer)
    conversation_id = start(client)
    first: list[httpx2.Response] = []
    processing = threading.Thread(
        target=lambda: first.append(send(client, conversation_id, 1, "Mario López"))
    )
    processing.start()
    assert writer.writing.wait(timeout=5)

    again = send(client, conversation_id, 1, "Mario López")
    writer.release.set()
    processing.join(timeout=5)

    assert again.status_code == 409
    assert again.json() == {"error": "busy"}
    assert first[0].status_code == 200
    assert len(extractor.calls) == 1


def test_any_error_in_the_interview_is_model_failed_and_the_server_keeps_going() -> None:
    client = server(BrokenExtractor())
    conversation_id = start(client)

    response = send(client, conversation_id, 1, "Mario López")

    assert response.status_code == 502
    assert response.json() == {"error": "model_failed"}
    assert client.post("/conversations").status_code == 200


# --------------------------------------------------------------------------- quick replies


# The happy path in Spanish: the candidate writes in Spanish from the first message, and the
# other messages show no language.
SPANISH_PATH: list[tuple[str, dict[str, Any]]] = [
    (
        "Hola, soy Mario López",
        extraction(full_name="Mario López", language_words=["Hola", "soy"], language="es"),
    ),
    ("Sí", extraction(has_valid_license=True)),
    *HAPPY_PATH[2:],
]
# The texts are those of docs/diseno/personalidad-agente.md, «Textos de los botones».
# The buttons after each message of the happy path: license, zone (none), confirm the zone,
# availability, shift, experience (none), start date (none), summary, and none at the end.
ENGLISH_BUTTONS = [
    ["Yes", "No"],
    [],
    ["Yes", "No"],
    ["Full-time", "Part-time", "Weekends only"],
    ["Morning", "Afternoon", "Evening", "Flexible"],
    [],
    [],
    ["Yes, all good", "I need to change something"],
    [],
]
SPANISH_BUTTONS = [
    ["Sí", "No"],
    [],
    ["Sí", "No"],
    ["Tiempo completo", "Medio tiempo", "Solo fines de semana"],
    ["Mañana", "Tarde", "Noche", "Flexible"],
    [],
    [],
    ["Sí, todo bien", "Quiero cambiar algo"],
    [],
]


def buttons_along(path: list[tuple[str, dict[str, Any]]], *then: dict[str, Any]) -> list[list[str]]:
    """The buttons of every reply along the path, then of one more message per `then`."""
    client = server(FakeExtractor(*(e for _, e in path), *then))
    conversation_id = start(client)
    texts = [text for text, _ in path] + ["…"] * len(then)
    return [
        send(client, conversation_id, number, text).json()["quick_replies"]
        for number, text in enumerate(texts, start=1)
    ]


def test_the_greeting_has_no_buttons() -> None:
    client = server(FakeExtractor())

    assert client.post("/conversations").json()["quick_replies"] == []


def test_each_step_of_the_happy_path_has_its_buttons_in_english() -> None:
    assert buttons_along(HAPPY_PATH) == ENGLISH_BUTTONS


def test_each_step_of_the_happy_path_has_its_buttons_in_spanish() -> None:
    assert buttons_along(SPANISH_PATH) == SPANISH_BUTTONS


def test_the_buttons_follow_the_language_when_it_changes_midway() -> None:
    path = HAPPY_PATH[:3] + [
        (
            "sí, ahí vivo",
            extraction(confirmation="yes", language_words=["sí", "ahí", "vivo"], language="es"),
        ),
    ]

    assert buttons_along(path)[2:] == [
        ["Yes", "No"],
        ["Tiempo completo", "Medio tiempo", "Solo fines de semana"],
    ]


def test_pressing_a_button_keeps_the_conversation_in_spanish() -> None:
    # The candidate presses «No» to the zone: a word of both languages, so no clear language.
    path = SPANISH_PATH[:3] + [
        ("No", extraction(confirmation="no")),
        ("Coyoacán", extraction(zone_place="Coyoacán", zone_outside_mexico_city=False)),
    ]

    assert buttons_along(path)[-1] == ["Sí", "No"]


def test_confirming_the_no_to_the_license_has_its_buttons() -> None:
    no = extraction(has_valid_license=False, language_words=["no"], language="en")
    no_es = extraction(has_valid_license=False, language_words=["no", "tengo"], language="es")

    assert buttons_along(HAPPY_PATH[:1], no)[-1] == ["I don't have one", "I do have one"]
    assert buttons_along(SPANISH_PATH[:1], no_es)[-1] == ["No tengo", "Sí tengo"]


def test_confirming_the_withdrawal_has_its_buttons() -> None:
    stop = extraction(wants_to_quit=True, language_words=["stop"], language="en")
    stop_es = extraction(wants_to_quit=True, language_words=["ya", "no", "quiero"], language="es")

    assert buttons_along(HAPPY_PATH[:2], stop)[-1] == ["Yes, leave", "No, continue"]
    assert buttons_along(SPANISH_PATH[:2], stop_es)[-1] == ["Sí, salir", "No, seguir"]


def test_steps_with_a_free_answer_have_no_buttons() -> None:
    # Only the first name: Sazi asks for the last name.
    assert buttons_along([("Mario", extraction(full_name="Mario"))]) == [[]]
    # A place without a zone: Sazi asks for the postal code, and again after an answer without one.
    assert buttons_along(
        HAPPY_PATH[:2], extraction(zone_place="near Viveros"), extraction()
    )[-2:] == [[], []]
    # Experience without the years nor the places: Sazi asks for the details.
    assert buttons_along(HAPPY_PATH[:6], extraction(has_delivery_experience=True))[-1] == []


def test_a_no_to_the_summary_without_saying_what_has_no_buttons() -> None:
    # Sazi asks which detail to change: the summary's buttons would not answer it.
    no = extraction(confirmation="no")

    assert buttons_along(HAPPY_PATH[:8], no)[-1] == []
