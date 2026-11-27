# Weather Dashboard

Dashboard meteorológico en tiempo real: compara el clima de ciudades con datos de Open-Meteo u OpenWeather.
Backend en Django, DRF y Channels; PostgreSQL, Redis y Celery; frontend en React y Vite.

## Requisitos

Docker con Compose v2.

## Ejecución

```bash
docker compose up --build
```

La aplicación queda en http://localhost:8080. No requiere `.env` ni claves; las variables opcionales están en [`.env.example`](.env.example).

Comandos útiles (`make help`): `make up`, `make down`, `make logs`, `make test`, `make reset`.

## Servicios

| Servicio | Función |
| --- | --- |
| `db` | PostgreSQL 16 |
| `redis` | Cache, channel layer y broker de Celery |
| `backend` | Django, DRF y Channels sobre Daphne (ASGI). Migra y siembra datos al iniciar |
| `worker` | Worker de Celery |
| `beat` | Planificador de Celery: refresca las ciudades cada 10 minutos |
| `frontend` | nginx: sirve la SPA y reenvía `/api` y `/ws` al backend |

## API

Prefijo `/api/`. Los errores tienen la forma `{"error": {"code": "...", "message": "..."}}`.

| Endpoint | Descripción |
| --- | --- |
| `GET /weather/` | Historial paginado (`page`, `page_size` hasta 100). `city` filtra por ciudad |
| `GET /dashboard-data/` | Tarjetas, estadísticas y series. `cities` (hasta 5) y `hours` (1 a 168) |
| `GET /weather/export.csv` | Historial en CSV. `city` es opcional |
| `POST /weather/refresh/` | Solicita una lectura nueva: `{"city": "bogota"}`. Responde 201, 409 o 502 |
| `GET /cities/` | Catálogo de ciudades |
| `GET /health/` | Estado de la base de datos y de Redis |

WebSocket: `/ws/weather/` emite `weather.created` con cada lectura nueva.

## Cache

- Última lectura por ciudad: 600 s (`WEATHER_CACHE_TTL`).
- Payload del dashboard: 60 s (`DASHBOARD_CACHE_TTL`). Se invalida al llegar un dato nuevo.
- Si Redis no responde, la API lee de PostgreSQL.

## Proveedores de clima

Con `OPENWEATHER_API_KEY` se usa OpenWeather, con Open-Meteo como respaldo. Sin clave se usa Open-Meteo.

## Datos de demostración

Al iniciar con la base vacía se cargan 72 horas de lecturas (`source=seed`) con `python manage.py seed_demo_data`.

## Tests

```bash
make test
```
