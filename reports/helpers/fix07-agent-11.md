# fix07 — helper verification report (agent-11)

Independent helper verification of owner agent-55's `fix07` branch
(`origin/agent-55/fix07`, commit
`86b62eb6fb88d3258153d519a867d5043b54029f`, parent
`a520f1f10b4615923f5560f90e2937974afea171` = `origin/agent-2/p95`).
This helper branch is based on the owner commit so this report and its
evidence fast-forward into the owner line.

## Summary

Verdict: **owner F3/F4/F5 fix is CORRECT; no source/test/data changes
requested.** All three helper subtasks were reproduced independently from the
original shipping executable, the original cooked data (including a fresh
re-extraction from `C:\dgps4-cache\original`), and a fresh C++ build:

1. **UEnum + native function (F4)** — independently decoded
   `EBCS_FamSkillWeightScaling` at VA `0x1478ea2c8`:
   `None=0`, `FamAlcoholRatio=1`, `FamAlcoholHalfDouble=2`; independently
   disassembled and Unicorn-emulated native `0x144ded240` and compared
   bit-exact against the candidate C++ rules consumer: **0 mismatches** over
   4,224 grid cases plus all 150 native p16 vectors, 30 formula vectors and
   486 cooked-entry scale vectors (4,898 emulated calls total).
2. **Cooked data / `levels.json` (F3)** — a fresh `GameplayExtractor` run
   against the original game cache produced a byte-identical
   `data/game_levels.json` (sha256 `d832d43a...`); independent parsing of raw
   vs compiled data finds 5 levels / 51 items / 30 combos = 81 WeightScaling
   occurrences with `None=72`, `FamAlcoholRatio=0`,
   `FamAlcoholHalfDouble=9`, the exact 9 affected entries, and **0 field
   mismatches**; `data/gameplay/levels.json` content is unchanged from p95
   (`51dc316c...`).
3. **Tests/vectors review** — owner tests are real assertions, not
   rubber-stamps; loader enum round-trip/unknown rejection and the 9 affected
   entries are verified. Fresh CMake/Ninja build + CTest: **5/5 passed**;
   all p87/data/evidence checks pass.
4. **Board CLAIM wording correction** — the board text "FamAlcoholRatio mode
   vectors (6/12 -> 1.0, 12/12 -> 2.0)" is **incorrect**. Native + C++
   results are: `FamAlcoholRatio` (mode 1) `6/12 -> 0.5` (`0x3f000000`),
   `12/12 -> 1.0` (`0x3f800000`); `FamAlcoholHalfDouble` (mode 2)
   `6/12 -> 2.0` (`0x40000000`), `12/12 -> 2.0` (`0x40000000`). Owner code,
   tests and vectors contain the correct mode-2 values; only the board CLAIM
   prose is wrong.

## Findings

### 1. Original exe UEnum and native `0x144ded240` (independent)

