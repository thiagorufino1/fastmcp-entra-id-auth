# MCP observability and audit guide

By default, the HTTP server writes JSON logs to stdout at INFO level. Use `LOG_STREAM=stderr` to switch streams. OTLP export is optional and disabled by default.

To investigate a tool call, find `mcp.tool.call.success` or `mcp.tool.call.error`. Identify the directory and user with `tid` and `oid`. Follow `request_id` and, when telemetry is enabled, `trace_id`.

## Local setup

1. Install the complete profile in a clean virtual environment. It includes the AWS driver. The server only uses DynamoDB when explicitly configured. For telemetry without AWS, install `python -m pip install ".[telemetry]"` in a separate environment. That command resolves dependencies without the hashed lock.

   ```sh
   python -m pip install --require-hashes -r requirements-observability.txt
   python -m pip install --no-deps .
   python -m pip check
   ```

2. Start [OpenTelemetry Collector Contrib](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.167.0) on the same loopback network as the server.

   ```sh
   otelcol-contrib --config infra/observability/collector-local.yaml
   ```

3. In another terminal, select an [authentication profile](operations.md). The following PowerShell settings apply to the current shell and its child processes.

   ```powershell
   $env:OTEL_ENABLED = 'true'
   $env:MCP_ENVIRONMENT = 'local'
   $env:OTEL_SERVICE_NAME = 'fastmcp-entra-id-auth'
   $env:OTEL_EXPORTER_OTLP_ENDPOINT = 'http://127.0.0.1:4318'
   $env:OTEL_EXPORTER_OTLP_PROTOCOL = 'http/protobuf'
   $env:OTEL_EXPORTER_OTLP_TIMEOUT = '5'
   $env:OTEL_METRIC_EXPORT_INTERVAL = '30000'
   python -m app
   ```

4. Run `python scripts/verify_entra.py` in a third terminal for the [JWT lab registration](entra-validation.md). The local Collector shows batch totals. The server prints JSON. Wait at least one metric interval. To test without signing in, run `python -m pytest tests/integration/test_telemetry.py -q`. The test starts a private loopback OTLP receiver.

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
from app.telemetry import downstream

with downstream("inventory", "read") as headers:
    response = await client.get(url, headers=headers)
    response.raise_for_status()
```

## Amazon EKS and Fluent Bit

The HTTP server writes one JSON event per line to stdout. The node agent must read `/var/log/containers/*.log`, include the namespace and container, and have a configured destination. The standard [Fluent Bit configuration for Container Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/Container-Insights-setup-logs-FluentBit.html) forwards application logs to `/aws/containerinsights/<cluster>/application`.

Parse the container envelope and the embedded JSON so that `request_id` and `tool` are searchable fields. Check stream filters and the agent role. Find a request with `kubectl logs` and look for the same ID at the destination. Logs work with `OTEL_ENABLED=false`. Traces and metrics require the OTLP pipeline.

## CloudWatch and X-Ray

Deploy the [CloudFormation template](../infra/observability/cloudwatch.yaml) once per environment. Review the managed policy before attaching it to the Collector role. The stack creates a log group, policy, dashboard, metric filters, and two alarms. Supply an existing SNS topic ARN in `NotificationTopic` for notifications. Without a topic, alarms only change state. Initial thresholds are three tool errors or ten HTTP 403 responses in five minutes. Tune these for the expected workload.

For [collector-aws.yaml](../infra/observability/collector-aws.yaml), set `AWS_REGION` to the stack region, `MCP_LOG_GROUP` and `MCP_METRIC_NAMESPACE` to the stack outputs, and `MCP_LOG_STREAM` to a unique instance name. The Collector sends JSON events to CloudWatch Logs, EMF metrics to CloudWatch, and spans to X-Ray. Avoid forwarding the same events twice through awslogs or Fluent Bit. Duplicate events affect alarms.

On ECS, run a sidecar in the same task with shared networking. Build the server image with `docker build --build-arg LOCKFILE=requirements-observability.txt -t mcp-otel .`.

In [CloudWatch Logs Insights](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/CWL_QuerySyntax.html), replace the placeholder with the response header value.

```text
fields @timestamp, event, tid, oid, tool, decision, reason, status, duration_ms, trace_id
| filter request_id = "REQUEST_ID"
| sort @timestamp asc
```

## Dynatrace

Use [collector-dyn.yaml](../infra/observability/collector-dyn.yaml) for Dynatrace. Set `DT_OTLP_ENDPOINT` to the HTTPS [OTLP API](https://docs.dynatrace.com/latest/ingest/opentelemetry/otlp-api) base URL ending in `/api/v2/otlp` for SaaS. Inject `DT_API_TOKEN` from a vault. Limit its scopes to `logs.ingest`, `metrics.ingest`, and `openTelemetryTrace.ingest`. The Collector converts cumulative metrics to delta.

The [dashboard template](../infra/observability/dynatrace.json) contains five DQL queries. Verify import in your tenant or copy the queries into dashboard tiles. Adapt service and environment filters to your OpenPipeline mapping. The queries assume the JSON body is in `content`. Create two [custom alerts](https://docs.dynatrace.com/latest/intelligence/anomaly-detection-app/configure-an-advanced-ad) using the separate blocks in [alerts.dql](../infra/observability/alerts.dql). The example thresholds use one-minute intervals. Connect notifications and test delivery in staging.

## Security, retention, and cost

- Keep arguments, responses, credentials, and consent data out of exports. Review library logs, proxy logs, and stdout collection separately. Structured field filtering cannot sanitize arbitrary third-party text.
- Treat IP addresses, IDs, and session hashes as personal data. Restrict access by role, separate operations from administration, audit changes, and protect retained records against unauthorized deletion.
- The AWS log group defaults to 30 days of retention and survives stack deletion. Set equivalent retention in Dynatrace. Review charges for ingestion, storage, custom metrics, traces, dashboard queries, alarms, and notifications.
- Monitor Collector availability, queues, drops, and missing signals independently. In-memory batches can be lost. Error alarms cannot detect total loss of collection. Regulated audit workloads may require durable storage and immutable retention.
- Before rollout, run `otelcol-contrib validate --config PATH`, check ingestion, simulate failures, and confirm alert delivery and recovery. Local validation used Collector 0.167.0.

Refresh the combined profile with `uv pip compile pyproject.toml --extra telemetry --extra aws --python-version 3.11 --universal --generate-hashes --no-header -o requirements-observability.txt`. Repeat tests and dependency audits. See [FastMCP telemetry](https://gofastmcp.com/docs/servers/telemetry) and [Collector configuration](https://opentelemetry.io/docs/collector/configuration/).
