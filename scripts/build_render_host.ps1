param(
    [string]$BuildDir = "build/render-host",
    [string]$Generator = "Ninja",
    [string]$BuildType = "Release"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $root $BuildDir

Write-Host "Configuring renderer host build in $build"
& cmake -S $root -B $build -G $Generator "-DCMAKE_BUILD_TYPE=$BuildType"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Building dg_render and dg_render_tests"
& cmake --build $build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Running renderer host tests"
& ctest --test-dir $build --output-on-failure
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Renderer host build and tests passed."
exit 0
