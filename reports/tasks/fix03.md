# fix03 — Fix scoring core exe-emulation mismatches M1-M4 (P02-C, 23 MISMATCH cases)

## Summary

Fixed the four root causes (M1-M4) reported by par02 helper agent-17 in the p07 recovered scoring core:

* Python reference model `tools/gameplay/p07_scoring_model.py`
* C++ recovered runtime `src/gameplay/scoring_recovered.{h,cpp}`
* C++ vector adapter `src/gameplay/scoring_vector_runner.cpp` (+ `.h` comment)
* Vectors `analysis/gameplay/scoring_vectors.json` / `tools/gameplay/p07_vectors.py`
* Dossier `analysis/gameplay/scoring_recovered.json` and `docs/gameplay/scoring_recovered.md`

Result against the original shipping exe (`C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, image base `0x140000000`):

| Run | Cases | MATCH | MISMATCH | Other |
| --- | ---: | ---: | ---: | --- |
| Before (unmodified candidate `a520f1f1`, agent-17 129-case harness) | 129 | 105 | 23 | 1 MODEL_ONLY_PARAM |
| After (fix03 extended harness, `reports/evidence/fix03/fix03_probe_results.json`) | 201 | 200 | **0** | 1 MODEL_ONLY_PARAM |

The single remaining non-MATCH is the pre-existing `get_difficulty demo_build_model_only` model-only demonstration: in the shipped exe `ShippingDemoFlag` (`0x144480680`) is the constant `xor al,al; ret`, so the demo branch is unreachable; the port exposes `demo_build` as an offline model parameter only. No MISMATCH remains.

`p07_validate.py --exe` PASSES (474/474 vectors, dossier 30/30, constants 111/111, exe fingerprints 88/88, data checks 14/14). C++ conformance tests pass 474/474 + Overkill 19/19, facade parity 8/8, legacy scoring 17/17. Console/PS4 hardware execution of the scoring core is **PENDING** (host-testable core only; no PS4 run claimed).

## Findings

Baseline root causes from agent-17 (`reports/helpers/par02-agent-17.md`, `reports/evidence/par02/agent17/`) were re-verified directly against the exe with Unicorn + Capstone before editing; every fix below is backed by exe offsets:

* **M1 — `GetEffectiveTotalXP` `0x144e07f00` (thunk `0x144e0ad70`)**
  * `0x144e07f17` `movzx ebx, dl`: difficulty is the uint8 low byte; Hard iff `(difficulty & 0xFF) == 1` and `rule != null`.
  * Multiplier read from `f32[rule+0x84]` (`HardModifiers.XPMultiplier`), default `1.0f`.
  * `0x144e07f61` `xorps xmm0,xmm0; comiss xmm6,xmm0; jae` keeps all ordered values `>= 0` — including `+inf` and `-0.0`; only NaN, negative and `-inf` are replaced by `1.0f`. The old port used `_f32_finite_nonneg_or_one` (mapped `+inf` to `1.0f`).
  * Product is `double(max(0, s32[+0x250])) * double(m)`; `0.0 * +inf = NaN`. `roundpd` floor then `minsd(_, 2147483647.0)` maps NaN, `+inf` and `> INT_MAX` to `INT_MAX`; `maxsd(_, 0.0)` floors negatives; `cvttsd2si` truncates.
  * Differential now matches: `hard_posinf_37/0/-5 = 2147483647` (old port: 37/0/0), NaN/`-inf` fall back to raw, `-0.0 * 37 = 0`, `rule == null` uses `1.0f`.
* **M2 — `ApplyLevelRow` `0x144e05e50` and `CalcCachedAlcohol` `0x144e07e80`**
  * Exact side-effect order recovered: (1) `alcohol_max = max(0, min(rule ? s32[rule+0xf8] : INT_MAX, row.AlcoholMax))`; on change store `+0x23c`, and if `byte[+0x41a] == 0` set 1 and broadcast delegate `+0xb0` payload byte 1. (2) If `byte[+0x1ec] == 0`: `new = CalcCachedAlcohol(state)`; if `new != s32[+0x1e8]` store `+0x1e8` and broadcast `+0xa0` pair `{old,new}`. (3) `+0x248 = +0x244 = row.LP`; `+0x278 = clamp_signed(row.TrickCount, 0, 5)`. (4) second `byte[+0x41a] == 0` check -> set 1, broadcast `+0xb0` byte 1 (fires when alcohol did not change so step 1 did not consume the flag). (5) `+0x234 = max(0,row.HandLimit)`, `+0x264 = row.SoulCapacity`, `+0x268 = row.SoulVariety`.
  * `CalcCachedAlcohol 0x144e07e80` (wrapper `0x144e0a180`): `sum = sext(s32[+0x240]) + sext(s32[+0x23c])`; if external lookup `0x144e0b870(state)` returns non-null add `sext(s32[+0x2b0]) + sext(s32[+0x248])`; `cap = rule ? s32[rule+0xf8] : INT_MAX`, negative cap clamped to 0; result `max(0, min(sum, cap))` as int32 (int64 additions avoid overflow).
  * Port changes: removed the old synthetic `alcohol_max_changed` event; emits `one_shot_flag_broadcast` and `cached_alcohol_changed`; added `cached_alcohol_flag` (+0x1ec), `cached_alcohol` (+0x1e8), `alcohol_max_base` (+0x240) to `PlayerState` and the vector schema; added optional `progress_2b0`/`progress_248` inputs (0 when the UE subsystem lookup is null) and a direct `calc_cached_alcohol` runner/vector group.
  * Differential now matches all 39 `apply_level_row` cases and all 10 `calc_cached_alcohol` cases (cap, negative cap, rule null, progress terms, negative floor, 2e9+2e9 saturation).
* **M3 — `AddBattleXP` `0x144e05570` broadcast order / missing `+0xa0`**
  * Order verified: total_xp stored (`sext(total)+sext(amount)`, clamp to `INT_MAX` only, no lower clamp) -> broadcast `+0x158` effective XP -> `GetDifficulty 0x144e0aad0` -> `CalcLevelForXP` -> on level-up `ApplyLevelRow(new_row)` which itself emits `+0xb0`/`+0xa0` in the order above -> `+0xc0` LP-change pair if changed -> `+0x148` level-change pair `{old,new}` (even if new row null) -> trailing `+0xb0` byte 1 only if `byte[+0x41a]` is still 0 (i.e. no new row applied). Early path (`amount<=0 || DataTable==null`) emits only `+0xb0` when saved run-alcohol != 0 and flag was 0.
  * All 39 `add_battle_xp` differential cases match, including full `+0x158, +0xb0, +0xa0, +0xc0, +0x148` sequences.
* **M4 — difficulty treated as full int instead of uint8**
  * Exe uses `movzx`/`r8b` low-byte compares in `GetCumulativeXPTable 0x144e0a7b0`, `CalcLevelForXP 0x144e07fb0`, `GetEffectiveTotalXP 0x144e07f00`, `GetDifficultyPreview 0x144e0abb0`; `GetDifficulty 0x144e0aad0` returns `byte[+0x254]`.
  * Port masks `& 0xFF` in Python and C++; `0x101`/`0x201`/`0x301` now Hard, `0x100`/`0x1ff` Normal (previously `0x101` misrouted in all affected functions and previews).

## Changes

* `tools/gameplay/p07_scoring_model.py` — added `_f32_keep_nonneg_or_one`; Rule constructor decodes `"nan"/"inf"/"-inf"` strict-JSON non-finite strings; `PlayerState` new fields; uint8 difficulty masks; M1 `effective_total_xp` rewrite; new `calc_cached_alcohol`; M2 `apply_level_row` rewrite; preview/difficulty masks.
* `src/gameplay/scoring_recovered.h` — `PlayerState` fields, `calc_cached_alcohol` declaration, optional progress args on `apply_level_row`.
* `src/gameplay/scoring_recovered.cpp` — `rule_override_number` non-finite JSON decoding; M1/M2/M4 implementations; `as_json` new fields.
* `src/gameplay/scoring_vector_runner.cpp` / `.h` — state fields, progress inputs, `calc_cached_alcohol` runner dispatch, 474-vector comments.
* `tools/gameplay/p07_vectors.py` — new runners and 60 new regression vectors: `H3_U03_029..047` (19), `H1_U01_009..012` (4), `H2_U02_027..031` (5), `H6_U06_011..016` (6), `U06_U17_009..012` (4), `H5_U05_006..027` (22). Expected values are generated by the model from exe-derived semantics; no expected value was hand-edited to match the port.
* `analysis/gameplay/scoring_vectors.json` — regenerated, 474 vectors (sha256 `23a486d6a2a8abfcc8c57418d231bc716adea3aef5e68800d32d6650af8318d0`).
* `analysis/gameplay/scoring_recovered.json` — vector assignments, `calc_cached_alcohol` in functions, updated recovered text/evidence for H1/H2/H3/H5/H6/U01/U02/U03/U05/U06/U17, summary 474.
* `docs/gameplay/scoring_recovered.md` — updated M1-M4 semantics and vector ranges.
* `tests/gameplay/CMakeLists.txt`, `tests/gameplay/test_scoring_recovered_vectors.cpp` — comment/count updates only.
* Evidence (new): `reports/evidence/fix03/fix03_probe.py`, `emu_lib.py`, `exe_tools.py` (agent-17 harness copy modified to execute the real `0x144e07e80` body and hook only `0x144e0b870`), `baseline_p02c_129.json`, `fix03_probe_results.json`, `cpp_probe_fix03.cpp`, `cpp_probe_fix03_output.txt`, `p07_validate_exe_output.txt`.

## Verification

Pre-edit baseline (unmodified candidate `a520f1f1`), reproduced and archived:
```powershell
python C:\Users\RDP\AppData\Local\Temp\opencode\par02_ev\reports\evidence\par02\agent17\p02c_probe.py --candidate C:\dgps4-a37\repo --out C:\Users\RDP\AppData\Local\Temp\opencode\p02c_baseline.json
# {"total": 129, "match": 105, "mismatch": 23, "other": 1}
# sha256 9a7316aca667696e2f4f19cd9992d3e856e05e243923d4e4972e395807f7ebce  reports/evidence/fix03/baseline_p02c_129.json
```

Post-fix extended exe-emulation differential (real exe code, `C:\dgps4-cache\original`, 201 cases):
```powershell
python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a37\repo --out reports\evidence\fix03\fix03_probe_results.json
# { "total": 201, "match": 200, "mismatch": 0, "other": 1 }
# MODEL_ONLY_PARAM get_difficulty demo_build_model_only (ShippingDemoFlag constant 0, demo branch unreachable)
# group counts: add_battle_xp 39M; apply_level_row 39M; calc_cached_alcohol 10M; calc_level_for_xp 31M;
#   effective_total_xp 27M; get_cumulative_xp_table 14M; get_difficulty 9M+1 OTHER;
#   get_difficulty_preview 16M; get_level_row 7M; get_max_player_level 8M
# sha256 aee67a3ec61158dc4a6e30488cde30d06da1b111add76e0124cae079e9d0da2e  reports/evidence/fix03/fix03_probe_results.json
```

Validator + generated data:
```powershell
python tools\gameplay\p07_validate.py --emit-vectors
# WROTE analysis\gameplay\scoring_vectors.json vectors=474 bytes=289637
python tools\gameplay\p07_validate.py --exe
# [data] hashes 5/5 PASS; [vectors] 474/474 PASS units=30; [dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=474 PASS
# [constants] 111/111 PASS; [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS -> OVERALL PASS
python tools\gameplay\gen_scoring_recovered_data.py --check
# ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c
```

C++ build + tests (MinGW g++ 14.2.0, CMake + Ninja, out-of-tree `C:\dgps4-a37\build-fix03`):
```powershell
cmake -S repo -B build-fix03 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build build-fix03 --target dg_scoring_recovered_tests dg_p16_agent47_scoring_facade_tests dg_scoring_tests -j 8
build-fix03\bin\dg_scoring_recovered_tests.exe
# scoring recovered conformance vectors: 474/474 matched (0 failed)
# scoring recovered Overkill NaN/SSE behavior checks: 19/19 passed
build-fix03\bin\dg_p16_agent47_scoring_facade_tests.exe
# Summary: 8/8 tests passed, 0 failed checks
build-fix03\bin\dg_scoring_tests.exe
# Summary: 17/17 tests passed, 0 failed checks
g++ -std=c++20 -O2 -I repo\src repo\reports\evidence\fix03\cpp_probe_fix03.cpp -o build-fix03\bin\cpp_probe_fix03.exe build-fix03\lib\libdg_scoring.a build-fix03\lib\libdg_gameplay_data.a
build-fix03\bin\cpp_probe_fix03.exe > repo\reports\evidence\fix03\cpp_probe_fix03_output.txt
# key outputs: M1_inf_37/0/neg5=2147483647; M1_diff0x101_37=55; M4_calc_0x101_xp30=1; M4_preview_posinf=20,20,2147483647,50,34;
# M2_cached_base=15, progress=22, cap=12, cap_neg=0, overflow=2147483647;
# M3_xp50 events: effective_xp_changed, one_shot_flag_broadcast, cached_alcohol_changed[0,16], level_changed[1,2]
```

File hashes (sha256):
* `tools/gameplay/p07_scoring_model.py` `58fd719fcfa075470463481aa75078754759568bfe5b683a460c1d69e170f1ca`
* `tools/gameplay/p07_vectors.py` `94ad0c21c8a1ba9d6c8da74d4ae73bb4161628374c3e0d1bc11a23ba19a46c2e`
* `analysis/gameplay/scoring_vectors.json` `23a486d6a2a8abfcc8c57418d231bc716adea3aef5e68800d32d6650af8318d0`
* `analysis/gameplay/scoring_recovered.json` `092d17fd803e5e5c6a925c5592b7796214580e6a716d19bcd1f1c28f81b17494`
* `src/gameplay/scoring_recovered.cpp` `13491eed96894bb28391fe17a8f8bff5b985da891de7963f5bb16b023b122ac9`
* `src/gameplay/scoring_recovered.h` `609261bf7924244865054ad1cf5500f6cc88c3b2bacf3c6a1479a69df3f6f71d`
* `src/gameplay/scoring_vector_runner.cpp` `7c0286af146f484baa5c5d5ef0fd3dce67ea3df860c857e3bab8152925394857`

Helper coordination: agent-27 independently audited M1-M4 against Capstone disassembly (H1, 195/195 checks, no discrepancy; evidence on `agent-27/help-fix03`); agent-27 and agent-13 were assigned H2/H3 and H4 verification tasks.

## Handoff / Next steps

* All 23 baseline MISMATCH classes are fixed and covered by regression vectors; no MISMATCH remains in the extended 201-case differential.
* Residual non-MATCH: `get_difficulty demo_build_model_only` (shipped exe demo flag constant 0; documented, not a port defect).
* Follow-ups for other owners: any code that consumes `PlayerState` events should read the new event names (`one_shot_flag_broadcast`, `cached_alcohol_changed`) instead of the removed synthetic `alcohol_max_changed`, and should populate `cached_alcohol_flag`/`cached_alcohol`/`alcohol_max_base` if reproducing full state semantics. `reports/evidence/fix03/` has the fixed probe harness for re-running the exe differential after future scoring changes.
* Console (PS4) validation of the scoring core remains PENDING; only host C++/Python/Unicorn-exe verification was performed here.
