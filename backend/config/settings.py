"""Configuración de Django. Lo que cambia entre entornos viene de variables de entorno (.env.example)."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    return env(name, "1" if default else "0").strip().lower() in {"1", "true", "yes", "on"}


def env_int(name: str, default: int) -> int:
    return int(env(name, str(default)))


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


# --- Núcleo ---
# El valor por defecto es solo para desarrollo local.
SECRET_KEY = env("DJANGO_SECRET_KEY", "insecure-dev-only-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend")

INSTALLED_APPS = [
    "daphne",  # debe ir primero
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "channels",
    "apps.weather",
    "apps.agent",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

LANGUAGE_CODE = "es"
TIME_ZONE = "UTC"
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Base de datos ---
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "weather"),
        "USER": env("POSTGRES_USER", "weather"),
        "PASSWORD": env("POSTGRES_PASSWORD", "weather"),
        "HOST": env("POSTGRES_HOST", "db"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "OPTIONS": {"connect_timeout": 5},
    }
}

# --- Redis: /0 broker de Celery, /1 cache, /2 channel layer ---
REDIS_URL = env("REDIS_URL", "redis://redis:6379")

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": f"{REDIS_URL}/1",
        "KEY_PREFIX": "weather",
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "SOCKET_CONNECT_TIMEOUT": 2,
            "SOCKET_TIMEOUT": 2,
        },
    }
}

CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [f"{REDIS_URL}/2"]},
    }
}

# --- API REST ---
# Sin autenticación: solo JSON, sin sesiones ni cookies (CSRF no aplica) y con límites de uso.
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", "120/min"),
        "refresh": env("THROTTLE_REFRESH", "10/min"),
        "agent": env("THROTTLE_AGENT", "20/min"),
    },
    "EXCEPTION_HANDLER": "apps.weather.api.errors.exception_handler",
    # Detrás de nginx: la IP del cliente es el último valor de X-Forwarded-For.
    "NUM_PROXIES": 1,
}

# --- Clima ---
WEATHER_PROVIDER = env("WEATHER_PROVIDER", "auto")  # auto | openweather | openmeteo
OPENWEATHER_API_KEY = env("OPENWEATHER_API_KEY", "")
WEATHER_CACHE_TTL = env_int("WEATHER_CACHE_TTL", 600)  # segundos
DASHBOARD_CACHE_TTL = env_int("DASHBOARD_CACHE_TTL", 60)  # segundos
REFRESH_INTERVAL_MINUTES = env_int("REFRESH_INTERVAL_MINUTES", 10)

# --- Agente (Parte B) ---
# LiteLLM elige el proveedor por el prefijo del modelo: groq/..., gemini/..., openai/..., anthropic/..., ollama/...
# La clave del proveedor va en su variable estándar (GROQ_API_KEY, GEMINI_API_KEY...) y solo la lee el backend.
LLM_MODEL = env("LLM_MODEL", "groq/openai/gpt-oss-120b")
LLM_API_BASE = env("LLM_API_BASE", "")  # solo para modelos locales (Ollama) o proxies
LLM_TIMEOUT = env_int("LLM_TIMEOUT", 30)  # segundos por llamada al modelo
LLM_TEMPERATURE = float(env("LLM_TEMPERATURE", "0.6"))  # los modelos de razonamiento se degradan cerca de 0
LLM_MAX_TOKENS = env_int("LLM_MAX_TOKENS", 1500)  # tope de tokens de salida por llamada
LLM_REASONING_EFFORT = env("LLM_REASONING_EFFORT", "low")  # low|medium|high; vacío = no se envía
LLM_MAX_STEPS = env_int("LLM_MAX_STEPS", 4)  # vueltas modelo -> herramientas por pregunta
AGENT_HISTORY_MESSAGES = 10  # mensajes previos que se envían como contexto

# --- Celery ---
CELERY_BROKER_URL = f"{REDIS_URL}/0"
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = "UTC"
CELERY_BEAT_SCHEDULE = {
    "refresh-all-cities": {
        "task": "apps.weather.tasks.refresh_all_cities",
        "schedule": REFRESH_INTERVAL_MINUTES * 60,
    }
}

# --- Logs (clave=valor) ---
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "kv": {"format": 'ts=%(asctime)s level=%(levelname)s logger=%(name)s msg="%(message)s"'}
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "kv"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
    "loggers": {
        # La API key de OpenWeather viaja en la URL: estos loggers la imprimirían.
        "httpx": {"level": "WARNING"},
        "httpcore": {"level": "WARNING"},
        # LiteLLM registra a nivel INFO cada llamada; solo interesan los avisos.
        "LiteLLM": {"level": "WARNING"},
    },
}
