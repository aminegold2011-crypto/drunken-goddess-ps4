# p87 — Agent-57 independent real-exe native level/cost vectors

## Summary

Independent helper slice for task `p87` (owner agent-50), delivered on branch
`agent-57/help-p87`, fast-forwarded to owner head
`4f5336df57f5e4889df6f811ba21dad248d8487c` (which includes the D1/D2 errata)
and containing exactly three new files:

- `tools/rev/p87_agent57_level_cost_native.py` — deterministic generator,
  real-exe Unicorn harness, independent Python oracle, and throwaway C++
  parity checker.
- `analysis/gameplay/p87_agent57_level_cost_native.json` — schema
  `dgps4.p87.agent57.level_cost_native.v1`, **1,208 top-level vectors / 1,226
  checks including 18 sequence steps**, all executed from the pinned original
  shipping Windows executable.
- `reports/helpers/p87-agent-57.md` — this report.

The real native bodies of `GetRoundCostBase` (`0x144de6ab0`), `GetRoundData`
(`0x144de6b00`), `GetCurrentFamAlcoholMax` (`0x144df0df0`),
`GetRerollBaseCost` (`0x144df0f90`), `GetRerollCost` (`0x144df0c30`),
`GetFamRuleChangeCost` (`0x144df1400`), `CostScaler` (`0x144decd20`), and
`FreeRerollCountSum` (`0x144e2da80`) were executed unpatched. Only documented
engine resolver/lookup boundaries were stubbed at their ABI boundaries (list
below). Every vector was also checked against an independent Python model
inside the generator; the final run emitted 0 model mismatches.

Pinned original executable (read locally, never committed):
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
size **151,393,064 bytes**, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Findings

### Vector counts (final JSON)

Cooked data: 5 levels (`DA_GameLevel_01..05`), 111 rounds total
(3/3/3/3/99). Cooked vector counts per group: `round_cost_base` 111,
`round_data` 111, `alcohol_max` 222 (111 rounds × mult 1.0 and 1.5),
`reroll_base_cost` 111, `reroll_cost` 121, `rule_change_cost` 143.

| Group | Total entries | Cooked entries |
|---|---:|---:|
| `cost_scaler` | 34 | 0 |
| `round_cost_base` | 133 | 111 |
| `round_data` | 125 | 111 |
| `alcohol_max` | 281 | 222 |
| `reroll_base_cost` | 132 | 111 |
| `reroll_cost` | 263 | 121 |
| `reroll_cost_sequences` | 4 containers (18 steps) | 0 |
| `rule_change_cost` | 236 | 143 |

JSON size **2,641,758 bytes**, sha256
`22f8ead51b7de3a8576d720cd8006c0aad96a5af4b63e9fef0f208a058a4a9f3`.
Generator: 5,797 lines, 212,944 bytes, sha256
`2c3d123930ec40f65fc0841e02c3112561225b964e5426fd94b4378b4acb949f`.

### Confirmed native behavior (executed real bodies)

- **`GetRoundCostBase` `0x144de6ab0`** (67 B): when `level+0x38` round count
  is zero it selects the static default row `0x14793b880`
  (`[0,0,10,0]`), whose override is 0, so the result is the raw level base
  `[level+0x50]`. With rounds it clamps the requested round argument to a
  row; returns the row override when `> 0`, otherwise the raw level base.
  The level-1 asset omits `RerollCostBase`; the CDO ctor writes `[+0x50]=10`
  at `0x144de68a8` (`c743500a000000`), giving level 1 base 10.
- **`GetRoundData` `0x144de6b00`** (55 B): same row selection; count zero
  returns the static default row `0x14793b880` = internal level 0,
  FamTableLevel 0, FamAlcoholMax 10, override 0.
