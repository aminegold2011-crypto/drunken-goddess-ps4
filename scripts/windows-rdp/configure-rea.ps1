$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

# Minimal OpenCode runtime config: remove MCP servers (REA's 288 tools bloated
# every prompt) and duplicate instruction config. Shared skills/notes/memory are
# provisioned separately by install-agent-kit.ps1 into the RDP profile.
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

# Remove only legacy ProgramData instruction/skill copies; the RDP profile's
# deliberate skills bundle and persistent files/memory are deployed later.
$staleItems = @(
  (Join-Path $programDataDir "skills"),
  (Join-Path $programDataDir "AGENTS.md"),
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

Write-Host "OpenCode MCP/duplicate instructions trimmed; shared skills and notes/memory are provisioned by install-agent-kit.ps1."
