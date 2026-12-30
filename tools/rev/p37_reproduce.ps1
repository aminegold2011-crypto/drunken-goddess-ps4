<#
.SYNOPSIS
Reproduce task p37 UE5.8 runtime/reflection anchors from the original executable.

.DESCRIPTION
End-to-end, deterministic reproduction for p37:
  1. Ensure pinned Temurin JDK 25.0.5.1+2 and Ghidra 12.2 PUBLIC 20261016 are in
     <CacheDir>\rev-tools, downloading from pinned URLs and checking SHA-256.
  2. Verify the original shipping exe (never committed) size + SHA-256.
  3. Import the exe into a temporary Ghidra project with -noanalysis and run
     tools/rev/p37_ghidra/DecompileAnchors.java over tools/rev/ghidra_targets.tsv.
  4. Regenerate tools/rev/pseudocode_excerpts.json from the decompile output.
  5. Regenerate/verify analysis/rev/ue_runtime_anchors.json.
  6. Regenerate/verify docs/rev/ue_runtime_anchors.md.

No original binaries or decompile dumps are written into the repository.
#>
[CmdletBinding()]
param(
    [string]$Exe = 'C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe',
    [string]$CacheDir = 'C:\dgps4-cache',
    [string]$WorkDir = ''
)

$ErrorActionPreference = 'Stop'
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent (Split-Path -Parent $ScriptDir)
$PinsPath = Join-Path $ScriptDir 'p37_tool_pins.json'
$Pins = Get-Content -LiteralPath $PinsPath -Raw -Encoding UTF8 | ConvertFrom-Json
$ToolsDir = Join-Path $CacheDir 'rev-tools'
if (-not $WorkDir) { $WorkDir = Join-Path $CacheDir 'rev-work\p37' }

$ExpectedExeSize = 151393064
$ExpectedExeSha256 = '9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082'

function Get-Sha256Hex {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Invoke-Checked {
    param(
        [string]$Label,
        [string]$FilePath,
        [string[]]$Arguments,
        [string]$LogPath
    )
    $prev = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $FilePath @Arguments *> $LogPath
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prev
    }
    Write-Host "[$Label] exit=$code"
    if (Test-Path -LiteralPath $LogPath) {
        Get-Content -LiteralPath $LogPath | ForEach-Object { Write-Host "  $_" }
    }
    if ($code -ne 0) { throw "$Label failed with exit code $code (log: $LogPath)" }
}

New-Item -ItemType Directory -Force -Path $ToolsDir | Out-Null

if (-not (Test-Path -LiteralPath $Exe)) {
    throw "Original executable not found: $Exe. Run 'python bin\ps4-fetch.py ensure' from the workspace root first."
}
$exeInfo = Get-Item -LiteralPath $Exe
if ($exeInfo.Length -ne $ExpectedExeSize) {
    throw "Original exe size mismatch: $($exeInfo.Length) != $ExpectedExeSize"
}
$exeHash = Get-Sha256Hex $Exe
if ($exeHash -ne $ExpectedExeSha256) {
    throw "Original exe SHA-256 mismatch: $exeHash != $ExpectedExeSha256"
}
Write-Host "[exe] verified $($exeInfo.Length) bytes sha256=$exeHash"

foreach ($d in $Pins.downloads) {
    $zipPath = Join-Path $ToolsDir $d.file
    $extractPath = Join-Path $ToolsDir $d.extract_dir
    if (-not (Test-Path -LiteralPath $zipPath)) {
        Write-Host "[tool] downloading $($d.url)"
        $prev = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        try {
            Invoke-WebRequest -Uri $d.url -OutFile $zipPath -UseBasicParsing
        } finally {
            $ErrorActionPreference = $prev
        }
    }
    $zipInfo = Get-Item -LiteralPath $zipPath
    if ($zipInfo.Length -ne [int64]$d.size) {
        throw "Tool archive size mismatch for $($d.file): $($zipInfo.Length) != $($d.size)"
    }
    $zipHash = Get-Sha256Hex $zipPath
    if ($zipHash -ne $d.sha256) {
        throw "Tool archive SHA-256 mismatch for $($d.file): $zipHash != $($d.sha256)"
    }
    Write-Host "[tool] verified $($d.file) ($($zipInfo.Length) bytes sha256=$zipHash)"
    if (-not (Test-Path -LiteralPath $extractPath)) {
        $tar = Get-Command tar.exe -ErrorAction SilentlyContinue
        if ($tar) {
            & $tar.Source -xf $zipPath -C $ToolsDir
            if ($LASTEXITCODE -ne 0) { throw "tar.exe failed extracting $zipPath" }
        } else {
            Expand-Archive -LiteralPath $zipPath -DestinationPath $ToolsDir -Force
        }
    }
}

