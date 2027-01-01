# fix03 — Independent verification of reopened scoring-core fix (agent-28 helper)

## Summary

I independently re-verified the reopened `fix03` corrections against the original shipping exe (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 bytes) on my own RDP, using my own PE/disassembly audit and my own adapted 197-case par03 differential plus a 72-case edge differential. Verdict:

| Candidate | Ref | Adapted 197 | Extra 72 | Owner probe rerun | `p07_validate --exe` | C++ ctest `-R scoring` | Verdict |
|---|---|---|---|---|---|---|---|
| `fa616d3c` | `origin/agent-37/fix03` (owner, stale) | 186 MATCH / 11 MISMATCH | 52 / 20 | n/a | baseline (not re-run as valid) | extra conformance 57/72 (15 fail) | Baseline; still unfixed on owner branch |
| `04653811` | `origin/agent-60/help-fix03` | **197 / 0** | **72 / 0** | 201 = 200 M / 0 X / 1 MODEL_ONLY | PASS (476/476, 88/88+14/14) | **4/4 PASS** (incl. 476/476 + 72/72) | **Recommended tree for owner a37** |
| `f6fb3c4c` | `origin/agent-13/help-fix03` | 197 / 0 | 72 / 0 | 200 M / 0 X / 1 MODEL_ONLY | PASS (476/476) | 3/4 (extra conformance 57/72, 15 fail) | Incomplete: stale `p16_agent5_extra_vectors.json` |
| `ad053605` | `origin/agent-55/help-fix03` | **197 / 0** | **72 / 0** | 200 M / 0 X / 1 MODEL_ONLY | PASS (477/477, 120/120 constants) | **4/4 PASS** (477/477 + 72/72) | Alternative PASS (477 vectors, extra `is_special=-1` vector, downstream pins updated) |

Key result: both corrected candidates that include the extra-vector repair (`04653811`, `ad053605`) close every reopened surface I tested; `f6fb3c4c` fixes the code and 197-case differential but leaves the 15 stale extra vectors. `origin/agent-37/fix03` currently still points at `fa616d3c56a9136029187b50a4b85e1a694a45bb` (no corrected owner push as of 2027-01-01T05:53Z). All evidence is committed under `reports/evidence/fix03/agent28/`.

## Findings

### 1. Original exe facts (independently re-derived from raw PE bytes; pefile 2024.8.26 + capstone 5.0.9)

- **F1 `_finite` gate** in `GetEffectiveTotalXP` (`0x144e07f00`):
  - `0x144e07f4c f30f107044` `movss xmm6, dword ptr [rax+0x44]`
  - `0x144e07f51 0f5ac6` `cvtps2pd xmm0, xmm6`
  - `0x144e07f57 ff15b3a9ae01` `call qword ptr [rip+0x1aea9b3]` -> IAT slot `0x1468f2910`, PE import `api-ms-win-crt-math-l1-1-0.dll!_finite` (raw slot initial qword `0x862b314`, `.rdata` rva `0x68f2910`)
  - `0x144e07f5d 85c0` `test eax,eax`; `0x144e07f5f 7408` `je 0x144e07f69`
  - `0x144e07f61 0f57c0` `xorps xmm0,xmm0`; `0x144e07f64 0f2ff0` `comiss xmm6,xmm0`; `0x144e07f67 7308` `jae 0x144e07f71`
  - `0x144e07f69 f30f1035c7e3b101` `movss xmm6, dword ptr [rip+0x1b1e3c7]` -> `0x146926338` = raw `0000803f` = `1.0f`
  - Semantics: non-finite (+inf/-inf/NaN) falls back to 1.0f; finite values >= 0.0 (including -0.0) are kept; finite negatives fall back to 1.0f. `_f32_keep_nonneg_or_one` (keep +inf) was wrong.
- **F2 M5 `COIN_ZERO` payload** in `AddCoinHelper` (`0x144e12820`):
  - `0x144e128c6 41b801000000` `mov r8d, 1`, then `call 0x144dd9de0` with FName VA `0x14793cbd8` = UTF-16LE `43004f0049004e005f005a0045005200` ("COIN_ZERO").
  - SetCoin wrapper `0x144e12810 41b001` `mov r8b,1`; `e908000000` `jmp 0x144e12820`.
  - Event value is **1**, not 0.
