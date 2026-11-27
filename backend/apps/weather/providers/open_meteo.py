"""Open-Meteo: gratis y sin API key."""
import httpx

from apps.weather.cities import City
from apps.weather.models import WeatherData

from .base import HTTP_TIMEOUT, ProviderError, Reading, build_reading

URL = "https://api.open-meteo.com/v1/forecast"


class OpenMeteoProvider:
    name = WeatherData.Source.OPEN_METEO

    def __init__(self, transport: httpx.BaseTransport | None = None):
        self._transport = transport  # los tests inyectan uno falso

    def fetch(self, city: City) -> Reading:
        params = {
            "latitude": city.lat,
            "longitude": city.lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        }
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT, transport=self._transport) as client:
                response = client.get(URL, params=params)
                response.raise_for_status()
                current = response.json()["current"]
            return build_reading(
                temperature=current["temperature_2m"],
                humidity=current["relative_humidity_2m"],
                wind_speed=current["wind_speed_10m"],
                source=self.name,
            )
        except ProviderError:
            raise
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"open-meteo respondió HTTP {exc.response.status_code}") from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            # `from None`: el mensaje de httpx incluye la URL completa.
            raise ProviderError(f"open-meteo falló ({type(exc).__name__})") from None
