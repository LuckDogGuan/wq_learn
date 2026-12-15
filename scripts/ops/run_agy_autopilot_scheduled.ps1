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
$SrcDir = Join-Path $RepoRoot "wq_research_v2\src"
$LogDir = Join-Path $RepoRoot "data\alphaforge_v4_runs"
$LockFile = Join-Path $LogDir "agy_autopilot_scheduler.lock"
$SchedLog = Join-Path $LogDir "scheduler.log"
$StartedAtUtc = (Get-Date).ToUniversalTime().ToString("o")

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

function Write-SchedLog([string]$Msg) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Add-Content -Path $SchedLog -Value "[$ts][$SlotLabel] $Msg" -Encoding UTF8
}

function Invoke-WriteScheduledReceipt([System.Collections.IDictionary]$Payload) {
    $prevPyPath = $env:PYTHONPATH
    $prevEAP = $ErrorActionPreference
    $tmpFile = Join-Path $LogDir ".receipt_payload_${SlotLabel}_${PID}.json"
    try {
        $ErrorActionPreference = "Continue"
        if ([string]::IsNullOrWhiteSpace($prevPyPath)) {
            $env:PYTHONPATH = $SrcDir
        } elseif ($prevPyPath -notlike "*$SrcDir*") {
            $env:PYTHONPATH = "$SrcDir;$prevPyPath"
        }
        $jsonText = $Payload | ConvertTo-Json -Depth 8
        [System.IO.File]::WriteAllText($tmpFile, $jsonText, (New-Object System.Text.UTF8Encoding($false)))
        $res = & python -m wq_research_v2.agy_autopilot --write-receipt --log-dir $LogDir --input $tmpFile 2>&1
        if ($LASTEXITCODE -ne 0) {
            Write-SchedLog "WARN: write-receipt failed (exit=$LASTEXITCODE): $(($res | Out-String).Trim())"
        }
    } catch {
        Write-SchedLog "WARN: write-receipt exception: $($_.Exception.Message)"
    } finally {
        Remove-Item -LiteralPath $tmpFile -Force -ErrorAction SilentlyContinue
        if ($null -eq $prevPyPath) {
            Remove-Item Env:PYTHONPATH -ErrorAction SilentlyContinue
        } else {
            $env:PYTHONPATH = $prevPyPath
        }
        $ErrorActionPreference = $prevEAP
    }
}

