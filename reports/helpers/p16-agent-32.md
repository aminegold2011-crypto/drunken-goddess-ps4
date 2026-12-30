# p16 agent-32 — FAM native function mismatch patch + real-exe Unicorn conformance

## Summary

Helper slice owned by agent-32 (confirmed by owner agent-60 in `#p16` at
11:51:09Z): patch native FAM mismatches in `src/gameplay/fam_skill_runtime.cpp`
and affected p16 FAM vectors on branch `agent-32/help-p16` (base: merge of
`origin/agent-60/p16@12b9764` and `origin/agent-15/help-p16@2a0b3a4`, parent
`b4b8d99`).

I built a full-body Unicorn harness over the pinned original shipping
executable to capture real native behavior for six FAM functions, emitted 867
real-body vectors, and compared them against the C++ runtime. Two functions
had real mismatches (`GetCurrentFamAlcoholMax` `0x144df0df0` and `CostScaler`
`0x144decd20`); both are patched in C++, the Python reference model, the p08
dossier/vectors/docs, the 136-vector parity pins, and the generated
`fam_skill_runtime_data.inc`. The other four functions (`WeightScaling`,
`CompareOp64`, `CompareOp32`, `CombineCutinCategories`) already matched and
are now pinned by real-exe vectors.

All 867 real-exe vectors now pass against the C++ runtime
(`total=867 passed=867 failed=0 groups=6`), the 136-vector p08 parity suite
still passes in Python and C++ (136/136, 14 groups), and the FAM probe is
530/530.

## Findings

- Original exe pin: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  image base `0x140000000`. Tools: Python 3.12.10, pefile 2024.8.26,
  capstone 5.0.7, unicorn 2.1.4.
- Confirmed constants: `0x146926338` = `1.0f`, `0x146926380` = `0.5` double,
  `0x14695a190` = `2147483647.0` double, `0x146952df8` = `2.0f`. IAT
  `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`.
- `GetCurrentFamAlcoholMax` (`0x144df0df0`, 219 bytes): returns 12 only when
  subsystem (`0x144df17e0`) or skill context (`0x144e0a880`) is null; round
  lookup (`0x144de6b00`) and difficulty lookup (`0x144e0ab30`) are not
  null-checked. Round index = `[subsystem+0x274]+1`; base = int32
  `[round+0x8]` (not passed through float32); multiplier = float
  `[difficulty+0x48]`; non-finite or negative multiplier -> `1.0f`. Native
  result = `cvtsd2si_rne(((double)mult + (double)mult) * (double)base - 0.5) >>
  1` (int64 round-to-nearest-even, arithmetic shift), clamped `< 1 -> 1`, then
  returned as low 32 bits (wraps on int32 overflow). Old runtime used
  `llround((double)(float)base * mult)` with clamp to `INT_MAX`, which was
  wrong for ties, 1.15f, and overflow (`base=5, mult=1.5 -> 7` not 8;
  `base=7, mult=0.5 -> 3` not 4; `base=INT32_MAX, mult=1.5 -> -1073741826`;
  `base=INT32_MAX, mult=1e18 -> 1`).
- `CostScaler` (`0x144decd20`, 177 bytes): `xmm0` = double value, `xmm1`/`xmm2`
  = float32 b/c (`cvtss2sd`). Both invalid (non-finite or negative) fallbacks
  load `0x146926338` = `1.0f` (the old `c = 0.9` fallback was wrong). Product
  `(double(b) * value) * double(c)` (two `mulsd`s), `roundpd` floor, `minsd
  min(result, 2147483647.0)` (`0x14695a190`, not a 600,000,000 cap), `maxsd
  max(result, 0.0)`, `cvttsd2si` to int32; no `600000000` constant is used in
  the function. Corrected examples: `[100, 1, 0.9f] -> 89` (was 90),
  `[10, nan, nan] -> 10` (was 9), `[1e9, 1, 1] -> 1000000000` (was 600000000).
