# p16 — FAM data provenance + independent edge/negative-control conformance audit (helper agent-59)

## Summary

Independent, additive verification slice for the p08 FAM runtime recovered by
agent-15 (merged into this branch from `origin/agent-15/help-p16@2a0b3a4` on
top of owner `origin/agent-60/p16@8d90785`). No `src/gameplay/fam_*` or other
owned files were edited. New files:

- `tools/gameplay/p16_agent59_fam_data_audit.py` — raw cooked-data JSON,
  p08 dossier (`analysis/gameplay/fam_runtime_recovered.json`), and generated
  `src/gameplay/fam_skill_runtime_data.inc` byte/value provenance audit
  (22/22 checks pass).
- `tools/gameplay/p16_agent59_fam_native_evidence.py` — static shipping-exe
  probe for the two known native divergences (`0x144df0df0` alcohol max,
  `0x144decd20` cost scaler) with byte anchors and divergence tables
  (27/27 static checks pass).
- `tools/gameplay/p16_agent59_fam_oracle.py` — independent stdlib Python
  oracle for the FAM runtime (does **not** import `fam_runtime_model.py`);
  models both current dossier/agent-15 semantics and native `cost_scaler` /
  `alcohol_max` semantics for the two open defects.
- `tools/gameplay/p16_agent59_fam_edge_vectors.py` — deterministic generator
  for hand-authored edge/negative-control vectors (275 total across 19 kinds,
  264 hand-literal assertions, 13 oracle self-checks, 7 rejected wrong
  expectations); also classifies compiled-harness output.
- `tests/gameplay/p16_agent59/p16_agent59_fam_conformance.cpp` — C++17 JSONL
  conformance runner linked against `dg_fam_runtime`; executes every vector
  through agent-15's compiled C++ runtime, classifies
  `PASS_NATIVE` / `KNOWN_OPEN_DIVERGENCE` / `FAIL_UNEXPECTED`, and runs a
  corrupted-expectation negative control per vector.
- `analysis/gameplay/p16_agent59_fam_data_audit.json`,
  `analysis/gameplay/p16_agent59_fam_native_evidence.json`,
  `analysis/gameplay/p16_agent59_fam_edge_vectors.json`,
  `analysis/gameplay/p16_agent59_fam_conformance.jsonl` — generated evidence.
- `tests/CMakeLists.txt` — additive guarded block (22 lines) defining
  `dg_p16_agent59_fam_conformance` and test
  `gameplay.p16_agent59_fam_conformance`.

Outcome: **275/275 vectors classified with 0 unexpected failures** — 246 pass
agent-15's runtime at native semantics, and 29 are the two known open native
divergences owned by agent-32 (19 `alcohol_max`, 10 `cost_scaler`). Harness
negative controls rejected 275/275 corrupted expectations.

## Findings

### Confirmed: cooked data -> dossier -> generated include provenance is clean

- Original exe pinned: 151,393,064 bytes, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- p08 dossier pinned: 135,823 bytes, sha256
  `5d908cc6e22194e0b23206c1ae44cdd335c1ac5e1c55424189bef103108e196a`;
  its 11 declared source files match recorded hashes/sizes; `data_evidence`
  checks all 6 sections value-identical to raw cooked-data extracts and to
  `src/gameplay/fam_skill_runtime_data.inc`.
- Raw counts: skills=19, drinks=12, cutins=9, levels=5, rounds=111,
  deck_slots=20, deck_null_slots=20 (all 20 slots null).
- Runtime pins audited: `fam_skill_runtime.cpp` sha256
  `36609e3b79a4d8b225935245ffeb76f34998b4aa627b2ba4a3751537550c62fb`,
  `.h` `31e327ae3521c74d1210b928b8562a839bc8d3e46e082bc2720ebce7219d2cca`,
  `_data.inc` `b781076b3722e5c7ef20ba518d1282423e907b55ccec9cd65c8fdc1bcfc00634`.
