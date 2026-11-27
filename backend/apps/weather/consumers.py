from channels.generic.websocket import AsyncJsonWebsocketConsumer

# Todos los clientes comparten un grupo; el front filtra por ciudad.
WEATHER_GROUP = "weather"


class WeatherConsumer(AsyncJsonWebsocketConsumer):
    """Conexión de un cliente. Solo lectura: el servidor emite, el cliente escucha."""

    async def connect(self):
        await self.channel_layer.group_add(WEATHER_GROUP, self.channel_name)
        await self.accept()
        await self.send_json({"type": "connection.ready"})

    async def disconnect(self, code):
        await self.channel_layer.group_discard(WEATHER_GROUP, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # Único mensaje aceptado: ping, para detectar conexiones muertas.
        if isinstance(content, dict) and content.get("type") == "ping":
            await self.send_json({"type": "pong"})

    async def weather_created(self, event):
        """Handler de "weather.created" (el punto del tipo pasa a guion bajo)."""
        await self.send_json({"type": "weather.created", "data": event["data"]})