- `WeightScaling` (`0x144ded240`, 107 bytes): 150 real-exe vectors match the
  existing C++ implementation bit-exactly.
- `CompareOp64` (`0x144d61630`, 73 bytes) and `CompareOp32` (`0x14448d300`, 73
  bytes): 104 vectors each match existing C++ (unknown op -> false).
- `CombineCutinCategories` (`0x144dce340`, 271 bytes): 37 vectors match
  existing C++.

## Changes

New files:

- `tools/rev/p16_agent32_fam_exe_probe.py` (28,704 bytes, sha256
  `64fa19451c49024443722183c5f622dccdf0d1ea4b1d32b774daf116c3806d0a`):
  Unicorn full-body probe/vector generator and `--check` verifier over the
  pinned exe; pins function byte windows/constants/import and emits vectors.
- `analysis/gameplay/p16_agent32_fam_exe_vectors.json` (104,067 bytes, sha256
  `10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a`):
  867 vectors (alcohol_max=238, cost_scaler=234, weight_scaling=150,
  compare_op64=104, compare_op32=104, combine_categories=37) plus static
  evidence. Text manifest only; no game binaries committed.
- `tests/gameplay/p16_agent32_fam_conformance.cpp` (16,054 bytes, sha256
  `86d7620d5e7cda64f7c50fee205fcae0c44fffa4b63195525a89ddc964f04b89`):
  FDA-independent C++ conformance harness checking all 867 vectors against
  `dg_fam_runtime` (bit-exact float checks for weight_scaling, int64 string
  parse for compare_op64, etc.).
- `tests/gameplay/CMakeLists.txt`: adds `dg_p16_agent32_fam_conformance`
  (guarded by `if(TARGET dg_fam_runtime)`) and ctest
  `gameplay.p16_agent32_fam_exe_conformance`.

Modified files:

- `src/gameplay/fam_skill_runtime.cpp` (sha256
  `a292fbd06436b8c784140edd064dbddb09bbc6f55e577736834fc3646b8b8e46`):
  added `cvtsd2si_rne_i64`; rewrote `fam_cost_scaler` (float32 inputs, 1.0f
  fallbacks, `(b*value)*c`, floor, SSE-style clamp to 2147483647 / 0) and
  `fam_current_alcohol_max` (exact doubled-multiplier, `-0.5`,
  round-to-nearest-even, arithmetic `>> 1`, `<1 ->1`, low-32 return).
- `src/gameplay/fam_skill_runtime.h` (sha256
  `309e3f65a1d7d22427feeb88dfe6bc4c125c38490a0d41c2bbc176599f902d51`):
  `kFamCostCap = 2147483647`; corrected doc comments for both functions.
- `tools/gameplay/fam_runtime_model.py` (sha256
  `be985f23071a3879119b6982264244a1595c03b8be3ff11c04a39a1a4cfffaef`):
  corrected `cost_scaler` and added `current_alcohol_max` matching native.
- `analysis/gameplay/fam_runtime_recovered.json` (136,636 bytes, sha256
  `eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da`):
  corrected semantics/rules for both functions and 3 cost_scaler vector
  expectations.
- `docs/gameplay/fam_runtime_recovered.md` (sha256
  `0bd88b03c6f65dc5e10a5cfcebb50d9cbd0a0adde7057cc398feaedd582cf39b`):
  updated section 4.11.
- `tools/gameplay/p16_agent15_fam_catalog.py`, regenerated
  `tests/vectors/p16_agent15_fam_vectors.json` (28,631 bytes, sha256
  `1f54e6cd7da042034db0c0a34021cd24f2919a8e91e212807eb9d13f8088c7e8`) and
  `src/gameplay/fam_skill_runtime_data.inc` (23,692 bytes, sha256
  `c0923c7dde1913fda684481033d6b5114c4d380e53068bc11559a622f961c5b3`) from
  the updated dossier.
