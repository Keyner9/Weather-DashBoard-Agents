import httpx
import pytest
from django.core.exceptions import ImproperlyConfigured

from apps.weather.cities import get_city
from apps.weather.providers import ProviderError, get_providers
from apps.weather.providers.base import build_reading
from apps.weather.providers.open_meteo import OpenMeteoProvider
from apps.weather.providers.openweather import OpenWeatherProvider

BOGOTA = get_city("bogota")


def transport(handler):
    return httpx.MockTransport(handler)


def test_open_meteo_normaliza_la_respuesta_y_pide_metros_por_segundo():
    seen = {}

    def handler(request):
        seen["params"] = dict(request.url.params)
        return httpx.Response(
            200,
            json={"current": {"temperature_2m": 14.26, "relative_humidity_2m": 78.4, "wind_speed_10m": 2.54}},
        )

    reading = OpenMeteoProvider(transport(handler)).fetch(BOGOTA)

    assert (reading.temperature, reading.humidity, reading.wind_speed) == (14.3, 78, 2.5)
    assert reading.source == "open-meteo"
    assert seen["params"]["wind_speed_unit"] == "ms"
    assert seen["params"]["latitude"] == "4.711"


def test_openweather_normaliza_la_respuesta_y_pide_unidades_metricas():
    seen = {}

    def handler(request):
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json={"main": {"temp": 29.04, "humidity": 75}, "wind": {"speed": 4.6}})

    reading = OpenWeatherProvider("k", transport(handler)).fetch(BOGOTA)

    assert (reading.temperature, reading.humidity, reading.wind_speed) == (29.0, 75, 4.6)
    assert reading.source == "openweather"
    assert seen["params"]["units"] == "metric"


def test_un_error_http_no_filtra_la_api_key_ni_la_url():
    provider = OpenWeatherProvider("SECRETA-123", transport(lambda r: httpx.Response(401, json={})))

    with pytest.raises(ProviderError) as error:
        provider.fetch(BOGOTA)

    assert "401" in str(error.value)
    assert "SECRETA-123" not in str(error.value)
    assert "appid" not in str(error.value)


@pytest.mark.parametrize(
    "handler",
    [
        lambda r: (_ for _ in ()).throw(httpx.ConnectTimeout("lento")),  # timeout
        lambda r: httpx.Response(200, text="<html>no es json</html>"),  # cuerpo inválido
        lambda r: httpx.Response(200, json={"current": {}}),  # faltan campos
        lambda r: httpx.Response(500),  # error del servidor
    ],
    ids=["timeout", "no-json", "campos-faltantes", "http-500"],
)
def test_cualquier_falla_se_convierte_en_provider_error(handler):
    with pytest.raises(ProviderError):
        OpenMeteoProvider(transport(handler)).fetch(BOGOTA)


@pytest.mark.parametrize(
    "values",
    [
        {"temperature": 999, "humidity": 50, "wind_speed": 1},
        {"temperature": 20, "humidity": 140, "wind_speed": 1},
        {"temperature": 20, "humidity": 50, "wind_speed": -3},
        {"temperature": None, "humidity": 50, "wind_speed": 1},
    ],
)
def test_una_lectura_imposible_se_rechaza(values):
    with pytest.raises(ProviderError):
        build_reading(source="x", **values)


def test_auto_sin_key_usa_solo_open_meteo(settings):
    settings.WEATHER_PROVIDER, settings.OPENWEATHER_API_KEY = "auto", ""
    assert [p.name for p in get_providers()] == ["open-meteo"]


def test_auto_con_key_prueba_openweather_y_deja_open_meteo_de_respaldo(settings):
    settings.WEATHER_PROVIDER, settings.OPENWEATHER_API_KEY = "auto", "k"
    assert [p.name for p in get_providers()] == ["openweather", "open-meteo"]


def test_configuracion_invalida_falla_con_mensaje_claro(settings):
    settings.OPENWEATHER_API_KEY = ""
    settings.WEATHER_PROVIDER = "openweather"
    with pytest.raises(ImproperlyConfigured):
        get_providers()
    settings.WEATHER_PROVIDER = "otro"
    with pytest.raises(ImproperlyConfigured):
        get_providers()


def _history_payload(stamps):
    return {
        "hourly": {
            "time": stamps,
            "temperature_2m": [14.0 + i for i, _ in enumerate(stamps)],
            "relative_humidity_2m": [80 - i for i, _ in enumerate(stamps)],
            "wind_speed_10m": [2.0 for _ in stamps],
        }
    }


def test_open_meteo_historial_filtra_el_rango_y_descarta_el_futuro():
    from datetime import datetime, timezone

    now = datetime(2026, 11, 28, 12, 30, tzinfo=timezone.utc)
    stamps = ["2026-11-28T09:00", "2026-11-28T10:00", "2026-11-28T11:00", "2026-11-28T12:00", "2026-11-28T13:00"]
    seen = {}

    def handler(request):
        seen["params"] = dict(request.url.params)
        return httpx.Response(200, json=_history_payload(stamps))

    rows = OpenMeteoProvider(transport(handler)).fetch_history(BOGOTA, 3, now)

    # 3 h hacia atrás desde las 12:30: entran 10:00, 11:00 y 12:00; las 09:00 y las 13:00 no.
    assert [moment.hour for moment, _ in rows] == [10, 11, 12]
    assert all(moment.tzinfo is not None for moment, _ in rows)
    assert rows[0][1].source == "open-meteo"
    assert seen["params"]["past_days"] == "1"
    assert seen["params"]["wind_speed_unit"] == "ms"


def test_open_meteo_historial_salta_las_horas_sin_valor():
    from datetime import datetime, timezone

    now = datetime(2026, 11, 28, 12, 30, tzinfo=timezone.utc)
    payload = _history_payload(["2026-11-28T11:00", "2026-11-28T12:00"])
    payload["hourly"]["temperature_2m"][0] = None

    rows = OpenMeteoProvider(transport(lambda r: httpx.Response(200, json=payload))).fetch_history(BOGOTA, 3, now)

    assert [moment.hour for moment, _ in rows] == [12]


def test_open_meteo_historial_no_filtra_la_url_en_los_errores():
    provider = OpenMeteoProvider(transport(lambda r: httpx.Response(503)))

    with pytest.raises(ProviderError) as info:
        provider.fetch_history(BOGOTA, 24)

    assert str(info.value) == "open-meteo respondió HTTP 503"  # sin la URL
