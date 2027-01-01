# fix03 helper — agent-60 independent par03 verification and corrected candidate

## Summary

- Helper work on reopened board task `fix03` (par03 correction: real `_finite` gate / remove +inf regression, M5 `COIN_ZERO` value, M6 `is_special` low byte, independent re-run of the 197-case adapted differential).
- Reviewed owner branch `origin/agent-37/fix03` at `fa616d3c56a9136029187b50a4b85e1a694a45bb` (still the only owner head on origin at 2027-01-01T05:27:35Z; no corrected owner head was pushed while this helper branch was prepared).
- Independently reproduced the reopening result on my own RDP with my own copy of agent-43's adapted 197-case probe (`C:\dgps4-a60\work\a60_par03\probe_fix03b_a60.py`): **fa616d3c = 186 MATCH / 11 MISMATCH / 0 MODEL_ONLY** (197 total, results sha256 `9bf77b619b4128c4104a3cfe9ffc29ad2db22f64b50e931ef5a8d840a9e816ef`).
- Independently verified the original shipping executable bytes/imports (sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, base `0x140000000`) for all three corrections (see Findings).
- Implemented the corrections as a helper candidate on `agent-60/help-fix03` (based on `fa616d3c`): model + C++ finite gate, M5 `COIN_ZERO` value 1, M6 `is_special & 0xFF`, real `_finite` IAT hook in the evidence emulator, regenerated vectors/dossier/docs, and repaired the stale `p16_agent5_extra_vectors.json` expectations that made `ctest` scoring conformance fail on `fa616d3c`.
- After the corrections on this branch: adapted 197-case probe = **197/197 MATCH, 0 MISMATCH** (results sha256 `ace476feb27b012c28deafdbc6b69cb60cd7573bcb2fe5913f793c790d111d95`); owner probe `fix03_probe.py` = **200 MATCH / 0 MISMATCH / 1 MODEL_ONLY** (unreachable shipping demo branch); `p07_validate.py --exe` OVERALL PASS with 476/476 vectors; C++ scoring tests and `ctest -R scoring` 4/4 PASS.
- This is helper evidence/candidate, not an owner delivery; owner a37 or the integrator may adopt/cherry-pick it and its exact head should be re-verified independently.

## Findings

### Original exe byte / import evidence (my own PE read via `C:\dgps4-a60\work\verify_bytes_a60.py`)

| Surface | VA | Bytes observed | Meaning |
| --- | --- | --- | --- |
| `_finite` call | `0x144e07f57` | `ff 15 b3 a9 ae 01` | `call qword ptr [rip+0x1aea9b3]` -> IAT slot `0x1468f2910`, import table entry `api-ms-win-crt-math-l1-1-0.dll!_finite` |
| `_finite` test | `0x144e07f5d` | `85 c0 74 08` | `test eax,eax; je 0x144e07f69` (non-finite falls through to 1.0f) |
| fallback 1.0f | `0x144e07f69` | `f3 0f 10 35 c7 e3 b1 01` | loads f32 from `0x146926338` = `00 00 80 3f` = `1.0f` |
| ordered >=0 gate | `0x144e07f61` | `0f 57 c0 0f 2f f0 73 08` | `xorps xmm0,xmm0; comiss xmm6,xmm0; jae 0x144e07f71` keeps finite >= 0 (incl. `-0.0`), negative finite falls to 1.0f |
| M5 AddSaveStat value | `0x144e128c6` | `41 b8 01 00 00 00` | `mov r8d,1` (COIN_ZERO stat value is 1, not 0) |
| M5 SetCoin wrapper | `0x144e12810` | `41 b0 01 e9 08 00 00 00` | `mov r8b,1` |
| M6 isSpecial gate | `0x144deceb6` | `80 7e 48 00 74 03` | `cmp byte ptr [rsi+0x48],0; je ...` (only low 8 bits of is_special count) |

### Baseline mismatch breakdown on `fa616d3c` (adapted 197-case probe, 11 MISMATCH)

