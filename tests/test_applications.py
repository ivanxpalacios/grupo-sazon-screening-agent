"""Saving and listing applications, in a temporary folder."""

from pathlib import Path
from typing import Any

from sazi.applications import list_applications, save_application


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
