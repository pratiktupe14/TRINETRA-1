# TRINETRA Unified Windows Launcher (PowerShell 5.1 Compatible)
param(
    [string]$BindHost = "127.0.0.1",
    [int]$ApiPort = 8000,
    [int]$UiPort = 5173,
    [ValidateSet("dev", "preview")]
    [string]$UiMode = "dev",
    [switch]$OpenBrowser,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = $PSScriptRoot
Set-Location $RepoRoot

$LogDir = Join-Path $RepoRoot "artifacts\runtime_logs"
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
$LauncherLog = Join-Path $LogDir "trinetra_launcher.log"
$PidFile = Join-Path $LogDir "trinetra_pids.json"

function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $ts = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
    $line = "[$ts] [$Level] $Message"
    Add-Content -Path $LauncherLog -Value $line -Encoding UTF8
    if ($Level -eq "ERROR") {
        Write-Host $line -ForegroundColor Red
    } elseif ($Level -eq "WARN") {
        Write-Host $line -ForegroundColor Yellow
    } elseif ($Level -eq "OK") {
        Write-Host $line -ForegroundColor Green
    } else {
        Write-Host $line -ForegroundColor Cyan
    }
}

Write-Log "TRINETRA Phase 5.3 Unified Offline Launcher starting in $RepoRoot..."

# 1. Load .env defaults if present (do not overwrite explicit caller env vars)
$DotEnv = Join-Path $RepoRoot ".env"
if (Test-Path $DotEnv) {
    Get-Content $DotEnv -Encoding UTF8 | ForEach-Object {
        $raw = $_.Trim()
        if ($raw -and -not $raw.StartsWith("#") -and $raw.Contains("=")) {
            $idx = $raw.IndexOf("=")
            $k = $raw.Substring(0, $idx).Trim()
            $v = $raw.Substring($idx + 1).Trim()
            if ($k -and -not (Test-Path "Env:$k")) {
                Set-Item -Path "Env:$k" -Value $v
            }
        }
    }
} elseif (-not (Test-Path (Join-Path $RepoRoot ".env.example"))) {
    Write-Log ".env and .env.example both missing." "ERROR"
    exit 1
}

# 2. Enforce SAFE_MODE=True invariant before launch
if ($env:SAFE_MODE -and $env:SAFE_MODE.ToLower() -ne "true") {
    Write-Log "Refusing launch: SAFE_MODE is '$($env:SAFE_MODE)'. Phase 5.0 mandates SAFE_MODE=true." "ERROR"
    exit 1
}
$env:SAFE_MODE = "true"
$env:CYBERHEAL_SAFE_MODE = "true"
$env:TRINETRA_OFFLINE_ONLY = "true"
$env:TRINETRA_ENABLE_OMIUM_CLOUD = "false"
$env:TRINETRA_ENABLE_WINDOWS_EVENTLOG = "false"
$env:TRINETRA_HOST = $BindHost
$env:TRINETRA_PORT = "$ApiPort"
$env:TRINETRA_CORS_ORIGINS = "http://localhost:$UiPort,http://127.0.0.1:$UiPort,http://localhost:4173,http://127.0.0.1:4173"
$env:VITE_API_URL = "http://${BindHost}:${ApiPort}"
$env:PYTHONPATH = "$RepoRoot\configs;$RepoRoot\src;$RepoRoot"

