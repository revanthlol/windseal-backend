.PHONY: help test test-py test-go build-agent build-agent-windows validate check-json check-yaml check-scripts local-up local-down local-smoke

SHELL := /bin/bash

help:
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-22s\033[0m %s\n", $$1, $$2}'

test: test-py test-go ## Run Python and Go unit tests

test-py: ## Run windseal_core unit tests (no Frappe bench required)
	pytest

test-go: ## Run Tally sync agent Go tests
	cd tally-agent && go test ./...

build-agent: ## Build Tally sync agent binary for Linux
	cd tally-agent && go build -o bin/windseal-tally-agent ./cmd/windseal-tally-agent

build-agent-windows: ## Cross-compile static Windows binary for Tally PC
	cd tally-agent && GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o bin/windseal-tally-agent.exe ./cmd/windseal-tally-agent

validate: check-json check-yaml check-scripts ## Validate JSON, YAML, and shell scripts

check-json: ## Validate all JSON fixtures, DocTypes, and workflows
	@find apps infra -not -path 'infra/frappe_docker/*' -name '*.json' -print0 | xargs -0 -n1 jq empty
	@echo "All JSON files valid."

check-yaml: ## Validate all YAML configs and OpenAPI spec
	@find infra docs -not -path 'infra/frappe_docker/*' -type f \( -name '*.yaml' -o -name '*.yml' \) -print0 | xargs -0 -n1 yq '.' >/dev/null
	@echo "All YAML files valid."

check-scripts: ## Syntax-check all shell scripts
	@bash -n infra/scripts/*.sh
	@echo "All shell scripts valid."

local-up: ## Boot full local ERPNext + n8n stack and seed demo data
	./infra/scripts/local-up.sh

local-down: ## Stop local ERPNext + n8n stack
	docker compose -f infra/compose.local.yaml --env-file infra/.env down

local-smoke: ## Run live end-to-end API + Go tally-agent smoke test
	./infra/scripts/smoke-test-local.sh
