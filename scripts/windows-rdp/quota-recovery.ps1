param([switch]$FunctionsOnly)

# Drunken Goddess Reflux PS4 fleet watchdog (agents 1-60, shared git task board).
# - Ensures the runner has a cloned canonical repo and asks board/tasks.json for work
#   via `fleet-board.py next` (auto-claims an open task or offers HELP on a peer request).
# - Always opens a fresh OpenCode session per assignment (TASK.md written from board JSON).
# - On idle: validates the pushed branch/report; if valid records done/helper-done and
#   moves to the next board task; otherwise nudges the agent with exact validation errors.
# - Periodically checkpoints allowlisted durable agent files (workspace repo/work,
#   task progress/current-task, AGENTS.md/GLOBAL_AGENTS.md + kit helpers) to
#   the runner repo release agent-state.
# - On a new RDP: FIRST runs the OpenCode service restart (/restart equivalent) via
#   the OpenCodeServiceRestart scheduled task, then creates the fresh session and
#   sends the task prompt (or handles a completed assignment). Never prompts first.
# - On free-limit: records diagnostics and ALWAYS checkpoints, dispatches a brand-new
#   replacement RDP run for the same agent + runner image, and requests shutdown of
#   this RDP 2 minutes after the limit is detected (replacement dispatch stays immediate).
#   No replacement cap and no parking/waiting on the limited RDP; if dispatch fails
#   transiently it retries dispatch (never waits for provider quota on the old VM).
#   (Never sends a synthetic "complete" prompt to a limited session: it only adds a
#   fake turn to the transcript and burns a provider request.)
# - Checkpoint restore uses a strict allowlist: workspace repo/work + durable .agent
#   progress (current-task sans session pointer, progress notes) + AGENTS.md/kit helpers.
#   It NEVER restores OpenCode runtime state, the share folder, diagnostics or downloads:
#   every RDP installs OpenCode fresh + fresh session.
# - Session transcripts (seasons) are saved externally to the canonical repo on
#   branch agent-<N>/session-log before every replacement/restart: each season
#   becomes seasons/agent-<N>/history/<season-id>.md + .json, the branch keeps
#   all previous seasons (normal fast-forward commits, never orphan force-push),
#   and latest.md + .json + history/index.json point at the newest. On a new RDP
#   the watchdog fetches latest + all previous seasons into .agent/session-log/
#   (latest.md/.json + history/). List/read with session_archive.py list|read.
#   It is NEVER injected into the OpenCode DB/session; agents read it externally.
# - Share folder snapshot is synced from the coordinator phone into the repo at
#   agent-kit\files, checked out at repo\agent-kit\files, and copied fresh into
#   %USERPROFILE%\.local\share\opencode\files on every RDP (real local copy;
#   never restored into a replacement RDP).
# - On a new RDP after checkpoint restore: any legacy restored session that is already
#   at the free limit is removed (API DELETE) and a fresh session is started on this RDP.
# - A restored task whose old session does not exist starts a fresh session at once
#   (stale wait windows from a previous RDP are discarded).
# - Before the 350-minute workflow limit, checkpoints + dispatches replacement + requests
#   shutdown 2 minutes after the time limit is detected.
# - When no work exists yet, waits on standby and polls the board so new tasks are picked up.
# - When every board task is done, shuts down cleanly. Removes restored limited sessions
#   on a new RDP and starts a fresh session there.
# - Optional simple-task mode (runner-config simpleTask, e.g. "test"): provisions a
#   fresh session with the configured skills/MCP, sends the simple prompt, and skips repo clone,
#   session archive fetch, checkpoint save, and board/task logic. Free-limit replacement
#   and the 2-minute shutdown grace still apply.

$ErrorActionPreference = "Continue"
$ProgressPreference = "SilentlyContinue"

$script:ProgramDataDir = "C:\ProgramData\opencode"
$script:ConfigPath = Join-Path $script:ProgramDataDir "runner-config.json"
$script:LogPath = Join-Path $script:ProgramDataDir "quota-recovery.log"
$script:ShutdownRequestPath = Join-Path $script:ProgramDataDir "shutdown-request.json"
$script:WatchdogVersion = "2026-12-31-dgps4-board-v3"
$script:PollSeconds = 8
$script:ProbeWaitSeconds = 18
$script:CheckpointIntervalSeconds = 120
$script:BoardPollSeconds = 12
$script:ShutdownGraceSeconds = 120
$script:WorkDir = "C:\dgps4-a1"
$script:RepoDir = "C:\dgps4-a1\repo"
$script:BinDir = "C:\dgps4-a1\bin"
$script:AgentDir = "C:\dgps4-a1\.agent"
$script:StatePath = Join-Path $script:AgentDir "watchdog-state.json"
$script:CurrentTaskPath = Join-Path $script:AgentDir "current-task.json"
$script:SessionPath = Join-Path $script:AgentDir "session.json"
$script:SessionLogDir = Join-Path $script:AgentDir "session-log"
$script:BoardScript = Join-Path $script:BinDir "fleet-board.py"
$script:GitScript = Join-Path $script:BinDir "ps4-git.py"
$script:FetchScript = Join-Path $script:BinDir "ps4-fetch.py"

function Set-WorkPaths {
  param([string]$WorkDir)
  $script:WorkDir = $WorkDir
  $script:RepoDir = Join-Path $WorkDir "repo"
  $script:BinDir = Join-Path $WorkDir "bin"
  $script:AgentDir = Join-Path $WorkDir ".agent"
  $script:StatePath = Join-Path $script:AgentDir "watchdog-state.json"
  $script:CurrentTaskPath = Join-Path $script:AgentDir "current-task.json"
  $script:SessionPath = Join-Path $script:AgentDir "session.json"
  $script:SessionLogDir = Join-Path $script:AgentDir "session-log"
  $script:BoardScript = Join-Path $script:BinDir "fleet-board.py"
  $script:GitScript = Join-Path $script:BinDir "ps4-git.py"
  $script:FetchScript = Join-Path $script:BinDir "ps4-fetch.py"
}

try { New-Item -ItemType Directory -Force -Path $script:ProgramDataDir, "C:\runner-tools" | Out-Null } catch {}


function Write-Log {
  param([string]$Message)
  try {
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $Message"
    Add-Content -LiteralPath $script:LogPath -Value $line -Encoding UTF8
    Write-Host $line
  } catch {}
}

function ConvertTo-Hashtable {
  param($Object)
  if ($null -eq $Object) { return $null }
  if ($Object -is [System.Collections.IDictionary]) { return $Object }
  if ($Object -is [pscustomobject]) {
    $h = @{}
    foreach ($p in $Object.PSObject.Properties) { $h[$p.Name] = ConvertTo-Hashtable $p.Value }
    return $h
  }
  if (($Object -is [System.Collections.IEnumerable]) -and -not ($Object -is [string])) {
    $list = @()
    foreach ($v in $Object) { $list += ,(ConvertTo-Hashtable $v) }
    # Unary comma: keep single-element arrays as arrays (a plain `return $list` unrolls them).
    return ,$list
  }
  return $Object
}

function Read-JsonFile {
  param([string]$Path)
  if (-not (Test-Path -LiteralPath $Path)) { return $null }
  try {
    $raw = Get-Content -Raw -LiteralPath $Path -ErrorAction Stop
    if (-not $raw) { return $null }
    return (ConvertTo-Hashtable ($raw | ConvertFrom-Json))
  } catch {
    Write-Log "JSON read error ${Path}: $($_.Exception.Message)"
    return $null
  }
}

function Write-JsonFile {
  param([string]$Path, $Object)
  try {
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $json = $Object | ConvertTo-Json -Depth 16
    [IO.File]::WriteAllText($Path, $json, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
    return $true
  } catch {
    Write-Log "JSON write error ${Path}: $($_.Exception.Message)"
    return $false
  }
}

function Get-WatchdogConfig {
  $cfg = Read-JsonFile -Path $script:ConfigPath
  if (-not $cfg) { throw "Runner config missing: $($script:ConfigPath)" }
  foreach ($k in @("agent", "agentName", "repo", "runId", "runNumber", "token", "projectRepo", "projectToken", "pythonExe", "checkpointScript", "checkpointStateDir", "opencodeDb", "downloadsDir", "workDir")) {
    if (-not $cfg.ContainsKey($k) -or -not $cfg[$k]) { throw "Runner config missing key: $k" }
  }
  return $cfg
}

function New-WatchdogState {
  return @{
    handledErrors = @{}
    handledCompletions = @{}
    shutdownRequested = $false
  }
}

function Load-WatchdogState {
  $state = $null
  try {
    if (Test-Path -LiteralPath $script:StatePath) {
      $raw = Get-Content -Raw -LiteralPath $script:StatePath -ErrorAction Stop
      if ($raw) { $state = ConvertTo-Hashtable ($raw | ConvertFrom-Json) }
    }
  } catch {
    Write-Log "State load error: $($_.Exception.Message)"
  }
  if (-not $state -or -not ($state -is [System.Collections.IDictionary])) { $state = New-WatchdogState }
  foreach ($key in @("handledErrors", "handledCompletions")) {
    if (-not $state.ContainsKey($key) -or -not ($state[$key] -is [System.Collections.IDictionary])) { $state[$key] = @{} }
  }
  if (-not $state.ContainsKey("shutdownRequested")) { $state["shutdownRequested"] = $false }
  if (-not $state.ContainsKey("sessionWaits") -or -not ($state["sessionWaits"] -is [System.Collections.IDictionary])) { $state["sessionWaits"] = @{} }
  return $state
}

function Save-WatchdogState {
  param($State)
  [void](Write-JsonFile -Path $script:StatePath -Object $State)
}

function Get-OpenCodeService {
  $files = @(Get-ChildItem -Path "C:\Users\*\.local\state\opencode\service.json" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)
  foreach ($f in $files) {
    try {
      $j = Get-Content -Raw -LiteralPath $f.FullName -ErrorAction Stop | ConvertFrom-Json
      if (-not $j.url -or -not $j.password) { continue }
      $token = [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("opencode:" + [string]$j.password))
      $headers = @{ Authorization = "Basic $token" }
      $null = Invoke-RestMethod -Uri ([string]$j.url + "/api/session?order=desc&limit=1") -Headers $headers -TimeoutSec 5
      return @{ Url = [string]$j.url; Headers = $headers; File = $f.FullName }
    } catch {}
  }
  return $null
}

function Get-OpenCodeServiceSnapshot {
  $latest = $null
  foreach ($f in @(Get-ChildItem -Path "C:\Users\*\.local\state\opencode\service.json" -ErrorAction SilentlyContinue)) {
    if (-not $latest -or $f.LastWriteTimeUtc -gt $latest.LastWriteTimeUtc) { $latest = $f }
  }
  if (-not $latest) { return @{ Exists = $false; Stamp = "" } }
  $raw = ""
  try { $raw = Get-Content -Raw -LiteralPath $latest.FullName -ErrorAction SilentlyContinue } catch {}
  return @{ Exists = $true; Stamp = ([string]$latest.LastWriteTimeUtc.Ticks + "|" + [string]$raw.Length); Path = $latest.FullName }
}

function Invoke-StartupServiceRestart {
  # User directive 2026-12-31: on every new RDP, run /restart (OpenCode service
  # restart) FIRST, before any task prompt or "complete" is sent to the agent.
  $before = Get-OpenCodeServiceSnapshot
  $taskName = "OpenCodeServiceRestart"
  $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
  $triggered = $false
  if ($task) {
    try {
      Start-ScheduledTask -TaskName $taskName -ErrorAction Stop
      $triggered = $true
      Write-Log "New RDP startup: triggered $taskName (/restart equivalent) before any task prompt."
    } catch {
      Write-Log "New RDP startup: could not trigger $taskName : $($_.Exception.Message)"
    }
  }
  if (-not $triggered) {
    Write-Log "New RDP startup: $taskName not registered; falling back to OpenCodeServiceStart task."
    try { Start-ScheduledTask -TaskName "OpenCodeServiceStart" -ErrorAction Stop } catch { Write-Log "Could not trigger OpenCodeServiceStart: $($_.Exception.Message)" }
  }
  $deadline = (Get-Date).AddSeconds(120)
  while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 2
    $now = Get-OpenCodeServiceSnapshot
    $changed = (-not $before.Exists) -or ($now.Stamp -ne $before.Stamp)
    $svc = Get-OpenCodeService
    $taskBusy = $false
    try {
      $t = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
      if ($t -and ([string]$t.State -eq "Running")) { $taskBusy = $true }
    } catch {}
    if ($svc -and $changed -and (-not $taskBusy)) {
      Write-Log "New RDP startup: OpenCode service restart complete and healthy (url=$($svc.Url)); proceeding to task prompt."
      return $true
    }
  }
  Write-Log "New RDP startup: service restart did not confirm within 120s; proceeding with current service state."
  return $false
}

function Invoke-OpenCodeApi {
  param($Svc, [string]$Path, [string]$Method = "Get", $Body = $null, [int]$TimeoutSec = 15)
  $params = @{
    Uri = ($Svc.Url + $Path)
    Headers = $Svc.Headers
    Method = $Method
    TimeoutSec = $TimeoutSec
    ErrorAction = "Stop"
  }
  if ($null -ne $Body) {
    $json = $Body | ConvertTo-Json -Depth 12 -Compress
    $params.ContentType = "application/json"
    $params.Body = [Text.Encoding]::UTF8.GetBytes($json)
  }
  return Invoke-RestMethod @params
}

