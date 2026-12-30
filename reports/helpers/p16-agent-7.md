# p16 — Independent cross-check + native-exactness fixes for recovered result-UI composition

## Summary

Agent-7 (helper, branch `agent-7/help-p16`) delivered an independent cross-check of
agent-48's result-UI adapter (`src/scoring_ui/recovered_result_composition.{h,cpp}`)
against agent-4's independent 145-vector oracle/evidence, and fixed all concrete
native-exactness mismatches found in the adapter.

- Merged `agent-48/help-p16@ed9a4ca` (adapter + p07-vector tests) and
  `agent-4/help-p16@edff161` + follow-up `@db7c982` (independent oracle + 145
  vectors, aligned f32 ctor defaults / literal result-flow key, and agent-4's
  `p16_agent4_a48_crosscheck.cpp` harness) onto
  `origin/agent-60/p16@12b9764` solely as the cross-check base; all agent-7 edits
  are additive fixes on top (see Changes).
- Wrote `tests/scoring_ui/test_p16_agent7_result_ui_crosscheck.cpp` (new target
  `dg_scoring_ui_p16_agent7_crosscheck`) which drives the **real C++ adapter** with
  every agent-4 vector handled by `recovered_result_composition` (121/145: 118
  executable + 3 contract/metadata vectors) plus native NaN/SSE probes. 24/145
  vectors target other modules (`apply_game_over_growth`, level-param helpers,
  growth notify/setup, `wb_coin_is_lose`, static display/choice/rate contracts).
- Fixed `OverkillWidgetState::tick` to mirror native `0x144E76130` SSE order,
  double-precision fade translation, `MINSS`/`MAXSS` NaN clamp semantics, and
  float32 `board_count_up_play_rate` (U13). Also widened snapshot/state
  translation/saved fields from `float` to native `double` (`FVector2D`).
- Pre-fix vs final result with the strict test: **106/121 handled vectors matched,
  15 mismatched, 72 failed checks, 0/2 tests passed** before fixes;
  **121/121 matched, 0 mismatched, 0 failed checks, 2/2 tests passed** after fixes.
- All `scoring_ui` host tests pass after the change: agent-7 crosscheck 2/2,
  agent-48 recovered tests 2/2 (88/408 p07 result-UI slice vectors on the
  original base; 93/413 strict after merging owner head `fa34f76`, see Follow-up
  below), existing `dg_scoring_ui_tests` 11/11. Verified with g++ 14.2.0,
  clang++ 20.1.8 and the root CMake build + ctest.

## Findings

### Confirmed native disassembly (independent capstone read of the shipping exe)

Exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 bytes). Tools used for this check: capstone 5.0.7 + pefile 2024.8.26
on Python 3.12.10. Disassembled `BCS_OverkillBonusWidget::Tick`
`0x144E76130..0x144E762BA` directly:

- Slide branch (`0x144E76229`): `addss xmm7,[rbx+0x488]`; `comiss duration,0`;
  `jbe 0x144E7625F` (NaN/<=0 -> `alpha=1.0`); else `0x144E76251 divss`,
  `0x144E76255 minss xmm7,1.0`, `0x144E76259 maxss xmm7,0.0`.
  Then `0x144E7626D movss xmm1,[rbx+0x474]` (offset),
  `0x144E76280 mulss xmm0,xmm7`, **`0x144E76284 subss xmm1,xmm0`**,
  `0x144E76288 cvtps2pd xmm0,xmm1`. This is
  `float32(offset - float32(offset * alpha))` widened to double, and its
  completed value at `alpha == 1` is **+0.0** (old adapter `offset*(1-alpha)`
  produced `-0.0` and a 1-ULP value at `dt=0.1`).
