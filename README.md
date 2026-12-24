<p align="center"><img src="docs/media/agentmesh-flow.svg" alt="AgentMesh status diagram showing a task transferred from a blocked worker to an eligible backup" width="900"></p>

# AgentMesh

AgentMesh coordinates AI coding workers across devices. A central host assigns tasks, saves checkpoints, and transfers unfinished work when a worker disconnects or reports that it cannot continue. Several workers can share one laptop, and teammates can connect from other devices over a trusted LAN.

## Try the demo

From the project folder in Windows PowerShell:

```powershell
.\setup.ps1
.\start.ps1
```

Use Python 3.11+, Node.js 22.12+ or 24+, npm, and Git. The launcher prints the dashboard URL. Select **Launch demo → Start project → Exhaust Atlas quota** to see Relay take over the backend task. The demo runs against the real scheduler and database with simulated workers, so it uses no provider allowance.

[Installation and teammate setup](docs/getting-started.md) · [Launch verification](docs/launch-report.md) · [Provider compatibility](docs/providers.md) · [Project API](docs/mvp-protocol.md)

[Latest integration verification](docs/integration-verification.md) covers restricted Codex file changes, multi-worker profiles and the remaining live-provider checks.

If the dashboard joins successfully but the Python connector fails, see the [LAN connector guide](docs/lan-connector.md). The connector now reports authentication and registration rejection reasons. Use the participant's connector key for the selected project. After a local credential rotation, **Open saved project → Import private access file** can restore the existing dashboard session.

The [participant authentication report](docs/participant-authentication.md) documents validated access-file downloads, stale-session handling, individual key regeneration and the no-usage connector check.

## Current progress

**35 automated tests passed** in the launch verification — 28 Python, 4 frontend, and 3 Chrome browser tests. **0 npm vulnerabilities** were reported by that run after removing the affected test runner. Four connector processes registered five workers on one computer.

These are approximate development estimates from the launch report. A 100% row refers to the current local MVP scope. Physical testing and live provider verification have separate rows.

| Area | Estimate | Evidence or remaining work |
| --- | ---: | --- |
| Backend infrastructure | 100% | Local FastAPI host and SQLite persistence verified |
| Frontend and dashboard | 100% | Production build and Chrome workflows passed |
| Communication system | 100% | Room-scoped WebSockets, message history and replay verified |
| Task scheduling | 100% | Capability matching, dependencies and request limits verified |
| Automatic failure recovery | 100% | Local quota and heartbeat scenarios verified |
| Installation and startup | 100% | Windows scripts, port fallback and graceful shutdown verified |
| Git collaboration | 75% | Isolated worktrees verified. Cross-laptop checkpoint transfer remains to be tested |
| Codex integration | 65% | Signed-in CLI reached the provider. Windows blocked direct edits. Structured-file mode passed a mocked test |
| Claude Code integration | 35% | Adapter and fixtures exist. Live CLI installation, sign-in and execution are unverified |
| Antigravity integration | 35% | Headless adapter and assisted workflow exist. Live execution is unverified |
| Real AI-to-AI collaboration | 25% | Queued requests and replies are delivered at assignment boundaries. Live multi-provider work remains unverified |
| Physical multi-laptop testing | 15% | Local multi-process test passed. Four physical laptops remain untested |

## Next milestones

Keep the current dashboard and focus on real execution. Work through these milestones in order.

1. **Prove Codex can write and test a file.** Use a disposable Git worktree. Preserve Windows sandbox protections and verify AgentMesh’s structured-file mode with an approved live request.
2. **Connect Claude Code.** Install and sign in through the official CLI. Verify one task, a worktree edit and the usage report.
3. **Connect Antigravity.** Test the documented headless interface. Use assisted mode where workspace approvals require a person.
4. **Run a two-provider project.** Give the workers separate tasks and verify that they exchange a technical contract and produce compatible output.
5. **Test real-worker failover.** Use a controlled stop or configured limit, then verify that the replacement resumes from a checkpoint and the old assignment cannot overwrite it.
6. **Connect four physical laptops.** Verify registration, message delivery, checkpoints, recovery and Git handoff on the same trusted LAN.
7. **Add interactive communication.** Evaluate supported ACP or MCP interfaces. Keep queued handoffs available for providers that accept messages only between assignments.

## How it works

| Component | Responsibility |
| --- | --- |
| FastAPI host | Authenticates participants, routes events and schedules work |
| SQLite | Stores tasks, checkpoints, decisions and activity history |
| Python connector | Registers workers, renews leases and runs authorized local adapters |
| React dashboard | Shows workers, assignments, recovery events and usage |
| Git worktrees | Keep different task assignment versions in separate branches and directories |

Keep deployment tokens, provider credentials, local databases and private task logs out of Git. The default binds to loopback. The LAN MVP uses unencrypted HTTP and WebSockets. Use a trusted private network.