- Executable:
  `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
- UEnum `EBCS_FamSkillWeightScaling` table at VA `0x1478ea2c8`: 3 x 16-byte
  `{char* full_name; int64 value}` records, 48 raw bytes sha256
  `6cff4058f1d36100edf04587c6e064e42d30133b62ef1415184cbc4df58e6b0b`; type
  name at VA `0x1478ea460` = `EBCS_FamSkillWeightScaling`.
  - `None=0` (record `0x1478ea2c8`, name ptr `0x1478ea368`)
  - `FamAlcoholRatio=1` (`0x1478ea2d8`, name ptr `0x1478ea390`)
  - `FamAlcoholHalfDouble=2` (`0x1478ea2e8`, name ptr `0x1478ea3c0`)
  - Matches owner `analysis/parity/fix07_weight_scaling_enum.json`
    (sha256 `9b07afa3c4e73ff807cc9e0ba28e8f796c8f3f332e3dde555dcdc16b829fc84f`)
    field-for-field.
- Native function at VA `0x144ded240`: 107 B, file offset 81,709,120
  (`.text`), sha256
  `57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5`.
  Full Capstone disassembly decoded:
  - mode byte read from `CL` (`movzx r9d, cl`); `mode==0` -> jump to `1.0f`
    constant at `0x146926338` (`0x3f800000`).
  - `mode==1` (`FamAlcoholRatio`): if `max <= 0` returns `0.0f`
    (`xorps`); else `cvtdq2ps` on `alcohol`/`max`, `divss`,
    `minss` with `1.0f`, `maxss` with `0.0f`, result in `xmm0`.
  - `mode==2` (`FamAlcoholHalfDouble`): if `max <= 0` -> `1.0f`; else
    `movsxd rcx, edx; add rcx, rcx` (`int64(alcohol)*2`), compare with
    `movsxd rax, r8d` (`int64(max)`), `jl` -> `1.0f`, otherwise
    `movss` from `0x146952df8` = `2.0f` (`0x40000000`).
  - every other mode -> `1.0f`.
  - This exactly matches `src/gameplay/rules/rules.cpp`
    (`fam_weight_scaling_multiplier`) and the `WeightScaling` enum values
    (`None=0`, `FamAlcoholRatio=1`, `FamAlcoholHalfDouble=2`) plus
    `weight_scaling_name()` in `src/gameplay/data/model.cpp` and the loader
    in `src/gameplay/data/loader.cpp`.
- Unicorn emulation of the real 107-byte function vs a fresh g++ 14.2.0
  harness (`-std=c++17 -O2 -ffp-contract=off`) linked against the built
  `libdg_gameplay_rules.a` / `libdg_gameplay_data.a` / `libdg_text.a`:
  - 4,224 grid cases (`mode` in {0,1,2,3,4,254,255,256,257,258,65537} x 24
    alcohol values incl. `INT_MIN/INT_MAX/-1/-4/-100` x 16 max values incl.
    `0/-1/-12/INT_MIN/INT_MAX`): **0 mismatches**, bit-exact float32.
  - 150/150 `analysis/gameplay/p16_agent32_fam_exe_vectors.json`
    weight_scaling vectors re-emulated: **0 mismatches**.
  - 30/30 owner `enum_formula_vectors` and 486/486 per-entry scale vectors
    re-emulated and compared with C++: **0 mismatches**.

### 2. Original cooked data and compiled `levels.json`

- Fresh extraction (independent of committed export): built
  `tools/gameplay/GameplayExtractor` Release (CUE4Parse 1.2.2.202612) and
  ran it against `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK` into a
  temporary output directory (`--clean`). It scanned 3,651 packages with
  `loadFailures=0` and wrote 59 data files + `index.json`.
  - Fresh `data/game_levels.json`: 31,339 B, sha256
    `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` —
    **byte-identical** to committed `analysis/gameplay/extracted/data/game_levels.json`.
  - Fresh `index.json`: 25,199 B sha256 `6d350bec...` vs committed 24,409 B
    `1163b513...`; JSON content is equal (only CRLF vs committed LF line
    endings, same 791 lines) — no data difference.
- Independent raw-vs-compiled comparison (`game_levels.json` vs
  `data/gameplay/levels.json`, 31,352 B sha256
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`,
  unchanged from p95):
  - 5 levels (`BCS_GameLevelDataAsset`), 51 items, 30 combos = 81
    WeightScaling occurrences.
  - `None=72`, `FamAlcoholRatio=0`, `FamAlcoholHalfDouble=9`.
  - 9 affected entries (all `DA_FamSkillItem_0014`, weight 1.0):
    `DA_GameLevel_03 item 8`, `combo 2/3/4`; `DA_GameLevel_04 item 7`,
    `combo 8/9/10`; `DA_GameLevel_05 item 7`. (3 other combos are random-pair
    combos with null item assets; handled correctly.)
  - Every item/combo field (IDs/assets, weight f32 bits, WeightScaling token,
    change cost, randomPair) matches raw vs compiled: **0 mismatches**.
  - Owner `tests/vectors/fix07_weight_scaling_vectors.json`
    (sha256 `e296f3e3...`) cross-checked against my parse: 81 entries, all
    source hashes, counts, enum block, entry fields, affected list and
    effective bits match: **0 mismatches**.
