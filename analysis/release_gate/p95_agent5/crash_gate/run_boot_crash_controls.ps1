# p95 helper agent-5: reproduce the PS4 crash root cause on host with the real
# candidate dg_boot_slice_cli binary: the boot slice fails closed when any of the
# 3 /app0 boot files is absent (exactly the files missing from interim TEST pkg
# 6c411665), and passes (ok=true, reached_title=true) when all 3 are present.
param(
  [string]$Src = 'C:\dgps4-a5\work\p95-cand',
  [string]$Exe = 'C:\dgps4-a5\work\build-p95-a5\bin\dg_boot_slice_cli.exe',
  [string]$WorkRoot = 'C:\dgps4-a5\work\a5-boot-controls'
)
$ErrorActionPreference = 'Stop'

function New-LinkedRoot([string]$dst, [string[]]$omitFiles) {
  if (Test-Path $dst) { Remove-Item -Recurse -Force $dst }
  New-Item -ItemType Directory -Path $dst | Out-Null
  Get-ChildItem $Src -Force | Where-Object { $_.Name -ne 'analysis' } | ForEach-Object {
    if ($_.PSIsContainer) { New-Item -ItemType Junction -Path (Join-Path $dst $_.Name) -Target $_.FullName | Out-Null }
    else { New-Item -ItemType HardLink -Path (Join-Path $dst $_.Name) -Target $_.FullName | Out-Null }
  }
  $a = Join-Path $dst 'analysis'; New-Item -ItemType Directory -Path $a | Out-Null
  Get-ChildItem (Join-Path $Src 'analysis') -Force | Where-Object { $_.Name -notin @('gameplay','video') } | ForEach-Object {
    if ($_.PSIsContainer) { New-Item -ItemType Junction -Path (Join-Path $a $_.Name) -Target $_.FullName | Out-Null }
    else { New-Item -ItemType HardLink -Path (Join-Path $a $_.Name) -Target $_.FullName | Out-Null }
  }
  $g = Join-Path $a 'gameplay'; New-Item -ItemType Directory -Path $g | Out-Null
  Get-ChildItem (Join-Path $Src 'analysis\gameplay') -Force | Where-Object { $_.Name -ne 'extracted' -and ($_.Name -ne 'blueprint_probe.json' -or ('analysis/gameplay/blueprint_probe.json' -notin $omitFiles)) } | ForEach-Object {
    if ($_.PSIsContainer) { New-Item -ItemType Junction -Path (Join-Path $g $_.Name) -Target $_.FullName | Out-Null }
    else { New-Item -ItemType HardLink -Path (Join-Path $g $_.Name) -Target $_.FullName | Out-Null }
  }
  $e = Join-Path $g 'extracted'; New-Item -ItemType Directory -Path $e | Out-Null
  Get-ChildItem (Join-Path $Src 'analysis\gameplay\extracted') -Force | Where-Object { $_.Name -ne 'event_scripts' } | ForEach-Object {
    if ($_.PSIsContainer) { New-Item -ItemType Junction -Path (Join-Path $e $_.Name) -Target $_.FullName | Out-Null }
    else { New-Item -ItemType HardLink -Path (Join-Path $e $_.Name) -Target $_.FullName | Out-Null }
  }
  $es = Join-Path $e 'event_scripts'; New-Item -ItemType Directory -Path $es | Out-Null
  Get-ChildItem (Join-Path $Src 'analysis\gameplay\extracted\event_scripts') -Force | Where-Object { $_.Name -ne 'title.json' -or ('analysis/gameplay/extracted/event_scripts/title.json' -notin $omitFiles) } | ForEach-Object {
    New-Item -ItemType HardLink -Path (Join-Path $es $_.Name) -Target $_.FullName | Out-Null
  }
  $v = Join-Path $a 'video'; New-Item -ItemType Directory -Path $v | Out-Null
  Get-ChildItem (Join-Path $Src 'analysis\video') -Force | Where-Object { $_.Name -ne 'video_inventory.json' -or ('analysis/video/video_inventory.json' -notin $omitFiles) } | ForEach-Object {
    if ($_.PSIsContainer) { New-Item -ItemType Junction -Path (Join-Path $v $_.Name) -Target $_.FullName | Out-Null }
    else { New-Item -ItemType HardLink -Path (Join-Path $v $_.Name) -Target $_.FullName | Out-Null }
  }
}

$keys = [ordered]@{
  'S0_candidate_tree_all_present' = @()
  'S1_missing_blueprint_probe_only' = @('analysis/gameplay/blueprint_probe.json')
  'S2_missing_title_json_only' = @('analysis/gameplay/extracted/event_scripts/title.json')
  'S3_missing_video_inventory_only' = @('analysis/video/video_inventory.json')
  'S4_missing_all_3_like_interim_6c411665' = @('analysis/gameplay/blueprint_probe.json','analysis/gameplay/extracted/event_scripts/title.json','analysis/video/video_inventory.json')
}
$i = 0
foreach ($k in $keys.Keys) {
  if ($k -like 'S0*') {
    $root = $Src
  } else {
    $i++
    $root = Join-Path $WorkRoot ("root_" + $i)
    New-LinkedRoot -dst $root -omitFiles $keys[$k]
  }
  Write-Output ("===== " + $k + " | repo_root=" + $root)
  foreach ($rel in @('analysis/gameplay/blueprint_probe.json','analysis/gameplay/extracted/event_scripts/title.json','analysis/video/video_inventory.json')) {
    Write-Output ("  file " + $rel + " present=" + (Test-Path (Join-Path $root ($rel -replace '/','\'))))
  }
  & $Exe --repo-root $root --no-write-outputs --max-ticks 12000 2>&1 | ForEach-Object { '  ' + $_ }
  Write-Output ("  exit_code=" + $LASTEXITCODE)
}
