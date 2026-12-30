param(
  [string]$BuildDir = "build/avsync-host",
  [string]$TimingReport = "",
  [string]$Generator = ""
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Push-Location $repoRoot
try {
  $configure = @("-S", "tests/avsync", "-B", $BuildDir, "-DCMAKE_BUILD_TYPE=Release")
  if ($Generator -ne "") {
    $configure += @("-G", $Generator)
  }
  & cmake @configure
  if ($LASTEXITCODE -ne 0) { throw "cmake configure failed" }
  & cmake --build $BuildDir --config Release
  if ($LASTEXITCODE -ne 0) { throw "cmake build failed" }
  & ctest --test-dir $BuildDir -C Release --output-on-failure
  if ($LASTEXITCODE -ne 0) { throw "ctest failed" }

  $exe = Join-Path $BuildDir "Release/dg_avsync_tests.exe"
  if (-not (Test-Path $exe)) {
    $exe = Join-Path $BuildDir "dg_avsync_tests.exe"
  }
  if (-not (Test-Path $exe)) {
    $exe = Join-Path $BuildDir "dg_avsync_tests"
  }
  if ($TimingReport -ne "") {
    $reportDir = Split-Path -Parent $TimingReport
    if ($reportDir -ne "" -and -not (Test-Path $reportDir)) {
      New-Item -ItemType Directory -Force -Path $reportDir | Out-Null
    }
    & $exe "--timing-report" $TimingReport
    if ($LASTEXITCODE -ne 0) { throw "timing report run failed" }
    Write-Host "Timing report: $TimingReport"
  }
}
finally {
  Pop-Location
}