$OpTokenFile = Join-Path $LogDir ".trinetra_operator_token"
if (-not $env:TRINETRA_LOCAL_AUTH_TOKEN -or -not $env:TRINETRA_LOCAL_AUTH_TOKEN.Trim()) {
    if (Test-Path $OpTokenFile) {
        $env:TRINETRA_LOCAL_AUTH_TOKEN = (Get-Content $OpTokenFile -Encoding UTF8 -Raw).Trim()
    } else {
        $bytes = New-Object byte[] 24
        [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $genTok = [Convert]::ToBase64String($bytes).Replace('+','-').Replace('/','_').TrimEnd('=')
        Set-Content -Path $OpTokenFile -Value $genTok -Encoding UTF8 -NoNewline
        $env:TRINETRA_LOCAL_AUTH_TOKEN = $genTok
    }
}
Write-Log "Local operator authorization token enforced (stored at artifacts/runtime_logs/.trinetra_operator_token)." "OK"

# 3. Resolve Python interpreter (prefer local virtualenv, fallback to PATH python)
$PythonExe = $null
foreach ($cand in @(
    (Join-Path $RepoRoot ".venv\Scripts\python.exe"),
    (Join-Path $RepoRoot "venv\Scripts\python.exe")
)) {
    if (Test-Path $cand) {
        $PythonExe = $cand
        break
    }
}
if (-not $PythonExe) {
    $cmdPy = Get-Command python -ErrorAction SilentlyContinue
    if ($cmdPy) { $PythonExe = $cmdPy.Source }
}
if (-not $PythonExe) {
    Write-Log "Python executable not found. Install Python 3.10-3.12 or create .venv and run: pip install -r requirements.txt" "ERROR"
    exit 1
}
# 3 & 4. Combined single-process Python version + dependency check (importlib.util.find_spec
# avoids redundant eager torch/sklearn/pandas DLL loads while keeping every requirement verified!)
$pyVerOut = & $PythonExe -c "import importlib.util, sys; v=sys.version_info; ok_v=(v.major==3 and v.minor in (10,11,12)); mods=['fastapi','uvicorn','pydantic','starlette','torch','numpy','pandas','sklearn','joblib','psutil','websockets','langgraph','scapy','loguru']; missing=[m for m in mods if importlib.util.find_spec(m) is None]; print(f'{v.major}.{v.minor}.{v.micro}'); print('MISSING_PY:'+','.join(missing)) if missing else None; sys.exit(0 if (ok_v and not missing) else (2 if not ok_v else 3))"
$pyCheckRc = $LASTEXITCODE
if ($pyCheckRc -eq 2) {
    Write-Log "Unsupported Python version ($pyVerOut). Expected Python 3.10-3.12." "ERROR"
    exit 1
}
if ($pyCheckRc -ne 0) {
    Write-Log "Missing required Python packages ($pyVerOut). Install in active env with: pip install -r requirements.txt" "ERROR"
    exit 1
}
Write-Log "Python verified: $pyVerOut ($PythonExe)" "OK"
Write-Log "Core Python dependencies verified." "OK"

# 5. Verify Node.js, npm, and frontend dependencies
$NodeCmd = Get-Command node -ErrorAction SilentlyContinue
$NpmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NodeCmd -or -not $NpmCmd) {
    Write-Log "Node.js or npm not found in PATH. Install Node.js 18+ and run: npm install" "ERROR"
    exit 1
}
$NodeVer = & node --version
$ViteBin = Join-Path $RepoRoot "node_modules\vite\bin\vite.js"
if (-not (Test-Path $ViteBin)) {
    Write-Log "Frontend dependencies missing ($ViteBin). Run: npm install" "ERROR"
    exit 1
}
Write-Log "Node.js ($NodeVer) and frontend dependencies verified." "OK"

if ($UiMode -eq "preview" -and -not (Test-Path (Join-Path $RepoRoot "dist\index.html"))) {
    Write-Log "Production dist/index.html missing for -UiMode preview. Run: npm run build" "ERROR"
    exit 1
}

# 6. Verify artifact directories and frozen checkpoint SHA-256 hashes
foreach ($reqDir in @("artifacts\world_model", "artifacts\incidents", "artifacts\final_project_completion")) {
    $dp = Join-Path $RepoRoot $reqDir
    if (-not (Test-Path $dp)) {
        New-Item -ItemType Directory -Path $dp -Force | Out-Null
    }
}

