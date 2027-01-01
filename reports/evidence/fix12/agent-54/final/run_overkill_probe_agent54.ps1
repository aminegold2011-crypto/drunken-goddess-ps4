# fix12 helper agent-54: compile and link overkill_probe.cpp against an existing
# candidate CMake/Ninja build dir, reusing the dg_gameplay_session_trace compile
# flags and link libraries from build.ninja (never edits the candidate tree).
param(
    [Parameter(Mandatory = $true)][string]$BuildDir,
    [Parameter(Mandatory = $true)][string]$CandidateRoot,
    [Parameter(Mandatory = $true)][string]$OutJson,
    [string]$WorkDir = "C:\dgps4-a54\work\probe54\obj"
)
$ErrorActionPreference = "Stop"
$probe = Join-Path $PSScriptRoot "overkill_probe.cpp"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
$buildDirFull = (Resolve-Path $BuildDir).Path
$candFull = (Resolve-Path $CandidateRoot).Path
$ninja = Get-Content (Join-Path $buildDirFull "build.ninja")

$compileLine = -1
for ($i = 0; $i -lt $ninja.Count; $i++) {
    if ($ninja[$i] -like 'build src/gameplay/CMakeFiles/dg_gameplay_session_trace.dir/main_game_trace_main.cpp.obj: CXX_COMPILER*') {
        $compileLine = $i; break
    }
}
if ($compileLine -lt 0) { throw "compile block for dg_gameplay_session_trace not found" }
$includes = @(); $cflags = @()
for ($i = $compileLine; $i -lt [Math]::Min($ninja.Count, $compileLine + 30); $i++) {
    $line = $ninja[$i]
    if ($line -like '  INCLUDES = *') { $includes = ($line.Substring('  INCLUDES = '.Length) -split '\s+') | Where-Object { $_ } }
    if ($line -like '  FLAGS = *') { $cflags = ($line.Substring('  FLAGS = '.Length) -split '\s+') | Where-Object { $_ } }
    if ($line -like '  OBJECT_DIR = *') { break }
}
$linkLine = -1
for ($i = 0; $i -lt $ninja.Count; $i++) {
    if ($ninja[$i] -like 'build bin/dg_gameplay_session_trace.exe: CXX_EXECUTABLE_LINKER*') {
        $linkLine = $i; break
    }
}
if ($linkLine -lt 0) { throw "link block for dg_gameplay_session_trace.exe not found" }
$linkLibs = @(); $linkFlags = @()
for ($i = $linkLine; $i -lt [Math]::Min($ninja.Count, $linkLine + 12); $i++) {
    $line = $ninja[$i]
    if ($line -like '  LINK_LIBRARIES = *') { $linkLibs = ($line.Substring('  LINK_LIBRARIES = '.Length) -split '\s+') | Where-Object { $_ } }
    if ($line -like '  FLAGS = *') { $linkFlags = ($line.Substring('  FLAGS = '.Length) -split '\s+') | Where-Object { $_ } }
    if ($line -like '  POST_BUILD = *') { break }
}
$libArgs = @()
foreach ($lib in $linkLibs) {
    if ($lib -like 'lib/*') { $libArgs += (Join-Path $buildDirFull ($lib -replace '/', '\')) } else { $libArgs += $lib }
}
$cxx = "C:\mingw64\bin\c++.exe"
$obj = Join-Path $WorkDir "overkill_probe.obj"
$exe = Join-Path $WorkDir "overkill_probe.exe"
$extraIncludes = @("-I$($candFull -replace '\\','/')/tests/gameplay", "-I$($candFull -replace '\\','/')/src")
& $cxx @cflags @($extraIncludes + $includes) -c $probe -o $obj
if ($LASTEXITCODE -ne 0) { throw "compile failed rc=$LASTEXITCODE" }
& $cxx @linkFlags $obj @libArgs -o $exe
if ($LASTEXITCODE -ne 0) { throw "link failed rc=$LASTEXITCODE" }
& $exe --out $OutJson | Out-Null
if ($LASTEXITCODE -ne 0) { throw "probe run failed rc=$LASTEXITCODE" }
Write-Output "probe written: $OutJson"