| Group / case | Exe emulated (real IAT `_finite` semantics) | Port `fa616d3c` |
| --- | --- | --- |
| `effective_total_xp` `hard_posinf_37` / `_0` / `_neg5` | `37` / `0` / `0` | `2147483647` / `2147483647` / `2147483647` |
| `get_difficulty_preview` `posinf_mult` | `[2,20,37,50,16,0,0,3,1,0,0,1]` | `[20,20,2147483647,50,34,3,2,7,19,3,2,5]` |
| `add_battle_xp` `posinf_mult_hard_broadcast_sequence` | total 47, level 2, eff 47, `0x158=47`, `0xb0`, `0x148=[1,2]` | total 47, level 20, eff 2147483647, `0xc0`/`0x148=[1,20]` |
| `add_coin_helper` old100_to_0 / old100_neg10_to_0 / old50_neg_cap_to_0 | COIN_ZERO stat value `1` | stat value `0` |
| `set_coin_wrapper` set_0_from_300 / set_neg5_clamp0 | COIN_ZERO stat value `1` | stat value `0` |
| `calc_drink_deck_bonus` `special_raw_256_byte0` | `[30,0,1,30]` (bonus 30, special 0) | `[30,1,1,35]` (bonus 35, special 1) |

Source confirmation on `fa616d3c`: `tools/gameplay/p07_scoring_model.py` used `_f32_keep_nonneg_or_one` in `effective_total_xp`, emitted `COIN_ZERO` `value: 0`, and tested `int(is_special) != 0`; `src/gameplay/scoring_recovered.cpp` gated only `isnan(m) || m < 0.0`, set `COIN_ZERO` `value` to 0, and used full-width `special_v != 0`; `reports/evidence/fix03/emu_lib.py` overwrote `0x144E07F57` with `b8 02 00 00 00 90` (`mov eax,2; nop`), forcing `_finite` true — the original P02-C harness false positive. Owner probe baseline 200/0/1 was therefore comparing the wrong model against the patched emulator; the independent adapted emulator (agent-43 real `_finite` hook) exposed the 11 mismatches.

### Additional baseline CTest regression fixed on this branch

On `fa616d3c`, `ctest -R scoring` was 3/4 with `gameplay.p16_agent5_scoring_conformance` failing 15/72 extra vectors (`analysis/gameplay/p16_agent5_extra_vectors.json` was authored at 414-vector era and stale):
- 15 vectors omitted the M2-added state snapshot keys `alcohol_max_base`, `cached_alcohol`, `cached_alcohol_flag` (present in the current runner/state schema and in `scoring_vectors.json`);
- `A5_X65_apply_row_synth_clamps` and `A5_X66_apply_row_negative_alcoholmax` expected old `alcohol_max_changed` / `broadcast_flag: 0` instead of M2 exe-verified `one_shot_flag_broadcast` (+ `cached_alcohol_changed` when cached alcohol changes) and `broadcast_flag: 1`;
- `A5_X70_add_xp_hard_mult15_difficulty_state` expected old `alcohol_max_changed` instead of exe-verified `cached_alcohol_changed` (+0xa0);
- `A5_X49_add_coin_to_zero_emits_coin_zero`, `A5_X51_add_coin_negative_floor_zero`, `A5_X53_set_coin_negative_clamps_zero` expected COIN_ZERO value 0 instead of 1.

The corresponding M2/M3/M5 behaviors are already covered by the exe-verified adapted 197-case differential (`apply_level_row` 11/11 MATCH, `add_battle_xp` 19/19 MATCH, `add_coin_helper` 19/19 MATCH, `set_coin_wrapper` 4/4 MATCH) and by the regenerated scoring vectors.

## Changes

All changes are on helper branch `agent-60/help-fix03` on top of owner base `fa616d3c`:

