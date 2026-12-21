.PHONY: up down logs migrate seed test test-django test-ai shell

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f django_api ai_service

migrate:
	docker compose exec django_api python manage.py migrate

seed:
	docker compose exec django_api python manage.py seed_plans

test: test-django test-ai

test-django:
	docker compose run --rm --no-deps django_api pytest

test-ai:
	docker compose run --rm --no-deps ai_service pytest

shell:
	docker compose exec django_api python manage.py shell
