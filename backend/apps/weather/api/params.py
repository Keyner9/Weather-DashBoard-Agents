"""Validación de parámetros de la URL."""
from apps.weather.cities import CITIES, DEFAULT_CITY_SLUGS, City, get_city

from .errors import InvalidParam

MAX_COMPARED_CITIES = 5
MAX_HOURS = 168  # una semana


def _valid_slugs() -> str:
    return ", ".join(city.slug for city in CITIES)


def parse_city(value: str) -> City:
    city = get_city(value)
    if city is None:
        raise InvalidParam(f"Ciudad no soportada: {value[:40]!r}. Válidas: {_valid_slugs()}.", "invalid_city")
    return city


def parse_cities(value: str | None) -> list[City]:
    """'bogota,cali' -> [City, City]. Sin valor, el par por defecto."""
    names = [part for part in (value or "").split(",") if part.strip()] or list(DEFAULT_CITY_SLUGS)
    cities: list[City] = []
    for name in names:
        city = parse_city(name)
        if city not in cities:
            cities.append(city)
    if len(cities) > MAX_COMPARED_CITIES:
        raise InvalidParam(f"Máximo {MAX_COMPARED_CITIES} ciudades a la vez.", "too_many_cities")
    return cities


def parse_hours(value: str | None, default: int = 24) -> int:
    if value in (None, ""):
        return default
    try:
        hours = int(value)
    except ValueError:
        hours = 0
    if not 1 <= hours <= MAX_HOURS:
        raise InvalidParam(f"'hours' debe ser un entero entre 1 y {MAX_HOURS}.", "invalid_hours")
    return hours
