.PHONY: help up down logs ps test emit shell migrations reset
.DEFAULT_GOAL := help

help:  ## Lista los comandos disponibles
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-11s %s\n", $$1, $$2}'

up:  ## Construye y levanta todo (equivale a docker compose up --build)
	docker compose up --build

down:  ## Detiene los contenedores (conserva los datos)
	docker compose down

reset:  ## Detiene todo y BORRA los datos (volumen de PostgreSQL)
	docker compose down -v

logs:  ## Sigue los logs de todos los servicios
	docker compose logs -f

ps:  ## Estado y salud de los servicios
	docker compose ps

test:  ## Corre los tests del backend dentro del contenedor
	docker compose exec backend pytest

emit:  ## Envía un evento de prueba por WebSocket (míralo llegar en http://localhost:8080)
	docker compose exec backend python manage.py emit_test_event

migrations:  ## Genera migraciones nuevas después de cambiar un modelo
	docker compose exec backend python manage.py makemigrations

shell:  ## Shell de Django dentro del contenedor
	docker compose exec backend python manage.py shell
