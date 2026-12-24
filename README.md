# llmsvc

An LLM completion service built with FastAPI and
[llmkit](https://github.com/PaulAduGyamfi/llmkit). llmkit talks to the model
provider; this service handles the HTTP side: endpoints, validation, errors and
request IDs.

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
make setup
cp .env.example .env   # then set LLMKIT_PROVIDER_API_KEY and LLMKIT_BASE_URL
make dev               # http://127.0.0.1:8000
```

The base URL includes the version, e.g. `https://api.openai.com/v1`.

## Endpoints

| Endpoint | Returns |
|---|---|
| `POST /v1/completions` | The whole reply as JSON |
| `POST /v1/completions/stream` | Server-sent events: `delta` for each piece of text, then one `done` or `error` |
| `GET /healthz` | `{"status": "ok"}` |

```bash
curl -N localhost:8000/v1/completions/stream -H 'content-type: application/json' \
  -d '{"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "Say hello"}]}'
```

Errors look the same everywhere: `{"error": {"code", "message", "request_id"}}`.

The endpoints have no authentication. Add it before making the service public:
`make deploy` allows unauthenticated access.

## Dashboard

A ready-made Grafana dashboard shows cost, calls, tokens, latency, errors and
retries. It is off until `OTEL_EXPORTER_OTLP_ENDPOINT` is set.

![Grafana dashboard with totals for cost, calls, tokens, error rate, latency and retries, charts of each over time, and a table of recent failures](docs/dashboard.png)

*Shown with sample data.*

### On your computer

Needs Docker, but no account.

1. Run `make dashboard`. The first run downloads a large image.
2. In `.env`, set `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4319`, then run
   `make dev` in another terminal.
3. Open <http://127.0.0.1:3001/d/llmsvc>. It fills in as calls are made.

The data is lost when Grafana stops.

### On Grafana Cloud

The free tier is enough.

1. In the Grafana Cloud portal, open your stack's **OpenTelemetry** tile and
   generate a token. It shows the values for the next step.
2. Set `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS`, in `.env` or
   on the deployed service. In the headers, write `Basic%20` instead of `Basic` and
   a space.
3. In Grafana, choose **Dashboards > New > Import** and upload
   `dashboards/llmsvc.json`. This is needed once.

Grafana recommends sending data directly like this for development and testing, and
through a collector such as Grafana Alloy in production. On Cloud Run, lines can be
late or lost when an instance goes idle.

### What is sent

Only the `llm call` and `request` log lines: model, tokens, cost, timing, status,
error summary and request ID. Prompts, replies and provider error bodies are not
sent. `OTEL_SERVICE_NAME` sets the name shown in the dashboard (default `llmsvc`).

## Development

```bash
make test
make lint
make fmt
```
