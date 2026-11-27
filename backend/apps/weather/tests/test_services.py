from datetime import datetime, timedelta, timezone

import pytest
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.cache import cache
from django.utils import timezone as dj_timezone

from apps.weather import services
from apps.weather.cities import get_city
from apps.weather.consumers import WEATHER_GROUP
from apps.weather.models import WeatherData
from apps.weather.providers import AllProvidersFailed

from .helpers import FakeProvider, make_row

pytestmark = pytest.mark.django_db
BOGOTA = get_city("bogota")


@pytest.fixture
def providers(monkeypatch):
    """Define qué proveedores existen en cada test."""

    def install(*fakes):
        monkeypatch.setattr(services, "get_providers", lambda: list(fakes))
        return fakes

    return install


def subscribe_to_events():
    layer = get_channel_layer()
    channel = async_to_sync(layer.new_channel)()
    async_to_sync(layer.group_add)(WEATHER_GROUP, channel)
    return layer, channel


# refresh_city
def test_refresh_guarda_la_lectura_actualiza_el_cache_y_emite_el_evento(providers, django_capture_on_commit_callbacks):
    providers(FakeProvider())
    layer, channel = subscribe_to_events()

    with django_capture_on_commit_callbacks(execute=True):
        payload = services.refresh_city(BOGOTA)

    row = WeatherData.objects.get()
    assert (row.city, row.temperature, row.humidity, row.source) == ("Bogotá", 21.5, 60, "open-meteo")
    assert payload == services.serialize_reading(row)
    assert cache.get("latest:bogota") == payload
    event = async_to_sync(layer.receive)(channel)
    assert event == {"type": "weather.created", "data": payload}


def test_nada_sale_al_exterior_si_la_transaccion_no_se_confirma(providers, django_capture_on_commit_callbacks):
    providers(FakeProvider())

    with django_capture_on_commit_callbacks(execute=False):  # sin commit
        services.refresh_city(BOGOTA)

    assert cache.get("latest:bogota") is None


def test_si_el_primer_proveedor_falla_usa_el_siguiente(providers):
    broken, healthy = providers(FakeProvider("openweather", fail=True), FakeProvider("open-meteo"))

    services.refresh_city(BOGOTA)

    assert (broken.calls, healthy.calls) == (1, 1)
    assert WeatherData.objects.get().source == "open-meteo"


def test_si_fallan_todos_no_se_guarda_nada_y_se_libera_el_candado(providers):
    providers(FakeProvider("a", fail=True), FakeProvider("b", fail=True))

    with pytest.raises(AllProvidersFailed):
        services.refresh_city(BOGOTA)

    assert WeatherData.objects.count() == 0
    assert cache.get("lock:refresh:bogota") is None  # el candado se libera tras un fallo


def test_con_un_refresh_en_curso_no_se_llama_al_proveedor(providers):
    (fake,) = providers(FakeProvider())
    cache.add("lock:refresh:bogota", "1", 15)

    with pytest.raises(services.RefreshInProgress):
        services.refresh_city(BOGOTA)

    assert fake.calls == 0


def test_el_refresco_sobrevive_a_que_redis_este_caido(providers, monkeypatch):
    providers(FakeProvider())

    class DeadCache:
        """Toda operación falla, como un Redis inaccesible."""

        def __getattr__(self, name):
            def boom(*args, **kwargs):
                raise ConnectionError("redis caído")

            return boom

    def dead_channel_layer():
        raise ConnectionError("redis caído")

    monkeypatch.setattr(services, "cache", DeadCache())
    monkeypatch.setattr(services, "get_channel_layer", dead_channel_layer)

    services.refresh_city(BOGOTA)  # no lanza; el dato queda en PostgreSQL

    assert WeatherData.objects.count() == 1
    assert services.get_latest(BOGOTA)["city"] == "Bogotá"  # y se lee sin cache


# get_latest
def test_get_latest_sin_datos_devuelve_none():
    assert services.get_latest(BOGOTA) is None


def test_get_latest_lee_de_la_db_la_primera_vez_y_del_cache_despues():
    make_row(temperature=10.0, timestamp=dj_timezone.now())

    first = services.get_latest(BOGOTA)
    WeatherData.objects.all().delete()  # una lectura a la DB daría None
    second = services.get_latest(BOGOTA)

    assert first["temperature"] == second["temperature"] == 10.0


def test_get_latest_marca_stale_pasados_20_minutos():
    now = datetime(2026, 11, 26, 12, 0, tzinfo=timezone.utc)
    make_row(timestamp=now - timedelta(minutes=19))
    assert services.get_latest(BOGOTA, now)["stale"] is False

    cache.clear()
    WeatherData.objects.all().delete()
    make_row(timestamp=now - timedelta(minutes=21))
    assert services.get_latest(BOGOTA, now)["stale"] is True


# dashboard_data
def test_dashboard_calcula_estadisticas_y_series_solo_de_la_ventana():
    now = dj_timezone.now()
    make_row(temperature=10.0, humidity=80, wind_speed=1.0, timestamp=now - timedelta(hours=2))
    make_row(temperature=20.0, humidity=60, wind_speed=3.0, timestamp=now - timedelta(hours=1))
    make_row(temperature=99.0, timestamp=now - timedelta(hours=30))  # fuera de 24 h
    make_row(city="Cali", temperature=30.0, timestamp=now)  # otra ciudad

    data = services.dashboard_data([BOGOTA], hours=24)

    (block,) = data["cities"]
    assert block["slug"] == "bogota"
    assert block["stats"] == {
        "samples": 2,
        "temperature": {"avg": 15.0, "min": 10.0, "max": 20.0},
        "humidity": {"avg": 70.0},
        "wind_speed": {"avg": 2.0},
    }
    assert [point["temperature"] for point in block["series"]] == [10.0, 20.0]  # orden cronológico
    assert block["latest"]["temperature"] == 20.0


def test_dashboard_se_cachea_y_un_dato_nuevo_lo_invalida():
    make_row(timestamp=dj_timezone.now() - timedelta(hours=1))
    first = services.dashboard_data([BOGOTA], 24)

    make_row(temperature=40.0, timestamp=dj_timezone.now())
    assert services.dashboard_data([BOGOTA], 24) == first  # sale del cache

    services._bump_dashboard_version()  # lo que hace _publish
    assert services.dashboard_data([BOGOTA], 24)["cities"][0]["stats"]["samples"] == 2


def test_dashboard_sin_datos_devuelve_estructura_vacia_pero_valida():
    (block,) = services.dashboard_data([BOGOTA], 24)["cities"]
    assert block["latest"] is None
    assert block["series"] == []
    assert block["stats"]["samples"] == 0
    assert block["stats"]["temperature"] == {"avg": None, "min": None, "max": None}