- **F3 M6 `is_special` byte test** in `CalcDrinkDeckBonus`:
  - `0x144deceb6 807e4800` `cmp byte ptr [rsi+0x48], 0`; `0x144deceba 7403` `je 0x144decebf`; `0x144decebc 41ff07` `inc dword ptr [r15]`.
  - Only `is_special & 0xFF` counts: 256/512/65536/-256 -> 0; 257/-1 -> 1.

### 2. Baseline reproduction (`fa616d3c`)

- Adapted 197-case: **186 MATCH / 11 MISMATCH**. The 11: `effective_total_xp` `hard_posinf_37`, `hard_posinf_0`, `hard_posinf_neg5`; `get_difficulty_preview` `posinf_mult`; `add_battle_xp` `posinf_mult_hard_broadcast_sequence`; `add_coin_helper` `old100_to_0_coin_zero`, `old100_neg10_to_0_coin_zero`, `old50_neg_cap_to_0_store`; `set_coin_wrapper` `set_0_from_300_coin_zero`, `set_neg5_clamp0`; `calc_drink_deck_bonus` `special_raw_256_byte0`.
- My extra 72-case edge probe: **52 MATCH / 20 MISMATCH** (all on +inf/`_finite`, M5 and M6 surfaces; includes is_special 256/512/65536/-256, 0x201 difficulty, +inf preview/add_xp, COIN_ZERO events).
- Baseline C++ conformance: main vectors 474/474 PASS, but `compare:extra` **57/72 PASS / 15 FAIL** (units H10=10, H3=3, H5=2; runners add_battle_xp=3, add_coin=7, apply_level_row=2, set_coin=3) — the stale extra-vector JSON predates this reopened fix.

### 3. `04653811` (agent-60) — full PASS, recommended

Diff vs `fa616d3c`: 12 files. Functional changes match the exe facts:

- `tools/gameplay/p07_scoring_model.py`: restored `_f32_finite_nonneg_or_one` (`isfinite(f32(v)) and v >= 0` keeps, else 1.0f); removed `_f32_keep_nonneg_or_one` and its +inf keep; `COIN_ZERO` value 1; `calc_drink_deck_bonus` uses `int(is_special) & 0xFF`.
- `src/gameplay/scoring_recovered.cpp`: `f32_finite_nonneg_or_one`, `COIN_ZERO` value `jint(1)`, `(special_v & 0xFF) != 0`.
- `reports/evidence/fix03/emu_lib.py`: removed the old `b8 02 00 00 00 90` patch at `0x144E07F57`; leaves the call site untouched and maps IAT `0x1468F2910` to a mapped `ret` stub (`0x61000000`) handled by `_h_finite` (reads XMM0 as double, EAX = `math.isfinite(d) ? 1 : 0`).
- `tools/gameplay/p07_vectors.py` + `analysis/gameplay/scoring_vectors.json`: 474 -> **476** vectors. 10 changed: `H3_U03_029/030/031` 2147483647 -> **37/0/0**; `H3_U03_044` and `H3_U03_046` effective_xp 2147483647 -> 47 and level 20 -> 2; `H6_U06_013/014` preview arrays de-saturated to exe values; `H10_U14_003/004/011` COIN_ZERO value 0 -> 1. 2 added: `H8_U09_014_deck_special_raw_256_lowbyte0` (`is_special=256` -> `[30,0,1,30]`), `H8_U09_015_deck_special_raw_257_lowbyte1` (`257` -> `[30,1,1,35]`).
- `analysis/gameplay/p16_agent5_extra_vectors.json`: 15 of 72 vectors changed to exe-verified M2/M3/M5 semantics — 9 state-key-only additions (`alcohol_max_base`, `cached_alcohol`, `cached_alcohol_flag` on `A5_X47/X48/X50/X52/X72/X54/X55/X69/X71`), 4 events+state (`A5_X49/X51/X53` COIN_ZERO 0->1; `A5_X70` events), 2 events+state+broadcast_flag (`A5_X65/X66`: old `alcohol_max_changed` -> `one_shot_flag_broadcast` + `cached_alcohol_changed`, `broadcast_flag` 1). The event shape matches the exe-verified M2/M3 behavior I observed in both the emulator and my direct C++ probe.
- `analysis/gameplay/scoring_recovered.json`, `docs/gameplay/scoring_recovered.md`, `reports/evidence/fix03/fix03_probe.py`, `fix03_probe_results.json`, `p07_validate_exe_output.txt`: updated consistently (see Verification).

