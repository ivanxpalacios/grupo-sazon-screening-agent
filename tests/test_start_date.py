"""Start date: the code computes it from the shape of the candidate's phrase and the clock."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from sazi.prompts import Language
from sazi.start_date import StartPhrase, compute_start_date, format_date

MEXICO_CITY = ZoneInfo("America/Mexico_City")


def at(year: int, month: int, day: int, hour: int = 10, minute: int = 0) -> datetime:
    """That moment in Mexico City."""
    return datetime(year, month, day, hour, minute, tzinfo=MEXICO_CITY)


# Wednesday, January 13, 2027: the cases' default today.
WEDNESDAY = at(2027, 1, 13)


def test_immediately_is_today() -> None:
    assert compute_start_date(StartPhrase("immediately"), WEDNESDAY) == date(2027, 1, 13)


def test_tomorrow_is_today_plus_one_day_even_across_the_year() -> None:
    assert compute_start_date(StartPhrase("tomorrow"), at(2026, 12, 31)) == date(2027, 1, 1)


@pytest.mark.parametrize(
    ("amount", "unit", "expected"),
    [
        (10, "day", date(2027, 1, 23)),
        (2, "week", date(2027, 1, 27)),
        (1, "month", date(2027, 2, 12)),
    ],
)
def test_an_amount_adds_days_with_weeks_of_7_and_months_of_30(
    amount: int, unit: str, expected: date
) -> None:
    phrase = StartPhrase("amount", amount=amount, unit=unit)

    assert compute_start_date(phrase, WEDNESDAY) == expected


@pytest.mark.parametrize(
    ("now", "weekday", "expected"),
    [
        (WEDNESDAY, "monday", date(2027, 1, 18)),
        (WEDNESDAY, "friday", date(2027, 1, 15)),
        # On a Monday, "Monday" is next week's.
        (at(2027, 1, 11), "monday", date(2027, 1, 18)),
        (at(2027, 1, 11), "tuesday", date(2027, 1, 12)),
        # On a Sunday, "Monday" is tomorrow and "Sunday" is a week later.
        (at(2027, 1, 17), "monday", date(2027, 1, 18)),
        (at(2027, 1, 17), "sunday", date(2027, 1, 24)),
    ],
)
def test_a_weekday_is_the_next_one_after_today(now: datetime, weekday: str, expected: date) -> None:
    assert compute_start_date(StartPhrase("weekday", weekday=weekday), now) == expected


@pytest.mark.parametrize(
    ("now", "day", "month", "expected"),
    [
        (WEDNESDAY, 4, 2, date(2027, 2, 4)),
        (WEDNESDAY, 13, 1, date(2027, 1, 13)),
        (WEDNESDAY, 31, 12, date(2027, 12, 31)),
        # A day and month already passed doesn't move to next year: Sazi asks again.
        (WEDNESDAY, 10, 1, None),
        (at(2026, 12, 28), 4, 1, None),
        # A day that doesn't exist this year.
        (WEDNESDAY, 29, 2, None),
        (WEDNESDAY, 31, 4, None),
        (WEDNESDAY, 4, 13, None),
    ],
)
def test_a_day_and_month_is_that_day_this_year(
    now: datetime, day: int, month: int, expected: date | None
) -> None:
    assert compute_start_date(StartPhrase("day_month", day=day, month=month), now) == expected


def test_a_day_and_month_in_a_leap_year() -> None:
    assert compute_start_date(StartPhrase("day_month", day=29, month=2), at(2028, 2, 28)) == date(
        2028, 2, 29
    )


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (at(2027, 1, 4), date(2027, 1, 31)),
        (at(2027, 1, 25), date(2027, 1, 31)),
        (at(2027, 1, 31), date(2027, 1, 31)),
        (at(2028, 2, 28), date(2028, 2, 29)),
        (at(2027, 4, 10), date(2027, 4, 30)),
    ],
)
def test_end_of_month_is_the_last_day_of_this_month(now: datetime, expected: date) -> None:
    assert compute_start_date(StartPhrase("end_of_month"), now) == expected


@pytest.mark.parametrize(
    ("now", "month", "expected"),
    [
        (WEDNESDAY, 2, date(2027, 2, 1)),
        (WEDNESDAY, 12, date(2027, 12, 1)),
        (at(2026, 12, 18), 1, date(2027, 1, 1)),
        # This month's day 1 already passed and next year's is too far from what they meant: Sazi
        # asks again (decided in #24).
        (WEDNESDAY, 1, None),
        (WEDNESDAY, 13, None),
    ],
)
def test_only_the_month_is_day_1_of_the_next_month_with_that_name(
    now: datetime, month: int, expected: date | None
) -> None:
    assert compute_start_date(StartPhrase("month_only", month=month), now) == expected


@pytest.mark.parametrize(
    "phrase",
    [
        StartPhrase("none"),
        StartPhrase(None),
        # A shape without the fields it uses.
        StartPhrase("amount", amount=2),
        StartPhrase("amount", unit="week"),
        StartPhrase("weekday"),
        StartPhrase("day_month", day=4),
        StartPhrase("month_only"),
        StartPhrase("something_else"),
    ],
)
def test_a_shape_without_a_date_gives_none(phrase: StartPhrase) -> None:
    assert compute_start_date(phrase, WEDNESDAY) is None


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        (StartPhrase("amount", amount=365, unit="day"), date(2028, 1, 13)),
        (StartPhrase("amount", amount=366, unit="day"), None),
        (StartPhrase("amount", amount=52, unit="week"), date(2028, 1, 12)),
        (StartPhrase("amount", amount=53, unit="week"), None),
        (StartPhrase("amount", amount=12, unit="month"), date(2028, 1, 8)),
        (StartPhrase("amount", amount=13, unit="month"), None),
        (StartPhrase("amount", amount=0, unit="day"), date(2027, 1, 13)),
        (StartPhrase("amount", amount=-3, unit="day"), None),
    ],
)
def test_a_date_is_valid_from_today_to_365_days_later(
    phrase: StartPhrase, expected: date | None
) -> None:
    assert compute_start_date(phrase, WEDNESDAY) == expected


@pytest.mark.parametrize(
    ("now", "phrase", "expected"),
    [
        # 23:30 on December 31 in Mexico City is already January 1 in UTC.
        (datetime(2027, 1, 1, 5, 30, tzinfo=timezone.utc), StartPhrase("immediately"), date(2026, 12, 31)),
        (at(2026, 12, 31, 23, 30), StartPhrase("immediately"), date(2026, 12, 31)),
        (at(2026, 12, 31, 23, 30), StartPhrase("tomorrow"), date(2027, 1, 1)),
        (at(2026, 12, 31, 23, 30), StartPhrase("end_of_month"), date(2026, 12, 31)),
        (at(2026, 12, 31, 23, 30), StartPhrase("day_month", day=31, month=12), date(2026, 12, 31)),
        # A week that crosses the year.
        (at(2026, 12, 28), StartPhrase("amount", amount=1, unit="week"), date(2027, 1, 4)),
        # January 31: a month of 30 days, not "February 31".
        (at(2027, 1, 31), StartPhrase("amount", amount=1, unit="month"), date(2027, 3, 2)),
        (at(2027, 1, 31), StartPhrase("tomorrow"), date(2027, 2, 1)),
        # February 28, 2028: a leap year.
        (at(2028, 2, 28), StartPhrase("tomorrow"), date(2028, 2, 29)),
        (at(2028, 2, 28), StartPhrase("amount", amount=1, unit="week"), date(2028, 3, 6)),
        # The eve of a long weekend (Friday, January 29, 2027; Monday, February 1, is a holiday):
        # holidays don't change the date.
        (at(2027, 1, 29), StartPhrase("tomorrow"), date(2027, 1, 30)),
        (at(2027, 1, 29), StartPhrase("weekday", weekday="monday"), date(2027, 2, 1)),
        # Mexican expressions arrive as an amount: "de hoy en ocho" and "en quince días".
        (WEDNESDAY, StartPhrase("amount", amount=1, unit="week"), date(2027, 1, 20)),
        (WEDNESDAY, StartPhrase("amount", amount=2, unit="week"), date(2027, 1, 27)),
    ],
)
def test_difficult_dates(now: datetime, phrase: StartPhrase, expected: date) -> None:
    assert compute_start_date(phrase, now) == expected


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
