# Local Evalscore stack. Backend development commands live in code/Makefile.
COMPOSE ?= docker compose
DEMO = $(COMPOSE) --profile demo

.PHONY: up web demo db seed logs ps down clean verify

up: ## Postgres, migrations and the API on http://localhost:8080
	$(COMPOSE) up -d --build --wait

web: ## API + frontend workspace on http://localhost:5173
	$(COMPOSE) --profile web up -d --build --wait

demo: ## up + Ollama (model pull on first run) and the LiteLLM proxy
	$(DEMO) up -d --build --wait

db: ## Only PostgreSQL, for running the API from code/ with uv
	$(COMPOSE) up -d --wait postgres

seed: ## Create and run a demo suite (requires `make demo`)
	$(COMPOSE) run --rm --no-deps -e API_URL=http://api:8080 \
		-e API_DOCS_URL="$${API_DOCS_URL:-http://localhost:8080/docs}" \
		-e SEED_TIMEOUT_SECONDS="$${SEED_TIMEOUT_SECONDS:-3600}" \
		-v ./deploy/seed:/seed:ro --entrypoint python api /seed/seed_demo.py

logs:
	$(DEMO) logs -f --tail=100

ps:
	$(DEMO) ps -a

down:
	$(DEMO) --profile web down

clean: ## Stop and delete local data (database and downloaded models)
	$(DEMO) --profile web down --volumes

verify:
	$(MAKE) -C code verify
