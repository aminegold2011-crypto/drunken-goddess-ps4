# fix12b helper agent-58 — static review notes on `origin/agent-13/fix12b @ 40c8da8b`

Verified tree: final owner head `origin/agent-13/fix12b @ 2d999c83`
(`c73d1677 -> 15b513af -> 40c8da8b -> 1ea063f7 -> e3bfee98 -> 2d999c83`), merged into
helper branch `agent-58/help-fix12b` at merge commit `aab05d07` (parents `d888daf5` +
`2d999c83`). Helper commit `d888daf5` deleted the duplicate `DG_TEST` block from
`40c8da8b`; owner independently deleted the same block in `1ea063f7`. The merge is a
no-op on `src/tests/tools/analysis/docs`: `git diff --stat 2d999c83 aab05d07 -- src
tests tools analysis docs CMakeLists.txt CMakePresets.json` is empty; all differences vs
owner are helper agent-58 report/evidence files only. Verification binaries were built
from the `40c8da8b` + duplicate-deleted tree, whose C++ sources/tests/data are identical
to `2d999c83`; after the merge `cmake --build` reported `ninja: no work to do.` and ctest,
probe, audit and duplicate guard were re-run on the merged tree.

## 1. BLOCKER: fresh compile of exact head `40c8da8b` fails (duplicate DG_TEST)

`tests/gameplay/test_story_script_runner.cpp` on `origin/agent-13/fix12b` defines
`DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion)` twice:
lines 559-602 (added by `15b513af`, cherry-pick of a21 `029976d6`) and lines 604-647
(byte-identical block re-added by `40c8da8b`). Raw compiler output is in
`compile_error_duplicate_dg_test_exact_head.txt` (g++ 15.2.0, exact flags/includes from
`build.ninja` of a fresh Release configure):

```
error: redefinition of 'dg::test::Registrar dg_test_registrar_fix12_f5_gameover_missing_script_runs_on_failed_shared_completion'
  test_story_script_runner.cpp:559 / :604
error: redefinition of 'void fix12_f5_gameover_missing_script_runs_on_failed_shared_completion()'
  test_story_script_runner.cpp:559 / :604
rc=1
```

