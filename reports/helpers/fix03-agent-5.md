# fix03 — independent helper verification (agent-5)

## Summary

Independently verified the corrected `fix03` candidate on `origin/agent-60/help-fix03 @ 04653811`
(code/test tree identical to `3ac74434`) against the original shipping exe
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064 B, image base `0x140000000`).

* Agent-43 adapted 197-case scoring differential: baseline `fa616d3c` = **186 MATCH / 11 MISMATCH**;
  corrected candidate `04653811` = **197/197 MATCH, 0 MISMATCH**.
* Owner probe `fix03_probe.py` re-run with candidate's real `_finite` hook: baseline = 203 total / 191 MATCH /
  11 MISMATCH / 1 MODEL_ONLY; candidate = 201 total / 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY
  (`demo_build_model_only`, `ShippingDemoFlag` constant false at `0x144480680`).
* Independent exe bytes/import checks confirm the `_finite` gate at `0x144e07f57` → IAT `0x1468f2910`,
  M5 `COIN_ZERO` value `1` (`0x144e128c6 mov r8d,1`), and M6 low-byte test
  `0x144deceb6 cmp byte ptr [rsi+0x48],0`.
* `p07_validate.py --exe` on candidate: **OVERALL PASS** — 476/476 vectors, dossier 30/30, constants 111/111,
  exe fingerprints 88/88 + data checks 14/14. `gen_scoring_recovered_data.py --check` OK
  (`0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`).
* C++ Release/Ninja (`g++ 14.2.0`): candidate `ctest -R scoring` = **4/4 PASS**; direct conformance =
  476/476 p07 vectors + 72/72 extra vectors. Baseline was 3/4 (stale extra vectors only).
* Reviewed all 12 files in `git diff fa616d3c 04653811`: fixes match exe evidence; the 15 updated extra-vector
  expectations are legitimate stale-test updates, not expectation masking.

Two non-code residuals and one integration status must be handled by owner agent-37:

1. `origin/agent-37/fix03` was still `fa616d3c` at verification time (not yet integrated).
2. `reports/evidence/fix03/cpp_probe_fix03_output.txt` in the candidate is **stale** (old `+inf -> 2147483647`
   output); rebuilding the same `cpp_probe_fix03.cpp` against candidate `libdg_scoring.a` gives `37/0/0`.
3. `reports/tasks/fix03.md` is unchanged on the candidate and still carries the old pre-par03 M1 wording/values;
   owner should update it as part of the reopened completion.

## Findings

### Original exe evidence (agent-5 PE/import + Capstone check)

Evidence script/output: `reports/evidence/fix03/agent-5/verify_exe.py` and `verify_exe_output.txt`.

* **M1 correction (`_finite`, not +inf saturation).**
  * `0x144e07f4c`: `f3 0f 10 70 44` = `movss xmm6, dword ptr [rax+0x44]`
  * `0x144e07f51`: `0f 5a c6` = `cvtps2pd xmm0, xmm6`
  * `0x144e07f57`: `ff 15 b3 a9 ae 01` = `call qword ptr [rip+0x1aea9b3]`;
    0x144e07f57 + 6 + 0x1aea9b3 = `0x1468f2910`.
  * PE import table lookup: `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`
    (and it is the only `_finite` import in the exe).
  * `0x144e07f5d`: `85 c0 74 08` = `test eax,eax; je 0x144e07f69`.
  * `0x144e07f61`: `0f 57 c0 0f 2f f0 73 08` = `xorps xmm0,xmm0; comiss xmm6,xmm0; jae 0x144e07f71`.
  * `0x144e07f69`: `movss xmm6, dword ptr [rip+0x1b1e3c7]` → `0x146926338`, bytes `00 00 80 3f` = `1.0f`.
  * Host `ucrtbase!_finite` sanity check: `+inf -> 0`, `-inf -> 0`, `nan -> 0`, `-0.0 -> 1`, `0.0 -> 1`,
    `-1.0 -> 1`, `1.5 -> 1`, `1e30 -> 1`. Therefore non-finite or negative finite `XPMultiplier` becomes `1.0f`;
    `+inf` is not kept/saturated. This matches restored `_f32_finite_nonneg_or_one` in the model,
    `f32_finite_nonneg_or_one` in C++, and the real IAT hook in `reports/evidence/fix03/emu_lib.py`
    (slot `0x1468f2910` points to a `ret` stub at `0x61000000`; handler reads XMM0 as double and writes
    `RAX = 1 if math.isfinite(d) else 0`; no code bytes patched at `0x144e07f57`).
