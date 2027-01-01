# End-to-end raw extraction/analysis run for task e09.
# Usage:
#   pwsh tools/rendering/run_dump.ps1 -ProbeDll <path\to\ProbeE09.dll>
# Original game files are read in place from C:\dgps4-cache\original; raw
# outputs go to -CacheDir (never committed). The committed outputs are:
#   analysis/rendering/render_sources.json   (small derived config/hash manifest)
#   analysis/rendering/features.json         (derived rendering inventory)
param(
    [Parameter(Mandatory = $true)][string]$ProbeDll,
    [string]$PaksDir = 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks',
    [string]$GameExe = 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe',
    [string]$CacheDir = 'C:\dgps4-cache\tools\render_pipeline',
    [string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path $ProbeDll)) { throw "probe dll not found: $ProbeDll" }
if (-not (Test-Path $PaksDir)) { throw "paks dir not found: $PaksDir" }

New-Item -ItemType Directory -Force -Path $CacheDir | Out-Null
$usmap = Join-Path $CacheDir 'game.usmap'
$filelist = Join-Path $CacheDir 'filelist.txt'
$allPaths = Join-Path $CacheDir 'allpaths.txt'
$dump = Join-Path $CacheDir 'render_dump_all.jsonl'
$extractDir = Join-Path $CacheDir 'extract'
$shaderDir = Join-Path $CacheDir 'shaderfiles'

$env:DG_PAKS_DIR = $PaksDir

if (-not (Test-Path $usmap)) {
    if (-not (Test-Path $GameExe)) { throw "usmap missing and game exe not found: $GameExe" }
    $env:DG_USMAP = $usmap
    dotnet $ProbeDll usmap 5_8 $GameExe $usmap
    if ($LASTEXITCODE -ne 0) { throw "usmap generation failed" }
}
$env:DG_USMAP = $usmap

dotnet $ProbeDll list 5_8 $filelist
if ($LASTEXITCODE -ne 0) { throw "probe list failed" }

$pkgs = Get-Content $filelist | Where-Object { $_ -match '\.(uasset|umap)$' }
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines($allPaths, [string[]]$pkgs, $utf8NoBom)
Write-Output "packages: $($pkgs.Count)"

dotnet $ProbeDll dumpall 5_8 $allPaths $dump
if ($LASTEXITCODE -ne 0) { throw "probe dumpall failed" }

foreach ($ext in @('.ini', '.uproject')) {
    New-Item -ItemType Directory -Force -Path $extractDir | Out-Null
    dotnet $ProbeDll extract 5_8 $ext $extractDir
    if ($LASTEXITCODE -ne 0) { throw "probe extract $ext failed" }
}
New-Item -ItemType Directory -Force -Path $shaderDir | Out-Null
foreach ($ext in @('.bin', '.ushaderbytecode', '.stinfo')) {
    dotnet $ProbeDll extract 5_8 $ext $shaderDir
    if ($LASTEXITCODE -ne 0) { throw "probe extract $ext failed" }
}

$uproject = Join-Path $extractDir 'PUKEY_GODDESS_SHOT_TRICK\PUKEY_GODDESS_SHOT_TRICK.uproject'
$configDir = Join-Path $extractDir 'PUKEY_GODDESS_SHOT_TRICK\Config'
$analysisDir = Join-Path $RepoRoot 'analysis\rendering'
New-Item -ItemType Directory -Force -Path $analysisDir | Out-Null
$sources = Join-Path $analysisDir 'render_sources.json'
$features = Join-Path $analysisDir 'features.json'

python (Join-Path $PSScriptRoot 'collect_sources.py') `
    --uproject $uproject --config-dir $configDir --shader-dir $shaderDir --pak-dir $PaksDir --out $sources
if ($LASTEXITCODE -ne 0) { throw "collect_sources failed" }

python (Join-Path $PSScriptRoot 'aggregate_rendering.py') --dump $dump --sources $sources --filelist $filelist --out $features
if ($LASTEXITCODE -ne 0) { throw "aggregate_rendering failed" }

$assetProbe = Join-Path $RepoRoot 'analysis\gameplay\asset_probe.json'
$verifyArgs = @('--features', $features, '--sources', $sources, '--dump', $dump, '--filelist', $filelist)
if (Test-Path $assetProbe) { $verifyArgs += @('--asset-probe', $assetProbe) }
python (Join-Path $PSScriptRoot 'verify_features.py') @verifyArgs
if ($LASTEXITCODE -ne 0) { throw "verify_features failed" }
