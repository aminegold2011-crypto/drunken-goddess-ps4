# p16 — Scoring runtime recovery (agent-36 helper)

## Summary

Implemented the recovered p07 scoring/difficulty/rank/result-flow runtime as a
dependency-free C++ port (`src/gameplay/scoring_recovered.{h,cpp}`) with a
deterministic embedded data include generated from `tools/gameplay/p07_scoring_model.py`,
a JSON vector adapter (`src/gameplay/scoring_vector_runner.{h,cpp}`), and a
408-vector conformance test (`tests/gameplay/test_scoring_recovered_vectors.cpp`).
The port executes all 408 committed p07 vectors (`analysis/gameplay/scoring_vectors.json`)
with 0 mismatches on the host build.

Also wired the owner-requested recovered U16 integration into the existing
`ChoiceDialogModel` / `GrowthTransitionInput` API: `use_money=false`,
`hide_retry_button` support (`ResolveRetryButtonText` hide byte +0x340 -> empty,
nonempty override +0x330 -> override, else default), and
`retry_text_resolved=true` by default, while keeping all existing function
signatures source-compatible for `main_game_session` and `scoring_ui`.

Branch: `agent-36/help-p16` (base `origin/agent-60/p16` @ `0b1f537`).

## Findings

- Source of truth: original shipping executable
  `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size 151,393,064 bytes,
  SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- Committed p07 data source SHA-256 values embedded in the generated runtime:
  - `DT_PlayerLevelStatus.json`: `f8f6cfe566181998aec867b567b68f6215801937254f43831a9ef7ce2b0a2ccf`
  - `main_game_rule.json`: `caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7`
  - `game_levels.json`: `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`
  - `skill_items.json`: `c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215`
  - `key_items.json`: `21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e`
- Recovered p07 scope covers 30 units (H1-H10, U01-U20): player-level/XP tables
  and `AddBattleXP` (`GetCumulativeXPTable` 0x144e0a7b0, `GetMaxPlayerLevel`
  0x144e0b670, `GetLevelRow` 0x144e0b130, `CalcLevelForXP` 0x144e07fb0,
  `GetEffectiveTotalXP` 0x144e0a7b0/0x144e07f00, `AddBattleXP` 0x144e05570,
  `ApplyLevelRow` 0x144e05e50, `MakeLevelUpParamDiff` 0x144e03bf0/0x144e03c10,
  level-param descriptors 0x14793c9e0, `GetDifficultyPreview` 0x144e0abb0),
  rule CDO defaults (`MainGameRule` ctor 0x144de7ff0), difficulty selection
  (`GetDifficulty` 0x144e0aad0), coin reward/multiplier/Deck bonus
  (`CalcVictoryCoinReward` 0x144ded2b0, `ApplyCoinGainedMultiplier` 0x144deb5f0),
  rank thresholds/effective ranks, `ResolveRetryButtonText`, `IsLevelUpOnly`,
  WB_Coin count-up, U15 GameLevel advance/key-item chain, overkill widget state
  machine, result-flow metadata and audit snapshots.
- p07 dossier summary: 30 items = 15 resolved, 15 partial, 0 blocked; 17 named
  blockers remain explicitly catalogued in `analysis/gameplay/scoring_recovered.json`
  and `docs/gameplay/scoring_recovered.md`: `B_AUDIO_ORDER`, `B_BOARD_DURATION`,
  `B_BP_BYTECODE`, `B_BUST_BRANCH`, `B_COIN_END_SEMANTIC`,
  `B_DIFFICULTY_FINAL_LEVEL`, `B_DIFFICULTY_SAVE`, `B_LEVEL_MULT_RUNTIME`,
  `B_LP_START`, `B_OVERKILL_RUNTIME`, `B_RANK_HELPER`,
  `B_RANK_PERCENT_BRANCH`, `B_RETRY_OPTION_BYTES`, `B_RULE_UNSERIALIZED`,
  `B_RUNTIME_CAPTURE`, `B_SHOW_GROWTH_LEFT`, `B_SIGNED_ASNUMBER`.
- The recovered core preserves p07 numeric edge semantics: IEEE binary32
  rounding (`f32`), finite/nonnegative fallback, x86 `roundpd`/`cvttsd2si`
  behavior, two's-complement integer wrap, arithmetic shift, and 1:1 JSON vector
  contracts for all 60 vector runners.
- Legacy consumers remain source-compatible: `gameplay/scoring.h` now includes
  `gameplay/scoring_recovered.h`; the legacy `scoring.cpp` API and its 17 tests
  continue to build. The owner-requested recovered U16 values are exposed on
  `ChoiceDialogModel`/`GrowthTransitionInput`.
- No original game binaries, media, or assets were committed. Verification is
  host static/model conformance only; PS4/console runtime PASS is not claimed.

## Changes

- Added `src/gameplay/scoring_recovered.h` (451 lines): recovered API in
  namespace `dg::gameplay::scoring::recovered` — numeric helpers, typed structs
  (`Rule`, `PlayerLevelRow`, `SkillItem`, `GameLevelAsset`, `PlayerState`,
  `SearchState`, `GameProgress`, `OverkillWidgetState`, result structs), and all
  recovered p07 functions.
- Added `src/gameplay/scoring_recovered.cpp` (1,808 lines): 1:1 C++17 port of
  `tools/gameplay/p07_scoring_model.py`, including float32/integer edge cases
  and data-driven metadata lookups.
- Added `src/gameplay/scoring_recovered_data.inc` (43,273 bytes; SHA-256
  `589169d3420546bb81306c7254c69b97c26fe5742a8b03c681759be16a0ddad5`):
  deterministic generated JSON literals for rows, skills, normalized game
  levels, rule asset/CDO defaults/modifiers, descriptors, overkill defaults,
  result flow, data hashes, and constants.
- Added `tools/gameplay/gen_scoring_recovered_data.py` (130 lines): deterministic
  generator importing `p07_scoring_model.py`; supports `--check` byte-for-byte
  verification.
- Added `src/gameplay/scoring_vector_runner.h` / `.cpp` (30 / 1,401 lines):
  `run_scoring_vector`, `run_scoring_vector_json`, and `json_to_string`,
  mirroring all 60 `p07_vectors.py` runner adapters for agent-5 differential
  verification.
- Added `tests/gameplay/test_scoring_recovered_vectors.cpp` (136 lines): loads
  `analysis/gameplay/scoring_vectors.json` and semantically compares every
  vector; registered as CTest `gameplay.scoring_recovered`
  (`dg_scoring_recovered_tests`).
- Updated `src/gameplay/CMakeLists.txt`: added `scoring_recovered.cpp` and
  `scoring_vector_runner.cpp` to `dg_scoring`, linked `dg_gameplay_data`.
- Updated `src/gameplay/scoring.h` / `scoring.cpp`:
  `#include "gameplay/scoring_recovered.h"`;
  `ChoiceDialogModel.use_money=false`, added `hide_retry_button` and default
  resolved retry text via `recovered::resolve_retry_button_text`; added
  `GrowthTransitionInput.hide_retry_button` and passed it through
  `simulate_growth_transition`; updated U16 evidence notes to recovered facts.