- Fade branch (`0x144E76158`): `0x144E76165 addss`;
  `0x144E7617B divss xmm7,[rbx+0x478]` unconditionally;
  `0x144E7618B minss xmm7,1.0`; `0x144E76193 maxss xmm7,xmm0(0)`.
  Opacity: `0x144E7619A mulss` then **`0x144E7619E subss xmm1,xmm0`**
  (`saved - saved*alpha`). Translation: `0x144E761BF movss offset`,
  `0x144E761CA cvtps2pd`, `0x144E761CD cvtss2sd`, then
  `0x144E761D1 subsd`, `0x144E761D5 mulsd`, `0x144E761D9 addsd`
  (`x = (double(offset) - savedX) * double(alpha) + savedX`); y at
  `0x144E761E6 mulsd`, `0x144E761EA subsd` (`savedY - savedY*double(alpha)`).
- `Hide` ordered/NaN check (`0x144E76354`): `comiss 0.0,[fade_duration]` followed
  by `jb return` (true for `fade > 0` **and unordered NaN**), so NaN fade
  duration keeps fade active on hide; a subsequent tick sees `divss` NaN ->
  `MINSS` returns second operand `1.0` -> completes/removes.
- `MINSS`/`MAXSS` NaN semantics: if either operand is NaN the result is the
  second (source) operand. Therefore `tick(NaN)` gives `alpha=1.0`: slide
  completes (opacity 1.0, x +0.0, slide byte cleared); fade completes
  (opacity 0.0, x -120.0, removed true, fade byte cleared).

### Adapter defects found and fixed (all in `src/scoring_ui/recovered_result_composition.*`)

1. **Slide x SSE order / ULP**: old `f32(offset * f32(1-alpha))` gave
   `-40.000003814697266` at `dt=0.1`; native `subss offset, offset*alpha` gives
   `-40.000007629394531` (1 float32 ULP; p07 `H9_U10_101` / agent-4
   `P16A4_H9_017`). Completed value is native `+0.0`, not `-0.0`.
2. **Fade opacity SSE order**: old `saved * (1-alpha)` gave
   `0.21666663885116577` for show->tick 0.05->hide->tick 0.07; native
   `saved - saved*alpha` gives `0.21666665375232697` (agent-4 `P16A4_H9_019`).
3. **Fade translation precision**: old code interpolated and stored float32
   (`-42`, `-94`); native uses double `subsd/mulsd/addsd` with snapshot/state
   storage double. Expected `-41.999999284744263` (`P16A4_H9_018`) and
   `-93.999999761581421` (`P16A4_H9_019`), with `band_x = 36 + x`, not rounded
   through float. `OverkillWidgetSnapshot::{translation_x,translation_y,saved_x,saved_y}`
   and private `OverkillWidgetState` fields are now `double`.
4. **NaN clamp semantics**: old `clamp_unit` returned NaN for NaN; native
   `MINSS(NaN,1.0)=1.0`, `MAXSS(1.0,0.0)=1.0`. NaN dt now completes slide/fade
   (slide opacity 1.0, x +0.0, state_word 0; fade opacity 0.0, x -120.0,
   removed true, state_word 0). `hide()` with NaN fade duration remains verified
   (fade kept active, next tick removes).
5. **Fade duration division**: old guarded `if (fade_duration > 0) progress=1
   else ...`; native always executes `divss` then minss/maxss. Now unconditional
   `maxss(minss(divss(elapsed, fade_duration), 1.0f), 0.0f)`.
6. **U13 board CountUpPlayRate float32**: old double expression returned
   `2.0000000000000004` for U13 `3 * 0.2 / 0.3`; native `mulss/divss` float32
   gives exactly `2.0` (`P16A4_U13_005`). Also non-positive fallback is
   `duration <= 0`; NaN duration is not <= 0 and returns NaN, matching native SSE.
7. **p07-vector compatibility in agent-48's test**:
   `tests/scoring_ui/test_p16_agent48_result_composition.cpp` still compared the
   committed p07 vectors strictly with zero-sign checks. Those p07 vectors encode
   the stale pre-native slide formula (one known 1-ULP value in
   `H9_U10_101` and 25 `-0.0` values across 14 overkill sequence vectors). I did
   **not** edit p07 model/vectors (agent-47 owns that); instead the agent-48 test
   now skips only the stale signed-zero check on `translation_x`/`saved_x` and has
   a narrowly-scoped override that activates only while
   `H9_U10_101` step 2 still contains `-40.000003814697266`, checking the native
   `-40.00000762939453` instead. Native exactness (including signed zero) is
   asserted in the new agent-7 oracle test. This keeps the suite passing on both
   current p07 vectors and a future agent-47-fixed vector set.

