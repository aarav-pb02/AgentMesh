# Provider integration matrix

[Project guide](../../README.md) · [Documentation index](../INDEX.md)


Provider sign-in and usage remain local to each worker. Host Connections readiness describes the host machine, not a remote desktop. Discovery is not proof that a provider can write code. Manual/assisted mode can hand work to a person using any tool; only the listed automated adapters run provider processes.

| Provider | Installation/auth | Manual handoff | Automated protocol | Checkpoint/cancel | Quota handling | Verification |
| --- | --- | --- | --- | --- | --- | --- |
| Codex CLI | Official CLI, `codex login` | Yes | `exec --json`, optional structured-file proposals | Connector checkpoints; process-tree stop | Recognized errors + request cap; no monetary cap | Mocked end-to-end writes/recovery; historical live Windows write blocked |
| Antigravity CLI | Native `agy` 1.6.4+, provider-managed local login | Yes | ACP v1 JSON-RPC stdio | Connector checkpoints, `session/cancel`, bounded process cleanup | Recognized ACP errors + request cap; no balance API or monetary cap | Installed version/help/initialize verified; execution mocked |
| Claude Code | Official CLI, `claude auth login` | Yes | `-p --output-format stream-json` | Connector checkpoints; process-tree stop | Request cap and optional `--max-budget-usd`; unresolved reservation retained | Mocked CLI/tool/budget fixtures; live unverified |
| Gemini CLI | Official local tool/login | Yes | None in AgentMesh | Manual reports; no automated child | Manual reports only | Discovery entry; not an automated adapter |
| OpenCode | Official local tool/login | Yes | None in AgentMesh | Manual reports | Manual reports only | Discovery entry |
| Ollama | Local tool/model | Yes | None in AgentMesh | Manual reports | Manual reports only | Discovery entry |

Authentication checks are implemented for Codex (`login status`) and Claude (`auth status`). Antigravity authentication remains `unknown` in discovery; successful `initialize` does not prove an authenticated generation will succeed. Runtime credentials can change after discovery.

Adapters remove `AGENTMESH_*` environment variables before task execution, use an explicit executable argv without a command shell, and operate in verified versioned worktrees. Provider terms, account authorization and quotas must be respected. There is no account harvesting or quota bypass.

Details: [Codex](CODEX.md), [Antigravity](ANTIGRAVITY.md), [current compatibility notes](../providers.md). Any new automated provider requires documented transport, mocked failures/cancellation, workspace checks, explicit usage permission for live tests and honest verification status.
