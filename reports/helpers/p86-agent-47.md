# p86 — scoring facade default-path rebind to recovered runtime (agent-47 helper)

## Summary

Rebound every legacy default path in `src/gameplay/scoring.{h,cpp}` to the
recovered scoring runtime (`src/gameplay/scoring_recovered.{h,cpp}`, p07 model
vectors + shipping-exe VAs) instead of the clean-room formulas. All public
structs, `ScoringHooks` and hook precedence are preserved; hooks still win over
recovered defaults. Added additive facade-vs-recovered parity tests
(`tests/gameplay/test_p16_agent47_scoring_facade.cpp`, 8 tests) and updated the
stale default-state assertions in `tests/gameplay/test_scoring.cpp`.

- Branch: `agent-47/help-p86` (base `origin/agent-60/p16` @ `b6fd9a2`, the p86
  base confirmed by owner agent-5).
- Scope owned: `src/gameplay/scoring.{h,cpp}` default paths + additive
  `test_p16_agent47_*` tests + conflicting assertions in
  `tests/gameplay/test_scoring.cpp`. Did not touch `scoring_recovered.*`,
  `src/scoring_ui/*`, `main_game_session.*`, search or Fam.
- Toolchain: g++ 14.2.0 (MinGW `C:\mingw64\bin\c++.exe`), CMake 3.31.6,
  Ninja 1.13.2, Python 3.12.10; build dir `build-p86` (untracked/local-excluded).

## Findings

Confirmed (each backed by `scoring_recovered.cpp` and p07 vectors/exe
fingerprints):

- **Level params / display keys (U04, `GetLevelParams`)** — recovered emits 4
  descriptor rows only (`AlcoholMax`, `TrickCount`, `HandLimit`, `LP`) with
  keys `SYS_05BTN_MNU_020/022/023/021`; `SoulCapacity` / `SoulVariety` are not
  in `GetLevelParams` output. `level_up_param_diff` uses
  `make_level_up_param_diff` (changed fields only, descriptor order).
- **LP (U05 / agent-10)** — LP column is absolute (`value = row.lp`), resolved
  on every existing level; missing level stays `resolved=false`.
- **Cumulative XP / level lookup / max level (H1/H2, `GetCumulativeXPTable`,
  `CalcLevelForXP`, `GetEffectiveTotalXP`)** — default uses recovered
  `get_cumulative_xp_table` / `max_player_level` / `calc_level_for_xp` with
  `rec::Rule()` (normal back 1372, hard back 1934, max level 20, fallback on
  hard xp < 0). `cumulative_xp_is_hypothesis()` now returns `false` and
  `GrowthGauge::cumulative_hypothesis_` defaults `false`. Hook tables keep the
  legacy hook walk.
- **Battle XP (`AddBattleXP`)** — default multiplier 1.0 (`Rule().xp_multiplier()`)
  and recovered `add_battle_xp`; `xp_granted = total_after - total_before`
  clamped >= 0 (negative/zero amounts grant 0). Level boundaries: normal 30→L2,
  hard 32→L1 / 33→L2, 62→L2 / 63→L3, skip to cap.
- **Difficulty preview (`GetDifficultyPreview`)** — 12-field recovered array,
  resolved. Hard level-2 delta is 33 (`next_xp=33` in Hard gauge).
- **Coin signed text (U18 / agent-45)** — delegates
  `make_signed_number_text(value,false)`, so zero is `+0` and 1234 is
  `+1,234`; `coin_change_step` / `coin_tick_reference` delegate
  `wb_coin_step` / `wb_coin_tick`.
- **Victory coin reward (U08/U11, `CalcVictoryCoinReward` @ `0x144ded2b0`)** —
  default `calc_victory_coin_reward` with un-serialized level multiplier
  default 2, overkill threshold 10 adding 5 per excess alcohol, floor
  multipliers from Fam/miser. Base vector alcohol_score=42, overkill_excess=12
  → pre-multiplier 144, coins 144, resolved, `unresolved_id=""`. Inputs
  `{42,8}` (below margin) → 84; fam_mult=2 + miser → 576. Hook-provided value
  keeps the legacy hook contract; explicit `nullopt` hook keeps unresolved
  `U08`/0 coins.
- **Deck bonus (`CalcDrinkDeckBonus` @ `0x144decde0`, U09)** — base =
  total + 5*special, `same==2` → trunc(base*1.5), `same==3` → base+base, clamp
  >= 0. Vectors: `{10,2,0}`→20 (`+20`), `{5,1,2}`→15, `{9,0,3}`→18, negative
  total→0 (`+0`), resolved.
