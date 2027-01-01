# par03 — P03-A: p86 scoring vectors/tests vs original exe logic, constants and tables

## Summary

Helper agent-1 executed row **P03-A** (p86 414-vector scoring corpus + scoring tests vs
the original shipping executable/cooked data) on the owner-pinned candidate
`origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69` (2027-01-01 01:51:16 +0000,
p86 tip `3249452b2fa56f4ab10db2e13459453a72c566f4` merged; canonical p95+p87 `5ad3c14a` is an
ancestor; local `origin/agent-1/help-p95` resolves to ancestor `110606d3`).

**Verdict: PASS (host/static P03-A checks on pinned candidate `2c594d42`) with explicit
BLOCKED caveats** — 0 vector mismatches across 414 p07 vectors + 72 extra vectors and 7 direct
scoring/session test binaries; original exe SHA-256/size/image-base, 88/88 function-entry
fingerprints, 14/14 rodata/data checks and 5/5 cooked-data extract hashes verified directly from
`C:\dgps4-cache\original`; 78/414 vectors independently recomputed from original extracts
(78/78 match); two native exe probes (Capstone/Unicorn emulation of original code) PASS.
Caveats: 12/30 p07 dossier items remain `partial` with 15 named blockers (no console/live runtime
capture), no independent re-derivation of every remaining formula (P03-E), and WARN findings on
thin positive polarity in 3 boolean runners and stale p86 report trace pins.

## Findings

1. **Original executable directly verified (independent PE parser in
   `reports/evidence/par03/agent-1/verify_par03_a1_independent.py`).**
   - Path: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
   - SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size `151393064`,
     image base `0x140000000` — matches p07 claims.
   - 88/88 `FUNCTION_FINGERPRINTS` `{va, entry16}` match raw exe bytes; 14/14 `EXE_DATA_CHECKS`
     rodata ranges match (default modifiers block `0x14874f600` 80 B, level param descriptor
     table `0x14793c9e0` 96 B, keys/format literals); 0 mismatches.
   - 5/5 `DATA_SOURCE_SHA256` cooked-data extracts match (`DT_PlayerLevelStatus.json`
     `f8f6cfe5…`, `main_game_rule.json` `caa7ec3e…`, `game_levels.json` `d832d43a…`,
     `skill_items.json` `c5107e1a…`, `key_items.json` `21b44582…`).

2. **Independent vector recomputation from original extracts: 78/78 matched, 0 mismatches.**
   Recomputed expected outputs without importing p07 scoring formula functions (only anchor
   claims from `p07_scoring_model.py` were imported for the PE/data-hash checks, plus the
   original JSON extracts under `analysis/gameplay/extracted/data/`):
   `get_level_row` 5, `cumulative_xp_table` 8, `calc_level_for_xp` 14,
   `get_difficulty_preview` 10, `calc_victory_coin_reward` 12,
   `apply_coin_gained_multiplier` 9, `evaluate_advance_condition` 14 (real shipped
   `DA_GameLevel_01..05` assets + key-item IDs), `make_level_params_from_row` 2,
   `make_level_up_param_diff` 4 = **78 checked, 78 matched**.
   Honest note: the first draft of my independent advance-condition recompute produced
   1 mismatch (`U15_008_eval_L3_approval_key_win0` expected `true`, recomputed `false`) because
   it wrongly applied `RequiredLevelWinCount` to a `bRequireScriptApproval` level; after
   applying the recovered branch semantics (approval levels test `script_approval`; other
   levels test win count), all 14 advance vectors matched. This was an error in my scratch
   oracle, not in the stored expected value.

