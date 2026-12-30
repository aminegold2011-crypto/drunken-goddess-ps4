# Build the local BINKA (UE Bink Audio 2) ctypes decoder DLL from the vendored
# vgmstream sources in tools/audio/binka. Output is tools/audio/_build/binka.dll
# (ignored by git; no binaries are committed).
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$src = Join-Path $here 'binka'
$out = Join-Path $here '_build'
New-Item -ItemType Directory -Force -Path $out | Out-Null
$sources = @('binka_wrap.c', 'binka_dec.c', 'binka_transform.c') | ForEach-Object { Join-Path $src $_ }
$dll = Join-Path $out 'binka.dll'

if (Get-Command clang-cl -ErrorAction SilentlyContinue) {
    & clang-cl /nologo /O2 /LD "/Fe:$dll" @sources
} elseif (Get-Command cl -ErrorAction SilentlyContinue) {
    & cl /nologo /O2 /LD "/Fe:$dll" @sources
} elseif (Get-Command gcc -ErrorAction SilentlyContinue) {
    & gcc -O2 -shared -o $dll @sources -lm
} else {
    throw 'No C compiler found (need clang-cl, cl, or gcc on PATH).'
}
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $dll)) {
    throw "BINKA decoder build failed (exit $LASTEXITCODE)"
}
Write-Host "built $dll"