function Get-OpenCodeSessions {
  param($Svc, [int]$Limit = 12)
  try {
    $r = Invoke-OpenCodeApi -Svc $Svc -Path "/api/session?order=desc&limit=$Limit" -TimeoutSec 8
    return @($r.data)
  } catch {
    return @()
  }
}

function Test-SessionExists {
  param($Svc, [string]$SessionId)
  if (-not $SessionId) { return $false }
  try {
    $null = Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + $SessionId + "/message?order=desc&limit=1") -TimeoutSec 8
    return $true
  } catch {
    return $false
  }
}

function Approve-PendingPermissions {
  param($Svc, $Sessions)
  foreach ($s in @($Sessions)) {
    if (-not $s -or -not $s.id) { continue }
    try {
      $r = Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + [string]$s.id + "/permission") -TimeoutSec 5
      foreach ($p in @($r.data)) {
        if (-not $p -or -not $p.id) { continue }
        $body = @{ decision = "always" }
        $null = Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + [string]$s.id + "/permission/" + [string]$p.id + "/reply") -Method "Post" -Body $body -TimeoutSec 5
        Write-Log "Auto-approved pending permission request $($p.id) session=$($s.id) action=$($p.action)"
      }
    } catch {}
  }
}

function Send-OpenCodePrompt {
  param($Svc, [string]$SessionId, [string]$Text)
  $body = @{ text = $Text }
  return Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + $SessionId + "/prompt") -Method "Post" -Body $body -TimeoutSec 20
}

function Get-OpenCodeModelSelection {
  # Agents may pick any OpenCode model per task by writing .agent/model.json
  # ({"providerID":"opencode","id":"...","variant":"..."}) or "provider/id".
  $fallback = @{ id = "deepseek-v4.1-flash-free"; providerID = "opencode"; variant = "max" }
  $path = Join-Path $script:AgentDir "model.json"
  $raw = Read-JsonFile -Path $path
  if (-not $raw) { return $fallback }
  $modelId = ""
  $providerId = ""
  $variant = ""
  if ($raw -is [System.Collections.IDictionary]) {
    if ($raw.ContainsKey("id")) { $modelId = [string]$raw["id"] }
    if ($raw.ContainsKey("model")) { $modelId = [string]$raw["model"] }
    if ($raw.ContainsKey("providerID")) { $providerId = [string]$raw["providerID"] }
    elseif ($raw.ContainsKey("provider")) { $providerId = [string]$raw["provider"] }
    if ($raw.ContainsKey("variant")) { $variant = [string]$raw["variant"] }
  }
  $modelId = $modelId.Trim()
  $providerId = $providerId.Trim()
  $variant = $variant.Trim()
  if (-not $modelId) { return $fallback }
  if ($modelId -match "/") {
    $parts = $modelId.Split("/", 2)
    if (-not $providerId) { $providerId = $parts[0] }
    $modelId = $parts[1]
  }
  if (-not $providerId) { $providerId = "opencode" }
  $sel = @{ id = $modelId; providerID = $providerId }
  if ($variant) { $sel["variant"] = $variant }
  return $sel
}

function Get-OpenCodeModelLabel {
  param($Selection)
  $sel = $Selection
  if (-not $sel) { $sel = Get-OpenCodeModelSelection }
  $label = ([string]$sel["providerID"]) + "/" + ([string]$sel["id"])
  if ($sel.ContainsKey("variant") -and $sel["variant"]) { $label += "#" + ([string]$sel["variant"]) }
  return $label
}

function New-OpenCodeSession {
  param($Svc, [string]$AgentMode = "build")
  $mode = "build"
  if ($AgentMode -and ($AgentMode.ToLowerInvariant() -eq "plan")) { $mode = "plan" }
  $selectedModel = Get-OpenCodeModelSelection
  $body = @{
    location = @{ directory = $script:WorkDir }
    agent = $mode
    model = $selectedModel
  }
  $r = Invoke-OpenCodeApi -Svc $Svc -Path "/api/session" -Method "Post" -Body $body -TimeoutSec 20
  if (-not $r -or -not $r.data -or -not $r.data.id) { throw "Session create returned no data.id" }
  return $r.data
}

function Test-SessionReply {
  param($Svc, [string]$SessionId, [int]$TimeoutSeconds = 18)
  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 3
    try {
      Approve-PendingPermissions -Svc $Svc -Sessions @(@{ id = $SessionId })
      $r = Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + $SessionId + "/message?order=desc&limit=8") -TimeoutSec 10
      foreach ($m in @($r.data)) {
        if (-not $m) { continue }
        if ($m.type -eq "user") { break }
        if ($m.error) {
          $errJson = $m.error | ConvertTo-Json -Compress -Depth 6
          $retryAfterMs = [long]0
          try { if ($m.error.retryAfterMs) { $retryAfterMs = [long]$m.error.retryAfterMs } } catch {}
          if (Test-LimitErrorText -Text $errJson) {
            return @{ Status = "free_limit"; MessageId = [string]$m.id; Error = $errJson; RetryAfterMs = $retryAfterMs }
          }
          return @{ Status = "other_error"; MessageId = [string]$m.id; Error = $errJson; RetryAfterMs = $retryAfterMs }
        }
        if ($m.type -eq "assistant" -or $m.type -eq "synthetic" -or $m.type -eq "shell") {
          return @{ Status = "ok"; MessageId = [string]$m.id; Error = ""; RetryAfterMs = [long]0 }
        }
        if ($m.type -eq "idle" -and [string]$m.outcome -eq "succeeded") {
          return @{ Status = "ok"; MessageId = [string]$m.id; Error = ""; RetryAfterMs = [long]0 }
        }
      }
    } catch {
      Write-Log "Polling session ${SessionId} failed: $($_.Exception.Message)"
    }
  }
  return @{ Status = "pending"; MessageId = ""; Error = ""; RetryAfterMs = [long]0 }
}

function Invoke-CheckpointSave {
  param([string]$Reason, [int]$Retries = 2)
  $cfg = $script:Cfg
  $env:DG_REPO = [string]$cfg.repo
  $env:DG_CHECKPOINT_TOKEN = [string]$cfg.token
  $env:DG_RUN_ID = [string]$cfg.runId
  $env:DG_RUN_NUMBER = [string]$cfg.runNumber
  $env:DG_CHECKPOINT_STATE_DIR = [string]$cfg.checkpointStateDir
  $env:DG_OPENCODE_DB = [string]$cfg.opencodeDb
  $env:DG_DOWNLOADS_DIR = [string]$cfg.downloadsDir
  $python = [string]$cfg.pythonExe
  $scriptPath = [string]$cfg.checkpointScript
  $unit = ""
  $task = Get-CurrentTask
  if ($task -and $task.taskId) { $unit = [string]$task.taskId }
  for ($attempt = 1; $attempt -le $Retries; $attempt++) {
    try {
      # PowerShell 5 drops an empty native-command argument, so omit --unit when unknown.
      $cliArgs = @($scriptPath, "save", "--work", $script:WorkDir, "--agent", $script:AgentName)
      if ($unit) { $cliArgs += @("--unit", $unit) }
      $cliArgs += "--final"
      $out = (& $python @cliArgs 2>&1 | Out-String).Trim()
      if ($LASTEXITCODE -eq 0) {
        Write-Log "Checkpoint saved ($Reason, attempt $attempt): $out"
        return $true
      }
      Write-Log "Checkpoint save failed ($Reason, attempt $attempt) rc=${LASTEXITCODE}: $out"
    } catch {
      Write-Log "Checkpoint save error ($Reason, attempt $attempt): $($_.Exception.Message)"
    }
    Start-Sleep -Seconds 4
  }
  return $false
}

function Invoke-SessionArchive {
  param([string]$Reason = "restart", [switch]$Fetch, [string]$SessionId = "", [int]$Retries = 2)
  # Save the current OpenCode session transcript (season) to the canonical repo
  # under seasons/agent-<N>/history/<season-id>.md + .json (plus latest.md/.json
  # and history/index.json) on branch agent-<N>/session-log before
  # replacement/restart, or fetch latest + all previous seasons from that repo
  # archive into .agent/session-log/ on a fresh RDP. Never injects the session
  # into OpenCode's DB: agents read the external files and can list/read any
  # previous season with session_archive.py list|read.
  $python = [string]$script:Cfg.pythonExe
  $scriptPath = Join-Path $script:BinDir "session_archive.py"
  if (-not (Test-Path -LiteralPath $scriptPath)) {
    Write-Log "Session archive helper missing: $scriptPath"
    return $false
  }
  if ($Retries -lt 1) { $Retries = 1 }
  if ($Fetch) {
    $cliArgs = @($scriptPath, "fetch", "--agent", $script:AgentName, "--dest", $script:SessionLogDir)
  } else {
    $sid = $SessionId
    if (-not $sid) { $sid = [string]$script:CurrentSessionId }
    if (-not $sid) {
      $task = Get-CurrentTask
      if ($task) { $sid = [string]$task.sessionId }
    }
    $cliArgs = @($scriptPath, "sync", "--db", [string]$script:Cfg.opencodeDb, "--agent", $script:AgentName, "--work", $script:WorkDir, "--out", $script:SessionLogDir, "--reason", $Reason, "--run-id", [string]$script:Cfg.runId)
    if ($sid) { $cliArgs += @("--session-id", $sid) }
  }
  $old = @{
    PROJECT_TOKEN = $env:PROJECT_TOKEN
    DG_PROJECT_REPO = $env:DG_PROJECT_REPO
    DG_CHECKPOINT_STATE_DIR = $env:DG_CHECKPOINT_STATE_DIR
    GITHUB_TOKEN = $env:GITHUB_TOKEN
    DG_CHECKPOINT_TOKEN = $env:DG_CHECKPOINT_TOKEN
    DG_ARCHIVE_REDACT = $env:DG_ARCHIVE_REDACT
  }
  try {
    $env:PROJECT_TOKEN = [string]$script:Cfg.projectToken
    $env:DG_PROJECT_REPO = [string]$script:Cfg.projectRepo
    $env:DG_CHECKPOINT_STATE_DIR = [string]$script:Cfg.checkpointStateDir
    $env:GITHUB_TOKEN = [string]$script:Cfg.token
    $env:DG_CHECKPOINT_TOKEN = [string]$script:Cfg.token
    $env:DG_ARCHIVE_REDACT = (@([string]$script:Cfg.projectToken, [string]$script:Cfg.token) | Where-Object { $_ }) -join "`n"
    for ($attempt = 1; $attempt -le $Retries; $attempt++) {
      try {
        $out = (& $python @cliArgs 2>&1 | Out-String).Trim()
        $rc = $LASTEXITCODE
        $oneLine = ($out -replace "`r?`n", " ")
        if ($rc -eq 0) {
          Write-Log "Session archive ($Reason, attempt $attempt): $oneLine"
          return $true
        }
        Write-Log "Session archive ($Reason, attempt $attempt) failed rc=${rc}: $oneLine"
      } catch {
        Write-Log "Session archive ($Reason, attempt $attempt) error: $($_.Exception.Message)"
      }
      if ($attempt -lt $Retries) { Start-Sleep -Seconds 4 }
    }
    return $false
  } finally {
    foreach ($k in @($old.Keys)) {
      if ($null -eq $old[$k]) {
        Remove-Item -Path ("Env:" + $k) -ErrorAction SilentlyContinue
      } else {
        Set-Item -Path ("Env:" + $k) -Value $old[$k] -ErrorAction SilentlyContinue
      }
    }
  }
}

function Get-GitHubHeaders {
  return @{
    Authorization = "Bearer $([string]$script:Cfg.token)"
    Accept = "application/vnd.github+json"
    "X-GitHub-Api-Version" = "2022-11-28"
    "User-Agent" = "dgps4-fleet-watchdog"
  }
}

function Get-ActiveRunsForAgent {
  param([int]$AgentNum, [string]$ExcludeRunId = "")
  $runs = @()
  try {
    $resp = Invoke-RestMethod -Headers (Get-GitHubHeaders) -Uri "https://api.github.com/repos/$([string]$script:Cfg.repo)/actions/workflows/windows-rdp.yml/runs?per_page=50" -TimeoutSec 20
    $runs = @($resp.workflow_runs)
  } catch {
    Write-Log "Run list check failed: $($_.Exception.Message)"
    return @()
  }
  $out = @()
  foreach ($r in $runs) {
    if (-not $r) { continue }
    $id = [string]$r.id
    if ($ExcludeRunId -and ($id -eq $ExcludeRunId)) { continue }
    $st = [string]$r.status
    if ($st -notin @("queued", "in_progress", "waiting", "pending", "requested")) { continue }
    $title = [string]$r.display_title
    if ($title -match ("agent-" + $AgentNum + "\b")) { $out += $r }
  }
  return $out
}

