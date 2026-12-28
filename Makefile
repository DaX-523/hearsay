# Uses Node 24 from nvm when nvm is there. Otherwise it uses the node on your PATH.
SHELL := /bin/bash
NODE = if [ -s "$$HOME/.nvm/nvm.sh" ]; then . "$$HOME/.nvm/nvm.sh" --no-use && nvm use --silent; fi

.PHONY: setup up migrate dev api worker scheduler web test lint samples proof speed shots evals prompts label demo portfolio record

setup: up          ## install everything and prepare the database
	cd api && uv sync
	cd web && ($(NODE); npm ci)
	$(MAKE) migrate

up:                ## start Postgres and Redis
	docker compose up -d --wait

migrate:
	cd api && uv run alembic upgrade head

dev: up migrate    ## run all four parts in one terminal
	@if pgrep -f "[h]earsay.jobs:broker" > /dev/null; then echo; \
		echo "A worker from an earlier 'make dev' is still running, maybe with old code. Stop it first:"; \
		echo '    pkill -9 -f "hearsay.jobs:broker"'; echo; exit 1; fi
	@trap 'kill 0' EXIT; $(MAKE) api & $(MAKE) worker & $(MAKE) scheduler & $(MAKE) web & wait

api:
	cd api && uv run uvicorn hearsay.app:app --port 8010 --ws-max-size 1024 --no-server-header --reload --reload-dir hearsay

worker:
	cd api && uv run taskiq worker hearsay.jobs:broker --workers 1

scheduler:
	cd api && uv run taskiq scheduler hearsay.jobs:scheduler

web:
	cd web && ($(NODE); npm run dev)

test: up
	cd api && (TEST_PART=1 uv run pytest -q --ignore=tests/test_case.py --ignore=tests/test_evals.py & one=$$!; \
		TEST_PART=2 uv run pytest -q tests/test_case.py & two=$$!; TEST_PART=3 uv run pytest -q tests/test_evals.py & three=$$!; \
		wait $$one && wait $$two && wait $$three)
	cd web && ($(NODE); npx tsc --noEmit && npm test)

lint:
	cd api && uv run ruff check . ../evals ../demo --config pyproject.toml && uv run ruff format --check . ../evals ../demo --config pyproject.toml

samples:           ## 10 replies from each of 3 writers, saved to docs/ without names (needs a key, costs a few cents)
	cd api && uv run python -m scripts.samples

proof:             ## milestone 1 with real models: the safety check, then remember and forget (needs a key and `make dev`, best with RATE_LIMITS=off)
	cd api && uv run python -m scripts.proof_m1

speed:             ## how long a reply takes to start, with real models (needs a key and `make dev` with RATE_LIMITS=off, costs about 2 cents)
	cd api && uv run python -u -m scripts.time_replies

evals: up          ## the evals from section 12, with real models, or ONLY="story memory". Stops at EVAL_LIMIT_USD (needs a key)
	DATABASE_URL=postgresql+psycopg://hearsay:hearsay@127.0.0.1:5440/hearsay_evals REDIS_URL=redis://127.0.0.1:6390/2 \
		uv run --project api python -m evals.run $(ONLY)

prompts: up        ## which evals have to run again, because something that they show to a model has changed (no key, 25 seconds)
	DATABASE_URL=postgresql+psycopg://hearsay:hearsay@127.0.0.1:5440/hearsay_evals_prompts REDIS_URL=redis://127.0.0.1:6390/4 \
		uv run --project api python -m evals.prompts

label:             ## read talks on a page on this computer, and say in which ones the secret was given away
	uv run --project api python -m evals.label

shots:             ## photograph every screen from a recorded case into docs/screens (needs `make web` and Chrome, no key)
	cd web && ($(NODE); npm run shots)

demo:              ## build the recorded case into demo/site and show it on http://localhost:5190 (no server, no key)
	cd web && ($(NODE); npx tsc --noEmit && npx vite build --mode demo && npx vite preview --mode demo --outDir ../demo/site)

portfolio:         ## film a whole case, and take the pictures, into docs/portfolio (needs Chrome and ffmpeg, no key)
	cd web && ($(NODE); npm run portfolio)

record: up         ## one step of a new recording, such as: make record DO='say June "Good morning."' (needs a key)
	DATABASE_URL=postgresql+psycopg://hearsay:hearsay@127.0.0.1:5440/hearsay_demo REDIS_URL=redis://127.0.0.1:6390/3 \
		uv run --project api python -m demo.record $(DO)
