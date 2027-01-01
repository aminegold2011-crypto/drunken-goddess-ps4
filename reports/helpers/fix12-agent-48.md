# fix12 — agent-48 helper: independent verification of owner final `af2ddd78`

## Summary

HELPER work for board task `fix12` (owner agent-20, final head
`origin/agent-20/fix12` = `af2ddd78458ae5eb3d7feb75f4518c10e05eeb44`, parent/source
tree commit `5cb71c2865af00360b3314452c4946ae9f127a7a`, git tree
`ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8`). I verified the owner tree from
scratch in detached worktree `C:\dgps4-a48\work\wt_a48_fix12` with a fresh
Release build in `C:\dgps4-a48\work\build_a48_fix12`, and compared behavior
against the original shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B). Tool versions: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26,
`C:/mingw64/bin/g++.exe`, `C:/ProgramData/chocolatey/bin/ninja.exe`, CMake.

**Host verification result: the build and owner-claimed regression/parity gates
are green on `af2ddd78`.** Fresh 673-target build exit 0 ("ninja: no work to
do"), ctest 205/205, `dg_gameplay_session_tests` 69/69, pin audit PASS (40
pins/0 stale, 3 artifacts OK, r15 598/153/`84d8b725fc947348` + seed12345
`e8295db5d337a882`, p20 770/768/106429/`a079ce1b...`), fresh p20 runs x2
byte-identical, reference flow 818/146463/`e11f4bbe...` with 63/63 oracle
checks, par03 boundary 171/171 + 7/7 defect probes, par03 exe audit 216/216,
p07 OVERALL PASS (476/476 vectors), parity unittest 407 OK (skipped=4).

**However `af2ddd78` is NOT ready to be accepted as final: three confirmed
original-vs-port behavioral mismatches and two integration/documentation defects
remain in the tree.** Each behavior mismatch was reproduced at runtime with a
regression test compiled against the unmodified, freshly built owner
libraries, and the corresponding helper fix commits are NOT ancestors of
`af2ddd78`:

