# AM-001 — Codex native workspace approval blocked a write

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> Windows workspace approval prevented file creation (historical report; raw provider wording was not retained).

## Symptoms

An approved live CLI request returned text/usage, but the expected project file was absent.

## Environment

Windows development host; native Codex workspace-write run.

## Root cause and uncertainty

The provider reported an approval restriction. The precise Windows sandbox component was not established; an ACL diagnosis would be speculation.

## Investigation

The launch report separated a successful provider response from failed file creation. A later no-usage fixture exercised a restricted structured proposal instead.

## Verified solution or current workaround

Native write remains unresolved. A read-only Codex schema plus locally validated file proposals is an implemented, mock-tested alternative; it is not a verified live repair.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
python -m pytest tests/test_provider_execution.py::test_no_usage_provider_execution -q --basetemp C:/short-writable/fresh-tests
```

## Verification

The fixture creates/tests the expected files and records a checkpoint; a successful live write needs separate explicit usage approval.

## Prevention

Do not bypass approval or disable the sandbox. Authorize only the intended repository through the supported local tool workflow.

## Resolution status

Open: live native editing; mock-tested restricted alternative available.

## Related evidence

[Historical evidence](../launch-report.md), [integration review](../integration-verification.md), [adapter](../../connector/adapters.py), commit `00ad9b5`.
