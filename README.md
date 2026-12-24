<p align="center"><img src="docs/assets/logos/agentmesh.svg" alt="AgentMesh connected-node logo" width="88"></p>
<p align="center"><img src="docs/assets/banner.svg" alt="AgentMesh — independent workers, shared project context, one coordination layer" width="960"></p>
<p align="center">
  <a href="LICENSE"><img alt="License: Apache 2.0" src="https://img.shields.io/badge/license-Apache_2.0-818cf8"></a>
  <img alt="Python 3.11 or newer" src="https://img.shields.io/badge/Python-3.11%2B-38bdf8">
  <img alt="FastAPI and React" src="https://img.shields.io/badge/FastAPI_%2B_React-local_network-38bdf8">
  <a href="docs/TESTING.md"><img alt="Status: experimental MVP" src="https://img.shields.io/badge/status-experimental_MVP-a78bfa"></a>
</p>

# AgentMesh

**Coordinate coding workers across your own computers, with reviewed tasks, shared checkpoints and visible recovery.**

AgentMesh is a trusted-LAN collaboration prototype. A Python host owns the project state. Local connectors register workers, receive assignments and run supported coding tools in Git worktrees. A React dashboard shows progress, messages and failures. The host does not perform AI inference: each automated worker uses the separately authorized provider account on its own device.

[Start here](docs/GETTING_STARTED.md) · [How it works](WORKING.md) · [Architecture](docs/ARCHITECTURE.md) · [Troubleshooting](docs/troubleshooting/README.md) · [Verification report](docs/ENGINEERING_REVIEW.md)

## Why build it?

A team can have several useful coding tools but no shared view of who is doing what, what a stopped worker left behind, or which task is safe to resume. AgentMesh puts those coordination details in a project that outlives a single terminal session.

Its distinguishing choices are local execution, provider-independent scheduling, versioned assignment ownership and explicit checkpoint provenance. You can register several workers on one device or distribute them across independently authorized devices. It is not a pooled-credit service, and it never bypasses provider quotas.

## What works today

| Area | Implementation and evidence |
| --- | --- |
| Project access | Host/member roles, invitations, hashed participant keys, access-file download, revocation and renewal; HTTP, WebSocket and browser fixtures |
| Communication | Authenticated project snapshots, replay, direct messages and broadcasts; server-side participant and project boundaries |
| Scheduling | Capability matching, dependency gates, request caps, host fallback, versioned leases and host review |
| Recovery | Reported failures trigger recovery; missing heartbeats use configurable warning/offline thresholds; controlled fixtures verify failover |
| Local execution | Git worktrees per task version, validated Codex proposals, streamed provider updates and cancellation |
| Persistence | SQLite project snapshots, checkpoints and filtered event history |
| Dashboard | Live overview, task board, worker setup, communication and recovery views |

**Evidence boundary:** the two-device dashboard join was reported by the operator. New physical desktop connector execution, successful live coding, two-provider collaboration and live-provider failover are still unverified. Historical percentage estimates are not completion measurements.

## Architecture

```mermaid
flowchart LR
    UI[Browser dashboards] <-->|HTTP and project WebSocket| HOST[FastAPI host]
    HOST <--> DB[(SQLite state and events)]
    HOST <-->|Authenticated project WebSocket| LAP[Laptop connector]
    HOST <-->|Authenticated project WebSocket| PC[Desktop connector]
    LAP <-->|ACP JSON-RPC over stdio| AGY[Antigravity sandbox]
    PC <-->|CLI JSONL| CODEX[Codex sandbox]
    AGY --> WT1[Versioned Git worktree]
    CODEX --> WT2[Versioned Git worktree]
```

Codex and Antigravity exchange project information through AgentMesh. There is no direct provider-to-provider channel. The original `/ws` room-chat protocol is also retained, separately from `/api/v1/projects/{id}/live`. [All architecture and lifecycle diagrams](docs/DIAGRAMS.md).

## See the interface

![Actual browser capture of the simulated demo dashboard](docs/assets/screenshots/dashboard-demo.png)

*Real application capture from the automated Chrome test, using a temporary database and simulated workers. It is not evidence of live AI execution.*

![Conceptual network message animation](docs/assets/animations/network.gif)

*Original conceptual illustration: messages pass through the host. Static fallback: [network architecture](docs/assets/diagrams/network.svg). [Task assignment, recovery and collaboration animations](docs/VISUAL_ASSETS.md) are illustrations, not recorded provider sessions.*

## Quick start on Windows

Requires Python **3.11+**, Node.js **22.12+**, npm and Git. Run in the source folder containing `requirements.txt`.

```powershell
git clone --branch working_mesh https://github.com/aarav-pb02/AgentMesh.git
cd AgentMesh
.\setup.ps1
.\start.ps1
```

Setup creates or reuses `.venv`, installs missing Python packages, builds the dashboard and prepares SQLite. Existing `.env` configuration and deployment tokens are preserved. If local script execution is blocked, use the explicit commands in [host setup](docs/HOST_SETUP.md); no machine-wide policy change is needed.

Open the URL printed by the launcher, normally `http://127.0.0.1:8000`. Open `.env` privately to obtain the deployment token; never paste it into chat or a public issue. Choose **Launch demo**, enter the token locally, then **Start project**. Demo workers and failures are simulated and use no AI provider credits.

```powershell
.\status.ps1
.\stop.ps1
```

[macOS/Linux commands](docs/HOST_SETUP.md) · [Worker-only installation](docs/WORKER_SETUP.md) · [Beginner walkthrough](docs/GETTING_STARTED.md).

## Connect another computer

Bind the host to its private IPv4 address; `192.168.1.23` is an example, not a configured address:

```powershell
.\start.ps1 -BindHost 192.168.1.23 -Port 8000
```