3. **Full corpus/harness conformance: 414/414 + 72/72 exact, 0 mismatches.**
   - `p07_validate.py --exe` → `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
     `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`,
     `[constants] 111/111 PASS`, `[exe] sha256/size + image_base + fingerprints 88/88 +
     data_checks 14/14 PASS`, `OVERALL PASS` (exit 0).
   - `p16_agent5_scoring_conformance.py --audit-corpus` → vectors=414 unique_ids=414 runners=60
     units=30, canonical_bytes=164377, canonical_sha256=
     `41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36`, model_sha256=
     `cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264`, PASS.
     `--self-reference` → 414/414 PASS (note: this is self-consistency of the Python oracle
     against its own stored outputs, not external evidence).
   - C++ harness `dg_p16_agent5_scoring_conformance.exe` with `--vectors
     analysis\gameplay\scoring_vectors.json --extra-vectors
     analysis\gameplay\p16_agent5_extra_vectors.json`: exit 0, records=486, parse_errors=0,
     p07 414/414 exact, extra 72/72 exact, `[result] PASS`.
   - Independent raw-JSONL comparison (`compare_harness_raw.py`): 486/486 matched, 0 mismatches,
     0 parse errors, 0 extra IDs. JSON-number semantics: integer/float values compare by numeric
     value (`1` == `1.0`; C++ serializes some floats as `1`), bool distinct from number, dict key
     order ignored, list order preserved. A strict text-only comparison initially flagged 19
     `1.0`-vs-`1` formatting differences in `rule_metadata` floats, all numerically equal.

4. **Scoring/session C++ tests all green on fresh build of candidate 2c594d42.**
   - Build: clang 20.1.8, CMake 3.31.6, Ninja 1.13.2, Release, `-DDG_BUILD_TESTS=ON`;
     `ninja -C build -j 8` → 497/497 steps, exit 0.
   - `ctest --test-dir build -C Release --output-on-failure -j 8` → **198/198 passed, 0 failed**
     (36.27 s). Includes `gameplay.scoring`, `gameplay.scoring_recovered`,
     `gameplay.p16_agent47_scoring_facade`, `gameplay.p16_agent5_scoring_conformance`,
     `gameplay.p16_agent45_signed_number`, `gameplay.session_controller`,
     `gameplay.scoring_ui`, `gameplay.scoring_ui_recovered`,
     `gameplay.scoring_ui_p16_agent7_crosscheck`, `gameplay.scoring_ui_p16_agent29`.
   - Direct binaries (all exit 0): `dg_scoring_recovered_tests.exe` 414/414 matched + Overkill
     NaN/SSE 19/19; `dg_scoring_tests.exe` 17/17; `dg_p16_agent47_scoring_facade_tests.exe` 8/8;
     `dg_scoring_ui_tests.exe` 11/11; `dg_scoring_ui_p16_agent29_tests.exe` 10/10;
     `dg_gameplay_session_tests.exe` 29/29 (includes `p86_recovered_victory_coin_default_in_session`
     and `r15_full_round_scenario_golden`).

5. **Native original-exe probes (Capstone/Unicorn) PASS.**
   - `python tools\rev\p16_agent47_scoring_exe_probe.py --emulate` → static descriptor table +
     9 fingerprints + 46 tick byte anchors PASS; capstone 84 insns, anchors 37/37,
     ret@`0x144e762ba`=True; unicorn 11 scenarios / 33 ops, failed_ops=0; `PROBE PASS` (exit 0).
     Covers `Overkill_Widget_ShowStart/Hide/Tick` (`0x144e76130`) exact SSE/double/NaN
     semantics and level-parameter descriptor table (`0x14793c9e0`, LP entry 4 fallback pointer
     `0x14793caf0`).
   - `python tools\rev\p16_agent45_signed_number_exe_probe.py --emulate --require-unicorn` →
     static fingerprints 7/7 + byte anchors 54/54 + literals 5/5 + call targets 7/7 PASS;
     unicorn options_default + formatter_ctor + 13 builder scenarios / 15 ops, failed_ops=0;
     outputs `0→'0'`, `999→'999'`, `1000→'1,000'`, `1234→'1,234'`, `10000→'10,000'`,
     `1234567→'1,234,567'`, `2147483647→'2,147,483,647'`,
     `2147483648→'2,147,483,648'`, `9223372036854775807→'9,223,372,036,854,775,807'`,
     grouping=0 `1234→'1234'`; `PROBE PASS` (exit 0).

6. **Coverage / dedup / triviality audit of `analysis/gameplay/scoring_vectors.json`**
   (`audit_vector_coverage.py`):
   - 414 vectors, 414 unique IDs, 60 runners, 30 units (H1–H10, U01–U20); 594 unit tags
     (238 single-unit, 173 two-unit, 2 three-unit, 1 four-unit).
   - Dedup: 0 exact duplicate `(runner, inputs, expected)` vectors; 0 duplicate
     `(runner, inputs)` groups; 0 conflicting same-input/different-expected pairs.
   - Dossier linkage: 30 items, 414 unique referenced vectors, 0 referenced IDs missing from
     corpus, 0 unreferenced corpus vectors.
   - Triviality: 82/414 vectors expect falsy/empty results (`null` 3, `false` 40, `0` 30,
     `[]` 3, `""` 6), all as negative/error-path cases; 0 runners are all-trivial and every
     unit has at least one non-trivial expected output.
   - **WARN (thin positive polarity, 3 boolean runners):**
     `can_advance_challenge_rounds` true=1/false=9, `challenge_check` true=1/false=4,
     `is_final_level_cleared` true=1/false=2. Other boolean runners are balanced
     (`evaluate_advance_condition` 9/10, `chobi_game_level_condition` 6/8, `is_fam_overkill`
     3/5, `is_level_up_only` 2/2). Also minimum unit sizes: `U13`=1, `U20`=1, `U07`=2,
     `U11`=3 vectors. These are coverage-quality observations, not vector-value mismatches;
     boundary expansion belongs to owner P03-D.

7. **Freshness of p86 evidence vs candidate.**

   Core scoring blobs are **identical** between p86 tip `3249452b` and candidate `2c594d42`:
   `src/gameplay/scoring.h/.cpp`, `scoring_recovered.h/.cpp`, `scoring_recovered_data.inc`,
   `scoring_data.inc`, `src/scoring_ui/scoring_ui.h/.cpp`,
   `tests/gameplay/test_scoring.cpp`, `tests/gameplay/test_p16_agent47_scoring_facade.cpp`,
   `tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp`,
   `tools/gameplay/p16_agent5_scoring_conformance.py`, `tools/gameplay/p07_validate.py`,
   `p07_scoring_model.py`, `p07_vectors.py`, `analysis/gameplay/scoring_vectors.json`,
   `scoring_recovered.json`, `p16_agent5_extra_vectors.json`.

   9 p86-touched/coupled files differ in candidate due to post-p86 p87/UI/test-pin work:
   - `tests/scoring_ui/test_scoring_ui.cpp` (+87/−31): test now loads real host system sfnt
     fonts instead of embedded 5x7 fallback (test-only; fresh run 11/11 PASS).
   - `src/gameplay/main_game_session.{h,cpp}` (+99 / 400-line diff): p87 level/runtime wiring
     (P03-B/P03-C scope).
   - `tests/gameplay/test_main_game_session_results.cpp` (+130),
     `tests/gameplay/test_main_game_session_scenario.cpp` (+38):
     refreshed scenario pins 560 entries / 32 ticks / `be9a6e1aeb039f74`.
   - `analysis/gameplay/r15_full_round_trace.txt` (1093-line diff): now 560 entries, 33,305 B LF,
     SHA-256 `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`.
   - `docs/gameplay/session_controller.md`: updated to 560 entries / 32 ticks /
     `be9a6e1aeb039f74` / 33,305 B / `67354120…` / seed 12345 `59fceb22cffdb6e5`.
   - `tests/gameplay/CMakeLists.txt` (+62): adds p87 test targets.
   - `tests/gameplay/test_p16_agent45_signed_number.py` (+3/−2): comment-only pin refresh.

   Fresh trace reproduction on candidate:
   `build\bin\dg_gameplay_session_trace.exe full_round` → exit 0, 560 entries, 32 ticks,
   `hash=be9a6e1aeb039f74`, 564 stdout lines; LF-normalized content 33,305 B, SHA-256
   `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`, byte-identical to
   committed `analysis/gameplay/r15_full_round_trace.txt` (`Compare-Object` no diffs).
   `--seed 12345` → `hash=59fceb22cffdb6e5`, same 560 entries/32 ticks, 33,305 B LF.

   **Stale evidence flagged:** `reports/tasks/p86.md` (blob-identical in p86 tip and candidate —
   never refreshed by the p95 owner) still cites the pre-p87 trace: 547 entries, hash
   `9b591e95711a7b4e`, seed 12345 `2107e5fbaadcf063`, 31,956 B, SHA-256
   `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131`, and ctest 161/161.
   Current candidate is 560 entries / `be9a6e1aeb039f74` / `59fceb22cffdb6e5` / 33,305 B /
   `67354120…` / ctest 198/198 (docs/tests in candidate were refreshed; only the p86 report and
   downstream p20 pins remain stale). Also stale post-p87: p20 golden `559/f142f4ea/8b579471`
   and `tools/parity/p20_agent47_scoring_flow_audit.py` `P86_SESSION_ENTRIES=559` (P03-C
   agent-8 scope).

8. **Explicit partial/blocked p07 items (not claimed as runtime-verified).**
   Dossier summary: items 30, resolved 18, **partial 12**, blocked 0, blockers 15.
   Partial items: `H6`, `H9`, `H10`, `U10`, `U11`, `U12`, `U13`, `U14`, `U16`, `U17`, `U19`,
   `U20`. Named blockers: `B_AUDIO_ORDER`, `B_BOARD_DURATION`, `B_BP_BYTECODE`,
   `B_BUST_BRANCH`, `B_COIN_END_SEMANTIC`, `B_DIFFICULTY_FINAL_LEVEL`, `B_DIFFICULTY_SAVE`,
   `B_LEVEL_MULT_RUNTIME`, `B_OVERKILL_RUNTIME`, `B_RANK_HELPER`, `B_RANK_PERCENT_BRANCH`,
   `B_RETRY_OPTION_BYTES`, `B_RULE_UNSERIALIZED`, `B_RUNTIME_CAPTURE`, `B_SHOW_GROWTH_LEFT`.
   No PS4 console or live original-runtime capture was available/performed in this row; all
   evidence is host build/tests, static PE checks, cooked-data extracts and Unicorn emulation.

## Changes

- Added this helper report `reports/helpers/par03-agent-1.md` on branch `agent-1/help-par03`
  (branched from `origin/main` @ `eb38eb2d`).
- Added compact evidence bundle `reports/evidence/par03/agent-1/` (22 files): the three
  verification scripts (`verify_par03_a1_independent.py`, `compare_harness_raw.py`,
  `audit_vector_coverage.py`), their JSON/stdout outputs, validator/conformance/probe/test logs
  and `ctest_summary.txt`. Scripts assume they are run from a
  `<candidate worktree>/par03_a1_evidence/` directory (candidate root = `parents[1]`); they read
  the pinned candidate worktree at `C:\dgps4-a1\work\par03_a1` and the original exe/cache
  read-only.
- **No candidate source/test/vector edits were made by this helper.** All candidate code and
  data were exercised as-is at `2c594d42`.

## Verification

Environment: Windows RDP agent-1, clang 20.1.8, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10,
Capstone/Unicorn from pip; candidate worktree `C:\dgps4-a1\work\par03_a1` detached at
`2c594d427ecd8ce812937b0572227aa940326d69` (clean except untracked `par03_a1_evidence/`).

Commands run (all from `C:\dgps4-a1\work\par03_a1` unless noted) and results:

```text
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER=...\clang.exe -DCMAKE_CXX_COMPILER=...\clang++.exe -DDG_BUILD_TESTS=ON
ninja -C build -j 8
  -> 497/497 steps, exit 0