- **`GetCurrentFamAlcoholMax` `0x144df0df0`** (219 B): calls the progress
  subsystem getter twice; missing subsystem or null current level returns
  **12**. Otherwise reads the round row via `GetRoundData(level, sub+0x274+1)`,
  reads multiplier `[difficulty+0x48]` (finite and non-negative, else f32
  1.0), computes `((double)(2*mult)) * (double)base - 0.5`, converts with
  `cvtsd2si` (round-to-nearest-even), arithmetic `>> 1`, floors at 1, and
  returns the low 32 bits. Confirmed across all 111 cooked rounds × 1.0/1.5
  plus 59 edge vectors (missing subsystem/level, empty level static row,
  rounding half cases, multiplier categories, INT_MAX).
- **`GetRerollBaseCost` `0x144df0f90`** (115 B): gets current level and
  round index via the subsystem; missing subsystem/current level returns
  **10**; otherwise calls `GetRoundCostBase(level, round+1)` and clamps a
  negative result to 0.
- **`GetRerollCost` `0x144df0c30`** (244 B): base from
  `GetRerollBaseCost`; count is `max(arg,0)`; current epoch is
  `[ctx+0x37c]`. On same-epoch `count >= [ctx+0x670]` the native path
  returns `[ctx+0x670]` as the cached max and **does not write** `[ctx+0x66c]`
  or `[ctx+0x670]`; `delta = i32(count - cached_max)` (32-bit wrap, later
  clamped `>= 0`). Otherwise it stores epoch and count with `delta = 0`.
  Free count comes from the real 13-byte `FreeRerollCountSum` `0x144e2da80`
  (`[free+0x2b4] + [free+0x24c]` in int32, wrapping), then clamped `>= 0`;
  free is subtracted from delta with another clamp. Base is clamped `>= 0`;
  final cost is `CostScaler(double(effective_delta) * double(base),
  price=[ctx+0x39c], reroll_mult=[difficulty+0x34] or f32 1.0 when no
  subsystem)`. D1 no-write-back was observed directly (for example cached=3,
  count=5 -> cost 2×base, cache stays 3; repeated call with count=4 re-prices
  from the original cache).
- **`GetFamRuleChangeCost` `0x144df1400`** (578 B): on epoch mismatch it
  resets `rule_epoch=current_epoch`, `change_count=0`, qword fields at
  `+0x698/+0x6a0` to 0, bytes at `+0x6a8/+0x6b0` to 0, dwords at
  `+0x6ac/+0x6b4` to -1; on same epoch these sentinel values are preserved.
  Combo branch when `(byte[+0x690]!=0 || qword[+0x688]!=0)`, table level
  non-null and `[table+0x158]!=0`: cached combo cost `[+0x694]` is used when
  `!= -1`, otherwise `GetComboChangeCost(table,selected,partner)`. Non-combo
  always calls `GetSingleChangeCost(table,selected)` even when table is null.
  A lookup result `!= -1` returns `CostScaler(max(result,0), price, mult)`
  directly (including valid single costs and negative results clamped to 0);
  lookups returning `-1` (both single and combo fallback) fall through to the
  generic path: selector cache get/set handling (global addref byte
  `0x14808a9c0 == 0` so addref is skipped in this shipping image), base =
  `current_level ? GetRoundCostBase(level, round+1) : 10`, clamped `>=0`;
  `count = i32(change_count + 1)` clamped `>=0`; final
  `CostScaler(double(count) * double(base), price, mult)`.
  `change_count=INT_MAX` wraps `+1` to INT_MIN -> 0.
- **`CostScaler` `0x144decd20`** (177 B): converts both multiplier arguments
  to float32, substitutes 1.0 for non-finite/negative, multiplies
  `(double(b)*value)*double(c)`, floors, clamps to `[0, INT_MAX]`
  (NaN/positive infinity become INT_MAX through `minsd`). All 34 vectors
  match the C++ implementation 34/34.

### Static pins (all verified in `source_of_truth`)

