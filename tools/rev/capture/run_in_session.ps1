<#
.SYNOPSIS
  Launch the p02 capture agent inside the interactive console session (session 2)
  of a Windows fleet RDP runner via Task Scheduler, when the caller is in session 0
  (ssh / service) and cannot create a visible desktop window itself.

.DESCRIPTION
  Outer mode (default) writes <OutDir>\run_config.json, registers a one-shot
  scheduled task running this same script in -Inner mode as the console user
  with /it (only interactive logon, no password needed) and starts it.

  Inner mode (executed by Task Scheduler in the interactive session) runs:
      python <AgentScript> --out <OutDir> --ctl <CtlDir> --exe <Exe> --args <GameArgs>
  with stdout/stderr captured to <OutDir>\agent_stdout.log.

  Verified on the fleet runner (runnervm4wwbs, Windows Server 2022, 1024x768,
  Microsoft Hyper-V Video adapter, no GPU): the game renders through D3D11 WARP
  with the default GameArgs "-windowed -ResX=960 -ResY=540 -d3d11
  -AllowSoftwareRendering -nosplash". First load takes ~30 s to first drawn
  screen and ~80-90 s to the interactive Language Select screen.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\rev\capture\run_in_session.ps1 `
      -TaskName DG_P02_Agent -Mode Interactive `
      -OutDir C:\dgps4-a6\work\p02\out -CtlDir C:\dgps4-a6\work\p02\ctl
#>
param(
    [string]$TaskName = "DG_CaptureAgent",
    [ValidateSet("Interactive", "Plan")]
    [string]$Mode = "Interactive",
    [string]$OutDir = "C:\dgps4-a6\work\p02\out",
    [string]$CtlDir = "C:\dgps4-a6\work\p02\ctl",
    [string]$PlanFile = "",
    [string]$Exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    [string]$GameArgs = "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
    [string]$Python = "C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe",
    [string]$SessionUser = "runneradmin",
    [switch]$Inner
)

$ErrorActionPreference = "Stop"
$scriptPath = Join-Path $PSScriptRoot "dg_capture_interactive.py"
if ($Mode -eq "Plan") { $scriptPath = Join-Path $PSScriptRoot "dg_capture_agent.py" }
if (-not (Test-Path $Python)) { $Python = "python" }

if ($Inner) {
    $cfgPath = Join-Path $OutDir "run_config.json"
    $cfg = Get-Content $cfgPath -Raw | ConvertFrom-Json
    $agentArgs = @($cfg.agentScript, "--out", $cfg.outDir, "--exe", $cfg.exe, "--args", $cfg.gameArgs)
    if ($cfg.mode -eq "Interactive") {
        $agentArgs += @("--ctl", $cfg.ctlDir)
    } else {
        $agentArgs += @("--plan", $cfg.planFile)
    }
    $log = Join-Path $cfg.outDir "agent_stdout.log"
    & $cfg.python @agentArgs *> $log
    exit $LASTEXITCODE
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
if ($Mode -eq "Interactive") { New-Item -ItemType Directory -Force -Path $CtlDir | Out-Null }
if ($Mode -eq "Plan" -and -not (Test-Path $PlanFile)) { throw "PlanFile not found: $PlanFile" }

$cfg = [ordered]@{
    mode        = $Mode
    python      = $Python
    agentScript = $scriptPath
    outDir      = $OutDir
    ctlDir      = $CtlDir
    planFile    = $PlanFile
    exe         = $Exe
    gameArgs    = $GameArgs
}
$cfgPath = Join-Path $OutDir "run_config.json"
($cfg | ConvertTo-Json) | Set-Content -Path $cfgPath -Encoding UTF8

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
    Write-Output "plan run started via task $TaskName; trace in $OutDir\trace.jsonl"
}
