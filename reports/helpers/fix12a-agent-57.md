# fix12a — helper agent-57: independent verification of 5226584c (a9 saved-progress bridge + F1/F2 wiring) and green pin/evidence repair

## Summary

Independently verified `origin/agent-25/fix12a @ 5226584c` (owner a25's port of the a9
saved-progress bridge + a17 write-back onto the a20 `f6a226f7` integration tree) against the
decoded event-script oracle (`analysis/gameplay/event_scripts_decoded.json`, sha256
`4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`) and host regression
tests. The 5226584c tree builds cleanly (MinGW g++ 14.2.0, Ninja, 673 targets), and its
**7/205 ctest failures are exclusively stale trace/pin literals, not functional defects**.
Decoded order, `out_coin_ui("WB_MainGame")` HideCoinUI routing, MarkFamWon polarity and the
deferred abort/fail routing check out in source; all functional regression binaries pass
once pins are refreshed.

Delivered scoped repairs on `agent-57/help-fix12a` (base `5226584c`):

1. Restored the missing a53 F2 polarity evidence + audit tool (present on
   `origin/agent-9/help-fix12` @ `f8db4ee9`, absent from `main`, `f6a226f7`, `5226584c`) and
   adapted the tool's port-shape checks to accept the current `mark_fam_won_result`
   return-value shape (matching original `0x144e0d530`).
2. Fixed the a9 saved-progress bridge test + a9 audit tool stale pins (598 /
   `84d8b725fc947348`, p20 770/768 / `a079ce1b...`), made the seeded repeat-win size check
   relational.
3. Extended `tools/parity/fix12_pin_consistency_audit.py` registry to cover the a9 bridge
   test/audit literals, the missed `tests/playthrough/test_playthrough.cpp` `session_ticks` /
   `session_trace_hash` pins, and the a21 reference-flow pins.
4. Regenerated the a21 reference-flow evidence and updated its 5 stale pins + driver tick
   pins. Verified on a scratch copy of the tree: `--refresh` reports `verdict=PASS`,
   `53 checked, 0 stale/missing`, and the rebuilt tree passes **205/205 ctest**.

## Findings

### F1. Baseline `5226584c` is red on stale pins only

On `5226584c` with `tools/parity/fix12_pin_consistency_audit.py` (pre-extension registry):
`verdict=FAIL`, `pins: 51 checked, 22 stale/missing`, 3 stale artifacts, 10 advisory legacy
literals. ctest 205: `97% tests passed, 7 tests failed out of 205` — #139
`gameplay.session_controller`, #188 `dg_ps4_runtime_real_flow_tests`, #189
`dg_ps4_runtime_engine_tests`, #193 `dg_fix12_agent51_overkill_bridge_tests`, #194
`dg_fix12_agent9_saved_progress_bridge_tests`, #203 `dg_playthrough_tests`, #204
`dg_playthrough_cli`. Log: `work/a57_ctest_a25.txt`.

Authoritative values measured on the 5226584c tree + my fixes (`work/a57_build_a25`):

- r15 full_round default (seed 20261229): entries=598 ticks=153 hash=`84d8b725fc947348`
  bytes=37580 sha256=`4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`
- r15 full_round seed 12345: entries=598 ticks=153 hash=`e8295db5d337a882` bytes=37580
  sha256=`d59f5e2cc99778fd3d9f5a42b578ef79e88f9a3e6d6e83a159b00206c901ea9b`
- p20 full playthrough: records=770 body_records=768 bytes=106429 sha256=`a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`
  final_tick=2795 deterministic=True
- counters: session_entries=598 session_ticks=153 session_trace_hash=`84d8b725fc947348`
  script_executions=56 script_commands_executed=974 audio_cue_records=13

### F2. Missing a53 polarity evidence/tool

`reports/evidence/fix12/agent-53/bustbartender_markfamwon_kismet_excerpt.json`,
`reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json` and
`tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py` were added in
`origin/agent-9/help-fix12` (`f8db4ee9`, commit `c0a1ebed`) but are not in `main`,
`f6a226f7` or `5226584c`. `tests/parity/test_fix12_agent9_save_load_f2_f7_audit.py` reads the
audit JSON, so its static checks fail without the evidence. Restored unchanged from
`f8db4ee9`. The restored tool also hard-coded the earlier a53 variable name
(`newly_fam_won = !fam_won()` sampled before `mark_fam_won()`), while owner port a47/current
tree uses the original return-value shape
(`const bool mark_fam_won_result = ctx.progress->mark_fam_won();` with
`MemoryProgressService::mark_fam_won()` returning true only on the 0->1 transition). The
port-side checks are adapted to accept **either** equivalent shape; Kismet/exe-side checks
unchanged.

