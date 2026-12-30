<#
.SYNOPSIS
  Launch the ORIGINAL Drunken Goddess Reflux shipping exe under D3D11 WARP with the
  p02 interactive capture agent (agent-6/p02) from a session-0 shell, and wait for
  the file-based ctl channel to report ready.

.DESCRIPTION
  Verified on a53 (runnervm4wwbs, Windows Server 2022, 1024x768 desktop, interactive
  session 2 user runneradmin, no GPU): the shipping exe renders under D3D11 WARP with
  "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash" and reaches
  the first-run Language Select screen in ~80-120 s.

  The p02 branch (origin/agent-6/p02) provides the interactive capture harness:
    tools/rev/capture/dg_capture_interactive.py   file-ctl agent (real SendInput + BitBlt)
    tools/rev/capture/dg_capture_agent.py         CaptureAgent implementation
    tools/rev/capture/run_in_session.ps1          Task Scheduler /it launcher for session 2

  Extract it once outside git (never commit original/golden binaries to this branch):
    git -C C:\dgps4-a53\repo fetch origin agent-6/p02
    New-Item -ItemType Directory -Force C:\dgps4-a53\work\p49\p02 | Out-Null
    git -C C:\dgps4-a53\repo archive origin/agent-6/p02 tools/rev/capture analysis/rev/captures |
      tar -x -C C:\dgps4-a53\work\p49\p02

  Then launch and drive with p49_agent53_plan.py:
    powershell -NoProfile -ExecutionPolicy Bypass -File tools\rev\capture\p49_agent53_launch.ps1 `
      -P02Dir C:\dgps4-a53\work\p49\p02 -OutDir C:\dgps4-a53\work\p49\out `
      -CtlDir C:\dgps4-a53\work\p49\ctl -TaskName DG_A53_P49
    python tools\rev\capture\p49_agent53_plan.py --plan plan.json `
      --ctl C:\dgps4-a53\work\p49\ctl --out C:\dgps4-a53\work\p49\out `
      --golden-dir C:\dgps4-a53\work\p49\p02\analysis\rev\captures\shots

  Use -CheckOnly to verify the original exe hash and p02 harness files without
  starting the game.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File tools\rev\capture\p49_agent53_launch.ps1 `
      -P02Dir C:\dgps4-a53\work\p49\p02 -OutDir C:\dgps4-a53\work\p49\out `
      -CtlDir C:\dgps4-a53\work\p49\ctl -TaskName DG_A53_P49 -CheckOnly
#>
param(
    [Parameter(Mandatory = $true)][string]$P02Dir,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [Parameter(Mandatory = $true)][string]$CtlDir,
    [string]$TaskName = "DG_A53_P49",
    [string]$Exe = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe",
    [string]$ExeSha256 = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082",
    [string]$GameArgs = "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash",
    [string]$SessionUser = "runneradmin",
    [int]$ReadyTimeoutSec = 90,
    [switch]$CheckOnly
)

$ErrorActionPreference = "Stop"
$p02 = (Resolve-Path -LiteralPath $P02Dir).Path
$runner = Join-Path $p02 "tools\rev\capture\run_in_session.ps1"
$interactive = Join-Path $p02 "tools\rev\capture\dg_capture_interactive.py"
$agent = Join-Path $p02 "tools\rev\capture\dg_capture_agent.py"
foreach ($f in @($runner, $interactive, $agent)) {
    if (-not (Test-Path -LiteralPath $f)) {
        throw "missing p02 harness file: $f (extract origin/agent-6/p02 as documented in the header)"
    }
}
if (-not (Test-Path -LiteralPath $Exe)) {
    throw "original exe not found: $Exe (run: python bin\ps4-fetch.py ensure)"
}
$actual = (Get-FileHash -LiteralPath $Exe -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $ExeSha256.ToLowerInvariant()) {
    throw "original exe sha256 mismatch: got $actual expected $ExeSha256"
}
$size = (Get-Item -LiteralPath $Exe).Length
Write-Output "exe ok: $Exe bytes=$size sha256=$actual"
Write-Output "p02 harness: $runner"
Write-Output "game args: $GameArgs"

if ($CheckOnly) {
    Write-Output "CHECK PASS p49_agent53_launch.ps1 (CheckOnly; not starting the game)"
    exit 0
}

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
New-Item -ItemType Directory -Force -Path $CtlDir | Out-Null
$ready = Join-Path $CtlDir "ready.json"
if (Test-Path -LiteralPath $ready) { Remove-Item -LiteralPath $ready -Force }

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $runner `
    -TaskName $TaskName -Mode Interactive -OutDir $OutDir -CtlDir $CtlDir `
    -Exe $Exe -GameArgs $GameArgs -SessionUser $SessionUser

$deadline = (Get-Date).AddSeconds($ReadyTimeoutSec)
while (-not (Test-Path -LiteralPath $ready) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 500
}
if (-not (Test-Path -LiteralPath $ready)) {
    Write-Output "agent not ready yet after $ReadyTimeoutSec s; check $OutDir\agent_stdout.log"
    exit 2
}
Write-Output (Get-Content -LiteralPath $ready -Raw)
exit 0
