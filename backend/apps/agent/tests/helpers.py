import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from apps.weather.models import WeatherData

UTC = timezone.utc
NOW = datetime(2026, 11, 26, 18, 0, tzinfo=UTC)


def seed_city(city="Bogotá", temps=(10.0, 12.0, 14.0), humidity=70, wind=2.0, end=NOW):
    """Una lectura por hora, la más reciente en `end`."""
    rows = []
    for index, temperature in enumerate(reversed(temps)):
        rows.append(
            WeatherData.objects.create(
                city=city,
                temperature=temperature,
                humidity=humidity,
                wind_speed=wind,
                timestamp=end - timedelta(hours=index),
                source="seed",
            )
        )
    return rows


def tool_call(name, arguments, call_id="call_1"):
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=json.dumps(arguments)))


def reply(content=None, tool_calls=None):
    """Respuesta del modelo con la forma que usa LiteLLM: choices[0].message."""
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=tool_calls))])


class ScriptedLLM:
    """Modelo falso: devuelve las respuestas en orden y guarda lo que recibió."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.received: list[list[dict]] = []

    def __call__(self, messages, tools):
        self.received.append([dict(m) for m in messages])
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