# Prevent overlapping scheduled runs if a prior window is still active
if (Test-Path $LockFile) {
    $ageMin = ((Get-Date) - (Get-Item $LockFile).LastWriteTime).TotalMinutes
    if ($ageMin -lt 150) {
        $LockContent = ""
        try {
            $rawLock = Get-Content -LiteralPath $LockFile -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
            if ($null -ne $rawLock) { $LockContent = $rawLock.Trim() }
        } catch { $LockContent = "" }
        Write-SchedLog "SKIP: active lock exists (${ageMin}m old): $LockFile"
        Invoke-WriteScheduledReceipt ([ordered]@{
            slot = $SlotLabel
            run_id = ""
            business_status = "NO_ACTION_REQUIRED"
            internal_status = "LOCK_SKIPPED"
            lock_state = "HELD_BY_OTHER"
            lock_skipped = $true
            started_at_utc = $StartedAtUtc
            finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
            exit_reason = "ACTIVE_LOCK_EXISTS"
            last_completed_step = "01_LOCK_CHECK"
            preflight_summary = [ordered]@{
                active_lock_file = $LockFile
                lock_age_minutes = [math]::Round($ageMin, 2)
                lock_holder = $LockContent
            }
            next_action = "Active lock held by another scheduled window; skip overlap and wait for next window."
        })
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
    $StatusObj = $null
    $Progress = $null
    try {
        $JobStatus = & python scripts/ops/wq_os_ctl.py --ssh guangzhou status --summary --require-live 2>&1
        if ($LASTEXITCODE -ne 0) { throw ($JobStatus -join "`n") }
        $StatusObj = ($JobStatus -join "`n" | ConvertFrom-Json)
        $Progress = $StatusObj.progress
        Write-SchedLog "JOBOS: state=$($Progress.state) observed=$($Progress.observed_at_cst) dispatch_remaining=$($Progress.usage.dispatch_remaining) api_remaining=$($Progress.usage.api_remaining) official_activity=$($Progress.usage.official_activity) official_activity_at=$($Progress.usage.official_activity_observed_at_utc) final=$($Progress.daily_final.state)"
    } catch {
        $Blocked = "WAITING_JOBOS: $($_.Exception.Message)"
        Write-SchedLog $Blocked
        Set-Content -LiteralPath $LastLog -Value $Blocked -Encoding UTF8
        Invoke-WriteScheduledReceipt ([ordered]@{
            slot = $SlotLabel
            run_id = ""
            business_status = "BLOCKED"
            internal_status = "WAITING_JOBOS"
            lock_state = "ACQUIRED"
            blocked_reason = "WAITING_JOBOS"
            preflight_ok = $false
            started_at_utc = $StartedAtUtc
            finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
            exit_reason = "WAITING_JOBOS"
            last_completed_step = "02_JOBOS_LIVE_CHECK"
            preflight_summary = [ordered]@{
                preflight_ok = $false
                jobos_live_ok = $false
                jobos_live_error = if ($Blocked.Length -gt 400) { $Blocked.Substring(0, 400) } else { $Blocked }
            }
            next_action = "Inspect Guangzhou JobOS service and heartbeat manually; never auto-restart."
        })
        exit 2
    }

    $PreflightSummary = [ordered]@{
        preflight_ok = $true
        jobos_live_ok = $true
        jobos_state = if ($Progress) { $Progress.state } else { $null }
        observed_at_cst = if ($Progress) { $Progress.observed_at_cst } else { $null }
        dispatch_remaining = if ($Progress -and $Progress.usage) { $Progress.usage.dispatch_remaining } else { $null }
        api_remaining = if ($Progress -and $Progress.usage) { $Progress.usage.api_remaining } else { $null }
        official_activity = if ($Progress -and $Progress.usage) { $Progress.usage.official_activity } else { $null }
        official_activity_observed_at_utc = if ($Progress -and $Progress.usage) { $Progress.usage.official_activity_observed_at_utc } else { $null }
        daily_final_state = if ($Progress -and $Progress.daily_final) { $Progress.daily_final.state } else { $null }
        platform_drain_blocker_count = if ($StatusObj) { $StatusObj.platform_drain_blocker_count } else { $null }
    }

    # Deterministic read-only daily acceptance preflight (non-blocking: errors recorded only)
    $prevPreflightEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $AccOut = & python scripts/ops/wq_os_ctl.py --ssh guangzhou daily-acceptance 2>&1
        $AccExit = $LASTEXITCODE
        $AccRaw = ($AccOut | Out-String).Trim()
        if ($AccExit -ne 0 -or [string]::IsNullOrWhiteSpace($AccRaw)) {
            $errText = if ([string]::IsNullOrWhiteSpace($AccRaw)) { "exit=$AccExit empty output" } elseif ($AccRaw.Length -gt 400) { $AccRaw.Substring(0, 400) } else { $AccRaw }
            $PreflightSummary["daily_acceptance_ok"] = $false
            $PreflightSummary["daily_acceptance_error"] = $errText
            Write-SchedLog "PREFLIGHT_DAILY_ACCEPTANCE_WARN (exit=$AccExit): $errText"
        } else {
            $AccObj = $AccRaw | ConvertFrom-Json
            $ZeroSupply = New-Object System.Collections.ArrayList
            $LowRunway = New-Object System.Collections.ArrayList
            if ($AccObj.region_supply -and $AccObj.region_supply.big4) {
                foreach ($prop in $AccObj.region_supply.big4.PSObject.Properties) {
                    if ($prop.Value.zero_supply -eq $true) { [void]$ZeroSupply.Add($prop.Name) }
                    if ($prop.Value.runway_status -eq "LOW_RUNWAY") { [void]$LowRunway.Add($prop.Name) }
                }
            }
            $PreflightSummary["daily_acceptance_ok"] = $true
            $PreflightSummary["ny_day"] = $AccObj.ny_day
            $PreflightSummary["ny_rollover_cst"] = $AccObj.ny_rollover_cst
            $PreflightSummary["closing_deadline_cst"] = $AccObj.closing_deadline_cst
            $PreflightSummary["daily_target"] = $AccObj.daily_target
            $PreflightSummary["big4_completed_quick"] = if ($AccObj.big4) { $AccObj.big4.completed_quick } else { $null }
            $PreflightSummary["big4_completed_full"] = if ($AccObj.big4) { $AccObj.big4.completed_full } else { $null }
            $PreflightSummary["big4_completed_total"] = if ($AccObj.big4) { $AccObj.big4.completed_total } else { $null }
            $PreflightSummary["big4_gap_to_target"] = if ($AccObj.big4) { $AccObj.big4.gap_to_target } else { $null }
            $PreflightSummary["independent_delivered_count"] = $AccObj.independent_delivered_count
            $PreflightSummary["independent_target"] = $AccObj.independent_target
            $PreflightSummary["independent_gap"] = $AccObj.independent_gap
            $PreflightSummary["both_targets_met"] = $AccObj.both_targets_met
            $PreflightSummary["drain_can_enter_final"] = if ($AccObj.drain_audit) { $AccObj.drain_audit.can_enter_final } else { $null }
            $PreflightSummary["drain_inflight_batches"] = if ($AccObj.drain_audit) { $AccObj.drain_audit.inflight_batch_count } else { $null }
            $PreflightSummary["drain_unconfirmed_unobserved_batches"] = if ($AccObj.drain_audit) { $AccObj.drain_audit.unconfirmed_unobserved_batch_count } else { $null }
            $PreflightSummary["zero_supply_regions"] = @($ZeroSupply)
            $PreflightSummary["low_runway_regions"] = @($LowRunway)
            $PreflightSummary["big4_executable_days"] = if ($AccObj.region_supply) { $AccObj.region_supply.big4_executable_days } else { $null }
            Write-SchedLog "PREFLIGHT_DAILY_ACCEPTANCE: ny_day=$($AccObj.ny_day) big4=$($PreflightSummary['big4_completed_total'])/$($AccObj.daily_target) gap=$($PreflightSummary['big4_gap_to_target']) indep=$($AccObj.independent_delivered_count)/$($AccObj.independent_target) indep_gap=$($AccObj.independent_gap) can_enter_final=$($PreflightSummary['drain_can_enter_final']) zero_supply=$($ZeroSupply -join ',')"
        }
    } catch {
        $errMsg = $_.Exception.Message
        if ($errMsg.Length -gt 400) { $errMsg = $errMsg.Substring(0, 400) }
        $PreflightSummary["daily_acceptance_ok"] = $false
        $PreflightSummary["daily_acceptance_error"] = $errMsg
        Write-SchedLog "PREFLIGHT_DAILY_ACCEPTANCE_WARN: $errMsg"
    } finally {
        $ErrorActionPreference = $prevPreflightEAP
    }

    if ($PreflightOnly) {
        Invoke-WriteScheduledReceipt ([ordered]@{
            slot = $SlotLabel
            run_id = ""
            business_status = "NO_ACTION_REQUIRED"
            internal_status = "PREFLIGHT_ONLY"
            lock_state = "ACQUIRED"
            preflight_ok = $true
            started_at_utc = $StartedAtUtc
            finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
            exit_reason = "PREFLIGHT_ONLY"
            last_completed_step = "03_DETERMINISTIC_PREFLIGHT"
            preflight_summary = $PreflightSummary
            next_action = "Deterministic preflight completed (-PreflightOnly); no AI launch requested."
        })
        exit 0
    }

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
    $prevRunEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $Output = & python @ArgsList 2>&1
        $ExitCode = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prevRunEAP
    }
    $RawOut = ($Output | Out-String).Trim()
    Set-Content -Path $LastLog -Value $RawOut -Encoding UTF8
    $Tail = ($Output | Select-Object -Last 10) -join "`n"
    Write-SchedLog "DONE (exit=$ExitCode): $Tail"

    $RunId = ""
    $InternalStatus = ""
    try {
        if (-not [string]::IsNullOrWhiteSpace($RawOut)) {
            $LaunchObj = $RawOut | ConvertFrom-Json
            if ($LaunchObj.run_id) { $RunId = [string]$LaunchObj.run_id }
            if ($LaunchObj.status) { $InternalStatus = [string]$LaunchObj.status }
        }
    } catch {
        if ($RawOut -match '"run_id"\s*:\s*"([^"]+)"') { $RunId = $Matches[1] }
        if ($RawOut -match '"status"\s*:\s*"([^"]+)"') { $InternalStatus = $Matches[1] }
    }
    if ([string]::IsNullOrWhiteSpace($InternalStatus)) {
        $InternalStatus = if ($ExitCode -eq 0) { "COMPLETED" } else { "FAILED_LAUNCH_EXIT_$ExitCode" }
    }

    $FinalPayload = [ordered]@{
        slot = $SlotLabel
        run_id = $RunId
        internal_status = $InternalStatus
        lock_state = "ACQUIRED"
        preflight_ok = $true
        exit_code = $ExitCode
        started_at_utc = $StartedAtUtc
        finished_at_utc = (Get-Date).ToUniversalTime().ToString("o")
        preflight_summary = $PreflightSummary
    }
    if ($ExitCode -ne 0 -and [string]::IsNullOrWhiteSpace($RunId)) {
        $errSnippet = if ($RawOut.Length -gt 300) { $RawOut.Substring(0, 300) } else { $RawOut }
        $FinalPayload["exit_reason"] = "LAUNCH_EXIT_${ExitCode}: $errSnippet"
        $FinalPayload["last_completed_step"] = "03_DETERMINISTIC_PREFLIGHT"
    }
    Invoke-WriteScheduledReceipt $FinalPayload
    exit $ExitCode
} finally {
    Remove-Item -Path $LockFile -Force -ErrorAction SilentlyContinue
}
