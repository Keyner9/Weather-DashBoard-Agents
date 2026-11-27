from django.db import models
from django.db.models import Q


class WeatherData(models.Model):
    """Lectura del clima de una ciudad (una fila por consulta)."""

    class Source(models.TextChoices):
        OPENWEATHER = "openweather", "OpenWeather"
        OPEN_METEO = "open-meteo", "Open-Meteo"
        SEED = "seed", "Datos de demostración"

    # Nombre del catálogo (cities.py).
    city = models.CharField(max_length=100)
    temperature = models.FloatField(help_text="Grados Celsius")
    humidity = models.PositiveSmallIntegerField(help_text="Porcentaje, de 0 a 100")
    wind_speed = models.FloatField(help_text="Metros por segundo")
    # Momento de la consulta (UTC).
    timestamp = models.DateTimeField()
    # Origen del dato.
    source = models.CharField(max_length=20, choices=Source.choices)

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            # Última lectura, serie de tiempo y tabla filtrada por ciudad.
            models.Index(fields=["city", "-timestamp"], name="weather_city_ts_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(humidity__gte=0, humidity__lte=100),
                name="weather_humidity_0_100",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.city} {self.temperature}°C @ {self.timestamp:%Y-%m-%d %H:%M}"
