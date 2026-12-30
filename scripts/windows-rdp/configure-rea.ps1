$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

# Minimal OpenCode setup: keep only the workdir AGENTS.md instructions that tell
# the agent how to complete its task. Remove MCP servers (REA's 288 tools bloated
# every prompt), skills, and duplicate instruction files.
$programDataDir = "C:\ProgramData\opencode"

function Remove-OpenCodeExtraConfig {
  param([string]$ConfigPath)
  if (-not (Test-Path -LiteralPath $ConfigPath)) { return }
  try {
    $doc = Get-Content -Raw -LiteralPath $ConfigPath -ErrorAction Stop | ConvertFrom-Json
  } catch {
    return
  }
  if (-not $doc) { return }
  $changed = $false
  foreach ($name in @("mcp", "instructions")) {
    if ($doc.PSObject.Properties[$name]) {
      $doc.PSObject.Properties.Remove($name)
      $changed = $true
    }
  }
  if ($changed) {
    $json = $doc | ConvertTo-Json -Depth 100
    [IO.File]::WriteAllText($ConfigPath, $json, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
  }
}

$configs = @(
  (Join-Path $programDataDir "opencode.json"),
  (Join-Path $env:USERPROFILE ".config\opencode\opencode.json")
)
foreach ($cfg in $configs) {
  Remove-OpenCodeExtraConfig -ConfigPath $cfg
}

$staleItems = @(
  (Join-Path $programDataDir "skills"),
  (Join-Path $programDataDir "AGENTS.md"),
  (Join-Path $env:USERPROFILE ".config\opencode\skills"),
  (Join-Path $env:USERPROFILE ".config\opencode\AGENTS.md")
)
foreach ($item in $staleItems) {
  if (Test-Path -LiteralPath $item) {
    try {
      Remove-Item -LiteralPath $item -Recurse -Force -ErrorAction Stop
    } catch {
      Write-Host "WARNING: could not remove $item : $($_.Exception.Message)"
    }
  }
}

Write-Host "OpenCode trimmed: no MCP servers, skills, or duplicate instruction files; workdir AGENTS.md is the only agent instruction file."
