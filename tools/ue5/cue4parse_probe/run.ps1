param(
    [string]$Paks = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks",
    [string]$Out = "",
    [string]$Mappings = "",
    [string]$Exe = "",
    [string]$Game = "GAME_UE5_8"
)

$ErrorActionPreference = "Stop"
$proj = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($Out)) {
    $Out = [System.IO.Path]::GetFullPath((Join-Path $proj "..\..\..\analysis\gameplay\asset_probe.json"))
}

$dotnet = Get-Command dotnet -ErrorAction SilentlyContinue
if (-not $dotnet) {
    throw "dotnet SDK not found on PATH. Install .NET SDK 10+ (CUE4Parse 1.2.2.202612 targets net10.0)."
}

$probeArgs = @("run", "--project", $proj, "-c", "Release", "--", "--paks", $Paks, "--out", $Out, "--game", $Game)
if (-not [string]::IsNullOrWhiteSpace($Exe)) { $probeArgs += @("--exe", $Exe) }
if (-not [string]::IsNullOrWhiteSpace($Mappings)) { $probeArgs += @("--mappings", $Mappings) }

Write-Host "[run.ps1] dotnet $($probeArgs -join ' ')"
& dotnet @probeArgs
if ($LASTEXITCODE -ne 0) {
    throw "Cue4ParseProbe failed with exit code $LASTEXITCODE"
}
