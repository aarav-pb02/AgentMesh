$ErrorActionPreference = 'Stop'
$MeshRoot = Split-Path -Parent $PSScriptRoot
$MeshPython = Join-Path $MeshRoot '.venv\Scripts\python.exe'
$MeshRuntime = Join-Path $MeshRoot '.agentmesh'
$MeshState = Join-Path $MeshRuntime 'server.json'

function Get-MeshSetting([string]$Name, [string]$Default) {
    $value = [Environment]::GetEnvironmentVariable($Name)
    if ($value) { return $value }
    $file = Join-Path $MeshRoot '.env'
    if (Test-Path -LiteralPath $file) {
        $entry = Select-String -LiteralPath $file -Pattern ('^\s*'+[regex]::Escape($Name)+'\s*=\s*(.+?)\s*$') |
            Select-Object -First 1
        if ($entry) { return $entry.Matches[0].Groups[1].Value.Trim('"', "'") }
    }
    return $Default
}

function Get-MeshInstance([string]$Url) {
    try {
        $result = Invoke-RestMethod -Uri "$Url/api/v1/instance" -TimeoutSec 2
        if ($result.service -eq 'agentmesh' -and $result.pid -gt 0 -and ($result.instance -as [guid])) {
            return $result
        }
    } catch { }
}

function Get-MeshState {
    if (Test-Path -LiteralPath $MeshState) {
        try { return Get-Content -Raw -LiteralPath $MeshState | ConvertFrom-Json } catch { }
    }
}

function Confirm-MeshOwner($State) {
    if (-not $State) { return $false }
    $active = Get-MeshInstance $State.url
    return [bool]($active -and $active.instance -eq $State.instance -and $active.pid -eq $State.pid)
}

function Test-MeshPort([ipaddress]$Address, [int]$Port) {
    $listener = [System.Net.Sockets.TcpListener]::new($Address, $Port)
    try { $listener.Start(); return $true } catch { return $false } finally { $listener.Stop() }
}
