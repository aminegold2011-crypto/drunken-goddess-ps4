$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$event = Get-Content -Raw $env:GITHUB_EVENT_PATH | ConvertFrom-Json
$rdpUser = [string]$event.inputs.username
$rdpPass = [string]$event.inputs.password
if ([string]::IsNullOrWhiteSpace($rdpPass)) { $rdpPass = [string]$env:RDP_PASSWORD }
$agentRaw = [string]$event.inputs.agent
if ([string]::IsNullOrWhiteSpace($rdpUser)) { $rdpUser = "RDP" }
if ([string]::IsNullOrWhiteSpace($rdpPass)) { throw "RDP password input is empty." }
if ($env:DG_AGENT_NUMBER) { $agentRaw = [string]$env:DG_AGENT_NUMBER }
if ([string]::IsNullOrWhiteSpace($agentRaw)) { $agentRaw = "1" }
$agentNumber = 0
if (-not [int]::TryParse($agentRaw.Trim(), [ref]$agentNumber) -or $agentNumber -lt 1 -or $agentNumber -gt 60) {
  throw "Agent input must be an integer from 1 to 60 (got '$agentRaw')."
}
$agentName = "agent-$agentNumber"
Write-Output "::add-mask::$rdpPass"

$root = "C:\runner-tools"
$logs = "$root\logs"
New-Item -ItemType Directory -Force $root, $logs | Out-Null

$script:logSeq = 0
$script:currentRdpAddress = ""
$script:currentSshAddress = ""
$script:ownJobId = $null
$script:ownCheckRunUrl = $null
$script:tailscaleExe = "C:\Program Files\Tailscale\tailscale.exe"

function Write-Log {
  param([Parameter(Position=0, ValueFromRemainingArguments=$true)]$Message)
  try {
    $line = ($Message | ForEach-Object { "$_" }) -join " "
    Add-Content -LiteralPath "C:\runner-tools\logs\rdp.log" -Value ("$(Get-Date -Format o) $line")
  } catch {}
}

Write-Log "Configuring Windows RDP for $agentName (Tailscale access only; direct provider egress)..."

# Defensive user ensure (setup-rdp-user.ps1 normally ran earlier in the workflow).
$securePass = ConvertTo-SecureString $rdpPass -AsPlainText -Force
$existingUser = Get-LocalUser -Name $rdpUser -ErrorAction SilentlyContinue
try {
  if ($existingUser) {
    Set-LocalUser -Name $rdpUser -Password $securePass -PasswordNeverExpires $true
  } else {
    New-LocalUser -Name $rdpUser -Password $securePass -FullName $rdpUser -PasswordNeverExpires -AccountNeverExpires | Out-Null
  }
} catch {
  throw "Failed to create/update RDP account. Ensure the password meets Windows complexity requirements. $_"
}
Enable-LocalUser -Name $rdpUser | Out-Null
foreach ($group in @("Remote Desktop Users", "Administrators")) {
  try {
    Add-LocalGroupMember -Group $group -Member $rdpUser -ErrorAction Stop
  } catch {}
}

$rdpListening = Get-NetTCPConnection -LocalPort 3389 -State Listen -ErrorAction SilentlyContinue
if (-not $rdpListening) {
  Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server' -Name 'fDenyTSConnections' -Value 0
  Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' -Name 'UserAuthentication' -Value 0
  Set-Service -Name TermService -StartupType Automatic
  try { Restart-Service -Name TermService -Force -ErrorAction Stop } catch { Start-Service -Name TermService }
  New-NetFirewallRule -DisplayName "Public RDP 3389" -Direction Inbound -Protocol TCP -LocalPort 3389 -Action Allow | Out-Null
  for ($i = 0; $i -lt 15; $i++) {
    if (Get-NetTCPConnection -LocalPort 3389 -State Listen -ErrorAction SilentlyContinue) { break }
    Start-Sleep -Seconds 1
  }
}
if (-not (Get-NetTCPConnection -LocalPort 3389 -State Listen -ErrorAction SilentlyContinue)) {
  throw "RDP listener is not up on port 3389."
}
Write-Log "RDP listener is up on port 3389."

