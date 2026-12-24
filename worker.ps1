param([string]$Server, [guid]$Project, [string]$Config = '.agentmesh/device.json', [string]$Repository,
      [string]$Credentials, [switch]$Check)
. "$PSScriptRoot\scripts\common.ps1"
Set-Location -LiteralPath $MeshRoot
if (-not (Test-Path -LiteralPath $MeshPython)) { & "$MeshRoot\setup.ps1" -WorkerOnly }
if (-not (Test-Path -LiteralPath $Config)) {
    & $MeshPython -m connector --init $Config
    Write-Host "Edit $Config or download a configured profile from Connections. Then rerun worker.ps1."
    return
}
if (-not $Server) { $Server = Read-Host 'Host URL, such as http://192.168.1.23:8000' }
if ($Project -eq [guid]::Empty) { $Project = [guid](Read-Host 'Project ID shown in Connections') }
$params = @('-m','connector','--server',$Server,'--project',$Project.ToString(),'--config',$Config)
if ($Repository) { $params += @('--repository',$Repository) }
if ($Credentials) { $params += @('--credentials',$Credentials) }
if ($Check) { $params += '--check' }
& $MeshPython @params
