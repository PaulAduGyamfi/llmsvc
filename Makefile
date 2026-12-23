.PHONY: setup dev test lint fmt deploy
setup:  ; uv sync
dev:    ; uv run uvicorn llmsvc.main:app --reload
test:   ; uv run pytest -q
lint:   ; uv run ruff check . && uv run ruff format --check . && uv run pyright
fmt:    ; uv run ruff format . && uv run ruff check --fix .
deploy: ; gcloud run deploy $(notdir $(CURDIR)) --source . --region us-central1 --allow-unauthenticated
