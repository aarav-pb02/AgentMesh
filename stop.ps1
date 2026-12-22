. "$PSScriptRoot\scripts\common.ps1"
$state = Get-MeshState
if (-not (Confirm-MeshOwner $state)) { Write-Host 'No matching launcher-owned AgentMesh server is running.'; return }
$id = ([guid]$state.instance).ToString()
$stop = Join-Path $MeshRuntime ("stop-" + $id)
[void](New-Item -ItemType File -Path $stop -Force)
$deadline = [datetime]::UtcNow.AddSeconds(12)
do {
    if (-not (Confirm-MeshOwner $state)) {
        Remove-Item -LiteralPath $stop -ErrorAction SilentlyContinue
        if ((Get-MeshState).instance -eq $id) {
            Remove-Item -LiteralPath $MeshState -ErrorAction SilentlyContinue
        }
        Write-Host 'AgentMesh stopped.'
        return
    }
    Start-Sleep -Milliseconds 350
} while ([datetime]::UtcNow -lt $deadline)
throw 'AgentMesh is still shutting down. Check .agentmesh/server.stderr.log.'
