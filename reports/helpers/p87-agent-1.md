# p87 — Fam/skill runtime & level-data conformance (helper agent-1)

## Summary

Independent helper verification on branch `agent-1/help-p87` at owner baseline
`agent-50/p87` @ `168298e0f4b349dcbdd6f31104a34a09d2b73638` (includes the
agent-43 level-state module and the `main_game_session` wiring). New files
only; no owner, peer, runtime, CMake, test, or trace file was edited.

Delivered `tools/gameplay/p87_agent1_state_contract_verify.py` (stdlib-only,
deterministic, fail-closed) and
`analysis/gameplay/p87_agent1_state_contract_evidence.json`. The tool builds a
fresh C++17 harness in a temp directory directly against
`src/gameplay/fam_skill_runtime.cpp` and
`src/gameplay/p16_agent12_fam_session.cpp`, then checks four layers:

1. Raw cooked JSON -> normalized oracle -> dossier `data_evidence` and compiled
   C++ catalog accessors, with original-evidence SHA-256 pins.
2. 5,192 stateful rows executed through the compiled C++ runtime against a
   second, independent Python oracle (not imported from
   `fam_runtime_model.py`).
3. The same cases against `tools/gameplay/fam_runtime_model.py` (4,948 checks)
   plus 3,800 selector/catalog invariants.
4. 17 built-in mutation/negative controls, a fail-closed provenance audit, and
   a 14-check static audit of the owner 168298e0 session/CMake wiring.

Result: **PASS, 0 mismatches, 0 failures**. Evidence JSON is 12,867 bytes,
sha256 `64f06b25825cf7fed07a9739fa53dab0b513205a6ab02e1bf47976050a28c289`;
`--check` reproduced it byte-identically. Tool sha256
`22c0a43c408db433b10662a44e86133f8a1df2f7fc2ab3f88d90586ea8a9caaf`
(129,710 bytes).

## Findings

- **Raw <-> dossier <-> C++ parity confirmed.** All original pins match
  (`fam_skills` `7d750338...`, `main_game_rule` `caa7ec3e...`, `game_levels`
  `d832d43a...`, `drinks` `78c42ba4...`, `fam_trick_cutin` `414a2244...`,
  `fam_skill_deck` `defc51da...`, dossier `cd39ced1...`). Dossier tree compare:
  837 leaf checks, 0 mismatches. Compiled C++ catalog dump (234 lines): 998
  leaf checks, 0 mismatches. Dataset confirmed: 19 skills, 5 levels, 111
  rounds, 51 level items, 30 combos (3 random-pair combos), 12 drinks, 9
  cut-ins, 20-slot empty deck (20 null slots).
- **Provenance gaps are explicit, not silently filled.** Raw serialization
  omits `bIsEnabled` (16/19 skills), `CutInCategory` (3), and
  `RequiredUnlockedSpecialDrinkCount` (17), `RequiredUnlockedDrinks` (18),
  `RequiredFamAlcoholPercent` (18). Nine level fields are dossier-supplied
  defaults for `DA_GameLevel_01` (LevelIndex, RerollCostBase, combo chance,
  pair percent) and `DA_GameLevel_05` (combo chance, pair percent). The pair
  cost percent is 100 on all five levels.
- **Rule 0010 / suggest-switch provenance.** `suggest_switch_fam_skill_ids`
  is not raw-serialized; the 18 ids `[1..9, 11..19]` come from dossier
  `rule_0010.evidence` and match raw main-rule ids. Localization: 38 derived
  keys from raw names/descriptions; dossier has 38 keys = derived key set
  minus disabled rule-0010 keys `SYS_01RUL_10_00/01` plus preview keys
  `SYS_01RUL_PV_00/01`. Declared missing keys match exactly.
