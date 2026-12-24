# Changelog

[README](README.md) · [Engineering evidence](docs/ENGINEERING_REVIEW.md)

## working_mesh — documentation and ACP release

- Replace the Antigravity headless stream adapter with ACP v1 over sandboxed stdio, session setup, streamed progress, cancellation, bounded messages and failure classification.
- Discover the native Windows install even when PATH is stale; verify local version/help and protocol negotiation.
- Add explicit terminal allow-once permission decisions and deny unattended/out-of-worktree requests.
- Reuse existing authenticated AgentMesh messaging and recovery; preserve Codex execution paths.
- Add a comprehensive operating guide, architecture/lifecycle diagrams, verified troubleshooting cases, public configuration example, original visual assets and reproducible release checks.
- Replace unsupported progress percentages with explicit evidence and remaining acceptance work. No database migration, UI redesign or runtime dependency addition.

## Earlier project milestones (existing Git history)

- `1f78d2f`: validated participant downloads and cleared stale browser sessions.
- `358ccaa`: participant identity diagnostics and connector-key revocation.
- `b77b107`: connector failure detail and credential-rotation workflow.
- `3030a97`: checkpoint metadata and provider selection accuracy.
- `00ad9b5`: structured provider writes and no-usage checkpoint recovery verification.
- `c91bbbe`: Windows setup/lifecycle scripts.
- `9f932b5`: dashboard and browser coverage.
- `566dc5f`: orchestration and worker integrations.

These are milestone summaries, not claims that every provider or physical deployment was verified at those commits. Older [launch](docs/launch-report.md) and [integration](docs/integration-verification.md) reports remain historical snapshots.
