# AM-007 — ACP subprocess pipes remained open after tests

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> PytestUnraisableExceptionWarning; ValueError: I/O operation on closed pipe

## Symptoms

The early mocked ACP run passed many cases but emitted Windows asyncio transport finalizer warnings.

## Environment

Python 3.14 on Windows, mocked local ACP subprocesses.

## Root cause and uncertainty

Reader tasks were cancelled and the process stopped without fully closing/draining subprocess transports.

## Investigation

Reviewed failure output and the adapter finally block, distinguishing the unrelated existing Starlette deprecation warning.

## Verified solution or current workaround

Close stdin, stop the process tree and await bounded communicate/drain after task cleanup.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
python -m pytest tests/test_antigravity_acp.py -q
```

## Verification

Subsequent targeted and full runs no longer emitted the pipe-finalizer warnings; the existing Starlette warning remains separate.

## Prevention

Exercise completion, failure, timeout and cancellation with actual local pipes, not only mocked Python objects.

## Resolution status

Fixed and mock-subprocess verified.

## Related evidence

[ACP cleanup](../../connector/acp.py), [tests](../../tests/test_antigravity_acp.py).
