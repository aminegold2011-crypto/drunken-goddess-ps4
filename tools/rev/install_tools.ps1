<#
.SYNOPSIS
  Pinned toolchain installer for the p01 decompilation pipeline.

.DESCRIPTION
  Downloads, verifies (SHA-256) and extracts the exact Ghidra and OpenJDK
  builds used for analysis/rev.  Idempotent: existing verified archives are
  reused; existing extracted trees are kept.  Writes rev_tools.json (paths,
  versions, hashes) consumed by run_pipeline.ps1.

  Defaults to C:\dgps4-cache\rev-tools (override with -ToolsRoot or
  $env:DG_REV_TOOLS).  Nothing outside the tool cache is modified.

.EXAMPLE
  pwsh -NoProfile -File tools/rev/install_tools.ps1
#>
[CmdletBinding()]
param(
    [string]$ToolsRoot = $(if ($env:DG_REV_TOOLS) { $env:DG_REV_TOOLS } else { 'C:\dgps4-cache\rev-tools' })
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$pins = @(
    [ordered]@{
        id       = 'jdk'
        version  = 'Temurin 25.0.5.1+2 (OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2)'
        url      = 'https://github.com/adoptium/temurin25-binaries/releases/download/jdk-25.0.5.1%2B2/OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2.zip'
        sha256   = '849d380ab0a64d9098e7d3a2de28beb73841c3b255c8284f019ccd8748c5eb5b'
        archive  = 'OpenJDK25U-jdk_x64_windows_hotspot_25.0.5.1_2.zip'
        dest     = 'jdk'
        homeGlob = 'jdk-25.0.5.1+2'
    },
    [ordered]@{
        id       = 'ghidra'
        version  = 'Ghidra 12.2 PUBLIC build 20261016'
        url      = 'https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip'
        sha256   = '2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67'
        archive  = 'ghidra_12.2_PUBLIC_20261016.zip'
        dest     = 'ghidra'
        homeGlob = 'ghidra_12.2_PUBLIC'
    }
)

function Get-Sha256([string]$Path) {
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash.ToLowerInvariant()
}

New-Item -ItemType Directory -Force -Path $ToolsRoot | Out-Null
$resolved = [ordered]@{
    schema    = 'dgps4.rev.tools/1'
    generated = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    tools_root = (Resolve-Path -LiteralPath $ToolsRoot).Path
    pins      = @()
}

foreach ($pin in $pins) {
    $archivePath = Join-Path $ToolsRoot $pin.archive
    $destDir = Join-Path $ToolsRoot $pin.dest
    $homeDir = Join-Path $destDir $pin.homeGlob

    if (-not (Test-Path -LiteralPath $archivePath)) {
        Write-Host "[install_tools] downloading $($pin.id): $($pin.url)"
        $tmp = "$archivePath.part"
        # GitHub release redirect; TLS 1.2 for Windows PowerShell compatibility.
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $pin.url -OutFile $tmp -UseBasicParsing
        Move-Item -Force -LiteralPath $tmp -Destination $archivePath
    }

    $actual = Get-Sha256 $archivePath
    if ($actual -ne $pin.sha256) {
        throw "[install_tools] SHA-256 mismatch for $($pin.archive): expected $($pin.sha256), got $actual"
    }

    if (-not (Test-Path -LiteralPath $homeDir)) {
        Write-Host "[install_tools] extracting $($pin.archive) -> $destDir"
        New-Item -ItemType Directory -Force -Path $destDir | Out-Null
        Expand-Archive -LiteralPath $archivePath -DestinationPath $destDir -Force
    }
    if (-not (Test-Path -LiteralPath $homeDir)) {
        throw "[install_tools] expected extracted directory missing: $homeDir"
    }

    $entry = [ordered]@{
        id           = $pin.id
        version      = $pin.version
        url          = $pin.url
        archive      = $pin.archive
        sha256       = $pin.sha256
        verified     = $true
        home         = (Resolve-Path -LiteralPath $homeDir).Path
    }
    if ($pin.id -eq 'jdk') {
        $entry.java_exe = Join-Path $entry.home 'bin\java.exe'
        $ver = (& $entry.java_exe -version 2>&1 | Select-Object -First 1).ToString()
        $entry.java_version_output = $ver
    }
    if ($pin.id -eq 'ghidra') {
        $entry.analyze_headless = Join-Path $entry.home 'support\analyzeHeadless.bat'
        if (-not (Test-Path -LiteralPath $entry.analyze_headless)) {
            throw "[install_tools] analyzeHeadless.bat missing under $($entry.home)"
        }
    }
    $resolved.pins += $entry
}

$jdk = $resolved.pins | Where-Object { $_.id -eq 'jdk' }
$ghidra = $resolved.pins | Where-Object { $_.id -eq 'ghidra' }
$resolved.java_home = $jdk.home
$resolved.java_exe = $jdk.java_exe
$resolved.ghidra_home = $ghidra.home
$resolved.analyze_headless = $ghidra.analyze_headless

$jsonPath = Join-Path $ToolsRoot 'rev_tools.json'
$resolved | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $jsonPath -Encoding utf8
Write-Host "[install_tools] verified toolchain -> $jsonPath"
Write-Host "[install_tools] java: $($jdk.java_version_output)"
Write-Host "[install_tools] ghidra: $($ghidra.version)"
