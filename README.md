# FastMCP with Microsoft Entra ID

This Python reference server shows how to authenticate Model Context Protocol (MCP) clients with Microsoft Entra ID, authorize individual tools with App Roles, and trace requests from the HTTP endpoint to tool execution.

This repository is an **example for the community**. The arithmetic tools and the `mcp-trc-read` and `mcp-trc-admin` App Roles are placeholders: replace them with your own domain before real use.

**OAuth is the default.** It uses an interactive browser login and stores proxy state in memory. Clients that already have a delegated Entra access token can use direct JWT verification. Both modes require a user, the `access_as_user` scope, and an approved App Role.

[Quick start](#quick-start) · [Architecture](#architecture) · [Authentication](#authentication) · [Configuration](#configuration) · [Security](#security) · [Observability](#observability) · [Testing](#testing) · [Deployment](#deployment)

## Quick start

### 1. Prepare Entra ID

Use a dedicated single-tenant registration. Create it in the Entra admin center or with your organization's infrastructure tooling; this repository does not provision it. Then copy [.env.example](.env.example) to `.env` and fill in the values. Keep secrets out of version control and synchronized folders.

The registration and enterprise application need the following configuration.

| Setting | Value |
|---|---|
| Account type | Single tenant, `AzureADMyOrg` |
| API identifier and token version | `api://<client-id>`, access token version 2 |
| Delegated scope | `access_as_user` |
| Web redirect for local OAuth | `http://localhost:8000/auth/callback` |
| App Roles | `mcp-trc-read`, `mcp-trc-admin` |
| Allowed member types | `["User"]`, which covers users and groups in Entra |
| Assignment required | Enabled on the service principal |
| Role assignments | Assign each role to its designated security group |
| Tenant-wide consent | Optional, according to your organization's consent policy |

Add a test user directly to the read group. Group-based application assignment requires Entra ID P1 or P2. Nested membership does not grant access.

```powershell
$userId = az ad user show --id user@example.com --query id -o tsv
az ad group member add --group <READ_GROUP_OBJECT_ID> --member-id $userId
```

Group changes take effect as Entra propagates them and issues new tokens. An existing token may remain valid until it expires.

### 2. Install and run

Use Python 3.11, 3.12, or 3.13 and [uv](https://docs.astral.sh/uv/) 0.14 or newer. Run these commands from the repository root. Versions are pinned in `uv.lock`.

```sh
uv sync --locked --no-dev
uv run --no-sync python -m mcp_example
```

Add `--extra aws` for DynamoDB and `--extra telemetry` for OpenTelemetry. The entry point loads the local `.env` without replacing environment variables already set by the process.

### 3. Verify the endpoint

Connect an MCP client to `http://localhost:8000/mcp`. An unauthenticated request should receive HTTP 401 with a discovery challenge. The protected resource metadata should be available without a token.

```sh
curl -i http://localhost:8000/mcp
curl -s http://localhost:8000/health
curl -s http://localhost:8000/.well-known/oauth-protected-resource/mcp
```

See the [Entra validation record](docs/entra-validation.md) for the sign-in flows that were exercised. For a local protocol test without an Entra login, see [Testing](#testing).

## Architecture

```mermaid
flowchart TD
    Client[MCP client] --> HTTP[Correlation and HTTP security checks]
    HTTP --> Auth[OAuth proxy or JWT verifier]
    Auth -->|Discovery and signing keys| Entra[Microsoft Entra ID]
    Auth -->|OAuth only| Store[Memory, file, or DynamoDB]
    Auth --> Audit[Audit middleware]
    Audit --> Check[Per-tool App Role check]
    Check --> Tools[Explicitly registered tools]
    HTTP -.-> Logs[Structured JSON logs]
    Audit -.-> Logs
    Auth -.-> Logs
    Audit -.-> OTLP[Optional OpenTelemetry Collector]
```

The HTTP layer assigns a request ID, checks the public endpoint, and processes trusted proxy headers. The provider verifies identity and delegated access. FastMCP applies authorization to tool discovery and execution. The audit middleware records the result and duration.

```text
src/mcp_example/
  __main__.py      process entry point
  server.py        composition of the MCP server and ASGI app
  config/          environment settings and validation
  auth/            Entra token verification, role policy, component checks
  middleware/      host/origin checks, request IDs, audit events
  storage/         OAuth proxy state backends
  observability/   JSON logging and optional OpenTelemetry
  tools/           one module per tool
  resources/       MCP resources
  prompts/         MCP prompts
tests/             unit and integration tests
docs/              architecture, operations, decisions
```

See the [architecture guide](docs/architecture.md) for the request lifecycle, trust boundaries, and design decisions.

## Authentication

### OAuth proxy

Set `AUTH_MODE=oauth` for clients that need browser-based sign-in. Register the server's Web callback in Entra. Separately, configure the approved MCP client callbacks on the proxy. Without an explicit list, which is only allowed on a loopback base URL, the proxy accepts `http://localhost` and `http://127.0.0.1` callbacks only. Client registrations expire after 30 days.

```mermaid
sequenceDiagram
    participant C as MCP client
    participant B as Browser
    participant M as FastMCP OAuth proxy
    participant E as Entra ID
    participant S as OAuth storage
    C->>M: Discover authorization endpoints
    C->>B: Open authorization URL with PKCE
    B->>M: Request authorization
    M-->>B: Redirect to Entra
    B->>E: Sign in and consent
    E-->>B: Redirect with authorization code
    B->>M: Return to /auth/callback
    M->>E: Exchange code
    E-->>M: Delegated access token
    M->>S: Save OAuth state
    M-->>B: Redirect to approved client callback
    C->>M: Exchange code with PKCE verifier
    M-->>C: Proxy token
    C->>M: Call MCP with proxy token
    M->>S: Resolve upstream state
    M->>M: Verify delegated access and roles
```

### Direct JWT

Set `AUTH_MODE=jwt` when the client can acquire a delegated Entra access token for this API. Send it as `Authorization: Bearer <access-token>`. This mode does not need a client secret or OAuth storage.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Entra ID
    participant M as MCP server
    C->>E: Request delegated API access
    E-->>C: Access token
    C->>M: MCP request with bearer token
    M->>E: Obtain signing keys when needed
    M->>M: Check signature, issuer, audience, expiry, tenant, scope and roles
    alt Access denied
        M-->>C: Authentication or authorization error
    else Access granted
        M->>M: Check tool permission and execute
        M-->>C: MCP response with X-Request-ID
    end
```

The expected v2 issuer is `https://login.microsoftonline.com/<tenant-id>/v2.0`. Use an access token intended for the configured API. ID tokens, Microsoft Graph tokens, and app-only credentials are unsuitable for these tools.

### Failure handling

| Condition | Expected behavior | Diagnostic event |
|---|---|---|
| Missing bearer token | HTTP 401 with resource metadata | `mcp.http.completed` |
| Invalid signature, expiry, issuer, or audience | Reject token | `auth.token.invalid` or `auth.oauth.rejected` |
| Missing delegated scope or approved role | Reject access | `auth.token.rejected` or `auth.oauth.rejected` |
| Insufficient permission for a specific tool | Hide from discovery and deny execution | `auth.role.check` |
| Invalid Host, Origin, or public transport | HTTP 403 | `mcp.http.completed` |
| Missing required OAuth keys | Fail startup with configuration error | Startup diagnostics |

## Configuration

Use [.env.example](.env.example) for the complete list. The [operations guide](docs/operations.md) covers deployment profiles and recovery.

| Variable | Default or requirement |
|---|---|
| `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` | Directory and application GUIDs |
| `AUTH_MODE` | `oauth` or explicitly `jwt` |
| `AZURE_CLIENT_SECRET`, `FASTMCP_JWT_SIGNING_KEY` | Independent secrets required for OAuth. The signing key needs at least 32 characters |
| `MCP_OAUTH_REDIRECT_URIS` | Comma-separated exact client callbacks required for public OAuth |
| `MCP_OAUTH_STORAGE_BACKEND` | `memory` by default, `file` for a private directory, or experimental `dynamodb` |
| `MCP_OAUTH_STORAGE_DIR` | Private directory for `file`, mounted at `/data/oauth` in Docker |
| `MCP_OAUTH_STORAGE_ENCRYPTION_KEY` | Separate Fernet key for `file` and `dynamodb` |
| `MCP_OAUTH_DYNAMODB_TABLE`, `AWS_REGION` | Required for DynamoDB |
| `MCP_BASE_URL` | Optional locally, defaulting to `http://localhost:<MCP_PORT>`. Required, with HTTPS, when the server is published |
| `MCP_HOST`, `MCP_PORT` | `127.0.0.1` (`0.0.0.0` in the container image) and `8000` |
| `TRUST_PROXY_HEADERS`, `MCP_TRUSTED_PROXIES` | Disabled by default. List the trusted proxy IPs or CIDR ranges when enabled |
| `LOG_LEVEL`, `LOG_STREAM` | `INFO` and `stdout` |
| `OTEL_ENABLED` | `false`. Enable after installing the telemetry profile and configuring a Collector |
| `OTEL_SERVICE_NAME`, `MCP_ENVIRONMENT` | `mcp-example` and `local`, attached to logs and telemetry |
| `OTEL_EXPORTER_OTLP_*` | Collector endpoint and `http/protobuf`. HTTPS is required outside loopback |

Memory storage loses sessions on restart. Use a single process for that profile. Sharing OAuth state alone does not guarantee HTTP session continuity across replicas.

## Security

- Entra manages group membership. The server evaluates validated App Roles and delegated scope without requesting group claims. Audit assignments in the enterprise application because the token cannot distinguish group grants from direct grants.
- Restrict the backend to a private network. Expose HTTPS at the ingress and replace forwarded headers at the trusted edge.
- Keep credentials in a secret manager. A workload identity can retrieve server secrets without granting that workload access to the MCP tools.
- Use a new request ID for each HTTP request. Treat client-reported names, versions, and session identifiers as untrusted metadata.
- `/health` answers without authentication, host checks, or TLS so that probes can reach it. It reports only that the process is serving.
- Review tool schemas, descriptions, roles, and side effects before adding tools. Apply request size, rate, concurrency, and timeout limits at the edge, including on `/register`. The server does not rate limit.
- Follow the [disclosure policy](SECURITY.md) and the [security review](docs/entra-validation.md) for operational checks.

## Observability

The server writes structured JSON to stdout by default. Set `LOG_STREAM=stderr` to switch streams. The audit pipeline records tool names, duration, identity, roles, and outcomes without collecting tool arguments or results.

| Event | Meaning |
|---|---|
| `auth.token.accepted`, `auth.oauth.accepted` | The provider accepted the delegated identity |
| `auth.role.check` | A tool permission check ran during discovery or execution |
| `mcp.client.connected` | Session start, only for clients that use the `initialize` handshake. Protocol revisions without it produce no such event |
| `mcp.tools.list` | Tool discovery |
| `mcp.tool.call.start`, `mcp.tool.call.success`, `mcp.tool.call.error` | Tool execution and outcome |
| `mcp.resource.read.*`, `mcp.prompt.get.*` | Resource reads and prompt retrieval (`success` or `error`) |
| `mcp.http.completed` | HTTP response status and duration |

Use `tid` and `oid` to identify a user in a directory. Match `X-Request-ID` to `request_id`. With telemetry enabled, follow `trace_id` across spans. See [Observability](docs/observability.md) for metrics, traces, container log collection, and Collector destinations.

## Tools

All four tools accept two integers, `a` and `b`, and return the operands and `result`. Both roles can invoke all four tools.

| Identifier | Operation | Result for a = 6, b = 2 |
|---|---|---|
| `add` | Addition | 8 |
| `subtract` | Subtraction | 4 |
| `multiply` | Multiplication | 12 |
| `divide` | Division, with a nonzero divisor | 3 |

To add a tool, create a module under `src/mcp_example/tools/`. Follow `tools/multiply.py`: a `@tool` function with a docstring, an `Annotated` description on every parameter, a `TypedDict` return type that produces the output schema, accurate `ToolAnnotations`, and an explicit `auth=require_roles(...)` policy. Register it in `register_tools()`. Raise `ToolError` for messages the client may see; other exception details are masked. Update the bounded telemetry labels in `observability/telemetry.py`, discovery tests, and authorization tests.

## Testing

```sh
uv sync --locked --extra dev --extra aws --extra telemetry
uv run --no-sync pytest -q --cov
uv run --no-sync ruff check src tests
uv run --no-sync ruff format --check src tests
uv run --no-sync mypy src tests
```

Coverage must stay at or above 90% (lines and branches). CI runs Python 3.11, 3.12, and 3.13 against all three dependency profiles, enforces coverage on the full profile, and audits dependencies with `pip-audit`.

## Deployment

### Docker

Build the default image and publish the local port only on loopback. The following commands assume that the environment file contains the required credentials.

```sh
docker build -t mcp-example .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 mcp-example
```

For persistent OAuth state, provide a separate Fernet key and mount a private volume.

```powershell
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 `
  -e AUTH_MODE=oauth `
  -e MCP_OAUTH_STORAGE_BACKEND=file -e MCP_OAUTH_STORAGE_DIR=/data/oauth `
  -v fastmcp-oauth-data:/data mcp-example
```

The runtime image uses a non-root user with UID 10001. Select an optional build profile with `--build-arg PROFILE=aws` or `--build-arg PROFILE=observability`. Use `GET /health` for liveness and readiness probes. When publishing the server, set `MCP_BASE_URL` to the public HTTPS origin, register `<MCP_BASE_URL>/auth/callback` in Entra, list the client callbacks in `MCP_OAUTH_REDIRECT_URIS`, and inject secrets from a secret manager.

## Versioning

The project follows [Semantic Versioning](https://semver.org). While it is below 1.0.0, minor releases may contain breaking changes. Changes are listed in [CHANGELOG.md](CHANGELOG.md).

To publish a release:

1. Update `version` in `pyproject.toml`, run `uv lock`, and add the entry to `CHANGELOG.md`.
2. Merge into `main` with CI passing.
3. Tag that commit and push the tag: `git tag -a v0.2.0 -m "v0.2.0"`, then `git push origin v0.2.0`.
4. Create a GitHub release from the tag, using the changelog entry as its notes.

## Further reading

- [Architecture decisions](docs/adr/index.md)
- [FastMCP](https://gofastmcp.com) and [MCP specification](https://modelcontextprotocol.io)
- [Microsoft Entra App Roles](https://learn.microsoft.com/en-us/entra/identity-platform/howto-add-app-roles-in-apps)
