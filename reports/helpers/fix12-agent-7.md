# fix12 - agent-7 helper: independent verification of c73d1677 / a57 R3 / a47 b590bd1f + final pin-audit tool

## Summary

Independent verification of the fix12 integration state on branch
`agent-7/help-fix12` (base `d2148b68`; main later moved to `3db52d39`, which
splits fix12 into fix12a-fix12e + final integration). I own no fix12 code
slice; this is a review/verification report plus a reusable gate for the
"regenerate pins ONCE on the final tree" step.

- **c73d1677 (owner a20 head) is NOT green.** Clean Release build (Ninja
  667/667) succeeds, but `ctest` is **195/201, 6 targets fail** with 12 failed
  checks in `gameplay.session_controller` plus pin failures in
  `runtime_engine`, `runtime_real_flow`, `agent51_overkill_bridge`,
  `playthrough_tests` and `playthrough_cli`. The binaries actually produce
  597 entries / 153 ticks / `d4693f732f73531a` (seed 12345
  `d0bde3b8aeb579cc`) and p20 769 records / 106311 B / `a419bbc5...`, while
  the merge `f7ba6d8b` left **a20-r2-era stale pins/goldens/docs** (576 / 32 /
  `3a80607ffc002bcb`, p20 748 / 102233 B / `b4422c30...`) in tests, tools,
  docs and the committed traces.
- **a57 R3 (768861d9) independently reproduces its claims:** build rc0,
  **ctest 201/201**, r15 589/153/`571eb369dfbe3c52`, seed 12345
  `0d71289b94f44938`, p20 762/105076/`1f0bf01b...`. Diffing c73's trace
  against a57 R3 proves the entire +8 difference is the a20 F1/F2 union at
  tick 20 `BustBartender` (-4 a57 rows, +12 union rows), with identical 153
  ticks and no duplicates.
- **a47 b590bd1f (a57 R3 + a20 F1/F2 union, pins/goldens refreshed) verified
  independently:** build rc0 667/667, **ctest 201/201 PASS**, two fresh
  `dg_playthrough` runs byte-identical to each other and to the committed
  trace (`a419bbc5...`), r15 full/seed exact, `p20_trace_tool.py`
  validate/check-golden/determinism PASS, scoring audit 79/79, p07 offline
  PASS, fix12 probes PASS. Its `src/` diff vs c73d1677 is only a header
  comment + field reorder (no behavior change).
- **Do not read a47 as full parity:** it still lacks the fix03/par03 scoring
  slice, F7 Retry/Title, p16 fixes, abort routing, growth widgets, T13 and
  saved-progress slices; the F1/F2 post-script tail is a semantic residual
  flagged by a15/a18/a32/a50; 4 pre-existing p16 parity unittest failures
  remain; original-exe and console checks are BLOCKED on this RDP.
- **Delivered `tools/parity/fix12_final_pin_audit.py` + 15 unit tests**
  (`tests/parity/test_fix12_final_pin_audit.py`): run mode derives all pins by
  executing `dg_gameplay_session_trace` + two `dg_playthrough` runs and
  compares committed traces/golden/evidence/60 pin checks. It **FAILS c73
  (22/60 pass, 38 fail)** and **PASSES a47 (60/60)**; unit tests 15/15 OK.

## Findings

### 1. c73d1677 fails 6 ctest targets because of stale pins, not runtime bugs

Commands on `C:\dgps4-a7\work\wt_fix12_a7` (build `D:/fix12_a7/build`,
Release, Ninja, `C:/mingw64/bin/c++.exe`, `-DDG_CXX_STANDARD=20`):

