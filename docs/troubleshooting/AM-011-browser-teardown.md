# AM-011 — Browser suite teardown waited after all five cases passed

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> All five cases reported ok, but Playwright had not returned its final summary (observed hang, no error string).

## Symptoms

Temporary test server remained alive after assertions completed.

## Environment

Managed Windows execution environment, disposable server on loopback test port 8765.

## Root cause and uncertainty

Teardown/process cleanup did not finish automatically in this run. The exact internal Playwright/Windows reason was not established.

## Investigation

Inspected the exact server PID and verified its command included the test port and temporary agentmesh-e2e database before taking action.

## Verified solution or current workaround

Stopped only that disposable test server; the runner returned exit 0 and 5 passed. No LAN server was restarted or stopped.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
npm.cmd --prefix frontend run test:browser
```

## Verification

Current run finished with 5 passed (7.0m), including teardown wait. That duration is not a benchmark.

## Prevention

Use isolated test ports/databases. Inspect process identity before cleanup; never kill every Python process.

## Resolution status

Test run recovered; teardown reliability remains environment-specific and unproven.

## Related evidence

[Browser configuration](../../frontend/playwright.config.ts), [testing guide](../TESTING.md).