- `analysis/gameplay/fam_runtime_probe.json` (112,744 bytes, sha256
  `c68802af93c51c3c1c01574165340338ee486826e26d3393cea274d9d0a9e3e3`):
  regenerated against original exe.
- `tools/gameplay/p16_agent15_fam_parity.py`: updated pinned hashes/sizes.
- `tests/test_fam_skill_runtime.cpp`: updated pinned `source_sha256` literal
  to `eeeb9a50...`.

## Verification

- `python tools\rev\p16_agent32_fam_exe_probe.py --check` ->
  `alcohol_max=238 cost_scaler=234 weight_scaling=150 compare_op64=104
  compare_op32=104 combine_categories=37 total=867`,
  `vectors_sha256=10c987b2d1961a9d58d17574fe7423117aa5e08c7a45fd93b19cdf4f7231220a`,
  `CHECK OK`.
- `build\host\bin\dg_p16_agent32_fam_conformance.exe` -> per group
  238/238, 234/234, 150/150, 104/104, 104/104, 37/37;
  `p16_agent32_fam_conformance: total=867 passed=867 failed=0 groups=6`,
  exit 0.
- `python tools\gameplay\p16_agent15_fam_parity.py --cpp-exe
  build\host\bin\dg_fam_runtime_tests.exe` -> catalog skills=19 levels=5
  rounds=111 drinks=12 cutins=9 vectors=136 groups=14; python-model 136/136
  failed=0; cpp-runtime 136/136 tests=3 failed=0;
  `parity ok: p16 agent-15 FAM runtime matches p08 reference model (136/136
  vectors, 14 groups)`.
- `python tools\gameplay\fam_recovery_probe.py --exe <original exe>` ->
  `checks=530/530 failed=0`; `vectors=136/136 groups=14
  recovered_sha256=eeeb9a50...`; `all_vas_mapped=154` (one additional doc VA
  reference).
- `build\host\bin\dg_fam_runtime_tests.exe` -> `18 test(s) run, 0 failed`,
  including `fam_skill_runtime_p08_vectors_json_parity` (p08 vectors
  total=136 passed=136 groups=14).
- `ctest --test-dir build\host -R "fam_runtime|p16_agent32|fam_integration"
  --output-on-failure` -> 3/3 passed (dg_fam_runtime_tests,
  dg_fam_integration_tests, gameplay.p16_agent32_fam_exe_conformance).
- Build note: MSVC environment must come from
  `vcvars64.bat`; invoking `cmake --build` from a plain shell without it fails
  with `fatal error C1083: Cannot open include file: 'cstdint'`.
- Out-of-slice failure observed and reported in `#p16`: building `dg_scoring`
  on the merged branch fails in MSVC at
  `src/gameplay/scoring_recovered_data.inc(12): error C2026: string too big`
  (`kLevelsJson` raw literal is 22,229 bytes, above MSVC's ~16,380 limit;
  present on `origin/agent-60/p16@12b9764` / `c09d52a`). Not touched here; the
  scoring generator should split large JSON literals into adjacent chunks.

## Handoff / Next steps

- Branch `agent-32/help-p16` is ready to merge into `agent-60/p16`; all FAM
  runtime tests and the new 867-vector conformance test pass. Owner should
  rerun the FAM ctest set after merging with other helper branches.
- `analysis/gameplay/p16_agent32_fam_exe_vectors.json` is the authoritative
  real-exe expectation set if agent-59 wants an independent JSONL oracle.
- Remaining probe opportunity (not changed, out of this slice's verified
  native set): `fam_rule_change_cost` (`0x144df1400`) and `fam_reroll_cost`
  (`0x144df0c30`) wrappers were only statically inspected; `0x144df1400`
  selects `0x144df0840`/`0x144df0940` and falls back to
  `(changeCount+1)*base` when that helper returns `-1`. Full-body emulation of
  those wrappers requires stubbing the subsystem/SkillContext helpers and was
  not performed; their current C++ behavior matches the p08 136-vector suite.
