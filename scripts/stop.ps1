param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Split-Path -Parent $PSScriptRoot)).Path
$sessionPath = Join-Path $root 'data\runtime\launcher-session.json'
if (-not (Test-Path -LiteralPath $sessionPath -PathType Leaf)) {
    Write-Host 'No EcoHome launcher session exists; nothing was stopped.'
    return
}
$session = Get-Content -LiteralPath $sessionPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($session.schema_version -ne 1 -or $session.project_root -ne $root -or @($session.processes).Count -ne 4) {
    throw 'Invalid EcoHome launcher session; no process was stopped.'
}
$roles = @($session.processes | ForEach-Object { $_.role })
if (@($roles | Sort-Object -Unique).Count -ne 4 -or
    @($roles | Where-Object { $_ -notin @('backend-launcher','frontend-launcher','backend-listener','frontend-listener') }).Count -gt 0) {
    throw 'Invalid EcoHome launcher process roles; no process was stopped.'
}
$stopped = @()
foreach ($entry in @($session.processes | Sort-Object { if ($_.role -like '*listener') { 0 } else { 1 } })) {
    $id = [int]$entry.identity.pid
    $expected = [long]$entry.identity.created_utc_ticks
    if ($id -le 0 -or $expected -le 0) { throw 'Invalid EcoHome process identity.' }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $id" -ErrorAction SilentlyContinue
    if ($null -eq $process -or $process.CreationDate.ToUniversalTime().Ticks -ne $expected) { continue }
    if ($entry.role -eq 'backend-launcher' -and $process.CommandLine -notlike "*$root\backend*") { continue }
    if ($entry.role -eq 'frontend-launcher' -and $process.CommandLine -notmatch 'npm\.cmd.*run dev') { continue }
    if ($entry.role -eq 'backend-listener' -and $process.CommandLine -notlike "*$root\backend*") { continue }
    if ($entry.role -eq 'frontend-listener' -and $process.CommandLine -notlike "*$root\frontend*") { continue }
    Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
    $stopped += $id
}
Remove-Item -LiteralPath $sessionPath -Force
Write-Host "Stopped EcoHome launcher session (verified PIDs: $(@($stopped | Sort-Object -Unique) -join ', '))."
