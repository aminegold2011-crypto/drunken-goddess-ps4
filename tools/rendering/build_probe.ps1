# Build the e09 rendering-probe (.NET 10, CUE4Parse NuGet 1.2.2.202612).
# Usage:
#   pwsh tools/rendering/build_probe.ps1 [-BuildDir C:\dgps4-cache\tools\render_pipeline\probe]
# The probe sources live in tools/rendering/probe; the build happens outside the
# repo (default under C:\dgps4-cache) so no build artifacts enter git.
param(
    [string]$BuildDir = 'C:\dgps4-cache\tools\render_pipeline\probe'
)
$ErrorActionPreference = 'Stop'
if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) { throw "dotnet SDK not found on PATH" }

$srcDir = Join-Path $PSScriptRoot 'probe'
New-Item -ItemType Directory -Force -Path $BuildDir | Out-Null
Copy-Item (Join-Path $srcDir 'Program.cs') (Join-Path $BuildDir 'Program.cs') -Force
Copy-Item (Join-Path $srcDir 'Probe.csproj') (Join-Path $BuildDir 'ProbeE09.csproj') -Force

Push-Location $BuildDir
try {
    dotnet build (Join-Path $BuildDir 'ProbeE09.csproj') -c Release -v q
    if ($LASTEXITCODE -ne 0) { throw "dotnet build failed" }
} finally {
    Pop-Location
}

$dll = Join-Path $BuildDir 'bin\Release\net10.0\ProbeE09.dll'
if (-not (Test-Path $dll)) { throw "probe build did not produce $dll" }
$h = (Get-FileHash $dll -Algorithm SHA256).Hash.ToLowerInvariant()
Write-Output "probe: $dll ($((Get-Item $dll).Length) bytes, sha256 $h)"
