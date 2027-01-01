# Build, test and demo the d08 state-stack / event-loop core on the host.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $root "build\d08-host"

if (Get-Command ninja -ErrorAction SilentlyContinue) {
    cmake -S $root -B $build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo
} else {
    cmake -S $root -B $build -DCMAKE_BUILD_TYPE=RelWithDebInfo
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

cmake --build $build --config RelWithDebInfo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

ctest --test-dir $build --output-on-failure -C RelWithDebInfo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$exe = Join-Path $build "dg_headless_loop.exe"
if (-not (Test-Path $exe)) { $exe = Join-Path $build "RelWithDebInfo\dg_headless_loop.exe" }
& $exe --ticks 120 --verbose
exit $LASTEXITCODE
