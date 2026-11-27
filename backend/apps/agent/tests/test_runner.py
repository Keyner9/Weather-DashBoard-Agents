import pytest
from django.test import override_settings

from apps.agent import llm, runner
from apps.agent.models import Conversation, Message, Run, ToolCall
from apps.agent.tests.helpers import ScriptedLLM, reply, seed_city, tool_call

pytestmark = pytest.mark.django_db


@pytest.fixture
def conversation():
    return Conversation.objects.create()


def use(monkeypatch, *replies):
    fake = ScriptedLLM(*replies)
    monkeypatch.setattr(llm, "completion", fake)
    return fake


def test_pregunta_con_herramienta_guarda_todo(monkeypatch, conversation):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    fake = use(
        monkeypatch,
        reply(tool_calls=[tool_call("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura"})]),
        reply("En Bogotá el promedio fue 13 °C con 3 lecturas."),
    )
    run = runner.run_agent(conversation, "¿Temperatura promedio en Bogotá?")

    assert run.status == Run.Status.COMPLETED and run.ungrounded_figures == []
    assert run.answer.content.startswith("En Bogotá")
    call = ToolCall.objects.get(run=run)
    assert call.name == "calcular_estadistica" and call.ok and call.output["promedio"] == 13.0
    assert conversation.messages.count() == 2
    # El modelo recibió la salida de la herramienta antes de responder.
    second = fake.received[1]
    assert second[-1]["role"] == "tool" and '"promedio": 13.0' in second[-1]["content"]
    assert fake.received[0][0]["role"] == "system" and "calcular_estadistica" in fake.received[0][0]["content"]


def test_cifra_inventada_se_marca_en_el_run(monkeypatch, conversation):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    use(
        monkeypatch,
        reply(tool_calls=[tool_call("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura"})]),
        reply("El promedio fue 22,5 °C."),
    )
    run = runner.run_agent(conversation, "¿Promedio en Bogotá?")
    assert run.status == Run.Status.COMPLETED and run.ungrounded_figures == [22.5]


def test_pide_aclaracion_sin_llamar_herramientas(monkeypatch, conversation):
    use(monkeypatch, reply("¿De qué ciudad quieres el promedio?"))
    run = runner.run_agent(conversation, "¿Cuál es la temperatura promedio?")
    assert run.status == Run.Status.COMPLETED and not run.tool_calls.exists()


def test_error_de_validacion_vuelve_al_modelo_y_se_registra(monkeypatch, conversation):
    fake = use(
        monkeypatch,
        reply(tool_calls=[tool_call("consultar_clima", {"ciudad": "tokio"})]),
        reply("Tokio no está en el catálogo, no tengo datos de esa ciudad."),
    )
    run = runner.run_agent(conversation, "¿Clima en Tokio?")
    call = run.tool_calls.get()
    assert not call.ok and call.output["error"] == "argumentos_invalidos"
    assert "argumentos_invalidos" in fake.received[1][-1]["content"]
    assert run.status == Run.Status.COMPLETED


def test_sin_datos_se_le_informa_al_modelo(monkeypatch, conversation):
    fake = use(
        monkeypatch,
        reply(tool_calls=[tool_call("calcular_estadistica", {"ciudad": "madrid", "metrica": "temperatura"})]),
        reply("No hay lecturas guardadas de Madrid."),
    )
    run = runner.run_agent(conversation, "¿Promedio en Madrid?")
    assert run.tool_calls.get().output["sin_datos"] is True
    assert '"sin_datos": true' in fake.received[1][-1]["content"]


def test_varias_herramientas_en_un_paso(monkeypatch, conversation):
    seed_city("Bogotá", temps=(10.0,))
    seed_city("Cali", temps=(30.0,))
    use(
        monkeypatch,
        reply(
            tool_calls=[
                tool_call("calcular_estadistica", {"ciudad": "bogota", "metrica": "temperatura", "operacion": "promedio"}, "a"),
                tool_call("calcular_estadistica", {"ciudad": "cali", "metrica": "temperatura", "operacion": "promedio"}, "b"),
            ]
        ),
        reply("Cali (30 °C) es más cálida que Bogotá (10 °C)."),
    )
    run = runner.run_agent(conversation, "Compara Bogotá y Cali")
    assert [c.output["ciudad"] for c in run.tool_calls.all()] == ["Bogotá", "Cali"]
    assert run.ungrounded_figures == []