If the managed server is already on another address, stop it gracefully first. On the other computer, open the host URL, join using the project invitation, and download **participant-access.json** plus a **device.json** profile from Connections. These files serve different purposes: access identifies the participant; the device profile defines workers.

```powershell
.\setup.ps1 -WorkerOnly
$accessFile = Read-Host 'Full path to participant-access.json'
$profileFile = Read-Host 'Full path to device.json'
$access = Get-Content -Raw -LiteralPath $accessFile | ConvertFrom-Json
.\worker.ps1 -Server http://192.168.1.23:8000 -Project $access.project_id -Config $profileFile -Credentials $accessFile -Check
```

Start with a **manual** worker. Remove `-Check` to register it without calling an AI. Automated workers additionally need `-Repository` pointing at an authorized local Git clone and may receive paid assignments immediately. [Complete Wi-Fi/Ethernet two-device walkthrough](docs/MULTI_DEVICE_SETUP.md).

## AI provider compatibility

| Provider | Automated interface | Current verification |
| --- | --- | --- |
| OpenAI Codex CLI | JSONL subprocess; native workspace mode or validated structured-file proposals | Mocked execution, file application, checkpoint and recovery tests pass. Historical live request reached Codex but Windows workspace approval blocked writing. Successful live coding remains unverified. |
| Google Antigravity CLI | ACP v1, `agy acp --stdio --sandbox` | Native CLI 1.6.4 and protocol initialization verified. Sessions, permissions, messages and cancellation pass mocked stdio tests. No generation prompt submitted in this release. |
| Claude Code | CLI streamed JSON with a local tool allowlist and optional monetary limit | Adapter fixtures pass; installed/authenticated live execution remains unverified. |
| Gemini CLI, OpenCode, Ollama | Assisted/manual handoff | Discovery entries only; no automated execution adapter. |

[Full capability matrix](docs/providers/PROVIDER_INTEGRATION.md) · [Codex](docs/providers/CODEX.md) · [Antigravity ACP](docs/providers/ANTIGRAVITY.md).

## Collaboration and recovery

The host reviews the plan, starts scheduling and approves completed work. Tasks wait for completed dependencies. Eligible workers need every requested capability, spare budget and no conflicting active assignment. A host-marked worker is a fallback after other eligible workers.

Connectors route `/send` and `/ask` messages immediately through the host. Automated adapters receive queued messages at the next assignment interaction and may return a bounded `AGENTMESH_MESSAGES` outbox. Mid-generation conversational interruption is not implemented. [A frontend/backend API-contract example](docs/AGENT_COMMUNICATION.md).

Heartbeats run separately from provider execution. Defaults warn after 30 seconds and mark offline after 60 seconds. Silence means missing connectivity or liveness, not confirmed quota exhaustion. Explicit provider errors can flag a task sooner. Reassignments preserve checkpoint metadata and increment the assignment version; stale completion reports are rejected. [Recovery rules](docs/FAILURE_RECOVERY.md).

Checkpoints identify branch, commit, file list, progress, tests and blockers. An **uncommitted** checkpoint is not a transferable patch. Git publication, fetch, conflict resolution and merging remain explicit operator actions; AgentMesh does not automatically push or merge. [Checkpoint semantics](docs/CHECKPOINTS.md) · [Git workflow](docs/GIT_WORKFLOW.md).

## Technology and source map

Python, FastAPI, Uvicorn, Asyncio, WebSockets, Pydantic, SQLAlchemy/SQLite; React, TypeScript, Vite, Zustand, React Flow and Recharts; Pytest, Node's test runner and Playwright.

```text
backend/      project API, persistence and deterministic scheduler
connector/    local workers, provider adapters, mailbox and Git worktrees
server/       launch/configuration and original room-chat service
client/       original terminal room-chat client
shared/       original protocol validation and settings
frontend/     dashboard and browser tests
tests/        protocol, authentication, scheduling and provider fixtures
docs/         guides, engineering evidence, troubleshooting and visual assets
examples/     public, validated configuration templates without credentials
```

## Security and privacy

Use a trusted private network. This prototype serves unencrypted HTTP/WebSocket traffic; anyone able to observe that traffic may see project credentials and messages. Do not expose it publicly, forward router ports or relax firewall rules automatically. Keys are bearer credentials, not verified personal identities.

Provider credentials stay on each worker. Project access is checked before registration and on subsequent commands; keys can be revoked or regenerated. Sandboxes and versioned worktrees reduce risk, but provider tools and authorized repository content remain trusted inputs. Antigravity sensitive-operation permissions require explicit local allow-once approval; unattended requests fail closed. [Security policy, limits and credential renewal](SECURITY.md).

## Validate the project

```powershell
.\test.ps1 -Browser -Channel chrome
.\.venv\Scripts\python.exe scripts/check_release.py
```

The release report records actual backend/frontend/browser results, the initial Windows test-path failures, excluded paid tests, and remaining verification gaps. Nothing here claims successful physical-device coding. [Testing guide](docs/TESTING.md) · [Engineering review](docs/ENGINEERING_REVIEW.md).

## Next steps and contributions

Near-term work: approved live Codex writes, approved Antigravity task execution, two-provider project/failover exercises, then physical-device acceptance. Future work includes supported interactive messaging and transport hardening. [Roadmap](docs/ROADMAP.md).

Read [CONTRIBUTING.md](CONTRIBUTING.md) before changing adapters or scheduling. Report failures with redacted diagnostics and reproduction steps. Preserve the distinction between fixture, simulated, operator-reported and live evidence.

Licensed under [Apache License 2.0](LICENSE). Existing attribution is preserved. See [CHANGELOG.md](CHANGELOG.md) for the release history and [documentation index](docs/INDEX.md) for every guide.
