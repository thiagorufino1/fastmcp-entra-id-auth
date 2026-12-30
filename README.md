# FastMCP with Microsoft Entra ID

This Python reference server shows how to authenticate Model Context Protocol (MCP) clients with Microsoft Entra ID, authorize individual tools with App Roles, and trace requests from the HTTP endpoint to tool execution.

**OAuth is the default.** It uses an interactive browser login and stores proxy state in memory. Clients that already have a delegated Entra access token can use direct JWT verification. Both modes require a user, the `access_as_user` scope, and an approved App Role.

[Quick start](#quick-start) · [Architecture](#architecture) · [Authentication](#authentication) · [Configuration](#configuration) · [Security](#security) · [Observability](#observability) · [Testing](#testing) · [Deployment](#deployment)

## Quick start

### 1. Prepare Entra ID

Use a dedicated single-tenant registration. The [provisioning guide](scripts/provisioning.md) describes the required permissions, object IDs, and cleanup steps. From PowerShell, sign in to the intended directory and create a new environment file in a private working directory.

```powershell
az login --tenant <TENANT_ID>
./scripts/Provision-McpEntra.ps1 -TenantId <TENANT_ID> -OutEnvFile .env
```

The script refuses to overwrite an existing file. Keep secrets out of version control and synchronized folders. If you already have a registration, use [.env.example](.env.example) as a template and supply the values yourself.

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
| Tenant-wide consent | Optional, requested only with `-GrantAdminConsent` |

Add a test user directly to the read group. Group-based application assignment requires Entra ID P1 or P2. Nested membership does not grant access.

```powershell
$userId = az ad user show --id user@example.com --query id -o tsv
az ad group member add --group <READ_GROUP_OBJECT_ID> --member-id $userId
```

Group changes take effect as Entra propagates them and issues new tokens. An existing token may remain valid until it expires.

### 2. Install and run

Use Python 3.11, 3.12, or 3.13. Run these commands from the repository root.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --require-hashes -r requirements.txt
python -m pip install --no-deps .
python -m pip check
python -m app
```

On Linux or macOS, activate the environment with `source .venv/bin/activate`. The entry point loads the local `.env` without replacing environment variables already set by the process.

### 3. Verify the endpoint

Connect an MCP client to `http://localhost:8000/mcp`. An unauthenticated request should receive HTTP 401 with a discovery challenge. The protected resource metadata should be available without a token.

```sh
curl -i http://localhost:8000/mcp
curl -s http://localhost:8000/.well-known/oauth-protected-resource/mcp
```

Use the [Entra validation guide](docs/entra-validation.md) to run the interactive JWT smoke test. For a local protocol test without an Entra login, see [Testing](#testing).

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

| Responsibility | Implementation |
|---|---|
| Application startup and composition | [Entry point](src/app/__main__.py), [server factory](src/app/server.py) |
| Environment and defaults | [Settings](src/app/config.py) |
| Token validation and authorization | [Providers](src/app/auth/verifier.py), [policy](src/app/auth/policy.py), [tool checks](src/app/auth/checks.py) |
| OAuth state | [Storage factory](src/app/auth/oauth_storage.py) |
| HTTP and audit boundaries | [Endpoint](src/app/middleware/endpoint.py), [correlation](src/app/middleware/correlation.py), [audit](src/app/middleware/audit.py) |
| Logging and tracing | [Logging](src/app/logging_config.py), [instrumentation](src/app/telemetry.py), [exporters](src/app/otel_sdk.py) |
| Tool registration | [Tool registry](src/app/tools/__init__.py) |
| Infrastructure and automation | [Infrastructure](infra/), [scripts](scripts/), [CI](.github/workflows/ci.yml) |

See the [architecture guide](docs/architecture.md) for the request lifecycle, trust boundaries, and design decisions.

## Authentication

### OAuth proxy

Set `AUTH_MODE=oauth` for clients that need browser-based sign-in. Register the server's Web callback in Entra. Separately, configure the approved MCP client callbacks on the proxy.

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
| `AZURE_CLIENT_SECRET`, `FASTMCP_JWT_SIGNING_KEY` | Independent secrets required for OAuth |
| `MCP_OAUTH_REDIRECT_URIS` | Comma-separated exact client callbacks required for public OAuth |
| `MCP_OAUTH_STORAGE_BACKEND` | `memory` by default, `file` for a private directory, or experimental `dynamodb` |
| `MCP_OAUTH_STORAGE_DIR` | Private directory for `file`, mounted at `/data/oauth` in Docker |
| `MCP_OAUTH_STORAGE_ENCRYPTION_KEY` | Separate Fernet key for `file` and `dynamodb` |
| `MCP_OAUTH_DYNAMODB_TABLE`, `AWS_REGION` | Required for DynamoDB |
| `MCP_BASE_URL` | `http://localhost:8000` locally, HTTPS for public endpoints |
| `MCP_HOST`, `MCP_PORT` | `127.0.0.1` and `8000` for local execution |
| `TRUST_PROXY_HEADERS`, `MCP_TRUSTED_PROXIES` | Disabled by default. List the trusted proxy IPs or CIDR ranges when enabled |
| `LOG_LEVEL`, `LOG_STREAM` | `INFO` and `stdout` |
| `OTEL_ENABLED` | `false`. Enable after installing the telemetry profile and configuring a Collector |

Memory storage loses sessions on restart. Use a single process for that profile. Sharing OAuth state alone does not guarantee HTTP session continuity across replicas.

## Security

- Entra manages group membership. The server evaluates validated App Roles and delegated scope without requesting group claims. Audit assignments in the enterprise application because the token cannot distinguish group grants from direct grants.
- Restrict the backend to a private network. Expose HTTPS at the ingress and replace forwarded headers at the trusted edge.
- Keep credentials in a secret manager. A workload identity can retrieve server secrets without granting that workload access to the MCP tools.
- Use a new request ID for each HTTP request. Treat client-reported names, versions, and session identifiers as untrusted metadata.
- Review tool schemas, descriptions, roles, and side effects before adding tools. Apply request size, rate, concurrency, and timeout limits at the edge.
- Follow the [disclosure policy](SECURITY.md) and the [security review](docs/entra-validation.md) for operational checks.

## Observability

The server writes structured JSON to stdout by default. Set `LOG_STREAM=stderr` to switch streams. The audit pipeline records tool names, duration, identity, roles, and outcomes without collecting tool arguments or results.

| Event | Meaning |
|---|---|
| `auth.token.accepted`, `auth.oauth.accepted` | The provider accepted the delegated identity |
| `auth.role.check` | A tool permission check ran during discovery or execution |
| `mcp.client.connected`, `mcp.tools.list` | Session initialization or discovery |
| `mcp.tool.call.start`, `mcp.tool.call.success`, `mcp.tool.call.error` | Tool execution and outcome |
| `mcp.http.completed` | HTTP response status and duration |

Use `tid` and `oid` to identify a user in a directory. Match `X-Request-ID` to `request_id`. With telemetry enabled, follow `trace_id` across spans. See [Observability](docs/observability.md) for Fluent Bit, CloudWatch, X-Ray, and Dynatrace.

## Tools

The existing MCP identifiers and the `resultado` result key remain stable for clients. All four tools accept two integers, `a` and `b`, and return the operands and result. Both roles can invoke all four tools.

| Identifier | Operation | Result for a = 6, b = 2 |
|---|---|---|
| `soma` | Addition | 8 |
| `subtracao` | Subtraction | 4 |
| `multiplicacao` | Multiplication | 12 |
| `divisao` | Division, with a nonzero divisor | 3 |

To add a tool, create a module under `src/app/tools/`. Define a typed function, a clear description, an output schema, accurate `ToolAnnotations`, and an explicit `auth=require_roles(...)` policy. Register it in `register_tools()`. Update the bounded telemetry labels, discovery tests, authorization tests, and smoke test inventory.

## Testing

For editable development, install the development extras in a separate virtual environment.

```sh
python -m pip install -e ".[dev]"
python -m pytest -q
ruff check src tests scripts/verify_entra.py
ruff format --check src tests scripts/verify_entra.py
mypy src tests scripts/verify_entra.py
python -m pip install build
python -m build
```

Run `./tests/powershell/Provision.Tests.ps1` in PowerShell to exercise provisioning checks without changing Azure. The AWS and OTLP tests require their optional dependencies. CI runs the supported Python versions against all three dependency profiles.

## Deployment

### Docker

Build the default image and publish the local port only on loopback. The following commands assume that the environment file contains the required credentials.

```sh
docker build -t fastmcp-auth-entraid .
docker run --rm --env-file .env -e MCP_HOST=0.0.0.0 -p 127.0.0.1:8000:8000 fastmcp-auth-entraid
```

For persistent OAuth state, provide a separate Fernet key and mount a private volume.

```powershell
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 `
  -e MCP_HOST=0.0.0.0 -e AUTH_MODE=oauth `
  -e MCP_OAUTH_STORAGE_BACKEND=file -e MCP_OAUTH_STORAGE_DIR=/data/oauth `
  -v fastmcp-oauth-data:/data fastmcp-auth-entraid
```

The runtime image uses a non-root user with UID 10001. Select an optional build profile with `--build-arg LOCKFILE=requirements-aws.txt` or `--build-arg LOCKFILE=requirements-observability.txt`.

### Azure Container Apps

Set `MCP_BASE_URL` to the public HTTPS origin. Configure the corresponding Web callback in Entra, inject secrets through Key Vault references, and restrict proxy trust to the ingress. Use persistent storage when sessions must survive restarts.

## Further reading

- [Architecture decisions](docs/adr/index.md)
- [Historical security plan](docs/security-plan.md) and [dependency inventory](docs/security-inventory.md)
- [FastMCP](https://gofastmcp.com) and [MCP specification](https://modelcontextprotocol.io)
- [Microsoft Entra App Roles](https://learn.microsoft.com/en-us/entra/identity-platform/howto-add-app-roles-in-apps)
