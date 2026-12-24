# AM-009 — Browser could not reliably locate the provider selector

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> Timeout locating the provider select (historical integration-report description; exact stack not retained).

## Symptoms

Worker profile export browser verification timed out on the provider control.

## Environment

Earlier Chrome integration run.

## Root cause and uncertainty

The provider select lacked an explicit accessible name used by the test.

## Investigation

The retained integration report records the timeout and subsequent accessibility correction.

## Verified solution or current workaround

Added an explicit accessible label; current test selects Provider and checks distinct worker IDs in the downloaded device profile.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
npm.cmd --prefix frontend run test:browser
```

## Verification

The network recovery/profile export case passed in the current five-case Chrome run.

## Prevention

Use stable accessible names for form controls rather than position-dependent selectors.

## Resolution status

Historical fix confirmed by current browser coverage.

## Related evidence

[Historical report](../integration-verification.md), [wizard](../../frontend/src/ConnectionWizard.tsx), [browser tests](../../frontend/e2e/mvp.spec.ts).