### F3. Pin-refresh registry gaps

Before extension, `fix12_pin_consistency_audit.py --refresh` would not rewrite:

- `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`: fresh `trace.size()` (577),
  fresh `trace_hash` (`c98f26a4ad3313af`), and 5 multiline `gameplay_trace_hash` asserts
- `tools/parity/fix12_agent9_save_load_f2_f7_audit.py`: FRESH_TRACE_HASH, ALT_TRACE_HASH,
  PLAYTHROUGH_SHA256 and the record-count constants
- `tests/playthrough/test_playthrough.cpp`: `session_ticks` and `session_trace_hash` pins

Added registrations for all of the above plus the a21 reference-flow pins (tool now reports
`pins: 53 checked`).

### F4. a9 bridge test stale pins

`test_fix12_agent9_saved_progress_bridge.cpp` expected fresh trace 577 rows /
`c98f26a4ad3313af`. Actual fresh first-win trace is 598 rows / `84d8b725fc947348`; the seeded
repeat-win trace is 597 rows because `CS_EVENT_010_00` runs `HideCoinUI` twice (decoded exec
20 and 41) while `CS_Battle_Win` runs it once (exec 53). Updated 6 hash assertions to
`84d8b725fc947348`, size to 598, and made the seeded check relational
(`seeded.trace.size() + 1 == fresh.trace.size()`) so it carries no count literal.
Rebuilt binary: `dg_fix12_agent9_saved_progress_bridge_tests: all passed`.

`tools/parity/fix12_agent9_save_load_f2_f7_audit.py`: FRESH_TRACE_HASH=`84d8b725fc947348`,
ALT_TRACE_HASH=`e8295db5d337a882`, PLAYTHROUGH_SHA256=`a079ce1b...`, PLAYTHROUGH_RECORDS=770,
PLAYTHROUGH_BODY_RECORDS=768; regex now `re.escape(FRESH_TRACE_HASH)`; stale hash values
removed from docstrings so refresh cannot leave misleading literals.

### F5. a21 reference-flow stale pins + evidence regeneration

`tests/parity/test_p20_agent21_reference_flow.py` and
`tools/parity/p20_agent21_reference_flow/run_reference_flow.py` still pinned bar_round to
597 / `a6ce4727d645f155`, and the committed
`analysis/parity/p20_agent21_reference_flow_evidence.json` was stale (597 entries,
local tick 631, 700 driver records). Regenerated with the scratch build (`--runs 2`):
`records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2 deterministic=true checks=63 passed`.
bar_round 598/153/`84d8b725fc947348`, driver_records=701, local_ticks=632, slot save/load
local ticks moved by +1 to 627/629 (bar trace grew by one row). Updated the 5 pins in
test + runner and the 2 tick pins; comments made literal-free. Unit suite
`tests.parity.test_p20_agent21_reference_flow` now passes 16/16 with
`DG_P20_21_BUILD_DIR=C:\dgps4-a57\work\a57_build_a25`.

### F6. Static audit-tool drift (not functional regressions)

- `tools/gameplay/fix12a_agent28_abort_callback_audit.py`: 35/41, 6 false FAILs. The tool
  still expects a28's original 5-arg call shape (`on_script_finished`, `len(args)==5`,
  tokens in a completion lambda). a34/a28 refactored to named callbacks and the 7-arg form
  `(script_id, true, on_script_completed, ScriptRunArgs{}, on_script_aborted, {}, execute_script_body)`
  and moved command tokens into `execute_script_body`. Source inspection confirms: abort
  lambdas only `record("script_abort_handler", ...)`; completion lambdas do the real
  continuation (`broadcast kTurnEnd` / `replace_with` to ChoiseSkillItem for BustBartender;
  `replace_with` to Start T27 for BustBoth); decoded commands execute in
  `execute_script_body` before `script_completed`. Same drift reported by agent-31/agent-60;
  agent-47's `fd10c118` adapted the tool to 45/45. Left untouched here to avoid overlap.
- `tools/gameplay/fix12a_agent56_restart_audit.py`: 5/6, only failure is the missing
  original exe at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.
  All source checks PASS. `C:\dgps4-cache` does not exist on the agent-57 RDP (recursive
  search returned nothing), so exe-byte verification is BLOCKED on this host.
- `tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py --skip-exe`:
  `checked=16 passed=16 failed=0 skipped=19 -> PASS`; with `--exe` exits 2 (exe missing).
  Exe-dependent checks remain covered by peers with exe sha256 `9c657b78...`.

