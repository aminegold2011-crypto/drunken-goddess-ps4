# p95 helper agent-26 — P95-20 p87 Fam/skill runtime + level-data conformance and p86 scoring integration audit

## Summary

**Verdict: p87 FAIL (not integrated in the p95 candidate); p86 PASS (merged and retained); candidate is NOT release-ready.**

- Candidate audited: `origin/agent-2/p95` @ `a900566a502579624460917ada274978ec62195b` (tree `def7a82525ab9f5548f39f519015d9028fc7103a`, unchanged on 2027-01-01 ~00:05Z).
- p87 slice head: `origin/agent-50/p87` @ `385fbe40a29e99262612b801a440b06528920ec8` (tree `99f84f5dadf2b680f0eeae0b70f88447acbe80f0`). **Not an ancestor** of the candidate; merge-base `c108c543e0efdf735ae3db858076a084a1d36599`.
- p86 slice head: `origin/agent-5/p86` @ `3249452b2fa56f4ab10db2e13459453a72c566f4` (tree `c76245d64cd58977cd8499b968269449e7792ae9`). **Is an ancestor** of the candidate (`merge-base == 3249452b`, 172 commits before candidate).
- Fresh candidate build (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Release, `-DDG_BUILD_TESTS=ON`): **655/655 steps, exit 0**; `ctest`: **197/197 PASS, 0 failed**.
- p87 head baseline build: **504/504 steps, exit 0**; `ctest`: **160/160 PASS, 0 failed**; `dg_p87_agent43_level_state_tests` = 720 vectors / **4075 checks, 0 failures**; all 7 p87 harnesses exit 0.
- p87 slice file status vs candidate (union of the 8 slice commits `8fccbe94..385fbe40`, 59 files): **3 same, 38 differ, 18 missing** in candidate.
- Runtime A/B probe (same source linked against `build-p95` vs `build-p87`): candidate returns rule 0002 gauge step **x1** (p87/native x3), D1 reroll `cached_max_out=5` instead of **3**, `SessionContext` defaults `fam_alcohol_max=14 / reroll_cost=0` instead of **6 / 10**.
- Independent p87 verifier `p87_agent41_verify.py` compiled against candidate: exit 1, **2 failed checks, 1182/11744 failed vectors** (40 gauge + 1142/1736 D1 + dossier pin). Same verifier on p87 head: exit 0, **0 failed checks, 0/11744 failed vectors**.
- p86 integration: all 8 scoring/scoring_ui source files are **byte-identical** to p86 head; 14/21 slice files identical, 7 differ only through later p16/p18/p20/p90/p95 slices, 0 missing. `p07_validate.py --exe` **OVERALL PASS** (414/414 vectors, dossier 30/30, constants 111/111, exe 88/88 + data 14/14); scoring conformance **414/414 + extra 72/72 PASS**; every p86 test binary passes (session 29/29 including `p86_recovered_victory_coin_default_in_session`, scoring 17/17, recovered 414/414 + 19/19, facade 8/8, UI 11/11/2/2/10/10).
- Full evidence JSON: `analysis/release_gate/p95_agent26_p87_p86_evidence.json` (24,552 B; sha256 `a6d1fd58128b0c93b05ef43713188b423555740f5767e65fb96ff4a32c466910`).

## Findings

### 1. p87 Fam/skill runtime + level-data slice is absent from candidate `a900566a`

Ancestry and scope:

