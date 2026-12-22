"""Start date: the code computes it from the shape of the candidate's phrase and the clock.

For now only "immediately" and "tomorrow": the other shapes arrive in a later ticket.
"""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from sazi.prompts import Language
from sazi.start_date import compute_start_date, format_date

MEXICO_CITY = ZoneInfo("America/Mexico_City")


def test_immediately_is_today() -> None:
    now = datetime(2027, 1, 13, 10, 0, tzinfo=MEXICO_CITY)

    assert compute_start_date("immediately", now) == date(2027, 1, 13)


def test_tomorrow_is_today_plus_one_day_even_across_the_year() -> None:
    now = datetime(2026, 12, 31, 10, 0, tzinfo=MEXICO_CITY)

    assert compute_start_date("tomorrow", now) == date(2027, 1, 1)


def test_today_is_the_day_in_mexico_city_never_in_utc() -> None:
    # 23:30 on December 31 in Mexico City is already January 1 in UTC.
    now = datetime(2027, 1, 1, 5, 30, tzinfo=timezone.utc)

    assert compute_start_date("immediately", now) == date(2026, 12, 31)


@pytest.mark.parametrize("form", ["none", None, "weekday"])
def test_a_shape_without_a_date_gives_none(form: str | None) -> None:
    now = datetime(2027, 1, 13, 10, 0, tzinfo=MEXICO_CITY)

    assert compute_start_date(form, now) is None


@pytest.mark.parametrize(
    ("day", "language", "written"),
    [
        (date(2026, 12, 21), "en", "Monday, December 21"),
        (date(2026, 12, 21), "es", "lunes 21 de diciembre"),
        (date(2027, 1, 4), "en", "Monday, January 4, 2027"),
        (date(2027, 1, 4), "es", "lunes 4 de enero de 2027"),
        (date(2026, 9, 6), "es", "domingo 6 de septiembre"),
    ],
)
def test_a_date_is_written_with_weekday_day_and_month_and_the_year_only_if_not_this_year(
    day: date, language: Language, written: str
) -> None:
    assert format_date(day, today=date(2026, 12, 18), language=language) == written
