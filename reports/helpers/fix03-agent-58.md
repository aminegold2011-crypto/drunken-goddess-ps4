# fix03 — Reopened scoring-core fix independent verification (agent-58 helper)

## Summary

Independent re-verification of the reopened fix03 scoring-core corrections on owner head
`origin/agent-37/fix03 @ 8a4bf1317a0d870c5e085b37bda5af19b97a8685` (parent `f8a5d236`, based on
`fa616d3c`), against the original shipping exe
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, image base
`0x140000000`). All work below was run on my own RDP (`C:\dgps4-a58`) using my own copies of the
Unicorn probe/emulator and my own PE/capstone anchor script; no owner evidence file was accepted
without re-running it.

Confirmed on `8a4bf131`:

- **Adapted 197-case agent-43 differential (independent Unicorn run): 197/197 MATCH, 0 MISMATCH**
  (baseline `fa616d3c`: 186 MATCH / 11 MISMATCH). The 11 baseline mismatches are exactly the three
  reopened defects: `+inf` XPMultiplier regression (`_finite` false so exe falls back to 1.0f:
  exe 37/0/0 vs port 2147483647 for `hard_posinf_37/0/neg5`, plus preview and add_battle_xp rows),
  M5 `COIN_ZERO` value exe 1 vs port 0 (5 rows), M6 `is_special` low byte 256 -> exe
  `[30,0,1,30]` vs port `[30,1,1,35]` (1 row).
- **Own extra 43-case edge probe beyond the 197: 43/43 MATCH** (17 `effective_total_xp` incl.
  +inf/-inf/NaN/-0.0/+0.0/max-f32/difficulty `0x101`/`0x1000001`; 14 `calc_drink_deck_bonus`
  raw `is_special` 0/1/255/256/257/511/512/0x10000/0x1000000/65537/-1/-256/0x1000001/0x7fffffff;
  8 `add_coin_helper` incl. more COIN_ZERO/cap cases; 4 `set_coin` wrapper cases).
- **Own PE/capstone anchor audit PASS**: `0x144e07f57` bytes `ff15b3a9ae01` = `call qword ptr
  [rip+0x1aea9b3]` -> `0x1468f2910` = PE import `api-ms-win-crt-math-l1-1-0.dll!_finite`; fallback
  `0x146926338` bytes `0000803f` = 1.0f; M5 `0x144e128c6` `41b801000000` `mov r8d, 1` and wrapper
  `0x144e12810` `41b001` `mov r8b, 1`; M6 `0x144deceb6` `807e4800` `cmp byte ptr [rsi + 0x48], 0`.
- **`p07_validate.py --exe`: OVERALL PASS** — 476/476 vectors, dossier 30/30, constants 111/111,
  exe 88/88 + data_checks 14/14, sha256/size/image_base verified.
- **C++ scoring chain (own g++ 15.2.0 build): all pass** — `dg_scoring_recovered_tests` 476/476 +
  19/19 Overkill, `dg_scoring_tests` 17/17, `dg_p16_agent47_scoring_facade_tests` 8/8,
  `dg_p16_agent5_scoring_conformance` 476/476 + extra 72/72 PASS, UI scoring tests 11/11, 2/2
  (96/476 slice), 2/2, 10/10; scoring `ctest` subset 8/8 (100%); **full project build (563 ninja
  steps) and full `ctest` 198/198 PASS (100%, 29.03 s)**.
- **Owner archived evidence reruns**: owner `fix03_probe.py` on `8a4bf131` = 201 cases, 200 MATCH /
  0 MISMATCH / 1 MODEL_ONLY (`get_difficulty demo_build_model_only`, shipped ShippingDemoFlag is
  constant 0), parsed-JSON-identical to checked-in `fix03_probe_results.json`; `extra_m5_m6.py`
  6/6 parsed-JSON-identical; `cpp_probe_fix03` CRLF-normalized byte-identical to checked-in output.
