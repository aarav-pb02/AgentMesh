# AM-010 — An authentication guide contained damaged PowerShell paths

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> .stop.ps1; ..venvScriptspython.exe (incorrect documented commands, not a retained terminal failure).

## Symptoms

Copying commands from the old guide would not invoke the intended scripts/interpreter.

## Environment

Tracked docs/participant-authentication.md found during release review.

## Root cause and uncertainty

Backslashes were missing in previously authored documentation. This was a documentation defect; no original authoring-tool root cause was established.

## Investigation

Compared the fenced commands against existing filenames and connector --help.

## Verified solution or current workaround

Corrected .\ script paths and .\.venv\Scripts\python.exe; moved current onboarding to linked canonical guides and marked historical evidence.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
.\.venv\Scripts\python.exe -m connector --help
```

## Verification

The command resolves the real entry point; documentation link/configuration checks cover the new guides.

## Prevention

Use literal fenced code and verify documented commands from the correct source folder.

## Resolution status

Documentation corrected; the physical user execution of the old commands was not observed.

## Related evidence

[Retained guide](../participant-authentication.md), [current worker setup](../WORKER_SETUP.md).
