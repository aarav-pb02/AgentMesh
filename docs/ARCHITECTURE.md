# Architecture and engineering boundaries

[Project guide](../README.md) · [Documentation index](INDEX.md)


AgentMesh is a centralized, single-process host with independent local connectors. The host routes and validates; workers execute. SQLite persists project snapshots plus ordered, audience-filtered events. HTTP handles browser actions; project WebSockets deliver snapshots/replay and acknowledge worker commands. Local stdio connects a worker to its authorized provider.

![Original network architecture illustration](assets/diagrams/network.svg)

| Module | Responsibility |
| --- | --- |
| `server/__main__.py` | Configuration, trusted IPv4 bind, Uvicorn launch and graceful stop |
| `backend/api.py` | HTTP/WebSocket authorization, validation, rate limits, snapshots, monitor and static dashboard |
| `backend/store.py` | SQLite transactions, participant access, event audience, tasks, checkpoints and demo state |
| `backend/scheduler.py` | Pure scheduling, liveness, assignment leases, recovery and budgets |
| `connector/session.py` | Multiplex workers, reconnect, heartbeats, mailbox, execution and result reporting |
| `connector/workspace.py` | Authorized Git worktrees, verification, checkpoints and invocation marker |
| `connector/adapters.py`, `connector/acp.py` | Provider transport, sandbox args, progress, permissions and process cleanup |
| `frontend/src/store.ts` | Browser session, authenticated API/stream, replay deduplication and rejected-session cleanup |
| `frontend/src/ConnectionWizard.tsx`, `ConnectorAccess.tsx` | Worker profile export and validated participant access-file download |

The original room-chat service shares the server process but uses a distinct `/ws` router and in-memory rooms. Project messaging is not a room invitation and does not use that envelope. The [14 Mermaid diagrams](DIAGRAMS.md) cover deployments, authentication, both transports, routing, lifecycles, recovery, checkpoints, Git and provider boundaries.

Engineering limits: one host process, no transport encryption by default, bearer participant identity, whole-project state transactions suitable for a small prototype, no distributed exactly-once provider execution, no automatic Git merge, and no direct model-to-model connection. Capacity constants are protective bounds, not load-test performance claims. [Internal walkthrough](../WORKING.md) · [Security](../SECURITY.md).