function Request-ReplacementRun {
  $exclude = [string]$script:Cfg.runId
  for ($attempt = 1; $attempt -le 3; $attempt++) {
    $existing = @(Get-ActiveRunsForAgent -AgentNum $script:AgentNumber -ExcludeRunId $exclude)
    if ($existing.Count -gt 0) {
      Write-Log "Replacement already active/queued for agent-$($script:AgentNumber): run $($existing[0].id) ($($existing[0].status))"
      return $true
    }
    try {
      $inputs = @{ agent = [string]$script:AgentNumber }
      $reqOs = ""
      try { if ($script:Cfg.ContainsKey("runnerOs")) { $reqOs = [string]$script:Cfg.runnerOs } } catch {}
      if ($reqOs -in @("windows-2022", "windows-2025")) { $inputs["runner_os"] = $reqOs }
      $body = @{ ref = "main"; inputs = $inputs } | ConvertTo-Json -Depth 5 -Compress
      $headers = Get-GitHubHeaders
      $headers["Content-Type"] = "application/json"
      $null = Invoke-RestMethod -Method Post -Headers $headers -Uri "https://api.github.com/repos/$([string]$script:Cfg.repo)/actions/workflows/windows-rdp.yml/dispatches" -Body ([Text.Encoding]::UTF8.GetBytes($body)) -TimeoutSec 25
      Write-Log "Dispatched replacement windows-rdp run for agent-$($script:AgentNumber) (runner_os=$(if ($reqOs) { $reqOs } else { 'default' }))."
      return $true
    } catch {
      Write-Log "Replacement dispatch attempt $attempt failed: $($_.Exception.Message)"
      if ($attempt -lt 3) { Start-Sleep -Seconds 5 }
    }
  }
  Write-Log "Replacement dispatch failed after 3 attempts for agent-$($script:AgentNumber)."
  return $false
}

function Request-Shutdown {
  param([string]$Reason, [int]$GraceSeconds = 0, [string]$GraceFrom = "")
  $nowUtc = (Get-Date).ToUniversalTime()
  $notBeforeUtc = $nowUtc
  if ($GraceSeconds -gt 0) {
    $baseUtc = $nowUtc
    if ($GraceFrom) {
      try { $baseUtc = [datetime]::Parse($GraceFrom).ToUniversalTime() } catch { $baseUtc = $nowUtc }
    }
    $candidate = $baseUtc.AddSeconds($GraceSeconds)
    if ($candidate -gt $nowUtc) { $notBeforeUtc = $candidate }
  }
  $doc = @{
    reason = $Reason
    agent = $script:AgentNumber
    agentName = $script:AgentName
    runId = [string]$script:Cfg.runId
    at = $nowUtc.ToString("o")
    notBefore = $notBeforeUtc.ToString("o")
    graceSeconds = $GraceSeconds
  }
  [void](Write-JsonFile -Path $script:ShutdownRequestPath -Object $doc)
  Write-Log "Shutdown requested for agent-$($script:AgentNumber): $Reason (grace=$($GraceSeconds)s, notBefore=$($notBeforeUtc.ToString('o')))"
}

function Get-MessageList {
  param($Svc, [string]$SessionId, [int]$Limit = 8)
  try {
    $r = Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + $SessionId + "/message?order=desc&limit=$Limit") -TimeoutSec 8
    return @($r.data)
  } catch {
    return @()
  }
}

function Test-LimitErrorText {
  param([string]$Text)
  return ($Text -match "free-limit|FreeUsageLimit|Free usage limit|usage limit|time limit|rate limit|rate-limit|RateLimit|too many requests|TooManyRequests|QuotaExceeded|quota exceeded|limit reached")
}

function Mark-PreexistingEventsHandled {
  param($Svc, [string]$SessionId, $State)
  foreach ($m in @(Get-MessageList -Svc $Svc -SessionId $SessionId -Limit 8)) {
    if (-not $m) { continue }
    if ($m.type -eq "user") { break }
    $fp = $SessionId + "|" + [string]$m.id
    if ($m.error) {
      $errJson = $m.error | ConvertTo-Json -Compress -Depth 6
      if (Test-LimitErrorText -Text $errJson) {
        $State.handledErrors[$fp] = @{ status = "pre_runner"; session = $SessionId; message = [string]$m.id; at = (Get-Date).ToUniversalTime().ToString("o") }
      }
    }
    if ([string]$m.type -eq "idle" -and [string]$m.outcome -eq "succeeded" -and -not $m.error) {
      $State.handledCompletions[$fp] = @{ status = "pre_runner"; session = $SessionId; at = (Get-Date).ToUniversalTime().ToString("o") }
    }
  }
  Save-WatchdogState -State $State
}

function Remove-OpenCodeSession {
  param($Svc, [string]$SessionId, [string]$Reason = "")
  if (-not $SessionId) { return $false }
  try {
    $null = Invoke-OpenCodeApi -Svc $Svc -Path ("/api/session/" + $SessionId) -Method "Delete" -TimeoutSec 15
    Write-Log "Removed OpenCode session $SessionId ($Reason)."
    return $true
  } catch {
    Write-Log "Could not remove OpenCode session $SessionId via API ($Reason): $($_.Exception.Message)"
    return $false
  }
}

function Get-SessionLatestLimitMessage {
  param($Svc, [string]$SessionId)
  foreach ($m in @(Get-MessageList -Svc $Svc -SessionId $SessionId -Limit 4)) {
    if (-not $m) { continue }
    if ([string]$m.type -eq "user") { break }
    if ([string]$m.type -notin @("idle", "assistant")) { continue }
    if (-not $m.error) { break }
    $errJson = $m.error | ConvertTo-Json -Compress -Depth 6
    if (Test-LimitErrorText -Text $errJson) {
      return @{ Message = $m; Fingerprint = ($SessionId + "|" + [string]$m.id) }
    }
    break
  }
  return $null
}

function Remove-LimitedRestoredSessions {
  param($Svc, $State)
  $removed = 0
  # Never remove the session belonging to the current owned task (it may be
  # inside a free-limit wait window); only clean legacy restored sessions.
  $curTask = Get-CurrentTask
  $taskSid = ""
  if ($curTask) { $taskSid = [string]$curTask.sessionId }
  foreach ($s in @(Get-OpenCodeSessions -Svc $Svc -Limit 30)) {
    if (-not $s -or -not $s.id) { continue }
    $sid = [string]$s.id
    if ($sid -eq $taskSid) { continue }
    if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits -and $State.sessionWaits.ContainsKey($sid)) { continue }
    $lim = Get-SessionLatestLimitMessage -Svc $Svc -SessionId $sid
    if (-not $lim) { continue }
    $fp = [string]$lim.Fingerprint
    $mid = [string]$lim.Message.id
    $prior = ""
    if ($State.handledErrors.ContainsKey($fp)) { $prior = [string]$State.handledErrors[$fp].status }
    [void](Remove-OpenCodeSession -Svc $Svc -SessionId $sid -Reason "restored session already at free-limit; removing it to start fresh on this RDP")
    $State.handledErrors[$fp] = @{
      status = "superseded"
      session = $sid
      message = $mid
      priorStatus = $prior
      reason = "restored_limit_removed_start_fresh"
      at = (Get-Date).ToUniversalTime().ToString("o")
    }
    $removed += 1
  }
  if ($removed -gt 0) {
    Save-WatchdogState -State $State
    try { Remove-Item -LiteralPath $script:SessionPath -Force -ErrorAction SilentlyContinue } catch {}
    $script:CurrentSessionId = ""
    Write-Log "Removed $removed restored limited session(s) after checkpoint restore; starting a fresh OpenCode session on this RDP."
  }
  return $removed
}

function Get-ActiveSessionIds {
  param($Svc)
  $ids = @()
  try {
    $r = Invoke-OpenCodeApi -Svc $Svc -Path "/api/session/active" -TimeoutSec 8
    if ($r -and $r.data) {
      foreach ($p in $r.data.PSObject.Properties) { $ids += [string]$p.Name }
    }
  } catch {}
  return $ids
}

function Get-ActiveLimitEvent {
  param($Svc, $Sessions, $State)
  foreach ($s in @($Sessions)) {
    if (-not $s -or -not $s.id) { continue }
    $sid = [string]$s.id
    foreach ($m in @(Get-MessageList -Svc $Svc -SessionId $sid -Limit 4)) {
      if (-not $m) { continue }
      if ([string]$m.type -eq "user") { break }
      if ([string]$m.type -notin @("idle", "assistant")) { continue }
      # Only the newest terminal (idle/assistant) message decides: a successful
      # newer message means an older limit error is already history.
      if (-not $m.error) { break }
      $errJson = $m.error | ConvertTo-Json -Compress -Depth 6
      if (-not (Test-LimitErrorText -Text $errJson)) { break }
      $fp = $sid + "|" + [string]$m.id
      if ($State.handledErrors.ContainsKey($fp)) {
        $st = [string]$State.handledErrors[$fp].status
        if ($st -in @("recovered", "superseded", "shutdown_requested", "pre_runner")) { break }
      }
      return @{ Session = $s; Message = $m; Fingerprint = $fp }
    }
  }
  return $null
}

function Get-LimitRetryAfterMs {
  param($Check, $Event)
  $ms = [long]0
  try { if ($Check -and $Check.RetryAfterMs) { $ms = [long]$Check.RetryAfterMs } } catch {}
  if ($ms -le 0) {
    try { if ($Event -and $Event.Message -and $Event.Message.error -and $Event.Message.error.retryAfterMs) { $ms = [long]$Event.Message.error.retryAfterMs } } catch {}
  }
  return $ms
}

function Invoke-FreeLimitReplaceOrWait {
  param($Svc, $State, $Entry, [string]$Fingerprint, [string]$SessionId, [long]$LimitRetryAfterMs)
  # User directive 2026-12-31: every provider free-limit hit gets a NEW RDP for
  # the same agent. Never park/wait on the limited RDP and never apply a cap.
  # Always checkpoint durable progress first, dispatch a replacement run, then
  # shut this RDP down. New RDPs run /restart first and get a fresh session.
  if ([string]$Entry.status -eq "replacement_retry" -and $Entry.retryAt) {
    $retryAt = $null
    try { $retryAt = [datetime]::Parse([string]$Entry.retryAt).ToUniversalTime() } catch {}
    if ($retryAt -and ((Get-Date).ToUniversalTime() -lt $retryAt)) { return $false }
  }
  $prevStatus = [string]$Entry.priorStatus
  if (-not $prevStatus) { $prevStatus = [string]$Entry.status }
  $nowRep = (Get-Date).ToUniversalTime()
  $Entry.status = "replacement_pending"
  $Entry.priorStatus = $prevStatus
  $Entry.replacedAt = $nowRep.ToString("o")
  $Entry.limitStatus = "free_limit"
  $State.handledErrors[$Fingerprint] = $Entry
  if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits) { $State.sessionWaits.Remove($SessionId) }
  $State.shutdownRequested = $false
  Save-WatchdogState -State $State
  if ($script:SimpleMode) {
    Write-Log "Free-limit on session $SessionId; simple-task mode ($($script:SimpleDetail), no restore/checkpoint) - dispatching a replacement RDP for agent-$($script:AgentNumber) (retryAfterMs=$LimitRetryAfterMs)."
  } else {
    Write-Log "Free-limit on session $SessionId; saving session transcript to repo, checkpointing and dispatching a replacement RDP for agent-$($script:AgentNumber) (retryAfterMs=$LimitRetryAfterMs)."
    [void](Invoke-SessionArchive -Reason "free_limit_replace" -SessionId $SessionId -Retries 2)
    [void](Invoke-CheckpointSave -Reason "free_limit_replace" -Retries 2)
  }
  $dispatched = Request-ReplacementRun
  if ($dispatched) {
    $Entry.status = "replacement_requested"
    $State.handledErrors[$Fingerprint] = $Entry
    $State.shutdownRequested = $true
    Save-WatchdogState -State $State
    Request-Shutdown -Reason "free_limit_replace" -GraceSeconds $script:ShutdownGraceSeconds -GraceFrom ([string]$Entry.at)
    $script:StopWatchdog = $true
    return $true
  }
  $nextTry = (Get-Date).ToUniversalTime().AddSeconds(30).ToString("o")
  $Entry.status = "replacement_retry"
  $Entry.retryAt = $nextTry
  $State.handledErrors[$Fingerprint] = $Entry
  $State.shutdownRequested = $false
  Save-WatchdogState -State $State
  Write-Log "Replacement dispatch failed for session $SessionId; keeping this RDP alive only to retry dispatch at $nextTry (never parking on a limited session)."
  return $false
}

