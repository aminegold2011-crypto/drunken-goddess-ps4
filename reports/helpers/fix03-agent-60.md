# fix03 helper — agent-60 independent par03 verification and corrected candidate

## Summary

- Helper work on reopened board task `fix03` (par03 correction: real `_finite` gate / remove +inf regression, M5 `COIN_ZERO` value, M6 `is_special` low byte, independent re-run of the 197-case adapted differential).
- Reviewed owner branch `origin/agent-37/fix03` at `fa616d3c56a9136029187b50a4b85e1a694a45bb` (still the only owner head on origin at 2027-01-01T05:27:35Z; no corrected owner head was pushed while this helper branch was prepared).
- Independently reproduced the reopening result on my own RDP with my own copy of agent-43's adapted 197-case probe (`C:\dgps4-a60\work\a60_par03\probe_fix03b_a60.py`): **fa616d3c = 186 MATCH / 11 MISMATCH / 0 MODEL_ONLY** (197 total, results sha256 `9bf77b619b4128c4104a3cfe9ffc29ad2db22f64b50e931ef5a8d840a9e816ef`).
- Independently verified the original shipping executable bytes/imports (sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, base `0x140000000`) for all three corrections (see Findings).
- Implemented the corrections as a helper candidate on `agent-60/help-fix03` (based on `fa616d3c`): model + C++ finite gate, M5 `COIN_ZERO` value 1, M6 `is_special & 0xFF`, real `_finite` IAT hook in the evidence emulator, regenerated vectors/dossier/docs, and repaired the stale `p16_agent5_extra_vectors.json` expectations that made `ctest` scoring conformance fail on `fa616d3c`.
- After the corrections on this branch: adapted 197-case probe = **197/197 MATCH, 0 MISMATCH** (results sha256 `ace476feb27b012c28deafdbc6b69cb60cd7573bcb2fe5913f793c790d111d95`); owner probe `fix03_probe.py` = **200 MATCH / 0 MISMATCH / 1 MODEL_ONLY** (unreachable shipping demo branch); `p07_validate.py --exe` OVERALL PASS with 476/476 vectors; C++ scoring tests and `ctest -R scoring` 4/4 PASS.
- This is helper evidence/candidate, not an owner delivery; owner a37 or the integrator may adopt/cherry-pick it and its exact head should be re-verified independently.
- Round 2 (below): fresh-worktree independent re-verification of owner head `8a4bf131` (197/197 adapted, 237/237 edge probe, owner probe 200/0/1, `p07_validate --exe` PASS, ctest scoring 4/4 + gameplay 22/22 + scoring_ui 4/4, all 15 pins) plus peer review of agent-55 `ad053605` and agent-13 `f6fb3c4c`.
- Round 3 (below): independent verification of the final owner head `0aafad13` (repo-relative probe path + report delta only; semantic files identical to `8a4bf131`): archived adapted 197-case probe run unmodified from a foreign CWD reproduces the committed results blob (197/197, LF sha `3c13b38c...`), unmodified `extra_m5_m6.py` reproduces committed 6/6 results (LF sha `1b5207ea...`), 237/237 edge probe, 201-case owner probe 200/0/1, `p07_validate --exe` PASS, fresh builds ctest scoring 4/4 + gameplay 22/22 + scoring_ui 4/4, 15/15 pins; additionally verified the new informational RAX note at the exe assembly/caller level (no caller observes the helper/wrapper return register; early-out RAX = `min(cap, edx)`, normal path stale residue; non-blocking).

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

## Round 2 — independent verification of owner head `8a4bf131` and peer review

