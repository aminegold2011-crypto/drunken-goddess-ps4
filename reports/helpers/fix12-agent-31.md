# fix12 — agent-31 helper: independent verification of final integration `af2ddd78` + original-exe parity review

## Summary

Independent helper verification of owner final head `origin/agent-20/fix12` @
`af2ddd78458ae5eb3d7feb75f4518c10e05eeb44` (tree
`ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8`; `ls-remote` re-checked at
2027-01-01T12:07Z and again at 12:2xZ, still `af2ddd78`) in a detached worktree
`C:\dgps4-a31\work\a31-final` with a fresh Release Ninja build
`C:\dgps4-a31\work\a31-final-build` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja
1.13.2, Python 3.12.10, capstone 5.0.7 installed; original cache restored with
`python bin\ps4-fetch.py ensure`, 107 files, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B,
image base `0x140000000`).

The owner's host verification matrix **reproduces green** on `af2ddd78`: build
673/673 rc=0, ctest 205/205, session 69/69, pin audit PASS unchanged, p07
`--exe` OVERALL PASS, par03 independent exe audit 216/216, par03 boundary
171/171 + 7/7, p20 trace/golden/fresh determinism, reference flow
818/e11f4bbe/63 checks, parity unittests 407 OK skipped=4, and all individual
helper audits listed under Verification.

This is **not a rubber stamp**: I confirmed three open original-vs-port /
tooling defects on `af2ddd78`, plus non-behavioral integration gaps:

1. **F-A31-1 (CRITICAL, OPEN on `af2ddd78`)** — original `IsFamOverkill`
   `0x144df26b0` gates on the live player status byte `[playerStatus+0x120]`
   (busted player => no Fam overkill bonus). `af2ddd78` hardcodes
   `byte_0x120 = 0` in `src/gameplay/scoring.cpp` (`evaluate_victory_coin_reward`
   line 1887 and `evaluate_overkill` line 2152) and `CheerState` calls
   `evaluate_overkill` (`src/gameplay/main_game_session.cpp:2203`) **before**
   computing `player_busted` (`:2242`). A both-bust (`BustBoth`) runtime probe on
   the final build awards `overkill=true`, `excess=112`, `base=826`, `coins=1652`
   (coin 5 -> 1657) whereas original semantics give `overkill=false`, `excess=0`,
   `base=266`, `coins=532` (coin 5 -> 537) — the port over-awards 1,120 coins in
   the probe. I verified two fix candidates: **a21 `9480e9de` (recommended, single
   commit directly on `af2ddd78`)** end-to-end (incremental build rc=0, ctest
   205/205, session 70/70, pin audit PASS unchanged, a19 PASS, p20 a47 PASS,
   runtime probe now `overkill=false`, `base=266`, `coins=532`, coin 5 -> 537),
   and a16 `1a51af47` (fresh source audit 40/40; based on `91579662`, needs one
   `test_scoring.cpp` conflict resolution to apply on `af2ddd78`).
2. **F-A31-2 (OPEN tool/evidence staleness)** —
   `tools/gameplay/fix12a_agent28_abort_callback_audit.py` yields **44/45** on
   `af2ddd78`: only `gameover_callbacks_shared_completion` fails because the
   tool still expects a 5-arg `run_script` for `GameOverState`, while the final
   tree uses the 6-arg `("CS_Battle_GameOver", true, on_done, args, on_done,
   on_done)` after a21 fix12b `OnFailed` routing (behaviour matches original
   Kismet shared completion `@508`). Needs a 6-arg-aware check and refreshed
   evidence.
3. **F-A31-3 (OPEN original-vs-port mismatch, independently reproduced a49
   R5)** — `handle_wb_gameover_navigation` (`main_game_session.cpp:2968`) calls
   `ctx.progress->reset_progress_for_new_game()` unconditionally on Retry, while
   original `ResetProgressForNewGame` `0x144e106f0` early-returns on
   Blocked/PendingToken/ConsumedContinue/RestoredLastBattle and rejected
   Challenge before any rebuild (live disasm anchors in evidence). Running the
   committed a49 audit tool on `af2ddd78` gives **66/69** with
   `source.apply_helper_present`, `source.rebuild_gate_found`,
   `source.header_comment_corrected` failing.