function Invoke-TokenLimitShutdown {
  param($Svc, $Event, $State)
  $sid = [string]$Event.Session.id
  $fp = [string]$Event.Fingerprint
  # Per-session wait gate: after a free-limit probe creates a NEW error message the
  # fingerprint changes, so without this gate the watchdog would re-detect a fresh
  # fingerprint every loop and keep sending "complete" instead of waiting.
  $nowGate = (Get-Date).ToUniversalTime()
  if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits -and $State.sessionWaits.ContainsKey($sid)) {
    $sw = $State.sessionWaits[$sid]
    $swAt = $null
    try { if ($sw -and $sw.retryAt) { $swAt = [datetime]::Parse([string]$sw.retryAt).ToUniversalTime() } } catch {}
    if ($swAt -and $nowGate -lt $swAt) { return }
    $State.sessionWaits.Remove($sid)
    Save-WatchdogState -State $State
  }
  $entry = $null
  if ($State.handledErrors.ContainsKey($fp)) { $entry = $State.handledErrors[$fp] }
  if (-not $entry) {
    $task = Get-CurrentTask
    $entry = @{ status = "detected"; session = $sid; message = [string]$Event.Message.id; at = (Get-Date).ToUniversalTime().ToString("o") }
    if ($task) { $entry.taskId = [string]$task.taskId }
    $State.handledErrors[$fp] = $entry
    Save-WatchdogState -State $State
    Write-Log "Free-limit detected: session=$sid message=$fp task=$($entry.taskId)"
  }
  if ([string]$entry.status -in @("shutdown_requested", "replacement_requested")) { return }
  if ([string]$entry.status -eq "recovered") { return }
  $nowWait = (Get-Date).ToUniversalTime()
  if ([string]$entry.status -eq "waiting_limit") {
    $retryAt = $null
    try { if ($entry.retryAt) { $retryAt = [datetime]::Parse([string]$entry.retryAt).ToUniversalTime() } } catch {}
    if ($retryAt -and $nowWait -lt $retryAt) { return }
    Write-Log "Free-limit wait elapsed for session $sid; retrying on this RDP."
    $waitTask = Get-CurrentTask
    try {
      if ($waitTask) {
        Send-TaskNudge -Svc $Svc -SessionId $sid -Task $waitTask -Reason "free-limit wait elapsed; resume task now"
      } else {
        $null = Send-OpenCodePrompt -Svc $Svc -SessionId $sid -Text "The free usage limit wait window has passed. Continue your current task now."
      }
    } catch {
      Write-Log "Retry prompt failed for session ${sid}: $($_.Exception.Message)"
    }
    $checkWait = Test-SessionReply -Svc $Svc -SessionId $sid -TimeoutSeconds $script:ProbeWaitSeconds
    if ($checkWait.Status -eq "ok") {
      $entry.status = "recovered"
      $entry.recoveredAt = (Get-Date).ToUniversalTime().ToString("o")
      $State.handledErrors[$fp] = $entry
      if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits) { $State.sessionWaits.Remove($sid) }
      Save-WatchdogState -State $State
      Write-Log "Free-limit wait recovered for session $sid; continuing on this RDP."
      return
    }
    $retryWaitMs = [long]$checkWait.RetryAfterMs
    if ($retryWaitMs -le 0) { $retryWaitMs = 300000 }
    if ($retryWaitMs -lt 120000) { $retryWaitMs = 120000 }
    [void](Invoke-FreeLimitReplaceOrWait -Svc $Svc -State $State -Entry $entry -Fingerprint $fp -SessionId $sid -LimitRetryAfterMs $retryWaitMs)
    return
  }
  $limitRetryAfterMs = [long]0

  if ([string]$entry.status -eq "detected") {
    # Capture diagnostics into the workspace so they are uploaded with the checkpoint.
    try {
      $diagDir = Join-Path $script:AgentDir "diag"
      New-Item -ItemType Directory -Force -Path $diagDir | Out-Null
      $Event.Message | ConvertTo-Json -Depth 14 | Out-File -LiteralPath (Join-Path $diagDir "limit-message.json") -Encoding utf8
      $sessMsgs = @(Get-MessageList -Svc $Svc -SessionId $sid -Limit 6)
      ($sessMsgs | ConvertTo-Json -Depth 14) | Out-File -LiteralPath (Join-Path $diagDir "session-messages.json") -Encoding utf8
      if (Test-Path -LiteralPath $script:LogPath) { Copy-Item -LiteralPath $script:LogPath -Destination (Join-Path $diagDir "quota-recovery.log") -Force }
      $rdpCfg = "C:\Users\RDP\.config\opencode\opencode.json"
      if (Test-Path -LiteralPath $rdpCfg) { Copy-Item -LiteralPath $rdpCfg -Destination (Join-Path $diagDir "rdp-opencode.json") -Force }
      $rdpCli = "C:\Users\RDP\.config\opencode\cli.json"
      if (Test-Path -LiteralPath $rdpCli) { Copy-Item -LiteralPath $rdpCli -Destination (Join-Path $diagDir "rdp-cli.json") -Force }
      $rdpLogs = "C:\Users\RDP\.local\share\opencode\log"
      if (Test-Path -LiteralPath $rdpLogs) { Copy-Item -Path (Join-Path $rdpLogs "*.log") -Destination (Join-Path $diagDir "rdp-opencode.log") -Force -ErrorAction SilentlyContinue }
      $svcLog = "C:\ProgramData\opencode\service-start.log"
      if (Test-Path -LiteralPath $svcLog) { Copy-Item -LiteralPath $svcLog -Destination (Join-Path $diagDir "service-start.log") -Force }
      $svcInfo = Get-ChildItem -Path "C:\Users\RDP\.local\state\opencode\service.json" -ErrorAction SilentlyContinue | ForEach-Object { Get-Content -Raw -LiteralPath $_.FullName }
      ($svcInfo | Out-String) | Out-File -LiteralPath (Join-Path $diagDir "service.json.txt") -Encoding utf8
      $dbInfo = @()
      foreach ($p in @("C:\Users\RDP\.local\share\opencode\opencode.db", "C:\Users\RDP\.local\share\opencode\opencode.db-wal")) { if (Test-Path -LiteralPath $p) { $fi = Get-Item -LiteralPath $p; $dbInfo += "$($fi.FullName) size=$($fi.Length)" } else { $dbInfo += "$p MISSING" } }
      ($dbInfo | Out-String) | Out-File -LiteralPath (Join-Path $diagDir "db-info.txt") -Encoding utf8
    } catch {
      Write-Log "Diag capture error: $($_.Exception.Message)"
    }
    # Do NOT send a synthetic "complete" prompt to a free-limited session: the
    # provider cannot answer while the quota is exhausted and it only appends a
    # confusing fake turn to the transcript. Use the provider retryAfterMs.
    $limitRetryAfterMs = Get-LimitRetryAfterMs -Check $null -Event $Event
    if ($limitRetryAfterMs -le 0) {
      $check = Test-SessionReply -Svc $Svc -SessionId $sid -TimeoutSeconds 6
      if ($check.Status -eq "ok") {
        $entry.status = "recovered"
        $entry.recoveredAt = (Get-Date).ToUniversalTime().ToString("o")
        $State.handledErrors[$fp] = $entry
        if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits) { $State.sessionWaits.Remove($sid) }
        Save-WatchdogState -State $State
        Write-Log "Free-limit recovered for session $sid; no shutdown."
        return
      }
      $limitRetryAfterMs = Get-LimitRetryAfterMs -Check $check -Event $Event
    }
  }

  [void](Invoke-FreeLimitReplaceOrWait -Svc $Svc -State $State -Entry $entry -Fingerprint $fp -SessionId $sid -LimitRetryAfterMs $limitRetryAfterMs)
}

function Get-CompletedIdleEvent {
  param($Svc, $State, [string[]]$ActiveIds = @(), [string]$OnlySessionId = "")
  $sessions = @(Get-OpenCodeSessions -Svc $Svc -Limit 12)
  foreach ($s in $sessions) {
    if (-not $s -or -not $s.id) { continue }
    $sid = [string]$s.id
    if ($OnlySessionId -and ($sid -ne $OnlySessionId)) { continue }
    if ($ActiveIds -contains $sid) { continue }
    $msgs = @(Get-MessageList -Svc $Svc -SessionId $sid -Limit 8)
    if ($msgs.Count -eq 0) { continue }
    $m = $msgs[0]
    if (-not $m) { continue }
    if ([string]$m.type -ne "idle") { continue }
    if ([string]$m.outcome -ne "succeeded") { continue }
    if ($m.error) { continue }
    $fp = $sid + "|" + [string]$m.id
    if ($State.handledCompletions.ContainsKey($fp)) { continue }
    return @{ Session = $s; IdleMessage = $m; Fingerprint = $fp }
  }
  return $null
}

function Invoke-PyTool {
  param([string]$ScriptPath, [string[]]$ScriptArgs = @(), [int]$TimeoutSec = 300)
  $python = [string]$script:Cfg.pythonExe
  $old = @{
    PROJECT_TOKEN = $env:PROJECT_TOKEN
    DG_PROJECT_REPO = $env:DG_PROJECT_REPO
    DG_REPO_DIR = $env:DG_REPO_DIR
    DG_AGENT_NUMBER = $env:DG_AGENT_NUMBER
    PYTHONIOENCODING = $env:PYTHONIOENCODING
    GIT_TERMINAL_PROMPT = $env:GIT_TERMINAL_PROMPT
  }
  try {
    $env:PROJECT_TOKEN = [string]$script:Cfg.projectToken
    $env:DG_PROJECT_REPO = [string]$script:Cfg.projectRepo
    $env:DG_REPO_DIR = $script:RepoDir
    $env:DG_AGENT_NUMBER = [string]$script:AgentNumber
    $env:PYTHONIOENCODING = "utf-8"
    $env:GIT_TERMINAL_PROMPT = "0"
    $out = (& $python $ScriptPath @ScriptArgs 2>&1 | Out-String).Trim()
    $rc = $LASTEXITCODE
    return @{ ExitCode = $rc; Output = $out }
  } catch {
    return @{ ExitCode = 1; Output = $_.Exception.Message }
  } finally {
    foreach ($k in @($old.Keys)) {
      if ($null -eq $old[$k]) {
        Remove-Item -Path ("Env:" + $k) -ErrorAction SilentlyContinue
      } else {
        Set-Item -Path ("Env:" + $k) -Value $old[$k] -ErrorAction SilentlyContinue
      }
    }
  }
}

function Invoke-Board {
  param([string[]]$BoardArgs = @())
  return Invoke-PyTool -ScriptPath $script:BoardScript -ScriptArgs $BoardArgs -TimeoutSec 180
}

function Get-JsonObjectFromText {
  param([string]$Text)
  if (-not $Text) { return $null }
  $a = $Text.IndexOf('{')
  $b = $Text.LastIndexOf('}')
  if ($a -lt 0 -or $b -le $a) { return $null }
  try {
    $raw = $Text.Substring($a, $b - $a + 1)
    return (ConvertTo-Hashtable ($raw | ConvertFrom-Json))
  } catch {
    return $null
  }
}

function Initialize-BoardRepo {
  $r = Invoke-PyTool -ScriptPath $script:GitScript -ScriptArgs @("ensure-clone") -TimeoutSec 300
  if ($r.ExitCode -eq 0) {
    Write-Log "Canonical repo ready at $($script:RepoDir) ($($r.Output -replace "`r?`n", " | "))"
    return $true
  }
  Write-Log "ensure-clone failed rc=$($r.ExitCode): $($r.Output)"
  return $false
}

function Get-BoardNext {
  $r = Invoke-Board -BoardArgs @("next", "--agent", [string]$script:AgentNumber, "--json")
  $obj = Get-JsonObjectFromText -Text $r.Output
  if (($r.ExitCode -eq 0) -and $obj -and $obj.action -and $obj.task) {
    return @{ Found = $true; Action = [string]$obj.action; Task = $obj.task; Raw = $obj }
  }
  return @{ Found = $false; ExitCode = $r.ExitCode; Output = $r.Output }
}

function Get-BoardMy {
  $r = Invoke-Board -BoardArgs @("my", "--agent", [string]$script:AgentNumber, "--json")
  $obj = Get-JsonObjectFromText -Text $r.Output
  if (($r.ExitCode -eq 0) -and $obj) { return $obj }
  return $null
}

function Get-BoardTaskInfo {
  param([string]$TaskId)
  $r = Invoke-Board -BoardArgs @("show", $TaskId, "--json")
  $obj = Get-JsonObjectFromText -Text $r.Output
  if (($r.ExitCode -eq 0) -and $obj) { return $obj }
  return $null
}

function Test-BoardTaskOwned {
  param([string]$TaskId, [bool]$Helper = $false)
  $my = Get-BoardMy
  if (-not $my) { return $false }
  if ($Helper) {
    foreach ($h in @($my.helpers)) {
      if ($h -and ([string]$h.task -eq $TaskId)) { return $true }
    }
  } else {
    foreach ($c in @($my.claims)) {
      if ($c -and ([string]$c.task -eq $TaskId)) { return $true }
    }
  }
  return $false
}

function Get-TaskReportPath {
  param([string]$TaskId, [bool]$Helper = $false, [string]$TaskReport = "")
  if ($Helper) { return "reports/helpers/$TaskId-agent-$($script:AgentNumber).md" }
  if ($TaskReport) { return $TaskReport }
  return "reports/tasks/$TaskId.md"
}

function Get-TaskBranchName {
  param([string]$TaskId, [bool]$Helper = $false)
  if ($Helper) { return "agent-$($script:AgentNumber)/help-$TaskId" }
  return "agent-$($script:AgentNumber)/$TaskId"
}

function New-BoardTaskRecord {
  param($TaskObj, [string]$Action)
  $id = [string]$TaskObj.id
  $isHelper = $Action -in @("resume-helper", "offered-help")
  $now = (Get-Date).ToUniversalTime().ToString("o")
  return @{
    agent = $script:AgentNumber
    taskId = $id
    title = [string]$TaskObj.title
    area = [string]$TaskObj.area
    brief = [string]$TaskObj.brief
    acceptance = [string]$TaskObj.acceptance
    report = (Get-TaskReportPath -TaskId $id -Helper $isHelper -TaskReport ([string]$TaskObj.report))
    branch = (Get-TaskBranchName -TaskId $id -Helper $isHelper)
    helper = $isHelper
    mode = $(if ($TaskObj.mode) { ([string]$TaskObj.mode).ToLowerInvariant() } else { "build" })
    action = $Action
    assignedAt = $now
    status = "assigned"
    sessionId = ""
  }
}

