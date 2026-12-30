"""Private providers keep third-party logs and arbitrary span attributes out of OTLP."""

import os
import time
from collections import OrderedDict
from contextlib import ExitStack
from threading import Lock
from typing import Any

from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.logs import SeverityNumber
from opentelemetry.metrics import Observation
from opentelemetry.sdk.logs import LoggerProvider
from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from .telemetry import VERSION

MAX_SESSIONS = 10_000


class Exporters:
    def __init__(self):
        resource = Resource.create(
            {
                "service.name": os.getenv("OTEL_SERVICE_NAME", "fastmcp-entra-id-auth"),
                "service.version": VERSION,
                "deployment.environment.name": os.getenv("MCP_ENVIRONMENT", "local"),
            }
        )
        with ExitStack() as stack:
            traces = TracerProvider(resource=resource, shutdown_on_exit=False)
            stack.callback(traces.shutdown)
            traces.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
            self.tracer = traces.get_tracer("mcp_entra_id.mcp")
            logs = LoggerProvider(resource=resource, shutdown_on_exit=False)
            stack.callback(logs.shutdown)
            logs.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
            self.logger = logs.get_logger("mcp_entra_id.audit")
            metrics = MeterProvider(
                resource=resource,
                shutdown_on_exit=False,
                metric_readers=[PeriodicExportingMetricReader(OTLPMetricExporter())],
            )
            stack.callback(metrics.shutdown)
            meter = metrics.get_meter("mcp_entra_id.mcp")
            self.counters: dict[str, Any] = {
                k: meter.create_counter(k)
                for k in (
                    "mcp.tool.calls",
                    "mcp.tool.errors",
                    "mcp.auth.failures",
                    "mcp.auth.denied",
                    "mcp.oauth.refresh.failures",
                    "mcp.storage.errors",
                    "mcp.sessions.started",
                    "mcp.http.requests",
                )
            }
            self.counters["mcp.http.active"] = meter.create_up_down_counter("mcp.http.active")
            self.histograms = {
                k: meter.create_histogram(k, unit="ms")
                for k in ("mcp.tool.duration", "mcp.storage.duration", "mcp.http.duration")
            }
            self.recent: OrderedDict[str, float] = OrderedDict()
            self.lock = Lock()
            meter.create_observable_gauge(
                "mcp.sessions.active",
                callbacks=[self.activity],
                description="Sessions using tools over 5 minutes, capped at 10000",
            )
            self.resources = stack.pop_all()

    def touch(self, session):
        with self.lock:
            self.recent[session] = time.monotonic()
            self.recent.move_to_end(session)
            if len(self.recent) > MAX_SESSIONS:
                self.recent.popitem(last=False)

    def activity(self, _options):
        before = time.monotonic() - 300
        with self.lock:
            while self.recent and next(iter(self.recent.values())) < before:
                self.recent.popitem(last=False)
            return [Observation(len(self.recent))]

    def emit(self, body, method):
        severity = {"warning": SeverityNumber.WARN, "error": SeverityNumber.ERROR}.get(
            method, SeverityNumber.INFO
        )
        self.logger.emit(body=body, severity_number=severity, severity_text=method.upper())

    def close(self):
        self.resources.close()
