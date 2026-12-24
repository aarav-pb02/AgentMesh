# Architecture and lifecycle diagrams

[README](../README.md) · [Architecture](ARCHITECTURE.md) · [Internal walkthrough](../WORKING.md)

These GitHub-compatible Mermaid diagrams describe current control flow. They are implementation illustrations, not live execution traces.

## Complete system architecture

```mermaid
flowchart LR
  Browser[Browser dashboards] <-->|HTTP and project WS| Host[Single FastAPI host]
  Host <--> DB[(SQLite)]
  Host <-->|Authenticated WS| C1[Laptop connector]
  Host <-->|Authenticated WS| C2[Desktop connector]
  C1 <-->|ACP stdio| A[Antigravity sandbox]
  C2 <-->|CLI JSONL| B[Codex sandbox]
  A --> W1[Task version worktree]
  B --> W2[Task version worktree]
```

## Single-device deployment

```mermaid
flowchart TB
  subgraph OneComputer[One authorized computer]
    UI[Browser] <--> H[Host]
    H <--> C[One connector with distinct workers]
    C --> P1[Local provider A]
    C --> P2[Local provider B]
    H <--> D[(SQLite)]
  end
```

## Multi-device deployment

```mermaid
flowchart LR
  subgraph Laptop[Wi-Fi host laptop]
    H[Server and dashboard]
    C1[Frontend connector]
    C1 --> A[Antigravity ACP]
  end
  subgraph PC[Ethernet desktop]
    C2[Backend connector] --> B[Codex CLI]
  end
  C1 <-->|Project WebSocket| H
  H <-->|Trusted router LAN| C2
  Extra[Additional independent devices] <-->|Project WebSocket| H
```

## Host-to-worker communication

```mermaid
sequenceDiagram
  participant C as Local connector
  participant H as Host API
  participant S as Store and scheduler
  C->>H: Authenticate participant key
  H-->>C: Snapshot
  C->>H: Register one device and workers
  H->>S: Validate ownership and schedule
  H-->>C: Ack and assignment snapshot
  par Independent heartbeat
    C->>H: Healthy worker IDs
  and Execution reports
    C->>H: Versioned checkpoints and result
  end
```

## Participant authentication flow

```mermaid
sequenceDiagram
  participant B as Browser
  participant H as Host
  participant D as SQLite
  B->>H: Join with project invitation
  H->>D: Validate invite digest and store new key digest
  H-->>B: Independent participant session
  B->>H: Bearer identity validation
  H-->>B: Current participant ID and role
  Note over B: Download private access file from current session
  B->>H: Connector WS auth with that key
  H->>D: Match key digest and project ID
  H-->>B: Snapshot or structured fatal error
```

## HTTP and WebSocket communication

```mermaid
flowchart TB
  B[Browser or connector] --> HTTP[HTTP project actions and access checks]
  B --> WS[Project WebSocket]
  HTTP --> AUTH[Project bearer authorization]
  WS --> AUTH
  AUTH --> STORE[Store and scheduler]
  STORE --> SNAP[Snapshots and filtered replay]
  SNAP --> WS
  Legacy[Original terminal client] --> ROOM[Separate /ws room protocol]
```

## Agent message routing

```mermaid
sequenceDiagram
  participant F as Frontend worker
  participant H as AgentMesh host
  participant B as Backend worker
  F->>H: information.request to backend ID
  H->>H: Validate sender, project and audience
  H-->>B: Immediate connector event
  Note over B: Automated provider sees queued data at next assignment interaction
  B->>H: information.reply with request correlation
  H->>H: Verify request and deduplicate reply
  H-->>F: Filtered reply event
  Note over F,B: No direct provider-to-provider transport
```

## Task lifecycle

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> blocked: Dependencies unfinished
  blocked --> pending: Dependencies completed
  pending --> in_progress: Reviewed and eligible worker
  in_progress --> review: Worker result
  review --> completed: Host approval
  in_progress --> flagged: Failure or lease expiry
  flagged --> recovering: Eligible replacement and attempts remain
  recovering --> review: Replacement result
  recovering --> flagged: Failure
  flagged --> failed: Attempt limit reached on failure
  in_progress --> paused: Host pauses task
  paused --> pending: Host resumes
  in_progress --> cancelled: Host cancels
  completed --> [*]
  cancelled --> [*]