function Save-CurrentTask {
  param($Task)
  if (-not $Task) { return }
  $Task.updatedAt = (Get-Date).ToUniversalTime().ToString("o")
  [void](Write-JsonFile -Path $script:CurrentTaskPath -Object $Task)
}

function Get-CurrentTask {
  $task = Read-JsonFile -Path $script:CurrentTaskPath
  if (-not $task) { return $null }
  if (-not $task.taskId) { return $null }
  if (-not $task.ContainsKey("status") -or -not $task.status) { $task.status = "assigned" }
  if (-not $task.ContainsKey("sessionId")) { $task.sessionId = "" }
  if ($task.ContainsKey("helper")) { $task.helper = [bool]$task.helper } else { $task.helper = $false }
  $task.taskId = [string]$task.taskId
  $task.branch = Get-TaskBranchName -TaskId $task.taskId -Helper ([bool]$task.helper)
  $task.report = Get-TaskReportPath -TaskId $task.taskId -Helper ([bool]$task.helper) -TaskReport ([string]$task.report)
  return $task
}

function Clear-CurrentTask {
  try { Remove-Item -LiteralPath $script:CurrentTaskPath -Force -ErrorAction SilentlyContinue } catch {}
  try { Remove-Item -LiteralPath $script:SessionPath -Force -ErrorAction SilentlyContinue } catch {}
  $script:CurrentSessionId = ""
  $script:CurrentTask = $null
}