- Python scoring/result-UI tests pass; the only failures in the 543-test `tests/gameplay` run are
  3 pre-existing `test_p16_agent52_generated_data_literals` assertions expecting 6 `src/**/*.inc`
  while the tree has 7 (`scoring_recovered_data.inc` present at baseline `fa616d3c` too; unrelated
  to scoring).

No blocking defect found on `8a4bf131`; reopened fix03 acceptance is met for scoring core. Console
execution remains PENDING (host exe-emulation verification only).

## Findings

### 1. Source of truth anchors (original exe, own pefile + capstone)

Script `reports/evidence/fix03/agent-58/a58_exe_anchors.py` -> `a58_exe_anchors.json`
(sha256 `0af5274b696113ddacf3f65ccbe3ac685f4babcd14c87d2d7f5f5881eed7d065`). Exe sha256/size match
the pinned shipping exe above. Verified anchors:

| Item | VA | Bytes | Disassembly / meaning |
|---|---|---|---|
| M1 `_finite` call | `0x144e07f57` | `ff15b3a9ae01` | `call qword ptr [rip+0x1aea9b3]` -> target `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite` (PE import table lookup, matches IAT slot 0x1468f2910) |
| M1 fallback 1.0f | `0x146926338` | `0000803f` | f32 1.0 (loaded after `test eax,eax; je 0x144e07f69`) |
| M1 difficulty byte | `0x144e07f17` | `0fb6da` | `movzx ebx, dl` |
| M5 COIN_ZERO value | `0x144e128c6` | `41b801000000` | `mov r8d, 1` (AddSaveStat value) |
| M5 SetCoin wrapper | `0x144e12810` | `41b001` (in `41b001e9080000`) | `mov r8b, 1; jmp` |
| M6 deck special test | `0x144deceb6` | `807e4800` | `cmp byte ptr [rsi + 0x48], 0` (low byte only) |

Thus `_finite(+inf)=_finite(-inf)=_finite(NaN)=0` -> multiplier falls back to 1.0f, so hard +inf
must behave like 1.0x (no INT_MAX saturation); COIN_ZERO save-stat payload is 1; deck `is_special`
is an 8-bit test.

### 2. Adapted 197-case exe differential (own Unicorn runs)

Probe: `reports/evidence/fix03/agent-58/a58_probe197.py` (copy of agent-43 adapted probe, only
WORK/CAND paths changed to my RDP work dirs) with `par03_emu43.py` emulating the unmodified
original exe functions. Baseline run uses `a58_probe197_base.py` pointing at `work/a58_base`
(p07 model + level rows extracted from git `fa616d3c`). Raw results are in the evidence folder;
`a58_manifest.json` records script/source sha256 values and the caveat that the raw JSON
`candidate` label string is inherited from the agent-43 template (the authoritative candidate is
`8a4bf131`, model sha256
`6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081`, vectors sha256
`fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51`).

| Run | Summary | Non-MATCH |
|---|---|---|
| Baseline `fa616d3c` (model sha256 `58fd719f...`, 474-line vector era; probe rows from `fa616d3c`) | `{'MATCH': 186, 'MISMATCH': 11}`, total 197 | 11 rows listed below |
| Owner head `8a4bf131` | `{'MATCH': 197}`, total 197 | none (0 MISMATCH) |

The 11 baseline mismatches (exe-emulated vs port model), all fixed on `8a4bf131`:

- `effective_total_xp`: `hard_posinf_37` exe 37 / port 2147483647; `hard_posinf_0` exe 0 / port
  2147483647; `hard_posinf_neg5` exe 0 / port 2147483647.
- `get_difficulty_preview`: `posinf_mult` exe `[2,20,37,50,16,0,0,3,1,0,0,1]` / port
  `[20,20,2147483647,...,2147483647,...]`.
- `add_battle_xp`: `posinf_mult_hard_broadcast_sequence` exe total_xp 47, level 2, effective_xp 47,
  seq `["0x158","0xb0","0x148"]` / port level 20, effective_xp 2147483647,
  seq `["0x158","0xb0","0xc0","0x148"]`.
