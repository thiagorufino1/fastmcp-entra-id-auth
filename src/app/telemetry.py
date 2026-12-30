"""Request-scoped telemetry. No external SDK is started unless explicitly enabled."""

import json
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from importlib.metadata import PackageNotFoundError, version
from typing import Any
from urllib.parse import urlsplit

from opentelemetry import trace
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

try:
    VERSION = version("fastmcp-auth-entraid")
except PackageNotFoundError:
    VERSION = "0.1.0"

current: ContextVar[Any] = ContextVar("mcp_telemetry", default=None)
_TOOLS = frozenset({"soma", "subtracao", "multiplicacao", "divisao"})


def tool_label(name: str) -> str:
    return name if name in _TOOLS else "unknown"


def configure():
    enabled = os.getenv("OTEL_ENABLED", "false").lower()
    if enabled in {"0", "false", "no", "off"}:
        return None
    if enabled not in {"1", "true", "yes", "on"}:
        raise ValueError("Invalid OTEL_ENABLED")
    for signal in ("", "TRACES_", "LOGS_", "METRICS_"):
        key = f"OTEL_EXPORTER_OTLP_{signal}ENDPOINT"
        url = urlsplit(os.getenv(key, "http://localhost:4318"))
        if (
            not url.hostname
            or url.username is not None
            or url.query
            or url.fragment
            or (
                url.scheme != "https"
                and not (url.scheme == "http" and url.hostname in {"127.0.0.1", "localhost", "::1"})
            )
        ):
            raise ValueError(f"{key} requires HTTPS outside loopback")
        if os.getenv(f"OTEL_EXPORTER_OTLP_{signal}PROTOCOL", "http/protobuf") != "http/protobuf":
            raise ValueError("Use OTLP http/protobuf")
    try:
        from .otel_sdk import Exporters  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError("Install the telemetry extra to use OTEL_ENABLED") from exc
    return Exporters()


def count(name: str, attributes: dict | None = None, amount: int = 1) -> None:
    if sdk := current.get():
        sdk.counters[name].add(amount, attributes)


def duration(name: str, milliseconds: float, attributes: dict) -> None:
    if sdk := current.get():
        sdk.histograms[name].record(milliseconds, attributes)


@contextmanager
def span(name: str, attributes: dict | None = None, *, kind=trace.SpanKind.INTERNAL):
    sdk = current.get()
    if sdk is None:
        yield trace.INVALID_SPAN
        return
    # Never attach exception text, URLs, request bodies or tool arguments.
    with sdk.tracer.start_as_current_span(
        name,
        kind=kind,
        attributes=attributes,
        record_exception=False,
        set_status_on_exception=False,
    ) as active:
        try:
            yield active
        except BaseException:
            active.set_status(trace.StatusCode.ERROR)
            raise


@contextmanager
def downstream(service: str, operation: str):
    """Use stable operation names and pass the returned headers only to trusted services."""
    with span(f"{service}.{operation}", {"server.address": service}, kind=trace.SpanKind.CLIENT):
        headers: dict[str, str] = {}
        if current.get() is not None:
            TraceContextTextMapPropagator().inject(headers)
        yield headers


def enrich_log(_logger, method, event):
    event.setdefault("service.name", os.getenv("OTEL_SERVICE_NAME", "fastmcp-entra-id-auth"))
    event.setdefault("service.version", VERSION)
    event.setdefault("deployment.environment.name", os.getenv("MCP_ENVIRONMENT", "local"))
    ctx = trace.get_current_span().get_span_context()
    if ctx.is_valid:
        event.update(trace_id=format(ctx.trace_id, "032x"), span_id=format(ctx.span_id, "016x"))
    sdk = current.get()
    if sdk and str(event.get("event", "")).startswith(("mcp.", "auth.")):
        sdk.emit(json.dumps(event, ensure_ascii=False, default=str), method)
    return event


class ObservedStore:
    """Instrument the asynchronous key-value protocol without inspecting values."""

    def __init__(self, store, backend):
        self.store = store
        self.backend = backend

    def __getattr__(self, name):
        operation = getattr(self.store, name)
        if name not in {
            "get",
            "put",
            "delete",
            "ttl",
            "get_many",
            "put_many",
            "delete_many",
            "ttl_many",
        }:
            return operation

        async def observed(*args, **kwargs):
            attrs = {"backend": self.backend, "operation": name}
            start = time.perf_counter()
            with span("mcp.storage." + name, attrs, kind=trace.SpanKind.CLIENT):
                try:
                    return await operation(*args, **kwargs)
                except Exception:
                    count("mcp.storage.errors", attrs)
                    raise
                finally:
                    duration("mcp.storage.duration", (time.perf_counter() - start) * 1000, attrs)

        return observed