ctest --test-dir build -C Release --output-on-failure -j 8
  -> 100% tests passed, 0 tests failed out of 198 (36.27 s), exit 0

python tools\gameplay\p07_validate.py --exe
  -> [data] hashes 5/5 PASS
     [vectors] 414/414 PASS units=30
     [dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS
     [constants] 111/111 PASS
     [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
     sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
     OVERALL PASS (exit 0)

python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
  -> canonical_bytes=164377 canonical_sha256=41d5367e1d377d84856471f3e3e852f343ca1a84544c23cb2328dba36b3bdd36
     vectors=414 unique_ids=414 runners=60 units=30 model_sha256=cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264
     PASS (exit 0)
python tools\gameplay\p16_agent5_scoring_conformance.py --self-reference
  -> checked=414 passed=414 failed=0 PASS (exit 0)
python tools\gameplay\p16_agent5_scoring_conformance.py \
  --harness build\bin\dg_p16_agent5_scoring_conformance.exe \
  --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
  -> exit=0 records=486 parse_errors=0; p07 414/414 exact; extra 72/72 exact; [result] PASS

build\bin\dg_p16_agent5_scoring_conformance.exe --vectors analysis\gameplay\scoring_vectors.json \
  --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json > par03_a1_evidence\harness_raw_486.jsonl
  -> 486 lines
python par03_a1_evidence\compare_harness_raw.py
  -> expected=486 emitted=486 parse_errors=0 extra=0 matched=486/486 mismatches=0; RAW COMPARE PASS

python par03_a1_evidence\verify_par03_a1_independent.py
  -> [exe] sha_size_ok=True image_base=0x140000000 ok=True; fingerprints 88/88 data_checks 14/14
     [data] extracts 5/5 hashes match
     [vectors] independent table/anchor recompute: 78/78 matched, 0 mismatches
     VERDICT PASS (exit 0)

python par03_a1_evidence\audit_vector_coverage.py
  -> vectors=414 unique_ids=414 runners=60 units=30
     exact_dups=0 duplicate_runner_inputs=0 conflicting=0
     dossier items=30 referenced_unique=414 missing=0 unreferenced=0
     falsy/empty_expected=82/414 runners_all_trivial=0 units_no_non_trivial=0
     WARN boolean skew: challenge_check 1/4, is_final_level_cleared 1/2, can_advance_challenge_rounds 1/9 (true/false)

python tools\rev\p16_agent47_scoring_exe_probe.py --emulate
  -> static descriptor table + 9 fingerprints + 46 tick byte anchors: PASS
     capstone 84 insns, anchors 37/37, ret@0x144e762ba=True
     unicorn 11 scenarios / 33 ops, failed_ops=0: PASS; PROBE PASS (exit 0)
python tools\rev\p16_agent45_signed_number_exe_probe.py --emulate --require-unicorn
  -> static fingerprints 7/7 + byte anchors 54/54 + literals 5/5 + call targets 7/7: PASS
     unicorn options_default + formatter_ctor + 13 builder scenarios / 15 ops, failed_ops=0: PASS
     PROBE PASS (exit 0)

build\bin\dg_gameplay_session_trace.exe full_round
  -> hash=be9a6e1aeb039f74; LF-normalized 560 entries/32 ticks, 33305 B,
     sha256=67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2 == committed r15 trace
build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
  -> hash=59fceb22cffdb6e5; same 560 entries/32 ticks, 33305 B LF
```

Candidate artifact hashes (SHA-256, read from `work\par03_a1` at `2c594d42`):

```text
2bbea42d1118c1cf201acd3f193462deb74004820a304cc5fba2b7cec9c9b7e7  244126  analysis/gameplay/scoring_vectors.json
4dd09a445f1672f57a3f031dd1e77973bb3fcfad483d22ec765eb89af6aa8341   80687  analysis/gameplay/scoring_recovered.json
d730d2b71f398046c1557bc50c839e83f9a2cbc21b958c590dd059796d72fbd3   41794  analysis/gameplay/p16_agent5_extra_vectors.json
67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2   33305  analysis/gameplay/r15_full_round_trace.txt
cd6943953b9fbdfd6063a249125385cb94ef0bb43056468e88faec0769249264  110860  tools/gameplay/p07_scoring_model.py
40b76c800e531516117c625d6c35b699e10754b14e99bf9a7ac89eb0f8f1d676   96242  tools/gameplay/p07_vectors.py
96a49477918a9583d84a5d3fc3820fcd486ac0465ee595eb27597aaad8eb7f83   33884  tools/gameplay/p07_validate.py
d9296eece5d806e8ead23de5760c981a710ad249f75028e0db68b254690442f1   29402  tools/gameplay/p16_agent5_scoring_conformance.py
80140c59a9625863c6152668cedc1838a8c2301e26d73ff5ccb14a59e9ed1dfd  112331  src/gameplay/scoring.cpp
e67b79066ce3a268772deee3b9eb758d6deaab74e5e7103615a73e07518b3676   66343  src/gameplay/scoring_recovered.cpp
0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c   43299  src/gameplay/scoring_recovered_data.inc
86fca4147274bab1a113fc7e9d02a585eeebf7a0b3038aa4680af6bc2e053d8f  150847  src/gameplay/main_game_session.cpp
```

Evidence bundle (identical copies under `reports/evidence/par03/agent-1/`):
`independent_verify_report.json` `8a1afdd3…` (1220 B),
`vector_coverage_audit.json` `c4c165e6…` (5615 B),
`harness_raw_compare.json` `de14e691…` (301 B),
`ctest_summary.txt` `d382dd3a…` (2232 B),
`p07_validate_exe.txt` `b1465a75…`, `conformance_harness_414_plus_72.txt` `4becb44e…`,
`probe_agent47_scoring_exe.txt` `b13b3255…`, `probe_agent45_signed_number_exe.txt` `b24d10ea…`.

## Handoff / Next steps

- **P03-A verdict for owner agent-60:** PASS on host/static checks at candidate `2c594d42`
  (0 vector mismatches; original exe/data anchors verified); retain the BLOCKED caveats for the
  12 partial p07 items (15 blockers) and absence of live console capture.
- **Owner P03-D:** consider adding positive-truth boundary vectors for `can_advance_challenge_rounds`
  (true=1), `challenge_check` (true=1), `is_final_level_cleared` (true=1), and more cases for
  singleton units `U13` and `U20`; also exercise the `bRequireScriptApproval` win-count branch
  explicitly (U15_008 is the only approval/win-zero case).
- **Owner / integrator:** refresh or supersede stale `reports/tasks/p86.md` pins (547 entries,
  `9b591e95…`, `6100d6d0…`, ctest 161/161) to the current 560-entry / `be9a6e1aeb039f74` /
  `67354120…` / 198/198 values; P03-C agent-8 owns the stale p20 golden/audit pins.
- **P03-E (agent-57/agent-60):** independent re-derivation of the remaining 336/414 vector
  expected outputs and re-decode of the cooked extracts from the original paks would close the
  residual reliance on the p07 model; this row verified 78/414 independently.
- No candidate code changes were required or made by this helper; no merge to `main` requested
  beyond this helper branch.
