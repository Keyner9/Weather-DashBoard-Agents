# Weather Dashboard

Dashboard del clima que compara ciudades con datos de Open-Meteo u OpenWeather. Se actualiza solo por WebSocket, guarda el histórico en PostgreSQL y usa Redis como cache. Incluye un chat donde un agente responde preguntas sobre ese histórico con dos herramientas tipadas.

Backend: Django, DRF, Channels y Celery. Frontend: React, Vite y Ant Design. Todo corre con Docker Compose.

## Cómo levantarlo

Necesitas Docker con Compose v2.

```bash
docker compose up --build
```

La aplicación queda en http://localhost:8080. El dashboard funciona sin `.env` y sin claves: usa Open-Meteo, que no pide cuenta. Al primer arranque con la base vacía se cargan las últimas 72 horas reales de cada ciudad (una lectura por hora, desde Open-Meteo) y se lanza un refresco. Si no hay red, esas ciudades quedan con datos de demostración (`source=seed`) para que el dashboard no salga vacío. Para repetir la carga y reemplazar los datos de demostración: `docker compose exec backend python manage.py backfill_history --replace-seed --refresh`.

El chat necesita la clave de un proveedor de modelos. Copia `.env.example` a `.env`, pon `LLM_MODEL` y la clave que corresponda (ver [Cambiar de modelo](#cambiar-de-modelo)) y reinicia el backend:

```bash
cp .env.example .env
docker compose up -d --build backend
```

Sin clave el dashboard funciona igual, y el chat responde que el servidor no tiene una clave válida para el modelo.

Comandos útiles (`make help`): `make up`, `make down`, `make logs`, `make test`, `make reset`.

## Servicios

| Servicio | Función |
| --- | --- |
| `db` | PostgreSQL 16 |
| `redis` | Cache, channel layer de WebSockets y broker de Celery (bases 0, 1 y 2) |
| `backend` | Django, DRF y Channels sobre Daphne. Migra y carga el historial al iniciar |
| `worker` | Worker de Celery |
| `beat` | Planificador: pide una lectura por ciudad cada 10 minutos |
| `frontend` | nginx. Sirve la SPA y reenvía `/api` y `/ws` al backend |

nginx es la entrada principal (puerto 8080). Front y API comparten origen, así que no hay CORS que configurar.

## Arquitectura

![Arquitectura: navegador, API REST y WebSocket, services, Redis, PostgreSQL, proveedores de clima, Celery y agente con LiteLLM](docs/architecture.svg)

El backend está en capas. Los proveedores hablan con las APIs externas, `services.py` decide qué hacer (cache, candado, persistencia, evento) y las vistas, las tareas de Celery y el consumer de WebSocket son delgados: solo llaman a los servicios.

Una lectura nueva sigue este camino. La pide Celery beat o el botón de refrescar, el servicio consulta al proveedor, guarda la fila en PostgreSQL, actualiza el cache y, al cerrar la transacción, publica `weather.created` por Redis. Cada navegador conectado recibe el evento y actualiza tarjetas, gráficos y tabla.

## Decisiones y trade-offs

- Proveedor de clima con respaldo. Con `OPENWEATHER_API_KEY` se usa OpenWeather y, si falla, Open-Meteo. Sin clave se usa solo Open-Meteo, así el proyecto corre sin registrarse en nada. Si fallan todos, no se guarda nada y la API sigue sirviendo lo que ya hay en la base.
- Catálogo cerrado de 10 ciudades. Valida la entrada y da las coordenadas que piden los proveedores. El costo: agregar una ciudad exige editar `cities.py`.
- Cache en dos niveles. Última lectura por ciudad y payload del dashboard (ver [Cache](#cache)). Si Redis cae, la API lee de PostgreSQL y lo deja en el log.
- Candado por ciudad al refrescar. Evita llamadas repetidas al proveedor cuando hay varios clics o varios workers. Usa `cache.add` (SET NX) con 15 s de vida. Si el candado está tomado, la API responde 409.
- El evento sale después del commit. Con `transaction.on_commit` nunca se avisa de una fila que luego se revierte.
- WebSocket de solo lectura. El servidor emite y el cliente escucha; el único mensaje que acepta es `ping`. El front reconecta con espera exponencial y jitter (de 1 a 30 s) y cierra la conexión si pasan 75 s sin respuesta.
- Una consulta para todo el dashboard. `/dashboard-data/` devuelve tarjetas, estadísticas y series juntas, en vez de una petición por gráfico.
- Sin autenticación. Lo pide la prueba. Se compensa con validación estricta, límites de uso por IP y respuestas JSON sin cookies.
- El agente no ejecuta nada libre. Dos funciones fijas con argumentos validados. Es menos flexible que dejar al modelo armar consultas, pero no puede salirse de lo permitido.

## API

Prefijo `/api/`. Los errores tienen siempre la forma `{"error": {"code": "...", "message": "..."}}`.

| Endpoint | Descripción |
| --- | --- |
| `GET /weather/` | Historial paginado (`page`, `page_size` hasta 100). `city` filtra por ciudad |
| `GET /dashboard-data/` | Tarjetas, estadísticas y series. `cities` (hasta 5) y `hours` (1 a 168) |
| `GET /weather/export.csv` | Historial en CSV (hasta 50 000 filas). `city` es opcional |
| `POST /weather/refresh/` | Pide una lectura nueva: `{"city": "bogota"}`. Responde 201, 409 o 502 |
| `GET /cities/` | Catálogo de ciudades |
| `GET /health/` | Estado de la base de datos y de Redis |
| `POST /agent/chat/` | Una pregunta al agente (ver [Agente y tools](#agente-y-tools)) |
| `GET /agent/conversations/<id>/` | Historial de una conversación |

WebSocket: `/ws/weather/` emite `weather.created` con cada lectura nueva.

## Cache

| Qué | Clave | TTL | Variable |
| --- | --- | --- | --- |
| Última lectura por ciudad | por ciudad | 600 s | `WEATHER_CACHE_TTL` |
| Payload del dashboard | por ciudades y rango | 60 s | `DASHBOARD_CACHE_TTL` |
| Candado de refresco | `lock:refresh:<ciudad>` | 15 s | fijo |

El payload del dashboard se invalida cuando entra una lectura nueva. Una lectura se marca `stale` si tiene más de 20 minutos, y la interfaz lo muestra.

## Variables de entorno

Todas son opcionales. Los valores por defecto están en `.env.example` y en `backend/config/settings.py`.

| Variable | Defecto | Uso |
| --- | --- | --- |
| `WEATHER_PROVIDER` | `auto` | `auto`, `openweather` u `openmeteo` |
| `OPENWEATHER_API_KEY` | vacío | Activa OpenWeather |
| `REFRESH_INTERVAL_MINUTES` | `10` | Cada cuánto refresca Celery beat |
| `THROTTLE_ANON`, `THROTTLE_REFRESH` | `120/min`, `10/min` | Límites por IP |
| `LLM_MODEL` | `groq/openai/gpt-oss-120b` | Modelo del agente |
| `LLM_API_BASE` | vacío | Solo para modelos locales o proxies |
| `LLM_TIMEOUT` | `30` | Segundos por llamada al modelo |
| `LLM_REASONING_EFFORT` | `low` | Esfuerzo de razonamiento. Vacío no lo envía |
| `LLM_TEMPERATURE` | `0.6` | Temperatura. Gemini 3.x no la recibe |
| `LLM_MAX_TOKENS` | `1500` | Tope de tokens de salida |
| `LLM_MAX_STEPS` | `4` | Vueltas modelo-herramientas por pregunta |
| `THROTTLE_AGENT` | `20/min` | Límite del chat por IP |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY` | vacío | Clave del proveedor elegido |

Las claves solo las lee el backend. El frontend no las ve, `.env` está en `.gitignore` y `.env.example` no trae valores.

## Agente y tools

El chat se abre con el botón «Asistente» del encabezado.

### Flujo de una pregunta

1. La vista valida el mensaje (hasta 500 caracteres) y guarda la pregunta.
2. El runner arma el contexto: reglas, hora actual en UTC, lista de ciudades y los últimos 10 mensajes.
3. Llama al modelo con las dos herramientas. Si el modelo pide una, el backend la ejecuta y le devuelve el resultado. El ciclo se repite hasta 4 veces.
4. Se guarda la respuesta junto con el registro de la corrida: modelo, estado y cada llamada a herramienta con sus argumentos y su salida.

### Herramientas

| Herramienta | Qué hace |
| --- | --- |
| `consultar_clima` | Devuelve lecturas de una ciudad, con su id, de la más nueva a la más vieja. Acepta rango de fechas o últimas N horas, y un límite de 1 a 50 filas |
| `calcular_estadistica` | Calcula promedio, mínimo y máximo de temperatura, humedad o viento en un rango. La cuenta la hace la base de datos |

Los argumentos se validan con pydantic. No se aceptan campos extra, la ciudad debe estar en el catálogo, el rango se da con `desde` y `hasta` o con `ultimas_horas` (no ambos, máximo 720 horas) y las fechas sin zona se toman como UTC. No hay SQL libre, ni shell, ni URLs. Si los argumentos son inválidos, el error vuelve al modelo como resultado de la herramienta, para que lo corrija o le pregunte al usuario.

Cada salida incluye `evidencia` (ciudad, filtros, conteo e ids usados) y `sin_datos` cuando el rango está vacío.

### Sin inventar cifras

- El prompt obliga a sacar toda cifra de una herramienta y a abstenerse cuando no hay datos, falta un parámetro o la pregunta no se puede responder (pronósticos, otras ciudades u otras métricas).
- Después, una revisión compara las cifras con unidad de la respuesta (°C, %, m/s, grados) contra los números que devolvieron las herramientas. Si alguna no aparece, la corrida queda marcada y la interfaz muestra una advertencia.
- Los fallos del modelo se traducen a códigos fijos (`llm_auth`, `llm_rate_limited`, `llm_timeout`, `llm_model_not_found`, `llm_unreachable`, `llm_error`, `llm_bad_response`, `llm_not_configured`) con un mensaje seguro. El texto del proveedor no llega al usuario, y los logs ocultan cualquier clave cargada en el entorno.
- Si la respuesta llega rota (cadenas de puntos suspensivos o caracteres invisibles, una falla conocida de los modelos de razonamiento), el backend la descarta y pide otra una vez. Si vuelve a llegar rota, la corrida falla con un mensaje claro.
- Ante un límite de uso o un fallo de red, el backend hace hasta 3 intentos y espera lo que pida el proveedor, con un tope de 20 s.

### Persistencia

Cuatro tablas: `Conversation`, `Message`, `Run` y `ToolCall`. El navegador guarda solo el id de la conversación; al recargar, el front la pide al backend y el historial vuelve. Por cada respuesta, la interfaz muestra qué herramientas se llamaron y con qué argumentos.

### Cambiar de modelo

La integración usa el SDK de LiteLLM. El proveedor se elige por el prefijo de `LLM_MODEL`, sin tocar código. En `.env`:

```bash
# Groq (gratis, clave en console.groq.com/keys)
LLM_MODEL=groq/openai/gpt-oss-120b
GROQ_API_KEY=...

# Gemini (clave en aistudio.google.com/apikey)
LLM_MODEL=gemini/<modelo>
GEMINI_API_KEY=...
```

Después, `docker compose up -d backend`. Para probar otro modelo una sola vez, sin editar `.env`:

```bash
docker compose exec -e LLM_MODEL=groq/openai/gpt-oss-20b backend python manage.py eval_agent
```

LiteLLM también acepta `openai/`, `anthropic/`, `openrouter/` y `ollama_chat/` (este último con `LLM_API_BASE`). Solo lo probé con Groq. Con Gemini, `gemini-3.8-flash` respondió con error de cuota en el plan gratis, así que para Gemini hay que elegir un modelo que el plan de la cuenta permita.

Modelo de la entrega: `groq/openai/gpt-oss-120b`. El plan gratis de Groq limita a 8 000 tokens por minuto, por eso el prompt es corto y el razonamiento queda en `low`.

### Evaluación

Son 10 casos en `backend/apps/agent/evals/cases.json`: promedio, máximo y mínimo, comparación entre ciudades, última lectura, últimas 24 horas, rango sin datos, ciudad faltante, pronóstico (debe abstenerse) y ciudad fuera del catálogo. Los valores esperados no están fijos: se calculan con las mismas herramientas sobre la base actual y se comparan con lo que dice el modelo.

```bash
docker compose exec backend python manage.py eval_agent
```

Hace una pausa de 8 s entre preguntas para no chocar con los límites del plan gratis. Termina con error si el puntaje baja de 80 % (`--min-score`). Última corrida con `groq/openai/gpt-oss-120b`: 10 de 10.

## Seguridad

- Las entradas se validan en la API (ciudad contra el catálogo, rangos y tamaños de página acotados) y en las herramientas del agente.
- Las consultas pasan por el ORM de Django, sin SQL armado a mano.
- No hay sesiones ni cookies, así que CSRF no aplica. El middleware sigue activo por si se agregan vistas con sesión.
- El CSV neutraliza las celdas que empiezan con `=`, `+`, `-` o `@`, para que Excel no las ejecute como fórmulas.
- React escapa el texto que muestra, y el chat pinta la respuesta del modelo como texto, no como HTML.
- nginx agrega `X-Content-Type-Options`, `X-Frame-Options` y `Referrer-Policy`. El contenedor del backend corre con un usuario sin privilegios.
- Hay límites de uso por IP en la API, en el refresco y en el chat.

## Tests

```bash
make test                                   # backend (pytest), dentro del contenedor
cd frontend && npm install && npm test      # frontend (vitest)
```

El backend se prueba contra PostgreSQL real; el cache y el channel layer se reemplazan por versiones en memoria. Los tests del agente usan un modelo simulado, así que no gastan cuota ni dependen de la red.

## Limitaciones

- El historial inicial sale del modelo de Open-Meteo (`past_days`, una lectura por hora), no de estaciones, y cubre solo las últimas 72 horas. Después se suma una lectura real cada 10 minutos por Celery. Los datos de demostración (`source=seed`) existen solo como respaldo cuando no hay red al arrancar; las tarjetas los marcan como "Demostración".
- Sin autenticación, quien conozca el id de una conversación puede leerla. El id es un UUID, pero eso no es un control de acceso.
- El agente solo conoce lo que está guardado: no da pronósticos ni consulta el clima en vivo.
- No hay streaming: la respuesta aparece completa cuando el modelo termina.
- Las horas se guardan y se responden en UTC. Colombia es UTC-5.
- Los planes gratis de los proveedores limitan tokens y peticiones por minuto y por día. Con mucho uso, el chat avisará que está al límite.
- Celery beat corre en una sola instancia. Con varias se duplicarían los refrescos, aunque el candado por ciudad lo amortigua.
- El bundle del frontend pesa cerca de 1,4 MB sin dividir.

## Metodología con IA

Usé Claude (Anthropic) como asistente de programación, en conversación y con acceso al repositorio. Las decisiones de alcance y de arquitectura las fui fijando yo. El asistente escribió el código y los tests, y yo los ejecuté y revisé. Cada parte se verificó con la suite de tests y con la aplicación levantada en Docker. La Parte B se probó además con un modelo real (Groq) mediante el set de evaluación.

## Tiempo invertido

[completar: horas reales por parte]
