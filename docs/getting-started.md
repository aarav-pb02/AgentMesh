# AgentMesh

This earlier walkthrough is retained for context. Start with the [maintained getting-started guide](GETTING_STARTED.md); see the [current provider matrix](providers/PROVIDER_INTEGRATION.md) for ACP verification.

AgentMesh coordinates AI coding workers on one laptop or across a team on a trusted local network. A project host reviews a task plan, workers receive assignments through local connectors, and the dashboard streams messages, checkpoints and recovery events. SQLite keeps project state and history across server restarts.

## Quick start

Requirements are Python 3.11+, Node.js 22.12+ or 24+, npm, and Git for task worktrees. Open a terminal in the `AgentMesh` directory.

### Windows PowerShell

```powershell
.\setup.ps1
.\start.ps1
```

Setup reuses `.venv`, preserves your deployment token, builds the dashboard, initializes SQLite and reports provider availability. Start opens the dashboard after checking the server. It leaves unrelated listeners alone and prints an alternate port if needed. Use `.\status.ps1`, `.\stop.ps1` and `.\test.ps1 -Browser -Channel chrome`. The stop script verifies the instance before requesting graceful shutdown.

### Linux or macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -c "import secrets;print(secrets.token_hex(32))"

npm --prefix frontend ci
npm --prefix frontend run build
```

On macOS and Linux, set `AGENTMESH_TOKEN` in `.env` to the generated value. The manual commands below use `python` from the virtual environment. Use its full path or activate it first.

```sh
python -m server
```

Open [the local dashboard](http://127.0.0.1:8000). Production dashboard assets are served by FastAPI from `frontend/dist` if built before the server starts. During frontend development, run `npm --prefix frontend run dev` and visit [the dev dashboard](http://127.0.0.1:5173). Vite proxies HTTP and WebSocket requests to the backend.

## Demo without a provider account

1. Select **Launch demo** and enter the server deployment token. The clearly labeled simulator registers Nova (frontend), Atlas (backend), Iris (database), Pulse (testing) and Relay (host worker).
2. Select **Start project**. Four tasks are scheduled, leaving Relay idle. Nova, Atlas, Iris and Pulse post simulated checkpoints after five seconds. **Save checkpoints** records a milestone immediately.
3. Select **Exhaust Atlas quota**. The backend task is flagged immediately. Relay receives the task with the saved checkpoint and a new assignment version. Open **Recovery center** or **Communication** to see both events.
4. Select **Finish active tasks** to complete the simulated project. Reload the dashboard to verify persistence.
5. For a separate connection-loss run, launch a fresh demo, start the project, then select **Disconnect Nova**. With default settings, the warning appears at 30 seconds and recovery starts at 60 seconds. Use `python -m server --suspect-after 2 --offline-after 5` for a faster demo. **Reconnect** restores simulated worker connectivity. The scheduler also supports simulated rate limiting and process failures.

The simulator uses the persistent project engine, WebSocket feed, and real scheduling rules. Worker outputs and provider failures are simulated.

## Connect four to six laptops

1. Connect all participants to the same trusted Wi-Fi. The host finds its private IPv4 address using Wi-Fi settings or Windows `ipconfig`. If the address is `192.168.1.23`, start the server with:

   ```sh
   python -m server --host 192.168.1.23 --port 8000
   ```

   On Windows, use `.\stop.ps1` before switching a managed loopback server to LAN mode, then use `.\start.ps1 -BindHost 192.168.1.23`. Share the address and port printed by the launcher.

2. Open `http://192.168.1.23:8000` on each device. The host selects **Create project**, privately saves the project access key from **Connections**, and shares the project ID and invitation. Other participants select **Join a project** and receive their own connector key. Use **Open saved project** with the ID and saved key to recover your dashboard session. Renewing an invitation affects future joins.
3. Install the Python dependencies on each worker device and run:

   ```sh
   python -m connector --init .agentmesh/device.json
   python -m connector --server http://192.168.1.23:8000 --project YOUR_PROJECT_ID
   ```

   On a Windows worker laptop, run `.\setup.ps1 -WorkerOnly`. In the dashboard's **Connections** tab, create and download a provider profile, then run `.\worker.ps1 -Server http://192.168.1.23:8000 -Project YOUR_PROJECT_ID -Config "$env:USERPROFILE\Downloads\device.json"`. For an automated worker also pass `-Repository C:\path\to\your\authorized-clone`. The terminal asks for that participant's connector key. No frontend packages are needed on workers.

   Enter the participant's connector key when prompted. Edit the generated config to set the device name, provider label, capabilities and optional request budget. Add independently identified agents to the same file to run several on one device. Generate additional UUIDs with `python -c "import uuid;print(uuid.uuid4())"`. Keep existing IDs to reconnect the same device and agents. A host worker is enabled by setting `"host_worker": true` on an agent registered using the host's own access key.
4. In the host dashboard, inspect **Agent network**, add tasks or import a plan, and start the project. A manual connector prints the task prompt. Paste it into your tool, then use `/checkpoint AGENT PROGRESS`, `/done AGENT RESULTS`, or `/block AGENT quota`. Use `/send AGENT RECIPIENT MESSAGE`, `/ask AGENT RECIPIENT QUESTION`, and `/status` for communication and discovery.
5. For an acceptance run, assign a task, post a checkpoint, report a quota blocker, and check that an eligible worker receives the next version. For a heartbeat run, close one connector and wait for the timeout. AgentMesh does not change firewalls. Check `/health` from a second laptop if devices cannot connect.

## Coding agents, optional planning, and Git

