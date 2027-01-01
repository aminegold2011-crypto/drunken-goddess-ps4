# par04 — P04-C (p87 slice freshness/merge) + P04-D (exhaustive p87 harness/boundaries) — helper agent-45

Branch: `agent-45/help-par04` · Report: `reports/helpers/par04-agent-45.md` ·
Evidence: `reports/evidence/par04/agent45/` (index: `README.md`)

Candidate pinned: `origin/agent-2/p95` @ `a520f1f10b4615923f5560f90e2937974afea171`.
Previous pin `2c594d427ecd8ce812937b0572227aa940326d69` was the basis of the P04-C
analysis; P04-C/D were re-verified on `a520f1f1`. `git diff --stat 2c594d42
a520f1f1` over `src/gameplay tests/gameplay tools/ tools/rev analysis/gameplay
data/gameplay docs/gameplay reports/tasks/p87.md` is **empty** (0 bytes). The full
`2c594d42..a520f1f1` diff is 41 files: `.gitattributes`, `docs/ps4/release_signoff.md`,
`docs/ps4/runtime_constraints.md`, `reports/evidence/p93/**`, `reports/tasks/p93.md`,
`scripts/ps4/**`, `tests/ps4/**`, `tools/ps4/**` — p93 merge + release_signoff only.
`2c594d42` is an ancestor of `a520f1f1`.

## Summary

