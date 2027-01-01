# fix07 - Independent verification helper report (agent-3)

## Summary

Role: HELPER on `fix07` (owner agent-55, branch `agent-55/fix07` @ `f492be2c`,
parent `86b62eb6`, base `a520f1f1` = `origin/agent-2/p95`). This report is on
`agent-3/help-fix07`, based on the owner's fixed tip so the new verification
tools/evidence sit on top of the fixed tree.

Verdict: **PASS / approve**. The owner's fix for F3 (stale
`levels.json` evidence pins), F4 (`EBCS_FamSkillWeightScaling` enum consumer
mismatch), and the F5 pin/literal-audit refresh is independently confirmed
against the original shipping executable and a fresh extraction of the
original cooked data. No blocking defect found. Nothing is claimed for PS4
hardware; this verification is host-only.

Key independent results:

- Original exe UEnum `EBCS_FamSkillWeightScaling` at VA `0x1478ea2c8` decodes
  from raw PE bytes to `None=0`, `FamAlcoholRatio=1`, `FamAlcoholHalfDouble=2`
  (record bytes sha256 `6cff4058f1d36100...`, 48 bytes total).
- Original native function `0x144ded240` (107 bytes, sha256
  `57f5a89c5d0ff80e...`) was independently disassembled and emulated
  (Unicorn) over a 7,056-case grid: 0 mismatches against both the recovered
  formula and the built C++ `dg::rules` code.
- Fresh original cooked-data extraction (`GameplayExtractor`, 3,651 packages,
  0 load failures): all 59 data files byte-identical to committed
  `analysis/gameplay/extracted/data/`, and 0 raw-vs-compiled field mismatches
  across 5 levels / 51 items / 30 combos / 81 WeightScaling occurrences
  (`None=72`, `FamAlcoholRatio=0`, `FamAlcoholHalfDouble=9`, 9 affected
  entries).
