# Security and privacy

[README](README.md) · [Authentication](docs/AUTHENTICATION.md) · [Engineering review](docs/ENGINEERING_REVIEW.md)

AgentMesh is an experimental trusted-LAN prototype, not a hardened internet service. Run one host process on loopback/private IPv4. Do not forward router ports, bind publicly, disable firewalls or bypass provider permission controls. HTTP/WS traffic is unencrypted: credentials, task text and checkpoints can be observed by someone with network visibility. Host restriction is not encryption.

Participant bearer keys are scoped to a project; SHA-256 digests are stored in SQLite. Host-only operations, device/agent ownership, assignment versions/leases, private event audiences, payload limits and rate limits are checked server-side. Direct messages are private to participant owners, not cryptographically isolated between workers under the same owner. There is no independent identity proof, MFA or end-to-end encryption.

Provider sign-in remains local. Adapters strip `AGENTMESH_*` variables from task processes and use verified versioned worktrees. Other local environment variables may still be inherited by provider tools: avoid running workers in a shell with unrelated sensitive credentials. Codex requests a sandbox; structured proposals receive path/size checks. Antigravity requests its sandbox and explicit allow-once permission approval. These controls depend on provider behavior and operating-system support and are not a containment certification.

Keep private files under `.agentmesh/` where possible. Access files, `.env*` (except `.env.example`), SQLite files, virtual environments, logs, generated worktrees and frontend build/test artifacts are ignored. An ignore rule cannot remove a previously committed secret. Review each commit and the historical scan before release.

## Exposed credentials

Revoke/regenerate affected participant keys in Connections, then privately transfer replacement access files to their owners. Renew invitations to prevent future use. For an exposed deployment token, stop the server gracefully, replace the token privately, and restart with the same database. Provider/OAuth credentials must be revoked through the provider, not AgentMesh. Rotation is more urgent than hiding a leaked commit; never silently rewrite history.

## Reporting

Use an available private repository security-reporting channel or contact the repository owner privately. No specific private disclosure service is assumed configured. Public issues should contain only redacted reproduction steps and source/test references. Never include access JSON, database exports, authentication URLs with temporary secrets, personal filesystem paths or unredacted terminal screenshots.

The release review is a bounded repository inspection, not a penetration-test or dependency-vulnerability certification. It records findings and unverified behavior in [ENGINEERING_REVIEW.md](docs/ENGINEERING_REVIEW.md).
