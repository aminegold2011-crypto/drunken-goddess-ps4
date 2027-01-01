# par04 agent-45 P04-D: build and run the independent boundary/edge harness
# against the candidate's p87 agent-43 Fam/level state module.
#
# Prerequisites:
#   - candidate tree with src/gameplay/p87_agent43_fam_level_state.{h,cpp}
#   - a configured host build of that candidate (libdg_fam_runtime.a et al.)
#   - MinGW-w64 g++ (C++20)
#
# Example:
#   pwsh -File run_boundary.ps1 `
#     -Candidate C:\dgps4-a45\work\cand_a520 `
#     -HostBuild C:\dgps4-a45\work\par04_a45\hostbuild `
#     -OutDir C:\dgps4-a45\work\par04_a45\boundary\repro
param(
  [string]$Candidate = "C:\dgps4-a45\work\cand_a520",
  [string]$HostBuild = "C:\dgps4-a45\work\par04_a45\hostbuild",
  [string]$Cxx = "C:\mingw64\bin\g++.exe",
  [string]$OutDir = "$env:TEMP\par04_a45_boundary"
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$exe = Join-Path $OutDir "p04d_boundary_test.exe"
$log = Join-Path $OutDir "p04d_boundary.log"
$libs = @(
  "libdg_fam_runtime.a", "libdg_avsync.a", "libdg_core_state.a",
  "libdg_render.a", "libdg_video.a", "libdg_platform.a",
  "libdg_audio.a", "libdg_text.a"
) | ForEach-Object { Join-Path $HostBuild "lib\$_" }
$winlibs = @(
  "-lwinmm", "-luser32", "-lkernel32", "-luser32", "-lgdi32", "-lwinspool",
  "-lshell32", "-lole32", "-loleaut32", "-luuid", "-lcomdlg32", "-ladvapi32"
)
$gxxArgs = @("-std=c++20", "-O2", "-I", (Join-Path $Candidate "src"),
             (Join-Path $here "p04d_boundary_test.cpp"), "-o", $exe) + $libs + $winlibs
& $Cxx @gxxArgs
if ($LASTEXITCODE -ne 0) { Write-Error "compile failed rc=$LASTEXITCODE"; exit $LASTEXITCODE }
& $exe 2>&1 | Tee-Object -FilePath $log
$runRc = $LASTEXITCODE
Write-Output "compile_rc=0 run_rc=$runRc log=$log"
exit $runRc