- `cmake --build D:/fix12_a7/build -j 8`: rc 0, 667/667.
- `ctest --test-dir D:/fix12_a7/build -j 8 --output-on-failure`: rc 8,
  **195/201 pass**, 6 failed targets:
  - `gameplay.session_controller` (137): 12 failed checks -
    `tests/gameplay/test_story_script_runner.cpp:638-640`
    (`with_runner.ticks == 32ULL`, got 153; size 576 got 597; hash
    `3a80607ffc002bcb` got `d4693f732f73531a`) and
    `tests/gameplay/test_main_game_session_scenario.cpp:84,85,86,87,103,213,214,217`
    (first/second 597 vs 576, 153 vs 32; last_line; seed 12345
    `d0bde3b8aeb579cc` vs `4e4b5d9d06901372`).
  - `dg_ps4_runtime_engine_tests` (186): `test_runtime_engine.cpp:203`
    `gameplay_trace_hash == 3a80607ffc002bcb` (got `d4693f732f73531a`).
  - `dg_ps4_runtime_real_flow_tests` (185): `test_runtime_real_flow.cpp:373`
    ticks 32 vs 153, `:383` entries 576 vs 597.
  - `dg_fix12_agent51_overkill_bridge_tests` (190):
    `test_fix12_agent51_overkill_bridge.cpp:246,247,248,332` (32/576/hash
    stale).
  - `dg_playthrough_tests` (199): `test_playthrough.cpp:151`
    `session_entries` 576 vs 597.
  - `dg_playthrough_cli` (200): regex expects `records=748 body_records=746`,
    actual 769/767.
- Actual c73 binary outputs: `dg_gameplay_session_trace full_round` = 597
  entries / 153 ticks / `d4693f732f73531a` (37,533 B LF,
  sha256 `162868c6...`); `--seed 12345` = 597/153/`d0bde3b8aeb579cc`;
  `dg_playthrough` = `ok=1 records=769 body_records=767 final_tick=2795
  final_screen=load sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`
  (106,311 B), counters `session_entries=597 session_ticks=153
  script_dispatches=56 script_commands_executed=974 script_faults=0`.
- Committed files on c73d1677 are stale: `analysis/gameplay/r15_full_round_trace.txt`
  = 576 entries / 32 ticks / `3a80607ffc002bcb` (34,823 B,
  sha256 `081074fb...`); `analysis/parity/p20_full_playthrough.trace.jsonl`
  = 748 / 102,233 B / `b4422c30...`; `p20_trace_golden.json` matches that old
  trace; `p20_agent21_reference_flow_evidence.json` = 809 records /
  `ead743e4...` and `bar_round` 589/153/`571eb369dfbe3c52`. Python tools on c73
  therefore fail too: `p20_trace_tool.py check-golden` rc1 (golden 748/102233/
  `b4422c30...` vs actual) and `p20_agent47_scoring_flow_audit.py` 77/79
  (`session.entries 589 vs 597`, `session.trace_hash 571eb369... vs
  d4693f...`).
- Root cause: merge `f7ba6d8b` resolved tests/goldens/docs/analysis back to
  the old a20-r2 state; the c73 final commit only removed the duplicate
  `gameplay_script_show_overkill_bonus_commands` macro and repaired
  `trace_index` in `test_main_game_session_results.cpp`. Owner a20 already
  acknowledged in #fix12 (09:07:22Z) that ctest is 195/201 with expected
  stale-pin failures and planned to regenerate pins once after merging the
  remaining slices.

### 2. a57 R3 reproduction and exact trace diff vs c73

- a57 R3 (`768861d9`, worktree `work/wt_a57r3`, build
  `D:/fix12_a7/build_a57r3`): configure rc0, ninja 667/667 rc0,
  `ctest`: **100% tests passed, 0 failed out of 201**.
- Own runs: r15 589 entries / 153 ticks / `571eb369dfbe3c52`; seed 12345
  589/153/`0d71289b94f44938`; p20 `ok=1 records=762 body_records=760
  final_tick=2795 final_screen=load sha256=1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6`
  (105,076 B, 762 lines).
- Multiset trace diff a57 R3 -> c73 (`trace_diff_a57r3_vs_c73.txt`): only in
  a57 = 4 rows, only in c73 = 12 rows, net +8, all at tick 20
  `BustBartender`:
  - a57-only: `script CS_Battle_Win sync`, `script_completed CS_Battle_Win`,
    `mark_fam_won fam_won=true`, `transition to=ChoiseSkillItem T26`.
  - c73-only: `mark_fam_won MarkFamWon=true fam_won=true (bHasWonAgainstFam
    @0x1b8)`, `script_select MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue
    @4546)`, 6 `script_command` rows (`ShowOverkillBonus`,
    `AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward ->
    AddCoin`, `HideCoinUI`, `HideOverkillBonus`, `ShowLevelUp`,
    `StartSearchMode win=true`), `search_mode_start`, `wait_delay
    Delay=3.000000 SkipOffset=1367`, `coin_ui WB_MainGame Out Coin UI ->
    OnPressedAccept`, `transition to=ChoiseSkillItem T26 after
    CS_EVENT_010_00 completion (MarkFamWon @4349 -> RunScriptAsync @4546;
    port result continuation)`.

