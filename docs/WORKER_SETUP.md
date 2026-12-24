# Worker setup

[Project guide](../README.md) · [Documentation index](INDEX.md)


Each connector authenticates one participant and registers one device with 1–12 worker definitions. Give each physical device independent device/worker IDs. Keep the IDs for reconnects under the same participant. Generate profiles through Connections, or generate a fresh manual profile:

```powershell
.\setup.ps1 -WorkerOnly
.\.venv\Scripts\python.exe -m connector --init .agentmesh/device.json
```

The init command refuses to overwrite an existing file. If Connections already downloaded a profile, use its path instead of initializing a replacement. Node/frontend dependencies are not required on worker-only devices. A [public manual example](../examples/manual-device.json) validates against `RegisterDevice`, but its example IDs must not be reused across devices.

From that device's joined dashboard session, download **participant-access.json** in Connections. Test HTTP and WebSocket identity without registering workers or invoking providers:

```powershell
$accessFile = Read-Host 'Full path to participant-access.json'
$profileFile = Read-Host 'Full path to device.json'
$access = Get-Content -Raw -LiteralPath $accessFile | ConvertFrom-Json
.\worker.ps1 -Server http://192.168.1.23:8000 -Project $access.project_id -Config $profileFile -Credentials $accessFile -Check
```

Remove `-Check` to connect a manual worker. The profile determines execution mode. For automated work, add an authorized existing clone:

```powershell
$repo = Read-Host 'Full path to authorized Git repository'
.\worker.ps1 -Server http://192.168.1.23:8000 -Project $access.project_id -Config $profileFile -Credentials $accessFile -Repository $repo
```

This last command can launch paid tasks if the profile is automated and the project is running. Set up provider sign-in separately, review budgets and obtain usage approval first. [Provider matrix](providers/PROVIDER_INTEGRATION.md).

`/status` lists workers. `/checkpoint NAME summary` reports progress. `/done NAME summary` submits results for review. `/block NAME quota` reports an explicit quota failure. `/recover NAME` requires remaining budget. `/quit` disconnects gracefully. Heartbeats and incoming messages continue while you type.

The connector retries transport interruptions with exponential backoff up to 30 seconds. Fatal authentication or registration errors stop reconnection until corrected. Reconnection reuses identity and versioned worktrees; the durable invocation marker prevents another provider call for an already-started assignment version.
