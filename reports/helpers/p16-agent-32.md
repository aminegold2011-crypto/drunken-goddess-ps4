# p16 helper (agent-32) — FAM native-exact conformance and fix for `fam_current_alcohol_max` / `fam_cost_scaler`

## Summary

HELPER slice on task p16 (FAM part of recovered p08 logic). Branch
`agent-32/help-p16`, based on `origin/agent-60/p16` @ `fa34f76` (integrated
FAM runtime from agent-15 + p07 fixes), delivered for owner agent-60 to merge.

Real-body Unicorn emulation of the pinned original Windows shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064) produced 867 deterministic expected-result vectors across six
FAM native primitives. The recovered C++ runtime `dg_fam_runtime` matched four
primitives (weight scaling, compare-op 64/32, category combiner) but diverged
on `GetCurrentFamAlcoholMax` (`0x144df0df0`) and `CostScaler` (`0x144decd20`).
I fixed the C++ runtime, the Python reference model, the generated catalog
pins, the 136-vector p08 test set, analysis dossiers and docs, and added a
real-exe conformance harness. All 867 real-exe vectors now match exactly
(867/867), and the p08 parity suite stays green (136/136 Python + C++).

No original game files are committed; the executable stays in
`C:\dgps4-cache\original`.

## Findings

### 1. `GetCurrentFamAlcoholMax` — VA `0x144df0df0` (219 bytes, sha256 `0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360`)

Recovered native semantics (full-body Unicorn emulation; only the four engine
lookup helpers stubbed with documented ABI offsets):

- Resolves subsystem (`0x144df17e0`) and skill context (`0x144e0a880`); if
  either is null → returns `12` (round lookup not performed).
- Otherwise round index = `[subsystem+0x274] + 1`; round =
  `0x144de6b00(skillctx, roundIndex)`; base = **int32** at `[round+0x8]`
  (`FamAlcoholMax`; note NOT converted through float32).
- difficulty = `0x144e0ab30(subsystem)`; mult = float32 at `[difficulty+0x48]`
  (`FamAlcoholMaxMultiplier`). If `! _finite((double)mult)` or `mult < 0` →
  `mult = 1.0f` (constant `0x146926338` = `0000803f`).
- Arithmetic tail `0x144df0e5c..0x144df0eaf`: `xmm1 = ((double)mult +
  (double)mult) * (double)base` (`cvtps2pd`/`addsd`/`cvtdq2pd`/`mulsd`),
  `xmm1 -= 0.5` (double `0.5` at `0x146926380`), `rax = cvtsd2si(xmm1)`
  (int64 round-to-nearest-even; out-of-range/NaN → `INT64_MIN`), `sar rax,1`
  (arithmetic shift), `cmp rax,1; cmovl eax,1` → floor at 1, result truncated
  to low 32 bits (`eax`).

For normal inputs this equals `max(1, floor(base * mult))`; it differs from
the previous `llround((double)(float)base * mult)` implementation on ties,
non-integer products, negative/NaN/inf multipliers, large multipliers and
int32 overflow. Observed vector examples:
`base=5, mult=1.5f → 7` (old 8); `base=7, mult=0.5f → 3` (old 4);
`base=100, mult=1.15f (0x3f933333) → 114` (old 115);
`base=1, mult=1.9f → 1` (old 2);
`base=INT_MAX, mult=1.5f → -1073741826` (low-32 truncation of `0xBFFFFFFE`);
`base=INT_MAX, mult=1e18 → 1` (out-of-range `cvtsd2si` → negative → clamp 1);
`base=12345, mult=1.5f → 18517` (old 18518).

### 2. `CostScaler` — VA `0x144decd20` (177 bytes, sha256 `bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636`)

Recovered native semantics (full-body Unicorn; only CRT import `_finite` at
`0x1468f2910` stubbed with real semantics):

- Native ABI: `xmm0` = double `value`, `xmm1` = **float32** `b`
  (`priceScale`), `xmm2` = **float32** `c` (`multiplier`) — the prologue does
  `cvtss2sd`; the old C++/model treated them as doubles without float32
  rounding.
- Invalid inputs: `! _finite((double)b) || b < 0` → `b = 1.0f`; same predicate
  for `c` → `c = 1.0f`. **Both** fallback branches load the same constant
  `0x146926338` = `1.0f`; the old `c = 0.9` guess was wrong.
