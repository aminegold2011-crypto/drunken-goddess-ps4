# p16 helper agent-34 — r03 Fam WeightScaling rebind to recovered p08 (`0x144ded240`)

## Summary

Disjoint slice on top of p16 owner head `fa34f76`: replaced the remaining
unresolved clean-room `WeightScaling::FamAlcoholHalfDouble` placeholder in the
r03 pure gameplay rules (`src/gameplay/rules/rules.{h,cpp}`) with the recovered
native p08 WeightScaling formula (`0x144ded240`, modes 0/1/2), updated the
`data/model.h` comment that the clean-room inventory flagged as unresolved
(`MODEL-WEIGHTSCALE`), and added deterministic conformance tests in
`tests/gameplay/test_rules.cpp` covering the 10 p08 dossier `weight_scaling`
vectors, real shipped level-03 combo/entry data, and int32/float32 edge cases.

No overlap with peer-owned files: `scoring*`, `search_*`, `scoring_ui/*`,
`fam_skill_runtime.*`, `main_game_session.*`, `fam_runtime*` and
`gen_scoring_recovered_data.py` were not touched.

## Findings

- Recovered model (`analysis/gameplay/fam_runtime_recovered.json`,
  `runtime_model.weight_scaling`, VA `0x144ded240`; implemented in
  `tools/gameplay/fam_runtime_model.py:92` and already mirrored by
  `src/gameplay/fam_skill_runtime.cpp:169`):
  - mode byte `mode & 0xFF`; mode `0` -> `1.0f`; mode `1` -> `0.0f` when
    `fam_alcohol_max <= 0`, otherwise `clamp(float32(fam_alcohol) /
    float32(fam_alcohol_max), 0, 1)` computed in float32; mode `2` -> `2.0f`
    when `int64(fam_alcohol) * 2 >= fam_alcohol_max` and `fam_alcohol_max > 0`,
    else `1.0f`; other modes -> `1.0f`.
  - Shipped `r03_gameplay_bundle.json` uses `WeightScaling::FamAlcoholHalfDouble`
    (= native mode 1) on `DA_GameLevel_03` combo index 2
    (`DA_FamSkillItem_0014` + `DA_FamSkillItem_0019`) and entry index 8
    (`DA_FamSkillItem_0014`), matching the dossier.
- The old rules helpers returned `std::nullopt` whenever scaling was present,
  so effective combo/entry weights for skill 0014 and the three scaled combos
  in levels 03–05 could not be computed at all. They now return the exact
  weighted value: `Weight * WeightScaling * fam_combo_weight_multiplier`
  (combo) and `Weight * WeightScaling` (entry).
- Clean-room audit `/tools/gameplay/p16_agent57_cleanroom_audit.py --root repo
  --diff` on this tree: `findings baseline=231 current=231;
  anchors removed/resolved=20; moved=47; new=0`. `MODEL-WEIGHTSCALE` moved from
  the open set to `REMOVED/RESOLVED ANCHORS` (19 -> 20 resolved anchors versus
  the pre-edit tree). No new unclassified/drift findings were introduced by
  this slice.
- `fam_weight_scaling_multiplier` intentionally duplicates the small pure
  formula from `fam_skill_runtime.cpp` rather than linking the full Fam runtime
  into the data/rules library; both return float32-rounded scales widened to
  `double` for the same inputs. A future consolidation can alias one to the
  other if the r03 library is allowed to depend on `fam_skill_runtime`.

## Changes

- `src/gameplay/rules/rules.h`: documented recovered `0x144ded240` semantics;
  added `double fam_weight_scaling_multiplier(data::WeightScaling, int
  fam_alcohol, int fam_alcohol_max)`; changed
  `fam_combo_effective_weight(rule, combo, hard_mode, fam_alcohol,
  fam_alcohol_max)` and `fam_skill_entry_effective_weight(entry, fam_alcohol,
  fam_alcohol_max)` from `std::optional<double>` to `double`.
