"""Fake model clients shared by the tests."""

import json
from typing import Any

from sazi.models import Message, ModelTimeout, StageConfig
from sazi.zones import CatalogRow, ZoneCatalog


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


def _fail_if_asked(fake: "FakeExtractor | FakeWriter") -> None:
    if fake.fail_next:
        fake.fail_next = False
        raise ModelTimeout("the fake model failed on purpose")


class FakeExtractor:
    """Returns pre-written extraction JSON, in order."""

    def __init__(self, *outputs: dict[str, Any]) -> None:
        self.stage = _stage(0)
        self._outputs = list(outputs)
        self.calls: list[tuple[list[Message], dict[str, Any] | None]] = []
        self.fail_next = False
        """True: the next call fails like a model that took too long, without using an output."""

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        _fail_if_asked(self)
        self.calls.append((messages, schema))
        return json.dumps(self._outputs.pop(0))


class FakeWriter:
    """Returns a recognizable text and keeps what it received."""

    def __init__(self) -> None:
        self.stage = _stage(0.7)
        self.calls: list[list[Message]] = []
        self.fail_next = False
        """True: the next call fails like a model that took too long, and is not kept."""

    def complete(self, messages: list[Message], schema: dict[str, Any] | None = None) -> str:
        _fail_if_asked(self)
        self.calls.append(messages)
        return f"[sazi {len(self.calls)}]"

    @property
    def last_instruction(self) -> str:
        """The system message the code puts last, with the step."""
        last = self.calls[-1][-1]
        assert last["role"] == "system"
        return last["content"]


# A small extract of the real catalog (postal code, colonia, alcaldía), enough for the tests.
SAMPLE_CATALOG = ZoneCatalog(
    tuple(
        CatalogRow(*line.split("|"))
        for line in """\
01109|La Conchita|Álvaro Obregón
03020|Narvarte Poniente|Benito Juárez
03023|Narvarte Oriente|Benito Juárez
03540|Del Carmen|Benito Juárez
04100|Del Carmen|Coyoacán
06500|Cuauhtémoc|Cuauhtémoc
06700|Roma Norte|Cuauhtémoc
06760|Roma Sur|Cuauhtémoc
07100|San Miguel|Gustavo A. Madero
07199|Del Carmen|Gustavo A. Madero
08650|San Miguel|Iztacalco
09360|San Miguel|Iztapalapa
10020|Cuauhtémoc|La Magdalena Contreras
12110|La Conchita|Milpa Alta
13360|La Conchita Zapotitlán|Tláhuac
14000|Tlalpan Centro|Tlalpan
14000|Tlalpan|Tlalpan
14250|Miguel Hidalgo|Tlalpan
14250|Miguel Hidalgo 2A Sección|Tlalpan
16720|Del Carmen|Xochimilco""".splitlines()
    )
)
