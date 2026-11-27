"""Aplicación Celery (`celery -A config ...`)."""
import os

from celery import Celery
from celery.signals import worker_ready

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@worker_ready.connect
def refresh_on_startup(**kwargs):
    """Refresca al arrancar el worker, sin esperar al primer ciclo de beat."""
    from apps.weather.tasks import refresh_all_cities

    refresh_all_cities.delay()
