# fix03 - Fix scoring core exe-emulation mismatches (reopened: real `_finite` gate, M5 `COIN_ZERO=1`, M6 `is_special & 0xFF`)

## Summary

Complete fix for the reopened `fix03` task (P02-C corrected by the par03 audit):
the recovered scoring core now matches the original shipping executable
(`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, image base `0x140000000`) on every adapted differential case.

* The first fix03 delivery (`fa616d3c`) fixed M1-M4 but introduced a wrong `+inf`
  XPMultiplier regression because the old P02-C emulator harness patched the
  `0x144E07F57` call site instead of executing CRT `_finite`. The par03 audit
  (agent-60/agent-43) exposed this: real `fa616d3c` was **186 MATCH / 11 MISMATCH**
  out of 197 adapted cases (helper agent-60 and agent-13/55/57/46/38/28
  independently reproduced 186/11).
* Owner agent-37 adopted the corrected helper candidate from
  `origin/agent-60/help-fix03` (tree `3ac74434`, head `04653811`, cherry-picked as
  `f8a5d236`), then refreshed all remaining 476-vector test/tool pins and added
  C++ M5/M6 probe coverage and archived the adapted 197-case probe.

| Run | Cases | MATCH | MISMATCH | Other |
| --- | ---: | ---: | ---: | --- |
| P02-C baseline (unmodified `a520f1f1`, agent-17 129-case harness) | 129 | 105 | 23 | 1 MODEL_ONLY_PARAM |
| First fix03 (`fa616d3c`, agent-43 adapted 197-case probe) | 197 | 186 | 11 | 0 |
| **This delivery (adapted 197-case probe, real `_finite` IAT hook)** | **197** | **197** | **0** | **0** |
| This delivery extended owner probe (`fix03_probe_results.json`) | 201 | 200 | **0** | 1 MODEL_ONLY_PARAM |

The single non-MATCH in the 201-case owner probe is the pre-existing
`get_difficulty demo_build_model_only` model-only demonstration: in the shipped
exe `ShippingDemoFlag` (`0x144480680`) is the constant `xor al,al; ret`, so the
demo branch is unreachable; the port exposes `demo_build` as an offline model
parameter only. No MISMATCH remains.

`p07_validate.py --exe` PASSES (476/476 vectors, dossier 30/30, constants
111/111, exe fingerprints 88/88, data checks 14/14). C++ conformance passes
476/476 + Overkill 19/19, facade 8/8, legacy scoring 17/17, result-UI 96/476
slice matched, and full `ctest --test-dir build-fix03` passes **198/198**.
Console/PS4 hardware execution of the scoring core is **PENDING** (host-testable
core only; no PS4 run claimed).

## Findings

### Reopened par03 corrections (exe anchors independently verified)

* **M1/P02-C correction - `GetEffectiveTotalXP` `0x144e07f00` (thunk `0x144e0ad70`)**
  * `0x144e07f57` bytes `ff 15 b3 a9 ae 01` = `call qword ptr [rip+0x1aea9b3]`
    -> IAT slot `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`.
  * `0x144e07f5d` `test eax,eax; je 0x144e07f69`: `_finite(+inf/-inf/NaN) == 0`
    takes the `1.0f` fallback loaded from `0x146926338` (`00 00 80 3f`).
  * `0x144e07f61` `xorps xmm0,xmm0; comiss xmm6,xmm0; jae 0x144e07f71` keeps
    finite values `>= 0.0` (including `-0.0`); negative finite values also fall
    back to `1.0f`. The earlier P02-C claim that `+inf` is kept and saturates
    `INT_MAX` was a **harness false positive** caused by overwriting
    `0x144E07F57` with `mov eax,2; nop` in `reports/evidence/fix03/emu_lib.py`.
  * Restored `_f32_finite_nonneg_or_one` in `tools/gameplay/p07_scoring_model.py`
    and `f32_finite_nonneg_or_one` in `src/gameplay/scoring_recovered.cpp`;
    `H3_U03_029..031` expectations are `37/0/0`; NaN/-inf/-0.0 vectors
    `H3_U03_032..034` derive `37/37/0`; `M1_inf_37/0/neg5` in the C++ probe are
    `37/0/0` and `M3_posinf_hard` is `total=47 eff=47 level=2`.
  * `reports/evidence/fix03/emu_lib.py` now leaves the call site untouched and
    hooks the real IAT slot `0x1468F2910` with a `ret` stub (`0x61000000`) that
    reads XMM0 low double and returns `math.isfinite(d)`; `fix03_probe.py`
    carries corrected `+inf/NaN/-inf/-0.0` notes and cases.
* **M5 - `COIN_ZERO` payload value = 1**
  * `0x144e128c6` bytes `41 b8 01 00 00 00` = `mov r8d,1` before the
    `AddSaveStat(FName 0x14793cbd8)` call; `SetCoin` wrapper `0x144e12810`
    sets `mov r8b,1`.
  * Updated Python model + `src/gameplay/scoring_recovered.cpp` to emit
    `{"fname_va": 0x14793CBD8, "value": 1}`; vectors `H10_U14_003`,
    `H10_U14_004`, `H10_U14_011` now expect value `1`, and the repaired
    `p16_agent5_extra_vectors.json` `A5_X49/X51/X53` entries match.
  * Supplementary exe-emulation `extra_m5_m6.py` confirms flag-set and
    gain-false helper paths (`6/6 MATCH`).
* **M6 - `is_special` low-byte gate (`& 0xFF`)**
  * `0x144deceb6` bytes `80 7e 48 00 74 03` = `cmp byte ptr [rsi+0x48],0`,
    so only the low 8 bits of `is_special` count (`256/512/0x10000 -> 0`,
    `257/-1/65537 -> 1`).
  * Updated Python model, C++ runtime, result-UI oracle and C++ result-UI test
    harness; added vectors `H8_U09_014_deck_special_raw_256_lowbyte0`
    (`bonus=30, special_count=0`) and
    `H8_U09_015_deck_special_raw_257_lowbyte1` (`bonus=35, special_count=1`).

### Baseline 11 MISMATCH cases on `fa616d3c` -> fixed

| Group / case | Exe emulated (real `_finite`) | `fa616d3c` port | This delivery |
| --- | --- | --- | --- |
| `effective_total_xp` `hard_posinf_37` / `_0` / `_neg5` | `37` / `0` / `0` | `2147483647` x3 | `37` / `0` / `0` MATCH |
| `get_difficulty_preview` `posinf_mult` | `[2,20,37,50,16,0,0,3,1,0,0,1]` | INT_MAX level/eff etc. | exact MATCH |
| `add_battle_xp` `posinf_mult_hard_broadcast_sequence` | total 47, level 2, eff 47 | level 20, eff INT_MAX | total 47, level 2, eff 47 MATCH |
| `add_coin_helper` 3 zero cases (`old100_to_0`, `old100_neg10_to_0`, `old50_neg_cap_to_0`) | `COIN_ZERO` value `1` | value `0` | value `1` MATCH |
| `set_coin_wrapper` `set_0_from_300`, `set_neg5_clamp0` | `COIN_ZERO` value `1` | value `0` | value `1` MATCH |
| `calc_drink_deck_bonus` `special_raw_256_byte0` | `[30,0,1,30]` | `[30,1,1,35]` | `[30,0,1,30]` MATCH |

### Initial fix03 M1-M4 root causes (retained from `fa616d3c`)

* **M1 - `GetEffectiveTotalXP` `0x144e07f00`**: difficulty uint8 low byte
  (`0x144e07f17` `movzx ebx, dl`), `HardModifiers.XPMultiplier` at `f32[rule+0x84]`,
  finite `>=0` gate -> double product -> floor/clamp/truncate (`roundpd`,
  `minsd 2147483647.0`, `maxsd 0.0`, `cvttsd2si`). Corrected semantics now use
  the real `_finite` gate above.
* **M2 - `ApplyLevelRow` `0x144e05e50` / `CalcCachedAlcohol` `0x144e07e80`**:
  exact side-effect order recovered (`alcohol_max` change + `+0x41a` flag
  one-shot broadcast `+0xb0`; `+0x1ec == 0` cached-alcohol recompute and
  `+0xa0` `{old,new}` broadcast; LP/max LP/trick/hand/soul stores; second
  `+0x41a` check; cap clamp `rule+0xf8`, progress terms `+0x2b0/+0x248`).
  Added `calc_cached_alcohol` runner/vectors and `PlayerState` fields
  `cached_alcohol_flag`, `cached_alcohol`, `alcohol_max_base`.
* **M3 - `AddBattleXP` `0x144e05570`**: event order `+0x158` effective XP ->
  `ApplyLevelRow` (`+0xb0`, `+0xa0`) -> LP `+0xc0` -> level `+0x148` ->
  trailing `+0xb0` only if flag still 0; early path `amount<=0 || DataTable==null`
  emits `+0xb0` only when saved run-alcohol != 0 and flag was 0.
* **M4 - uint8 difficulty masking** in `GetCumulativeXPTable 0x144e0a7b0`,
  `CalcLevelForXP 0x144e07fb0`, `GetEffectiveTotalXP 0x144e07f00`,
  `GetDifficultyPreview 0x144e0abb0`; `GetDifficulty 0x144e0aad0` returns
  `byte[+0x254]`. `0x101/0x201/0x301` are Hard, `0x100/0x1ff` Normal.

### Downstream stale pins refreshed for 476 vectors and fixed oracle

* `tools/gameplay/p16_agent5_scoring_conformance.py`: pins updated to 476
  vectors / 61 runners / canonical bytes 194301 / sha256
  `20fbaaa6d9215702d7150c9e5d1d5e0ddfd13c3acf925c7cb0b1c0e94c0033ec`, label
  `p07_476`; `--audit-corpus` PASS.
* `tools/gameplay/p16_agent4_result_ui_oracle.py`: `calc_drink_deck_bonus`
  masks `is_special & 0xFF`; regenerated
  `analysis/gameplay/p16_agent4_result_ui_vectors.json`; crosscheck 109/109
  overlapping p07 vectors exact (0 diffs/known/unexpected).
* `tools/gameplay/p16_agent4_static_audit.py`, `test_p16_agent4_result_ui_audit.py`,
  `test_p16_agent45_signed_number.py`, `tests/scoring_ui/test_p16_agent48_result_composition.cpp`
  (`& 0xFF`, deck 13->15, handled 94->96, out-of-scope 320->380, `/476`):
  updated counts/hashes; 366 static checks PASS.
* `src/gameplay/scoring_recovered.h`, `scoring_vector_runner.{h,cpp}`,
  `tests/gameplay/CMakeLists.txt`, `test_scoring_recovered_vectors.cpp`:
  comments updated 414/474 -> 476.
* `analysis/gameplay/p16_agent57_cleanroom_inventory.json` +
  `docs/gameplay/p16_agent57_cleanroom_audit.md`: refreshed
  `scoring_recovered.json` pin (`ec10a456...`, 92,084 B) and inventory sha;
  cleanroom audit test passes (1 pre-existing target-drift skip).

## Changes

* `tools/gameplay/p07_scoring_model.py`: restored `_f32_finite_nonneg_or_one`
  and removed `_f32_keep_nonneg_or_one`; `COIN_ZERO` value `1`; `is_special & 0xFF`.
* `src/gameplay/scoring_recovered.cpp`: `f32_finite_nonneg_or_one` in
  `effective_total_xp`; `COIN_ZERO` value `1` (`0x144e128c6`); `is_special & 0xFF`
  (`0x144deceb6`); comments cite real exe VAs/IAT.
* `tools/gameplay/p07_vectors.py` + `analysis/gameplay/scoring_vectors.json`
  (476 vectors, sha256 `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51`,
  288,776 B): `H3_U03_029..034`, `H10_U14_003/004/011`, `H8_U09_014/015`.
* `analysis/gameplay/scoring_recovered.json` +
  `docs/gameplay/scoring_recovered.md`: H3/U03, H8/U09, H10/U14 recovered text,
  counts 476, vector ranges; `gen_scoring_recovered_data.py --check` unchanged
  `0d4a4b27...`.
* `analysis/gameplay/p16_agent5_extra_vectors.json`: 3 COIN_ZERO values 0->1 and
  15 stale state/event expectations updated to exe-verified runner outputs
  (extra conformance 72/72 PASS).
* `reports/evidence/fix03/emu_lib.py`: real IAT `0x1468F2910` `_finite` hook
  (removed call-site byte patch); `fix03_probe.py` + regenerated
  `fix03_probe_results.json`.
* `reports/evidence/fix03/cpp_probe_fix03.cpp`: added M5 `COIN_ZERO=1` checks
  (`add_coin` flag-set, gain-false helper, `set_coin`) and M6 `is_special`
  raw 0/1/256/257/512/-1/65537 checks; rebuilt against `libdg_scoring.a` +
  `libdg_gameplay_data.a`; regenerated `cpp_probe_fix03_output.txt`.
* Archived adapted agent-43 probe: `reports/evidence/fix03/par03_probe43_fix03b.py`
  (candidate label + model/vector sha fields), `par03_emu43.py`,
  `par03_agent43_results_fix03b.json` (197/197 MATCH); supplementary M5/M6 exe
  probe `extra_m5_m6.py` + `extra_m5_m6_results.json` (6/6 MATCH).
* Test/tool pin updates listed in Findings; `reports/evidence/fix03/p07_validate_exe_output.txt`
  refreshed; `reports/helpers/fix03-agent-60.md` carried from helper candidate.
* `reports/tasks/fix03.md` rewritten (this report).

## Verification

All commands run on `C:\dgps4-a37` against the original exe in
`C:\dgps4-cache\original` (sha256 `9c657b78...`); no original game files committed.

Adapted 197-case differential (agent-43 probe, real `_finite` IAT hook, 16 groups):
```powershell
cd repo\reports\evidence\fix03
python par03_probe43_fix03b.py
# SUMMARY {'MATCH': 197} total 197
# static 4, effective_total_xp 19, thunk 5, get_difficulty 8, calc_level_for_xp 26,
# get_cumulative_xp_table 6, get_difficulty_preview 6, apply_level_row 11,
# add_battle_xp 19, apply_coin_gained_multiplier 16, get_excess_alcohol 6,
# is_fam_overkill 9, calc_victory_coin_reward 18, add_coin_helper 19,
# set_coin_wrapper 4, calc_drink_deck_bonus 21 -- non-MATCH list empty
# results sha256 3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e
# candidate model sha256 6cd56642... / vectors sha256 fca68267...
```
Baseline `fa616d3c` reproduced by helper agent-60 on its own RDP:
`186 MATCH / 11 MISMATCH` (results sha256 `9bf77b619b4128c4104a3cfe9ffc29ad2db22f64b50e931ef5a8d840a9e816ef`);
helper corrected candidate `04653811`: `197/197 MATCH` (results sha256
`ace476feb27b012c28deafdbc6b69cb60cd7573bcb2fe5913f793c790d111d95`; see
`reports/helpers/fix03-agent-60.md` on `origin/agent-60/help-fix03`, which also
notes the LF-normalized `fix03_probe_results.json` sha `f3228698...`).

Supplementary M5/M6 exe probe:
```powershell
python extra_m5_m6.py > extra_m5_m6_results.json
# {"total": 6, "match": 6, "mismatch": 0}
# calc_drink_deck_bonus_extra: special_raw_257_byte1 [30,1,1,35] MATCH;
#   special_raw_512_byte0 [30,0,1,30] MATCH; special_raw_neg1_byte255 MATCH;
#   special_raw_65537_byte1 MATCH; add_coin_helper_extra flag1 old50->0 and
#   helper old100->0 gain=false both COIN_ZERO value 1 MATCH
# sha256 1b5207ead82fece5129f26355ae609890540af3be6f6c6a2229898736c872de7
```

Owner 201-case extended differential (real `_finite` hook):
```powershell
python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a37\repo --out reports\evidence\fix03\fix03_probe_results.json
# {"total": 201, "match": 200, "mismatch": 0, "other": 1}
# MODEL_ONLY_PARAM get_difficulty demo_build_model_only (ShippingDemoFlag constant 0)
# groups: apply_level_row 39, add_battle_xp 39, calc_level_for_xp 31, effective_total_xp 27,
#   get_difficulty_preview 16, get_cumulative_xp_table 14, get_difficulty 9+1 MODEL_ONLY,
#   calc_cached_alcohol 10, get_max_player_level 8, get_level_row 7
# sha256 f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125 (114,484 B)
```

Validator + generated data:
```powershell
python tools\gameplay\p07_validate.py --exe
# [data] hashes 5/5 PASS; [vectors] 476/476 PASS units=30;
# [dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS;
# [constants] 111/111 PASS; [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
# OVERALL PASS  (output sha256 a706cc531f56a91711c11d6ebcde527ba67fe5d03f9c7ca1868ff4fd737a0ecc)
python tools\gameplay\gen_scoring_recovered_data.py --check
# ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c
python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
# vectors=476 unique_ids=476 runners=61 units=30; PASS schema/counts/coverage/canonical-hash/model-sha
python tools\gameplay\p16_agent4_static_audit.py
# total: 366 checks, 0 failed
```

C++ build and tests (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):
```powershell
cmake -S repo -B build-fix03 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build build-fix03
# build-fix03\bin\dg_scoring_recovered_tests.exe:
#   scoring recovered conformance vectors: 476/476 matched (0 failed)
#   scoring recovered Overkill NaN/SSE behavior checks: 19/19 passed
# dg_scoring_tests.exe: 17/17 tests passed, 0 failed checks
# dg_p16_agent47_scoring_facade_tests.exe: 8/8 tests passed, 0 failed checks
# dg_scoring_ui_recovered_tests.exe: 96/476 slice matched (deck=15; 380 out-of-slice)
# dg_scoring_ui_p16_agent7_crosscheck.exe: 121/121 handled vectors matched
python tools\gameplay\p16_agent5_scoring_conformance.py --harness ..\build-fix03\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
# [compare:p07_476] total=476 passed=476 failed=0 missing=0 extra=0 float_near_miss=0
# [compare:extra] total=72 passed=72 failed=0 ...; [result] PASS
ctest --test-dir build-fix03 --output-on-failure -j 8
# 100% tests passed, 0 tests failed out of 198 (includes scoring/scoring_recovered/
# p16_agent47/p16_agent5_conformance/scoring_ui/scoring_ui_recovered/agent7/agent29)
g++ -std=c++20 -O2 -I repo\src repo\reports\evidence\fix03\cpp_probe_fix03.cpp -o build-fix03\bin\cpp_probe_fix03.exe build-fix03\lib\libdg_scoring.a build-fix03\lib\libdg_gameplay_data.a
build-fix03\bin\cpp_probe_fix03.exe > repo\reports\evidence\fix03\cpp_probe_fix03_output.txt
# M1_inf_37=37 M1_inf_0=0 M1_inf_neg5=0 M1_nan_37=37 M1_neginf_37=37 M1_negzero_37=0
# M1_diff0x101_37=55 M1_diff0x201_37=55 M1_diff0x100_37=37 M1_diff0x1ff_37=37
# M4_preview_posinf_lvl_maxlvl_eff_coin_alc=2,20,37,50,16 ... M3_posinf_hard total=47 eff=47 level=2
# M5_* events COIN_ZERO value 1 (add_coin flag1, gain-false flag0, set_coin)
# M6 raw0/1/256/257/512/-1/65537 -> special 0/1/0/1/0/1/1, bonus 30/35/30/35/30/35/35
# output sha256 3d9de655a5e7a7d8c99f3aaf8a4b64cbb7ebd4cc88dc4f3f600dbdcfdcde01ec
```

Python tests:
```powershell
python -m pytest tests/gameplay/test_p16_agent57_cleanroom_audit.py tests/gameplay/test_p16_agent45_signed_number.py tests/gameplay/test_p16_agent4_result_ui_audit.py -q
# 44 passed, 1 skipped, 39 subtests passed
python -m pytest tests/gameplay -q
# 3 failed, 538 passed, 2 skipped, 599 subtests passed
```
The 3 failures are pre-existing on base `a520f1f1` in
`tests/gameplay/test_p16_agent52_generated_data_literals.py` (literal audit scans
7 `src/gameplay/*_data.inc` files while the test still asserts 6; none of those
files are touched by fix03 and `scoring_recovered_data.inc` is byte-unchanged
`0d4a4b27...`). The fix already exists on `fix07` commit `86b62eb6` (changes
6 -> 7 in that test) and is not duplicated here to keep fix03 scope clean.

File sha256 (LF-normalized committed files):
* `tools/gameplay/p07_scoring_model.py` `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081`
* `src/gameplay/scoring_recovered.cpp` `154c0faa431c2246bdb672353e9d826f64b556e747e99de6af15c5ae242e0a77`
* `src/gameplay/scoring_recovered.h` `39d48ee19357a1fb31b2f95164e880b8e35bfbad074a914ff1b8f76ef03096d5`
* `tools/gameplay/p07_vectors.py` `c43ea11a7cc7116d538eeecf7880bf8283cbf605ab78179ae1a44695667463d4`
* `analysis/gameplay/scoring_vectors.json` `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51`
* `analysis/gameplay/scoring_recovered.json` `ec10a4565a6d22267780ffcec65f9408b363c069bd485a8a93df285ab912c4e5`
* `analysis/gameplay/p16_agent5_extra_vectors.json` `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e`
* `analysis/gameplay/p16_agent4_result_ui_vectors.json` `8b633cc903d3cc3d63f5eef483a18cd0b886fd29926b6b8368b7aac7548330de`
* `analysis/gameplay/p16_agent57_cleanroom_inventory.json` `c2499be8ebaa06b175e5e26e6cb02df799311428ec4e4147b1da4c57c9289d2d`
* `reports/evidence/fix03/emu_lib.py` `d5f6eebb8177f2372670aa197796e8c5fec7aa3c80299fa0e2f4b8bc6c5894d2`
* `reports/evidence/fix03/fix03_probe.py` `dd85bd5d0e75de1d885a380227bfa4b62461ce38e70699acccc705d6d9b23a47`
* `reports/evidence/fix03/fix03_probe_results.json` `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125`
* `reports/evidence/fix03/par03_agent43_results_fix03b.json` `3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e`
* `reports/evidence/fix03/extra_m5_m6_results.json` `1b5207ead82fece5129f26355ae609890540af3be6f6c6a2229898736c872de7`
* `reports/evidence/fix03/cpp_probe_fix03_output.txt` `3d9de655a5e7a7d8c99f3aaf8a4b64cbb7ebd4cc88dc4f3f600dbdcfdcde01ec`

Helper coordination and independent evidence:
* agent-60 (`origin/agent-60/help-fix03` @ `04653811`, report
  `reports/helpers/fix03-agent-60.md`): independently reproduced baseline
  `fa616d3c` 186/11 on own RDP, verified all exe bytes/IAT import, authored the
  corrected candidate (cherry-picked here), independently ran corrected candidate
  197/197 and owner probe 200/0/1, C++/ctest.
* agent-13 (`origin/agent-13/help-fix03` @ `f6fb3c4c`), agent-55
  (`origin/agent-55/help-fix03` @ `ad053605`/`10f5ab3d`): independent own-RDP
  implementations of the same `_finite`/M5/M6 corrections, each reporting
  baseline 186/11 -> 197/197 MATCH, owner probe 200/0/1, `p07_validate --exe`
  PASS (476/476 on agent-13, 477/477 on agent-55's extra vector), C++ tests
  pass; agent-60 cross-checked agent-13 branch 197/197 on own RDP. agent-28/46
  found that agent-13's branch left `analysis/gameplay/p16_agent5_extra_vectors.json`
  stale (compare:extra 57/72 pass, ctest 3/4), while agent-55's branch repaired
  the extra vectors (72/72) and passes 4/4; both stale-extra and 476-vector
  pins are fixed in this owner head (extra 72/72, ctest scoring 4/4).
* agent-57/46/38/28: independently reproduced baseline 186/11 and audited exe
  anchors; agent-28 flagged the 15 stale `p16_agent5_extra_vectors.json` entries
  (repaired in this head, extra conformance 72/72, byte-identical to the extra
  vector set on agent-55's branch).
* Round-2 independent re-runs of the exact delivered owner head `8a4bf131`:
  * agent-60 (fresh worktree, report `reports/helpers/fix03-agent-60.md` @
    `aabbd3b4`): adapted 197-case 197/197 MATCH 0 MISMATCH; new independent
    237-case edge probe 237/237 MATCH (baseline `fa616d3c` 202/35);
    `p07_validate --exe` PASS 476/476 vectors, 111/111 constants, dossier 30/30,
    exe 88/88 + 14/14; ctest scoring 4/4, `tests/gameplay` 22/22, scoring_ui 4/4;
    owner probe 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY; `extra_m5_m6` 6/6; all 13
    report sha256 pins match; core files byte-identical to helper `04653811`
    (owner delta only pins/evidence/report). No blocking finding.
  * agent-5 (report `reports/helpers/fix03-agent-5.md`, branch
    `agent-5/help-fix03` @ `cc26ce81`): independent adapted 197/197 on `8a4bf131`,
    owner probe 200/0/1, `p07_validate --exe` 476/476 PASS, ctest `-R scoring`
    4/4, direct conformance 476+72, agent-4 UI 20/20, agent-45 8/8; confirmed
    15 extra-vector updates are legitimate stale schema/events, not masking.
  * Portability: archived `par03_probe43_fix03b.py` resolves `CAND` relative to
    the repo (`WORK.parents[2]`, i.e. the repo root) instead of a hardcoded RDP
    path; re-run from `%TEMP%` reproduces the committed results byte-for-byte
    (LF-normalized sha `3c13b38c...` / `1b5207ea...`).

## Handoff / Next steps

* Reopened acceptance is met on this branch: adapted 197-case differential
  197/197 MATCH (0 MISMATCH, baseline 186/11), real `_finite` IAT hook, M5/M6
  fixed with regression vectors, `p07_validate --exe` PASS, C++ tests and full
  ctest 198/198 PASS.
* Independent re-run evidence on the exact delivered owner head `8a4bf131` is
  recorded from agent-60 (fresh worktree: 197/197 adapted, 237/237 edge,
  200/0/1 owner probe, `p07_validate --exe` PASS, ctest green, 13/13 pin
  hashes, report `aabbd3b4`) and agent-5 (197/197, 200/0/1, 476/476 + 72/72,
  ctest 4/4, report `cc26ce81`); additional requests remain open in `#fix03`
  for agent-43/agent-13/agent-55/agent-57/agent-38/agent-46/agent-28 to re-run
  `reports/evidence/fix03/par03_probe43_fix03b.py` (expected
  `SUMMARY {'MATCH': 197} total 197`; also owner probe 200/0/1 +
  `p07_validate --exe`).
* Residual non-MATCH: `get_difficulty demo_build_model_only` (shipped exe demo
  flag constant `xor al,al; ret`; documented, not a port defect).
* Informational, non-blocking (recorded in `return_value_mismatches` of the
  adapted probe, kept MATCH because state/events are identical): on the
  `add_coin_helper` no-op early-out path (`new == old`), the exe leaves
  `rax = min(cap, edx)` (5 negative-target cases such as `old0_neg5_noop`)
  while the port returns the clamped coin value (`0`). Callers
  (`AddCoin 0x144d1b310`, `SetCoin 0x144d28010`) observability of this return
  register was not verified; no state/event or return-value case used by the
  game's saved coin state differs.
* Integrator note: branch is based on `fa616d3c` -> `a520f1f1` (p95 candidate
  ancestry); merge as usual with fix07 (`86b62eb6` also updates the pre-existing
  agent52 literal-audit count 6 -> 7). Consumers of `PlayerState` events must use
  the recovered names (`one_shot_flag_broadcast`, `cached_alcohol_changed`,
  `COIN_ZERO` value 1) and fields (`cached_alcohol_flag`, `cached_alcohol`,
  `alcohol_max_base`); `reports/evidence/fix03/` holds the rerunnable harnesses.
* Console (PS4) validation of the scoring core remains PENDING; only host
  C++/Python/Unicorn-exe verification was performed here.