### F7. Decoded order / port wiring confirmation

- `tools/parity/fix12_agent6_coin_flow_order_audit.py --quiet`: `PASS: 93/93 checks
  decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`.
- Decoded top-level command order: `CS_Battle_Draw` AddCoinBattleWin(26) -> HideCoinUI(30)
  -> RestartMainGame(45); `CS_Battle_Win` AddCoinBattleWin(26) -> HideCoinUI(53) ->
  HideOverkillBonus(54) -> ShowLevelUp(60) -> StartSearchMode(66); `CS_EVENT_010_00`
  AddCoinBattleWin(8) -> HideCoinUI(20) -> HideOverkillBonus(21) -> HideCoinUI(41) ->
  ShowLevelUp(44) -> StartSearchMode(46); `CS_EVENT_110_00` ShowOverkillBonus(39) ->
  AddCoinBattleWin(40), no HideCoinUI.
- `HideCoinUI` in `src/gameplay/main_game_session.cpp` calls
  `ctx.presentation->out_coin_ui("WB_MainGame")`; `WB_CoinFlip` appears only in the opt-in
  `b_is_recover_coin_flip` path. BustBartender default path uses
  `mark_fam_won_result ? "CS_EVENT_010_00" : "CS_Battle_Win"` with first-win true semantics
  matching the original `0x144e0d530`.

### F8. Advisory only

- 10 legacy old-hash literals remain outside refreshed files (historical notes in
  `docs/parity_playthrough.md`, agent-20 r23 bridge test comments, pin audit tool
  `LEGACY_HASHES` and unit-test fixtures). Advisory; not pins.
- Overlap note: peer branches `agent-47/help-fix12a @ fd10c118` and
  `agent-28/help-fix12a @ 01a33649` already carry overlapping a9/a53/test_playthrough/
  reference-flow adaptations. Owner a25/a20 should cherry-pick/merge one consistent set and
  keep a single final refresh; this branch is based on `5226584c` and does not modify any
  owner files outside the listed paths.

## Changes

- `A reports/evidence/fix12/agent-53/bustbartender_markfamwon_kismet_excerpt.json` (restored
  from `f8db4ee9`)
- `A reports/evidence/fix12/agent-53/f2_markfamwon_polarity_audit.json` (restored from
  `f8db4ee9`)
- `A tools/parity/fix12_agent53_f2_markfamwon_polarity_audit.py` (restored from `f8db4ee9`;
  port checks accept return-value or sample-before-mark shape)
- `M tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` (598 /
  `84d8b725fc947348`, relational seeded size check, comment)
- `M tools/parity/fix12_agent9_save_load_f2_f7_audit.py` (constants 84d8.../e829.../a079...,
  770/768 records, `re.escape`, generic docstring)
- `M tools/parity/fix12_pin_consistency_audit.py` (register a9 bridge test + audit literals,
  `test_playthrough.cpp` `session_ticks`/`session_trace_hash`, a21 reference-flow pins)
- `M tools/parity/p20_agent21_reference_flow/run_reference_flow.py` (598 /
  `84d8b725fc947348` pins + description)
- `M tests/parity/test_p20_agent21_reference_flow.py` (598 /
  `84d8b725fc947348`, bar_round_steps 598, save/load local ticks 627/629, literal-free
  comment)
- `M analysis/parity/p20_agent21_reference_flow_evidence.json` (regenerated: 818 records,
  sha256 `e11f4bbe...`, 63/63 checks)
- `A reports/helpers/fix12a-agent-57.md` (this report)

No source under `src/` was changed by this helper branch; functionality was verified, not
rewritten.

## Verification