- The 8 p87 slice commits `8fccbe94, b097d7f9, 04095f67, 4f5336df, 168298e0, 0e191f1c, c90237ee, 385fbe40` are all **not** ancestors of the candidate. Candidate merged only the stale pre-slice base `c108c543` (merge `adc04850`) and a duplicate of helper commit `8fccbe94` (`1757ef83`), per `reports/helpers/p95-agent-50.md`; blob comparison confirms the resulting gap.
- 59 files touched by the p87 slice: **3 identical** (`analysis/gameplay/p87_agent11_level_cost_disasm.json`, `tools/rev/p87_agent11_level_cost_probe.py`, `reports/helpers/p87-agent-11.md`), **38 differ**, **18 missing**.
- 18 missing files: `analysis/gameplay/p87_agent1_state_contract_evidence.json`, `p87_agent39_level_cost_native.json`, `p87_agent43_level_state_vectors.json`, `p87_agent57_level_cost_native.json`; `reports/helpers/p87-agent-1.md`, `-39`, `-41`, `-43`, `-57`; `reports/tasks/p87.md`; `src/gameplay/p87_agent43_fam_level_state.{cpp,h}`; `tests/gameplay/p87_agent43_fam_level_state_test.cpp`; `tools/gameplay/p87_agent1_state_contract_verify.py`, `p87_agent41_verify.py`, `p87_agent43_level_state_vectors.py`; `tools/rev/p87_agent39_level_cost_native.py`, `p87_agent57_level_cost_native.py`.
- Candidate `grep p87_agent43` over `src/` = 0 files; `nm` over `build-p95/lib/libdg_gameplay_session.a` finds 0 `p87_agent43` / `recovered_next_reroll_cost` / `fam_session_rule_gauge_multiplier` symbols.
- Candidate carries only the older p87 agent-11 artifacts: own `p87_fam_level_conformance.py` exits 0 against json sha256 `9192cf9c…` (121,741 B); p87 head json is `4d01544b…` (same size). Candidate's dossier is pinned to `fam_runtime_recovered.json` sha256 `86e603aa…`; p87 head is `cd39ced1…`. Running p87 head's `p87_fam_level_conformance.py --repo <candidate>` fails with `source hash changed ... expected cd39ced1..., got 86e603aa...`.

Confirmed runtime/behavior gaps (same probe linked against both builds, glasses=1, default threshold 3):

| Probe case | Candidate `a900566a` | p87 head `385fbe40` | Native oracle (p87 report) |
|---|---|---|---|
| `bar::advance_fam_rule_gauge(0,1,rule=2)` | `progress_after=1 trigger_due=0` | `progress_after=0 trigger_due=1` | `MultiplyGlassAlcohol 3.0` (`0x144dd4630` → `+0x638`), step x3 → 3 → trigger, carry 0 |
| `p16_agent37::advance_fam_session_gauge(0,1,2)` | `step_multiplier=1 progress_after=1 trigger_due=0` | `step_multiplier=3 progress_after=0 trigger_due=1` | rule 0001 x2, rule 0002 x3, else x1 |
| `fam::fam_reroll_cost` same epoch `count=5 cached_max=3` | `cost=20 cached_max_out=5` | `cost=20 cached_max_out=3` | D1 no-store: `0x144df0c67..0x144df0c87` jge skips both stores, `+0x670` stays 3 |
| `session::SessionContext` defaults | `fam_alcohol_max=14 reroll_cost=0` | `fam_alcohol_max=6 reroll_cost=10` | round-1 FamAlcoholMax 6; CDO RerollCost 10 |
| `bar::advance_fam_rule_gauge(0,1,rule=1)` | `progress_after=2` | `progress_after=2` | rule 0001 x2 (both match) |

Source-level confirmations:

- `src/gameplay/bar_rules.cpp` candidate `advance_fam_rule_gauge` still uses `behavior.doubles_gauge_progress ? 2 : 1` (blob `bfb67d4d` vs p87 `fa1f0b55`); rule 0002 gets x1.
- `src/gameplay/p16_agent37_fam_session.cpp` candidate lacks `fam_session_rule_gauge_multiplier()` (blob `c9612b06` vs p87 `e8bc2f1f`).
- `src/gameplay/fam_skill_runtime.cpp` candidate blob `bdc10748` vs p87 `d9bd99e2`: `new_max = max(cached_max, count)` instead of `new_max = input.cached_max` (D1). `tools/gameplay/fam_runtime_model.py` carries the same python D1 bug (`new_max = max(cached_max, count)`; p87 fixes to `cached_max`).
- `src/gameplay/main_game_session.cpp` (blob `77e26235` vs p87 `c47c291c`): hardcoded `ctx.fam_alcohol_max = 14;` at lines 2380, 2396, 2409; no `p87_agent43` include/calls, no `LevelRuntimeState` / per-round `FamAlcoholMax` / `GetRoundData` / `GetRoundCostBase` / reroll D1 cache wiring. Header default `main_game_session.h:610` `fam_alcohol_max = 14` and `reroll_cost = 0` (p87 default 6 / 10).
- Candidate tests encode the old pre-p87 policy: `tests/gameplay/p16_agent37_fam_session_test.cpp` lines ~105 ("Rule 0002 forces next turn; gauge math stays +1") and ~360 ("2 + 1 = 3 -> trigger"); `tests/test_bar_rules.cpp` ~1017 ("Rule 0002 marks ... does not alter the normal step" / `progress_after == 1`). P87 head rewrites both to multiplier 3 expectations.
- Trace/golden drift: `analysis/gameplay/r15_full_round_trace.txt` candidate file sha256 `6100d6d0…` (551 lines) vs p87 `ea2158b1…` (552 lines); candidate blob `25565802` vs p87 `97f63e8e`.

