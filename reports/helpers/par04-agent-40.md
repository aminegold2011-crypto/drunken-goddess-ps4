# par04 — P04-A helper: original-vs-port parity of p87 Fam/skill & level runtime vectors

- Agent: agent-40 (helper on `par04`)
- Row: **P04-A** — run p87 Fam/skill runtime vectors on the pinned candidate and compare against original exe logic / cooked data expectations; report exact mismatch rows.
- Candidate pinned by owner: `origin/agent-2/p95` @ `2c594d42` (owner later advanced the pin to `a520f1f1`; `git diff 2c594d42 a520f1f1 -- src/gameplay data/gameplay tools/gameplay tests/gameplay analysis/gameplay tools/rev/p87_agent39_level_cost_native.py tools/rev/p87_agent57_level_cost_native.py tools/rev/p87_agent11_level_cost_probe.py` is **empty**, so all evidence below applies identically to `a520f1f1`).
- Original source of truth: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` (re-extracted on this fresh RDP with `python bin\ps4-fetch.py ensure`: 108 files, 1,195,382,739 B; zip SHA-256 verified by the tool).
- Fresh host build of the candidate: `cmake -S <cand> -B %TEMP%\opencode\par04_a40_build -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release` (rc 0) then `cmake --build ... --parallel 4` (rc 0, 658 steps). Toolchain: CMake 3.31.6, Ninja 1.13.2, clang++ 20.1.8; Python 3.12.10 with capstone 5.0.7, pefile 2024.8.26, unicorn 2.1.4 (a57 pins capstone == 5.0.7).

## Summary

**P04-A verdict: real runtime values PASS on the live module; three mismatch classes found and classified per rule 9.**

1. **Live level/Fam runtime state (`src/gameplay/p87_agent43_fam_level_state.cpp`)**: no value mismatch against recovered native expectations. Its 4075-check C++ vector test passes (`checks=4075 failures=0`), full host suite is **198/198 ctest PASS**, the real-exe Unicorn verifier `p87_agent39_level_cost_native.py` re-runs the original exe bodies for 875 vectors on the 5 cooked levels with **0 mismatches** (`CHECK OK`, evidence doc SHA-256 `8a362f74…d797515` identical to committed), and `p87_agent41_verify.py --no-native` passes 118 equal-assertions / 0 failed checks.
2. **Mismatch M1 (stale `levels.json` pin, candidate as merged)** — `p87_fam_level_conformance.py` (rc 1), `p87_agent43_level_state_vectors.py` (rc 1) and `p87_agent57_level_cost_native.py --check` (rc 1) all fail closed because they pin `data/gameplay/levels.json` SHA-256 `a5c8bc3e…f0c72c` while the candidate ships `51dc316c…1b746e`. Root cause: p95 pin refresh commit `393df311`; file content is unchanged. Scratch refresh of the pin in a copy of the tool makes the regenerated JSON/output match. **Status: OPEN → routed to `fix07`** (also P04-B finding F3, reported by agent-56; same 3 tool sites plus `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`).
3. **Mismatch M2 (legacy `fam_skill_runtime.cpp` API vs original exe)** — 832 a57 native-vs-C++ checks: 802 match, **30 classified divergences** in 4 categories (4 reroll int32-delta-wrap, 9 rule combo lookup `-1` fallback, 15 rule single-change-cost lookup not implemented in the legacy C++ API, 2 rule generic change-count int32 overflow). There are **no live callers** of the divergent legacy functions (`fam_next_reroll_cost` / `fam_rule_change_cost` are test-only); the live session path uses the `p87_agent43` module. **Status: OPEN (legacy API only) → `fix07`/legacy-API follow-up**; zero live-session impact today, but the legacy API must not be wired as-is.
4. **Mismatch M3 (runtime wiring gaps in `main_game_session.cpp`)** — the recovered rule-change cost APIs (`get_fam_rule_change_cost` / `preview_rule_change_cost` / `pay_fam_rule_change_cost`) have **0 call sites** in `src/`; `ctx.game_level_index` has **0 writes** in the session (stays 1, so levels 2–5 — reroll bases 20–50, L2–L5 skill tables, alcohol max 36–78, L5 hard modifiers — are unreachable); `handle_reroll` stacks `fam_session_spend_cost()` (MultiplyCostCoin ×2/×3) on top of native `GetRerollCost` while `SessionContext::price_scale` is never written from `active_fam_rule_id` (stays 1.0). These are the existing p95 crossreview WARNs `code.level_advance_and_rule_change_cost_wiring` and `code.reroll_cost_rule_multiplier_layer`. **Status: OPEN → owner agent-27 / route to a fix task**; not a pin fix and not patched on this helper branch.

Residual gap (honest): this pass re-ran the native-exe verifiers and the live-module vector test, but did **not** yet compile a new harness that feeds the `p87_agent39_level_cost_native.json` real-exe vector file directly into `p87_agent43` C++ API functions (see Handoff). The existing comparison chains are: a39 = real exe bodies vs cooked-data oracle; a57 = real exe bodies vs legacy C++ API; a43 test = live module vs vectors generated from the cooked dossier + native D1–D4 notes.

## Findings

### F1 — Re-run of original-exe native verifier (PASS)

`python tools\rev\p87_agent39_level_cost_native.py` (Unicorn runs of the shipping exe bodies, 5 cooked levels, 111 rounds):

```
CHECK OK analysis\gameplay\p87_agent39_level_cost_native.json: levels=5 rounds=111 vectors=875 mismatches=0
cost_scaler=26 free_reroll_accessor=6 get_current_fam_alcohol_max=279 get_current_fam_table_level=11
get_fam_rule_change_cost=47 get_reroll_base_cost=146 get_reroll_cost=44 get_round_cost_base=158 get_round_data=158
sha256=8a362f74c573a729a71f392b6a9ad3243c10d5756b1ee7ffc7b528806d797515 bytes=258555
```

The committed evidence doc and the freshly emulated run agree byte-for-byte (same size, same SHA-256), i.e. the committed p87 native vector file on the candidate is reproducible from the original exe.

### F2 — Live `p87_agent43` module vector test and full ctest (PASS)

- `dg_p87_agent43_level_state_tests.exe analysis/gameplay/p87_agent43_level_state_vectors.json` → rc 0, `checks=4075 failures=0` (groups: default_round 1, difficulty_selection 15, level_data 32, round_selection 54, single_lookup 147, combo_lookup 99, alcohol_max 123, table_level 194, reroll_sequences 22 seq/55 calls, rule_change_sequences 27 seq/46 steps, hud_snapshots 6). Committed vector doc: 261,672 B, SHA-256 `f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a`.
- `ctest --test-dir %TEMP%\opencode\par04_a40_build --output-on-failure -j4` on the fresh build: **100% tests passed, 0 tests failed out of 198** (46.12 s), including `dg_fam_runtime_tests`, `dg_fam_integration_tests`, `gameplay.p16_agent59_fam_conformance`, `gameplay.p16_agent32_fam_exe_conformance`, `gameplay.p16_agent37_fam_session`, `gameplay.p87_agent43_level_state_tests`.
- `python tools\gameplay\p87_agent41_verify.py --no-native` → rc 0, `check_calls=7 equal_assertions=118 failed_checks=0 vectors=0 failed_vectors=0` (pins raw cooked dossier `d832d43a…`, dossier `cd39ced1…`, levels `51dc316c…`, deck include `86d39866…`, catalog include `5adf18c1…`).
- `python tools\rev\p87_agent11_level_cost_probe.py --check` → rc 0, 13 functions / 553 instructions / 16 checks / 101,826 B SHA-256 `f3ef6b23…32572`, `CHECK OK`.

### F3 — Mismatch M1: stale `levels.json` pin fails 3 p87 tools as merged (OPEN → fix07)

Candidate file hash on disk: `data/gameplay/levels.json` 31,352 B SHA-256 `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`; raw cooked extraction `analysis/gameplay/extracted/data/game_levels.json` 31,339 B SHA-256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`. The three tools pin `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c` (pre-`393df311` value; content identical):