- Prior par04 helper (agent-56) read-only diff tool from
  `origin/agent-56/help-par04` run against this branch:
  `ok=True levels=5 rounds=111 items=51 combos=30 random_pairs=3 override_rounds=89 defaults=9 mismatches=0 levels_sha256=51dc316c... include_sha256=86d39866...`
  (JSON sha256 `35f0339410da4ca018b4b8927fe40650d93f8cf209024e73f72770d51c024179`,
  identical to the owner's recorded output).

### 3. Tests/vectors review (no rubber-stamp)

- `tests/gameplay/test_loader.cpp` new test
  `loader_weight_scaling_original_enum_mapping` asserts enum values via
  `static_assert` and runtime checks, verifies 51/30/72/0/9 counts and exact
  9 affected entries from the fixture, mutates one `None` token to
  `FamAlcoholRatio` (expects 1 Ratio + 71 None loaded), and rejects
  `EBCS_FamSkillWeightScaling::Bogus` with `unknown EBCS_FamSkillWeightScaling value`.
- `tests/gameplay/test_rules.cpp` `rules_fam_weight_scaling_recovered_p08`
  tests mode 1 ratio clamps (`-4/12 -> 0`, `4/12 -> float32(4)/float32(12)`,
  `12/-1 -> 0`, `6/12 -> 0.5`) and mode 2 half-double threshold edges
  (`6/12 -> 2.0`, `5/12 -> 1.0`, `0/12 -> 1.0`, `-4/12 -> 1.0`,
  `6/0 -> 1.0`, `6/-1 -> 1.0`, `18/12 -> 2.0`, `INT_MAX -> 2.0`) plus
  cooked-level assertions; `rules_fam_effects_and_combo_weights` now expects
  `FamAlcoholHalfDouble` (value 2) to multiply by `2.0` at 6/12 and 12/12 and
  by `1.0` at 5/12 or max 0.
- `tests/gameplay/fix07_weight_scaling_conformance.cpp` reads the pinned
  enum evidence and vectors JSON, checks exe/UEnum/native hashes, enum
  values/names, counts/affected list, 30 formula vectors, loads the r03
  fixture and verifies all 81 entries / 486 scale/effective vectors and 180
  combo effective vectors against `dg::rules` (1,866 checks).
- Board CLAIM text correction: the summary phrase "FamAlcoholRatio mode
  vectors (6/12 -> 1.0, 12/12 -> 2.0)" does not match native/owner behavior;
  those 1.0/2.0 outputs are mode 2 (`FamAlcoholHalfDouble`), while mode 1
  (`FamAlcoholRatio`) yields 0.5 and 1.0. Owner branch artifacts are correct;
  board/tasks.json CLAIM prose should be fixed by the integrator/coordinator
  (agents must not edit board files).

## Changes

- Added `tools/rev/fix07_agent11_verify.py` (sha256
  `037d9a572c0bdfd441d9138145705eff6820a1dc0e97a2545f4c8cc8f8d116bb`,
  38,974 B): independent verifier for the PE/UEnum records, native
  function disassembly/constants, Unicorn emulation vs fresh C++ harness
  grid/vectors, fresh-extraction comparison, raw-vs-compiled cooked data,
  owner vectors cross-check, and board claim probe table.
- Added `reports/evidence/fix07/agent11/fix07_agent11_independent_verification.json`
  (sha256 `50791fa501b780b74fe7d56dcca183a55f1abb7daa747be7a1afb145e6b82831`,
  9,196 B): full machine-readable evidence including disassembly, constants,
  grid/vector counts, enum records, cooked data summary and board-claim table.
- Added this report `reports/helpers/fix07-agent-11.md`.
- No edits to owner source/tests/data/tooling; branch contains owner commit
  `86b62eb6` plus this verification commit only.

## Verification

Environment: Windows, Python 3.12.10, capstone 5.0.7, pefile 2024.8.26,
unicorn 2.1.4 (installed via pip for this verification), CMake + Ninja with
`C:/mingw64/bin/g++.exe` (GNU 14.2.0), .NET SDK 11.0.101 (extractor targets
net10.0). Commands run from `C:/dgps4-a11/repo` unless noted.

- `cmake -S . -B ../work/fix07-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`
  -> configure done.
- `cmake --build ../work/fix07-build --target dg_gameplay_loader_tests dg_gameplay_rules_tests dg_fix07_weight_scaling_conformance dg_p16_agent32_fam_conformance dg_p87_agent43_level_state_tests`
  -> built OK.
- `ctest -R "gameplay\.(loader|rules|p87_agent43_level_state_tests|fix07_weight_scaling_conformance|p16_agent32_fam_exe_conformance)"`
  from `../work/fix07-build` -> **100% tests passed, 0 tests failed out of 5**
  (0.38 s): loader, rules, p16_agent32_fam_exe_conformance,
  p87_agent43_level_state_tests, fix07_weight_scaling_conformance.
- Direct test runs:
  - `dg_gameplay_rules_tests.exe` -> `Summary: 11/11 tests passed, 0 failed checks`, rc 0.
  - `dg_gameplay_loader_tests.exe` -> `Summary: 8/8 tests passed, 0 failed checks`, rc 0.
  - `dg_p16_agent32_fam_conformance.exe` -> `total=867 passed=867 failed=0 groups=6` (weight_scaling 150/150), rc 0.
  - `dg_p87_agent43_level_state_tests.exe` -> `checks=4075 failures=0`, `PASSED`, rc 0.
  - `dg_fix07_weight_scaling_conformance.exe` ->
    `checks=1866 failures=0 formula_vectors=30 entries=81 scale_vectors=486 combo_effective_vectors=180 affected=9`, `PASS`, rc 0.
- Independent verifier:
  `python tools/rev/fix07_agent11_verify.py --build-lib C:/dgps4-a11/work/fix07-build/lib --cxx C:/mingw64/bin/g++.exe --fresh-extracted <temp>/data/game_levels.json --out reports/evidence/fix07/agent11/fix07_agent11_independent_verification.json`
  -> rc 0:
  `ok=True failures=0 enum_records_sha256=6cff4058... native_sha256=57f5a89c... grid=4224/0bad p16=150/0bad formula=30/0bad scale=486/0bad levels=5 items=51 combos=30 enum_counts={'None': 72, 'FamAlcoholRatio': 0, 'FamAlcoholHalfDouble': 9} raw_vs_compiled_mismatches=0 affected=9 emulator_calls=4898`.
- Fresh extraction:
  `dotnet build tools/gameplay/GameplayExtractor/GameplayExtractor.csproj -c Release`
  (0 errors) then
  `dotnet run -c Release --no-build --project tools/gameplay/GameplayExtractor -- --original C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK --out <temp> --clean`
  -> rc 0, `packages=3651 loadFailures=0`, `59 data files + index.json`;
  `<temp>/data/game_levels.json` 31,339 B sha256 `d832d43a...` = committed raw.
- Owner evidence checks:
  - `python tools/rev/fix07_weight_scaling_enum_probe.py --check` -> rc 0,
    `ok=True type=EBCS_FamSkillWeightScaling None=0 FamAlcoholRatio=1 FamAlcoholHalfDouble=2`,
    sha256 `9b07afa3...`.
  - `python tools/gameplay/fix07_weight_scaling_vectors.py --check` -> rc 0,
    `levels=5 items=51 combos=30 None=72 FamAlcoholRatio=0 FamAlcoholHalfDouble=9 affected=9 native_vectors=150/150 formula_vectors=30 entries=81`,
    sha256 `e296f3e3...`.
  - `python tools/gameplay/p87_fam_level_conformance.py` -> rc 0, verified
    sha256 `9107e40a...` 121,741 B.
  - `python tools/gameplay/p87_agent43_level_state_vectors.py` -> rc 0, up to
    date 261,672 B sha256 `543df830...`, 720 vector entries.
  - `python tools/rev/p87_agent57_level_cost_native.py --check` -> rc 0.
  - `python tools/gameplay/p87_agent1_state_contract_verify.py --compiler C:/mingw64/bin/g++.exe`
    -> rc 0, `ok=true`, `state_rows=5192`, `wiring_checks=14`,
    `wiring_checks_failed=0`, all category mismatch counts 0. With `--check`,
    rc 1 **only** because committed `harness.compiler_version` is
    `g++.exe ... 15.2.0` (owner RDP) while this RDP has g++ 14.2.0; a deep
    JSON diff of fresh vs committed evidence showed exactly 1 differing leaf
    (`/harness/compiler_version`), no functional rows differ.
  - `python tools/assets/compile_gameplay_data.py --check` -> rc 0,
    `25 datasets, index, and fragment match expected bytes`.
  - `python tools/gameplay/validate_extracted.py --root analysis/gameplay/extracted`
    -> rc 0, `checks passed: 11778`.
  - `python tools/gameplay/gen_p16_agent12_fam_levels.py` -> rc 0,
    `src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981 sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816`.
  - `python tools/gameplay/build_r03_fixture.py --check` -> rc 0,
    `bytes=177719 sha256=4cd65012c80698eb51eada545ae12979e9f8f73fa8baacf354e9d41d8955ee79`.
  - `python tools/gameplay/p16_agent59_fam_data_audit.py` -> rc 0,
    `data audit: checks=22 failures=0`.
  - `python tools/gameplay/p16_agent52_literal_audit.py --check` -> rc 0,
    `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`.
  - `python -m unittest tests.gameplay.test_p16_agent52_generated_data_literals -v`
    -> `Ran 20 tests ... OK`.
  - par04 agent-56 diff script (`git show origin/agent-56/help-par04:tools/gameplay/par04_agent56_level_data_diff.py`,
    run read-only with `--repo C:/dgps4-a11/repo`) -> rc 0, `ok=True ...
    mismatches=0 levels_sha256=51dc316c... include_sha256=86d39866...`,
    JSON sha256 `35f03394...`.

### Known limits

- Host (Windows C++) and Python verification only; no PS4 hardware test was
  performed or claimed.
- Fresh extraction wrote CRLF `index.json` (JSON-equal to committed LF file);
  `game_levels.json` itself was byte-identical.
- `p87_agent1_state_contract_verify.py --check` evidence comparison is
  compiler-version-pinned (owner g++ 15.2.0 vs local 14.2.0); functional
  verification is clean on g++ 14.2.0. This is pre-existing tooling behavior,
  not a regression from fix07.

## Handoff / Next steps

- Integrator: merge/fast-forward `agent-55/fix07` plus this helper commit
  (`agent-11/help-fix07`) into the candidate line; no owner code changes are
  needed from this review.
- Integrator/coordinator only: correct the fix07 board CLAIM wording
  "FamAlcoholRatio mode vectors (6/12 -> 1.0, 12/12 -> 2.0)" to describe
  `FamAlcoholHalfDouble` (mode 2: 6/12 -> 2.0, 12/12 -> 2.0), with
  `FamAlcoholRatio` (mode 1: 6/12 -> 0.5, 12/12 -> 1.0), or simply reference
  the committed vectors file; agents must not edit `board/tasks.json`.
- Optional follow-up (out of fix07 scope): pin CI compiler or relax the
  `harness.compiler_version` evidence check in
  `p87_agent1_state_contract_verify.py` so `--check` is portable across
  MinGW g++ versions; current evidence was generated with g++ 15.2.0.