| Object | VA | Size | SHA-256 |
|---|---|---:|---|
| `GetRoundCostBase` | `0x144de6ab0` | 67 | `3c45e71f058e660b12fbab1c0223b5f4b0688d13d3c1db2cf93a1ae2a701f857` |
| `GetRoundData` | `0x144de6b00` | 55 | `6bef5a41fd3a4cbd8c887c45a7df6913202e0755a0639d245ee9243b82795215` |
| `GetCurrentFamAlcoholMax` | `0x144df0df0` | 219 | `0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360` |
| `GetRerollBaseCost` | `0x144df0f90` | 115 | `4665f70f7d46cf8574f2d65378e3085266149bdbabb3963235887bad2b21cf78` |
| `GetRerollCost` | `0x144df0c30` | 244 | `fa6dda156d306c360b5c5b04379c98ce466903913d411e071be4947a041ec940` |
| `GetFamRuleChangeCost` | `0x144df1400` | 578 | `9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687` |
| `CostScaler` | `0x144decd20` | 177 | `bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636` |
| `FreeRerollCountSum` | `0x144e2da80` | 13 | `f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973` |
| GameLevel ctor (static ref) | `0x144de6870` | 576 | `656a7c44aa4f66874383a7be18c6f2937c863d18f9c7331d0f5ec60b4e18ddce` |
| CDO base bytes at `0x144de68a8` | `0x144de68a8` | 7 | `c30c5219cfa414a0ce984363a7faa5169bd83188b04de1adaeb13bc37daf4945` |
| DemoFlagHelper (`32 c0 c3`) | `0x144480680` | 3 | `01cb47d078b4841b8408ec4fe278efa83115c6f6e101972987507d2b2b57dcf0` |
| Default round row | `0x14793b880` | 16 | `4ab5e45571b9db4e2d397a37fe9ef3b436ccd6f764544c306518f679774e5f37` |

Other pinned evidence: `_finite` IAT slot `0x1468f2910` raw bytes
`14b3620800000000`, sha256
`58813a73618e83620b3ee686373c71a2e4ec869f8769ab77973d5c0e42b3685e`,
import `api-ms-win-crt-math-l1-1-0.dll!_finite`; constants `f32_one`
`0x146926338` sha `e00e5eb9...`, `f64_half` `0x146926380` sha `4cfa5b42...`,
`f64_intmax` `0x14695a190` sha `d31fd890...`, `f32_two` `0x146952df8` sha
`d88c86f1...`; global addref flag `0x14808a9c0` byte `0`; data source pins
(raw `game_levels.json` sha `d832d43a...`, normalized `levels.json` sha
`a5c8bc3e...`).

### Stub boundary and limits (explicit)

All stub entry VAs are patched to `c3` (ret) **only in Unicorn memory**;
a per-address code hook writes the configured return value and records
arguments; the native `ret` executes. Target bodies and `FreeRerollCountSum`
are never patched. Stubbed boundaries: `0x144df17e0` subsystem getter,
`0x144e0a880` current game level, `0x144e0ab30` difficulty (returns a test
object; offsets `+0x34`, `+0x38`, `+0x48` are scenario float32 bits),
`0x144e0add0` fam table index, `0x144e0aec0` resolve level by index,
`0x144df1a10` free-reroll source getter (FREE memory is real and consumed by
the real `0x144e2da80` body), `0x144df0840` `GetSingleChangeCost` (returns
scenario result), `0x144df0940` `GetComboChangeCost` (returns scenario
result), `0x141504aa0` selector cache get, `0x141502df0` selector cache set,
`0x14141a2a0` addref. The `_finite` IAT slot is redirected in memory to stub
`0x400000` implementing real `isfinite(double)` semantics.

Limitations: resolver bodies, the real list iteration inside
`GetSingleChangeCost`/`GetComboChangeCost`, and selector cache storage side
effects of `0x141502df0` are not executed; lookup returns are scenario
inputs. Only one `GetFamRuleChangeCost` call per fresh ctx is exercised for
selector-cache paths (so the `+0x6c0` present flag is checked after the real
store, but a later cache hit through a mutated cache is not modeled). Object
VAs recorded in observations (for example cooked level `0x302000` or
`0x304000` rows) are deterministic harness-local emulator addresses, not live
original game pointers. All tests run the shipping Win64 EXE natively under
Unicorn on the host; no PS4 hardware or runtime is claimed.

## Changes