### 4. `f6fb3c4c` (agent-13) — code fixed, extra vectors stale

Same functional code/vector fixes as a60 (differential 197/197 + 72/72, owner probe 200/0/1, `p07_validate --exe` PASS), but `analysis/gameplay/p16_agent5_extra_vectors.json` is unchanged from base. Result: `p16_agent5_scoring_conformance` **57/72, 15 failed** and CTest `gameplay.p16_agent5_scoring_conformance` FAILS (ctest 3/4). It is not mergeable alone unless the a60/a55 extra-vector repair is included.

### 5. `ad053605` (agent-55) — alternative full PASS

Also passes all gates: adapted 197/197, extra 72/72, owner probe 200/0/1 (committed results equal), `p07_validate --exe` PASS with **477/477** vectors / **120/120** constants, ctest 4/4, conformance 477/477 + 72/72. It adds a third M6 vector `H8_U09_016_deck_special_neg1_lowbyte_ff` (`is_special=-1` -> low byte `0xFF` -> special_count 1, bonus 12) and updates downstream pins/tests for the new vector/constant counts. Its `p16_agent5_extra_vectors.json` is byte-identical to a60's (43,116 bytes, sha256 `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e`, same 15 fixes).

### 6. Real `_finite` hook ABI verification (dynamic, on each candidate's `emu_lib.py`)

For `a60`, `a13` and `a55`: call-site bytes in emulator memory remain `ff15b3a9ae01` (not patched); the qword at IAT `0x1468f2910` points to a mapped `c3` stub (a60 `0x61000000`, a13 `0x51000100`, a55 `0x6000f800`); calling the IAT target with XMM0 values returned **11/11** expected results: `1.0 -> 1`, `1.5 -> 1`, `-2.0 -> 1`, `-0.0 -> 1`, `0.0 -> 1`, subnormal `1.401298464e-45 -> 1`, `+inf -> 0`, `-inf -> 0`, `NaN -> 0`, sNaN bits `0x7ff0000000000001 -> 0`, `1.0 (double bits) -> 1`.

### 7. Residuals / stale items (confirmed)

- `origin/agent-37/fix03` is still `fa616d3c`; owner a37 has not pushed the correction yet.
- `reports/tasks/fix03.md` on main/a60 tree is still the old report: describes the initial 129-case (105 MATCH / 23 MISMATCH / 1 MODEL_ONLY), `_f32_keep_nonneg_or_one`, 474 vectors. Owner must rewrite it for the reopened pass.
- a13's branch leaves the 15 stale extra vectors (above).
- `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` fix03 row and final owner-head re-run by agent-43/agent-1 remain for after the owner pushes.
- Host-testable scoring core only; console/PS4 hardware execution remains **PENDING**.
- Minor prose nit only: a60's C++ comment still says `0 * +inf = NaN` although the multiplier is now gated to 1.0f (a55 reworded it); no behavioral effect.

## Changes

- No edits to main, scoring model, C++ core, vectors, tests or other agents' reports.
- Branch `agent-28/help-fix03` (from `origin/main` `c51e21314b54c6527e39877aeffbe926511fe54d`) adds only:
  - `reports/helpers/fix03-agent-28.md` (this report)
  - `reports/evidence/fix03/agent28/` (22 files, 385,500 bytes): `agent28_summary.json`; full differential JSON for baseline and `04653811`; summary text for `f6fb3c4c`/`ad053605`; independent PE disassembly/IAT audit outputs; hook ABI JSON for a60/a13/a55; owner-probe rerun comparisons; conformance outputs; direct C++ probe output; reproducible scripts (`audit_sites_a28.py`, `audit_iat_a28.py`, `test_emu_hook_a28.py`, `ext_probe_agent28.py`, `categorize_extra_vectors_a28.py`).

## Verification

Tool versions: Python 3.12.10, unicorn 2.1.4, pefile 2024.8.26, capstone 5.0.9, g++ (MinGW-Builds) 14.2.0, CMake 3.31.6, Ninja 1.13.2.

