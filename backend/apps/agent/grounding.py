"""Revisión de la respuesta: toda cifra con unidad debe aparecer en la salida de una herramienta."""
import re

# 28,8 °C | 63 % | 4.5 m/s | 30 grados
_FIGURE = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*(?:°\s*C?|%|m/s|grados|por ciento)", re.IGNORECASE)
_NUMBER = re.compile(r"-?\d+(?:\.\d+)?")


def _to_float(text: str) -> float:
    return float(text.replace(",", "."))


def figures_in(answer: str) -> list[float]:
    """Cifras con unidad que menciona la respuesta."""
    return [_to_float(match) for match in _FIGURE.findall(answer)]


def _numbers_in(value) -> set[float]:
    """Todos los números de una salida de herramienta (valores y números dentro de textos)."""
    found: set[float] = set()
    if isinstance(value, bool):
        return found
    if isinstance(value, (int, float)):
        found.add(float(value))
    elif isinstance(value, str):
        found.update(float(n) for n in _NUMBER.findall(value))
    elif isinstance(value, dict):
        for item in value.values():
            found |= _numbers_in(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            found |= _numbers_in(item)
    return found


def ungrounded_figures(answer: str, tool_outputs: list[dict]) -> list[float]:
    """Cifras de la respuesta que no coinciden con ninguna salida de herramienta.

    Se acepta el redondeo del modelo a 0 o 1 decimal (28,76 -> 28,8 o 29).
    """
    grounded: set[float] = set()
    for output in tool_outputs:
        grounded |= _numbers_in(output)

    def matches(figure: float) -> bool:
        return any(abs(figure - value) <= 0.051 or round(value) == figure for value in grounded)

    return [figure for figure in figures_in(answer) if not matches(figure)]


_ELLIPSIS = re.compile(r"…|\.{3}")
_INVISIBLE = re.compile("[\u200b\u2060\ufeff]")


def looks_garbled(text: str) -> bool:
    """Detecta la salida rota que a veces da un modelo de razonamiento: puntos suspensivos en
    cadena o caracteres invisibles. Una respuesta normal casi nunca tiene cuatro."""
    return len(_ELLIPSIS.findall(text)) >= 4 or len(_INVISIBLE.findall(text)) >= 3