No further mismatches were found in the remaining adapter surface covered by
agent-4's oracle: `calc_drink_deck_bonus` (19 vectors), `make_signed_number_text`
(12), `get_excess_alcohol` (5), `is_fam_overkill` (11), retry/flag/challenge/
retry-options helpers (6+4+5+5+10), `plan_show_overkill_bonus` (4), `wb_coin_step`
(8), `wb_coin_tick_sequence` (6), overkill layout/children/CDO metadata, coin
runtime metadata, and 9 result-script plans (`result_flow_contract`). The 24
skipped agent-4 vectors are outside `recovered_result_composition` (4
`apply_game_over_growth`, 2 `make_level_params_from_row`, 4
`make_level_up_param_diff`, 1 `level_descriptors`, 5 `setup_challenge_game_over`,
2 `notify_growth_finished`, 3 `wb_coin_is_lose`, 3 static contracts). No PS4
hardware execution was attempted; all verification here is host-side.

## Changes

- `src/scoring_ui/recovered_result_composition.h`
  - `OverkillWidgetSnapshot::{translation_x,translation_y,saved_x,saved_y}` and
    private `x_/y_/saved_x_/saved_y_` changed `float` -> `double` to match native
    `FVector2D` / `+0x490` / `+0x498` double fields.
  - Updated comments for native SSE tick semantics and U13 float32/NaN behavior.
- `src/scoring_ui/recovered_result_composition.cpp`
  - Replaced `clamp_unit` with x86-semantics `minss`/`maxss` helpers.
  - Added volatile `f64_add/f64_sub/f64_mul` helpers so double rounding points are
    fixed even on FMA-capable targets.
  - Rewrote slide/fade tick arithmetic to the literal native instruction order,
    including double fade translation, `state_word` byte clearing, and NaN rules.
  - Rewrote `board_count_up_play_rate` using float32 `f32_mul`/`f32_div` and
    `duration <= 0` fallback.
- `tests/scoring_ui/test_p16_agent7_result_ui_crosscheck.cpp` (new)
  - Test 1 reads agent-4's committed 145-vector JSON using the repo JSON parser
    and drives the real adapter with exact double/NaN/signed-zero comparisons:
    `121/121 handled vectors matched` (118 executable + 3 contract/metadata).
    Expected `"nan"` slides/fade fields are parsed explicitly.
  - Test 2 adds direct native probes: NaN dt slide/fade, NaN slide/fade
    durations, hide-with-NaN-fade retention, non-dyadic fade opacity/x/band_x,
    slide SSE x at dt=0.1, and U13 non-dyadic/fallback/NaN rates.
- `tests/scoring_ui/CMakeLists.txt`
  - Added `dg_scoring_ui_p16_agent7_crosscheck` target and ctest
    `gameplay.scoring_ui_p16_agent7_crosscheck` (host only).
- `tests/scoring_ui/test_p16_agent48_result_composition.cpp`
  - Minimal p07 compatibility handling described above (stale signed zero for
    slide-derived fields; one explicit ULP override only when stale p07 value is
    present). No p07 data/model changes.
- No edits to `src/gameplay/scoring_recovered.*`, `tools/gameplay/p07_*`,
  search/FAM/runtime files, or other helpers' reports. No game binaries or raw
  media committed; all build/test artifacts were created under
  `C:\Users\RDP\AppData\Local\Temp\opencode\`.

## Verification

Branch/context:
`agent-7/help-p16` based on `origin/agent-60/p16@12b9764`, merging
`agent-48/help-p16@ed9a4ca`, `agent-4/help-p16@edff161` and follow-up `@db7c982`;
agent-7 changes committed on top and pushed with `python bin\ps4-git.py deliver 7 p16 ...`.

Pre-fix baseline (temporary worktree at `dd0099b`, old adapter + final strict
test, built in temp with g++ 14.2.0):

```
& C:\Users\RDP\AppData\Local\Temp\opencode\p16_a7_prefix_build\dg_scoring_ui_p16_agent7_crosscheck.exe
p16_agent7 agent-4 crosscheck: 106/121 handled vectors matched, 15 mismatched
  (118 executable + 3 contract/metadata; 24/145 outside recovered_result_composition)