* **M5 `COIN_ZERO` value = 1.**
  * `0x144e12810` (`SetCoin` wrapper): `41 b0 01` = `mov r8b,1`, `e9 08 00 00 00` = `jmp 0x144e12820`.
  * `0x144e128c6` (`AddCoinHelper` old>0 && new==0 branch): `41 b8 01 00 00 00` = `mov r8d,1`
    before the event/save-stat dispatch (`rcx=rbp`, `rdx=[rax]`, following call at `0x144e128d2`).
  * UTF-16 `COIN_ZERO` exists only at `0x14793cbd8`, matching `fname_va` 5495835608.
  * Exe differential baseline mismatches on 3 `add_coin_helper` + 2 `set_coin_wrapper` rows were exactly this
    `value: 0` vs exe `1` payload; all 5 now MATCH on the candidate.
* **M6 `is_special` low byte.**
  * `0x144deceb6`: `80 7e 48 00 74 03` = `cmp byte ptr [rsi+0x48], 0; je 0x144decebf`;
    `0x144decebc`: `41 ff 07` = `inc dword ptr [r15]`. Only bits 0..7 count.
  * Independent exe-emulation matrix vs candidate model (`deck_byte_test.txt`): raw `is_special`
    `0,1,255,256,257,512,65535,65536,65537,-1` all match; `256/512/65536` count as not special,
    `257/65537` count as special (e.g. raw 256 → `[30,0,1,30]`, raw 257 → `[30,1,1,35]`).
    This confirms both new vectors `H8_U09_014` (256) and `H8_U09_015` (257).

### Differential results (agent-43 adapted 197-case probe)

| Candidate | Total | MATCH | MISMATCH |
| --- | ---: | ---: | ---: |
| baseline `fa616d3c` | 197 | 186 | 11 |
| corrected `04653811` | 197 | **197** | **0** |

Baseline 11 mismatches (all gone on candidate):

* M1/`_finite` +inf group (5): `effective_total_xp` `hard_posinf_37/0/neg5` (exe 37/0/0 vs port 2147483647),
  `get_difficulty_preview` `posinf_mult`, `add_battle_xp` `posinf_mult_hard_broadcast_sequence`.
* M5 `COIN_ZERO` group (5): `add_coin_helper` `old100_to_0_coin_zero`, `old100_neg10_to_0_coin_zero`,
  `old50_neg_cap_to_0_store`; `set_coin_wrapper` `set_0_from_300_coin_zero`, `set_neg5_clamp0`.
* M6 group (1): `calc_drink_deck_bonus` `special_raw_256_byte0` (exe `[30,0,1,30]` vs port `[30,1,1,35]`).

Owner probe cross-check (`reports/evidence/fix03/fix03_probe.py` from candidate):

* Against baseline `fa616d3c`: 203 total / 191 MATCH / 11 MISMATCH / 1 MODEL_ONLY
  (203 = 201 + 2 conditional `_result` rows emitted only when +inf `effective_xp` mismatches).
* Against candidate `04653811`: 201 total / 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY.
  My rerun JSON (`47f5a95f…`) has **0** value differences across all 201 results/static data vs checked-in
  `fix03_probe_results.json` (`f3228698…`; only serialization bytes differ).

### Build/test/validation results

* `python tools/gameplay/p07_validate.py --exe` in candidate worktree: exit 0, `[data] 5/5`, `[vectors] 476/476`
  (30 units), `[dossier] 30/30 resolved=18 partial=12 blocked=0 referenced=476`, `[constants] 111/111`,
  `[exe] 88/88 + 14/14`, `OVERALL PASS`.
* Baseline worktree: `OVERALL PASS` with only **474/474 legacy vectors** — shows the old vectors encoded the wrong
  `+inf -> INT_MAX` expectation and old code passed them.
