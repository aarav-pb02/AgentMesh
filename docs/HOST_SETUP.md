# Host setup

[Project guide](../README.md) · [Documentation index](INDEX.md)


Run in the directory containing `requirements.txt`, `setup.ps1` and `frontend/`. Python 3.11+, Git, Node.js 22.12+ and npm are required. The Windows flow was exercised on the development host; macOS/Linux commands match the entry points but were not physically tested in this release.

## Windows

```powershell
git clone --branch working_mesh https://github.com/aarav-pb02/AgentMesh.git
cd AgentMesh
.\setup.ps1
.\start.ps1
```

If scripts are blocked by local policy, use explicit executables without changing machine-wide settings:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci --ignore-scripts --no-audit --no-fund
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m server.setup_config
.\.venv\Scripts\python.exe -m server --prepare
.\.venv\Scripts\python.exe -m server
```

Do not rerun dependency installation just to update documentation. For an existing installation, update the branch, rebuild only if frontend sources changed, and restart only when the running server needs changed backend code/assets.

## macOS / Linux

```sh
git clone --branch working_mesh https://github.com/aarav-pb02/AgentMesh.git
cd AgentMesh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
npm --prefix frontend run build
.venv/bin/python -m server.setup_config
.venv/bin/python -m server --prepare
.venv/bin/python -m server
```

`server.setup_config` creates a random token in a new `.env`, or fills an empty token in an existing file. It does not replace a nonempty token. Open `.env` privately in your editor for initial project creation. Never publish it.

## Configuration and lifecycle

| Setting | Default / behavior |
| --- | --- |
| `AGENTMESH_TOKEN` | Required deployment credential, 24–128 ASCII letters/digits |
| `AGENTMESH_HOST` | `127.0.0.1`; only loopback/private IPv4 accepted |
| `AGENTMESH_PORT` | `8000` |
| `AGENTMESH_DB` | `agentmesh.sqlite3`, relative to the server working directory |
| `AGENTMESH_SUSPECT_AFTER` | `30` seconds |
| `AGENTMESH_OFFLINE_AFTER` | `60` seconds; must exceed suspect threshold |
| `AGENTMESH_URL` | Original terminal client `/ws` URL, not the worker endpoint |

```powershell
.\status.ps1
.\stop.ps1
.\start.ps1 -BindHost 192.168.1.23 -Port 8000
```

The launcher prints the actual URL and may select the next available port (up to 25 higher). It only stops the managed instance whose identity matches its runtime record. A manually started server should be stopped with Ctrl+C in its own terminal.

Health check: open `http://127.0.0.1:8000/health`. Expected JSON is `{"status":"ok"}`. Startup initializes missing SQLite tables; this release makes no schema migration. Back up the existing database only after a graceful stop, and retain `.env` plus private access files. [Networking](NETWORKING.md) · [Authentication](AUTHENTICATION.md).
