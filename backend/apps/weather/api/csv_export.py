"""Exportación a CSV en streaming."""
import csv
from collections.abc import Iterator

from django.db.models import QuerySet

HEADER = ["id", "city", "temperature", "humidity", "wind_speed", "timestamp", "source"]
MAX_ROWS = 50_000
BOM = "\ufeff"  # Excel abre UTF-8 con acentos

# Texto que empieza así se interpretaría como fórmula en Excel y Sheets.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize(value):
    """Neutraliza fórmulas en celdas de texto; los números no cambian."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


class _Echo:
    """Buffer falso: devuelve el texto en vez de guardarlo."""

    def write(self, value: str) -> str:
        return value


def stream_rows(queryset: QuerySet) -> Iterator[str]:
    from apps.weather.services import serialize_reading  # import tardío: evita ciclo

    writer = csv.writer(_Echo())
    yield BOM + writer.writerow(HEADER)
    for row in queryset.order_by("-timestamp", "-id")[:MAX_ROWS].iterator(chunk_size=2000):
        data = serialize_reading(row)
        yield writer.writerow([neutralize(data[column]) for column in HEADER])
