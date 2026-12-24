# AM-014 — Earlier frontend development dependencies had audit findings

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> 3 npm vulnerabilities reported (historical audit summary; advisory details are linked in the launch report).

## Symptoms

The development test-runner dependency graph contained reported advisories.

## Environment

Earlier frontend dependency set, before replacing Vitest.

## Root cause and uncertainty

The retained report identifies affected Vitest/mocker/Tinypool dependency versions. This is a historical report, not a new current registry audit.

## Investigation

Compared package configuration and the launch report: unit tests now use Node's built-in test runner.

## Verified solution or current workaround

Earlier work removed the affected test-runner packages and reported a clean audit then. Current tests/build pass; a new vulnerability database audit is not claimed here.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
npm.cmd --prefix frontend test
```

## Verification

Four current frontend tests pass using node --experimental-strip-types --test. Consult a fresh audit before making a present-day vulnerability claim.

## Prevention

Keep lockfiles reviewed and distinguish dev-tool advisories from runtime exposure. Do not advertise permanent zero vulnerabilities.

## Resolution status

Historical mitigation documented; current vulnerability database not independently re-audited.

## Related evidence

[Report and advisories](../launch-report.md), [package scripts](../../frontend/package.json).