- **Compiled C++ state contract matches the independent oracle.** 5,192 rows,
  0 mismatches: cost scaler 156, rule-change cost 2,048, reroll sequences 152,
  gauge sequences 376, blessing sequences 55, alcohol max 1,257 (all 111
  rounds x 11 multipliers plus int32/missing edges), selector 884, activation
  264. Selector stats: 880 valid picks, 4 invalid-level fail-closed cases
  (`-1, 0, 6, 99` -> `no_eligible_rule`), 304 combo picks, 24 random-pair
  combo picks with combo cost `-1`, level-5 forced-hard equality true.
  Activation/coin multipliers: rule 1 -> x2, rule 2 -> x3, all other ids
  including disabled 5/10/16 and out-of-range `-1/20/21/99` -> x1.
- **Python reference model agrees with the compiled C++ and independent
  oracle** on 4,948 checks (0 mismatches), including the corrected D1 reroll
  no-store semantics (`cached_max` unchanged on same-epoch `count >= cached`).
  A stale-D1 oracle is detected by the negative control: fresh `[20,0,0]` vs
  stale `[20,0,2]` at the D1 lifecycle step; actual C++ row is `["R","20","0","0"]`.
- **Owner 168298e0 wiring audit passes 14/14 checks** with pinned files
  (`main_game_session.cpp` `fc8a2f4f...`, `.h` `e155387b...`,
  `src/gameplay/CMakeLists.txt` `e119dd23...`, `tests/gameplay/CMakeLists.txt`
  `11968dbe...`, `p87_agent43_fam_level_state.{cpp,h}`
  `e46df6a0.../19b9cac0...`, root `CMakeLists.txt` `a461781d...`): native
  level-state header included; per-round `current_fam_alcohol_max` and
  `get_round_cost_base`/`get_round_data(...).fam_alcohol_max` used in
  `refresh_recovered_level_state`; hardcoded `fam_alcohol_max = 14` removed;
  `sync_reroll_baseline` calls `get_reroll_cost(st, 0)`; `handle_reroll`
  previews with `preview_reroll_cost(rt, ordinal)` and commits via
  `get_reroll_cost(rt, ordinal)` + `store_reroll_cache`; public
  `recovered_next_reroll_cost` uses preview; hard-difficulty flag wired;
  module compiled into `dg_gameplay_session` and
  `dg_p87_agent43_level_state_tests` registered in CTest.
- **Baseline helper tools still pass at 168298e0.** `p87_fam_level_conformance.py`
  exit 0 (5 levels/111 rounds/89 override rows; JSON sha `4d01544b...`);
  `p16_agent59_fam_data_audit.py` exit 0 (22 checks, 0 failures; 49
  tie-diff rounds reported at 1.5x); `p87_agent41_verify.py --no-native` exit 0
  (118 equal assertions, 0 failed). Direct clang++ compile+run of
  `tests/gameplay/p87_agent43_fam_level_state_test.cpp` against the module and
  vectors at 168298e0: **4,075 checks, 0 failures**.
- **Out of scope / not re-run here:** native exe/Unicorn replay and the 30
  a57-classified native-vs-C++ level/cost divergences (a57/a39/a45/a43 own
  this; `C:\dgps4-cache\original` is absent on this VM and the a57 dataset is
  not on this branch); a11's rule-0002 gauge-multiplier review; full CMake
  ctest rebuild. A local CMake build attempt using the pre-existing
  `build_a1` MSVC configuration failed before compiling p87 sources with
  `C1083: Cannot open include file: 'cmath'/'cstdint'` from `cl.exe` (host
  MSVC standard-library include setup issue, not a source failure); the
  clang++ focused builds above were used instead.

## Changes

New files only on `agent-1/help-p87`:

- `tools/gameplay/p87_agent1_state_contract_verify.py` — independent raw
  cooked oracle, C++ harness (catalog + state commands), Python oracle,
  model parity, selector/activation contracts, 17 negative controls, wiring
  audit, `--write`/`--check`/`--allow-source-drift`/`--compiler`/`--json`.
- `analysis/gameplay/p87_agent1_state_contract_evidence.json` — compact
  deterministic evidence (schema `dgps4.p87-agent1-state-contract.v1`,
  baseline `168298e0...`, pins, counts, phase breakdown, negative controls,
  wiring audit, scope notes).
- `reports/helpers/p87-agent-1.md` — this report.

## Verification