- `add_coin_helper`: `old100_to_0_coin_zero`, `old100_neg10_to_0_coin_zero`,
  `old50_neg_cap_to_0_store` — exe `stat COIN_ZERO 1` vs port `stat COIN_ZERO 0`.
- `set_coin_wrapper`: `set_0_from_300_coin_zero`, `set_neg5_clamp0` — exe `COIN_ZERO 1` vs port 0.
- `calc_drink_deck_bonus`: `special_raw_256_byte0` exe `[30,0,1,30]` vs port `[30,1,1,35]`.

Key post-fix rows on `8a4bf131`: `hard_posinf_37` = 37/37 (exe/port), `hard_posinf_0` = 0/0,
`hard_posinf_neg5` = 0/0; all 5 COIN_ZERO rows now emit value 1; `special_raw_256_byte0` =
`[30,0,1,30]` on both sides.

### 3. Own extra edge probe (43 cases, beyond the 197)

Script `a58_extra_probe.py` -> `a58_extra_probe_results.json`
(sha256 `19c8343457096dc3aa020e2b092fc59ed2d3fc19b2d55ff672f2caa57d2eb84e`), reusing `a58_probe197`'s
Unicorn setup: **SUMMARY `{'MATCH': 43}` total 43** (`effective_total_xp_extra` 17/17,
`calc_drink_deck_bonus_extra` 14/14, `add_coin_helper_extra` 8/8, `set_coin_wrapper_extra` 4/4).
Representative exe==port values:

- `effective_total_xp`: hard +inf with total 1 -> 1; total 2147483646 -> 2147483646; total
  2147483647 -> 2147483647; -inf -> 37 (fallback 1.0); NaN -> 37; +inf with difficulty `0x101`
  (low byte 1, not hard) -> 37; difficulty `0` -> 37; `0x1000001` -> 37; f32max*37 -> 2147483647;
  f32max*0 -> 0; 1e-45*37 -> 0; -1.0 fallback -> 37; -0.0*37 -> 0 (kept, not NaN, product -0.0
  floored to 0); +0.0*37 -> 0; 1.0*37 -> 37; 1.5*0 -> 0; normal difficulty with +inf multiplier
  ignored -> 37.
- `calc_drink_deck_bonus` (components alcohol 10 + alcohol 20 with raw `is_special`): raw 0 ->
  `[30,0,1,30]`; 1 -> `[30,1,1,35]`; 255 -> `[30,1,1,35]`; 256 -> `[30,0,1,30]`; 257 ->
  `[30,1,1,35]`; 511 -> `[30,1,1,35]`; 512 -> `[30,0,1,30]`; 0x10000 -> `[30,0,1,30]`; 0x1000000
  -> `[30,0,1,30]`; 65537 -> `[30,1,1,35]`; -1 -> `[30,1,1,35]`; -256 -> `[30,0,1,30]`; 0x1000001
  -> `[30,1,1,35]`; 0x7fffffff -> `[30,1,1,35]`. All match exe byte test.
- `add_coin_helper` extra: old 1 -> target -1 (neg target clamps to 0) emits coin 0, flag 1,
  `0x40[1,0]`, `COIN_ZERO 1`, `0xb0`; old 250 -> 0; old 10 -> cap-negative 0; old 10 -> cap 20
  target -50 -> 0; old 1 flag already 1 stays 1 (no second `0xb0`); old 0 -> 5 no COIN_ZERO; old 5
  -> 10 no COIN_ZERO; old 5 -> -3 -> 0 with COIN_ZERO. State/flag/event sequence/early-return all
  equal.
- `set_coin_wrapper` extra: set 1 -> 0, set 200 -> -3 clamps to 0, set 0 -> 0 (no COIN_ZERO),
  set 0 -> 25 (no COIN_ZERO) all match.

### 4. Source/vector audit on `8a4bf131`

