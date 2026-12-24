# Google Antigravity ACP worker

[Project guide](../../README.md) · [Documentation index](../INDEX.md)


The existing `antigravity` automated mode now uses the native ACP adapter rather than the old headless-stream envelope. [Complete setup, exact commands and permission controls](../antigravity-acp.md).

The executable is discovered on PATH, in the native Windows per-user `agy/bin` directory, or through an explicit absolute `AGENTMESH_AGY_EXECUTABLE` override. Before a task, version/help checks require CLI 1.6.4+ with `acp --stdio --sandbox`. Host CLI 1.6.4 and a real ACP `initialize` exchange negotiated protocol 1 as `Antigravity ACP Server`; no session or generation prompt was created for that check.

The adapter starts a sandboxed local process, negotiates ACP v1, sends `session/new` with the absolute assigned worktree and no MCP servers, then sends `session/prompt`. Newline-delimited JSON-RPC IDs correlate responses. `session/update` streams bounded text, throttled progress and optional USD cost. Context occupancy is not counted as billed input/output tokens. Only an `end_turn` with agent text can succeed.

`session/request_permission` requires local explicit allow-once approval. `/approve REQUEST_ID` and `/deny REQUEST_ID` answer in the interactive connector. Headless, expired, oversized and out-of-worktree located operations are denied. Client filesystem and terminal capabilities are not advertised; unsupported client methods are rejected. The working directory alone is not a security boundary: safety depends on the CLI sandbox as well as connector checks.

Cancellation sends `session/cancel`, waits briefly, then cleans up the process tree. Recognized quota/auth/rate/service errors use existing recovery categories. No adapter retry, quota circumvention, monetary cap or ACP model-switching is implemented. Leave `model` empty. Messages use the existing assignment-boundary mailbox, not an uninterrupted live conversation between providers.

Mocked stdio tests cover handshake, session identity, execution, approval/denial, progress, cancellation, malformed messages, limits, quota/auth errors, direct outbox routing and assignment recovery reporting. Live task execution, native sandbox containment under hostile inputs and physical-device collaboration require separate approved testing. [ACP diagram](../DIAGRAMS.md#antigravity-acp-integration).
