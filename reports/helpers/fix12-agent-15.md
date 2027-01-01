# fix12-agent-15 — integrate fix03 scoring fixes + par03 audits onto owner WIP, verify original-exe parity

## Summary

Helper slice for board task `fix12` (owner agent-31). Base: `origin/agent-31/fix12`
@ `e2019bb368bbc7bafa36161aa157658d698625ba` (refetched unchanged at delivery).
Work is on `agent-15/help-fix12`; the commits below are the two/three clean merges
plus one evidence-backed audit correction, followed by this report/evidence commit
made by `bin/ps4-git.py deliver`.

Problem found on the owner tip: `e2019bb3` does not contain the fix03 scoring fixes
(`COIN_ZERO` still 0, `is_special` full-int compare, etc.) and does not contain the
par03 boundary audit script/vectors/report, which exist only on
`origin/agent-60/par03` @ `d99f2317`. So the par03 defect probes could not flip
fixed on the owner tip (agent-32's e2019bb3 run recorded 0/7 fixed).

Actions on `agent-15/help-fix12`:

- `e5045266` — merge `origin/agent-37/fix03` @ `0aafad13` (clean, no conflicts).
- `7e0064e1` — merge `origin/agent-60/par03` @ `d99f2317` (clean, no conflicts).
- `394389b6` — merge `origin/agent-32/help-fix12` @ `ebdc0a77` (clean, no conflicts;
  the a15 tree with fix03/par03 produced the same 568/`aa251774ca587d40` and
  741/`f18f77d0...` traces, so a32's refreshed pins apply directly and take ctest
  from 4 stale-pin failures to 198/198).
- Corrected the par03 boundary audit's B148 (M3) defect expectation to the
  original-exe-verified 4-event sequence (details in Findings).

Merged-tree outcome: **ctest 198/198 passed**, **p07_validate --exe OVERALL PASS
with 476/476 vectors**, **par03 boundary audit 171/171 boundary + 7/7 defect probes
fixed (0 open, verdict BOUNDARY_PASS)**, **par03 independent exe audit 216/216
PASS** on a fresh cooked-data extraction (23/23 files byte-identical to the repo
copy), **adapted 197-case original-exe differential 197/197 MATCH**, fresh r15
trace 568 entries / `aa251774ca587d40` and fresh p20 playthrough 741 records /
`f18f77d0...` byte-identical to the refreshed pins.

Host/static evidence only. **PS4 hardware and live-original capture remain
BLOCKED/PENDING**; no console PASS is claimed.

## Findings

### 1. Owner tip lacked fix03 and par03 work

`git diff a520f1f1 origin/agent-31/fix12` showed none of fix03's scoring/model/
vector changes (the full-int `is_special` and `COIN_ZERO=1` semantics), and
`tools/parity/par03_boundary_audit.py`, `tools/parity/par03_independent_exe_audit.py`,
`analysis/parity/par03_boundary_vectors.json`, `reports/tasks/par03.md` and
`reports/evidence/par03/owner/*` were only on `origin/agent-60/par03` @ `d99f2317`.
Both merges auto-merged cleanly; the only overlap between fix03 and the owner
branch was `tests/gameplay/CMakeLists.txt` (auto-merged).

Before the a32 merge, ctest on e2019bb3+fix03+par03 failed 4 tests, all stale
pins on the integrated owner WIP (not scoring regressions): expected 562/`0518e3a233655d38`
and 735/733 playthrough records vs actual 568/`aa251774ca587d40` and 741/739.
Fresh r15/p20 hashes on the merged tree are identical to e2019bb3, confirming
fix03 changes no trace output.

### 2. M3 defect expectation in the par03 boundary audit was incomplete

The B148 boundary vector (`add_battle_xp`, amount=30, state level=1, total_xp=0,
run_alcohol_consumed=0) runs through the C++ harness, whose `PlayerState` defaults
(`src/gameplay/scoring_recovered.h:182`) are `cached_alcohol_flag = 0`,
`cached_alcohol = 0`, `alcohol_max = 0`, `alcohol_max_base = 0`.

I emulated the original shipping exe `AddBattleXP` (`0x144e05570`) with the
par03 Unicorn emulator on exactly those B148 inputs (`work/a15_b148_exe.py`,
evidence `b148_exe_vs_port.json`):

- `cached_alcohol_flag=0`: exe broadcasts `0x158` effective_xp=30, `0xb0`
  one-shot flag=1, **`0xa0` cached_alcohol {0,16}**, `0x148` level {1,2};
  cached `+0x1e8`=16. The post-fix03 C++ harness emits exactly these 4 events in
  the same order (`effective_xp_changed`, `one_shot_flag_broadcast`,
  `cached_alcohol_changed [0,16]`, `level_changed`).
- `cached_alcohol_flag=1`: exe broadcasts `0x158`, `0xb0`, `0x148` (no `0xa0`);
  the port emits the matching 3 events.

The par03 report itself recorded `levelup_with_1ec0` exe sequence
`['0x158','0xb0','0xa0','0x148']` with cached `+0x1e8=16`, but the boundary
audit's M3 expected list was written as 3 events without `cached_alcohol_changed`.
So the probe stayed FAIL after fix03 even though the port matched the exe.

I corrected the B148 M3 expected events and note in
`tools/parity/par03_boundary_audit.py` (new sha256 `15722584404ade72d49e2fc061e2d4d19a145394e1e75a4b88ef3967c54c3c32`).
This does not change the pre-fix03 baseline: a32's e2019bb3 capture
(`reports/evidence/fix12/agent32/par03_boundary_actual_lf.jsonl`) has
`[effective_xp_changed, alcohol_max_changed, level_changed, one_shot_flag_broadcast]`,
which still fails the corrected expectation (wrong order, synthetic event, missing
`cached_alcohol_changed`), so baseline remains 0/7 open.

### 3. Independent original-exe anchor check

Own `pefile`+`capstone` script (no repo helper imports; output
`anchor_check.json`): exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 bytes, image base `0x140000000`; 14/14 checks PASS:

- M1 uint8 difficulty loads: `movzx` from `dl`/`r8b` at `0x144e07f17`,
  `0x144e07fc8`, `0x144e0a7c4`, `0x144e0abd0`.
- `_finite` gate: `call` at `0x144e07f57` -> rip+0x1aea9b3 = IAT slot
  `0x1468f2910` (populated); fallback 1.0f bytes `0000803f` at `0x146926338`.
- M5 `COIN_ZERO=1`: `0x144e128c6` `41 b8 01 00 00 00` (`mov r8d,1`);
  `0x144e12810` `41 b0 01` (`mov r8b,1`).
- M6 `is_special` byte compare: `0x144deceb6` `80 7e 48 00`
  (`cmp byte [rsi+0x48],0`).

### 4. Original-exe differential and scoring data

- Adapted 197-case exe differential (`reports/evidence/fix03/par03_probe43_fix03b.py`
  from fix03, with `par03_emu43.py`, Unicorn 2.1.4 + original exe): **197/197 MATCH,
  0 MISMATCH** (static 4, effective_total_xp 19, thunk 5, get_difficulty 8,
  calc_level_for_xp 26, cumulative table 6, preview 6, apply_level_row 11,
  add_battle_xp 19, coin multiplier 16, excess alcohol 6, is_fam_overkill 9,
  victory coin 18, add_coin 19, set_coin 4, deck bonus 21). Candidate model sha256
  `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081` and vectors
  sha256 `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51` match
  this tree. The 5 `return_value_mismatches` entries are the informational
  void-return RAX notes already documented by fix03 (status remains MATCH).

## Changes

- Merged `origin/agent-37/fix03` @ `0aafad13` (`e5045266`): recovered scoring
  model/tests/vectors (414 -> 476 vectors), M1/M2/M3/M5/M6 fixes, `_finite` gate.
- Merged `origin/agent-60/par03` @ `d99f2317` (`7e0064e1`): par03 boundary and
  independent exe audits, 171 boundary vectors, par03 report/evidence.
- Merged `origin/agent-32/help-fix12` @ `ebdc0a77` (`394389b6`): refreshed
  integrated pins/audits for e2019bb3 (568/`aa251774ca587d40`, 741/`f18f77d0...`).
- `tools/parity/par03_boundary_audit.py`: corrected B148 M3 expected event list
  and note (see Findings 2).
- Added `reports/evidence/fix12/agent15/`: `anchor_check.json`,
  `b148_exe_vs_port.json`, `par03_boundary_audit.json` + stdout,
  `par03_independent_exe_audit.json` + stdout, `adapted_probe_results_197.json`
  + `agent43_adapted_probe_stdout.txt`, `p07_validate_exe.txt`,
  `scoring_conformance_476_72.jsonl` + `scoring_conformance_audit.json` + stdout,
  `full_round_trace.txt`, `full_round_trace_seed12345.txt`,
  `p20_agent47_audit.json` + stdout, `p20_trace_validate.txt`,
  `p20_trace_check_golden.txt`, `p20_trace_determinism.txt`, `ctest_198_tail.txt`,
  `other_checks_summary.txt`.
- No original game binaries/media committed; no production gameplay/event code
  edited by agent-15 beyond the merged branches.

## Verification

All commands run in `C:\dgps4-a15\repo` unless noted. Build: CMake 3.31.6, Ninja
1.13.2, MinGW g++ 14.2.0, Python 3.12.10, Release (`-DDG_BUILD_TESTS=ON`), fresh
configure rc=0 and build rc=0 (660 targets).

- `ctest --test-dir build -C Release --output-on-failure -j 8`
  -> **100% tests passed, 0 tests failed out of 198** (18.32 s; log saved in
  `reports/evidence/fix12/agent15/ctest_198_tail.txt`).
  (Pre-a32-merge on e2019bb3+fix03+par03: 4 stale-pin failures: test 137
  `gameplay.session_controller`, 183 `dg_ps4_runtime_real_flow_tests`, 184
  `dg_ps4_runtime_engine_tests`, 197 `dg_playthrough_cli`.)
- Isolated original-exe anchors:
  `python work\a15_anchors.py reports\evidence\fix12\agent15\anchor_check.json`
  -> 14/14 PASS, `OVERALL: PASS`.
- B148 exe emulation: `python work\a15_b148_exe.py ...\b148_exe_vs_port.json`
  -> exe seq `['0x158','0xb0','0xa0','0x148']` vs port
  `[["effective_xp_changed",30],["one_shot_flag_broadcast",true],["cached_alcohol_changed",[0,16]],["level_changed",[1,2]]]`
  (identical); `f1ec=1` case exe `['0x158','0xb0','0x148']` vs port 3 events.
- `python -X utf8 tools\parity\par03_boundary_audit.py --harness build\bin\dg_p16_agent5_scoring_conformance.exe --out reports\evidence\fix12\agent15\par03_boundary_audit.json`
  -> `vectors=171 checks=178 boundary=171/171 pass (0 fail)
  defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS`; defect_by_class M1 1/1,
  M2 1/1, M3 1/1, M5 3/3, M6 1/1. Harness sha256
  `7be448ebb5add4e583486187708b768b630bbfb83ca1a7ad76938defece016be`.
  (a32's pre-fix03 e2019bb3 evidence: `defect_probes_fixed=0/7 open=7`.)
- Fresh original cooked-data extraction with `tools/gameplay/GameplayExtractor`
  (dotnet build rc=0, extract rc=0 to `work\a15_ge_out\data`):
  `packages=3651 loadFailures=0 rootUnavailable=0`, 59 data files + index.json,
  `textTables=17 tables=3 scripts=127 soundWaves=890 soundCues=5 system=11
  refs=717 unresolved=3`. All 23 JSON files under
  `work\a15_ge_out\data\data` are byte-identical (sha256) to
  `analysis/gameplay/extracted/data` (23/23 identical, 0 different/missing).
- `python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir work\a15_ge_out\data\data --out reports\evidence\fix12\agent15\par03_independent_exe_audit.json`
  -> `checks=216 passed=216 failed=0 verdict=PASS` (groups: candidate_metadata
  17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5,
  fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31,
  source_of_truth 10/10).
- Adapted 197-case differential: `python -X utf8 work\a15_probe\reports\evidence\fix03\par03_probe43_fix03b.py`
  (model/vectors junctioned to this tree) -> `SUMMARY {'MATCH': 197} total 197`,
  `--- non-MATCH ---` empty.
- `python -X utf8 tools\gameplay\p07_validate.py --exe <original exe>`
  -> `data hashes 5/5 PASS`, `vectors 476/476 PASS units=30`, `dossier 30/30
  resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS`, `constants
  111/111 PASS`, `exe ... fingerprints 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS` (exit 0).
- Scoring conformance: `build\bin\dg_p16_agent5_scoring_conformance.exe --vectors
  analysis\gameplay\scoring_vectors.json --extra-vectors
  analysis\gameplay\p16_agent5_extra_vectors.json` -> 548 records;
  `python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --vectors ...
  --extra-vectors ... --input-jsonl reports\evidence\fix12\agent15\scoring_conformance_476_72.jsonl`
  -> `compare:p07_476 total=476 passed=476 failed=0` and
  `compare:extra total=72 passed=72 failed=0`, `[result] PASS`.
- r15 full round: `build\bin\dg_gameplay_session_trace.exe full_round` -> 568
  entries, 572 lines, 34,063 bytes LF, sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`, hash
  `aa251774ca587d40`; byte-identical to `analysis/gameplay/r15_full_round_trace.txt`.
  `--seed 12345` -> 568 entries, 34,063 bytes, sha256
  `7cf876aa0ff883c40657a16b0c6ca859a58e09cd09106f5fb2aa00d0b6dc5a44`, hash
  `11582cb9482299e1`.
- p20 full playthrough (2 independent runs to fresh output dirs):
  both `741 records / 739 body / 100,664 bytes / sha256
  f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`, summary
  2,382 bytes sha256 `a288ea21236c93526d7535b8b2c3d2b34d579ef2bc7449f2d7b7024ec560fded`;
  run1 == run2 == committed `analysis/parity/p20_full_playthrough.trace.jsonl`.
  `p20_trace_tool.py validate` PASS; `check-golden --golden
  analysis\parity\p20_trace_golden.json` PASS; `determinism --trace run1 --trace
  run2` PASS identical=true.
- `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace <fresh trace>`
  -> `checks passed: 79/79`, `RESULT: PASS (p86 scoring/result transitions conform)`.
- Python suites: `python -X utf8 -m unittest discover -s tests/parity -p "test_p20*.py"`
  -> 150 tests, OK (skipped=1); `python -X utf8 -m unittest discover -s
  tests/gameplay -p "test_*.py"` -> 543 tests, OK (skipped=2);
  `python -X utf8 -m unittest tests.gameplay.test_p16_agent52_generated_data_literals`
  -> 20 tests, OK.

## Handoff / Next steps

- Owner agent-31: merge `agent-15/help-fix12` (or apply the two/three clean
  merges `0aafad13` + `d99f2317` + `ebdc0a77` and the
  `tools/parity/par03_boundary_audit.py` M3 expectation correction). Without the
  correction the par03 boundary audit reports M3 open even though the port
  matches the original exe on B148; the fix03 + par03 merges are required for the
  boundary defect probes to flip from 0/7 to 7/7.
- Still pending on the owner branch (not part of this helper slice, not verified
  here): owner F1/F2/F5/F7 work, a33 `30310232` (StoryScriptRunner OnAborted),
  a22 `bfffe9f8` (F6 retry policy + current_game_level), a51 `62699dbe` (W1
  FamOverkill condition_state bridge, 1089 -> 1096 script commands). After those
  land, regenerate r15/p20 traces/pins and rerun ctest, p07_validate --exe, and
  both par03 audits.
- Console/PS4 hardware and live-original runtime capture remain BLOCKED on this
  RDP (no original runtime session executed; original exe only read statically and
  emulated in Unicorn). Re-run the same audit commands against the PS4 candidate
  when hardware/capture is available.
