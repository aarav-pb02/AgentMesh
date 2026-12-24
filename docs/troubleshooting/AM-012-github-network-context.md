# AM-012 — Restricted execution could not resolve GitHub

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> fatal: unable to access https://github.com/OWNER/REPOSITORY.git/: Could not resolve host: github.com

## Symptoms

Read-only remote-branch inspection failed inside the restricted task environment.

## Environment

Documentation release preparation; local repository contents were unaffected.

## Root cause and uncertainty

The restricted execution context lacked network resolution/access. Repeating with authorized network access worked; this is not evidence of a GitHub outage.

## Investigation

Compared the same git ls-remote operation in restricted versus authorized networking contexts.

## Verified solution or current workaround

Used authorized network access for the requested GitHub operation. No global DNS, firewall or TLS checks were disabled.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
git ls-remote --heads origin main working_mesh
```

## Verification

The remote main ref was returned. Final release verification separately confirms the pushed working_mesh ref.

## Prevention

Distinguish managed-environment network permission from Git credentials. Do not disable TLS verification.

## Resolution status

Remote read verified in authorized context; publishing status is in engineering review.

## Related evidence

[Release workflow](../../CONTRIBUTING.md), [engineering review](../ENGINEERING_REVIEW.md).
