param(
    [string]$Paks = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks",
    [string]$OutRoot = "",
    [string]$Manifest = "",
    [string]$Mappings = "",
    [string]$Exe = "",
    [string]$Game = "GAME_UE5_8",
    [int]$Jobs = 0,
    [string]$Filter = "",
    [int]$Limit = 0,
    [switch]$KeepExisting
)

$ErrorActionPreference = "Stop"
$proj = $PSScriptRoot
$repoRoot = [System.IO.Path]::GetFullPath((Join-Path $proj "..\..\.."))

if ([string]::IsNullOrWhiteSpace($OutRoot)) {
    $OutRoot = "C:\dgps4-cache\extracted\cooked_json"
}
if ([string]::IsNullOrWhiteSpace($Manifest)) {
    $Manifest = Join-Path $repoRoot "analysis\gameplay\cooked_export_manifest.json"
}

$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if (-not $dotnet) {
    throw "dotnet SDK not found on PATH. Install .NET SDK 10+ (CUE4Parse 1.2.2.202612 targets net10.0)."
}

$exportArgs = @("run", "--project", $proj, "-c", "Release", "--",
    "--paks", $Paks, "--out-root", $OutRoot, "--manifest", $Manifest, "--game", $Game)
if (-not [string]::IsNullOrWhiteSpace($Exe)) { $exportArgs += @("--exe", $Exe) }
if (-not [string]::IsNullOrWhiteSpace($Mappings)) { $exportArgs += @("--mappings", $Mappings) }
if ($Jobs -gt 0) { $exportArgs += @("--jobs", "$Jobs") }
if (-not [string]::IsNullOrWhiteSpace($Filter)) { $exportArgs += @("--filter", $Filter) }
if ($Limit -gt 0) { $exportArgs += @("--limit", "$Limit") }
if ($KeepExisting) { $exportArgs += "--keep-existing" }

Write-Host "[run.ps1] dotnet $($exportArgs -join ' ')"
& dotnet @exportArgs
if ($LASTEXITCODE -ne 0) {
    throw "CookedJsonExport failed with exit code $LASTEXITCODE"
}
