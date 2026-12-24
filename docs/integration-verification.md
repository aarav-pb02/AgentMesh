# Provider integration verification

Historical snapshot; provider availability and counts below describe that earlier run. See [current engineering review](ENGINEERING_REVIEW.md) and [provider matrix](providers/PROVIDER_INTEGRATION.md).

## What changed

The Codex structured-file mode keeps provider tools in read-only mode. The connector verifies the assigned path, Git root, branch, and shared Git repository before starting a provider. It checks the assignment with the host again before applying a proposal. It rejects empty proposals, linked roots, absolute paths, traversal, protected paths, and writes outside the checkout. File proposals are capped by count and size. The version-specific worktree keeps stale local work separate even if ownership changes during a local write.

A durable local marker allows one provider invocation per assignment version in that worktree directory. If a connector reconnects after the launch claim, it flags the assignment for review or recovery instead of invoking the provider again. A deliberate retry receives a new assignment version. An uncommitted checkpoint now shows that the commit reference excludes the changed files. The replacement may need an authorized commit and fetch to continue from those changes.

The connection wizard can download independent Codex and Claude worker profiles under one device ID. The host readiness check distinguishes launcher discovery and sign-in from actual task execution. Connectors still queue messages until a provider's next assignment interaction.

## Windows sandbox and usage

The earlier native Codex attempt reached the provider, which reported a workspace approval failure before it created the file. That headless invocation used workspace-write, disabled interactive approval requests, and ignored the local user configuration. The retained output does not identify which Windows sandbox component rejected the operation. No sandbox mode, ACL or global permission was changed. For native edits, consult the Windows sandbox instructions and authorize only the intended repository in a local Codex session before evaluating native execution. The restricted alternative has Codex emit a proposal and the connector perform validated writes.

The earlier 36,193 input tokens cannot be attributed precisely because the invocation was ephemeral and did not retain a context breakdown. The new smoke test uses a disposable repository with one initial README and a short Python task. Its assignment cap is one. The operator chose no-usage verification for this round. No new provider requests were made.

[Codex Windows sandbox](https://learn.chatgpt.com/docs/windows/windows-sandbox) · [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)

## Provider status

The final no-usage run passed 29 Python tests, 4 frontend unit tests, all 3 Chrome browser tests and the production build. The browser checked that one download contained distinct Codex and Claude worker IDs. An intermediate browser run timed out locating the provider select, which was fixed by giving the control an explicit accessible name. The opt-in live tests were excluded. Pytest emitted the existing Starlette test-client deprecation warning.

| Provider | Local discovery | Verification |
| --- | --- | --- |
| Codex | Installed and signed in | The fixture test runs the scheduler, WebSocket connector, structured file application, Python test, checkpoint recording and recovery from a Git commit. Live execution is still unverified. |
| Claude Code | Launcher unavailable | Existing adapter fixtures remain the verification boundary. Installation, sign-in and live execution remain pending. |
| Google Antigravity | Launcher unavailable | Existing headless adapter fixtures and assisted workflow remain available. Live headless permissions and execution are unverified. |

Real two-provider collaboration, live-provider failover, interactive ACP/MCP and physical multi-laptop testing remain open. Local tests cover simulated failover and host fallback. [Claude Code setup](https://code.claude.com/docs/en/setup) · [Antigravity headless documentation](https://antigravity.google/docs/cli/headless/)

## Start and connect teammates

Run `.\start.ps1` in the Windows project folder. For a trusted LAN session, stop the managed loopback server first, then run `.\start.ps1 -BindHost YOUR_PRIVATE_IPV4` and share the printed URL, project ID and invitation. Each participant joins in the dashboard, keeps their own connector key, downloads a device profile and runs `.\setup.ps1 -WorkerOnly`. Run `.\worker.ps1 -Server HOST_URL -Project PROJECT_ID -Config PATH_TO_DEVICE_JSON -Repository PATH_TO_AUTHORIZED_CLONE` for automated workers. The connector prompts for that participant's access key.

LAN traffic is unencrypted. Keep the deployment token on the host and provider credentials on the worker device. Publishing commits and merging remain explicit actions. [Full teammate setup](getting-started.md)
