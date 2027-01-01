param(
  [string]$Root = "C:\dgps4-a47\work\wt-a47-fix12final",
  [string]$Build = "C:\dgps4-a47\work\build-a47-fix12final",
  [string]$Out = "C:\dgps4-a47\work\a47_fix12\base"
)
$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force $Out | Out-Null
$Bin = Join-Path $Build "bin"
$EXE = "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
Set-Location $Root
$results = @()
function Rec($name, $rc, $extra) {
  $script:results += [pscustomobject]@{check=$name; rc=$rc; note=$extra}
  "## $name rc=$rc $extra"
}

# 1 ctest
& ctest --test-dir $Build --output-on-failure -j 8 *> (Join-Path $Out "ctest.txt")
$rc = $LASTEXITCODE
$tail = (Get-Content (Join-Path $Out "ctest.txt") -Tail 4) -join " | "
Rec "ctest" $rc $tail

# 2 session tests
& "$Bin\dg_gameplay_session_tests.exe" *> (Join-Path $Out "session_tests.txt")
$rc = $LASTEXITCODE
Rec "session_tests" $rc ((Get-Content (Join-Path $Out "session_tests.txt") -Tail 3) -join " | ")

# 3 pin audit
& python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir $Build --json-out (Join-Path $Out "pin_audit.json") *> (Join-Path $Out "pin_audit.txt")
$rc = $LASTEXITCODE
Rec "pin_audit" $rc ((Get-Content (Join-Path $Out "pin_audit.txt") -Tail 3) -join " | ")

# 4 p20 trace validate/golden/validate runner
& python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl *> (Join-Path $Out "p20_validate.txt")
Rec "p20_trace_validate" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_validate.txt") -Tail 2) -join " | ")
& python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json *> (Join-Path $Out "p20_check_golden.txt")
Rec "p20_check_golden" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_check_golden.txt") -Tail 2) -join " | ")
& python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl *> (Join-Path $Out "p20_run_parity_validate.txt")
Rec "p20_run_parity_validate" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_run_parity_validate.txt") -Tail 2) -join " | ")

# 5 playthrough x3 determinism
$pw = Join-Path $Out "pw"
Remove-Item -Recurse -Force $pw -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force $pw, (Join-Path $pw "save1"), (Join-Path $pw "save2"), (Join-Path $pw "save3") | Out-Null
for ($i = 1; $i -le 3; $i++) {
  & "$Bin\dg_playthrough.exe" --repo-root . --out (Join-Path $pw ("out$i")) --save-dir (Join-Path $pw "save$i") --trace (Join-Path $pw "trace$i.jsonl") --summary (Join-Path $pw "summary$i.txt") *> (Join-Path $pw "run$i.log")
  Rec "playthrough_run$i" $LASTEXITCODE ((Get-Content (Join-Path $pw "summary$i.txt") -ErrorAction SilentlyContinue) -join " | ")
  & python tools\parity\p20_trace_tool.py validate --trace (Join-Path $pw "trace$i.jsonl") *> (Join-Path $pw "validate$i.txt")
  Rec "playthrough_validate$i" $LASTEXITCODE ((Get-Content (Join-Path $pw "validate$i.txt") -Tail 1) -join " | ")
}
& python tools\parity\p20_trace_tool.py determinism --trace (Join-Path $pw "trace1.jsonl") --trace (Join-Path $pw "trace2.jsonl") --trace (Join-Path $pw "trace3.jsonl") *> (Join-Path $Out "p20_determinism.txt")
Rec "p20_determinism" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_determinism.txt") -Tail 2) -join " | ")
$h1 = (Get-FileHash (Join-Path $pw "trace1.jsonl") -Algorithm SHA256).Hash.ToLower()
$h2 = (Get-FileHash analysis\parity\p20_full_playthrough.trace.jsonl -Algorithm SHA256).Hash.ToLower()
if ($h1 -eq $h2) { Rec "p20_matches_committed" 0 "IDENTICAL $h1" } else { Rec "p20_matches_committed" 1 "DIFF r1=$h1 committed=$h2" }

