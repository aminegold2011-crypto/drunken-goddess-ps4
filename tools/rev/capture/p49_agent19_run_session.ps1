<#
.SYNOPSIS
  Launch the p49 agent-19 capture agent inside the interactive console session
  (session 2) via a one-shot Task Scheduler task (/it as the console user).

.DESCRIPTION
  Agent shells run in session 0, where a D3D11 WARP swapchain cannot present on
  the desktop. Task Scheduler with /ru runneradmin /it runs the inner command in
  the logged-in console session.

  Outer mode writes <OutDir>\run_config.json, registers a one-shot task that
  re-invokes this script with -Inner, and starts it.

  Inner mode runs p49_agent19_capture.py with the saved configuration and logs
  stdout/stderr to <OutDir>\agent_stdout.log.
#>
param(
    [string]$TaskName = "DG_P49_Agent19",
    [ValidateSet("Plan", "Interactive")]
    [string]$Mode = "Plan",
    [string]$OutDir = "C:\dgps4-a19\work\p49\out",
    [string]$CtlDir = "C:\dgps4-a19\work\p49\ctl",
    [string]$PlanFile = "",
    [string]$Exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    [string]$GameArgs = "-windowed -ResX=1280 -ResY=720 -d3d11 -AllowSoftwareRendering -nosplash",
    [ValidateSet("auto", "printwindow", "screen")]
    [string]$CaptureMethod = "auto",
    [ValidateSet("auto", "sendinput", "postmessage", "both")]
    [string]$InputMode = "auto",
    [string]$Python = "C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe",
    [string]$SessionUser = "runneradmin",
    [switch]$FreshUserdata,
    [switch]$Inner
)

$ErrorActionPreference = "Stop"
$agentScript = Join-Path $PSScriptRoot "p49_agent19_capture.py"
if (-not (Test-Path $Python)) { $Python = "python" }

if ($Inner) {
    $cfg = Get-Content (Join-Path $OutDir "run_config.json") -Raw | ConvertFrom-Json
    $modeArg = $cfg.mode.ToString().ToLower()
    $a = @($cfg.agentScript, "--mode", $modeArg, "--out", $cfg.outDir, "--exe", $cfg.exe,
           "--args", $cfg.gameArgs, "--capture-method", $cfg.captureMethod, "--input-mode", $cfg.inputMode)
    if ($modeArg -eq "interactive") { $a += @("--ctl", $cfg.ctlDir) } else { $a += @("--plan", $cfg.planFile) }
    if ($cfg.freshUserdata) { $a += @("--fresh-userdata") }
    $log = Join-Path $cfg.outDir "agent_stdout.log"
    & $cfg.python @a *> $log
    exit $LASTEXITCODE
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
if ($Mode -eq "Interactive") { New-Item -ItemType Directory -Force -Path $CtlDir | Out-Null }
if ($Mode -eq "Plan" -and -not (Test-Path $PlanFile)) { throw "PlanFile not found: $PlanFile" }

$cfg = [ordered]@{
    mode           = $Mode
    python         = $Python
    agentScript    = $agentScript
    outDir         = $OutDir
    ctlDir         = $CtlDir
    planFile       = $PlanFile
    exe            = $Exe
    gameArgs       = $GameArgs
    captureMethod  = $CaptureMethod
    inputMode      = $InputMode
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
    $deadline = (Get-Date).AddSeconds(60)
    while (-not (Test-Path $ready) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 500 }
    if (Test-Path $ready) { Get-Content $ready -Raw } else { Write-Output "agent not ready yet; check agent_stdout.log" }
} else {
    Write-Output "plan run started via task $TaskName; out=$OutDir"
}
