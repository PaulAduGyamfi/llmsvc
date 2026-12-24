import logging
import os
from collections.abc import Generator
from contextlib import contextmanager

from llmkit.logging import JsonFormatter
from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.instrumentation.logging.handler import (  # pyright: ignore[reportMissingTypeStubs]
    LoggingHandler,
)
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.resources import Resource

# The "llm call" and "request" lines, which the dashboard reads. Other loggers are
# left out because their lines can contain user text, such as provider error bodies.
EXPORTED_LOGGERS = ("llmkit.calls", "llmsvc.main")


@contextmanager
def export_logs() -> Generator[None]:
    """Also send log lines to OTEL_EXPORTER_OTLP_ENDPOINT. Does nothing if it is not set."""
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        yield
        return

    service = os.environ.get("OTEL_SERVICE_NAME") or "llmsvc"
    provider = LoggerProvider(resource=Resource.create({"service.name": service}))
    provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
    handler = LoggingHandler(logger_provider=provider)
    handler.setFormatter(JsonFormatter())

    for name in EXPORTED_LOGGERS:
        logging.getLogger(name).addHandler(handler)
    try:
        yield
    finally:
        for name in EXPORTED_LOGGERS:
            logging.getLogger(name).removeHandler(handler)
        provider.shutdown()  # Sends the lines that are still waiting.