# 6 agent31 acceptance
$runner = ($Bin.Replace('\','/') + "/dg_playthrough.exe --repo-root {repo} --out {out} --trace {out}/trace.jsonl --summary {out}/summary.txt")
& python tools\parity\p20_agent31_acceptance.py run --runner-cmd $runner --runs 2 --json --save-traces (Join-Path $pw "a31traces") --out (Join-Path $Out "p20_agent31.json") *> (Join-Path $Out "p20_agent31.txt")
Rec "p20_agent31" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_agent31.txt") -Tail 2) -join " | ")

# 7 agent9
& python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe "$Bin\dg_playthrough.exe" --boot-harness-exe "$Bin\dg_boot_harness_cli.exe" --work-dir (Join-Path $pw "a9work") --build-dir $Build --out (Join-Path $Out "p20_agent9.json") *> (Join-Path $Out "p20_agent9.txt")
Rec "p20_agent9" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_agent9.txt") -Tail 2) -join " | ")

# 8 agent47 audit
& python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl --json-out (Join-Path $Out "p20_agent47.json") *> (Join-Path $Out "p20_agent47.txt")
Rec "p20_agent47" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_agent47.txt") -Tail 2) -join " | ")

# 9 agent35
& python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary "$Bin\dg_playthrough.exe" --out (Join-Path $Out "p20_agent35.json") --json *> (Join-Path $Out "p20_agent35.txt")
Rec "p20_agent35" $LASTEXITCODE ((Get-Content (Join-Path $Out "p20_agent35.txt") -Tail 2) -join " | ")

# 10 reference flow
& python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir $Build --output (Join-Path $Out "ref_flow.jsonl") --evidence (Join-Path $Out "ref_flow_evidence.json") *> (Join-Path $Out "ref_flow.txt")
Rec "reference_flow" $LASTEXITCODE ((Get-Content (Join-Path $Out "ref_flow.txt") -Tail 3) -join " | ")

# 11 r15 full round + seed12345
& "$Bin\dg_gameplay_session_trace.exe" full_round *> (Join-Path $Out "r15_full_round.txt")
Rec "r15_full_round" $LASTEXITCODE ((Get-Content (Join-Path $Out "r15_full_round.txt") -Tail 2) -join " | ")
& "$Bin\dg_gameplay_session_trace.exe" full_round --seed 12345 *> (Join-Path $Out "r15_seed12345.txt")
Rec "r15_seed12345" $LASTEXITCODE ((Get-Content (Join-Path $Out "r15_seed12345.txt") -Tail 2) -join " | ")

# 12 par03 boundary
& python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness "$Bin\dg_p16_agent5_scoring_conformance.exe" --out (Join-Path $Out "par03_boundary.json") *> (Join-Path $Out "par03_boundary.txt")
Rec "par03_boundary" $LASTEXITCODE ((Get-Content (Join-Path $Out "par03_boundary.txt") -Tail 2) -join " | ")

# 13 par03 independent exe audit
& python tools\parity\par03_independent_exe_audit.py --exe $EXE --candidate-root . --data-dir analysis\gameplay\extracted\data --out (Join-Path $Out "par03_independent_exe.json") *> (Join-Path $Out "par03_independent_exe.txt")
Rec "par03_independent_exe" $LASTEXITCODE ((Get-Content (Join-Path $Out "par03_independent_exe.txt") -Tail 2) -join " | ")

# 14 p07 validate
& python tools\gameplay\p07_validate.py --exe $EXE *> (Join-Path $Out "p07_validate.txt")
Rec "p07_validate" $LASTEXITCODE ((Get-Content (Join-Path $Out "p07_validate.txt") -Tail 2) -join " | ")

# 15 audits
& python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --exe $EXE --repo . *> (Join-Path $Out "a16_audit.txt")
Rec "a16_overkill_audit" $LASTEXITCODE ((Get-Content (Join-Path $Out "a16_audit.txt") -Tail 2) -join " | ")
& python tools\parity\fix12_agent49_retry_branch_progress_audit.py --exe $EXE --repo-root . --out (Join-Path $Out "a49_audit.json") *> (Join-Path $Out "a49_audit.txt")
Rec "a49_retry_audit" $LASTEXITCODE ((Get-Content (Join-Path $Out "a49_audit.txt") -Tail 2) -join " | ")
& python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json (Join-Path $Out "a28_audit.json") *> (Join-Path $Out "a28_audit.txt")
Rec "a28_abort_audit" $LASTEXITCODE ((Get-Content (Join-Path $Out "a28_audit.txt") -Tail 2) -join " | ")
& python tools\parity\fix12_agent57_overkill_exe_audit.py --exe $EXE --json-out (Join-Path $Out "a57_overkill.json") *> (Join-Path $Out "a57_overkill.txt")
Rec "a57_overkill_exe" $LASTEXITCODE ((Get-Content (Join-Path $Out "a57_overkill.txt") -Tail 2) -join " | ")
& python tools\parity\fix12_agent37_growth_widget_audit.py --repo-root . --exe $EXE --out (Join-Path $Out "a37_growth.json") *> (Join-Path $Out "a37_growth.txt")
Rec "a37_growth" $LASTEXITCODE ((Get-Content (Join-Path $Out "a37_growth.txt") -Tail 2) -join " | ")
& python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --json-out (Join-Path $Out "a53_polarity.json") *> (Join-Path $Out "a53_polarity.txt")
Rec "a53_polarity" $LASTEXITCODE ((Get-Content (Join-Path $Out "a53_polarity.txt") -Tail 2) -join " | ")
& python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original --out (Join-Path $Out "a52_bridge.json") *> (Join-Path $Out "a52_bridge.txt")
Rec "a52_bridge" $LASTEXITCODE ((Get-Content (Join-Path $Out "a52_bridge.txt") -Tail 2) -join " | ")
& python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --json (Join-Path $Out "a6_order.json") *> (Join-Path $Out "a6_order.txt")
Rec "a6_order" $LASTEXITCODE ((Get-Content (Join-Path $Out "a6_order.txt") -Tail 2) -join " | ")
& python tools\parity\fix12a_agent19_result_command_audit.py --repo . --trace analysis\gameplay\r15_full_round_trace.txt --json-out (Join-Path $Out "a19_result.json") *> (Join-Path $Out "a19_result.txt")
Rec "a19_result" $LASTEXITCODE ((Get-Content (Join-Path $Out "a19_result.txt") -Tail 2) -join " | ")
& python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir $Build --out (Join-Path $Out "a9_save.json") *> (Join-Path $Out "a9_save.txt")
Rec "a9_save_load" $LASTEXITCODE ((Get-Content (Join-Path $Out "a9_save.txt") -Tail 2) -join " | ")

# 16 duplicates
& python tools\gameplay\check_duplicate_dg_tests.py *> (Join-Path $Out "duplicate_guard.txt")
Rec "duplicate_guard" $LASTEXITCODE ((Get-Content (Join-Path $Out "duplicate_guard.txt") -Tail 2) -join " | ")

# 17 compile story check
& python tools\assets\compile_story.py --check --json *> (Join-Path $Out "compile_story_check.txt")
Rec "compile_story_check" $LASTEXITCODE ((Get-Content (Join-Path $Out "compile_story_check.txt") -Tail 1 | ForEach-Object { $_.Substring(0,[Math]::Min(200,$_.Length)) }) -join " | ")

# 18 parity unit tests
& python -m unittest discover -s tests\parity -p "test_*.py" *> (Join-Path $Out "unittest_parity.txt")
Rec "unittest_parity" $LASTEXITCODE ((Get-Content (Join-Path $Out "unittest_parity.txt") -Tail 4) -join " | ")

$results | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $Out "summary.json")
"=== DONE $Out ==="