| Mode | MVP behavior |
| --- | --- |
| Manual or assisted | The participant opens or copies the assignment prompt and submits checkpoints, completion or blockers through the connector or dashboard. |
| Simulated | Backend demo workers use the same task rules. A mock connector adapter is also available in demo projects. |
| Automated CLI | AgentMesh supports Codex, Claude Code and Antigravity headless adapters. Check the compatibility report for live verification and sign-in status. |

Use **Connections** to configure a worker. Choose **Add worker to device** for each worker, then **Download device profile** to save their independent IDs together. The profile contains no keys. Keep that file for reconnects. For Codex, the wizard selects `"execution": "propose_files"`. Codex returns structured changes, and AgentMesh applies them inside the assigned Git worktree. Authenticate through `codex.cmd login` if the npm shim is installed and sign-in is required. Run the connector with an explicitly authorized local Git clone:

```sh
python -m connector --server http://127.0.0.1:8000 --project YOUR_PROJECT_ID --repository ../your-project
```

The connector streams available provider events and keeps provider credentials local. A long-running call does not stop heartbeats. Worker messages are queued and included at the next assignment interaction. An automated worker can send up to four structured requests or replies per assignment result. Replies close the request identified by their correlation ID. A replacement gets a new ownership version and worktree.

The host can import a reviewed JSON plan from **Task board** while the project is a draft. Plans list each prerequisite before its downstream task. To generate one with the same authorized CLI in read-only mode:

```sh
python -m connector.planner --brief requirements.txt --repository ../your-project --output plan.json
```

Use a project requirements text file for `--brief`. Select Claude with `--provider claude`, or pick a named Codex or Claude worker with `--device-profile PATH --planner-worker NAME`. Provider-assisted planning can use account allowance. The four-task draft is available without invoking a provider. Record shared technical decisions in **Task board**.

Use standard Git with your own repository authorization. Clone on each laptop and pass that clone to the connector. AgentMesh creates isolated branches by project, task and assignment version. It reports changed files, conflicts and whether the commit appears on a local remote-tracking branch. Stage specific reviewed files with `git add -- PATH`, then use `/commit AGENT MESSAGE` to commit them locally and report the checkpoint. Publish the branch only with the project owner's approval. Fetch the authorized branch before resuming on a replacement laptop, or opt in to `--fetch-origin`. Uncommitted files stay on the originating device. Use `/link AGENT HTTPS_PULL_REQUEST_URL` to record a pull request.

[Provider research and adapter details](providers.md)

## Design and files

- `server/`, `client/`, and `shared/` retain the original WebSocket room and terminal protocol.
- `backend/models.py` validates dashboard and connector operations. `backend/api.py` provides authenticated HTTP controls and a persistent WebSocket session. `backend/store.py` persists projects, participants and messages using SQLAlchemy and SQLite. `backend/scheduler.py` makes deterministic scheduling and recovery decisions.
- `connector/` registers devices, multiplexes workers, renews leases, tracks local execution, and adapts manual, simulated and Codex work.
- `frontend/` contains the React command center, live React Flow network, task board, searchable event feed, recovery view, resource charts, Git workspace and connection settings.
- `tests/` and `frontend/e2e/` exercise the workflow at the scheduler, process and browser levels.

Projects and direct messages are scoped by project access keys and participant ownership. A task version has one current owner and lease. Lease renewal requires a heartbeat from that worker, even when the device is still online. Capability, availability, dependencies, previous attempts and request caps determine eligibility. Teammates are preferred before host workers. Messages are stored before acknowledgment and replayed by event cursor after interruptions.

[Project API and recovery rules](mvp-protocol.md) · [Phase 1 terminal setup](phase-1.md) · [Phase 1 wire protocol](protocol.md)

## Verification

```sh
python -m pytest -q
npm --prefix frontend test
npm --prefix frontend run build
cd frontend
npx playwright install chromium
npm run test:browser
```

The browser tests start a disposable backend and require a built dashboard. Set `AGENTMESH_TEST_PYTHON` to the virtual-environment Python path if it is not active. Set `AGENTMESH_BROWSER_CHANNEL` to `chrome` or `msedge` to use an installed browser. The opt-in provider smoke test is skipped by default. Run `tests/test_connector.py::test_live_codex_cli` with `AGENTMESH_LIVE_CODEX=1` to verify your authorized CLI on a synthetic Git repository.

See the [completion report](launch-report.md) for the Windows verification results, provider status and known limits. Run paid provider tests only after the account owner has approved the usage.

The local integration suite opens real loopback sockets and starts four independent connector processes. It covers project isolation, per-agent and device heartbeats, checkpoint persistence, quota recovery, host fallback, dependencies, budgets, stale assignment rejection and worktree isolation. Physical multi-laptop testing is a separate run. If Git for Windows reports `$GIT_DIR too big` in a nested temp directory, run Pytest with `--basetemp` pointing to a fresh short directory and keep real project clones in short paths.

## Limits and next steps

- Bind only to a private or loopback address. The MVP uses plain HTTP/WebSocket on the LAN. Credentials, prompts and checkpoints travel unencrypted. Keep access keys and deployment tokens private. Public deployment needs encrypted transport, stronger participant identity and operational hardening.
- Run a single host process. SQLite stores durable project data. Workspace files remain local and the host cannot recover a commit that was never made accessible to another worker.
- Request caps govern scheduler-issued assignments. Claude can enforce a configured monetary limit through its CLI. AgentMesh holds the remaining reservation when a run ends without a cost report. Unknown costs and subscription balances remain unknown. Assisted workers rely on people to report progress and usage limits.
- GitHub connectivity uses the operator's authorized Git workflow. Background GitHub API sync, automatic pull request creation and merging remain outside the launcher. Mailbox messages arrive at assignment boundaries. Interactive ACP/MCP messaging is a future extension.