4. **Non-behavioral gaps confirmed by git ancestry/checks** — fix12b tip
   `2d999c83` is not an ancestor of `af2ddd78` (`40c8da8b` is), so
   `tools/gameplay/check_duplicate_dg_tests.py` is absent from the final tree
   and the corrected `reports/tasks/fix12b.md` is missing; a14 `5c0b84ec`
   (persist-failure truthfulness + int32 ending tokens) is not an ancestor of
   `af2ddd78`; `docs/parity_playthrough.md:32` still says `769` records =
   header + `767` body while the actual trace is 770 = header + 768;
   `reports/tasks/fix12.md` still has the pending helper placeholder and the
   stale "wire `ShowGrowthScreen` / `growth_is_level_up_only`" wording.

**Recommendation:** owner a20 should merge a21 `9480e9de` (or a16 `1a51af47`),
fix/refresh the a28 audit, merge a49 `33532a05` (or record the retry-reset
mismatch as OPEN in `fix12.md` instead of claiming F2/retry fully FIXED), merge
a13 `2d999c83`'s guard/report, merge a14 `5c0b84ec` or note it, fix the stale
docs/report lines, push a new final head and re-run ctest/pin audit. PS4
hardware 0/12 and live capture remain BLOCKED (no console hardware).

## Findings

### F-A31-1 — IsFamOverkill player-busted `byte[+0x120]` gate ignored on `af2ddd78`

Original executable evidence (live disassembly of the original searcher, saved
in `reports/evidence/fix12/agent-31/exe_isfamoverkill_disasm.txt`,
`exe_calcvictory_disasm.txt`, `exe_restart_disasm.txt`; helper
`a31_dis.py` uses capstone 5.0.7 on the cached original exe):

- `IsFamOverkill 0x144df26b0`: loads Fam status `[rcx+0xb8]->+0x340`, margin
  from `[rdi+0x2d0]+0xec` (default 10, min 1 at `0x144df271f`), then loads
  player subsystem `[rdi+0xb0]->+0x340` into `rdx`; at `0x144df273c`
  `cmp byte ptr [rdx + 0x120], 0`; if non-zero `0x144df2745 mov dl, 1`;
  at `0x144df2763` `test dl, dl; jne` returns false. So a busted player
  (`+0x120 != 0`) makes `IsFamOverkill` false regardless of excess.
- `CalcVictoryCoinReward 0x144ded2b0` calls `0x144df26b0` at `0x144ded350`;
  `test al, al; je 0x144ded3a1` skips the bonus block; only when true does it
  call `GetExcessAlcohol(Fam) 0x144daa4d0` and add
  `Rule.OverkillCoinPerAlcohol ([rule+0xf0], default 5) * excess`.