$jdkDir = Join-Path $ToolsDir 'jdk-25.0.5.1+2'
$ghidraDir = Join-Path $ToolsDir 'ghidra_12.2_PUBLIC'
$analyzeHeadless = Join-Path $ghidraDir 'support\analyzeHeadless.bat'
$javaExe = Join-Path $jdkDir 'bin\java.exe'
foreach ($p in @($analyzeHeadless, $javaExe)) {
    if (-not (Test-Path -LiteralPath $p)) { throw "Expected pinned tool file missing: $p" }
}

$projDir = Join-Path $WorkDir 'ghidra_proj'
$outDir = Join-Path $WorkDir 'ghidra_out'
Remove-Item -Recurse -Force -Path $projDir, $outDir -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $projDir, $outDir | Out-Null

$env:JAVA_HOME = $jdkDir
$env:GHIDRA_HEADLESS_MAXMEM = '8G'

$targetsTsv = Join-Path $ScriptDir 'ghidra_targets.tsv'
$scriptPath = Join-Path $ScriptDir 'p37_ghidra'
$logPath = Join-Path $WorkDir 'ghidra.log'
$headlessArgs = @(
    $projDir, 'dg_p37',
    '-import', $Exe,
    '-noanalysis',
    '-scriptPath', $scriptPath,
    '-postScript', 'DecompileAnchors.java', $targetsTsv, $outDir,
    '-deleteProject'
)
Invoke-Checked -Label 'ghidra-decompile' -FilePath $analyzeHeadless -Arguments $headlessArgs -LogPath $logPath

$manifestPath = Join-Path $outDir 'manifest.tsv'
if (-not (Test-Path -LiteralPath $manifestPath)) { throw "Ghidra manifest missing: $manifestPath" }
$rows = @(Import-Csv -LiteralPath $manifestPath -Delimiter "`t")
$badRows = @($rows | Where-Object { $_.status -ne 'ok' })
if ($rows.Count -ne 58) { throw "Expected 58 decompile rows, got $($rows.Count)" }
if ($badRows.Count -ne 0) {
    throw "Non-ok decompile rows: $(($badRows | ForEach-Object { $_.key + '=' + $_.status }) -join ', ')"
}
Write-Host "[ghidra-decompile] manifest rows=$($rows.Count) all_ok=true"

Push-Location $RepoRoot
try {
    $excerptsOut = Join-Path $ScriptDir 'pseudocode_excerpts.json'
    Invoke-Checked -Label 'extract-excerpts' -FilePath 'python' -Arguments @(
        '-X', 'utf8', 'tools\rev\p37_extract_pseudocode_excerpts.py',
        '--ghidra-dir', $outDir, '--out', $excerptsOut
    ) -LogPath (Join-Path $WorkDir 'extract_excerpts.log')

    Invoke-Checked -Label 'anchors-generate' -FilePath 'python' -Arguments @(
        '-X', 'utf8', 'tools\rev\ue_runtime_anchors.py'
    ) -LogPath (Join-Path $WorkDir 'anchors_generate.log')

    Invoke-Checked -Label 'anchors-check' -FilePath 'python' -Arguments @(
        '-X', 'utf8', 'tools\rev\ue_runtime_anchors.py', '--check'
    ) -LogPath (Join-Path $WorkDir 'anchors_check.log')

    Invoke-Checked -Label 'doc-generate' -FilePath 'python' -Arguments @(
        '-X', 'utf8', 'tools\rev\p37_build_anchor_doc.py'
    ) -LogPath (Join-Path $WorkDir 'doc_generate.log')

    Invoke-Checked -Label 'doc-check' -FilePath 'python' -Arguments @(
        '-X', 'utf8', 'tools\rev\p37_build_anchor_doc.py', '--check'
    ) -LogPath (Join-Path $WorkDir 'doc_check.log')
} finally {
    Pop-Location
}

Write-Host 'p37 reproduction complete: all checks passed.'
