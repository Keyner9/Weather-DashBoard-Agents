import logging

from celery import shared_task

from . import services
from .cities import CITIES, get_city
from .providers import AllProvidersFailed

logger = logging.getLogger(__name__)


@shared_task
def refresh_all_cities() -> None:
    """Encola una tarea por ciudad, para que cada una se reintente por separado."""
    for city in CITIES:
        refresh_city_task.delay(city.slug)


@shared_task(
    autoretry_for=(AllProvidersFailed,),
    retry_backoff=30,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=2,
)
def refresh_city_task(slug: str) -> None:
    city = get_city(slug)
    if city is None:
        logger.error("ciudad desconocida slug=%s", slug)
        return
    try:
        services.refresh_city(city)
    except services.RefreshInProgress:
        logger.info("refresco omitido, ya hay uno en curso city=%s", slug)