- `git diff fa616d3c 8a4bf131` for scoring core is exactly the three corrections plus comments:
  C++ `f32_finite_nonneg_or_one` restored (`scoring_recovered.cpp:189`, used at `:735`) and
  `_f32_keep_nonneg_or_one` removed from both Python and C++; `COIN_ZERO` payload 1 at
  `scoring_recovered.cpp:1003` (model `p07_scoring_model.py:1263`); `(special_v & 0xFF) != 0` at
  `scoring_recovered.cpp:1143` (model `:1414`).
- `f8a5d236` vs agent-60 candidate `04653811` differs only in `reports/helpers/fix03-agent-60.md`
  (4 lines: 2+/2-); core blobs identical (`p07_scoring_model.py` blob `91222d9c...`,
  `scoring_recovered.cpp` blob `9332113b...`, `scoring_vectors.json` blob `2b03075d...`). The
  head commit `8a4bf131` changes 22 files over `f8a5d236` (8,481 insertions, 126 deletions) consisting of test/tool
  pin updates (476 vectors, `p16_agent4_result_ui_vectors.json`, `p16_agent57_cleanroom_inventory.json`,
  docs), new/refreshed evidence, C++ probe M5/M6 checks, and `reports/tasks/fix03.md`; the three core
  files are unchanged between `f8a5d236` and `8a4bf131`.
- Vectors/dossier (`a58_audit_vectors.py`): `scoring_vectors.json` 476 vectors / 30 units;
  `H3_U03_029..034` expected 37, 0, 0, 37, 37, 0; `H8_U09_014` = `[bonus 30, special 0, same 1,
  sum 30]`, `H8_U09_015` = `[bonus 35, special 1, same 1, sum 30]`; `H10_U14_003/004/011` carry
  `COIN_ZERO {"fname_va": 5495835608, "value": 1}`. All COIN_ZERO events in
  `scoring_vectors.json` (3) and `p16_agent5_extra_vectors.json` (3) have value 1 — no stale value 0.
  `scoring_recovered.json` dossier summary `{items:30, resolved:18, partial:12, blockers:15,
  vectors:476, vectors_referenced:476}`. No `_f32_keep_nonneg_or_one` references remain in
  `tools/` or `src/`.

### 5. Non-blocking residual (pre-existing, state/event-identical)

`add_coin_helper` early-out when old coin == 0 and target < 0: exe returns target in RAX
(`-5`/`-1`) while port returns 0; coin stays 0, flag unchanged, no events on both sides. Independently
reproduced with `a58_residual_earlyout.py` -> `a58_residual_earlyout_results.json`: `state_events_equal`
true for edx -5, -1, 0 (gain true/false), `ret_rax` equal only for edx 0 (0 vs 0). The 197-case
probe lists 5 such `old0_*` rows in `return_value_mismatches` while classifying state/event rows
MATCH, and baseline `fa616d3c` shows the identical list. Not a reopened-fix defect and no gameplay/state
effect; recorded for completeness (same as agent-38 note).

## Changes

- Added `repo/reports/evidence/fix03/agent-58/`:
  `a58_exe_anchors.py` + `a58_exe_anchors.json`, `a58_probe197.py` + `a58_probe197_base.py` +
  `par03_emu43.py`, `a58_owner_8a4bf131_results.json`, `a58_base_fa616d3c_results.json`,
  `a58_extra_probe.py` + `a58_extra_probe_results.json`, `a58_residual_earlyout.py` +
  `a58_residual_earlyout_results.json`, `a58_p07_validate_exe_output.txt`,
  `a58_p16_agent5_conformance.txt`, `a58_ctest_scoring_subset.txt`, `a58_ctest_full.txt` +
  `a58_ctest_full_summary.json`, `a58_cpp_probe_output.txt`, `a58_py_unittest_gameplay.txt`,
  `a58_manifest.json`.
- Added this report `repo/reports/helpers/fix03-agent-58.md`.
- No source/test files were modified by me; no files outside my branch/task scope were touched.

## Verification

Tool versions: Windows RDP `C:\dgps4-a58`; Python 3.12.10; unicorn 2.1.4; capstone 5.0.7; pefile
2024.8.26; cmake 4.5.0; ninja 1.13.2; g++ (MinGW-w64) 15.2.0; original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

