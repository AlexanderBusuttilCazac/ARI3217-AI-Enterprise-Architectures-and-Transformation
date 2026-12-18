# The pipeline as a program (Session 05). Every target is a command you already know.
# Recipes must start with a TAB, not spaces.

# One version, in one place: pyproject.toml. Everything else reads it.
VERSION := $(shell python3 -c "import tomllib; print(tomllib.load(open('pyproject.toml', 'rb'))['project']['version'])")
IMAGE ?= regulation-copilot
# Each image also carries the commit it was built from, so a tag is never reused for different code.
GIT_SHA := $(shell git rev-parse --short HEAD 2>/dev/null || echo nogit)
# The registry accepts a push from CI only for an image labelled with its repository (Session 05, 5.2). Empty on a laptop.
SOURCE ?=
LABELS := $(if $(SOURCE),--label org.opencontainers.image.source=$(SOURCE))
GATE_SPLIT ?= holdout

.PHONY: install lint test validate gate build publish up version ci train register champion monitor

install:
	python3 -m pip install -r requirements.txt
	python3 -m pip install --no-deps -e ".[dev]"

lint:
	ruff check src tests

test:
	pytest -q

validate:
	reg-validate

gate:
	reg-gate --split $(GATE_SPLIT)

# --provenance=false: one plain image, not a manifest list with an attestation. The registry reads the repository
#   label from the manifest it is sent; on a list it cannot see the image's label and refuses CI's token.
build:
	docker build --provenance=false --build-arg APP_VERSION=$(VERSION) -t $(IMAGE):$(VERSION) -t $(IMAGE):$(VERSION)-$(GIT_SHA) $(LABELS) .

publish:
	docker push $(IMAGE):$(VERSION)
	docker push $(IMAGE):$(VERSION)-$(GIT_SHA)

up:
	APP_VERSION=$(VERSION) docker compose up -d --build

# Session 06: build the index and graph and record the run; register it only if it passed the gate.
train:
	reg-train

register: train
	reg-registry register

# Rollback, or promotion: point the champion alias at version V, then restart the API so it loads it.
champion:
	reg-registry alias champion $(V)
	docker compose restart api

# The monitoring plan's numbers: the drift statistic and the metric per month, the figure, one MLflow run.
monitor:
	reg-monitor

version:
	@echo $(VERSION)

# The whole pipeline, in order. make stops at the first command that exits non-zero.
ci: lint test validate gate build
