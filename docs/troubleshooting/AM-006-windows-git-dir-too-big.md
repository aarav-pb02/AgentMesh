# AM-006 — Deep Windows test paths exceeded Git worktree limits

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> fatal: '$GIT_DIR' too big

## Symptoms

Worktree and no-usage provider tests failed before invoking their fake provider.

## Environment

Windows Git; deeply nested temporary/checkout folders in the managed development environment.

## Root cause and uncertainty

The generated Git worktree metadata path remained too long even with core.longpaths=true. A merely shorter directory inside the deep checkout was still insufficient.

## Investigation

Two runs each produced 53 passes and the same two path failures. Moved the disposable test base to a genuinely short writable directory.

## Verified solution or current workaround

A fresh short base outside the deep checkout allowed all 55 selected backend tests to pass. test.ps1 now accepts -TestRoot and always allocates a new child directory.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
$shortRoot = Read-Host "Short writable test parent, for example C:\am-tests"
.\test.ps1 -TestRoot $shortRoot
```

## Verification

55 passed, 2 live tests deselected on the short-base run. Never point raw pytest --basetemp at valuable existing data: pytest clears it.

## Prevention

Keep authorized clones/test parents short on Windows; use a fresh child for disposable tests. This is a path workaround, not a claim to remove every Windows limit.

## Resolution status

Verified workaround and test-runner option; operating-system/path limit remains.

## Related evidence

[Test runner](../../test.ps1), [worktree tests](../../tests/test_connector.py), [no-usage execution](../../tests/test_provider_execution.py).
