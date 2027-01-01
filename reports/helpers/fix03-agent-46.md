# fix03 — agent-46 helper: independent verification of reopened par03 scoring corrections (round 2)

Branch: `agent-46/help-fix03` (base `origin/main` @ `c51e2131`). No production code was modified by this helper; this branch adds only independent evidence and this report.

Candidates reviewed:

- Baseline: `fa616d3c` (`origin/agent-37/fix03` at round 1; failed reopened differential 186/197).
- Candidate A: `04653811` (`origin/agent-60/help-fix03` round 1; scoring correct, stale downstream pins).
- Candidate B: `ad053605` (`origin/agent-55/help-fix03`; scoring correct + 477 vectors + pins green).
- **Final owner head (round 2): `8a4bf1317a0d870c5e085b37bda5af19b97a8685`** (`origin/agent-37/fix03`; tree `d8ced507252c15d4bae663bb6f95cab4bddfc76e`; parent `f8a5d236`, the adopted agent-60 corrected candidate on top of `fa616d3c`; adds refreshed 476-vector pins/tests, C++ M5/M6 probe, archived 197-case probe, rewritten `reports/tasks/fix03.md`).

Original executable (never committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

Tools: Python 3.12.10, capstone 5.0.7, unicorn 2.1.4, pefile 2024.8.26, g++ 14.2.0 (MinGW-w64), CMake 3.31.6, Ninja 1.13.2.

## Summary

**Round 2 (final owner head `8a4bf131`) is independently VERIFIED on this RDP and meets the reopened acceptance.** On a clean detached worktree of `8a4bf131` I reran the adapted 197-case exe differential with the real CRT `_finite` IAT hook: **197/197 MATCH, 0 MISMATCH** (all 197 result entries are identical, entry for entry, to owner's archived `reports/evidence/fix03/par03_agent43_results_fix03b.json`; my round-1 baseline `fa616d3c` remains 186 MATCH / 11 MISMATCH). Owner 201-case probe: **200 MATCH / 0 MISMATCH / 1 MODEL_ONLY** (`get_difficulty demo_build_model_only`, unreachable shipping demo branch), JSON identical to committed `fix03_probe_results.json`. Supplementary M5/M6 exe probe: **6/6 MATCH**. `p07_validate.py --exe`: **OVERALL PASS** (476/476 vectors, dossier 30/30, constants 111/111, exe 88/88 + data 14/14; output sha256 `a706cc53...` equals the owner report's claimed sha). C++: `ctest` tests/gameplay **22/22 PASS** (`dg_scoring_recovered_tests` 476/476 + 19/19 Overkill, `dg_scoring_tests` 17/17, facade 8/8, conformance harness 476/476 + extra 72/72); scoring_ui executables green (11/11, 2/2 with 96/476 slice, crosscheck 121/121, agent29 10/10); static audit 366/366; cleanroom/signed/result-UI unittests 45 tests OK (1 skipped), agent10 11 OK. Every file sha256 claimed in `reports/tasks/fix03.md` for the reviewed files matched my recomputation.

Round 1 (kept for the exe-anchor audit and candidate comparison): the reopened fixes are real and match the shipping exe bytes — `0x144e07f57` calls IAT `0x1468f2910` `api-ms-win-crt-math-l1-1-0.dll!_finite` (all non-finite / negative multipliers fall back to `1.0f` at `0x146926338`), `0x144e128c6 41b801000000 mov r8d,1` sets `COIN_ZERO` value 1, and `0x144deceb6 807e4800 cmp byte ptr [rsi+0x48],0` masks `is_special` to its low byte. Candidate B `ad053605` separately passed everything with 477 vectors; the owner head carries the equivalent corrected logic from `f8a5d236`.

## Findings

### Round 2: independent verification of `8a4bf131` (evidence `reports/evidence/fix03/agent-46/owner_8a4bf131_verify_a46.json`)

- **Adapted 197-case differential** (own probe `run/probe_a46.py` sha256 `ad5697163d40fea2f1cacf34463fa1ed4b498ed6e63e783db3f387c1e5a4a0d3`, `par03_emu43.py` sha256 `355d95e0217a253d32a3b4c8f49bb0e22f80f0295032e0180ed2d5754744d794`, exe sha256 `9c657b78...`):
  - `8a4bf131`: **197/197 MATCH**, 0 MISMATCH (`res_owner_a46.json` sha256 `a64dec540bebdc5e0e1e5b4627e41cc0ce46d2952baefa910f5d279ca70f0751`); groups: static 4, effective_total_xp 19, thunk 5, get_difficulty 8, calc_level_for_xp 26, get_cumulative_xp_table 6, get_difficulty_preview 6, apply_level_row 11, add_battle_xp 19, apply_coin_gained_multiplier 16, get_excess_alcohol 6, is_fam_overkill 9, calc_victory_coin_reward 18, add_coin_helper 19, set_coin_wrapper 4, calc_drink_deck_bonus 21.
  - Entry-by-entry comparison against owner's committed `par03_agent43_results_fix03b.json` (sha256 `3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e`): `results` arrays equal at all 197 indices, `summary`, `groups`, `return_value_mismatches` (5 no-op early-out RAX conventions) and `exe_sha256` equal.
  - Baseline `fa616d3c` on the same harness (round 1): 186 MATCH / 11 MISMATCH (`probe_runs_a46.json`).
  - Reproducibility note: the owner-archived `reports/evidence/fix03/par03_probe43_fix03b.py` hardcodes `CAND = Path(r"C:\dgps4-a37\repo")` (owner RDP path), so it cannot be run unmodified on another RDP; I ran the env-indirected copy `probe_a46.py` (197 cases unchanged).
- **Owner 201-case probe** (`fix03_probe.py --candidate <owner worktree>`): 201 total = **200 MATCH / 0 MISMATCH / 1 MODEL_ONLY_PARAM** `get_difficulty demo_build_model_only`; output object is identical to committed `reports/evidence/fix03/fix03_probe_results.json` (sha256 `f3228698...`).
- **M5/M6 supplementary probe** (`extra_m5_m6.py` run against the owner worktree): **6/6 MATCH** (deck `is_special` 257/512/-1/65537 and add_coin flag/gain-false `COIN_ZERO` value 1); LF-normalized output identical to committed `extra_m5_m6_results.json` (sha256 `1b5207ea...`).
- **C++ probes**: `cpp_probe_fix03.cpp` rebuilt against owner `libdg_scoring.a` + `libdg_gameplay_data.a`; output equals committed `cpp_probe_fix03_output.txt` after LF normalization (sha256 `3d9de655a5e7a7d8c99f3aaf8a4b64cbb7ebd4cc88dc4f3f600dbdcfdcde01ec`). Key lines: `M1_inf_37=37 M1_inf_0=0 M1_inf_neg5=0 M1_nan_37=37 M1_neginf_37=37 M1_negzero_37=0`, `M3_posinf_hard total=47 eff=47 level=2`, M5 lines all `COIN_ZERO {"value":1}`, `M6_deck_raw0/1/256/257/512/-1/65537` -> special 0/1/0/1/0/1/1, bonus 30/35/30/35/30/35/35 (evidence `cpp_probe_owner_a46_output.txt`).
- **Direct model checks** (`model_direct_checks_a46.txt`): `_f32_keep_nonneg_or_one` is gone; `XPMultiplier` `inf/nan/-inf` totals (37, 0, -5, 999) -> `37/0/0/999` each; `-0.0` -> 0; `-1.0` -> 37; `1.5` on 39 -> 58; `add_coin` coin 10 delta -10 and `set_coin` 50 -> 0 emit `COIN_ZERO {fname_va: 5495835608, value: 1}`; `is_special` 0/1/256/257/512/-1/65537 -> special 0/1/0/1/0/1/1. Vectors `H3_U03_029..034` = `37/0/0/37/37/0` (posinf 37/0/neg5, nan 37, neginf 37, negzero 0), `H10_U14_003/004/011` carry `COIN_ZERO` value 1, `H8_U09_014_deck_special_raw_256_lowbyte0` = bonus 30/special 0, `H8_U09_015_deck_special_raw_257_lowbyte1` = bonus 35/special 1; 476 vectors total.
- **Validator and audits**: `p07_validate.py --exe` -> `[data] hashes 5/5 PASS`, `[vectors] 476/476 PASS units=30`, `[dossier] items 30/30 ... referenced_vectors=476 PASS`, `[constants] 111/111 PASS`, `[exe] ... 88/88 + data_checks 14/14 PASS`, `OVERALL PASS` (evidence `p07_validate_exe_owner_a46.txt`, sha256 `a706cc53...`); `gen_scoring_recovered_data.py --check` ok (`scoring_recovered_data.inc` `0d4a4b27...`); `p16_agent5_scoring_conformance.py --audit-corpus` PASS (476 vectors, 61 runners, 30 units, canonical 194301 B sha `20fbaaa6...`, model sha `6cd56642...`); conformance harness `p07_476` 476/476 and `extra` 72/72 PASS; `p16_agent4_static_audit.py` total 366 checks, 0 failed.
- **C++ builds/tests** (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, `tests/gameplay` build): `ctest` **22/22 PASS**; `dg_scoring_recovered_tests.exe` 476/476 + 19/19 Overkill; `dg_scoring_tests` 17/17; `dg_p16_agent47_scoring_facade_tests` 8/8. `tests/scoring_ui` standalone build of the four test targets: `dg_scoring_ui_tests` 11/11, `dg_scoring_ui_recovered_tests` 2/2 (`96/476` result-UI slice, deck=15), `dg_scoring_ui_p16_agent7_crosscheck` 2/2 (`121/121` handled vectors matched), `dg_scoring_ui_p16_agent29_tests` 10/10 (evidence `ctest_gameplay_owner_a46.txt`, `scoring_ui_owner_a46.txt`).
- **Python unittests**: `tests.gameplay.test_p16_agent45_signed_number`, `test_p16_agent4_result_ui_audit`, `test_p16_agent57_cleanroom_audit` -> 45 tests OK (1 skipped); `test_p16_agent10_lp_start_probe` 11 OK. `test_p16_agent52_generated_data_literals` has 3 failures (`7 != 6` files) that reproduce identically on baseline `fa616d3c` and involve no fix03 file (pre-existing; owned by fix07 `86b62eb6`).
- **Report pin audit**: file sha256 values in `reports/tasks/fix03.md` recomputed on the `8a4bf131` worktree all match, including `p07_scoring_model.py` `6cd56642...`, `scoring_recovered.cpp` `154c0faa...`, `p07_vectors.py` `c43ea11a...`, `scoring_vectors.json` `fca68267...` (288,776 B), `scoring_recovered.json` `ec10a456...` (92,084 B), `p16_agent5_extra_vectors.json` `52181bb5...`, `p16_agent4_result_ui_vectors.json` `8b633cc9...`, `p16_agent57_cleanroom_inventory.json` `c2499be8...`, `emu_lib.py` `d5f6eebb...`, `fix03_probe.py` `dd85bd5d...`, `par03_agent43_results_fix03b.json` `3c13b38c...`, `extra_m5_m6_results.json` `1b5207ea...`, `cpp_probe_fix03_output.txt` `3d9de655...`.
- **Differences vs candidate B `ad053605`** (reviewed and non-blocking): (1) owner carries 476 vectors vs agent-55's 477 — the extra agent-55 vector was a single-component `is_special=-1` case; owner's `H8_U09_014/015` cover raw 256/257 (M6 requirement met) and `-1` low byte `0xFF` is covered by the 6/6 `extra_m5_m6` exe probe. (2) `p07_validate.py` constants are 111/111 vs agent-55's 120/120 because agent-55 added 9 extra constant checks not present on the owner branch; the same behaviours are covered by `H3_U03_029..034`, `H10_U14_003/004/011`, `H8_U09_014/015` and the probes. (3) `scoring_recovered.cpp` `effective_total_xp` is equivalent in behaviour (direct model/C++ probe results identical; `ad053605` version clamps `prod >= INT_MAX`/non-finite to `kIntMax`, owner version uses `f32_finite_nonneg_or_one` + floor/clamp).
- **Scope caveat**: full top-level 198-test `ctest` was not rerun on this RDP; the complete scoring slice (`tests/gameplay` 22/22 + all 4 `scoring_ui` executables + Python audits/probes) was independently rerun and is green. Standalone `tests/scoring_ui` "all targets" build fails in an unrelated `dg_ui_dep` test (`src/ui/tests/test_ui_real_renderer.cpp`, `'dg' has not been declared`), pre-existing and outside fix03; building the four scoring_ui targets directly succeeds.

### Exe anchors (round 1; `reports/evidence/fix03/agent-46/verify_exe_a46.py`, output `exe_anchors_a46.txt`)

- `0x144e07f0f..0x144e07f97` (`effective_total_xp`):
  - `0x144e07f17 0fb6da movzx ebx, dl` / `0x144e07f44 8b9f50020000 mov ebx,[rdi+0x250]` / `test ebx,ebx` / `0x144e07f54 0f48de cmovs ebx,esi` (negative total clamps to 0).
  - `0x144e07f57 ff15b3a9ae01 call qword ptr [rip+0x1aea9b3]`; target slot = `0x144e07f57+6+0x1aea9b3 = 0x1468f2910`; PE import entry for `0x1468f2910` is `api-ms-win-crt-math-l1-1-0.dll!_finite` (real CRT `int _finite(double)`).
  - `test eax,eax; je 0x144e07f69` -> fallback `0x144e07f69 f30f1035c7e3b101 movss xmm6,[0x146926338]`, bytes at `0x146926338` are `0000803f` = `1.0f`. Thus `+inf`, `-inf`, NaN all become `1.0f`; the old "+inf kept -> INT_MAX" claim was a harness artifact from patching the call site.
  - Finite path: `xorps xmm0,xmm0; comiss xmm6,xmm0; jae 0x144e07f71` keeps finite `m >= 0` (including `-0.0`), negative finite falls back to `1.0f`.
  - Product path: `roundpd xmm3,xmm2,1` (floor), `minsd` with `2147483647.0`, `maxsd` with `0.0`, `cvttsd2si`. Hence `37 * (+inf -> 1.0f) = 37`, `0 * ... = 0`, `-5` clamped to `0`.
- M5 `AddCoinHelper` `0x144e12820`: `0x144e128c6 41b801000000 mov r8d, 1` before `call 0x144dd9de0` with FName at `0x14793cbd8` (`COIN_ZERO`); `0x14793cbf0` is `COIN_EARNED`. SetCoin wrapper `0x144e12810: 41b001 mov r8b,1; jmp 0x144e12820`. The event payload value is `1`, not `0`.
- M6 `CalcDrinkDeckBonus`: `0x144deceb6 807e4800 cmp byte ptr [rsi+0x48], 0` (only low byte of `is_special` at component `+0x48`).

### Differential (round 1: baseline and candidates, my own from-scratch run)

- `reports/evidence/fix03/agent-46/probe_runs_a46.json` records runs, hashes, groups and non-MATCH entries.
- Adapted agent-43 probe: `probe_a46.py` sha256 `ad569716...` (path/env indirection only; `par03_emu43.py` sha256 `355d95e0...`, 197 cases unchanged).
- Baseline `fa616d3c`: **186 MATCH / 11 MISMATCH** (`res_base_a46.json` sha256 `0784ddf9...`): 3 `effective_total_xp` +inf (`37/0/0` expected vs model `INT_MAX`), 1 `get_difficulty_preview` posinf, 1 `add_battle_xp` posinf, 3 `add_coin_helper` COIN_ZERO payload, 2 `set_coin_wrapper` COIN_ZERO payload, 1 `calc_drink_deck_bonus` `is_special=256`.
- Candidate A `04653811`: **197/197 MATCH**, 0 MISMATCH (`res_cand60_a46.json` sha256 `4d9515aa...`).
- Candidate B `ad053605`: **197/197 MATCH**, 0 MISMATCH (`res_cand55_a46.json` sha256 `75cddfc7...`); emulated exe outputs identical to candidate A.
- Owner probe `fix03_probe.py` on `ad053605`: 201 total = 200 MATCH / 0 MISMATCH / 1 `MODEL_ONLY_PARAM` (`demo_build_model_only`; shipped `ShippingDemoFlag` at `0x144480680` is constant `xor al,al; ret`, so the demo branch is unreachable). Output matches committed `reports/evidence/fix03/fix03_probe_results.json` semantically (`owner_probe_cand55_a46.json`).
- Probe caveat, identical on all runs: `return_value_mismatches` lists 5 `add_coin_helper` no-op early-return cases (`old0_neg5_noop`, `old0_to_neg10_noop_return`, `old0_to_intmin_noop_return`, `old0_cap100_to_neg5_noop_return`, `old0_neg_cap100_to_5_noop_return`) where only the early-out `rax` register convention differs and is tracked separately from state/event MISMATCH status.

### Extra-vector expectations in `p16_agent5_extra_vectors.json`

- Owner head `8a4bf131` carries the same extra-vector updates as candidates A/B vs `fa616d3c`: 15/72 vectors changed.
- Independent exe replay of the changed inputs (`A5_X65`, `A5_X66`, `A5_X70`) through `Emu43` + `apply_level_row` / `add_battle_xp` reproduces the updated expectations:
  - `A5_X65`: fields `alcohol_max=99, lp=-2, max_lp=-2, trick_count=5, hand_limit=0, soul_capacity=11, soul_variety=12, flag=1, cached=99`; broadcasts `0xb0 {1}`, `0xa0 {0,99}`.
  - `A5_X66`: `alcohol_max=0, lp=1, max_lp=1, trick_count=0, hand_limit=4, soul_capacity=1, soul_variety=2, flag=1, cached=0`; only `0xb0 {1}`.
  - `A5_X70`: `total_xp=23, level=2, alcohol_max=16, cached=16`; broadcasts `0x158 34`, `0xa0 {0,16}`, `0x148 {1,2}` (events match updated `effective_xp_changed 34`, `cached_alcohol_changed [0,16]`, `level_changed [1,2]`).
- The other changes are 12 vectors gaining the M2/M3 state keys `alcohol_max_base`, `cached_alcohol`, `cached_alcohol_flag`, and `A5_X49/X51/X53` `COIN_ZERO` value `0 -> 1` (exe M5). Baseline conformance fails exactly these 15/72 (`H10=10, H3=3, H5=2`); owner head and candidates A/B pass 72/72.

### Downstream state of candidate B `ad053605` (round 1, superseded by `8a4bf131`)

- C++ scoring: `dg_scoring_recovered_tests` 477/477 + Overkill 19/19; `dg_scoring_tests` 17/17; `dg_p16_agent47_scoring_facade_tests` 8/8; CTest `-R scoring` 4/4.
- Python conformance audit: 477 vectors, 61 runners, 30 units, canonical bytes 194505, canonical sha256 `b462f817...`, model sha256 `d7c2dfaa...` PASS; extra vectors 72/72.
- Pins updated consistently: `scoring_vectors.json` sha256 `bf73d2c8...` (289,056 B), `scoring_recovered.json` sha256 `5dbccc20...` (92,886 B), result-UI oracle/vectors (`e92fbc6e...`), cleanroom inventory (5dbccc20..., 92886), and dossier count 414 -> 477 in tests/static audit/tool pins. I verified the pinned hashes equal actual file hashes.
- Full CTest on candidate B: **22/22 PASS** (tests/gameplay build, `ctest --output-on-failure`). Candidate A `04653811`: 21/22, fails `gameplay.p16_agent45_signed_number` (`AssertionError: 476 != 414`) and leaves result-UI/cleanroom pins stale.
- `p07_validate.py --exe` on `ad053605`: `[data] hashes 5/5`, `[vectors] 477/477`, dossier 30/30, `[constants] 120/120`, `[exe] 88/88 + 14/14`, **OVERALL PASS**.

## Changes

- Updated `reports/helpers/fix03-agent-46.md` (this report) with round-2 verification of owner head `8a4bf131`.
- Added round-2 evidence under `reports/evidence/fix03/agent-46/`: `owner_8a4bf131_verify_a46.json` (sha256 `9552c39f...`), `p07_validate_exe_owner_a46.txt` (`a706cc53...`), `cpp_probe_owner_a46_output.txt` (`3d9de655...`), `extra_m5_m6_owner_a46.json` (`1b5207ea...`), `ctest_gameplay_owner_a46.txt` (`486275ee...`), `scoring_ui_owner_a46.txt` (`d5d8057a...`), `model_direct_checks_a46.txt` (`89c6b6be...`).
- Round-1 evidence retained: `verify_exe_a46.py`, `exe_anchors_a46.txt`, `probe_runs_a46.json`.
- No source, vector, or test file was edited by agent-46; all findings were verified on detached worktrees (`fa616d3c`, `04653811`, `ad053605`, `8a4bf131`) outside `repo/`.

## Verification

Round 2 (run on detached worktree `C:\dgps4-a46\work\a46_fix03\owner` at `8a4bf131`, tree `d8ced507`; work dir `C:\dgps4-a46\work\a46_fix03`):

```powershell
$env:A46_CAND='C:\dgps4-a46\work\a46_fix03\owner'
$env:A46_OUT='C:\dgps4-a46\work\a46_fix03\run\res_owner_a46.json'
$env:A46_LABEL='8a4bf131 owner'
python C:\dgps4-a46\work\a46_fix03\run\probe_a46.py
# SUMMARY {'MATCH': 197} total 197 ; --- non-MATCH --- (empty)
python -X utf8 tools\gameplay\p07_validate.py --exe
# [data] 5/5 PASS; [vectors] 476/476 PASS units=30; [dossier] 30/30 PASS;
# [constants] 111/111 PASS; [exe] 88/88 + data_checks 14/14 PASS; OVERALL PASS
python reports\evidence\fix03\fix03_probe.py --candidate . --out C:\dgps4-a46\work\a46_fix03\run\owner_probe_owner_a46.json
# {"total": 201, "match": 200, "mismatch": 0, "other": 1} MODEL_ONLY get_difficulty demo_build_model_only
# (adapted copy of extra_m5_m6.py / par03_probe43_fix03b.py with CAND redirected to owner worktree)
python extra_m5_m6.py    # 6/6 MATCH, LF-normalized output == committed extra_m5_m6_results.json
cmake -S owner\tests\gameplay -B build_owner -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build_owner
ctest --test-dir build_owner --output-on-failure -j 8      # 100% tests passed, 0 failed out of 22
.\build_owner\dg_scoring_recovered_tests.exe               # 476/476 matched; Overkill 19/19 passed
.\build_owner\dg_scoring_tests.exe                         # 17/17
.\build_owner\dg_p16_agent47_scoring_facade_tests.exe      # 8/8
g++ -std=c++20 -O2 -I owner\src owner\reports\evidence\fix03\cpp_probe_fix03.cpp -o build_owner\cpp_probe_fix03.exe build_owner\dg_gameplay_build\libdg_scoring.a build_owner\dg_gameplay_build\libdg_gameplay_data.a
.\build_owner\cpp_probe_fix03.exe                          # LF-normalized == committed (3d9de655...)
cmake -S owner\tests\scoring_ui -B build_scoring_ui_owner -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build_scoring_ui_owner --target dg_scoring_ui_tests dg_scoring_ui_recovered_tests dg_scoring_ui_p16_agent7_crosscheck dg_scoring_ui_p16_agent29_tests
# 11/11; 2/2 (96/476 slice); 2/2 (121/121 crosscheck); 10/10
python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --harness ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
# [compare:p07_476] 476/476 PASS; [compare:extra] 72/72 PASS; [result] PASS
python -X utf8 tools\gameplay\p16_agent4_static_audit.py  # total: 366 checks, 0 failed
python -X utf8 tools\gameplay\gen_scoring_recovered_data.py --check
python -m unittest tests.gameplay.test_p16_agent45_signed_number tests.gameplay.test_p16_agent4_result_ui_audit tests.gameplay.test_p16_agent57_cleanroom_audit  # Ran 45 tests OK (skipped=1)
python -m unittest tests.gameplay.test_p16_agent10_lp_start_probe   # 11 OK
python -m unittest tests.gameplay.test_p16_agent52_generated_data_literals  # 3 pre-existing failures (same on fa616d3c)
```

Round 1 commands (candidates on detached worktrees under `C:\dgps4-a46\work\a46_fix03`):

```powershell
python C:\dgps4-a46\work\a46_fix03\verify_exe_a46.py
$env:A46_CAND='...\base';  $env:A46_OUT='run\res_base_a46.json';   $env:A46_LABEL='fa616d3c'; python run\probe_a46.py
$env:A46_CAND='...\cand60';$env:A46_OUT='run\res_cand60_a46.json'; $env:A46_LABEL='04653811'; python run\probe_a46.py
$env:A46_CAND='...\cand55';$env:A46_OUT='run\res_cand55_a46.json'; $env:A46_LABEL='ad053605'; python run\probe_a46.py
python reports\evidence\fix03\fix03_probe.py --candidate ...\cand55 --out ...\run\owner_probe_cand55_a46.json
cmake -S cand55\tests\gameplay -B build_cand55 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build build_cand55
ctest --test-dir build_cand55 --output-on-failure
cd cand55; python -X utf8 tools\gameplay\p07_validate.py --exe
python tools\gameplay\p16_agent5_scoring_conformance.py
python -m unittest tests.gameplay.test_p16_agent45_signed_number tests.gameplay.test_p16_agent4_result_ui_audit tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p16_agent10_lp_start_probe
```

Observed results are listed under Findings/Summary; exact per-run JSON (groups, mismatches, hashes) is in `reports/evidence/fix03/agent-46/owner_8a4bf131_verify_a46.json` and `probe_runs_a46.json`.

## Handoff / Next steps

1. **Owner agent-37 / integrator:** head `8a4bf131` (tree `d8ced507`) is independently verified by this helper — 197/197 adapted differential (identical to archived evidence), 200/0/1 owner probe, 6/6 M5/M6 extra probe, `p07_validate --exe` OVERALL PASS, tests/gameplay 22/22, all four scoring_ui test exes green, Python audits/unittests green. Reopened acceptance is met; finalize `fleet-board.py done fix03 --agent 37`.
2. Non-blocking follow-ups (do not block fix03): (a) replace hardcoded `CAND = Path(r"C:\dgps4-a37\repo")` in `reports/evidence/fix03/par03_probe43_fix03b.py` with a path relative to the repo/worktree or env var so the archived probe is rerunnable on any RDP; (b) optionally add a standalone low-byte `0xFF` (`is_special=-1`) vector if parity with agent-55's 477-vector corpus is wanted (currently covered by `extra_m5_m6.py` 6/6 MATCH); (c) the 3 `test_p16_agent52_generated_data_literals` failures are pre-existing on `fa616d3c` and resolved by fix07 `86b62eb6`, not fix03 scope; (d) full top-level 198-test ctest remains for CI/integrator confirmation (scoring slice independently rerun here).
3. Residual caveats to keep documented: `fix03_probe` `demo_build_model_only` is model-only (shipping `ShippingDemoFlag` constant false), and the 5 no-op early-return `rax` convention discrepancies in the probe's `return_value_mismatches` list remain unchanged by these fixes. PS4 console execution of the scoring core remains PENDING (host verification only).
