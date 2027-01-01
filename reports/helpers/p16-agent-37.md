# p16 — Helper agent-37: recovered Fam session follow-up (gauge, reroll spend, Femme's Blessing)

## Summary

Helper slice on branch `agent-37/help-p16` based on owner head `e9bfca6`.
Added a new `p16_agent37_fam_session` adapter and wired three remaining
clean-room `bar::` Fam call sites in `main_game_session.cpp` to the recovered
Fam runtime/cooked catalog:

- Cheer gauge advancement (`bar::advance_fam_rule_gauge` -> recovered
  `fam::FamRuleGauge` add/clamp/overflow, `0x144deb110` / `0x144df71f0`).
- Reroll spend (`bar::adjust_coin_amount` -> recovered
  `BCS_FamSkillAbility_MultiplyCostCoin` magnitudes through `fam::fam_cost_scaler`,
  `0x144decd20`).
- Cheer Femme's Blessing (`bar::evaluate_femme_blessing` -> recovered
  `0x144dd55f0` comparator + `0x144deb260` max-down).

All existing session traces, hooks and golden hashes are preserved: a 680-case
equivalence matrix (240 gauge + 80 cost + 360 blessing) against the replaced
`bar::` helpers matched exactly, and full host CTest is **155/155 passed**.

## Findings

### 1. Gauge (`0x144deb110`, `0x144df71f0`, `0x144df1660`)

- `fam::FamRuleGauge` uses default max 3 (`kFamRuleGaugeDefaultMax`), clamps the
  gauge to max, carries the excess in `overflow`, and reports `is_full()`.
- Session mapping preserves the existing trace fields: `progress_after` is the
  overflow once full, otherwise the gauge; `trigger_due = is_full()`;
  `forced_next_turn` remains rule 0002 caller policy.
