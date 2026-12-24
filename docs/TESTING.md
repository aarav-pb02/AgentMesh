# Testing and reproducibility

[README](../README.md) · [Engineering review](ENGINEERING_REVIEW.md) · [Troubleshooting](troubleshooting/README.md)

The existing regular suite uses fake providers, temporary SQLite databases and local sockets. Two paid-provider tests are opt-in and explicitly excluded here. Do not enable `AGENTMESH_LIVE_CODEX` or `AGENTMESH_LIVE_WORKER` without operator approval.

## Windows standard runner

```powershell
.\test.ps1 -Browser -Channel chrome
```

Use an installed Chrome browser or omit the channel only when Playwright's browser is already installed. No browser installation is automatic in this documentation release. The runner validates backend tests, frontend tests/build and optionally browser tests.

Deep Windows paths may exceed Git worktree metadata limits even with core.longpaths enabled. The optional `-TestRoot` argument allocates a unique disposable child beneath a short writable parent:

```powershell
$shortRoot = Read-Host 'Short writable test parent, for example C:\am-tests'
.\test.ps1 -Browser -Channel chrome -TestRoot $shortRoot
```

Never use a valuable existing folder as raw pytest `--basetemp`: pytest clears that base. The script avoids this by creating a new child name. The release used a short writable parent for its final backend run.

## Individual checks

```powershell
$shortBase = Read-Host 'Fresh short disposable test folder'
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp $shortBase -k 'not live_codex_cli and not live_provider_execution'
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
$env:AGENTMESH_TEST_PYTHON = (Resolve-Path .venv\Scripts\python.exe).Path
$env:AGENTMESH_BROWSER_CHANNEL = 'chrome'
npm.cmd --prefix frontend run test:browser
.\.venv\Scripts\python.exe scripts/check_release.py
```

On macOS/Linux use `.venv/bin/python`, `npm`, and equivalent environment exports. Runtime entry points are portable, but this release's physical environment was Windows.

The browser configuration starts a separate loopback server on port 8765 with a fresh temporary database and random test deployment token. It does not reuse the LAN project. If that port is occupied, set `AGENTMESH_E2E_PORT` to another free port. The current run needed identity-checked cleanup of its disposable server during teardown; see [AM-011](troubleshooting/AM-011-browser-teardown.md). Do not stop all Python processes.

## Documentation and diagrams

`scripts/check_release.py` checks UTF-8 text, local file/heading links, SVG XML, example profiles and obvious credential/path patterns across public tracked/nonignored files. It does not validate remote URLs or certify secret absence.

For real Mermaid grammar parsing, obtain a temporary documentation-only Mermaid package under an ignored directory, then run:

```powershell
npm.cmd install --prefix .agentmesh/doc-tools --no-save --ignore-scripts --no-audit --no-fund mermaid@11
$env:AGENTMESH_MERMAID_JS = (Resolve-Path .agentmesh/doc-tools/node_modules/mermaid/dist/mermaid.min.js).Path
node scripts/docs-assets.mjs --mermaid
```

This is optional documentation tooling, not an application dependency or required install step. All 15 blocks (14 detailed diagrams plus README architecture) parsed in the release check. GitHub's final renderer was not independently compared pixel-for-pixel.

## Current verification

Final backend: **55 passed, 2 live tests deselected**. Frontend: **4 passed**. Production build: passed. Chrome: **5 passed**, exit 0 after temporary-server cleanup. Initial backend runs: **53 passed, 2 path-related failures** before the short-path rerun. One existing Starlette/httpx test-client deprecation warning remains. No paid inference request was made. [Detailed report](ENGINEERING_REVIEW.md).
