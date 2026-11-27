"""Errores de la API con formato único: {"error": {"code": "...", "message": "..."}}."""
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.views import exception_handler as drf_exception_handler


class InvalidParam(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "invalid_param"
    default_detail = "Parámetro inválido."


class ProviderUnavailable(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "provider_unavailable"
    default_detail = "El proveedor de clima no respondió. Intenta de nuevo en un momento."


class RefreshBusy(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "refresh_in_progress"
    default_detail = "Ya hay una actualización en curso para esa ciudad."


def exception_handler(exc, context):
    """DRF resuelve el status; aquí se reescribe el cuerpo."""
    response = drf_exception_handler(exc, context)
    if response is None:  # error no controlado: 500 de Django
        return None
    detail = getattr(exc, "detail", None)
    simple = not isinstance(detail, (list, dict))
    response.data = {
        "error": {
            "code": getattr(detail, "code", "error") if simple else "invalid_request",
            "message": str(detail) if simple else "Solicitud inválida.",
        }
    }
    return response