1. **IsFamOverkill player-busted gate missing (a16, `1a51af47`, ancestor rc=1).**
   `src/gameplay/scoring.cpp:1887` and `:2152` hardcode
   `status_obj["byte_0x120"] = 0`; `src/gameplay/main_game_session.cpp:2203`
   evaluates overkill before computing `player_busted` at `:2242`. Original
   `IsFamOverkill 0x144df26b0` returns false when `playerStatus.byte[+0x120] != 0`
   (`0x144df273c cmp byte ptr [rdx + 0x120], 0`; `0x144df2763 test dl, dl`;
   `0x144df2765 jne 0x144df2779`) and `CalcVictoryCoinReward 0x144ded2b0` calls
   it at `0x144ded350` before adding `Rule.OverkillCoinPerAlcohol(+0xf0) *
   GetExcessAlcohol` (`0x144ded367`, `0x144ded378`, `0x144ded393`,
   `0x144ded397`). Runtime probe on the owner build (a16's BustBoth test):
   **69/70 tests, 7 failed checks**; overkill still true with `excess=10`, coin
   `112` instead of `62` (`base=112 coins=112` not `base=62 coins=62`).
2. **WB_GameOver "On Retry" unconditionally calls
   `reset_progress_for_new_game()` (a49, `33532a05`, ancestor rc=1).**
   `src/gameplay/main_game_session.cpp:2968` resets progress before applying the
   recovered retry-save transition (`:2971-2991`). Original
   `ResetProgressForNewGame 0x144e106f0` early-returns without rebuilding on
   Blocked (`+0x418`/`+0x419`), PendingToken1b0 (`+0x1b0`), ConsumedContinue
   (`+0x1b6`) and RestoredLastBattle (`+0x1b4`); only ClearedToNewGame reaches
   the rebuild at `0x144e10ca9`/`DeleteOldSave 0x144e11540`, and the Challenge
   tail `0x144e0e970` rebuilds and sets `save+0x1b8=1` (`0x144e0ea8a`).
   Runtime probe on the owner build (a49's retry-branches test): **69/70 tests,
   22 failed checks** (`reset_count` 1 vs 0, `get_lp` 0 vs 5, `fam_won` false,
   `run_alcohol_consumed` 0 vs 4 on restore/blocked branches). Independent a49
   audit on owner: **66/69 checks**, all 66 exe checks pass, the 3 failures are
   the missing source gating (`source.apply_helper_present`,
   `source.rebuild_gate_found`, `source.header_comment_corrected`).
3. **`gameplay_endings_recorded` reports the lifetime counter, not a per-launch
   delta (a2, `f512a599`, ancestor rc=1).** `src/ps4_app/runtime_engine.cpp:851-856`
   reads `runtime_save->new_endings_recorded()` directly from the EventRouter's
   long-lived `RuntimeSaveService` (`runtime_engine.cpp:446`;
   `event_router.hpp:285`, `event_router.cpp:635`). Runtime probe on the owner
   build (a2's launch2/launch3 regression test): **FAIL at
   `test_runtime_engine.cpp:371`**, `third launch gameplay_endings_recorded=1`
   (expected 0; observed `second launch=1`, `third launch=1` on this run). The
   original `AchieveEnding 0x144e051a0` scans the profile ids and dedups
   (`0x144e0521a cmp eax,[rdx+0x38]`, `0x144e05226 cmp qword [rax+rcx*8], r8`),
   confirming a repeat launch must not re-add/re-report a stored ending.
4. **a28 abort audit is stale and now fails on the final tree.** Fresh
   `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...`
   returns **rc=1, 44/45**, failing `gameover_callbacks_shared_completion`
   because the tool expects a 5-argument `ctx.run_script` for `CS_Battle_GameOver`
   while `src/gameplay/main_game_session.cpp:3095` now has the a21 F5 6-arg call
   (`complete=on_done aborted=on_done failed=on_done`). The committed
   `reports/evidence/fix12a/agent-25/a28_abort_audit.json` still claims 45/45
   and `gameover_call_found` at stale line `[2825]` (actual line 3095). The tool
   and evidence need updating (6-arg shared completion check), not a source
   revert.
5. **fix12b final head `2d999c83` was not merged and docs are stale.**
   `2d999c83` is NOT an ancestor (rc=1); only `40c8da8b` is. Missing from
   `af2ddd78`: `tools/gameplay/check_duplicate_dg_tests.py` (verified absent)
   and a13's corrected `reports/tasks/fix12b.md` (the owner's copy still calls
   `growth_is_level_up_only` a wiring gap). The source duplicate itself is
   already gone: my independent scan of `tests/**/*.cpp` found 143 files,
   459 `DG_TEST` definitions, 459 unique, 0 duplicates, and the full build/ctest
   compiled and linked cleanly. Separately, `docs/parity_playthrough.md:32,38`
   still says `769 records = header + 767 body` and `event | 595`; the fresh
   trace is 770 records / 106429 B / sha256 `a079ce1b...` with 1 header + 769
   non-header records (summary `body_records=768`) and **596** `event` records
   (lines 150/163/206 of the doc already carry the correct 770/768/106429 values,
   so the doc contradicts itself).

**BLOCKED (no console/hardware/live-original capture available on this host):**
original live runtime capture (`B_RUNTIME_CAPTURE`), `B_RETRY_OPTION_BYTES`,
`B_SHOW_GROWTH_LEFT`, `B_BP_BYTECODE` runtime cross-checks, and PS4 hardware
run (0/12). All statements above are host-only plus static original-exe
evidence; no PS4 PASS is claimed.

Full evidence (61 files) is in `reports/evidence/fix12/agent-48/` on branch
`agent-48/help-fix12`.

## Findings

### Verified green on owner tree `af2ddd78` (fresh build `work\build_a48_fix12`)

| Area | Command | Observed result | Evidence |
| --- | --- | --- | --- |
| Fresh Release/Ninja build | `ninja -C work\build_a48_fix12 -j 4` | 673-target build completed; final check `ninja: no work to do.` rc=0, 124 exes linked, 0 compile errors (initial wrapper hit a 900 s client timeout at 501/673; detached resume finished remaining 172) | `build_final_check.log` |
| Full ctest | `ctest --test-dir work\build_a48_fix12 --output-on-failure -j 4` | **205/205 passed (100%)**, 0 failed, 30.22 s | `ctest.txt` |
| Gameplay session | `work\build_a48_fix12\bin\dg_gameplay_session_tests.exe` | **69/69 tests passed, 0 failed checks** | `session_tests.txt` |
| Pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build_a48_fix12 --json-out ...` | **verdict=PASS**, 40 pins checked, 0 stale/missing; 3 artifacts OK; r15 `entries=598 ticks=153 hash=84d8b725fc947348 bytes=37580 sha256=4417b1ab...`; seed12345 `hash=e8295db5d337a882 sha256=d59f5e2c...`; p20 `records=770 body=768 bytes=106429 sha256=a079ce1b... final_tick=2795 deterministic=True` | `pin_audit_verify.txt/.json` |
| p20 fresh runs x2 | `dg_playthrough.exe --repo-root . --out ... --trace ... --summary ...` twice | both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`; `fc /b` no differences | `p20_run1/2.stdout.txt`, `p20_fc_binary.txt` |
| p20 trace tools | `p20_trace_tool.py validate`, `check-golden`, `determinism` (3 runs); `run_parity.py validate`; `p20_build_av_cue_table.py --check`; `p20_agent47_scoring_flow_audit.py` | validate PASS 770/106429/a079ce1b; golden PASS; determinism PASS runs=3 identical=true; run_parity VALID 12 screens; AV table OK `5c38fa85...` 25213 B; a47 **79/79 PASS** | `p20_*`, `p20_agent47_scoring_flow_audit.txt` |
| Reference flow | `python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir work\build_a48_fix12 --output ... --evidence ... --runs 2` | 818 records, 146463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, `runs=2 deterministic=true`, **checks=63 passed** | `reference_flow.txt`, `ref_flow_evidence.json` |
| par03 boundary | `par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness work\build_a48_fix12\bin\dg_p16_agent5_scoring_conformance.exe` | **171/171 boundary, 178 checks, 7/7 defect probes fixed, open=0, BOUNDARY_PASS** (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1) | `par03_boundary_audit.txt` |
| par03 exe audit | `par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data` | **checks=216 passed=216 failed=0 verdict=PASS** (incl. cooked_data 93/93, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10) | `par03_independent_exe_audit.txt` |
| p07 scoring validation | `python tools\gameplay\p07_validate.py --exe <orig>` | **OVERALL PASS**: data 5/5, vectors 476/476 (30 units), dossier 30/30 (18 resolved/12 partial/0 blocked), constants 111/111, exe sha/size + image_base + fingerprints 88/88 + data_checks 14/14 | `p07_validate.txt` |
| Parity Python suite | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 407 tests, OK (skipped=4)**, rc=0 | `unittest_parity_407.txt` |
| F1/F2 static tools | a53 polarity (`--exe`), a57 overkill branch + exe audit, a6 coin-flow order, a52 polarity bridge, a56 restart, a19 result-command audit, script_command_spec, condition_default_probe, a49 ending fade/dedup exe | a53 **36/36**; a57 branch **17/17**, exe **8/8**; a6 **93/93** (`decoded_sha256=4033434e...`); a52 **42/42**; a56 **26/26**; a19 **7 checks/0 mismatches** (trace hash `84d8b725fc947348`); script spec **81 script + 7 exe** (anchors 23/23, classes 57/57); condition probe **11 offline + 7 exe**; fade/dedup **22/22** | `a53_*`, `a57_*`, `a6_*`, `a52_*`, `a56_*`, `a19_*`, `script_command_spec.txt`, `condition_default_probe.txt`, `a49_ending_fade_dedup_exe.txt` |
| F5 / save-load audits | `fix12_f5_evidence_audit.py --repo-root .`, `fix12_agent9_save_load_f2_f7_audit.py --build-dir ...` | F5 **154/154 PASS**; a9 **pass=1 checks=26/26 skipped=0 errors=0** | `f5_evidence_audit.txt`, `a9_save_load_audit.txt` |

### Confirmed OPEN mismatches vs original (reproduced on `af2ddd78`)

| # | Defect | Source lines on owner final | Original exe evidence | Runtime probe on freshly built owner libs | Fix commit / ancestry |
| --- | --- | --- | --- | --- | --- |
| 1 | IsFamOverkill ignores player busted `+0x120`; overkill bonus over-awarded on BustBoth | `scoring.cpp:1887`, `:2152` hardcode `byte_0x120=0`; `main_game_session.cpp:2203` calls `evaluate_overkill` before `player_busted` at `:2242`; `VictoryCoinInput` has no `player_busted` | IsFamOverkill `0x144df26b0`: `0x144df273c cmp byte ptr [rdx+0x120],0`; `0x144df2763 test dl,dl`; `0x144df2765 jne 0x144df2779` (false). CalcVictoryCoinReward `0x144ded2b0`: call `0x144df26b0` @`0x144ded350`; `0x144ded357 je 0x144ded3a1` skips overkill; `GetExcessAlcohol 0x144daa4d0` @`0x144ded367`; `+0xf0 * excess` added @`0x144ded378/393/397` | `dg_session_a16.exe`: **69/70 tests, 7 failed checks**; `ctx.overkill_excess == 0` got 10 vs 0; trace lacks `overkill=false`; `victory_coin` expected `base=62 coins=62` but got base 112/coin 112; `last_coin_delta` 112 vs 62 | `1a51af47` (a16) NOT ancestor (rc=1). Audit tool on owner: **26/40, 14 failed** |
| 2 | Retry resets progress unconditionally on early-return retry branches | `main_game_session.cpp:2968` `ctx.progress->reset_progress_for_new_game();` before retry state projection `:2971-2991` | `ResetProgressForNewGame 0x144e106f0`: Challenge check `0x144e10711 cmp byte [rdi+0x3f0],1` + `0x144e10727 jmp 0x144e0e970`; Blocked `0x144e1072c cmp [rdi+0x418],sil` / `0x144e10739 cmp [rdi+0x419],sil` -> `0x144e1152d`; PendingToken1b0 `0x144e10746 mov edx,[rdi+0x1b0]`; early returns before rebuild `0x144e10ca9`/`DeleteOldSave 0x144e11540`; Challenge tail sets `save+0x1b8=1` @`0x144e0ea8a` (`mov byte ptr [rax+0x1b8], cl`) | `dg_session_a49.exe`: **69/70 tests, 22 failed checks** on RestoredLastBattle / ConsumedContinue / PendingToken1b0 / Blocked / Challenge-guard cases (`reset_count` 1 vs 0, `get_lp` 0 vs 5, `fam_won` false, `run_alcohol_consumed` 0 vs 4) | `33532a05` (a49) NOT ancestor (rc=1). Audit tool: **66/69**, all 69 exe checks pass, 3 source failures |
| 3 | `gameplay_endings_recorded` is cumulative lifetime count instead of per-launch delta | `runtime_engine.cpp:851-856` reads `runtime_save->new_endings_recorded()` directly; shared EventRouter created at `:446`; lifetime counter `event_router.hpp:285`/`event_router.cpp:635` | `AchieveEnding 0x144e051a0`: profile scan/compare at `0x144e0521a cmp eax,[rdx+0x38]`, `0x144e05226 cmp qword [rax+rcx*8], r8` (dedup ids already in profile) | `dg_runtime_engine_a2reg.exe`: **FAIL line 371**, `third launch gameplay_endings_recorded=1`, expected 0 (also second launch=1) | `f512a599` (a2) NOT ancestor (rc=1) |

### Integration / evidence hygiene issues

| # | Issue | Evidence |
| --- | --- | --- |
| 4 | `fix12a_agent28_abort_callback_audit.py` fails on final tree (44/45): expects 5-arg `CS_Battle_GameOver` run_script; source line 3095 is now a21 F5 6-arg with `failed=on_done`. Committed evidence still says 45/45 with stale line `[2825]` | `a28_abort_audit_af2ddd78.txt`, `a28_abort_audit_fresh_on_af2ddd78.json`, `a28_committed_vs_fresh.txt` |
| 5 | fix12b final head `2d999c83` not merged (only `40c8da8b`): `tools/gameplay/check_duplicate_dg_tests.py` absent, `reports/tasks/fix12b.md` lacks post-delivery correction (`growth_is_level_up_only` still called a wiring gap). Source duplicate itself is already fixed (my scan: 143 files, 459 tests, 0 duplicates) | `ancestry_checks.txt`, `fix12b_head_2d999c83_not_merged_diffstat.txt`, `fix12b_head_dup_guard_missing.diff`, `duplicate_dg_test_scan_selfcheck.txt` |
| 6 | `docs/parity_playthrough.md:32,38` stale composition (`769` records = header + `767` body; `event 595`) vs fresh trace 770 records / 106429 B / sha `a079ce1b...`, 596 event records, 1 header + 769 non-header records (summary `body_records=768`). Lines 150/163/206 already say 770/768/106429 | `p20_composition_actual.txt`, `docs_parity_playthrough_stale_lines.txt` |

### Blocked / not verified

- No PS4 console hardware run (`0/12`): host-only verification; no console PASS claimed.
- No live original-runtime capture: `B_RUNTIME_CAPTURE`, `B_RETRY_OPTION_BYTES`,
  `B_SHOW_GROWTH_LEFT`, `B_BP_BYTECODE` runtime cross-checks remain BLOCKED.
  Original-exe checks above are static PE/disassembly/decoded-data evidence.
- `pytest` is not installed; parity Python suite ran under `unittest`
  (407 tests, OK, skipped=4).
- `origin/agent-48/help-fix12` previously pointed at old LP-residual work
  `ab00b798` (already cherry-picked into fix12c as `04cb1fcf`), which is not an
  ancestor of owner final `af2ddd78`. To avoid any force-push I merged
  `af2ddd78` into that branch; the merge commit `0b4b2213` has parents
  `ab00b798` + `af2ddd78` and tree `ea4d2abf...` **byte-identical to owner
  tree**, then added report/evidence. No main push and no force-push.

## Changes

- No owner source/test/tool files were modified by this helper. The verification
  worktree stayed at the exact owner tree (merge tree equals `af2ddd78` tree).
- Added this report `reports/helpers/fix12-agent-48.md`.
- Added 61 evidence files under `reports/evidence/fix12/agent-48/` (small text/
  JSON outputs, original-exe disassembly dumps, commit patches/stat, runtime
  probe outputs and audit results).
- Delivery branch `agent-48/help-fix12`:
  - `0b4b2213` merge owner final `af2ddd78` into prior helper branch base
    `ab00b798` (tree identical to owner final);
  - report/evidence commit on top (fast-forward push, no force-push).
- Independent runtime probes used copies of owner test files with the a16/a49/a2
  regression tests appended (kept outside git in `work\a48_probe\`); they link
  the unmodified owner libraries from `work\build_a48_fix12`. Probe outputs are
  included in evidence; exact failing lines are cited above.

## Verification

Environment and commands (all run on Windows RDP `a48`, worktree
`C:\dgps4-a48\work\wt_a48_fix12`, build `C:\dgps4-a48\work\build_a48_fix12`):

```powershell
# Tree / ancestry
git show -s --format="%H %P %T" af2ddd78
# af2ddd78458ae5eb3d7feb75f4518c10e05eeb44 5cb71c2865af00360b3314452c4946ae9f127a7a ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8
# is-ancestor checks: 5cb71c28/91579662/04cb1fcf/40c8da8b rc=0; 2d999c83/1a51af47/33532a05/f512a599 rc=1

# Build / tests
ninja -C work\build_a48_fix12 -j 4          # final: ninja: no work to do. rc=0
ctest --test-dir work\build_a48_fix12 --output-on-failure -j 4   # 205/205 passed
work\build_a48_fix12\bin\dg_gameplay_session_tests.exe           # 69/69
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build_a48_fix12 --json-out ...
python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness ...\bin\dg_p16_agent5_scoring_conformance.exe
python tools\parity\par03_independent_exe_audit.py --exe <orig> --candidate-root . --data-dir analysis\gameplay\extracted\data
python tools\gameplay\p07_validate.py --exe <orig>
python -m unittest discover -s tests\parity -p "test_*.py"  # Ran 407, OK (skipped=4)

# p20 / reference flow
work\build_a48_fix12\bin\dg_playthrough.exe --repo-root . --out <dir> --save-dir <dir>\save --trace ... --summary ...   # x2
python tools\parity\p20_trace_tool.py validate --trace ...
python tools\parity\p20_trace_tool.py determinism --trace <run1> --trace <run2> --trace <run1>
python tools\parity\p20_trace_tool.py check-golden --trace ... --golden analysis\parity\p20_trace_golden.json
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir work\build_a48_fix12 --output ... --evidence ... --runs 2

# Static/exe audits
python tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --exe <orig> --quiet   # 36/36 PASS
python tools\parity\fix12_agent57_overkill_branch_audit.py                               # 17/17 PASS
python tools\parity\fix12_agent57_overkill_exe_audit.py --exe <orig>                     # 8/8 PASS
python tools\parity\fix12_agent6_coin_flow_order_audit.py                                # 93/93 PASS
python tools\parity\fix12a_agent52_polarity_bridge_audit.py                              # 42/42 PASS
python tools\gameplay\fix12a_agent56_restart_audit.py                                    # 26/26 PASS
python tools\parity\fix12a_agent19_result_command_audit.py                               # 7 checks PASS (hash 84d8b725fc947348)
python tools\parity\fix12_script_command_spec.py                                         # 81 + 7 PASS
python tools\parity\fix12_condition_default_probe.py --exe <orig>                        # 11 + 7 PASS
python tools\parity\fix12d_agent49_ending_fade_dedup_exe.py --exe <orig>                 # 22/22 PASS
python tools\gameplay\fix12_f5_evidence_audit.py --repo-root .                           # 154/154 PASS
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --build-dir work\build_a48_fix12 # 26/26 pass=1

# Confirmed open audits on owner final
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...   # rc=1, 44/45, FAIL gameover_callbacks_shared_completion
python work\a48_probe\a16_overkill_audit.py --exe <orig> --repo .         # Summary 26/40, 14 failed
python work\a48_probe\a49_retry_audit.py --exe <orig> --repo-root . --out ... # 66/69 (all 69 exe checks pass; 3 source failures)
```

Runtime probes (compiled from copies of the owner test files with the helper
regression tests appended, linked against the freshly built unmodified owner
libraries using the ninja compile/link commands):

- a2: `dg_runtime_engine_a2reg.exe` -> `FAIL ...:371:
  engine.status().gameplay_endings_recorded == 0` (actual 1, expected 0),
  `second launch gameplay_endings_recorded=1`, `third launch ...=1`, rc=1.
- a16: `dg_session_a16.exe` -> `[ FAIL ] fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player (7 failed checks)`,
  `Summary: 69/70 tests passed, 7 failed checks`, rc=1. Key failures:
  `ctx.overkill_excess == 0` got 10 vs 0; trace lacks
  `player=15/14 fam=16/6 excess=10 margin=10 overkill=false alcohol_score=31`;
  victory_coin expected `base=62 coins=62` vs got `base=112`; coin 112 vs 62.
- a49: `dg_session_a49.exe` -> `[ FAIL ] fix12_agent49_retry_branches_preserve_progress_baseline (22 failed checks)`,
  `Summary: 69/70 tests passed, 22 failed checks`, rc=1. Key failures:
  `reset_count() == 0` got 1; `get_lp() == 5` got 0; `fam_won()` false;
  `run_alcohol_consumed() == 4` got 0.

Fresh p20 trace composition (parsed from the regenerated trace):
`bytes=106429 sha256=a079ce1b... lines=770`; record types:
`event=596, state=74, input=39, ui=32, audio=13, save=8, score=4, video=2, summary=1`
(total 770 lines = header + 769 records), bar_round tick range 2570-2723:
615 records (`event 541, state 58, audio 13, score 1, ui 2`).

## Handoff / Next steps

1. **Do not close `fix12` as final on `af2ddd78`** until the three behavioral
   fixes are integrated and re-verified on the new final head:
   - IsFamOverkill player-busted `+0x120` gate: cherry-pick/merge agent-16
     `1a51af47` (one test_scoring.cpp union conflict) or agent-21 `9480e9de`
     (single commit directly on `af2ddd78`, reported verified by a31);
   - retry branch gating: cherry-pick agent-49 `33532a05` (clean `git apply`
     check from owner tree: main_game_session.cpp + header/bridge/tools/tests;
     note it also carries refreshed pins/tests);
   - endings per-launch delta: cherry-pick agent-2 `f512a599` (clean
     `git apply` check; +38/-3 files);
   - fix `tools/gameplay/fix12a_agent28_abort_callback_audit.py` to accept the
     6-arg GameOver `run_script` (`failed=on_done`), refresh committed a28
     evidence, and re-run to 45/45;
   - merge/cherry-pick fix12b final `2d999c83` (duplicate-DG_TEST guard
     `tools/gameplay/check_duplicate_dg_tests.py` + corrected
     `reports/tasks/fix12b.md`; `1ea063f7`/`e3bfee98` are the relevant deltas);
   - refresh `docs/parity_playthrough.md:32,38` to 770 records / 769 non-header
     (768 `body_records`) / `event 596` and align L26 wording if needed.
2. After integrating, rebuild fresh (all 673 targets), re-run ctest 205/205,
   session 69/69, pin audit (expect pins change for r15/p20 if trace hashes
   change; re-run a16/a49/a2 runtime tests), p20 x2 determinism, reference flow,
   par03 boundary + exe audit, p07, parity unittest, and all helper audits.
   Re-run the three runtime probes in this report; they must all pass
   (a16 70/70, a49 70/70, a2 0 failures).
3. Console/live-capture residuals remain BLOCKED (`B_RUNTIME_CAPTURE`,
   `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT`, `B_BP_BYTECODE`, PS4 hardware
   0/12); do not mark hardware PASS without console evidence.