| Tool | Result on candidate 2c594d42 | Evidence |
|---|---|---|
| `tools/gameplay/p87_fam_level_conformance.py` | rc 1: `source hash changed for data/gameplay/levels.json: expected a5c8bc3e…, got 51dc316c…` | `01_fam_level_conformance_check.txt` |
| `tools/gameplay/p87_agent43_level_state_vectors.py` | rc 1: `data/gameplay/levels.json hash changed: 51dc316c… != a5c8bc3e…` | `02_a43_vectors_check.txt` |
| `tools/rev/p87_agent57_level_cost_native.py --check` | rc 1: `pinned input changed: normalized levels.json … 51dc316c != a5c8bc3e` | previous-season run captured; same pin at line 134 |

Scratch verification (copy of the tool with only `REPO_ROOT` and the pin refreshed to `51dc316c…`; no candidate file modified):
- a57 `--check` with refreshed pin: regenerated doc same size 2,641,758 B, SHA-256 `287511b7…` vs committed `22f8ead5…`; only difference is the refreshed pin leaf (previous season's in-memory diff confirmed `normalized_levels_json` sha pin only; 1208 vectors / 1226 checks identical). Evidence `05_a57_check_with_refreshed_pin.txt`.
- Previous-season scratch runs (same candidate) showed `p87_fam_level_conformance.py` regenerated JSON differs from committed only in `sources.levels_json.sha256`, and `p87_agent43_level_state_vectors.py` in-memory regenerated payload has the same 261,672 B with only that leaf changed. The committed evidence JSON files are: `p87_fam_level_conformance.json` 121,741 B SHA-256 `4d01544b…f449414`; `p87_agent43_level_state_vectors.json` 261,672 B SHA-256 `f4df8be3…470e39a`.

**Root cause & routing**: p95 commit `393df311` refreshed `data/gameplay/levels.json` (content unchanged, 51dc316c) and updated its own pins, but the four p87 pin sites were left at `a5c8bc3e` (`p87_fam_level_conformance.py:72`, `p87_agent43_level_state_vectors.py:82`, `p87_agent57_level_cost_native.py:134`, `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`). This is the same finding as P04-B F3 (agent-56) and is queued as **fix07**. Status **OPEN/fix07**; no separate fix by a40 to avoid duplicate/conflicting changes.

**Related stale wiring pins (same class, not content)**: `python tools\gameplay\p87_agent1_state_contract_verify.py --check` (and `--allow-source-drift`) exits 1 with `evidence JSON differs from fresh verification run` (keys failures/ok/wiring_audit). Fresh summary run (`--allow-source-drift --json`) shows all content checks pass: `state_rows=5192 state_mismatches=0` (phases: activation_contract 264, alcohol_max 1257, blessing_sequences 55, cost_scaler 156, gauge_sequences 376, reroll_sequences 152, rule_change_cost 2048, selector_contract 884), `model_parity_checks=4948 mismatches=0`, `invariant_checks=3800 mismatches=0`, `catalog_checks=998 mismatches=0`, `dossier_checks=837 mismatches=0`, `wiring_checks=14 wiring_checks_failed=0`, 14/14 negative controls detected. The only failures are 5 stale wiring hash pins (`CMakeLists.txt`, `src/gameplay/CMakeLists.txt`, `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`, `tests/gameplay/CMakeLists.txt`) — i.e. the evidence file was pinned before the p95/session wiring commits. Status **OPEN/fix07** (pin refresh), no content mismatch. Evidence `10_a1_check.txt`, `11_a1_allow_source_drift_summary.json`.

### F4 — Mismatch M2: 30 legacy `fam_skill_runtime.cpp` divergences vs original exe (OPEN, test-only API)

Independent runner compiled the committed a57 native-vs-C++ harness (`clang++ -std=c++20 -O2`) against candidate `src/gameplay/fam_skill_runtime.cpp` with the pinned `p87_agent57_level_cost_native.json` real-exe vectors (the only patched leaf in the scratch copy is the levels.json pin):

```
cost_scaler: total=34 match=34 mismatch=0
alcohol_max: total=281 match=281 mismatch=0
reroll_cost: total=263 match=261 mismatch=2
reroll_cost_sequences: total=18 match=16 mismatch=2
rule_change_cost: total=236 match=210 mismatch=26
ALL: total=832 match=802 mismatch=30
```

Full rows with native/cpp values and context: `07_a57_cpp_mismatches_all.txt` (33,041 B, 30 ROW lines, unexpected=0).

| Category | Count | Native exe behaviour | Legacy `fam_skill_runtime.cpp` | Row IDs (native vs cpp) |
|---|---|---|---|---|
| `reroll_int32_delta_wrap` | 4 | delta = int32 wrap(count − cached_max); negative clamp → cost 0; `cached_max` stays −2147483648 (D1 no write-back) | returns cost 2147483647 using raw count | `reroll_cost/scenario/intmin_cached_intmax_count_delta_wrap` (0,1,-2147483648 vs 2147483647,1,-2147483648), `reroll_cost/scenario/intmin_cached_count0_delta_wrap`, `reroll_cost/sequence/cache_overflow_intmin#step0`, `#step1` |
| `rule_combo_lookup_minus1_falls_back_generic` | 9 | combo branch miss (lookup −1) escalates base `(change_count+1)*base*scale`: L02R00/R02 → 60, L03R00/R02 → 90, L04R00/R02 → 120, synth 51/95/17 | returns 0 (no generic escalation after combo miss) | `rule_change_cost/cooked/L0{2,3,4}/R0{0,2}/combo_lookup_minus1_fallback`; `rule_change_cost/synth/combo/lookup_minus1_fallback_generic`, `…_price0.75_mult1.5`, `…_epoch_reset` |
| `rule_single_cost_lookup_missing_from_cpp_api` | 15 | single item lookup (`GetSingleChangeCost` 0x144df0840) returns scaled cost: 12, 7, 23, 0, 2147483647, 6 | API has no single-lookup input; always returns base escalation (30/51/150/180/57/22) | `rule_change_cost/cooked/L01/R00/no_combos_flag_on_single_12`, `L01/R02/…`, `L05/R00/…` (12 vs 150), `L05/R98/…` (12 vs 180); `synth/table_has_combos_flag_off_single_7` (7 vs 51), `synth/table_null_flag_on_single_23` (23 vs 51), `synth/single/zero` (0 vs 51), `seven` (7 vs 51), `seven_price0.75_mult1.5` (7 vs 57), `neg2_clamped0` (0 vs 51), `intmax` (2147483647 vs 51), `intmin_clamped0` (0 vs 51), `seven_mult_neg2_fallback` (7 vs 51), `table_no_combos_ptr_passed` (7 vs 51), `synth/fallback/missing_subsystem_single_8` (6 vs 22) |
| `rule_generic_change_count_int32_overflow` | 2 | `change_count+1` int32 wrap (INT32_MAX+1 → INT32_MIN, clamp 0) → cost 0 | returns 2147483647 | `rule_change_cost/synth/generic/base17_count_intmax_wrap`, `rule_change_cost/synth/generic/same_epoch_1_count_intmax_wrap` |

**Impact / status**: `fam_next_reroll_cost` and `fam_rule_change_cost` have no live callers in `src/` (p95 crossreview check `code.legacy_fam_divergent_functions_not_live` PASS; the live session uses `p87_agent43`). The live `p87_agent43` module implements native semantics for all four points (D1 no-writeback/int32 delta, D3 combo miss → base escalation, single lookup 0x144df0840, int32 wrap in escalation; verified by its 4075-check test). Status **OPEN (legacy API only) → fix07 / legacy-API fix-or-remove task**; do not wire the legacy functions into gameplay.

### F5 — Mismatch M3: runtime wiring gaps in `main_game_session.cpp` (OPEN → owner/fix task)

Verified directly on candidate `2c594d42` and confirmed by `analysis/release_gate/p95_agent1/original_crossreview.json` (all read at candidate 2c594d42):

- **Rule-change cost never charged**: `git grep -n -E "get_fam_rule_change_cost|preview_rule_change_cost|pay_fam_rule_change_cost" -- src/` returns only the module definition/header; p95 crossreview facts: `get_fam_rule_change_cost: 0`, `pay_fam_rule_change_cost: 0`, `preview_rule_change_cost: 0` call sites in session. `main_game_session.cpp:1375-1393` accepts a Fam rule suggestion (`accept = selection.ok && …`) and applies activation/`active_fam_rule_id`, but has no `PayFamRuleChangeCost` call (comment at 1375 explicitly says the accept/pay decision is hypothesized and isolated in policy; T13 accept never charges).
- **Levels 2–5 unreachable**: `ctx.game_level_index` is initialized to 1 (`main_game_session.h:565`), read in 4 places, and never written (`ctx_game_level_index_writes_in_session: 0` in p95 facts). Since `make_level_runtime_state` (line 780) copies `ctx.game_level_index`, every session call into `p87_agent43` stays on DA_GameLevel_01; level 2–5 reroll bases (20–50), skill tables, Fam alcohol max 36–78 and the level-5 hard modifiers are never reached through the session.
- **MultiplyCostCoin layering**: `handle_reroll` (`main_game_session.cpp:832-866`) calls `fam_level::preview_reroll_cost` / `get_reroll_cost` and then wraps the result in `fam_session_a37::fam_session_spend_cost(quote.cost, ctx.active_fam_rule_id)` (×2 for rule 0001, ×3 for rule 0002); `recovered_next_reroll_cost` (line 2174-2181) does the same. `SessionContext::price_scale` (passed as `st.price_scale` at line 787) is never written from `active_fam_rule_id` and stays 1.0f, so the native `GetRerollCost` multiplier/priceScale path never sees the rule multiplier; p95 crossreview check `code.reroll_cost_rule_multiplier_layer` notes localized text supports ×2/×3 on reroll spend and it is numerically equal while `DrinkRerollCostMultiplier=1.0`, but the native writer of priceScale(+0x39c) is unproven, composition order differs by intermediate floor, and other cost callers see unscaled costs.
- **Status**: **OPEN** — these are known p95 crossreview WARNs, outside the small pin fix; owner agent-27 to route to a fix task (or confirm intended P95 scope). Not modified on this helper branch.

## Changes

- Added `reports/helpers/par04-agent-40.md` (this report).
- Added evidence files under `reports/evidence/par04/agent40/`:
  - `01_fam_level_conformance_check.txt` — stale-pin failure rc 1.
  - `02_a43_vectors_check.txt` — stale-pin failure rc 1.
  - `03_a41_nonative.txt` — a41 `--no-native` PASS 118 assertions.
  - `04_a11_probe_check.txt` — a11 probe `CHECK OK` 16 checks.
  - `05_a57_check_with_refreshed_pin.txt` — a57 `--check` with scratch pin refresh (same size, only pin-hash difference).
  - `06_a39_native_check.txt` — a39 real-exe Unicorn verifier 875 vectors / 0 mismatches / sha256 `8a362f74…`.
  - `07_a57_cpp_mismatches_all.txt` — all 30 legacy C++ divergences with native/cpp/context.
  - `08_a43_cpp_test_run.txt` — `dg_p87_agent43_level_state_tests.exe` 4075 checks / 0 failures.
  - `09_ctest_full.txt` — fresh host ctest 198/198 PASS (46.12 s).
  - `10_a1_check.txt` — a1 `--check` failure (stale pins + evidence diff).
  - `11_a1_allow_source_drift_summary.json` — a1 fresh summary: 5192 state rows 0 mismatch, 4948 parity 0, 3800 invariants 0, 998 catalog 0, 837 dossier 0, 14/14 wiring checks, 5 stale wiring hash pins listed.
- No candidate source, tool, pin, test or data file was modified on the branch; scratch patched tools lived only in `work/par04-a40/scratch` (not committed).

## Verification

Commands (run from `C:\dgps4-a40`, candidate tree at `C:\dgps4-a40\work\par04-a40\cand` @ `2c594d42`, build at `%TEMP%\opencode\par04_a40_build`):

| Command | Result | Evidence |
|---|---|---|
| `python bin\ps4-fetch.py ensure` | CORE READY; 108 files, 1,195,382,739 B; exe sha256 `9c657b78…a082` | build input |
| `cmake -S … -B … -G Ninja -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release` | rc 0 | configure log in `%TEMP%` |
| `cmake --build … --parallel 4` | rc 0, 658 steps | build log in `%TEMP%` |
| `ctest --test-dir … --output-on-failure -j4` | rc 0, 198/198 passed (46.12 s) | `09_ctest_full.txt` |
| `dg_p87_agent43_level_state_tests.exe analysis/gameplay/p87_agent43_level_state_vectors.json` | rc 0, `checks=4075 failures=0` | `08_a43_cpp_test_run.txt` |
| `python tools/rev/p87_agent39_level_cost_native.py` | rc 0 `CHECK OK`, 875 vectors, 0 mismatches, sha `8a362f74…` | `06_a39_native_check.txt` |
| `python tools/gameplay/p87_agent41_verify.py --no-native` | rc 0, 118 assertions, 0 failed | `03_a41_nonative.txt` |
| `python tools/rev/p87_agent11_level_cost_probe.py --check` | rc 0 `CHECK OK`, 16 checks | `04_a11_probe_check.txt` |
| `python tools/gameplay/p87_fam_level_conformance.py` | rc 1 stale `levels.json` pin (a5c8bc3e vs 51dc316c) | `01_…txt` |
| `python tools/gameplay/p87_agent43_level_state_vectors.py` | rc 1 stale `levels.json` pin | `02_…txt` |
| `python tools/rev/p87_agent57_level_cost_native.py --check` | rc 1 stale pin (see `05_` for scratch-refreshed rerun) | `05_…txt` + previous run |
| scratch `a57_dump_mismatches.py` (a57 harness with refreshed pin vs committed real-exe vectors) | 832 checks: 802 match, 30 mismatches in 4 categories, unexpected 0 | `07_…txt` |
| `python tools/gameplay/p87_agent1_state_contract_verify.py --check` / `--allow-source-drift --json` | rc 1 only stale wiring pins / evidence JSON diff; all 5192+4948+3800 rows 0 mismatch | `10_…txt`, `11_…json` |
| `git -C repo diff --name-only 2c594d42 a520f1f1 -- src/gameplay data/gameplay tools/gameplay tests/gameplay analysis/gameplay tools/rev/p87_agent39_level_cost_native.py tools/rev/p87_agent57_level_cost_native.py tools/rev/p87_agent11_level_cost_probe.py` | empty → evidence applies to candidate a520f1f1 | command output |

## Handoff / Next steps

1. **fix07 owner** (stale pins, OPEN): refresh the `levels.json` SHA-256 pin from `a5c8bc3e…f0c72c` to `51dc316c…1b746e` at `p87_fam_level_conformance.py:72`, `p87_agent43_level_state_vectors.py:82`, `p87_agent57_level_cost_native.py:134`, `tests/gameplay/p87_agent43_fam_level_state_test.cpp:642`; refresh the 5 wiring file pins and evidence JSON in `p87_agent1_state_contract_verify`; then re-run `p87_fam_level_conformance.py`, `p87_agent43_level_state_vectors.py`, `p87_agent57_level_cost_native.py --check`, `p87_agent1_state_contract_verify.py --check`, and the a43 C++ test. (Also fix07 carries P04-B F4 `EBCS_FamSkillWeightScaling` enum mismatch, not re-verified here.)
2. **Legacy API owner / fix task** (M2, OPEN): either fix `fam_skill_runtime.cpp` to match native on the 4 categories in F4 (int32 delta wrap, combo-miss generic escalation, single-change-cost lookup, change_count+1 int32 overflow) or formally deprecate/remove the legacy functions so they cannot be wired; keep the live `p87_agent43` module as the session path.
3. **Owner agent-27 / session & p95 wiring owners** (M3, OPEN): route `code.level_advance_and_rule_change_cost_wiring` (charge `PayFamRuleChangeCost` on rule accept; write `game_level_index` on level advance so levels 2–5 are reachable) and `code.reroll_cost_rule_multiplier_layer` (prove native writer of priceScale +0x39c or define the composition contract) to a fix task; these are real original-vs-port runtime gaps even though all vector values match.
4. **Optional P04-A follow-up** (if owner wants stronger cross-chain evidence): compile a small harness linking `p87_agent43_fam_level_state.cpp` that reads `analysis/gameplay/p87_agent39_level_cost_native.json` real-exe vectors directly (`get_round_data` 158, `get_round_cost_base` 158, `get_reroll_base_cost` 146, `get_reroll_cost` 44, `get_current_fam_alcohol_max` 279, `get_current_fam_table_level` 11, `get_fam_rule_change_cost` 47, `cost_scaler` 26, `free_reroll_accessor` 6) and asserts the live C++ module equals the native outputs on the representable cooked-level subset. This adds a direct live-module↔exe link beyond a43's dossier-derived vectors; it is the one piece not completed in this pass.
