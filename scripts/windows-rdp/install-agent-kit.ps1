param(
  [string]$KitDir = "",
  [string]$Repo = "aminegold2011-crypto/drunken-goddess-ps4",
  [string]$Ref = "main",
  [string]$RdpUser = "RDP",
  [string]$WorkDir = "C:\dgps4-a1",
  [switch]$SkillsOnly,
  [switch]$NoSkills,
  [switch]$NoMcp,
  [switch]$ReaSkillOnly
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

$kitDest = $WorkDir
$programDataDir = "C:\ProgramData\opencode"
$toolsDir = "C:\runner-tools"
$loginScriptPath = Join-Path $toolsDir "rdp-agent-login.ps1"

function Resolve-RdpProfileDir {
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
  New-Item -ItemType Directory -Force -Path $Destination | Out-Null
  & robocopy.exe $Source $Destination /MIR /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy failed (exit $LASTEXITCODE): $Source -> $Destination" }
}

function Install-ProfileSkills {
  param([string]$SourceSkills, [string]$ProfileCfgDir)
  if (-not (Test-Path -LiteralPath $SourceSkills)) { return }
  $dest = Join-Path $ProfileCfgDir "skills"
  Copy-TreeMirror -Source $SourceSkills -Destination $dest
  try { & icacls.exe $dest /grant "*S-1-5-11:(OI)(CI)RX" /T /Q | Out-Null } catch {}
  Write-Host "Installed OpenCode skills: $dest"
}

function Install-ProfileShareFiles {
  param([string]$SourceShare, [string]$ProfileDir)
  $shareDir = Join-Path $ProfileDir ".local\share\opencode"
  New-Item -ItemType Directory -Force -Path $shareDir | Out-Null
  $filesDir = Join-Path $shareDir "files"
  $existing = Get-Item -LiteralPath $filesDir -Force -ErrorAction SilentlyContinue
  if ($existing -and (($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
    cmd.exe /c rmdir "$filesDir" | Out-Null
    Write-Host "Removed legacy OpenCode profile files junction: $filesDir"
    $existing = $null
  }
  if ($SourceShare -and (Test-Path -LiteralPath $SourceShare)) {
    Copy-TreeMirror -Source $SourceShare -Destination $filesDir
    try { & icacls.exe $filesDir /grant "*S-1-5-11:(OI)(CI)M" /T /Q | Out-Null } catch {}
    $shareCount = @(Get-ChildItem -LiteralPath $filesDir -Recurse -File -ErrorAction SilentlyContinue).Count
    Write-Host "Provisioned OpenCode profile share folder from repo snapshot: $filesDir ($shareCount files)"
  } else {
    New-Item -ItemType Directory -Force -Path $filesDir | Out-Null
    Write-Host "WARNING: repo share snapshot not found at '$SourceShare'; created empty profile share folder: $filesDir"
  }
}

function Resolve-KitDir {
  param([string]$Requested, [string]$Repository, [string]$Branch)
  if ($Requested -and (Test-Path (Join-Path $Requested "AGENTS.md"))) {
    return (Resolve-Path -LiteralPath $Requested).Path
  }
  if ($env:GITHUB_WORKSPACE) {
    foreach ($candidate in @((Join-Path (Join-Path $env:GITHUB_WORKSPACE "project") "agent-kit"), (Join-Path $env:GITHUB_WORKSPACE "agent-kit"))) {
      if (Test-Path (Join-Path $candidate "AGENTS.md")) { return $candidate }
    }
  }
  Write-Host "Downloading agent kit from $Repository@$Branch ..."
  $zipPath = Join-Path $env:TEMP ("agent-kit-repo-" + [guid]::NewGuid().ToString("N") + ".zip")
  $extractDir = Join-Path $env:TEMP ("agent-kit-repo-" + [guid]::NewGuid().ToString("N"))
  Invoke-WebRequest -Uri "https://codeload.github.com/$Repository/zip/refs/heads/$Branch" -OutFile $zipPath -UseBasicParsing -TimeoutSec 120
  New-Item -ItemType Directory -Force -Path $extractDir | Out-Null
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [System.IO.Compression.ZipFile]::ExtractToDirectory($zipPath, $extractDir)
  $kit = Get-ChildItem -Path $extractDir -Directory |
    ForEach-Object { Join-Path $_.FullName "agent-kit" } |
    Where-Object { Test-Path (Join-Path $_ "AGENTS.md") } |
    Select-Object -First 1
  if (-not $kit) { throw "agent-kit folder not found in downloaded repository archive." }
  return $kit
}

function Set-Prop {
  param($Object, [string]$Name, $Value)
  if ($Object.PSObject.Properties[$Name]) {
    $Object.$Name = $Value
  } else {
    Add-Member -InputObject $Object -NotePropertyName $Name -NotePropertyValue $Value
  }
}

function Update-OpenCodeConfig {
  param([string]$ConfigPath, [string]$InstructionFile = "", [switch]$NoMcp)
  $dir = Split-Path -Parent $ConfigPath
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  $doc = $null
  if (Test-Path $ConfigPath) {
    try { $doc = Get-Content -Raw -LiteralPath $ConfigPath | ConvertFrom-Json } catch { $doc = $null }
  }
  if (-not $doc) { $doc = New-Object psobject }
  if (-not $doc.PSObject.Properties['$schema']) {
    Set-Prop $doc '$schema' 'https://opencode.ai/config.json'
  }
  # Skills + MCP provisioning only: keep the REA MCP config written by
  # configure-rea.ps1. If a target config lacks it, carry mcp over from the
  # ProgramData config. With -NoMcp remove/disallow mcp entirely.
  if ($NoMcp) {
    if ($doc.PSObject.Properties['mcp']) { $doc.PSObject.Properties.Remove('mcp') }
  } else {
    $hasMcp = ($doc.PSObject.Properties['mcp'] -and $doc.mcp)
    $programDataConfig = Join-Path $programDataDir 'opencode.json'
    if (-not $hasMcp -and $ConfigPath -ne $programDataConfig -and (Test-Path -LiteralPath $programDataConfig)) {
      try {
        $srcDoc = Get-Content -Raw -LiteralPath $programDataConfig | ConvertFrom-Json
        if ($srcDoc -and $srcDoc.PSObject.Properties['mcp'] -and $srcDoc.mcp) {
          Set-Prop $doc 'mcp' $srcDoc.mcp
        }
      } catch {}
    }
  }
  foreach ($extraName in @('instructions')) {
    if ($doc.PSObject.Properties[$extraName]) { $doc.PSObject.Properties.Remove($extraName) }
  }
  Set-Prop $doc 'model' 'opencode/deepseek-v4.1-flash-free#max'
  Set-Prop $doc 'default_agent' 'build'
  $permissionRules = @(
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
  Set-Prop $doc 'permissions' $permissionRules
  $agents = $null
  if ($doc.PSObject.Properties['agents'] -and $doc.agents) {
    $agents = $doc.agents
  } else {
    $agents = New-Object psobject
    Set-Prop $doc 'agents' $agents
  }
  foreach ($agentName in @('build', 'plan')) {
    $agentObj = $null
    if ($agents.PSObject.Properties[$agentName] -and $agents.$agentName) {
      $agentObj = $agents.$agentName
    } else {
      $agentObj = New-Object psobject
      Set-Prop $agents $agentName $agentObj
    }
    Set-Prop $agentObj 'model' 'opencode/deepseek-v4.1-flash-free#max'
  }
  $json = $doc | ConvertTo-Json -Depth 100
  [IO.File]::WriteAllText($ConfigPath, $json, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
}

function Update-OpenCodeCliConfig {
  param([string]$ConfigPath)
  $dir = Split-Path -Parent $ConfigPath
  New-Item -ItemType Directory -Force -Path $dir | Out-Null
  $doc = $null
  if (Test-Path $ConfigPath) {
    try { $doc = Get-Content -Raw -LiteralPath $ConfigPath | ConvertFrom-Json } catch { $doc = $null }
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
  $json = $doc | ConvertTo-Json -Depth 50
  [IO.File]::WriteAllText($ConfigPath, $json, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
}

$sourceKit = Resolve-KitDir -Requested $KitDir -Repository $Repo -Branch $Ref
Write-Host "Provisioning from $sourceKit (SkillsOnly=$([bool]$SkillsOnly)) ..."

if ($SkillsOnly) {
  # Skills + MCP only: leave the workspace empty (no agent kit, repo, board,
  # task/progress files, AGENTS.md, helpers or checkpoint restore content).
  New-Item -ItemType Directory -Force -Path $kitDest | Out-Null
  Write-Host "Skills-only mode: workspace $kitDest left empty (minimal provisioning only; no restore)."
} else {
  if (-not (Test-Path -LiteralPath $kitDest)) {
    Copy-Item -LiteralPath $sourceKit -Destination $kitDest -Recurse -Force
  } else {
    # robocopy mirror avoids failing when the kit directory is in use (e.g. OpenCode cwd).
    Copy-TreeMirror -Source $sourceKit -Destination $kitDest
  }
  # The kit carries agent rules, helpers, skills, project context and the repo
  # share snapshot (files\). Skills and the share snapshot are copied into the
  # RDP profile below; do not keep a duplicate workspace files\ mirror. The
  # canonical repo clone carries the same share snapshot at repo\agent-kit\files.
  $workspaceFiles = Join-Path $kitDest "files"
  if (Test-Path -LiteralPath $workspaceFiles) {
    Remove-Item -LiteralPath $workspaceFiles -Recurse -Force -ErrorAction SilentlyContinue
  }
  Write-Host "Workspace directory: $kitDest"

  # Keep the historical C:\agent-kit path working for docs/tasks that mention it,
  # while OpenCode sessions run in the per-agent WorkDir (unique project ID).
  $kitAlias = "C:\agent-kit"
  if ($kitDest -ne $kitAlias) {
    try {
      $existingAlias = Get-Item -LiteralPath $kitAlias -Force -ErrorAction SilentlyContinue
      if ($existingAlias -and (($existingAlias.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
        cmd.exe /c rmdir "$kitAlias" | Out-Null
      }
    } catch {}
    if (-not (Test-Path -LiteralPath $kitAlias)) {
      New-Item -ItemType Junction -Path $kitAlias -Target $kitDest -ErrorAction Stop | Out-Null
      Write-Host "Workspace alias: $kitAlias -> $kitDest"
    } else {
      Write-Host "WARNING: $kitAlias already exists and is not a junction; leaving it unchanged"
    }
  }

  # The canonical repo is cloned separately into $kitDest\repo by ps4-git.py; the kit
  # only carries agent rules, helpers, skill and project context.
  New-Item -ItemType Directory -Force -Path (Join-Path $kitDest "reports") | Out-Null
}
try { & icacls.exe $kitDest /grant "*S-1-5-11:(OI)(CI)M" /T /Q | Out-Null } catch {}

New-Item -ItemType Directory -Force -Path $programDataDir, $toolsDir | Out-Null

foreach ($stale in @((Join-Path $programDataDir "AGENTS.md"))) {
  if (Test-Path -LiteralPath $stale) { Remove-Item -LiteralPath $stale -Recurse -Force -ErrorAction SilentlyContinue }
}

# Single source of skills: keep REA's reverse-engineer-anything skill created by
# configure-rea.ps1 in ProgramData\skills and merge the shared kit skills there.
# With -NoSkills (MCP-only mode) remove all skills instead and deploy none.
# With -ReaSkillOnly keep only the REA reverse-engineer-anything skill and never
# deploy shared kit skills.
$programDataSkills = Join-Path $programDataDir "skills"
if ($NoSkills) {
  if (Test-Path -LiteralPath $programDataSkills) {
    Remove-Item -LiteralPath $programDataSkills -Recurse -Force -ErrorAction SilentlyContinue
  }
  foreach ($runnerSkills in @(
    (Join-Path $env:USERPROFILE ".config\opencode\skills"),
    (Join-Path $env:USERPROFILE ".agents\skills")
  )) {
    if (Test-Path -LiteralPath $runnerSkills) {
      Remove-Item -LiteralPath $runnerSkills -Recurse -Force -ErrorAction SilentlyContinue
    }
  }
  Write-Host "NoSkills mode: removed all skills from ProgramData and runner profiles"
} elseif ($ReaSkillOnly) {
  if (-not (Test-Path -LiteralPath (Join-Path $programDataSkills "reverse-engineer-anything\SKILL.md"))) {
    throw "REA skill reverse-engineer-anything not found in $programDataSkills"
  }
  Get-ChildItem -LiteralPath $programDataSkills -Force | Where-Object { $_.Name -ne "reverse-engineer-anything" } | ForEach-Object {
    Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
  }
  foreach ($runnerSkills in @(
    (Join-Path $env:USERPROFILE ".config\opencode\skills"),
    (Join-Path $env:USERPROFILE ".agents\skills")
  )) {
    if (Test-Path -LiteralPath $runnerSkills) {
      Get-ChildItem -LiteralPath $runnerSkills -Force | Where-Object { $_.Name -ne "reverse-engineer-anything" } | ForEach-Object {
        Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
      }
    }
  }
  Write-Host "ReaSkillOnly mode: ProgramData\skills contains only reverse-engineer-anything (shared skills disabled)"
} else {
  New-Item -ItemType Directory -Force -Path $programDataSkills | Out-Null
  $sourceSkills = Join-Path $sourceKit "skills"
  if (Test-Path -LiteralPath $sourceSkills) {
    & robocopy.exe $sourceSkills $programDataSkills /E /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy shared skills failed (exit $LASTEXITCODE): $sourceSkills -> $programDataSkills" }
  }
}

# Never restore OpenCode session/auth/cache/runtime data; each RDP starts with a
# fresh OpenCode install. Deploy MCP config + skills into the profile, and copy
# the repo share snapshot (agent-kit\files, synced from the coordinator phone)
# into %USERPROFILE%\.local\share\opencode\files as a real local directory
# (not a junction to the phone; re-provisioned fresh on every RDP, never restored).

Update-OpenCodeConfig -ConfigPath (Join-Path $programDataDir "opencode.json") -NoMcp:$NoMcp
Update-OpenCodeConfig -ConfigPath (Join-Path $env:USERPROFILE ".config\opencode\opencode.json") -NoMcp:$NoMcp
Update-OpenCodeCliConfig -ConfigPath (Join-Path $programDataDir "cli.json")
Update-OpenCodeCliConfig -ConfigPath (Join-Path $env:USERPROFILE ".config\opencode\cli.json")

$rdpHome = Resolve-RdpProfileDir -UserName $RdpUser
$rdpCfgDir = Join-Path $rdpHome ".config\opencode"
New-Item -ItemType Directory -Force -Path $rdpCfgDir | Out-Null
$rdpCfgPath = Join-Path $rdpCfgDir "opencode.json"
if (-not (Test-Path -LiteralPath $rdpCfgPath)) {
  # Seed from the ProgramData config (includes REA MCP + permissions).
  Copy-Item -LiteralPath (Join-Path $programDataDir "opencode.json") -Destination $rdpCfgPath -Force
}
$staleAgents = Join-Path $rdpCfgDir "AGENTS.md"
if (Test-Path -LiteralPath $staleAgents) { Remove-Item -LiteralPath $staleAgents -Recurse -Force -ErrorAction SilentlyContinue }
Update-OpenCodeConfig -ConfigPath $rdpCfgPath -NoMcp:$NoMcp
Update-OpenCodeCliConfig -ConfigPath (Join-Path $rdpCfgDir "cli.json")
$rdpSkillsDir = Join-Path $rdpCfgDir "skills"
if ($NoSkills) {
  if (Test-Path -LiteralPath $rdpSkillsDir) {
    Remove-Item -LiteralPath $rdpSkillsDir -Recurse -Force -ErrorAction SilentlyContinue
  }
  Write-Host "NoSkills mode: RDP profile has no skills directory ($rdpSkillsDir)"
} else {
  Install-ProfileSkills -SourceSkills $programDataSkills -ProfileCfgDir $rdpCfgDir
  if ($ReaSkillOnly) {
    Write-Host "ReaSkillOnly mode: RDP profile skills contains only reverse-engineer-anything ($rdpSkillsDir)"
  }
}
Install-ProfileShareFiles -SourceShare (Join-Path $sourceKit "files") -ProfileDir $rdpHome

$loginScript = @'
$ErrorActionPreference = "SilentlyContinue"
$programDataDir = "C:\ProgramData\opencode"
$homeDir = $env:USERPROFILE
if (-not $homeDir) { exit 0 }
$configDir = Join-Path $homeDir ".config\opencode"
New-Item -ItemType Directory -Force -Path $configDir | Out-Null
$staleAgents = Join-Path $configDir "AGENTS.md"
if (Test-Path -LiteralPath $staleAgents) { Remove-Item -LiteralPath $staleAgents -Recurse -Force }
if (Test-Path (Join-Path $programDataDir "opencode.json")) {
  Copy-Item -Force (Join-Path $programDataDir "opencode.json") (Join-Path $configDir "opencode.json")
}
if (Test-Path (Join-Path $programDataDir "cli.json")) {
  Copy-Item -Force (Join-Path $programDataDir "cli.json") (Join-Path $configDir "cli.json")
}
# Keep installed skills and the provisioned profile share folder intact.
'@
Set-Content -LiteralPath $loginScriptPath -Value $loginScript -Encoding ASCII

$startupDir = "C:\ProgramData\Microsoft\Windows\Start Menu\Programs\StartUp"
New-Item -ItemType Directory -Force -Path $startupDir | Out-Null
$startupVbs = @'
Set sh = CreateObject("WScript.Shell")
sh.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""C:\runner-tools\rdp-agent-login.ps1""", 0, False
'@
Set-Content -LiteralPath (Join-Path $startupDir "rdp-agent-kit.vbs") -Value $startupVbs -Encoding ASCII

& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $loginScriptPath

if ($SkillsOnly) {
  Write-Host "Agent kit result: minimal mode, no workspace/repo/board/task/checkpoint restore content in $kitDest"
} else {
  Write-Host "Agent kit installed: $kitDest"
  Write-Host "Instructions: workdir AGENTS.md + GLOBAL_AGENTS.md"
}
if ($NoMcp) {
  Write-Host "MCP: disabled (-NoMcp); removed/omitted mcp.servers.rea from ProgramData and RDP profile opencode.json"
} else {
  Write-Host "MCP: REA config preserved from ProgramData opencode.json (mcp.servers.rea)"
}
if ($NoSkills) {
  Write-Host "Skills: disabled (-NoSkills); no skills directory deployed to ProgramData or RDP profile; repo share snapshot copied to %USERPROFILE%\.local\share\opencode\files (real local copy; re-provisioned each RDP, never restored)."
} elseif ($ReaSkillOnly) {
  Write-Host "Skills: REA skill only (reverse-engineer-anything); shared kit skills disabled (-ReaSkillOnly); repo share snapshot copied to %USERPROFILE%\.local\share\opencode\files (real local copy; re-provisioned each RDP, never restored)."
} else {
  Write-Host "Skills: REA + shared skills installed into ProgramData and RDP profile .config\opencode\skills; repo share snapshot copied to %USERPROFILE%\.local\share\opencode\files (real local copy; re-provisioned each RDP, never restored)."
}
Write-Host "Auto-accept permissions: session.permissions=autoaccept (cli.json)"
Write-Host "OpenCode runtime left fresh (no restored session DB, auth, cache, watchdog/limit state)."
if ($NoSkills -and $NoMcp) {
  Write-Host "RDP profile configs: $rdpCfgDir (user=$RdpUser, profile=$rdpHome) - fresh config (no skills; no MCP)."
} elseif ($NoSkills) {
  Write-Host "RDP profile configs: $rdpCfgDir (user=$RdpUser, profile=$rdpHome) - fresh config (MCP only; no skills)."
} elseif ($ReaSkillOnly) {
  Write-Host "RDP profile configs: $rdpCfgDir (user=$RdpUser, profile=$rdpHome) - fresh config (MCP + REA skill only; no shared skills)."
} else {
  Write-Host "RDP profile configs: $rdpCfgDir (user=$RdpUser, profile=$rdpHome) - fresh config (MCP) + skills."
}
