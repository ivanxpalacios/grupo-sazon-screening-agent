"""Zone lookup in a small sample of the postal code catalog."""

from pathlib import Path

import pytest

from sazi.zones import CatalogMissing, ZoneMatch, load_catalog, write_catalog

from fakes import SAMPLE_CATALOG


def look_up(place: str, outside_mexico_city: bool = False) -> object:
    return SAMPLE_CATALOG.look_up(place, outside_mexico_city)


def test_a_colonia_in_a_single_alcaldia_gives_that_zone_and_names_the_colonia() -> None:
    assert look_up("Narvarte Poniente") == ZoneMatch("out_of_service_area", "Narvarte Poniente, Benito Juárez")


def test_a_colonia_matches_every_official_name_that_starts_with_it() -> None:
    # Roma Norte and Roma Sur, both in Cuauhtémoc: Sazi names only the alcaldía.
    assert look_up("Roma") == ZoneMatch("out_of_service_area", "Cuauhtémoc", alcaldia_only=True)


def test_the_start_must_be_whole_words() -> None:
    assert look_up("Narvar") == "ask_postal_code"


@pytest.mark.parametrize(
    "place", ["la conchita zapotitlan", "LA CONCHITA ZAPOTITLÁN", "Conchita Zapotitlán", "col. La Conchita Zapotitlán", "Colonia Conchita Zapotitlán"]
)
def test_case_accents_articles_and_the_colonia_abbreviation_do_not_matter(place: str) -> None:
    assert look_up(place) == ZoneMatch("out_of_service_area", "La Conchita Zapotitlán, Tláhuac")


def test_a_typo_is_not_tolerated() -> None:
    assert look_up("Narvate Poniente") == "ask_postal_code"


def test_a_name_in_several_alcaldias_asks_for_the_postal_code() -> None:
    assert look_up("Del Carmen") == "ask_postal_code"
    assert look_up("la Conchita") == "ask_postal_code"


def test_a_postal_code_with_one_colonia_names_the_colonia() -> None:
    assert look_up("04100") == ZoneMatch("cdmx-coyoacan", "Del Carmen, Coyoacán")


def test_a_postal_code_with_several_colonias_names_only_the_alcaldia() -> None:
    assert look_up("CP 14000") == ZoneMatch("cdmx-tlalpan", "Tlalpan", alcaldia_only=True)


@pytest.mark.parametrize("code", ["00999", "17000", "64000"])
def test_a_postal_code_outside_mexico_citys_range_is_out_of_the_service_area(code: str) -> None:
    assert look_up(code) == ZoneMatch("out_of_service_area", code)


def test_a_postal_code_in_range_that_does_not_exist_asks_for_it_again() -> None:
    assert look_up("04999") == "ask_postal_code_again"


@pytest.mark.parametrize(
    ("place", "zone", "alcaldia"),
    [
        ("Coyoacán", "cdmx-coyoacan", "Coyoacán"),
        ("Gustavo A. Madero", "cdmx-gustavo-a-madero", "Gustavo A. Madero"),
        ("GAM", "cdmx-gustavo-a-madero", "Gustavo A. Madero"),
        ("ALVARO OBREGON, CDMX", "cdmx-alvaro-obregon", "Álvaro Obregón"),
        ("alcaldía Tlalpan", "cdmx-tlalpan", "Tlalpan"),
        ("Iztapalapa, Ciudad de México", "cdmx-iztapalapa", "Iztapalapa"),
        ("Coyoacán, Mexico City", "cdmx-coyoacan", "Coyoacán"),
    ],
)
def test_an_alcaldia_on_the_list_gives_its_zone(place: str, zone: str, alcaldia: str) -> None:
    assert look_up(place) == ZoneMatch(zone, alcaldia, alcaldia_only=True)


@pytest.mark.parametrize(
    ("place", "alcaldia"),
    [
        # Also names of colonias in other alcaldías: the alcaldía comes first.
        ("Cuauhtémoc", "Cuauhtémoc"),
        ("benito juarez", "Benito Juárez"),
        ("Miguel Hidalgo", "Miguel Hidalgo"),
        ("Magdalena Contreras", "La Magdalena Contreras"),
        ("delegación Cuajimalpa", "Cuajimalpa de Morelos"),
    ],
)
def test_an_alcaldia_off_the_list_is_out_of_the_service_area(place: str, alcaldia: str) -> None:
    assert look_up(place) == ZoneMatch("out_of_service_area", alcaldia, alcaldia_only=True)


def test_a_colonia_with_its_alcaldia_names_the_colonia_in_that_alcaldia() -> None:
    assert look_up("Del Carmen, Coyoacán") == ZoneMatch("cdmx-coyoacan", "Del Carmen, Coyoacán")
    assert look_up("Colonia Miguel Hidalgo, Tlalpan") == ZoneMatch(
        "cdmx-tlalpan", "Tlalpan", alcaldia_only=True
    )


def test_a_place_and_an_alcaldia_that_dont_match_give_the_alcaldia() -> None:
    assert look_up("Viveros, Coyoacán") == ZoneMatch("cdmx-coyoacan", "Coyoacán", alcaldia_only=True)


def test_several_alcaldias_ask_for_the_postal_code() -> None:
    assert look_up("between Coyoacán and Tlalpan") == "ask_postal_code"


@pytest.mark.parametrize("place", ["CDMX", "Ciudad de México", "Mexico City", "D.F.", "la CDMX"])
def test_only_the_city_asks_for_the_colonia(place: str) -> None:
    assert look_up(place) == "ask_colonia"


def test_a_place_outside_mexico_city_is_out_of_the_service_area_as_written() -> None:
    assert look_up("Monterrey", outside_mexico_city=True) == ZoneMatch("out_of_service_area", "Monterrey")
    # Even if a colonia of Mexico City has the same name.
    assert look_up("Roma, Monterrey", outside_mexico_city=True) == ZoneMatch(
        "out_of_service_area", "Roma, Monterrey"
    )


def test_a_postal_code_counts_more_than_the_outside_mark() -> None:
    assert look_up("04100", outside_mexico_city=True) == ZoneMatch("cdmx-coyoacan", "Del Carmen, Coyoacán")


@pytest.mark.parametrize("place", ["near Viveros", "por el metro", "Ecatepec"])
def test_a_landmark_or_a_place_not_in_the_catalog_asks_for_the_postal_code(place: str) -> None:
    assert look_up(place) == "ask_postal_code"


def test_the_catalog_is_read_from_its_local_copy(tmp_path: Path) -> None:
    path = tmp_path / "catalog.csv"
    write_catalog(path, SAMPLE_CATALOG.rows)

    assert load_catalog(path) == SAMPLE_CATALOG


def test_without_the_local_copy_the_error_explains_how_to_get_it(tmp_path: Path) -> None:
    with pytest.raises(CatalogMissing) as error:
        load_catalog(tmp_path / "catalog.csv")

    message = str(error.value)
    assert "scripts/update_catalog.py" in message
    assert "correosdemexico.gob.mx" in message
