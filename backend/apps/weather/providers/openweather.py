"""OpenWeather (API 2.5, clima actual). Requiere OPENWEATHER_API_KEY."""
import httpx

from apps.weather.cities import City
from apps.weather.models import WeatherData

from .base import HTTP_TIMEOUT, ProviderError, Reading, build_reading

URL = "https://api.openweathermap.org/data/2.5/weather"


class OpenWeatherProvider:
    name = WeatherData.Source.OPENWEATHER

    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None):
        self._api_key = api_key
        self._transport = transport

    def fetch(self, city: City) -> Reading:
        params = {
            "lat": city.lat,
            "lon": city.lon,
            "units": "metric",
            "appid": self._api_key,
        }
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT, transport=self._transport) as client:
                response = client.get(URL, params=params)
                response.raise_for_status()
                body = response.json()
            return build_reading(
                temperature=body["main"]["temp"],
                humidity=body["main"]["humidity"],
                wind_speed=body["wind"]["speed"],
                source=self.name,
            )
        except ProviderError:
            raise
        except httpx.HTTPStatusError as exc:
            # Solo el código: la URL lleva la key.
            raise ProviderError(f"openweather respondió HTTP {exc.response.status_code}") from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ProviderError(f"openweather falló ({type(exc).__name__})") from None
