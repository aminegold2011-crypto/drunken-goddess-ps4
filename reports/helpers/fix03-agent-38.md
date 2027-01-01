# fix03 — helper agent-38 independent re-verification of the par03 corrections

## Summary

- Helper work on reopened board task `fix03` (par03 correction: real `_finite` gate / remove +inf regression, M5 `COIN_ZERO` value, M6 `is_special` low byte, independent re-run of agent-43's adapted 197-case original-exe-emulation differential).
- Reviewed the candidate prepared by helper agent-60 on branch `agent-60/help-fix03` at `046538116b8b05ac838e299887f47fa443bc7ed3` (owner base `fa616d3c56a9136029187b50a4b85e1a694a45bb`). Commits `3ac74434` and `60187dd4` have identical tree `01f8a49ed543df8c7ac82cd908e67fb108093f17`; `04653811` only fixes the LF-normalized SHA-256 of `fix03_probe_results.json` in agent-60's report (4 lines).
- Independently verified the original shipping executable bytes/imports (no repo exe): `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000`. All three par03 corrections are present in the exe bytes and confirmed by my own PE/capstone/import-table audit (8/8 anchors PASS).
- Independently re-ran agent-43's adapted 197-case differential with my own copy of the probe/emulator (real CRT `_finite` IAT hook at `0x1468f2910`, not the old byte patch):
  - baseline `fa616d3c`: 186 MATCH / 11 MISMATCH / 197 total (16 groups) — reproduced agent-43/agent-60's reopening result;
  - candidate `04653811`: 197 MATCH / 0 MISMATCH / 197 total, all 16 groups MATCH.
- Independently ran two additional checks of my own: a 67-case edge probe covering ±inf/NaN/-0.0 and raw `is_special` byte boundaries (baseline 43 MATCH / 24 MISMATCH; candidate 67/67 MATCH), and the owner probe `fix03_probe.py` with the real `_finite` hook (candidate 200 MATCH / 0 MISMATCH / 1 MODEL_ONLY; result rows identical to the candidate's committed `fix03_probe_results.json`).
- Reproduced all build/test gates on the candidate: `p07_validate.py --exe` OVERALL PASS (476/476 vectors, 30/30 dossier, 111/111 constants, 88/88 exe fingerprints + 14/14 data checks), `gen_scoring_recovered_data.py --check` ok, MinGW C++ build passes `dg_scoring_recovered_tests` (476/476 vectors + 19/19 Overkill NaN/SSE), `dg_scoring_tests` 17/17, `dg_p16_agent47_scoring_facade_tests` 8/8, conformance harness 476/476 + extra 72/72, `ctest -R scoring` 4/4.
- Verdict: no blocking issue found. The candidate's three fixes and the 15-vector stale-expectation repair are real and consistent with the original exe. One non-blocking residual observation (helper's incidental RAX on the old==0 negative-target early-out path) is documented under Findings. This branch contains helper evidence only; owner a37 / integrator decides adoption.
- No original game files or secrets were committed; evidence is scripts, derived values, and logs only (under `reports/evidence/fix03/agent38/`).

### Round 2 — independent re-verification of owner head `8a4bf131` (current verdict)

- Re-verified owner a37's new `agent-37/fix03` head `8a4bf1317a0d870c5e085b37bda5af19b97a8685` (merged into `agent-38/help-fix03` at merge commit `6d520ad3`; all fix03 files byte-identical to `8a4bf131`, and key probes also rerun on an exact detached `8a4bf131` worktree).
- **Verdict: PASS / no blocking issue found.** All par03 corrections and stale-pin refreshes are present and independently reproduced against the original exe:
  - 8/8 exe anchors PASS (IAT `0x1468f2910` = `_finite`, `1.0f` fallback `0x146926338`, M5 `COIN_ZERO` value 1, M6 byte compare `[rsi+0x48]`).
  - Adapted 197-case differential (real `_finite` IAT hook): **197/197 MATCH**, 16/16 groups, 0 MISMATCH; `results` rows identical to owner's committed `par03_agent43_results_fix03b.json` and to round-1 corrected candidate `04653811`.
  - Owner 201-case probe: **200 MATCH / 0 MISMATCH / 1 MODEL_ONLY** (`get_difficulty demo_build_model_only`, `ShippingDemoFlag` constant 0); rows identical to committed `fix03_probe_results.json`.
  - My own 67-case edge probe: **67/67 MATCH** (round-1 candidate also 67/67; baseline `fa616d3c` was 43/24), including raw `is_special` low-byte boundaries, ±inf/NaN/-0.0, `COIN_ZERO=1`.
  - Supplementary M5/M6 probe `extra_m5_m6.py`: **6/6 MATCH** (rerun with relocated candidate path).
  - `p07_validate.py --exe`: **OVERALL PASS** (476/476 vectors, 30/30 dossier, 111/111 constants, 88/88 + 14/14 exe checks; LF output sha `a706cc53...`); `gen_scoring_recovered_data.py --check` ok (`0d4a4b27...`); `--audit-corpus` PASS (476 vectors / 61 runners / canonical sha `20fbaaa6...`); `p16_agent4_static_audit.py` 366 checks 0 failed.
  - Fresh full MinGW/Ninja build (658 targets) + **full CTest 198/198 PASS** (includes scoring/scoring_recovered/p16_agent47/agent5 conformance/scoring_ui/recovered/agent7/agent29/agent45/agent57). C++ probes: `dg_scoring_recovered_tests` 476/476 + 19/19 Overkill, `dg_scoring_tests` 17/17, facade 8/8, UI 11/11, recovered 96/476 slice 2/2, agent7 crosscheck 121/121, agent29 10/10. `cpp_probe_fix03` rebuilt output byte-identical (LF-normalized) to committed (`3d9de655...`).
  - `pytest tests/gameplay`: **3 failed, 538 passed, 2 skipped, 599 subtests passed** — the 3 failures are pre-existing in `test_p16_agent52_generated_data_literals.py` (asserts 6 generated `*_data.inc` while repo has 7), reproduced on exact `8a4bf131`; owner report documents them as fixed on `fix07` (`86b62eb6`), not fix03 scope. No stale 414/474 vector pins remain in fix03-touched files.
  - All 15 file sha256 claims in `reports/tasks/fix03.md` match `git show 8a4bf131:<path>`. Vector diff `fa616d3c..8a4bf131`: 474 -> 476 (+2 new M6 vectors), 10 changed expectations exactly as described. Agent-43 harness diff: only candidate path/metadata changed, no case logic altered.
  - Round-2 evidence: `reports/evidence/fix03/agent38_r2/` (README + `sha256_manifest.txt`); report below retains round-1 detail as context.
  - Minor non-blocking note: owner's archived `par03_probe43_fix03b.py` hardcodes `CAND = Path(r"C:\dgps4-a37\repo")`; my parametrized copy was used for independent runs. Round-1 residuals (incidental add_coin early-out RAX; event-listener gating assumption; `demo_build` MODEL_ONLY) are unchanged.

## Findings

### Exe anchors confirmed independently (my own PE read / disassembly / import table)

| Surface | VA | Bytes observed | Meaning |
| --- | --- | --- | --- |
| effective XP conversion + `_finite` call | `0x144e07f51` / `0x144e07f57` | `0f 5a c6` (`cvtps2pd xmm0,xmm6`); `ff 15 b3 a9 ae 01` (`call qword ptr [rip+0x1aea9b3]`) | target `0x1468f2910`; IAT entry resolves to `api-ms-win-crt-math-l1-1-0.dll!_finite` |
| non-finite branch | `0x144e07f5d` / `0x144e07f5f` | `85 c0` (`test eax,eax`); `74 08` (`je 0x144e07f69`) | non-finite (`+inf`, `-inf`, NaN) falls through to 1.0f |
| fallback constant | `0x144e07f69` | loads f32 from `0x146926338` | `0x146926338` holds `00 00 80 3f` = `1.0f` |
| ordered >= 0 check | `0x144e07f61`..`0x144e07f67` | `0f 57 c0` (`xorps xmm0,xmm0`); `0f 2f f0` (`comiss xmm6,xmm0`); `73 08` (`jae 0x144e07f71`) | keeps finite values `>= 0.0` (`-0.0` included); finite negatives fall to 1.0f |
| `_finite` semantics | (UCRT call in anchor script) | `_finite(inf)`, `_finite(-inf)`, `_finite(nan)` return 0; finite doubles return 1 | confirms fallback set is exactly ±inf/NaN |
| M5 `COIN_ZERO` AddSaveStat value | `0x144e128c6` | `41 b8 01 00 00 00` (`mov r8d,1`) | follows `old>0 && new==0` gate at `0x144e128ad..0x144e128b3`; calls `AddSaveStat` `0x144dd9de0` with `r8d=1` |
| M5 SetCoin wrapper | `0x144e12810` | `41 b0 01 e9 08 00 00 00` (`mov r8b,1; jmp 0x144e12820`) | wrapper forces `broadcast_gain=1` and tail-jumps to the helper |
| M6 `is_special` gate | `0x144deceb6` | `80 7e 48 00` (`cmp byte ptr [rsi+0x48],0`) + `74 03` (`je ...`) | only low 8 bits of the component `is_special` member count |

The full machine-checked anchor list is `reports/evidence/fix03/agent38/exe_anchors_04653811.json` (`passed: 8, total: 8, all_pass: true`).

### Baseline mismatches reproduced on `fa616d3c` (my independent adapted 197-case run)

| Group / case | Exe emulated (real `_finite` hook) | Port `fa616d3c` |
| --- | --- | --- |
| `effective_total_xp` `hard_posinf_37` / `hard_posinf_0` / `hard_posinf_neg5` | `37` / `0` / `0` | `2147483647` / `2147483647` / `2147483647` |
| `get_difficulty_preview` `posinf_mult` | `[2,20,37,50,16,0,0,3,1,0,0,1]` | `[20,20,2147483647,50,34,3,2,7,19,3,2,5]` |
| `add_battle_xp` `posinf_mult_hard_broadcast_sequence` | total 47, level 2, eff 47, broadcast `0xb0`, `0x148=[1,2]` | total 47, level 20, eff 2147483647, broadcast `0xc0`, `0x148=[1,20]` |
| `add_coin_helper` `old100_to_0_coin_zero` / `old100_neg10_to_0_coin_zero` / `old50_neg_cap_to_0` | `COIN_ZERO` stat value `1` | stat value `0` |
| `set_coin_wrapper` `set_0_from_300_coin_zero` / `set_neg5_clamp0` | `COIN_ZERO` stat value `1` | stat value `0` |
| `calc_drink_deck_bonus` `special_raw_256_byte0` | `[30,0,1,30]` (bonus 30, special 0) | `[30,1,1,35]` (bonus 35, special 1) |

For comparison, `tools/gameplay/p07_scoring_model.py` and `src/gameplay/scoring_recovered.cpp` on `fa616d3c` had no `_finite` check (kept `+inf` in `effective_total_xp`), emitted `COIN_ZERO` value `0`, and tested the full-width `is_special` value; `reports/evidence/fix03/emu_lib.py` patched `0x144E07F57` with `mov eax,2; nop` which masked the +inf regression.

### Independent 67-case edge probe (my own cases, `fix03_agent38_extra_probe.py`)

- Baseline `fa616d3c`: 43 MATCH / 24 MISMATCH — `effective_total_xp` 5 mismatch (posinf/neginf/NaN/-0.0 across totals), `get_difficulty_preview` 2, `calc_drink_deck_bonus` 8 (raw `is_special` 255/256/257/511/512/65536/INT_MAX/negatives), `add_coin_helper` 6 (`COIN_ZERO` payload + negative targets), `set_coin_wrapper` 3.
- Candidate `04653811`: 67/67 MATCH (groups: effective 24, preview 6, deck 27, add_coin 7, set_coin 3).
- This independently exercises the boundary behavior beyond the 197 adapted cases: `is_special` low-byte wrap (256/512/65536 -> special 0; 257 -> special 1), ±inf/NaN/-0.0 multipliers, and `COIN_ZERO` payload value `1`.

### Candidate diff review (`fa616d3c..04653811`, 12 files, +493/-328)

- `tools/gameplay/p07_scoring_model.py`: single `_f32_finite_nonneg_or_one` (f32 then `isfinite && >= 0` else `1.0`); `COIN_ZERO` `value: 1`; `calc_drink_deck_bonus` counts `is_special & 0xFF`. Matches the exe ordering: f32 value converted to double, `_finite` tested first, then ordered `>= 0.0` (so `-0.0` is kept and finite negatives become `1.0`).
- `src/gameplay/scoring_recovered.cpp`: same finite/nonneg gate for `effective_total_xp`; `jint(1)` for `COIN_ZERO` value; `(special_v & 0xFF) != 0` for deck specials. Runs on the recovered int32 state + f32 multiplier path.
- `reports/evidence/fix03/emu_lib.py`: removed the `0x144E07F57` byte patch; leaves the exe call untouched, points IAT `0x1468F2910` at a `ret` stub (`0x61000000`) hooked by `_h_finite` reading XMM0 as double and writing EAX = `math.isfinite(d)`. Semantics match UCRT `_finite` for the f32-to-double values this call site passes.
- `tools/gameplay/p07_vectors.py` + `analysis/gameplay/scoring_vectors.json`: 474 -> 476 vectors; `H3_U03_029_effective_xp_hard_posinf_total37` / `H3_U03_030_..._total0` / `H3_U03_031_..._neg5` = 37/0/0 for +inf hard mult, `H10_U14_003_add_coin_clamp_zero` / `H10_U14_004_add_coin_zero_event` / `H10_U14_011_set_coin_negative_clamp0_event` `COIN_ZERO` value 1, new `H8_U09_014_deck_special_raw_256_lowbyte0` / `H8_U09_015_deck_special_raw_257_lowbyte1` (`bonus` 30/35, `special_count` 0/1); regenerated `scoring_recovered.json`, `docs/gameplay/scoring_recovered.md`, probe results, and `p07_validate_exe_output.txt`.
- `analysis/gameplay/p16_agent5_extra_vectors.json`: 15 of 72 vectors updated (independently diffed `fa616d3c` vs `04653811`): 3 `COIN_ZERO` values, stale state snapshots missing `alcohol_max_base`/`cached_alcohol`/`cached_alcohol_flag`, and old M2/M3 event expectations (`A5_X65`, `A5_X66`, `A5_X70`) replaced with the exe-verified `one_shot_flag_broadcast` / `cached_alcohol_changed` / `broadcast_flag: 1`. This fixes the baseline extra-vector conformance failure captured in my `conformance_baseline_fa616d3c.txt` log (`PASS 474/474`, `extra: 15/72 failed`, failed units `H10=10, H3=3, H5=2`); on the candidate the same harness passes `476/476` and `72/72`, and `ctest -R scoring` is 4/4 (my earlier-season baseline harness log is direct observed output from `work\fix03_owner` at `fa616d3c`; I did not rebuild a separate baseline CTest tree this season).
- Candidate file SHA-256 values match agent-60's report: `p07_scoring_model.py` `6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081`, `scoring_recovered.cpp` `154c0faa431c2246bdb672353e9d826f64b556e747e99de6af15c5ae242e0a77`, `emu_lib.py` `d5f6eebb8177f2372670aa197796e8c5fec7aa3c80299fa0e2f4b8bc6c5894d2`, `scoring_vectors.json` `fca682672d049ac408e2218db10a9cef68993b454fdc0169532e336b074d9c51`, `p16_agent5_extra_vectors.json` `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e`, `fix03_probe_results.json` `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125`.

### Non-blocking residual observations (pre-existing, not introduced by candidate)

- **Helper RAX on early-out (`return_mismatch: true`, status MATCH):** in 5 adapted-probe `add_coin_helper` cases where `old==0` and `min(cap, edx) < 0` (`edx=-5`, `-10`, `INT_MIN`, `-5` with cap 100, `5` with cap -100), the exe takes the `je 0x144e1292c` early-return path with `rax = min(cap, edx)` (the pre-`max(0)` value; disasm `0x144e12853 cmovl eax,edx; 0x144e1285c cmovg edi,eax; 0x144e1285f cmp esi,edi; je 0x144e1292c; ... ret`), so rax is negative (`-5`/`-10`/`-2147483648`/`-100`), while the port model/C++ return `new` = `0`. Coin value, broadcast flag, and stat events are identical (`old==0` emits no `COIN_ZERO`). On non-early paths rax is leftover from the last call, so the helper has no defined return contract; both baseline `fa616d3c` and candidate behave the same in the port. Worth a follow-up only if a caller consumes the wrapper/helper return value (port callers in `scoring_recovered.h` expose `int add_coin`/`set_coin`).
- **Event emission gating:** the exe issues `COIN_ZERO`/`COIN_EARNED` only after listener/rule lookups at `0x142f057b0`/`0x144de9ec0` resolve; the port model assumes a resolvable context and always emits. Pre-existing modeling convention in the 197-case probe; unchanged by this candidate.
- **`MODEL_ONLY_PARAM get_difficulty demo_build_model_only`:** the shipping exe's `ShippingDemoFlag` (`0x144480680`) is constant `xor al,al; ret` (0), so the port's `demo_build` parameter is unreachable in shipping. Accepted as model-only, consistent with agent-60's report.

## Changes

- This helper branch (`agent-38/help-fix03`) does not modify candidate source files. It adds only independent helper evidence and this report:
  - `reports/evidence/fix03/agent38/par03_probe43_agent38.py` + `par03_emu43.py`: my adapted 197-case probe and emulator with the real `_finite` IAT hook.
  - `reports/evidence/fix03/agent38/fix03_agent38_exe_anchors.py` and `exe_anchors_04653811.json`: PE/import/disasm anchor audit (8/8 PASS).
  - `reports/evidence/fix03/agent38/fix03_agent38_extra_probe.py` + `extra_67_baseline_fa616d3c.json` + `extra_67_cand_04653811.json`: 67-case edge differential (43/24 baseline -> 67/0 candidate).
  - `reports/evidence/fix03/agent38/a43_197_baseline_fa616d3c.json` and `a43_197_cand_04653811.json`: independent 197-case runs.
  - `reports/evidence/fix03/agent38/owner_probe_04653811.json`: my independent rerun of the owner probe in the candidate tree with the real hook.
  - `reports/evidence/fix03/agent38/p07_validate_exe_04653811.txt`, `gen_scoring_data_check_04653811.txt`, `ctest_04653811.txt`, `tests_recovered_04653811.txt`, `tests_scoring_04653811.txt`, `tests_facade_04653811.txt`, `conformance_04653811.txt`: captured command logs.
  - `reports/evidence/fix03/agent38/README.md`: file index.
  - `reports/evidence/fix03/agent38_r2/` (round 2): `README.md`, `sha256_manifest.txt`, `exe_anchors_8a4bf131.json`, `a43_197_8a4bf131.json` + `a43_197_exact_8a4bf131.json`, `extra_67_8a4bf131.json` + `extra_67_exact_8a4bf131.json`, `owner_probe_8a4bf131.json` + `owner_probe_exact_8a4bf131.json`, `extra_m5_m6_8a4bf131.json`, `cpp_probe_output_8a4bf131.txt`, `cross_compare.json`, `vector_diff_fa616d3c_8a4bf131.txt`, `harness_diff_agent43_vs_owner.txt`, `owner_report_hash_check.txt`, plus captured command logs (`p07_validate_exe*`, `gen_scoring_data_check*`, `audit_corpus*`, `static_audit*`, `conformance*`, `tests_dg_*`, `ctest_full*`, `pytest_tests_gameplay*`).
  - Round-2 branch history: merge commit `6d520ad3` merges owner `8a4bf131` into `agent-38/help-fix03` (fast-forward parent `b245953c`); the round-2 commit on top adds only `reports/evidence/fix03/agent38_r2/**` and this report update.
  - `reports/helpers/fix03-agent-38.md`: this report.
- Evidence files are derived outputs only (no exe bytes, no original game media). Both run JSONs record `exe_sha256` `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

## Verification

Environment on fresh RDP `C:\dgps4-a38` (original cache restored with `python bin\ps4-fetch.py ensure`): Python 3.12.10, unicorn 2.1.4, capstone 5.0.7, pefile 2024.8.26, MinGW g++ 14.2.0, cmake 3.31.6, ninja 1.13.2. Candidate worktree `C:\dgps4-a38\work\fix03_a38cand` at `04653811`; baseline worktree `C:\dgps4-a38\work\fix03_owner` at `fa616d3c`.

Commands and observed results:

1. `python C:\dgps4-a38\work\a38probe\par03_probe43_agent38.py C:\dgps4-a38\work\fix03_owner C:\dgps4-a38\work\a38probe\run2\a43_197_baseline_fa616d3c.json`
   - `SUMMARY {'MISMATCH': 11, 'MATCH': 186} total 197`; 11 mismatches listed in Findings; result JSON sha256 `2396a8f78646ff3b0808eb36e00108257e39719c6069c8368a4c7b347a045bfe`.
2. `python C:\dgps4-a38\work\a38probe\par03_probe43_agent38.py C:\dgps4-a38\work\fix03_a38cand C:\dgps4-a38\work\a38probe\run2\a43_197_cand_04653811.json`
   - `SUMMARY {'MATCH': 197} total 197`; 16/16 groups MATCH; result JSON sha256 `6f25222ea7da1d953ad34cd3c864caa1c1f2a4b991c87587d5083678b1b08796`.
   - Note: 5 `add_coin_helper` rows carry probe note-only `return_mismatch: true` (see residual observation); they do not affect state/event MATCH status.
3. `python C:\dgps4-a38\work\a38probe\fix03_agent38_exe_anchors.py C:\dgps4-a38\work\a38probe\run2\exe_anchors_04653811.json`
   - `passed: 8, total: 8, all_pass: true`; sha256 `47b57b8e08a9dc840ecac9a1a541434665d6a98c2721942b4d3357ac9e020a99`.
4. `python C:\dgps4-a38\work\a38probe\fix03_agent38_extra_probe.py C:\dgps4-a38\work\fix03_a38cand` (output moved to `run2\extra_67_cand_04653811.json`)
   - `SUMMARY {'MATCH': 67} total 67`; baseline JSON `27eace80b6d9218646677f103dc4d2d43db541ce1d272355d635db2456655383` (`{'MISMATCH': 24, 'MATCH': 43}`), candidate JSON `275bccebb290450502e8d11f0ce886330d000fc374a09354fc7c387c8ce365ed`.
5. `python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a38\work\fix03_a38cand --out C:\dgps4-a38\work\a38probe\run2\owner_probe_04653811.json`
   - `{"total": 201, "match": 200, "mismatch": 0, "other": 1}`; only `MODEL_ONLY_PARAM get_difficulty demo_build_model_only`; all 201 `results` rows and `static` are identical to the candidate's committed `fix03_probe_results.json` (`f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125`) — only serialization differs (my rerun sha256 `47f5a95fdb3224faf703ce4799504a24762bfb8e628b78ccf73d8ebfbaed1756`).
6. `python tools\gameplay\p07_validate.py --exe` (in candidate worktree)
   - `[vectors] 476/476 PASS units=30`; `[dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS`; `[constants] 111/111 PASS`; `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS` (`sha256=9c657b78...aa082 size=151393064 image_base=0x140000000`); `OVERALL PASS`.
7. `python tools\gameplay\gen_scoring_recovered_data.py --check`
   - `ok src\gameplay\scoring_recovered_data.inc sha256=0d4a4b27d60802e9272001d485b19eb97d1f7efe33b2d35fc44861616e91f20c`.
8. C++ configure/build with MinGW: `cmake -S C:\dgps4-a38\work\fix03_a38cand\tests\gameplay -B C:\dgps4-a38\work\build_fix03_a38cand -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++` then `cmake --build ... --target dg_scoring_recovered_tests dg_scoring_tests dg_p16_agent47_scoring_facade_tests dg_p16_agent5_scoring_conformance`
   - `dg_scoring_recovered_tests.exe`: `scoring recovered conformance vectors: 476/476 matched (0 failed)` and `Overkill NaN/SSE behavior checks: 19/19 passed`.
   - `dg_scoring_tests.exe`: `Summary: 17/17 tests passed, 0 failed checks`.
   - `dg_p16_agent47_scoring_facade_tests.exe`: `Summary: 8/8 tests passed, 0 failed checks`.
   - `python tools\gameplay\p16_agent5_scoring_conformance.py --harness ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json`: `exit=0 records=548 parse_errors=0`; `PASS 476/476`; `PASS 72/72`; `[result] PASS`.
   - `ctest --test-dir C:\dgps4-a38\work\build_fix03_a38cand -R scoring --output-on-failure`: `100% tests passed, 0 tests failed out of 4` (scoring, scoring_recovered, p16_agent47_scoring_facade, p16_agent5_scoring_conformance).
9. Candidate worktree remained clean after the runs (`git status --short` empty before staging this branch's evidence).

## Handoff / Next steps

- **Round 2 (current):** owner head `8a4bf131` (already adopted agent-60's `04653811` corrections plus 476-vector pin refresh) is independently verified green by agent-38: 197/197 adapted differential, 200/0/1 owner probe, 67/67 extra edge probe, 6/6 M5/M6 probe, 8/8 exe anchors, `p07_validate --exe` PASS, full CTest 198/198, and `pytest tests/gameplay` matching the owner's documented 3 pre-existing `p16_agent52` failures. No blocking issue found; ready for owner/integrator closure of `fix03` round 2.
- Optional non-blocking follow-ups (unchanged): (a) mirror or document the helper's incidental early-out RAX (`min(cap, edx)` when `old==0` and target clamps to 0) in `_add_coin_helper`/`add_coin_helper`; (b) make owner's `par03_probe43_fix03b.py` accept a candidate path argument instead of hardcoding `C:\dgps4-a37\repo`; (c) the 3 `test_p16_agent52_generated_data_literals.py` failures are tracked on `fix07` `86b62eb6` (6 -> 7 includes) and untouched here.
- No source or data changes were made by agent-38 in either round; all files under `reports/evidence/fix03/agent38/`, `reports/evidence/fix03/agent38_r2/` and this report are on `agent-38/help-fix03` for the owner/integrator to keep or reference.