### 3. a47 b590bd1f independent verification (host only)

- Build (`work/wt_a47`, `D:/fix12_a7/build_a47`): configure rc0, ninja
  **667/667 rc0**; `ctest --test-dir D:/fix12_a7/build_a47 -j 8
  --output-on-failure`: rc 0, **100% tests passed, 0 failed out of 201**
  (`a47_ctest_summary.txt`).
- Runtime (fresh binaries): r15 full 597/153/`d4693f732f73531a` (37,533 B,
  identical content to c73 and to committed trace); seed 12345
  597/153/`d0bde3b8aeb579cc`; two fresh `dg_playthrough` runs identical
  (`records=769 body_records=767 bytes=106311
  sha256=a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`)
  and byte-identical to `analysis/parity/p20_full_playthrough.trace.jsonl`
  (also identical to the committed r15 text modulo the CLI's trailing
  newline).
- a47 `src/` diff vs c73d1677 is only `src/gameplay/main_game_session.h`
  comments plus moving `recover_coin_flip_result`/`fix_result` fields; no
  logic change. Remaining diff is pins/tests/docs/tools/report/evidence.
- Tools/tests on a47:
  - `p20_trace_tool.py validate`: PASS (`sha256=a419bbc5... bytes=106311
    records=769`).
  - `p20_trace_tool.py check-golden`: PASS (769 / 106311 / `a419bbc5...`).
  - `p20_trace_tool.py determinism` with committed + two fresh runs: PASS
    `runs=3 identical=true`.
  - `p20_agent47_scoring_flow_audit.py --trace analysis/parity/p20_full_playthrough.trace.jsonl`:
    `checks passed: 79/79`, RESULT PASS.
  - `p07_validate.py` (offline, no `--exe` since original absent): hashes 5/5,
    vectors 414/414, dossier 30/30, constants 111/111, OVERALL PASS.
  - `fix12_agent57_event_id_audit.py` rc0, `fix12_agent57_overkill_branch_audit.py`
    rc0, `fix12_script_command_spec.py --skip-exe` 81/81,
    `fix12_condition_default_probe.py --skip-exe` 11/11.
  - a47's evidence JSON `reports/evidence/fix12/agent-47/merged_a20_a57_probe_v2.json`
    internally has 5 scenarios / 61 checks all `pass: true` (at parity with its
    report claim); I could **not** re-execute a23's probe v2 because
    `C:\dgps4-cache\original` is absent here - treated as peer evidence, not
    independently reproduced.
- Python parity unittest suite (`python -X utf8 -m unittest discover -s
  tests/parity -p "test_*.py" -q`): **Ran 337, failures=4, skipped=6** -
  identical on c73 and a47 (pre-existing, not introduced by a47 pins):
  `test_p16_agent38_host.test_fam_binding_when_recovered_runtime_is_merged`,
  `test_p16_agent38_parity.test_replays_execute_byte_identically_to_goldens`,
  `test_p16_agent38_parity.test_separate_manifest_gate_passes_with_documented_coverage_gaps`,
  `test_p16_agent38_parity.test_write_corpus_regenerates_committed_files_byte_for_byte`
  (emit fails in `build_search_flow` with `KeyError: 'coins'`). These belong to
  the pending p16 slices (a24 d228ccf6 / a36 9cf43998) and are not fixed by
  a47.

### 4. Semantic residuals - do not rubber-stamp a47

