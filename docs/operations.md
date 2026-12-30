# Operating the MCP server with Entra ID

Use Python 3.11, 3.12, or 3.13 in a clean virtual environment. Run the following commands from the repository root.

```sh
python -m pip install --require-hashes -r requirements.txt
python -m pip install --no-deps .
python -m pip check
python -m app
```

Before starting the server, set `AZURE_TENANT_ID` to the directory GUID and `AZURE_CLIENT_ID` to the application client ID. See [provisioning](../scripts/provisioning.md) for the resource IDs. Keep secrets outside Git and synchronized folders.

## Authentication

- `AUTH_MODE=oauth` is the default. Register `<MCP_BASE_URL>/auth/callback` as a Web redirect URI in Entra. Configure `AZURE_CLIENT_SECRET` and a stable random `FASTMCP_JWT_SIGNING_KEY`. Persistent storage also requires an independent Fernet key in `MCP_OAUTH_STORAGE_ENCRYPTION_KEY`. For public URLs, list the exact approved MCP client callbacks in `MCP_OAUTH_REDIRECT_URIS`. Wildcards are rejected.
- `AUTH_MODE=jwt` accepts a delegated access token for this API. The client must obtain it before calling the server. This mode requires neither an OAuth client secret nor proxy storage.
- Both modes require `access_as_user` and either `mcp-trc-read` or `mcp-trc-admin`. Both roles can invoke all four example tools. Manage membership through the assigned security groups in Entra.

Use `MCP_BASE_URL=http://localhost:8000` locally and connect to `http://localhost:8000/mcp`. For public deployments, terminate TLS at the edge, preserve Host, and isolate the backend. Set `TRUST_PROXY_HEADERS=true` only with `MCP_TRUSTED_PROXIES` restricted to trusted addresses. The proxy must replace X-Forwarded-For and X-Forwarded-Proto. Browser origins must match the configured origin. Native clients may omit Origin.

## OAuth state

Select a backend with `MCP_OAUTH_STORAGE_BACKEND`.

| Backend | Configuration and limits |
|---|---|
| `memory` | Default for a single process. No Fernet key required. A restart clears sessions. |
| `file` | Single instance with a private persistent directory at `MCP_OAUTH_STORAGE_DIR`. The container uses `/data/oauth` with UID 10001. |
| `dynamodb` | Experimental. The 0.5.0 adapter warns about API instability. Install `requirements-aws.txt` or build with `docker build --build-arg LOCKFILE=requirements-aws.txt .` |

The [CloudFormation template](../infra/dynamodb.yaml) creates an on-demand table per deployment and a policy to attach to the workload role. Set `MCP_OAUTH_DYNAMODB_TABLE` to the TableName output and `AWS_REGION` to the table region. Wait until TTL is enabled on `ttl`. The server does not create tables. The driver checks TTL and may try to enable it if disabled. The runtime policy blocks that change. The table survives stack deletion and can continue to incur charges.

Keep one replica until staging tests demonstrate concurrency safety, single-use authorization codes, and HTTP session continuity. The adapter uses eventually consistent reads. Do not silently fall back to another backend on failure.

## Migration and recovery

Keep the previous safe image and its matching configuration. Secure the keys in a vault, invalidate incompatible sessions, and plan for users to sign in again. To roll back, restore the last safe image and its matching state backend. Never restore revoked credentials.

## Verification and updates

Install `pytest pytest-asyncio ruff mypy` in the development environment. Run `python -m pytest -q`, `ruff check src tests`, `ruff format --check src tests`, `mypy src tests`, and `./tests/powershell/Provision.Tests.ps1`. The AWS tests use the driver with a simulated client. In staging, verify consent, login, renewal, revocation, group access, HTTPS through the proxy, and IAM permissions on an isolated table.

Use the minimum supported Python version for universal dependency resolution. Repeat testing and auditing after updating each lock.

```sh
uv pip compile pyproject.toml --upgrade --python-version 3.11 --universal --generate-hashes --no-header -o requirements.txt
uv pip compile pyproject.toml --extra aws --upgrade --python-version 3.11 --universal --generate-hashes --no-header -o requirements-aws.txt
uvx pip-audit --disable-pip --no-deps -r requirements.txt
uvx pip-audit --disable-pip --no-deps -r requirements-aws.txt
```

See [Observability](observability.md) for the combined telemetry and AWS profile.
