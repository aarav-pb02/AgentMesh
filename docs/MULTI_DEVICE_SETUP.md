# Two devices, then more workers

[Project guide](../README.md) · [Documentation index](INDEX.md)


## Development arrangement and evidence

| Device | Intended role | What is verified |
| --- | --- | --- |
| Host laptop on Wi-Fi | Central server/dashboard, Antigravity frontend worker | Operator reported dashboard access/project join on both devices. Host CLI 1.6.4 and ACP v1 initialize succeeded. Automated frontend task execution is mocked, not live verified. |
| Desktop on Ethernet | Participant connector, Codex backend worker | Operator reported dependencies, Git/Codex installation and a valid repository. Authentication fixes have integration/browser evidence and laptop-originated LAN checks. Updated physical desktop execution and live coding still need verification. |

The shared router must bridge Wi-Fi and Ethernet without guest/client isolation. Public examples use `192.168.1.23`; substitute the current host address. Neither the host's actual private address nor a personal filesystem path is required in the repository.

## 1. Host

Run `ipconfig` and find the private IPv4 address of the active LAN adapter. Start from the AgentMesh folder:

```powershell
.\status.ps1
```

If changing a managed server's address, stop it gracefully, then:

```powershell
.\stop.ps1
.\start.ps1 -BindHost 192.168.1.23 -Port 8000
```

Use the printed URL/port. Open the existing project with its private access file. In Connections, share only the project invitation and ID through a private channel. Keep the deployment token on the host.

## 2. Desktop

On a clean clone, follow [worker-only setup](WORKER_SETUP.md). On an existing clone, preserve local changes and update without merging into main:

```powershell
git status --short
git fetch origin
git switch working_mesh
git pull --ff-only origin working_mesh
```

If local edits prevent switching, preserve them on a separate branch before continuing. Do not use a reset or force checkout. Do not reinstall dependencies if they are already satisfied.

Open `http://192.168.1.23:8000/health`, then the dashboard. Join using the invitation. Connections creates a new participant credential; repeated joins with the same name create distinct participants. Download the desktop's **participant-access.json** and a profile for **Backend** with capability `backend`, initially mode `manual`. Members must leave `host_worker` false.

Run the `-Check` command in [worker setup](WORKER_SETUP.md), then remove `-Check`. Confirm the specific desktop worker appears online in the host dashboard. This manual test consumes no provider allowance.

## 3. Laptop frontend worker

Use the host participant's own access file and a separate laptop profile with capability `frontend`, initially manual. A server process does not itself execute a task: the laptop also needs a connector. After approving paid testing, switch this profile to `antigravity`, leave model empty, and use [ACP setup](providers/ANTIGRAVITY.md). Switch the desktop profile to `codex` only when paid task execution is authorized.

## 4. Coordinate and verify

Create reviewed tasks with matching capabilities. Add a dependency if frontend implementation requires the backend task to be approved first. Start the project. In the connectors, try a manual `/ask` and `/send` exchange before approving live provider execution. [Message example](AGENT_COMMUNICATION.md).

Record separately: manual registration on both physical devices, direct/broadcast receipt, a checkpoint, network disconnect/reconnect, approved live provider write, and approved provider failover. These are acceptance steps, not completed claims.

Use `/quit` to disconnect a connector; restart the same command to reconnect with its saved IDs. The host detects missing heartbeats independently. For four computers, repeat participant join/profile generation on each additional computer. For a one-computer three-terminal exercise, run one host and two independently joined manual connectors with distinct profiles. Do not share one participant's access file with another person.

[Network diagnosis](NETWORKING.md) · [Credential renewal](AUTHENTICATION.md) · [Git handoff limits](GIT_WORKFLOW.md).
