"""Zone lookup.

For now it only recognizes the 16 alcaldías of Mexico City by name. The postal code catalog
(an extract of Correos de México's catalog) arrives in a later ticket.
"""

import re
import unicodedata
from dataclasses import dataclass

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
    "Gustavo A. Madero": (),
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


@dataclass(frozen=True)
class ZoneMatch:
    zone: str
    """A zone code from the list, or `out_of_service_area`."""
    alcaldia: str
    """The alcaldía's official name, for Sazi to confirm."""


@dataclass(frozen=True)
class CatalogRow:
    postal_code: str
    colonia: str
    alcaldia: str


@dataclass(frozen=True)
class ZoneCatalog:
    rows: tuple[CatalogRow, ...] = ()

    def look_up(self, place: str) -> ZoneMatch | None:
        """The alcaldía whose name appears as whole words in `place`; None if none or several do."""
        words = f" {_simplify(place)} "
        found = [
            alcaldia
            for alcaldia, other_names in _ALCALDIAS.items()
            if any(f" {_simplify(name)} " in words for name in (alcaldia, *other_names))
        ]
        if len(found) != 1:
            return None
        return ZoneMatch(_SERVICE_ZONES.get(found[0], OUT_OF_SERVICE_AREA), found[0])


def _simplify(text: str) -> str:
    """Lowercase words without accents or punctuation, separated by one space."""
    without_accents = "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )
    return " ".join(re.findall(r"[^\W_]+", without_accents.casefold()))