```

## Worker lifecycle

```mermaid
stateDiagram-v2
  [*] --> idle: Authorized registration
  idle --> working: Assignment
  working --> idle: Result submitted with allowance left
  working --> unresponsive: Missing heartbeat warning
  unresponsive --> offline: Offline threshold
  unresponsive --> working: Healthy heartbeat and usable lease
  working --> quota_exhausted: Explicit quota report
  working --> blocked: Provider failure
  blocked --> idle: Operator recovery with budget
  offline --> idle: Reconnect without active assignment
  working --> budget_exhausted: Budget exhausted after release
```

## Failure detection and recovery

```mermaid
flowchart TD
  Signal[Failure signal] --> Explicit{Explicit provider error?}
  Explicit -->|Yes| Flag[Flag assignment and mark worker unavailable]
  Explicit -->|No| Wait[Heartbeat warning then lease expiry]
  Wait --> Flag
  Flag --> Budget{Attempts remain and eligible replacement?}
  Budget -->|Yes| Version[Increment version and retain checkpoint]
  Version --> Run[Replacement validates local checkpoint commit]
  Budget -->|No| Review[Remain flagged or failed for operator review]
  Run --> Stop[Old connector cancels superseded run when observed]
```

## Checkpoint persistence

```mermaid
sequenceDiagram
  participant C as Connector
  participant G as Local Git worktree
  participant H as Host
  participant D as SQLite
  C->>G: Read branch, commit, files and scope
  C->>H: Versioned checkpoint report
  H->>H: Validate owner, version and lease
  H->>D: Persist project checkpoint and event
  D-->>H: Committed transaction
  H-->>C: Acknowledge
  Note over G,D: File bytes are not uploaded by checkpoint metadata
```

## Git worktree collaboration

```mermaid
flowchart LR
  Repo[Authorized local clone] --> V1[Task version 1 worktree]
  V1 --> CP[Checkpoint commit and metadata]
  CP --> Publish[Human reviews and explicitly publishes commit]
  Publish --> Origin[Existing Git remote]
  Origin --> Fetch[Authorized fetch on receiving clone]
  Fetch --> V2[Task version 2 worktree from commit]
  Dirty[Uncommitted local changes] --> Retain[Retain original worktree for review]
  Dirty -.->|Not transferred by metadata| CP
```

## Codex CLI integration

```mermaid
flowchart TD
  A[Versioned assignment] --> Verify[Verify worktree and claim invocation]
  Verify --> Mode{Execution mode}
  Mode -->|Native| CLI[Codex workspace-write sandbox]
  Mode -->|propose_files| Read[Codex read-only with output schema]
  Read --> Validate[Validate all proposed paths and assignment]
  Validate --> Write[Apply permitted files locally]
  CLI --> Result[Parse JSONL usage and result]
  Write --> Result
  Result --> Checkpoint[Checkpoint and submit for host review]
  CLI --> Fail[Report sanitized failure if blocked]
```

## Antigravity ACP integration

```mermaid
sequenceDiagram
  participant C as AgentMesh ACP client
  participant A as Sandboxed agy process
  participant U as Local operator
  C->>A: initialize protocolVersion 1
  A-->>C: Negotiated version and capabilities
  C->>A: session/new with assigned cwd
  A-->>C: sessionId
  C->>A: session/prompt
  A-->>C: session/update progress
  opt Permission needed
    A->>C: session/request_permission
    C->>U: Review operation and request ID
    U-->>C: Approve once or deny
    C-->>A: Selected allow_once or cancelled
  end
  alt Finished
    A-->>C: end_turn and agent text
  else Cancelled or replaced
    C->>A: session/cancel
    Note over C,A: Bounded wait then process-tree cleanup
  end
```