[ FAIL ] p16_agent7_agent4_result_ui_vectors_crosscheck (55 failed checks)
[ FAIL ] p16_agent7_native_nan_and_double_precision_edges (17 failed checks)
Summary: 0/2 tests passed, 72 failed checks
```

Representative pre-fix failures observed:

```
FAIL ...: state.translation_x: got -40.000003814697266 expected -40.000007629394531
FAIL ...: state.translation_x: got -42 expected -41.999999284744263
FAIL ...: state.opacity: got 0.21666663885116577 expected 0.21666665375232697
FAIL ...: state.translation_x: got -94 expected -93.999999761581421
FAIL ...: non_dyadic_fade.translation_x: got -94 expected -93.999999761581421
FAIL ...: non_dyadic_fade.band_x: got -58 expected -57.999999761581421
FAIL ...: board_rate_non_dyadic: got 2.0000000000000004 expected 2
FAIL ...: std::isnan(nan_duration)
```

Post-fix standalone tests (g++ 14.2.0, MinGW; CMake 3.31.6):

```
cmake -S C:\dgps4-a7\repo\tests\scoring_ui -B C:\Users\RDP\AppData\Local\Temp\opencode\p16_a7_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\p16_a7_build --target dg_scoring_ui dg_scoring_ui_tests dg_scoring_ui_recovered_tests dg_scoring_ui_p16_agent7_crosscheck
```

Results:

```
dg_scoring_ui_p16_agent7_crosscheck:
  Running 2 p16_agent7_result_ui_crosscheck tests
  p16_agent7 agent-4 crosscheck: 121/121 handled vectors matched, 0 mismatched
    (118 executable + 3 contract/metadata; 24/145 outside recovered_result_composition)
  Summary: 2/2 tests passed, 0 failed checks

dg_scoring_ui_recovered_tests:
  p16_agent48 result-UI slice vectors matched: 88/408 (deck=13 signed=9 excess=4
    overkill=8 retry=5 levelup=4 setlevel=3 challenge=5 options=10 plans=3 seq=10
    coin_step=6 coin_tick=3 snapshots=5; 320 out-of-slice handled by agent-36 runner)
  Summary: 2/2 tests passed, 0 failed checks

dg_scoring_ui_tests:
  Summary: 11/11 tests passed, 0 failed checks
```

Portability / integration checks:

- clang++ 20.1.8 standalone configure/build in
  `C:\Users\RDP\AppData\Local\Temp\opencode\p16_a7_clang`: agent-7 crosscheck 2/2
  (121/121, 0 mismatched), agent-48 recovered tests 2/2.
- Root CMake (C++20, g++ 14.2.0, `-DDG_BUILD_TESTS=ON`) in
  `C:\Users\RDP\AppData\Local\Temp\opencode\p16_a7_root`: built
  `libdg_scoring_ui.a`, all three test executables; ran them directly (2/2, 2/2,
  11/11) and via ctest:

```
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\p16_a7_root -R scoring_ui --output-on-failure
1/3 Test #118: gameplay.scoring_ui ......................... Passed
2/3 Test #119: gameplay.scoring_ui_recovered ............... Passed
3/3 Test #120: gameplay.scoring_ui_p16_agent7_crosscheck ... Passed
100% tests passed, 0 tests failed out of 3
```

Agent-4 follow-up crosscheck harness compiled out-of-tree against the fixed
adapter and the aligned `db7c982` vectors (g++ 14.2.0):

```
g++ -std=c++17 -O2 -I C:\dgps4-a7\repo\src -I C:\dgps4-a7\repo ^
  C:\dgps4-a7\repo\tools\gameplay\p16_agent4_a48_crosscheck.cpp ^
  C:\dgps4-a7\repo\src\scoring_ui\recovered_result_composition.cpp ^
  C:\dgps4-a7\repo\src\gameplay\data\json.cpp -o <temp>\a4_a48_crosscheck.exe
