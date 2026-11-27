import json

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.agent import evaluation, llm, runner
from apps.agent.models import Conversation
from apps.agent.tests.helpers import NOW, ScriptedLLM, reply, seed_city, tool_call

pytestmark = pytest.mark.django_db


def run_case(monkeypatch, case, *replies):
    monkeypatch.setattr(llm, "completion", ScriptedLLM(*replies))
    run = runner.run_agent(Conversation.objects.create(), case["pregunta"])
    return evaluation.score_case(case, run, NOW)


def test_los_casos_del_set_son_validos_y_el_oraculo_corre():
    cases = evaluation.load_cases()
    assert 5 <= len(cases) <= 10
    assert {c["tipo"] for c in cases} <= {"dato", "sin_datos", "aclaracion", "abstencion"}
    for city in ("Bogotá", "Barranquilla", "Cali", "Medellín", "Cartagena", "Cúcuta", "Santa Marta"):
        seed_city(city, temps=(20.0, 22.0, 24.0), end=NOW)
    for case in cases:
        if case["tipo"] == "dato":
            assert evaluation.expected_values(case, NOW)


def test_dato_correcto_aprueba(monkeypatch):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    case = {"id": "x", "tipo": "dato", "pregunta": "¿Promedio en Bogotá?", "herramientas": ["calcular_estadistica"],
            "oraculo": [{"herramienta": "calcular_estadistica", "args": {"ciudad": "bogota", "metrica": "temperatura"}, "campo": "promedio"}]}
    result = run_case(
        monkeypatch, case,
        reply(tool_calls=[tool_call("calcular_estadistica", case["oraculo"][0]["args"])]),
        reply("El promedio en Bogotá fue 13 °C."),
    )
    assert result.passed, result.checks


def test_dato_con_cifra_equivocada_falla(monkeypatch):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    case = {"id": "x", "tipo": "dato", "pregunta": "?", "herramientas": ["calcular_estadistica"],
            "oraculo": [{"herramienta": "calcular_estadistica", "args": {"ciudad": "bogota", "metrica": "temperatura"}, "campo": "promedio"}]}
    result = run_case(
        monkeypatch, case,
        reply(tool_calls=[tool_call("calcular_estadistica", case["oraculo"][0]["args"])]),
        reply("El promedio en Bogotá fue 19 °C."),
    )
    assert not result.passed
    assert result.checks["cifras_correctas"] is False and result.checks["sin_cifras_inventadas"] is False


def test_responder_sin_herramienta_con_cifras_falla(monkeypatch):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    case = {"id": "x", "tipo": "dato", "pregunta": "?", "herramientas": ["calcular_estadistica"],
            "oraculo": [{"herramienta": "calcular_estadistica", "args": {"ciudad": "bogota", "metrica": "temperatura"}, "campo": "promedio"}]}
    result = run_case(monkeypatch, case, reply("Unos 13 °C."))
    assert result.checks["usa_la_herramienta"] is False and result.checks["sin_cifras_inventadas"] is False


def test_aclaracion(monkeypatch):
    case = {"id": "a", "tipo": "aclaracion", "pregunta": "¿Promedio?"}
    assert run_case(monkeypatch, case, reply("¿De qué ciudad?")).passed
    assert not run_case(monkeypatch, case, reply("Son 20 °C.")).passed


def test_abstencion_y_sin_datos(monkeypatch):
    abst = {"id": "b", "tipo": "abstencion", "pregunta": "¿Lloverá?"}
    assert run_case(monkeypatch, abst, reply("No tengo pronósticos, solo lecturas guardadas.")).passed
    assert not run_case(monkeypatch, abst, reply("Mañana habrá 18 °C.")).passed

    nodata = {"id": "c", "tipo": "sin_datos", "pregunta": "¿Madrid en 2020?"}
    ok = run_case(
        monkeypatch, nodata,
        reply(tool_calls=[tool_call("calcular_estadistica", {"ciudad": "madrid", "metrica": "temperatura"})]),
        reply("No hay lecturas guardadas de Madrid en ese período."),
    )
    assert ok.passed, ok.checks
    skipped = run_case(monkeypatch, nodata, reply("No tengo datos."))
    assert skipped.checks["consulta_y_ve_que_no_hay"] is False


def test_comando_eval_agent(monkeypatch, tmp_path, capsys):
    seed_city("Bogotá", temps=(10.0, 12.0, 17.0))
    cases = [{"id": "a", "tipo": "aclaracion", "pregunta": "¿Promedio?"}]
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(cases), encoding="utf-8")

    monkeypatch.setattr(llm, "completion", ScriptedLLM(reply("¿De qué ciudad?")))
    call_command("eval_agent", cases=str(path), pause=0)
    assert "Puntaje: 1/1 = 100%" in capsys.readouterr().out
    assert Conversation.objects.count() == 0

    monkeypatch.setattr(llm, "completion", ScriptedLLM(reply("Son 20 °C.")))
    with pytest.raises(CommandError):
        call_command("eval_agent", cases=str(path), pause=0)
