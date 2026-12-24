# AM-008 — An invalid automated mailbox fixture produced no routed message

[Troubleshooting index](README.md) · [Project guide](../../README.md)

## Original message or retained symptom

> StopIteration in test_native_assignment_routes_mail_and_completes

## Symptoms

The fake ACP task returned text but the test could not find an outgoing message command.

## Environment

Local integration fixture; no live AI provider involved.

## Root cause and uncertainty

The fixture emitted kind=message and a null recipient, while the automated outbox contract accepts only information.request/reply with a recipient UUID.

## Investigation

Read connector/mail.py and compared the fake response with Outgoing validation. The server/connector correctly discarded the invalid outbox.

## Verified solution or current workaround

Corrected the fixture to a typed information.request and a recipient UUID. No mailbox authorization was relaxed.

## Commands

Run from the AgentMesh folder. Replace example paths/variables with your local values. Tests use mocks unless explicitly stated; never enable paid tests without usage approval.

```powershell
python -m pytest tests/test_antigravity_acp.py -q
```

## Verification

The native mocked assignment test now observes the scoped message command and completion; quota variant observes error without completion.

## Prevention

Generate fixtures from the actual public message contract. Keep manual /send semantics distinct from automated mailbox output.

## Resolution status

Fixture fixed; validation preserved.

## Related evidence

[Mailbox model](../../connector/mail.py), [ACP integration fixture](../../tests/test_antigravity_acp.py).
