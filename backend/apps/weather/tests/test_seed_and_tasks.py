import pytest
from django.core.management import call_command

from apps.weather import services, tasks
from apps.weather.cities import CITIES
from apps.weather.models import WeatherData
from apps.weather.providers import AllProvidersFailed

from .helpers import make_row

pytestmark = pytest.mark.django_db
ANCHOR = "2026-11-26T12:00:00+00:00"


def snapshot():
    return list(WeatherData.objects.order_by("city", "timestamp").values_list("city", "timestamp", "temperature", "humidity", "wind_speed"))


def test_la_semilla_es_determinista():
    call_command("seed_demo_data", "--hours", "6", "--anchor", ANCHOR)
    first = snapshot()
    call_command("seed_demo_data", "--hours", "6", "--anchor", ANCHOR)

    assert snapshot() == first  # mismos datos al repetir
    assert len(first) == len(CITIES) * (6 * 6 + 1)  # 6 por hora más el punto final


def test_otra_semilla_da_otros_datos():
    call_command("seed_demo_data", "--hours", "6", "--anchor", ANCHOR, "--seed", "1")
    a = snapshot()
    call_command("seed_demo_data", "--hours", "6", "--anchor", ANCHOR, "--seed", "2")
    assert snapshot() != a


def test_la_semilla_respeta_las_lecturas_reales():
    real = make_row(source="open-meteo")
    call_command("seed_demo_data", "--hours", "1", "--anchor", ANCHOR)
    assert WeatherData.objects.filter(pk=real.pk).exists()


def test_if_empty_no_hace_nada_si_ya_hay_datos():
    make_row()
    call_command("seed_demo_data", "--if-empty", "--hours", "1")
    assert WeatherData.objects.count() == 1


def test_los_valores_sembrados_son_plausibles():
    call_command("seed_demo_data", "--hours", "48", "--anchor", ANCHOR)
    bogota = WeatherData.objects.filter(city="Bogotá")
    caribe = WeatherData.objects.filter(city="Barranquilla")
    avg = lambda qs, field: sum(qs.values_list(field, flat=True)) / qs.count()
    assert avg(caribe, "temperature") > avg(bogota, "temperature") + 10  # costa vs altura
    assert all(0 <= h <= 100 for h in WeatherData.objects.values_list("humidity", flat=True))


def test_refresh_all_cities_encola_una_tarea_por_ciudad(monkeypatch):
    queued = []
    monkeypatch.setattr(tasks.refresh_city_task, "delay", queued.append)

    tasks.refresh_all_cities()

    assert queued == [city.slug for city in CITIES]


def test_la_tarea_de_ciudad_ignora_un_refresh_en_curso(monkeypatch):
    def busy(city):
        raise services.RefreshInProgress(city.slug)

    monkeypatch.setattr(services, "refresh_city", busy)
    assert tasks.refresh_city_task.run("bogota") is None  # no lanza ni reintenta


def test_la_tarea_de_ciudad_deja_pasar_el_fallo_total_para_que_celery_reintente(monkeypatch):
    def down(city):
        raise AllProvidersFailed("todo caído")

    monkeypatch.setattr(services, "refresh_city", down)
    with pytest.raises(AllProvidersFailed):
        tasks.refresh_city_task.run("bogota")
    assert AllProvidersFailed in tasks.refresh_city_task.autoretry_for
