# TRINETRA Graceful Shutdown Script (PowerShell 5.1 Compatible)
$ErrorActionPreference = "Continue"
$RepoRoot = $PSScriptRoot
Set-Location $RepoRoot

$LogDir = Join-Path $RepoRoot "artifacts\runtime_logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
$ShutdownLog = Join-Path $LogDir "trinetra_shutdown.log"
$PidFile = Join-Path $LogDir "trinetra_pids.json"

function Write-ShutLog {
    param([string]$Message, [string]$Level = "INFO")
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $line = "[$ts] [$Level] $Message"
    Add-Content -Path $ShutdownLog -Value $line -Encoding UTF8
    if ($Level -eq "WARN") { Write-Host $line -ForegroundColor Yellow }
    elseif ($Level -eq "OK") { Write-Host $line -ForegroundColor Green }
    else { Write-Host $line -ForegroundColor Cyan }
}

if (-not (Test-Path $PidFile)) {
    Write-ShutLog "No tracked TRINETRA PID file found ($PidFile). Zero processes terminated." "WARN"
    exit 0
}

$State = Get-Content $PidFile -Encoding UTF8 -Raw | ConvertFrom-Json
$BindHost = if ($State.bind_host) { $State.bind_host } else { "127.0.0.1" }
$ApiPort = if ($State.api_port) { [int]$State.api_port } else { 8000 }

Write-ShutLog "Initiating graceful shutdown for TRINETRA (backend PID $($State.backend_pid), frontend PID $($State.frontend_pid))..."

# 1. Request clean replay worker stop before process termination
try {
    $stopRes = Invoke-RestMethod -UseBasicParsing -Method Post -Uri "http://${BindHost}:${ApiPort}/api/v1/monitor/stop" -TimeoutSec 3 -ErrorAction Stop
    Write-ShutLog "Graceful replay stop acknowledged: $($stopRes.status)" "OK"
} catch {
    Write-ShutLog "Replay stop endpoint skipped or already stopped." "INFO"
}

# 2. Collect descendant PIDs strictly rooted at tracked TRINETRA PIDs (never kill unrelated OS processes)
$AllProcs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue
function Get-ChildTree {
    param([int]$RootPid)
    $list = @()
    $children = $AllProcs | Where-Object { $_.ParentProcessId -eq $RootPid }
    foreach ($c in $children) {
        $list += Get-ChildTree -RootPid ([int]$c.ProcessId)
        $list += [int]$c.ProcessId
    }
    return $list
}

$TargetPids = @()
foreach ($rootId in @($State.frontend_pid, $State.backend_pid)) {
    if ($rootId) {
        $TargetPids += Get-ChildTree -RootPid ([int]$rootId)
        $TargetPids += [int]$rootId
    }
}
$TargetPids = $TargetPids | Select-Object -Unique

foreach ($targetId in $TargetPids) {
    $procObj = Get-Process -Id $targetId -ErrorAction SilentlyContinue
    if ($procObj) {
        Write-ShutLog "Stopping TRINETRA-owned process $($procObj.ProcessName) (PID $targetId)..."
        Stop-Process -Id $targetId -Force -ErrorAction SilentlyContinue
    }
}

# 3. Wait cleanly for exit confirmation
foreach ($targetId in $TargetPids) {
    for ($w = 0; $w -lt 20; $w++) {
        if (-not (Get-Process -Id $targetId -ErrorAction SilentlyContinue)) { break }
        Start-Sleep -Milliseconds 250
    }
}

# 4. Verify persistent SQLite DB integrity & record any in-flight incidents after shutdown
$PythonExe = (Join-Path $RepoRoot ".venv\Scripts\python.exe")
if (-not (Test-Path $PythonExe)) {
    $cmdPy = Get-Command python -ErrorAction SilentlyContinue
    $PythonExe = if ($cmdPy) { $cmdPy.Source } else { $null }
}
if ($PythonExe) {
    $env:TRINETRA_CHECK_ROOT = $RepoRoot
    $postOut = @'
import os, sys
from pathlib import Path
root = Path(os.environ['TRINETRA_CHECK_ROOT'])
sys.path.insert(0, str(root / 'src'))
from shield_rca.cyberheal_db import CyberHealDatabase
db = CyberHealDatabase(root / 'artifacts' / 'incidents' / 'cyberheal.db')
chain = db.verify_audit_chain()
in_flight = db.query_all("SELECT id, status FROM incidents WHERE status IN ('INVESTIGATING','DIAGNOSED','RESPONSE_PLANNED','GUARDIAN_REVIEW','SIMULATION_RUNNING','REMEDIATING','VERIFYING','ROLLBACK_PENDING');")
print('AUDIT_VALID=' + str(chain['chain_valid']) + ' TOTAL_EVENTS=' + str(chain['total_events']) + ' INCOMPLETE_IN_FLIGHT=' + str(len(in_flight)))
'@ | & $PythonExe -
    Write-ShutLog "Post-shutdown database & audit check: $postOut" "OK"
}

Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue
Write-ShutLog "TRINETRA shutdown complete; persistent records preserved." "OK"
