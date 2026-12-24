# AgentMesh launch report

Historical snapshot; provider availability and counts below describe that earlier run. See [current engineering review](ENGINEERING_REVIEW.md) and [provider matrix](providers/PROVIDER_INTEGRATION.md).

AgentMesh is running locally at [http://127.0.0.1:8000](http://127.0.0.1:8000). The Windows launcher opened the dashboard and verified HTTP 200 and the health endpoint. The existing deployment token and project database were preserved.

## Verification summary

| Area | Status | Evidence |
| --- | --- | --- |
| Windows setup and startup | Verified working | Used the existing Python 3.14.7 virtual environment. Dependency checks, clean frontend install and build passed. An occupied test port 8871 fell back to 8872. Graceful shutdown stopped the AgentMesh instance and preserved the independent listener. |
| WebSockets and SQLite | Verified working | Loopback integration tests covered membership, presence, messaging, persistence, reconnection and room isolation. |
| Multi-agent coordination | Verified working | Four separate connector processes registered five workers, with two workers on one device. Backend tests exercised capability scheduling, dependency gates, request limits and stale ownership rejection. |
| Simulated recovery (tests A and B) | Verified working | Five simulated workers completed the demo through the scheduler. Chrome showed immediate quota failover to the host worker and timeout-based warning, offline detection and task transfer. Backend tests covered reconnection, heartbeat separation and stale reports. |
| Provider failure recovery (test F) | Verified working with controlled signals | A registered Claude profile with an injected network failure retained its unresolved spending reservation. An eligible replacement received the task. This test used no provider account. |
| Isolated Git worktrees | Verified working | Separate assignment versions had distinct branches and directories. Missing checkpoint commits were rejected. The connector can report Git conflicts, checkpoint commits and pull request links, and optionally fetch the clone's configured origin. |
| Dashboard and worker setup | Verified working | Browser tests covered the quota and network runs, mobile entry, readiness, invitation validation and worker-profile download. |
| Live Codex coding (test C) | Partially working | The npm-installed CLI was found and signed in. The approved test reached the provider, registered an automated worker and recorded 36,193 input tokens and 270 output tokens. The Windows workspace approval check blocked creation of the expected file, so the functional test failed. |
| Codex structured files | Implemented but unverified against the live provider | A separate opt-in mode validates and applies structured read-only CLI output in the assignment worktree. A subprocess fixture verified the stream, file creation and token reporting. The live retry needs separate usage approval. |
| Claude and Antigravity live execution (test D) | Blocked | CLI integrations and fixtures are present. The host reported that their launchers were unavailable. Install and sign in on the worker laptop before authorizing a live test. |
| Two live providers (test E) | Blocked | This requires signed-in, authorized providers and separately approved test usage. The queued message protocol, correlation and duplicate suppression passed local tests. |
| Physical laptop testing (test G) | Implemented but unverified across devices | Four real processes ran on loopback. Reproduce on four to six laptops with the connection steps in the README. |
| Interactive ACP/MCP transport and GitHub API automation | Not implemented | The connector exchanges information at assignment boundaries. Git sync uses normal authenticated Git. Publishing and merging remain explicit operator actions. |

The final no-usage verification passed **28 Python tests**, **4 frontend unit tests**, and **3 Chrome browser tests**. The two live-provider tests were excluded from the regular runner. Python reported one Starlette test-client dependency deprecation warning. The separately approved Codex coding test failed because the native Windows workspace approval blocked a file write. The smaller read-only smoke from the previous implementation verified the provider connection, without proving edit capability.

## Environment and dependency security

- Python 3.14.7, Node.js 24.19.0, npm 11.17.0 and Git 2.55.0 were available. The existing Python virtual environment passed `pip check`.
- All three npm audit findings were in the development test runner's dependency graph. The audit reported the installed Vitest 3 line, affected `@vitest/mocker` through 4.1.11 and affected Tinypool through 2.1.1. The four unit tests now run with Node's built-in test runner. Removing Vitest removed those packages and npm audit reported zero vulnerabilities. [Vitest advisory](https://github.com/advisories/GHSA-82fw-gwwq-j7x9) · [Vitest registration advisory](https://github.com/advisories/GHSA-qxg6-89mg-rqv8) · [Tinypool advisories](https://github.com/advisories/GHSA-5gmw-xhrv-c9v3) · [Worker options advisory](https://github.com/advisories/GHSA-85c8-ppgw-ccpr)
- A clean `npm ci --ignore-scripts` and production build passed using the packaged platform binaries. No esbuild install-script approval was required on this host.
- Loopback is the default. Use private Wi-Fi interfaces only for team sessions. HTTP and WebSocket traffic on this LAN configuration is unencrypted. Provider credentials stay local. A reported commit may still require authorized publication and fetch before another worker can use it.

## Starting and connecting

Open PowerShell in the AgentMesh folder. Use `.\start.ps1` to launch or reopen the dashboard. Use `.\status.ps1` to check it, `.\stop.ps1` to gracefully stop its managed process, or `.\test.ps1 -Browser -Channel chrome` to rerun the no-usage tests.

Choose **Launch demo** and enter the deployment token locally. Select **Start project** and **Exhaust Atlas quota** to see the backend task move to Relay. For a team run, use **Connections** to create a worker profile and share a project invitation. Participants run `.\setup.ps1 -WorkerOnly` and `.\worker.ps1` with their own project access key. Set a repository explicitly for automated work.

[Complete setup and teammate instructions](../README.md) · [Provider compatibility and official references](providers.md)
