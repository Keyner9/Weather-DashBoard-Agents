from rest_framework.test import APIClient

from apps.weather.api import views


def test_health_ok_cuando_db_y_redis_responden(monkeypatch):
    monkeypatch.setattr(views, "_check_db", lambda: "ok")
    monkeypatch.setattr(views, "_check_redis", lambda: "ok")

    response = APIClient().get("/api/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok", "redis": "ok"}


def test_health_503_si_falla_una_dependencia_y_no_filtra_detalles(monkeypatch):
    monkeypatch.setattr(views, "_check_db", lambda: "ok")
    monkeypatch.setattr(views, "_check_redis", lambda: "error")

    response = APIClient().get("/api/health/")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded", "db": "ok", "redis": "error"}