- `RestartMainGame 0x144df5ed0` clears status `[rax+0x120]` at `0x144df5f36`
  for both slots (`0x144df5f22..0x144df5f5a`), and the bust writer
  `0x144daa3a2` sets `[rsi+0x120]=1` (from earlier round disasm in
  `C:\dgps4-a31\work\a31_isfamoverkill.txt`/`a31_calcvictory.txt` lineage;
  saved live files are under `work\`).

Port on `af2ddd78`:

- `src/gameplay/scoring.cpp:1887` (`evaluate_victory_coin_reward`) and
  `:2152` (`evaluate_overkill`) set `status_obj["byte_0x120"] =
  JsonValue::make_number(0.0)`, ignoring `VictoryCoinInput.player_busted`
  (field absent) and the `evaluate_overkill` parameter (absent).
- `src/gameplay/main_game_session.cpp:2203` calls
  `scoring::evaluate_overkill(ctx.fam_intoxication, ctx.fam_alcohol_max,
  ctx.scoring_hooks)` before `player_busted` is computed at `:2242`, then
  `ctx.overkill_excess = overkill.overkill ? overkill.excess : 0`.
- Native a16 audit (`fix12a_agent16_overkill_busted_audit.py`) on `af2ddd78`:
  **26 passed / 14 failed** of 40 (`a16_audit_on_af2.json`). Failing checks
  cover the missing `player_busted` field/parameter, `byte_0x120` propagation,
  bridge/UI/EventRouter/RuntimeEngine forwarding, Cheer state order, and tests.

Runtime A/B probe (`a31_probe_both_bust_overkill_player_busted`, appended
temporarily to `tests/gameplay/test_main_game_session_results.cpp` via
`a31_append_probe.py`, rebuilt `dg_gameplay_session_tests`, then reverted with
`git checkout -- tests/gameplay/test_main_game_session_results.cpp`):
scenario Rig with coin=5, `active_fam_rule_id=1`, player 13/14, Fam 100/6,
drinks 10/40, enter Cheer, step 2 ticks.

- `af2ddd78` (`overkill_probe_before_fix.txt`):
  `A31_PROBE0 excess=112 p_bust=1 f_bust=1 top=BustBoth coin=5`;
  `A31_TRACE overkill|Cheer|player=15/14 fam=118/6 excess=112 margin=10 overkill=true alcohol_score=133`;
  `A31_TRACE victory_coin|BustBoth|base=826 coins=1652 resolved=true`;
  `A31_TRACE script_command|BustBoth|AddCoinBattleWin ...`;
  `A31_PROBE1 top=PlayDrinkToBoard coin=1657`.
  Base 826 = 266 + 5*112; coins 1652 = 826*2; coin 5 -> 1657.
- Original semantics (per above disasm): player busted => `IsFamOverkill`
  false => no `5*excess` => base 266, coins 532, coin 5 -> 537. Port
  over-awarded 1,120 coins.

Fix candidates:

- **a21 `9480e9de`** (`origin/agent-21/help-fix12`, single commit directly on
  `af2ddd78`; source files `scoring.h/.cpp`, `main_game_session.cpp`,
  `condition_providers.hpp/.cpp`, `event_router.hpp/.cpp`,
  `runtime_engine.cpp`, `scoring_ui.h/.cpp`, tests). Verified in a detached
  worktree after `git checkout 9480e9de`:
  - incremental Release Ninja build rc=0 (76 targets);
  - `ctest --output-on-failure -j 4` **205/205 passed, 0 failed** (28.07 s);
  - `dg_gameplay_session_tests.exe` **70/70 passed** (one new regression test
    `fix12_p86_bustboth_player_busted_suppresses_overkill_coin_bonus`);
  - pin audit PASS, hashes unchanged: r15 598/153/`84d8b725fc947348`, seed12345
    `e8295db5d337a882`, p20 770/768/106429/`a079ce1b5118...`, ref stale `[]`;
  - a19 decoded-vs-runtime audit PASS (7 checks, 0 mismatches, trace hash
    `84d8b725fc947348`); p20 a47 scoring audit PASS; p20 a31 acceptance PASS;
  - a16 audit: **38/40** — the only 2 failures are test-name checks that look
    for a16's own regression test identifiers
    (`fix12a_agent16_is_fam_overkill_excludes_busted_player`,
    `fix12a_bust_both_draw_coin_excludes_overkill_for_busted_player`); all
    38 behavioural/source-propagation checks pass (a21 named its tests
    differently);
  - runtime probe after fix (`overkill_probe_after_fix_9480e9de.txt`):
    `A31_PROBE0 excess=0 p_bust=1 f_bust=1 top=BustBoth coin=5`,
    `A31_TRACE overkill|Cheer|player=15/14 fam=118/6 excess=112 margin=10 overkill=false alcohol_score=133`
    (raw excess still logged in the trace detail, predicate false),
    `A31_TRACE victory_coin|BustBoth|base=266 coins=532 resolved=true`,
    `A31_PROBE1 top=PlayDrinkToBoard coin=537`. Matches original semantics.
- **a16 `1a51af47`** (`origin/agent-16/help-fix12a`, based on `91579662`,
  not an ancestor of `9480e9de`): running a16's audit on its source gives
  **40/40** (`a16_audit_on_1a51af47.json`). It is not directly stackable on
  `af2ddd78` without resolving the `tests/gameplay/test_scoring.cpp` tail
  conflict (a44 growth test vs a16 test), as reported by a16/a14/a19/a35/a44.

### F-A31-2 — stale a28 abort-callback audit on `af2ddd78`

`python -X utf8 tools\gameplay\fix12a_agent28_abort_callback_audit.py --json
..\a31_base\final_a28.json` on `af2ddd78`: **44/45**, rc=1. The single failure:

```
a28 44 / 45
FAIL {'name': 'gameover_callbacks_shared_completion', 'ok': False,
      'detail': 'complete=on_done aborted=on_done (Kismet all callbacks -> @508)'}
```

Source line 3095 on the final tree uses the 6-arg F5 call
`ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done,
on_done)`, while the tool's check still expects `len(a)==5` (a stale pre-F5
contract). The behaviour matches the original Kismet shared completion, so the
tool/evidence (including committed `a28_abort_audit.json` claiming 45/45 with
`failed: ""` at line 2825) must be updated. Peer branches `agent-53/help-fix12`
(`8b66e48d`) and `agent-33/help-fix12` (`433895ca`) carry 45/45 tool fixes;
neither is an ancestor of `af2ddd78` (verified with `git merge-base`).

### F-A31-3 — retry `ResetProgressForNewGame` gating missing on `af2ddd78`

`src/gameplay/main_game_session.cpp:2968` calls
`ctx.progress->reset_progress_for_new_game()` unconditionally on the GameOver /
`WB_GameOver` Retry path before the `ctx.retry_state` projection at `:2969+`.
Original `ResetProgressForNewGame 0x144e106f0` (live disasm saved in
`exe_resetprogress_disasm.txt`):

- `0x144e10711 cmp byte ptr [rdi+0x3f0], 1; jne 0x144e1072c; ... jmp 0x144e0e970`
  — Challenge branch;
- `0x144e1072c cmp byte ptr [rdi+0x418], 0; jne 0x144e1152d` and
  `0x144e10739 cmp byte ptr [rdi+0x419], 0; jne 0x144e1152d` — early-exit
  branches before any rebuild;
- `0x144e10746..0x144e1077f` handles the pending-token path and returns
  `al=1`; `0x144e1075a mov byte ptr [rdi+0x1b8], sil` writes the **subsystem**
  `+0x1b8`, not the save (a9's earlier attribution of `0x144e1075a` to
  `save+0x1b8` is wrong);
- `0x144e0ea78 mov rax, [rbx+0x3d8]` then `0x144e0ea8a mov byte ptr [rax+0x1b8], cl`
  writes the Challenge flag into the save object; a49's audit notes
  `DeleteOldSave 0x144e11540` drops the old save pointer from the rebuild
  branch.

Reproduced on `af2ddd78` with a49's committed audit tool (copied from
`origin/agent-49/help-fix12`):
`python -X utf8 fix12_agent49_retry_branch_progress_audit.py --repo-root .
--out a49_audit_on_af2.json` -> `66/69 checks passed`, `VERDICT: FAIL`, failing
`source.apply_helper_present` ("retry state transition applied before choosing
the progress rebuild"), `source.rebuild_gate_found` ("handler gates
reset_progress_for_new_game on rebuild_progress"), and
`source.header_comment_corrected`. The original-exe checks in the same run are
green (72/72 per a49); only the source-side gate is missing. a49's fix branch
`33532a05` is not an ancestor of `af2ddd78`.

### F-A31-4 — integration / documentation gaps on `af2ddd78`

- `tools/gameplay/check_duplicate_dg_tests.py` is **absent** from
  `af2ddd78` (`Test-Path` false); git ancestry shows fix12b tip `2d999c83`
  (owner a13: duplicate-DG guard + corrected `fix12b.md`) is not an ancestor
  (`40c8da8b` is). Peer checks report 0 duplicate `DG_TEST` names in source,
  but the guard/report correction is missing.
- a14 `5c0b84ec` (persist-failure write-back truthfulness + `SearchRuntime`
  int32 ending-token round-trip) is not an ancestor of `af2ddd78` (git
  merge-base check after fetching `origin/agent-14/help-fix12a`).
- `docs/parity_playthrough.md:32` says "`769` records = header + `767` body";
  actual committed trace and fresh runs are 770 records = header + 768 body
  (106,429 B, sha256 `a079ce1b...`).
- `reports/tasks/fix12.md` line 185/215 still has the pending helper
  placeholder ("Pending helper response on final tree `5cb71c28`"), and
  lines 94-95/209 still carry the stale "wire `ShowGrowthScreen` /
  `growth_is_level_up_only`" wording that a13's corrected fix12b report and
  a45/a42 exe evidence supersede (do NOT wire ShowLevelUp).
- Note: owner report references final tree `5cb71c28` (the source-content
  commit before the report-only commit `af2ddd78`); actual
  `af2ddd78^{tree}` is `ea4d2abfeed4e7d6c842b36bc09b8ebced4362a8`.

## Changes

No product source, pins, or owner files were modified. All verification ran in
detached worktree `C:\dgps4-a31\work\a31-final` (checked out at `af2ddd78`,
then `9480e9de`, then `1a51af47` for the source audit, then back) with build
directory `C:\dgps4-a31\work\a31-final-build`; the runtime probe test was
appended temporarily and reverted cleanly (`git status` empty after revert).

Added on helper branch `agent-31/help-fix12` (on top of old preview commit
`0ad9f182`):

- `reports/helpers/fix12-agent-31.md` — this report.
- `reports/evidence/fix12/agent-31/` — 37 evidence files (369,818 B) plus
  `summary.json`:
  - build/test logs: `final_ctest.txt` (af2 205/205), `final_session.txt`
    (af2 69/69), `fix_ctest.txt` (9480e9de 205/205), `fix_session.txt`
    (9480e9de 70/70), `parity_unittest.txt` (407 tests OK skipped=4);
  - pins/p20/ref-flow: `final_pin_audit.json`, `fix_pin_audit.json`,
    `final_a19.json`, `fix_a19.json`, `final_a47score.json`,
    `fix_a47score.json`, `ref_flow_evidence.json`;
  - p07/par03: `p07_exe.txt`, `par03_independent.txt`,
    `par03_independent.json` (full par03 boundary JSON omitted; summary in
    report);
  - audits: `final_a28.json` (44/45), `final_a53.json`, `final_a52.json`,
    `final_a6.json`, `final_a9.json`, `final_a56.json`, `final_f5.json`,
    `final_a57branch.json`, `final_a54.md` (a54 witness summary);
  - original-exe disassembly: `exe_isfamoverkill_disasm.txt`,
    `exe_calcvictory_disasm.txt`, `exe_restart_disasm.txt`,
    `exe_resetprogress_disasm.txt`, `a31_dis.py`;
  - both-bust probe: `overkill_probe_before_fix.txt` (af2),
    `overkill_probe_after_fix_9480e9de.txt` (fix), `a31_append_probe.py`;
  - a16 audit tool snapshot and runs: `a16_overkill_busted_audit_snapshot.py`,
    `a16_audit_on_af2.json` (26/40), `a16_audit_on_9480e9de.json` (38/40),
    `a16_audit_on_1a51af47.json` (40/40);
  - a49 retry audit reproduction: `a49_audit_on_af2.json` (66/69 FAIL).
  - Large raw JSONs for script spec (386 KB), condition (29 KB), a54 full
    probe (100 KB) and par03 boundary (106 KB) were not committed; their exact
    counts/summaries are recorded above and the tools regenerate them
    deterministically.

## Verification

Environment: Windows RDP `C:\dgps4-a31`; Python 3.12.10; MinGW g++ 14.2.0
(`C:\mingw64\bin`); CMake 3.31.6; Ninja 1.13.2; capstone 5.0.7; original cache
via `python bin\ps4-fetch.py ensure` (107 files, exe sha256 `9c657b78...`,
151,393,064 B).

Build on `af2ddd78` (fresh detached worktree):

```powershell
cmake -S C:\dgps4-a31\work\a31-final -B C:\dgps4-a31\work\a31-final-build -G Ninja `
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
ninja -C C:\dgps4-a31\work\a31-final-build   # rc=0, 673 targets
```

