# AM-002 — A rejected participant session remained visible in Connections

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> Project authentication rejected. Use this project's participant connector key, not an invitation or deployment token.

## Symptoms

The operator could join through the dashboard but a desktop connector repeatedly rejected the displayed key.

## Environment

LAN laptop host and desktop participant; browser-held project sessions.

## Root cause and uncertainty

A reproduced dashboard defect retained rejected/stale session state and displayed a key without validating its current participant identity. The original rejected desktop key was not collected, so it cannot be proven this explains every original rejection.

## Investigation

Traced join → stored key digest → HTTP identity → WebSocket auth. Independent host/member fixtures validated hashing and project permissions.

## Verified solution or current workaround

Reject stale browser state; validate identity before show/copy/download; use the current participant access file. Revocation is checked on ongoing socket commands and snapshots.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
.\worker.ps1 -Server http://192.168.1.23:8000 -Project $access.project_id -Config $profileFile -Credentials $accessFile -Check
```

## Verification

Both HTTP and WebSocket identity checks must pass for the same participant. Browser fixture verifies member download differs from host key and revoked controls disappear.

## Prevention

Use independently joined participants and access files. Rejoining under the same display name does not reuse the old participant.

## Resolution status

Reproduced stale-state defect fixed and fixture-tested; original physical desktop state still unverified.

## Related evidence

[Authentication guide](../AUTHENTICATION.md), [browser test](../../frontend/e2e/access.spec.ts), commits `358ccaa`, `1f78d2f`.
