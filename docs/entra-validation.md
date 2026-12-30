# MCP validation with Microsoft Entra ID

On December 30, 2026, the FastMCP client tested the local server over HTTP using two real Entra sign-in flows. The temporary single-tenant registration required assignment and exposed the delegated `access_as_user` scope. The test user had the `mcp-trc-read` role. No tenant-wide admin consent was granted.

| Check | Direct JWT | OAuth proxy |
|---|---|---|
| Interactive Entra login and tool discovery | Passed | Passed |
| Addition, subtraction, multiplication, and division with 6 and 2 | 8, 4, 12, 3 | 8, 4, 12, 3 |
| Server credential | None required | Temporary secret removed after the test |

The OAuth test used in-memory storage, the Web callback `http://localhost:8000/auth/callback`, and a local client callback at `http://localhost:18761/callback`. The JWT test used a public client callback at `http://localhost` with a dynamic port. The lab shared a registration between the API and client. For production, separate client registrations and permissions by environment, review callbacks, and avoid long-lived secrets.

After the initial test, a single security group assignment replaced the direct user assignment. The JWT test passed again without the `groups` claim. The MCP server relies on signed App Roles. Verify assignment sources in Entra.

## Repeat the JWT smoke test

1. Follow the [operations guide](operations.md) to install the package. Use the same Python environment in both terminals. Set the directory and client GUIDs, `AUTH_MODE=jwt`, and `MCP_BASE_URL=http://localhost:8000` in the local `.env`. Keep tokens out of the file.
2. Run `python -m app` from the repository root. Confirm that your server owns port 8000.
3. In another terminal, run `python scripts/verify_entra.py`. Verify the application identity in the Microsoft sign-in window. The script uses the lab registration as a public client and checks the exact tool inventory and all four results. The access token stays in memory.
4. Stop the server with Ctrl+C. The registration remains in Entra until explicitly removed. When retiring the lab, verify the tenant and object IDs, remove only the temporary application, confirm service principal removal, and separately review the temporary group. Retire the local profile. Avoid using broad teardown automation for this lab.

## Security review

This review follows the [OWASP MCP Top 10 for 2025](https://owasp.org/www-project-mcp-top-10/). It does not constitute certification.

| Risk | Local evidence | Follow-up |
|---|---|---|
| MCP01 · Token and secret handling | Git ignores the lab environment file. Azure confirmed no remaining application passwords after testing. | Review expiration, storage, and credential removal for each deployment. |
| MCP02 · Privilege escalation | The read role was sufficient for all four operations. | Test removal and token renewal with a separate staging user. |
| MCP03 · Tool poisoning | Explicit registration and an exact inventory check. | Review changes to names, descriptions, parameters, permissions, and effects in every PR. |
| MCP04 · Supply chain | Hashed locks, dependency audits, and Actions pinned by SHA. | Check image provenance and components at release time. |
| MCP05 · Command injection | The tools use integer inputs and local arithmetic. | Limit request size, duration, and concurrency. Keep tool arguments away from shells. |
| MCP06 · Prompt injection | Current tools return structured numbers. | Treat external text as untrusted and require confirmation for sensitive actions. |
| MCP07 · Authentication and authorization | Two live flows and local rejection tests for invalid issuer, audience, tenant, scope, and roles. | Test revocation and key rotation. Never forward MCP bearer tokens to other APIs. |
| MCP08 · Audit and telemetry | No UPN, arguments, or results in application audit events. Session IDs are hashed. Uvicorn access logging is disabled to keep authorization codes out of URL logs. | Restrict access and retention. Check SDK and proxy logs separately. |
| MCP09 · Unmanaged servers | Loopback development binding and a dedicated test registration. | Track deployments, owners, and retirement dates. |
| MCP10 · Excessive context | Responses contain operands and results only. | Verify isolation between users, sessions, and concurrent replicas before sharing state. |

## Review criteria for new tools

- Follow [Anthropic's tool design guidance](https://www.anthropic.com/engineering/writing-tools-for-agents). Explain when to use each operation, its parameters, and limits. Evaluate agent tool selection, accuracy, and error recovery, including division by zero. Protocol tests alone do not measure agent choices.
- Follow [MCP authorization](https://modelcontextprotocol.io/specification/latest/basic/authorization) and [security best practices](https://modelcontextprotocol.io/specification/latest/basic/security_best_practices). Check audience per resource, preserve PKCE and client consent, and verify authorization at execution. Session IDs do not prove identity.
- Apply [transport requirements](https://modelcontextprotocol.io/specification/latest/basic/transports) and [Microsoft's registration guidance](https://learn.microsoft.com/en-us/entra/identity-platform/security-best-practices-for-app-registration). Check Origin, restrict trusted proxies and callbacks, require public HTTPS, and test the deployed ingress.
