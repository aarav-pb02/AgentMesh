# Troubleshooting index

[README](../../README.md) · [Documentation index](../INDEX.md) · [Current verification](../ENGINEERING_REVIEW.md)

Search by error text, identifier or symptom. Cases below distinguish observed errors, reported historical symptoms, mock-only failures and unresolved causes. Secrets and personal paths are redacted. A listed resolution is only as broad as its evidence.

| ID | Case | Resolution boundary |
| --- | --- | --- |
| AM-001 | [Codex native workspace approval blocked a write](AM-001-codex-workspace-approval.md) | Open: live native editing; mock-tested restricted alternative available. |
| AM-002 | [A rejected participant session remained visible in Connections](AM-002-stale-participant-access.md) | Reproduced stale-state defect fixed and fixture-tested; original physical desktop state still unverified. |
| AM-003 | [Connector reconnect logs hid the actual rejection](AM-003-opaque-connector-error.md) | Fixed in connector/server diagnostics; physical device must run the updated version. |
| AM-004 | [LAN dashboard lacked participant access-file download](AM-004-stale-frontend.md) | Feature/build/browser verified. Original browser cache contents were not retained for forensic proof. |
| AM-005 | [Installed Antigravity executable was absent from inherited PATH](AM-005-agy-path.md) | Discovery and protocol initialization verified; paid generation remains unverified. |
| AM-006 | [Deep Windows test paths exceeded Git worktree limits](AM-006-windows-git-dir-too-big.md) | Verified workaround and test-runner option; operating-system/path limit remains. |
| AM-007 | [ACP subprocess pipes remained open after tests](AM-007-acp-pipe-cleanup.md) | Fixed and mock-subprocess verified. |
| AM-008 | [An invalid automated mailbox fixture produced no routed message](AM-008-mailbox-fixture.md) | Fixture fixed; validation preserved. |
| AM-009 | [Browser could not reliably locate the provider selector](AM-009-provider-select-label.md) | Historical fix confirmed by current browser coverage. |
| AM-010 | [An authentication guide contained damaged PowerShell paths](AM-010-documentation-command-format.md) | Documentation corrected; the physical user execution of the old commands was not observed. |
| AM-011 | [Browser suite teardown waited after all five cases passed](AM-011-browser-teardown.md) | Test run recovered; teardown reliability remains environment-specific and unproven. |
| AM-012 | [Restricted execution could not resolve GitHub](AM-012-github-network-context.md) | Remote read verified in authorized context; publishing status is in engineering review. |
| AM-013 | [Launcher encountered an occupied port](AM-013-busy-port.md) | Handled by existing fallback; historical evidence retained, not rerun against the working LAN host. |
| AM-014 | [Earlier frontend development dependencies had audit findings](AM-014-frontend-dev-advisories.md) | Historical mitigation documented; current vulnerability database not independently re-audited. |
| AM-015 | [Git commands ran in the source copy instead of the Git checkout](AM-015-source-vs-git-checkout.md) | Execution location corrected; no application code change needed. |
| AM-016 | [A documentation rewrite introduced mixed text encoding](AM-016-documentation-encoding.md) | Corrected; release check validates published text. |

Recent Codex-only investigation: [AM-017 — independent CLI works but automated worker blocks](AM-017-codex-launch-and-stream-errors.md). It includes local diagnostics, confirmed launch/parser defects, limits of the available desktop evidence and update/recovery commands.

## Preventive troubleshooting — not claimed as encountered

These useful checks have no retained evidence of an actual occurrence in this review. They are not listed as fixed incidents.

| Potential problem | Safe check / action |
| --- | --- |
| Python not recognized or missing venv dependencies | `py -3 --version`; run host/worker setup from the correct folder. Use the venv interpreter explicitly. |
| requirements.txt not found | Check `Get-Location` and `Test-Path requirements.txt`; move to the source folder, do not create an empty requirements file. |
| Node/npm/FNM missing | `node --version`, `npm.cmd --version`; install required tools through their official distribution. FNM is not required by AgentMesh. |
| PowerShell execution policy or npm.ps1 blocked | Use `npm.cmd` and explicit Python/manual setup commands; avoid machine-wide policy changes. |
| Missing device.json or wrong path | Use Connections export or `python -m connector --init` at a new path. Access JSON is not a device profile. |
| Invalid repository/workspace | Check `git -C YOUR_CLONE rev-parse --show-toplevel`; pass an existing authorized clone with a commit. |
| Empty project variable | Read `project_id` from the private access file; do not print its key. Confirm the server matches that file. |
| Incorrect host/member profile role | Members need `host_worker: false`; role errors happen at registration after authentication. |
| Antigravity GUI installed but no CLI | `where.exe agy`, `agy --version`, `agy acp --help`; a GUI shortcut is not a native CLI executable. |
| Manual Antigravity worker does not execute itself | Manual mode prints a handoff. Switch to `antigravity` only after approved provider setup; paid tasks may start immediately. |
| Wrong account sign-in, expired provider login | Run the provider's official local auth/status workflow; never send OAuth URLs or credentials in an issue. |

[Setup](../GETTING_STARTED.md), [authentication](../AUTHENTICATION.md), [networking](../NETWORKING.md) and [provider matrix](../providers/PROVIDER_INTEGRATION.md) provide current procedures.
