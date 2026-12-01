"""Open-Meteo: gratis y sin API key."""
from datetime import datetime, timedelta, timezone

import httpx

from apps.weather.cities import City
from apps.weather.models import WeatherData

from .base import HTTP_TIMEOUT, ProviderError, Reading, build_reading

URL = "https://api.open-meteo.com/v1/forecast"
HISTORY_DAYS_MAX = 92  # límite de `past_days` en Open-Meteo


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

    def fetch_history(self, city: City, hours: int, now: datetime | None = None) -> list[tuple[datetime, Reading]]:
        """Lecturas por hora de las últimas `hours` horas (UTC), de la más vieja a la más nueva.

        Usa `past_days` del mismo endpoint: es el modelo de Open-Meteo, no una estación.
        """
        now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        since = now - timedelta(hours=hours)
        params = {
            "latitude": city.lat,
            "longitude": city.lon,
            "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "past_days": min(HISTORY_DAYS_MAX, hours // 24 + 1),
            "forecast_days": 1,
            "wind_speed_unit": "ms",
            "timezone": "UTC",
        }
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT, transport=self._transport) as client:
                response = client.get(URL, params=params)
                response.raise_for_status()
                hourly = response.json()["hourly"]
            rows = []
            for stamp, temperature, humidity, wind in zip(
                hourly["time"], hourly["temperature_2m"], hourly["relative_humidity_2m"], hourly["wind_speed_10m"]
            ):
                moment = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)
                # Open-Meteo también manda las horas que faltan del día: no son lecturas.
                if not since < moment <= now or None in (temperature, humidity, wind):
                    continue
                rows.append(
                    (moment, build_reading(temperature=temperature, humidity=humidity, wind_speed=wind, source=self.name))
                )
            return rows
        except ProviderError:
            raise
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"open-meteo respondió HTTP {exc.response.status_code}") from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise ProviderError(f"open-meteo falló ({type(exc).__name__})") from None
