"""Saving and listing applications, in a temporary folder."""

from datetime import date, datetime
from pathlib import Path
from typing import Any

from sazi.applications import add_examples_if_empty, list_applications, save_application


def application(application_id: str, created_at: str) -> dict[str, Any]:
    return {
        "application_id": application_id,
        "vacancy_id": "test-vacancy",
        "created_at": created_at,
        "language": "en",
        "full_name": "Mario López",
        "has_valid_license": True,
        "zone": "cdmx-coyoacan",
        "zone_raw": "04100",
        "availability": "full_time",
        "preferred_shift": "evening",
        "has_delivery_experience": True,
        "experience_years": 4,
        "experience_places": ["Rappi", "DiDi Food"],
        "start_date": "2026-12-21",
    }


def test_a_saved_application_is_listed_as_it_was(tmp_path: Path) -> None:
    saved = application("a1", "2026-12-15T19:42:10-06:00")

    save_application(tmp_path, saved)

    assert list_applications(tmp_path) == [saved]


def test_applications_are_listed_from_the_most_recent_to_the_oldest(tmp_path: Path) -> None:
    middle = application("b", "2026-12-15T19:42:10-06:00")
    oldest = application("c", "2026-12-14T08:00:00-06:00")
    newest = application("a", "2026-12-21T09:05:00-06:00")
    for saved in (middle, oldest, newest):
        save_application(tmp_path, saved)

    assert [a["application_id"] for a in list_applications(tmp_path)] == ["a", "b", "c"]


def test_a_folder_that_does_not_exist_has_no_applications(tmp_path: Path) -> None:
    assert list_applications(tmp_path / "applications") == []


def test_an_empty_folder_has_no_applications(tmp_path: Path) -> None:
    assert list_applications(tmp_path) == []


def test_a_damaged_file_is_skipped_and_the_others_are_listed(tmp_path: Path) -> None:
    saved = application("a1", "2026-12-15T19:42:10-06:00")
    save_application(tmp_path, saved)
    (tmp_path / "half-written.json").write_text('{"application_id": "x", "crea', encoding="utf-8")
    (tmp_path / "not-text.json").write_bytes(b"\xff\xfe\x00")
    (tmp_path / "not-an-application.json").write_text("[1, 2]", encoding="utf-8")

    assert list_applications(tmp_path) == [saved]


def test_an_empty_folder_gets_the_examples(tmp_path: Path) -> None:
    examples = tmp_path / "examples"
    example = application("example-1", "2026-12-15T19:42:10-06:00")
    save_application(examples, example)

    add_examples_if_empty(tmp_path / "applications", examples)

    assert list_applications(tmp_path / "applications") == [example]


def test_a_folder_with_applications_gets_no_examples(tmp_path: Path) -> None:
    examples = tmp_path / "examples"
    save_application(examples, application("example-1", "2026-12-15T19:42:10-06:00"))
    real = application("real", "2026-12-21T09:05:00-06:00")
    save_application(tmp_path / "applications", real)

    add_examples_if_empty(tmp_path / "applications", examples)

    assert list_applications(tmp_path / "applications") == [real]


EXAMPLES = Path(__file__).resolve().parents[1] / "data" / "example-applications"
# The allowed values of docs/diseno/campos-solicitud.md.
ZONES = {
    "cdmx-iztapalapa", "cdmx-gustavo-a-madero", "cdmx-alvaro-obregon", "cdmx-tlalpan",
    "cdmx-coyoacan", "out_of_service_area",
}


def test_the_examples_are_valid_applications() -> None:
    files = sorted(EXAMPLES.glob("*.json"))
    examples = list_applications(EXAMPLES)

    assert len(examples) == len(files) > 0
    for a in examples:
        assert list(a) == list(application("x", "x"))
        assert files[0].parent / f"{a['application_id']}.json" in files
        assert a["vacancy_id"] == "grupo-sazon-delivery-driver"
        assert a["language"] in {"en", "es"}
        assert len(a["full_name"].split()) >= 2
        assert a["has_valid_license"] is True
        assert a["zone"] in ZONES and a["zone_raw"]
        assert a["availability"] in {"full_time", "part_time", "weekends_only"}
        assert a["preferred_shift"] in {"morning", "afternoon", "evening", "flexible"}
        if a["has_delivery_experience"]:
            assert a["experience_years"] > 0 and a["experience_places"]
        else:
            assert a["experience_years"] is None and a["experience_places"] is None
        created = datetime.fromisoformat(a["created_at"]).date()
        assert 0 <= (date.fromisoformat(a["start_date"]) - created).days <= 365