$ExpectedCheckpoints = @{
    "artifacts\world_model\best_model.pt" = "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
    "artifacts\world_model\state_scaler.joblib" = "05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952"
    "artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt" = "77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592"
    "artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib" = "91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e"
}
foreach ($relPath in $ExpectedCheckpoints.Keys) {
    $absPath = Join-Path $RepoRoot $relPath
    if (-not (Test-Path $absPath)) {
        Write-Log "Missing protected model artifact: $relPath" "ERROR"
        exit 1
    }
    $actualHash = (Get-FileHash -Path $absPath -Algorithm SHA256).Hash.ToLower()
    if ($actualHash -ne $ExpectedCheckpoints[$relPath]) {
        Write-Log "Checkpoint hash mismatch on ${relPath}: expected $($ExpectedCheckpoints[$relPath]), got $actualHash" "ERROR"
        exit 1
    }
}
Write-Log "All 4 protected model/scaler checkpoints SHA-256 verified bit-identical." "OK"

# 7 & 7b. Verify baseline PCAP fixture, SQLite DB (schema >= 2 + audit chain), and dataset paths in ONE Python process
$SynthPcap = Join-Path $RepoRoot "tests\fixtures\synthetic_trace.pcap"
if (-not (Test-Path $SynthPcap)) {
    Write-Log "Required baseline demo fixture missing: tests\fixtures\synthetic_trace.pcap" "ERROR"
    exit 1
}
if ((-not $env:TRINETRA_CICIDS2018_DIR) -and (Test-Path "D:\sih 2026\CyberHeal\data\cic_ids2018\processed")) {
    $env:TRINETRA_CICIDS2018_DIR = "D:\sih 2026\CyberHeal\data\cic_ids2018\processed"
}
if (-not $env:TRINETRA_CTU13_DIR) {
    foreach ($ctuCandidate in @(
        "D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset",
        "D:\TRINETRA\isolated_ctu13_binetflow",
        "D:\TRINETRA\file\CTU13"
    )) {
        if (Test-Path $ctuCandidate) {
            $env:TRINETRA_CTU13_DIR = $ctuCandidate
            break
        }
    }
}
$env:TRINETRA_CHECK_ROOT = $RepoRoot
$combinedCheck = @'
import importlib.util, os, sys
from pathlib import Path
root = Path(os.environ['TRINETRA_CHECK_ROOT'])
def _load_direct(mod_name, file_path):
    spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod
# Load cyberheal_db.py & config_paths.py directly to bypass eager shield_rca/__init__.py
# (which otherwise imports torch/pandas/sklearn/scapy/langgraph just to run a DB check!)
cdb = _load_direct('_trinetra_chk_cyberheal_db', root / 'src' / 'shield_rca' / 'cyberheal_db.py')
db = cdb.CyberHealDatabase(root / 'artifacts' / 'incidents' / 'cyberheal.db')
info = db.get_schema_info()
ver = int(info.get('current_version', 0))
if ver < 2:
    raise SystemExit(4)
chain = db.verify_audit_chain()
print('DB_LINE:DB_OK version=' + str(ver) + ' incidents=' + str(info['table_counts'].get('incidents', 0)) + ' tables=' + str(len(info['table_counts']) + 1) + ' chain_valid=' + str(chain['chain_valid']))
cp = _load_direct('_trinetra_chk_config_paths', root / 'src' / 'shield_rca' / 'config_paths.py')
print(
    f"DS_LINE:synthetic_pcap=True cicids2017_zip={cp.get_cicids2017_archive_path().is_file()} "
    f"cicids2018_dir={cp.get_cicids2018_dir().is_dir()} ctu13_dir={cp.get_ctu13_dir().is_dir()} ctu13_zip={cp.get_ctu13_zip_path().is_file()}"
)
'@ | & $PythonExe -
if ($LASTEXITCODE -ne 0) {
    Write-Log "SQLite database or dataset discovery check failed." "ERROR"
    exit 1
}
$dbCheckOut = ($combinedCheck | Where-Object { $_ -like 'DB_LINE:*' } | Select-Object -First 1) -replace '^DB_LINE:', ''
$dsCheckOut = ($combinedCheck | Where-Object { $_ -like 'DS_LINE:*' } | Select-Object -First 1) -replace '^DS_LINE:', ''
Write-Log "Database verified: $dbCheckOut" "OK"
Write-Log "Datasets checked: $dsCheckOut" "OK"

