# Operating the MCP server with Entra ID

Use Python 3.11, 3.12, or 3.13 in a clean virtual environment. Run the following commands from the repository root.

```sh
uv sync --locked --no-dev
uv run --no-sync python -m mcp_example
```

Before starting the server, set `AZURE_TENANT_ID` to the directory GUID and `AZURE_CLIENT_ID` to the application client ID. The [README](../README.md#1-prepare-entra-id) lists the required registration settings. Keep secrets outside Git and synchronized folders.

## Authentication

- `AUTH_MODE=oauth` is the default. Register `<MCP_BASE_URL>/auth/callback` as a Web redirect URI in Entra. Configure `AZURE_CLIENT_SECRET` and a stable random `FASTMCP_JWT_SIGNING_KEY`. Persistent storage also requires an independent Fernet key in `MCP_OAUTH_STORAGE_ENCRYPTION_KEY`. For public URLs, list the exact approved MCP client callbacks in `MCP_OAUTH_REDIRECT_URIS`. Wildcards are rejected. On a loopback base URL with no list, only `http://localhost` and `http://127.0.0.1` callbacks are accepted.
- `AUTH_MODE=jwt` accepts a delegated access token for this API. The client must obtain it before calling the server. This mode requires neither an OAuth client secret nor proxy storage.
- Both modes require `access_as_user` and either `mcp-trc-read` or `mcp-trc-admin`. Both roles can invoke all four example tools. Manage membership through the assigned security groups in Entra.

Use `MCP_BASE_URL=http://localhost:8000` locally and connect to `http://localhost:8000/mcp`. For public deployments, terminate TLS at the edge, preserve Host, and isolate the backend. Set `TRUST_PROXY_HEADERS=true` only with `MCP_TRUSTED_PROXIES` restricted to trusted addresses. The proxy must replace X-Forwarded-For and X-Forwarded-Proto. Browser origins must match the configured origin. Native clients may omit Origin.

## OAuth state

Select a backend with `MCP_OAUTH_STORAGE_BACKEND`.

| Backend | Configuration and limits |
|---|---|
| `memory` | Default for a single process. No Fernet key required. A restart clears sessions. |
| `file` | Single instance with a private persistent directory at `MCP_OAUTH_STORAGE_DIR`. The container uses `/data/oauth` with UID 10001. |
| `dynamodb` | Experimental. The 0.5.0 adapter warns about API instability. Install with `--extra aws` or build with `docker build --build-arg PROFILE=aws .` |

Create the DynamoDB table with your infrastructure tooling: partition key `collection` and sort key `key` (both strings), with TTL enabled on `ttl`. Set `MCP_OAUTH_DYNAMODB_TABLE` and `AWS_REGION`. Grant the workload role access to that table only, and deny `dynamodb:UpdateTimeToLive` at runtime. The server does not create tables.

Keep one replica until staging tests demonstrate concurrency safety, single-use authorization codes, and HTTP session continuity. The adapter uses eventually consistent reads. Do not silently fall back to another backend on failure.

## Migration and recovery

Keep the previous safe image and its matching configuration. Secure the keys in a vault, invalidate incompatible sessions, and plan for users to sign in again. To roll back, restore the last safe image and its matching state backend. Never restore revoked credentials.

## Verification and updates

Run the commands in the [README testing section](../README.md#testing). The AWS tests use the driver with a simulated client. In staging, verify consent, login, renewal, revocation, group access, HTTPS through the proxy, and IAM permissions on an isolated table.

Update dependencies through Dependabot or with `uv lock --upgrade`, then repeat tests and the audit.

See [Observability](observability.md) for the combined telemetry and AWS profile.
