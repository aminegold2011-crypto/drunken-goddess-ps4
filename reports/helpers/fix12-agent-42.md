# fix12 — helper agent-42 round 3: independent verification of owner final tree `af2ddd78` + reviewed combined fix preview

## Summary

Round 3 helper verification of owner final head
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (`origin/agent-20/fix12`,
2027-01-01 11:18Z). On a fresh Windows RDP rebuild (MinGW g++ 15.2.0, CMake
4.5.0, Ninja, Python 3.12.10, Release) I independently reproduced the owner
baseline and audited it against the original shipping exe
(`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B) and cooked data.

Owner `af2ddd78` passes its own gate (fresh build 673/673 targets exit 0,
ctest 205/205, session tests 69/69, pin audit 40 checked / 0 stale, par03
boundary 171/171 + 7/7 defect probes, par03 independent exe audit 216/216,
p20 770 records / 768 body / 106429 B / `a079ce1b...` deterministic+golden,
agent-21 reference flow 63/63 `e11f4bbe...`), **but it still carries real
open defects** confirmed by independent evidence:

1. **F2** `IsFamOverkill` ignores the original player-busted `+0x120` gate:
   `evaluate_overkill`/`evaluate_victory_coin_reward` hardcode
   `byte_0x120 = 0` and `CheerState` evaluates overkill before
   `player_busted`. A BustBoth round paid 123 coins instead of 68.
2. **F6** `ResetProgressForNewGame` is called unconditionally before the
   recovered retry-state gate, resetting progress baseline on retry-restore
   branches that early-return in original `0x144e106f0`.
3. **F7** `RuntimeEngineStatus.gameplay_endings_recorded` leaked the
   lifetime save-service counter instead of a per-launch delta.
4. **a14** int32 ending token round-trip / persist-failure writeback
   truthfulness gap in `SearchRuntime`/`RuntimeEngine`.
5. **a28 audit/evidence** stale 44/45 (5-arg GameOver vs final 6-arg
   `on_done` callback routing at `main_game_session.cpp:3150`).
6. **a13 fix12b** corrected report + duplicate-`DG_TEST` guard were missing
   (only the old `40c8da8b` content; the raw `2d999c83` branch also has
   stale docs/pins and must not be taken wholesale).
7. **a8** `compile_story.py --check` exits 1 on this CRLF host due to a
   line-ending-sensitive schema pin; **a36** a9/a19 pins were unregistered
   in the pin audit.
8. **a23 lifecycle probe** does not compile against final headers (removed
   `initial_lp`/`enter_ending`, abstract `RecordingPresentation`) and its
   old assertions encode pre-a34 ordering.
9. **Stale docs**: `docs/parity_playthrough.md` trace composition still
   says 769/767/595 instead of 770/768/596; `reports/tasks/fix12.md`
   suggests wiring `growth_is_level_up_only` / `ShowGrowthScreen` in a way
   contradicted by the exe evidence (do **not** wire `ShowLevelUp`).

All nine were fixed on `agent-42/help-fix12` as reviewed cherry-picks and
small repair commits on top of `af2ddd78` (tree = owner final + fixes).
Fresh verification on the combined tree: build exit 0, **ctest 205/205**,
**session tests 71/71** (two new regressions included), **pin audit 64
checked / 0 stale** (pins unchanged: r15 598/153/`84d8b725fc947348`, seed
12345 `e8295db5d337a882`, p20 `a079ce1b...` 770/768/106429 B), par03
boundary 171/171 + 7/7, par03 exe 216/216, p20 golden/determinism,
agent-47 79/79, agent-9 10/10, agent-31 2-run deterministic PASS, agent-35
PASS, reference flow 63/63, lifecycle probe 61/61, overkill probe 23/23,
a49 retry audit 66/69 FAIL → 72/72 PASS, a28 audit 45/45, a16 audit 40/40,
a52 42/42, a53 36/36, F5 audit 154/154, p07 OVERALL PASS, parity unittests
407 OK (4 skipped), compile_story `--check` rc 0 with
`schema_eol_equivalent=true`.

No pins or goldens needed refreshing: none of the fixes change the pinned
r15/p20 traces (no pinned scenario pairs a busted player with Fam overkill
or exercises the affected retry/persist paths).

Residual blockers stay truthfully **BLOCKED/PENDING** (not claimed):
`B_RUNTIME_CAPTURE` (no live original/PS4 capture), `B_BP_BYTECODE`
(full K2 bytecode cross-check), `B_RETRY_OPTION_BYTES` (live per-result
bytes), **PS4 hardware 0/12** (no console run).

## Findings

### Verified baseline on `af2ddd78` (fresh detached worktree/build)

| check | command | result on `af2ddd78` |
| --- | --- | --- |
| build | `cmake -S repo -B work/build_a42_preview -G Ninja -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_BUILD_TYPE=Release && cmake --build ... -j 8` | exit 0 (673/673) |
| ctest | `ctest --test-dir work/build_a42_preview --output-on-failure -j 8` | 205/205 passed |
| session | `work/build_a42_preview/bin/dg_gameplay_session_tests.exe` | 69/69 passed |
| pin audit | `python tools/parity/fix12_pin_consistency_audit.py --repo-root . --build-dir ...` | PASS, 40 pins / 0 stale, 10 advisory legacy |
| par03 boundary | `python tools/parity/par03_boundary_audit.py --vectors analysis/parity/par03_boundary_vectors.json --harness .../dg_p16_agent5_scoring_conformance.exe --out ...` | 171/171 + 7/7, `BOUNDARY_PASS` |
| par03 exe | `python tools/parity/par03_independent_exe_audit.py --exe ... --candidate-root . --data-dir analysis/gameplay/extracted/data --out ...` | 216/216 PASS |
| p20 | `p20_trace_tool.py validate/check-golden`, `run_parity.py validate`, `p20_agent47` | PASS, 79/79, `a079ce1b...` 770/768/106429 |
| ref flow | `p20_agent21_reference_flow/run_reference_flow.py --build-dir ... --runs 2` | 63/63, `e11f4bbe...` |
| a28 (committed) | `python tools/gameplay/fix12a_agent28_abort_callback_audit.py --json ...` | **44/45 FAIL** (expects 5-arg GameOver) |
| compile_story | `python tools/assets/compile_story.py --check --json` | **rc=1** (LF/CRLF schema pin mismatch) |

### Defect evidence and fix verification on combined tree

| # | defect (original evidence) | fix on helper branch | before → after |
| --- | --- | --- | --- |
| F2 | Original `IsFamOverkill 0x144df26b0` does `cmp byte ptr [rdx+0x120], 0` at `0x144df273c` on the Player status; `CalcVictoryCoinReward 0x144ded2b0` calls it at `0x144ded350` and skips the `+5*excess` term when false; drink apply sets `[rsi+0x120]=1` on bust (`0x144daa389..a3a2`). Port `scoring.cpp:1887,2152` hardcoded `byte_0x120=0`; `CheerState` evaluated overkill at `main_game_session.cpp:2203` before `player_busted` at `:2242`. | `dbee4c6f` (cherry-pick of a16 `1a51af47` via a2 `d7139bf0`): `VictoryCoinInput::player_busted`, `evaluate_overkill(..., bool player_busted)`, Cheer computes busted first and publishes `last_player_busted`, bridge/router/RuntimeEngine/scoring_ui threading, tests, `fix12a_agent16_overkill_busted_audit.py`. | BustBoth (player 17/14, Fam 17/6, excess 11, score 34): coins **123 → 68** (base 2*34, no +5*11); BustBartender control 91 unchanged; overkill probe **23/23 PASS**; a16 exe audit **40/40 PASS** |
| F6 | Original `ResetProgressForNewGame 0x144e106f0` early-returns for Blocked / PendingToken1b0 / ConsumedContinue / RestoredLastBattle before `0x144e10ca9`; ClearedToNewGame only rebuilds; Challenge (`0x144e0e970`) stores save+0x1b8=1 (`0x144e0ea8a`); `0x144e1075a` is subsystem+0x1b8, not save+0x1b8. Port called reset unconditionally before retry-state transition. | `77025ad7` (a49 `33532a05` via a2 `dad6dbbf`): `apply_retry_save_state`, gate `rebuild_progress`, `mark_fam_won` after Challenge; regression test; added `tools/parity/fix12_agent49_retry_branch_progress_audit.py` from `33532a05`. | audit on `af2ddd78` **66/69 FAIL** (3 source checks) → **72/72 PASS**; `fix12_agent49_retry_branches_preserve_progress_baseline` OK |
| F7 | `RuntimeSaveService` lives on the shared router for the engine session, so `new_endings_recorded()` is a lifetime counter; status must be per-launch delta consistent with other `gameplay_*` fields. | `8fd434dd` (a2 `bf01ef18`): snapshot before routing this launch's script events; regression test. | `dg_ps4_runtime_engine_tests` PASS (`second/third launch gameplay_endings_recorded=0`) |
| a14 | Ending token int32 round-trip and persist-failure writeback truthfulness. | `b79d7e38` (a14 `5c0b84ec`): `search_runtime.cpp` int32 token round-trip, `runtime_engine.cpp` truthful writeback, 67-line regression test, a52 audit updated. | `dg_fix12_agent9_saved_progress_bridge_tests` all passed; a52 audit 42/42 PASS |
| a28 | Committed audit/evidence stale (5-arg `CS_Battle_GameOver` vs final 6-arg `on_failed=on_done` at line 3150). | `963c522d` (a33 `433895ca`) accepts both 5- and 6-arg forms; `840d44d4` regenerates committed `reports/evidence/fix12a/agent-25/a28_abort_audit.{json,txt}`. | 44/45 FAIL → **45/45 PASS** (GameOver line 3150 `complete=on_done aborted=on_done failed=on_done`) |
| a13 fix12b | Corrected `reports/tasks/fix12b.md` (do-not-wire ShowLevelUp into `growth_is_level_up_only`, pre-existing residuals) and `tools/gameplay/check_duplicate_dg_tests.py` absent on `af2ddd78`; `2d999c83` wholesale would regress docs/pins (597/`d4693f73`). | `0dd06c5c` (content of `2d999c83` resolved onto `af2ddd78` for `reports/tasks/fix12b.md` + duplicate guard only; stale docs/pin rows excluded). | duplicate guard **PASS**: 143 files / 462 tests / 0 duplicates |
| a8/a36 | `compile_story.py --check` rc=1 on CRLF host; a9/a19 pins not registered in audit. | `77e9c99f`: a8 `4dbe1b6f` `schema_eol_equivalent` fix + `tests/assets/test_compile_story_eol_check.py` + docs, and a36 `cfd882e7` pin-audit registration diff. | compile_story `--check` **rc 1 → 0** (`schema_eol_equivalent=true`, 126 scripts, 0 mismatches; EOL test 4/4 OK); pin audit **40 → 64 checked, 0 stale** |
| a23 probe | Probe fails compile on final headers; old assertions assert pre-a34 ordering (55/61). | `cf3822d9`: adopt a45 `98503b0c` repaired probe (compile shims for final API + final ordering assertions + README). | **61/61 PASS** on combined tree |
| docs | `docs/parity_playthrough.md` composition 769/767/595 (actual 770/768/596); `fix12.md` growth wording implied wiring `growth_is_level_up_only`. | `ae9ef177`: fix composition to 770/768/596; clarify `ShowGrowthScreen`/`ShowGrowthScreenLeftOnly` host effect vs do-not-wire ShowLevelUp in `fix12.md` lines 94/209. | matches trace (`event` 596, body 768, records 770); no misleading wiring advice |

### Notes / non-blocking observations

- Advisory legacy literals remain 10 in historical narrative/fixtures (same
  list as owner report: `docs/parity_playthrough.md:26` historical a18 pin
  `571eb369...`, `test_fix12_agent20_r23_bridge.cpp:320,328`, pin-audit
  self-tests and tool history table). They are not current pins; left
  untouched to avoid rewriting history.
- Broader `python -m unittest discover -s tests/assets` ran 243 tests with 8
  **pre-existing, unrelated** failures (`test_check_asset_pipeline` BOM in
  `analysis/parity/p89_live_capture_a34/run_config.json`;
  `test_compile_config_data` / `test_compile_ui_layouts` committed-output
  mismatches) and 17 skips; evidence `assets_unittests.txt`. This branch's
  touched asset tooling is covered by `compile_story.py --check` (rc 0) and
  `test_compile_story_eol_check.py` (4/4 OK).
- Environment note (same as owner build): CMake configure reports FFmpeg
  development headers missing, so the `dg_video` FFmpeg software decode hook
  is not compiled; this is pre-existing and does not affect the host tests
  above.
- Round 2 helper report/evidence remain in history at `81db44d7`; this
  round-3 report supersedes it on `agent-42/help-fix12`.

## Changes

Commits on `agent-42/help-fix12` (on top of `af2ddd78`; tree = owner final
+ fixes):

| commit | source | content |
| --- | --- | --- |
| `bc4cffc4` | a42 | merge owner final tree `af2ddd78` into helper branch (tree = `af2ddd78`) |
| `dbee4c6f` | a16 `1a51af47` / a2 `d7139bf0` | F2 player-busted `+0x120` gate + propagation + tests + audit tool |
| `77025ad7` | a49 `33532a05` / a2 `dad6dbbf` | F6 `ResetProgressForNewGame` retry-branch gating + regression test |
| `8fd434dd` | a2 `bf01ef18` | F7 per-launch `gameplay_endings_recorded` delta + test |
| `b79d7e38` | a14 `5c0b84ec` | int32 ending token round-trip + persist-failure truthfulness + tests/a52 audit |
| `0dd06c5c` | a13 `2d999c83` (partial) | corrected `fix12b.md` + `check_duplicate_dg_tests.py` |
| `963c522d` | a33 `433895ca` | a28 audit accepts final 6-arg GameOver routing |
| `840d44d4` | a42 | regenerate stale a28 evidence on final tree (45/45) |
| `77e9c99f` | a8 `4dbe1b6f` + a36 `cfd882e7` (pins slice) | compile_story EOL fix + test + docs; register a9/a19 pins in pin audit |
| `cf3822d9` | a45 `98503b0c` | adopt repaired a23 lifecycle probe (final API shims + final ordering assertions) |
| `ae9ef177` | a42 | refresh p20 trace composition in docs; add a49 retry-branch audit tool + README row; clarify fix12.md growth wording |
| (final commit) | a42 | round-3 evidence `reports/evidence/fix12/agent-42/round3/**` (46 files, ~226 KB) and this report |

Changed source/test/tool paths vs `af2ddd78` (35 files):
`src/gameplay/{main_game_session.cpp,main_game_session.h,scoring.cpp,scoring.h,saved_progress_bridge.h,search_runtime.cpp}`,
`src/event_runtime/{src/condition_providers.cpp,src/event_router.cpp,include/dg/event_runtime/{condition_providers.hpp,event_router.hpp}}`,
`src/ps4_app/runtime_engine.cpp`,
`src/scoring_ui/{scoring_ui.cpp,scoring_ui.h}`,
tests (`test_main_game_session_results.cpp`, `test_scoring.cpp`,
`test_event_router.cpp`, `test_scoring_ui.cpp`,
`test_runtime_engine.cpp`, `test_fix12_agent9_saved_progress_bridge.cpp`,
`test_compile_story_eol_check.py`),
tools (`tools/assets/compile_story.py`,
`tools/gameplay/{check_duplicate_dg_tests.py,fix12a_agent16_overkill_busted_audit.py,fix12a_agent28_abort_callback_audit.py,fix12_lifecycle_probe/*}`,
`tools/parity/{fix12_pin_consistency_audit.py,fix12a_agent52_polarity_bridge_audit.py,fix12_agent49_retry_branch_progress_audit.py,README.md}`),
docs/reports (`docs/parity_playthrough.md`, `docs/gameplay/story_bundle.md`,
`reports/tasks/fix12.md`, `reports/tasks/fix12b.md`,
`reports/evidence/fix12a/agent-25/a28_abort_audit.{json,txt}`,
`reports/evidence/fix12/agent-42/round3/**`).

No original binaries, media, or raw game data were added.

## Verification

All commands were run from `C:\dgps4-a42\repo` (branch
`agent-42/help-fix12`) against the fresh Release build in
`C:\dgps4-a42\work\build_a42_preview` (built after the final C++ commit; only
tools/docs/evidence changed afterwards). Full outputs are in
`reports/evidence/fix12/agent-42/round3/` (`verification_summary.json` is the
machine-readable index).

```powershell
cmake -S C:\dgps4-a42\repo -B C:\dgps4-a42\work\build_a42_preview -G Ninja `
      -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DCMAKE_BUILD_TYPE=Release
cmake --build C:\dgps4-a42\work\build_a42_preview -j 8
# configure exit 0; build exit 0; 673/673 targets; 0 errors

ctest --test-dir C:\dgps4-a42\work\build_a42_preview --output-on-failure -j 8
# 100% tests passed, 0 tests failed out of 205 (20.55 s)

C:\dgps4-a42\work\build_a42_preview\bin\dg_gameplay_session_tests.exe
# Summary: 71/71 tests passed, 0 failed checks
#   includes fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player,
#            fix12_agent49_retry_branches_preserve_progress_baseline

python tools\parity\fix12_pin_consistency_audit.py --repo-root . `
  --build-dir C:\dgps4-a42\work\build_a42_preview --json-out ...\pin_audit.json
# verdict=PASS; r15 full_round(20261229) 598/153/84d8b725fc947348;
# r15 full_round(12345) 598/153/e8295db5d337a882;
# p20 770 records/768 body/106429 B/a079ce1b... deterministic=True;
# artifacts r15/p20 trace/golden OK; pins: 64 checked, 0 stale/missing;
# advisory legacy literals outside refreshed files: 10

python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json `
  --harness C:\dgps4-a42\work\build_a42_preview\bin\dg_p16_agent5_scoring_conformance.exe --out ...
# vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS

python tools\parity\par03_independent_exe_audit.py --exe <original exe> `
  --candidate-root . --data-dir analysis\gameplay\extracted\data --out ...
# checks=216 passed=216 failed=0 verdict=PASS

python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl `
  --golden analysis\parity\p20_trace_golden.json
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_build_av_cue_table.py --check
# PASS a079ce1b... 770/106429; golden PASS; VALID; 79/79 PASS; OK 5c38fa85... 25213 B

python tools\parity\p20_agent31_acceptance.py run --runner-cmd '["C:\\dgps4-a42\\work\\build_a42_preview\\bin\\dg_playthrough.exe","--repo-root","{repo}","--out","{out}","--trace","{out}\\trace.jsonl","--summary","{out}\\summary.json"]' --runs 2
# PASS (p20 acceptance run, 2 runs); identical=True; a079ce1b... 106429 B

python tools\qa\p20_agent35_acceptance_audit.py --repo-root . `
  --binary C:\dgps4-a42\work\build_a42_preview\bin\dg_playthrough.exe --work-dir ... --out ...
# verdict=PASS trace_sha256=a079ce1b... 770 records (8 documented gaps unchanged)

python tools\parity\p20_agent9_host_integration_check.py --repo . `
  --playthrough-exe ...\dg_playthrough.exe --boot-harness-exe ...\dg_boot_harness_cli.exe `
  --work-dir ... --out ... --build-dir ...
# PASS checks=10 failed=[] skipped=[] gaps=[] a079ce1b... records=770

python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . `
  --build-dir C:\dgps4-a42\work\build_a42_preview --work-dir ... --output ... --evidence ... --runs 2 --quiet
# exit 0; oracle_all_passed=True checks=63; bar_round 598/153/84d8b725fc947348/15 states;
# trace sha256 e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219 (146463 B)

python -m unittest discover -s tests/parity -p "test_*.py"
# Ran 407 tests in 122.520s OK (skipped=4)

powershell -NoProfile -ExecutionPolicy Bypass -File tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 `
  -BuildDir C:\dgps4-a42\work\build_a42_preview -CandidateRoot . -OutJson ...\lifecycle_probe.json
# exit 0; summary checks=61 passed=61 failed=0

# overkill probe (a21 source, compiled with this build's test includes/libs):
# overkill_player_busted_probe: 23/23 PASS, 0 FAIL
#   BustBoth player=17/14 fam=17/6 excess=0 score=34 coins=68 coin=5->73
#   BustBartender control coins=91; evaluate_overkill(20,10) safe true/busted false

python tools\gameplay\fix12a_agent16_overkill_busted_audit.py --exe <exe> --repo . --json
# checks 40 passed 40 failed 0

python tools\parity\fix12_agent49_retry_branch_progress_audit.py --repo-root .
# 72/72 checks passed VERDICT PASS  (same tool on af2ddd78 worktree: 66/69 FAIL, 3 source checks)

python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...
# exit 0; 45/45 (line 3150 GameOverState args=6 complete=on_done aborted=on_done failed=on_done)

python tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --original-root C:\dgps4-cache\original
# checked=42 passed=42 failed=0 PASS
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --exe <exe>
# checked=36 passed=36 failed=0 PASS
python tools\gameplay\fix12_f5_evidence_audit.py --repo-root .
# TOTAL 154/154 passed, 0 failed VERDICT PASS
python tools\gameplay\p07_validate.py --exe <exe>
# vectors 476/476, constants 111/111, exe 88/88 + 14/14, OVERALL PASS
python tools\parity\fix12_script_command_spec.py --repo . --exe <exe>
# 81 script checks + 7 exe checks PASS
python tools\parity\fix12_condition_default_probe.py --repo . --exe <exe>
# 11/11 offline + 7/7 exe checks PASS
python tools\assets\compile_story.py --check --json
# rc 0: ok=true scripts=126 schema_eol_equivalent=true mismatches=[] (rc=1 on af2ddd78)
python tests\assets\test_compile_story_eol_check.py
# Ran 4 tests OK
python tools\gameplay\check_duplicate_dg_tests.py --repo-root .
# files_scanned=143 total_tests=462 distinct_names=462 duplicates=0 RESULT PASS
```

Targeted test binaries (all exit 0):
`dg_ps4_runtime_engine_tests` PASS (F7 delta),
`dg_fix12_agent9_saved_progress_bridge_tests` all passed (a14),
`dg_event_runtime_tests` 98/98, `dg_scoring_tests` 19/19 (includes
`fix12a_agent16_is_fam_overkill_excludes_busted_player`),
`dg_scoring_ui_tests` 11/11.

## Handoff / Next steps

- **Owner a20:** merge `agent-42/help-fix12` into `agent-20/fix12` (or
  cherry-pick the range `bc4cffc4..<head>` listed above; `bc4cffc4` is the
  merge of `af2ddd78` itself, so cherry-picking the listed fix commits in
  order is equivalent). No pin/docs refresh should be needed — the pin
  audit on the combined tree is PASS with 64 pins / 0 stale and unchanged
  trace hashes; re-run `fix12_pin_consistency_audit.py` after merging to
  confirm.
- **Commit to prefer:** all nine fixes are independent and minimal; the
  only cross-cutting files are `main_game_session.cpp/h` (F2 + F6 + a14
  touch different regions and merged cleanly on top of `af2ddd78`), so a
  direct merge of this branch is safest.
- **Truthful residuals (do not close without hardware/capture):**
  `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, and PS4
  hardware 0/12 remain BLOCKED/PENDING. Continuing optional items:
  `ShowGrowthScreen`/`ShowGrowthScreenLeftOnly` host widget effects (do
  **not** wire `ShowLevelUp` into `growth_is_level_up_only`), optional a17
  Ending_02 `CS_EVENT_100_00`, Ending `Delay(5.0)`/`WaitNext` durations,
  `B_SHOW_GROWTH_LEFT` slot-84 thunk, and live per-result retry bytes.
- **Board closure:** owner `validate fix12 --agent 20` / `done fix12
  --agent 20` after merging; this helper has pushed the branch and
  recorded `helper-done fix12 --agent 42`.
