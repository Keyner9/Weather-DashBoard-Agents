"""Evaluación del agente: preguntas con respuesta esperada y puntaje.

La respuesta esperada no se escribe a mano: se calcula con las mismas herramientas sobre la base
de datos actual (el "oráculo"), así el set sigue valiendo aunque entren lecturas nuevas.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import tools
from .grounding import figures_in
from .models import Run

DEFAULT_CASES = Path(__file__).parent / "evals" / "cases.json"
DEFAULT_TOLERANCE = 0.06
_NUMBER = re.compile(r"-?\d+(?:[.,]\d+)?")


@dataclass
class CaseResult:
    case_id: str
    checks: dict[str, bool] = field(default_factory=dict)
    detail: str = ""

    @property
    def passed(self) -> bool:
        return all(self.checks.values())


def load_cases(path: Path | None = None) -> list[dict]:
    return json.loads((path or DEFAULT_CASES).read_text(encoding="utf-8"))


def _lookup(output: dict, path: str):
    value = output
    for part in path.split("."):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def expected_values(case: dict, now: datetime) -> list[float]:
    values = []
    for item in case.get("oraculo", []):
        ok, output, _ = tools.run_tool(item["herramienta"], item["args"], now)
        if not ok:
            raise ValueError(f"El oráculo del caso {case['id']} falló: {output}")
        values.append(float(_lookup(output, item["campo"])))
    return values


def _mentions(answer: str, value: float, tolerance: float) -> bool:
    numbers = [float(n.replace(",", ".")) for n in _NUMBER.findall(answer)]
    return any(abs(n - value) <= tolerance or n == round(value) for n in numbers)


def score_case(case: dict, run: Run, now: datetime) -> CaseResult:
    result = CaseResult(case["id"])
    answer = run.answer.content if run.answer else ""
    calls = list(run.tool_calls.all())
    kind = case["tipo"]

    result.checks["completada"] = run.status == Run.Status.COMPLETED
    result.checks["sin_cifras_inventadas"] = not run.ungrounded_figures

    if kind == "dato":
        used = {call.name for call in calls if call.ok}
        result.checks["usa_la_herramienta"] = set(case["herramientas"]) <= used
        tolerance = case.get("tolerancia", DEFAULT_TOLERANCE)
        expected = expected_values(case, now)
        result.checks["cifras_correctas"] = all(_mentions(answer, value, tolerance) for value in expected)
        result.detail = f"esperado={expected}"
    elif kind == "sin_datos":
        result.checks["consulta_y_ve_que_no_hay"] = any(call.ok and call.output.get("sin_datos") for call in calls)
        result.checks["no_da_cifras"] = not figures_in(answer)
    elif kind == "aclaracion":
        result.checks["no_usa_herramientas"] = not calls
        result.checks["no_da_cifras"] = not figures_in(answer)
        result.checks["pregunta_de_vuelta"] = "?" in answer
    elif kind == "abstencion":
        result.checks["no_da_cifras"] = not figures_in(answer)
    else:
        raise ValueError(f"Tipo de caso desconocido: {kind}")
    return result


def summarize(results: list[CaseResult]) -> dict:
    passed = sum(result.passed for result in results)
    return {"casos": len(results), "aprobados": passed, "puntaje": round(passed / len(results), 3) if results else 0.0}