- `tools/gameplay/p07_scoring_model.py`: restored `_f32_finite_nonneg_or_one` (`isfinite(f32(x)) and f32(x) >= 0` keeps value else `1.0f`), removed `_f32_keep_nonneg_or_one`; `effective_total_xp` uses the finite gate; `COIN_ZERO` event payload `value: 1`; `calc_drink_deck_bonus` counts `int(is_special) & 0xFF`.
- `src/gameplay/scoring_recovered.cpp`: `effective_total_xp` calls `f32_finite_nonneg_or_one`; `COIN_ZERO` emits `jint(1)`; `calc_drink_deck_bonus` uses `(special_v & 0xFF) != 0`. Comments cite `0x144e07f57` / IAT `0x1468f2910`, `0x144e128c6`, and `0x144deceb6`.
- `reports/evidence/fix03/emu_lib.py`: removed the `0x144E07F57` byte patch; maps IAT `0x1468F2910` to a `ret` stub at `0x61000000` hooked by `_h_finite` (reads XMM0 low double, writes EAX = `math.isfinite(d)`).
- `reports/evidence/fix03/fix03_probe.py`: corrected +inf/NaN/-inf/-0.0/difficulty notes to the real `_finite` gate; `reports/evidence/fix03/fix03_probe_results.json` regenerated with the real hook; `reports/evidence/fix03/p07_validate_exe_output.txt` refreshed to 476 vectors.
- `tools/gameplay/p07_vectors.py` + `analysis/gameplay/scoring_vectors.json` (476 vectors): `H3_U03_029..031` hard +inf mult total 37/0/-5 = `37/0/0`; `H10_U14_003`, `H10_U14_004`, `H10_U14_011` COIN_ZERO value `1`; added `H8_U09_014_deck_special_raw_256_lowbyte0` (`bonus=30, special_count=0`) and `H8_U09_015_deck_special_raw_257_lowbyte1` (`bonus=35, special_count=1`). Existing H3 NaN/-inf/-0.0 vectors `H3_U03_032..034` now derive 37/37/0.
- `analysis/gameplay/scoring_recovered.json` + `docs/gameplay/scoring_recovered.md`: updated H3/U03, H8/U09, H10/U14 recovered text, counts 476, and H8 vector range; `tools/gameplay/gen_scoring_recovered_data.py --check` reports unchanged generated include sha256 `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
- `analysis/gameplay/p16_agent5_extra_vectors.json`: 3 COIN_ZERO values 0 -> 1 and 15 stale expectations updated to the corrected exe-verified runner outputs (state keys, M2/M3 events/broadcast_flag); CTest extra conformance now 72/72 PASS.
- `reports/helpers/fix03-agent-60.md`: this report.

File sha256 on the committed branch (UTF-8/LF working files):

| File | SHA-256 |
| --- | --- |
| `tools/gameplay/p07_scoring_model.py` | `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081` |
| `src/gameplay/scoring_recovered.cpp` | `154c0faa431c2246bdb672353e9d826f64b556e747e99de6af15c5ae242e0a77` |
| `reports/evidence/fix03/emu_lib.py` | `d5f6eebb8177f2372670aa197796e8c5fec7aa3c80299fa0e2f4b8bc6c5894d2` |
| `reports/evidence/fix03/fix03_probe.py` | `dd85bd5d0e75de1d885a380227bfa4b62461ce38e70699acccc705d6d9b23a47` |
| `reports/evidence/fix03/fix03_probe_results.json` | `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125` |
| `analysis/gameplay/scoring_vectors.json` | `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51` |
| `analysis/gameplay/scoring_recovered.json` | `ec10a4565a6d22267780ffcec65f9408b363c069bd485a8a93df285ab912c4e5` |
| `analysis/gameplay/p16_agent5_extra_vectors.json` | `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e` |
| `docs/gameplay/scoring_recovered.md` | `ba2bae05d86a5b21eb8062e93826c7247285e80229d5d03abe6fe9dc87f7f2bf` |

## Verification

All commands below were run on my own RDP (`C:\dgps4-a60`) against the original shipping exe in `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

1. Adapted 197-case differential (agent-43 probe copy `work/a60_par03/probe_fix03b_a60.py`; env `A60_CAND` = candidate worktree, `A60_OUT` = result JSON):
   - Baseline (`A60_CAND` = `work/fix03_a37` at `fa616d3c`):
     `SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197` (result sha256 `9bf77b619b4128c4104a3cfe9ffc29ad2db22f64b50e931ef5a8d840a9e816ef`); mismatches exactly the 11 listed above.
   - Corrected (`A60_CAND` = `repo/work/fix03_a60`):
     `SUMMARY {'MATCH': 197} total 197` (result sha256 `ace476feb27b012c28deafdbc6b69cb60cd7573bcb2fe5913f793c790d111d95`); groups all MATCH: static 4, effective_total_xp 19, effective_total_xp_thunk_0x144e0ad70 5, get_difficulty 8, calc_level_for_xp 26, get_cumulative_xp_table 6, get_difficulty_preview 6, apply_level_row 11, add_battle_xp 19, apply_coin_gained_multiplier 16, get_excess_alcohol 6, is_fam_overkill 9, calc_victory_coin_reward 18, add_coin_helper 19, set_coin_wrapper 4, calc_drink_deck_bonus 21.
