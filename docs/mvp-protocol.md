# AgentMesh project API

The original terminal protocol remains on `/ws`. The orchestration API is under `/api/v1` and accepts JSON. All project IDs, device IDs, agent IDs and task IDs are UUIDs.

## Authentication and endpoints

`POST /projects` authenticates project creation using the deployment token and returns a project ID, invitation and host access key. `POST /projects/{id}/join` accepts an invitation and participant name and returns the new participant's key. HTTP operations on that project use an Authorization bearer header. Project access keys are stored as hashes. A participant key authorizes only its project. Host-only controls cover plan imports, task changes, scheduling, decisions, invite renewal and simulation.

| Endpoint under the project | Purpose |
| --- | --- |
| `GET /` | Current project, tasks, devices, workers and recent permitted events |
| `GET /history?after=SEQ` | Read persisted permitted events following a cursor |
| `POST /tasks`, `POST /plan`, `POST /decisions` | Add a task, replace an unstarted draft, or record a decision |
| `POST /actions` | Start, pause, resume, cancel, assign, approve or retry |
| `POST /demo` | Trigger a simulator event on a demo project |
| `POST /invite` | Rotate the key for future joins |
| `WS /live` | Project snapshots and connector commands |

## Persistent connections

Open `/projects/{id}/live` and send `{"key":"PROJECT_ACCESS_KEY","after":0}` within eight seconds. The optional `after` sequence number resumes event delivery. The server sends `snapshot` objects and `replay` batches. The durable event ID and sequence support idempotent display. A direct event is visible only to the participants who own the sending or receiving workers. Room-wide events are visible to project members.

A connector sends `{"type":"register","request_id":"id","data":{…}}` naming one device and one or more workers. Each socket registers one device, and a second live socket cannot register that device until the first disconnects. Subsequent calls use the same envelope with types `heartbeat`, `checkpoint`, `complete`, `error`, `recover` or `message`. The server replies with `ack` or `error` and its matching `request_id`. The message payload includes IDs, text, optional task and correlation IDs, and an event type. Repeated message IDs are deduplicated. Browser dashboards can consume the same stream without registering a device.

## Scheduling and recovery

A device heartbeat identifies its individually healthy workers. Missed worker heartbeats invalidate that worker's assignment lease at the configured offline threshold. Confirmed provider failures trigger immediate recovery. The scheduler preserves the checkpoint and invalidates the previous lease before selecting a replacement. Each new assignment increments a version. Progress and completion must match the active version, owner and usable lease. The connector keeps a version-specific worktree and cancels superseded automated processes on receipt of newer state.

Pending tasks wait for reviewed prerequisites to reach completed status. On provider success, the task goes under review. The host approves the result to complete it and unlock dependents. Pausing the project stops new scheduling while active workers may continue. Pausing an individual task ends its active assignment and preserves the checkpoint. Manual retries reset the attempt allowance. The automatic scheduler limits execution to four attempts. Requests consumed by an assignment count toward that agent's configured cap. Logs contain task metadata. Provider credentials remain local.
