"""Zone lookup in the postal code catalog (an extract of Correos de México's catalog).

The rules are in docs/diseno/campos-solicitud.md, "Zona".
"""

import csv
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import astuple, dataclass, fields
from pathlib import Path
from typing import Literal

OUT_OF_SERVICE_AREA = "out_of_service_area"

# Source: docs/diseno/campos-solicitud.md, "Lista de zonas (versión 1)".
_SERVICE_ZONES = {
    "Iztapalapa": "cdmx-iztapalapa",
    "Gustavo A. Madero": "cdmx-gustavo-a-madero",
    "Álvaro Obregón": "cdmx-alvaro-obregon",
    "Tlalpan": "cdmx-tlalpan",
    "Coyoacán": "cdmx-coyoacan",
}


# The 16 alcaldías by official name, with the other names people use for them.
_ALCALDIAS: dict[str, tuple[str, ...]] = {
    "Álvaro Obregón": (),
    "Azcapotzalco": (),
    "Benito Juárez": (),
    "Coyoacán": (),
    "Cuajimalpa de Morelos": ("Cuajimalpa",),
    "Cuauhtémoc": (),
    "Gustavo A. Madero": ("GAM",),
    "Iztacalco": (),
    "Iztapalapa": (),
    "La Magdalena Contreras": ("Magdalena Contreras",),
    "Miguel Hidalgo": (),
    "Milpa Alta": (),
    "Tláhuac": (),
    "Tlalpan": (),
    "Venustiano Carranza": (),
    "Xochimilco": (),
}

ZoneQuestion = Literal["ask_postal_code", "ask_postal_code_again", "ask_colonia"]
"""What Sazi asks when the place gives no zone. `ask_postal_code_again`: the candidate gave a
postal code of Mexico City's range that doesn't exist. `ask_colonia`: they only gave the city."""

# Mexico City's postal codes; the range belongs to no other state.
_MEXICO_CITY_POSTAL_CODES = range(1000, 17000)


@dataclass(frozen=True)
class ZoneMatch:
    zone: str
    """A zone code from the list, or `out_of_service_area`."""
    place: str
    """What Sazi confirms: a colonia with its alcaldía ("Del Carmen, Coyoacán"), an alcaldía alone
    ("Coyoacán") or a place outside Mexico City as the candidate wrote it ("Monterrey")."""
    alcaldia_only: bool = False
    """Whether `place` is an alcaldía alone, which Sazi names with the city: "Coyoacán, Mexico City"."""


@dataclass(frozen=True)
class CatalogRow:
    postal_code: str
    colonia: str
    alcaldia: str


@dataclass(frozen=True)
class ZoneCatalog:
    rows: tuple[CatalogRow, ...]

    def look_up(self, place: str, outside_mexico_city: bool) -> ZoneMatch | ZoneQuestion:
        """The zone of the place the candidate wrote, or what Sazi must ask to find it.

        `outside_mexico_city`: the extraction says the place is a city or municipality that is not
        Mexico City."""
        if postal_code := re.search(r"(?<!\d)\d{5}(?!\d)", place):
            return self._by_postal_code(postal_code.group())
        if outside_mexico_city:
            return ZoneMatch(OUT_OF_SERVICE_AREA, place.strip(_EDGE_PUNCTUATION))
        words = _without_city(_without_noise(_simplify(place)))
        if not words:
            return "ask_colonia" if _simplify(place) else "ask_postal_code"
        for alcaldia, names in _ALCALDIA_NAMES.items():
            if words in names:
                return _in_alcaldia(alcaldia)
        found = self._colonias(words)
        alcaldias = {row.alcaldia for row in found}
        if len(alcaldias) == 1:
            return _in_alcaldia(alcaldias.pop(), found)
        if alcaldias:
            return "ask_postal_code"
        return self._by_alcaldia_named_in(words)

    def _colonias(self, words: list[str], alcaldia: str | None = None) -> list[CatalogRow]:
        """The rows whose colonia starts with these words, in any alcaldía or in that one."""
        return [
            row
            for row in self.rows
            if (alcaldia is None or row.alcaldia == alcaldia)
            and _starts_with(_name_words(row.colonia), words)
        ]

    def _by_alcaldia_named_in(self, words: list[str]) -> ZoneMatch | ZoneQuestion:
        """The alcaldía named among other words ("Del Carmen, Coyoacán"), with the colonia if the
        other words name one there; several alcaldías need the postal code."""
        named: dict[str, list[str]] = {}
        for alcaldia, names in _ALCALDIA_NAMES.items():
            for name in names:
                if (rest := _without_span(words, name)) is not None:
                    named[alcaldia] = rest
        with_colonia = {a: self._colonias(rest, a) for a, rest in named.items()}
        with_colonia = {a: rows for a, rows in with_colonia.items() if rows}
        if len(with_colonia) == 1:
            alcaldia, rows = with_colonia.popitem()
            return _in_alcaldia(alcaldia, rows)
        if len(named) == 1:
            return _in_alcaldia(named.popitem()[0])
        return "ask_postal_code"

    def _by_postal_code(self, code: str) -> ZoneMatch | ZoneQuestion:
        """A postal code always gives a single alcaldía."""
        if int(code) not in _MEXICO_CITY_POSTAL_CODES:
            return ZoneMatch(OUT_OF_SERVICE_AREA, code)
        found = [row for row in self.rows if row.postal_code == code]
        if not found:
            return "ask_postal_code_again"
        return _in_alcaldia(found[0].alcaldia, found)


