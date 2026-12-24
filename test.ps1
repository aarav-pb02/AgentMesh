param([switch]$Browser, [string]$Channel, [string]$TestRoot)
. "$PSScriptRoot\scripts\common.ps1"
Set-Location -LiteralPath $MeshRoot
if (-not (Test-Path -LiteralPath $MeshPython)) { throw 'Run .\setup.ps1 first.' }
[void](New-Item -ItemType Directory -Force -Path $MeshRuntime)
if (-not $TestRoot) { $TestRoot = $MeshRuntime }
# Pytest clears its base directory. Always use a new child, never the supplied root.
$testBase = Join-Path $TestRoot ('t' + [guid]::NewGuid().ToString('N').Substring(0,8))
& $MeshPython -m pytest -q -p no:cacheprovider --basetemp $testBase -k 'not live_codex_cli and not live_provider_execution'
if ($LASTEXITCODE -ne 0) { throw 'Backend tests failed.' }
npm.cmd --prefix frontend test
if ($LASTEXITCODE -ne 0) { throw 'Frontend unit tests failed.' }
npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
if ($Browser) {
    $env:AGENTMESH_TEST_PYTHON = $MeshPython
    if ($Channel) { $env:AGENTMESH_BROWSER_CHANNEL = $Channel }
    npm.cmd --prefix frontend run test:browser
    if ($LASTEXITCODE -ne 0) { throw 'Browser tests failed.' }
}
