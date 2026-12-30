# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project
uses [Semantic Versioning](https://semver.org).

## [0.1.0] - 2026-12-30

First tagged release.

### Added

- FastMCP server authenticated with Microsoft Entra ID, as an OAuth proxy or with direct JWT
  verification, with App Role checks on tools, resources, and prompts.
- Example tools `add`, `subtract`, `multiply`, and `divide`.
- Structured JSON audit logs, optional OpenTelemetry export, and a `/health` probe.
- Test suite with a 90% coverage gate.

### Changed

- Package is `mcp_example`, managed with `uv` and `uv.lock`.
- Tools, result keys, and documentation are in English.
- `MCP_BASE_URL` is optional locally and follows `MCP_PORT`.

### Removed

- Entra provisioning scripts and infrastructure templates.

### Security

- Loopback-only client redirects by default, expiring and bounded client registrations.
- Startup fails on invalid configuration, identifiers must be GUIDs, and the signing key needs
  32 characters.
- Internal error details are masked and library logs no longer expose session IDs.
