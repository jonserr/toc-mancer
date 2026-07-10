DEMO_INTAKE ?= build/demo-intake
DEMO_OUT ?= out/demo
IMAGE ?= toc-mancer:latest
DEV_IMAGE ?= toc-mancer:dev
WORKDIR ?= /work
DOCKER_RUN = docker run --rm -v "$(CURDIR):$(WORKDIR)" -w $(WORKDIR)

.PHONY: help verify toc clean \
	docker-build docker-dev-build docker-check docker-demo docker-doctor \
	docker-smoke docker-browser-smoke \
	format lint test check demo browser-smoke

help: ## Show available targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-23s %s\n", $$1, $$2}'

# Every project workflow runs in Docker. No host Python, venv, Ruff, or pytest is required.

verify: docker-check docker-doctor docker-demo docker-browser-smoke ## Full container gate: format, lint, tests, doctor, PDF demo, and JS smoke

docker-build: ## Build the production image (static compiler + PDF + Playwright/Chromium)
	docker build -t $(IMAGE) .

docker-dev-build: ## Build the check image from the production runtime stage
	docker build --target checks -t $(DEV_IMAGE) .

docker-check: docker-dev-build ## Run format check, lint, and the offline test suite in Docker
	$(DOCKER_RUN) $(DEV_IMAGE)

docker-doctor: docker-build ## Verify PDF, Chromium, and SQLite capabilities in the production image
	docker run --rm $(IMAGE) tocmancer doctor

docker-demo: docker-build ## Generate and compile synthetic intake, including PDF input/output
	$(DOCKER_RUN) $(IMAGE) sh -c \
		"python scripts/create_demo_intake.py $(DEMO_INTAKE) \
		&& tocmancer corpus $(DEMO_INTAKE) --out $(DEMO_OUT) --name demo-corpus --format md --format jsonl --format pdf \
		&& ls -l $(DEMO_OUT)"

docker-browser-smoke: docker-build ## Compile a synthetic localhost JS site with bundled Chromium
	docker run --rm $(IMAGE) python scripts/browser_smoke.py

docker-smoke: docker-doctor docker-demo docker-browser-smoke ## Run all production-image smoke tests

toc: docker-build ## Run the CLI: make toc ARGS='docs "<URL>" --render-js --format pdf --out ./out --name docs'
	@if [ -z "$(ARGS)" ]; then \
		echo "Usage: make toc ARGS='docs \"<URL>\" --format pdf --out ./out --name docs'"; \
		exit 2; \
	fi
	./tocmancer-docker $(ARGS)

check: docker-check ## Containerized format check, lint, and tests

format: docker-dev-build ## Apply Ruff formatting inside Docker to the mounted repository
	$(DOCKER_RUN) $(DEV_IMAGE) ruff format .

lint: docker-dev-build ## Run Ruff lint inside Docker
	$(DOCKER_RUN) $(DEV_IMAGE) ruff check .

test: docker-dev-build ## Run the offline pytest suite inside Docker
	$(DOCKER_RUN) $(DEV_IMAGE) pytest

demo: docker-demo ## Build and compile the synthetic intake entirely in Docker

browser-smoke: docker-browser-smoke ## Run the real-Chromium localhost smoke test in Docker

clean: ## Stop Compose services and remove generated outputs and caches
	-@docker compose down --remove-orphans --volumes >/dev/null 2>&1 || true
	rm -rf out build dist .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
	find . -type d -name __pycache__ -not -path './.venv/*' -not -path './.git/*' \
		-exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.py[cod]' -not -path './.venv/*' -not -path './.git/*' \
		-delete 2>/dev/null || true
	find . -type d -name '*.egg-info' -not -path './.venv/*' -not -path './.git/*' \
		-exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '.DS_Store' -not -path './.git/*' -delete 2>/dev/null || true