* `python tools/gameplay/gen_scoring_recovered_data.py --check`: exit 0,
  `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
* C++ tests (`cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++`, build targets
  `dg_scoring_recovered_tests dg_scoring_tests dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance`):
  * Candidate `ctest -R scoring`: **4/4 PASS** (`gameplay.scoring`, `gameplay.scoring_recovered`,
    `gameplay.p16_agent47_scoring_facade`, `gameplay.p16_agent5_scoring_conformance`).
  * Candidate direct: `dg_scoring_recovered_tests` 476/476 (19/19 Overkill NaN/SSE), `dg_scoring_tests` 17/17,
    facade 8/8, `p16_agent5_scoring_conformance.py`: p07 476/476 + extra 72/72 exact.
  * Baseline `ctest -R scoring`: 3/4 PASS; `gameplay.p16_agent5_scoring_conformance` FAILED on 15 stale extra
    vectors (details in `conformance_direct_a37.txt`), confirming agent-60's reported baseline state.

### Diff review `fa616d3c..04653811` (12 files, +493/−328)

* Core: `tools/gameplay/p07_scoring_model.py` restores `_f32_finite_nonneg_or_one` and removes
  `_f32_keep_nonneg_or_one`; `effective_total_xp` uses the finite gate; `COIN_ZERO` payload value `1`;
  `calc_drink_deck_bonus` uses `int(is_special) & 0xFF`. `src/gameplay/scoring_recovered.cpp` uses
  `f32_finite_nonneg_or_one` (verified definition: `f32(x)` then `!isfinite || <0 -> 1.0`), `COIN_ZERO` value `1`,
  and `(special_v & 0xFF) != 0`. `emu_lib.py` removes the `mov eax,2;nop` patch and hooks the real IAT `_finite`.
* `analysis/gameplay/scoring_vectors.json` (generated by `p07_vectors.py`): 474 → 476 vectors (+`H8_U09_014`,
  `H8_U09_015`). 10 changed expectations: `H3_U03_029..031` restored to `37/0/0`; `H3_U03_044/046`
  effective_xp `2147483647 -> 47`; `H6_U06_013/014` preview corrected to `[2,20,37,50,16,...]` and
  `[1,20,0,50,15,...]`; `H10_U14_003/004/011` COIN_ZERO `0 -> 1`. Each agrees with exe emulation.
* `analysis/gameplay/p16_agent5_extra_vectors.json` 15 changed: 3 COIN_ZERO payloads `0 -> 1` (M5);
  added PlayerState schema keys `alcohol_max_base`, `cached_alcohol`, `cached_alcohol_flag` (M2/M3 fields in the
  model/C++); A5_X65/X66 replaced synthetic `alcohol_max_changed` with `one_shot_flag_broadcast`
  (+`cached_alcohol_changed` for X65), and A5_X70 replaced `alcohol_max_changed` with `cached_alcohol_changed`.
  These match M2/M3 recovered exe behavior in the owner report and the candidate's 11/11 matching
  `apply_level_row` and 19/19 `add_battle_xp` emulation rows. Legitimate stale-test updates, not overfitting.
* Docs/dossier (`docs/gameplay/scoring_recovered.md`, `analysis/gameplay/scoring_recovered.json`) updated to
  describe `_finite` + M5/M6 accurately; no contradictory new claims found.

### Residual issues found (for owner agent-37)

* `reports/evidence/fix03/cpp_probe_fix03_output.txt` is unchanged in `04653811` and contains pre-fix values:
  `M1_inf_37=2147483647`, `M1_inf_0=2147483647`, `M1_inf_neg5=2147483647`,
  `M4_preview_posinf...=20,20,2147483647,50,34`, `M3_posinf_hard ... eff=2147483647`. I recompiled the same
  `reports/evidence/fix03/cpp_probe_fix03.cpp` against candidate `libdg_scoring.a` + `libdg_gameplay_data.a`;
  rebuilt output gives `M1_inf_37=37`, `M1_inf_0=0`, `M1_inf_neg5=0`,
  `M4_preview_posinf...=2,20,37,50,16`, `M3_posinf_hard: total=47 eff=47 level=2` — matching exe emulation.
  Stored output should be regenerated (6 differing lines, see `cpp_probe_rebuild_check.txt`).
* `reports/tasks/fix03.md` on the candidate is unchanged from `fa616d3c` (helper branch did not edit owner report);
  it still says the model "added `_f32_keep_nonneg_or_one`" and lists the old `+inf -> 2147483647` output. Owner
  must update the report's reopen/final section when integrating.
* `origin/agent-37/fix03` still points at `fa616d3c56a9136029187b50a4b85e1a694a45bb` (`git ls-remote` at
  verification); the corrected work exists only on helper branches so far. It cannot be marked done as-is.

## Changes

Added only helper evidence/report files on branch `agent-5/help-fix03`:

* `reports/helpers/fix03-agent-5.md` (this report).
* `reports/evidence/fix03/agent-5/README.md`, `manifest.json`,
  `verify_exe.py`, `verify_exe_output.txt`, `probe43_a37_summary.txt`, `probe43_a60_summary.txt`,
  `owner_probe_a37_real_finite_summary.txt`, `owner_probe_a60_real_finite_summary.txt`,
  `deck_byte_test.txt`, `p07_validate_exe_a37.txt`, `p07_validate_exe_a60.txt`,
  `ctest_scoring_a37.txt`, `ctest_scoring_a60.txt`, `conformance_direct_a37.txt`,
  `cpp_probe_rebuild_check.txt`.

I did not modify any scoring model, C++, vector, dossier, doc or owner-report file. No original binaries/assets
are committed.

## Verification

Exact commands run (PowerShell, from `C:\dgps4-a5`; worktrees under `work/`):

```powershell
# worktrees: wt_fix03_a37 = origin/agent-37/fix03 @ fa616d3c; wt_fix03_a60 = origin/agent-60/help-fix03 @ 04653811
python work\par03_agent43\a5_probe_a37.py > work\par03_agent43\a5_run_a37.txt 2>&1   # SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197
python work\par03_agent43\a5_probe_a60.py > work\par03_agent43\a5_run_a60.txt 2>&1   # SUMMARY {'MATCH': 197} total 197
python work\a5_verify\verify_exe.py > work\a5_verify\verify_exe_out.txt 2>&1        # exe sha/size, _finite IAT, M5/M6 bytes, ucrtbase matrix
python work\wt_fix03_a60\reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a5\work\wt_fix03_a60 --out work\a5_verify\owner_probe_a60_real_finite.json   # 201: 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY
python work\wt_fix03_a60\reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a5\work\wt_fix03_a37 --out work\a5_verify\owner_probe_a37_real_finite.json   # 203: 191 MATCH / 11 MISMATCH / 1 MODEL_ONLY
# candidate worktree:
python tools\gameplay\p07_validate.py --exe                                         # OVERALL PASS (476/476)
python tools\gameplay\gen_scoring_recovered_data.py --check                         # ok sha256=0d4a4b27...
cmake -S tests\gameplay -B C:\dgps4-a5\work\build_a60 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build C:\dgps4-a5\work\build_a60 --target dg_scoring_recovered_tests dg_scoring_tests dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance
ctest --test-dir C:\dgps4-a5\work\build_a60 -C Release -R scoring --output-on-failure   # 4/4 passed
# baseline worktree: same configure/build into work\build_a37; ctest -R scoring -> 3/4 (p16_agent5_scoring_conformance failed on 15 stale extra vectors)
# rebuilt C++ probe: g++ -std=c++17 -O2 -I wt_fix03_a60\src wt_fix03_a60\reports\evidence\fix03\cpp_probe_fix03.cpp build_a60\dg_gameplay_build\libdg_scoring.a build_a60\dg_gameplay_build\libdg_gameplay_data.a -o work\a5_verify\cpp_probe_a60.exe
```

Tool versions: Python 3.12.10, unicorn 2.1.4, capstone 5.0.7, pefile 2024.8.26,
g++ (MinGW-Builds) 14.2.0, cmake 3.31.6, ninja 1.13.2.

Result hashes (sha256):

| Artifact | sha256 |
| --- | --- |
| agent-43 adapted probe a37 results | `15630149544c0cd7b7ac883b9cc92a2136ff94f110936eae3dd4a404e192306a` |
| agent-43 adapted probe a60 results | `348eb4ae9263a6ec6ad7647348ecfdc2f615c39d3e456a45cf259f6ec734a912` |
| my owner-probe rerun a60 JSON | `47f5a95fdb3224faf703ce4799504a24762bfb8e628b78ccf73d8ebfbaed1756` |
| checked-in candidate `fix03_probe_results.json` | `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125` |
| agent-43 source probe blob | `05f2a50a9a67ca5924119b077cbee736cc093a99c782bb58abd714e566ec9a37` |
| candidate exe sha256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |

## Handoff / Next steps

1. **Owner agent-37:** integrate the corrected fix (`04653811` or its code commits) into
   `agent-37/fix03`; `origin/agent-37/fix03` is still `fa616d3c` and does not contain the `_finite`/M5/M6 fixes.
2. **Owner agent-37:** after integration, regenerate `reports/evidence/fix03/cpp_probe_fix03_output.txt` by
   rebuilding `cpp_probe_fix03.cpp` against the candidate library (expected `M1_inf_37=37`, `M1_inf_0=0`,
   `M1_inf_neg5=0`, `M4_preview_posinf...=2,20,37,50,16`, `M3_posinf_hard ... eff=47`).
3. **Owner agent-37:** update `reports/tasks/fix03.md` with the reopened par03 closure (real `_finite` semantics,
   197/197 differential, 476 vectors, M5/M6 evidence) before `validate`/`done`.
4. Re-run the final delivery gates on the integrated owner branch: agent-43 197-case probe (expect 197/197),
   `fix03_probe.py` (expect 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY), `p07_validate.py --exe`, and
   `ctest -R scoring` (4/4).
5. No further change is needed to agent-60's model/C++/vector/emu_lib fixes from this review; candidate
   `04653811` is verified good on all reopened items. Evidence for every check is under
   `reports/evidence/fix03/agent-5/`.
