import csv
import io
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from apps.weather import services
from apps.weather.providers import AllProvidersFailed

from .helpers import FakeProvider, make_row

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


def error_code(response):
    return response.json()["error"]["code"]


# /api/cities/
def test_catalogo_de_ciudades(client):
    body = client.get("/api/cities/").json()
    assert body["default"] == ["barranquilla", "bogota"]
    assert {"slug": "bogota", "name": "Bogotá", "country": "CO"} in body["results"]


# /api/weather/
def test_listado_paginado_de_lo_mas_nuevo_a_lo_mas_viejo(client):
    now = timezone.now()
    for minutes in range(25):
        make_row(temperature=float(minutes), timestamp=now - timedelta(minutes=minutes))

    page1 = client.get("/api/weather/").json()
    page2 = client.get("/api/weather/?page=2").json()

    assert page1["count"] == 25
    assert len(page1["results"]) == 20 and len(page2["results"]) == 5
    assert page1["results"][0]["temperature"] == 0.0
    assert set(page1["results"][0]) == {"id", "city", "temperature", "humidity", "wind_speed", "timestamp", "source"}


def test_page_size_tiene_tope(client):
    make_row()
    assert len(client.get("/api/weather/?page_size=5000").json()["results"]) == 1  # tope de 100


def test_filtro_por_ciudad_acepta_slug_o_nombre_con_tildes(client):
    make_row(city="Bogotá")
    make_row(city="Cali")

    for value in ("bogota", "Bogotá", "BOGOTA"):
        results = client.get("/api/weather/", {"city": value}).json()["results"]
        assert [r["city"] for r in results] == ["Bogotá"]


def test_ciudad_desconocida_da_400_con_formato_de_error(client):
    response = client.get("/api/weather/?city=atlantis")
    assert response.status_code == 400
    assert error_code(response) == "invalid_city"
    assert "bogota" in response.json()["error"]["message"]


def test_pagina_inexistente_da_404_con_formato_de_error(client):
    response = client.get("/api/weather/?page=99")
    assert response.status_code == 404
    assert "error" in response.json()


# /api/dashboard-data/
def test_dashboard_usa_el_par_por_defecto(client):
    make_row(city="Bogotá", timestamp=timezone.now())
    body = client.get("/api/dashboard-data/").json()
    assert [c["slug"] for c in body["cities"]] == ["barranquilla", "bogota"]
    assert body["window_hours"] == 24


def test_dashboard_valida_los_parametros(client):
    assert error_code(client.get("/api/dashboard-data/?cities=bogota,atlantis")) == "invalid_city"
    assert error_code(client.get("/api/dashboard-data/?hours=0")) == "invalid_hours"
    assert error_code(client.get("/api/dashboard-data/?hours=abc")) == "invalid_hours"
    assert error_code(client.get("/api/dashboard-data/?hours=9999")) == "invalid_hours"
    too_many = "bogota,cali,medellin,madrid,cucuta,cartagena"
    assert error_code(client.get(f"/api/dashboard-data/?cities={too_many}")) == "too_many_cities"


def test_dashboard_ignora_ciudades_repetidas(client):
    body = client.get("/api/dashboard-data/?cities=bogota,Bogotá,bogota").json()
    assert [c["slug"] for c in body["cities"]] == ["bogota"]


# /api/weather/export.csv
def parse_csv(response):
    text = b"".join(response.streaming_content).decode("utf-8")
    assert text.startswith("\ufeff")
    return list(csv.DictReader(io.StringIO(text.lstrip("﻿"))))


def test_exporta_csv_con_encabezado_filtro_y_nombre_de_archivo(client):
    make_row(city="Bogotá", temperature=-3.5)
    make_row(city="Cali")

    response = client.get("/api/weather/export.csv?city=bogota")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert 'filename="weather-bogota.csv"' in response["Content-Disposition"]
    rows = parse_csv(response)
    assert [r["city"] for r in rows] == ["Bogotá"]
    assert rows[0]["temperature"] == "-3.5"  # los números negativos no se modifican


def test_csv_acepta_accept_text_csv_y_neutraliza_formulas(client):
    make_row(city="=HYPERLINK(\"http://malo\")")

    response = client.get("/api/weather/export.csv", HTTP_ACCEPT="text/csv")

    assert response.status_code == 200
    assert parse_csv(response)[0]["city"].startswith("'=")


# /api/weather/refresh/
def post_refresh(client, body):
    return client.post("/api/weather/refresh/", body, format="json")


def test_refresh_crea_una_lectura_y_responde_201(client, monkeypatch):
    monkeypatch.setattr(services, "get_providers", lambda: [FakeProvider()])

    response = post_refresh(client, {"city": "Bogotá"})

    assert response.status_code == 201
    assert response.json()["city"] == "Bogotá"
    assert response.json()["temperature"] == 21.5


@pytest.mark.parametrize("body", [{}, {"city": 5}, {"city": "atlantis"}, ["bogota"]])
def test_refresh_valida_el_body(client, body):
    assert post_refresh(client, body).status_code == 400


def test_refresh_devuelve_502_si_caen_todos_los_proveedores(client, monkeypatch):
    monkeypatch.setattr(services, "get_providers", lambda: [FakeProvider(fail=True)])
    response = post_refresh(client, {"city": "bogota"})
    assert response.status_code == 502
    assert error_code(response) == "provider_unavailable"


def test_refresh_devuelve_409_si_ya_hay_uno_en_curso(client, monkeypatch):
    monkeypatch.setattr(services, "get_providers", lambda: [FakeProvider()])
    cache.add("lock:refresh:bogota", "1", 15)
    response = post_refresh(client, {"city": "bogota"})
    assert response.status_code == 409
    assert error_code(response) == "refresh_in_progress"


def test_refresh_tiene_un_limite_de_uso_mas_estricto(client, monkeypatch, settings):
    monkeypatch.setattr(services, "get_providers", lambda: [FakeProvider()])
    from apps.weather.api.throttles import RefreshRateThrottle

    monkeypatch.setattr(RefreshRateThrottle, "THROTTLE_RATES", {"refresh": "2/min", "anon": "120/min"})

    statuses = []
    for _ in range(3):
        cache.delete("lock:refresh:bogota")
        statuses.append(post_refresh(client, {"city": "bogota"}).status_code)

    assert statuses == [201, 201, 429]


def test_el_listado_no_acepta_escrituras(client):
    assert client.post("/api/weather/", {}, format="json").status_code == 405
