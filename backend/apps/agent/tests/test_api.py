import uuid

import pytest
from rest_framework.test import APIClient

from apps.agent import llm
from apps.agent.models import Conversation
from apps.agent.tests.helpers import ScriptedLLM, reply, seed_city, tool_call

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return APIClient()


def use(monkeypatch, *replies):
    monkeypatch.setattr(llm, "completion", ScriptedLLM(*replies))


def test_chat_responde_con_evidencia_y_se_puede_recargar(client, monkeypatch):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    use(
        monkeypatch,
        reply(tool_calls=[tool_call("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura"})]),
        reply("Promedio en Bogotá: 13 °C (3 lecturas)."),
    )
    response = client.post("/api/agent/chat/", {"message": "¿Promedio en Bogotá?"}, format="json")
    assert response.status_code == 200
    body = response.json()
    user, assistant = body["messages"]
    assert user["role"] == "user" and assistant["role"] == "assistant"
    run = assistant["run"]
    assert run["status"] == "completed" and run["ungrounded_figures"] == []
    assert run["tool_calls"][0]["name"] == "calcular_estadistica"
    assert run["tool_calls"][0]["output"]["evidencia"]["registros"] == 3

    history = client.get(f"/api/agent/conversations/{body['conversation_id']}/").json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant"]
    assert history["messages"][1]["run"]["tool_calls"][0]["arguments"]["ciudad"] == "Bogotá"


def test_segunda_pregunta_usa_la_misma_conversacion(client, monkeypatch):
    use(monkeypatch, reply("Hola"), reply("Sigo aquí"))
    first = client.post("/api/agent/chat/", {"message": "hola"}, format="json").json()
    second = client.post("/api/agent/chat/", {"message": "otra", "conversation_id": first["conversation_id"]}, format="json").json()
    assert second["conversation_id"] == first["conversation_id"]
    assert Conversation.objects.count() == 1
    history = client.get(f"/api/agent/conversations/{first['conversation_id']}/").json()
    assert len(history["messages"]) == 4


def test_falla_del_modelo_responde_200_con_run_fallido(client, monkeypatch):
    use(monkeypatch, llm.LLMError("llm_rate_limited", "El modelo está saturado."))
    body = client.post("/api/agent/chat/", {"message": "hola"}, format="json").json()
    answer = body["messages"][1]
    assert answer["run"]["status"] == "failed" and answer["run"]["error_code"] == "llm_rate_limited"
    assert answer["content"] == "El modelo está saturado."


@pytest.mark.parametrize(
    "payload,code",
    [
        ({}, "empty_message"),
        ({"message": "   "}, "empty_message"),
        ({"message": 123}, "empty_message"),
        ({"message": "x" * 501}, "message_too_long"),
        ({"message": "hola", "conversation_id": "no-es-uuid"}, "invalid_conversation_id"),
        ({"message": "hola", "conversation_id": str(uuid.uuid4())}, "conversation_not_found"),
    ],
)
def test_entradas_invalidas(client, payload, code):
    response = client.post("/api/agent/chat/", payload, format="json")
    assert response.status_code == 400 and response.json()["error"]["code"] == code


def test_conversacion_inexistente(client):
    response = client.get(f"/api/agent/conversations/{uuid.uuid4()}/")
    assert response.status_code == 400 and response.json()["error"]["code"] == "conversation_not_found"


def test_limite_de_uso(client, monkeypatch, settings):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_RATES": {**settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"], "agent": "2/min"}}
    from apps.agent.views import AgentRateThrottle

    monkeypatch.setattr(AgentRateThrottle, "THROTTLE_RATES", settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"])
    use(monkeypatch, reply("a"), reply("b"), reply("c"))
    codes = [client.post("/api/agent/chat/", {"message": "hola"}, format="json").status_code for _ in range(3)]
    assert codes == [200, 200, 429]
