# LAN connector diagnostics

A dashboard join creates a participant session. A Python connector must also authenticate and register its device before the worker appears. HTTP health and an accepted WebSocket do not prove registration.

Use the participant's connector key and exact project ID. Deployment tokens create projects. Invitations join a project. Connector errors now identify authentication, invalid payload fields, host-role restrictions and duplicate devices. Correct the reported settings before retrying. Each laptop and desktop needs independent device and worker IDs. Preserve IDs for reconnects under the same participant.

## Connect without AI usage

The existing laptop .agentmesh/device.json is a valid manual Antigravity profile. In PowerShell at the AgentMesh folder:

~~~powershell
.\.venv\Scripts\python.exe -u -m connector --server http://192.168.1.11:8000 --project PROJECT_ID --config .agentmesh\device.json
~~~

Enter the participant connector key only at the prompt. Alternatively, add --credentials followed by the private participant JSON path. The file must name the selected project. Success prints Connected. Registered 1 local worker(s).

After credential rotation, choose Open saved project in the dashboard and use the original project ID and the renewed key in your private participant file. Transfer only the desktop participant's file through a private channel. Keep deployment tokens on the host and keys out of Git.

## Antigravity on the laptop

Keep manual or assisted mode while verifying connectivity. Assigned prompts and queued messages appear in the connector. Use /checkpoint Antigravity PROGRESS, /done Antigravity RESULTS or /block Antigravity quota. Task details also offer Show assignment prompt and Copy prompt. These actions do not invoke a model.

Automated Antigravity requires its documented agy CLI. A GUI installation alone does not prove automation support. Follow the official setup if you choose to install the CLI and sign in locally before configuring automated work.

## Codex on the desktop

Install Python and Git, obtain the updated source and run .\setup.ps1 -WorkerOnly. Use python -m connector --init .agentmesh/desktop.json to create independent desktop IDs. For the first connection, keep mode manual, choose the worker name CodexPC and its capability such as backend.

Connect using the desktop participant's own key. Check Codex with codex.cmd --version and codex.cmd login status. If needed, run codex.cmd login locally. After registration succeeds and live usage is approved, select mode codex, provider OpenAI Codex, execution propose_files and a small assignment budget. Stop the manual connector before switching modes. Add --repository with an authorized local Git clone for automated execution.

Keep the project paused while configuring automated workers. A running scheduler can assign a paid task as soon as an eligible automated worker connects. LAN traffic is currently unencrypted. Provider credentials stay on the respective devices.

[Antigravity setup](https://antigravity.google/docs/cli/getting-started/) · [Codex CLI](https://developers.openai.com/codex/cli/)
