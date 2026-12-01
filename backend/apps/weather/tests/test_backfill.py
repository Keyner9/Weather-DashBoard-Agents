from datetime import datetime, timedelta, timezone

import pytest
from django.core.management import call_command

from apps.weather import tasks
from apps.weather.cities import CITIES
from apps.weather.models import WeatherData
from apps.weather.providers import ProviderError, Reading
from apps.weather.providers.open_meteo import OpenMeteoProvider

from .helpers import make_row

pytestmark = pytest.mark.django_db


def fake_history(hours=3):
    base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)

    def fetch_history(self, city, hours_, now=None):
        return [
            (base - timedelta(hours=i), Reading(20.0 + i, 70, 2.0, "open-meteo"))
            for i in range(hours - 1, -1, -1)
        ]

    return fetch_history


@pytest.fixture(autouse=True)
def no_celery(monkeypatch):
    monkeypatch.setattr(tasks.refresh_all_cities, "delay", lambda: None)


def test_carga_el_historial_real_de_todas_las_ciudades(monkeypatch):
    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", fake_history(3))

    call_command("backfill_history", "--hours", "3")

    assert WeatherData.objects.count() == len(CITIES) * 3
    assert set(WeatherData.objects.values_list("source", flat=True)) == {"open-meteo"}


def test_es_idempotente(monkeypatch):
    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", fake_history(3))

    call_command("backfill_history", "--hours", "3")
    call_command("backfill_history", "--hours", "3")

    assert WeatherData.objects.count() == len(CITIES) * 3


def test_if_empty_no_hace_nada_si_ya_hay_datos(monkeypatch):
    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", fake_history(3))
    make_row()

    call_command("backfill_history", "--if-empty")

    assert WeatherData.objects.count() == 1


def test_replace_seed_reemplaza_solo_lo_sembrado(monkeypatch):
    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", fake_history(2))
    demo = make_row(city="Bogotá", source="seed")
    real = make_row(city="Bogotá", source="open-meteo", timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc))

    call_command("backfill_history", "--hours", "2", "--replace-seed")

    assert not WeatherData.objects.filter(pk=demo.pk).exists()
    assert WeatherData.objects.filter(pk=real.pk).exists()


def test_sin_red_no_borra_la_semilla_y_termina_rapido(monkeypatch):
    calls = []

    def boom(self, city, hours, now=None):
        calls.append(city.slug)
        raise ProviderError("open-meteo falló (ConnectError)")

    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", boom)
    demo = make_row(source="seed")

    call_command("backfill_history", "--replace-seed")

    assert WeatherData.objects.filter(pk=demo.pk).exists()
    assert len(calls) == 2  # tras dos fallas seguidas no insiste con las demás


def test_fallback_seed_deja_datos_de_demostracion_si_no_hay_red(monkeypatch):
    def boom(self, city, hours, now=None):
        raise ProviderError("open-meteo falló (ConnectError)")

    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", boom)

    call_command("backfill_history", "--hours", "2", "--fallback-seed")

    assert set(WeatherData.objects.values_list("source", flat=True)) == {"seed"}
    assert set(WeatherData.objects.values_list("city", flat=True)) == {city.name for city in CITIES}


def test_refresh_encola_el_refresco(monkeypatch):
    monkeypatch.setattr(OpenMeteoProvider, "fetch_history", fake_history(1))
    queued = []
    monkeypatch.setattr(tasks.refresh_all_cities, "delay", lambda: queued.append(1))

    call_command("backfill_history", "--hours", "1", "--refresh")

    assert queued == [1]