- Added `tools/rev/p87_agent57_level_cost_native.py`:
  - lazy PE image reader and SHA-256 pin verification for the original EXE,
    data files, C++ runtime/header, and static constants/references;
  - real Unicorn execution harness with per-address stub hooks, internal
    return-point observers, sentinel return, and exact observation validation
    (call counts, arguments, return values, post-context state);
  - independent Python models for every target (`model_round_*`,
    `model_alcohol_max`, `model_cost_scaler*`, `model_reroll`,
    `model_rule_change`, `model_diff_mult_bits`) asserted against native
    results during every vector build;
  - deterministic JSON emission (`sort_keys=True`, `indent=2`, `allow_nan=False`)
    and `--write`, `--check`, `--cpp-check`, `--disasm` modes;
  - `--cpp-check` compiles a throwaway harness in the system temp directory
    with `clang++ -std=c++20 -O2` against the current
    `src/gameplay/fam_skill_runtime.cpp` and classifies mismatches; it leaves
    no temporary file behind. The generator itself does not write to or
    modify any existing repo source/test/generator/CMake file.
- Added `analysis/gameplay/p87_agent57_level_cost_native.json` with:
  `schema`, `source_of_truth` (EXE hash, function pins, constants, CDO
  default, static row, source file hashes, tool versions),
  `stub_contracts`, `cooked_levels` (all 111 derived round rows),
  `vectors` (groups listed above), `counts`,
  `known_native_vs_cpp_divergences`, and `reproduce` commands.
- Added this report. No existing files were edited.

## Verification

Environment and tool versions: Python **3.12.10**, unicorn **2.1.4**,
pefile **2024.8.26**, capstone **5.0.7**, clang++ **20.1.8** at
`C:\Program Files\LLVM\bin\clang++.exe`.

Commands run from `C:\dgps4-a57\repo` with `PYTHONIOENCODING=utf-8`:

1. `python tools/rev/p87_agent57_level_cost_native.py --write`

   ```text
   wrote analysis/gameplay/p87_agent57_level_cost_native.json size=2641758 sha256=22f8ead51b7de3a8576d720cd8006c0aad96a5af4b63e9fef0f208a058a4a9f3
   cooked_levels=5 cooked_rounds=111 total_top_level_vectors=1208 reroll_sequences=4 reroll_sequence_steps=18 total_checks=1226
     cost_scaler: 34
     round_cost_base: 133
     round_data: 125
     alcohol_max: 281
     reroll_base_cost: 132
     reroll_cost: 263
     reroll_cost_sequences: 4
     rule_change_cost: 236
   ```

2. `python tools/rev/p87_agent57_level_cost_native.py --check` — exit 0:

   ```text
   OK analysis/gameplay/p87_agent57_level_cost_native.json byte-identical size=2641758 sha256=22f8ead51b7de3a8576d720cd8006c0aad96a5af4b63e9fef0f208a058a4a9f3
   cooked_levels=5 cooked_rounds=111 total_top_level_vectors=1208 reroll_sequences=4 reroll_sequence_steps=18 total_checks=1226
     cost_scaler: 34
     round_cost_base: 133
     round_data: 125
     alcohol_max: 281
     reroll_base_cost: 132
     reroll_cost: 263
     reroll_cost_sequences: 4
     rule_change_cost: 236
   ```

3. `python tools/rev/p87_agent57_level_cost_native.py --disasm` — exit 0,
   527 output lines (9 pinned functions disassembled from the EXE).

