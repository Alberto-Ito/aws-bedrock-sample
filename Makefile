# Strands Chat MVP — common developer commands
# Requires: Python 3.12+, Node.js 20+, npm, Docker (optional), AWS CDK (deploy)

SHELL := /bin/sh
PY := $(shell command -v python3.12 2>/dev/null || command -v python3 2>/dev/null || command -v python 2>/dev/null || command -v py 2>/dev/null)
NPM := $(shell command -v npm 2>/dev/null)
CDK := $(shell command -v cdk 2>/dev/null)

.PHONY: help install backend frontend test lint build synth deploy destroy \
	install-backend install-frontend install-infra check-py check-npm check-cdk

help:
	@echo "Targets: install backend frontend test lint build synth deploy destroy"

check-py:
	@if [ -z "$(PY)" ]; then echo "ERROR: Python 3.12+ not found on PATH"; exit 1; fi

check-npm:
	@if [ -z "$(NPM)" ]; then echo "ERROR: npm not found on PATH"; exit 1; fi

check-cdk:
	@if [ -z "$(CDK)" ]; then echo "ERROR: aws-cdk (cdk) not found. Run: npm install -g aws-cdk"; exit 1; fi

install: check-py check-npm install-backend install-frontend install-infra

install-backend: check-py
	@echo "Installing backend dependencies..."
	cd backend && $(PY) -m venv .venv
	cd backend && . .venv/bin/activate && pip install -U pip && pip install -r requirements-dev.txt

install-frontend: check-npm
	@echo "Installing frontend dependencies..."
	cd frontend && npm install

install-infra: check-py
	@echo "Installing infrastructure dependencies..."
	cd infrastructure && $(PY) -m venv .venv
	cd infrastructure && . .venv/bin/activate && pip install -U pip && pip install -r requirements-dev.txt

backend: check-py
	@if [ ! -d backend/.venv ]; then echo "ERROR: backend/.venv missing. Run: make install"; exit 1; fi
	@if [ -z "$$BEDROCK_MODEL_ID" ]; then echo "ERROR: Set BEDROCK_MODEL_ID before starting the backend"; exit 1; fi
	cd backend && . .venv/bin/activate && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend: check-npm
	@if [ ! -d frontend/node_modules ]; then echo "ERROR: frontend/node_modules missing. Run: make install"; exit 1; fi
	cd frontend && npm run dev

test: check-py
	@if [ ! -d backend/.venv ]; then echo "ERROR: backend/.venv missing. Run: make install"; exit 1; fi
	cd backend && . .venv/bin/activate && BEDROCK_MODEL_ID=$${BEDROCK_MODEL_ID:-test-model-id} KNOWLEDGE_PROVIDER=local pytest -q
	@if [ -d infrastructure/.venv ]; then \
		cd infrastructure && . .venv/bin/activate && PYTHONPATH=. pytest -q; \
	else \
		echo "Skipping infrastructure tests (run make install-infra first)"; \
	fi

lint: check-py check-npm
	@if [ ! -d backend/.venv ]; then echo "ERROR: backend/.venv missing. Run: make install"; exit 1; fi
	cd backend && . .venv/bin/activate && ruff check app tests
	cd frontend && npm run typecheck

build: check-npm
	@if [ ! -d frontend/node_modules ]; then echo "ERROR: frontend/node_modules missing. Run: make install"; exit 1; fi
	cd frontend && npm run build

synth: check-py check-cdk
	@if [ ! -d infrastructure/.venv ]; then echo "ERROR: infrastructure/.venv missing. Run: make install"; exit 1; fi
	@if [ -z "$$BEDROCK_MODEL_ID" ]; then echo "ERROR: Set BEDROCK_MODEL_ID (or pass -c bedrockModelId=...)"; exit 1; fi
	@if [ ! -d frontend/dist ]; then echo "Building frontend before synth..."; $(MAKE) build; fi
	cd infrastructure && . .venv/bin/activate && cdk synth -c bedrockModelId=$$BEDROCK_MODEL_ID -c knowledgeProvider=$${KNOWLEDGE_PROVIDER:-local} -c bedrockKnowledgeBaseId=$${BEDROCK_KNOWLEDGE_BASE_ID:-} -c allowedOrigins=$${ALLOWED_ORIGINS:-}

deploy: check-py check-cdk
	@if [ ! -d infrastructure/.venv ]; then echo "ERROR: infrastructure/.venv missing. Run: make install"; exit 1; fi
	@if [ -z "$$BEDROCK_MODEL_ID" ]; then echo "ERROR: Set BEDROCK_MODEL_ID"; exit 1; fi
	@if [ ! -d frontend/dist ]; then echo "Building frontend before deploy..."; $(MAKE) build; fi
	cd infrastructure && . .venv/bin/activate && cdk deploy --require-approval never -c bedrockModelId=$$BEDROCK_MODEL_ID -c knowledgeProvider=$${KNOWLEDGE_PROVIDER:-local} -c bedrockKnowledgeBaseId=$${BEDROCK_KNOWLEDGE_BASE_ID:-} -c allowedOrigins=$${ALLOWED_ORIGINS:-}

destroy: check-py check-cdk
	@if [ ! -d infrastructure/.venv ]; then echo "ERROR: infrastructure/.venv missing. Run: make install"; exit 1; fi
	@if [ -z "$$BEDROCK_MODEL_ID" ]; then echo "ERROR: Set BEDROCK_MODEL_ID for context consistency"; exit 1; fi
	cd infrastructure && . .venv/bin/activate && cdk destroy --force -c bedrockModelId=$$BEDROCK_MODEL_ID -c knowledgeProvider=$${KNOWLEDGE_PROVIDER:-local} -c bedrockKnowledgeBaseId=$${BEDROCK_KNOWLEDGE_BASE_ID:-} -c allowedOrigins=$${ALLOWED_ORIGINS:-}
