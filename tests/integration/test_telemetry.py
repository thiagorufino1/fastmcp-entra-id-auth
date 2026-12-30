import importlib.util
import json
import os
import subprocess
import sys
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from mcp_entra_id.observability.telemetry import configure


def test_unsafe_endpoint_rejected(monkeypatch):
    monkeypatch.setenv("OTEL_ENABLED", "true")
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://external.example")
    with pytest.raises(ValueError, match="HTTPS"):
        configure()


@pytest.mark.skipif(not importlib.util.find_spec("opentelemetry.sdk"), reason="optional SDK")
def test_otlp_round_trip():
    from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest
    from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import (
        ExportMetricsServiceRequest,
    )
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

    messages = defaultdict(list)

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            messages[self.path].append(self.rfile.read(int(self.headers["content-length"])))
            self.send_response(200)
            self.send_header("Content-Type", "application/x-protobuf")
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        env = {k: v for k, v in os.environ.items() if not k.startswith("OTEL_")}
        env.update(
            OTEL_ENABLED="true",
            OTEL_EXPORTER_OTLP_ENDPOINT=f"http://127.0.0.1:{server.server_port}",
            PYTHONPATH="src",
            AZURE_TENANT_ID="00000000-0000-0000-0000-000000000001",
            AZURE_CLIENT_ID="00000000-0000-0000-0000-000000000002",
            AUTH_MODE="jwt",
            MCP_BASE_URL="http://localhost:8000",
            LOG_LEVEL="INFO",
        )
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from mcp_entra_id.observability.logging_config import configure_logging; "
                    "configure_logging(); "
                    "from tests.integration.test_transport import test_http_protocol; "
                    "from pytest import MonkeyPatch; test_http_protocol({},MonkeyPatch())",
                ],
                env=env,
                capture_output=True,
                timeout=60,
                check=False,
            )
        finally:
            server.shutdown()
            worker.join()
    assert result.returncode == 0, result.stderr[-900:]
    assert b"sensitive-marker" not in result.stdout + result.stderr
    for bodies in messages.values():
        assert all(b"sensitive-marker" not in b and b"Bearer " not in b for b in bodies)
    logs = [
        json.loads(entry.body.string_value)
        for body in messages["/v1/logs"]
        for r in ExportLogsServiceRequest.FromString(body).resource_logs
        for group in r.scope_logs
        for entry in group.log_records
    ]
    calls = [e for e in logs if e["event"] == "mcp.tool.call.success"]
    assert len(calls) == 4
    assert any(e["event"] == "mcp.tool.call.error" and e["tool"] == "divisao" for e in logs)
    assert any(e.get("decision") == "allow" for e in logs)
    assert any(e.get("status") == 401 for e in logs)
    spans = [
        s
        for body in messages["/v1/traces"]
        for r in ExportTraceServiceRequest.FromString(body).resource_spans
        for group in r.scope_spans
        for s in group.spans
    ]
    for call in calls:
        assert call["entra_client_id"] == "test-entra-app"
        assert call["oid"] == "test-user-oid"
        assert call["client_reported_name"] == "local"
        assert "arguments" not in call
        assert "resultado" not in call
        trace = [s for s in spans if s.trace_id.hex() == call["trace_id"]]
        assert any(s.name == "mcp.auth.jwt" for s in trace)
        assert any(s.name == "HTTP POST" for s in trace)
        assert any(s.span_id.hex() == call["span_id"] for s in trace)
        assert any(
            e["event"] == "mcp.http.completed"
            and e["request_id"] == call["request_id"]
            and e["trace_id"] == call["trace_id"]
            for e in logs
        )
    metrics = [
        m
        for body in messages["/v1/metrics"]
        for r in ExportMetricsServiceRequest.FromString(body).resource_metrics
        for group in r.scope_metrics
        for m in group.metrics
    ]
    assert {"mcp.tool.calls", "mcp.tool.duration", "mcp.auth.failures", "mcp.sessions.active"} <= {
        m.name for m in metrics
    }
    assert "test-user-oid" not in str(metrics)
    assert any(m.name == "mcp.tool.errors" for m in metrics)


@pytest.mark.skipif(not importlib.util.find_spec("opentelemetry.sdk"), reason="optional SDK")
async def test_downstream_and_storage_do_not_record_payloads():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, Mock

    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    from mcp_entra_id.observability.telemetry import ObservedStore, current, downstream, span

    provider = TracerProvider(shutdown_on_exit=False)
    sink = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(sink))
    sdk = SimpleNamespace(
        tracer=provider.get_tracer("test"),
        counters={"mcp.storage.errors": Mock()},
        histograms={"mcp.storage.duration": Mock()},
    )
    token = current.set(sdk)
    try:
        with span("tools/call soma") as parent:
            with downstream("inventory", "read") as headers:
                assert set(headers) == {"traceparent"}
                assert headers["traceparent"].split("-")[1] == format(
                    parent.get_span_context().trace_id, "032x"
                )
            store = ObservedStore(AsyncMock(), "dynamodb")
            store.store.get.side_effect = RuntimeError("private-payload")
            with pytest.raises(RuntimeError, match="private-payload"):
                await store.get("private-key")
        spans = sink.get_finished_spans()
        assert len(spans) == 3
        assert all("private-" not in s.to_json() for s in spans)
        sdk.counters["mcp.storage.errors"].add.assert_called_once()
        sdk.histograms["mcp.storage.duration"].record.assert_called_once()
    finally:
        current.reset(token)
        provider.shutdown()