`DG_TEST` expands to a static function plus a static `Registrar` at global scope
(`tests/test_harness.h:58-61`; the file's anonymous namespace closes at line 111), so the
duplicate is a hard compile error. A repository-wide scan of `tests/**/*.{cpp,h}` found no
other duplicate `DG_TEST` name.

The owner report's claimed fresh build (`667/667`, ctest `201/201`, session `53/53`) cannot
be reproduced from the pushed tree `40c8da8b`; the 53 unique tests (incl. all 9
`fix12_f5_gameover_*`) are what a tree with the duplicate removed produces. The owner's
updated report (final head `2d999c83`, lines 25-39) now documents the incident (replayed
edit #190 over a21 `029976d6`) and attributes the clean build to the fixed tree
`1ea063f7`/`e3bfee98`/`2d999c83`; my fresh build and all counts below confirm that fixed
tree. Owner also added `tools/gameplay/check_duplicate_dg_tests.py` in `2d999c83`; on the
final tree it reports `files_scanned=140 total_tests=435 distinct_names=435 duplicates=0`,
`RESULT PASS` (exit 0), JSON in `duplicate_guard_final.json`.

Helper fix on `agent-58/help-fix12b @ d888daf5`: delete lines 603-647 (blank line + the
second, byte-identical block). No other change; after the deletion the TU compiles clean
(`rc=0`) and all verification below runs on this tree = `40c8da8b` + duplicate removed.

## 2. Stale doc pin in `docs/parity_playthrough.md` line 26 (on 40c8da8b; FIXED in e3bfee98/2d999c83)

On `40c8da8b`, the `bar_round` table row still said:

> The r15 scenario hash is `571eb369dfbe3c52` (589 entries, 153 ticks, 15 visited states; ...
> a18 F5 gates ... adds 13 GameOver lifecycle rows -> 589 / `571eb369dfbe3c52`)

while the same document's lower section (updated by `40c8da8b`) says
`session_trace_hash d4693f732f73531a` and `597 / 153 ticks / d4693f732f73531a / seed12345
597 / d0bde3b8aeb579cc`, and the committed trace/golden are 597 entries /
`d4693f732f73531a`. The last column of the row (`607 records, ticks 2570-2723 ...`) was
also not refreshed by `40c8da8b`. Minor documentation inconsistency; no test reads this
sentence.

Owner commit `e3bfee98` refreshed the row (also spotted by a44). On final head `2d999c83`
the row now states `597 entries, 153 ticks`, hash `d4693f732f73531a`, `seed12345
d0bde3b8aeb579cc`, 16 distinct EventScripts, 56 `script`/`script_completed` pairs, `614
records, ticks 2570-2723 (event 540, state 58, audio 13, score 1, ui 2)`. I re-derived
every refreshed number from the committed `analysis/parity/p20_full_playthrough.trace.jsonl`
(records with tick 2570-2723: 614 = event 540 / state 58 / audio 13 / score 1 / ui 2;
`script` 56, `script_completed` 56, 16 distinct script names) and from
`analysis/gameplay/r15_full_round_trace.txt` (597 rows, `ticks=153`, hash
`d4693f732f73531a`) — all match. The only remaining `571eb369...` mention in the doc is
the historical evolution note (`a18 589/571eb369dfbe3c52`), which is correct history.
FIXED.

Non-stale or historical mentions checked and accepted:
`tests/gameplay/test_fix12_agent20_r23_bridge.cpp:316-328`,
`tests/playthrough/test_playthrough.cpp:146`, `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp:288`,
`tests/ps4_app/test_runtime_engine.cpp:192-202`, `tests/ps4_app/test_runtime_real_flow.cpp:376`
are comments describing the progression (assertions pin 597/153/`d4693f732f73531a`);
`analysis/parity/p20_agent35_acceptance_audit.json` and
`analysis/parity/p20_agent47_p86_scoring_flow_evidence.json` are historical p86/p35 snapshots;
`tools/parity/p20_agent47_scoring_flow_audit.py:503` merely documents an override example
and its default constants are `d4693f732f73531a` / 597 / 153 / `d0bde3b8aeb579cc`.

## 3. a21 `original_f5_kismet_evidence.json`: one stale provenance hash field

Fresh regeneration on this RDP from `C:\dgps4-cache\original` (state_probe CUE4Parse
1.2.2.202612, .NET 10) reproduced:

* raw 9-asset probe SHA-256 `c264f49a15ead9d09f1f466b89c5d71ae4a90159835b866fbcaf7bfed6c5c2ed`
  (identical to a21 provenance); gauge probe `d696a941...` identical;
* `build_f3_f4_evidence.py`: 41/41 checks, output byte-identical to committed
  `original_f3_f4_bustplayer_kismet_evidence.json` (JSON canonical digest
  `f7fa071bdea4bb13a4bcbd7ede19c161513f37effc41a11d7acc5517c370a1b0`);
* `build_f5_evidence.py`: 67/67 checks; combinatorial content identical to committed
  `original_f5_kismet_evidence.json` **except**
  `a23_compact_evidence_reproduction.compact_evidence_sha256`:
  committed a21 file says `d9a1151981725f5197cda3d3aedb7393ea752540bf42e96a447b994fcca1ca78`,
  fresh builder (reading my regenerated agent-23 compact evidence) writes
  `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`, which is the SHA-256
  of the committed `reports/evidence/fix12/agent-23/original_kismet_lifecycle_evidence.json`
  (114635 B, 142 pinned statements, 23 function entries verified) and of my fresh
  regeneration of it (byte-identical).
* `extract_original_kismet_evidence.py --out` (runs state_probe itself): 9/9 assets,
  114635 B, SHA-256 `b6fbd56c3db9b3a9004ad55144d5b852f48427fb52652720d73775e2b282fdae`.

So a21's embedded `compact_evidence_sha256` (`d9a11519...`) does not match the committed
agent-23 compact evidence; every check and every other field matches. Non-blocking
provenance nit in a helper artifact.

## 4. a44 scoring old==new fix: independently confirmed from original exe

`original_exe_review_disasm.txt` (capstone 5.0.7 / pefile on original
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, SHA-256 `9c657b78...`, ImageBase
`0x140000000`):

* `MakeLevelParamsFromRow 0x144e03bd0`: `xor r9d,r9d; mov r8,rdx; call 0x144e03c10` —
  flag 0, old and new row pointers are the same `rdx`.
* raw builder `0x144e03c10`: `test r9b,r9b; je 0x144e03c9a; cmp r15d,r12d; je 0x144e03df3`
  — with flag 0 the equality skip is bypassed and every row is emitted; stores
  `mov [rsi+0x20], r15d` (OldValue) and `mov [rsi+0x24], r12d` (NewValue) are equal when
  both come from the same row.
* `MakeLevelUpParamDiff 0x144e03bf0`: `mov r9b,1` — flag 1 keeps changed-only rows.

Matches `scoring.cpp` `add_or_update(category, row.value, row.value)` and H4_U04_001.
The new `growth_transition_initial_level_params_old_equals_new` test asserts equal rows,
no arrow/new visibility, 4 `StatusUpEqual` events and no `StatusUpChanged` for the initial
level, and changed-only diffs for a level-up.

## 5. a45 fresh-widget claim: independently confirmed from original exe

`original_exe_review_disasm.txt`:

* `SetLevelUpOnly 0x144e65f50`: `mov byte ptr [rcx+0x328], dl; ret` — per-widget byte.
* `BCS_ChobiCommand_ShowGrowthScreen 0x144d86f30`: after helper `0x144d61c90` returns a
  widget (`rdi`, stored at `[cmd+0xa8]`), `144d870eb: xor edx,edx; mov rcx,rdi;
  call 0x144e65f50` → `dl=0`.
* `BCS_ChobiCommand_ShowLevelUp 0x144d890b0`: after its widget (`rsi`, stored at
  `[cmd+0xa0]`), `144d89288: mov dl,1; mov rcx,rsi; call 0x144e65f50` → `dl=1`.
* `0x144d61c90` itself calls `0x1428848a0`, `0x1425796e0`, `0x143dc77f0`. Helpers a45 and
  a42 disagree on the semantics of `0x143dc77f0` (a45: `CreateWidget` → fresh widget; a42:
  registry/lookup helper returning an existing named widget, class-checked via
  `0x144cffb60`). I did not resolve `0x143dc77f0`/`0x144cffb60` semantics; both readings
  leave the port decision below unchanged.
* `GA_MainGameState_GameOver @508` creates its own `WB_GameOver_C` via its own
  `CreateWidget` node (`EX_FinalFunction` with `WB_GameOver.WB_GameOver_C` class, a21 F5
  Kismet evidence) and never calls `SetLevelUpOnly`; `SetupChallengeGameOver @561` writes
  only widget byte `+0x341` (7 `bChallengeChoiceOnly` references). `CS_Battle_GameOver`'s
  decoded commands contain no `ShowLevelUp`/`ShowGrowthScreen` (a42).

Therefore `ctx.growth_is_level_up_only` defaulting to false in the GameOver state matches
the original GA-created widget; only the command widgets have `SetLevelUpOnly` called on
them. Wiring `ShowLevelUp` into `ctx.growth_is_level_up_only` would be incorrect and would
break the pinned r15/p20 result flow. The candidate stays as-is (test-only context override
for the IsLevelUpOnly branch). The owner's updated report (2d999c83, lines 191-220) now
records this as NOT a wiring gap, with the a45/a42 discrepancy noted, superseding the
earlier "upstream wiring gap" wording in the 40c8da8b report.