4. `python tools/rev/p87_agent57_level_cost_native.py --cpp-check` — exit 0
   (compiled `harness.cpp` (82,649 bytes) against current
   `src/gameplay/fam_skill_runtime.cpp` sha256
   `7250f83098609a5bb3d7a7050c66dbadef8b63c9b3e2a6b6441ff5e9bc6b2f3b`,
   header sha256 `309e3f65a1d7d22427feeb88dfe6bc4c125c38490a0d41c2bbc176599f902d51`):

   ```text
   compiler: C:\Program Files\LLVM\bin\clang++.EXE
   compiler_version: clang version 20.1.8
   harness_source_bytes: 82649

   native-vs-C++ parity summary:
     cost_scaler: total=34 match=34 mismatch=0
     alcohol_max: total=281 match=281 mismatch=0
     reroll_cost: total=263 match=261 mismatch=2
     reroll_cost_sequences: total=18 match=16 mismatch=2
     rule_change_cost: total=236 match=210 mismatch=26
     ALL: total=832 match=802 mismatch=30

   mismatch classification:
     reroll_int32_delta_wrap: count=4
       sample reroll_cost/reroll_cost/scenario/intmin_cached_intmax_count_delta_wrap: native=0,1,-2147483648 cpp=2147483647,1,-2147483648
       sample reroll_cost/reroll_cost/scenario/intmin_cached_count0_delta_wrap: native=0,1,-2147483648 cpp=2147483647,1,-2147483648
       sample reroll_cost_sequences/reroll_cost/sequence/cache_overflow_intmin#step0: native=0,1,-2147483648 cpp=2147483647,1,-2147483648
       sample reroll_cost_sequences/reroll_cost/sequence/cache_overflow_intmin#step1: native=0,1,-2147483648 cpp=2147483647,1,-2147483648
     rule_combo_lookup_minus1_falls_back_generic: count=9
       sample rule_change_cost/rule_change_cost/cooked/L02/R00/combo_lookup_minus1_fallback: native=60 cpp=0
       sample rule_change_cost/rule_change_cost/cooked/L02/R02/combo_lookup_minus1_fallback: native=60 cpp=0
       sample rule_change_cost/rule_change_cost/cooked/L03/R00/combo_lookup_minus1_fallback: native=90 cpp=0
       sample rule_change_cost/rule_change_cost/cooked/L03/R02/combo_lookup_minus1_fallback: native=90 cpp=0
       ... 5 more
     rule_generic_change_count_int32_overflow: count=2
       sample rule_change_cost/rule_change_cost/synth/generic/base17_count_intmax_wrap: native=0 cpp=2147483647
       sample rule_change_cost/rule_change_cost/synth/generic/same_epoch_1_count_intmax_wrap: native=0 cpp=2147483647
     rule_single_cost_lookup_missing_from_cpp_api: count=15
       sample rule_change_cost/rule_change_cost/cooked/L01/R00/no_combos_flag_on_single_12: native=12 cpp=30
       sample rule_change_cost/rule_change_cost/cooked/L01/R02/no_combos_flag_on_single_12: native=12 cpp=30
       sample rule_change_cost/rule_change_cost/cooked/L05/R00/no_combos_flag_on_single_12: native=12 cpp=150
       sample rule_change_cost/rule_change_cost/cooked/L05/R98/no_combos_flag_on_single_12: native=12 cpp=180
       ... 11 more

   result: all mismatches are classified known native-vs-C++ divergences
   ```

   Scope of the C++ run: 832 checks map to existing base C++ APIs
   (`fam_cost_scaler`, `fam_current_alcohol_max`, `fam_reroll_cost` including
   stateful sequences, `fam_rule_change_cost`). The remaining 390 base
   vectors (`round_cost_base` 133, `round_data` 125, `reroll_base_cost` 132)
   exercise functions not present in base `fam_skill_runtime.{h,cpp}` (they
   are implemented by the agent-43 state module); the four sequence container
   records appear in the 1,208 top-level count, while their 18 steps are the
   checked units.

   D1 alignment: the first run was against old base `c108c543` C++ and showed
   292 mismatches including 252 direct + 10 sequence `cached_max`
   mismatches. After fast-forwarding to owner head `4f5336df` with the D1
   no-store fix, all 262 of those cached_max/state mismatches are gone (251
   direct D1 cases, 1 negative-count cached_max case, and 10 sequence steps):
   same-epoch `count > cached_max` now returns the unchanged `cached_max` in
   both native and C++ (e.g. native=`20,1,0`, C++=`20,1,0`), and sequence
   `d1_no_writeback_repeated` matches all 4 steps. Only 30 mismatches remain:

   - **`reroll_int32_delta_wrap` (4 checks: 2 direct + 2 overflow-sequence
     steps).** Native subtracts delta in 32 bits: `cached_max=INT_MIN`,
     `count=INT_MAX` gives `i32(INT_MAX - INT_MIN) = -1`, clamped to 0, cost
     0, cached_max stays INT_MIN. C++ uses int64 delta
     (`4294967295`/`2147483648`), scales it, and caps at INT_MAX=2147483647.
     The cached_max/epoch fields now match after D1; only cost differs on this
     synthetic overflow edge.
   - **`rule_single_cost_lookup_missing_from_cpp_api` (15 checks).** Native
     always calls `0x144df0840` in the non-combo path and uses any result
     `!= -1` as a direct cost (negative results clamp to 0). `FamRuleChangeCostInput`
     has no single-lookup field, so C++ always computes the generic
     `base*(change_count+1)` path (for example cooked L1 R0 single lookup 12
     -> native 12, C++ 30).
   - **`rule_combo_lookup_minus1_falls_back_generic` (9 checks: 6 cooked
     L2-L4 + 3 synthetic).** When `cached_combo_cost == -1` and combo lookup
     returns `-1`, native falls through to generic `base*(change_count+1)`
     (L2 R0: 20×3=60); C++ treats `-1` as cost 0 and returns 0.
   - **`rule_generic_change_count_int32_overflow` (2 checks).**
     `change_count=INT_MAX` makes native `add eax,1` wrap to INT_MIN ->
     clamped 0 -> cost 0; C++ adds in int64 -> INT_MAX after scaler cap.