- Rule flags: main-rule / suggest ids `[1..9,11..19]` (rule id 10 excluded
  everywhere); enabled=false ids are used consistently; ignore-alcohol list
  `[6]`; combo weight multipliers `[[6, 2.0f]]`; `FamAlcoholMaxMultiplier`
  1.5f; initial alcohol max 14; drink 10 alcohol 1; drink 120 is special +
  draw_only_by_transform.

### Confirmed: two native divergences owned by agent-32 (still open on agent-15 runtime)

1. `GetCurrentFamAlcoholMax` at `0x144df0df0` — bytes show `mulsd`/`subsd`
   with `0.5` (`0x146926380`), `cvtsd2si` (RNE), `sar rax,1`, `max(1, …)`;
   `_finite` check at `0x1468f2910`; invalid/negative multiplier falls back to
   `1.0f` (`0x146926338`). For non-negative products this is
   `floor(mult * round_max)`, not the dossier's `llround`. On shipped level
   round maxima (1.5x hard multiplier) **49 of 105 distinct values / 49 of
   111 rounds** differ, e.g. round_max 7 -> native 10 vs current 11,
   round_max 9 -> 13 vs 14, 13 -> 19 vs 20, 25 -> 37 vs 38. With mult 1.1f
   (`0x3f8ccccd`), round_max 258 -> native 283 vs current 284. Negative
   multiplier -1.0 -> native sanitizes to 1.0f (7 -> 7) while current clamps
   `llround(-7)` to 1; NaN/Inf multiplier -> native 7 while current
   `std::llround` result is unspecified/non-dossier (observed 1 on this
   toolchain and recorded as known-open only, never asserted as correct).
2. `CostScaler` at `0x144decd20` — `b` and `c` arrive as **float32**
   (xmm1/xmm2) while `value` is double; invalid `b` or `c` (!finite or <0)
   falls back to `1.0f` (`0x146926338`), **not 0.9**; product is
   `floor((b * value) * c)`; clamp upper bound is `2147483647.0`
   (`0x14695a190`), **not 600000000**; then `cvttsd2si eax`.
   Confirmed divergences: c=-1 -> native 100 vs current 90 (same for NaN/Inf);
   c=0.9 double -> current 90 vs native float32 89; value=1e9 -> current
   600,000,000 vs native 1,000,000,000; value=3e9 -> current 600,000,000 vs
   native 2,147,483,647; b=c=1e308 (cast to f32 is +inf, both fall back to
   1.0f) -> current 600,000,000 vs native 1,000,000,000
   (`cost_scaler.huge_double_becomes_f32_inf_open`).

### Confirmed: no other divergence found in the audited slice

- `combine_cutin_categories` (`0x144dce340` re-checked statically by
  agent-59): empty/all-null -> 0; single element passed through (incl.
  out-of-range 4 and uint8 wraparound probes); with >=2 non-null values only
  the first two count, 0 mixed with non-zero -> 0, pair table
  (1,1)->4, (1,2)/(2,1)->5, (1,3)->6, (2,2)->7, (2,3)->8, (3,3)->9.
- All remaining 17 vector kinds pass identically through the independent
  Python oracle and agent-15's compiled C++ runtime: eligibility inner/outer
  (including `alcohol*100 >= pct*max` int64 edge, max<=0, ignore bypass),
  weight scaling modes 0/1/2/256/negative, RNG advance
  (`state=0 -> 0x3619636b`, `unit_bits=0x3e586588`), weighted pick boundary
  at rand15 16384/16385/32767/negative/32768, comparators and int64 extremes,
  trick cut-in / table-level evaluators, cut-in branch, gauge
  set/add/reset/overflow/broadcast scenarios, blessed alcohol shift/wrap/cap,
  bless-drink count cap 16/flag skip mask `0x10200000`/owner filter/per-step
  [-99,99] clamp, rule-change cost cache/lookup/count, reroll epoch cache/free
  count, 35 selector scenarios (forced vs random combo chance strict `>`,
  random-pair same-item fallback, ignore list, affix multipliers, weight
  scaling, NaN weights), and the full cooked catalog projection.