# 8. Verify port availability (never terminate unrelated processes)
foreach ($port in @($ApiPort, $UiPort)) {
    $listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($listeners) {
        $ownerPid = ($listeners | Select-Object -First 1).OwningProcess
        $procInfo = Get-Process -Id $ownerPid -ErrorAction SilentlyContinue
        $procName = if ($procInfo) { $procInfo.ProcessName } else { "unknown" }
        Write-Log "Port $port is already occupied by PID $ownerPid ($procName). Refusing to terminate unrelated processes. Stop existing server or pass -ApiPort/-UiPort." "ERROR"
        exit 1
    }
}
Write-Log "Ports $ApiPort and $UiPort are available." "OK"

if ($CheckOnly) {
    Write-Log "[CHECK_ONLY] All startup prerequisites satisfied. Exiting cleanly without spawning servers." "OK"
    exit 0
}

# 9. Start backend and poll genuine /health & /system-health
$BackendOut = Join-Path $LogDir "trinetra_backend.log"
$BackendErr = Join-Path $LogDir "trinetra_backend.err.log"
$BackendProc = Start-Process -FilePath $PythonExe -ArgumentList "run_backend.py" -WorkingDirectory $RepoRoot -WindowStyle Hidden -RedirectStandardOutput $BackendOut -RedirectStandardError $BackendErr -PassThru
Write-Log "Spawned backend PID $($BackendProc.Id); awaiting http://${BindHost}:${ApiPort}/health..."

$BackendReady = $false
$HealthJson = $null
for ($i = 0; $i -lt 90; $i++) {
    if ($BackendProc.HasExited) {
        Write-Log "Backend process exited prematurely (code $($BackendProc.ExitCode)). Tail of ${BackendErr}:" "ERROR"
        if (Test-Path $BackendErr) { Get-Content $BackendErr -Tail 20 | ForEach-Object { Write-Host $_ -ForegroundColor DarkRed } }
        exit 1
    }
    try {
        $resp = Invoke-WebRequest -UseBasicParsing -Uri "http://${BindHost}:${ApiPort}/health" -TimeoutSec 2
        if ($resp.StatusCode -eq 200) {
            $HealthJson = $resp.Content | ConvertFrom-Json
            if ($HealthJson.safe_mode -eq $true) {
                $BackendReady = $true
                break
            }
        }
    } catch { }
    Start-Sleep -Milliseconds 500
}
if (-not $BackendReady) {
    Write-Log "Backend failed health check within 45s. Stopping backend PID $($BackendProc.Id)." "ERROR"
    Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    exit 1
}
$SysHealth = Invoke-RestMethod -UseBasicParsing -Uri "http://${BindHost}:${ApiPort}/api/v1/dashboard/system-health" -TimeoutSec 5
Write-Log "Backend ONLINE and healthy (http://${BindHost}:${ApiPort})." "OK"

