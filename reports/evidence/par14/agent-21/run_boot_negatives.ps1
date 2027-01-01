$ErrorActionPreference = 'Stop'
$base = 'C:\dgps4-a21\work\par14'
$src = Join-Path $base 'extract_canonical\uroot'
$stage = Join-Path $base 'p14c\stage_neg'
$outRoot = Join-Path $base 'p14c'
$cli = Join-Path $base 'build\bin\dg_boot_slice_cli.exe'
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$count = 0
Get-ChildItem $src -Recurse -File | ForEach-Object {
    $rel = $_.FullName.Substring($src.Length + 1)
    $dst = Join-Path $stage $rel
    $dir = Split-Path $dst -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    New-Item -ItemType HardLink -Path $dst -Target $_.FullName | Out-Null
    $count++
}
"hardlinked=$count"

$pins = @(
    'analysis/gameplay/blueprint_probe.json',
    'analysis/gameplay/extracted/event_scripts/title.json',
    'analysis/video/video_inventory.json'
)
foreach ($p in $pins) { Remove-Item -Force (Join-Path $stage $p) }

function Run-Case($name) {
    $out = Join-Path $outRoot $name
    & $cli --repo-root $stage --output-dir $out --fresh *> (Join-Path $outRoot ($name + '.log'))
    $rc = $LASTEXITCODE
    $sum = Get-Content (Join-Path $out 'summary.json') -Raw | ConvertFrom-Json
    "$name rc=$rc ok=$($sum.ok) reached_title=$($sum.reached_title) phase=$($sum.final_phase) ticks=$($sum.ticks) error_code=$($sum.error_code) error=$($sum.error) trace_hash=$($sum.trace.hash) assets_loaded=$(@($sum.assets | Where-Object { $_.loaded }).Count)/$(@($sum.assets).Count) golden_entries=$($sum.golden_entry_count)"
}

Run-Case 'A_minus_all3'
Copy-Item -Force (Join-Path $src 'analysis/gameplay/blueprint_probe.json') (Join-Path $stage 'analysis/gameplay/blueprint_probe.json')
Run-Case 'B_plus_blueprint'
Copy-Item -Force (Join-Path $src 'analysis/gameplay/extracted/event_scripts/title.json') (Join-Path $stage 'analysis/gameplay/extracted/event_scripts/title.json')
Run-Case 'C_plus_title'
Copy-Item -Force (Join-Path $src 'analysis/video/video_inventory.json') (Join-Path $stage 'analysis/video/video_inventory.json')
Run-Case 'D_plus_video_inventory'
# extra control: only blueprint_probe present -> expect CS_Title_NewGame (same as B); then only title present (no blueprint) -> Boot.umap
Remove-Item -Force (Join-Path $stage 'analysis/gameplay/blueprint_probe.json')
Run-Case 'E_only_title_and_video_no_blueprint'
