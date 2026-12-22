"""Start date: computed by the code from the shape of the candidate's phrase and the clock.

The model only says the shape ("immediately", "in 2 weeks", "next Monday"...); it never receives
today's date. The rules are in docs/diseno/campos-solicitud.md.
"""

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sazi.prompts import Language

MEXICO_CITY = ZoneInfo("America/Mexico_City")


def today_in_mexico_city(now: datetime) -> date:
    """Today's date in Mexico City, never in UTC."""
    return now.astimezone(MEXICO_CITY).date()


@dataclass(frozen=True)
class StartPhrase:
    """The shape of the candidate's answer, as the extraction gives it."""

    form: str | None
    amount: int | None = None
    unit: str | None = None
    weekday: str | None = None
    day: int | None = None
    month: int | None = None


_DAYS_PER_UNIT = {"day": 1, "week": 7, "month": 30}
_WEEKDAY_NUMBERS = {
    name: number
    for number, name in enumerate(
        ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    )
}


_MAX_DAYS_AHEAD = 365


def compute_start_date(phrase: StartPhrase, now: datetime) -> date | None:
    """The start date for the phrase's shape, from today to 365 days later; None if Sazi must ask
    again."""
    today = today_in_mexico_city(now)
    start = _date_for(phrase, today)
    if start is None or not today <= start <= today + timedelta(days=_MAX_DAYS_AHEAD):
        return None
    return start


def _date_for(phrase: StartPhrase, today: date) -> date | None:
    """The date the phrase's shape gives, before checking that it is in range."""
    match phrase.form:
        case "immediately":
            return today
        case "tomorrow":
            return today + timedelta(days=1)
        case "amount" if phrase.amount is not None and phrase.unit in _DAYS_PER_UNIT:
            return today + timedelta(days=phrase.amount * _DAYS_PER_UNIT[phrase.unit])
        case "weekday" if phrase.weekday in _WEEKDAY_NUMBERS:
            # 1 to 7 days ahead: if today is that day, next week's.
            ahead = (_WEEKDAY_NUMBERS[phrase.weekday] - today.weekday() - 1) % 7 + 1
            return today + timedelta(days=ahead)
        case "day_month" if phrase.day is not None and phrase.month is not None:
            # Already passed: it doesn't move to next year, so it is out of range.
            return _this_year(today, phrase.month, phrase.day)
        case "end_of_month":
            last_day = calendar.monthrange(today.year, today.month)[1]
            return today.replace(day=last_day)
        case "month_only" if phrase.month is not None and 1 <= phrase.month <= 12:
            # This month's day 1 already passed; next year's would be almost a year away, so it
            # is not what they meant: Sazi asks again.
            if phrase.month == today.month:
                return None
            year = today.year if phrase.month > today.month else today.year + 1
            return date(year, phrase.month, 1)
    return None


def _this_year(today: date, month: int, day: int) -> date | None:
    """That day this year; None if it doesn't exist (February 29 in 2027, month 13)."""
    try:
        return date(today.year, month, day)
    except ValueError:
        return None


# Own tables, so the result doesn't depend on the system's locale.
_WEEKDAYS: dict[Language, tuple[str, ...]] = {
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    "es": ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"),
}
_MONTHS: dict[Language, tuple[str, ...]] = {
    "en": (
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ),
    "es": (
        "enero", "febrero", "marzo", "abril", "mayo", "junio",
        "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
    ),
}


def format_date(day: date, *, today: date, language: Language) -> str:
    """"Monday, January 4, 2027" / "lunes 4 de enero de 2027"; the year only if it isn't this
    year's."""
    weekday = _WEEKDAYS[language][day.weekday()]
    month = _MONTHS[language][day.month - 1]
    same_year = day.year == today.year
    if language == "en":
        return f"{weekday}, {month} {day.day}" + ("" if same_year else f", {day.year}")
    return f"{weekday} {day.day} de {month}" + ("" if same_year else f" de {day.year}")
