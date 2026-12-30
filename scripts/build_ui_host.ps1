#requires -Version 5.1
<#
.SYNOPSIS
Configure, build and test the d05 2D UI text renderer on the host.

.DESCRIPTION
Standalone host build of src/ui (CMake target dg_ui, tests and sample demo).
The optional d04 renderer adapter (D04RenderSink) is enabled automatically when
src/render/renderer.h exists next to src/ui (i.e. after the d04 branch is
merged), or when -D04SourceDir points at a checked-out src/render directory.
No original game files are required: CMake generates deterministic synthetic
test-only TrueType fixture faces at build time
(tools/text/gen_test_fixture_font.py). Tests and the sample demo use those
faces; host system fonts remain available via --font-system (see
src/ui/system_fonts.cpp). There is no embedded 5x7 bitmap fallback font.

.EXAMPLE
pwsh scripts/build_ui_host.ps1
cmake -S src/ui -B build/ui-host -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build/ui-host -j 8
ctest --test-dir build/ui-host --output-on-failure

.EXAMPLE
pwsh scripts/build_ui_host.ps1 -RunDemo -Backend d04
#>
param(
    [string]$BuildDir = "",
    [string]$BuildType = "Release",
    [string]$D04SourceDir = "",
    [string]$Compiler = "",
    [ValidateSet("software", "d04")]
    [string]$Backend = "software",
    [switch]$NoTests,
    [switch]$RunDemo,
    [switch]$Clean
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$uiSource = Join-Path $repoRoot "src\ui"
if ([string]::IsNullOrWhiteSpace($BuildDir)) {
    $BuildDir = Join-Path $repoRoot "build\ui-host"
}

if ($Clean -and (Test-Path $BuildDir)) {
    Remove-Item -Recurse -Force $BuildDir
}

$configureArgs = @(
    "-S", $uiSource,
    "-B", $BuildDir,
    "-G", "Ninja",
    "-DCMAKE_BUILD_TYPE=$BuildType"
)
if ($Compiler) {
    $configureArgs += "-DCMAKE_CXX_COMPILER=$Compiler"
}
if ($D04SourceDir) {
    if (-not (Test-Path (Join-Path $D04SourceDir "renderer.h"))) {
        throw "-D04SourceDir does not contain renderer.h: $D04SourceDir"
    }
    $configureArgs += "-DDG_UI_D04_SOURCE_DIR=$D04SourceDir"
}
if ($NoTests) {
    $configureArgs += "-DDG_UI_BUILD_TESTS=OFF"
}

Write-Host "[d05] cmake $($configureArgs -join ' ')"
& cmake @configureArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& cmake --build $BuildDir -j 8
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not $NoTests) {
    & ctest --test-dir $BuildDir --output-on-failure
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if ($RunDemo) {
    $outDir = Join-Path $BuildDir "test_output"
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    $demo = Join-Path $BuildDir "bin\dg_ui_text_demo.exe"
    if (-not (Test-Path $demo)) { $demo = Join-Path $BuildDir "bin\dg_ui_text_demo" }
    $outFile = Join-Path $outDir "d05_sample_text_$Backend.ppm"
    & $demo --backend $Backend --out $outFile
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Get-FileHash $outFile -Algorithm SHA256 |
        Format-List Algorithm, Hash, Path
}
Write-Host "[d05] done ($BuildDir)"