Commands and observed results:

```text
python work\a58_par03\a58_exe_anchors.py
  -> a58_exe_anchors.json: sha256_matches_pin true; finite call target 0x1468f2910
     api-ms-win-crt-math-l1-1-0.dll!_finite; fallback 0x146926338=1.0f; M5 0x144e128c6
     mov r8d,1; wrapper 0x144e12810 mov r8b,1; M6 0x144deceb6 cmp byte ptr [rsi+0x48],0

python work\a58_par03\a58_probe197.py           (CAND=work\cand_fix03_a58 @ 8a4bf131)
  -> SUMMARY {'MATCH': 197} total 197; 0 non-MATCH

python work\a58_par03\a58_probe197_base.py      (CAND=work\a58_base @ fa616d3c)
  -> SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197

python work\a58_par03\a58_extra_probe.py
  -> SUMMARY {'MATCH': 43} total 43 (effective 17, deck 14, add_coin 8, set_coin 4)

python work\a58_par03\a58_residual_earlyout.py
  -> 4 rows: state_events_equal true all; ret_rax exe -5/-1 vs port 0 (non-blocking residual)

python tools\gameplay\p07_validate.py --exe   (in work\cand_fix03_a58)
  [data]      hashes 5/5 PASS
  [vectors]   476/476 PASS units=30
  [dossier]   items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS
  [constants] 111/111 PASS
  [exe]       sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
              sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
  OVERALL PASS

cmake -S work\cand_fix03_a58 -B work\build_a58_fix03 -G Ninja -DCMAKE_BUILD_TYPE=Release
      -DCMAKE_CXX_COMPILER=g++ -DDG_CXX_STANDARD=20
cmake --build work\build_a58_fix03 --target dg_scoring_recovered_tests dg_scoring_tests
      dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance dg_scoring_ui_tests
      dg_scoring_ui_recovered_tests dg_scoring_ui_p16_agent7_crosscheck
      dg_scoring_ui_p16_agent29_tests
  (earlier clang++ 18 attempt failed on an MSVC vcruntime.h deprecation include in
   src/video/host_sources.cpp; switched to g++ 15.2.0, no scoring compile issues)

dg_scoring_recovered_tests.exe
  scoring recovered conformance vectors: 476/476 matched (0 failed)
  scoring recovered Overkill NaN/SSE behavior checks: 19/19 passed
dg_scoring_tests.exe                      -> Summary: 17/17 tests passed, 0 failed checks
dg_p16_agent47_scoring_facade_tests.exe   -> Summary: 8/8 tests passed, 0 failed checks
dg_scoring_ui_tests.exe                   -> Summary: 11/11 tests passed, 0 failed checks
dg_scoring_ui_recovered_tests.exe         -> Summary: 2/2 tests passed, 0 failed checks;
                                             recovered_result_vectors_h8_h9_u12_u16_u18: 96/476 (deck=15 ...)
dg_scoring_ui_p16_agent7_crosscheck.exe   -> Summary: 2/2 tests passed, 0 failed checks
dg_scoring_ui_p16_agent29_tests.exe       -> Summary: 10/10 tests passed, 0 failed checks

python tools\gameplay\p16_agent5_scoring_conformance.py --harness ...dg_p16_agent5_scoring_conformance.exe
      --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
  [harness] exit=0 records=548 parse_errors=0
  [compare:p07_476] total=476 passed=476 failed=0 missing=0 extra=0 float_near_miss=0
  [compare:p07_476] PASS 476/476 exact expected conformance
  [compare:extra]  total=72 passed=72 failed=0 missing=0 extra=0 float_near_miss=0
  [compare:extra]  PASS 72/72 exact expected conformance
  [result] PASS

ctest --test-dir work\build_a58_fix03 -R ^gameplay\.(scoring|scoring_recovered|p16_agent47_scoring_facade|p16_agent5_scoring_conformance|scoring_ui|scoring_ui_recovered|scoring_ui_p16_agent7_crosscheck|scoring_ui_p16_agent29)$
  -> 100% tests passed out of 8 (8 passed, 0 failed, 8.53 s)

cmake --build work\build_a58_fix03   (full build, 563 ninja steps, g++ 15.2.0)
ctest --test-dir work\build_a58_fix03 --output-on-failure -j 4
  -> 100% tests passed out of 198 (198 passed, 0 failed, Total Test time (real) = 29.03 sec)
     (raw log: reports/evidence/fix03/agent-58/a58_ctest_full.txt)

python work\a58_owner_fix03\fix03_probe.py --candidate ...cand_fix03_a58 --out ...
  -> {"total": 201, "match": 200, "mismatch": 0, "other": 1}; parsed JSON equal true vs checked-in
python work\a58_owner_fix03\extra_m5_m6.py
  -> parsed JSON equal true vs checked-in (6/6); rerun sha256 86f21cdf...
g++ link of reports\evidence\fix03\cpp_probe_fix03.cpp against libdg_scoring.a + libdg_gameplay_data.a
  -> CRLF-normalized sha256 3d9de655... == checked-in cpp_probe_fix03_output.txt

python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
  -> vectors=476 unique_ids=476 runners=61 units=30; model_sha256=6cd566...; PASS
python tools\gameplay\p16_agent4_static_audit.py
  -> total: 366 checks, 0 failed
python tools\gameplay\gen_scoring_recovered_data.py --check
  -> ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c
python -m unittest tests.gameplay.test_p16_agent4_result_ui_audit tests.gameplay.test_p16_agent45_signed_number tests.gameplay.test_p16_agent57_cleanroom_audit
  -> Ran 45 tests ... OK (skipped=1)
python -m unittest <all 24 tests/gameplay/test_*.py modules>
  -> Ran 543 tests in 191.195s; FAILED (failures=3, skipped=2). All 3 failures are
     tests/gameplay/test_p16_agent52_generated_data_literals.py expecting summary files=6 /
     "PASS files=6" while the tree has 7 src/**/*.inc (the audit reports files=7, violations=0,
     all_ok true). The test file is byte-identical between fa616d3c and 8a4bf131 and fa616d3c
     already has the same 7 .inc files (including scoring_recovered_data.inc) -> pre-existing,
     unrelated to scoring/fix03. All other tests passed.
```

