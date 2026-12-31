<p align="center">
  <img src="assets/social-preview.png" alt="MCP server with Microsoft Entra ID: sign in, authorize by App Role, run the tool" width="100%">
</p>

# FastMCP with Microsoft Entra ID

<p align="center">
  <a href="https://github.com/thiagorufino1/fastmcp-entra-id-auth/actions/workflows/ci.yml"><img src="https://github.com/thiagorufino1/fastmcp-entra-id-auth/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.13%20%7C%203.14%20%7C%203.15-0078D4" alt="Python">
  <img src="https://img.shields.io/badge/FastMCP-4.2.12-0078D4" alt="FastMCP">
  <img src="https://img.shields.io/badge/MCP%20SDK-2.4.1-0078D4" alt="MCP SDK">
  <img src="https://img.shields.io/badge/MCP%20spec-2026--07--28-0078D4" alt="MCP specification">
  <img src="https://img.shields.io/badge/Auth-Microsoft%20Entra%20ID-0078D4" alt="Microsoft Entra ID">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-0078D4" alt="License"></a>
</p>

This Python reference server shows how to authenticate Model Context Protocol (MCP) clients with **Microsoft Entra ID** using **FastMCP**, authorize individual tools with App Roles, and trace requests from the HTTP endpoint to tool execution.

This repository is an **example for the community**. The arithmetic tools and the `mcp-trc-read` and `mcp-trc-admin` App Roles are only illustrative: replace them with your own before real use.

**OAuth is the default.** It uses an interactive browser login and stores proxy state in memory. Clients that already have a delegated Entra access token can use direct JWT verification. Both modes require a user, the `access_as_user` scope, and an approved App Role.

## What you get

- **Two sign-in modes:** browser login through an OAuth proxy, or a token the client already has.
- **Authorization per tool:** each tool declares which App Roles can use it.
- **Audit trail:** structured JSON logs that show who called what, without arguments or results.
- **Telemetry:** OpenTelemetry traces and metrics, ready to enable.
- **Container ready:** non-root Docker image with a health check.

## Contents

