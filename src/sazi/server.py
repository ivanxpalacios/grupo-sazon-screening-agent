"""HTTP server for the web chat: keeps one Interview in memory per conversation.

The message shapes are the contract with the chat in web/src/sazi.ts (spec #49, «Forma de los
mensajes entre el chat y Python»).
"""

import logging
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from sazi.applications import list_applications, save_application
from sazi.interview import End, Interview

logger = logging.getLogger(__name__)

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
    """1, 2, 3… counted by the chat. «Try again» sends the same number and text again."""
    text: str


class ErrorReply(BaseModel):
    error: ErrorKind


class _ErrorResponse(Exception):
    """Ends a request with an HTTP status and an ErrorReply body."""

    def __init__(self, status: int, kind: ErrorKind) -> None:
        self.status, self.kind = status, kind


@dataclass
class _Conversation:
    """One Interview and what decides what to do with each message number."""

    interview: Interview
    answered: int = 0
    """The last message number answered; 0 before the first."""
    last_reply: SaziReply | None = None
    """The reply to message `answered`, sent again if that number comes again."""
    processing: bool = False
    """True while message `answered + 1` is with the models."""
    lock: threading.Lock = field(default_factory=threading.Lock)
    """Guards the fields above: requests run in worker threads."""

    def claim(self, number: int) -> SaziReply | None:
        """The saved reply if `number` was already answered; otherwise takes `number` for
        processing, or raises busy or message_out_of_order."""
        with self.lock:
            last = self.last_reply
            if number == self.answered and last is not None:
                return last
            if self.processing and number == self.answered + 1:
                raise _ErrorResponse(409, "busy")
            # After the end no message is expected any more.
            if number != self.answered + 1 or (last is not None and last.end is not None):
                raise _ErrorResponse(409, "message_out_of_order")
            self.processing = True
            return None

    def settle(self, number: int, reply: SaziReply | None) -> None:
        """Ends the processing of `number`: answered with `reply`, or failed if None."""
        with self.lock:
            self.processing = False
            if reply is not None:
                self.answered, self.last_reply = number, reply


def create_app(new_interview: Callable[[], Interview], applications: Path) -> FastAPI:
    """The app; `new_interview` makes the Interview of each new conversation, and each application
    created is saved in the folder `applications`."""
    app = FastAPI(title="Sazi")
    # Lost when the server restarts: acceptable for the demo.
    conversations: dict[str, _Conversation] = {}

    @app.exception_handler(_ErrorResponse)
    def error_response(request: Request, e: _ErrorResponse) -> JSONResponse:
        return JSONResponse(status_code=e.status, content=ErrorReply(error=e.kind).model_dump())

    @app.post("/conversations")
    def start() -> StartReply:
        conversation_id = str(uuid.uuid4())
        interview = new_interview()
        conversations[conversation_id] = _Conversation(interview)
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
        conversation = conversations.get(conversation_id)
        if conversation is None:
            raise _ErrorResponse(404, "conversation_not_found")
        number = message.message_number
        saved = conversation.claim(number)
        if saved is not None:
            return saved
        try:
            reply = conversation.interview.respond(message.text)
        except Exception as e:
            # Any failure, the model's or a step the interview can't handle, leaves the
            # interview as it was (#56): the same number can be sent again.
            logger.exception("Conversation %s, message %d failed.", conversation_id, number)
            conversation.settle(number, None)
            raise _ErrorResponse(502, "model_failed") from e
        if reply.application is not None:
            try:
                save_application(applications, reply.application)
            except OSError:
                # The interview has already ended: the candidate still gets the closing message.
                logger.exception(
                    "Conversation %s: the application could not be saved: %s",
                    conversation_id, reply.application,
                )
        sazi_reply = SaziReply(
            message=reply.message, quick_replies=conversation.interview.quick_replies, end=reply.end
        )
        conversation.settle(number, sazi_reply)
        return sazi_reply

    @app.get("/applications")
    def applications_list() -> list[dict[str, Any]]:
        """The saved applications, the most recent first, as they are in their JSON (#74)."""
        return list_applications(applications)

    return app