- `data/gameplay/levels.json` content is unchanged from base `a520f1f1`
  (31,352 B, sha256
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`);
  only the three p87 evidence pins were refreshed, and all refreshed artifacts
  regenerate byte-identically / pass `--check`.
- All C++ tests and data/vector checks pass (CTest 5/5; fix07 conformance
  1,866 checks / 0 failures; rules 11/11; loader 8/8; p16 867/867; p87
  agent-43 4,075 checks / 0 failures; p07 validator OVERALL PASS).

One documentation-only correction: the board CLAIM text
"`FamAlcoholRatio` mode vectors (6/12 -> 1.0, 12/12 -> 2.0)" is wrong. Native
mode 1 (`FamAlcoholRatio`) is the ratio clamp: 6/12 -> **0.5**, 12/12 -> **1.0**.
Mode 2 (`FamAlcoholHalfDouble`) gives 6/12 -> **2.0**, 12/12 -> **2.0**. The
code, vectors and tests implement the native semantics correctly; only the
board prose is wrong (helper agent-11 noted the same).

## Findings

### BEFORE state confirmed from git history (baseline `a520f1f1`)

- `src/gameplay/data/model.h` had `enum class WeightScaling` with `None = 0`
  and an implicit `FamAlcoholHalfDouble` (= 1); `FamAlcoholRatio` was absent.
- `src/gameplay/data/loader.cpp` accepted only
  `EBCS_FamSkillWeightScaling::None` and
  `EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble`.
- `tests/gameplay/test_rules.cpp` asserted the wrong semantics for shipped
  `FamAlcoholHalfDouble` entries at 6/12 (`scaled_static * 0.5`), which was the
  old enum-value-1 ratio branch (also 0.0 at alcohol 0/12 and max 0).
- Pre-fix `analysis/gameplay/p87_fam_level_conformance.json`,
  `p87_agent43_level_state_vectors.json`,
  `p87_agent57_level_cost_native.json` each contained the stale levels pin
  `a5c8bc3e...` once.
- Baseline `data/gameplay/levels.json` was already 31,352 B sha256
  `51dc316c10190ae2...` (byte-identical to the current file; the levels content
  never changed, only its evidence pin was stale).

### F3 - pins / fresh original cooked-data comparison (verified)

- Ran a fresh extractor: `dotnet run --project
  tools\gameplay\GameplayExtractor\GameplayExtractor.csproj -c Release --
  --original C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK --out
  C:\dgps4-a3\work\fix07_a3\extract_out --clean`
  (log: `work/fix07_a3/extractor_run.log`): `packages=3651 loadFailures=0`,
  59 data files + `index.json`, `inScope=1294`.
- Independent compare against committed
  `analysis/gameplay/extracted/`:
  - 59/59 data files byte-identical, same file names.
  - Fresh `game_levels.json`: 31,339 B, sha256
    `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`,
    byte-identical to committed (same sha256 as pinned).
  - Fresh `index.json` vs committed `index.json` (24,409 B sha256
    `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`):
    JSON-equal; fresh is 25,199 B sha256
    `6d350becf6a20e71068dd5af0510c194a49f8438e65943dbca5d38da901e0bad`
    with 790 CRLF lines vs committed LF-only (791 lines). No content difference.
- Raw-vs-compiled audit (own parser in `tools/rev/fix07_agent3_verify.py`, not
  importing the owner's generator):
  - levels=5, items=51, combos=30, WeightScaling occurrences=81.
  - Enum counts: `None=72`, `FamAlcoholRatio=0`, `FamAlcoholHalfDouble=9`.
  - Affected entries=9: `DA_GameLevel_03` item 8 + combos 2,3,4;
    `DA_GameLevel_04` item 7 + combos 8,9,10; `DA_GameLevel_05` item 7.
  - 0 raw-vs-compiled field mismatches across all 81 entries and level/item/
    combo metadata (`entry_metadata_mismatches=0`, `level_order_ok=true`).
  - `data/gameplay/levels.json` is 31,352 B sha256
    `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`,
    identical to base; `/source/censusSha256` =
    `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`,
    `/source/extractedIndexSha256` =
    `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`.
- Pre-fix pin `a5c8bc3e...` remains only in historical snapshots/evidence
  (`analysis/bundle/manifest.json`, `analysis/bundle_v2/manifest.json`,
  `reports/evidence/p93/release_metadata/package-report.json`, p87/p95 helper
  reports, `reports/tasks/fix07.md`, `reports/tasks/x05.md`), not as a live
  pin.

### F4 - original exe UEnum + native function + consumer (verified)

- Original exe: 151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
  Own PE32+ section parse, RVA/file-offset translation, raw record decode at
  `0x1478ea2c8`:
  - record 0 VA `0x1478ea2c8`: name ptr `0x1478ea368` -> `None`, value 0,
    hex `68a38e47010000000000000000000000`.
  - record 1 VA `0x1478ea2d8`: name ptr `0x1478ea390` -> `FamAlcoholRatio`,
    value 1, hex `90a38e47010000000100000000000000`.
  - record 2 VA `0x1478ea2e8`: name ptr `0x1478ea3c0` ->
    `FamAlcoholHalfDouble`, value 2, hex
    `c0a38e47010000000200000000000000`.
  - Record bytes sha256:
    `6cff4058f1d36100edf04587c6e064e42d30133b62ef1415184cbc4df58e6b0b`.
  - Corroboration: type name `EBCS_FamSkillWeightScaling` at VA `0x1478ea460`
    appears 4x as ASCII and 1x as UTF-16LE; each full name appears exactly once
    in the exe and its pointer sits only at its own record; the record-table VA
    is referenced once (file offset 141,836,168), and the type-name pointer refs
    are at file offsets 141,836,152 and 141,836,160 (`.data`); 8 zero bytes
    follow the 48-byte table and the records are contiguous (16 bytes each).
  - Owner's `analysis/parity/fix07_weight_scaling_enum.json` (2,395 B, sha256
    `9b07afa3c4e73ff807cc9e0ba28e8f796c8f3f332e3dde555dcdc16b829fc84f`)
    matches this decode with 0 mismatches.
- Native function `0x144ded240`, `.text` file offset 81,709,120, 107 bytes,
  sha256 `57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5`:
  - Own Capstone (5.0.7) disassembly: 33 instructions. Mode is read from CL
    (`movzx r9d, cl`); branch structure exactly implements:
    - mode 0 -> `1.0f`
    - mode 1 (`FamAlcoholRatio`) -> `max<=0 ? 0.0f : float32 clamp(float32(alcohol)/float32(max), 0, 1)`
    - mode 2 (`FamAlcoholHalfDouble`) -> `max<=0 ? 1.0f : (int64(alcohol)*2 >= int64(max) ? 2.0f : 1.0f)`
    - any other byte value -> `1.0f`
  - RIP-relative constants resolved from raw exe bytes:
    `0x146926338` = bits `3f800000` = 1.0f (used by mode 0/other `movss` and
    mode 1 `minss` upper clamp); `0x146952df8` = bits `40000000` = 2.0f (mode 2
    threshold result). Both bit-exact.
  - Independent Unicorn emulation of the 107 native bytes matched both a
    from-scratch Python formula and the built C++ `dg::rules` functions on
    7,056 grid cases (12 mode bytes including 3, 4, 127, 255, 256, 257, 258,
    65,537; 28 alcohol values including INT_MIN/INT_MAX/2^24+1; 21 max values
    including negatives, 0, 1, 6, 12, 16,751,617, 33,554,432, INT_MAX):
    0 mismatches. Total emulated native calls across all checks: 7,722.
- Built consumer review: `model.h` now declares `None=0`,
  `FamAlcoholRatio=1`, `FamAlcoholHalfDouble=2` with `static_assert`s;
  `model.cpp` has all three names; `loader.cpp` accepts all three original
  enum strings and still rejects unknown strings; `rules.cpp` branch logic
  matches the native function above. Other consumers checked: p16
  `fam_skill_runtime.cpp` numeric mode handling (0/1/2/default), p16 session
  header comment, and `tools/gameplay/gen_p16_agent12_fam_levels.py` mapping
  (`None:0`, `FamAlcoholHalfDouble:2`, error on unknown) are consistent.
  Regenerated `src/gameplay/p16_agent12_fam_levels_data.inc` is unchanged
  (6,981 B sha256 `86d398668d8e16f3...`).

### Tests / vectors review

- `tests/vectors/fix07_weight_scaling_vectors.json` (126,331 B sha256
  `e296f3e36edd00f25bb934ca5d10191ae1edb2511c430850b73523516b70060d`)
  contains 150/150 native/formula vectors, all 81 cooked entries, and all 9
  `FamAlcoholHalfDouble` affected entries (verified against fresh raw cooked
  data, 0 mismatches). Mode 1 `FamAlcoholRatio` vectors are 0/12 -> 0.0,
  6/12 -> 0.5, 12/12 -> 1.0, 15/12 -> 1.0, max 0 -> 0.0; mode 2
  `FamAlcoholHalfDouble` vectors are 5/12 -> 1.0, 6/12 -> 2.0, 12/12 -> 2.0,
  max 0 -> 1.0. Formula vectors: 30/30 match both native emulation and C++.
- `tests/gameplay/fix07_weight_scaling_conformance.cpp` consumes the enum
  evidence JSON, vectors JSON and fixture; its 1,866 checks include
  compile-time enum values, native function sha256, bit-exact float32 formula
  checks, all 81 entries / 486 scale vectors, 180 combo-effective vectors and
  9 affected entries. Direct run: `PASS`.
- `tests/gameplay/test_rules.cpp` now expects native mode 2 behavior for the
  9 `FamAlcoholHalfDouble` entries (`6/12 -> weight*2.0`, `5/12 -> *1.0`,
  `12/12 -> *2.0`, `18/12 -> *2.0`, `0/12 -> *1.0`, `6/0 -> *1.0`) and adds
  explicit `FamAlcoholRatio` mode-1 checks plus cooked-level count/affected
  assertions. `tests/gameplay/test_loader.cpp` adds
  `loader_weight_scaling_original_enum_mapping`: `static_assert` values
  0/1/2, `to_text` names, fixture counts/affected entries, accepts
  `FamAlcoholRatio`, rejects an unknown enum string. Reviewed and executed;
  both pass.
- Board CLAIM wording correction (see Summary): code/vectors are right for
  `FamAlcoholRatio` (6/12 -> 0.5, 12/12 -> 1.0) and
  `FamAlcoholHalfDouble` (6/12 -> 2.0, 12/12 -> 2.0).

## Changes

Added independent verification artifacts only; no owner source, evidence or
tests were modified:

- `tools/rev/fix07_agent3_verify.py` (new, 52,020 B, sha256
  `918b4ffa24cd3e77dcb93aa3e3fd9faac6f569e7e001d3cfbf4c4c82dd09b6d5`):
  standalone PE32+ reader, UEnum decoder + string/pointer corroboration,
  Capstone disassembly, RIP constant decode, Unicorn emulation, C++ harness
  cross-check, raw-vs-compiled levels audit, owner vector/evidence check and
  fresh-extraction compare. Reproduce with:
  `python tools/rev/fix07_agent3_verify.py --write --fresh-extract <fresh_extract_dir>`
  (summary printed:
  `enum=None=0,FamAlcoholRatio=1,FamAlcoholHalfDouble=2
  native_sha=57f5a89c5d0f grid=7056/0 formula=30/0 p16_ws=150/0 scale=486/0
  effective=486/0 entries=81/0 raw_compiled_mismatches=0
  enum_evidence_mismatches=0 fresh=yes failures=0`).
- `tools/rev/fix07_agent3_harness.cpp` (new, 4,950 B, sha256
  `b27d74226d2acf03f074acf1630b448ad018c5e3254542f57b681ca64a8d2325`):
  C++17 harness linked against the built `dg_gameplay_rules`,
  `dg_gameplay_data`, `dg_text` libraries; dumps enum names and float32
  bits for scale/entry/combo vectors. Built with local g++ 14.2.0
  (`-std=c++17 -O2 -ffp-contract=off`) to
  `C:\dgps4-a3\work\fix07_a3\fix07_agent3_harness.exe` (not committed).
- `reports/evidence/fix07/agent3/fix07_agent3_independent_verification.json`
  (new, 17,223 B, sha256
  `69497218bcc89afb596c0af6d97c12a940bfeb3c4b16f46a5d67c6513e19b269`):
  machine-readable evidence from the verifier (`ok=true`, `failures=[]`).

## Verification

All commands run in `C:\dgps4-a3\repo` unless noted. Fresh environment:
Python 3.12.10 with pinned `unicorn==2.1.4`, `pefile==2024.8.26`,
`capstone==5.0.7`; g++ 14.2.0 (MinGW); build in
`C:\dgps4-a3\work\fix07_a3\build` (CMake Release Ninja).

AFTER checks (all exit 0 unless noted):

- `python tools\rev\fix07_weight_scaling_enum_probe.py --check`:
  `ok=True type=EBCS_FamSkillWeightScaling None=0 FamAlcoholRatio=1
  FamAlcoholHalfDouble=2 record_bytes_sha256=6cff4058... native_fn_sha256=57f5a89c...`;
  check ok, artifact sha256 `9b07afa3...` (2,395 B).
- `python tools\gameplay\fix07_weight_scaling_vectors.py --check`:
  `levels=5 items=51 combos=30 None=72 FamAlcoholRatio=0
  FamAlcoholHalfDouble=9 affected=9 native_vectors=150/150 formula_vectors=30
  entries=81`; artifact sha256 `e296f3e3...` (126,331 B).
- `python tools\gameplay\p87_fam_level_conformance.py`: verified
  `analysis/gameplay/p87_fam_level_conformance.json` levels=5 rounds=111
  override_rows=89 round_vectors=111 reroll_vectors=132 change_vectors=84,
  sha256 `9107e40a07431b71cc78c9b9947e43d9bdca981ebffd68f83b24b4cdfb12307b`
  (121,741 B).
- `python tools\gameplay\p87_agent43_level_state_vectors.py`: up to date,
  261,672 B sha256
  `543df830c51db4b929b5dde712929cdcd957b10ec0077166bad2d3d64bcdf22c`
  (720 vector entries, levels=5 rounds=111 items=51 combos=30 overrides=89).
- `python tools\rev\p87_agent57_level_cost_native.py --check`: OK
  byte-identical, size=2,641,758 sha256
  `287511b79b782ff5d5d3a04589accd5a462a7578ad428dcaf2caef066e2f66f7`;
  cooked_levels=5 cooked_rounds=111 total_top_level_vectors=1208
  reroll_sequences=4 reroll_sequence_steps=18 total_checks=1226.
- `python tools\gameplay\p87_agent1_state_contract_verify.py` (fresh run with
  local compiler `C:/mingw64/bin/g++.exe`, no `--write`):
  `summary_ok True wiring_ok True wiring_checks 14 wiring_checks_failed 0
  state_rows 5192`; exactly 1 evidence leaf differs from committed:
  `/harness/compiler_version` (`g++.exe ... 15.2.0` -> local
  `g++.exe ... 14.2.0`). Consequently `--check` exits 1 with
  `evidence JSON differs from fresh verification run / differing key: harness`
  solely because this VM has g++ 14.2.0 while the owner used 15.2.0; all raw /
  dossier / compiled-runtime / wiring checks themselves pass. Owner evidence
  was left untouched.
- CTest (`ctest -R
  "gameplay\.(loader|rules|p87_agent43_level_state_tests|fix07_weight_scaling_conformance|p16_agent32_fam_exe_conformance)"`):
  5/5 passed (test #113 loader, #114 rules, #136 p16 agent-32, #140 p87 agent-43,
  #141 fix07 conformance), total 0.35 s.
- Direct binaries: `dg_fix07_weight_scaling_conformance.exe`:
  `checks=1866 failures=0 formula_vectors=30 entries=81 scale_vectors=486
  combo_effective_vectors=180 affected=9` / `PASS`;
  `dg_gameplay_rules_tests.exe`: `Summary: 11/11 tests passed, 0 failed
  checks`; `dg_gameplay_loader_tests.exe`: `Summary: 8/8 tests passed, 0 failed
  checks`; `dg_p16_agent32_fam_conformance.exe`: `total=867 passed=867 failed=0
  groups=6` (`weight_scaling 150/150`); `dg_p87_agent43_level_state_tests.exe`:
  `checks=4075 failures=0` / PASSED.
- `python tools\gameplay\gen_p16_agent12_fam_levels.py`: ok
  `src/gameplay/p16_agent12_fam_levels_data.inc` bytes=6981 sha256
  `86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816`
  (levels=5 items=51 combos=30 random_pair_combos=3, 9 dossier defaults listed).
- `python tools\assets\compile_gameplay_data.py --check`: check ok: 25
  datasets, index and fragment match expected bytes (index ce1c8587cbdf,
  fragment 75ca8457adcf).
- `python tools\gameplay\validate_extracted.py`: checks passed 11778, OK.
- `python tools\gameplay\p16_agent59_fam_data_audit.py`: checks=22 failures=0
  (`PASS exe_pin`, `PASS dossier_pin` 137,106 B sha256
  `cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8`,
  raw_vs_dossier/raw_vs_include all ok, raw counts levels 5/rounds 111/skills
  19/drinks 12/cutins 9/deck slots 20).
- `python tools\gameplay\p16_agent52_literal_audit.py --check`: `PASS files=7
  raw_literals=14 max_raw_literal=12017 max_line=12021 violations=0`;
  `python -m unittest
  tests.gameplay.test_p16_agent52_generated_data_literals`: `Ran 20 tests ...
  OK`.
- `python tools\gameplay\build_r03_fixture.py --check`: fixture bytes=177719
  sha256 `4cd65012c80698eb51eada545ae12979e9f8f73fa8baacf354e9d41d8955ee79`.
- `python tools\gameplay\p07_validate.py`: data hashes 5/5 PASS, vectors
  414/414 PASS (units=30), dossier 30/30 (resolved=18, partial=12, blocked=0),
  constants 111/111 PASS, `OVERALL PASS`.
- `python C:\dgps4-a3\work\fix07_a3\par04_agent56_level_data_diff.py --repo
  C:\dgps4-a3\repo` (read-only tool extracted from
  `origin/agent-56/help-par04`): `ok=True levels=5 rounds=111 items=51
  combos=30 random_pairs=3 override_rounds=89 defaults=9 mismatches=0
  levels_sha256=51dc316c10190ae2... include_sha256=86d398668d8e16f3...`.

Independent verifier output (fresh run):
`enum=None=0,FamAlcoholRatio=1,FamAlcoholHalfDouble=2
native_sha=57f5a89c5d0f grid=7056/0 formula=30/0 p16_ws=150/0 scale=486/0
effective=486/0 entries=81/0 raw_compiled_mismatches=0
enum_evidence_mismatches=0 fresh=yes failures=0`, evidence sha256
`69497218bcc89afb596c0af6d97c12a940bfeb3c4b16f46a5d67c6513e19b269`
(17,223 B).

## Handoff / Next steps

- fix07 is independently verified and recommended for acceptance; no code
  changes requested.
- Optional reproducibility note: on a builder with g++ 15.2.0 (the owner's
  toolchain), `p87_agent1_state_contract_verify.py --check` should be
  byte-clean; if run on this VM (g++ 14.2.0), only
  `/harness/compiler_version` differs. Do not refresh that evidence pin unless
  intentionally switching the recorded compiler.
- Board CLAIM prose for `FamAlcoholRatio` vectors should be corrected to
  `6/12 -> 0.5, 12/12 -> 1.0` (code/vectors already correct). The same applies
  to the `FamAlcoholHalfDouble` examples (`6/12 -> 2.0, 12/12 -> 2.0`).
- PS4 hardware execution remains out of scope and untested here; this task's
  changes and verification are host gameplay data/model/rules/tests/evidence
  only.