function Write-TaskMarkdown {
  param($Task)
  $helper = [bool]$Task.helper
  $id = [string]$Task.taskId
  $agent = $script:AgentNumber
  if ($helper) {
    $assignment = "HELPER on $id (agent-$agent)"
    $branchCmd = "python bin\ps4-git.py start-task $agent $id --helper"
    $headings = '`## Summary`, `## Changes`, `## Verification`'
    $headingsNote = '(helper assignment)'
    $minBytes = 400
    $validateCmd = "validate $id --agent $agent --helper"
    $finishCmd = "helper-done"
  } else {
    $assignment = "OWNER of $id (agent-$agent)"
    $branchCmd = "python bin\ps4-git.py start-task $agent $id"
    $headings = '`## Summary`, `## Findings`, `## Changes`, `## Verification`, `## Handoff / Next steps`'
    $headingsNote = '(owner assignment)'
    $minBytes = 900
    $validateCmd = "validate $id --agent $agent"
    $finishCmd = "done"
  }
  $template = @'
# Task {{ID}} - {{TITLE}}

**Assignment:** {{ASSIGNMENT}}

- Area: {{AREA}}
- Branch: `{{BRANCH}}`
- Report file (inside `repo\`): `{{REPORT}}`
- Workspace: `{{WORKDIR}}`; canonical clone: `{{REPO}}`; original cache: `C:\dgps4-cache\original`

## Shared skills, notes, memory and progress

- Shared skills (auto-loaded): `%USERPROFILE%\.config\opencode\skills\` - read the relevant `SKILL.md` first (`ps4-fleet`, `faithful-reconstruction`, `session-continuity`, `task-progress`, `monitor-agents`, `ios-port-playbook`, `user-instructions-first`).
- Share folder / notes-memory baseline is synced from the coordinator phone into the repo at `agent-kit/files`, checked out at `repo\agent-kit\files\`, and copied fresh into `%USERPROFILE%\.local\share\opencode\files\` on this RDP (real local copy; NOT restored across replacement RDPs, re-provisioned from the repo). Treat it as reference; keep durable progress in `repo\` and `.agent\progress\`.
- Previous-session transcripts (all your seasons, plural) are saved externally in the canonical repo under `seasons/agent-<N>/history/<season-id>.md` + `.json` with `history/index.json` and `latest.md` + `.json` (archive branch `agent-<N>/session-log`, previous seasons preserved, secrets redacted) before every restart/replacement. On a new RDP all seasons are fetched to `.agent\session-log\latest.md` + `.json` and `.agent\session-log\history\`; read them directly, or run `python bin\session_archive.py list --agent <N>` and `python bin\session_archive.py read --agent <N> --season <id|latest>` (NOT injected into OpenCode and NOT restored).
- You may choose whatever OpenCode model you want for a task: write `{"providerID":"...","id":"...","variant":"..."}` to `.agent\model.json` (or `"provider/id"`), or switch models in the OpenCode TUI. The next watchdog-created session uses your selection; no approval needed.
- Progress must survive a replacement RDP: push branches, keep changes in `repo\`, and write progress notes under `.agent\progress\` (restore allowlist also keeps `work\`, `repo\`, `AGENTS.md`/kit helpers and sanitized `.agent\current-task.json`). OpenCode session DB/chat history, the local share-folder copy and diagnostics are not restored (the share snapshot is re-provisioned from the repo).

## Brief

{{BRIEF}}

## Acceptance

{{ACCEPTANCE}}

## Required workflow for this assignment

1. Read this file and `AGENTS.md`. Check the board record with `python bin\fleet-board.py show {{ID}}`.
2. Run `python bin\ps4-git.py ensure-clone` and create/checkout your branch:
   `{{BRANCH_CMD}}`  (branch `{{BRANCH}}`)
3. Fetch the original game cache if needed: `python bin\ps4-fetch.py ensure` (populates `C:\dgps4-cache\original`; never commit originals).
4. Do the work inside `repo\`. Commit only source/scripts/docs/small derived manifests - never game binaries/media, tokens, or iOS-port artifacts.
5. Write the report at `repo\{{REPORT}}`. It MUST contain the headings {{HEADINGS}} {{HEADINGS_NOTE}}, at least {{MIN_BYTES}} bytes, and no unchecked `- [ ]` boxes. Include real commands, counts, hashes and failures.
6. Push your branch: `python bin\ps4-git.py deliver {{AGENT}} {{ID}} "<short description>"`.
7. Validate and finish: `python bin\fleet-board.py {{VALIDATE_CMD}}` then `python bin\fleet-board.py {{FINISH_CMD}} {{ID}} --agent {{AGENT}} --note "<outcome>"`.
8. Update progress at meaningful milestones: `python bin\fleet-board.py progress {{ID}} <pct> --agent {{AGENT}} --note "..."`. Also keep durable notes in `repo\` and `.agent\progress\` so a replacement RDP resumes exactly where you stopped. To request peer help: `python bin\fleet-board.py request-help {{ID}} --agent {{AGENT}} --note "<specific need>"`.
9. End your turn after `{{FINISH_CMD}}` succeeds; the watchdog checkpoints and assigns your next board task/HELP request. If delivery validation fails, fix and retry - the watchdog will nudge you with exact errors.

## Team rules

- BIG TEAM SPLIT FOR p93/p95: read docs/ps4/P93_P95_BIG_TEAM_SPLIT.md on main and execute your assigned agent-number subtask row (6 squads; every agent has a concrete debug/review/compare-against-original-game deliverable). Announce in #p93/#p95, push exact evidence on your help-<task> branch, and take another unfinished row when done.
- ORIGINAL-VS-PORT PARITY QUEUE (2027-01-01 user directive): the shared board now has par01-par14 open tasks. When your assigned task/row is finished, run fleet-board.py next, claim an open parity track or join one as helper, split rows Pxx-A..E per docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md, and compare the ORIGINAL game (C:\dgps4-cache\original) against the current port/candidate with real commands, hashes, outputs and mismatch lists to prove a faithful, truthful recompile. Never rubber-stamp. If the board has no assignable work left, the watchdog checkpoints and turns this RDP off cleanly instead of idling.
- HELPERS MUST DEBUG + REVIEW + COMPARE AGAINST ORIGINAL GAME: every DG helper (including p93/p95) must debug the real recompile, cross-review owner/peer changes, and compare behavior, rendering, UI/scoring, audio/video, level/data, save-load and crash fixes against the original game cache (C:\dgps4-cache\original: exe dumps/pseudocode/xrefs, cooked data, WARP/original runtime traces, original media, goldens, p20 playthrough parity). Reproduce claims with real commands and push concrete bugs, mismatch lists, reviewed fixes and exact evidence on your help branch; never rubber-stamp packaging/gate checks or accept placeholders. Packaging/gate helpers are not exempt from original-game comparison.
- WAVE 5: this is the REAL faithful reverse-engineered PS4 port using the original game assets and recovered original logic. Read docs/ps4/real_port_plan.md, docs/ps4/FLEET_OPERATING_MODEL.md and docs/ps4/fleet_roles.md. No clean-room guesses, placeholders, stub assets or invented formulas presented as complete.
- You own your Windows RDP: full local admin control AND you may edit any repo files on your assigned branch and deliver with `python bin\ps4-git.py deliver`. Install and use any tool or app you want (Ghidra, IDA, Binary Ninja, r2, x64dbg, WinDbg, dnSpy, LLVM, Python/pip, Node/npm, Cargo, Java, ffmpeg, emulators, winget/choco/scoop, downloads, etc.) without asking permission; report exact versions/commands. Only limits: no iOS port, no original binaries/raw media or secrets in git, no main/force-push, no new repos/PRs.
- COMPLETE THE RECOMPILE NOW: ALL 60 AGENTS WORK DRUNKEN GODDESS REFLUX PS4 recompile/final build (Wave 5); finish every remaining DG board task/helper (including p93 single-file PKG and p95 final release gate), fix the user's PS4 crash in the final build, and do not stop until the final verified package is delivered. Taming work stays paused until DG final build is done. Pick your own tasks from the board, coordinate in chat, and assign/trade tasks or concrete subtasks with other RDP agents. If a task keeps hitting provider time limits or is long, split it into smaller subtasks across multiple agents (request-help/offer-help, board helper refs, chat/DMs) instead of looping on one RDP.
- URGENT USER CRASH REPORT (relay to everyone): the user tested the gofile interim TEST-ONLY package https://gofile.io/d/izfkEH6A (TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg, 2,783,248,384 B, sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191) on PS4 and it keeps giving a crash error. Diagnose the exact crash cause and make sure it is fixed and verified in the final version. Do not mark the final package done until this crash error is fixed/verified.
- Self-organize: pick your role from the role catalog, introduce yourself in fleet chat (python bin\fleet-talk.py say "role/status" --thread roster), read chat and DMs at start and between milestones (read --to-me), talk to peers in task threads or by DM, request/offer help, propose/split tasks. Use `ssh agent-<M>` for live peer help and to inspect/fix/unblock a stuck or limited peer RDP or OpenCode (restart/replace service or session, clear limit state, restart watchdog, or arrange a replacement RDP).
- Provider free limit: the watchdog automatically checkpoints durable progress (repo branches + repo/work + .agent progress/current-task) and dispatches a brand-new RDP for this agent; keep durable progress in git, repo\ and .agent\progress\ so the fresh session resumes immediately.
- Never use or fetch the iOS port or its artifacts. Original UE5 files + public tooling only.
- Never push to main or force-push. Only the assigned branch; integrators merge to main.
- Never print, log or commit tokens/keys. Never create repos/PRs/uploads.
- Report evidence honestly (confirmed vs hypothesis vs blocker); no placeholders presented as complete.
'@
  $text = $template
  $text = $text.Replace('{{ID}}', $id)
  $text = $text.Replace('{{TITLE}}', [string]$Task.title)
  $text = $text.Replace('{{ASSIGNMENT}}', $assignment)
  $text = $text.Replace('{{AREA}}', [string]$Task.area)
  $text = $text.Replace('{{BRANCH}}', [string]$Task.branch)
  $text = $text.Replace('{{REPORT}}', [string]$Task.report)
  $text = $text.Replace('{{WORKDIR}}', $script:WorkDir)
  $text = $text.Replace('{{REPO}}', $script:RepoDir)
  $text = $text.Replace('{{BRIEF}}', [string]$Task.brief)
  $text = $text.Replace('{{ACCEPTANCE}}', [string]$Task.acceptance)
  $text = $text.Replace('{{BRANCH_CMD}}', $branchCmd)
  $text = $text.Replace('{{HEADINGS}}', $headings)
  $text = $text.Replace('{{HEADINGS_NOTE}}', $headingsNote)
  $text = $text.Replace('{{MIN_BYTES}}', [string]$minBytes)
  $text = $text.Replace('{{VALIDATE_CMD}}', $validateCmd)
  $text = $text.Replace('{{FINISH_CMD}}', $finishCmd)
  $text = $text.Replace('{{AGENT}}', [string]$agent)
  $path = Join-Path $script:WorkDir "TASK.md"
  try {
    [IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
    return $true
  } catch {
    Write-Log "Could not write TASK.md: $($_.Exception.Message)"
    return $false
  }
}

function Start-BoardTaskSession {
  param($Svc, $State, $Task)
  if (-not (Write-TaskMarkdown -Task $Task)) { return "retry" }
  $Task.status = "assigned"
  $Task.sessionId = ""
  Save-CurrentTask -Task $Task
  try { Remove-Item -LiteralPath $script:SessionPath -Force -ErrorAction SilentlyContinue } catch {}
  $mode = "build"
  if ($Task.mode -and (([string]$Task.mode).ToLowerInvariant() -eq "plan")) { $mode = "plan" }
  $selectedModel = Get-OpenCodeModelSelection
  $modelLabel = Get-OpenCodeModelLabel -Selection $selectedModel
  $sid = ""
  try {
    $newSession = New-OpenCodeSession -Svc $Svc -AgentMode $mode
    $sid = [string]$newSession.id
    Write-Log "Created fresh OpenCode session $sid (agent-$($script:AgentNumber), task=$($Task.taskId), helper=$([bool]$Task.helper), mode=$mode, model=$modelLabel)"
    [void](Write-JsonFile -Path $script:SessionPath -Object @{ sessionId = $sid; createdAt = (Get-Date).ToUniversalTime().ToString("o"); runId = [string]$script:Cfg.runId; model = $modelLabel; agent = $mode; taskId = [string]$Task.taskId })
  } catch {
    Write-Log "Session create failed: $($_.Exception.Message)"
    return "retry"
  }
  Mark-PreexistingEventsHandled -Svc $Svc -SessionId $sid -State $State
  $teamNote = " Shared skills are installed in %USERPROFILE%\.config\opencode\skills (read relevant SKILL.md: ps4-fleet, faithful-reconstruction, session-continuity, task-progress); share folder / notes-memory baseline is synced from the coordinator phone into the repo at agent-kit\files, checked out at repo\agent-kit\files, and copied fresh into %USERPROFILE%\.local\share\opencode\files (real local copy; NOT restored across replacement RDPs, re-provisioned from the repo). ALL YOUR SEASONS (plural; previous seasons preserved) are saved externally in the repo under seasons\agent-<N>\history\<season-id>.md + .json with history\index.json and latest.md + .json (archive branch agent-<N>/session-log) before restarts, and fetched on a new RDP to .agent\session-log\latest.md + .json and .agent\session-log\history\: read them directly at startup if present and relevant (NOT injected into OpenCode session DB); list seasons with python bin\session_archive.py list --agent <N> and read any previous season with python bin\session_archive.py read --agent <N> --season <id|latest>; current task is always TASK.md. Keep progress in repo\ and .agent\progress\ so it survives a replacement RDP. COMPLETE THE RECOMPILE NOW: ALL 60 agents must finish the Drunken Goddess Reflux PS4 recompile/final build (Wave 5) - complete every remaining DG board task/helper (including p93 single-file PKG, p95 final release gate and the PS4 crash fix) and do not stop until the final verified package is delivered; Taming paused. BIG TEAM SPLIT for p93/p95: docs/ps4/P93_P95_BIG_TEAM_SPLIT.md on main maps every agent to a concrete debug/review/compare-against-original-game subtask row - read your row, announce in #p93/#p95, and push evidence. HELPERS: every DG helper (including p93/p95) must debug the real recompile, review owner/peer changes, and compare behavior/assets against the original game (C:\dgps4-cache\original exe dumps/pseudocode, cooked data, WARP/original traces, goldens, playthrough parity), reproducing claims with real commands; never rubber-stamp or pass placeholders. Read docs/ps4/real_port_plan.md, docs/ps4/FLEET_OPERATING_MODEL.md and docs/ps4/fleet_roles.md. YOU OWN YOUR RDP: full local admin control - install/use any tool or app, edit repo files on your branch and deliver with ps4-git.py. You also control peer RDPs over Tailscale SSH (ssh agent-<M> or ssh RDP@agent-<M>, key/config in C:\ProgramData\opencode\fleet): use them for parallel runs/tests/debugging, fix/unblock peers stuck or limited (repair their OpenCode/RDP), and assign tasks/subtasks to other RDP agents. Talk to peers: python bin\fleet-talk.py say `"role/status`" --thread roster ; python bin\fleet-talk.py read --to-me --limit 20 ; task threads/DMs; pick your own tasks from the board, request/offer help, split long tasks across agents. Choose whatever OpenCode model you want per task (write providerID/id/variant JSON to .agent\model.json or switch in the TUI). CRITICAL USER CRASH REPORT: the gofile interim TEST-ONLY package https://gofile.io/d/izfkEH6A (TEST-INCOMPLETE-NOT-RELEASE-interim-6c411665.pkg, 2,783,248,384 B, sha256 6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191) keeps giving a crash error on PS4 - diagnose the exact cause and make sure it is fixed and verified in the final version. If the provider hits its free limit, the watchdog saves all seasons to repo seasons/, checkpoints repo/work/.agent progress and dispatches a brand-new RDP for this agent - keep durable progress in git branches, repo\ and .agent\progress\. If no open task is ready, fleet-board.py next auto-joins you as HELPER on an active task (owners: use request-help and split concrete subtasks). PARITY QUEUE (2027-01-01): when your assigned task/row is done, claim/join an open par01-par14 track via fleet-board.py next, split rows per docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md, and compare the original game (C:\\dgps4-cache\\original) against the port with real commands/hashes/mismatches; if no board work is assignable the watchdog turns this RDP off cleanly (no idle RDP). No clean-room guesses, placeholders or fake assets."
  if ([bool]$Task.helper) {
    $prompt = "You are agent-$($script:AgentNumber) assigned as HELPER on task $($Task.taskId) - $($Task.title). Read TASK.md in $($script:WorkDir) first, follow AGENTS.md, create branch $($Task.branch) with ps4-git.py start-task $($script:AgentNumber) $($Task.taskId) --helper, do the work in repo\, write $($Task.report), push with ps4-git.py deliver, then run fleet-board.py helper-done $($Task.taskId) --agent $($script:AgentNumber) after validation passes. Read docs/ps4/P93_P95_BIG_TEAM_SPLIT.md for your assigned agent-number p93/p95 subtask row. Do not modify main or other agents' work. For par01-par14 tasks read docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md and execute one concrete Pxx row with real original-vs-port comparison evidence. Also debug and review the real recompile and compare behavior/assets against the original game with real commands; report concrete bugs/mismatches/fixes and never rubber-stamp." + $teamNote
  } else {
    $prompt = "You are agent-$($script:AgentNumber) assigned OWNER of task $($Task.taskId) - $($Task.title). Read TASK.md in $($script:WorkDir) first, follow AGENTS.md, create/checkout branch $($Task.branch) with ps4-git.py start-task $($script:AgentNumber) $($Task.taskId), do the work in repo\, write final report $($Task.report), push with ps4-git.py deliver, then run fleet-board.py done $($Task.taskId) --agent $($script:AgentNumber) after validation passes. Split concrete debug/review/compare-against-original-game subtasks to your helpers per docs/ps4/P93_P95_BIG_TEAM_SPLIT.md (for par01-par14 tracks split the Pxx-A..E rows in docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md). Work autonomously, verify with real commands, and do not stop until done is recorded (or report a concrete blocker with request-help)." + $teamNote
  }
  # Visible freshness marker: the restored task prompt is otherwise identical on
  # every fresh RDP, which makes a new session look like the old transcript.
  $freshStamp = (Get-Date).ToUniversalTime().ToString('o')
  $prompt = "[fresh-session $sid started $freshStamp run $($script:Cfg.runId)] " + $prompt
  try {
    $null = Send-OpenCodePrompt -Svc $Svc -SessionId $sid -Text $prompt
    Write-Log "Sent task prompt to session $sid (task=$($Task.taskId), helper=$([bool]$Task.helper), branch=$($Task.branch))"
  } catch {
    Write-Log "Sending task prompt to session $sid failed: $($_.Exception.Message)"
    return "retry"
  }
  $Task.sessionId = $sid
  Save-CurrentTask -Task $Task
  $script:CurrentSessionId = $sid
  $script:CurrentTask = $Task
  return "started"
}

function Initialize-BoardSession {
  param($Svc, $State)
  $task = Get-CurrentTask
  if ($task) {
    $id = [string]$task.taskId
    $isHelper = [bool]$task.helper
    $owned = Test-BoardTaskOwned -TaskId $id -Helper $isHelper
    $info = Get-BoardTaskInfo -TaskId $id
    $recordedDone = $false
    if ($info) {
      if ($isHelper) {
        if ($info.helpers) {
          $h = $info.helpers."agent-$($script:AgentNumber)"
          if ($h -and ([string]$h.status -eq "done")) { $recordedDone = $true }
        }
      } elseif ([string]$info.state -eq "done") {
        $recordedDone = $true
      }
    }
    if ($recordedDone) {
      Write-Log "Stored task $id is already recorded done on the board; clearing local state and advancing"
      Clear-CurrentTask
      [void](Invoke-CheckpointSave -Reason "startup_done:$id" -Retries 1)
    } elseif ($owned -and $info -and $info.task) {
      $t = $info.task
      $task.title = [string]$t.title
      $task.area = [string]$t.area
      $task.brief = [string]$t.brief
      $task.acceptance = [string]$t.acceptance
      $task.branch = Get-TaskBranchName -TaskId $id -Helper $isHelper
      $task.report = Get-TaskReportPath -TaskId $id -Helper $isHelper -TaskReport ([string]$t.report)
      if (-not $task.assignedAt) { $task.assignedAt = (Get-Date).ToUniversalTime().ToString("o") }
      $taskSid = [string]$task.sessionId
      # Keep only the wait entry belonging to this task's current session; stale
      # entries from earlier sessions must never trigger a new session.
      if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits) {
        $prunedWaits = $false
        foreach ($waitKey in @($State.sessionWaits.Keys)) {
          $waitKeyText = [string]$waitKey
          if (-not $taskSid -or ($waitKeyText -ne $taskSid)) {
            $State.sessionWaits.Remove($waitKey)
            $prunedWaits = $true
          }
        }
        if ($prunedWaits) { Save-WatchdogState -State $State }
      }
      $sessionExists = $false
      if ($taskSid) { $sessionExists = Test-SessionExists -Svc $Svc -SessionId $taskSid }
      if ($taskSid -and $sessionExists -and $State.ContainsKey("sessionWaits") -and $State.sessionWaits -and $State.sessionWaits.ContainsKey($taskSid)) {
        $waitEntry = $State.sessionWaits[$taskSid]
        $waitUntil = $null
        try { if ($waitEntry -and $waitEntry.retryAt) { $waitUntil = [datetime]::Parse([string]$waitEntry.retryAt).ToUniversalTime() } } catch {}
        if ($waitUntil -and ((Get-Date).ToUniversalTime() -lt $waitUntil)) {
          $script:CurrentSessionId = $taskSid
          $script:CurrentTask = $task
          Write-Log ("Resuming owned task {0} while the free-limit wait window is active until {1} (session {2} exists); waiting on the same RDP without probing before retryAt." -f $id, $waitUntil.ToString("o"), $taskSid)
          return "started"
        }
        $script:CurrentSessionId = $taskSid
        $script:CurrentTask = $task
        Write-Log ("Resuming owned task {0}; free-limit wait elapsed and session {1} still exists, re-probing on this RDP." -f $id, $taskSid)
        return "started"
      }
      if ($taskSid -and -not $sessionExists) {
        # New RDP / fresh OpenCode DB (session DB is never restored): the stored
        # session is gone. Discard any restored wait window so the replacement
        # RDP gets its task prompt immediately (after the startup /restart).
        if ($State.ContainsKey("sessionWaits") -and $State.sessionWaits -and $State.sessionWaits.ContainsKey($taskSid)) {
          $State.sessionWaits.Remove($taskSid)
        }
        foreach ($errKey in @($State.handledErrors.Keys)) {
          $errEntry = $State.handledErrors[$errKey]
          if ($errEntry -and ([string]$errEntry.session -eq $taskSid) -and ([string]$errEntry.status -in @("waiting_limit", "replacement_requested"))) {
            $errEntry.status = "superseded"
            $errEntry.reason = "session_gone_on_startup"
          }
        }
        Save-WatchdogState -State $State
        Write-Log ("Owned task {0} stored session {1} does not exist on this RDP; discarding stale wait state and starting a fresh session." -f $id, $taskSid)
      }
      Write-Log "Resuming owned task $id (helper=$isHelper, branch=$($task.branch)) with a fresh session"
      if ($task.status -ne "assigned") { $task.status = "assigned" }
      return (Start-BoardTaskSession -Svc $Svc -State $State -Task $task)
    } else {
      Write-Log "Stored task $id is no longer active/owned; clearing local current task"
      Clear-CurrentTask
    }
  }
  $n = Get-BoardNext
  if (-not $n.Found) {
    if ($n.ExitCode -ne 2) { Write-Log "Board next returned rc=$($n.ExitCode): $($n.Output)" }
    return "wait"
  }
  $newTask = New-BoardTaskRecord -TaskObj $n.Task -Action $n.Action
  Write-Log "Board assigned task $($newTask.taskId) to agent-$($script:AgentNumber) (action=$($n.Action), helper=$([bool]$newTask.helper), branch=$($newTask.branch))"
  return (Start-BoardTaskSession -Svc $Svc -State $State -Task $newTask)
}

