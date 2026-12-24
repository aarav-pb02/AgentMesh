# AM-015 — Git commands ran in the source copy instead of the Git checkout

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> fatal: not a git repository (or any of the parent directories): .git

## Symptoms

Application tests could run from a source copy, but Git history/status commands failed there.

## Environment

Release workspace with an application source directory and a separate publishing checkout.

## Root cause and uncertainty

The application folder was not the Git working tree. Running Python there does not establish Git ownership.

## Investigation

Checked the actual checkout with git rev-parse and inspected its status before branching.

## Verified solution or current workaround

Ran branch/history/publish operations in the existing Git checkout; preserved application runtime/configuration separately.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
git rev-parse --show-toplevel
git status --short
```

## Verification

The intended repository root and working_mesh branch are shown. No .git directory is created over the source copy.

## Prevention

Distinguish an exported source folder from a clone. Use the correct working directory for each command.

## Resolution status

Execution location corrected; no application code change needed.

## Related evidence

[Git guide](../GIT_WORKFLOW.md).
