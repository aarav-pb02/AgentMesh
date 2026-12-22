. "$PSScriptRoot\scripts\common.ps1"
Set-Location -LiteralPath $MeshRoot
$state = Get-MeshState
if (Confirm-MeshOwner $state) { $url = $state.url }
else { $url = 'http://' + (Get-MeshSetting 'AGENTMESH_HOST' '127.0.0.1') + ':' + (Get-MeshSetting 'AGENTMESH_PORT' '8000') }
$active = Get-MeshInstance $url
if ($active) {
    Write-Host "Running at $url, PID $($active.pid)"
    $health = Invoke-RestMethod -Uri "$url/health" -TimeoutSec 3
    $page = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 4
    Write-Host "Backend: $($health.status). Dashboard HTTP: $($page.StatusCode)."
} else { Write-Host 'No AgentMesh server responded. Run .\start.ps1.' }
if (Test-Path -LiteralPath $MeshPython) { & $MeshPython -m connector.providers }
