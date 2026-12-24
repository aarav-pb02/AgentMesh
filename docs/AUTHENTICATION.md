# Authentication and private files

[Project guide](../README.md) · [Documentation index](INDEX.md)


| Credential/file | Purpose | Keep where |
| --- | --- | --- |
| `.env` deployment token | Create projects; authenticate original room-chat service | Host only for project operation |
| Project invitation | Mint a new participant through Join | Share privately with intended teammates |
| `host-access.json` | Saved host participant session, if exported under that name | Host/private backup |
| `participant-access.json` | Current participant ID, project ID and bearer key, plus originating host when downloaded | That participant's own device |
| `device.json` | Device/worker IDs, capabilities, mode and limits; no access key | That device, under `.agentmesh/` when possible |
| Provider login | Authorize local provider usage | Provider's own local credential store |

Access filenames are conventions, not interchangeable credential types. The current Connections download is named `participant-access.json` for hosts and members alike; its role field distinguishes them. Do not rename a device profile into an access file.

Project creation returns a host key. Joining returns an independent member key. SQLite stores SHA-256 key digests; the original key is returned at creation/renewal and held by the browser/private file, not recovered from its digest. HTTP uses `Authorization: Bearer ...`; WebSocket sends a JSON authentication frame within eight seconds. Keys are not URL query parameters. A socket being accepted is not proof of authenticated registration.

Connections validates the current participant identity before showing/copying/downloading its key. Rejected sessions are cleared. `--credentials` takes priority over the environment/prompt; absent a file, `AGENTMESH_PROJECT_KEY` overrides the terminal prompt. A leftover environment variable can therefore select an old credential.

```powershell
Remove-Item Env:AGENTMESH_PROJECT_KEY -ErrorAction SilentlyContinue
```

Use the access file's `project_id` and the actual matching host. Do not use deployment tokens or invitations as connector keys. A member cannot set `host_worker: true`. [Diagnostic commands](WORKER_SETUP.md).

## Revoke and renew

In Connections choose **Regenerate my connector key** and save the replacement download. The host can regenerate or revoke a participant by ID. Old HTTP credentials are rejected; worker commands recheck access and active sockets close on the next snapshot check. Participants, tasks and history remain. An invitation renewal changes future joins; it does not revoke already-issued participant keys.

To rotate a deployment token, arrange a graceful host stop, replace only `AGENTMESH_TOKEN` privately with a fresh random value, then restart with the same database. Do not print keys into shared logs. Retain an independently valid host participant access file before rotating/revoking access. [Security policy](../SECURITY.md) · [Stale-key case study](troubleshooting/AM-002-stale-participant-access.md).
