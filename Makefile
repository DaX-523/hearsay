# Uses Node 24 from nvm when nvm is there. Otherwise it uses the node on your PATH.
SHELL := /bin/bash
NODE = if [ -s "$$HOME/.nvm/nvm.sh" ]; then . "$$HOME/.nvm/nvm.sh" --no-use && nvm use --silent; fi

.PHONY: setup up migrate dev api worker scheduler web test lint samples proof speed shots

setup: up          ## install everything and prepare the database
	cd api && uv sync
	cd web && ($(NODE); npm ci)
	$(MAKE) migrate

up:                ## start Postgres and Redis
	docker compose up -d --wait

migrate:
	cd api && uv run alembic upgrade head

dev: up migrate    ## run all four parts in one terminal
	@trap 'kill 0' EXIT; $(MAKE) api & $(MAKE) worker & $(MAKE) scheduler & $(MAKE) web & wait

api:
	cd api && uv run uvicorn hearsay.app:app --port 8010 --reload --reload-dir hearsay

worker:
	cd api && uv run taskiq worker hearsay.jobs:broker --workers 1

scheduler:
	cd api && uv run taskiq scheduler hearsay.jobs:scheduler

web:
	cd web && ($(NODE); npm run dev)

test: up
	cd api && uv run pytest -q
	cd web && ($(NODE); npx tsc --noEmit && npm test)

lint:
	cd api && uv run ruff check . && uv run ruff format --check .

samples:           ## 10 replies from each of 3 writers, saved to docs/ without names (needs a key, costs a few cents)
	cd api && MODEL_SET=real uv run python -m scripts.samples

proof:             ## milestone 1 with real models: the safety check, then remember and forget (needs a key and `make dev`)
	cd api && uv run python -m scripts.proof_m1

speed:             ## how long a reply takes to start, with real models (needs a key and `make dev`, costs about 2 cents)
	cd api && uv run python -u -m scripts.time_replies

shots:             ## photograph every screen from a recorded case into docs/screens (needs `make web` and Chrome, no key)
	cd web && ($(NODE); npm run shots)