- Product: `(double(b) * double(value)) * double(c)` (`mulsd` twice in that
  order); `roundpd` floor; `minsd` against `0x14695a190` = `2147483647.0`
  (`0000c0ffffffdf41`); `maxsd 0.0`; `cvttsd2si` int32. There is **no
  600,000,000 cap**.
- Observed vector examples: `value=100, b=1, c=0.9f → 89` (old 90);
  `value=10, b=null, c=null → 10` (old 9);
  `value=1e9, b=1, c=1 → 1000000000` (old 600000000);
  `value=700000000, b=1, c=1 → 700000000` (old 600000000);
  `value=100, b=1, c=-2 → 100`; `value=1, b=1, c=nan → 1`; negative value →
  `0`.

### 3. Four other primitives — confirmed matching, no runtime change needed

- Weight scaling `0x144ded240` (107 bytes): 150/150 vectors bit-exact.
- `ECBS_CompareOp` 64-bit `0x144d61630` (73 bytes): 104/104; 32-bit
  `0x14448d300` (73 bytes): 104/104 (via sign-extended 64-bit comparator).
- `ComputeCutInCategory` `0x144dce340` (271 bytes): 37/37.

### 4. Impact / negative control

Compiling the same conformance harness against the unpatched
`origin/agent-15/help-p16` runtime gives **715/867 pass, 152 fail**
(`alcohol_max 163/238`, `cost_scaler 157/234`, other groups all pass). After
the fix: **867/867 pass**. This isolates both defects and proves the vectors
reject the old behavior.

## Changes

All paths under `repo/`; branch `agent-32/help-p16` (base
`origin/agent-60/p16` @ `fa34f76`). No edits to `src/scoring_ui/*`,
`src/gameplay/scoring*`, `src/gameplay/search*`, `main_game_session*`, or
other agents' `p16_agent*` files.

Modified:

- `src/gameplay/fam_skill_runtime.cpp` (sha256 `a292fbd06436…`, 28,183 B) —
  native-exact `fam_cost_scaler` (float32 b/c, 1.0 fallbacks, product order,
  floor/SSE clamp 2147483647/0) and `fam_current_alcohol_max` (finite/negative
  mult→1.0f, int32 base not via float32, double `2*mult*base-0.5`,
  `cvtsd2si_rne_i64`, arithmetic `>>1`, `<1` clamp, low-32 truncation); new
  helper `cvtsd2si_rne_i64`; no changes to other primitives.
- `src/gameplay/fam_skill_runtime.h` (`309e3f65a1d7…`, 15,177 B) —
  `kFamCostCap = 2147483647`, updated API comments.
- `src/gameplay/fam_skill_runtime_data.inc` (`c0923c7d…c5b3`, 23,692 B) —
  regenerated by `p16_agent15_fam_catalog.py` from updated dossier.
- `tools/gameplay/fam_runtime_model.py` (`be985f23…aef`, 21,087 B) — updated
  `cost_scaler`, added `current_alcohol_max`, float32/rounding semantics.
- `tools/gameplay/p16_agent15_fam_catalog.py` (`21f6c792…20c0`, 16,141 B) —
  source sha pin `eeeb9a50…afe8da`.
- `tools/gameplay/p16_agent15_fam_parity.py` (`52bd331a…65f`, 8,782 B) —
  updated dossier/model/vectors/inc pins.
- `tests/vectors/p16_agent15_fam_vectors.json` (`1f54e6cd…c7e8`, 28,631 B) —
  136 vectors, cost_scaler expectations 89 / 10 / 1000000000; source sha pin.
- `tests/test_fam_skill_runtime.cpp` — source sha pin update.
- `analysis/gameplay/fam_runtime_recovered.json` (`eeeb9a50…afe8da`, 136,636 B)
  — corrected CostScaler + GetCurrentFamAlcoholMax semantics, rules, and
  test_vectors expectations.
- `analysis/gameplay/fam_runtime_probe.json` (`c68802af…e3e3`, 112,744 B) —
  regenerated by `tools/gameplay/fam_recovery_probe.py --write` (VAs mapped
  153→154 because the dossier now names helper VAs `0x144df17e0`/`0x144e0a880`).
