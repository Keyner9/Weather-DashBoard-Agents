"""Catálogo cerrado de ciudades: valida la entrada y da las coordenadas que piden los proveedores."""
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    slug: str  # sin tildes: "bogota", "ciudad-de-mexico"
    name: str  # se guarda en WeatherData.city
    country: str
    lat: float
    lon: float


CITIES: tuple[City, ...] = (
    City("bogota", "Bogotá", "CO", 4.7110, -74.0721),
    City("medellin", "Medellín", "CO", 6.2442, -75.5812),
    City("cali", "Cali", "CO", 3.4516, -76.5320),
    City("barranquilla", "Barranquilla", "CO", 10.9685, -74.7813),
    City("cartagena", "Cartagena", "CO", 10.3910, -75.4794),
    City("bucaramanga", "Bucaramanga", "CO", 7.1193, -73.1227),
    City("santa-marta", "Santa Marta", "CO", 11.2408, -74.1990),
    City("cucuta", "Cúcuta", "CO", 7.8939, -72.5078),
    City("madrid", "Madrid", "ES", 40.4168, -3.7038),
    City("ciudad-de-mexico", "Ciudad de México", "MX", 19.4326, -99.1332),
)

DEFAULT_CITY_SLUGS = ("barranquilla", "bogota")  # costa vs altura

_BY_SLUG = {city.slug: city for city in CITIES}


def _to_slug(value: str) -> str:
    """'  Bogotá ' -> 'bogota'; 'Ciudad de México' -> 'ciudad-de-mexico'."""
    decomposed = unicodedata.normalize("NFKD", value.strip())
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return "-".join(without_accents.lower().split())


def get_city(value: str) -> City | None:
    """Ciudad del catálogo para un nombre o slug, o None."""
    return _BY_SLUG.get(_to_slug(value))
