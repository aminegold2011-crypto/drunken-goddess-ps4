<#
.SYNOPSIS
  One-shot independent verification run for a p91 candidate worktree (Windows).

.DESCRIPTION
  Runs, against an existing checked-out worktree (never modifies it):
    1. verify_p91_entry.py verify --p95 [--log] [--elf]   (wiring 12 + p95 8 + telemetry 5 + elf 2)
    2. agent-16 strict entry_audit.py source (+ options) if --strict-script is given
    3. clang++ -fsyntax-only (host + PS4/PS4+GNM) for the p91 entry/engine/ports files
    4. optional clean-host CMake/Ninja Release build + ctest (--build-dir)

  All results are written into --out-dir (default: reports/evidence/p91-agent49).
  Exit code 0 only if every executed stage passes. The p95 base has one known
  pre-existing ctest failure (gameplay.scoring_ui); --expected-ctest-failure
  records it explicitly instead of hiding it.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File tools/ps4/p91/verify_candidate.ps1 `
    -Worktree C:\dgps4-a49-work\candidate `
    -OutDir reports/evidence/p91-agent49 `
    -Log C:\dgps4-a49-work\telemetry.log `
    -Elf C:\dgps4-a49-work\drunken_goddess.elf `
    -StrictScript C:\dgps4-a49-work\tools\entry_audit.py `
    -BuildDir C:\dgps4-a49-work\build-candidate
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory = $true)][string]$Worktree,
  [string]$OutDir = "reports/evidence/p91-agent49",
  [string]$Label = "candidate",
  [string]$Log,
  [string]$Elf,
  [string]$StrictScript,
  [string]$BuildDir,
  [string]$ExpectedCtestFailure = "gameplay.scoring_ui",
  [string]$Vcvars = "C:\Program Files\Microsoft Visual Studio\2022\Enterprise\VC\Auxiliary\Build\vcvars64.bat",
  [string]$Clang = "C:\Program Files\LLVM\bin\clang++.exe",
  [switch]$SkipBuild
)

$ErrorActionPreference = "Continue"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (Resolve-Path (Join-Path $scriptDir "..\..\..")).Path
$py = "python"
$env:PYTHONIOENCODING = "utf-8"

$worktreePath = (Resolve-Path $Worktree).Path
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }
$outFull = (Resolve-Path $OutDir).Path
$summary = [ordered]@{ worktree = $worktreePath; label = $Label; stages = [ordered]@{}; failed = @() }

function Add-Stage([string]$name, [bool]$ok, [string]$detail) {
  $summary.stages[$name] = [ordered]@{ ok = $ok; detail = $detail }
  if (-not $ok) { $script:summary.failed += $name }
  $tag = if ($ok) { "PASS" } else { "FAIL" }
  Write-Host "[$tag] $name -- $detail"
}

$head = (& git -C $worktreePath rev-parse --short=10 HEAD 2>$null)
$summary.head = "$head"
Write-Host "candidate $Label @ $head  worktree=$worktreePath"

# ---- Stage 1+2: verifier (with strict audit delegation) --------------------
$verifyOut = Join-Path $outFull "${Label}_verify.json"
$verifyArgs = @((Join-Path $repoRoot "tools\ps4\p91\verify_p91_entry.py"), "verify",
  "--repo-root", $worktreePath, "--p95", "--out", $verifyOut)
if ($Log) { $verifyArgs += @("--log", $Log) }
if ($Elf) { $verifyArgs += @("--elf", $Elf) }
$strictOut = $null
if ($StrictScript) {
  if (-not (Test-Path $StrictScript)) { throw "strict audit script not found: $StrictScript" }
  $strictOut = Join-Path $outFull "${Label}_agent16.json"
  $verifyArgs += @("--strict-script", $StrictScript, "--strict-out", $strictOut)
  # verify_p91_entry does not forward --p95/--log/--elf to strict script; run it directly too.
  $strictArgs = @($StrictScript, "source", "--repo-root", $worktreePath, "--out", $strictOut)
  if ($Elf -and $Log) {
    $strictArgs = @($StrictScript, "verify", "--repo-root", $worktreePath, "--elf", $Elf, "--log", $Log, "--out", $strictOut)
  } elseif ($Elf) {
    $strictArgs = @($StrictScript, "elf", "--elf", $Elf, "--out", $strictOut)
  }
}
& $py @verifyArgs 2>&1 | Tee-Object -FilePath (Join-Path $outFull "${Label}_verify.txt") | Out-Null
$verifyRc = $LASTEXITCODE
$verifyData = $null
if (Test-Path $verifyOut) { $verifyData = Get-Content $verifyOut -Raw | ConvertFrom-Json }
$detail = if ($verifyData) { "$($verifyData.checks_passed)/$($verifyData.checks_total) checks" } else { "no json" }
Add-Stage "verify_p91_entry" ($verifyRc -eq 0) "$detail (rc=$verifyRc)"
if ($StrictScript) {
  & $py @strictArgs 2>&1 | Tee-Object -FilePath (Join-Path $outFull "${Label}_agent16.txt") | Out-Null
  $strictRc = $LASTEXITCODE
  $strictDetail = "see ${Label}_agent16.json"
  if (Test-Path $strictOut) {
    $sd = Get-Content $strictOut -Raw | ConvertFrom-Json
    $strictDetail = "$($sd.checks_passed)/$($sd.checks_total) checks"
  }
  Add-Stage "agent16_strict" ($strictRc -eq 0) "$strictDetail (rc=$strictRc)"
}

