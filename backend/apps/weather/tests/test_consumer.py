from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.test import override_settings

from apps.weather.consumers import WEATHER_GROUP, WeatherConsumer

# Channel layer en memoria: no requiere Redis.
IN_MEMORY_LAYER = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
def test_el_consumer_entrega_los_eventos_del_grupo_y_responde_ping(monkeypatch):
    # Channels cierra conexiones de la DB en cada mensaje; este test no la usa.
    monkeypatch.setattr("channels.db.close_old_connections", lambda: None)

    async def scenario():
        communicator = WebsocketCommunicator(WeatherConsumer.as_asgi(), "/ws/weather/")
        connected, _ = await communicator.connect()
        assert connected
        assert await communicator.receive_json_from() == {"type": "connection.ready"}

        # Un evento publicado en el grupo llega al cliente.
        await get_channel_layer().group_send(
            WEATHER_GROUP, {"type": "weather.created", "data": {"id": 1, "city": "Bogotá"}}
        )
        assert await communicator.receive_json_from() == {
            "type": "weather.created",
            "data": {"id": 1, "city": "Bogotá"},
        }

        await communicator.send_json_to({"type": "ping"})
        assert await communicator.receive_json_from() == {"type": "pong"}

        # Todo lo que no sea ping se ignora.
        await communicator.send_json_to({"type": "borrar-todo"})
        assert await communicator.receive_nothing()

        await communicator.disconnect()

    async_to_sync(scenario)()
