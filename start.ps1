param([string]$BindHost, [int]$Port = 0, [switch]$NoBrowser)
$explicitHost = [bool]$BindHost
$explicitPort = $Port -ne 0
. "$PSScriptRoot\scripts\common.ps1"
Set-Location -LiteralPath $MeshRoot
if (-not (Test-Path -LiteralPath $MeshPython)) { throw 'Run .\setup.ps1 first.' }
if (-not $BindHost) { $BindHost = Get-MeshSetting 'AGENTMESH_HOST' '127.0.0.1' }
if (-not $Port) { $Port = [int](Get-MeshSetting 'AGENTMESH_PORT' '8000') }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Use a port from 1 to 65535.' }
if (-not (Test-Path -LiteralPath 'frontend\dist\index.html')) { throw 'The dashboard is not built. Run setup first.' }

function Show-Mesh([string]$Url) {
    $health = Invoke-RestMethod -Uri "$Url/health" -TimeoutSec 3
    $page = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
    if ($health.status -ne 'ok' -or $page.StatusCode -ne 200 -or $page.Content -notmatch 'id="root"') {
        throw 'The server or dashboard failed its readiness check.'
    }
    Write-Host "AgentMesh is ready at $Url"
    if (-not $NoBrowser) { Start-Process $Url }
}
$state = Get-MeshState
if (Confirm-MeshOwner $state) {
    $current = [uri]$state.url
    if (($explicitHost -and $current.Host -ne $BindHost) -or ($explicitPort -and $current.Port -ne $Port)) {
        throw 'AgentMesh is already running at a different address. Run .\stop.ps1 before changing its bind address.'
    }
    Show-Mesh $state.url
    return
}
$address = [ipaddress]::Parse($BindHost)
$bytes = $address.GetAddressBytes()
if ($bytes.Length -ne 4 -or -not ([ipaddress]::IsLoopback($address) -or $bytes[0] -eq 10 -or
    ($bytes[0] -eq 192 -and $bytes[1] -eq 168) -or ($bytes[0] -eq 172 -and $bytes[1] -ge 16 -and $bytes[1] -le 31))) {
    throw 'Use a loopback or private LAN IPv4 address.'
}
$desired = $Port
$existingUrl = "http://${BindHost}:$Port"
if (Get-MeshInstance $existingUrl) {
    Write-Host 'Reusing an existing AgentMesh server. This launcher does not own it.'
    Show-Mesh $existingUrl
    return
}
while (-not (Test-MeshPort $address $Port)) {
    if ($Port -ge 65535 -or $Port -ge ($desired + 25)) { throw 'No available port. Run start.ps1 with a different -Port.' }
    $Port++
}
if ($Port -ne $desired) { Write-Host "Port $desired is busy. Using $Port." }
[void](New-Item -ItemType Directory -Force -Path $MeshRuntime)
$instance = [guid]::NewGuid().ToString()
$stopFile = Join-Path $MeshRuntime ("stop-" + $instance)
$stdout = Join-Path $MeshRuntime 'server.stdout.log'
$stderr = Join-Path $MeshRuntime 'server.stderr.log'
$process = Start-Process -FilePath $MeshPython -ArgumentList @(
    '-m','server','--host',$BindHost,'--port',"$Port",'--instance',$instance,
    '--stop-file',('"' + $stopFile + '"')
) -WorkingDirectory $MeshRoot -RedirectStandardOutput $stdout -RedirectStandardError $stderr -WindowStyle Hidden -PassThru
$url = "http://${BindHost}:$Port"
$deadline = [datetime]::UtcNow.AddSeconds(15)
do {
    $active = Get-MeshInstance $url
    if ($active -and $active.instance -eq $instance) {
        @{url=$url; instance=$instance; pid=$active.pid} | ConvertTo-Json | Set-Content -LiteralPath $MeshState -Encoding UTF8
        Show-Mesh $url
        return
    }
    $process.Refresh()
    if ($process.HasExited) { break }
    Start-Sleep -Milliseconds 300
} while ([datetime]::UtcNow -lt $deadline)
throw "AgentMesh did not reach readiness. Inspect $stderr."
