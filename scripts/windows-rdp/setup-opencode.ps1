$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$root = "C:\runner-tools"
$logs = "$root\logs"
$npmPrefix = "C:\npm\prefix"
$log = "$logs\install-opencode.log"
New-Item -ItemType Directory -Force $root, $logs, $npmPrefix | Out-Null

function Show-InstallLog {
  if (Test-Path $log) {
    Get-Content -LiteralPath $log -Tail 40 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }
  }
}

try {
  $nodeDir = Split-Path -Parent (Get-Command node).Source
  Set-Content -Path "$root\node-dir.txt" -Value $nodeDir -Encoding ascii
  $env:PATH = "$npmPrefix;$nodeDir;$env:PATH"

  $candidates = @(
    (Join-Path $npmPrefix "opencode.cmd"),
    (Join-Path $npmPrefix "opencode.ps1"),
    (Join-Path $npmPrefix "opencode.exe"),
    (Join-Path $npmPrefix "node_modules\@opencode\cli\bin\opencode.exe")
  )

  $agentNum = "$env:DG_AGENT_NUMBER".Trim()
  $noRea = ($agentNum -eq "20")
  $reaEntry = Join-Path $npmPrefix "node_modules\rea-agents\scripts\rea.mjs"

  # Always install OpenCode CLI (and REA unless agent-20 minimal test) fresh on
  # every RDP: no cached binary, no restored OpenCode CLI/config/state/session data.
  if (Test-Path -LiteralPath $npmPrefix) {
    Remove-Item -LiteralPath $npmPrefix -Recurse -Force -ErrorAction SilentlyContinue
  }
  New-Item -ItemType Directory -Force -Path $npmPrefix | Out-Null
  if ($noRea) {
    Write-Host "Installing OpenCode CLI fresh (agent-20 minimal test: no REA/MCP, no skills; no cache/state restore)..."
    $npmArgs = @("install", "-g", "--prefix", "$npmPrefix", "--allow-scripts=@opencode/cli", "@opencode/cli@latest")
  } else {
    Write-Host "Installing OpenCode CLI and REA fresh (no cache/state restore)..."
    $npmArgs = @("install", "-g", "--prefix", "$npmPrefix", "--allow-scripts=@opencode/cli", "@opencode/cli@latest", "rea-agents@latest")
  }
  & npm.cmd @npmArgs 2>&1 | Out-File -LiteralPath $log -Append -Encoding utf8
  if ($LASTEXITCODE -ne 0) { throw "npm install OpenCode CLI failed (exit $LASTEXITCODE)" }
  $opencode = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1

  if (-not $opencode) { throw "opencode executable not found under $npmPrefix" }
  if (-not $noRea -and -not (Test-Path -LiteralPath $reaEntry)) { throw "rea-agents entry not found at $reaEntry" }

  $version = (& $opencode --version 2>&1 | Out-String).Trim()
  if ($LASTEXITCODE -ne 0) { throw "opencode --version failed (exit $LASTEXITCODE)" }

  $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
  foreach ($p in @($nodeDir, $npmPrefix)) {
    if (($machinePath -split ';') -notcontains $p) { $machinePath = "$machinePath;$p" }
  }
  [Environment]::SetEnvironmentVariable("Path", $machinePath, "Machine")

  if ($noRea) {
    Write-Host "OpenCode $version ready (agent-20 minimal: no REA/MCP, no skills)."
  } else {
    Write-Host "OpenCode $version + REA ready."
  }
} catch {
  Show-InstallLog
  throw
}