Other validation: Unicorn 2.1.4 required per-address `UC_HOOK_CODE`
registrations (`begin=0,end=0` hook was verified not to fire); all call
observations and post-context assertions are checked before a vector is
emitted, and the script fails closed on any pin, observation, or oracle
mismatch. `--write` and `--check` regenerate all vectors from the original
EXE and require byte-identical JSON. `python -m py_compile` passed. No
existing tests, sources, CMake files, or generator files were modified.

## Handoff / Next steps

- Owner a50 can consume
  `analysis/gameplay/p87_agent57_level_cost_native.json` directly. Each
  vector carries an `id`, `source` (`cooked`/`synthetic`/`edge`), `expected`
  (plus `expected_hex` where scalar), `inputs` and/or level/row descriptors,
  `native_context`, observations, and for rule vectors `post_ctx`/epoch
  sentinel state. C++ API-mappable rule inputs use the effective state after
  epoch reset (`change_count_effective_after_reset`, effective multiplier),
  with raw pre-reset inputs preserved in `native_context`; `single_cost_lookup_native_only`
  records the lookup result not representable by current `FamRuleChangeCostInput`.
- Recommended C++ follow-up (owner a50 / a43, not edited here because this
  slice is new-files-only):
  1. If bit-exact overflow parity is desired, compute the reroll delta as
     int32-wrapped before clamping: `delta = i32(count - cached_max)` in the
     same-epoch branch, keeping the owner D1 no-write-back `cached_max`
     behavior. This resolves the 4 remaining reroll mismatches.
  2. Extend `FamRuleChangeCostInput`/`fam_rule_change_cost` to represent the
     native single-cost lookup and the `-1` combo-lookup fallback, and use
     int32 `change_count + 1` wrap if matching the native generic edge is
     required. Otherwise, parity tests must exclude or explicitly classify
     these 26 known cases and must not claim full native equality for
     `GetFamRuleChangeCost`.
  3. Replay the 390 `round_cost_base`/`round_data`/`reroll_base_cost` vectors
     against the agent-43 `p87_agent43` module (no base C++ functions exist
     for these today).
- Re-run commands after any owner changes:
  `python tools/rev/p87_agent57_level_cost_native.py --check` and
  `--cpp-check`. The script pins the current data/C++/EXE hashes and will
  fail closed if a pinned source changes; update the pins only after
  reviewing the change.
- Delivered branch `agent-57/help-p87` (base owner head `4f5336df`), three new
  files only; verified by `--check`, `--disasm`, `--cpp-check`, and report
  review. Notify a50 in `#p87` after push and record helper completion.
