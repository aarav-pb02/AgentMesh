# AM-005 — Installed Antigravity executable was absent from inherited PATH

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> agy is not visible in this host PowerShell PATH. (Compatibility-check diagnostic.)

## Symptoms

The operator reported a working CLI, but this process could not discover it. A terminal folder prompt was initially mistaken for the executable path.

## Environment

Windows host, native per-user Antigravity CLI 1.6.4.

## Root cause and uncertainty

The installed executable was outside the process's inherited search path; no CLI reinstall was needed.

## Investigation

Asked for where.exe agy output, checked that exact native executable with --version and acp --help, then performed initialize only.

## Verified solution or current workaround

Discovery now checks the native per-user agy/bin/agy.exe location and supports an explicit absolute executable override.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
where.exe agy
python -m connector.providers
```

## Verification

Real CLI reported 1.6.4, advertised --stdio/--sandbox and negotiated ACP protocol 1 as Antigravity ACP Server. No session/prompt submitted.

## Prevention

Use an executable path rather than the terminal current folder. Refresh PATH or use the documented local override.

## Resolution status

Discovery and protocol initialization verified; paid generation remains unverified.

## Related evidence

[Provider discovery](../../connector/providers.py), [ACP adapter](../../connector/acp.py), [setup](../antigravity-acp.md).