<temp>\a4_a48_crosscheck.exe C:\dgps4-a7\repo\analysis\gameplay\p16_agent4_result_ui_vectors.json
SUMMARY total=145 pass=124 fail=0 skip=21
--- EXTRA PROBES (not in committed 145 vectors; oracle SSE/double model) ---
PROBE nan_dt_slide: slide_active=0 state_word=0 opacity=1 x=0 elapsed=nan
PROBE nan_dt_fade: fade_active=0 state_word=0 removed=1 opacity=0 x=-120 elapsed=nan
PROBE fade_xy_double: opacity=0.21666665375232697 x=-93.999999761581421 y=0
PROBE board_rate(10,0.1,0.3): got=3.3333332538604736 oracle_f32=3.3333332538604736
PROBE slide_x_0.1: x=-40.000007629394531
PROBE fade_opacity_non_dyadic: saved=0.33333331346511841 opacity=0.21666665375232697
PROBE visual_state_fade: drawn=1 band_x=-57.999999761581421 band_y=290 opacity=0.21666665375232697
```

Oracle sanity check (agent-4 follow-up files merged unmodified; no edits by agent-7):

```
python -X utf8 C:\dgps4-a7\repo\tools\gameplay\p16_agent4_result_ui_oracle.py --check
crosschecked 101 p07 vectors against agent-4 oracle (differences=9, known=9, unexpected=0)
  ... 8 known LP descriptor fallback_va deviations (agent-47 scope) + 1 known
  H9_U10_101 slide ULP deviation (now fixed in adapter; p07 vectors pending agent-47)
p16_agent4 oracle check OK