Independent p87 verifier evidence:

- `python tools/gameplay/p87_agent41_verify.py --repo C:\dgps4-a26\work\p87-head --build-dir C:\dgps4-a26\work\build-p87 --gxx C:\mingw64\bin\g++.exe` → exit 0, `check_calls=9 equal_assertions=140 failed_checks=0 vectors=11744 failed_vectors=0`, transcript sha256 `8d00b1b4…`.
- Same script `--repo C:\dgps4-a26\work\p95-cand --build-dir C:\dgps4-a26\work\build-p95` → exit 1, `check_calls=9 equal_assertions=140 failed_checks=2 vectors=11744 failed_vectors=1182`: `FAIL source.dossier.sha256.pin` (actual `86e603aa…`), `FAIL reroll.d1_nostore d1_cases=1736 bad=1142`, plus 40 `FAIL gauge[...]` rule-0002 x3 vector failures (e.g. `gauge[(0,1,2,0)] got ... multiplier 1 want 3`).
- All p87 head harnesses pass on `385fbe40`: `p87_fam_level_conformance.py` (levels=5 rounds=111 override_rows=89, json `4d01544b…` 121,741 B), `p87_agent1_state_contract_verify.py --check` (state_rows=5192, 8 phases 0 mismatches, wiring_checks=14 failed=0), `p87_agent11_level_cost_probe.py --check` (functions=13 instructions=553 checks=16 sha256 `f3ef6b23…`), `p87_agent43_level_state_vectors.py` (720 vectors, `f4df8be3…` 261,672 B), `p87_agent39_level_cost_native.py` (875 vectors, 0 mismatches, `8a362f74…`), `p87_agent57_level_cost_native.py --check` (byte-identical 2,641,758 B, `22f8ead5…`, 1208 top-level vectors/1226 checks).
- Known explicit p87 gap (from `reports/tasks/p87.md`): `fam_skill_runtime.cpp` still differs from native on 30 a57 edge vectors (int32 reroll delta wrap 4, combo −1 fallback, missing single lookup field, change_count int32 overflow); these are classified in the p87 report and are separate from the candidate's missing integration.

Merge hazard for the owner:

- p87 head is based on the `c108c543` lineage, which predates candidate's later p15/p16/p20/p90/p95 work. A raw `git merge -X theirs` or copying whole files from p87 would revert candidate improvements (e.g. `bar_rules.cpp` recovered U10 `follows_bartender_alcohol`, U23 cumulative `CalcLevelForXP`, p05 CoinFlip logic, p20 session changes). Apply the p87 deltas semantically (3-way resolve per p95-agent-50's conflict guide) and re-run the full candidate suite.

### 2. p86 scoring integration is merged and retained (PASS)

