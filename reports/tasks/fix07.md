# fix07 — Fix stale levels.json evidence pins (F3) and WeightScaling enum consumer mismatch (F4)

## Summary

Owner: agent-55, branch `agent-55/fix07`, based on `origin/agent-2/p95` at
`a520f1f10b4615923f5560f90e2937974afea171`. Source findings are par04 P04-B
(agent-56): F3 stale pins, F4 `WeightScaling` enum mismatch, plus F5 hygiene
items found during this task (stale p87 wiring pins and the p16 agent-52
generated-data literal audit file count).

Verdict: **FIXED and verified locally on host**. `data/gameplay/levels.json`
content is unchanged (sha256
`51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`, 31,352 B,
51 items / 30 combos); its stale evidence pins were refreshed from the
original cooked export and original shipping executable, not hand-overwritten.
The `WeightScaling` consumer now matches the original executable's
`EBCS_FamSkillWeightScaling` UEnum (`None=0`, `FamAlcoholRatio=1`,
`FamAlcoholHalfDouble=2`), with the loader and name table updated and the
rules numeric logic (already correct per native `0x144ded240`) left intact.
All three p87 generators, C++ tests, data checks and the original-vs-port
comparison pass in `--check` mode. Nothing is claimed for PS4 hardware; this
task only changed host gameplay data/model/loader/rules/tests/evidence.

## Findings

### F3 — stale `levels.json` evidence pins (confirmed)

- Original cooked export: `analysis/gameplay/extracted/data/game_levels.json`
  (31,339 B, sha256
  `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`).
