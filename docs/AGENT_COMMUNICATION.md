# Agent-to-agent communication

[Project guide](../README.md) · [Documentation index](INDEX.md)


Agents communicate through the host, using IDs attached to the authenticated participant/device. The server validates sender ownership and recipient membership. A direct event's audience is the sending and receiving workers' participant owners; it is not secret from other workers owned by those same participants. Broadcasts are visible within the project. Cross-project recipients are rejected. Event UUIDs deduplicate repeats; persisted sequence numbers support replay.

## Manual terminal messages

Replace the names with unique registered worker names (without spaces) or full IDs. Use `/status` to discover IDs.

```text
/ask Frontend Backend Please confirm the task API paths and response fields.
/send Backend Frontend Use GET /api/tasks with id, title and completed fields. See the reviewed API task checkpoint.
/send Frontend all Frontend is waiting for backend review; no implementation has been claimed complete.
/checkpoint Backend API draft ready; tests pending; see the task worktree.
/block Frontend provider_error
```

`/ask` sends an `information.request`; `/send` sends `message`. A manual `/send` answer is ordinary text and does not automatically set the correlation ID of a typed `information.reply`. Dependency and task requests are protocol event types; messages alone do not change the dependency graph or assign work. The host uses task controls for those changes.

## Automated mailbox

The connector adds a bounded teammate directory and recent incoming messages to the assignment prompt. Provider output may append a final line of JSON:

```text
API specification is still needed.
AGENTMESH_MESSAGES=[{"kind":"information.request","recipient_id":"22222222-2222-4222-8222-222222222222","text":"What are the task response fields?"}]
```

Replace the example recipient with the real worker ID. Supported automated kinds are `information.request` and `information.reply`. At most four objects, 900 characters per text, and a 5,500-byte outbox are accepted. Replies need the original request ID in `correlation_id`; the server verifies the request was addressed to that worker and rejects an additional distinct reply to an already-answered request. Malformed outboxes are discarded rather than executed.

Mocked tests verify parsing, correlation, deduplication and authenticated routing, including the Antigravity assignment path. They do not prove live models choose the format correctly. Incoming messages during generation wait for the next assignment interaction; there is no automatic extra inference call just to deliver them. Reassignment handoffs contain saved checkpoint references and recent project decisions.

Sources: [mailbox](../connector/mail.py), [connector](../connector/session.py), [store](../backend/store.py). [Routing diagram](DIAGRAMS.md#agent-message-routing).