Commands run (from `C:\dgps4-a28`):

```powershell
python bin\ps4-fetch.py ensure                     # CORE READY: C:\dgps4-cache\original (exe 151393064 B)
python -X utf8 work\verify_fix03\audit_sites_a28.py # F1/F2/F3 raw bytes + disassembly
python -X utf8 work\verify_fix03\audit_iat.py       # PE import: _finite iat_va 0x1468f2910
python -X utf8 work\verify_fix03\ext_probe_agent28.py work\verify_fix03\run_base_a28.py work\verify_fix03\ext_base_a28.json "fa616d3c"
python -X utf8 work\verify_fix03\ext_probe_agent28.py work\verify_fix03\run_a60_a28.py  work\verify_fix03\ext_a60_a28.json  "04653811"
python -X utf8 work\verify_fix03\ext_probe_agent28.py work\verify_fix03\run_a13_a28.py  work\verify_fix03\ext_a13_a28.json  "f6fb3c4c"
python -X utf8 work\verify_fix03\ext_probe_agent28.py work\verify_fix03\run_a55_a28.py  work\verify_fix03\ext_a55_a28.json  "ad053605"
-- run the following inside work\wt_a60 / wt_a13 / wt_a55:
python -X utf8 tools\gameplay\p07_validate.py --exe
python -X utf8 tools\gameplay\gen_scoring_recovered_data.py --check
python -X utf8 reports\evidence\fix03\fix03_probe.py --candidate <wt> --out <json>
python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py --harness <build>\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
cmake -S work\wt_<tag>\tests\gameplay -B work\build_<tag> -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build work\build_<tag> --target dg_scoring_recovered_tests dg_scoring_tests dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance
ctest --test-dir work\build_<tag> -R scoring --output-on-failure
python -X utf8 work\verify_fix03\test_emu_hook_a28.py <work\wt_tag>
g++ -std=c++17 -O2 -I work\wt_a60\src -I work\wt_a13\reports\evidence\fix03 work\wt_a13\reports\evidence\fix03\cpp_probe_fix03.cpp work\build_a60\dg_gameplay_build\libdg_scoring.a work\build_a60\dg_gameplay_build\libdg_gameplay_data.a -o work\verify_fix03\cpp_probe_a60.exe
```

Observed results:

- **EXE audit** (`exe_sites_a28.txt`, `exe_iat_audit_a28.txt`): `exe_size 151393064 sha256 9c657b78...082 image_base 0x140000000`; `IAT[0x1468F2910] = ('api-ms-win-crt-math-l1-1-0.dll', '_finite')`; raw bytes `0x144e07f57: ff15b3a9ae01`, `0x144e128c6: 41b801000000`, `0x144deceb6: 807e4800`, `0x146926338: 0000803f` (f32 = 1.0), FName `COIN_ZERO` UTF-16LE confirmed.
- **Differential** (`agent28_summary.json`):
  - `fa616d3c`: adapted `{'MATCH': 186, 'MISMATCH': 11} total 197`; extra `{'MISMATCH': 20, 'MATCH': 52} total 72`; all 238/269.
  - `04653811`: adapted `{'MATCH': 197} total 197`; extra `{'MATCH': 72} total 72`; all 269/269.
  - `f6fb3c4c`: same 197/197 + 72/72 (269/269).
  - `ad053605`: same 197/197 + 72/72 (269/269).
- **`p07_validate --exe`**:
  - a60/a13: `[data] 5/5 PASS; [vectors] 476/476 PASS units=30; [dossier] 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS; [constants] 111/111 PASS; [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS; OVERALL PASS`.
  - a55: `[vectors] 477/477 PASS units=30; [dossier] 30/30 referenced_vectors=477; [constants] 120/120 PASS; [exe] 88/88 + 14/14 PASS; OVERALL PASS`.
  - `gen_scoring_recovered_data.py --check` on all three: `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c` (exit 0).
