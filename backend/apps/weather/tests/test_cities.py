from apps.weather.cities import CITIES, DEFAULT_CITY_SLUGS, get_city


def test_get_city_ignora_tildes_mayusculas_y_espacios():
    assert get_city("  BOGOTÁ ").slug == "bogota"
    assert get_city("ciudad de méxico").slug == "ciudad-de-mexico"
    assert get_city("santa-marta").name == "Santa Marta"


def test_get_city_devuelve_none_si_no_esta_en_el_catalogo():
    assert get_city("Atlantis") is None
    assert get_city("") is None
    assert get_city("'; DROP TABLE weather_weatherdata; --") is None


def test_slugs_son_unicos_y_las_ciudades_por_defecto_existen():
    slugs = [city.slug for city in CITIES]
    assert len(slugs) == len(set(slugs))
    assert all(get_city(slug) for slug in DEFAULT_CITY_SLUGS)
