"""Catálogo de zonas (extracto del catálogo de códigos postales de Correos de México).

Aún vacío: la búsqueda de la zona llega en un ticket posterior.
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
