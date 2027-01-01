$ErrorActionPreference = "Continue"
$statePath = "C:\ProgramData\opencode\quota-recovery-state.json"
try {
  $state = Get-Content -Raw -LiteralPath $statePath | ConvertFrom-Json
  $old = [string]$state.nextRecoveryAllowedAt
  $state.nextRecoveryAllowedAt = ""
  $json = $state | ConvertTo-Json -Depth 16
  [IO.File]::WriteAllText($statePath, $json, (New-Object System.Text.UTF8Encoding($false)))
  Write-Output ("Cleared nextRecoveryAllowedAt (was=[" + $old + "])")
} catch {
  Write-Output ("State update error: " + $_.Exception.Message)
}
try { Stop-ScheduledTask -TaskName OpenCodeQuotaRecovery -ErrorAction Stop; Write-Output "Stopped OpenCodeQuotaRecovery" } catch { Write-Output ("Stop error: " + $_.Exception.Message) }
Start-Sleep -Seconds 3
try {
  Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "powershell.exe" -and $_.CommandLine -match "quota-recovery\.ps1" } | ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
  }
} catch {}
Start-Sleep -Seconds 2
try { Start-ScheduledTask -TaskName OpenCodeQuotaRecovery -ErrorAction Stop; Write-Output "Started OpenCodeQuotaRecovery" } catch { Write-Output ("Start error: " + $_.Exception.Message) }
Start-Sleep -Seconds 10
Get-ScheduledTask -TaskName OpenCodeQuotaRecovery -ErrorAction SilentlyContinue | Select-Object TaskName,State | Format-Table -AutoSize | Out-String
if (Test-Path -LiteralPath "C:\ProgramData\opencode\quota-recovery.log") {
  Get-Content -LiteralPath "C:\ProgramData\opencode\quota-recovery.log" -Tail 10 | Out-String
}