Commands run from `C:\dgps4-a1\repo` (clang++ 20.1.8,
`C:\Program Files\LLVM\bin\clang++.exe`, harness flags
`-std=c++17 -O2 -ffp-contract=off`):

```text
python tools\gameplay\p87_agent1_state_contract_verify.py --compiler "C:\Program Files\LLVM\bin\clang++.exe" --write --json
  exit 0; ok=true; evidence sha256 64f06b25...; size 12867
  raw_pins_ok=true source_pins_ok=true source_drift=[]
  dossier_checks=837 dossier_mismatches=0
  catalog_checks=998 catalog_mismatches=0
  state_rows=5192 state_mismatches=0
  model_parity_checks=4948 model_parity_mismatches=0
  invariant_checks=3800 invariant_mismatches=0
  wiring_checks=14 wiring_checks_failed=0
  negative_controls: 17/17 detected=true

python tools\gameplay\p87_agent1_state_contract_verify.py --compiler "C:\Program Files\LLVM\bin\clang++.exe" --check --json
  exit 0; evidence_check="match"; evidence sha256 64f06b25...

python tools\gameplay\p87_fam_level_conformance.py
  exit 0; levels=5 rounds=111 override_rows=89; sha256=4d01544b...

python tools\gameplay\p16_agent59_fam_data_audit.py
  exit 0; checks=22 failures=0; tie_diff_values=49 tie_diff_rounds=49

python tools\gameplay\p87_agent41_verify.py --no-native
  exit 0; check_calls=7 equal_assertions=118 failed_checks=0

clang++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -I. -Isrc \
  tests\gameplay\p87_agent43_fam_level_state_test.cpp \
  src\gameplay\p87_agent43_fam_level_state.cpp \
  src\gameplay\fam_skill_runtime.cpp src\text\json_lite.cpp src\text\utf8.cpp \
  -o %TEMP%\p87a1_agent43_test.exe
%TEMP%\p87a1_agent43_test.exe analysis\gameplay\p87_agent43_level_state_vectors.json
  exit 0; checks=4075 failures=0
```

Negative-control coverage (all `detected=true`): 3 pin controls (raw mismatch,
dossier mismatch, missing file fail closed); 3 raw-oracle mutations (skill
required alcohol percent, round FamAlcoholMax, defaulted reroll base); 2 C++
dump mutations (skill enabled bit, rule combo weight 6:2.0 -> 3.0) plus
malformed catalog rejection; 3 state row mutations (gauge overflow, blessing
list, selector rule); stale-D1 oracle; gauge no-carry oracle; blessing cap-17
oracle; selector ignoring hard modifiers (differential at rand15 2304: hard
picks 8 vs soft 2); model-parity comparator mutation.

One local build attempt failed as noted above: `cmake --build build_a1 --target
dg_p87_agent43_level_state_tests dg_fam_runtime_tests dg_gameplay_session_tests`
failed with MSVC `C1083` missing `<cmath>/<cstdint>/<memory>` include paths.
`p87_agent41_verify.py` without `--build-dir`/`--no-native` also exits 1 with
`native.build_dir_missing` by design (no prebuilt objects available after that
failed build); `--no-native` passes.

## Handoff / Next steps

- Owner a50 can merge/cite this branch as independent contract evidence on
  168298e0; rerun `--check` after any further owner push (source/wiring pins
  are strict at 168298e0; `--allow-source-drift` only records drift, it does
  not mask failures).
- a57/a43/a22 still own closure of the 30 native-vs-C++ divergences
  (reroll int32 delta wrap, rule single cost lookup API, combo lookup -1
  fallback, generic change-count overflow) and replay of a39/a57 native
  vectors; this tool does not claim native-exe parity for those edge classes.
- a11's rule-0002 (`MultiplyGlassAlcohol` 3.0) gauge-gain finding remains
  owner-review pending and is not asserted by this verifier.
- Full CMake ctest verification should be rerun by a41/owner in a working
  MSVC/Clang build environment (504-step build, 160 CTest entries reported by
  owner); this VM's MSVC environment currently lacks standard include paths.
  Post-merge rerun on final owner baseline is recommended.
