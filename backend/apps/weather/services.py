"""Lógica del clima. La API, las tareas y los consumers solo llaman a este módulo.

Capas: providers (HTTP externo) -> services (cache, DB, eventos) -> api / tasks.
"""
import logging
from datetime import datetime, timedelta, timezone as dt_timezone

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import Avg, Count, Max, Min
from django.utils import timezone

from .cities import City
from .consumers import WEATHER_GROUP
from .models import WeatherData
from .providers import AllProvidersFailed, ProviderError, get_providers

logger = logging.getLogger(__name__)

# Beat refresca cada 10 minutos: 20 sin dato nuevo son dos ciclos fallidos.
STALE_AFTER = timedelta(minutes=20)
# Mayor que dos proveedores con timeout de 5 s.
LOCK_SECONDS = 15
MAX_SERIES_POINTS = 1500

DASHBOARD_VERSION_KEY = "dashboard:version"


class RefreshInProgress(Exception):
    """Otro proceso ya está refrescando esa ciudad."""


def _iso(moment: datetime) -> str:
    """UTC con sufijo Z."""
    return moment.astimezone(dt_timezone.utc).isoformat().replace("+00:00", "Z")


def serialize_reading(row: WeatherData) -> dict:
    """Única forma de serializar una lectura: API, cache y evento WebSocket."""
    return {
        "id": row.id,
        "city": row.city,
        "temperature": row.temperature,
        "humidity": row.humidity,
        "wind_speed": row.wind_speed,
        "timestamp": _iso(row.timestamp),
        "source": row.source,
    }


def is_stale(timestamp_iso: str, now: datetime | None = None) -> bool:
    moment = datetime.fromisoformat(timestamp_iso)
    return (now or timezone.now()) - moment > STALE_AFTER


# Si Redis falla, las operaciones de cache se omiten y la API responde desde PostgreSQL.
def _cache_get(key: str):
    try:
        return cache.get(key)
    except Exception as exc:
        logger.warning("cache no disponible op=get key=%s error=%s", key, type(exc).__name__)
        return None


def _cache_set(key: str, value, timeout: int | None) -> None:
    try:
        cache.set(key, value, timeout)
    except Exception as exc:
        logger.warning("cache no disponible op=set key=%s error=%s", key, type(exc).__name__)


def _cache_delete(key: str) -> None:
    try:
        cache.delete(key)
    except Exception as exc:
        logger.warning("cache no disponible op=delete key=%s error=%s", key, type(exc).__name__)


def _acquire_lock(key: str) -> bool:
    """`cache.add` solo escribe si la clave no existe (SET NX): sirve de candado."""
    try:
        return bool(cache.add(key, "1", LOCK_SECONDS))
    except Exception as exc:
        logger.warning("cache no disponible op=lock key=%s error=%s", key, type(exc).__name__)
        return True  # sin Redis no hay candado


def _latest_key(city: City) -> str:
    return f"latest:{city.slug}"


def get_latest(city: City, now: datetime | None = None) -> dict | None:
    """Última lectura de la ciudad, o None. Lee del cache y, si falta, de PostgreSQL.

    `stale` se calcula en cada lectura porque depende de la hora actual.
    """
    payload = _cache_get(_latest_key(city))
    if payload is None:
        row = WeatherData.objects.filter(city=city.name).order_by("-timestamp", "-id").first()
        if row is None:
            return None
        payload = serialize_reading(row)
        _cache_set(_latest_key(city), payload, settings.WEATHER_CACHE_TTL)
    return {**payload, "stale": is_stale(payload["timestamp"], now)}


def _fetch_with_fallback(city: City):
    errors = []
    for provider in get_providers():
        try:
            return provider.fetch(city)
        except ProviderError as exc:
            logger.warning("proveedor falló provider=%s city=%s error=%s", provider.name, city.slug, exc)
            errors.append(str(exc))
    raise AllProvidersFailed("; ".join(errors) or "no hay proveedores configurados")


