# Engineering review — working_mesh

[README](../README.md) · [Test commands](TESTING.md) · [Provider matrix](providers/PROVIDER_INTEGRATION.md) · [Troubleshooting index](troubleshooting/README.md)

## Scope and repository state

The review inspected the source tree, configuration, lifecycle scripts, frontend, automated tests, prior reports, available debugging history and existing Git history. Existing uncommitted ACP work was retained and carried onto a new `working_mesh` branch from `1f78d2f`. The remote initially had no working_mesh branch. No history rewrite, main-branch merge, database migration, provider reinstall or application UI redesign was performed.

The original `/ws` in-memory room-chat service and the persistent `/api/v1` project service are distinct. The current guides now document that boundary, the host's lack of inference, actual message-delivery timing, task review, Git checkpoint scope and provider verification gaps. Sixteen case studies separate verified fixes, historical reported outcomes, current workarounds and unknown root causes. Other possible installation failures are preventive advice only.

## Actual release validation

| Check | Result |
| --- | --- |
| First backend run with default deeply nested temp | 53 passed, 2 failed, 2 live tests deselected; both failures were Git worktree path limits |
| Second backend run under deep checkout | Same 53/2 result; moving merely inside that checkout was insufficient |
| Final backend run with truly short disposable base | **55 passed, 2 deselected**, exit 0 |
| Frontend Node unit tests | **4 passed**, 0 failed |
| TypeScript and Vite production build | Passed; no frontend source redesign |
| Chrome Playwright | **5 passed**, exit 0; disposable server teardown needed identity-checked cleanup; 7.0m includes that wait |
| Mermaid | **15 blocks parsed** using a temporary Mermaid 11 parser in Chrome |
| Documentation links, profiles, SVG and encoding | Checked by `scripts/check_release.py`; final count printed by that checker |
| Dependency compatibility | pip check passed; no application dependency reinstall required |
| Setup commands | Isolated token generation/preservation, SQLite preparation and fresh manual profile generation passed |
| Provider discovery | Local help/status checks only; no generation request |

The existing Starlette/httpx test-client deprecation warning remains. Browser cleanup was a test-environment workaround, not a general fix for every Windows teardown. No inference was used for test execution, animation generation or screenshot capture. A current npm vulnerability database audit is not claimed; the older clean audit is historical evidence only.

## Provider evidence

**Codex:** automated transport and restricted structured-file execution passed fixtures, including actual local file application, a Python check, checkpoint and recovery. Historical authorized inference reached Codex but Windows workspace approval blocked writing. No new live request was made and successful live coding remains unverified.

**Antigravity:** native CLI 1.6.4 was found and its help advertised `acp --stdio --sandbox`. A real local `initialize` negotiated protocol 1 as `Antigravity ACP Server`. No session or prompt was submitted. Mock subprocesses cover session execution, progress, permissions, cancellation, errors and assignment-boundary message routing. Real generation/authenticated task execution and sandbox containment remain unverified.

**Claude:** existing streamed CLI/tool/budget fixtures pass. A runnable authenticated installation and real account execution are not proven. Assisted candidates have no automated adapters.

## Security and privacy review

The release reviews public files and Git history for obvious provider-token formats, known deployment/access credential occurrences, private runtime filenames, personal filesystem paths and email-like strings requiring review. Checks report locations/counts, never secret values. `.gitignore` now excludes common access-file, environment, database, log, key and local runtime variants. Screenshot contents were visually inspected and show only simulated worker data.

The [release security manifest](RELEASE_SECURITY.md) records the exact scan scope and findings. Pattern review is not proof that every possible secret is absent. Historical Git author attribution, including existing no-reply addresses, is retained; current commits use the authorized aarav-pb02 identity. History is not silently rewritten. Any newly discovered exposed credential must be revoked/rotated even if its commit is later removed.

Security limits remain: trusted-LAN HTTP/WS is unencrypted, credentials are bearer tokens, a participant owner can view its workers' direct-message audience, provider processes may inherit unrelated local environment variables, sandbox effectiveness depends on provider/OS behavior, and the host supports one process rather than multi-worker distributed persistence. [SECURITY.md](../SECURITY.md).

## Physical deployment status

The operator reported that the Wi-Fi laptop and Ethernet desktop reached the dashboard and joined the same project. Host-originated LAN credential checks and local multi-process fixtures are not proof of an updated connector running on the physical desktop. The maintained two-device guide describes this intended deployment using example addresses and placeholder paths.

Remaining acceptance: manual updated connector registration on both physical devices, four-computer messaging/reconnect, approved successful provider writes, two-live-provider collaboration, and live failover with a checkpoint available in the replacement clone. Mid-generation conversational delivery, automatic publication/merging and transfer of uncommitted file contents are not implemented.

## Release handling

Logical implementation and documentation commits are published only to `working_mesh`, after validation and privacy review. The final Git check compares remote working_mesh with the local branch and confirms main remains at its starting commit. The final user report contains the branch URL and actual publication outcome; it must not be inferred merely from this preparation document.
