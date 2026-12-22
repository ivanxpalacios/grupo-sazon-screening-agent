"""Start date: computed by the code from the shape of the candidate's phrase and the clock.

The model only says the shape ("immediately", "tomorrow"...); it never receives today's date. For
now only "immediately" and "tomorrow" give a date: the other shapes arrive in a later ticket.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sazi.prompts import Language

MEXICO_CITY = ZoneInfo("America/Mexico_City")


def today_in_mexico_city(now: datetime) -> date:
    """Today's date in Mexico City, never in UTC."""
    return now.astimezone(MEXICO_CITY).date()


def compute_start_date(form: str | None, now: datetime) -> date | None:
    """The start date for the phrase's shape; None if Sazi must ask again."""
    today = today_in_mexico_city(now)
    match form:
        case "immediately":
            return today
        case "tomorrow":
            return today + timedelta(days=1)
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
