# OpenAI Codex worker

[Project guide](../../README.md) · [Documentation index](../INDEX.md)


Install the official Codex CLI independently, sign in with `codex login`, and run `codex --version` plus `codex login status` locally. AgentMesh does not install or share provider credentials. `python -m connector.providers` checks discovery/auth status without submitting a generation task.

Set the worker mode to `codex`, give it the required capabilities and a conservative `budget` request cap. Pass an authorized Git clone with `--repository`. Automated registration can start queued paid work; use a manual profile for connectivity checks first.

## Execution choices

Native mode invokes `-a never exec --json --sandbox workspace-write --ignore-user-config --no-subagents --ephemeral`. This keeps interactive requests disabled; a blocked operation fails rather than weakening permissions. The historical authorized Windows run reached the provider but workspace approval prevented file creation. The precise Windows sandbox component was not identified, and this release does not claim that native writing is fixed.

Optional `execution: "propose_files"` runs Codex read-only with an output schema. The connector validates the structured proposal and applies complete UTF-8 files locally after checking assignment/worktree validity. Absolute/traversal/protected/linked/conflicting paths, empty proposals and size/count limits fail closed. This flow passed a mocked assignment → proposed files → Python test → checkpoint/recovery exercise. A successful live provider write remains pending explicit usage approval.

JSONL events supply final agent text, progress, usage and errors. Failure text is classified into existing recovery categories; raw diagnostics are not included in provider error messages. Cancellation terminates the subprocess tree. Reconnection cannot repeat an already-claimed invocation for the same assignment version.

## Verify without credits

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_connector.py::test_codex_stream_contract_and_credential_filter tests/test_provider_execution.py::test_no_usage_provider_execution -q --basetemp .agentmesh/codex-check
```

Use a fresh short base directory each run. Do not set live-test environment switches without explicit approval. [Workspace approval case study](../troubleshooting/AM-001-codex-workspace-approval.md) · [Git isolation](../GIT_WORKFLOW.md).
