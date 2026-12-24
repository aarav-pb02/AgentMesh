# AM-017 — Codex works independently but AgentMesh reports provider error

[Troubleshooting index](README.md) · [Codex setup](../providers/CODEX.md)

## Reported symptom

Codex authentication and an independent CLI task succeed. An AgentMesh backend assignment reports `provider_error`, leaving its worker blocked at 2/5 requests. The operator confirmed desktop CLI version 0.180.0 and execution mode propose_files. Original desktop stderr was unavailable, so its precise triggering error cannot be asserted from the generic status. This mode uses read-only Codex plus locally validated JSON file proposals; native sandbox writes are a separate path.

## Confirmed defects and investigation

The old adapter discarded stderr and JSON error detail, replacing both with “Codex reported provider error. Check its local session.” It could therefore hide argument rejection, sandbox setup, model/configuration errors, invalid structured output or a blocked final response.

Windows resolution searched all PATH entries for `codex.exe` before considering an earlier npm launcher. On the development laptop this selected `0.180.0-alpha.5.1`, while the normal PATH command selected npm Codex `0.179.0`. That mismatch is observed on the laptop; the desktop needs its own diagnostic check. The npm resolver also searched only one optional-package layout and native binary location.

The adapter unconditionally passed `--ignore-user-config` and `--no-subagents`. Both are accepted by the tested laptop CLIs, so unsupported flags are not established as this desktop's cause. A mocked older CLI reproduces their argument rejection. Ignoring user configuration also makes AgentMesh differ from a successful independently authorized CLI execution.

The parser retained any earlier `error` even when a later successful `turn.completed` followed. A mock reproduces this false blocking. Structured output was also silently truncated at 100,000 characters, potentially breaking otherwise valid JSON containing escaped characters. Neither parser defect is proof of the desktop's original event sequence.

## Repair

- Resolve Codex in normal PATH order; support npm hoisted/nested native packages and safe Node fallback without a command shell. An explicit absolute `AGENTMESH_CODEX_EXECUTABLE` can select a native executable if needed.
- Preserve the CLI's existing user configuration and `CODEX_HOME`; explicitly retain `-a never`, the requested sandbox and `--ephemeral`. Do not add trust, bypass flags or change permissions. Pass `--no-subagents` only when local help supports it.
- Require a completed turn and final message. Clear recovered intermediate errors on completion, while preserving terminal `turn.failed` and nonzero-exit failures.
- Preserve complete bounded structured JSON, validate it before writes and log schema-error field/type details without file contents.
- Show sanitized failure stage/reason/exit code in the connector. Write bounded local JSON diagnostics under `.agentmesh/diagnostics/codex-*.json`, never raw prompts or complete output streams.

Antigravity's adapter, ACP transport, permissions and launch behavior are unchanged. The server/database/protocol are unchanged. Remaining request allowance does not override a real provider failure: a worker can correctly be blocked before exhausting its request cap.

## Update the desktop connector

Run these in the desktop's existing AgentMesh Git clone. First `/quit` only that PC connector; leave the laptop's host and Antigravity running.

```powershell
git status --short
git fetch origin
git switch working_mesh
git pull --ff-only origin working_mesh
```

If local edits block the update, preserve them on a separate branch; do not reset or force checkout. There are no new dependencies and no frontend rebuild or server restart is required for this Codex-only update.

Run the zero-inference diagnostic before registering/recovering an automated worker:

```powershell
codex --version
$repo = Read-Host 'Full path to the authorized task repository'
$profileFile = Read-Host 'Full path to the PC device.json'
.\.venv\Scripts\python.exe -m connector.codex_diagnostics --config $profileFile --repository $repo
```

This reports the selected executable/version, checks help and the automated argument shape, and verifies the existing repository/HEAD. It does not launch a task, call a provider, change Git permissions, create worktrees or reset budgets. It does not prove live provider execution.

Restart using the same private participant file/profile and repository:

```powershell
$accessFile = Read-Host 'Full path to the PC participant-access.json'
$profileFile = Read-Host 'Full path to the PC device.json'
$access = Get-Content -Raw -LiteralPath $accessFile | ConvertFrom-Json
.\worker.ps1 -Server http://192.168.1.23:8000 -Project $access.project_id -Config $profileFile -Credentials $accessFile -Repository $repo
```

Replace the example address with the existing host URL/port. An automated connector can receive eligible tasks immediately; restart only when execution is authorized. A blocked worker can be restored using `/recover EXACT_WORKER_NAME`. The host may need **Retry** on the flagged task to create a new assignment version because that worker is already in the tried list. That action can invoke paid work. Do not delete `.started` markers, reset request counts, create a replacement project or rejoin merely to bypass the failure.

If it fails again, inspect the newest local diagnostic:

```powershell
$log = Get-ChildItem .agentmesh/diagnostics/codex-*.json | Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content -Raw -LiteralPath $log.FullName
```

Diagnostics redact known credential values, bearer/API-key patterns, URL query credentials, the submitted prompt and the user-home prefix. Review even redacted diagnostics locally before sharing: no text filter can guarantee removal of every unknown secret. Do not share access files, Codex auth files or raw provider output.

## Verification and remaining limits

Targeted mocks cover portable arguments, user-home preservation, actual worktree execution, structured writes, recovered/terminal errors, incomplete turns, stderr diagnostics/redaction, timeout/cancellation and npm layouts. The installed laptop CLI accepted the new argv shape without inference. Full desktop execution and its original exact failure still require that device's diagnostic output; no live request was made for this repair.

Sources: [adapter](../../connector/adapters.py), [runtime](../../connector/codex_runtime.py), [resolver](../../connector/providers.py), [diagnostic command](../../connector/codex_diagnostics.py), [tests](../../tests/test_codex_runtime.py).

Current repair verification: **26 targeted tests passed** with one existing Starlette/httpx deprecation warning. The laptop's selected native Codex 0.179.0 accepted the actual propose_files/read-only/schema argument shape in a help-only check. This does not claim execution on the desktop's 0.180.0. No live provider request was submitted.
