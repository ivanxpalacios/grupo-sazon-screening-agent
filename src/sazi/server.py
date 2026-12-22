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
    """The buttons' texts, in the conversation's language; [] if none."""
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


class _ErrorResponse(Exception):
    """Ends a request with an HTTP status and an ErrorReply body."""

    def __init__(self, status: int, kind: ErrorKind) -> None:
        self.status, self.kind = status, kind


def create_app(new_interview: Callable[[], Interview]) -> FastAPI:
    """The app; `new_interview` makes the Interview of each new conversation."""
    app = FastAPI(title="Sazi")
    # Lost when the server restarts: acceptable for the demo.
    conversations: dict[str, Interview] = {}
    # Conversations that already ended: no message is expected any more.
    ended: set[str] = set()

    @app.exception_handler(_ErrorResponse)
    def error_response(request: Request, e: _ErrorResponse) -> JSONResponse:
        return JSONResponse(status_code=e.status, content=ErrorReply(error=e.kind).model_dump())

    @app.post("/conversations")
    def start() -> StartReply:
        conversation_id = str(uuid.uuid4())
        interview = conversations[conversation_id] = new_interview()
        greeting = interview.start()
        return StartReply(
            conversation_id=conversation_id,
            message=greeting.message,
            quick_replies=interview.quick_replies,
            end=None,
        )

    # A plain `def`: FastAPI runs it in a worker thread, so a slow model call doesn't block
    # other conversations.
    @app.post(
        "/conversations/{conversation_id}/messages",
        responses={code: {"model": ErrorReply} for code in (404, 409, 502)},
    )
    def respond(conversation_id: str, message: CandidateMessage) -> SaziReply:
        interview = conversations.get(conversation_id)
        if interview is None:
            raise _ErrorResponse(404, "conversation_not_found")
        if conversation_id in ended:
            raise _ErrorResponse(409, "message_out_of_order")
        try:
            reply = interview.respond(message.text)
        except ModelError as e:
            raise _ErrorResponse(502, "model_failed") from e
        if reply.end is not None:
            ended.add(conversation_id)
        return SaziReply(
            message=reply.message, quick_replies=interview.quick_replies, end=reply.end
        )

    return app
