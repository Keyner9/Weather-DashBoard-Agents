from rest_framework.throttling import AnonRateThrottle


class RefreshRateThrottle(AnonRateThrottle):
    """Límite más estricto para el refresco manual: llama al proveedor externo."""

    scope = "refresh"
