# fix03 — agent-1 helper verification of reopened fix03 (agent-37 @ 8a4bf131)

## Summary

VERIFIED — independently re-ran and re-derived the evidence for the reopened
fix03 delivery at `origin/agent-37/fix03` @ `8a4bf1317a0d870c5e085b37bda5af19b97a8685`.
All checks below were executed on a read-only worktree
(`C:\dgps4-a1\work\fix03-verify`) checked out at that commit; my own evidence
was collected on branch `agent-1/help-fix03` under
`reports/evidence/fix03/agent-1/`. No source files were modified by this
helper work. Result: 0 MISMATCH on independent exe-anchored checks (200/200
comparable cases in the owner probe, 197/197 in the adapted agent-43 probe
against the unpacked original exe, plus 6/6 M5/M6 supplemental emulation
cases), full C++ suite and ctest pass (198/198), and the baseline `fa616d3c`
reproduces exactly 186 MATCH / 11 MISMATCH with only the port side changing.
Residual: 1 MODEL_ONLY case (`get_difficulty demo_build_model_only`, proven
unreachable by the ShippingDemoFlag constant in the exe) and PS4 console
execution remains PENDING (host verification only).

## Findings

Original exe under test:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
size 151393064, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

Independent exe anchor audit (`exe_anchor_audit.py`, 21/21 PASS, not derived
from any owner script):

- `0x144e07f57`: `ff15b3a9ae01` = `call qword ptr [rip+0x1aea9b3]` -> IAT slot
  `0x1468f2910`, imported from `api-ms-win-crt-math-l1-1-0.dll! _finite`.
  Fallback constant at `0x146926338` = `0000803f` (1.0f). Real
  `ucrtbase!_finite` returns 0 for +inf, -inf, NaN and 1 for finite floats
  (including -0.0 and 1e-45f32), matching the recovered
  `_f32_finite_nonneg_or_one` / `f32_finite_nonneg_or_one` predicate.
- `0x144e07f6d..0x144e07f71`: `test eax,eax; je ...; xorps xmm0,xmm0; comiss
  xmm6,xmm0; jae ...` confirms the gate accepts non-negative finite values and
  falls back to 1.0f otherwise.
- `0x144e128c6`: `41b801000000` = `mov r8d,1` before the `AddSaveStat` call
  (M5 `COIN_ZERO` payload value is 1, not 0). Wrapper `0x144e12810` sets
  `r8b,1`.
- `0x144deceb6`: `807e4800` = `cmp byte ptr [rsi+0x48],0` (M6 is_special is
  read as a byte, i.e. raw & 0xFF).
- `0x144480680` (ShippingDemoFlag): constant `xor al,al; ret`, so the demo
  branch used only by `get_difficulty demo_build_model_only` is unreachable in
  the shipping build.

Diff review (`fa616d3c..8a4bf131`) matches the claimed fixes: `+inf` -> `_finite`
fallback restored in `p07_scoring_model.py` and `scoring_recovered.cpp`;
`COIN_ZERO` value 0 -> 1 in both models; `is_special & 0xFF` in both models;
`emu_lib.py` now leaves call-site bytes unpatched and hooks IAT slot
`0x1468f2910` with a real C `ret` stub plus a `math.isfinite`-based handler.

## Changes

- Added `reports/evidence/fix03/agent-1/exe_anchor_audit.py` and
  `exe_anchor_audit.json` (21/21 independent exe anchor checks).
- Added `reports/evidence/fix03/agent-1/agent1_direct_probe.cpp` and
  `agent1_direct_probe_output.txt` (independent C++ API probe, 69/69 checks
  pass; compiled out-of-tree against `libdg_scoring.a` +
  `libdg_gameplay_data.a` from the candidate build).
- Added my independent re-run artifacts in
  `reports/evidence/fix03/agent-1/`: `a1_fix03_probe_results.json`,
  `a1_par03_agent43_results_fixed.json`,
  `a1_par03_agent43_results_baseline.json`, `a1_extra_m5_m6_results.json`,
  `a1_p07_validate_exe_output.txt`, `a1_cpp_tests_summary.txt`,
  `a1_ctest_summary.txt`, `a1_data_checks.txt`,
  `a1_cpp_probe_fix03_output.txt`, `a1_probe_baseline_stdout.txt`,
  `a1_probe_fixed_stdout.txt`, `evidence_hashes.json`.
- This report. No source or test files changed on `agent-1/help-fix03`.

## Verification

All commands run from the candidate worktree
`C:\dgps4-a1\work\fix03-verify` (commit `8a4bf131`) unless noted. Evidence
hashes are LF-normalized sha256 (see `evidence_hashes.json`).