# Where the official file is; the script downloads it from there, the agent never does.
OFFICIAL_PAGE = "https://www.correosdemexico.gob.mx/SSLServicios/ConsultaCP/CodigoPostal_Exportar.aspx"
_COLUMNS = [f.name for f in fields(CatalogRow)]


class CatalogMissing(Exception):
    """There is no local copy of the catalog."""


def load_catalog(path: Path) -> ZoneCatalog:
    """The local copy of the catalog, as `write_catalog` leaves it."""
    if not path.exists():
        raise CatalogMissing(
            f"Falta la copia local del catálogo de códigos postales ({path}). Créala con:\n"
            "  uv run python scripts/update_catalog.py\n"
            "o descarga a mano el archivo de la Ciudad de México en formato TXT desde\n"
            f"  {OFFICIAL_PAGE}\n"
            "y pásaselo al script:\n"
            "  uv run python scripts/update_catalog.py ruta/al/archivo.txt"
        )
    with path.open(encoding="utf-8", newline="") as file:
        return ZoneCatalog(tuple(CatalogRow(**row) for row in csv.DictReader(file)))


def write_catalog(path: Path, rows: Iterable[CatalogRow]) -> None:
    """Writes the local copy: a CSV with a header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(_COLUMNS)
        writer.writerows(astuple(row) for row in rows)


def _in_alcaldia(alcaldia: str, rows: Iterable[CatalogRow] = ()) -> ZoneMatch:
    """The match for an alcaldía, naming the colonia if the rows have exactly one."""
    zone = _SERVICE_ZONES.get(alcaldia, OUT_OF_SERVICE_AREA)
    colonias = {row.colonia for row in rows}
    if len(colonias) == 1:
        return ZoneMatch(zone, f"{colonias.pop()}, {alcaldia}")
    return ZoneMatch(zone, alcaldia, alcaldia_only=True)


def _starts_with(name: list[str], words: list[str]) -> bool:
    """Whether the name starts with these whole words."""
    return bool(words) and name[: len(words)] == words


def _without_span(words: list[str], span: list[str]) -> list[str] | None:
    """The words without the first appearance of `span` as whole words; None if it isn't there."""
    for i in range(len(words) - len(span) + 1):
        if words[i : i + len(span)] == span:
            return words[:i] + words[i + len(span) :]
    return None


_EDGE_PUNCTUATION = " .,;:!?¡¿\"«»“”()"
_ARTICLES = frozenset({"el", "la", "los", "las"})
# Words that may come before the name: "col. Roma", "alcaldía Tlalpan".
_LEADING_WORDS = frozenset({"col", "colonia", "alcaldia", "delegacion"})
# The city, which may come after the name ("Roma, CDMX"). A bare "México" only counts when it is
# all there is, because some colonias end in it ("Granjas México").
_CITY_NAMES = (["ciudad", "de", "mexico"], ["mexico", "city"], ["cdmx"], ["df"], ["d", "f"])


def _name_words(name: str) -> list[str]:
    """The words that count in a name: no articles."""
    return [w for w in _simplify(name) if w not in _ARTICLES]


def _without_noise(words: list[str]) -> list[str]:
    """What the candidate wrote, without articles or a leading "col.", "colonia", "alcaldía"..."""
    words = [w for w in words if w not in _ARTICLES]
    while words and words[0] in _LEADING_WORDS:
        words = words[1:]
    return words


def _without_city(words: list[str]) -> list[str]:
    """The words without the city at the end; nothing if the city is all there is."""
    if words == ["mexico"]:
        return []
    ended = True
    while ended:
        ended = False
        for city in _CITY_NAMES:
            if words[-len(city) :] == city:
                words, ended = words[: -len(city)], True
    return words


def _simplify(text: str) -> list[str]:
    """Lowercase words without accents or punctuation."""
    without_accents = "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )
    return re.findall(r"[^\W_]+", without_accents.casefold())


# Each alcaldía's names as the lookup compares them.
_ALCALDIA_NAMES = {
    alcaldia: [_name_words(name) for name in (alcaldia, *other_names)]
    for alcaldia, other_names in _ALCALDIAS.items()
}