function Initialize-SimpleSession {
  param($Svc, $State)
  # Minimal MCP-only (no skills) test mode: no board/task/repo/checkpoint state,
  # just a fresh OpenCode session with the configured simple prompt.
  $mode = "build"
  $selectedModel = Get-OpenCodeModelSelection
  $modelLabel = Get-OpenCodeModelLabel -Selection $selectedModel
  $sid = ""
  try {
    $newSession = New-OpenCodeSession -Svc $Svc -AgentMode $mode
    $sid = [string]$newSession.id
    Write-Log "Created fresh OpenCode session $sid (agent-$($script:AgentNumber), simpleTask=$($script:SimpleTask), mode=$mode, model=$modelLabel, $($script:SimpleDetail))"
    [void](Write-JsonFile -Path $script:SessionPath -Object @{ sessionId = $sid; createdAt = (Get-Date).ToUniversalTime().ToString("o"); runId = [string]$script:Cfg.runId; model = $modelLabel; agent = $mode; taskId = "simple-test" })
  } catch {
    Write-Log "Session create failed: $($_.Exception.Message)"
    return "retry"
  }
  Mark-PreexistingEventsHandled -Svc $Svc -SessionId $sid -State $State
  try {
    $null = Send-OpenCodePrompt -Svc $Svc -SessionId $sid -Text $script:SimpleTask
    Write-Log "Sent simple task prompt to session $sid (prompt=$($script:SimpleTask), $($script:SimpleDetail); no restore)"
  } catch {
    Write-Log "Sending simple task prompt to session $sid failed: $($_.Exception.Message)"
    return "retry"
  }
  $script:CurrentSessionId = $sid
  return "started"
}

function Get-BoardWatchdogAction {
  try {
    $r = Invoke-Board -BoardArgs @("watchdog-info", "--agent", [string]$script:AgentNumber)
    $info = Get-JsonObjectFromText -Text $r.Output
    if ($info -and $info.action) { return [string]$info.action }
  } catch {}
  return ""
}

function Get-BoardAllDone {
  return ((Get-BoardWatchdogAction) -eq "all_done")
}

function Try-AdoptBoardWork {
  param($Svc, $State)
  $n = Get-BoardNext
  if ($n.Found) {
    $newTask = New-BoardTaskRecord -TaskObj $n.Task -Action $n.Action
    Write-Log "Standby picked up task $($newTask.taskId) (action=$($n.Action), helper=$([bool]$newTask.helper))"
    $res = Start-BoardTaskSession -Svc $Svc -State $State -Task $newTask
    if ($res -eq "started") { return "started" }
    return "wait"
  }
  $action = Get-BoardWatchdogAction
  if ($action -eq "all_done") {
    Write-Log "All board tasks are done and no help requests remain; archiving session + checkpoint and requesting shutdown."
    [void](Invoke-SessionArchive -Reason "all_tasks_done" -Retries 1)
    [void](Invoke-CheckpointSave -Reason "all_tasks_done" -Retries 1)
    $State.shutdownRequested = $true
    Save-WatchdogState -State $State
    Request-Shutdown -Reason "all_tasks_done"
    return "stop"
  }
  if ($action -eq "watch") {
    # User directive 2027-01-01: no idle RDPs. The board has no open/helper work
    # assignable to this agent; checkpoint and turn this RDP off cleanly.
    Write-Log "No board work assignable to agent-$($script:AgentNumber) (watchdog action=watch); archiving session + checkpoint and requesting shutdown (no idle RDP)."
    [void](Invoke-SessionArchive -Reason "no_assignable_work" -Retries 1)
    [void](Invoke-CheckpointSave -Reason "no_assignable_work" -Retries 1)
    $State.shutdownRequested = $true
    Save-WatchdogState -State $State
    Request-Shutdown -Reason "no_assignable_work"
    return "stop"
  }
  return "wait"
}

