"""Zone catalog (an extract of Correos de México's postal code catalog).

Still empty: zone lookup arrives in a later ticket.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogRow:
    postal_code: str
    colonia: str
    alcaldia: str


@dataclass(frozen=True)
class ZoneCatalog:
    rows: tuple[CatalogRow, ...] = ()
