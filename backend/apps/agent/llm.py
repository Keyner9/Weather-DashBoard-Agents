"""Único punto de contacto con LiteLLM: cambiar de modelo es cambiar LLM_MODEL, sin tocar código."""
import logging
import os
import re
import time

from django.conf import settings

# Usa la tabla de precios incluida en el paquete: no descarga nada al importar.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

logger = logging.getLogger(__name__)

RETRY_PAUSE_SECONDS = 1.5  # espera base si el proveedor no dice cuánto esperar
MAX_ATTEMPTS = 3
MAX_WAIT_SECONDS = 20.0  # tope por espera: la petición completa debe caber en el timeout de nginx
_WAIT_HINT = re.compile(r"(?:try again|retry) in\s+(?:(\d+)m(?!s))?\s*(?:(\d+(?:\.\d+)?)s)?\s*(?:(\d+(?:\.\d+)?)ms)?", re.IGNORECASE)


class LLMError(Exception):
    """Fallo del modelo con un código estable y un mensaje seguro para mostrar al usuario."""

    def __init__(self, code: str, message: str):
        super().__init__(code)
        self.code = code
        self.message = message


def _redact(text: str) -> str:
    """Quita de un texto cualquier clave de API cargada en el entorno antes de registrarlo."""
    for name, value in os.environ.items():
        if name.endswith("_API_KEY") and len(value) >= 8:
            text = text.replace(value, "***")
    return text


def _is_transient(exc: Exception) -> bool:
    import litellm

    return isinstance(exc, (litellm.RateLimitError, litellm.Timeout, litellm.APIConnectionError, litellm.ServiceUnavailableError, litellm.InternalServerError))


def _wait_hint(exc: Exception) -> float | None:
    """Segundos que el proveedor pide esperar ("Please try again in 1.62s"), si lo dice."""
    match = _WAIT_HINT.search(str(exc))
    if not match or not any(match.groups()):
        return None
    minutes, seconds, millis = match.groups()
    return int(minutes or 0) * 60 + float(seconds or 0) + float(millis or 0) / 1000


def _pause_for(exc: Exception, attempt: int) -> float:
    hint = _wait_hint(exc)
    wait = hint + 0.5 if hint is not None else RETRY_PAUSE_SECONDS * (attempt + 1)
    return min(wait, MAX_WAIT_SECONDS)


def _classify(exc: Exception) -> LLMError:
    import litellm

    mapping = (
        (litellm.AuthenticationError, "llm_auth", "El servidor no tiene una clave válida para el modelo."),
        (litellm.RateLimitError, "llm_rate_limited", "El modelo está recibiendo demasiadas solicitudes. Intenta en un momento."),
        (litellm.Timeout, "llm_timeout", "El modelo tardó demasiado en responder. Intenta de nuevo."),
        (litellm.NotFoundError, "llm_model_not_found", "El modelo configurado no existe en el proveedor."),
        (litellm.APIConnectionError, "llm_unreachable", "No se pudo conectar con el proveedor del modelo."),
    )
    for exc_type, code, message in mapping:
        if isinstance(exc, exc_type):
            return LLMError(code, message)
    return LLMError("llm_error", "El modelo no pudo responder. Intenta de nuevo.")


def completion(messages: list[dict], tools: list[dict]):
    """Una llamada al modelo con herramientas. Lanza LLMError; nunca deja pasar texto del proveedor."""
    if not settings.LLM_MODEL:
        raise LLMError("llm_not_configured", "No hay un modelo configurado (LLM_MODEL).")
    import litellm

    litellm.drop_params = True  # parámetros que un proveedor no soporta se omiten
    kwargs = {}
    if settings.LLM_API_BASE:
        kwargs["api_base"] = settings.LLM_API_BASE
    call = dict(
        model=settings.LLM_MODEL,
        messages=messages,
        tools=tools,
        tool_choice="auto",
        timeout=settings.LLM_TIMEOUT,
        max_tokens=settings.LLM_MAX_TOKENS,
        **kwargs,
    )
    # Gemini 3.x retiró temperature: se envía solo a los demás modelos.
    if not settings.LLM_MODEL.startswith("gemini/gemini-3"):
        call["temperature"] = settings.LLM_TEMPERATURE
    # Menos razonamiento = menos tokens por pregunta (los planes gratis limitan tokens por minuto).
    if settings.LLM_REASONING_EFFORT:
        call["reasoning_effort"] = settings.LLM_REASONING_EFFORT
    # Reintentos propios para fallos pasajeros (límite de uso, red, 5xx), esperando lo que pide el
    # proveedor. No se usa num_retries de LiteLLM: exige el paquete tenacity.
    for attempt in range(MAX_ATTEMPTS):
        try:
            return litellm.completion(**call)
        except Exception as exc:
            if attempt < MAX_ATTEMPTS - 1 and _is_transient(exc):
                pause = _pause_for(exc, attempt)
                logger.warning("agente: fallo pasajero del modelo, tipo=%s; reintento en %.1fs", type(exc).__name__, pause)
                time.sleep(pause)
                continue
            # Se registra el tipo y un resumen sin claves; al usuario nunca le llega el texto del proveedor.
            logger.error("agente: falla el modelo %s tipo=%s detalle=%s", settings.LLM_MODEL, type(exc).__name__, _redact(str(exc))[:300])
            raise _classify(exc) from None