- Compiled runtime dataset: `data/gameplay/levels.json` (31,352 B, sha256
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`).
- The pins in five files still held the pre-`393df311` hash
  `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c`.
  `git show 393df311` only rewrote `/source/censusSha256` and
  `/source/extractedIndexSha256` in `data/gameplay/*.json`; the level content
  never changed. Baseline `--check` failures observed before editing:
  - `tools/gameplay/p87_fam_level_conformance.py`: `FAIL: source hash changed for data/gameplay/levels.json: expected a5c8bc3e..., got 51dc316c...`
  - `tools/gameplay/p87_agent43_level_state_vectors.py`: `data/gameplay/levels.json hash changed: 51dc316c... != a5c8bc3e...`
  - `tools/rev/p87_agent57_level_cost_native.py`: `pinned input changed: normalized levels.json ...: 51dc316c... != a5c8bc3e...`
- After pins were refreshed, regenerating each p87 artifact with `--write`
  changed exactly one JSON leaf per file (verified with a recursive JSON diff
  against saved copies in `work/fix07/old_p87_*.json`):
  - `analysis/gameplay/p87_fam_level_conformance.json`:
    `/sources/levels_json/sha256`
    `a5c8bc3e... -> 51dc316c...` (sha256 `9107e40a...`, 121,741 B)
  - `analysis/gameplay/p87_agent43_level_state_vectors.json`:
    `/source/levels_data_sha256`
    `a5c8bc3e... -> 51dc316c...` (sha256 `543df830...`, 261,672 B, 720 entries)
  - `analysis/gameplay/p87_agent57_level_cost_native.json`:
    `/source_of_truth/source_files/normalized_levels_json/sha256`
    `a5c8bc3e... -> 51dc316c...` (sha256 `287511b7...`, 2,641,758 B)
- Tool-version drift found during verification: the current Python environment
  had `capstone` 5.0.9 installed while the committed evidence declared
  `capstone: 5.0.7` (and `pefile: 2024.8.26`, `python: 3.12.10`,
  `unicorn: 2.1.4`). That produced a second changed leaf
  (`/source_of_truth/tool_versions/capstone`). Installing the version pinned
  in the script header and the committed evidence
  (`python -m pip install --force-reinstall --no-deps capstone==5.0.7`)
  makes regeneration byte-identical to the committed artifact except for the
  single levels hash leaf; `--check` then exits 0 with sha256 `287511b7...`.

### F4 — `WeightScaling` enum consumer mismatch (confirmed)

- Original executable: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  (151,393,064 B, sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).
- Decoded UEnum `EBCS_FamSkillWeightScaling` at VA `0x1478ea2c8` (type name at
  `0x1478ea460`), three 16-byte `{char* full_name; int64 value}` records in
  `.rdata`:
  - `None = 0` (record VA `0x1478ea2c8`, name pointer `0x1478ea368`, bytes
    `68a38e47010000000000000000000000`)
  - `FamAlcoholRatio = 1` (record VA `0x1478ea2d8`, name pointer
    `0x1478ea390`, bytes `90a38e47010000000100000000000000`)
  - `FamAlcoholHalfDouble = 2` (record VA `0x1478ea2e8`, name pointer
    `0x1478ea3c0`, bytes `c0a38e47010000000200000000000000`)
  - Record bytes sha256:
    `6cff4058f1d36100edf04587c6e064e42d30133b62ef1415184cbc4df58e6b0b`
    (probe output: `analysis/parity/fix07_weight_scaling_enum.json`).
- Native weight-scaling function at VA `0x144ded240` (107 bytes, file offset
  81,709,120, sha256
  `57f5a89c5d0ff80e7afb2c6148cdb0599bda44b5f762c06f903360a7337503d5`):
  mode 0 -> `1.0`; mode 1 -> `max <= 0 ? 0.0 : clamp(f32(alcohol)/f32(max), 0, 1)`;
  mode 2 -> `max <= 0 ? 1.0 : (int64(alcohol)*2 >= max ? 2.0 : 1.0)`; any
  other mode -> `1.0`.
- Old consumer state (before fix):
  - `src/gameplay/data/model.h` declared only `None = 0` and an implicit
    `FamAlcoholHalfDouble = 1`; `FamAlcoholRatio` was absent.
  - `src/gameplay/data/loader.cpp` accepted only `None` and
    `FamAlcoholHalfDouble` strings and rejected `FamAlcoholRatio`.
  - `src/gameplay/data/model.cpp` had no `FamAlcoholRatio` name case.
  - Because `FamAlcoholHalfDouble` was value 1, the already-correct native
    mode-1 ratio branch ran for shipped `FamAlcoholHalfDouble` entries
    (9 entries of `DA_FamSkillItem_0014` in levels 03-05) and old tests in
    `tests/gameplay/test_rules.cpp` asserted the ratio semantics wrong for
    them (`weight*0.5` at alcohol 6/12, `0.0` at alcohol 0/12 and max 0).
- Shipped cooked data (`game_levels.json`) uses only
  `EBCS_FamSkillWeightScaling::None` (72 entries) and
  `EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble` (9 entries);
  `FamAlcoholRatio` appears 0 times. The 9 affected entries are all
  `DA_FamSkillItem_0014` with weight 1.0: `DA_GameLevel_03` item 8 + combos
  2,3,4; `DA_GameLevel_04` item 7 + combos 8,9,10; `DA_GameLevel_05` item 7.
  None of the affected combos contain skill 0006 (hard-mode combo multiplier
  2.0 does not apply).

### F5 — stale wiring pins and p16 literal-audit file count (confirmed)

- `tools/gameplay/p87_agent1_state_contract_verify.py --check` failed with 5
  stale `PINS_WIRING` hashes (actual vs expected at baseline:
  `CMakeLists.txt` `53ba1d9a...` vs `a461781d...`;
  `src/gameplay/CMakeLists.txt` `6c77e752...` vs `e119dd23...`;
  `src/gameplay/main_game_session.cpp` `86fca414...` vs `fc8a2f4f...`;
  `src/gameplay/main_game_session.h` `cbeb9294...` vs `e155387b...`;
  `tests/gameplay/CMakeLists.txt` `f02f8450...` vs `11968dbe...`) and a stale
  `harness.compiler_version` (`clang version 20.1.8` vs the local
  `g++.exe ... 15.2.0`). `WEIGHT_SCALING_NUM` also lacked
  `EBCS_FamSkillWeightScaling::FamAlcoholRatio: 1`.
- `tests/gameplay/test_p16_agent52_generated_data_literals.py` expected 6
  generated gameplay includes, but the candidate tree has 7
  (`search_collection_data.inc` was added after the original agent-52
  slice). `tools/gameplay/p16_agent52_literal_audit.py --check` reports
  `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021
  violations=0`.

### Historical snapshots intentionally left untouched (confirmed)

The old hash `a5c8bc3e...` also appears as a historical reference in
`analysis/bundle/manifest.json`, `reports/evidence/p93/release_metadata/package-report.json`,
`reports/helpers/p87-agent-41.md`, `reports/helpers/p87-agent-43.md` and
`reports/tasks/x05.md`. These are past snapshots/evidence, not live pins, and
were not rewritten. No source outside the files listed under Changes was
modified.

## Changes

### F4 model/loader/rules consumer

- `src/gameplay/data/model.h` (sha256 `bfaf40f5...`, 15,063 B): enum is now
  `None = 0`, `FamAlcoholRatio = 1`, `FamAlcoholHalfDouble = 2`; added
  `static_assert`s and comments referencing UEnum VA `0x1478ea2c8` and native
  `0x144ded240`.
- `src/gameplay/data/model.cpp` (sha256 `90f4b9c5...`): added
  `FamAlcoholRatio -> "FamAlcoholRatio"` name case.
- `src/gameplay/data/loader.cpp` (sha256 `18bf688a...`): accepts
  `EBCS_FamSkillWeightScaling::FamAlcoholRatio`; unknown enum strings still
  error with `unknown EBCS_FamSkillWeightScaling value`.
- `src/gameplay/rules/rules.h` (sha256 `d258fc5f...`) and
  `src/gameplay/rules/rules.cpp` (sha256 `14a77b0c...`): comments now map
  native modes to the recovered enum names; numeric branch logic unchanged.

### Provenance tooling and evidence

- `tools/rev/fix07_weight_scaling_enum_probe.py` (new, sha256
  `8e62831f...`, 11,895 B): stdlib PE reader that decodes the UEnum records
  and hashes the native function; `--write` / `--check`.
  Output `analysis/parity/fix07_weight_scaling_enum.json` (new, 2,395 B,
  sha256 `9b07afa3c4e73ff807cc9e0ba28e8f796c8f3f332e3dde555dcdc16b829fc84f`).
- `tools/gameplay/fix07_weight_scaling_vectors.py` (new, sha256
  `56816b0f...`, 22,059 B): derives the enum from the original exe probe,
  reads raw cooked `game_levels.json` + compiled `data/gameplay/levels.json`,
  verifies `/source/*` provenance fields, compares all level/item/combo
  fields (0 mismatches), and emits enum/formula/cooked-entry vectors;
  `--write` / `--check`.
  Output `tests/vectors/fix07_weight_scaling_vectors.json` (new, 126,331 B,
  sha256 `e296f3e36edd00f25bb934ca5d10191ae1edb2511c430850b73523516b70060d`):
  levels=5 items=51 combos=30 enum None=72 / FamAlcoholRatio=0 /
  FamAlcoholHalfDouble=9 affected=9 native_vectors=150/150 formula=30
  entries=81.
- `tests/gameplay/fix07_weight_scaling_conformance.cpp` (new, sha256
  `528099b6...`, 30,602 B): standalone C++ conformance harness covering enum
  evidence JSON, native function hash, 30 enum formula vectors bit-exact
  Float32, and 81 cooked entries / 486 effective weight vectors against
  `dg::rules`. Registered in `tests/gameplay/CMakeLists.txt` as
  `dg_fix07_weight_scaling_conformance` / test
  `gameplay.fix07_weight_scaling_conformance`; added `DG_FIX07_REPO_ROOT`
  compile definition so CTest resolves evidence paths from the build dir.

### Tests and refresh tooling

- `tests/gameplay/test_rules.cpp` (sha256 `c2519b39...`): corrected
  `FamAlcoholHalfDouble` expectations to native mode 2 (`6/12 -> *2.0`,
  `5/12 -> *1.0`, `12/12 -> *2.0`, `18/12 -> *2.0`, `0/12 -> *1.0`,
  `6/0 -> *1.0`), added enum numeric/name asserts, mode-1 ratio checks via
  `WeightScaling::FamAlcoholRatio`, and `rules_fam_weight_scaling_cooked_levels`
  (51 items, 30 combos, None=72, Ratio=0, HalfDouble=9, exact 9 affected
  entries).
- `tests/gameplay/test_loader.cpp` (sha256 `3452a6c3...`): added
  `loader_weight_scaling_original_enum_mapping` (static_assert values,
  `to_text` names, fixture counts/affected entries, loader accepts
  `FamAlcoholRatio` with none_loaded=71/ratio_loaded=1, rejects
  `EBCS_FamSkillWeightScaling::Bogus`).
- `tests/gameplay/CMakeLists.txt` (sha256 `1e355f91...`): new target/test.
- `tests/gameplay/p87_agent43_fam_level_state_test.cpp` and
  `tools/gameplay/p87_fam_level_conformance.py`,
  `tools/gameplay/p87_agent43_level_state_vectors.py`,
  `tools/rev/p87_agent57_level_cost_native.py`,
  `docs/formats/gameplay_data.md`: `levels.json` pin refreshed to
  `51dc316c10190ae2d71fd7f7b70b1ca7f273f7b6e22f1b491b71bc47d61b746e`.
- Regenerated evidence:
  `analysis/gameplay/p87_fam_level_conformance.json` (`9107e40a...`,
  121,741 B),
  `analysis/gameplay/p87_agent43_level_state_vectors.json` (`543df830...`,
  261,672 B),
  `analysis/gameplay/p87_agent57_level_cost_native.json` (`287511b7...`,
  2,641,758 B).
- `tools/gameplay/p87_agent1_state_contract_verify.py` (sha256
  `030c66ff...`): refreshed 5 wiring pins (including the post-edit
  `tests/gameplay/CMakeLists.txt` hash `1e355f91...`), added
  `EBCS_FamSkillWeightScaling::FamAlcoholRatio: 1` to `WEIGHT_SCALING_NUM`,
  regenerated `analysis/gameplay/p87_agent1_state_contract_evidence.json`
  (sha256 `67e813b6...`, 12,916 B, `wiring_checks=14`,
  `wiring_checks_failed=0`, `wiring_ok=true`,
  `state_rows=5192`).
- `tests/gameplay/test_p16_agent52_generated_data_literals.py` (sha256
  `e06a90fe...`): expected audited files 6 -> 7 (JSON summary and CLI PASS).
- `.agent/progress/fix07-agent55.md` updated as durable progress log; no
  original game files, binaries or raw media were added to git.

## Verification

Environment: Windows, Python 3.12.10, `capstone 5.0.7` (reinstalled to match
pinned evidence), `pefile 2024.8.26`, `unicorn 2.1.4`, CMake + Ninja with
`C:/mingw64/bin/g++.exe` (GNU 15.2.0). No `pytest` installed; C++ tests were
run via CTest and direct executables, Python tests via `unittest`.

### BEFORE (baseline, saved in `work/fix07/before_*.txt`)

- `python tools/gameplay/p87_fam_level_conformance.py` -> exit 1, `FAIL:
  source hash changed for data/gameplay/levels.json: expected a5c8bc3e...,
  got 51dc316c...`.
- `python tools/gameplay/p87_agent43_level_state_vectors.py` -> exit 1,
  `data/gameplay/levels.json hash changed: 51dc316c... != a5c8bc3e...`.
- `python tools/rev/p87_agent57_level_cost_native.py --check` -> exit 1,
  `pinned input changed: normalized levels.json ... 51dc316c... !=
  a5c8bc3e...`.
- `python tools/gameplay/p87_agent1_state_contract_verify.py --check` -> exit
  1 with 5 wiring pin failures (listed above) and stale compiler version in
  the committed evidence.
- `tests/gameplay/test_rules.cpp` encoded the old mode-1 semantics for
  `FamAlcoholHalfDouble` and failed once the enum value was corrected to 2;
  expectations were updated to native mode 2 and re-run (11/11 pass).
- Baseline `python tools/gameplay/p16_agent52_literal_audit.py --json` had
  summary `files=7, ok=7, raw_literals=14, max_raw_literal=12017` while the
  test asserted 6 files. Running the pre-fix test file against the candidate
  tree gave `Ran 20 tests ... FAILED (failures=3)`: `7 != 6` in
  `test_cli_json_is_canonical_and_deterministic` and
  `test_repo_generated_gameplay_includes_pass`, plus `PASS files=6` not found
  in `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021
  violations=0` in `test_cli_subprocess_check_passes`. After updating to 7,
  all 20 tests pass.

### AFTER (all commands run from `C:/dgps4-a55/repo`)

- `python tools/gameplay/p87_fam_level_conformance.py` -> exit 0:
  `verified analysis/gameplay/p87_fam_level_conformance.json levels=5
  rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132
  change_vectors=84 sha256=9107e40a... bytes=121741`.
- `python tools/gameplay/p87_agent43_level_state_vectors.py` -> exit 0:
  `up to date: 261672 bytes sha256=543df830...`; `levels=5 rounds=111
  items=51 combos=30 overrides=89`; total vector entries: 720 (including
  `table_level=194`, `alcohol_max=123`, `single_lookup=147`,
  `combo_lookup=99`, `hud_snapshots=6`).
- `python tools/rev/p87_agent57_level_cost_native.py --check` -> exit 0:
  `OK ... byte-identical size=2641758 sha256=287511b7...`;
  `cooked_levels=5 cooked_rounds=111 total_top_level_vectors=1208
  reroll_sequences=4 reroll_sequence_steps=18 total_checks=1226`.
- `python tools/gameplay/p87_agent1_state_contract_verify.py --check
  --compiler C:/mingw64/bin/g++.exe` -> exit 0; JSON tail: `state_rows:
  5192`, `wiring_checks: 14`, `wiring_checks_failed: 0`, `wiring_failures:
  []`, `wiring_ok: true`; evidence sha256 `67e813b6...`. Wiring audit diff vs
  old evidence changed only the 5 stale pin hashes and
  `harness.compiler_version`.
- `python tools/rev/fix07_weight_scaling_enum_probe.py --check` -> exit 0:
  `ok=True type=EBCS_FamSkillWeightScaling None=0 FamAlcoholRatio=1
  FamAlcoholHalfDouble=2 record_bytes_sha256=6cff4058...
  native_fn_sha256=57f5a89c...`; check ok, file sha256 `9b07afa3...`.
- `python tools/gameplay/fix07_weight_scaling_vectors.py --check` -> exit 0:
  `levels=5 items=51 combos=30 None=72 FamAlcoholRatio=0
  FamAlcoholHalfDouble=9 affected=9 native_vectors=150/150 formula_vectors=30
  entries=81 sha256=e296f3e3...`.
- CMake configure/build (`cmake -S . -B ../work/fix07/cmake-build -G Ninja
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`)
  and `ctest -R
  "gameplay\.(loader|rules|p87_agent43_level_state_tests|fix07_weight_scaling_conformance|p16_agent32_fam_exe_conformance)"`
  -> exit 0, **5/5 tests passed** (0.24 s):
  - `gameplay.loader`: direct run `8/8 tests passed, 0 failed checks`
  - `gameplay.rules`: direct run `11/11 tests passed, 0 failed checks`
  - `gameplay.p87_agent43_level_state_tests`: direct run `checks=4075
    failures=0`, `p87 agent-43 level-state test PASSED`
  - `gameplay.p16_agent32_fam_exe_conformance`: `total=867 passed=867
    failed=0 groups=6` (includes 150 weight_scaling vectors)
  - `gameplay.fix07_weight_scaling_conformance`: `checks=1866 failures=0
    formula_vectors=30 entries=81 scale_vectors=486
    combo_effective_vectors=180 affected=9`, `PASS`.
- Original-vs-port level data comparison (agent-56
  `par04_agent56_level_data_diff.py` extracted from
  `origin/agent-56/help-par04` and run read-only against this repo) -> exit
  0: `ok=True levels=5 rounds=111 items=51 combos=30 random_pairs=3
  override_rounds=89 defaults=9 mismatches=0 levels_sha256=51dc316c...
  include_sha256=86d39866...`; JSON output saved at
  `work/fix07/after_par04_level_data_diff.json` (sha256
  `35f03394...`). The same field-for-field comparison inside
  `fix07_weight_scaling_vectors.py --check` also reports 0 mismatches.
- `python tools/gameplay/gen_p16_agent12_fam_levels.py` -> exit 0: `ok
  src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981
  sha256=86d398668d8e16f315eacfe1ced448d411098ba17f5668e3d37e4cd325cf3816`.
- `python tools/assets/compile_gameplay_data.py --check` -> exit 0: `check
  ok: 25 datasets, index, and fragment match expected bytes (index
  ce1c8587cbdf, fragment 75ca8457adcf)`.
- `python tools/gameplay/validate_extracted.py` -> exit 0: `checks passed:
  11778`, `OK: C:\dgps4-a55\repo\analysis\gameplay\extracted passed 11778
  checks`.
- `python tools/gameplay/p16_agent59_fam_data_audit.py` -> exit 0: `PASS
  raw_counts ...`, `PASS raw_vs_include_levels: ok`, `data audit: checks=22
  failures=0`, `alcohol_max: distinct=105 min=6 max=258 mult=1.5
  tie_diff_values=49 tie_diff_rounds=49`.
- `python tools/gameplay/build_r03_fixture.py --check` -> exit 0: fixture
  `bytes=177719 sha256=4cd65012c80698eb51eada545ae12979e9f8f73fa8baacf354e9d41d8955ee79`
  (all 8 asset groups + text tables listed; unchanged).
- `python tools/gameplay/p16_agent52_literal_audit.py --check` -> exit 0:
  `PASS files=7 raw_literals=14 max_raw_literal=12017 max_line=12021
  violations=0`.
- `python -m unittest tests.gameplay.test_p16_agent52_generated_data_literals`
  -> exit 0: `Ran 20 tests ... OK`.
- Baseline data provenance re-hashed unchanged: `levels.json`
  `51dc316c...`, raw cooked `game_levels.json` `d832d43a...`, dossier
  `fam_runtime_recovered.json` `cd39ced1...`, r03 fixture `4cd65012...`,
  `p16_agent32_fam_exe_vectors.json` `10c987b2...`.

### Known limits

- Console/PS4 execution was not tested here; results are host (Windows C++)
  and Python evidence only.
- `pytest` is not installed on this RDP; unittest was used for the Python
  test module.
- Regenerating `p87_agent57_level_cost_native.json` requires `capstone==5.0.7`
  (plus `pefile 2024.8.26`, `unicorn 2.1.4`, Python 3.12.10) to be
  byte-identical; capstone 5.0.9 changes only the recorded tool version but
  makes `--check` fail.

## Handoff / Next steps

- Branch `agent-55/fix07` contains all changes above plus this report; it
  never touches `main`, original game files, or historical reports/evidence.
- Integrator: merge/cherry-pick the branch into the candidate line; then run
  the same AFTER commands (optionally with the CI pins `capstone==5.0.7`,
  `pefile==2024.8.26`, `unicorn==2.1.4`, Python 3.12.10) to confirm
  byte-identical regenerated p87 artifacts and `ctest` 5/5.
- Follow-up candidates (not part of F3/F4/F5 scope): keep `capstone==5.0.7`
  in CI requirements to prevent tool-version drift failures; if the loader
  should accept a numeric enum alongside the string form, add a separate
  task rather than changing the original string contract silently.
