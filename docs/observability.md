# MCP observability and audit guide

By default, the HTTP server writes JSON logs to stdout at INFO level. Use `LOG_STREAM=stderr` to switch streams. OTLP export is optional and disabled by default.

To investigate a tool call, find `mcp.tool.call.success` or `mcp.tool.call.error`. Identify the directory and user with `tid` and `oid`. Follow `request_id` and, when telemetry is enabled, `trace_id`.

## Local setup

1. Install the telemetry profile.

   ```sh
   uv sync --locked --no-dev --extra telemetry
   ```

2. Start an [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/) with an OTLP HTTP receiver on `127.0.0.1:4318`. Collector configuration belongs to your platform and is not part of this repository.

3. In another terminal, select an [authentication profile](operations.md). The following PowerShell settings apply to the current shell and its child processes.

   ```powershell
   $env:OTEL_ENABLED = 'true'
   $env:MCP_ENVIRONMENT = 'local'
   $env:OTEL_SERVICE_NAME = 'mcp-example'
   $env:OTEL_EXPORTER_OTLP_ENDPOINT = 'http://127.0.0.1:4318'
   $env:OTEL_EXPORTER_OTLP_PROTOCOL = 'http/protobuf'
   $env:OTEL_EXPORTER_OTLP_TIMEOUT = '5'
   $env:OTEL_METRIC_EXPORT_INTERVAL = '30000'
   uv run --no-sync python -m mcp_example
   ```

4. Wait at least one metric interval. To test without signing in, run `python -m pytest tests/integration/test_telemetry.py -q`. The test starts a private loopback OTLP receiver.

Keep `LOG_LEVEL=INFO` for success events and log-based dashboards. Set `OTEL_ENABLED=false` and restart to disable export. The server initializes the SDK during ASGI lifespan. Keep lifespan enabled. Private providers export logs, metrics, and traces using HTTP/protobuf. Only loopback endpoints may use plain HTTP. Check other agents for duplicate spans or accidental payload capture.

## Interpreting events

| Question | Evidence |
|---|---|
| Which directory and user? | `tid`, `oid`, and `subject` from validated claims. Avoid attributing unauthenticated requests to a user. |
| Which application? | `entra_client_id` comes from azp or appid and may identify the proxy. `client_reported_name` and `client_reported_version` are self-reported. |
| When and from where? | UTC `timestamp`, `client_ip`, `auth_mode`, and the server-generated `request_id`. |
| Which permissions? | `roles`, `scopes`, and `auth.role.check`. Discovery may trigger role checks without executing a tool. |
| Which operation? | `mcp.method.name`, `tool`, `mcp.tools.list`, and the start, success, or error events under `mcp.tool.call`. Duration is in `duration_ms`. |
| How do requests relate? | The response header `X-Request-ID` matches `request_id`. The session field `client_session` is a truncated hash. A trace links HTTP, authentication, and tool spans. OAuth may involve multiple requests. |
| What failed? | Check `auth.token.rejected`, `auth.token.invalid`, `auth.oauth.rejected`, `auth.role.check`, `mcp.http.completed`, and exception type when available. Initial discovery may return 401. Origin checks may return 403. MCP errors can arrive with HTTP 200. |

## Metrics and downstream traces

- `mcp.tool.calls`, `mcp.tool.errors`, and `mcp.tool.duration` measure tool usage, failures, and elapsed milliseconds.
- `mcp.http.requests`, `mcp.http.active`, and `mcp.http.duration` track HTTP traffic. `mcp.auth.failures` counts 401 responses and `mcp.auth.denied` counts 403 responses.
- `mcp.oauth.refresh.failures`, `mcp.storage.errors`, and `mcp.storage.duration` cover refresh and storage operations.
- `mcp.sessions.started` counts initializations. `mcp.sessions.active` estimates distinct sessions that called tools in the last five minutes, capped at 10,000 per process. It does not measure open connections.

Keep user IDs, session IDs, URLs, keys, and error messages out of metric labels. Use stable names for downstream operations and forward trace context only to trusted destinations. The receiving service must extract W3C Trace Context. This server starts a trace per request.

```python
from mcp_example.observability.telemetry import downstream

with downstream("inventory", "read") as headers:
    response = await client.get(url, headers=headers)
    response.raise_for_status()
```

## Amazon EKS and Fluent Bit

The HTTP server writes one JSON event per line to stdout. The node agent must read `/var/log/containers/*.log`, include the namespace and container, and have a configured destination. The standard [Fluent Bit configuration for Container Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Container-Insights-setup-logs-FluentBit.html) forwards application logs to `/aws/containerinsights/<cluster>/application`.

Parse the container envelope and the embedded JSON so that `request_id` and `tool` are searchable fields. Check stream filters and the agent role. Find a request with `kubectl logs` and look for the same ID at the destination. Logs work with `OTEL_ENABLED=false`. Traces and metrics require the OTLP pipeline.

## Collector destinations

Send OTLP to a Collector and configure exporters there (CloudWatch and X-Ray, Dynatrace, or another backend). Build the image with `docker build --build-arg PROFILE=observability -t mcp-otel .`. Inject destination tokens from a vault. Alert at least on `mcp.tool.errors`, `mcp.auth.failures`, and `mcp.auth.denied`. Do not forward the same events twice through both the container log agent and OTLP.

## Security, retention, and cost

- Keep arguments, responses, credentials, and consent data out of exports. Review library logs, proxy logs, and stdout collection separately. Structured field filtering cannot sanitize arbitrary third-party text.
- Treat IP addresses, IDs, and session hashes as personal data. Restrict access by role, separate operations from administration, audit changes, and protect retained records against unauthorized deletion.
- Set an explicit retention period on every destination. Review charges for ingestion, storage, custom metrics, traces, dashboard queries, alarms, and notifications.
- Monitor Collector availability, queues, drops, and missing signals independently. In-memory batches can be lost. Error alarms cannot detect total loss of collection. Regulated audit workloads may require durable storage and immutable retention.
- Before rollout, validate the Collector configuration, check ingestion, simulate failures, and confirm alert delivery and recovery.

See [FastMCP telemetry](https://gofastmcp.com/docs/servers/telemetry) and [Collector configuration](https://opentelemetry.io/docs/collector/configuration/).
