# Scheduled launcher for Route 7 (agy_os_autopilot_v1) via Windows Task Scheduler (agy.exe CLI ONLY)
param(
    [string]$SlotLabel = "manual",
    [switch]$ForceSprint,
    [ValidateSet("once", "continuous")]
    [string]$Mode = "continuous",
    [int]$MaxGenerations = 3,
    [int]$MaxTurns = 4,
    [double]$MaxHours = 2.5,
    [string]$DirectionFile = ""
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

    $Direction = "全自主按「过线概率 × 最终倍率」决定方向（不询问用户）：核查广州 Job-OS 多地区混跑（GLB 慢区配 EUR/USA/GBR/IND/ASI 快区打满 4800 日额），仅筛选 RA/ATOM（绝不动 PPA）；按需自主查 forum_kb/cnhkmcp 论坛与华子哥 WDS；动态派发 dsh-flash/dsh-pro（必要时切本地 127.0.0.1:7863）；每 1-2 天最高优先级完成模板总结轮动与点塔因子专项优化，全过线自动 PATCH 并置顶高亮双2，严禁自动 /submit。"
    if ($DirectionFile -and (Test-Path $DirectionFile)) {
        $Direction = (Get-Content -Path $DirectionFile -Raw -Encoding UTF8).Trim()
    }
    $ArgsList = @(
        "scripts/ops/launch_agy_autopilot.py",
        "--mode", $Mode,
        "--max-generations", "$MaxGenerations",
        "--max-turns", "$MaxTurns",
        "--max-hours", "$MaxHours",
        "--execute",
        "--direction", $Direction
    )
    if ($ForceSprint) {
        $ArgsList += "--force-sprint"
    }

    Write-SchedLog "START: python $($ArgsList -join ' ')"
    $Output = & python @ArgsList 2>&1
    $ExitCode = $LASTEXITCODE
    $RawOut = ($Output | Out-String).Trim()
    Set-Content -Path (Join-Path $LogDir "last_scheduled_${SlotLabel}.log") -Value $RawOut -Encoding UTF8
    $Tail = ($Output | Select-Object -Last 20) -join "`n"
    Write-SchedLog "DONE (exit=$ExitCode): $Tail"
    exit $ExitCode
} finally {
    Remove-Item -Path $LockFile -Force -ErrorAction SilentlyContinue
}