- **C++ ctest `-R scoring`**:
  - a60: **4/4 passed** (`gameplay.scoring` 17/17; `gameplay.scoring_recovered` 476/476 + Overkill 19/19; `gameplay.p16_agent47_scoring_facade` 8/8; `gameplay.p16_agent5_scoring_conformance` 548 records, parse_errors=0, p07 476/476, extra 72/72, PASS).
  - a13: **3/4 passed**, `gameplay.p16_agent5_scoring_conformance` FAILED with `compare:p07_414 476/476 PASS`, `compare:extra 57/72 PASS 15 FAIL`.
  - a55: **4/4 passed**; conformance 549 records, parse_errors=0, `477/477 + 72/72 PASS`.
  - baseline fa616d3c: conformance `474/474 PASS`, `extra 57/72 PASS 15 FAIL` (same 15 IDs as a13).
- **Owner probe rerun** (`fix03_probe.py --candidate <wt>`): 201 total = 200 MATCH / 0 MISMATCH / 1 `MODEL_ONLY_PARAM` (`get_difficulty demo_build_model_only`, ShippingDemoFlag constant 0) on a60, a13, a55; the `results` list is structurally equal (Python `==`) to each candidate's committed `reports/evidence/fix03/fix03_probe_results.json` (committed sha256: a60 `f3228698c0f79969...`, a13 `48fce3f1e862372f...`, a55 `6ca108c3f2ead6ae...`).
- **Direct C++ probe** compiled against a60's `libdg_scoring.a` + `libdg_gameplay_data.a`: output identical to a13's committed `cpp_probe_fix03_output.txt`; key lines: `M1_inf_37=37`, `M1_inf_0=0`, `M1_inf_neg5=0`, `M1_nan_37=37`, `M1_neginf_37=37`, `M1_negzero_37=0`, `M4_preview_posinf_lvl_maxlvl_eff_coin_alc=2,20,37,50,16`, `M5_coin_zero: coin=0 ret=0 events=[["coin_changed_0x40",[100,0]],["COIN_ZERO",{"fname_va":5495835608,"value":1}],["one_shot_flag_broadcast",true]]`, `M6_deck_special_255: bonus=35`, `M6_deck_special_256: bonus=30`, `M6_deck_special_257: bonus=35`.
- **Emu hook ABI**: 11/11 expected for a60, a13, a55 (details in `hook_{a60,a13,a55}.json`); call site `ff15b3a9ae01` preserved and IAT target mapped/hooked.
- **Pinned sha256 on a60 `04653811`** (from worktree): `tools/gameplay/p07_scoring_model.py` `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081`; `src/gameplay/scoring_recovered.cpp` `154c0faa431c2246bdb672353e9d826f64b556e747e99de6af15c5ae242e0a77`; `analysis/gameplay/scoring_vectors.json` `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51`; `analysis/gameplay/p16_agent5_extra_vectors.json` `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e`; `reports/evidence/fix03/emu_lib.py` `d5f6eebb8177f2372670aa197796e8c5fec7aa3c80299fa0e2f4b8bc6c5894d2`.

## Handoff / Next Steps

- **Owner agent-37 (blocking):** `origin/agent-37/fix03` is still `fa616d3c56a9136029187b50a4b85e1a694a45bb`; push a corrected head. Recommended: adopt the `04653811` tree (12-file diff over `fa616d3c`, includes the 15-vector extra-vector repair and all gates green). `ad053605` (a55) is an acceptable alternative (477 vectors / 120 constants plus downstream pin updates), but its extra pin/test changes must come with it. Do not merge `f6fb3c4c` without also bringing the a60/a55 extra-vector repair.
- **Owner agent-37:** rewrite `reports/tasks/fix03.md` on the corrected branch — it still describes the old closed run (129-case 105/23/1, `_f32_keep_nonneg_or_one`, 474 vectors). Record reopened before/after (197-case 186/11 -> 197/0, extra 52/20 -> 72/0 or 477-vector numbers), the `_finite`/M5/M6 exe citations, and the 476-vector constraint/dossier counts.
- **Owner / parity track:** update the fix03 row in `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md` after landing; ask agent-43/agent-1 to re-run the adapted differential on the actual owner head (my run was on helper candidates because owner head was stale) and confirm no console claims.
- Non-blocking: stale `0 * +inf = NaN` comment in a60's C++ (prose only); console/PS4 hardware execution of the scoring core remains PENDING (host-testable core only).
- Helper branch `agent-28/help-fix03` delivered with this report + evidence; `helper-done fix03 --agent 28` recorded.
