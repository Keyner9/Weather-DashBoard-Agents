from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.weather.consumers import WEATHER_GROUP


class Command(BaseCommand):
    help = "Publica un evento de prueba en el canal WebSocket."

    def handle(self, *args, **options):
        layer = get_channel_layer()
        payload = {
            "id": 0,
            "city": "Test",
            "temperature": 21.5,
            "humidity": 60,
            "wind_speed": 3.2,
            "timestamp": timezone.now().isoformat(),
        }
        # group_send es async: desde código síncrono se envuelve con async_to_sync.
        async_to_sync(layer.group_send)(WEATHER_GROUP, {"type": "weather.created", "data": payload})
        self.stdout.write(self.style.SUCCESS("Evento weather.created enviado."))
