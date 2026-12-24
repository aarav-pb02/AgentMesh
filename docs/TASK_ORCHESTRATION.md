# Task orchestration

[Project guide](../README.md) · [Documentation index](INDEX.md)


Projects begin as drafts with four starter tasks. A host can replace an unstarted draft with a validated plan (1–16 tasks, unique keys, dependencies listed first), or add tasks up to the project limit. An optional local Codex/Claude planner calls a provider and therefore requires explicit usage approval; it is not part of a no-credit setup.

Starting a project marks tasks reviewed and permits scheduling. Added tasks need approval before assignment. The scheduler considers task priority (1 before 2 before 3), completed dependencies, worker availability, all requested capabilities, request/spend limits and previously tried workers. It sorts eligible workers by non-host before host, lower requests, name and ID. This is deterministic selection, not AI-based planning or a performance optimizer.

Each assignment consumes one configured request allowance, receives a lease and increments its version. Workers can run one active assignment each. Automated workers use separate task/version worktrees; manual workers receive the handoff and report results themselves. A host server does not implicitly become a coding worker: a registered host-marked connector must be available and capable.

Successful real execution submits the task to `review`. Host approval sets `completed` and unlocks dependents. Demo finish controls bypass the real review exercise because they are explicitly simulated. Project pause stops new scheduling; task pause ends that assignment. Cancelling/pausing superseded assignments causes connectors to stop their local automated process when they observe the updated snapshot.

Automatic assignment is capped at four attempts. Explicit host retry resets the attempt allowance and tried-worker list. Task requests/messages do not override host control. See [task lifecycle diagram](DIAGRAMS.md#task-lifecycle), [scheduler](../backend/scheduler.py), [store controls](../backend/store.py), and [recovery](FAILURE_RECOVERY.md).