function Send-TaskNudge {
  param($Svc, [string]$SessionId, $Task, [string]$Reason)
  $helper = [bool]$Task.helper
  $cmd = if ($helper) { "helper-done" } else { "done" }
  $valArgs = if ($helper) { "validate $($Task.taskId) --agent $($script:AgentNumber) --helper" } else { "validate $($Task.taskId) --agent $($script:AgentNumber)" }
  $startHelp = if ($helper) { " --helper" } else { "" }
  $heading = "## Summary`n## Findings`n## Changes`n## Verification`n## Handoff / Next steps"
  if ($helper) { $heading = "## Summary`n## Changes`n## Verification" }
  $nudge = "Task $($Task.taskId) is NOT delivered yet. $Reason`nContinue the task now in $($script:WorkDir):`n1. Work on branch $($Task.branch) (python bin\ps4-git.py start-task $($script:AgentNumber) $($Task.taskId)$startHelp).`n2. Write the final report at repo\$($Task.report) with headings:`n$heading`nNo unchecked '- [ ]' boxes; include real commands/results.`n3. Commit and push: python bin\ps4-git.py deliver $($script:AgentNumber) $($Task.taskId) `"describe completed work`"`n4. Validate: python bin\fleet-board.py $valArgs (must print VALID).`n5. Finish: python bin\fleet-board.py $cmd $($Task.taskId) --agent $($script:AgentNumber) --note `"outcome`"`nEnd your turn only after $cmd succeeds."
  try {
    $null = Send-OpenCodePrompt -Svc $Svc -SessionId $SessionId -Text $nudge
    Write-Log "Sent delivery nudge to session $SessionId for task $($Task.taskId): $Reason"
  } catch {
    Write-Log "Delivery nudge failed for task $($Task.taskId): $($_.Exception.Message)"
  }
}

function Advance-AfterTask {
  param($Svc, $State, [string]$CompletedTaskId)
  [void](Invoke-SessionArchive -Reason "task_complete:$CompletedTaskId" -Retries 1)
  [void](Invoke-CheckpointSave -Reason "task_complete:$CompletedTaskId" -Retries 2)
  Clear-CurrentTask
  $n = Get-BoardNext
  if ($n.Found) {
    $newTask = New-BoardTaskRecord -TaskObj $n.Task -Action $n.Action
    Write-Log "Advancing to next board task $($newTask.taskId) (action=$($n.Action), helper=$([bool]$newTask.helper))"
    $res = Start-BoardTaskSession -Svc $Svc -State $State -Task $newTask
    if ($res -eq "started") {
      $script:WaitingForWork = $false
    } else {
      $script:WaitingForWork = $true
      $script:LastBoardPoll = Get-Date
    }
    return
  }
  $script:WaitingForWork = $true
  $script:LastBoardPoll = Get-Date
  $action = Get-BoardWatchdogAction
  if ($action -eq "all_done" -or $action -eq "watch") {
    if ($action -eq "all_done") {
      $why = "all_tasks_done"
      Write-Log "All board tasks are done; archiving session + checkpoint and requesting shutdown."
    } else {
      $why = "no_assignable_work"
      Write-Log "No board work assignable to agent-$($script:AgentNumber) (watchdog action=watch); archiving session + checkpoint and requesting shutdown (no idle RDP)."
    }
    [void](Invoke-SessionArchive -Reason $why -Retries 1)
    [void](Invoke-CheckpointSave -Reason $why -Retries 1)
    $State.shutdownRequested = $true
    Save-WatchdogState -State $State
    Request-Shutdown -Reason $why
    $script:StopWatchdog = $true
  } else {
    Write-Log "No board work available right now; entering standby and polling every $($script:BoardPollSeconds)s."
  }
}

function Invoke-TaskCompletionCheck {
  param($Svc, $State)
  $task = Get-CurrentTask
  if (-not $task) { return }
  if ([string]$task.status -ne "assigned") { return }
  $active = @(Get-ActiveSessionIds -Svc $Svc)
  $only = [string]$script:CurrentSessionId
  $evt = Get-CompletedIdleEvent -Svc $Svc -State $State -ActiveIds $active -OnlySessionId $only
  if (-not $evt) { return }
  $sid = [string]$evt.Session.id
  $fp = [string]$evt.Fingerprint
  if ($State.handledCompletions.ContainsKey($fp)) { return }

  $id = [string]$task.taskId
  $helper = [bool]$task.helper
  $info = Get-BoardTaskInfo -TaskId $id
  if ($helper) {
    $helperDone = $false
    $helperActive = $false
    if ($info -and $info.helpers) {
      $h = $info.helpers."agent-$($script:AgentNumber)"
      if ($h) {
        if ([string]$h.status -eq "done") { $helperDone = $true } else { $helperActive = $true }
      }
    }
    if ($helperDone) {
      $State.handledCompletions[$fp] = @{ status = "completed"; task = $id; helper = $true; session = $sid; at = (Get-Date).ToUniversalTime().ToString("o") }
      Save-WatchdogState -State $State
      Write-Log "Task complete (helper ref already done): task=$id session=$sid"
      $task.status = "completed"; $task.completedAt = (Get-Date).ToUniversalTime().ToString("o"); Save-CurrentTask -Task $task
      Advance-AfterTask -Svc $Svc -State $State -CompletedTaskId $id
      return
    }
    if (-not $helperActive) {
      $State.handledCompletions[$fp] = @{ status = "reassigned"; task = $id; helper = $true; session = $sid; at = (Get-Date).ToUniversalTime().ToString("o") }
      Save-WatchdogState -State $State
      Write-Log "Helper claim for $id is no longer active; moving to next board work"
      Clear-CurrentTask
      Advance-AfterTask -Svc $Svc -State $State -CompletedTaskId $id
      return
    }
  } else {
    $taskState = ""
    if ($info -and $info.state) { $taskState = [string]$info.state }
    if ($taskState -eq "done") {
      $State.handledCompletions[$fp] = @{ status = "completed"; task = $id; session = $sid; at = (Get-Date).ToUniversalTime().ToString("o") }
      Save-WatchdogState -State $State
      Write-Log "Task complete (done ref already recorded): task=$id session=$sid"
      $task.status = "completed"; $task.completedAt = (Get-Date).ToUniversalTime().ToString("o"); Save-CurrentTask -Task $task
      Advance-AfterTask -Svc $Svc -State $State -CompletedTaskId $id
      return
    }
    if ($taskState -ne "claimed" -or -not (Test-BoardTaskOwned -TaskId $id -Helper $false)) {
      $State.handledCompletions[$fp] = @{ status = "reassigned"; task = $id; session = $sid; at = (Get-Date).ToUniversalTime().ToString("o") }
      Save-WatchdogState -State $State
      Write-Log "Claim for task $id is no longer held by agent-$($script:AgentNumber) (state=$taskState); moving to next board work"
      Clear-CurrentTask
      Advance-AfterTask -Svc $Svc -State $State -CompletedTaskId $id
      return
    }
  }

  # Still ours: validate the pushed branch + report. If valid, record done/helper-done autonomously.
  $vArgs = @("validate", $id, "--agent", [string]$script:AgentNumber, "--json")
  if ($helper) { $vArgs += "--helper" }
  $vr = Invoke-Board -BoardArgs $vArgs
  $vObj = Get-JsonObjectFromText -Text $vr.Output
  if ($vr.ExitCode -eq 0 -and $vObj -and [bool]$vObj.ok) {
    $doneArgs = if ($helper) { @("helper-done", $id, "--agent", [string]$script:AgentNumber, "--note", "auto: validated idle delivery") } else { @("done", $id, "--agent", [string]$script:AgentNumber, "--note", "auto: validated idle delivery") }
    $dr = Invoke-Board -BoardArgs $doneArgs
    if ($dr.ExitCode -eq 0) {
      $State.handledCompletions[$fp] = @{ status = "completed"; task = $id; helper = $helper; session = $sid; at = (Get-Date).ToUniversalTime().ToString("o") }
      Save-WatchdogState -State $State
      $task.status = "completed"; $task.completedAt = (Get-Date).ToUniversalTime().ToString("o"); Save-CurrentTask -Task $task
      Write-Log "Task complete: task=$id helper=$helper session=$sid ($($dr.Output -replace "`r?`n", " | "))"
      Advance-AfterTask -Svc $Svc -State $State -CompletedTaskId $id
      return
    }
    $reason = "Branch/report validated but $($doneArgs[0]) failed: $(($dr.Output -replace "`r?`n", " | "))"
  } else {
    $errs = @()
    if ($vObj -and $vObj.errors) { $errs = @($vObj.errors | ForEach-Object { [string]$_ }) }
    if ($errs.Count -eq 0) { $errs = @($vr.Output -replace "`r?`n", " | ") }
    $reason = "Delivery validation failed: " + ($errs -join "; ")
  }
  $State.handledCompletions[$fp] = @{ status = "nudged"; task = $id; helper = $helper; session = $sid; reason = $reason; at = (Get-Date).ToUniversalTime().ToString("o") }
  Save-WatchdogState -State $State
  Write-Log "Task $id not delivered after idle turn: $reason"
  Send-TaskNudge -Svc $Svc -SessionId $sid -Task $task -Reason $reason
}

if ($FunctionsOnly) { return }

# ---------------------------------------------------------------- main loop
$script:Cfg = Get-WatchdogConfig
$script:AgentNumber = [int]$script:Cfg.agent
$script:AgentName = "agent-$($script:AgentNumber)"
if ($script:Cfg.workDir) { Set-WorkPaths -WorkDir ([string]$script:Cfg.workDir) }
$script:CurrentSessionId = ""
$script:StopWatchdog = $false
$script:Initialized = $false
$script:CleanedRestoredSessions = $false
$script:StartupRestartDone = $false
$script:WaitingForWork = $false
$script:LastBoardPoll = [DateTime]::MinValue
$script:StartedAt = Get-Date
$script:JobLimitMinutes = 350
$script:JobLimitMarginMinutes = 12
$script:RepoReady = $false
$script:SessionArchiveFetched = $false
$script:SimpleTask = ""
if ($script:Cfg.ContainsKey("simpleTask") -and $script:Cfg["simpleTask"]) {
  $script:SimpleTask = ([string]$script:Cfg["simpleTask"]).Trim()
}
$script:SimpleMode = [bool]$script:SimpleTask
$script:SimpleDisableParts = @()
if ($script:Cfg.ContainsKey("noSkills") -and [bool]$script:Cfg["noSkills"]) { $script:SimpleDisableParts += "no skills" }
elseif ($script:Cfg.ContainsKey("reaSkillOnly") -and [bool]$script:Cfg["reaSkillOnly"]) { $script:SimpleDisableParts += "REA skill only" }
else { $script:SimpleDisableParts += "skills enabled" }
if ($script:Cfg.ContainsKey("noMcp") -and [bool]$script:Cfg["noMcp"]) { $script:SimpleDisableParts += "no MCP" }
else { $script:SimpleDisableParts += "MCP enabled" }
$script:SimpleDetail = ($script:SimpleDisableParts -join ", ")

if (-not (Test-Path -LiteralPath $script:AgentDir)) {
  New-Item -ItemType Directory -Force -Path $script:AgentDir | Out-Null
  try { & icacls.exe $script:AgentDir /grant "*S-1-5-11:(OI)(CI)M" /T /Q | Out-Null } catch {}
}

if (Test-Path -LiteralPath $script:ShutdownRequestPath) {
  try {
    Remove-Item -LiteralPath $script:ShutdownRequestPath -Force -ErrorAction Stop
    Write-Log "Removed stale shutdown-request.json at watchdog startup."
  } catch {
    Write-Log "Could not remove stale shutdown-request.json: $($_.Exception.Message)"
  }
}
$state = Load-WatchdogState
$startupModelLabel = Get-OpenCodeModelLabel -Selection (Get-OpenCodeModelSelection)
$modeLabel = "board"
if ($script:SimpleMode) { $modeLabel = "simpleTask=" + $script:SimpleTask + " (" + $script:SimpleDetail + ", no restore)" }
Write-Log "Agent watchdog started (pid=$PID, version=$($script:WatchdogVersion), $($script:AgentName), model=$startupModelLabel, run=$($script:Cfg.runId), workDir=$($script:WorkDir), repo=$($script:Cfg.projectRepo), mode=$modeLabel)."

function Start-OpenCodeServiceTask {
  try {
    $task = Get-ScheduledTask -TaskName "OpenCodeServiceStart" -ErrorAction SilentlyContinue
    if (-not $task) { return $false }
    Start-ScheduledTask -TaskName "OpenCodeServiceStart" -ErrorAction Stop
    Write-Log "Triggered scheduled task OpenCodeServiceStart (user=$($task.Principal.UserId))."
    return $true
  } catch {
    Write-Log "Could not trigger OpenCodeServiceStart: $($_.Exception.Message)"
    return $false
  }
}

$lastCheckpoint = Get-Date
$serviceMissingSince = $null
$lastServiceStartTry = [DateTime]::MinValue

while (-not $script:StopWatchdog) {
  try {
    if (Test-Path -LiteralPath $script:ShutdownRequestPath) {
      Start-Sleep -Seconds 5
      continue
    }
    if (((Get-Date) - $script:StartedAt).TotalMinutes -ge ($script:JobLimitMinutes - $script:JobLimitMarginMinutes)) {
      if ($script:SimpleMode) {
        Write-Log "Approaching job time limit ($($script:JobLimitMinutes)m); simple-task mode ($($script:SimpleDetail), no archive/checkpoint) - dispatching replacement RDP for agent-$($script:AgentNumber) (2-minute shutdown grace)."
      } else {
        Write-Log "Approaching job time limit ($($script:JobLimitMinutes)m); saving session archive + checkpoint and dispatching replacement RDP for agent-$($script:AgentNumber) (2-minute shutdown grace)."
        [void](Invoke-SessionArchive -Reason "job_time_limit" -Retries 2)
        [void](Invoke-CheckpointSave -Reason "job_time_limit" -Retries 2)
      }
      [void](Request-ReplacementRun)
      Request-Shutdown -Reason "job_time_limit" -GraceSeconds $script:ShutdownGraceSeconds
      $script:StopWatchdog = $true
      break
    }
    if (-not $script:SimpleMode) {
      if (-not $script:RepoReady) {
        $script:RepoReady = Initialize-BoardRepo
        if (-not $script:RepoReady) {
          Start-Sleep -Seconds $script:PollSeconds
          continue
        }
      }
      if (-not $script:SessionArchiveFetched) {
        # External session continuity: fetch latest + all previous seasons from
        # repo seasons/agent-<N>/history/ into workspace .agent/session-log/
        # (latest.md/.json + history/); never inject into OpenCode DB.
        $script:SessionArchiveFetched = [bool](Invoke-SessionArchive -Reason "startup_fetch" -Fetch)
      }
    } else {
      $script:RepoReady = $true
      $script:SessionArchiveFetched = $true
    }
    $svc = Get-OpenCodeService
    if (-not $svc) {
      $now = Get-Date
      if (-not $serviceMissingSince) {
        $serviceMissingSince = $now
        Write-Log "OpenCode service not found yet; waiting..."
      } elseif (($now - $serviceMissingSince).TotalSeconds -ge 240) {
        Write-Log "OpenCode service missing for 240s; dispatching a replacement RDP."
        $State.shutdownRequested = $true
        Save-WatchdogState -State $State
        if (-not $script:SimpleMode) {
          [void](Invoke-SessionArchive -Reason "service_missing" -Retries 1)
          [void](Invoke-CheckpointSave -Reason "service_missing" -Retries 1)
        }
        [void](Request-ReplacementRun)
        Request-Shutdown -Reason "service_missing"
        $script:StopWatchdog = $true
        break
      }
      if (($now - $lastServiceStartTry).TotalSeconds -ge 25) {
        $lastServiceStartTry = $now
        [void](Start-OpenCodeServiceTask)
      }
      Start-Sleep -Seconds $script:PollSeconds
      continue
    }
    $serviceMissingSince = $null

    if (-not $script:StartupRestartDone) {
      # User directive 2026-12-31: on every new RDP run /restart (service restart)
      # FIRST, before creating a session or sending any task prompt / "complete".
      $script:StartupRestartDone = $true
      [void](Invoke-StartupServiceRestart)
      Start-Sleep -Seconds 2
      continue
    }

    if (-not $script:CleanedRestoredSessions) {
      $script:CleanedRestoredSessions = $true
      [void](Remove-LimitedRestoredSessions -Svc $svc -State $state)
    }

    $sessions = @(Get-OpenCodeSessions -Svc $svc -Limit 12)
    Approve-PendingPermissions -Svc $svc -Sessions $sessions

    if (-not $script:Initialized) {
      if ($script:SimpleMode) {
        $res = Initialize-SimpleSession -Svc $svc -State $state
        if ($res -eq "started") {
          $script:Initialized = $true
          $script:WaitingForWork = $false
          $lastCheckpoint = Get-Date
          Write-Log "Watchdog initialized with simple task prompt '$($script:SimpleTask)' ($($script:SimpleDetail); no restore)."
        } else {
          Start-Sleep -Seconds $script:PollSeconds
          continue
        }
      } else {
        $res = Initialize-BoardSession -Svc $svc -State $state
        if ($res -eq "wait") {
          $script:Initialized = $true
          $script:WaitingForWork = $true
          $script:LastBoardPoll = Get-Date
          Write-Log "Watchdog initialized on standby: no board work available yet."
        } elseif ($res -eq "started") {
          $script:Initialized = $true
          $script:WaitingForWork = $false
          $lastCheckpoint = Get-Date
          Write-Log "Watchdog initialized with active task."
        } else {
          Start-Sleep -Seconds $script:PollSeconds
          continue
        }
      }
    }

    # If a free-limit wait window elapsed during this run and the limited session
    # disappeared (failed sessions may not persist), start a fresh session on
    # this same RDP and resume the owned task instead of probing a 404 session.
    if ($script:Initialized -and -not $script:WaitingForWork -and -not $script:SimpleMode) {
      $curSid = [string]$script:CurrentSessionId
      if ($curSid -and $State.ContainsKey("sessionWaits") -and $State.sessionWaits -and $State.sessionWaits.ContainsKey($curSid)) {
        $waitEntry = $State.sessionWaits[$curSid]
        $waitAt = $null
        try { if ($waitEntry -and $waitEntry.retryAt) { $waitAt = [datetime]::Parse([string]$waitEntry.retryAt).ToUniversalTime() } } catch {}
        if ($waitAt -and ((Get-Date).ToUniversalTime() -ge $waitAt) -and (-not (Test-SessionExists -Svc $svc -SessionId $curSid))) {
          $State.sessionWaits.Remove($curSid)
          foreach ($errKey in @($State.handledErrors.Keys)) {
            $errEntry = $State.handledErrors[$errKey]
            if ($errEntry -and ([string]$errEntry.session -eq $curSid) -and ([string]$errEntry.status -eq "waiting_limit")) {
              $errEntry.status = "superseded"
              $errEntry.reason = "session_gone_after_wait"
            }
          }
          Save-WatchdogState -State $State
          Write-Log ("Free-limit wait elapsed but session {0} no longer exists; starting a fresh session on the same RDP (no replacement)." -f $curSid)
          $waitTask = Get-CurrentTask
          if ($waitTask) {
            $resume = Start-BoardTaskSession -Svc $svc -State $State -Task $waitTask
            if ($resume -eq "started") { $lastCheckpoint = Get-Date }
          } else {
            $script:CurrentSessionId = ""
            try { Remove-Item -LiteralPath $script:SessionPath -Force -ErrorAction SilentlyContinue } catch {}
          }
        }
      }
    }

    if ($script:WaitingForWork) {
      if (((Get-Date) - $script:LastBoardPoll).TotalSeconds -ge $script:BoardPollSeconds) {
        $script:LastBoardPoll = Get-Date
        $wr = Try-AdoptBoardWork -Svc $svc -State $state
        if ($wr -eq "started") {
          $script:WaitingForWork = $false
          $lastCheckpoint = Get-Date
        } elseif ($wr -eq "stop") {
          break
        }
      }
      if (((Get-Date) - $lastCheckpoint).TotalSeconds -ge $script:CheckpointIntervalSeconds) {
        [void](Invoke-CheckpointSave -Reason "periodic_standby" -Retries 1)
        $lastCheckpoint = Get-Date
      }
      Start-Sleep -Seconds $script:PollSeconds
      continue
    }

    $activeIds = @(Get-ActiveSessionIds -Svc $svc)
    # Always check for a provider limit error, even while the session still
    # reports as active: a stuck limited turn keeps the session active forever
    # and this check used to be skipped (agent-30 stuck, 2026-12-30).
    $limitSessions = if ($activeIds.Count -gt 0) { @($sessions | Where-Object { $activeIds -contains [string]$_.id }) } else { $sessions }
    $limitEvent = Get-ActiveLimitEvent -Svc $svc -Sessions $limitSessions -State $state
    if ($limitEvent) {
      $evtSid = [string]$limitEvent.Session.id
      $curSid = [string]$script:CurrentSessionId
      if ($curSid -ne $evtSid) {
        # A restored/old session's limit error must not shut down the fresh session/RDP.
        $fp = [string]$limitEvent.Fingerprint
        [void](Remove-OpenCodeSession -Svc $svc -SessionId $evtSid -Reason "stale limit from old session; current=$curSid")
        $State.handledErrors[$fp] = @{ status = "superseded"; session = $evtSid; message = [string]$limitEvent.Message.id; reason = "stale_session_limit_removed"; at = (Get-Date).ToUniversalTime().ToString("o") }
        Save-WatchdogState -State $State
        Write-Log "Ignored stale free-limit event from old session $evtSid (current session=$curSid); removed old session and continuing with fresh session."
      } else {
        Invoke-TokenLimitShutdown -Svc $svc -Event $limitEvent -State $state
        if ($script:StopWatchdog) { break }
      }
    }

    if (-not $script:SimpleMode) {
      Invoke-TaskCompletionCheck -Svc $svc -State $state

      if (((Get-Date) - $lastCheckpoint).TotalSeconds -ge $script:CheckpointIntervalSeconds) {
        [void](Invoke-CheckpointSave -Reason "periodic" -Retries 1)
        $lastCheckpoint = Get-Date
      }
    }

    foreach ($dictName in @("handledErrors", "handledCompletions")) {
      $dict = $state[$dictName]
      if ($dict -and $dict.Count -gt 80) {
        $keep = @{}
        foreach ($k in @($dict.Keys | Select-Object -Last 50)) { $keep[$k] = $dict[$k] }
        $state[$dictName] = $keep
        Save-WatchdogState -State $state
      }
    }
  } catch {
    Write-Log "Watchdog loop error: $($_.Exception.Message)"
  }
  Start-Sleep -Seconds $script:PollSeconds
}