# ---- Stage 3: clang++ syntax-only (host + PS4/GNM) --------------------------
$clangLog = Join-Path $outFull "${Label}_clang_syntax.txt"
$incSub = @("src", "src\platform\..", "src\input\..", "src\replay\include", "src\replay\..\..",
  "src\ui\..", "src\render\..", "src\video", "src\video\..", "src\bootslice\..",
  "src\loc_ui\..\..", "src\loc_ui\..", "src\text\..\..", "src\persistence\include",
  "src\save\include", "src\assets\..", "src\gameplay\..", "src\avsync\..",
  "src\event_runtime\include", "src\story\include", "src\audio\include", "src\runtime\..")
$incArgs = @()
foreach ($s in $incSub) { $incArgs += @("-I", (Join-Path $worktreePath $s)) }
$hostDefs = @("-DDG_PLATFORM_WINDOWS=1", "-DDG_PLATFORM_LINUX=0", "-DDG_PLATFORM_PS4=0")
$ps4Defs = @("-DDG_TARGET_PS4=1", "-DDG_PS4_GNM=1", "-DDG_PLATFORM_WINDOWS=0",
  "-DDG_PLATFORM_LINUX=0", "-DDG_PLATFORM_PS4=1")
$files = @("src\ps4_app\runtime_engine.cpp", "src\ps4_app\ps4_runtime_ports.cpp",
  "src\ps4_app\ps4_entry.cpp", "src\ps4_app\runtime_state_telemetry.cpp",
  "src\ps4_app\replay_runtime_input.cpp")
$clangOk = $true
$clangCount = 0
$clangLines = @("clang++ version: $(& $Clang --version | Select-Object -First 1)")
foreach ($f in $files) {
  $fullFile = Join-Path $worktreePath $f
  if (-not (Test-Path $fullFile)) { continue }
  $ps4Only = $f -match "ps4_entry|ps4_runtime_ports"
  $cases = @()
  if (-not $ps4Only) { $cases += [pscustomobject]@{ Label = "host"; Defs = $hostDefs; File = $f } }
  if ($ps4Only -or $f -match "runtime_engine") {
    $cases += [pscustomobject]@{ Label = "PS4+GNM"; Defs = $ps4Defs; File = $f }
  }
  foreach ($c in $cases) {
    $clangCount++
    $clangArgs = @("-std=c++17", "-fsyntax-only", "-Wall", "-Wextra", "-Wpedantic") + $incArgs + $c.Defs + @((Join-Path $worktreePath $c.File))
    $clangOut = & $Clang @clangArgs 2>&1
    $rc = $LASTEXITCODE
    $clangLines += "$($c.File) [$($c.Label)]: RC=$rc"
    if ($rc -ne 0) { $clangOk = $false; $clangLines += ($clangOut | Select-Object -First 12) }
  }
}
$clangLines | Set-Content -Path $clangLog -Encoding utf8
Add-Stage "clang_syntax" $clangOk "$clangCount translation-unit checks (see $(Split-Path -Leaf $clangLog))"

# ---- Stage 4: clean host CMake/Ninja build + ctest --------------------------
if (-not $SkipBuild -and $BuildDir) {
  $log = Join-Path $outFull "${Label}_build_ctest.txt"
  $cmd = "call `"$Vcvars`" >nul && cmake -S `"$worktreePath`" -B `"$BuildDir`" -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_CXX_STANDARD=20 && cmake --build `"$BuildDir`" && cd /d `"$BuildDir`" && ctest --output-on-failure"
  cmd /c $cmd 2>&1 | Tee-Object -FilePath $log | Out-Null
  $buildRc = $LASTEXITCODE
  $ctestText = if (Test-Path $log) { Get-Content $log -Raw } else { "" }
  $total = 0; $failedTests = @()
  if ($ctestText -match "tests passed, (\d+) tests failed out of (\d+)") {
    $failedCount = [int]$Matches[1]; $total = [int]$Matches[2]
    $failedTests = [regex]::Matches($ctestText, "(?m)^\s+\d+ - (\S+) \(Failed\)") | ForEach-Object { $_.Groups[1].Value }
  }
  $unexpected = @($failedTests | Where-Object { $_ -ne $ExpectedCtestFailure })
  $ok = ($buildRc -eq 0 -or ($failedTests.Count -eq 1 -and $unexpected.Count -eq 0)) -and $total -gt 0
  Add-Stage "host_build_ctest" $ok ("rc=$buildRc total=$total failed=" + ($failedTests -join ",") + " expected=" + $ExpectedCtestFailure)
} else {
  Add-Stage "host_build_ctest" $true "skipped"
}

$summaryPath = Join-Path $outFull "${Label}_summary.json"
$summary | ConvertTo-Json -Depth 5 | Set-Content -Path $summaryPath -Encoding utf8
Write-Host "summary -> $summaryPath"
if ($summary.failed.Count -gt 0) {
  Write-Host ("FAILED stages: " + ($summary.failed -join ", "))
  exit 2
}
Write-Host "ALL STAGES PASSED"
exit 0
