"""Herramientas del agente.

Reglas: argumentos validados con pydantic, ciudades solo del catálogo, consultas con el ORM
(sin SQL libre, sin shell, sin URLs) y toda la aritmética en la base de datos, no en el modelo.
Cada salida incluye la evidencia usada (ciudad, filtros, cantidad e ids).
"""
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from django.db.models import Avg, Count, Max, Min
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from apps.weather.cities import CITIES, get_city
from apps.weather.models import WeatherData

logger = logging.getLogger(__name__)

MAX_ROWS = 50
MAX_HOURS = 24 * 30
# Nombre que ve el modelo -> columna y unidad.
METRICS = {
    "temperatura": ("temperature", "°C"),
    "humedad": ("humidity", "%"),
    "viento": ("wind_speed", "m/s"),
}
OPERATIONS = {"promedio": "avg", "minimo": "min", "maximo": "max"}


class _Filters(BaseModel):
    """Ciudad y rango de tiempo, comunes a las dos herramientas."""

    model_config = ConfigDict(extra="forbid")

    ciudad: str
    desde: datetime | None = None
    hasta: datetime | None = None
    ultimas_horas: int | None = Field(default=None, ge=1, le=MAX_HOURS)

    @field_validator("ciudad")
    @classmethod
    def _known_city(cls, value: str) -> str:
        city = get_city(value)
        if city is None:
            valid = ", ".join(city.slug for city in CITIES)
            raise ValueError(f"ciudad fuera del catálogo. Válidas: {valid}")
        return city.name

    @field_validator("desde", "hasta")
    @classmethod
    def _utc(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value

    @model_validator(mode="after")
    def _consistent_range(self):
        if self.ultimas_horas is not None and (self.desde or self.hasta):
            raise ValueError("usa 'ultimas_horas' o 'desde'/'hasta', no ambos")
        if self.desde and self.hasta and self.desde > self.hasta:
            raise ValueError("'desde' no puede ser posterior a 'hasta'")
        return self

    def window(self, now: datetime) -> tuple[datetime | None, datetime | None]:
        if self.ultimas_horas is not None:
            return now - timedelta(hours=self.ultimas_horas), now
        return self.desde, self.hasta


class ConsultarClimaArgs(_Filters):
    limite: int = Field(default=10, ge=1, le=MAX_ROWS)


class CalcularEstadisticaArgs(_Filters):
    metrica: Literal["temperatura", "humedad", "viento"]
    operacion: Literal["promedio", "minimo", "maximo"] | None = None


def _queryset(args: _Filters, now: datetime):
    start, end = args.window(now)
    rows = WeatherData.objects.filter(city=args.ciudad)
    if start is not None:
        rows = rows.filter(timestamp__gte=start)
    if end is not None:
        rows = rows.filter(timestamp__lte=end)
    return rows, start, end


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if value else None


def _filters_out(args: _Filters, start, end) -> dict:
    return {"desde": _iso(start), "hasta": _iso(end)}


def consultar_clima(args: ConsultarClimaArgs, now: datetime) -> dict:
    rows, start, end = _queryset(args, now)
    total = rows.count()
    picked = list(rows.order_by("-timestamp")[: args.limite])
    return {
        "ciudad": args.ciudad,
        "filtros": _filters_out(args, start, end),
        "total_coincidencias": total,
        "devueltas": len(picked),
        "orden": "más recientes primero",
        "filas": [
            {
                "id": row.id,
                "timestamp": _iso(row.timestamp),
                "temperatura_c": row.temperature,
                "humedad_pct": row.humidity,
                "viento_m_s": row.wind_speed,
                "fuente": row.source,
            }
            for row in picked
        ],
        "sin_datos": total == 0,
        "evidencia": {"ciudad": args.ciudad, "registros": total, "ids": [row.id for row in picked]},
    }


def calcular_estadistica(args: CalcularEstadisticaArgs, now: datetime) -> dict:
    column, unit = METRICS[args.metrica]
    rows, start, end = _queryset(args, now)
    agg = rows.aggregate(
        muestras=Count("id"),
        avg=Avg(column),
        min=Min(column),
        max=Max(column),
        first=Min("timestamp"),
        last=Max("timestamp"),
    )
    n = agg["muestras"]
    wanted = [args.operacion] if args.operacion else list(OPERATIONS)
    result: dict[str, Any] = {
        "ciudad": args.ciudad,
        "metrica": args.metrica,
        "unidad": unit,
        "filtros": _filters_out(args, start, end),
        "muestras": n,
        "sin_datos": n == 0,
    }
    for name in wanted:
        value = agg[OPERATIONS[name]]
        result[name] = None if value is None else round(float(value), 2)
    result["primer_registro"] = _iso(agg["first"])
    result["ultimo_registro"] = _iso(agg["last"])
    result["evidencia"] = {
        "ciudad": args.ciudad,
        "registros": n,
        "desde_registro": _iso(agg["first"]),
        "hasta_registro": _iso(agg["last"]),
    }
    return result


TOOLS = {
    "consultar_clima": (ConsultarClimaArgs, consultar_clima),
    "calcular_estadistica": (CalcularEstadisticaArgs, calcular_estadistica),
}

_CITY_ENUM = [city.slug for city in CITIES]
_RANGE_PROPS = {
    "ciudad": {"type": "string", "enum": _CITY_ENUM, "description": "Ciudad del catálogo."},
    "desde": {"type": "string", "description": "Inicio del rango, ISO 8601 en UTC (ej. 2026-11-25T00:00:00Z)."},
    "hasta": {"type": "string", "description": "Fin del rango, ISO 8601 en UTC."},
    "ultimas_horas": {
        "type": "integer",
        "description": f"Alternativa a desde/hasta: las últimas N horas (1 a {MAX_HOURS}).",
    },
}

# Esquemas en el formato de funciones de OpenAI (LiteLLM los adapta a cada proveedor).
TOOL_SPECS = [
    {
        "type": "function",
        "function": {
            "name": "consultar_clima",
            "description": (
                "Devuelve lecturas guardadas de una ciudad, más recientes primero, con su id. "
                "Sirve para ver la última lectura o un rango de fechas. Sin 'desde', 'hasta' ni 'ultimas_horas' "
                "usa todo el histórico."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    **_RANGE_PROPS,
                    "limite": {"type": "integer", "description": f"Máximo de filas (1 a {MAX_ROWS}, por defecto 10)."},
                },
                "required": ["ciudad"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calcular_estadistica",
            "description": (
                "Calcula en la base de datos el promedio, mínimo y máximo de una métrica de una ciudad en un rango. "
                "Úsala siempre que haya que promediar, comparar o buscar extremos: no hagas cuentas tú."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    **_RANGE_PROPS,
                    "metrica": {"type": "string", "enum": list(METRICS), "description": "Métrica a calcular."},
                    "operacion": {
                        "type": "string",
                        "enum": list(OPERATIONS),
                        "description": "Opcional. Sin ella devuelve promedio, mínimo y máximo.",
                    },
                },
                "required": ["ciudad", "metrica"],
            },
        },
    },
]


def _clip(text: str, limit: int = 300) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def run_tool(name: str, raw_arguments: str | dict | None, now: datetime | None = None) -> tuple[bool, dict, dict]:
    """Ejecuta una herramienta pedida por el modelo. Nunca lanza: los fallos vuelven como salida.

    Devuelve (ok, salida, argumentos). Un error de validación se le devuelve al modelo para que
    pida el dato que falta en vez de inventarlo.
    """
    now = now or datetime.now(timezone.utc)
    if name not in TOOLS:
        return False, {"error": "herramienta_desconocida", "detalle": _clip(f"No existe la herramienta {name[:40]!r}.")}, {}

    args_model, handler = TOOLS[name]
    try:
        raw = json.loads(raw_arguments) if isinstance(raw_arguments, str) and raw_arguments.strip() else (raw_arguments or {})
        if not isinstance(raw, dict):
            raise ValueError("los argumentos deben ser un objeto JSON")
    except ValueError as exc:
        return False, {"error": "argumentos_invalidos", "detalle": _clip(str(exc))}, {}

    try:
        args = args_model.model_validate(raw)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(map(str, e['loc'])) or 'argumentos'}: {e['msg']}" for e in exc.errors())
        return False, {"error": "argumentos_invalidos", "detalle": _clip(problems)}, raw

    try:
        return True, handler(args, now), args.model_dump(mode="json", exclude_none=True)
    except Exception:
        logger.exception("agente: falla la herramienta %s", name)
        return False, {"error": "error_interno", "detalle": "La herramienta falló. Intenta de nuevo."}, args.model_dump(mode="json", exclude_none=True)
