"""Carga el historial reciente real (Open-Meteo, por hora) para todas las ciudades."""
from datetime import datetime, timezone as dt_timezone

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.weather import tasks
from apps.weather.cities import CITIES
from apps.weather.management.commands.seed_demo_data import generate_city
from apps.weather.models import WeatherData
from apps.weather.providers import ProviderError
from apps.weather.providers.open_meteo import OpenMeteoProvider

# Dos fallas seguidas casi siempre son falta de red: no se espera el timeout de las demás.
MAX_CONSECUTIVE_FAILURES = 2


class Command(BaseCommand):
    help = "Trae de Open-Meteo las últimas horas de cada ciudad (source=open-meteo). Es idempotente."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=72, help="Horas hacia atrás (por defecto 72).")
        parser.add_argument("--if-empty", action="store_true", help="No hace nada si ya hay datos.")
        parser.add_argument("--replace-seed", action="store_true", help="Borra los datos de demostración de cada ciudad que se cargue bien.")
        parser.add_argument("--fallback-seed", action="store_true", help="Si una ciudad no se pudo cargar y no tiene datos, siembra datos de demostración.")
        parser.add_argument("--refresh", action="store_true", help="Al terminar, encola un refresco de todas las ciudades.")

    def handle(self, *args, hours, if_empty, replace_seed, fallback_seed, refresh, **options):
        if if_empty and WeatherData.objects.exists():
            self.stdout.write("Ya hay datos: no se carga el historial.")
            return
        if not 1 <= hours <= 720:
            raise CommandError("--hours debe estar entre 1 y 720.")

        provider = OpenMeteoProvider()
        now = datetime.now(dt_timezone.utc)
        created, failed, streak = 0, [], 0

        for city in CITIES:
            if streak >= MAX_CONSECUTIVE_FAILURES:
                failed.append(city)
                continue
            try:
                history = provider.fetch_history(city, hours, now)
            except ProviderError as exc:
                self.stderr.write(f"{city.slug}: {exc}")
                failed.append(city)
                streak += 1
                continue
            streak = 0
            created += self._store(city, history, replace_seed)

        seeded = 0
        if fallback_seed:
            anchor = now.replace(minute=now.minute - now.minute % 10, second=0, microsecond=0)
            for city in failed:
                if not WeatherData.objects.filter(city=city.name).exists():
                    WeatherData.objects.bulk_create(generate_city(city, anchor, hours, seed=42), batch_size=2000)
                    seeded += 1

        self.stdout.write(self.style.SUCCESS(
            f"{created} lecturas reales cargadas ({len(CITIES) - len(failed)} de {len(CITIES)} ciudades, {hours} h)."
        ))
        if seeded:
            self.stdout.write(f"{seeded} ciudades sin red quedaron con datos de demostración.")
        if refresh:
            try:
                tasks.refresh_all_cities.delay()
            except Exception as exc:  # el broker puede no estar listo; el beat lo hará después
                self.stderr.write(f"no se pudo encolar el refresco ({type(exc).__name__})")

    @staticmethod
    def _store(city, history, replace_seed: bool) -> int:
        if not history:
            return 0
        with transaction.atomic():
            if replace_seed:
                WeatherData.objects.filter(city=city.name, source=WeatherData.Source.SEED).delete()
            known = set(
                WeatherData.objects.filter(city=city.name, timestamp__gte=history[0][0]).values_list("timestamp", flat=True)
            )
            rows = [
                WeatherData(
                    city=city.name,
                    temperature=reading.temperature,
                    humidity=reading.humidity,
                    wind_speed=reading.wind_speed,
                    timestamp=moment,
                    source=reading.source,
                )
                for moment, reading in history
                if moment not in known
            ]
            WeatherData.objects.bulk_create(rows, batch_size=500)
        return len(rows)
