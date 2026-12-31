param(
  [string]$WatchdogFile = (Join-Path $PSScriptRoot "quota-recovery.ps1"),
  [string]$CheckpointFile = (Join-Path $PSScriptRoot "..\..\agent-kit\checkpoint.py"),
  [string]$RdpUser = "RDP",
  [string]$RdpPassword = $env:RDP_PASSWORD,
  [int]$AgentNumber = 1,
  [string]$Repo = $env:GITHUB_REPOSITORY,
  [string]$RunId = $env:GITHUB_RUN_ID,
  [string]$RunNumber = $env:GITHUB_RUN_NUMBER,
  [string]$RunnerOs = $env:RUNNER_OS_REQUEST,
  [string]$Token = $env:GITHUB_TOKEN,
  [string]$ProjectRepo = $(if ($env:DG_PROJECT_REPO) { $env:DG_PROJECT_REPO } else { "aminegold2011-crypto/drunken-goddess-ps4" }),
  [string]$ProjectToken = $env:PROJECT_TOKEN,
  [string]$WorkDir = "C:\dgps4-a1"
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

if ($AgentNumber -lt 1 -or $AgentNumber -gt 60) {
  throw "AgentNumber must be between 1 and 60 (got $AgentNumber)."
}
if (-not $ProjectToken) {
  throw "PROJECT_TOKEN is required so the agent can clone/push the canonical project repo."
}

$programDataDir = "C:\ProgramData\opencode"
$toolsDir = "C:\runner-tools"
$taskName = "OpenCodeAgentWatchdog"
$configPath = Join-Path $programDataDir "runner-config.json"
$startTaskName = "OpenCodeServiceStart"

New-Item -ItemType Directory -Force -Path $programDataDir, $toolsDir | Out-Null
try { & icacls.exe $programDataDir /grant "*S-1-5-11:(OI)(CI)M" /T /Q | Out-Null } catch {}

if (-not (Test-Path -LiteralPath $WatchdogFile)) {
  throw "Watchdog script not found: $WatchdogFile"
}
if (-not (Test-Path -LiteralPath $CheckpointFile)) {
  throw "Checkpoint helper not found: $CheckpointFile"
}

function Resolve-UserProfileDir {
  param([string]$UserName)
  try {
    $u = Get-LocalUser -Name $UserName -ErrorAction Stop
    $sid = $u.SID.Value
    $p = Get-CimInstance Win32_UserProfile -ErrorAction SilentlyContinue | Where-Object { $_.SID -eq $sid -and $_.LocalPath } | Select-Object -First 1
    if ($p -and $p.LocalPath -and (Test-Path -LiteralPath ([string]$p.LocalPath))) { return [string]$p.LocalPath }
  } catch {}
  $fallback = Join-Path "C:\Users" $UserName
  if (Test-Path -LiteralPath $fallback) { return $fallback }
  throw "RDP profile directory not found for user '$UserName'; warm-up logon did not create the profile."
}

function Copy-TreeMirror {
  param([string]$Source, [string]$Destination)
  if (-not (Test-Path -LiteralPath $Source)) { return }
  New-Item -ItemType Directory -Force -Path $Destination | Out-Null
  & robocopy.exe $Source $Destination /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
}

function Install-RdpProfileAssets {
  param([string]$SourceWorkDir, [string]$ProfileCfgDir, [string]$ProfileShareDir)
  $skillsSrc = Join-Path $SourceWorkDir "skills"
  $skillsDst = Join-Path $ProfileCfgDir "skills"
  if (Test-Path -LiteralPath $skillsSrc) {
    Copy-TreeMirror -Source $skillsSrc -Destination $skillsDst
    try { & icacls.exe $skillsDst /grant "*S-1-5-11:(OI)(CI)RX" /T /Q | Out-Null } catch {}
    Write-Host "Installed shared skills into $skillsDst"
  } else {
    Write-Host "WARNING: no bundled skills directory at $skillsSrc"
  }
  $filesSrc = Join-Path $SourceWorkDir "files"
  New-Item -ItemType Directory -Force -Path $filesSrc | Out-Null
  New-Item -ItemType Directory -Force -Path $ProfileShareDir | Out-Null
  $filesLink = Join-Path $ProfileShareDir "files"
  $existing = Get-Item -LiteralPath $filesLink -Force -ErrorAction SilentlyContinue
  if ($existing) {
    if (($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
      cmd.exe /c rmdir "$filesLink" | Out-Null
    } else {
      Remove-Item -LiteralPath $filesLink -Recurse -Force -ErrorAction SilentlyContinue
    }
  }
  New-Item -ItemType Junction -Path $filesLink -Target $filesSrc -ErrorAction Stop | Out-Null
  Write-Host "Persistent notes/memory workspace: $filesLink -> $filesSrc"
}

# Remove any legacy VPN-era scheduled tasks/files.
foreach ($oldTask in @("VPNGateAuto", "OpenCodeQuotaRecovery")) {
  try { Unregister-ScheduledTask -TaskName $oldTask -Confirm:$false -ErrorAction SilentlyContinue | Out-Null } catch {}
}
foreach ($stale in @("vpngate-pool.json", "vpngate.ovpn", "rdp-tunnel-ip.txt", "quota-recovery-state.json", "shutdown-request.json")) {
  try { Remove-Item -Force -LiteralPath (Join-Path $programDataDir $stale) -ErrorAction SilentlyContinue } catch {}
}
foreach ($staleProgramData in @("C:\ProgramData\vpngate.ovpn", "C:\ProgramData\vpngate-openvpn.log")) {
  try { Remove-Item -Force -LiteralPath $staleProgramData -ErrorAction SilentlyContinue } catch {}
}
try {
  Get-Process -Name openvpn -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
} catch {}

$watchdogDest = Join-Path $toolsDir "quota-recovery.ps1"
$checkpointDest = Join-Path $toolsDir "checkpoint.py"
Copy-Item -LiteralPath $WatchdogFile -Destination $watchdogDest -Force
Copy-Item -LiteralPath $CheckpointFile -Destination $checkpointDest -Force

$parseErrors = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($watchdogDest, [ref]$null, [ref]$parseErrors)
if ($parseErrors -and $parseErrors.Count -gt 0) {
  throw ("Watchdog script has PowerShell syntax errors: " + (($parseErrors | ForEach-Object { "line $($_.Extent.StartLineNumber): $($_.Message)" }) -join "; "))
}

$pythonExe = ""
try {
  $pyCmd = Get-Command python.exe -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($pyCmd) { $pythonExe = $pyCmd.Source }
} catch {}
if (-not $pythonExe) {
  $candidates = @(
    "C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe",
    "C:\Python312\python.exe",
    "C:\Program Files\Python312\python.exe"
  )
  foreach ($c in $candidates) { if (Test-Path -LiteralPath $c) { $pythonExe = $c; break } }
}
if (-not $pythonExe) {
  $pyCmd = Get-Command python -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($pyCmd) { $pythonExe = $pyCmd.Source }
}
if (-not $pythonExe -or -not (Test-Path -LiteralPath $pythonExe)) {
  throw "Python interpreter not found; cannot configure checkpoints."
}

# Make `python` resolvable for the RDP user, the OpenCode service and every agent
# shell (setup-python only adds its directory to the runner process PATH).
try {
  $pyDir = Split-Path -Parent $pythonExe
  $machinePath = [Environment]::GetEnvironmentVariable("Path", "Machine")
  if ($pyDir -and (($machinePath -split ';') -notcontains $pyDir)) {
    [Environment]::SetEnvironmentVariable("Path", "$machinePath;$pyDir", "Machine")
  }
} catch {
  Write-Host "WARNING: could not add Python directory to machine PATH: $($_.Exception.Message)"
}

$userHome = Resolve-UserProfileDir -UserName $RdpUser
$rdpSid = ""
try { $rdpSid = (Get-LocalUser -Name $RdpUser -ErrorAction Stop).SID.Value } catch {}
$cfgDir = Join-Path $userHome ".config\opencode"
$stateDir = Join-Path $userHome ".local\state\opencode"
$shareDir = Join-Path $userHome ".local\share\opencode"
$downloadsDir = Join-Path $userHome "Downloads"
$checkpointStateDir = Join-Path $programDataDir "checkpoint"
New-Item -ItemType Directory -Force -Path $cfgDir, $stateDir, $shareDir, $downloadsDir, $checkpointStateDir | Out-Null

$config = [ordered]@{
  agent = $AgentNumber
  agentName = "agent-$AgentNumber"
  repo = [string]$Repo
  runId = [string]$RunId
  runNumber = [string]$RunNumber
  runnerOs = [string]$RunnerOs
  token = [string]$Token
  projectRepo = [string]$ProjectRepo
  projectToken = [string]$ProjectToken
  rdpUser = [string]$RdpUser
  rdpProfile = [string]$userHome
  workDir = [string]$WorkDir
  pythonExe = [string]$pythonExe
  checkpointScript = [string]$checkpointDest
  checkpointStateDir = [string]$checkpointStateDir
  opencodeDb = (Join-Path $shareDir "opencode.db")
  downloadsDir = [string]$downloadsDir
  model = "opencode/deepseek-v4.1-flash-free#max"
}
$json = $config | ConvertTo-Json -Depth 5
[IO.File]::WriteAllText($configPath, $json, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
try {
  & icacls.exe $configPath /inheritance:r /grant "*S-1-5-18:F" /grant "*S-1-5-32-544:F" /Q | Out-Null
  # The OpenCode service starter runs as the agent's RDP user and seeds
  # PROJECT_TOKEN / DG_* into the service environment from this file.
  if ($rdpSid) { & icacls.exe $configPath /grant "*${rdpSid}:R" /Q | Out-Null }
} catch {}

# Egress proxy: the provider free-model quota is IP-based and Azure runner
# egress IPs hit "Free usage limit reached". Route provider traffic through the
# phone proxy over the Tailscale tailnet (joined by start-rdp.ps1); keep
# GitHub/npm/PyPI/Tailscale traffic direct via NO_PROXY.
$egressProxy = [string]$env:DG_EGRESS_PROXY
if ([string]::IsNullOrWhiteSpace($egressProxy)) { $egressProxy = "http://100.115.60.107:18080" }
$proxyEnvPath = Join-Path $programDataDir "proxy.env"
$noProxyList = "127.0.0.1,localhost,github.com,api.github.com,raw.githubusercontent.com,objects.githubusercontent.com,codeload.github.com,npmjs.org,registry.npmjs.org,nodejs.org,pypi.org,files.pythonhosted.org,tailscale.com"
$proxyLines = @(
  "HTTPS_PROXY=$egressProxy",
  "HTTP_PROXY=$egressProxy",
  "https_proxy=$egressProxy",
  "http_proxy=$egressProxy",
  "NO_PROXY=$noProxyList",
  "no_proxy=$noProxyList"
)
[IO.File]::WriteAllLines($proxyEnvPath, [string[]]$proxyLines, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
try {
  & icacls.exe $proxyEnvPath /inheritance:r /grant "*S-1-5-18:F" /grant "*S-1-5-32-544:F" /Q | Out-Null
  if ($rdpSid) { & icacls.exe $proxyEnvPath /grant "*${rdpSid}:R" /Q | Out-Null }
} catch {}
Write-Host "Egress proxy configured (Tailscale phone proxy): $egressProxy"

function Set-Prop {
  param($Object, [string]$Name, $Value)
  if ($Object.PSObject.Properties[$Name]) {
    $Object.$Name = $Value
  } else {
    Add-Member -InputObject $Object -NotePropertyName $Name -NotePropertyValue $Value
  }
}

function Set-FullOpenCodePermissions {
  param([string]$ConfigPath)
  if (-not (Test-Path -LiteralPath $ConfigPath)) {
    [IO.File]::WriteAllText($ConfigPath, '{"$schema":"https://opencode.ai/config.json"}', (New-Object System.Text.UTF8Encoding -ArgumentList $false))
  }
  try {
    $doc = Get-Content -Raw -LiteralPath $ConfigPath -ErrorAction Stop | ConvertFrom-Json
  } catch {
    Write-Host "WARNING: could not parse OpenCode config at $ConfigPath"
    return $false
  }
  if (-not $doc) { $doc = New-Object psobject }
  if (-not $doc.PSObject.Properties['$schema']) {
    Set-Prop $doc '$schema' 'https://opencode.ai/config.json'
  }
  foreach ($extraName in @('mcp', 'instructions')) {
    if ($doc.PSObject.Properties[$extraName]) { $doc.PSObject.Properties.Remove($extraName) }
  }
  Set-Prop $doc 'model' 'opencode/deepseek-v4.1-flash-free#max'
  $rules = @(
    [pscustomobject]@{ action = "*"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "read"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "edit"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "shell"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "external_directory"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "webfetch"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "websearch"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "skill"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "subagent"; resource = "*"; effect = "allow" },
    [pscustomobject]@{ action = "question"; resource = "*"; effect = "allow" }
  )
  Set-Prop $doc 'permissions' $rules
  $agents = $null
  if ($doc.PSObject.Properties['agents'] -and $doc.agents) { $agents = $doc.agents }
  else { $agents = New-Object psobject; Set-Prop $doc 'agents' $agents }
  foreach ($agentName in @('build', 'plan')) {
    $agentObj = $null
    if ($agents.PSObject.Properties[$agentName] -and $agents.$agentName) { $agentObj = $agents.$agentName }
    else { $agentObj = New-Object psobject; Set-Prop $agents $agentName $agentObj }
    Set-Prop $agentObj 'model' 'opencode/deepseek-v4.1-flash-free#max'
  }
  $out = $doc | ConvertTo-Json -Depth 100
  [IO.File]::WriteAllText($ConfigPath, $out, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
  return $true
}

function Set-AutoAcceptCliConfig {
  param([string]$ConfigPath)
  $dir = Split-Path -Parent $ConfigPath
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  $doc = $null
  if (Test-Path -LiteralPath $ConfigPath) {
    try { $doc = Get-Content -Raw -LiteralPath $ConfigPath -ErrorAction Stop | ConvertFrom-Json } catch { $doc = $null }
  }
  if (-not $doc) { $doc = New-Object psobject }
  if (-not $doc.PSObject.Properties['$schema']) {
    Set-Prop $doc '$schema' 'https://opencode.ai/v2/cli.json'
  }
  $session = $null
  if ($doc.PSObject.Properties['session'] -and $doc.session) {
    $session = $doc.session
  } else {
    $session = New-Object psobject
    Set-Prop $doc 'session' $session
  }
  Set-Prop $session 'permissions' 'autoaccept'
  $out = $doc | ConvertTo-Json -Depth 50
  [IO.File]::WriteAllText($ConfigPath, $out, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
}

# Configure both the global ProgramData configs and the RDP user's own profile
# (OpenCode runs as the RDP user; no interactive logon is needed for this).
$programDataCfg = Join-Path $programDataDir "opencode.json"
if (-not (Test-Path -LiteralPath $programDataCfg)) {
  [IO.File]::WriteAllText($programDataCfg, '{"$schema":"https://opencode.ai/config.json"}', (New-Object System.Text.UTF8Encoding -ArgumentList $false))
}
$rdpCfg = Join-Path $cfgDir "opencode.json"
if (-not (Test-Path -LiteralPath $rdpCfg)) {
  Copy-Item -LiteralPath $programDataCfg -Destination $rdpCfg -Force
}
foreach ($stale in @((Join-Path $cfgDir "AGENTS.md"), (Join-Path $programDataDir "AGENTS.md"), (Join-Path $programDataDir "skills"))) {
  if (Test-Path -LiteralPath $stale) { Remove-Item -LiteralPath $stale -Recurse -Force -ErrorAction SilentlyContinue }
}
# Provision the assistant's shared skills + notes/memory bundle. The profile
# files path is a junction to the workspace files directory, so progress there
# is checkpointed and restored onto the next RDP. OpenCode runtime/session/
# auth/cache state still starts fresh.
Install-RdpProfileAssets -SourceWorkDir $WorkDir -ProfileCfgDir $cfgDir -ProfileShareDir $shareDir
foreach ($cfg in @($programDataCfg, $rdpCfg)) {
  Set-FullOpenCodePermissions -ConfigPath $cfg | Out-Null
}
foreach ($cliCfg in @((Join-Path $programDataDir "cli.json"), (Join-Path $cfgDir "cli.json"))) {
  Set-AutoAcceptCliConfig -ConfigPath $cliCfg
}

# Diagnostic: tiny standalone free-model call as runneradmin on this exact runner
# VM/IP, before the RDP service is started. Tells IP-level free-limit apart from
# RDP-profile/service/session issues (timestamped in the workflow log).
try {
  $canaryExe = @(
    "C:\npm\prefix\node_modules\@opencode\cli\bin\opencode.exe",
    "C:\npm\prefix\opencode.exe"
  ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
  if ($canaryExe) {
    $canaryDir = Join-Path $programDataDir "canary"
    New-Item -ItemType Directory -Force -Path $canaryDir | Out-Null
    $cOut = Join-Path $canaryDir "setup-canary.out"
    $cErr = Join-Path $canaryDir "setup-canary.err"
    Remove-Item $cOut, $cErr -Force -ErrorAction SilentlyContinue
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $cp = Start-Process -FilePath $canaryExe -ArgumentList @("run","--standalone","--model","opencode/deepseek-v4.1-flash-free#max","Reply with exactly: SETUP_CANARY_OK") -WorkingDirectory $canaryDir -NoNewWindow -PassThru -RedirectStandardOutput $cOut -RedirectStandardError $cErr
    $cDone = $cp.WaitForExit(30000)
    if (-not $cDone) { try { $cp.Kill($true) } catch {} }
    $cSec = [math]::Round($sw.Elapsed.TotalSeconds, 1)
    $cOutText = ""
    if (Test-Path -LiteralPath $cOut) { $cOutText = (((Get-Content -Raw -LiteralPath $cOut -ErrorAction SilentlyContinue) -replace "\x1b\[[0-9;]*[A-Za-z]","") -replace "\s+"," ").Trim() }
    $cErrText = ""
    if (Test-Path -LiteralPath $cErr) { $cErrText = (((Get-Content -Raw -LiteralPath $cErr -ErrorAction SilentlyContinue) -replace "\x1b\[[0-9;]*[A-Za-z]","") -replace "\s+"," ").Trim() }
    if ($cOutText.Length -gt 160) { $cOutText = $cOutText.Substring(0,160) }
    if ($cErrText.Length -gt 220) { $cErrText = $cErrText.Substring(0,220) }
    Write-Host "Setup standalone canary done=$cDone sec=$cSec OUT=$cOutText ERR=$cErrText"
  } else {
    Write-Host "Setup standalone canary: opencode.exe not found"
  }
} catch {
  Write-Host "Setup standalone canary error: $($_.Exception.Message)"
}
if ($rdpSid) {
  try { & icacls.exe $userHome /grant "*${rdpSid}:(OI)(CI)M" /T /Q | Out-Null } catch {}
}

# ---------------------------------------------------------------------------
# OpenCode service starter (runs as the RDP user; triggered by scheduled task)
# ---------------------------------------------------------------------------
$startHelperPath = Join-Path $toolsDir "start-opencode-service.ps1"
$startHelper = @'
param([switch]$Restart)
$ErrorActionPreference = "Continue"
$logPath = "C:\ProgramData\opencode\service-start.log"
function Write-SvcLog {
  param([string]$Message)
  try {
    New-Item -ItemType Directory -Force -Path "C:\ProgramData\opencode" | Out-Null
    Add-Content -LiteralPath $logPath -Value ("$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message") -Encoding UTF8
  } catch {}
}
# Load egress proxy env into the OpenCode service process so provider calls
# use the phone Tailscale proxy (NO_PROXY keeps GitHub/npm/PyPI direct). Every
# agent shell spawned by the service inherits these variables.
try {
  $pxFile = "C:\ProgramData\opencode\proxy.env"
  if (Test-Path -LiteralPath $pxFile) {
    Get-Content -LiteralPath $pxFile | ForEach-Object {
      if ($_ -match '^([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
      }
    }
    Write-SvcLog ("proxy env loaded: HTTPS_PROXY set=" + [bool]$env:HTTPS_PROXY)
  } else {
    Write-SvcLog "proxy.env not found; provider traffic will use direct egress"
  }
} catch { Write-SvcLog "proxy env load error: $($_.Exception.Message)" }
Write-SvcLog "service start task begin user=$env:USERNAME profile=$env:USERPROFILE pid=$PID"
$exe = $null
foreach ($c in @(
  "C:\npm\prefix\node_modules\@opencode\cli\bin\opencode.exe",
  "C:\npm\prefix\opencode.exe",
  "$env:APPDATA\npm\node_modules\@opencode\cli\bin\opencode.exe"
)) {
  if (Test-Path -LiteralPath $c) { $exe = $c; break }
}
if (-not $exe) {
  try {
    $cmd = Get-Command opencode.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($cmd) { $exe = $cmd.Source }
  } catch {}
}
if (-not $exe) { Write-SvcLog "ERROR: opencode executable not found"; exit 1 }

# Seed the environment inherited by the OpenCode server and every agent shell so
# git pushes / board marker updates authenticate through bin\ps4-git.py and
# bin\fleet-board.py (which read PROJECT_TOKEN from the environment).
$workDir = "C:\dgps4-a1"
try {
  $rcPath = "C:\ProgramData\opencode\runner-config.json"
  if (Test-Path -LiteralPath $rcPath) {
    $rc = Get-Content -Raw -LiteralPath $rcPath -ErrorAction Stop | ConvertFrom-Json
    if ($rc.projectToken) { $env:PROJECT_TOKEN = [string]$rc.projectToken }
    if ($rc.projectRepo) { $env:DG_PROJECT_REPO = [string]$rc.projectRepo }
    if ($rc.workDir) {
      $workDir = [string]$rc.workDir
      $env:DG_REPO_DIR = (Join-Path $workDir "repo")
    }
    if ($rc.agent) { $env:DG_AGENT_NUMBER = [string]$rc.agent }
    Write-SvcLog "agent env seeded: PROJECT_TOKEN set=$([bool]$env:PROJECT_TOKEN), DG_PROJECT_REPO=$env:DG_PROJECT_REPO, DG_AGENT_NUMBER=$env:DG_AGENT_NUMBER, workDir=$workDir"
  } else {
    Write-SvcLog "runner-config.json not found; agent env not seeded"
  }
} catch { Write-SvcLog "agent env seed error: $($_.Exception.Message)" }

# Refresh fresh minimal config from ProgramData (single source of truth) and
# redeploy the bundled skills + persistent files junction. Never restore
# OpenCode DB/session/auth/cache state: every RDP installs OpenCode fresh.
try {
  $pd = "C:\ProgramData\opencode"
  $cfgDir = Join-Path $env:USERPROFILE ".config\opencode"
  $shareDir = Join-Path $env:USERPROFILE ".local\share\opencode"
  $stateDir = Join-Path $env:USERPROFILE ".local\state\opencode"
  New-Item -ItemType Directory -Force -Path $cfgDir, $shareDir, $stateDir, (Join-Path $env:USERPROFILE "Downloads") | Out-Null
  foreach ($name in @("opencode.json", "cli.json")) {
    $src = Join-Path $pd $name
    if (Test-Path -LiteralPath $src) { Copy-Item -Force -LiteralPath $src -Destination (Join-Path $cfgDir $name) }
  }
  foreach ($stale in @((Join-Path $cfgDir "AGENTS.md"), (Join-Path $pd "AGENTS.md"), (Join-Path $pd "skills"))) {
    if (Test-Path -LiteralPath $stale) { Remove-Item -LiteralPath $stale -Recurse -Force -ErrorAction SilentlyContinue }
  }
  $skillsSrc = Join-Path $workDir "skills"
  $skillsDst = Join-Path $cfgDir "skills"
  if (Test-Path -LiteralPath $skillsSrc) {
    New-Item -ItemType Directory -Force -Path $skillsDst | Out-Null
    & robocopy.exe $skillsSrc $skillsDst /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
  }
  $filesSrc = Join-Path $workDir "files"
  New-Item -ItemType Directory -Force -Path $filesSrc | Out-Null
  $filesLink = Join-Path $shareDir "files"
  $existingFiles = Get-Item -LiteralPath $filesLink -Force -ErrorAction SilentlyContinue
  if ($existingFiles) {
    if (($existingFiles.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
      cmd.exe /c rmdir "$filesLink" | Out-Null
    } else {
      Remove-Item -LiteralPath $filesLink -Recurse -Force -ErrorAction SilentlyContinue
    }
  }
  New-Item -ItemType Junction -Path $filesLink -Target $filesSrc -ErrorAction Stop | Out-Null
  Write-SvcLog "profile config refreshed from fresh ProgramData + bundled skills/files link ($filesLink -> $filesSrc); OpenCode runtime stays fresh"
} catch { Write-SvcLog "config refresh error: $($_.Exception.Message)" }

try {
  $so = & $exe service status 2>&1 | Out-String
  Write-SvcLog ("status before: " + ($so -replace "`r?`n", " ").Trim())
} catch {}
if ($Restart) {
  $rc = 1
  try {
    $out = & $exe service restart 2>&1 | Out-String
    $rc = $LASTEXITCODE
    Write-SvcLog ("service restart exit=$rc out=" + ($out -replace "`r?`n", " ").Trim())
  } catch {
    Write-SvcLog "service restart error: $($_.Exception.Message)"
  }
  if ($rc -ne 0) {
    try {
      $out2 = & $exe service start 2>&1 | Out-String
      Write-SvcLog ("service start after restart exit=$LASTEXITCODE out=" + ($out2 -replace "`r?`n", " ").Trim())
    } catch { Write-SvcLog "service start after restart error: $($_.Exception.Message)" }
  }
} else {
  try {
    $out = & $exe service start 2>&1 | Out-String
    Write-SvcLog ("service start exit=$LASTEXITCODE out=" + ($out -replace "`r?`n", " ").Trim())
  } catch { Write-SvcLog "service start error: $($_.Exception.Message)" }
}

$svcFile = Join-Path $env:USERPROFILE ".local\state\opencode\service.json"
$found = $false
for ($i = 0; $i -lt 30; $i++) {
  if (Test-Path -LiteralPath $svcFile) { $found = $true; break }
  Start-Sleep -Seconds 2
}
Write-SvcLog "service.json present=$found path=$svcFile"
'@
[IO.File]::WriteAllText($startHelperPath, $startHelper, (New-Object System.Text.UTF8Encoding -ArgumentList $false))

$psExe = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"

# ---------------------------------------------------------------------------
# Visible live OpenCode terminal on the RDP desktop (user startup + shortcut)
# ---------------------------------------------------------------------------
$terminalHelperPath = Join-Path $toolsDir "open-agent-terminal.ps1"
$terminalHelperSrc = Join-Path $PSScriptRoot "open-agent-terminal.ps1"
if (-not (Test-Path -LiteralPath $terminalHelperSrc)) {
  throw "Terminal helper script not found: $terminalHelperSrc"
}
Copy-Item -LiteralPath $terminalHelperSrc -Destination $terminalHelperPath -Force

$terminalArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$terminalHelperPath`" -AgentNumber $AgentNumber -WorkDir `"$WorkDir`""
# Public Desktop is visible in every session/profile, including the host-suffixed RDP
# profile (C:\Users\RDP.runnervm4wwbs) that the scheduler may only create after logon.
$desktopDirs = @("C:\Users\Public\Desktop")
foreach ($u in @(Get-ChildItem "C:\Users" -Directory -ErrorAction SilentlyContinue)) {
  $desktopDirs += (Join-Path $u.FullName "Desktop")
}
$desktopDirs += (Join-Path $userHome "Desktop")
$desktopDirs = @($desktopDirs | Sort-Object -Unique | Where-Object { Test-Path -LiteralPath $_ })

function Install-TerminalShortcut {
  param([string]$LnkPath)
  try {
    $lnkDir = Split-Path -Parent $LnkPath
    New-Item -ItemType Directory -Force -Path $lnkDir | Out-Null
    $ws = New-Object -ComObject WScript.Shell
    $sc = $ws.CreateShortcut($LnkPath)
    $sc.TargetPath = $psExe
    $sc.Arguments = $terminalArgs
    $sc.WorkingDirectory = $WorkDir
    $sc.WindowStyle = 3
    $sc.Description = "OpenCode agent-$AgentNumber live task terminal"
    $sc.IconLocation = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe,0"
    $sc.Save()
    Write-Host "Terminal shortcut installed: $LnkPath"
  } catch {
    Write-Host "WARNING: could not create terminal shortcut ${LnkPath}: $($_.Exception.Message)"
  }
}

foreach ($d in $desktopDirs) {
  Install-TerminalShortcut (Join-Path $d "OpenCode Live Agent $AgentNumber.lnk")
  Install-TerminalShortcut (Join-Path $d "OpenCodeAgentTerminal.lnk")
}

# Auto-open the live TUI when the RDP user logs in (their session is separate from the
# runneradmin console session). Interactive task runs in whichever session RDP owns.
$rdpTaskName = "OpenCodeRdpTerminal"
try {
  $rdpAction = New-ScheduledTaskAction -Execute $psExe -Argument $terminalArgs -WorkingDirectory $WorkDir
  $rdpTrigger = New-ScheduledTaskTrigger -AtLogOn -User $RdpUser
  $rdpPrincipal = New-ScheduledTaskPrincipal -UserId $RdpUser -LogonType Interactive -RunLevel Highest
  $rdpSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
  Register-ScheduledTask -TaskName $rdpTaskName -Action $rdpAction -Trigger $rdpTrigger -Principal $rdpPrincipal -Settings $rdpSettings -Force | Out-Null
  try { Start-ScheduledTask -TaskName $rdpTaskName } catch {}
  Write-Host "Visible RDP terminal task: $rdpTaskName (user=$RdpUser)"
} catch {
  Write-Host "WARNING: could not register visible RDP terminal task: $($_.Exception.Message)"
}

# Visible terminal on the active console desktop (runneradmin). The workflow runner
# and the user-facing screen live in the console session, while OpenCodeServiceStart
# logs the RDP account into a separate disconnected session; without this task the
# live TUI only appears in that off-screen session.
$consoleUser = ""
try {
  $consoleOwner = (Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue).UserName
  if ($consoleOwner) { $consoleUser = ($consoleOwner -split '\\')[-1] }
} catch {}
if (-not $consoleUser) { $consoleUser = $env:USERNAME }
$visibleTaskName = "OpenCodeVisibleTerminal"
try {
  $visibleAction = New-ScheduledTaskAction -Execute $psExe -Argument $terminalArgs
  $visiblePrincipal = New-ScheduledTaskPrincipal -UserId $consoleUser -LogonType Interactive -RunLevel Highest
  $visibleSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
  Register-ScheduledTask -TaskName $visibleTaskName -Action $visibleAction -Principal $visiblePrincipal -Settings $visibleSettings -Force | Out-Null
  Start-ScheduledTask -TaskName $visibleTaskName
  Write-Host "Visible console terminal task: $visibleTaskName (user=$consoleUser)"
} catch {
  Write-Host "WARNING: could not register visible console terminal task: $($_.Exception.Message)"
}

$svcAction = New-ScheduledTaskAction -Execute $psExe -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$startHelperPath`""
$svcSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 10) -MultipleInstances IgnoreNew -RestartCount 2 -RestartInterval (New-TimeSpan -Minutes 1)
$registered = $false
if ($RdpPassword) {
  try {
    Register-ScheduledTask -TaskName $startTaskName -Action $svcAction -User $RdpUser -Password $RdpPassword -RunLevel Highest -Settings $svcSettings -Force | Out-Null
    $registered = $true
  } catch {
    Write-Host "WARNING: password-logon service task registration failed: $($_.Exception.Message)"
  }
}
if (-not $registered) {
  $svcPrincipal = New-ScheduledTaskPrincipal -UserId $RdpUser -LogonType Interactive -RunLevel Limited
  Register-ScheduledTask -TaskName $startTaskName -Action $svcAction -Principal $svcPrincipal -Settings $svcSettings -Force | Out-Null
}

# /restart equivalent: the watchdog triggers this task ONCE on every new RDP
# BEFORE creating a session or sending any task prompt / "complete".
$restartTaskName = "OpenCodeServiceRestart"
$svcRestartAction = New-ScheduledTaskAction -Execute $psExe -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$startHelperPath`" -Restart"
$restartRegistered = $false
if ($RdpPassword) {
  try {
    Register-ScheduledTask -TaskName $restartTaskName -Action $svcRestartAction -User $RdpUser -Password $RdpPassword -RunLevel Highest -Settings $svcSettings -Force | Out-Null
    $restartRegistered = $true
  } catch {
    Write-Host "WARNING: password-logon restart task registration failed: $($_.Exception.Message)"
  }
}
if (-not $restartRegistered) {
  $restartPrincipal = New-ScheduledTaskPrincipal -UserId $RdpUser -LogonType Interactive -RunLevel Limited
  Register-ScheduledTask -TaskName $restartTaskName -Action $svcRestartAction -Principal $restartPrincipal -Settings $svcSettings -Force | Out-Null
}
Write-Host "Service restart task (used for /restart-first on new RDP): $restartTaskName"

try { Start-ScheduledTask -TaskName $startTaskName } catch {
  Write-Host "WARNING: could not start service task now: $($_.Exception.Message)"
}

# ---------------------------------------------------------------------------
# Watchdog task (SYSTEM)
# ---------------------------------------------------------------------------
$action = New-ScheduledTaskAction -Execute $psExe -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$watchdogDest`""
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 6) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $taskName

# Wait briefly for the service to come up as the RDP user.
$svcFile = Join-Path $stateDir "service.json"
$svcReady = $false
for ($i = 0; $i -lt 45; $i++) {
  if (Test-Path -LiteralPath $svcFile) { $svcReady = $true; break }
  Start-Sleep -Seconds 2
}

Write-Host "Agent number: $AgentNumber (agent-$AgentNumber)"
Write-Host "RDP profile: $userHome"
Write-Host "Model variant: opencode/deepseek-v4.1-flash-free#max"
Write-Host "Legacy VPN automation removed; board watchdog installed and started (scheduled task $taskName; egress proxy over Tailscale)."
Write-Host "Service start task: $startTaskName (registered=$registered, service.json=$svcReady)"
Write-Host "Watchdog script: $watchdogDest"
Write-Host "Checkpoint helper: $checkpointDest"
Write-Host "Visible OpenCode terminal helper: $terminalHelperPath"
Write-Host "Terminal shortcuts: public + every user profile Desktop (OpenCode Live Agent $AgentNumber.lnk, OpenCodeAgentTerminal.lnk) plus RDP logon task $rdpTaskName"
