# Antigravity automated workers

AgentMesh's existing `antigravity` worker mode now uses ACP v1 JSON-RPC over newline-delimited stdio. Codex and Claude retain their existing adapters. No new dependencies, dashboard build or AgentMesh reinstall is required.

## Local checks (no AI requests)

From the AgentMesh source folder in PowerShell:

```powershell
where.exe agy
agy --version
agy acp --help
.\.venv\Scripts\python.exe -m connector.providers
```

The version must be 1.6.4 or newer, with `--stdio` and `--sandbox` in ACP help. AgentMesh also negotiates protocol version 1 when a task starts. CLI sign-in remains outside AgentMesh; discovery does not prove authentication or sandbox behavior. No installation or sign-in commands run automatically.

On Windows, discovery also checks `%LOCALAPPDATA%\agy\bin\agy.exe` when PATH is stale. If the connector cannot find a native executable already installed on Windows, set its full path in the same terminal before starting the connector:

```powershell
$env:AGENTMESH_AGY_EXECUTABLE = 'C:\replace-with-the-actual-path\agy.exe'
```

Use the actual executable path, not the current terminal folder, a shell alias or a `.cmd`/`.ps1` wrapper. Restarting the terminal after installation may also refresh PATH. AgentMesh never invokes a task through a command shell.

## Enable only when ready to spend provider allowance

In your existing private `.agentmesh/device.json`, set the intended worker's `mode` to `antigravity`, `provider` to `Google Antigravity`, and `model` to an empty string or omit it. Preserve the existing device ID, agent ID, capabilities and budget. The dashboard's existing automated Antigravity option uses this same mode. Model switching through ACP is not implemented; the CLI's configured default applies.

Keep the worker manual until you authorize real tasks: starting an automated worker can immediately receive queued assignments. This implementation does not change your device profile or activate paid work automatically.

Launch from the same terminal, using your existing project ID, private access file and repository:

```powershell
.\.venv\Scripts\python.exe -m connector --server http://192.168.1.23:8000 --project YOUR_PROJECT_ID --credentials 'C:\path\participant-access.json' --config .agentmesh/device.json --repository 'C:\path\your-project-repository'
```

Replace the paths and project ID with your existing values. Do not put connector keys in commands or chat. Use separate worker/device IDs on separate computers.

## Sessions, safety and approval

Each assignment starts `agy acp --stdio --sandbox` in its authorized, versioned Git worktree. The adapter initializes ACP, creates a session with an absolute worktree directory and no extra MCP servers, then submits one text prompt. AgentMesh secrets are removed from the child environment. Client filesystem and terminal capabilities are not advertised; unsupported client method requests are rejected. Workspace restrictions also rely on the CLI honoring its sandbox; ACP's working directory alone is not an operating-system security boundary.

When ACP requests permission, the interactive connector prints the proposed tool operation locally with a unique request ID. Review the full operation, then enter:

```text
/approve REQUEST_ID
/deny REQUEST_ID
```

Approval grants only the offered `allow_once` option. There is no automatic or persistent approval. Requests outside the worktree (when tool locations are supplied), oversized operations, requests with no allow-once option, and unattended/headless requests are denied. Interactive requests expire after 120 seconds. Assignment/worktree validity is checked before and after the decision. A denied operation fails the assignment rather than reporting successful completion.

Cancellation from assignment replacement, connector disconnection or shutdown sends `session/cancel`, briefly waits for the prompt to stop, then terminates the local process tree. A timeout follows the same cleanup. Process diagnostics are not copied into the dashboard or errors.

## Progress, messaging and failures

ACP updates produce throttled AgentMesh checkpoints. Only an `end_turn` response with agent text can complete the task. Refusal, limits, malformed responses and unexpected sessions fail. USD usage cost is reported when provided; ACP context usage is not treated as billed input/output token counts. Provider-side monetary caps and live quota balance discovery are not implemented for Antigravity. Existing assignment/invocation budgets still apply.

Queued inter-agent messages enter through the existing mailbox prompt. Final `AGENTMESH_MESSAGES` information requests/replies are validated and routed by the existing authenticated server infrastructure. Messages received during a turn wait until the next assignment interaction; this adapter does not interrupt generation or make an extra paid request to deliver them.

Quota, authentication, rate-limit and service errors use AgentMesh's existing recovery categories. The adapter makes no automatic provider retries; the scheduler retains its existing recovery policy. It never treats a silent agent or a timeout as proof of exhausted credits.

## Targeted verification

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_antigravity_acp.py tests/test_launch_integrations.py tests/test_connector.py::test_codex_stream_contract_and_credential_filter -q
```

These tests use fake local CLI/ACP processes, including handshake, progress, cancellation, permissions, mailbox routing and recovery classification. They do not submit a provider request. Real provider execution and physical-device collaboration must be approved and verified separately.

Protocol references: [Antigravity ACP](https://antigravity.google/docs/ide/extensions/acp/), [ACP initialization](https://agentclientprotocol.com/protocol/v1/initialization), [sessions](https://agentclientprotocol.com/protocol/v1/session-setup), [prompt turns and cancellation](https://agentclientprotocol.com/protocol/v1/prompt-turn), [tool permissions](https://agentclientprotocol.com/protocol/v1/tool-calls).

Host verification: the installed native CLI reported 1.6.4, advertised both required ACP flags, and successfully negotiated protocol 1 as `Antigravity ACP Server`. Only `initialize` was sent; no session or generation prompt was created.