# Keep-awake guard.
$keepAwakeScript = @'
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class SleepGuard {
  [DllImport("kernel32.dll", SetLastError=true)]
  public static extern uint SetThreadExecutionState(uint esFlags);
  public static void KeepAwake() {
    SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002);
  }
}
"@
while ($true) {
  [SleepGuard]::KeepAwake()
  Start-Sleep -Seconds 60
}
'@
Set-Content -Path "$root\keepawake.ps1" -Value $keepAwakeScript -Encoding ascii
$keepAwake = Start-Process `
  -FilePath "powershell" `
  -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "$root\keepawake.ps1") `
  -PassThru `
  -WindowStyle Hidden
Write-Log "Keep-awake PID: $($keepAwake.Id)"

# ---------------------------------------------------------------------------
# OpenSSH Server (phone agent key; password auth enabled for convenience)
# ---------------------------------------------------------------------------
function Configure-OpenSshServer {
  $sshdExe = "$env:SystemRoot\System32\OpenSSH\sshd.exe"
  if (-not (Test-Path $sshdExe)) {
    Write-Log "Installing OpenSSH Server capability..."
    Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0 | Out-Null
  }
  if (-not (Test-Path $sshdExe)) {
    throw "OpenSSH Server installation failed."
  }

  Set-Service -Name sshd -StartupType Automatic
  try {
    Start-Service -Name sshd -ErrorAction Stop
  } catch {
    Restart-Service -Name sshd -Force -ErrorAction SilentlyContinue
  }

  $cfg = "$env:ProgramData\ssh\sshd_config"
  if (-not (Test-Path $cfg)) { throw "sshd_config not found." }
  $lines = @(Get-Content -Path $cfg)
  $lines = $lines | ForEach-Object {
    if ($_ -match '^\s*#?\s*PasswordAuthentication\s+') { 'PasswordAuthentication yes' }
    elseif ($_ -match '^\s*#?\s*PubkeyAuthentication\s+') { 'PubkeyAuthentication yes' }
    else { $_ }
  }
  Set-Content -Path $cfg -Value $lines -Encoding ascii
  if (-not (Select-String -Path $cfg -Pattern '^\s*PasswordAuthentication\s+yes' -Quiet)) {
    Add-Content -Path $cfg -Value 'PasswordAuthentication yes' -Encoding ascii
  }
  if (-not (Select-String -Path $cfg -Pattern '^\s*PubkeyAuthentication\s+yes' -Quiet)) {
    Add-Content -Path $cfg -Value 'PubkeyAuthentication yes' -Encoding ascii
  }

  New-Item -Path 'HKLM:\SOFTWARE\OpenSSH' -Force | Out-Null
  New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell `
    -Value "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
    -PropertyType String -Force | Out-Null

  $authFile = "$env:ProgramData\ssh\administrators_authorized_keys"
  # Fleet mesh key: every agent in agents 1..60 can SSH to peers as the RDP user.
  # The public key comes only from the FLEET_SSH_PUB GitHub Actions secret.
  $fleetPub = ""
  if ($env:FLEET_SSH_PUBKEY) { $fleetPub = ([string]$env:FLEET_SSH_PUBKEY).Trim() }
  if ($fleetPub) {
    $existingNow = ""
    if (Test-Path $authFile) { $existingNow = Get-Content -Path $authFile -Raw -ErrorAction SilentlyContinue }
    if ($existingNow -notlike "*$fleetPub*") {
      Add-Content -Path $authFile -Value $fleetPub -Encoding ascii
    }
  } else {
    Write-Log "WARNING: FLEET_SSH_PUBKEY not provided; peer SSH mesh public key not installed."
  }
  & icacls.exe $authFile /inheritance:r /grant "*S-1-5-18:F" /grant "*S-1-5-32-544:F" | Out-Null

  Restart-Service -Name sshd -Force
  Remove-NetFirewallRule -DisplayName "Public SSH 22" -ErrorAction SilentlyContinue
  New-NetFirewallRule -DisplayName "Public SSH 22" -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow | Out-Null

  $sshListening = $false
  for ($i = 0; $i -lt 15; $i++) {
    $conn = Get-NetTCPConnection -LocalPort 22 -State Listen -ErrorAction SilentlyContinue
    if ($conn) { $sshListening = $true; break }
    Start-Sleep -Seconds 1
  }
  if (-not $sshListening) {
    throw "SSH listener did not start on port 22."
  }
  Write-Log "OpenSSH Server listener is up on port 22."
}

function Initialize-FleetAccess {
  # Fleet inter-agent mesh (agents 1..60): private key + ssh config + hosts sync so any
  # agent can reach peers with: ssh RDP@agent-<N>
  $fleetDir = "C:\ProgramData\opencode\fleet"
  New-Item -ItemType Directory -Force -Path $fleetDir | Out-Null
  $profileDir = Join-Path "C:\Users" $rdpUser
  try {
    $u = Get-LocalUser -Name $rdpUser -ErrorAction Stop
    $sid = $u.SID.Value
    $p = Get-CimInstance Win32_UserProfile -ErrorAction SilentlyContinue | Where-Object { $_.SID -eq $sid -and $_.LocalPath } | Select-Object -First 1
    if ($p -and $p.LocalPath -and (Test-Path -LiteralPath ([string]$p.LocalPath))) { $profileDir = [string]$p.LocalPath }
  } catch {}
  $rdpSshDir = Join-Path $profileDir ".ssh"
  New-Item -ItemType Directory -Force -Path $rdpSshDir | Out-Null

  $priv = ""
  if ($env:FLEET_SSH_PRIVKEY) { $priv = ([string]$env:FLEET_SSH_PRIVKEY) -replace "`r`n", "`n" }
  if ($priv) {
    $keyPath = Join-Path $fleetDir "id_ed25519"
    [IO.File]::WriteAllText($keyPath, $priv.TrimEnd() + "`n", (New-Object System.Text.UTF8Encoding -ArgumentList $false))
    Copy-Item -LiteralPath $keyPath -Destination (Join-Path $rdpSshDir "id_ed25519") -Force
    $rdpProfKey = Join-Path $rdpSshDir "id_ed25519"
    foreach ($kp in @($keyPath, $rdpProfKey)) {
      try {
        & icacls.exe $kp /inheritance:r /grant "*S-1-5-18:F" /grant "*S-1-5-32-544:F" /grant ("{0}:F" -f $rdpUser) /Q | Out-Null
        & icacls.exe $kp /setowner $rdpUser /Q | Out-Null
      } catch {}
    }
  } else {
    Write-Log "FLEET_SSH_PRIVKEY not provided; skipping fleet private key install."
  }

  $sshCfg = @"
Host agent-*
  User RDP
  IdentityFile C:/ProgramData/opencode/fleet/id_ed25519
  StrictHostKeyChecking no
  UserKnownHostsFile NUL
  ConnectTimeout 10
  ServerAliveInterval 30
"@
  [IO.File]::WriteAllText((Join-Path $rdpSshDir "config"), $sshCfg, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
  [IO.File]::WriteAllText((Join-Path $fleetDir "ssh_config"), $sshCfg, (New-Object System.Text.UTF8Encoding -ArgumentList $false))

  $fleetHosts = @'
$ErrorActionPreference = "SilentlyContinue"
$ts = "C:\Program Files\Tailscale\tailscale.exe"
$hosts = "$env:SystemRoot\System32\drivers\etc\hosts"
try {
  $json = (& $ts status --json 2>$null | Out-String)
  if (-not $json) { exit 0 }
  $st = $json | ConvertFrom-Json
  $lines = New-Object System.Collections.Generic.List[string]
  $items = @()
  if ($st.Self) { $items += $st.Self }
  if ($st.Peer) { foreach ($p in $st.Peer.PSObject.Properties) { $items += $p.Value } }
  # Replacements keep the same --hostname but Tailscale registers duplicates as
  # agent-<N>-1, agent-<N>-2, ... when the previous node still exists. Map every
  # duplicate back to the stable peer name agent-<N>, preferring online nodes and
  # the highest suffix (the newest replacement) so ssh agent-<N> always reaches
  # the live replacement VM.
  $best = @{}
  foreach ($d in $items) {
    if (-not $d -or -not $d.HostName) { continue }
    $h = [string]$d.HostName
    $m = [regex]::Match($h, '^agent-([0-9]+)(?:-([0-9]+))?$')
    if (-not $m.Success) { continue }
    $num = 0
    if (-not [int]::TryParse($m.Groups[1].Value, [ref]$num)) { continue }
    if ($num -lt 1 -or $num -gt 60) { continue }
    $suffix = 0
    if ($m.Groups[2].Success) { [void][int]::TryParse($m.Groups[2].Value, [ref]$suffix) }
    $ip = @($d.TailscaleIPs | Where-Object { $_ -match '^100\.' }) | Select-Object -First 1
    if (-not $ip) { continue }
    $online = $false
    try { $online = [bool]$d.Online } catch {}
    $score = $suffix
    if ($online) { $score += 1000000 }
    $canon = "agent-$num"
    if ((-not $best.ContainsKey($canon)) -or ($score -gt [int]$best[$canon].score)) {
      $best[$canon] = @{ ip = [string]$ip; score = $score }
    }
  }
  foreach ($k in ($best.Keys | Sort-Object)) { $lines.Add("$($best[$k].ip)`t$k") }
  if ($lines.Count -eq 0) { exit 0 }
  $cur = @()
  if (Test-Path -LiteralPath $hosts) { $cur = @(Get-Content -LiteralPath $hosts -ErrorAction SilentlyContinue) }
  $out = New-Object System.Collections.Generic.List[string]
  $skip = $false
  foreach ($ln in $cur) {
    if ($ln -match '^\s*#\s*dgps4-fleet-start') { $skip = $true; continue }
    if ($ln -match '^\s*#\s*dgps4-fleet-end') { $skip = $false; continue }
    if (-not $skip) { $out.Add($ln) }
  }
  $out.Add("# dgps4-fleet-start")
  foreach ($l in ($lines | Sort-Object)) { $out.Add($l) }
  $out.Add("# dgps4-fleet-end")
  Set-Content -LiteralPath $hosts -Value $out -Encoding ascii -Force
} catch {}
'@
  $fleetHostsPath = Join-Path $fleetDir "fleet-hosts.ps1"
  [IO.File]::WriteAllText($fleetHostsPath, $fleetHosts, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
  & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $fleetHostsPath

  $fleetReadme = @"
# DGPS4 SSH mesh (agents 1-60)

- Peers: agent-1 .. agent-60 (same Tailscale tailnet, hostnames agent-N).
- Refresh peer name resolution any time (also runs every 2 minutes as SYSTEM task DGPS4FleetHosts):
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\ProgramData\opencode\fleet\fleet-hosts.ps1
- SSH to a peer as the RDP user (from an RDP-user shell):
  ssh agent-22 "hostname"
- From a runner/admin shell or if the short name fails, use -F and tailscale ip:
  ssh -F C:\ProgramData\opencode\fleet\ssh_config RDP@agent-22 "hostname"
  ssh -i C:\ProgramData\opencode\fleet\id_ed25519 -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL RDP@<tailscale-ip> "hostname"
- Check tailnet state / peer addresses:
  & "C:\Program Files\Tailscale\tailscale.exe" status
- Team protocol: read AGENTS.md and use the shared git task board (bin\fleet-board.py).
- Note ShellExecute/temporary team notes are runner-local; durable handoffs go in
  pushed branches, reports and board helper refs.
"@
  [IO.File]::WriteAllText((Join-Path $fleetDir "README.md"), $fleetReadme, (New-Object System.Text.UTF8Encoding -ArgumentList $false))
  New-Item -ItemType Directory -Force -Path (Join-Path $fleetDir "team") | Out-Null

  try {
    $act = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$fleetHostsPath`""
    $trig = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 2) -RepetitionDuration (New-TimeSpan -Days 1)
    $prin = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName "DGPS4FleetHosts" -Action $act -Trigger $trig -Principal $prin -Settings $set -Force | Out-Null
    Start-ScheduledTask -TaskName "DGPS4FleetHosts"
  } catch {
    Write-Log "Fleet hosts scheduled task skipped: $($_.Exception.Message)"
  }
  Write-Log "Fleet access configured (key=$($priv -ne ''), dir=$fleetDir, profile=$profileDir)."
}

Write-Log "Configuring OpenSSH Server..."
Configure-OpenSshServer

# ---------------------------------------------------------------------------
# GitHub check-run display (addresses only, no credentials/instructions)
# ---------------------------------------------------------------------------
$repo = $env:GITHUB_REPOSITORY
$runId = $env:GITHUB_RUN_ID
$jobName = $env:GITHUB_JOB
$ghHeaders = @{
  Authorization = "Bearer $($env:GITHUB_TOKEN)"
  Accept = "application/vnd.github+json"
  "X-GitHub-Api-Version" = "2022-11-28"
}

function Initialize-OwnJob {
  if (-not ($env:GITHUB_TOKEN -and $repo -and $runId)) { return $false }
  for ($attempt = 0; $attempt -lt 8 -and -not $script:ownJobId; $attempt++) {
    try {
      $jobsResp = Invoke-RestMethod -Headers $ghHeaders -Uri "https://api.github.com/repos/$repo/actions/runs/$runId/jobs?per_page=100" -TimeoutSec 20
      $jobs = @($jobsResp.jobs)
      $job = $jobs | Where-Object { $_.status -eq "in_progress" -and $jobName -and $_.name -eq $jobName } | Select-Object -First 1
      if (-not $job) { $job = $jobs | Where-Object { $_.status -eq "in_progress" } | Select-Object -First 1 }
      if ($job) {
        $script:ownJobId = [long]$job.id
        $script:ownCheckRunUrl = $job.check_run_url
        if (-not $script:ownCheckRunUrl) {
          $script:ownCheckRunUrl = "https://api.github.com/repos/$repo/check-runs/$($job.id)"
        }
        return $true
      }
    } catch {}
    Start-Sleep -Seconds 2
  }
  return $false
}

function Set-CheckRunOutput {
  param([string]$Title, [string]$Summary)
  if (-not $script:ownCheckRunUrl) { return }
  try {
    $body = @{ output = @{ title = $Title; summary = $Summary } } | ConvertTo-Json -Depth 5 -Compress
    Invoke-RestMethod -Method Patch -Headers $ghHeaders -Uri $script:ownCheckRunUrl -Body $body -ContentType "application/json" -TimeoutSec 15 | Out-Null
  } catch {
    Write-Log "Check-run update failed: $($_.Exception.Message)"
  }
}

# ---------------------------------------------------------------------------
# Tailscale (only access path; unique tailnet IP per run; hostname agent-<n>)
# ---------------------------------------------------------------------------
function Ensure-TailscaleInstalled {
  if (Test-Path -LiteralPath $script:tailscaleExe) { return $true }
  $installer = Join-Path $env:TEMP "tailscale-setup.exe"
  Write-Log "Downloading Tailscale installer..."
  Invoke-WebRequest -Uri "https://pkgs.tailscale.com/stable/tailscale-setup-latest.exe" -OutFile $installer -UseBasicParsing -TimeoutSec 180
  $p = Start-Process -FilePath $installer -ArgumentList @("/quiet") -Wait -PassThru
  Write-Log "Tailscale installer exit=$($p.ExitCode)"
  Start-Sleep -Seconds 4
  if (-not (Test-Path -LiteralPath $script:tailscaleExe)) {
    $alt = Get-ChildItem "C:\Program Files*\Tailscale" -Recurse -Filter tailscale.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($alt) { $script:tailscaleExe = $alt.FullName }
  }
  return (Test-Path -LiteralPath $script:tailscaleExe)
}

function Reset-TailscaleState {
  try { Stop-Service Tailscale -Force -ErrorAction SilentlyContinue } catch {}
  try { Get-Process tailscale-ipn, tailscaled -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
  Start-Sleep -Seconds 2
  try {
    if (Test-Path -LiteralPath "C:\ProgramData\Tailscale\server-state.conf") {
      Remove-Item -Force -LiteralPath "C:\ProgramData\Tailscale\server-state.conf" -ErrorAction SilentlyContinue
    }
  } catch {}
  try {
    Get-ChildItem "C:\ProgramData\Tailscale" -Directory -Filter "profile-data*" -ErrorAction SilentlyContinue | ForEach-Object {
      Remove-Item -Recurse -Force -LiteralPath $_.FullName -ErrorAction SilentlyContinue
    }
  } catch {}
  try { Start-Service Tailscale -ErrorAction SilentlyContinue } catch {}
  Start-Sleep -Seconds 4
}

function Get-TailscaleInfo {
  try {
    $out = & $script:tailscaleExe status --json 2>$null | Out-String
    if (-not $out) { return $null }
    return ($out | ConvertFrom-Json)
  } catch {
    return $null
  }
}

function Test-TcpEndpoint {
  param([string]$HostName, [int]$Port, [int]$TimeoutMs = 5000)
  $client = $null
  try {
    $client = New-Object System.Net.Sockets.TcpClient
    $async = $client.BeginConnect($HostName, $Port, $null, $null)
    if (-not ($async.AsyncWaitHandle.WaitOne($TimeoutMs) -and $client.Connected)) { return $false }
    return $true
  } catch {
    return $false
  } finally {
    if ($client) { try { $client.Close() } catch {} }
  }
}

function Initialize-Tailscale {
  param([string]$AuthKey)
  if (-not $AuthKey) { throw "TAILSCALE_AUTHKEY secret is required; public tunnel backends were removed." }
  if (-not (Ensure-TailscaleInstalled)) { throw "Tailscale installation failed." }
  try { Get-Process tailscale-ipn -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
  Reset-TailscaleState
  Write-Log "Joining Tailscale tailnet as $agentName..."
  $upOut = & $script:tailscaleExe up --unattended "--auth-key=$AuthKey" "--hostname=$agentName" "--accept-routes=false" "--accept-dns=false" 2>&1 | Out-String
  if ($upOut) {
    $flat = ($upOut -replace "`r?`n", " ").Trim()
    if ($flat.Length -gt 300) { $flat = $flat.Substring(0, 300) }
    Write-Log ("Tailscale up: " + $flat)
  }
  $ip = ""
  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    $o = & $script:tailscaleExe ip -4 2>$null
    $line = @($o | Where-Object { $_ -match '^100\.' }) | Select-Object -First 1
    if ($line) {
      $ip = $line.Trim()
      $info = Get-TailscaleInfo
      if ($info -and $info.BackendState -eq "Running" -and $info.Self -and $info.Self.Online) { break }
      if ($i -ge 12) { break }
    }
  }
  if (-not $ip) { throw "Tailscale did not assign an IPv4 address." }
  $tunnel = @{
    IP = $ip
    RdpHost = $ip
    SshHost = $ip
    RdpPort = 3389
    SshPort = 22
    HostName = $agentName
  }
  $ready = $false
  for ($i = 0; $i -lt 15; $i++) {
    if ((Test-TcpEndpoint -HostName $ip -Port 3389) -and (Test-TcpEndpoint -HostName $ip -Port 22)) { $ready = $true; break }
    Start-Sleep -Seconds 2
  }
  if (-not $ready) { throw "Tailscale endpoints $ip`:3389/$ip`:22 did not become reachable." }
  Write-Log "Tailscale endpoints verified: RDP $ip`:3389, SSH $ip`:22"
  return $tunnel
}

function Update-TailscaleTunnel {
  param($Tunnel)
  $info = Get-TailscaleInfo
  $ok = $info -and $info.BackendState -eq "Running" -and $info.Self -and $info.Self.Online
  if ($ok) {
    $curIp = @($info.Self.TailscaleIPs | Where-Object { $_ -match '^100\.' }) | Select-Object -First 1
    if ($curIp -and $curIp -ne $Tunnel.RdpHost) {
      $Tunnel.IP = $curIp
      $Tunnel.RdpHost = $curIp
      $Tunnel.SshHost = $curIp
      return $true
    }
    return $false
  }
  Write-Log "Tailscale disconnected; attempting reconnect..."
  try {
    $authKey = [string]$env:TAILSCALE_AUTHKEY
    if ($authKey) {
      try { Get-Process tailscale-ipn -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
      & $script:tailscaleExe up --unattended "--auth-key=$authKey" "--hostname=$agentName" "--accept-routes=false" "--accept-dns=false" 2>&1 | Out-Null
    } else {
      & $script:tailscaleExe up --unattended 2>&1 | Out-Null
    }
  } catch {}
  return $false
}

function Publish-Address {
  param($Tunnel, [switch]$Announce)
  $rdpAddr = "$($Tunnel.RdpHost):$($Tunnel.RdpPort)"
  $sshAddr = "$rdpUser@$($Tunnel.SshHost):$($Tunnel.SshPort)"
  $script:currentRdpAddress = $rdpAddr
  $script:currentSshAddress = $sshAddr
  Write-Log "WINDOWS RDP READY ($agentName): $rdpAddr | SSH: $sshAddr"
  Set-CheckRunOutput "$rdpAddr | $sshAddr" "$rdpAddr`n$sshAddr"
  if ($Announce) {
    Write-Output "::notice::$rdpAddr | $sshAddr"
    try {
      if ($env:GITHUB_STEP_SUMMARY) {
        Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY -Value @($rdpAddr, $sshAddr)
      }
    } catch {}
  }
  Write-Output $rdpAddr
  Write-Output $sshAddr
}

if (-not (Initialize-OwnJob)) {
  Write-Log "Warning: could not resolve current workflow job/check-run for address display."
}

$tailscaleKey = [string]$env:TAILSCALE_AUTHKEY
if (-not $tailscaleKey) {
  throw "TAILSCALE_AUTHKEY secret is missing; refusing to start without Tailscale access (no VPN/public tunnels)."
}
$tunnel = Initialize-Tailscale -AuthKey $tailscaleKey
Write-Log "Selected Tailscale ($agentName) with IP $($tunnel.IP)."
Initialize-FleetAccess

try {
  $opencodeDataDir = "C:\ProgramData\opencode"
  New-Item -ItemType Directory -Force -Path $opencodeDataDir | Out-Null
  Set-Content -LiteralPath (Join-Path $opencodeDataDir "agent-address.txt") -Value ("$($tunnel.IP):3389 $rdpUser@$($tunnel.IP):22") -Encoding ascii
} catch {}

Publish-Address -Tunnel $tunnel -Announce

$shutdownRequestPath = "C:\ProgramData\opencode\shutdown-request.json"
$start = Get-Date
$lastLog = Get-Date
$lastAddressPrint = Get-Date
$lastShutdownLook = Get-Date
$shutdownGraceLoggedFor = ""

try {
  while ($true) {
    Start-Sleep -Seconds 5
    $now = Get-Date

    if (($now - $lastShutdownLook).TotalSeconds -ge 5) {
      $lastShutdownLook = $now
      if (Test-Path -LiteralPath $shutdownRequestPath) {
        $reason = ""
        $notBefore = $null
        $notBeforeText = ""
        try {
          $sr = Get-Content -Raw -LiteralPath $shutdownRequestPath -ErrorAction Stop | ConvertFrom-Json
          $reason = [string]$sr.reason
          if ($sr.PSObject.Properties["notBefore"] -and $sr.notBefore) {
            $notBeforeText = [string]$sr.notBefore
            $notBefore = [datetime]::Parse($notBeforeText).ToUniversalTime()
          }
        } catch {}
        $nowUtc = $now.ToUniversalTime()
        if ($notBefore -and $nowUtc -lt $notBefore) {
          if ($shutdownGraceLoggedFor -ne $notBeforeText) {
            $shutdownGraceLoggedFor = $notBeforeText
            $remain = [int][math]::Ceiling(($notBefore - $nowUtc).TotalSeconds)
            Write-Log "$($now.ToString('o')) Shutdown requested ($reason) with grace: keeping RDP alive $($remain)s until $($notBeforeText) UTC."
          }
        } else {
          Write-Log "$($now.ToString('o')) Shutdown requested ($reason); ending workflow run for replacement."
          break
        }
      }
    }

    if (($now - $lastAddressPrint).TotalSeconds -ge 30) {
      $lastAddressPrint = $now
      Write-Output $script:currentRdpAddress
      Write-Output $script:currentSshAddress
    }

    if ($keepAwake.HasExited) {
      $keepAwake = Start-Process `
        -FilePath "powershell" `
        -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "$root\keepawake.ps1") `
        -PassThru `
        -WindowStyle Hidden
      Write-Log "$($now.ToString('o')) Restarted keep-awake PID: $($keepAwake.Id)"
    }

    try {
      if (Update-TailscaleTunnel -Tunnel $tunnel) {
        Write-Log "$($now.ToString('o')) Tailscale endpoint changed; republishing addresses."
        Publish-Address -Tunnel $tunnel
      }
    } catch {
      Write-Log "$($now.ToString('o')) Tailscale update error: $($_.Exception.Message)"
    }

    if (($now - $lastLog).TotalSeconds -ge 120) {
      $lastLog = $now
      $mins = [int](($now - $start).TotalMinutes)
      Write-Log "$($now.ToString('o')) $agentName alive ${mins}m; rdp: $($script:currentRdpAddress); ssh: $($script:currentSshAddress)"
    }
  }
} finally {
  if ($keepAwake -and -not $keepAwake.HasExited) {
    try { Stop-Process -Id $keepAwake.Id -Force -ErrorAction SilentlyContinue } catch {}
  }
  try { & $script:tailscaleExe logout --reason="workflow-run-ended" 2>&1 | Out-Null } catch {}
  Write-Log "$agentName workflow exiting."
}

exit 0
