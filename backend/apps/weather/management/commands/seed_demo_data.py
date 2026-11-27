"""Datos de demostración deterministas: mismos --anchor y --seed, mismos valores."""
import math
import random
from datetime import datetime, timedelta, timezone as dt_timezone

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.weather.cities import CITIES, City
from apps.weather.models import WeatherData

STEP_MINUTES = 10  # igual que el refresco real

# (temperatura °C, humedad %, viento m/s) medios por ciudad.
CLIMATE = {
    "bogota": (14.0, 78, 2.5),
    "medellin": (22.0, 68, 1.8),
    "cali": (25.0, 70, 2.2),
    "barranquilla": (29.0, 75, 4.5),
    "cartagena": (29.0, 77, 4.0),
    "bucaramanga": (24.0, 72, 1.9),
    "santa-marta": (29.0, 74, 4.2),
    "cucuta": (28.0, 62, 2.4),
    "madrid": (14.0, 58, 3.0),
    "ciudad-de-mexico": (17.0, 55, 2.1),
}


def generate_city(city: City, anchor: datetime, hours: int, seed: int) -> list[WeatherData]:
    rng = random.Random(f"{seed}:{city.slug}")  # un generador por ciudad
    temp_mean, hum_mean, wind_mean = CLIMATE[city.slug]
    rows = []
    steps = hours * 60 // STEP_MINUTES
    for i in range(steps, -1, -1):
        moment = anchor - timedelta(minutes=i * STEP_MINUTES)
        # Hora local aproximada por longitud (15° = 1 h); el máximo de calor es a las 15:00.
        local_hour = (moment.hour + moment.minute / 60 + city.lon / 15) % 24
        cycle = math.sin((local_hour - 9) / 24 * 2 * math.pi)
        temperature = temp_mean + 4.0 * cycle + rng.gauss(0, 0.4)
        humidity = hum_mean - 12.0 * cycle + rng.gauss(0, 2.0)
        wind = max(0.0, wind_mean + 0.8 * cycle + rng.gauss(0, 0.5))
        rows.append(
            WeatherData(
                city=city.name,
                temperature=round(temperature, 1),
                humidity=min(100, max(0, round(humidity))),
                wind_speed=round(wind, 1),
                timestamp=moment,
                source=WeatherData.Source.SEED,
            )
        )
    return rows


class Command(BaseCommand):
    help = "Crea un historial de demostración (source=seed) para todas las ciudades."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=72, help="Horas hacia atrás (por defecto 72).")
        parser.add_argument("--seed", type=int, default=42, help="Semilla del generador aleatorio.")
        parser.add_argument("--anchor", help="Fecha final ISO 8601 (UTC). Por defecto, ahora.")
        parser.add_argument("--if-empty", action="store_true", help="No hace nada si ya hay datos.")

    def handle(self, *args, hours, seed, anchor, if_empty, **options):
        if if_empty and WeatherData.objects.exists():
            self.stdout.write("Ya hay datos: no se siembra.")
            return
        if not 1 <= hours <= 720:
            raise CommandError("--hours debe estar entre 1 y 720.")

        if anchor:
            try:
                end = datetime.fromisoformat(anchor)
            except ValueError:
                raise CommandError("--anchor debe ser una fecha ISO 8601, p. ej. 2026-11-26T12:00:00+00:00") from None
            if end.tzinfo is None:
                end = end.replace(tzinfo=dt_timezone.utc)
        else:
            end = timezone.now()
        end = end.astimezone(dt_timezone.utc)
        # Se alinea a la rejilla de 10 minutos.
        end = end.replace(minute=end.minute - end.minute % STEP_MINUTES, second=0, microsecond=0)

        rows = [row for city in CITIES for row in generate_city(city, end, hours, seed)]
        # Idempotente: reemplaza solo lo sembrado, no las lecturas reales.
        WeatherData.objects.filter(source=WeatherData.Source.SEED).delete()
        WeatherData.objects.bulk_create(rows, batch_size=2000)
        self.stdout.write(self.style.SUCCESS(f"{len(rows)} lecturas sembradas ({len(CITIES)} ciudades, {hours} h)."))
