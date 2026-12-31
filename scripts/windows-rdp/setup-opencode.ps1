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

  # Always install OpenCode fresh on every RDP: no cached binary, no restored
  # OpenCode CLI/config/state/session data.
  if (Test-Path -LiteralPath $npmPrefix) {
    Remove-Item -LiteralPath $npmPrefix -Recurse -Force -ErrorAction SilentlyContinue
  }
  New-Item -ItemType Directory -Force -Path $npmPrefix | Out-Null
  Write-Host "Installing OpenCode CLI fresh (no cache/state restore)..."
  & npm.cmd install -g --prefix "$npmPrefix" "--allow-scripts=@opencode/cli" "@opencode/cli@latest" 2>&1 | Out-File -LiteralPath $log -Append -Encoding utf8
  if ($LASTEXITCODE -ne 0) { throw "npm install OpenCode CLI failed (exit $LASTEXITCODE)" }
  $opencode = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1

  if (-not $opencode) { throw "opencode executable not found under $npmPrefix" }

  $version = (& $opencode --version 2>&1 | Out-String).Trim()
  if ($LASTEXITCODE -ne 0) { throw "opencode --version failed (exit $LASTEXITCODE)" }

  $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
  foreach ($p in @($nodeDir, $npmPrefix)) {
    if (($machinePath -split ';') -notcontains $p) { $machinePath = "$machinePath;$p" }
  }
  [Environment]::SetEnvironmentVariable("Path", $machinePath, "Machine")

  Write-Host "OpenCode $version ready (minimal instructions only)."
} catch {
  Show-InstallLog
  throw
}
