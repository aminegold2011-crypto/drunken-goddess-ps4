# fix03 — agent-55 helper: restore `_finite` gate, COIN_ZERO value 1, is_special low-byte

Branch: `agent-55/help-fix03` (base `origin/agent-37/fix03` @ `fa616d3c56a9136029187b50a4b85e1a694a45bb`).
Original executable (not committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size `151393064`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

## Summary

Implemented the reopened fix03/par03 corrections on the helper branch and verified them independently against the original exe and the adapted 197-case differential:

- **M1/M4 (`_finite`)**: restored `_f32_finite_nonneg_or_one` in `tools/gameplay/p07_scoring_model.py` and `f32_finite_nonneg_or_one` in `src/gameplay/scoring_recovered.cpp`. The real exe at `0x144e07f57` is `call qword ptr [rip+0x1aea9b3]` -> IAT `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`; NaN/`+inf`/`-inf` fail the gate (fallback `1.0f` at `0x146926338`). The previous "+inf kept -> INT_MAX" claim was a harness false positive from patching the call site.
- **M5 (`COIN_ZERO`)**: `AddSaveStat` is called with value `1` (`0x144e128c6 mov r8d,1`, call at `0x144e128d2` -> `0x144dd9de0`). Updated Python model, C++ runtime, `H10_U14_003/004/011` expectations, and `p16_agent5_extra_vectors.json`.
- **M6 (`is_special` byte)**: `0x144deceb6` is `cmp byte ptr [rsi+0x48], 0`, so only the low 8 bits count. Updated Python model, C++ runtime, result-UI oracle/test harness, added `H8_U09_014..016` (`is_special` = 256/257/-1).
- **Harness**: `reports/evidence/fix03/emu_lib.py` now hooks the real IAT slot `0x1468f2910` with a `_finite` stub instead of patching `0x144E07F57` with `b80200000090`.
- **Vectors/dossier/docs**: `scoring_vectors.json` 474 -> **477**, dossier summary/referenced vectors 477, `p07_validate --exe` constants 111 -> **120/120** (+9 regression checks).
- **Adapted 197-case differential**: baseline `fa616d3c` was `186 MATCH / 11 MISMATCH`; fixed working tree is **197 MATCH / 0 MISMATCH**.
- **Downstream stale pins** that failed at base (`414` counts, old dossier hash pins, result-UI oracle `is_special` truthiness) were refreshed so the gameplay/scoring_ui test suites are green.

## Findings

Static exe anchors verified by `reports/evidence/fix03/agent-55/exe_anchor_check.py` (`7/7 PASS`):

| Check | Evidence |
| --- | --- |
| `0x144e07f57` | bytes `ff15b3a9ae01` -> `call qword ptr [rip + 0x1aea9b3]`, target `0x1468f2910` |
| IAT `0x1468f2910` | `api-ms-win-crt-math-l1-1-0.dll!_finite` |
| `_finite` gate | `test eax, eax` at `0x144e07f5d`; `je 0x144e07f69` at `0x144e07f5f` |
| fallback constant | `0x146926338` = `0000803f` = `1.0f` |
| M5 | `0x144e128c6` = `41b801000000` (`mov r8d, 1`), call at `0x144e128d2` -> `0x144dd9de0` |
| M6 | `0x144deceb6` = `807e4800` (`cmp byte ptr [rsi + 0x48], 0`) |

Owner probe `reports/evidence/fix03/fix03_probe.py` (real `_finite` IAT hook): **201 total, 200 MATCH, 0 MISMATCH, 1 MODEL_ONLY** (`get_difficulty demo_build_model_only`, shipped `ShippingDemoFlag 0x144480680` is constant `xor al,al;ret`). Corrected rows: `hard_posinf_37/0/-5` = `37/0/0`; preview `posinf_mult` = `[2, 20, 37, 50, 16, 0, 0, 3, 1, 0, 0, 1]` on both exe and port.

Baseline mismatches reproduced on `fa616d3c` (`186 MATCH / 11 MISMATCH`):
`hard_posinf_37`, `hard_posinf_0`, `hard_posinf_neg5`, `posinf_mult`, `posinf_mult_hard_broadcast_sequence`, `old100_to_0_coin_zero`, `old100_neg10_to_0_coin_zero`, `old50_neg_cap_to_0_store`, `set_0_from_300_coin_zero`, `set_neg5_clamp0`, `special_raw_256_byte0`.

## Changes

Scoring model / runtime:
- `tools/gameplay/p07_scoring_model.py`: removed `_f32_keep_nonneg_or_one`; `effective_total_xp` uses `_f32_finite_nonneg_or_one` and `_floor_clamp_i32(float(raw) * float(m))`; `_add_coin_helper` `COIN_ZERO` value `1`; `calc_drink_deck_bonus` `(int(is_special) & 0xFF) != 0`.
- `src/gameplay/scoring_recovered.cpp`: matching `f32_finite_nonneg_or_one` + `floor_clamp_i32`, `COIN_ZERO` value `1` (`0x144e128c6` note), `(special_v & 0xFF) != 0` (`0x144deceb6` note).
- `src/scoring_ui/recovered_result_composition.h`: comment clarifies byte mask; `tests/scoring_ui/test_p16_agent48_result_composition.cpp` converts JSON `is_special` with `& 0xFF`, counts `deck 13->16`, `handled 94->97`, `out_of_scope 320->380`, `/414 -> /477`.

Vectors / validators / dossier / docs:
- `tools/gameplay/p07_vectors.py`: `H3_U03_029..031` expectations now `37/0/0`; `H10_U14_003/004/011` `COIN_ZERO` value `1`; added `H8_U09_014_deck_special_256_lowbyte_zero`, `H8_U09_015_deck_special_257_lowbyte_one`, `H8_U09_016_deck_special_neg1_lowbyte_ff`.
- `tools/gameplay/p07_validate.py`: +9 checks (`+inf`/`nan`/`-inf` effective XP 37/0/0, COIN_ZERO value `[1]`, deck special `256/257/-1` -> `(0,7)/(1,12)/(1,12)`).
- `analysis/gameplay/scoring_vectors.json`: regenerated, 477 vectors (sha256 `bf73d2c8870f9fd18d5db432a232ea4ebb8e4b3818add7c8ef04ff21700ffe1d`, 289056 B).
- `analysis/gameplay/scoring_recovered.json`: summary 477, recovered text for H3/U03/U06/U09/U14, added H8_U09_014..016, helper evidence note (sha256 `5dbccc20bd395a4b14d274b9ef18b53b120d8ce40f0368d8532ce12bc1eaf921`, 92886 B).
- `analysis/gameplay/p16_agent5_extra_vectors.json`: refreshed 15 stale vectors (`A5_X47..X52,X72` add_coin; `X53..X55` set_coin; `X65,X66` apply_level_row; `X69..X71` add_battle_xp) for owner state fields (`alcohol_max_base`, `cached_alcohol`, `cached_alcohol_flag`), `COIN_ZERO` value `1`, and current event order. Python model == C++ harness on all 72 vectors.
- `tools/gameplay/p16_agent5_scoring_conformance.py`: corpus pins updated to 477 vectors / 61 runners / canonical bytes `194505` / sha256 `b462f8174bbb67a7eb4da37153874d3f9d5011cb081e0a03ff6a3cb43385ad0c`; compare label `p07_477`.
- `docs/gameplay/scoring_recovered.md`: updated run block, H3 `_finite` gate, H8 low-byte text and counts, H10 `COIN_ZERO` value `1`, U03/U06/U09/U14 rows.
- `src/gameplay/scoring_recovered.h`, `scoring_vector_runner.{h,cpp}`, `tests/gameplay/CMakeLists.txt`, `tests/gameplay/test_scoring_recovered_vectors.cpp`: 414/474 count comments -> 477.
- `tools/gameplay/p16_agent4_result_ui_oracle.py`: `calc_drink_deck_bonus` masks `is_special & 0xFF`; `tools/gameplay/p16_agent4_static_audit.py`: dossier/vector count `414 -> 477`; `analysis/gameplay/p16_agent4_result_ui_vectors.json` regenerated hash pins (sha256 `9163e9259193bb89681358f78df44df091b29f88e820a6cdb5d2e73c333d081a`); `tests/gameplay/test_p16_agent4_result_ui_audit.py` frozen crosscheck `107 -> 110` (3 added H8_U09 vectors).
- `tests/gameplay/test_p16_agent45_signed_number.py`: dossier `summary.vectors` `414 -> 477`.
- `analysis/gameplay/p16_agent57_cleanroom_inventory.json` + `docs/gameplay/p16_agent57_cleanroom_audit.md`: refreshed `scoring_recovered.json` pin (sha256 `5dbccc20...`, 92886 B) and current inventory hash `57611ba2f09eeba6e086cf92eaa570f6da9c805593ba7e6e4cc298d54998d41c`.
- `reports/evidence/fix03/emu_lib.py`: real `_finite` IAT hook (`V_FINITE_IAT = 0x1468F2910`, stub at `FAKE_BASE+0xF800`, `_h_finite` reads low double of XMM0 and returns `math.isfinite`); call-site patch removed.
- `reports/evidence/fix03/fix03_probe.py` + `fix03_probe_results.json`: corrected `_finite` notes, LF output, re-run results.
- `reports/evidence/fix03/{p07_validate_exe_output.txt,cpp_probe_fix03_output.txt}` and `reports/evidence/fix03/agent-55/*`: refreshed outputs, before/after adapted differential JSON/probe scripts, exe anchor audit, consolidated `test_outputs.txt`.

Not modified: `reports/tasks/fix03.md` (owner agent-37's report). It still contains the pre-correction `_f32_keep_nonneg_or_one` / `474` / `111` narrative and must be reconciled by the owner when integrating this helper branch.

## Verification

- `python -X utf8 tools\gameplay\p07_validate.py --exe` -> exit 0:
  `[data] hashes 5/5 PASS`; `[vectors] 477/477 PASS units=30`; `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=477 PASS`; `[constants] 120/120 PASS`; `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`; `OVERALL PASS`.
- `python tools\gameplay\gen_scoring_recovered_data.py --check` -> `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
- `python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus --self-reference` -> `vectors=477 unique_ids=477 runners=61 units=30`, `PASS schema/counts/coverage/canonical-hash/model-sha`, `[reference] checked=477 passed=477 failed=0`, `[result] PASS`.
- `python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --harness C:\dgps4-a55\work\build_a55_gp\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json` -> `records=549 parse_errors=0`; `p07_477 PASS 477/477`; `extra PASS 72/72`; `[result] PASS`.
- Adapted 197-case differential (`work\fix03_a55\probe_a55.py` with agent-43 `par03_emu43.py`, copies in `reports/evidence/fix03/agent-55/`):
  - baseline `A55_LABEL='agent-55 baseline origin/agent-37/fix03 @ fa616d3c'` -> `SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197` (evidence sha256 `1081415d53748f96bb9d470f649fb41f6a01cdfcbf70a2357ede72b06eef8b70`).
  - fixed `A55_CAND=C:\dgps4-a55\repo A55_LABEL='agent-55/help-fix03 fixed'` -> `SUMMARY {'MATCH': 197} total 197`, 0 non-MATCH in all 15 groups (evidence sha256 `332ad8598905d34ce9a73b7eb5eec4bc15a7b8ee06ff746d122970e56b93db96`).
- Owner probe `python -X utf8 reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a55\repo --out reports\evidence\fix03\fix03_probe_results.json` -> `{"total": 201, "match": 200, "mismatch": 0, "other": 1}` (sha256 `6ca108c3f2ead6aee3f1efbf77dbd76ec5df631743e623266471685124bb1dd4`).
- `python -X utf8 reports\evidence\fix03\agent-55\exe_anchor_check.py` -> `checks_passed 7 / checks_total 7, all_pass true`.
- C++ build (MinGW g++ 15.2.0 + Ninja, `C:\dgps4-a55\work\build_a55_gp`): `cmake -S tests/gameplay -B C:\dgps4-a55\work\build_a55_gp -G Ninja -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DCMAKE_BUILD_TYPE=Release`; `cmake --build ... --parallel`; `ctest --output-on-failure` -> **22/22 tests passed**. `dg_scoring_recovered_tests.exe` -> `477/477 matched`, Overkill `19/19 passed`; `dg_p16_agent47_scoring_facade_tests.exe` -> `8/8`; `dg_scoring_tests.exe` -> `17/17`.
- Result-UI C++ targets (`C:\dgps4-a55\work\build_a55_sui`, standalone `tests/scoring_ui` configure): `dg_scoring_ui_tests.exe` `11/11`; `dg_scoring_ui_recovered_tests.exe` `2/2` (477 vectors: handled 97, out-of-scope 380); `dg_scoring_ui_p16_agent7_crosscheck.exe` `2/2`; `dg_scoring_ui_p16_agent29_tests.exe` `10/10`. (A full standalone `--parallel` build also tries unrelated `src/ui/tests/test_ui_real_renderer.cpp` and fails with `'dg' has not been declared`; targeted scoring_ui executables build and pass clean.)
- `python -m unittest tests.gameplay.test_p16_agent4_result_ui_audit tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p16_agent10_lp_start_probe tests.gameplay.test_p16_agent45_signed_number` -> `Ran 56 tests ... OK (skipped=1)` (skip is the pre-existing cleanroom `test_scan_matches_committed_inventory_when_baseline_unchanged` target-drift skip).
- `python -X utf8 tools\gameplay\p16_agent4_result_ui_oracle.py --check` -> `crosschecked 110 p07 vectors ... differences=0, known=0, unexpected=0`; `p16_agent4 oracle check OK`.
- Recompiled owner `reports/evidence/fix03/cpp_probe_fix03.cpp` against fixed libs -> `M1_inf_37=37`, `M1_inf_0=0`, `M1_inf_neg5=0`, `M4_preview_posinf_lvl_maxlvl_eff_coin_alc=2,20,37,50,16`, `M3_posinf_hard: total=47 eff=47 level=2`.
- Consolidated evidence log: `reports/evidence/fix03/agent-55/test_outputs.txt` (sha256 `21fb013da0341f7e6a17cd45d08362305e8fd6069ea4c1f5264b3758e3b222fd`).

## Handoff / Next steps

- Owner agent-37: integrate `agent-55/help-fix03` into `agent-37/fix03` and update `reports/tasks/fix03.md` to describe `_finite` IAT semantics, `COIN_ZERO=1`, `is_special & 0xFF`, 477 vectors, 120/120 constants, and the refreshed adapted differential 197/0.
- Independent verifiers (agent-13/57/46/38/60/28/43): rerun your adapted 197-case differential against this branch head; expected 197 MATCH / 0 MISMATCH and owner probe 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY.
- Note for maintainers: `p16_agent4_result_ui_vectors.json` and `p16_agent57_cleanroom_inventory.json` pins were refreshed to current scoring files; re-run `p16_agent4_result_ui_oracle.py --emit-vectors` and the cleanroom inventory pin update after any further scoring dossier/vector changes.
- No original game binaries or secrets are committed; all evidence is small derived JSON/text/scripts under `reports/evidence/fix03/`.
