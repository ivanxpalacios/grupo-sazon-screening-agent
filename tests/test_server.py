"""HTTP tests of the server, with FastAPI's test client, fake model clients and a fixed clock.

They send requests like the chat's and only check the responses.
"""

from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from sazi.interview import Interview
from sazi.models import Message, ModelTimeout
from sazi.server import create_app

from fakes import SAMPLE_CATALOG, FakeExtractor, FakeWriter, extraction
from test_interview import HAPPY_PATH

TODAY = datetime(2027, 1, 13, 10, 0, tzinfo=ZoneInfo("America/Mexico_City"))


def make(extractor: FakeExtractor, writer: FakeWriter | None = None) -> TestClient:
    """A server whose interviews all use the same fake models."""
    writer = writer or FakeWriter()

    def new_interview() -> Interview:
        return Interview(
            extraction=extractor,
            writing=writer,
            zones=SAMPLE_CATALOG,
            clock=lambda: TODAY,
            vacancy_id="test-vacancy",
        )

    return TestClient(create_app(new_interview))


def test_creating_a_conversation_returns_its_id_and_the_greeting() -> None:
    client = make(FakeExtractor())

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


def start(client: TestClient) -> str:
    response = client.post("/conversations")
    assert response.status_code == 200
    conversation_id: str = response.json()["conversation_id"]
    return conversation_id


def test_a_candidate_message_gets_sazis_reply() -> None:
    client = make(FakeExtractor(extraction(full_name="Mario López")))
    conversation_id = start(client)

    response = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"conversation_id": conversation_id, "message_number": 1, "text": "Mario López"},
    )

    assert response.status_code == 200
    assert response.json() == {"message": "[sazi 1]", "quick_replies": [], "end": None}


def send(client: TestClient, conversation_id: str, number: int, text: str) -> dict[str, object]:
    response = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"conversation_id": conversation_id, "message_number": number, "text": text},
    )
    assert response.status_code == 200
    body: dict[str, object] = response.json()
    return body


def test_the_whole_happy_path_ends_with_the_application_created() -> None:
    client = make(FakeExtractor(*(e for _, e in HAPPY_PATH)))
    conversation_id = start(client)

    replies = [
        send(client, conversation_id, number, text)
        for number, (text, _) in enumerate(HAPPY_PATH, start=1)
    ]

    assert all(r["end"] is None for r in replies[:-1])
    assert replies[-1] == {"message": "[sazi 8]", "quick_replies": [], "end": "application_created"}


def test_an_unknown_conversation_is_not_found() -> None:
    client = make(FakeExtractor())

    response = client.post(
        "/conversations/does-not-exist/messages",
        json={"conversation_id": "does-not-exist", "message_number": 1, "text": "hi"},
    )

    assert response.status_code == 404
    assert response.json() == {"error": "conversation_not_found"}


class FailingWriter(FakeWriter):
    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        raise ModelTimeout("the model took too long")


def test_a_model_failure_is_model_failed_and_the_server_keeps_going() -> None:
    client = make(FakeExtractor(extraction(full_name="Mario López")), FailingWriter())
    conversation_id = start(client)

    response = client.post(
        f"/conversations/{conversation_id}/messages",
        json={"conversation_id": conversation_id, "message_number": 1, "text": "Mario López"},
    )

    assert response.status_code == 502
    assert response.json() == {"error": "model_failed"}
    assert client.post("/conversations").status_code == 200
