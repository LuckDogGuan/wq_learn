# Apply the 2026-12-01 route switch (route1 -> route6).
# Run in a normal (non-sandboxed) PowerShell 7 window:
#   pwsh -NoProfile -ExecutionPolicy Bypass -File .\APPLY_ROUTE6_SWITCH.ps1
$ErrorActionPreference = 'Stop'
$root = 'C:\Wq\WorldQuant Brain'
$stg  = Join-Path $root '_route6_staging'
$auto = 'C:\Users\31186\.codex\automations\worldquant-d1'

# 1. Back up the original cron file first.
$bak = Join-Path $auto 'automation.toml.bak-20261201'
if (-not (Test-Path -LiteralPath $bak)) {
    Copy-Item -LiteralPath (Join-Path $auto 'automation.toml') -Destination $bak
}

# 2. Copy the validated replacements into place.
Copy-Item -LiteralPath (Join-Path $stg 'goal\run_config.json') -Destination (Join-Path $root 'goal\run_config.json') -Force
Copy-Item -LiteralPath (Join-Path $stg 'goal\START_HERE.md') -Destination (Join-Path $root 'goal\START_HERE.md') -Force
Copy-Item -LiteralPath (Join-Path $stg 'docs\TRACKS_AND_LOGS_GUIDE.md') -Destination (Join-Path $root 'docs\TRACKS_AND_LOGS_GUIDE.md') -Force
$exp = Join-Path $root 'docs\整理与研究\records\experiments'
New-Item -ItemType Directory -Path $exp -Force | Out-Null
Copy-Item -LiteralPath (Join-Path $stg 'docs\整理与研究\records\experiments\ROUTE6_RUN_LOG.md') -Destination (Join-Path $exp 'ROUTE6_RUN_LOG.md') -Force
Copy-Item -LiteralPath (Join-Path $stg 'auto\automation.toml') -Destination (Join-Path $auto 'automation.toml') -Force

# 3. Validate.
python -c "import json;json.load(open(r'C:\Wq\WorldQuant Brain\goal\run_config.json',encoding='utf-8'))"
python -c "import tomllib;tomllib.load(open(r'C:\Users\31186\.codex\automations\worldquant-d1\automation.toml','rb'))"
Write-Host 'Route 6 switch applied and both validators passed.'