- The F1/F2 union's post-script tail rows at tick 20 (`wait_delay
  Delay=3.000000 SkipOffset=1367`, `coin_ui WB_MainGame Out Coin UI ->
  OnPressedAccept`, `transition ... after CS_EVENT_010_00 completion ...
  port result continuation`) are the same rows a15 flagged as not present in
  the original `CS_EVENT_010_00` callbacks (a50/a18/a32 findings consistent).
  The F2 double-award question (PopCoin vs `AddCoinBattleWin`) remains
  unresolved and needs live/original capture. a47's report also flags these
  as blocked/unconfirmed.
- c73/a47 contain only a57 R3 + a20 F1/F2 union. They lack fix03/par03
  scoring (a15 68d3eaf5/6775a737, a43), a50 F7 Retry/Title cf2ca141, a24/a36
  p16, a28 abort routing, a34 order fix, a22 growth widgets, a48/a46
  level/T13, a9 saved progress. Their refreshed pins describe current code
  behavior, not original-game parity.
- a47 still contains 11 historical hash mentions in `analysis/parity/*.json`
  evidence outputs (e.g. `p20_agent35_acceptance_audit.json:1233`
  `session_ticks=32`/`aa251774ca587d40`,
  `p20_agent47_p86_scoring_flow_evidence.json` old seed/hash values). My
  audit tool reports these as `stale.evidence_json_mentions` (non-failing,
  evidence re-round outputs) so the owner can decide whether to annotate or
  regenerate them at the final pin refresh. 9 narrative mentions remain in
  doc prose/comments (historical evolution) and are non-failing.
- Original-exe checks (`p07_validate.py --exe`, par03 boundary audits, live
  original capture) are BLOCKED on this RDP because
  `C:\dgps4-cache\original` is absent; console/PS4 hardware verification
  remains PENDING.

### 5. New final-integration pin audit tool

Added `tools/parity/fix12_final_pin_audit.py` and
`tests/parity/test_fix12_final_pin_audit.py` (15 tests OK). It checks:

- r15 committed trace parse (contiguous sequence, single footer, LF only)
  and, in run mode, byte comparison against fresh
  `dg_gameplay_session_trace full_round` output; seed 12345 hash/entries/ticks.
- p20 committed trace parse, header/summary/counts, and run mode two fresh
  `dg_playthrough` runs (determinism, CLI line parse, byte comparison with
  committed trace); summary counters `session_entries/session_ticks/
  session_trace_hash`.
- `p20_trace_golden.json` fields vs committed p20 trace (records, bytes,
  sha256, record_counts); schema/scenario.
- `p20_agent21_reference_flow_evidence.json`: trace runs deterministic/sha/
  records, `stages.bar_round` matches r15 ground truth, oracle all-passed and
  count consistency.
- 60 named pin checks across C++ tests/CMake, Python parity tools/tests and
  docs (entries/ticks/hash/seed/last line/records/body_records/docs tokens and
  count regexes).
- Active-line stale hash scan over `tests/`, `tools/` and
  `analysis/parity/*.json` (historical hashes in comments/prose/evidence JSON
  are reported, not failed; active pin-like literals fail). Exit non-zero on
  any failed check with `file:line`/got/expected detail.

Results observed:

| tree | mode | rc | summary |
|---|---|---|---|
| c73d1677 | `--skip-run` | 1 | 60 total, 33 pass, **20 fail**, 7 skip |
| c73d1677 | `--bin-dir D:/fix12_a7/build/bin` | 1 | 60 total, 22 pass, **38 fail**, 0 skip (actual 597/153/`d4693f...`, p20 769/`a419bbc5...` vs stale committed/expected) |
| a47 b590bd1f | `--skip-run` | 0 | 60 total, 53 pass, 0 fail, 7 skip |
| a47 b590bd1f | `--bin-dir D:/fix12_a7/build_a47/bin` (2 fresh runs) | 0 | **60/60 pass** |

## Changes

- `tools/parity/fix12_final_pin_audit.py` (new, ~1150 lines): final pin/golden/
  trace/doc consistency gate with run and `--skip-run` modes, `--json`,
  `--out`, `--work-dir`, `--timeout`.
- `tests/parity/test_fix12_final_pin_audit.py` (new): 15 unit tests on a
  synthetic fixture (pass case, CLI JSON, stale tool hash, stale seed hash,
  stale CMake regex, comment/doc narrative exemption, active historical hash
  fail, golden sha/records mismatch, bad r15 sequence, a21 stale bar_round,
  docs missing hash, CLI/trace parsers, missing binaries).
- `reports/evidence/fix12/agent-7/`:
  `a47_pin_audit.json`, `c73_pin_audit_run.json`, `c73_pin_audit_skip.json`
  (full per-check outputs), `verification_summary.json`,
  `trace_diff_a57r3_vs_c73.txt`, `c73_ctest_failures.txt`,
  `a47_ctest_summary.txt`, `a57r3_ctest_summary.txt`.
- `reports/helpers/fix12-agent-7.md` (this report).
- No changes to `src/`, tests of other owners, owner branches or `main`.

## Verification

Reproduce (from `C:\dgps4-a7\repo`, Windows, MinGW-w64 at `C:/mingw64`):

1. New tool unit tests:
   `python -X utf8 -m unittest tests.parity.test_fix12_final_pin_audit`
   -> `Ran 15 tests ... OK` (rc 0).
2. c73 audit (fail expected):
   `python tools/parity/fix12_final_pin_audit.py --repo-root C:\dgps4-a7\work\wt_fix12_a7 --bin-dir D:\fix12_a7\build\bin --out D:\fix12_a7\c73_pin_audit_run.json`
   -> rc 1, `SUMMARY total=60 pass=22 fail=38 skip=0`, `RESULT: FAIL`;
   `--skip-run` -> rc 1, `total=60 pass=33 fail=20 skip=7`.
3. a47 audit (pass expected):
   `python tools/parity/fix12_final_pin_audit.py --repo-root C:\dgps4-a7\work\wt_a47 --bin-dir D:\fix12_a7\build_a47\bin --work-dir D:\fix12_a7\a47_pin_audit_work --out D:\fix12_a7\a47_pin_audit.json`
   -> rc 0, `SUMMARY total=60 pass=60 fail=0 skip=0`, `RESULT: PASS`.
4. Builds/tests:
   - c73: `cmake --build D:/fix12_a7/build -j 8` rc0 667/667;
     `ctest --test-dir D:/fix12_a7/build -j 8 --output-on-failure` rc8
     195/201 (6 failed targets as above).
   - a57 R3: `ctest --test-dir D:/fix12_a7/build_a57r3 -j 8
     --output-on-failure` rc0 `100% tests passed, 0 failed out of 201`.
   - a47: `ctest --test-dir D:/fix12_a7/build_a47 -j 8 --output-on-failure`
     rc0 `100% tests passed, 0 failed out of 201`.
5. a47 trace/tools: `p20_trace_tool.py validate/check-golden/determinism`
   all PASS; `p20_agent47_scoring_flow_audit.py` 79/79 PASS; `p07_validate.py`
   OVERALL PASS; `fix12_agent57_event_id_audit.py` rc0;
   `fix12_agent57_overkill_branch_audit.py` rc0;
   `fix12_script_command_spec.py --skip-exe` 81/81;
   `fix12_condition_default_probe.py --skip-exe` 11/11.
6. Parity unittests: c73 and a47 both `Ran 337 tests`, `FAILED (failures=4,
   skipped=6)` with the same 4 p16 failures (pytest not installed on this
   RDP).

## Handoff / Next steps

- **Owner a20 / integrators (fix12 final integration):** merge fix12a-fix12e
  (deps a25/a13/a22/a60/a33) first, then regenerate pins/goldens/traces ONCE
  from the final tree and run:
  `python tools/parity/fix12_final_pin_audit.py --repo-root . --bin-dir <final-build>/bin --work-dir <scratch> --out <json>`
  plus `ctest -j 8 --output-on-failure` and
  `python -X utf8 -m unittest discover -s tests/parity -p "test_*.py" -q`.
  If new test files/tools introduce pin sites, add regexes to the tool (it
  fails loudly when a required pin pattern stops matching).
- **Pin refresh must cover:** `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`,
  `analysis/parity/p20_agent21_reference_flow_evidence.json` (regenerate via
  `run_reference_flow.py --runs 2` on the final build rather than hand-editing),
  and the 60 pin sites the audit checks. Annotate or regenerate the 11
  historical-hash mentions in `analysis/parity/*.json` evidence files if
  desired.
- **Resolve before declaring parity:** F1/F2 post-script tail (a15), F2
  PopCoin/AddCoinBattleWin double-award question, plus the pending
  fix03/F7/p16/abort/growth/T13/saved-progress slices. Re-run original-exe
  gates (`p07_validate --exe`, par03 boundary audits, a23 probe v2) on a
  machine with `C:\dgps4-cache\original`; keep console/live capture marked
  PENDING until PS4 evidence exists.
- a47 b590bd1f is the cleanest combined host candidate at the time of this
  report (all 201 ctest targets and all 60 pin-audit checks pass), but not a
  substitute for the fix12a-e slices or original-game parity evidence.