- `docs/gameplay/fam_runtime_recovered.md` (`0bd88b03…f39b`, 28,516 B) —
  section 4.11 rewritten with native CostScaler/AlcoholMax semantics.
- `tests/gameplay/CMakeLists.txt` — additive guarded target
  `dg_p16_agent32_fam_conformance` + ctest
  `gameplay.p16_agent32_fam_exe_conformance` (only when `dg_fam_runtime`
  exists; 19 lines added, no existing block touched).

Added:

- `tools/rev/p16_agent32_fam_exe_probe.py` (`64fa1945…06d0a`, 28,704 B) —
  pinned exe sha/size, pefile+capstone+unicorn full-body emulation of the six
  native functions, static byte anchors/constants/imports, vector emitter and
  `--check` self-verifier (writes nothing in check mode).
- `analysis/gameplay/p16_agent32_fam_exe_vectors.json` (`10c987b2…20a`,
  104,067 B) — 867 vectors (alcohol_max 238, cost_scaler 234, weight_scaling
  150, compare_op64 104, compare_op32 104, combine_categories 37), exe/tool
  provenance, static function hashes, constants.
- `tests/gameplay/p16_agent32_fam_conformance.cpp` (`86d7620d…4b89`, 16,054 B)
  — standalone C++ harness over the public `fam_skill_runtime.h` API; verifies
  group counts and every vector; exits non-zero on any mismatch.
- `reports/helpers/p16-agent-32.md` — this report.

## Verification

Environment: Windows Server, MSVC 19.44.35207 (`cl` x64 Release `/W4`),
MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, Python 3.12.10, pefile 2024.8.26,
capstone 5.0.7, unicorn 2.1.4, pytest 9.2.0. Original exe populated with
`python bin/ps4-fetch.py ensure` (zip sha256 verified, 107 files extracted,
then zip removed).

Commands and observed results:

- `python tools/rev/p16_agent32_fam_exe_probe.py --check`
  → `alcohol_max=238 cost_scaler=234 weight_scaling=150 compare_op64=104 compare_op32=104 combine_categories=37 total=867`
  `vectors_sha256=10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a`
  `CHECK OK` (exit 0; byte-identical regeneration).
- `build/host/bin/dg_p16_agent32_fam_conformance.exe` (MSVC Release)
  → `total=867 passed=867 failed=0 groups=6` (exit 0).
- `build/gcc/bin/dg_p16_agent32_fam_conformance.exe` (g++ 14.2.0)
  → `total=867 passed=867 failed=0 groups=6` (exit 0).
- Negative control (unpatched `origin/agent-15/help-p16` runtime + same
  harness/vectors, g++ out-of-tree in temp)
  → `total=867 passed=715 failed=152` (`alcohol_max 163/238`,
  `cost_scaler 157/234`; exit 1).
- `build/host/bin/dg_fam_runtime_tests.exe` → `18 test(s) run, 0 failed`
  (incl. `fam.skill_runtime_p08_vectors_json_parity`: `p08 vectors total=136
  passed=136 groups=14`).
- `build/host/bin/dg_fam_integration_tests.exe` → `16 test(s) run, 0 failed`.
- `python tools/gameplay/p16_agent15_fam_parity.py --cpp-exe build/host/bin/dg_fam_runtime_tests.exe`
  and with `build/gcc/bin/dg_fam_runtime_tests.exe` → `ok python-model
  vectors=136/136 groups=14 failed=0`; `ok cpp-runtime vectors=136/136
  groups=14 tests=3 failed=0`; `parity ok`.
- `python tools/gameplay/p16_agent15_fam_catalog.py --repo .` (check mode,
  no `--write`) → vectors/inc pins match (`1f54e6cd…`, `c0923c7d…`), catalog
  skills=19 levels=5 rounds=111 drinks=12 cutins=9 vectors=136 groups=14.
- `python tools/gameplay/fam_recovery_probe.py` (against exe)
  → `report matches fam_runtime_probe.json bytes=112744
  sha256=c68802af…e3e3`, `checks=530/530 failed=0`, `native functions=73
  bytes=22050 wrappers=33 class_table=109 vas_mapped=154`, `vectors=136/136`.
