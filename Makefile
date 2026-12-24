.PHONY: sync lint test validate deploy-dev produce-dev

export JAVA_HOME ?= $(HOME)/.asdf/installs/java/openjdk-21

sync:
	uv sync --extra producer --group spark
	uv run pre-commit install

lint:
	uv run ruff check src tests
	uv run ruff format --check src tests
	uv run pyright

test:
	uv run pytest tests/unit

validate:
	databricks bundle validate -t dev

deploy-dev:
	databricks bundle deploy -t dev

# Lands one real poll into the dev volume.
produce-dev:
	GRIDWATCH_WRITER=volume GRIDWATCH_LANDING_ROOT=/Volumes/gridwatch_dev/landing/raw \
	GRIDWATCH_RUN_ID=dev-$(USER) uv run gridwatch-produce incremental
