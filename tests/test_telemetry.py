import json
import logging

import pytest
from opentelemetry.sdk.logs.export import InMemoryLogRecordExporter

from llmsvc import telemetry


@pytest.fixture
def exporter(monkeypatch: pytest.MonkeyPatch) -> InMemoryLogRecordExporter:
    """Collects what would have been sent."""
    exporter = InMemoryLogRecordExporter()
    monkeypatch.setattr(telemetry, "OTLPLogExporter", lambda: exporter)
    monkeypatch.setattr(logging.getLogger(), "level", logging.INFO)
    return exporter


def _log_lines() -> None:
    logging.getLogger("llmkit.calls").info("llm call", extra={"ctx": {"cost_usd": 0.5}})
    logging.getLogger("llmsvc.main").info("request", extra={"ctx": {"status": 200}})
    logging.getLogger("llmsvc.errors").warning("provider error", extra={"ctx": {"body": "private"}})


@pytest.mark.parametrize("endpoint", [None, ""])
def test_sends_nothing_without_an_endpoint(
    monkeypatch: pytest.MonkeyPatch, exporter: InMemoryLogRecordExporter, endpoint: str | None
) -> None:
    if endpoint is None:
        monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    else:
        monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", endpoint)

    with telemetry.export_logs():
        _log_lines()

    assert not exporter.get_finished_logs()


def test_sends_only_the_dashboard_lines(
    monkeypatch: pytest.MonkeyPatch, exporter: InMemoryLogRecordExporter
) -> None:
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://test")
    monkeypatch.setenv("OTEL_SERVICE_NAME", "my-service")

    with telemetry.export_logs():
        _log_lines()
    _log_lines()  # After shutdown, so not sent.

    sent = exporter.get_finished_logs()
    lines = [json.loads(str(record.log_record.body)) for record in sent]
    assert [line["msg"] for line in lines] == ["llm call", "request"]
    assert lines[0]["cost_usd"] == 0.5
    assert sent[0].resource.attributes["service.name"] == "my-service"