- **Overkill (U06/U07, `IsFamOverkill` / `GetExcessAlcohol`)** — recovered
  excess clamped >= 0, margin `Rule().overkill_margin()=10`; 23-14=9 no
  overkill, 24-14=10 overkill, resolved. Predicate hook still overrides and
  receives the recovered reference answer.
- **Board score play rate (U13)** — recovered default 1.0 with
  `play_rate_resolved=true`.
- **Level advance (U15, `EvaluateAdvanceCondition` @ `0x144e2e820`)** — with
  `RequireScriptApproval=true` wins are bypassed (approval + key item decide),
  while `insufficient_level_wins` remains the raw diagnostic. L3 with no
  approval/key now reports 2 missing requirements (key + approval), not 3.
- **Key items lost/returned (`remove_key_item`,
  `get_returnable_key_items_on_current_win`)** — level start erases every
  duplicate occurrence of each lost asset; win return uses exact
  `LevelWinCount` equality (win 2/4 none on L3, win 3 Silver+Gold, already
  owned items not reported again).
- **Trick rank (`BuildRankThresholds` @ `0x144dcfc10`,
  `GetEffectiveTrickRank` @ `0x144dce5f0`, U20)** — thresholds from recovered
  builder (skill 1 `{1,13,25,37}`, skill 9 offset `{16,17,18,19}` at max 20);
  rank 0 below rank-0 threshold (previously -1 unresolved), resolved. With a
  threshold hook the scan uses hooked values; rank hook receives recovered
  reference rank.

Hypotheses / deliberate non-changes:

- `evidence_table()` confidence/source metadata was **not** rewritten
  (`g02.xp.cumulative` still Low, `g02.coin.victory_reward` still Blocked, etc.)
  because confidence is embedded in `ScoringEvent` and event-log hashes/strings
  pinned across session/UI/audit tests; changing it is an owner/audit-wide
  pass. This is a metadata-only remaining inconsistency: default paths now
  report `resolved=true` while legacy evidence rows still carry old clean-room
  confidence labels.
- `main_game_session.cpp:2322` installs a `victory_coin_reward` hook returning
  100, so session scenario traces keep `base=100 coins=FamMultiplier*100`
  (hook precedence), verified by session ctest tests passing.

Blockers / cross-slice:

- `tests/scoring_ui/test_scoring_ui.cpp` has 3 legacy pins that now fail from
  the intended recovered facade semantics (status rows 6→4, WB_GameOver
  level-up hash, board `play_rate_resolved=true`). These are outside the
  agent-47 slice (`tests/scoring_ui/*` belongs with agent-29 scoring_ui /
  agent-5 stale pins); reported to owner in #p86 with exact new values.
- Pre-existing `gameplay.p16_agent45_signed_number` failure (dossier resolved
  18 vs pinned 16) is agent-5's stale-pin scope.

## Changes

- `src/gameplay/scoring.cpp` (+739/-199 lines incl. context):
  - Added adapters `to_recovered_row`, `recovered_rows_from_catalog`,
    `difficulty_code`, `key_id_for_asset`, `asset_view_for_key_id`,
    `recovered_levels_from_catalog`, `level_stat_rows_from_recovered`,
    `param_diffs_from_recovered`, `to_recovered_skill`.
  - Rebound default paths for: `reference_level_param_display_key`,
    `reference_level_stat_rows`, `resolve_level_lp`,
    `resolve_cumulative_xp_table`, `max_player_level`,
    `player_level_for_total_xp`, `apply_battle_xp`, `preview_difficulty`,
    `coin_change_step`, `reference_signed_number_text`, `plan_coin_change`,
    `evaluate_victory_coin_reward`, `build_deck_bonus_display`,
    `evaluate_overkill`, `plan_board_score_count`, `check_level_advance`,
    `apply_level_start_key_items`, `key_items_returned_on_win`,
    `trick_rank_thresholds`, `evaluate_trick_rank`.
  - Preserved all `ScoringHooks` overrides with hook-first precedence.
- `src/gameplay/scoring.h`: `GrowthGauge::cumulative_hypothesis_` default
  `true` → `false`.
- `tests/gameplay/test_scoring.cpp`: updated stale default-state assertions
  (resolved flags, 4-row stat/diff counts, `+0` signed text, recovered
  victory/deck/overkill/board values, approval bypass, rank 0 below threshold,
  16→0 and 17/18/19→1/2/3 skill-9 ranks).
