# fix03 — agent-46 helper: independent verification of reopened par03 scoring corrections

Branch: `agent-46/help-fix03` (base `origin/main` @ `c51e2131`). No production code was modified by this helper; this branch adds only independent evidence and this report.

Candidates reviewed:

- Baseline: `fa616d3c` (`origin/agent-37/fix03`; still the owner head at my last fetch on 2027-01-01).
- Candidate A: `04653811` (`origin/agent-60/help-fix03`).
- Candidate B: `ad053605` (`origin/agent-55/help-fix03`, one commit on top of `fa616d3c`).

Original executable (never committed): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`.

Tools: Python 3.12.10, capstone 5.0.7, unicorn 2.1.4, pefile 2024.8.26, g++ 14.2.0 (MinGW-w64), CMake 3.31.6, Ninja 1.13.2.

## Summary

The reopened M1/M4 (`_finite` gate), M5 (`COIN_ZERO=1`) and M6 (`is_special & 0xFF`) corrections are **real and independently confirmed from the shipping exe bytes** and by re-running the adapted 197-case exe differential myself. Candidate B (`ad053605`) is the only reviewed head that fixes the scoring core **and** keeps all downstream pins/tests green: 197/197 differential MATCH, `p07_validate --exe` OVERALL PASS (477/477 vectors, 120/120 constants, 88/88 + 14/14 exe checks), full CTest 22/22 PASS, and 56/56 selected Python unittests OK.

Candidate A (`04653811`) fixes the scoring core identically (197/197, 477/477) but leaves downstream pins stale: full CTest fails `gameplay.p16_agent45_signed_number` (`414 != 476`), and Python audits fail 7 tests (including `test_p07_crosscheck_is_exactly_frozen` and `test_recovered_sources_hashes_match`).

The owner branch `origin/agent-37/fix03` was still at the broken baseline `fa616d3c` at the time of writing; it should adopt `ad053605` (or cherry-pick it) and re-run the gates before `done`.

## Findings

### Exe anchors (independent script `reports/evidence/fix03/agent-46/verify_exe_a46.py`, output `exe_anchors_a46.txt`)

- `0x144e07f0f..0x144e07f97` (`effective_total_xp`):
  - `0x144e07f17 0fb6da movzx ebx, dl` / `0x144e07f44 8b9f50020000 mov ebx,[rdi+0x250]` / `test ebx,ebx` / `0x144e07f54 0f48de cmovs ebx,esi` (negative total clamps to 0).
  - `0x144e07f57 ff15b3a9ae01 call qword ptr [rip+0x1aea9b3]`; target slot = `0x144e07f57+6+0x1aea9b3 = 0x1468f2910`; PE import entry for `0x1468f2910` is `api-ms-win-crt-math-l1-1-0.dll!_finite` (real CRT `int _finite(double)`).
  - `test eax,eax; je 0x144e07f69` -> fallback `0x144e07f69 f30f1035c7e3b101 movss xmm6,[0x146926338]`, bytes at `0x146926338` are `0000803f` = `1.0f`. Thus `+inf`, `-inf`, NaN all become `1.0f`; the old "+inf kept -> INT_MAX" claim was a harness artifact from patching the call site.
  - Finite path: `xorps xmm0,xmm0; comiss xmm6,xmm0; jae 0x144e07f71` keeps finite `m >= 0` (including `-0.0`), negative finite falls back to `1.0f`.
  - Product path: `roundpd xmm3,xmm2,1` (floor), `minsd` with `2147483647.0`, `maxsd` with `0.0`, `cvttsd2si`. Hence `37 * (+inf -> 1.0f) = 37`, `0 * ... = 0`, `-5` clamped to `0`.
- M5 `AddCoinHelper` `0x144e12820`: `0x144e128c6 41b801000000 mov r8d, 1` before `call 0x144dd9de0` with FName at `0x14793cbd8` (`COIN_ZERO`); `0x14793cbf0` is `COIN_EARNED`. SetCoin wrapper `0x144e12810: 41b001 mov r8b,1; jmp 0x144e12820`. The event payload value is `1`, not `0`.
- M6 `CalcDrinkDeckBonus`: `0x144deceb6 807e4800 cmp byte ptr [rsi+0x48], 0` (only low byte of `is_special` at component `+0x48`).

### Differential (my own from-scratch run, not agent-60's script)

- `reports/evidence/fix03/agent-46/probe_runs_a46.json` records runs, hashes, groups and non-MATCH entries.
- Adapted agent-43 probe: `probe_a46.py` sha256 `ad569716...` (path/env indirection only; `par03_emu43.py` sha256 `355d95e0...`, 197 cases unchanged).
- Baseline `fa616d3c`: **186 MATCH / 11 MISMATCH** (`res_base_a46.json` sha256 `0784ddf9...`): 3 `effective_total_xp` +inf (`37/0/0` expected vs model `INT_MAX`), 1 `get_difficulty_preview` posinf, 1 `add_battle_xp` posinf, 3 `add_coin_helper` COIN_ZERO payload, 2 `set_coin_wrapper` COIN_ZERO payload, 1 `calc_drink_deck_bonus` `is_special=256`.
- Candidate A `04653811`: **197/197 MATCH**, 0 MISMATCH (`res_cand60_a46.json` sha256 `4d9515aa...`).
- Candidate B `ad053605`: **197/197 MATCH**, 0 MISMATCH (`res_cand55_a46.json` sha256 `75cddfc7...`); emulated exe outputs identical to candidate A.
- Owner probe `fix03_probe.py` on `ad053605`: 201 total = 200 MATCH / 0 MISMATCH / 1 `MODEL_ONLY_PARAM` (`demo_build_model_only`; shipped `ShippingDemoFlag` at `0x144480680` is constant `xor al,al; ret`, so the demo branch is unreachable). Output matches committed `reports/evidence/fix03/fix03_probe_results.json` semantically (`owner_probe_cand55_a46.json`).
- Probe caveat, identical on all three runs: `return_value_mismatches` lists 5 `add_coin_helper` no-op early-return cases (`old0_neg5_noop`, `old0_to_neg10_noop_return`, `old0_to_intmin_noop_return`, `old0_cap100_to_neg5_noop_return`, `old0_neg_cap100_to_5_noop_return`) where only the early-out `rax` register convention differs and is tracked separately from state/event MISMATCH status.

### Extra-vector expectations in `p16_agent5_extra_vectors.json`

- Candidate A and B carry identical extra-vector updates vs `fa616d3c`: 15/72 vectors changed.
- Independent exe replay of the changed inputs (`A5_X65`, `A5_X66`, `A5_X70`) through `Emu43` + `apply_level_row` / `add_battle_xp` reproduces the updated expectations:
  - `A5_X65`: fields `alcohol_max=99, lp=-2, max_lp=-2, trick_count=5, hand_limit=0, soul_capacity=11, soul_variety=12, flag=1, cached=99`; broadcasts `0xb0 {1}`, `0xa0 {0,99}`.
  - `A5_X66`: `alcohol_max=0, lp=1, max_lp=1, trick_count=0, hand_limit=4, soul_capacity=1, soul_variety=2, flag=1, cached=0`; only `0xb0 {1}`.
  - `A5_X70`: `total_xp=23, level=2, alcohol_max=16, cached=16`; broadcasts `0x158 34`, `0xa0 {0,16}`, `0x148 {1,2}` (events match updated `effective_xp_changed 34`, `cached_alcohol_changed [0,16]`, `level_changed [1,2]`).
- The other changes are 12 vectors gaining the M2/M3 state keys `alcohol_max_base`, `cached_alcohol`, `cached_alcohol_flag`, and `A5_X49/X51/X53` `COIN_ZERO` value `0 -> 1` (exe M5). Baseline conformance fails exactly these 15/72 (`H10=10, H3=3, H5=2`); candidate A/B pass 72/72.

### Downstream state of Candidate B `ad053605`

- C++ scoring: `dg_scoring_recovered_tests` 477/477 + Overkill 19/19; `dg_scoring_tests` 17/17; `dg_p16_agent47_scoring_facade_tests` 8/8; CTest `-R scoring` 4/4.
- Python conformance audit: 477 vectors, 61 runners, 30 units, canonical bytes 194505, canonical sha256 `b462f817...`, model sha256 `d7c2dfaa...` PASS; extra vectors 72/72.
- Pins updated consistently: `scoring_vectors.json` sha256 `bf73d2c8...` (289,056 B), `scoring_recovered.json` sha256 `5dbccc20...` (92,886 B), result-UI oracle/vectors (`e92fbc6e...`), cleanroom inventory (5dbccc20..., 92886), and dossier count 414 -> 477 in tests/static audit/tool pins. I verified the pinned hashes equal actual file hashes.
- Full CTest on candidate B: **22/22 PASS** (build all targets, `ctest --output-on-failure`).
- Full CTest on candidate A: **21/22**, fails `gameplay.p16_agent45_signed_number` (`AssertionError: 476 != 414`); candidate A also leaves the result-UI/cleanroom pins stale (7 failing Python tests vs 6 on baseline). Candidate B resolves all of them (56/56 selected unittests OK, 1 skipped).
- `p07_validate.py --exe` on `ad053605`: `[data] hashes 5/5`, `[vectors] 477/477`, dossier 30/30 (18 resolved/12 partial/0 blocked), `[constants] 120/120`, `[exe] 88/88 + 14/14`, **OVERALL PASS**; `gen_scoring_recovered_data.py --check` ok (`scoring_recovered_data.inc` sha256 `0d4a4b27...`).

## Changes

- Added `reports/helpers/fix03-agent-46.md` (this report).
- Added `reports/evidence/fix03/agent-46/verify_exe_a46.py`, `exe_anchors_a46.txt`, `probe_runs_a46.json`.
- No source, vector, or test file was edited by agent-46; all findings were verified on detached worktrees of the candidate commits.

## Verification

Commands (run from `C:\dgps4-a46\work\a46_fix03`, candidate worktrees created with `git worktree add`):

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

Observed results are listed under Findings/Summary; exact per-run JSON (groups, mismatches, hashes) is in `reports/evidence/fix03/agent-46/probe_runs_a46.json`.

## Handoff / Next steps

1. **Owner agent-37 (or integrator):** `origin/agent-37/fix03` is still `fa616d3c` as of my last fetch. Adopt/merge `origin/agent-55/help-fix03` @ `ad053605` (clean single commit on top of `fa616d3c`) rather than `04653811`, then update `reports/tasks/fix03.md` (M1 wording: real `_finite` fallback; M5 value 1; M6 low byte; vector count 477; 197/0 differential; CTest 22/22) and run `fleet-board.py done fix03 --agent 37`.
2. **Do not merge `04653811` as-is** unless its two stale-pin problems are additionally fixed (test 21 count and result-UI/cleanroom pins); `ad053605` already contains those fixes and identical scoring semantics.
3. Residual caveat to keep documented: `fix03_probe` `demo_build_model_only` is model-only (shipping `ShippingDemoFlag` is constant false), and the 5 no-op early-return `rax` convention discrepancies in the probe's `return_value_mismatches` list remain unchanged by these fixes.
