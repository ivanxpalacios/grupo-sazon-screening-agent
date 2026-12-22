"""Zone lookup. For now only by alcaldía name: the postal code catalog arrives in a later ticket."""

import pytest

from sazi.zones import ZoneCatalog, ZoneMatch


@pytest.mark.parametrize(
    ("place", "zone", "alcaldia"),
    [
        ("Coyoacán", "cdmx-coyoacan", "Coyoacán"),
        ("coyoacan", "cdmx-coyoacan", "Coyoacán"),
        ("Gustavo A. Madero", "cdmx-gustavo-a-madero", "Gustavo A. Madero"),
        ("ALVARO OBREGON, CDMX", "cdmx-alvaro-obregon", "Álvaro Obregón"),
        ("Iztapalapa", "cdmx-iztapalapa", "Iztapalapa"),
        ("alcaldía Tlalpan", "cdmx-tlalpan", "Tlalpan"),
    ],
)
def test_an_alcaldia_on_the_list_gives_its_zone(place: str, zone: str, alcaldia: str) -> None:
    assert ZoneCatalog().look_up(place) == ZoneMatch(zone=zone, alcaldia=alcaldia)


@pytest.mark.parametrize(
    ("place", "alcaldia"),
    [
        ("Cuauhtémoc", "Cuauhtémoc"),
        ("benito juarez", "Benito Juárez"),
        ("Magdalena Contreras", "La Magdalena Contreras"),
        ("Cuajimalpa", "Cuajimalpa de Morelos"),
    ],
)
def test_an_alcaldia_off_the_list_is_out_of_the_service_area(place: str, alcaldia: str) -> None:
    assert ZoneCatalog().look_up(place) == ZoneMatch(zone="out_of_service_area", alcaldia=alcaldia)


@pytest.mark.parametrize("place", ["Roma", "CDMX", "near Viveros", "04100", "Coyoacan2"])
def test_anything_that_is_not_an_alcaldia_name_is_not_found(place: str) -> None:
    assert ZoneCatalog().look_up(place) is None