def refresh_city(city: City) -> dict:
    """Consulta al proveedor, guarda la lectura y la publica. Devuelve la lectura.

    Lanza AllProvidersFailed si ninguno responde y RefreshInProgress si ya hay un refresco en curso.
    """
    lock_key = f"lock:refresh:{city.slug}"
    if not _acquire_lock(lock_key):
        raise RefreshInProgress(city.slug)
    try:
        reading = _fetch_with_fallback(city)
        row = WeatherData.objects.create(
            city=city.name,
            temperature=reading.temperature,
            humidity=reading.humidity,
            wind_speed=reading.wind_speed,
            timestamp=timezone.now(),
            source=reading.source,
        )
        payload = serialize_reading(row)
        # Cache y evento salen tras el commit: si la transacción se revierte, no se publica nada.
        transaction.on_commit(lambda: _publish(city, payload))
        logger.info("lectura guardada city=%s source=%s", city.slug, row.source)
        return payload
    finally:
        _cache_delete(lock_key)


def _publish(city: City, payload: dict) -> None:
    _cache_set(_latest_key(city), payload, settings.WEATHER_CACHE_TTL)
    _bump_dashboard_version()
    _broadcast(payload)


def _broadcast(payload: dict) -> None:
    try:
        async_to_sync(get_channel_layer().group_send)(
            WEATHER_GROUP, {"type": "weather.created", "data": payload}
        )
    except Exception as exc:
        logger.warning("evento no emitido city=%s error=%s", payload["city"], type(exc).__name__)


# El payload del dashboard se cachea con un número de versión en la clave. Al llegar un dato
# se sube la versión y las claves anteriores quedan sin uso hasta que expiran.
def _dashboard_version() -> int:
    return _cache_get(DASHBOARD_VERSION_KEY) or 1


def _bump_dashboard_version() -> None:
    try:
        cache.incr(DASHBOARD_VERSION_KEY)
    except ValueError:  # la clave aún no existe
        _cache_set(DASHBOARD_VERSION_KEY, 2, None)
    except Exception as exc:
        logger.warning("cache no disponible op=incr error=%s", type(exc).__name__)


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


def _city_block(city: City, since: datetime, now: datetime) -> dict:
    window = WeatherData.objects.filter(city=city.name, timestamp__gte=since)
    agg = window.aggregate(
        samples=Count("id"),
        t_avg=Avg("temperature"),
        t_min=Min("temperature"),
        t_max=Max("temperature"),
        h_avg=Avg("humidity"),
        w_avg=Avg("wind_speed"),
    )
    series = window.order_by("timestamp").values("timestamp", "temperature", "humidity", "wind_speed")
    return {
        "slug": city.slug,
        "name": city.name,
        "country": city.country,
        "latest": get_latest(city, now),
        "stats": {
            "samples": agg["samples"],
            "temperature": {"avg": _round(agg["t_avg"]), "min": agg["t_min"], "max": agg["t_max"]},
            "humidity": {"avg": _round(agg["h_avg"])},
            "wind_speed": {"avg": _round(agg["w_avg"])},
        },
        "series": [{**point, "timestamp": _iso(point["timestamp"])} for point in series[:MAX_SERIES_POINTS]],
    }


def dashboard_data(cities: list[City], hours: int) -> dict:
    """Tarjetas, estadísticas y series de las ciudades pedidas, en una sola respuesta."""
    key = f"dashboard:v{_dashboard_version()}:{hours}:{','.join(c.slug for c in cities)}"
    payload = _cache_get(key)
    if payload is None:
        now = timezone.now()
        since = now - timedelta(hours=hours)
        payload = {
            "generated_at": _iso(now),
            "window_hours": hours,
            "cities": [_city_block(city, since, now) for city in cities],
        }
        _cache_set(key, payload, settings.DASHBOARD_CACHE_TTL)
    return payload
