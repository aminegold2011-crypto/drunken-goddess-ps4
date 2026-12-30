# build_and_test.ps1 - Configure, build and test the dgpack C++ library and tools.
#
# Usage (from anywhere):
#   powershell -ExecutionPolicy Bypass -File tools/assets/build_and_test.ps1
#   powershell -ExecutionPolicy Bypass -File tools/assets/build_and_test.ps1 -BuildDir build/dgpack -SystemZlib
#
# ASCII-only script for Windows PowerShell 5.1+ / PowerShell 7.
param(
    [string]$BuildDir = "build/dgpack",
    [string]$BuildType = "RelWithDebInfo",
    [switch]$SystemZlib,
    [switch]$SkipPython
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path
Push-Location $repoRoot
try {
    $configureArgs = @(
        "-S", "src/assets",
        "-B", $BuildDir,
        "-G", "Ninja",
        "-DCMAKE_BUILD_TYPE=$BuildType"
    )
    if ($SystemZlib) {
        $configureArgs += "-DDGPACK_USE_SYSTEM_ZLIB=ON"
    }
    Write-Host "[dgpack] cmake $($configureArgs -join ' ')"
    & cmake @configureArgs
    if ($LASTEXITCODE -ne 0) { throw "cmake configure failed ($LASTEXITCODE)" }

    Write-Host "[dgpack] cmake --build $BuildDir"
    & cmake --build $BuildDir
    if ($LASTEXITCODE -ne 0) { throw "cmake build failed ($LASTEXITCODE)" }

    if (-not $SkipPython) {
        Write-Host "[dgpack] python tools/assets/test_dgpack.py"
        & python "tools/assets/test_dgpack.py" --fixture-dir "tests/fixtures/dgpack"
        if ($LASTEXITCODE -ne 0) { throw "python tests failed ($LASTEXITCODE)" }

        Write-Host "[dgpack] fixture semantic check"
        & python "tools/assets/make_fixture.py" --check "tests/fixtures/dgpack"
        if ($LASTEXITCODE -ne 0) { throw "fixture check failed ($LASTEXITCODE)" }
    }

    Write-Host "[dgpack] ctest --test-dir $BuildDir --output-on-failure"
    & ctest --test-dir $BuildDir --output-on-failure
    if ($LASTEXITCODE -ne 0) { throw "ctest failed ($LASTEXITCODE)" }

    Write-Host "[dgpack] all checks passed"
}
finally {
    Pop-Location
}