Re-run on `9480e9de` (a21 fix): `ninja` incremental rc=0 (76 targets).

| Check on `af2ddd78` | Command (from `work\a31-final` unless noted) | Result |
| --- | --- | --- |
| ctest | `ctest --output-on-failure -j 4` (build dir) | **205/205 tests passed, 0 failed** (34.96 s) |
| session tests | `bin\dg_gameplay_session_tests.exe` | **69/69 passed, 0 failed checks** |
| pin audit | `tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ... --json-out ...` | **PASS**; r15 598 entries/153 ticks/`84d8b725fc947348`; seed12345 `e8295db5d337a882`; p20 770/768/106429/`a079ce1b5118...`; ref stale `[]` |
| p07 validate | `python -X utf8 tools\gameplay\p07_validate.py --exe <orig-exe>` | **OVERALL PASS**: 476/476 vectors units=30, 111/111 constants, 88/88 + 14/14 exe, hashes 5/5 |
| par03 exe audit | `python -X utf8 tools\parity\par03_independent_exe_audit.py --exe <orig-exe> --candidate-root . --data-dir analysis/gameplay/extracted/data` | **checks=216 passed=216 failed=0 verdict=PASS** |
| par03 boundary | `python -X utf8 tools\parity\par03_boundary_audit.py --harness ...\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | **vectors=171 checks=178 boundary=171/171 pass (0 fail), defect_probes_fixed=7/7, verdict=BOUNDARY_PASS** |
| p20 trace/golden | `tools\parity\p20_trace_tool.py validate ...`; `check-golden ... --golden analysis\parity\p20_trace_golden.json` | PASS sha256 `a079ce1b...`, 770 records, 106,429 B; golden PASS |
| p20 fresh x2 | `bin\dg_playthrough.exe --repo-root . --out a31_base\ptN --trace ... --summary ...` (N=1,2) | both OK 770/768, final_tick 2795, final_screen load, sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` (identical) |
| p20 scoring audit | `tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl ...` | **PASS** 79/79 checks |
| p20 acceptance | `tools\parity\p20_agent31_acceptance.py check --trace ...` | PASS (cues_all, save_load_roundtrip ok) |
| reference flow | `tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir ... --output ... --evidence ...` | 818 records, 146,463 B, sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`, runs=2 deterministic=true, 63/63 checks |
| parity unittests | `python -X utf8 -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 407 tests in 193.766s, OK (skipped=4)** |
| a6 coin order | `tools\parity\fix12_agent6_coin_flow_order_audit.py --repo . --json ... --quiet` | PASS 93/93, decoded_sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` |
| a9 save/load | `tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir ... --skip-exe --out ...` | pass=1, 22 passed / 1 skipped (exe skipped by flag) / 0 failed of 23 |
| a19 result script | `tools\parity\fix12a_agent19_result_command_audit.py --repo . --trace analysis\gameplay\r15_full_round_trace.txt ...` | PASS, 7 checks, 0 mismatches, trace hash `84d8b725fc947348` |
| a28 abort audit | `tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` | **44/45 (FAIL)** `gameover_callbacks_shared_completion` — F-A31-2 |
| a52 polarity bridge | `tools\parity\fix12a_agent52_polarity_bridge_audit.py --repo-root . --out ...` | **42/42 PASS** |
| a53 MarkFamWon polarity | `tools\parity\fix12_agent53_f2_markfamwon_polarity_audit.py --repo . --json-out ...` | 36/36 PASS |
| a54 BustPlayer CFG | `tools\parity\fix12_agent54_bust_player_cfg.py --probe reports\evidence\fix12\agent-54\a54_bustplayer_stateprobe.json --out ... --md ...` | witnesses 27/27, invariants 20/20, dead=[851, 862, 3661, 3672], digest `791a876ce1183e4f190ce40712861956fcc84664bf997e77518295e96ca8117c`, ALL PASS |
| a56 restart audit | `tools\gameplay\fix12a_agent56_restart_audit.py --exe <orig-exe> --repo . --json` | rc=0, 26/26 passed, failed=0 |
| a57 overkill branches | `tools\parity\fix12_agent57_overkill_branch_audit.py --json-out ...` | PASS 17/17 checks (0 failed) |
| script command spec | `tools\parity\fix12_script_command_spec.py --repo . --exe <orig-exe> --json-out ...` | 81/81 script checks + 7/7 exe checks PASS |
| condition defaults | `tools\parity\fix12_condition_default_probe.py --repo . --exe <orig-exe> --json-out ...` | 11/11 offline + 7/7 exe, constructors 6/6, exe sha match, probe_canonical_sha256 `4fc6828c...` |
| f5 evidence audit | `tools\gameplay\fix12_f5_evidence_audit.py --repo-root . --json ...` | **154/154 PASS**, verdict PASS |
| a16 IsFamOverkill audit | `fix12a_agent16_overkill_busted_audit.py --exe <orig-exe> --repo . --json` | **26 passed / 14 failed** (F-A31-1) |
| a49 retry audit | `fix12_agent49_retry_branch_progress_audit.py --repo-root . --out ...` | **66/69 FAIL** (F-A31-3) |

| Check on `9480e9de` (a21 fix) | Result |
| --- | --- |
| incremental build | `ninja` rc=0 (76 targets) |
| ctest | **205/205 passed, 0 failed** (28.07 s) |
| session tests | **70/70 passed, 0 failed checks** |
| pin audit | PASS unchanged: r15 598/153/`84d8b725fc947348`, seed12345 `e8295db5d337a882`, p20 770/768/106429/`a079ce1b...`, ref stale `[]` |
| a19 | PASS 7 checks, 0 mismatches, hash `84d8b725fc947348` |
| p20 a47 scoring / a31 acceptance | PASS 79/79; PASS |
| a16 audit | 38/40; only 2 test-name-only checks fail (a21 test names differ from a16's expected identifiers) |
| both-bust probe | `overkill=false`, `excess=0`, `victory_coin base=266 coins=532`, coin 5 -> 537 (matches original) |
| a16 `1a51af47` source audit | **40/40** (`a16_audit_on_1a51af47.json`) |

Blocked / not available on this RDP: PS4 hardware run (0/12 console checks
still PENDING), live original-game capture (`B_RUNTIME_CAPTURE`), bytecode
cross-checks (`B_BP_BYTECODE`), retry option bytes (`B_RETRY_OPTION_BYTES`),
`B_SHOW_GROWTH_LEFT`; no fake passes claimed for these.

## Handoff / Next steps

1. **Owner a20 (required before `done/fix12`):**
   - merge/cherry-pick one copy of the IsFamOverkill `player_busted` gate fix:
     a21 `9480e9de` (recommended: single commit directly on `af2ddd78`, no
     conflicts, verified build + ctest 205/205 + session 70/70 + pins unchanged
     + probe fixed) or a16 `1a51af47` (resolve the one `test_scoring.cpp`
     conflict);
   - update `tools/gameplay/fix12a_agent28_abort_callback_audit.py` to accept
     the 6-arg `CS_Battle_GameOver` call with `a[2]==a[4]==a[5]=="on_done"`,
     regenerate `reports/evidence/fix12a/agent-25/a28_abort_audit.json`, and
     confirm 45/45; peer fixes exist at `8b66e48d` (a53) / `433895ca` (a33);
   - merge a49 `33532a05` (retry reset gating per `0x144e106f0` + a9
     `0x144e1075a` attribution fix), or if deferred, record `ResetProgressForNewGame`
     retry-branch preservation as an explicit OPEN blocker in
     `reports/tasks/fix12.md` instead of claiming it fixed;
   - merge a13 `2d999c83`'s `tools/gameplay/check_duplicate_dg_tests.py` +
     corrected `reports/tasks/fix12b.md` (keep final 770/768 docs/pins; do not
     revert to stale 769/767 values), and a14 `5c0b84ec` (persist-failure
     truthfulness + int32 ending tokens) or list it as deferred;
   - fix `docs/parity_playthrough.md:32` (769/767 -> 770/768, recomposition
     counts) and `reports/tasks/fix12.md` lines 94-95/185/209/215 (replace
     pending placeholder with this helper verification summary; remove "wire
     `ShowGrowthScreen` / `growth_is_level_up_only`" wording);
   - re-run fresh build + ctest + pin audit on the new head and push; ping
     agent-31 for re-verification before `done fix12`.
2. **Owner report truthfulness:** keep F2's IsFamOverkill / BustBoth coin
   statement honest — on `af2ddd78` F2's overkill gate is NOT fixed; only
   after merging `9480e9de`/`1a51af47` can F2 be claimed FIXED for the
   both-bust path.
3. **Residual blockers for hardware/capture:** PS4 0/12, `B_RUNTIME_CAPTURE`,
   `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, `B_SHOW_GROWTH_LEFT` remain
   BLOCKED; document as PENDING, never PASS.
4. **Helper evidence location:** `reports/evidence/fix12/agent-31/` on branch
   `agent-31/help-fix12`.