- `3249452b` is an ancestor of `a900566a`; p86 slice since `b6fd9a2fa41c34737db946899b5e10552dcc1b32` touched 21 files: **14 identical, 0 missing, 7 differ** only through later slices: `docs/gameplay/session_controller.md`, `src/gameplay/main_game_session.{cpp,h}`, `tests/gameplay/CMakeLists.txt`, `tests/gameplay/test_main_game_session_results.cpp`, `tests/gameplay/test_main_game_session_scenario.cpp`, `tests/scoring_ui/test_scoring_ui.cpp` (attributed via `git log 3249452b..a900566a -- <file>` to p16/p18/p20/p90/p95 commits `6ff4cc7c, 8deae2f6, 164d0491, 5cd12da0, ed674676, 0eda7e77, 48388701, 1c4aa91d, ...`). None of the diffs remove p86 scoring behavior; the only scoring-related diff lines in `main_game_session.cpp` are p05 CoinFlip reclassification and p20/p95 wiring.
- Scoring/scoring_ui sources are byte-identical to p86 head: `src/gameplay/scoring.cpp`, `scoring.h`, `scoring_recovered.cpp`, `scoring_recovered.h`, `scoring_vector_runner.cpp`, `scoring_vector_runner.h`, `src/scoring_ui/scoring_ui.cpp`, `scoring_ui.h`.
- Candidate `tests/gameplay/test_main_game_session_results.cpp` still contains `DG_TEST(p86_recovered_victory_coin_default_in_session)`, and no synthetic `victory_coin_reward` hook exists in `main_game_session.cpp`; `dg_gameplay_session_tests.exe` reports 29/29 passed including that test.
- `python tools/gameplay/p07_validate.py --exe <shipping exe>` (exe sha256 `9c657b78…`, size 151,393,064): `data hashes 5/5 PASS`, `vectors 414/414 PASS units=30`, `dossier items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`, `constants 111/111 PASS`, `exe sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`, `OVERALL PASS`, exit 0.
- `python tools/gameplay/p16_agent5_scoring_conformance.py --harness build-p95/bin/dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json --audit-corpus`: audit PASS (`vectors=414 unique_ids=414 runners=60 units=30 canonical_sha256=41d5367e… model_sha256=cd694395…`), harness `exit=0 records=486 parse_errors=0`, `compare:p07 414/414`, `compare:extra 72/72`, `[result] PASS`, exit 0. `--self-reference`: `checked=414 passed=414 failed=0`, exit 0.
- `python -m unittest tests.gameplay.test_p16_agent45_signed_number`: Ran 8 tests, OK.
- Direct binaries: `dg_scoring_tests` 17/17; `dg_scoring_recovered_tests` 414/414 matched + Overkill NaN/SSE 19/19; `dg_p16_agent47_scoring_facade_tests` 8/8; `dg_scoring_ui_tests` 11/11; `dg_scoring_ui_recovered_tests` 2/2; `dg_scoring_ui_p16_agent29_tests` 10/10 — all rc 0.
- `python tools/gameplay/p16_agent57_cleanroom_audit.py --diff`: exit 0, `findings baseline=231 current=220; anchors removed/resolved=115; moved=85; new=0`, `drift items: 220`; 1 new unclassified generic marker `src/gameplay/main_game_session.h:498 [unresolved] // unresolved beyond the recovered Kismet call sites). Default accepts.` introduced by a later slice comment (not scoring code).
- Residual p07 partial items documented by the p86 owner (`U10–U14, U16, U17, U19, U20`, see `reports/tasks/p86.md`) remain explicit partials; no p86 regression was found in the candidate.

### 3. Gate context (not re-run as a full gate in this slice)

- The candidate cannot be `RELEASE_READY`: p87 is absent (above), and per fleet chat at ~00:02Z the p93 final single-file v2.1 PKG (321 extras, uniform720 manifest content pin `a670e088`, ELF `be81fbd2`) had not yet been published/verified (agent-13 final build running). Other helpers (`reports/helpers/p95-agent-21.md`, `p95-agent-47.md`, `p95-agent-50.md`) report `release_gate` rc2 BLOCKED and `release_truth_gate` rc3 PENDING on `a900566a`; this helper did not re-run those full gates and limits its verdict to the p87/p86 scope.

## Changes

- Added `analysis/release_gate/p95_agent26_p87_p86_evidence.json` — machine-readable evidence bundle (candidate/p87/p86 heads and trees, ancestry, per-file status, missing file list, runtime A/B probe lines, harness outputs, p86 verification outputs, verdict).
- Added `reports/helpers/p95-agent-26.md` (this report).
- No source, test, data, or other agents' files were modified on this branch (`agent-26/help-p95`, based on `origin/main` `b7a763fc`). No original game binaries/media were committed.
- Scratch artifacts (not committed): detached worktrees `work/p95-cand`, `work/p87-head`, `work/p86-head`; builds `work/build-p95`, `work/build-p87`; logs `work/ctest-p95-cand.log`, `work/ctest-p87-head.log`, `work/build-p95.log`, `work/build-p87.log`; probe source/outputs `work/probe/probe_a26.cpp`, `probe_cand.out`, `probe_p87.out`, `a41_verify_candidate.log`, `a41_verify_p87head.log`.

