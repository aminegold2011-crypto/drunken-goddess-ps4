param(
  [string]$Root = ".",
  [switch]$SkipPython
)

# Parse every fleet PowerShell script with the current engine. The workflow runs
# this under both PowerShell 7 and Windows PowerShell 5.1 because the scheduled
# tasks execute scripts with powershell.exe (5.1); a script that only parses in
# PS 7 would otherwise fail after the runner has booted.

$ErrorActionPreference = "Stop"
$failed = $false
$engine = $PSVersionTable.PSVersion.ToString()
$scriptDir = Join-Path $Root "scripts/windows-rdp"
$scripts = @(Get-ChildItem -Path $scriptDir -Filter "*.ps1" -ErrorAction SilentlyContinue | Sort-Object Name)
Write-Host "PowerShell parser engine: $engine ($($scripts.Count) scripts under $scriptDir)"
if ($scripts.Count -eq 0) {
  Write-Host "::error::No PowerShell scripts found under $scriptDir"
  exit 1
}

foreach ($s in $scripts) {
  # Windows PowerShell 5.1 reads BOM-less scripts with the ANSI code page; UTF-8
  # em dashes/smart quotes then decode to characters the parser treats as string
  # delimiters. Keep every fleet PS1 pure ASCII.
  $raw = [System.IO.File]::ReadAllText($s.FullName, [System.Text.Encoding]::UTF8)
  $nonAscii = @()
  for ($i = 0; $i -lt $raw.Length; $i++) {
    if ([int][char]$raw[$i] -gt 127) {
      $lineNo = ($raw.Substring(0, $i) -split "`n").Count
      $nonAscii += "line $lineNo char U+$(([int][char]$raw[$i]).ToString('X4'))"
      if ($nonAscii.Count -ge 5) { break }
    }
  }
  if ($nonAscii.Count -gt 0) {
    $failed = $true
    Write-Host "::error file=$($s.FullName)::[$engine] non-ASCII characters in PowerShell script (must be ASCII): $($nonAscii -join ', ')"
    continue
  }
  $tokens = $null
  $errors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($s.FullName, [ref]$tokens, [ref]$errors)
  if ($errors -and $errors.Count -gt 0) {
    $failed = $true
    foreach ($e in $errors) {
      Write-Host "::error file=$($s.FullName),line=$($e.Extent.StartLineNumber),col=$($e.Extent.StartColumnNumber)::[$engine] $($e.Message)"
      Write-Host ("  line {0}: {1}" -f $e.Extent.StartLineNumber, $e.Extent.StartLineText)
    }
  } else {
    Write-Host "OK [$engine]: $($s.Name)"
  }
}

if (-not $SkipPython) {
  $py = Get-Command python -ErrorAction SilentlyContinue
  if ($py) {
    & python -m py_compile `
      (Join-Path $Root "agent-kit/bin/fleet-board.py") `
      (Join-Path $Root "agent-kit/bin/ps4-git.py") `
      (Join-Path $Root "agent-kit/bin/ps4-fetch.py") `
      (Join-Path $Root "agent-kit/bin/session_archive.py") `
      (Join-Path $Root "agent-kit/checkpoint.py")
    if ($LASTEXITCODE -ne 0) {
      $failed = $true
      Write-Host "::error::py_compile failed for agent-kit helpers"
    } else {
      Write-Host "OK: agent-kit helpers compile"
    }
    & python -c "import json,sys; d=json.load(open(sys.argv[1], encoding='utf-8')); ts=d['tasks']; assert len(ts)>=60; ids=[t['id'] for t in ts]; assert len(ids)==len(set(ids)); print('board tasks:', len(ts))" (Join-Path $Root "board/tasks.json")
    if ($LASTEXITCODE -ne 0) {
      $failed = $true
      Write-Host "::error::board/tasks.json validation failed"
    }
  } else {
    Write-Host "WARNING: python not found on PATH; skipped Python checks"
  }
}

if ($failed) { exit 1 }
exit 0
