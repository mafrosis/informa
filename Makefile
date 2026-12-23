# bun installs to ~/.bun/bin; make's /bin/sh does not read the user's shell rc
export PATH := $(HOME)/.bun/bin:$(PATH)

.PHONY: lint
lint:
	hatch fmt --preview

.PHONY: typecheck
typecheck:
	hatch run test:mypy

.PHONY: check
check:
	ruff check informa

.PHONY: wf-test
wf-test:
	cd .opencode && bun test tests/

.PHONY: test
test:
	hatch run test:test

.PHONY: dist
dist:
	hatch build

.PHONY: build
build:
	docker compose build informa

.PHONY: changes
changes:
	@bun .opencode/workflow/changestat.ts

.PHONY: install
install: build install-cli
	docker compose up -d

.PHONY: install-cli
install-cli: dist
	uv tool install --force dist/informa-0.1-py3-none-any.whl