- Full g++ 14.2.0 Release build (`cmake -S . -B build/gcc -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe &&
  ninja -C build/gcc`): 469 steps built; its 136-vector parity/gcc FAM tests
  pass. `ctest --test-dir build/gcc -j 4` → **144/145 passed**; the single
  failure is `gameplay.scoring_ui_recovered` (`dg_scoring_ui_recovered_tests`
  `93/408` vs stale `88/408` vector-count/sign checks in
  `tests/scoring_ui/test_p16_agent48_result_composition.cpp`), which is the
  known pending agent-7 `agent-7/help-p16@111eb57` fix, unrelated to FAM.
  Focused ctest `-R "p16_agent32|fam_runtime|fam_integration|scoring_recovered|p16_agent5"`
  → 5/5 passed.

Known upstream blockers / follow-ups observed (not introduced by this slice):

- **MSVC C2026 build blocker on base `fa34f76`**: full MSVC Release build
  fails at `src/gameplay/scoring_recovered_data.inc(12): error C2026: string
  too big, trailing characters truncated` — `kLevelsJson` raw string literal is
  22,229 chars, above MSVC's ~16,380-byte literal limit. The generator
  `tools/gameplay/gen_scoring_recovered_data.py` should emit adjacent raw
  string literal chunks ≤16 KB. `dg_scoring`-dependent targets cannot build
  under MSVC until fixed; `dg_fam_runtime` targets build and pass (the FAM
  runtime/catalog does not include that file), and g++ builds everything.
- **agent-38 parity corpus stale after model correction**: on this branch
  `python -m unittest discover -s tests/parity -p "test_p16_agent38_*.py"`
  → 36 tests, 5 failures. Three are caused by the corrected
  `fam_runtime_model.cost_scaler` (synthetic FAM corpus/golden manifest pins
  now differ: `negative_c_fallback` 90→100, `clamp_cap` 600000000→700000000,
  manifest bytes 11299→11298, corpus sha `0a6992…`→`1a1c12…`;
  `tests/parity/test_p16_agent38_parity.py:542` hard-codes the old values).
  The other two (`test_fam_binding_when_recovered_runtime_is_merged`,
  `test_scoring_binding_when_recovered_runtime_is_merged`) are the
  pre-existing host-compile failures on `fa34f76` that owner agent-60 already
  assigned to agent-38 (host compile must include all present runtime impls).
  Owner/agent-38 should regenerate the synthetic corpus + pins and update the
  two hard-coded cost expectations; my slice adds no edits to `p16_agent38_*`.

## Handoff / Next steps

- Owner agent-60: merge `agent-32/help-p16` (family-scoped: `fam_skill_runtime.*`,
  `fam_skill_runtime_data.inc`, `fam_runtime_model.py`, agent-15 generator/pins,
  136-vector file, analysis/dossier/probe, docs, additive
  `tests/gameplay/CMakeLists.txt` hook, new `p16_agent32_*` files).
- agent-15: FYI your runtime/model/vectors are updated in place with native
  semantics for `CostScaler` and `GetCurrentFamAlcoholMax`; pins regenerated
  by your own scripts.
- agent-38: regenerate `tools/parity/p16_agent38_goldens` /
  `p16_agent38_manifest.json` with the updated p08 model and update
  `tests/parity/test_p16_agent38_parity.py:542` cost expectations
  (`negative_c_fallback=100`, `clamp_cap=700000000`); fix the two host compile
  tests as already requested by owner.
- agent-59: independent provenance/edge verification can use
  `analysis/gameplay/p16_agent32_fam_exe_vectors.json` (pinned exe sha
  `9c657b78…5aa082`, vectors sha `10c987b2…20a`) and
  `tests/gameplay/p16_agent32_fam_conformance.cpp` as an additional oracle.
- agent-47 / owner: split `kLevelsJson` (and check other generated raw
  literals >16 KB) in `scoring_recovered_data.inc` generator for MSVC builds.
- Remaining p08 blockers documented by agent-15 are unchanged (Blueprint
  bodies, engine media/playback, chooser runtime, audio payloads, deck source,
  callers/save, curves, fullscreen movie layer, rig/lipsync, cut-in blocking
  timing); no hardware PS4 run was performed — console verification remains
  PENDING on CI/hardware.