@pytest.mark.parametrize(
    "error,code",
    [
        (llm.LLMError("llm_timeout", "El modelo tardó demasiado."), "llm_timeout"),
        (llm.LLMError("llm_auth", "Sin clave."), "llm_auth"),
        (RuntimeError("secreto sk-123"), "internal_error"),
    ],
)
def test_fallo_del_modelo_queda_visible_y_seguro(monkeypatch, conversation, error, code):
    use(monkeypatch, error)
    run = runner.run_agent(conversation, "hola")
    assert run.status == Run.Status.FAILED and run.error_code == code
    assert "sk-123" not in run.answer.content
    assert conversation.messages.filter(role=Message.Role.ASSISTANT).count() == 1


@override_settings(LLM_MAX_STEPS=2)
def test_limite_de_pasos(monkeypatch, conversation):
    loop = reply(tool_calls=[tool_call("consultar_clima", {"ciudad": "bogota"})])
    use(monkeypatch, loop, loop)
    run = runner.run_agent(conversation, "¿?")
    assert run.status == Run.Status.FAILED and run.error_code == "max_steps"
    assert run.tool_calls.count() == 2


def test_el_historial_se_envia_como_contexto(monkeypatch, conversation):
    fake = use(monkeypatch, reply("Hola."), reply("Bogotá."))
    runner.run_agent(conversation, "Hola")
    runner.run_agent(conversation, "¿Y la ciudad?")
    roles = [m["role"] for m in fake.received[1]]
    assert roles == ["system", "user", "assistant", "user"]


def test_modelo_sin_configurar(settings, conversation):
    settings.LLM_MODEL = ""
    run = runner.run_agent(conversation, "hola")
    assert run.status == Run.Status.FAILED and run.error_code == "llm_not_configured"


def test_litellm_traduce_errores_sin_filtrar_texto(settings, conversation, monkeypatch):
    import litellm

    def boom(**kwargs):
        raise litellm.AuthenticationError("clave sk-SECRETA inválida", "groq", "m")

    monkeypatch.setattr(litellm, "completion", boom)
    run = runner.run_agent(conversation, "hola")
    assert run.error_code == "llm_auth"
    assert "SECRETA" not in run.answer.content


def test_litellm_recibe_el_modelo_configurado(settings, conversation, monkeypatch):
    import litellm

    seen = {}

    def fake(**kwargs):
        seen.update(kwargs)
        return reply("Listo.")

    settings.LLM_MODEL = "gemini/gemini-2.5-flash"
    monkeypatch.setattr(litellm, "completion", fake)
    run = runner.run_agent(conversation, "hola")
    assert run.status == Run.Status.COMPLETED
    assert seen["model"] == "gemini/gemini-2.5-flash" and seen["temperature"] == settings.LLM_TEMPERATURE and seen["tools"]
    # num_retries de LiteLLM exige el paquete tenacity, que no está instalado.
    assert "num_retries" not in seen