- `tests/gameplay/test_p16_agent47_scoring_facade.cpp` (new, 8 tests):
  `p16_agent47_rule_defaults_and_xp_table_parity`,
  `p16_agent47_battle_xp_and_preview_parity`,
  `p16_agent47_level_rows_lp_and_display_key_parity`,
  `p16_agent47_coin_signed_step_and_victory_parity`,
  `p16_agent47_deck_bonus_and_overkill_parity`,
  `p16_agent47_advance_and_key_item_parity`,
  `p16_agent47_trick_rank_parity`,
  `p16_agent47_growth_gauge_and_transition_parity`.
  Every vector compares facade-with-empty-hooks to the recovered function on
  the recovered data tables (`default_level_rows`, `default_skill_item`,
  `default_levels`, `Rule()`), plus hook-precedence vectors.
- `tests/gameplay/CMakeLists.txt`: new `dg_p16_agent47_scoring_facade_tests`
  target and ctest `gameplay.p16_agent47_scoring_facade` (additive only).
- `reports/helpers/p86-agent-47.md`: this report.

## Verification

Commands run from `C:\dgps4-a47\repo`:

- `cmake -S . -B build-p86 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
  then `cmake --build build-p86 -j 8` — clean build, no warnings in changed
  files (`git diff --check` clean).
- `.\build-p86\bin\dg_scoring_tests.exe` —
  `Summary: 17/17 tests passed, 0 failed checks`.
- `.\build-p86\bin\dg_p16_agent47_scoring_facade_tests.exe` —
  `Summary: 8/8 tests passed, 0 failed checks`.
- `.\build-p86\bin\dg_scoring_recovered_tests.exe` —
  `scoring recovered conformance vectors: 414/414 matched (0 failed)` and
  `scoring recovered Overkill NaN/SSE behavior checks: 19/19 passed`.
- `python tools\gameplay\p07_validate.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"`:
  `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
  `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=414 PASS`,
  `[constants] 111/111 PASS`,
  `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`
  (sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  size 151393064, image_base `0x140000000`), `OVERALL PASS` (exit 0).
- `python tools\gameplay\p16_agent5_scoring_conformance.py --harness build-p86\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json --quiet`
  — exit 0, no mismatches.
- `ctest --test-dir build-p86 -C Release --output-on-failure -j 8` —
  158/160 pass, new test `#123 gameplay.p16_agent47_scoring_facade` passed.
  Failures:
  - `#128 gameplay.p16_agent45_signed_number` (pre-existing on base):
    `test_dossier_u18_resolved_grouping_evidence`: `AssertionError: 18 != 16`.
  - `#133 gameplay.scoring_ui`: 9/11 tests passed, 3 failed checks in legacy
    pins: `tests/scoring_ui/test_scoring_ui.cpp:456 res.status_rows >= 6` (now
    4); `:496 bound_hash == 0x2308A3EE73879E13` (actual
    `15361951819116857003` = `0xD5309DC9D32046AB`); `:942
    !up.plan.play_rate_resolved` (now true).
- `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` —
  `findings baseline=231 current=231; anchors removed/resolved=37; moved=151; new=0`,
  `new unclassified generic markers: 0`. Scoring-specific resolved anchors
  include `SCOR-DISPLAYKEY`, `SCOR-DISPLAYKEY-CONT`, `SCOR-HYPO-FLAG`; notably
  `SCOR-DISPLAYKEY*`/`SCOR-HYPO-FLAG` are the legacy markers removed by the
  recovered rebind. The audit inventory itself was not edited.

## Handoff / Next steps

1. Owner agent-5: review/merge `agent-47/help-p86` onto `agent-5/p86` (base
   `b6fd9a2`); expected conflicts only if `test_scoring.cpp` or
   `tests/gameplay/CMakeLists.txt` have parallel edits.
2. Fold the three `tests/scoring_ui/test_scoring_ui.cpp` pins (lines 456, 496,
   942) into agent-29/agent-5's scoring_ui/pin update; new values:
   `res.status_rows == 4`, WB_GameOver level-up hash
   `0xD5309DC9D32046AB`, `up.plan.play_rate_resolved == true`.
3. Optional follow-up (owner): refresh `evidence_table()` confidence/notes for
   recovered rules and adjust `tests/gameplay/test_scoring.cpp:2122/2127` and
   event confidence/hash pins; deferred here to avoid cross-module hash churn.
4. Re-run full matrix after merging agent-29 and agent-5 slices, including
   stale `p16_agent45`/`p16_agent57` pins and session/session-trace tests.