- [Quick start](#quick-start)
- [Example tools](#example-tools)
- [Architecture](#architecture)
- [Authentication](#authentication)
- [Configuration](#configuration)
- [Observability](#observability)
- [Testing](#testing)
- [Deployment](#deployment)
- [References](#references)

---

## Quick start

**Requirements**

- Python 3.13, 3.14 or 3.15
- A Microsoft Entra ID tenant where you can register an application

### 1. Configure Entra ID

Follow the **[Entra ID setup guide](docs/entra-id-setup.md)**.

### 2. Create your `.env`

```sh
cp .env.example .env
```

Fill in the values. Each one is explained inside the file.

`.env` holds secrets. Never commit it or keep it in a synchronized folder.

### 3. Install and run

Run from the repository root. Choose **one** option. Both install everything the server can use.

#### Option A: pip

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
python -m mcp_example
```

Linux and macOS:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install .
python -m mcp_example
```

If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

#### Option B: uv

[uv](https://docs.astral.sh/uv/) 0.14 or newer installs the **exact versions** recorded in `uv.lock`. Prefer it for production; the Docker image and CI use it.

```sh
uv sync --locked --no-dev
uv run --no-sync python -m mcp_example
```

### 4. Check that it works

```sh
curl -i http://localhost:8000/health
curl -i http://localhost:8000/mcp
curl -s http://localhost:8000/.well-known/oauth-protected-resource/mcp
```

| Request | Expected result |
|---|---|
| `/health` | `200` |
| `/mcp` | `401`, because no token was sent |
| `/.well-known/...` | Metadata that tells clients how to sign in |

Then connect your MCP client to `http://localhost:8000/mcp`.

---

## Example tools

These tools are illustrative. They exist only to demonstrate authentication and authorization.

All of them accept two integers, `a` and `b`, and return both plus `result`. Both roles can call all of them.

| Tool | Operation | Result for a = 6, b = 2 |
|---|---|---|
| `add` | Addition | 8 |
| `subtract` | Subtraction | 4 |
| `multiply` | Multiplication | 12 |
| `divide` | Division, with a nonzero divisor | 3 |

### Add your own tool

1. Create a module in `src/mcp_example/tools/`, using `multiply.py` as the model.
2. Give it a docstring, an `Annotated` description on every parameter and a `TypedDict` return type.
3. Declare `ToolAnnotations` and the policy `auth=require_roles(...)`.
4. Add it to `TOOLS` in `tools/__init__.py`.

You only work inside `tools/`: registration, metrics and tests pick up the new tool automatically. The tests fail if it has no permission policy or is missing descriptions.

Raise `ToolError` for messages the client may see. Other error details are hidden.

---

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

Each request goes through four stages:

1. **HTTP layer:** assigns a request ID, checks the public address and reads trusted proxy headers.
2. **Authentication:** verifies the identity and the delegated access.
3. **Authorization:** FastMCP checks the App Role when listing and when calling a tool.
4. **Audit:** records the outcome and the duration.

### Project structure

```text
.
├── src/mcp_example/
│   ├── __main__.py          # Process entry point
│   ├── server.py            # Builds the MCP server and the ASGI app
│   │
│   ├── config/              # Environment settings and validation
│   ├── auth/                # Token verification and role policy
│   ├── middleware/          # Host/Origin checks, request IDs, audit
│   ├── storage/             # OAuth state backends
│   ├── observability/       # JSON logs and OpenTelemetry
│   │
│   ├── tools/               # One module per tool
│   ├── resources/           # MCP resources
│   └── prompts/             # MCP prompts
│
├── tests/
│   ├── unit/
│   └── integration/
│
├── docs/
│   └── entra-id-setup.md    # Entra ID configuration, step by step
│
├── .env.example             # Every setting, explained
├── Dockerfile
├── pyproject.toml           # Dependencies and tool configuration
└── uv.lock                  # Pinned versions
```

---

## Authentication

| Mode | Use it when | Needs a client secret |
|---|---|---|
| `oauth` (default) | The user signs in through the browser | Yes |
| `jwt` | The client already has an Entra access token for this API | No |

Both modes require a user, the `access_as_user` scope and an approved App Role.

The implementation follows the official [FastMCP Azure (Microsoft Entra ID) integration](https://gofastmcp.com/integrations/azure): `AzureProvider` for `oauth`, and `AzureJWTVerifier` with `RemoteAuthProvider` for `jwt`. On top of it, the server enforces App Roles and can restrict client callbacks.

### OAuth proxy

Set `AUTH_MODE=oauth` for clients that need browser sign-in.

- Register the server callback (`/auth/callback`) in Entra.
- `MCP_OAUTH_REDIRECT_URIS` is optional. Fill it to accept only the listed MCP client callbacks.
- Without that list, a local server accepts only `http://localhost` and `http://127.0.0.1` callbacks, and a published server accepts any client. Users still approve each client on a consent screen.
- Client registrations expire after 30 days.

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
| Invalid Host or Origin | HTTP 403 | `mcp.http.completed` |
| Missing required OAuth keys | Fail startup with configuration error | Startup diagnostics |

---

## Configuration

All settings are environment variables. [.env.example](.env.example) describes each one.

### Entra ID and authentication

| Variable | Default or requirement |
|---|---|
| `AZURE_TENANT_ID`, `AZURE_CLIENT_ID` | Required. Directory and application GUIDs |
| `AUTH_MODE` | `oauth` (default) or `jwt` |
| `AZURE_CLIENT_SECRET` | Required for `oauth` |
| `FASTMCP_JWT_SIGNING_KEY` | Required for `oauth`. At least 32 characters |
| `MCP_OAUTH_REDIRECT_URIS` | Optional. Comma-separated client callbacks to restrict which MCP clients can sign in |

### OAuth state storage

| Variable | Default or requirement |
|---|---|
| `MCP_OAUTH_STORAGE_BACKEND` | `memory` (default), `file` or `dynamodb` |
| `MCP_OAUTH_STORAGE_ENCRYPTION_KEY` | Fernet key, required for `file` and `dynamodb` |
| `MCP_OAUTH_STORAGE_DIR` | Directory for `file`. `/data/oauth` in Docker |
| `MCP_OAUTH_DYNAMODB_TABLE`, `AWS_REGION` | Required for `dynamodb` |

- `memory` loses sessions on restart.
- Run a **single instance**. Sharing OAuth state alone does not guarantee HTTP session continuity across replicas.
- For `dynamodb`, create the table yourself: partition key `collection` and sort key `key` (both strings), with TTL on `ttl`. Give the workload role only `dynamodb:DescribeTable`, `DescribeTimeToLive`, `GetItem`, `PutItem` and `DeleteItem`, on that table.

### HTTP server

| Variable | Default or requirement |
|---|---|
| `MCP_BASE_URL` | `http://localhost:<MCP_PORT>`. Required, with HTTPS, when published |
| `MCP_HOST` | `127.0.0.1` (`0.0.0.0` in the container) |
| `MCP_PORT` | `8000` |
| `TRUST_PROXY_HEADERS` | `false` |
| `MCP_TRUSTED_PROXIES` | Proxy IPs or CIDR ranges, when proxy headers are trusted |

### Logs and telemetry

| Variable | Default or requirement |
|---|---|
| `LOG_LEVEL`, `LOG_STREAM` | `INFO` and `stdout` |
| `OTEL_ENABLED` | `false`. Set to `true` when you have a Collector |
| `OTEL_SERVICE_NAME`, `MCP_ENVIRONMENT` | `mcp-example` and `local` |
| `OTEL_EXPORTER_OTLP_*` | Collector endpoint, `http/protobuf`. HTTPS required outside localhost |

---

## Observability

### Logs

The server writes one JSON event per line to stdout (`LOG_STREAM=stderr` to change). Logs record tool name, duration, identity, roles and outcome. They never record tool arguments or results.

| Event | Meaning |
|---|---|
| `auth.token.accepted`, `auth.oauth.accepted` | The provider accepted the delegated identity |
| `auth.role.check` | A tool permission check ran during discovery or execution |
| `mcp.client.connected` | Session start, only for clients that use the `initialize` handshake. Protocol revisions without it produce no such event |
| `mcp.tools.list` | Tool discovery |
| `mcp.tool.call.start`, `mcp.tool.call.success`, `mcp.tool.call.error` | Tool execution and outcome |
| `mcp.resource.read.*`, `mcp.prompt.get.*` | Resource reads and prompt retrieval (`success` or `error`) |
| `mcp.http.completed` | HTTP response status and duration |

To investigate a request:

- Identify the user with `tid` and `oid`.
- Match the `X-Request-ID` response header to `request_id`.
- With telemetry enabled, follow `trace_id` across spans.

### Telemetry

Optional. Enable it only if you want to send data to a monitoring tool.

**Logs do not need telemetry.** They go to stdout, so your platform collects them as usual. On Amazon EKS, Fluent Bit picks them up with `OTEL_ENABLED=false`.

Enable telemetry only if you also want **traces and metrics**, such as request duration and error counts. The server then sends them over OTLP to an [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/), which forwards them to your monitoring tool.

| Setting | Value |
|---|---|
| `OTEL_ENABLED` | `true` |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Address of your Collector |

- Plain HTTP is accepted only on `localhost`, for example a Collector running as a sidecar in the same pod. Any other address needs HTTPS.
- Audit events are also sent over OTLP. If Fluent Bit already collects stdout, discard the OTLP logs in the Collector to avoid storing them twice.

---

## Testing

Install the development tools:

```sh
pip install -e ".[dev]"
# or
uv sync --locked --extra dev
```

Run the checks (with uv, prefix each command with `uv run --no-sync`):

```sh
pytest --cov
ruff check src tests
ruff format --check src tests
mypy src tests
```

- Coverage must stay at or above **90%**, lines and branches.
- The tests do not sign in to Entra.
- CI runs Python 3.13, 3.14 and 3.15 and audits dependencies with `pip-audit`.

---

## Deployment

### Docker

```sh
docker build -t mcp-example .
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 mcp-example
```

To keep OAuth state across restarts, set `MCP_OAUTH_STORAGE_ENCRYPTION_KEY` and mount a volume:

```powershell
docker run --rm --env-file .env -p 127.0.0.1:8000:8000 `
  -e AUTH_MODE=oauth `
  -e MCP_OAUTH_STORAGE_BACKEND=file -e MCP_OAUTH_STORAGE_DIR=/data/oauth `
  -v fastmcp-oauth-data:/data mcp-example
```

The image runs as a non-root user (UID 10001). Use `GET /health` for liveness and readiness probes.

### Publishing the server

1. Set `MCP_BASE_URL` to the public HTTPS address.
2. Register `<MCP_BASE_URL>/auth/callback` in Entra.
3. Optional: restrict which MCP clients can sign in with `MCP_OAUTH_REDIRECT_URIS`.
4. Inject secrets from a secret manager.
5. Terminate HTTPS in front of the server (your hosting platform or a reverse proxy). The server itself speaks HTTP and does not check it.
6. If only your network should reach the server, restrict source IPs at the load balancer or firewall. The server does not filter by IP. Cloud-hosted MCP clients connect from outside your network.

The server has **no rate limit**. Set one in your gateway, especially on `/register`, which MCP clients call before sign-in and therefore needs no token. The server only caps each registration at 16 KiB.

---

## References

**FastMCP**

- [Documentation](https://gofastmcp.com)
- [Azure (Microsoft Entra ID) integration](https://gofastmcp.com/integrations/azure)
- [Authorization](https://gofastmcp.com/servers/authorization)

**Model Context Protocol**

- [Authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization)
- [Transports](https://modelcontextprotocol.io/specification/latest/basic/transports)
- [Security best practices](https://modelcontextprotocol.io/docs/tutorials/security/security_best_practices)

**Security**

- [OWASP MCP Top 10](https://owasp.org/www-project-mcp-top-10/)
- [OAuth 2.0 Protected Resource Metadata (RFC 9728)](https://www.rfc-editor.org/rfc/rfc9728)
- [Proof Key for Code Exchange, PKCE (RFC 7636)](https://www.rfc-editor.org/rfc/rfc7636)
- [Security best practices for app registrations](https://learn.microsoft.com/en-us/entra/identity-platform/security-best-practices-for-app-registration)

**Microsoft Entra ID**

- [Add App Roles](https://learn.microsoft.com/en-us/entra/identity-platform/howto-add-app-roles-in-apps)
- [Expose a web API](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-configure-app-expose-web-apis)
- [Access token claims](https://learn.microsoft.com/en-us/entra/identity-platform/access-token-claims-reference)

**Tool design**

- [Writing effective tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