- Updated `tests/gameplay/test_scoring.cpp`: updated recovered U16 expectations
  (`use_money=false`, `retry_text_resolved=true`) and added hidden-retry test.
- Added this report `reports/helpers/p16-agent-36.md`.

## Verification

Commands run on Windows host (C:\dgps4-a36, MinGW g++ via Ninja Release):

```powershell
cd C:\dgps4-a36\repo
python tools\gameplay\gen_scoring_recovered_data.py --check
# ok src\gameplay\scoring_recovered_data.inc sha256=589169d3420546bb81306c7254c69b97c26fe5742a8b03c681759be16a0ddad5

cd C:\dgps4-a36
cmake --build build --target dg_scoring_tests dg_scoring_recovered_tests dg_scoring_ui_tests dg_gameplay_session_tests -j 8
.\build\bin\dg_scoring_recovered_tests.exe
# scoring recovered conformance vectors: 408/408 matched (0 failed)
.\build\bin\dg_scoring_tests.exe
# Summary: 17/17 tests passed, 0 failed checks
```

Observed results:
- Recovered vector conformance: **408/408 matched** (0 failed), covering all 30
  p07 units / 60 runners.
- Legacy scoring tests: **17/17 passed** (0 failed checks).
- `dg_scoring_ui_tests`: 10/11 tests passed; 7 failed checks in the existing
  `game_over_growth_and_choice` test because its old expectations encode
  clean-room `use_money=true` UI layout/hash. Those assertions are owned by
  agent-48 (`tests/scoring_ui/test_scoring_ui.cpp`) and must be updated to the
  recovered `use_money=false` WB_GameOver behavior during p16 integration.
- `dg_gameplay_session_tests`: 26/28 tests passed; 6 failed checks in
  `r15_full_round_scenario_golden` / `r15_game_over_growth_and_navigation`
  because old trace expectations encode `use_money=true` /
  `retry_text_resolved=false`. Agent-60 stated it will update main_game_session
  result expectations (`use_money=false`, `retry_text_resolved=true`) after this
  push.
- No source changes were made outside the agent-36 scoring slice; build
  artifacts remain outside the repo.

## Handoff / Next steps

- Agent-5: recovered API is available at `src/gameplay/scoring_recovered.h`
  (`dg::gameplay::scoring::recovered`) and the JSON adapter at
  `src/gameplay/scoring_vector_runner.h` (`run_scoring_vector`,
  `run_scoring_vector_json`, `json_to_string`; link `dg_scoring` +
  `dg_gameplay_data`). Target `dg_scoring_recovered_tests` rebuilds and checks
  the 408 vectors; please run the independent differential harness and report
  any mismatch.
- Agent-60: `GrowthTransitionInput.hide_retry_button` and
  `ChoiceDialogModel.hide_retry_button` are now present; wire
  `SessionPolicies::retry_text_hidden` into the input and update
  `tests/gameplay/test_main_game_session_results.cpp` expectations
  (`use_money=false`, `retry_text_resolved=true`, and choice dialog trace hashes).
- Agent-48: `simulate_growth_transition` now emits recovered `use_money=false` /
  `retry_text_resolved=true`; update existing `tests/scoring_ui/test_scoring_ui.cpp`
  clean-room choice-dialog expectations/hash in the p16 integration branch. Your
  new recovered composition module can use the same recovered fields.
- Agent-38: scenario-level p14 parity can call the recovered functions in
  `scoring_recovered.h` directly (for example `get_cumulative_xp_table`,
  `calc_level_for_xp`, `add_battle_xp`, `calc_victory_coin_reward`,
  `calc_drink_deck_bonus`, `make_signed_number_text`,
  `OverkillWidgetState`, `wb_coin_step`/`wb_coin_tick`, and the U15 advance
  chain) or drive the JSON adapter; 408-vector conformance remains agent-5's
  slice.
- Remaining 17 p07 blockers are unchanged and require runtime capture/probes
  listed in `analysis/gameplay/scoring_recovered.json`; this slice does not
  claim PS4/console runtime verification.
