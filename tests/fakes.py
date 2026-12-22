"""Fake model clients shared by the tests."""

import json
from typing import Any

from sazi.models import Message, StageConfig


def _stage(temperature: float) -> StageConfig:
    return StageConfig("fake", "fake-model", temperature, 100, 1, "0", False, 2048)


def extraction(**fields: Any) -> dict[str, Any]:
    """A full extraction JSON: anything not given is null (or false for the signals)."""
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
    """Returns pre-written extraction JSON, in order."""

    def __init__(self, *outputs: dict[str, Any]) -> None:
        self.stage = _stage(0)
        self._outputs = list(outputs)
        self.calls: list[tuple[list[Message], dict[str, Any] | None]] = []

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        self.calls.append((messages, schema))
        return json.dumps(self._outputs.pop(0))


class FakeWriter:
    """Returns a recognizable text and keeps what it received."""

    def __init__(self) -> None:
        self.stage = _stage(0.7)
        self.calls: list[list[Message]] = []

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        self.calls.append(messages)
        return f"[sazi {len(self.calls)}]"

    @property
    def last_instruction(self) -> str:
        """The system message the code puts last, with the step."""
        last = self.calls[-1][-1]
        assert last["role"] == "system"
        return last["content"]
