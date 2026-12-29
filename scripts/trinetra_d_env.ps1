# Project-scoped D: cache & temp configuration for TRINETRA v3.0 research (Phase 9.9A).
# Does NOT modify global/system Windows environment variables.
# Usage (dot-source inside a research shell only):
#   . .\scripts\trinetra_d_env.ps1

$dirs = @(
    "D:\TRINETRA\tmp\pip_cache",
    "D:\TRINETRA\tmp\npm_cache",
    "D:\TRINETRA\tmp\torch_cache",
    "D:\TRINETRA\tmp\model_cache",
    "D:\TRINETRA\tmp\research_temp",
    "D:\TRINETRA\research\v3\phase9_9"
)
foreach ($d in $dirs) {
    if (-not (Test-Path $d)) {
        New-Item -ItemType Directory -Force -Path $d | Out-Null
    }
}

$env:PIP_CACHE_DIR = "D:\TRINETRA\tmp\pip_cache"
$env:npm_config_cache = "D:\TRINETRA\tmp\npm_cache"
$env:TORCH_HOME = "D:\TRINETRA\tmp\torch_cache"
$env:HF_HOME = "D:\TRINETRA\tmp\model_cache\huggingface"
$env:TEMP = "D:\TRINETRA\tmp\research_temp"
$env:TMP = "D:\TRINETRA\tmp\research_temp"
$env:TRINETRA_RESEARCH_V3_ROOT = "D:\TRINETRA\research\v3\phase9_9"
$env:PYTHONNOUSERSITE = "1"
Write-Host "[TRINETRA] Project-scoped D: caches configured for this shell session only." -ForegroundColor Green
