"""HTTP server for the web chat: keeps one Interview in memory per conversation.

The message shapes are the contract with the chat in web/src/sazi.ts (spec #49, «Forma de los
mensajes entre el chat y Python»).
"""

import uuid
from collections.abc import Callable
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from sazi.interview import End, Interview
from sazi.models import ModelError

ErrorKind = Literal["model_failed", "busy", "conversation_not_found", "message_out_of_order"]


class SaziReply(BaseModel):
    message: str
    quick_replies: list[str]
    """Always empty for now: quick replies come with #52."""
    end: End | None


class StartReply(SaziReply):
    conversation_id: str


class CandidateMessage(BaseModel):
    conversation_id: str
    message_number: int
    """1, 2, 3… counted by the chat. Not used yet: retries come with #54."""
    text: str


class ErrorReply(BaseModel):
    error: ErrorKind


class _Failed(Exception):
    """Ends a request with an HTTP status and an ErrorReply body."""

    def __init__(self, status: int, kind: ErrorKind) -> None:
        self.status, self.kind = status, kind


def create_app(new_interview: Callable[[], Interview]) -> FastAPI:
    """The app; `new_interview` makes the Interview of each new conversation."""
    app = FastAPI(title="Sazi")
    # Lost when the server restarts: acceptable for the demo.
    conversations: dict[str, Interview] = {}

    @app.exception_handler(_Failed)
    def failed(request: Request, e: _Failed) -> JSONResponse:
        return JSONResponse(status_code=e.status, content=ErrorReply(error=e.kind).model_dump())

    @app.post("/conversations")
    def start() -> StartReply:
        conversation_id = str(uuid.uuid4())
        interview = conversations[conversation_id] = new_interview()
        greeting = interview.start()
        return StartReply(
            conversation_id=conversation_id, message=greeting.message, quick_replies=[], end=None
        )

    # A plain `def`: FastAPI runs it in a worker thread, so a slow model call doesn't block
    # other conversations.
    @app.post(
        "/conversations/{conversation_id}/messages",
        responses={404: {"model": ErrorReply}, 502: {"model": ErrorReply}},
    )
    def respond(conversation_id: str, message: CandidateMessage) -> SaziReply:
        interview = conversations.get(conversation_id)
        if interview is None:
            raise _Failed(404, "conversation_not_found")
        try:
            reply = interview.respond(message.text)
        except ModelError as e:
            raise _Failed(502, "model_failed") from e
        return SaziReply(message=reply.message, quick_replies=[], end=reply.end)

    return app