def test_un_fallo_pasajero_se_reintenta(settings, conversation, monkeypatch):
    import litellm

    monkeypatch.setattr(llm, "RETRY_PAUSE_SECONDS", 0)
    attempts = []

    def flaky(**kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise litellm.RateLimitError("429", "groq", "m")
        return reply("Listo.")

    monkeypatch.setattr(litellm, "completion", flaky)
    run = runner.run_agent(conversation, "hola")
    assert run.status == Run.Status.COMPLETED and len(attempts) == 2


def test_si_los_reintentos_tambien_fallan_el_error_queda_visible(settings, conversation, monkeypatch):
    import litellm

    monkeypatch.setattr(llm, "RETRY_PAUSE_SECONDS", 0)
    calls = []

    def always(**kwargs):
        calls.append(1)
        raise litellm.RateLimitError("429", "groq", "m")

    monkeypatch.setattr(litellm, "completion", always)
    run = runner.run_agent(conversation, "hola")
    assert run.error_code == "llm_rate_limited" and len(calls) == llm.MAX_ATTEMPTS


def test_un_error_de_autenticacion_no_se_reintenta(settings, conversation, monkeypatch):
    import litellm

    calls = []

    def bad_key(**kwargs):
        calls.append(1)
        raise litellm.AuthenticationError("401", "groq", "m")

    monkeypatch.setattr(litellm, "completion", bad_key)
    runner.run_agent(conversation, "hola")
    assert len(calls) == 1


def test_el_registro_no_incluye_la_clave(settings, conversation, monkeypatch, caplog):
    import litellm

    monkeypatch.setenv("GROQ_API_KEY", "gsk_clave_muy_secreta")

    def boom(**kwargs):
        raise RuntimeError("fallo con gsk_clave_muy_secreta en el texto")

    monkeypatch.setattr(litellm, "completion", boom)
    with caplog.at_level("ERROR"):
        runner.run_agent(conversation, "hola")
    assert "gsk_clave_muy_secreta" not in caplog.text and "***" in caplog.text


def test_se_espera_lo_que_pide_el_proveedor():
    import litellm

    groq = litellm.RateLimitError("Rate limit reached. Please try again in 1.62s. Need more tokens?", "groq", "m")
    assert llm._wait_hint(groq) == 1.62
    assert llm._pause_for(groq, 0) == 2.12
    assert llm._wait_hint(litellm.RateLimitError("try again in 7m12s", "groq", "m")) == 432
    assert llm._wait_hint(litellm.RateLimitError("try again in 850ms", "groq", "m")) == 0.85
    assert llm._wait_hint(litellm.RateLimitError("Please retry in 12.5s.", "gemini", "m")) == 12.5
    assert llm._wait_hint(litellm.RateLimitError("429", "groq", "m")) is None
    # Sin pista, la espera crece con cada intento; con pista enorme, se corta en el tope.
    assert llm._pause_for(litellm.RateLimitError("429", "groq", "m"), 1) == llm.RETRY_PAUSE_SECONDS * 2
    assert llm._pause_for(litellm.RateLimitError("try again in 7m12s", "groq", "m"), 0) == llm.MAX_WAIT_SECONDS


def test_gemini_3_no_recibe_temperature_y_todos_reciben_razonamiento_bajo(settings, conversation, monkeypatch):
    import litellm

    seen = []
    monkeypatch.setattr(litellm, "completion", lambda **kw: seen.append(kw) or reply("Listo."))
    settings.LLM_MODEL = "gemini/gemini-3.8-flash"
    runner.run_agent(conversation, "hola")
    settings.LLM_MODEL = "groq/openai/gpt-oss-120b"
    runner.run_agent(conversation, "hola")
    assert "temperature" not in seen[0] and seen[1]["temperature"] == settings.LLM_TEMPERATURE
    assert seen[0]["reasoning_effort"] == seen[1]["reasoning_effort"] == "low"
    assert seen[1]["max_tokens"] == settings.LLM_MAX_TOKENS


GARBLED = "Barranquilla, 2024… ? No . La respuesta… La … … … ... ..."


def test_una_respuesta_ilegible_se_pide_otra_vez(settings, conversation, monkeypatch):
    llm_fake = ScriptedLLM(reply(GARBLED), reply("Barranquilla está disponible."))
    monkeypatch.setattr(llm, "completion", llm_fake)
    run = runner.run_agent(conversation, "hola")
    assert run.status == Run.Status.COMPLETED
    assert run.answer.content == "Barranquilla está disponible." and GARBLED not in run.answer.content


def test_si_la_respuesta_sigue_ilegible_el_run_falla_sin_mostrarla(settings, conversation, monkeypatch):
    monkeypatch.setattr(llm, "completion", ScriptedLLM(reply(GARBLED), reply(GARBLED)))
    run = runner.run_agent(conversation, "hola")
    assert run.status == Run.Status.FAILED and run.error_code == "llm_bad_response"
    assert "…" not in run.answer.content
