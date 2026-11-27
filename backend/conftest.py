"""Fixtures compartidas por todos los tests."""
import pytest
from django.core.cache import cache

IN_MEMORY_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "tests"}}
IN_MEMORY_LAYER = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}


@pytest.fixture(autouse=True)
def isolated_infrastructure(settings):
    """Cache y WebSockets en memoria. PostgreSQL es real, en una base `test_*` aparte."""
    settings.CACHES = IN_MEMORY_CACHE
    settings.CHANNEL_LAYERS = IN_MEMORY_LAYER
    cache.clear()
    yield
    cache.clear()
