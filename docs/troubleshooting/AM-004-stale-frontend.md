# AM-004 — LAN dashboard lacked participant access-file download

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> Only "Show connector key" was visible; "Download participant access file" was missing (operator-reported UI symptom).

## Symptoms

Updating the PC clone did not change the dashboard served by the laptop.

## Environment

FastAPI serves the host's frontend/dist build; browser loads that host, not the PC source tree.

## Root cause and uncertainty

A worker-clone update cannot rebuild the host's served assets. Stale built assets/running host were the deployment boundary to check.

## Investigation

Confirmed download implementation in ConnectorAccess.tsx and browser coverage. Verified production build and rendered download against an isolated server.

## Verified solution or current workaround

Update/build on the host, restart its managed server when required, then refresh. Do not create a new database/project.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
npm.cmd --prefix frontend run build
.\stop.ps1
.\start.ps1 -BindHost 192.168.1.23 -Port 8000
```

## Verification

Connections offers the download and its fixture validates current participant identity. Current release production build and browser test pass.

## Prevention

Update the serving host and rebuild changed frontend sources; keep host/worker versions compatible.

## Resolution status

Feature/build/browser verified. Original browser cache contents were not retained for forensic proof.

## Related evidence

[Host setup](../HOST_SETUP.md), [download component](../../frontend/src/ConnectorAccess.tsx), commit `1f78d2f`.
