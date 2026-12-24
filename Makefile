.PHONY: setup dev dashboard test lint fmt deploy
setup:  ; uv sync
dev:    ; uv run uvicorn llmsvc.main:app --reload --env-file .env
# Grafana on http://127.0.0.1:3001. Its data is lost when it stops.
dashboard:
	docker run --rm --name llmsvc-dashboard -p 127.0.0.1:3001:3000 -p 127.0.0.1:4319:4318 \
	  -v ./dashboards/provisioning.yaml:/otel-lgtm/grafana/conf/provisioning/dashboards/llmsvc.yaml:ro \
	  -v ./dashboards/llmsvc.json:/dashboards/llmsvc.json:ro \
	  grafana/otel-lgtm:0.41.2
test:   ; uv run pytest -q
lint:   ; uv run ruff check . && uv run ruff format --check . && uv run pyright
fmt:    ; uv run ruff format . && uv run ruff check --fix .
deploy: ; gcloud run deploy $(notdir $(CURDIR)) --source . --region us-central1 --allow-unauthenticated
