# AgentMesh wire protocol v1

Connect to `GET /ws` using a WebSocket upgrade. Send one UTF-8 JSON object per text message. Binary frames are rejected at the application layer. `GET /health` is a separate HTTP endpoint and returns `{"status":"ok"}`.

## Envelope

All eight fields are required. IDs are UUID strings or `null` where the table permits it. The timestamp is an ISO 8601 string with a timezone. The server stamps outgoing messages using UTC and creates a new UUID per logical event. All recipients of a broadcast receive the same event UUID.

```json
{
  "version": 1,
  "message_id": "9b0b524a-f270-41ef-bfc6-3aa287d03ad2",
  "type": "room.create",
  "sender_id": null,
  "recipient_id": null,
  "room_id": null,
  "timestamp": "2026-01-01T12:00:00Z",
  "payload": {"name": "Demo Project"}
}
```

Every client request uses a new `message_id` and sets `sender_id` to `null`. Unused `room_id` and `recipient_id` fields are always `null`. The socket supplies the authenticated sender identity. Client UUIDs last for one connection. The server does not use client timestamps for ordering or authorization.

## Client requests

| Type | Address | Payload | Success response |
| --- | --- | --- | --- |
| `register` | — | `name`, `token` | `registered` |
| `room.create` | — | `name` | `ack` including the room ID and invitation key |
| `room.join` | `room_id` | `key` | `ack`. Repeating a successful join is harmless. |
| `room.leave` | `room_id` | `{}` | `ack` |
| `clients.list` | — | `{}` | `clients` |
| `message.direct` | `recipient_id` | `text` | `ack` |
| `message.broadcast` | `room_id` | `text` | `ack` |
| `heartbeat` | — | `{}` | `heartbeat.ack` |

Use 1–48 characters for names and 1–2,000 characters for messages. Control characters are rejected in both. Leading and trailing whitespace is stripped from names. The maximum size of a complete text message is 16 KiB in UTF-8. Envelope and request payload schemas reject unknown fields.

The client must register within eight seconds. After registration, send a heartbeat every 10 seconds. A connection without a valid heartbeat for 35 seconds is closed. Each socket starts with a burst budget of 20 requests and refills at five per second. Requests that exceed the budget receive an error and the server closes the connection.

## Server responses and events

Responses use the requesting client as `recipient_id` once it is registered. The payload contains the client request UUID in `request_id` for correlation.

| Type | Payload and addressing |
| --- | --- |
| `registered` | `request_id`, `name`. The assigned client ID is in `recipient_id`. |
| `ack` | `request_id`, `action` matching the original request type. Room operations also return `name` and a `room_id` in the envelope. Room creation adds `key`. Chat operations add `event_id`. Broadcast acknowledgments add `queued`, the count of recipient queues that accepted the message. |
| `clients` | `request_id`, `clients` as a list of `{"id":"<UUID>","name":"<display name>"}` entries. Includes the caller and connected peers with a shared room. |
| `heartbeat.ack` | `request_id`. |
| `message.direct` | `text`, sender display `name`, and the authenticated `sender_id` and `recipient_id` in the envelope. Requires a shared room. |
| `message.broadcast` | `text`, sender display `name`, and the authenticated `sender_id` and addressed `room_id` in the envelope. Goes to other members of that room. |
| `status` | `event` and `name`. `room.member_joined` and `room.member_left` also have `room_name` and an envelope `room_id`. The envelope `sender_id` identifies the client whose presence changed. |
| `error` | `code`, `message`, `request_id`. The request ID is `null` when the request could not be validated or there is no corresponding request. |

Room join and leave notices go to existing members of that room. The first join, including a join after reconnection, makes the new connection visible in that room. On disconnect the server removes all memberships and sends one `client.disconnected` notice to each previously visible peer. Registration and disconnect activity is also recorded in server logs by connection ID.

## Errors and close codes

| Error code | Meaning |
| --- | --- |
| `invalid_message` | The frame type, JSON, version, fields, or payload failed validation. |
| `message_too_large` | The application rejected a message over 16 KiB. |
| `registration_required` | Register before sending this request. |
| `authentication_failed` | The registration token was rejected. |
| `already_registered` | The socket already has a registered identity. |
| `room_forbidden` | The invitation is invalid or the client lacks room membership. |
| `room_limit` | The room or membership cap has been reached. |
| `recipient_unavailable` | The direct recipient is unavailable or outside the caller’s shared rooms. |
| `rate_limit` | The socket exhausted its request budget. |
| `timeout` | The registration or heartbeat deadline passed. |
| `server_full` | The server reached its socket cap. |

The application closes authentication, rate, or timeout failures with code 1008. It uses 1013 for capacity or slow consumers. Uvicorn may enforce the frame size limit at the transport layer and close with 1009 before the application can send a JSON error. During server shutdown the WebSocket transport closes connected sockets. Clients reconnect independently and may receive new room presence updates and client IDs.