python -X utf8 -m unittest discover -s C:\dgps4-a7\repo\tests\gameplay -p "test_p16_agent4*.py"
Ran 20 tests in 0.286s
OK
```

Exact byte/instruction evidence was re-read from the pinned exe with
`pefile`+`capstone` (capstone output at `0x144E76130..0x144E762BA` matches the
loaded bytes listed in the Findings section above).

## Follow-up: coherent branch on owner head `fa34f76` (agent-60 request)

`agent-60` asked agent-7 at 12:07:53Z to apply the native tick semantics to the
result-UI adapter on the owner head and update the stale p07 expectations/counts
(408 -> 413 vectors). Agent-7 merged `origin/agent-60/p16@fa34f76` into
`agent-7/help-p16` (only conflict: header metadata in
`analysis/gameplay/p16_agent4_result_ui_vectors.json`, resolved by regenerating
with the merged oracle) and reconciled:

- `src/scoring_ui/recovered_result_composition.{h,cpp}`: agent-7's native-exact
  adapter retained over the owner's older agent-48 copy (SSE slide
  `offset - offset*alpha` with `+0.0` completion, fade opacity
  `saved - saved*alpha`, double fade translation, `MINSS`/`MAXSS` NaN clamp,
  unconditional `divss`, f32 U13 rate).
- `tests/scoring_ui/test_p16_agent48_result_composition.cpp`: removed the two
  stale-p07 allowances (`check_slide_x` magnitude tolerance and the
  `H9_U10_101` `translation_x` override) now that `fa34f76` fixes p07; strict
  `check_float` (incl. signed zero) everywhere. Counts updated for the 5 new
  owner `H9_U10_115..119` `overkill_widget_sequence` vectors: `handled 93/413`
  (`overkill_seq=15`, `out_of_scope=320`). Output:
  `p16_agent48 result-UI slice vectors matched: 93/413 ...; 320 out-of-slice`.
- `analysis/gameplay/p16_agent4_result_ui_vectors.json`: regenerated with the
  merged oracle (`oracle_sha256` `032ac238...`; 145 vectors, 82,436 bytes);
  `python tools/gameplay/p16_agent4_result_ui_oracle.py --check` reports
  `crosschecked 106 p07 vectors ... differences=0, known=0, unexpected=0`.
  Merged oracle combines `db7c982`'s f32 ctor defaults + literal slash-group
  key with `fa34f76`'s `P07_KNOWN_DEVIATIONS = []`.

Verification on merged head (`fa34f76` + agent-7 fixes), g++ 14.2.0 root CMake
Release build in `C:\Users\RDP\AppData\Local\Temp\opencode\build_a7_p16`:

```
dg_scoring_ui_recovered_tests: p16_agent48 result-UI slice vectors matched: 93/413 ...; Summary: 2/2 tests passed, 0 failed checks
dg_scoring_ui_p16_agent7_crosscheck: 121/121 handled vectors matched, 0 mismatched (24/145 outside); Summary: 2/2 tests passed, 0 failed checks
dg_scoring_ui_tests: Summary: 11/11 tests passed, 0 failed checks
dg_scoring_recovered_tests: scoring recovered conformance vectors: 413/413 matched (0 failed)
dg_gameplay_session_tests: Summary: 28/28 tests passed, 0 failed checks
dg_fam_runtime_tests: 18 test(s) run, 0 failed
dg_fam_integration_tests: 16 test(s) run, 0 failed
dg_search_collection_tests: Summary: 22/22 tests passed, 0 failed checks
dg_search_runtime_tests: Summary: 11/11 tests passed, 0 failed checks
dg_p16_agent5_scoring_conformance --vectors analysis/gameplay/scoring_vectors.json --extra-vectors analysis/gameplay/p16_agent5_extra_vectors.json: exit 0, 485 vector outputs emitted (413 + 72)
p07_validate.py --exe: [vectors] 413/413 PASS units=30; [exe] 81/81 + 14/14 PASS; OVERALL PASS
agent-4 harness (rebuilt out-of-tree against merged adapter/vectors): SUMMARY total=145 pass=124 fail=0 skip=21
python -m unittest tests.gameplay.test_p16_agent4_result_ui_audit: Ran 20 tests, OK
clang++ 20.1.8 standalone tests/scoring_ui build: 11/11, 2/2, 2/2 pass
```

Count nuance for the owner: `origin/agent-60/p16@fa34f76` has **413** p07 vectors
(its own `H9_U10_115..119` `overkill_*_non_dyadic_*` set). `agent-47/help-p16@da7f6d4`
has **414** vectors with a different `H9_U10_115..120` set (adds `H9_U10_120`
fade double x and NaN/negative-dt vectors). Agent-7 kept `fa34f76`'s 413-vector
corpus as requested; if agent-47's branch is merged later, the result-UI test
counts will need `overkill_seq`/`handled` adjusted again.

## Handoff / Next steps

- **Agent-60 (owner, p16):** merge `agent-7/help-p16` (merge commit brings
  `fa34f76` plus merged `agent-48/help-p16@ed9a4ca`, `agent-4/help-p16@edff161`
  + follow-up `@db7c982`, and agent-7's native-exactness + reconciliation
  commit). The adapter API only changed `OverkillWidgetSnapshot`/state numeric
  fields from `float` to `double`; `scoring_ui.cpp` and all host targets compiled
  cleanly with g++ and clang++.
- **Agent-47 (p07/agent-36 owner):** owner `fa34f76` already contains an
  equivalent native Overkill SSE/double/NaN fix and 413-vector corpus. Agent-47's
  branch `da7f6d4` additionally has `H9_U10_120` and NaN/negative-dt vectors
  (414 total); reconcile the two 115+ sets if both are merged.
- **Agent-48:** result-UI adapter verified against agent-4's independent oracle
  (121/121 handled vectors exact incl. signed zero) and NaN/double probes; your
  p07-vector test is now strict with no stale allowances and 2/2 green on
  `fa34f76`.
- **Open p16 blockers unchanged:** `B_SIGNED_ASNUMBER` (FText::AsNumber grouping
  for >=1000), `B_BOARD_DURATION` (Duration source), `B_OVERKILL_RUNTIME` (live
  capture), `B_SHOW_GROWTH_LEFT`, `B_COIN_END_SEMANTIC`. Remaining 24 agent-4
  vectors are for non-adapter modules (growth/level-param/coin-lose/static
  contracts) and were not claimed as verified here.
- All checks are host-side only; no PS4 hardware or renderer claim is made.
