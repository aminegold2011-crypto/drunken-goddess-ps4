#requires -Version 5.1
<#
.SYNOPSIS
  Wrapper for tools/ci/validate_repo.py (Windows PowerShell 5.1 and PowerShell 7+).
.DESCRIPTION
  Runs the unified host verification runner from anywhere. ASCII-only script.
.EXAMPLE
  pwsh -NoProfile -File tools\ci\validate_repo.ps1
  powershell -ExecutionPolicy Bypass -File tools\ci\validate_repo.ps1 --quick
#>
$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "../..")).Path

$py = $null
if ($env:PYTHON) {
    $py = $env:PYTHON
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $py = "python"
} elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
    $py = "python3"
} else {
    Write-Error "python/python3 not found on PATH (set PYTHON to override)"
    exit 127
}

& $py (Join-Path $PSScriptRoot "validate_repo.py") --root $repoRoot @args
exit $LASTEXITCODE
