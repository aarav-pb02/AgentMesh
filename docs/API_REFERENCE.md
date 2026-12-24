# Project API reference

[Project guide](../README.md) · [Documentation index](INDEX.md)


The application disables automatic OpenAPI/Swagger routes. This reference reflects [backend/api.py](../backend/api.py), [input models](../backend/models.py), and the distinct [original room protocol](protocol.md). All project routes below begin with `/api/v1`; identifiers are UUIDs.

| Route | Access / purpose |
| --- | --- |
| `GET /health` | Unauthenticated readiness (outside API prefix) |
| `GET /api/v1/instance` | Unauthenticated service/instance/PID identification |
| `POST /projects` | Deployment token in `CreateProject` JSON; mint project/host session/invitation |
| `POST /projects/{id}/join` | Invitation and display name; mint member session |
| `GET /projects/{id}` | Participant bearer key; visible state and events |
| `GET /projects/{id}/history?after=SEQ` | Participant-filtered durable history |
| `GET /projects/{id}/access` | Validate current participant identity, protocol version 1; no-store |
| `POST /projects/{id}/access/rotate` | Renew current participant key; no-store response |
| `GET /projects/{id}/participants` | Host lists participant IDs/roles |
| `POST /projects/{id}/participants/{participant}/access` | Host renews that participant key |
| `POST /projects/{id}/participants/{participant}/revoke` | Host revokes that participant key |
| `GET /projects/{id}/readiness` | Database/Git/worker checks and providers on the host machine |
| `GET /projects/{id}/tasks/{task}/prompt` | Host or owning participant gets assignment handoff |
| `POST /projects/{id}/assisted/{action}` | Owner of manual/assisted worker reports block/checkpoint/complete |
| `POST /projects/{id}/invite` | Host renews future-join invitation |
| `POST /projects/{id}/tasks` | Host adds task |
| `POST /projects/{id}/plan` | Host imports a validated draft plan |
| `POST /projects/{id}/decisions` | Host records project decision |
| `POST /projects/{id}/actions` | Host scheduling/review/cancel/retry controls |
| `POST /projects/{id}/demo` | Host simulator actions, demo projects only |
| `WS /projects/{id}/live` | Participant authentication, snapshots, replay and connector commands |

HTTP project operations use `Authorization: Bearer PROJECT_KEY`. POST requests need a valid Content-Length and at most 16 KiB. The API applies per-address rate limiting with a 20-request burst and 5 requests/second refill. Validation forbids unexpected model fields. `MeshError` returns a status plus `detail`/`code`; Pydantic request validation uses FastAPI validation responses. The input source is authoritative for field lengths and enum values.

## Worker WebSocket

First frame within eight seconds: `{"key":"PRIVATE_PROJECT_KEY","after":0}`. The literal above is a placeholder, not a usable key. Subsequent requests:

```json
{"type":"heartbeat","request_id":"unique-request-id","data":{"agent_ids":[]}}
```

Commands are `register`, `heartbeat`, `checkpoint`, `complete`, `error`, `recover` and `message`. Register first. One socket registers one device; duplicate live registration is rejected. `recover` data is the agent UUID; other payloads use the corresponding Pydantic model. Responses are `ack`/`error` with matching `request_id`; fatal authentication/registration errors stop the connector. Server data arrives as `snapshot` and `replay`. Authentication is rechecked on commands and snapshots.

The project envelope is **not** the versioned room-chat envelope on `/ws`. [Project protocol details](mvp-protocol.md), [authentication](AUTHENTICATION.md), and [message fields](AGENT_COMMUNICATION.md).
