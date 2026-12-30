# ADR-0006: Keep provisioning and infrastructure outside this repository

## Status

Accepted

## Context

The PowerShell provisioning scripts, CloudFormation templates, Collector profiles, and dashboards
were specific to one environment and had to be maintained and security-reviewed with the server.

## Decision

This repository ships the application, its tests, and its container image. Entra registrations,
cloud resources, and observability configuration are managed by the operator's own tooling,
following the requirements in the README and operations guide. Supersedes ADR-0004.

## Consequences

- The codebase and review surface are smaller.
- Nothing here enforces "assignment required" or group-only role assignment. Operators must
  enforce and audit both in Entra.
