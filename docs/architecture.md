# Architecture and trust boundaries

The [README](../README.md) explains how to start the service. This guide describes how a request moves through the server and where each security decision belongs. The module layout is a project convention. MCP specifies protocol behavior and interoperability.

## Design principles

- Register tools explicitly. Review a tool's schema, permissions, and side effects before exposing it.
- Default to the OAuth proxy, in-memory storage, loopback binding, and disabled proxy trust.
- Validate required configuration at startup. Fail closed when identity, permissions, or required storage are unavailable.
- Keep transport, identity, authorization, storage, and business logic separate.
- Audit outcomes with stable event names. Keep credentials, arguments, and return values out of application audit events.

## Components

```mermaid
flowchart LR
    subgraph ASGI["ASGI application"]
      Proxy[Trusted proxy handling] --> C[CorrelationMiddleware]
      C --> F[FastMCP HTTP application]
    end
    subgraph MCP["FastMCP server"]
      Auth[JWT verifier or OAuth proxy] --> A[AuditMiddleware]
      A --> Checks[Tool authorization] --> Reg[Explicit tool registry]
    end
    Cfg[Settings] --> Auth
    Cfg --> Proxy
    Auth --> Store[(OAuth state)]
    F --> Auth
    Auth -.-> Log[Structured logs]
    A -.-> Log
    C -.-> Log
    A -.-> Telemetry[Optional OTLP export]
    C -.-> Telemetry
```

| Module | Responsibility |
|---|---|
| `__main__.py`, `server.py` | Load the environment, start Uvicorn, compose the ASGI application, and manage resource lifetimes |
| `config.py` | Read settings and define the supported roles and defaults |
| `middleware/endpoint.py` | Check Host, Origin, and the required public scheme |
| `middleware/correlation.py` | Generate request IDs, bind context, record status and latency, and manage the telemetry lifecycle |
| `middleware/audit.py` | Record session initialization, discovery, tool execution, identity, and outcomes |
| `auth/verifier.py` | Integrate FastMCP's Entra providers and reject invalid delegated access |
| `auth/policy.py`, `auth/checks.py` | Interpret validated claims and enforce each tool's allowed roles |
| `auth/oauth_storage.py` | Select the memory, encrypted file, or experimental DynamoDB backend |
| `logging_config.py`, `telemetry.py`, `otel_sdk.py` | Redact sensitive fields, instrument operations, and load optional exporters |
| `tools/` | Define business operations and explicitly register them with the server |
| `infra/`, `scripts/`, `tests/` | Keep deployment templates, provisioning, and verification separate from the installed application |

## Direct JWT request lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant Cli as Client
    participant Corr as Correlation middleware
    participant MCP as FastMCP
    participant V as Entra verifier
    participant Aud as Audit middleware
    participant Chk as Role check
    participant Tool as Tool handler
    Cli->>Corr: POST /mcp with bearer token
    Corr->>Corr: Bind request ID and client address
    Corr->>MCP: Forward request
    MCP->>V: Verify token
    V->>V: Check signature, expiry, issuer, audience, tenant, scope, and roles
    alt Missing or invalid access
        V-->>MCP: Reject
        MCP-->>Cli: HTTP 401 with X-Request-ID
    else Valid user token
        V-->>MCP: AccessToken
        MCP->>Aud: Dispatch tools/call
        Aud->>Aud: Record start
        Aud->>Chk: Check required roles
        alt Insufficient permissions
            Chk-->>Aud: Authorization failure
            Aud->>Aud: Record error
            MCP-->>Cli: MCP error
        else Authorized
            Chk->>Tool: Execute validated operation
            Tool-->>Aud: Result
            Aud->>Aud: Record outcome and duration
            MCP-->>Cli: Result with X-Request-ID
        end
    end
    Corr->>Corr: Clear request context
```

For OAuth, FastMCP resolves proxy state and validates the upstream identity before applying the same delegated scope and role policy. See the [OAuth flow](../README.md#oauth-proxy).

## Trust boundaries

| Input | Control |
|---|---|
| Authorization header | Verify the token against the expected issuer, keys, audience, and lifetime before using claims. |
| Directory identity | Require the configured tenant and delegated `access_as_user` scope. Reject application identities. |
| Role assignments | Entra manages group membership. The server checks the signed `roles` claim. Audit direct assignments in Entra. |
| Host, Origin, and forwarded headers | Restrict public origins, require HTTPS off loopback, and trust only configured proxy addresses. |
| Incoming request IDs | Generate a fresh server-side ID. Use the returned `X-Request-ID` for troubleshooting. |
| Client name and version | Treat these as client declarations. They do not authorize access. |
| Tool arguments | Validate the input schema before execution. Keep payloads out of audit logs. |
| OAuth state | Use private storage, encryption at rest for persistent backends, and independent signing and encryption keys. |
| Environment | Inject secrets from an approved store. Restrict who can change configuration and read telemetry. |

## Design decisions

- [ADR-0001](adr/0001-dual-auth-modes-jwt-and-oauth-proxy.md) covers the two authentication modes.
- [ADR-0002](adr/0002-app-roles-over-oauth-scopes.md) explains role-based authorization.
- [ADR-0003](adr/0003-structlog-for-observability.md) describes structured logging.
- [ADR-0004](adr/0004-powershell-for-entra-provisioning.md) explains the provisioning workflow.
- [ADR-0005](adr/0005-reference-server-with-explicit-tool-registration.md) covers explicit registration.

## Adapting this server

1. Update package metadata, repository URLs, service name, and reporting contacts.
2. Align `ALLOWED_ROLES`, Entra roles, and group assignments with the new domain.
3. Review provisioning names, object IDs, callback URIs, and consent requirements.
4. Replace the arithmetic tools. Retain explicit schemas, accurate annotations, and per-tool authorization.
5. Update the tool inventory, telemetry label allowlist, sensitive field list, and tests.
6. Review ingress controls, request limits, timeouts, and storage requirements. Add application-specific middleware in `create_http_app`.
7. Confirm the [security policy](../SECURITY.md), [operations guide](operations.md), and [observability configuration](observability.md) match the deployment.
8. Record material changes in a new architecture decision record.
