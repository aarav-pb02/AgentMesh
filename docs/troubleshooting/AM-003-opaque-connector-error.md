# AM-003 — Connector reconnect logs hid the actual rejection

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> Connection interrupted (ConnectorError). Reconnecting in 1s, 2s, 4s, 8s, 16s and 30s. (User-reported sequence.)

## Symptoms

WebSocket accepted/open and a successful health check appeared beside endless reconnects.

## Environment

LAN connector and host project WebSocket.

## Root cause and uncertainty

Accepted transport was confused with authenticated registration, and the connector previously displayed only the exception class.

## Investigation

Inspected authentication envelopes, register acknowledgements and server validation failures; added diagnosis without echoing the connector key.

## Verified solution or current workaround

Errors include a bounded sanitized reason and structured category. Fatal authentication/registration failures stop retrying; --check compares both identities without a provider call.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
python -m connector --help
python -m pytest tests/test_connection_diagnostics.py -q
```

## Verification

Fixtures distinguish wrong project, deployment/invitation key, malformed auth and registration permission failures.

## Prevention

Treat health, authentication, registration and provider execution as separate gates.

## Resolution status

Fixed in connector/server diagnostics; physical device must run the updated version.

## Related evidence

[Session](../../connector/session.py), [diagnostics](../../connector/diagnostics.py), commit `b77b107`.