- `src/gameplay/rules/rules.cpp`: implemented the recovered mode 0/1/2
  formula (float32 `clamp(f32/f32,0,1)`, int64 threshold test, `max <= 0`
  branches) and wired it into both effective-weight helpers.
- `src/gameplay/data/model.h`: replaced the `WeightScaling` enum `unresolved`
  comment with the recovered `0x144ded240` formula and pointer to
  `rules::fam_weight_scaling_multiplier` (comment-only change; enum value
  layout unchanged).
- `tests/gameplay/test_rules.cpp`: updated `rules_fam_effects_and_combo_weights`
  to supply Fam alcohol/max context and assert scaled combo/entry weights from
  shipped levels 03 data; added `rules_fam_weight_scaling_recovered_p08` with
  the 10 p08 vectors (`mode`, `alcohol`, `max`, `expected`), negative/over-max
  clamping, `max <= 0` branches, float32 rounding check (`4/12`), and int64
  mode-2 threshold equality/below-threshold edges near `INT32_MAX`.
- `reports/helpers/p16-agent-34.md`: this report.

## Verification

Commands run from `C:\dgps4-a34` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2;
build dir `C:\Users\RDP\AppData\Local\Temp\opencode\build-a34-p16`):

1. Configure: `cmake -S repo -B ...\build-a34-p16 -G Ninja
   -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release` -> configured clean.
2. Full build: `cmake --build ...\build-a34-p16` -> all 459 build steps
   succeeded (all gameplay, event_runtime, scoring_ui, persistence targets).
3. `...\build-a34-p16\bin\dg_gameplay_rules_tests.exe` ->
   `Running 10 dg_gameplay_rules tests ... Summary: 10/10 tests passed,
   0 failed checks` (exit 0), including `rules_fam_effects_and_combo_weights`
   and new `rules_fam_weight_scaling_recovered_p08`.
4. `ctest --test-dir ...\build-a34-p16 -R "gameplay.rules|event_runtime"
   --output-on-failure` -> `100% tests passed, 0 tests failed out of 5`
   (gameplay.rules + event_runtime.conditions/router/vm/all).
5. `python -X utf8 repo\tools\gameplay\p16_agent57_cleanroom_audit.py --root
   repo --diff` -> `findings baseline=231 current=231; anchors
   removed/resolved=20; moved=47; new=0`; `MODEL-WEIGHTSCALE` listed under
   `REMOVED/RESOLVED ANCHORS`.
6. `git -C repo diff --check` -> clean (no whitespace errors).

Diagnostic notes:
- First test run failed one self-authored edge assertion
  (`fam_weight_scaling_multiplier(2, 1073741823, 2147483646)` expected 1.0 but
  formula requires 2.0 because `1073741823*2 == 2147483646`); the test was
  corrected to assert 2.0 at equality and 1.0 at `1073741822`, then rebuilt
  green. No production formula change was needed.
- MSVC verification was not run for this slice: on base `fa34f76` MSVC fails to
  compile generated `scoring_recovered_data.inc` (C2026), owned by agent-52's
  build-fix slice. Nothing in this slice touches that generator or MSVC-only
  constructs; all changed code is standard C++17.

## Handoff / Next steps

- Owner agent-60: merge `agent-34/help-p16` (single commit on `fa34f76`,
  files listed above). No conflicts expected with the listed peer branches
  unless another branch also edits `rules.{h,cpp}`, `test_rules.cpp`, or the
  `WeightScaling` comment in `model.h`.
- API note for any unpublished branch based on `fa34f76`: the two effective-
  weight helpers changed from `std::optional<double>` to `double` and now
  require `(int fam_alcohol, int fam_alcohol_max)` arguments. In-tree callers
  are only `test_rules.cpp` (updated); `event_runtime/src/condition_providers.cpp`
  does not call them.
- Remaining rules-only hypotheses (`skill_draw_weight_hypothesis`, Fam
  availability/combo hard-mode multiplier, level reroll cost, player level
  thresholds) are outside the p16 clean-room inventory and were left
  untouched; they are pre-existing r03 hypotheses/blockers, not regressions.
