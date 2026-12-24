# AM-013 — Launcher encountered an occupied port

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> Port 8871 is busy. Using 8872. (Historical launch-report outcome.)

## Symptoms

The requested test port was held by an independent listener.

## Environment

Windows managed-launcher verification from the retained launch report.

## Root cause and uncertainty

Another process already owned the requested socket.

## Investigation

The launcher tested availability rather than terminating the unrelated listener.

## Verified solution or current workaround

It selected the next available port and printed the actual URL. Historical graceful-stop verification preserved the unrelated listener.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
.\start.ps1 -Port 8871
```

## Verification

Use the printed URL and health endpoint; the port is an example and need not be occupied on another device.

## Prevention

Read the launcher output; do not assume port 8000 or stop an unidentified listener.

## Resolution status

Handled by existing fallback; historical evidence retained, not rerun against the working LAN host.

## Related evidence

[Launcher](../../start.ps1), [historical report](../launch-report.md).