1. Independent adapted agent-43 probe (extracted by me from
   `origin/agent-43/help-par03` @ `1eb287ab`; only `WORK`/`CAND` paths changed):
   - candidate `8a4bf131`: `SUMMARY {'MATCH': 197} total 197`, all 16 groups
     all-MATCH; results sha256 `1e4eabc59ca911e1969cf334f7e1b60c77b3c5f76af2635263351ae689a80bc0`.
   - baseline `fa616d3c`: `SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197`;
     results sha256 `46057dd36ee899e6732d10d3350e1854f3c467c6f467ae1cb02df4a7bbc21469`,
     row-for-row identical to agent-43's committed baseline.
   - `exe_emulated` values are identical between baseline and fixed (the
     original exe did not change), while exactly 11 `port_model` rows changed
     to agree: effective_total_xp 3 (+inf -> 37/0/0), get_difficulty_preview 1,
     add_battle_xp 1, add_coin_helper 3, set_coin_wrapper 2 (COIN_ZERO value
     1), calc_drink_deck_bonus 1 (raw 256 -> low byte 0). My fixed-probe rows
     are identical to the owner's committed result rows (owner file adds only
     candidate metadata fields).
2. Owner probe `python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a1\work\fix03-verify`:
   `total 201, match 200, mismatch 0, other 1` (MODEL_ONLY
   `get_difficulty demo_build_model_only`: exe 0, port 0). Output sha256
   `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125` equals
   the owner's committed `fix03_probe_results.json`.
3. Supplemental M5/M6 run `python extra_m5_m6.py`: `{'total': 6, 'match': 6,
   'mismatch': 0}` (special_raw 257/512/-1/65537; coin-zero payloads 1);
   output sha256 `1b5207ead82fece5129f26355ae609890540af3be6f6c6a2229898736c872de7`
   equals the owner's committed result.
4. `python tools\gameplay\p07_validate.py --exe`: OVERALL PASS — hashes 5/5,
   vectors 476/476 (units=30), dossier 30/30 (resolved 18 partial 12 blocked
   0), constants 111/111, exe 88/88 + data_checks 14/14; output sha256
   `a706cc531f56a91711c11d6ebcde527ba67fe5d03f9c7ca1868ff4fd737a0ecc` equals
   the owner's committed output.
5. Host build + tests (`cmake -S C:\dgps4-a1\work\fix03-verify -B
   C:\dgps4-a1\work\build-fix03 -G Ninja -DCMAKE_BUILD_TYPE=Release
   -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON`, `cmake --build ... -j 8`):
   - `dg_scoring_recovered_tests`: 476/476 vectors + 19/19 Overkill NaN/SSE.
   - `dg_scoring_tests`: 17/17. `dg_p16_agent47_scoring_facade_tests`: 8/8.
     `dg_scoring_ui_recovered_tests`: 2/2. `dg_scoring_ui_p16_agent7_crosscheck`: 2/2.
   - `p16_agent5_scoring_conformance.py --harness ... --extra-vectors`: 476/476
     and extra 72/72 exact, parse_errors=0, `[result] PASS`.
   - `ctest --test-dir C:\dgps4-a1\work\build-fix03 -j 8`: `100% tests passed,
     0 tests failed out of 198`.
   - `gen_scoring_recovered_data.py --check`: ok
     `src\gameplay\scoring_recovered_data.inc` sha256
     `0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
   - `p16_agent5_scoring_conformance.py --audit-corpus`: PASS (canonical
     sha256 `20fbaaa6...`, vectors=476, runners=61, units=30, model sha256
     `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081`).
   - `p16_agent4_static_audit.py`: total 366 checks, 0 failed.
   - `cpp_probe_fix03.cpp` rebuilt out-of-tree: output identical to owner's
     committed `cpp_probe_fix03_output.txt` (sha256 `3d9de655...`).
6. Independent direct C++ API probe (`agent1_direct_probe.cpp`, 69/69 PASS):
   f32 gate (+inf, -inf, NaN -> 1.0f; -0.0, +0.0, 1.5, FLT_MAX, denorm
   preserved; -2 -> 1.0f); effective_total_xp at total 37/0/-5 for
   inf/nan/neginf/negzero/0/1.5/neg2/1 and difficulty masks 0x101, 0x201,
   0xFFFFFF01 (Hard), 0x100/0x1ff (normal), rule=null, FLT_MAX saturating to
   2147483647; add_coin/set_coin reaching 0 emit COIN_ZERO with value 1
   (coin 50/100/300) and no-op emits no events; calc_drink_deck_bonus
   special_count/bonus for raw is_special 0,1,255,256,257,512,65536,65537,
   -1,0x1000000,0x1000001 match low-byte semantics.
7. `python -m pytest tests\gameplay -q`: 538 passed, 3 failed, 2 skipped. The
   3 failures are pre-existing in
   `tests/gameplay/test_p16_agent52_generated_data_literals.py` (expects 6
   generated gameplay `.inc` files but the tree has 7 including
   `p16_agent12_fam_levels_data.inc`); reproduced identically on the
   `fa616d3c` baseline worktree, so not caused by fix03 (owner notes fix07
   covers it).

## Handoff / Next steps

- Reopened fix03 fixes are independently confirmed correct against the
  original exe at `8a4bf131`; owner can close fix03 with this evidence.
- Residual non-blocking item: `get_difficulty demo_build_model_only` remains
  MODEL_ONLY because ShippingDemoFlag `0x144480680` is the constant
  `xor al,al; ret`; do not claim exe-differential coverage for the demo path.
- Console execution on PS4 hardware is still PENDING (this verification is
  host-side: original exe Unicorn emulation + native C++ build/tests).