All commands run on Windows, Python 3.12.10, CMake + Ninja, MinGW g++ 14.2.0
(`C:/mingw64/bin/g++.exe`). Scratch tree `C:\dgps4-a57\work\wt_a25b` (detached at
`5226584c` + this branch's fixes) built in `C:\dgps4-a57\work\a57_build_a25` (673 targets).

1. Unit tests (repo tree, final state):
   `python -m unittest tests.parity.test_fix12_pin_consistency_audit tests.parity.test_fix12_agent9_save_load_f2_f7_audit tests.parity.test_p20_agent21_reference_flow`
   (with `DG_P20_21_BUILD_DIR=C:\dgps4-a57\work\a57_build_a25`)
   -> `Ran 44 tests in 5.581s` / `OK` (9 + 19 + 16).
2. a9 audit tool (rebuilt binaries):
   `python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --build-dir C:\dgps4-a57\work\a57_build_a25 --work-dir C:\dgps4-a57\work\a57_agent9_audit_repo`
   -> `dgps4.fix12-agent9-save-load-f2-f7-audit/1 pass=1 checks=26/26 skipped=0 errors=0`
   rc=0.
3. a53 polarity audit without exe:
   `python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo C:\dgps4-a57\repo --skip-exe --quiet`
   -> `fix12-agent53-f2-polarity: checked=16 passed=16 failed=0 skipped=19 -> PASS` rc=0.
4. Coin-flow order audit:
   `python tools\parity\fix12_agent6_coin_flow_order_audit.py --repo C:\dgps4-a57\repo --quiet`
   -> `PASS: 93/93 checks decoded_sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c`
   rc=0.
5. Bridge regression binary rebuilt from patched test:
   `dg_fix12_agent9_saved_progress_bridge_tests: all passed` (ctest #194 green after
   refresh; standalone run before refresh also all passed).
6. Reference-flow regeneration:
   `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root C:\dgps4-a57\repo --build-dir C:\dgps4-a57\work\a57_build_a25 --work-dir C:\dgps4-a57\work\a57_ref_flow_work --output C:\dgps4-a57\work\a57_ref_flow_trace.jsonl --evidence C:\dgps4-a57\repo\analysis\parity\p20_agent21_reference_flow_evidence.json --cxx C:\mingw64\bin\g++.exe`
   -> `reference_flow scenario=p20_agent21_full_playthrough records=818 bytes=146463 sha256=e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 runs=2 deterministic=true checks=63 passed` rc=0.
   Evidence diff contains only counts/hashes/ticks (no paths); unit check
   `test_evidence_json_is_small_deterministic_and_path_free` passes.
7. Scratch pin refresh + full rebuild + ctest (owner's single-refresh workflow validated):
   `fix12_pin_consistency_audit.py --refresh` on `wt_a25b` ->
   `verdict=PASS ... pins: 53 checked, 0 stale/missing`; refreshed 12 files (r15 trace,
   p20 trace/golden, gameplay/story/playthrough/ps4_app tests, CMakeLists, a47 scoring test
   and tool). `cmake --build ... -j 8` ok; `ctest --test-dir C:\dgps4-a57\work\a57_build_a25 --output-on-failure -j 4`
   -> `100% tests passed, 0 tests failed out of 205`, 18.13 s (`work/a57_ctest_a25_refreshed.txt`).
8. On the unrefreshed repo branch (expected, since refresh is deferred to owner final head):
   pin audit `verdict=FAIL`, `pins: 53 checked, 23 stale/missing` (includes the two newly
   registered a9/playthrough groups) — owner must run the single refresh on the final merged
   head; the refreshed-scratch result above proves the registry covers all 205 tests.
9. Audit drift evidence: a28 tool `passed=35 total=41` (6 drift FAILs listed in F6);
   a56 tool 5/6 (only missing exe); a53 `--exe` exits 2 because `C:\dgps4-cache` is absent
   on this RDP.
10. `git diff HEAD --check` rc=0; staged/unstaged diff scan for absolute paths/secrets: none.
    No original game binaries or media committed (only small JSON evidence).

## Handoff / Next steps

1. Owner a25 / integrator a20: take this branch's changed files (or the equivalent from
   `agent-47/help-fix12a @ fd10c118` / `agent-28/help-fix12a @ 01a33649`, which overlap) onto
   the final fix12a tree. The unique delta here is: restored a53 evidence/tool with
   return-value-shape support, extended `fix12_pin_consistency_audit.py` registry including
   a9/test_playthrough/reference-flow pins, and regenerated a21 reference-flow evidence.
2. Run **one** pin refresh with the extended registry on the final merged head, then rebuild
   and run full ctest (expected 205/205 based on the scratch proof on `5226584c`+fixes).
   If further trace-affecting commits (a30 PopCoinUI, a19 interleave, a52/a16, fix03) land
   after that, rerun `--refresh` and `run_reference_flow.py` once more on the final head.
3. Adapt `tools/gameplay/fix12a_agent28_abort_callback_audit.py` to the 7-arg / named-callback
   shape (agent-47 `fd10c118` already reports 45/45) so it stops reporting 35/41 on the
   current source; verify it on the final head.
4. Exe-dependent checks (`--exe` a53, a56 exe check, p07 exe vectors) are BLOCKED on
   agent-57 because `C:\dgps4-cache` is not provisioned on this RDP; peers with the exe
   (sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) must run them
   on the final head. Live original runtime capture / PS4 console verification remains
   BLOCKED (host/static evidence only).