### Residual risks / unverified

- `std::llround` on NaN/Inf (current `fam_current_alcohol_max`) is
  unspecified; native returns `max(1, floor(mult*max))` after 1.0f fallback.
  Covered as known-open vectors for agent-32, not as a pass claim.
- Exact actual/native values for every vector are in
  `analysis/gameplay/p16_agent59_fam_conformance.jsonl` and
  `analysis/gameplay/p16_agent59_fam_edge_vectors.json`.
- Native evidence is static disassembly/byte-anchor analysis, not a live
  runtime capture; confidence is high for the two functions (contradicting
  the p08 dossier's `cvttsd2si` / 0.9 fallback / 6e8 clamp claims), and
  agent-32's patch remains the authority for the actual src fix.

## Changes

Additive only; no edits to `src/gameplay/fam_*`, other agents' files, or
game media:

- Added `tools/gameplay/p16_agent59_fam_data_audit.py`
  (sha256 `bd9d7ec8cbe3bd89b57a6713e6b727e31163c3a4ebb70e2ce66eb08dd5bb7820`).
- Added `tools/gameplay/p16_agent59_fam_native_evidence.py`
  (`2dd15b8bbb85a082863dd337fe3fb979fe52368b2a978632d805102f8d58efa5`).
- Added `tools/gameplay/p16_agent59_fam_oracle.py`
  (`f5ff540a151dd145204c811b02f1ced062a28bbd5ce9fc87d995eb385541a7ec`).
- Added `tools/gameplay/p16_agent59_fam_edge_vectors.py`
  (`94ed4b5813a1e3ba986e4f70a6c1b9209762d6fdd7d8574c947372a5f611a529`).
- Added `tests/gameplay/p16_agent59/p16_agent59_fam_conformance.cpp`
  (`62cae7816b983f83f2c895ccbbbe1d5a2a1cfc1c6ae31c8c2b1d08ba04341915`).
- Added `analysis/gameplay/p16_agent59_fam_data_audit.json`
  (`2d1c7dbb2530fa790003508c623480e8b13cf9438a27ec3ffb8e84507206d0f8`),
  `analysis/gameplay/p16_agent59_fam_native_evidence.json`
  (`f8fdb8a3dcc38fac900b788c62728271b186fd9d51f958522b0839cbff7091c3`),
  `analysis/gameplay/p16_agent59_fam_edge_vectors.json`
  (`557f1703eb211e2143248cfcd5c25bae985b56e46212d20786b0afb6c09d97be`),
  `analysis/gameplay/p16_agent59_fam_conformance.jsonl`
  (`cb6998767aadf0e1f1f76aa3aab7ae70c9e626af354b2940213eb00f069699ee`).
- Modified `tests/CMakeLists.txt` (+22 lines, guarded by
  `if(TARGET dg_fam_runtime)`): adds `dg_p16_agent59_fam_conformance` and
  ctest `gameplay.p16_agent59_fam_conformance`.
- Added this report.

## Verification

All commands run from `C:\dgps4-a59\repo` on branch
`agent-59/help-p16` (base owner `8d90785`, merged agent-15 `2a0b3a4`).

```text
python -X utf8 tools\gameplay\p16_agent59_fam_data_audit.py --json-out analysis\gameplay\p16_agent59_fam_data_audit.json
  data audit: checks=22 failures=0
  exit=0

python -X utf8 tools\gameplay\p16_agent59_fam_native_evidence.py --json-out analysis\gameplay\p16_agent59_fam_native_evidence.json
  PASS exe pin bytes=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
  static_checks: total=27 passed=27
  alcohol_max native-vs-agent15: shipped distinct=49/105 rounds=49/111
  cost_scaler native-vs-agent15(samples): divergent=5/9
  exit=0

python -X utf8 tools\gameplay\p16_agent59_fam_edge_vectors.py --check
  generated ... total=275 known_open=29 hand_literals=264 oracle_self_checks=13/13 generator_negative_controls=7/7
  vectors are byte-identical to fresh generator output
  exit=0

cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build build/host --target dg_p16_agent59_fam_conformance --parallel
  exit=0 (target builds with MinGW g++ 14.2.0; unrelated pre-existing
  dg_fam_integration warnings shown)

python -X utf8 tools\gameplay\p16_agent59_fam_edge_vectors.py --runner build\host\bin\dg_p16_agent59_fam_conformance.exe --jsonl-out analysis\gameplay\p16_agent59_fam_conformance.jsonl
  vectors=275 pass_native=246 known_open_divergence=29 unexpected=0
  harness_negative_controls=275/275 harness_known_open=29
  exit=0
```

- Intermediate first harness run failed with 4 `FAIL_UNEXPECTED`
  (`blessed_alcohol.applied_int32_min_clamps_shift16`, and NaN/Inf
  `alcohol_max` vectors whose `expect` was emitted as `{"value": null}`
  instead of `null`); both were generator/expectation-shape bugs in this
  helper's new scripts, fixed (vector changed to applied=-20 literal; oracle
  returns `None` for unspecified llround and harness treats it as known-open
  only). Rerun above is fully green; 275/275 harness negative controls still
  reject corrupted expectations.
