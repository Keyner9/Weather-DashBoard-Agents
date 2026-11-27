"""Selección de proveedores según la configuración."""
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import AllProvidersFailed, ProviderError, Reading, WeatherProvider
from .open_meteo import OpenMeteoProvider
from .openweather import OpenWeatherProvider

__all__ = [
    "AllProvidersFailed",
    "ProviderError",
    "Reading",
    "WeatherProvider",
    "get_providers",
]


def get_providers() -> list[WeatherProvider]:
    """Proveedores en orden de intento.

    auto: OpenWeather si hay key y Open-Meteo de respaldo. openweather / openmeteo: solo ese.
    """
    mode = settings.WEATHER_PROVIDER.strip().lower()
    key = settings.OPENWEATHER_API_KEY.strip()

    if mode == "auto":
        chain: list[WeatherProvider] = [OpenWeatherProvider(key)] if key else []
        return [*chain, OpenMeteoProvider()]
    if mode == "openmeteo":
        return [OpenMeteoProvider()]
    if mode == "openweather":
        if not key:
            raise ImproperlyConfigured("WEATHER_PROVIDER=openweather requiere OPENWEATHER_API_KEY")
        return [OpenWeatherProvider(key)]
    raise ImproperlyConfigured(f"WEATHER_PROVIDER inválido: {mode!r} (auto | openweather | openmeteo)")
