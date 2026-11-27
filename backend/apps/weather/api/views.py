import logging

from django.db import connection
from django.http import StreamingHttpResponse
from django_redis import get_redis_connection
from rest_framework import status
from rest_framework.decorators import api_view, renderer_classes, throttle_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle

from apps.weather import services
from apps.weather.cities import CITIES, DEFAULT_CITY_SLUGS
from apps.weather.models import WeatherData
from apps.weather.providers import AllProvidersFailed

from . import csv_export
from .errors import InvalidParam, ProviderUnavailable, RefreshBusy
from .params import parse_cities, parse_city, parse_hours
from .throttles import RefreshRateThrottle

logger = logging.getLogger(__name__)


# --- Salud ---
def _check_db() -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return "ok"
    except Exception:
        logger.exception("healthcheck: falla la base de datos")
        return "error"


def _check_redis() -> str:
    try:
        get_redis_connection("default").ping()
        return "ok"
    except Exception:
        logger.exception("healthcheck: falla Redis")
        return "error"


@api_view(["GET"])
@throttle_classes([])
def health(request):
    """Estado de la base de datos y de Redis (healthcheck de Docker)."""
    checks = {"db": _check_db(), "redis": _check_redis()}
    healthy = all(value == "ok" for value in checks.values())
    body = {"status": "ok" if healthy else "degraded", **checks}
    return Response(body, status=200 if healthy else 503)


# --- Catálogo ---
@api_view(["GET"])
def cities(request):
    """Ciudades disponibles y par por defecto del dashboard."""
    return Response(
        {
            "default": list(DEFAULT_CITY_SLUGS),
            "results": [{"slug": c.slug, "name": c.name, "country": c.country} for c in CITIES],
        }
    )


# --- Lecturas ---
class WeatherPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def _filtered_queryset(request):
    queryset = WeatherData.objects.all()
    city = request.query_params.get("city")
    if city:
        queryset = queryset.filter(city=parse_city(city).name)
    return queryset


@api_view(["GET"])
def weather_list(request):
    """Historial paginado, del más nuevo al más viejo. ?city= filtra."""
    queryset = _filtered_queryset(request).order_by("-timestamp", "-id")
    paginator = WeatherPagination()
    page = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response([services.serialize_reading(row) for row in page])


@api_view(["GET"])
def dashboard_data(request):
    """Tarjetas, estadísticas y series de las ciudades pedidas."""
    cities_ = parse_cities(request.query_params.get("cities"))
    hours = parse_hours(request.query_params.get("hours"))
    return Response(services.dashboard_data(cities_, hours))


class CSVRenderer(BaseRenderer):
    """Evita el 406 con `Accept: text/csv`. El CSV sale como streaming."""

    media_type = "text/csv"
    format = "csv"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        # Solo se llega aquí con un error: se devuelve como JSON.
        return JSONRenderer().render(data, "application/json", renderer_context) if data else b""


@api_view(["GET"])
@renderer_classes([JSONRenderer, CSVRenderer])
def weather_export(request):
    """Historial en CSV; ?city= filtra."""
    queryset = _filtered_queryset(request)
    city = request.query_params.get("city")
    filename = f"weather-{parse_city(city).slug}.csv" if city else "weather.csv"
    response = StreamingHttpResponse(csv_export.stream_rows(queryset), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@api_view(["POST"])
@throttle_classes([AnonRateThrottle, RefreshRateThrottle])
def weather_refresh(request):
    """Pide un dato nuevo. Body: {"city": "bogota"}."""
    body = request.data if isinstance(request.data, dict) else {}
    city_value = body.get("city")
    if not isinstance(city_value, str):
        raise InvalidParam("Falta 'city' (texto).", "invalid_city")
    city = parse_city(city_value)
    try:
        payload = services.refresh_city(city)
    except services.RefreshInProgress:
        raise RefreshBusy() from None
    except AllProvidersFailed:
        raise ProviderUnavailable() from None
    return Response(payload, status=status.HTTP_201_CREATED)