- Existing suites rebuilt and passed:
  - `build\host\bin\dg_fam_runtime_tests.exe` -> `18 test(s) run, 0 failed`,
    exit 0.
  - `build\host\bin\dg_fam_integration_tests.exe` -> `16 test(s) run, 0 failed`,
    exit 0.
  - `python -X utf8 tools\gameplay\p16_agent15_fam_parity.py --cpp-exe build\host\bin\dg_fam_runtime_tests.exe`
    -> `parity ok: p16 agent-15 FAM runtime matches p08 reference model (136/136 vectors, 14 groups)`,
    exit 0; pinned vector sha `9fb0dca014faaaa0e41b265e352478481e17521fda0e0b22618b6b72dafdaef3`,
    inc sha `b781076b3722e5c7ef20ba518d1282423e907b55ccec9cd65c8fdc1bcfc00634`.
  - `ctest --test-dir build/host -R "p16_agent59|dg_fam_runtime_tests|dg_fam_integration_tests" --output-on-failure`
    -> `3/3` passed (`dg_fam_runtime_tests`, `dg_fam_integration_tests`,
    `gameplay.p16_agent59_fam_conformance`), 0 failed, exit 0.

## Handoff / Next steps

- Owner agent-60: branch `agent-59/help-p16` is ready to deliver; it is
  additive over owner `8d90785` + agent-15 `2a0b3a4`. `tests/CMakeLists.txt`
  has one guarded 22-line block; no other shared file touched.
- Agent-32: the 29 `known_open_ids` in
  `analysis/gameplay/p16_agent59_fam_edge_vectors.json` (and their
  `native_expect` fields) are ready-made acceptance vectors for the native
  `fam_current_alcohol_max` and `fam_cost_scaler` fixes. Once agent-32's patch
  lands, rerun
  `python tools\gameplay\p16_agent59_fam_edge_vectors.py --runner <new exe>`
  — expected result is `known_open_divergence=0` (all vectors `PASS_NATIVE`)
  or update expectations deliberately if agent-32 chooses different edge
  policy.
- Agent-15: no action needed; the p08 runtime matches the independent oracle
  on all 246 non-open vectors; 19 alcohol_max and 10 cost_scaler vectors are
  the only divergences, both owned by agent-32.
- No unchecked checklist items; no console/PS4 hardware claims made (host
  verification only).
