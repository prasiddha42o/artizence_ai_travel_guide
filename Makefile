.PHONY: up down logs migrate seed test test-django test-ai postman shell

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
	docker compose run --rm --build --no-deps django_api pytest

test-ai:
	docker compose run --rm --build --no-deps ai_service pytest

postman:
	npx --yes newman run postman/AI_Travel_Guide.postman_collection.json \
		-e postman/local.postman_environment.json --working-dir postman

shell:
	docker compose exec django_api python manage.py shell
