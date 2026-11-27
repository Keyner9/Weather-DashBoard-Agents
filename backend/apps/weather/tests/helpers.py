from datetime import datetime, timezone

from apps.weather.models import WeatherData
from apps.weather.providers import ProviderError, Reading

UTC = timezone.utc


class FakeProvider:
    """Proveedor falso: devuelve una lectura fija o falla, y cuenta las llamadas."""

    def __init__(self, name="open-meteo", reading=None, fail=False):
        self.name = name
        self.fail = fail
        self.calls = 0
        self.reading = reading or Reading(temperature=21.5, humidity=60, wind_speed=3.2, source=name)

    def fetch(self, city):
        self.calls += 1
        if self.fail:
            raise ProviderError(f"{self.name} falló")
        return self.reading


def make_row(city="Bogotá", temperature=15.0, humidity=70, wind_speed=2.0, timestamp=None, source="seed"):
    return WeatherData.objects.create(
        city=city,
        temperature=temperature,
        humidity=humidity,
        wind_speed=wind_speed,
        timestamp=timestamp or datetime(2026, 11, 26, 12, 0, tzinfo=UTC),
        source=source,
    )