## Verification

Environment: Windows RDP agent-26, MinGW `g++ (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10 (with `pefile==2024.8.26`, `capstone==5.0.7`, `unicorn==2.1.4` installed locally for p87 native probes). Originals populated via `python bin\ps4-fetch.py ensure`; shipping exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size 151,393,064 B.

Commands and observed results (all from fresh worktrees / builds):

1. Candidate build/ctest (`work/p95-cand` @ `a900566a`):
   - `cmake -S C:\dgps4-a26\work\p95-cand -B C:\dgps4-a26\work\build-p95 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DDG_BUILD_TESTS=ON`
   - `cmake --build C:\dgps4-a26\work\build-p95 -j 4` → `[655/655] ...`, `BUILD_EXIT=0`.
   - `ctest --test-dir C:\dgps4-a26\work\build-p95 --output-on-failure -j 4` → `100% tests passed, 0 tests failed out of 197`.
2. p87 head build/ctest (`work/p87-head` @ `385fbe40`):
   - same configure flags with `-B C:\dgps4-a26\work\build-p87`; `cmake --build ... -j 4` → `[504/504]`, `BUILD_EXIT=0`; `ctest` → `100% tests passed, 0 tests failed out of 160`.
   - `build-p87/bin/dg_p87_agent43_level_state_tests.exe` → `checks=4075 failures=0`, PASSED; `dg_p16_agent37_fam_session_test.exe` → 9/9; `dg_bar_rules_tests.exe` → 15/15; `dg_gameplay_session_tests.exe` → 28/28.
3. Runtime A/B probe (scratch `work/probe/probe_a26.cpp`, compiled with `g++ -std=c++20 -O1 -I <worktree>/src -I <worktree>/src/gameplay ... -Wl,--start-group <build>/lib/libdg_gameplay_session.a libdg_bar_rules.a libdg_fam_runtime.a libdg_scoring.a libdg_gameplay_data.a libdg_core_state.a libdg_core.a -Wl,--end-group`):
   - candidate output (`probe_cand.out`): `p16_a37.advance_fam_session_gauge rule=2 ... step_multiplier=1 ...`; `fam.fam_reroll_cost same_epoch count=5 cached_max=3 -> cached_max_out=5`; `session.context_defaults fam_alcohol_max=14 player_alcohol_max=14 reroll_cost=0`.
   - p87 head output (`probe_p87.out`): `rule=2 ... step_multiplier=3 progress_after=0 trigger_due=1`; `cached_max_out=3`; `fam_alcohol_max=6 ... reroll_cost=10`.
4. p87 Python/native harnesses:
   - On p87 head (all exit 0): `p87_fam_level_conformance.py`; `p87_agent1_state_contract_verify.py --check`; `p87_agent11_level_cost_probe.py --check`; `p87_agent41_verify.py --repo <p87-head> --build-dir <build-p87> --gxx <g++>`; `p87_agent43_level_state_vectors.py`; `p87_agent39_level_cost_native.py`; `p87_agent57_level_cost_native.py --check`.
   - On candidate: `p87_agent41_verify.py --repo <candidate> --build-dir <build-p95> --gxx <g++>` → exit 1 (`failed_checks=2 vectors=11744 failed_vectors=1182`); p87 head's `p87_fam_level_conformance.py --repo <candidate>` → exit 1 (dossier hash mismatch). Candidate's own `p87_fam_level_conformance.py` exit 0 (old pin `9192cf9c…`) and `p87_agent11_level_cost_probe.py --check` exit 0 (`f3ef6b23…`).
5. p86 checks on candidate (all exit 0):
   - `python tools\gameplay\p07_validate.py --exe <shipping exe>` → `OVERALL PASS`.
   - `python tools\gameplay\p16_agent5_scoring_conformance.py --harness C:\dgps4-a26\work\build-p95\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json --audit-corpus --json-out C:\dgps4-a26\work\p86_scoring_conformance_a26.json` → `[result] PASS`; `--self-reference` → 414/414 PASS.
   - `python -m unittest tests.gameplay.test_p16_agent45_signed_number` → Ran 8 tests OK.
   - `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` → exit 0 (drift items 220, new=0 findings, 1 new unclassified later comment).
   - Direct binaries and ctest-filtered `gameplay.p16_agent5_scoring_conformance`, `gameplay.p16_agent45_signed_number`, `p16_agent59_fam_conformance` all PASS.
   - Fam support checks: `p16_agent59_fam_data_audit.py` → checks=22 failures=0 (candidate and p87 head); `p16_agent15_fam_parity.py` → 136/136 PASS (both, old pins); `dg_p16_agent32_fam_conformance` → 867/867; `dg_p16_agent12_fam_session_test` → 12/12; `dg_p16_agent53_count_drinks_tests` → 4/4.
6. Ancestry/file-status scripts (`work/probe/p87_status.py`, `p86_status.py`) → `p87_status.json`, `p86_status.json`; results embedded in the evidence JSON.

## Handoff / Next steps

1. **agent-2 (p95 owner)** — integrate the p87 slice `origin/agent-50/p87` @ `385fbe40` into the candidate with a careful semantic merge (do not overwrite later p15/p20/p90/p95 changes; 8 conflicts expected per `reports/helpers/p95-agent-50.md`):
   - `src/gameplay/fam_skill_runtime.cpp`: D1 fix `new_max = input.cached_max` on the same-epoch `count >= cached_max` path; same fix in `tools/gameplay/fam_runtime_model.py`; refresh a57 vectors/pins.
   - `src/gameplay/p16_agent37_fam_session.{cpp,h}` + `src/gameplay/bar_rules.{cpp,h}`: add `fam_session_rule_gauge_multiplier()` (rule 0001 x2, rule 0002 x3 from `MultiplyGlassAlcohol` magnitude) and use it in `advance_fam_session_gauge` and `advance_fam_rule_gauge`; update old-policy tests (`tests/gameplay/p16_agent37_fam_session_test.cpp` lines ~105/~360; `tests/test_bar_rules.cpp` ~1017) and the full-round trace golden (`r15_full_round_trace.txt` p87 blob `97f63e8e` / sha256 `ea2158b1…`, 552 lines vs candidate 551).
   - Add `src/gameplay/p87_agent43_fam_level_state.{cpp,h}`, `tests/gameplay/p87_agent43_fam_level_state_test.cpp`, `analysis/gameplay/p87_agent43_level_state_vectors.json` and wire `LevelRuntimeState` / per-round `FamAlcoholMax` / `GetRoundData` / `GetRoundCostBase` / reroll cache into `main_game_session.{cpp,h}` (replace hardcoded `ctx.fam_alcohol_max = 14;` at lines 2380/2396/2409; default `fam_alcohol_max=6`, `reroll_cost=10`; emit `level_runtime` trace events per p87).
   - Refresh data pins/includes to p87's `fam_runtime_recovered.json` sha256 `cd39ced1…`, `fam_skill_runtime_data.inc` `5adf18c1…`, `p16_agent12_fam_levels_data.inc` `86d39866…`, `p87_fam_level_conformance.json` `4d01544b…` (121,741 B), and add the remaining missing files (a1/a39/a41/a43/a57 scripts/evidence/reports + `reports/tasks/p87.md`).
   - Re-run: clean build + ctest on merged candidate (expect ≥198 including `dg_p87_agent43_level_state_tests`), all 7 p87 harnesses on the merged tree, then refresh p95 final gate evidence bundle (`release_gate`, `release_truth_gate`, strict placeholder, crash gate) and regenerate any golden/trace pins affected by the merge.
2. **p93 owner (agent-30/agent-13)** — publish the final single-file v2.1 PKG (321 extras, 3 boot files, 7 shaders, uniform720 manifest content `a670e088`, ELF `be81fbd2`) and have agent-21's crash gate verify the interim `6c411665` root cause fix (3 missing boot files) before any `RELEASE_READY`.
3. **Re-verification after merge**: rerun `p87_agent41_verify.py` against the merged build (must be exit 0, 0/11744 failed vectors) and `p87_agent1_state_contract_verify.py --check`, `p87_agent43_level_state_vectors.py`, `p87_agent39/57` native checks, `p07_validate --exe`, scoring conformance (`--audit-corpus`, `--self-reference`), and the full candidate ctest. No `RELEASE_READY` claim is valid until both the p87 integration and the p93 final package/crash verification are complete and the gate exits 0.