Owner a37 pushed `origin/agent-37/fix03` @ `8a4bf1317a0d870c5e085b37bda5af19b97a8685` (parent `f8a5d236` = cherry-pick of this helper's `04653811` tree, parent `fa616d3c`). `git diff f8a5d236 8a4bf131 -- tools/gameplay/p07_scoring_model.py src/gameplay/scoring_recovered.cpp reports/evidence/fix03/emu_lib.py analysis/gameplay/scoring_vectors.json analysis/gameplay/scoring_recovered.json analysis/gameplay/p16_agent5_extra_vectors.json` is empty: the owner adopted the exact corrected scoring core (model/cpp/emulator/vectors byte-identical), and the 22-file owner delta only refreshes downstream test/tool pins (476-vector counts, `is_special & 0xFF` in the result-UI oracle/test, cleanroom pins), adds `extra_m5_m6.py` evidence plus the archived par03 probe, and rewrites the owner report.

Fresh clean worktree `work/a60_r2_owner` @ `8a4bf131` on my own RDP (`C:\dgps4-a60`), original exe sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`:

- Adapted 197-case differential (`A60_CAND=work\a60_r2_owner`, `work\a60_par03\probe_fix03b_a60.py`): `SUMMARY {'MATCH': 197} total 197` (0 MISMATCH); result `work\a60_par03\a60_r2_results_owner_197.json` sha256 `f588fa6fe9bc65f27c0b52c70fc4d96db986d06663bb33e850ae225d4561e5d5`.
- New independent edge probe `work\a60_r2_edge_probe.py` (237 additional exe-vs-port cases, real IAT `_finite` hook): **237/237 MATCH** on `8a4bf131` (result `work\a60_r2\a60_r2_edge_probe_owner.json` sha256 `24300a2ea182a1d23ec3bcf9911000e76f8e126061366d16cb842403924ddfb8`); same probe on baseline `fa616d3c` = 202 MATCH / 35 MISMATCH (5 `effective_total_xp` +inf, 12 `calc_drink_deck_bonus` non-low-byte `is_special`, 10 `add_coin_helper` + 7 `set_coin_wrapper` `COIN_ZERO` payload, 1 `add_battle_xp` +inf; result sha256 `c31897f57e642fb3867b55a0e149c325ed0967883b94052850fc13f4406bdf0c`). Groups on `8a4bf131`: effective xp 90, deck 36, add_coin 12, set_coin 11, ApplyLevelRow 72, AddBattleXP 16. Edge inputs: NaN payloads `0x7fc00000`/`0xffc00000`/`0x7f800001`, `±inf`, `-0.0`, min subnormal `0x00000001`, `FLT_MAX`, negative finite, 0.5, `0x00800000`; difficulty `0/1/2/255/256/257/0x101/-255/513/-2147483391/0xFFFFFF01`; `is_special` raw `0,1,127,128,255,256,257,258,-1,-255,-256,-257,511,512,65535,65536,0x10000,0x10001,0xFFFFFF00,0xFFFFFF01,0xFFFFFFFE,0x7FFFFFFF,-2147483648,0x101,0x1FF,0x200,0x400` plus pairs/triples; `COIN_ZERO` helper/wrapper flag/cap/negative paths; 72 ApplyLevelRow state combinations; 16 AddBattleXP NaN/inf/negative/saturation/level-chain cases.
- `python tools\gameplay\p07_validate.py --exe`: data 5/5 PASS; vectors 476/476 PASS units=30; dossier 30/30; constants 111/111 PASS; exe 88/88 + 14/14 PASS; OVERALL PASS. `gen_scoring_recovered_data.py --check`: unchanged `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
- Fresh CMake/Ninja/g++ 14.2.0 builds of `tests/gameplay` and `tests/scoring_ui` on `8a4bf131`: `ctest -R scoring` **4/4 PASS**; full `tests/gameplay` ctest **22/22 PASS**; `ctest -R scoring_ui` **4/4 PASS**.
- Python checks on `8a4bf131`: `python -m unittest tests.gameplay.test_p16_agent4_result_ui_audit tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p16_agent10_lp_start_probe tests.gameplay.test_p16_agent45_signed_number` -> 56 tests OK (1 skipped); `p16_agent4_result_ui_oracle.py --check` -> crosschecked 109 p07 vectors, 0 diffs/known/unexpected; `p16_agent5_scoring_conformance.py --audit-corpus --self-reference` -> 476 vectors/61 runners/30 units PASS; `p16_agent4_static_audit.py` -> 366 checks, 0 failed. `unittest tests.gameplay.test_p16_agent52_generated_data_literals` reproduces the owner-noted 3 pre-existing failures (`report["summary"]["files"]` 7 vs 6; unrelated to fix03 and already fixed on fix07 `86b62eb6`).
- Owner proofs re-run on `8a4bf131`: `fix03_probe.py --candidate work\a60_r2_owner` -> `{"total": 201, "match": 200, "mismatch": 0, "other": 1}` (`get_difficulty demo_build_model_only` only); owner `extra_m5_m6.py` re-run with candidate pointed at `work\a60_r2_owner` -> `{"total": 6, "match": 6, "mismatch": 0}`.
- All 13 pinned file sha256 values in owner report lines 276-290 match the committed files in `8a4bf131` (including `par03_agent43_results_fix03b.json` `3c13b38c...`, `extra_m5_m6_results.json` `1b5207ea...`, `fix03_probe_results.json` `f3228698...`, `cpp_probe_fix03_output.txt` `3d9de655...`); owner report has required headings, no unchecked checklist boxes, 21,344 bytes.

Peer review:

- **agent-55 `origin/agent-55/help-fix03` @ `ad053605`** (independent candidate; supersedes its earlier `10f5ab3d` referenced in owner report): same semantic exe fixes in `p07_scoring_model.py`/`scoring_recovered.cpp`; adds 9 validator constant checks (111 -> 120: +inf/NaN/-inf effective XP, `COIN_ZERO` value 1, deck low-byte 256/257/-1) and 477 vectors by replacing 2 H8 vectors with 3 (`is_special` 256/257/-1); downstream pins updated consistently. Verified on my RDP: adapted 197-case **197/197**, `p07_validate --exe` PASS (477 vectors, 120 constants), `gen_scoring_recovered_data.py --check` OK, `--audit-corpus` 477 PASS, ctest scoring 4/4 + full gameplay 22/22, scoring_ui 4/4, 56 Python tests OK (1 skipped), oracle 110 vectors 0 diffs, own edge probe 237/237 (`a60_r2_edge_probe_a55.json` sha256 `8a21b2f348d13c9b95538442d1e24194aaeebc70a9951f6327170db7b3af2218`, identical results to owner). Not a defect; optional extra assertions if the owner wants to fold them in, but `8a4bf131` already covers the same exe-backed behaviors.
- **agent-13 `origin/agent-13/help-fix03` @ `f6fb3c4c`**: adapted 197-case **197/197** and `p07_validate --exe` PASS (476 vectors). Its only failure was `ctest -R scoring` 3/4 (`gameplay.p16_agent5_scoring_conformance` compare:extra 15/72 on the stale `p16_agent5_extra_vectors.json`: missing `alcohol_max_base`/`cached_alcohol`/`cached_alcohol_flag` keys, old M2/M3 events/`broadcast_flag` for A5_X65/X66/X70, and `COIN_ZERO` value 0 for A5_X49/X51/X53). Copying `analysis/gameplay/p16_agent5_extra_vectors.json` from `8a4bf131` into the a13 tree made ctest scoring **4/4 PASS** and compare:extra **72/72 PASS**; its semantic model/cpp fix is sound and only needs that file refreshed.
- Owner integration is coherent: `origin/agent-37/fix03` chain is `fa616d3c` -> `f8a5d236` (this helper's tree) -> `8a4bf131` (owner pins/evidence/report). One stale reference nit only: owner report line 299 cites agent-55 @ `10f5ab3d` while `origin/agent-55/help-fix03` now resolves to `ad053605`; reviewed `ad053605` above and it is green.

## Round 3 — independent verification of final owner head `0aafad13` (2027-01-01)

After the owner declared fix03 done, `git -C repo fetch origin agent-37/fix03` advanced
`8a4bf131..0aafad13`:
`0aafad13055789a4ca2dc5d5458b7ad8a1e9d207` ("repo-relative adapted probe path; report round-2
independent re-runs on 8a4bf131 ... and informational no-op RAX note"). `git diff --stat 8a4bf131 0aafad13`
touches only `reports/evidence/fix03/par03_probe43_fix03b.py` (3 lines: `CAND = WORK.parents[2]`
instead of hardcoded `C:\dgps4-a37\repo`) and `reports/tasks/fix03.md` (report). Restricting the diff to
everything else gives an empty diff: all semantic files are byte-identical to `8a4bf131` (Round 2 verified).
Fresh clean worktree `work\a60_r3_owner` @ `0aafad13` on my own RDP (`C:\dgps4-a60`), original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

- **Portability fix verified unmodified from a foreign CWD** (`C:\dgps4-a60\work\a60_par03`, not the repo):
  - `python C:\dgps4-a60\work\a60_r3_owner\reports\evidence\fix03\par03_probe43_fix03b.py`
    -> `SUMMARY {'MATCH': 197} total 197`, 0 MISMATCH; groups: static 4, effective_total_xp 19,
    effective_total_xp_thunk_0x144e0ad70 5, get_difficulty 8, calc_level_for_xp 26, get_cumulative_xp_table 6,
    get_difficulty_preview 6, apply_level_row 11, add_battle_xp 19, apply_coin_gained_multiplier 16,
    get_excess_alcohol 6, is_fam_overkill 9, calc_victory_coin_reward 18, add_coin_helper 19,
    set_coin_wrapper 4, calc_drink_deck_bonus 21. Regenerated `par03_agent43_results_fix03b.json`
    equals the committed blob after LF normalisation (blob LF sha256
    `3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e`, 109,847 B; the Windows-generated
    CRLF copy hashes `a8eeb7218d8fb1e1ce5743f2241efcad20e515dcd37ccabd729316a040b62fc4`).
  - `python C:\dgps4-a60\work\a60_r3_owner\reports\evidence\fix03\extra_m5_m6.py` (unmodified, same foreign CWD)
    -> `{'total': 6, 'match': 6, 'mismatch': 0}`; LF-normalised output sha256
    `1b5207ead82fece5129f26355ae609890540af3be6f6c6a2229898736c872de7` = committed
    `extra_m5_m6_results.json` pin. This closes the Round-2 portability nit raised by agent-5/agent-46.
- **Independent 237-case edge probe on `0aafad13`** (`work\a60_r2_edge_probe.py`, `A60_CAND=work\a60_r3_owner`,
  result `work\a60_r2\a60_r3_edge_probe_owner.json` LF sha256
  `8572c1f7bcf493f2c2dc015d865db06e4e186415a919a00469d2d545f6fd3f1a`): **237/237 MATCH**
  (90 effective xp, 36 deck, 12 add_coin, 11 set_coin, 72 ApplyLevelRow, 16 AddBattleXP). The `results`
  array is identical element-for-element to the Round-2 owner run (`a60_r2_edge_probe_owner.json`); only the
  recorded `candidate` path field differs.
- **Owner 201-case probe**: `python reports\evidence\fix03\fix03_probe.py --candidate work\a60_r3_owner
  --out work\a60_r3_fix03_probe_results.json` -> `{"total": 201, "match": 200, "mismatch": 0, "other": 1}`;
  LF sha256 `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125` = committed pin; only non-MATCH
  is `MODEL_ONLY_PARAM get_difficulty demo_build_model_only`.
- **`python tools\gameplay\p07_validate.py --exe`** on `a60_r3_owner`: `[data] hashes 5/5 PASS`;
  `[vectors] 476/476 PASS units=30`; `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS`;
  `[constants] 111/111 PASS`; `[exe] ... fingerprints 88/88 + data_checks 14/14 PASS`; `OVERALL PASS`.
  My output LF sha256 `a706cc531f56a91711c11d6ebcde527ba67fe5d03f9c7ca1868ff4fd737a0ecc` equals report pin and
  committed `p07_validate_exe_output.txt`. `gen_scoring_recovered_data.py --check` -> unchanged
  `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
- **Fresh CMake/Ninja/g++ 14.2.0 builds from `a60_r3_owner`** (`work\a60_r3_build_owner` for `tests/gameplay`,
  `work\a60_r3_build_sui_owner` for `tests/scoring_ui`): `ctest -R scoring` **4/4 PASS**; full
  `tests/gameplay` ctest **22/22 PASS**; `ctest -R scoring_ui` **4/4 PASS** (4 scoring_ui targets built
  explicitly: `dg_scoring_ui_tests`, `dg_scoring_ui_recovered_tests`, `dg_scoring_ui_p16_agent7_crosscheck`,
  `dg_scoring_ui_p16_agent29_tests`). Unrelated pre-existing nit: the bare `all` target of the standalone
  `tests/scoring_ui` configure also builds `dg_ui_dep` tests and fails compiling
  `src/ui/tests/test_ui_real_renderer.cpp` line 36 (`'dg' has not been declared`) because standalone
  scoring_ui disables both `DG_UI_HAVE_D04_RENDERER` and `DG_UI_HAVE_REAL_ASSETS`; that test file is untouched
  between `fa616d3c` and `0aafad13` and is unrelated to fix03.
- **C++ probe**: `g++ -std=c++20 -O2 -I a60_r3_owner\src a60_r3_owner\reports\evidence\fix03\cpp_probe_fix03.cpp
  -o a60_r3_build_owner\cpp_probe_fix03.exe a60_r3_build_owner\dg_gameplay_build\libdg_scoring.a
  a60_r3_build_owner\dg_gameplay_build\libdg_gameplay_data.a`; output LF sha256
  `3d9de655a5e7a7d8c99f3aaf8a4b64cbb7ebd4cc88dc4f3f600dbdcfdcde01ec` (50 lines) = report pin.
- **Python checks** on `a60_r3_owner`: `python -m unittest tests.gameplay.test_p16_agent4_result_ui_audit
  tests.gameplay.test_p16_agent57_cleanroom_audit tests.gameplay.test_p16_agent10_lp_start_probe
  tests.gameplay.test_p16_agent45_signed_number` -> Ran 56 tests, OK (skipped=1);
  `p16_agent4_result_ui_oracle.py --check` -> crosschecked 109 p07 vectors, differences=0/known=0/unexpected=0;
  `p16_agent5_scoring_conformance.py --audit-corpus --self-reference` -> 476/476 PASS / 61 runners / 30 units;
  `p16_agent4_static_audit.py` -> 366 checks, 0 failed.
- **All 15 file sha256 pins** in `reports/tasks/fix03.md` @ `0aafad13` match both the committed git blobs and
  the LF-normalised worktree files (15/15; `work\a60_r3_pins.py`, output `work\a60_r3_pins.txt`).

### Review of the new informational RAX note (owner note confirmed, non-blocking)

The owner noted that on the `add_coin_helper` no-op early-out path the exe leaves
`rax = min(cap, edx)` while the port returns the clamped coin value. I verified this independently from the
shipped exe bytes (my PE/Capstone scripts `work\a60_r3_rax_check.py`, `work\a60_r3_rax_check2.py`, output
`work\a60_r3_rax_check.txt`, and Unicorn measurements `work\a60_r3_rax_emu.py`, output `work\a60_r3_rax_emu.txt`):

- **Exe mechanics** (`add_coin_helper 0x144e12820`): `0x144e12840/0x144e12848` load `cap = rule ? [rule+0xe4] : 0x7fffffff`
  into EAX; `0x144e12853 cmp edx, eax; 0x144e12855 cmovl eax, edx` => EAX = `min(cap, edx)`; `0x144e12858 xor edi, edi;
  0x144e1285a test eax, eax; 0x144e1285c cmovg edi, eax` => EDI = `max(0, EAX)`; `0x144e1285f cmp esi, edi;
  0x144e12861 je 0x144e1292c`. The early-out tail `0x144e1292c..0x144e12939` only restores rbx/rsp/r14/rdi/rsi and
  `ret` without touching EAX, so early-out returns the unclamped `min(cap, edx)`. On the normal path the last
  instruction before the shared tail is a broadcast call (`0x144e12927 call 0x142302eb0`, or earlier calls), so RAX
  is stale call residue, not `new` — there is no return contract on either path.
- **Emulated values** (`0x144e12820` early-out): old=0/edx=-5 -> rax=-5 (`0x00000000fffffffb`); old=0/edx=-10 -> -10;
  old=0/edx=INT_MIN -> -2147483648; old=0/cap=100/edx=-5 -> -5; old=0/cap=-100/edx=5 -> -100;
  old=0/cap=-100/edx=-5 -> -100; old=999/cap=999/edx=2000 -> 999; old=50/edx=50 -> 50. Normal paths:
  old=100/edx=50 -> rax=`0x6000c100`; old=0/edx=50 gain=1 -> 0; old=500/cap=999/edx=2000 -> 0;
  old=100/edx=0 (COIN_ZERO) -> 0. Wrapper `0x144e12810` shows the same early-out RAX (-5 / -100) and stale normal
  values (`0x6000c100` / 0). The port's `_add_coin_helper` returns `new` (`0` on the negative early-outs /
  clamped value otherwise).
- **Caller observability**:
  - `add_coin_helper 0x144e12820` has exactly 1 direct `call rel32` site in `.text`: `0x144e09a84`, followed by
    `0x144e09a89 mov ebx, [rsi+0x234]` and `0x144e09a92 call 0x144e0b870` (overwrites RAX); RAX is never read.
    No 8-byte pointer constant to `0x144e12820` exists in the image.
  - Wrapper `0x144e12810` has 7 direct call sites: `0x144d1b3a2` (AddCoin thunk) and `0x144d2807e` (SetCoin thunk)
    restore registers and `ret`; `0x144d7252d` executes `xor al, al` (bool AL overwritten); `0x144dcc7ef` sets
    `rcx=rbx` and tail-`jmp`s `0x144d19300` (callee overwrites RAX without reading it); `0x144df3360` executes
    `inc [rbx+0x678]`, `setne al` (AL overwritten, later RAX overwritten by `call 0x144df6270`); `0x144df3556`
    overwrites RAX with `mov rax, [rdi+0x4b0]`; `0x144e2958a` overwrites RAX with `mov rax, [rbp+0x88]`.
  - `AddCoin 0x144d1b310` and `SetCoin 0x144d28010` are UHT exec thunks (`call 0x14149dd00` prologue, FFrame
    argument parsed by `0x1414d5550`/`0x1414d5580` into `[rsp+0x30]`/`[rsp+0x38]`, then the wrapper call followed
    only by epilogue + `ret`); the result-buffer argument (r8) is never written after the native call, i.e. a void
    UFUNCTION whose returned RAX is ignored by the UE script VM. Neither thunk has a direct `call rel32` site in
    `.text`; each has one 8-byte pointer constant in `.rdata` (`0x147919348 -> 0x144d1b310`, `0x147919b18 -> 0x144d28010`).
- Conclusion: the owner's informational note is accurate. No caller in the shipped exe (native direct callers or
  the UFunction VM entry points) observes the helper/wrapper RAX on the early-out or normal path; no port change is
  needed. `return_value_mismatches` in the adapted probe (`old0_neg5_noop`, `old0_to_neg10_noop_return`,
  `old0_to_intmin_noop_return`, `old0_cap100_to_neg5_noop_return`, `old0_neg_cap100_to_5_noop_return`) remain
  informational only and do not affect state, events, or the game's saved coin value.

## Handoff / Next steps

- Owner a37: final head `origin/agent-37/fix03` @ `0aafad13` was independently re-verified on my own RDP (Round 3 above: unmodified archived 197-case probe from a foreign CWD reproduces the committed results blob, unmodified `extra_m5_m6.py` 6/6, 237/237 edge probe, owner probe 200/0/1, `p07_validate --exe` PASS, fresh-build ctest scoring 4/4 + gameplay 22/22 + scoring_ui 4/4, cpp_probe pin, oracle/audit/corpus PASS, 15/15 report pins, RAX note confirmed non-blocking). No blocking finding.
- Helpers a13/a38/a43/a46/a5/a54/a56/a58: re-run against the exact pushed owner head `0aafad13` (not `fa616d3c`); expected `SUMMARY {'MATCH': 197} total 197` with the real IAT `_finite` hook. Round-2 notes still stand: agent-13's branch only needs the refreshed `analysis/gameplay/p16_agent5_extra_vectors.json` for compare:extra 72/72; agent-55 `ad053605` is a green alternative.
- Integration note: `0aafad13` is based on `fa616d3c` -> `a520f1f1`/`f585f5dc` (p95 candidate ancestry); integrator should merge as usual with fix07 (`86b62eb6` also updates the pre-existing agent52 literal-audit count 6 -> 7).
- Residual honest status: 1 `MODEL_ONLY` demo-build parameter case is unreachable in the shipping exe by design; all other differential cases match the exe-emulated behavior. Console/hardware execution of this scoring core is out of scope for fix03.
