<#
.SYNOPSIS
  Launch the p49 owner capture driver inside the interactive console session
  (session 2) via a one-shot Task Scheduler task (/it as the console user).

.DESCRIPTION
  Agent shells run in session 0, where a D3D11 WARP swapchain cannot present on
  the desktop. Task Scheduler with /ru runneradmin /it runs the inner command in
  the logged-in console session.

  Outer mode writes <OutDir>\run_config.json, registers a one-shot task that
  re-invokes this script with -Inner, and starts it. Inner mode runs
  p49_capture.py with the saved configuration and logs stdout/stderr to
  <OutDir>\agent_stdout.log.
#>
param(
    [string]$TaskName = "DG_P49_Owner",
    [ValidateSet("Plan", "Interactive", "ScenarioB")]
    [string]$Mode = "Plan",
    [string]$OutDir = "C:\dgps4-a37\work\p49\out",
    [string]$CtlDir = "C:\dgps4-a37\work\p49\ctl",
    [string]$PlanFile = "",
    [string]$SigsFile = "",
    [string]$RefsFile = "",
    [string]$BootSigsFile = "",
    [string]$OwnerSigsFile = "",
    [string]$Exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    [string]$GameArgs = "-windowed -ResX=960 -ResY=540 -WinX=0 -WinY=0 -d3d11 -AllowSoftwareRendering -nosplash",
    [ValidateSet("auto", "printwindow", "screen")]
    [string]$CaptureMethod = "auto",
    [ValidateSet("auto", "sendinput", "postmessage", "both")]
    [string]$InputMode = "auto",
    [string]$Python = "C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe",
    [string]$SessionUser = "runneradmin",
    [string]$SeedDir = "",
    [switch]$FreshUserdata,
    [switch]$Inner
)

$ErrorActionPreference = "Stop"
$driver = Join-Path $PSScriptRoot "p49_capture.py"
if (-not (Test-Path $Python)) { $Python = "python" }

if ($Inner) {
    $cfg = Get-Content (Join-Path $OutDir "run_config.json") -Raw | ConvertFrom-Json
    $modeArg = $cfg.mode.ToString().ToLower()
    if ($cfg.mode.ToString() -eq "ScenarioB") {
        $a = @($cfg.scenarioScript, "--out", $cfg.outDir, "--exe", $cfg.exe,
               "--args", $cfg.gameArgs, "--capture-method", $cfg.captureMethod, "--input-mode", $cfg.inputMode,
               "--refs", $cfg.refsFile, "--boot-sigs", $cfg.bootSigsFile)
        if ($cfg.ownerSigsFile) { $a += @("--owner-sigs", $cfg.ownerSigsFile) }
        if ($cfg.freshUserdata) { $a += @("--fresh-userdata") }
    } else {
        $a = @($cfg.driver, "--mode", $modeArg, "--out", $cfg.outDir, "--exe", $cfg.exe,
               "--args", $cfg.gameArgs, "--capture-method", $cfg.captureMethod, "--input-mode", $cfg.inputMode)
        if ($modeArg -eq "interactive") { $a += @("--ctl", $cfg.ctlDir) } else { $a += @("--plan", $cfg.planFile) }
        if ($cfg.sigsFile) { $a += @("--sigs", $cfg.sigsFile) }
        if ($cfg.seedDir) { $a += @("--seed-dir", $cfg.seedDir) }
        if ($cfg.freshUserdata) { $a += @("--fresh-userdata") }
    }
    $log = Join-Path $cfg.outDir "agent_stdout.log"
    & $cfg.python @a *> $log
    exit $LASTEXITCODE
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$scenarioScript = Join-Path $PSScriptRoot "p49_scenario_b.py"
if ($Mode -eq "Interactive") { New-Item -ItemType Directory -Force -Path $CtlDir | Out-Null }
if ($Mode -eq "Plan" -and -not (Test-Path $PlanFile)) { throw "PlanFile not found: $PlanFile" }
if ($Mode -eq "ScenarioB") {
    if (-not (Test-Path $RefsFile)) { throw "RefsFile not found: $RefsFile" }
    if (-not (Test-Path $BootSigsFile)) { throw "BootSigsFile not found: $BootSigsFile" }
}
if ($SigsFile -and -not (Test-Path $SigsFile)) { throw "SigsFile not found: $SigsFile" }

$cfg = [ordered]@{
    mode           = $Mode
    python         = $Python
    driver         = $driver
    scenarioScript = $scenarioScript
    refsFile       = $RefsFile
    bootSigsFile   = $BootSigsFile
    ownerSigsFile  = $OwnerSigsFile
    outDir         = $OutDir
    ctlDir         = $CtlDir
    planFile       = $PlanFile
    sigsFile       = $SigsFile
    seedDir        = $SeedDir
    exe            = $Exe
    gameArgs       = $GameArgs
    captureMethod  = $CaptureMethod.ToLower()
    inputMode      = $InputMode.ToLower()
    freshUserdata  = [bool]$FreshUserdata
}
($cfg | ConvertTo-Json) | Set-Content -Path (Join-Path $OutDir "run_config.json") -Encoding UTF8

$tr = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`" -Inner -OutDir `"$OutDir`""
& schtasks.exe /create /tn $TaskName /tr $tr /sc once /st 23:59 /ru $SessionUser /it /f | Out-Null
if ($LASTEXITCODE -ne 0) { throw "schtasks /create failed ($LASTEXITCODE)" }
& schtasks.exe /run /tn $TaskName | Out-Null
if ($LASTEXITCODE -ne 0) { throw "schtasks /run failed ($LASTEXITCODE)" }

if ($Mode -eq "Interactive") {
    $ready = Join-Path $CtlDir "ready.json"
    $deadline = (Get-Date).AddSeconds(90)
    while (-not (Test-Path $ready) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
    if (Test-Path $ready) { Get-Content $ready -Raw } else { Write-Output "agent not ready yet; check agent_stdout.log" }
} else {
    Write-Output "plan run started via task $TaskName; out=$OutDir"
}
