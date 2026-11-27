"""Contrato común de los proveedores de clima.

Cada proveedor devuelve una `Reading` normalizada (°C, %, m/s); el resto del sistema no
conoce URLs ni formatos de nadie.
"""
from dataclasses import dataclass
from typing import Protocol

import httpx

from apps.weather.cities import City

HTTP_TIMEOUT = httpx.Timeout(5.0, connect=3.0)


class ProviderError(Exception):
    """Falla de un proveedor. Nunca incluye URLs: pueden llevar la API key."""


class AllProvidersFailed(ProviderError):
    """Fallaron todos los proveedores configurados."""


@dataclass(frozen=True)
class Reading:
    temperature: float  # °C
    humidity: int  # %
    wind_speed: float  # m/s
    source: str  # valor de WeatherData.Source


class WeatherProvider(Protocol):
    name: str

    def fetch(self, city: City) -> Reading: ...


def build_reading(*, temperature, humidity, wind_speed, source: str) -> Reading:
    """Valida y redondea lo que dijo el proveedor; un valor imposible es un error."""
    try:
        temperature = float(temperature)
        humidity = round(float(humidity))
        wind_speed = float(wind_speed)
    except (TypeError, ValueError):
        raise ProviderError(f"{source}: la respuesta no trae números válidos") from None

    if not (-90 <= temperature <= 60 and 0 <= humidity <= 100 and 0 <= wind_speed <= 120):
        raise ProviderError(f"{source}: lectura fuera de rango")
    return Reading(round(temperature, 1), humidity, round(wind_speed, 1), source)
