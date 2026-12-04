param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$runtime = Join-Path $root 'data\runtime'
$sessionPath = Join-Path $runtime 'launcher-session.json'
$python = Join-Path $root 'backend\.venv\Scripts\python.exe'
$npm = (Get-Command npm.cmd -ErrorAction Stop).Source
$started = @()

function Port-Owner([int]$port) {
    $owners = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique)
    return $owners
}
function Process-Record([int]$processId) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction SilentlyContinue
    if ($null -eq $process) { return $null }
    return @{ pid = $processId; created_utc_ticks = $process.CreationDate.ToUniversalTime().Ticks }
}
function Is-StartedDescendant([int]$processId) {
    $seen = @{}
    while ($processId -gt 0 -and -not $seen.ContainsKey($processId)) {
        $seen[$processId] = $true
        $current = Process-Record $processId
        if ($null -eq $current) { return $false }
        foreach ($record in $started) {
            if ($record.pid -eq $current.pid -and $record.created_utc_ticks -eq $current.created_utc_ticks) { return $true }
        }
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $processId" -ErrorAction SilentlyContinue
        $processId = [int]$process.ParentProcessId
    }
    return $false
}
function Wait-Http([string]$url, [int]$port, [int]$seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        if (@(Port-Owner $port).Count -gt 0) {
            try {
                $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 2
                if ($response.StatusCode -eq 200) { return }
            } catch { }
        }
        Start-Sleep -Milliseconds 400
    }
    throw "EcoHome did not become ready at $url within $seconds seconds."
}
function Stop-Started {
    foreach ($port in @(5173, 8000)) {
        foreach ($owner in @(Port-Owner $port)) {
            $process = Get-CimInstance Win32_Process -Filter "ProcessId = $owner" -ErrorAction SilentlyContinue
            if ($null -ne $process -and $process.CommandLine -like "*$root*" -and (Is-StartedDescendant $owner)) {
                Stop-Process -Id $owner -Force -ErrorAction SilentlyContinue
            }
        }
    }
    foreach ($record in $started) {
        $current = Process-Record $record.pid
        if ($null -ne $current -and $current.created_utc_ticks -eq $record.created_utc_ticks) {
            Stop-Process -Id $record.pid -Force -ErrorAction SilentlyContinue
        }
    }
}

if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { throw 'EcoHome backend virtual environment is missing.' }
if (-not (Test-Path -LiteralPath (Join-Path $root 'frontend\node_modules\vite') -PathType Container)) { throw 'EcoHome frontend dependencies are missing.' }
if (Test-Path -LiteralPath $sessionPath) { throw 'EcoHome launcher session already exists. Run scripts/stop.ps1 first.' }
foreach ($port in @(8000, 5173)) {
    $owners = @(Port-Owner $port)
    if ($owners.Count -gt 0) { throw "Port $port is occupied by PID(s) $($owners -join ', '); no process was started." }
}

New-Item -ItemType Directory -Path $runtime -Force | Out-Null
try {
    $backend = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','app.main:app','--host','localhost','--port','8000') `
        -WorkingDirectory (Join-Path $root 'backend') -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $runtime 'launcher-backend.out.log') `
        -RedirectStandardError (Join-Path $runtime 'launcher-backend.err.log')
    $backendIdentity = Process-Record $backend.Id
    if ($null -eq $backendIdentity) { throw 'Backend launcher exited before its identity could be recorded.' }
    $started += $backendIdentity
    Wait-Http 'http://localhost:8000/api/health' 8000 25

    $frontend = Start-Process -FilePath $npm -ArgumentList @('run','dev') `
        -WorkingDirectory (Join-Path $root 'frontend') -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $runtime 'launcher-frontend.out.log') `
        -RedirectStandardError (Join-Path $runtime 'launcher-frontend.err.log')
    $frontendIdentity = Process-Record $frontend.Id
    if ($null -eq $frontendIdentity) { throw 'Frontend launcher exited before its identity could be recorded.' }
    $started += $frontendIdentity
    Wait-Http 'http://localhost:5173/' 5173 25

    $backendPort = @(Port-Owner 8000)
    $frontendPort = @(Port-Owner 5173)
    if ($backendPort.Count -ne 1 -or $frontendPort.Count -ne 1) { throw 'Unexpected listener ownership.' }
    foreach ($pair in @(@($backendPort[0], 'backend'), @($frontendPort[0], 'frontend'))) {
        $listener = Get-CimInstance Win32_Process -Filter "ProcessId = $($pair[0])" -ErrorAction SilentlyContinue
        if ($null -eq $listener -or $listener.CommandLine -notlike "*$root\$($pair[1])*") {
            throw 'Listener does not belong to this EcoHome workspace.'
        }
        if (-not (Is-StartedDescendant $pair[0])) { throw 'Listener was not started by this launcher.' }
    }
    $session = @{
        schema_version = 1
        project_root = $root
        started_at_utc = (Get-Date).ToUniversalTime().ToString('o')
        processes = @(
            @{ role = 'backend-launcher'; identity = $started[0] },
            @{ role = 'frontend-launcher'; identity = $started[1] },
            @{ role = 'backend-listener'; identity = (Process-Record $backendPort[0]) },
            @{ role = 'frontend-listener'; identity = (Process-Record $frontendPort[0]) }
        )
    }
    $temp = Join-Path $runtime ('launcher-session-' + [guid]::NewGuid().ToString('N') + '.tmp')
    $session | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $temp -Encoding UTF8
    Move-Item -LiteralPath $temp -Destination $sessionPath
    Write-Host 'EcoHome started: http://localhost:5173 (frontend), http://localhost:8000 (API).'
    Write-Host 'Run .\scripts\stop.ps1 from the project root to stop only this launcher session.'
} catch {
    Stop-Started
    throw
}
