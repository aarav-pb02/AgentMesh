# How AgentMesh works

[README](README.md) · [Architecture](docs/ARCHITECTURE.md) · [Diagrams](docs/DIAGRAMS.md)

For a beginner: the host is a project coordinator. A connector is a local worker supervisor. Your AI tool runs on your own computer, receives a specific task, and returns progress and results. The host stores those reports and decides which eligible worker can take the next task. A browser joining a project does not start a worker by itself.

| Stage | Plain explanation | Technical responsibility |
| --- | --- | --- |
| Host preparation | Create private settings without replacing existing ones | `server/setup_config.py`, `.env.example`, `setup.ps1` |
| Server startup | Bind a local/private address, prepare storage and serve the app | `server/__main__.py`, `server/app.py`, `backend/api.py`; launcher `start.ps1` |
| Database initialization | Create missing SQLite tables for projects, participant key digests and events | `backend/store.py` SQLAlchemy metadata; no migration introduced here |
| Project creation | Host enters its deployment token and receives a project session/invitation | `CreateProject` in `backend/models.py`, API `/projects`, `Store.create` |
| Participant authentication | Joining exchanges an invitation for an independent bearer key | `Store.join`, `Store.authorize`; frontend `ConnectorAccess.tsx` validates identity before downloading |
| Device/worker registration | A connector registers a device and owned workers on its authenticated socket | `connector/__main__.py`, `DeviceConnector.run`, API `register`, `Store.register` |
| Provider detection | Check local commands/help and available sign-in status | `connector/providers.py`; host readiness describes the host only |
| Task creation | Draft starter tasks or a reviewed custom plan describe work and dependencies | `Store.create/add_task/import_plan`, Pydantic task/plan models |
| Capability matching | Pick an idle capable worker with allowance; reserve host worker as fallback | `backend/scheduler.py` `eligible/schedule/assign` |
| Assignment ownership | Give the task a version and heartbeat-backed lease | `assign`, `Store._pulse_agent`; snapshots carry the handoff to the owning connector |
| Workspace preparation | Keep each assignment version separate and reject missing checkpoint commits | `connector/workspace.py` `prepare/verify/claim_invocation` |
| Automated execution | Run one authorized local tool process | `connector/adapters.py`, `connector/acp.py`; no inference in the host |
| Manual execution | Print the handoff; a person does the work and submits reports | `ManualAdapter`, connector terminal `/checkpoint`, `/done`, assisted API |
| Messaging | Send questions, contracts and blockers through project-authorized events | `connector/mail.py`, `Store.send_message/history`, frontend communication view |
| Progress | Stream milestones while heartbeat continues independently | adapter `progress`, connector `_heartbeat`, API checkpoint commands |
| Checkpoint persistence | Save reported work and Git provenance, not arbitrary local file contents | `Worktrees.checkpoint`, `Store.progress`, SQLite state/events |
| Heartbeat monitoring | Distinguish warning/offline age from confirmed provider failure | `backend/api.py` monitor, scheduler `health`; default 30/60 seconds |
| Worker disconnect | Preserve local work; expire lease if heartbeats stop | connector run cleanup, scheduler health/flag; reconnect backoff capped at 30 seconds |
| Quota/failure report | Mark a provider unavailable only when a failure is reported | adapter classification, `Store.error/_fail`; silence never proves quota |
| Reassignment | Select a different eligible worker and increment assignment version | scheduler `flag/schedule`, max four automatic attempts, stale reports rejected |
| Repository synchronization | Make committed work available to other authorized clones explicitly | normal Git publish/fetch; optional connector `--fetch-origin`; no automatic push/merge |
| Completion | Send results for human review, then unlock dependent tasks | `Store.progress(finish=True)` → `review`; host `approve` → `completed` |

The original `client/`, `shared/protocol.py`, `server/router.py`, `server/rooms.py` and `server/connections.py` also implement a separate in-memory `/ws` room-chat service. Project orchestration uses `/api/v1/projects/{id}/live` and SQLite instead. Their envelopes, identities, heartbeat timings and persistence guarantees must not be mixed.

Known gaps include live successful provider writes, physical updated connector verification, simultaneous two-provider collaboration, live failover, mid-turn message delivery and automatic transfer of uncommitted files. [Current evidence](docs/ENGINEERING_REVIEW.md) and [limits](SECURITY.md) qualify the walkthrough.