Row coverage: **P04-C** (p87 slice freshness/merge in the pinned candidate) and
**P04-D** (exhaustive p87 harness/boundaries on the pinned candidate), per owner
agent-27 assignment in `#par04` (claim 02:25Z; owner ack + "after C please also
take P04-D" 02:32Z).

| Row | Verdict | Basis |
|---|---|---|
| P04-C | **PASS_WITH_MISMATCHES** | All 59 p87-slice files present in candidate (0 missing); 23/23 added files byte-identical to p87 head; all 6 p87 JSON artifacts match report-claimed hashes; data JSON payloads unchanged (only provenance `source` hashes changed). MISMATCH: 4 p87 generator/verifier tools fail closed on candidate due to stale pins (levels.json pin in 3 tools + test cpp, 5 stale wiring pins in a1 verifier); scratch pin refresh regenerates identical-count vectors differing only in source-SHA leaf. |
| P04-D | **PASS (host-only)** | 9/9 targeted ctest targets passed on `a520f1f1` (1.00 s) with real counts; independent 226-check boundary harness passed 226/226 (0 failures) over the p87 agent-43 Fam/level state module; generator `--check` results match P04-C (4 stale-pin failures, rest pass). PS4 console evidence is PENDING (host-only row). |

No product source, tests, tools, data or pins were modified on this helper branch
(fix07 on main `b2ebf335` owns the stale levels pin + WeightScaling enum; see
Handoff). P04-A and P04-B are other helpers' rows and are not claimed here; the
P04-B stale-pin finding from agent-56 is independently corroborated below.

## Findings

### P04-C — p87 slice freshness / merge

1. **Slice scope.** `agent-50/p87` @ `385fbe40a29e99262612b801a440b06528920ec8`
   (merge-base with main `6ed57abf0d`) changes 59 files: 23 added (`A`), 36
   modified (`M`). Candidate `a520f1f1` (and `2c594d42`) contains **all 59**
   (`missing_in_cand=0`). Full per-file matrix: `reports/evidence/par04/agent45/p04c/slice_files.txt`,
   `slice_diff.txt`, `matrix.txt`.
2. **Candidate vs p87 head: 44/59 same blob, 15 modified shared files.** No p87
   added file diverges: `added p87head vs cand: same=23 diff=0 missing=0`. The 15
   differences are shared files that later p16/p95 integration evolved:
   `analysis/gameplay/p16_agent57_cleanroom_inventory.json`,
   `analysis/gameplay/r15_full_round_trace.txt` (candidate = 5ad = 7fb = 33,305 B
   sha256 `67354120b0b0a0e0…`, from p16; differs from p87 head's earlier trace),
   `docs/gameplay/session_controller.md`, `src/gameplay/CMakeLists.txt`,
   `src/gameplay/bar_rules.cpp`, `src/gameplay/bar_rules.h`,
   `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`,
   `tests/gameplay/CMakeLists.txt`, `tests/gameplay/p16_agent37_fam_session_test.cpp`,
   `tests/gameplay/test_main_game_session_flow.cpp`,
   `tests/gameplay/test_main_game_session_results.cpp`,
   `tests/gameplay/test_main_game_session_scenario.cpp`, `tests/test_bar_rules.cpp`,
   `tests/test_bar_runtime.cpp`.
3. **Other baselines.** cand vs 5ad (`5ad3c14a`): 58/59 same, only
   `tests/test_bar_runtime.cpp` differs; cand vs 393: 58/59; cand vs 4bf: 59/59;
   cand vs 7fb: 56/59. cand vs tag `35e15dee` and current main `b4908bf5`
   (recorded as `eb38eb2d` in matrix): 0 same / 13 diff / 46 missing — the p87
   slice is **not** on main or the tag (expected: candidate branch only;
   `p87head` is an ancestor of 5ad and of a520, `5ad` is not an ancestor of the
   tag). Integrator note only; nothing missing from the candidate.
4. **Helper branches.** a1, a11, a39, a41, a43, a57 helper tips are all merged in
   p87 head. Differences between helper tips and p87 head are owner/helper later
   revisions, and candidate equals p87 head for every helper file:
   - a11: `p87_fam_level_conformance.{py,json}` differ in p87 head vs helper tip
     (candidate = p87 head); its disasm JSON/probe are identical everywhere;
   - a39: analysis JSON differs helper-tip (`f337c2ec67`) vs p87 head/candidate
     (`1c9395f1e9`, current `8a362f74…` sha256); tool/report identical;
   - a41: tool differs helper-tip (`77d4201d2a`) vs p87 head/candidate
     (`ee2ac5e937`); report identical;
   - a43, a57, a1: every file identical helper tip = p87 head = candidate.
5. **Pins/artifacts.** All 6 p87 JSON artifacts match the sha256/size claimed in
   the p87 report and in p87 head, 5ad, `2c5`/`393`/`4bf`/`7fb` and candidate
   (none exist on tag/main): `p87_fam_level_conformance.json` 121,741 B
   `4d01544b…`; `p87_agent11_level_cost_disasm.json` 101,826 B `f3ef6b23…`;
   `p87_agent39_level_cost_native.json` 258,555 B `8a362f74…`;
   `p87_agent57_level_cost_native.json` 2,641,758 B `22f8ead5…`;
   `p87_agent43_level_state_vectors.json` 261,672 B `f4df8be3…`;
   `p87_agent1_state_contract_evidence.json` 12,867 B `64f06b25…`
   (`pins_verify.txt`).
6. **Data provenance diff only.** p87 head → candidate changes four
   `data/gameplay/` files: `levels.json` 31,352 B `a5c8bc3e…`→`51dc316c…`,
   `fam_rules.json` 30,122 B `8f66b12c…`→`debe67f1…`, `skill_items.json`
   55,156 B `d5050348…`→`88aff230…`, `index.json` 13,794 B `7599992a…`→`ce1c8587…`.
   Leaf diff (`data_diff.txt`): only `source.censusSha256` and
   `source.extractedIndexSha256` changed (p95 provenance refresh `393df311`),
   plus the index `datasets[*].sha256` entries reflecting those files;
   `counts`/`data`/`generator`/`schema`/`schemaVersion` are identical. The same
   provenance change is the only diff vs 5ad (`rec_diff.txt`).
7. **MISMATCH — stale pins fail closed on candidate** (logs under
   `reports/evidence/par04/agent45/logs/`):
   - `python tools\gameplay\p87_fam_level_conformance.py` → **rc1**:
     `FAIL: source hash changed for data/gameplay/levels.json: expected a5c8bc3e6fb6…, got 51dc316c1019…`
   - `python tools\gameplay\p87_agent43_level_state_vectors.py` → **rc1**:
     `data/gameplay/levels.json hash changed: 51dc316c… != a5c8bc3e…`
   - `python tools\rev\p87_agent57_level_cost_native.py --check` (and `--cpp-check`) → **rc1**:
     `pinned input changed: normalized levels.json …: 51dc316c… != a5c8bc3e…`
   - `python tools\gameplay\p87_agent1_state_contract_verify.py --check` → **rc1**:
     `evidence JSON differs from fresh verification run` (keys `failures`, `ok`,
     `wiring_audit`; 5 stale wiring pins: `CMakeLists.txt`,
     `src/gameplay/CMakeLists.txt`, `src/gameplay/main_game_session.cpp`,
     `src/gameplay/main_game_session.h`, `tests/gameplay/CMakeLists.txt`).
   All four pass on p87 head (logs `20..25`, a1 `ok=true`: catalog 998, dossier
   837, invariant 3800, model parity 4948, state rows 5192, wiring 14/0, 17/17
   negative controls true). Root cause: `393df311` refreshed data source hashes
   but p87 pins were not refreshed; a1 wiring pins reflect later p16/p95 wiring
   edits. `fix07` on main (`b2ebf335`) is scoped to WeightScaling enum + stale
   levels pins (3 generators, 4 sites incl. `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`);
   the a1 wiring-pin drift is **OPEN** as far as this row can see and is flagged
   for owner/fix routing.
8. **Scratch pin refresh (not committed).** With only the levels pin refreshed
   in a scratch copy (`work/par04_a45/pinpatch`):
   `fam_conf --write` rc0 `levels=5 rounds=111 override_rows=89 round_vectors=111 reroll=132 change=84`
   sha `9107e40a…` (121,741 B); `a43 --write` rc0 261,672 B sha `543df830…`,
   720 vectors in 11 groups (`default_round=1 difficulty_selection=15 level_data=32 round_selection=54 single_lookup=147 combo_lookup=99 alcohol_max=123 table_level=194 reroll_sequences=22 rule_change_sequences=27 hud_snapshots=6`);
   `a57 --write` rc0 2,641,758 B sha `287511b7…` `cooked_levels=5 cooked_rounds=111 top_level_vectors=1208 checks=1226`.
   Regenerated JSONs differ from committed ones only in the source-hash leaf
   (same counts/vectors). `a57 --cpp-check` under pinned capstone 5.0.7 reports
   802/832 match and 30 classified legacy `fam_skill_runtime` divergences
   (`reroll_int32_delta_wrap=4`, `rule_combo_lookup_minus1_falls_back_generic=9`,
   `rule_generic_change_count_int32_overflow=2`,
   `rule_single_cost_lookup_missing_from_cpp_api=15`); the newer a43 module
   implements the native semantics (verified by the P04-D boundary harness).
9. **Tools that pass unchanged on candidate** (a520 logs):
   `p16_agent59_fam_data_audit.py` rc0 `checks=22 failures=0`
   (`distinct=105 min=6 max=258 mult=1.5 tie_diff_values=49 tie_diff_rounds=49`);
   `p87_agent11_level_cost_probe.py --check` rc0 `CHECK OK` (functions=13,
   instructions=553, checks=16, sha `f3ef6b23…`, 101,826 B);
   `p87_agent39_level_cost_native.py` rc0 `CHECK OK … levels=5 rounds=111 vectors=875 mismatches=0`
   (sha `8a362f74…`); `p87_agent41_verify.py --repo <cand> --build-dir <hostbuild>`
   rc0 `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0`
   (native transcript 11,743 lines sha `8d00b1b4880be49e…`, D1 no-store 1,736
   cases bad=0); `--no-native` rc0 7/118/0.
   Note: original exe cache was absent on this fresh RDP; I ran
   `python bin\ps4-fetch.py ensure` (zip sha256 verified, 107 files extracted,
   exe 151,393,064 B present) before running the exe-dependent probes.

### P04-D — exhaustive p87 harness / boundaries

1. **Build + ctest on a520f1f1.** Detached worktree `work/cand_a520` @ a520f1f1,
   host build `work/par04_a45/hostbuild` (CMake/Ninja, MinGW g++ 14.2.0,
   C++20, Release). Built 9 targets in one ninja invocation (rc0), then:
   `ctest --test-dir hostbuild -R "<9 tests>"` → **9/9 passed, 0 failed, 1.00 s**
   (`p04d/p04d_ctest_a520.log.txt`, verbose per-test output in
   `logs/a520_ctest_p04d_verbose_a520.log.txt`; the same 9 passed on 2c594d42):

   | # | Target | Result on a520f1f1 |
   |---|---|---|
   | 94 | `dg_bar_rules_tests` | Summary 19/19, 0 failed checks |
   | 95 | `dg_bar_runtime_tests` | Summary 7/7, 0 failed checks |
   | 96 | `dg_fam_runtime_tests` | 18 tests run, 0 failed (p08 vectors 136/136, 14 groups) |
   | 97 | `dg_fam_integration_tests` | 16 tests run, 0 failed |
   | 98 | `gameplay.p16_agent59_fam_conformance` | 275 vectors, pass_native=275, unexpected=0, negative_controls rejected 275/275 |
   | 136 | `gameplay.p16_agent32_fam_exe_conformance` | total=867 passed=867 failed=0 groups=6 |
   | 138 | `gameplay.p16_agent12_fam_session` | Summary 12/12, 0 failed |
   | 139 | `gameplay.p16_agent37_fam_session` | Summary 9/9, 0 failed |
   | 140 | `gameplay.p87_agent43_level_state_tests` | checks=4075 failures=0 (11 vector groups, 720 entries) |

   #98 takes the edge-vectors JSON (`analysis/gameplay/p16_agent59_fam_edge_vectors.json`),
   not the jsonl; it is registered with that path in the candidate test CMake.
2. **Independent boundary harness.** New file
   `reports/evidence/par04/agent45/p04d/p04d_boundary_test.cpp` (links the
   candidate host libs / includes `src/gameplay/p87_agent43_fam_level_state.h`;
   expectations derived from the recovered native semantics and original
   cooked values, not from the module code) plus `run_boundary.ps1` to rebuild
   and rerun. Result on a520f1f1: **`boundary_summary checks=226 failures=0`**,
   `P04-D boundary harness PASSED` (`p04d/p04d_boundary_a520.log.txt`), reproduced
   via the script from the committed evidence copy (`compile_rc=0 run_rc=0`).
   Coverage (10 groups):
   - **level_data**: manager absent / count 0/3/10 vs cooked levels 1–5; index
     `INT32_MIN`, −1, 0, 6, `INT32_MAX` → null; index 1/5 valid; default
     current level = level 1.
   - **round_clamp**: L1 (`FamAlcoholMax` 6/12/18, base 10) request
     `INT32_MIN`→R3 18, −5/−1/0→R1 6, 1/2/3/4/`INT32_MAX` clamp; L5 99 rounds
     (R1 6, base 50, R11+ override 60, R99 alcohol 258) with 100/`INT32_MIN`/
     `INT32_MAX`; override semantics: 0/negative ignored, 1 and `INT32_MAX`
     used; empty rounds → default round internal 0/table 0/alcohol 10/override
     0, cost base falls back to level base (`42`, `-13` passthrough); 1-round
     level clamp at both int32 extremes.
   - **difficulty**: manager absent → hard false, default multiplier 1.0;
     level 5 of 5 → hard true, multiplier 1.5; level 4 of 5 → false; count 1
     index 1 → false; explicit `hard_flag` forces hard; count 0 index 0 → false.
   - **alcohol_max**: missing/absent/out-of-range level → fallback 12; L1
     6/12/18 natural, hard 9/18/27; L5 naturally hard (R1 6→9, R2 7→10, R3
     8→12, R4 9→13 — native double RNE of 10.5/13.5, R99 258→387); round_index
     99 clamp and `INT32_MAX` wrap; −1 → R1.
   - **free_reroll**: 0 default; negative sum clamp 0; `INT32_MAX+1` wraps
     negative → 0; `INT32_MAX` exact; `INT32_MIN+INT32_MIN` wraps 0; 3+4=7.
   - **lookups**: null table/missing id/0 → −1; L1 item1=100, item5=50; L2
     ordered combo (8,9)=210 and (1,19)=210, reversed (9,8)=−1, partnerless /
     random pair (0,0)=−1; L1/L5 have no combos; costs tables 0/6/`INT32_MIN`
     null.
   - **table_level**: no manager → table/resolve return level index; final
     level with end flag → count−1 (4); without flag or when end-round guard
     misses → round table (3); strict `internal > threshold`: 12>11 promote,
     12>12 not, 2>1 promote, 2>2 not, internal 1 never promotes, 4>3 promote,
     threshold `INT32_MAX`/`-1`; non-last level never promotes; count ≤1 guard.
   - **reroll**: base 10 fallback; first call delta/cost 0 and cache set; D1
     no-store cached max stays 5 across calls (second delta 2 cost 20); negative
     count clamp 0; invalid level fallback base 10; epoch mismatch resets delta
     0 and stores epoch/count; same-epoch delta and unchanged cached max; free
     rerolls subtract from delta (free=1: count 6 delta 3 eff 2 cost 40);
     count < cached resets cached=count; stale negative cached max gives delta
     5 cost 50; int32 delta wrap (`INT32_MAX − INT32_MIN` → −1 clamp 0);
     `price_scale` 0 → cost 0, 0.5 → cost 30; L5 hard base 50, drink
     multiplier 1.0.
   - **rule_change**: epoch mismatch resets change_count; L1 single lookup
     item5=50 (`used_single_lookup=true`); missing item → base escalation
     (count+1)*base=10; `change_count=INT32_MAX` wrap → 0; `change_count=-2`
     clamp → 0; manager absent → level 0 / base escalation 3*10=30; combo
     cache `INT32_MIN` treated as missing (no lookup, cost 0); combo flag on
     no-combo L1 → single lookup 50; L2 combo miss with existing single (1,5)
     uses base escalation 2*20=40 (not single, D3); L5 R31 resolved table 2:
     combo (8,9)=210, combo miss base override 60; pay: coin 10 − cost 50 =
     −40 allowed, `INT32_MIN` coin underflow clamps `INT32_MIN`, change_count
     `INT32_MAX+1` wraps `INT32_MIN`, price_scale 0 cost 0 coin unchanged 123.
   - **hud**: no manager → round_count 0, name "", alcohol 12, base 10,
     preview 0, round_number 1; L5 R99 → round_count 99, name
     `DA_GameLevel_05`, internal 12, table 4, resolved 4, alcohol 387, hard
     true, base 60; fresh epoch preview 0, matching epoch preview 120;
     round_index `INT32_MAX` → round_number wraps `INT32_MIN`.
3. **Harness self-check.** The first run failed 5 of 224 checks; all five were
   wrong expectations in my harness, not module defects: two groups carried
   over `hard_flag=true` from a previous sub-case; I assumed half-up
   9×1.5=14 where native double RNE gives 13 (confirmed by committed vector
   `L5_R4_natural` expected=13); I assumed coin floors at 0 where the module
   allows negative coin down to `INT32_MIN` clamp; and I assumed a fresh-epoch
   HUD preview without setting the epoch cache. Expectations were corrected
   and underflow/epoch cases added; 226/226 pass. This shows the harness
   detects mismatches and the expectations are grounded in native/vector
   evidence.
4. **Gaps / limits.** Host-only (Windows x86-64 MinGW build); no PS4 console
   run in this row. My ctest scope was the 9 p87/Fam/bar targets (the owner's
   full 198/198 run was not repeated here). The boundary harness covers the
   exposed module API, not NaN/Inf `price_scale`. The 30 legacy
   `fam_skill_runtime` divergences from `a57 --cpp-check` belong to the legacy
   API; the a43 module handles them natively and is what P04-D exercises.

## Changes

- Added `reports/helpers/par04-agent-45.md` (this report).
- Added `reports/evidence/par04/agent45/` (index `README.md`): P04-C matrices
  and scripts (`p04c/`), P04-D build/ctest/boundary harness and runner
  (`p04d/`), and selected tool logs (`logs/`). Text/JSON/small scripts only;
  no game binaries, no secrets, no product files.
- No changes to `src/`, `tests/`, `tools/`, `data/` or pins; branch
  `agent-45/help-par04` created from `origin/main` `b4908bf5` via
  `python bin\ps4-git.py start-task 45 par04 --helper`.

## Verification

All commands run from the pinned candidate worktree `work/cand_a520` (a520f1f1)
or its host build, unless noted. Logs are in
`reports/evidence/par04/agent45/logs/`.

| Check | Command | Result |
|---|---|---|
| Candidate advance identity | `git diff --stat 2c594d42 a520f1f1 -- src/gameplay tests/gameplay tools/gameplay tools/rev analysis/gameplay data/gameplay docs/gameplay reports/tasks/p87.md` | empty (0 bytes); full diff 41 non-p87 files |
| p87 slice presence | slice/matrix scripts (`p04c/scripts/`) | 59 slice files, 0 missing in cand; 23/23 added identical; 44 same / 15 evolved vs p87 head; 58/59 vs 5ad; 59/59 vs 4bf |
| Artifact pins | `pins_verify.py` | 6/6 p87 JSONs match claimed sha256/size in p87 head/5ad/cand |
| fam data audit | `python tools\gameplay\p16_agent59_fam_data_audit.py` | rc0 `checks=22 failures=0` |
| a11 static probe | `python tools\rev\p87_agent11_level_cost_probe.py --check` | rc0 `CHECK OK`, checks=16, sha `f3ef6b23…` |
| a39 native vectors | `python tools\rev\p87_agent39_level_cost_native.py` | rc0 `CHECK OK`, 875 vectors, mismatches=0, sha `8a362f74…` |
| a41 verifier (native) | `python tools\gameplay\p87_agent41_verify.py --repo work\cand_a520 --build-dir work\par04_a45\hostbuild` | rc0, check_calls=9, equal_assertions=140, failed=0, vectors=11744, failed_vectors=0, transcript sha `8d00b1b4…` |
| a41 verifier (no native) | same with `--no-native` | rc0, 7 checks, 118 assertions, 0 failed |
| fam conformance | `python tools\gameplay\p87_fam_level_conformance.py` | **rc1** stale `levels.json` pin (`a5c8bc3e` vs `51dc316c`) |
| a43 vectors | `python tools\gameplay\p87_agent43_level_state_vectors.py` | **rc1** stale `levels.json` pin |
| a57 native | `python tools\rev\p87_agent57_level_cost_native.py --check` / `--cpp-check` | **rc1** stale `levels.json` pin |
| a1 contract | `python tools\gameplay\p87_agent1_state_contract_verify.py --check` | **rc1** stale 5 wiring pins (evidence keys `failures`/`ok`/`wiring_audit`); passes on p87 head (`ok=true`, 5192 state rows) |
| scratch pin refresh | scratch copy only: fam_conf/a43/a57 `--write` | rc0 each; same counts, JSON differs only source-hash leaf; sha `9107e40a…` / `543df830…` / `287511b7…` |
| target build on a520 | ninja 9 targets (log `p04d/p04d_build_a520.log.txt`) | rc0 |
| targeted ctest on a520 | `ctest --test-dir hostbuild -V -R "<9 targets>"` | **9/9 passed, 0 failed** (1.00 s); counts in P04-D table |
| boundary harness | `p04d_boundary_test.exe` and `run_boundary.ps1` from committed evidence | **226/226 checks, 0 failures**, 10 groups; rerun `compile_rc=0 run_rc=0` |

Environment: Windows host, MinGW-w64 g++ 14.2.0, CMake/Ninja host build,
Python 3.12.10 with `capstone==5.0.7 pefile==2024.8.26 unicorn==2.1.4` (needed
by a11/a39/a57 and matching a57's pin); original cache restored with
`python bin\ps4-fetch.py ensure` (zip sha256 verified).

## Handoff / Next steps

1. **Owner agent-27:** consolidate P04-C (PASS_WITH_MISMATCHES) and P04-D (host
   PASS) for the candidate pinned at `a520f1f1`; evidence index at
   `reports/evidence/par04/agent45/README.md`. Candidate `a520f1f1` is the
   verified pin; `2c594d42` results carry forward unchanged for p87.
2. **Stale pins — FIXED/OPEN status:** levels.json pin refresh (fam_conf, a43,
   a57, test cpp:642) plus WeightScaling enum are tracked by `fix07` on main
   `b2ebf335` (not yet in this candidate branch; I did not edit product pins).
   The 5 stale wiring pins in `p87_agent1_state_contract_verify.py` (and its
   evidence JSON) are **OPEN** — refresh `PINS_WIRING` on the integrated tree
   or route a follow-up fix, then rerun `--check`.
3. **After fix07 lands:** re-run fam_conf / a43 / a57 / a1 `--check`; expected
   rc0 and regenerated JSONs differing only in source hashes. Re-run the 9
   ctest targets to confirm `p87_agent43_fam_level_state_tests` still 4075/0
   with the refreshed test pin.
4. **Integrator (P04-C note):** p87 slice is present only in the candidate
   branch, not on main or tag `35e15dee` (46 missing / 13 diff on those refs).
   Ensure the final merge carries the candidate tree, not main.
5. **P04-A/E owners:** `a57 --cpp-check` reports 30 classified legacy
   `fam_skill_runtime` divergences vs native; the a43 module implements native
   single-lookup, combo −1 fallback, int32 wrap and overflow semantics (my
   boundary harness verifies those). Use this when reconciling P04-A/E.
6. **Remaining gaps:** PS4 console execution/profiling of these paths PENDING
   (host-only evidence); boundary harness does not test NaN/Inf price scale;
   full 198-test ctest belongs to the owner's consolidated run.
