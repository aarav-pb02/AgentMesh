param([switch]$WorkerOnly)
. "$PSScriptRoot\scripts\common.ps1"
Set-Location -LiteralPath $MeshRoot
if (-not (Test-Path -LiteralPath $MeshPython)) {
    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) { & $launcher.Source -3 -m venv .venv } else { python -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 or later, then run setup again.' }
}
& $MeshPython -c "import sys; assert sys.version_info >= (3,11), 'Python 3.11 or later is required'"
if ($LASTEXITCODE -ne 0) { throw 'The project virtual environment needs Python 3.11 or later.' }
& $MeshPython -c "import fastapi, uvicorn, websockets, sqlalchemy, dotenv, prompt_toolkit, pytest, httpx"
if ($LASTEXITCODE -ne 0) {
    & $MeshPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
}
& $MeshPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Python reported incompatible dependencies.' }
if (-not $WorkerOnly) {
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $npm) { throw 'Install Node.js 22.12 or newer with npm.' }
    node -e "const [a,b]=process.versions.node.split('.').map(Number); if(a<22||(a===22&&b<12)) process.exit(1)"
    if ($LASTEXITCODE -ne 0) { throw 'Install Node.js 22.12 or newer.' }
    & $npm.Source --prefix frontend ci --ignore-scripts --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
    & $npm.Source --prefix frontend run build
    if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
    & $MeshPython -m server.setup_config
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare .env.' }
    & $MeshPython -m server --prepare
    if ($LASTEXITCODE -ne 0) { throw 'Review .env and the database path, then rerun setup.' }
}
& $MeshPython -m connector.providers
if ($LASTEXITCODE -ne 0) { throw 'Provider discovery failed.' }
if ($WorkerOnly) { Write-Host 'Connector ready. Run .\worker.ps1.' }
else { Write-Host 'Setup complete. Run .\start.ps1.' }
