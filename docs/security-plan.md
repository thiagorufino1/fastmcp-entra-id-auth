# FastMCP and Entra ID security implementation plan

December 30, 2026 · Baseline `main` at `b06be28`

> Historical planning record. The checklist describes the original work and release criteria. For current settings, see [Operations](operations.md). The server now defaults to OAuth and memory storage.

## Goals and evidence

Address the 60 [Dependabot alerts](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/dependabot) and six [code scanning findings](https://github.com/thiagorufino1/fastmcp-entra-id-auth/security/code-scanning), preserve authorized access, and prepare OAuth for a future multi-replica deployment.

Keep Entra as the identity provider. Separate token verification, per-tool authorization, and proxy state. Declare extras and dependency locks in the Python packaging workflow. The project uses Hatchling, Uvicorn, and PowerShell. No Java module requires a Maven POM.

See [architecture](architecture.md), [authentication modes](adr/0001-dual-auth-modes-jwt-and-oauth-proxy.md), [App Roles](adr/0002-app-roles-over-oauth-scopes.md), and the [inventory of alert IDs and candidate versions](security-inventory.md).

The initial dependency findings comprised four critical, 21 high, 29 medium, and six low alerts. The code scanner reported three high and three medium findings. Prioritize preventing unauthorized grants and protecting credentials while validating the major version upgrade.

| Component | Baseline to candidate | Required validation |
|---|---|---|
| FastMCP | 3.2.4 to 4.2.12 with the Azure extra | Adapt authorization and test direct calls, including Dependabot alert #1. |
| MCP SDK | 1.27.1 to 2.4.1 | Retest transport, discovery, types, and clients. |
| py-key-value-aio | 0.4.4 to 0.5.0 | Verify async storage and the DynamoDB extra. |
| Critical alerts #25, #32, #42, #43 | AnyIO 4.17.0, PyJWT 2.15.1, certifi 2026.11.20, Authlib absent | Recheck every final lock against the advisories. |

The baseline review covered 68 pinned packages and the declared development tools. It included inspection of the fastmcp-slim and py-key-value-aio distributions. To reproduce the initial experiment, save the following to a temporary `candidate.in` file.

```text
fastmcp[azure]==4.2.12
python-dotenv>=1.2
structlog>=24.4
py-key-value-aio[filetree,memory,wrappers-encryption,dynamodb]==0.5.0
platformdirs
uvicorn
cryptography
```

```sh
uv pip compile candidate.in --python-version 3.12 --python-platform x86_64-unknown-linux-gnu -o candidate.txt
uvx pip-audit --disable-pip --no-deps -r candidate.txt
```

The Linux candidate contained 86 packages. None of the resolved versions matched the 60 affected ranges. The audit found no known vulnerabilities in that candidate. Windows, application behavior, and the container image still required independent checks. Alert #36 had no first patched version and listed an affected range ending at 2.13.0.

The initial Windows Python 3.12 test run stopped because pytest-asyncio required an explicit fixture loop scope. With `-o asyncio_default_fixture_loop_scope=function`, collection then failed at `src/app/auth/checks.py:1` because `fastmcp.server.auth.authorization` was missing.

## Delivery rules

Preserve Python 3.11 through 3.13 support, with Python 3.12 as the initial container target. Use ephemeral test credentials. Deny access if identity, authorization, or required state is missing. Exclude tokens, codes, secrets, and payloads from audit events. Reproduce each defect, apply the fix, rerun tests, and commit by responsibility.

## 1. P0 · Provisioning and secrets

- [ ] Test duplicate names, ownership mismatches, wrong tenants, safe reruns, and cancellation with a simulated Graph client in `tests/powershell/Provision.Tests.ps1`. Ambiguous operations must grant and delete nothing.
- [ ] Resolve scanning findings #1 and #2 in `scripts/modules/McpEntra.psm1`. Require explicit IDs before reuse. Check tenant, resource type, ownership, and deployment identity. Distinguish app IDs, object IDs, and service principals. Review admin group membership before grants. Use equivalent checks in the removal script.
- [ ] Address #3 by making secret export optional. Create files exclusively with a private Windows ACL or Unix mode 0600. Refuse existing paths and unsafe output. Prefer a secret manager for deployments.
- [ ] Address #6 by ignoring `.env.*` while retaining `.env.example` in Git and Docker. Verify `git check-ignore -v .env.stg`. Review history without printing credentials and rotate exposed secrets.
- [ ] Run the PowerShell suite on both operating systems. Confirm ownership, permissions, and repeatable provisioning.

## 2. P0 · Transport and audit

- [ ] Test direct requests, trusted proxies, forwarded address chains, invalid origins, and unexpected hosts.
- [ ] Address #4 by interpreting proxy headers once, with an explicit trusted peer allowlist. Configure the edge to replace untrusted headers. Record the ASGI client address.
- [ ] Address #5 in the entry point, settings, server, Dockerfile, and examples. Default to loopback for local development. Require public HTTPS, isolate the backend, and validate Host and Origin when present. Test native clients without Origin. Never redirect public plaintext bearer requests.
- [ ] Run `pytest tests/unit/test_correlation_middleware.py tests/integration/test_transport.py`. Verify 403 responses for disallowed origins, trustworthy client attribution, and container health checks.

## 3. P0 · Dependencies and compatibility

- [ ] Capture the baseline in an isolated environment. Set fixture loop scope explicitly. Correct repository URLs and declare direct imports, including Starlette and Pydantic. Keep AWS optional.
- [ ] Move AuthCheck and AuthContext to `fastmcp.utilities.authorization`. Preserve the any-role policy. Review middleware, decorators, test clients, and test collection without broadly suppressing warnings.
- [ ] Generate hashed profiles with markers for every supported Python version. The original lock came from Python 3.14 while Docker used 3.12.7. Verify supported image patches and digests, installation hashes, and `pip check`.
- [ ] Run pytest, Ruff, mypy, and pip-audit for each applicable profile. If the major upgrade stalls, assess a separate 3.x patch against the same advisories.

## 4. P1 · MCP authentication and authorization

- [ ] Use ephemeral keys and simulated key lookup to test both modes, resource discovery, 401 challenges, insufficient scope, expiration, key rotation, wrong audience, wrong tenant, and wrong issuer. Reject ID tokens and tokens for other APIs.
- [ ] Apply the same delegated scope and App Role checks after provider verification. Validate roles after refresh. Preserve read OR admin access to all four example tools.
- [ ] Verify discovery, execution, and direct calls after transformations. A denied tool must remain hidden and its handler must never run. Include an admin-only fixture.
- [ ] Validate PKCE S256, single-use state, per-client consent, exact callbacks, resource indicators, and audiences at each hop. Prevent token passthrough. Review pre-registration, CIMD, and dynamic registration before adding client modes.
- [ ] Test renewal, revocation, tenant switching, and session isolation. Never accept a session ID as identity. Review audit fields and validate with a real MCP client in staging.

## 5. P1 · Memory and local files

- [ ] Support `MCP_OAUTH_STORAGE_BACKEND=memory|file|dynamodb`. Keep JWT independent of OAuth state and reject invalid backends. Use memory by default for one process.
- [ ] Keep storage selection in `src/app/auth/oauth_storage.py`. Use private directories and persistent volumes for file storage. Separate Fernet encryption and signing keys.
- [ ] Test writes, reads, expiry, deletion, collection isolation, restarts, permission failures, and wrong keys. Plan reauthentication if old state is incompatible. Avoid silent fallback to memory.

## 6. P2 · Optional DynamoDB

- [ ] Load the asynchronous adapter only when selected. Use the workload role, explicit region and table, and `auto_create=False`. Isolate environments and share keys only with authorized replicas.
- [ ] Define string keys `collection` and `key`, TTL, encryption, metrics, and least-privilege IAM in `infra/dynamodb.yaml`. Separate provisioning and runtime permissions. Estimate request, storage, backup, log, and KMS costs.
- [ ] Test expired records awaiting deletion, cross-replica reads, concurrent code redemption, throttling, outages, and IAM. Only one redemption may succeed. Require atomic consumption or block multi-replica rollout.
- [ ] Test HTTP session continuity separately from OAuth storage. Confirm async client cleanup and document rotation, reauthentication, and rollback.

## 7. Release and rollback

- [ ] Test supported Python versions and PowerShell in CI. Verify non-root images, locks, image scanning, and secret detection. Pin actions to commit SHAs, restrict permissions, and rerun the original scanner.
- [ ] After merging into the default branch, check all 66 findings in GitHub and attach verification evidence. Triage new alerts. A clean dependency audit alone cannot close code scanning findings.
- [ ] Roll out gradually. Monitor login failures, 401 and 403 responses, storage errors, and latency. Stop for unauthorized access. Keep the last safe image and compatible configuration. Invalidate incompatible sessions and never restore revoked secrets.

## References

- [MCP authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization), [security practices](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices), [transports](https://modelcontextprotocol.io/specification/latest/basic/transports), [Python SDK](https://github.com/modelcontextprotocol/python-sdk).
- [FastMCP authorization](https://gofastmcp.com/docs/servers/authorization), [FastMCP 4.2.12](https://pypi.org/project/fastmcp-slim/4.2.12/), [storage 0.5.0](https://pypi.org/project/py-key-value-aio/0.5.0/).
- [Entra claims](https://learn.microsoft.com/en-us/entra/identity-platform/claims-validation), [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), [RFC 9728](https://www.rfc-editor.org/rfc/rfc9728), [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707).
- [DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html), [read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html), [pricing](https://aws.amazon.com/dynamodb/pricing/), [OWASP MCP Top 10](https://owasp.org/www-project-mcp-top-10/).