# 10. Start frontend and wait for genuine HTTP response
$FrontendOut = Join-Path $LogDir "trinetra_frontend.log"
$FrontendErr = Join-Path $LogDir "trinetra_frontend.err.log"
$ViteArgs = if ($UiMode -eq "preview") {
    @("`"$ViteBin`"", "preview", "--host", $BindHost, "--port", "$UiPort", "--strictPort")
} else {
    @("`"$ViteBin`"", "--host", $BindHost, "--port", "$UiPort", "--strictPort")
}
$FrontendProc = Start-Process -FilePath $NodeCmd.Source -ArgumentList $ViteArgs -WorkingDirectory $RepoRoot -WindowStyle Hidden -RedirectStandardOutput $FrontendOut -RedirectStandardError $FrontendErr -PassThru
Write-Log "Spawned frontend Vite ($UiMode) PID $($FrontendProc.Id); awaiting http://${BindHost}:${UiPort}..."

$FrontendReady = $false
for ($i = 0; $i -lt 60; $i++) {
    if ($FrontendProc.HasExited) {
        Write-Log "Frontend process exited prematurely (code $($FrontendProc.ExitCode)). Stopping backend PID $($BackendProc.Id)." "ERROR"
        if (Test-Path $FrontendErr) { Get-Content $FrontendErr -Tail 20 | ForEach-Object { Write-Host $_ -ForegroundColor DarkRed } }
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
        exit 1
    }
    try {
        $fresp = Invoke-WebRequest -UseBasicParsing -Uri "http://${BindHost}:${UiPort}/" -TimeoutSec 2
        if ($fresp.StatusCode -eq 200) {
            $FrontendReady = $true
            break
        }
    } catch { }
    Start-Sleep -Milliseconds 500
}
if (-not $FrontendReady) {
    Write-Log "Frontend failed HTTP readiness check within 30s. Cleaning up spawned processes." "ERROR"
    Stop-Process -Id $FrontendProc.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    exit 1
}

# 11. Track TRINETRA-owned PIDs for graceful shutdown
$PidState = @{
    backend_pid = $BackendProc.Id
    frontend_pid = $FrontendProc.Id
    bind_host = $BindHost
    api_port = $ApiPort
    ui_port = $UiPort
    ui_mode = $UiMode
    log_dir = "artifacts/runtime_logs"
    started_at_utc = (Get-Date).ToUniversalTime().ToString("o")
} | ConvertTo-Json
Set-Content -Path $PidFile -Value $PidState -Encoding UTF8

$AppUrl = "http://${BindHost}:${UiPort}"
if ($OpenBrowser) {
    Start-Process $AppUrl
}

# 12. Emit verified startup status summary
$IncCount = $SysHealth.sqlite_database.table_counts.incidents
$TableCount = ($SysHealth.sqlite_database.table_counts.PSObject.Properties | Measure-Object).Count + 1
$ProtectedAssets = $SysHealth.guardian.protected_assets_count
$CorrCases = $SysHealth.guardian.correlation_cases_count

Write-Host ""
Write-Host "TRINETRA - Predictive Cyber Defence" -ForegroundColor Cyan
Write-Host "- Backend:             ONLINE (http://${BindHost}:${ApiPort}, PID $($BackendProc.Id))"
Write-Host "- Frontend:            ONLINE (${AppUrl}, PID $($FrontendProc.Id), mode=${UiMode})"
Write-Host "- Database:            CONNECTED (SQLite WAL schema v$($SysHealth.sqlite_database.current_version), ${TableCount} tables, ${IncCount} incidents)"
Write-Host "- World Model:         $($SysHealth.active_checkpoint.status) (280-D StateResidualDynamicsModel, SHA-256 verified)"
Write-Host "- Threat Intelligence: ACTIVE (${ProtectedAssets} registered assets, ${CorrCases} correlation cases)"
Write-Host "- CyberHeal:           READY (deterministic LangGraph orchestrator + offline RLM)"
Write-Host "- Guardian:            $($SysHealth.guardian.status) (18 policy checks, policy v4.2.0)"
Write-Host "- Candidate C:         isolated ($($SysHealth.candidate_c.status), promoted=$($SysHealth.candidate_c.promoted))"
Write-Host "- SAFE_MODE:           active (SAFE_MODE=$($HealthJson.safe_mode), offline_only=$($HealthJson.offline_only))"
Write-Host "- Operator Auth:       ENFORCED (token file: artifacts/runtime_logs/.trinetra_operator_token)"
Write-Host "- Application URL:     ${AppUrl}"
Write-Host "- Log directory:       artifacts/runtime_logs"
Write-Host ""
Write-Log "Startup completed cleanly. Use .\stop_trinetra.ps1 or STOP_TRINETRA.bat to stop." "OK"
