# Scheduled launcher for Route 7 (agy_os_autopilot_v1) via Windows Task Scheduler (agy.exe CLI ONLY)
param(
    [string]$SlotLabel = "manual",
    [switch]$ForceSprint,
    [ValidateSet("once", "continuous")]
    [string]$Mode = "continuous",
    [int]$MaxGenerations = 3,
    [int]$MaxTurns = 4,
    [double]$MaxHours = 2.5,
    [int]$TurnTimeout = 1500,
    [string]$DirectionFile = "",
    [switch]$PreflightOnly
)

$ErrorActionPreference = "Stop"
$RepoRoot = "c:\Wq\WorldQuant Brain"
$LogDir = Join-Path $RepoRoot "data\alphaforge_v4_runs"
$LockFile = Join-Path $LogDir "agy_autopilot_scheduler.lock"
$SchedLog = Join-Path $LogDir "scheduler.log"

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Write-SchedLog([string]$Msg) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -Path $SchedLog -Value "[$ts][$SlotLabel] $Msg" -Encoding UTF8
}

# Prevent overlapping scheduled runs if a prior window is still active
if (Test-Path $LockFile) {
    $ageMin = ((Get-Date) - (Get-Item $LockFile).LastWriteTime).TotalMinutes
    if ($ageMin -lt 150) {
        Write-SchedLog "SKIP: active lock exists (${ageMin}m old): $LockFile"
        exit 0
    }
    Write-SchedLog "STALE LOCK (${ageMin}m old); replacing lock."
}

Set-Content -Path $LockFile -Value "PID=$PID SLOT=$SlotLabel AT=$(Get-Date -Format o)" -Encoding UTF8

try {
    Set-Location $RepoRoot
    # Explicitly clear any Desktop App agent env vars; this wrapper runs strictly headless agy.exe
    Remove-Item Env:ANTIGRAVITY_AGENT -ErrorAction SilentlyContinue
    Remove-Item Env:ANTIGRAVITY_APP_DATA_DIR -ErrorAction SilentlyContinue

    $LastLog = Join-Path $LogDir "last_scheduled_${SlotLabel}.log"
    try {
        $JobStatus = & python scripts/ops/wq_os_ctl.py --ssh guangzhou status --summary --require-live 2>&1
        if ($LASTEXITCODE -ne 0) { throw ($JobStatus -join "`n") }
        $Progress = ($JobStatus -join "`n" | ConvertFrom-Json).progress
        Write-SchedLog "JOBOS: state=$($Progress.state) observed=$($Progress.observed_at_cst) dispatch_remaining=$($Progress.usage.dispatch_remaining) api_remaining=$($Progress.usage.api_remaining) official_activity=$($Progress.usage.official_activity) official_activity_at=$($Progress.usage.official_activity_observed_at_utc) final=$($Progress.daily_final.state)"
    } catch {
        $Blocked = "WAITING_JOBOS: $($_.Exception.Message)"
        Write-SchedLog $Blocked
        Set-Content -LiteralPath $LastLog -Value $Blocked -Encoding UTF8
        exit 2
    }
    if ($PreflightOnly) { exit 0 }

    $ArgsList = @(
        "scripts/ops/launch_agy_autopilot.py",
        "--mode", $Mode,
        "--max-generations", "$MaxGenerations",
        "--max-turns", "$MaxTurns",
        "--max-hours", "$MaxHours",
        "--turn-timeout", "$TurnTimeout",
        "--execute"
    )
    $DirShort = "launcher default"
    if ($DirectionFile -and (Test-Path $DirectionFile)) {
        $Direction = (Get-Content -LiteralPath $DirectionFile -Raw -Encoding UTF8).Trim()
        $ArgsList += @("--direction", $Direction)
        $DirShort = (($Direction -replace '\s+', ' ').Trim())
        if ($DirShort.Length -gt 120) { $DirShort = $DirShort.Substring(0, 117) + "..." }
    }
    if ($ForceSprint) {
        $ArgsList += "--force-sprint"
    }

    Write-SchedLog "START: mode=$Mode gens=$MaxGenerations turns=$MaxTurns hours=$MaxHours dir=$DirShort"
    Set-Content -Path $LastLog -Value "STATUS=RUNNING`nSTARTED_CST=$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')`nSLOT=$SlotLabel`nPID=$PID`nDIR=$DirShort" -Encoding UTF8
    $Output = & python @ArgsList 2>&1
    $ExitCode = $LASTEXITCODE
    $RawOut = ($Output | Out-String).Trim()
    Set-Content -Path $LastLog -Value $RawOut -Encoding UTF8
    $Tail = ($Output | Select-Object -Last 10) -join "`n"
    Write-SchedLog "DONE (exit=$ExitCode): $Tail"
    exit $ExitCode
} finally {
    Remove-Item -Path $LockFile -Force -ErrorAction SilentlyContinue
}
