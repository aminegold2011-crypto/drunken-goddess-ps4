param(
    [string]$Paks = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Content\Paks",
    [string]$Out = "analysis\gameplay\blueprint_probe.json",
    [string]$Exe = "",
    [string]$Mappings = "",
    [string]$Game = "GAME_UE5_8"
)

$ErrorActionPreference = "Stop"
$project = Join-Path $PSScriptRoot "BlueprintProbe.csproj"
$argsList = @("run", "--project", $project, "-c", "Release", "--", "--paks", $Paks, "--out", $Out, "--game", $Game)
if ($Exe -ne "") { $argsList += @("--exe", $Exe) }
if ($Mappings -ne "") { $argsList += @("--mappings", $Mappings) }
& dotnet @argsList
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