Note on `a58_probe197.py` / `par03_probe43_fix03b.py` portability: each hardcodes
`C:\dgps4-a58\...` paths for my RDP; the candidate model/vector pins and outputs are recorded in
`a58_manifest.json`. Owner's archived `par03_probe43_fix03b.py` still hardcodes
`C:\dgps4-a37\repo` (same nit agent-5 reported); patching only CAND reproduces the checked-in
197-case JSON exactly (parsed equality true).

## Handoff / Next steps

- Owner agent-37: `8a4bf131` passes independent reopened re-verification for M1 `_finite`/`+inf`,
  M5 `COIN_ZERO=1`, M6 `is_special & 0xFF`, vectors/tests/pins and `p07_validate --exe`; no scoring
  blocker found. Optional cleanups only (non-blocking): make archived
  `reports/evidence/fix03/par03_probe43_fix03b.py` CAND path repo-relative instead of
  `C:\dgps4-a37\repo`; update `tests/gameplay/test_p16_agent52_generated_data_literals.py`
  expected `.inc` file count 6 -> 7 (pre-existing drift, not fix03); optionally collapse the
  `add_coin_helper` old=0/target<0 early-out RAX difference (state/events already identical).
- Integrator/verifier: `8a4bf131` is consistent with M1-M4 fix03 baseline (`fa616d3c`) plus the
  three reopened corrections, has 197/197 MATCH on the adapted differential, and independently
  reproduces full `ctest` 198/198 PASS; PS4 console runtime remains PENDING (no console evidence
  claimed). Evidence is on my branch at `reports/evidence/fix03/agent-58/` with this report.