2. Owner probe with real `_finite` hook:
   `python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a60\repo\work\fix03_a60 --out C:\dgps4-a60\work\a60_par03\owner_probe_corrected_a60_v2.json`
   Output: `{"total": 201, "match": 200, "mismatch": 0, "other": 1}`; only non-match is `MODEL_ONLY_PARAM get_difficulty demo_build_model_only` (`ShippingDemoFlag 0x144480680` is `xor al,al; ret`, demo branch unreachable). `fix03_probe_results.json` in the branch is that regenerated output (LF-normalized sha256 `f3228698...`). Note this probe replaces the earlier patched-emulator baseline, so the independent 197-case adapted probe above is the before/after authority for +inf.
3. `python tools\gameplay\p07_validate.py --emit-vectors` -> `WROTE analysis\gameplay\scoring_vectors.json vectors=476 bytes=288776`.
4. `python tools\gameplay\p07_validate.py --exe`:
   `[data] hashes 5/5 PASS`; `[vectors] 476/476 PASS units=30`; `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS`; `[constants] 111/111 PASS`; `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`; `OVERALL PASS`.
5. `python tools\gameplay\gen_scoring_recovered_data.py --check` -> `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
6. C++ fresh build (g++ 14.2.0, ninja, `cmake -S repo\work\fix03_a60\tests\gameplay -B build_fix03_a60 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++`):
   - `dg_scoring_recovered_tests.exe`: `476/476 matched (0 failed)` + `Overkill NaN/SSE behavior checks: 19/19 passed`.
   - `dg_scoring_tests.exe`: `17/17 tests passed, 0 failed checks`.
   - `dg_p16_agent47_scoring_facade_tests.exe`: `8/8 tests passed, 0 failed checks`.
   - `python tools\gameplay\p16_agent5_scoring_conformance.py --harness ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`: `[compare:p07_414] 476/476 PASS`, `[compare:extra] 72/72 PASS`, `[result] PASS`.
   - `ctest -R scoring`: **4/4 passed** (`gameplay.scoring`, `gameplay.scoring_recovered`, `gameplay.p16_agent47_scoring_facade`, `gameplay.p16_agent5_scoring_conformance`). Baseline same build/tests on `fa616d3c` were 3/4 (extra conformance 15/72 failed).
7. Exe byte/import verification: `python work\verify_bytes_a60.py` printed base `0x140000000`, the bytes at `0x144e07f57`/`0x144e07f5d`/`0x144e07f61`/`0x144e07f69`/`0x146926338`/`0x144e12810`/`0x144e128c6`/`0x144deceb6` tabulated in Findings, fallback f32 `1.0`, slot `0x1468f2910`, import `api-ms-win-crt-math-l1-1-0.dll b'_finite'`.

## Handoff / Next steps

- Owner a37: `agent-37/fix03` was still `fa616d3c` at 05:27:35Z. Either cherry-pick/merge `agent-60/help-fix03` or apply the same diff (model, cpp, emu_lib, probe notes/results, p07_vectors/regenerated vectors, dossier/docs, `p16_agent5_extra_vectors.json`), then re-run the adapted 197-case probe, owner probe, `p07_validate --exe`, and C++/ctest.
- Helpers a13/a55/a57/a38/a46/a28: `agent-60/help-fix03` is available as a ready corrected candidate based on `fa616d3c`; independent re-run evidence against this head is still valuable (especially a57's 12,079-vector differential + edge probe and a38's 67-case edge probe), and the helper-done note/chat carries the exact pushed head sha.
- Integration note: `fa616d3c` and this helper branch share the old owner base `f585f5dc` (272 commits ahead / 55 commits behind `origin/main` at `c51e2131`); the integrator must merge carefully as with any helper branch based on owner `fix03`.
- Residual honest status: 1 `MODEL_ONLY` demo-build parameter case is unreachable in the shipping exe by design; all other differential cases on this branch match the exe-emulated behavior. Console/hardware execution of this scoring core is out of scope for fix03.