- Rule 0001 doubling and rule 0002 next-turn trigger are backed by the shipped
  localized text `SYS_01RUL_01_01` ("Progress toward triggering Femme's
  Deception is also doubled") and `SYS_01RUL_02_01` ("Femme's Deception will
  trigger next turn") in
  `analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json`.
- Equivalence matrix: 20 rule ids (0..19) x 3 progress values (0..2) x 4 glass
  counts (0..3) = **240/240** matches against `bar::advance_fam_rule_gauge`
  for `progress_after`, `trigger_due` and `forced_next_turn`.
- Still open: per-glass vs turn-level cadence, turn remainder carry policy, and
  per-rule gauge max override (`[item+0x1f8]`) are not surfaced in the session
  state; no recovered data field overrides max 3 for the current rules.

### 2. Reroll spend (`0x144decd20` + cooked `MultiplyCostCoin`)

- Recovered catalog magnitudes: rule 0001 `MultiplyCostCoin` = 2.0, rule 0002
  = 3.0, all other enabled/disabled rules = 1.0.
- `fam_session_spend_cost(base, rule)` delegates to the existing recovered
  `p16_agent12::fam_session_rule_coin_multiplier` lookup and applies
  `fam::fam_cost_scaler(max(base,0), 1.0, multiplier)`, giving floor-clamped
  `[0, INT32_MAX]` results (e.g. base 10 -> 10/20/30 for rules 0/1/2).
- Equivalence matrix: 20 rules x 4 bases (0, 10, 25, 100) = **80/80** matches
  against `bar::adjust_coin_amount`; saturation and negative-base clamps are
  covered separately.
- Still open: full native `GetRerollCost` (`0x144df0c30`) is not wired. The
  session does not track the epoch-tagged reroll cache (`+0x66c/+0x670`),
  cached max, free-reroll count, price scale (`+0x39c`), or difficulty
  `DrinkRerollCostMultiplier` (`+0x34`); the session still uses the CDO base
  cost 10 (`RerollCost=10` trace unchanged). Next probe: trace the caller of
  `0x144df0c30` / `0x144df0f90` and the session/Blueprint state that owns the
  epoch counter before claiming byte-exact `GetRerollCost` parity.

### 3. Femme's Blessing (`0x144dd55f0` / `0x144deb260`)

Independent disassembly of the shipping executable
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(image base `0x140000000`; RVA `0x4dd5791`, file offset `0x4dd4d91`; bytes
`8b8304050000c6830a050000013983000500007f328b93e8040000488bcee8ac5a0100`)
with Python 3.12.10 / capstone 5.0.7 / pefile 2024.8.26:

```text
144dd5791: mov eax, dword ptr [rbx + 0x504]   ; Fam accumulated ABV
144dd5797: mov byte ptr [rbx + 0x50a], 1      ; latch fired
144dd579e: cmp dword ptr [rbx + 0x500], eax   ; player accumulated vs Fam
144dd57a4: jg 0x144dd57d8                     ; skip iff player > Fam
144dd57a6: mov edx, dword ptr [rbx + 0x4e8]   ; max-down amount
144dd57ac: mov rcx, rsi
144dd57af: call 0x144deb260                   ; AddMaxDownAndSetPlayerMax
```

- Confirmed predicate: trigger iff `playerAcc <= famAcc` (strict `jg` skip, so
  tie and zero/zero are inclusive). This matches the rule text `SYS_01RUL_17_01`
  ("Unless you drink alcohol stronger than Femme's, your Max Intoxication
  decreases by 10") and the p15 U11 findings.
- **Dossier erratum for owner:** `analysis/gameplay/fam_runtime_recovered.json`
  `runtime_model.femme.rule` says "only apply when playerAcc>famAcc", which is
  inverted relative to the disassembly above. I did not edit the shared p08
  dossier to keep this helper slice disjoint; owner should correct that summary
  note.
- `0x144deb260` arithmetic is reproduced by `fam_femme_max_down`: amount <= 0
  no-op; cumulative saturates at `INT32_MAX`; result clamps
  `base_max - cumulative` to `[0, INT32_MAX]`. Rule 0017 amount 10 is from
  `SYS_01RUL_17_01`; the exact `[rbx+0x4e8]` value source and max restore U20
  remain open.
- Equivalence matrix: 20 rules x 3 player ABVs (0, 1, 9) x 3 Fam ABVs (0, 1, 9)
  x 2 max values (3, 14) = **360/360** matches against
  `bar::evaluate_femme_blessing`.
- `RuleHooks::femme_blessing_triggers` override is preserved: the adapter passes
  the recovered reference boolean `player_abv <= fam_abv` to the hook.

### 4. Remaining legacy Fam dependencies intentionally untouched

`src/gameplay/main_game_session.cpp` still calls these clean-room Fam helpers
(5 call sites):

- `bar::build_turn_glasses` (1 call, `setup_drink_deck`): bottle option pool,
  transform rolls, and Blueprint `GA_FamSkillEffect_*` bodies are not fully
  recovered (p15 U14 partial; p08 covers selector only).
- `bar::resolve_glass_intoxication` (2 calls, Cheer player/Fam): partial
  recovered pieces exist (pre-drink delta, blessed alcohol, last-call/overkill)
  but Blueprint ability bodies/hooks are unrecovered (p15 U05/U06/U21 partial).
- `bar::apply_intoxication_delta` (2 calls, Cheer player/Fam): same blocker
  (Bust/Last Call/Overkill rule interaction and Blueprint effects).

These were deliberately left on the legacy path rather than guessing; no
placeholder formulas were introduced. The Cheer `bar::RulesCatalog` argument is
still needed for those drink-resolution helpers.

## Changes

- Added `src/gameplay/p16_agent37_fam_session.h` and
  `src/gameplay/p16_agent37_fam_session.cpp`:
  - rule predicates against the recovered cooked catalog (including disabled
    rules 5/10/16);
  - `advance_fam_session_gauge` using `fam::FamRuleGauge`, with optional hook
    pass-through and diagnostics;
  - `fam_session_rule_coin_multiplier` / `fam_session_spend_cost` using the
    recovered `MultiplyCostCoin` magnitude and `fam::fam_cost_scaler`;
  - `fam_femme_max_down` / `evaluate_fam_session_femme_blessing` with optional
    trigger override hook.
- Updated `src/gameplay/main_game_session.cpp` (minimal glue only):
  - `handle_reroll` uses `fam_session_spend_cost`;
  - Cheer blessing uses `evaluate_fam_session_femme_blessing` forwarding
    `RuleHooks::femme_blessing_triggers`;
  - Cheer gauge uses `advance_fam_session_gauge` forwarding
    `RuleHooks::fam_rule_trigger`.
- Updated `src/gameplay/CMakeLists.txt` to compile the new adapter into
  `dg_gameplay_session`.
- Updated `tests/gameplay/CMakeLists.txt` to add the new test executable and
  CTest registration `gameplay.p16_agent37_fam_session`.
- Added `tests/gameplay/p16_agent37_fam_session_test.cpp` (9 test cases:
  predicates, gauge unit vectors, gauge hook reference/override, spend vectors,
  Femme's Blessing vectors, 680-case legacy equivalence, live session gauge,
  live session reroll cost, live session Femme's Blessing).
- Added this report `reports/helpers/p16-agent-37.md`.

No changes to `analysis/gameplay/fam_runtime_recovered.json`, p08/p15 code,
other helpers' files, or original game files.

## Verification

Configured a clean host Ninja build with MinGW g++ 14.2.0:

```powershell
cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a37 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DCMAKE_C_COMPILER=gcc
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a37 -j 8
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a37 --output-on-failure -j 4
```

Observed results:

- `dg_p16_agent37_fam_session_test.exe`: **9/9 tests passed, 0 failed checks**
  (includes 240 gauge + 80 cost + 360 blessing = 680 exact equivalence checks
  against the legacy helpers; live session tests cover rule 1/2 gauge, rule 1/2
  reroll cost and rejection, CustomDeck reroll, Femme's Blessing trigger /
  non-trigger / tie / hook overrides, and rule 0 non-trigger).
- `dg_gameplay_session_tests.exe`: **28/28 tests passed, 0 failed checks**;
  full-round golden trace hashes remain
  `5ec7854c0be48da2` (seed 20261229) and `7d6438dfb5e33dd7` (seed 12345).
- `dg_p16_agent12_fam_session_test.exe`: **12/12 tests passed, 0 failed checks**.
- Full CTest: **155/155 tests passed (100%)**, including
  `gameplay.session_controller`, `gameplay.p16_agent12_fam_session`,
  `gameplay.p16_agent37_fam_session`, `gameplay.p16_agent32_fam_exe_conformance`,
  and `gameplay.p16_agent29_search_exe_conformance`.
- Static count after migration: remaining legacy Fam call sites in
  `src/gameplay/main_game_session.cpp` are 1 `build_turn_glasses`, 2
  `resolve_glass_intoxication`, 2 `apply_intoxication_delta`; the 3 previous
  calls to `advance_fam_rule_gauge`, `evaluate_femme_blessing`,
  `adjust_coin_amount` are gone and route through `p16_agent37` adapter.

## Handoff / Next steps

1. Owner can merge `agent-37/help-p16` (3 additive/glue source files, 2 CMake
   edits, 1 new test file, this report). No existing test expectation or golden
   trace changed.
2. Fix the inverted `runtime_model.femme.rule` summary note in the p08 dossier
   (or mark it superseded by the `0x144dd5791..0x144dd57a7` disassembly above
   and p15 U11).
3. For the remaining session Fam calls:
   - trace/explain the `GetRerollCost` caller path and session epoch/free-reroll
     state before replacing the CDO base cost/epoch logic;
   - recover the bottle/deck builder (p15 U14) and `GA_FamSkillEffect_*`
     Blueprint bodies before replacing `bar::build_turn_glasses`,
     `bar::resolve_glass_intoxication`, and `bar::apply_intoxication_delta`;
   - recover the exact rule 0017 ability amount/base-max restore (`+0x4e8`,
     U20) if byte-exact Blueprint parity is required.
