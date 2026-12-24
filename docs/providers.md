# Provider compatibility

Provider and credential checks run on each machine using the CLI or official local status command. Connections reports the host's checks. On a worker, run `python -m connector.providers`. Provider sign-in stays outside AgentMesh.

| Provider | AgentMesh integration | Official interface and local verification |
| --- | --- | --- |
| OpenAI Codex | Automated CLI, with an opt-in structured-file workflow that keeps provider tools read-only | Installed and signed in on the host. JSONL tokens arrived during the authorized Windows test. Codex's workspace approval failure prevented a direct edit. The structured workflow passed a mocked stream-to-file test. [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode) |
| Claude Code | Automated CLI with streamed progress, local workspace tool allowlist, usage reporting and optional monetary limit | The local installation was unavailable. JSONL parsing, tool selection and usage handling passed with a fixture. Run the official installer, then `claude auth login`. [Official setup](https://code.claude.com/docs/en/setup) · [CLI reference](https://code.claude.com/docs/en/cli-reference) |
| Google Antigravity | Automated ACP v1 over stdio and assisted option | Native `agy acp --stdio --sandbox`; CLI 1.6.4+, negotiated protocol compatibility, explicit local permission approval, cancellation and recovery reporting. Mock stdio tests cover sessions and AgentMesh message routing. Live provider execution remains unverified. [Setup and limits](antigravity-acp.md) |
| Gemini CLI | Assisted | Headless and ACP interfaces are documented. AgentMesh does not invoke this CLI automatically, and the local launcher was unavailable. [Headless reference](https://geminicli.com/docs/cli/headless/) |
| OpenCode | Assisted | Non-interactive and ACP surfaces are documented. The local launcher was unavailable. [CLI reference](https://opencode.ai/docs/cli/) |
| Ollama | Assisted | A local generation API is documented. A separate controlled coding tool layer is needed for automated writes. The local launcher was unavailable. [Chat API](https://docs.ollama.com/api/chat) |

Automated sessions start locally and run against the assignment's versioned worktree. Cordoned file proposals have strict path, size and file-count limits. Provider-generated code still requires review. The manually approved live test is separate from the regular test suite. Runtime provider authentication can change after discovery.

The provider-independent mailbox routes narrowly typed information requests and replies with recipient IDs, request correlation and deduplication. Incoming messages are included at the next assignment boundary. Antigravity ACP uses this same mailbox; extra client filesystem, terminal and MCP capabilities are not registered, and the app does not automatically dispatch a new paid call when a message arrives. Request budgets are per agent. Only Claude has an implemented provider monetary limit. Timing-based failures never imply quota exhaustion.
