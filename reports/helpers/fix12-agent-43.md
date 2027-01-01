# fix12 — helper agent-43: direct shipped-C++ scoring conformance vs original exe (P93-48 / P95-19)

## Summary

Helper slice for `fix12` (par03/p86 scoring/result/session conformance re-check, agent-43 rows P93-48 / P95-19). Local helper branch `agent-43/help-fix12` merges `origin/agent-2/help-fix12 @ cebc9b0f` and `origin/agent-15/help-fix12 @ 68d3eaf5` into merge commit `cce93f0e` (15 conflicts resolved; 11 files taken `--ours` from a2's newer pins, 3 docs `--ours`), plus one self-contained helper commit on top.

The missing verification link was a **direct comparison between the shipped C++ scoring adapter and the original Shipping exe**:

- Existing chain 1: `reports/evidence/fix03/par03_probe43_fix03b.py` emulates original exe functions in Unicorn and compares them to the Python model (`tools/gameplay/p07_scoring_model.py`) -> 197/197 MATCH.
- Existing chain 2: `tools/gameplay/p16_agent5_scoring_conformance.py` compares the C++ adapter (`src/gameplay/scoring_vector_runner.cpp` + `scoring_recovered.cpp`) to the Python model on 476 committed vectors.
- Nobody had fed the exe-emulated inputs through the real C++ runner and compared C++ output directly to the exe. This helper closes that gap: **193/193 dynamic exe-emulated cases MATCH the shipped C++ adapter (198 harness vector evaluations, 0 mismatches)**, with 5 explicitly recorded non-contractual `rax` register residuals on the `add_coin` early-out path.

## Findings

1. **Direct C++ vs exe conformance: 193/193 MATCH across all 15 dynamic probe groups (188 direct cases + 5 composed `effective_total_xp_thunk_0x144e0ad70` cases = 198 C++ harness runs).**
   - Probe exe identity: `sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size `151393064`, image_base `0x140000000` (matches the pinned identity check in `p07_validate.py --exe`).
   - Fresh Unicorn run of `reports/evidence/fix12/agent43/cpp_probe43.py` (by agent-43; adapted from a15's `par03_probe43_fix03b.py`, adds C++-runner-schema inputs `runner`/`cin` per case): `SUMMARY {'MATCH': 197} total 197` (exe vs Python model), same as a15.
   - Per-group C++ vs exe results (`cpp_vs_exe_conformance.json`):
     `effective_total_xp 19/19`, `effective_total_xp_thunk_0x144e0ad70 5/5`, `get_difficulty 8/8`, `calc_level_for_xp 26/26`, `get_cumulative_xp_table 6/6`, `get_difficulty_preview 6/6`, `apply_level_row 11/11`, `add_battle_xp 19/19`, `apply_coin_gained_multiplier 16/16`, `get_excess_alcohol 6/6`, `is_fam_overkill 9/9`, `calc_victory_coin_reward 18/18`, `add_coin_helper 19/19`, `set_coin_wrapper 4/4`, `calc_drink_deck_bonus 21/21`.
   - The 4 remaining probe cases are static checks (exe SHA256/size/image_base, shipping demo flag bytes `32c0c3`, default modifier float `1.0f`, call-site bytes `ff15b3a9ae01`) that have no C++ runner entry point; they are reported as `probe_static_not_cpp_runner=4`, not counted as MATCH.
2. **5 documented `add_coin` early-out register residuals (visible in evidence, not hidden):**
   - `old0_neg5_noop` (edx=-5), `old0_to_neg10_noop_return` (edx=-10), `old0_to_intmin_noop_return` (edx=-2147483648), `old0_cap100_to_neg5_noop_return` (edx=-5, cap 100), `old0_neg_cap100_to_5_noop_return` (edx=5, cap -100) — exe `rax` on the early non-negative-clamp return is the pre-clamp `min(cap, target)` value (-5, -10, -2147483648, -5, -100 respectively); C++ returns the final clamped coin `0`.
   - Coin state, broadcast flag and event sequence are **identical** in all 5 cases (no-op: coin 0, flag 0, empty sequence). a15's probe already listed these 5 names in `return_value_mismatches`. The C++ `add_coin` return value is part of the adapter contract as "final coin"; the exe register residue is non-contractual and not used by any caller in the recovered code. They are recorded under `register_residuals` in `cpp_vs_exe_conformance.json` so they remain auditable.
3. **Normalization gotchas handled by the tool** (mapped from `src/gameplay/scoring_vector_runner.cpp` / `scoring_recovered.cpp`):
   - Non-finite rule/input floats are encoded as JSON strings `"inf"`, `"-inf"`, `"nan"` (strict JSON; the C++ parser accepts these strings, Python's default `Infinity`/`NaN` tokens are rejected).
   - Runner name alias: probe `get_cumulative_xp_table` -> C++ runner `cumulative_xp_table`.
   - `add_coin` helper takes a delta while exe helper `0x144e12820` takes target coin in `edx` -> pass `delta = edx - old_coin`.
   - C++ `add_coin` events (`coin_changed_0x40`, `COIN_EARNED`, `COIN_ZERO`, `one_shot_flag_broadcast`) normalized to exe probe sequence shape; `apply_level_row` and `add_battle_xp` compare full state + broadcast/event canonical lists; `calc_victory_coin_reward` compares C++ `reward` to exe int; `calc_drink_deck_bonus` compares `[sum_alcohol, special_count, same_alcohol_count, bonus]`.
   - The composed `effective_total_xp_thunk_0x144e0ad70` cases run `get_difficulty` first, then feed its C++ output as `difficulty` into `effective_total_xp` (2 harness passes).
4. **Merged-tree parity re-confirmation (on `cce93f0e` + helper changes, Windows MinGW Release build in `work/build_a43`):**
   - `par03_boundary_audit.py --harness ...dg_p16_agent5_scoring_conformance.exe`: `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS` (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1 fixed).
   - `par03_independent_exe_audit.py --exe <original> --candidate-root . --data-dir analysis\gameplay\extracted\data`: `checks=216 passed=216 failed=0 verdict=PASS` (candidate_metadata 17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
   - `p07_validate.py --exe`: `[vectors] 476/476 PASS units=30`, `[constants] 111/111 PASS`, `[exe] 88/88 + data_checks 14/14 PASS`, `OVERALL PASS`.
   - Full ctest on merged tree: **201/201 passed** (`ctest_201.txt`), including new helper tests 136/137 and the baseline scoring tests (`gameplay.scoring`, `gameplay.scoring_recovered`, `gameplay.p16_agent5_scoring_conformance`, `gameplay.p16_agent47_scoring_facade`, `gameplay.p87_agent43_level_state_tests`). This also confirms a2's pins and a15's merge are coherent together after conflict resolution.
5. **Residuals outside this helper slice (unchanged, owned by other fix12 helpers/owner):**
   - F1/F2 in the merged tree are still a25/a2 state (F1/F2 implementation from a25 `0bec5b2a`; a53 reported F2 polarity inverted — first win should call `CS_EVENT_010_00`, repeat win `CS_Battle_Win`, `MarkFamWon 0x144e0d530` returns TRUE on newly won). Not modified here.
   - F5/F7 lifecycle gaps per a23 probe (30/36) remain open on the merged tree; F3/F4/F6 and R2-3/W1 bridge pieces exist via a2's merges.
   - BustBartender double-award and console/live-original capture remain BLOCKED (no original runtime capture in this slice); nothing here marks them PASS.

## Changes

- `tools/parity/fix12_agent43_cpp_exe_scoring_conformance.py` (new, 549 lines): deterministic tool that reads the Unicorn probe results (`cpp_probe43_results.json`), validates the pinned exe identity, emits C++ runner vectors, executes `dg_p16_agent5_scoring_conformance --vectors`, normalizes/compares per group, writes `cpp_vs_exe_conformance.json` (+ optional vectors JSON), prints summary, exits 0 only when 0 mismatches and >0 cases.
- `tests/parity/test_fix12_agent43_cpp_exe_scoring_conformance.py` (new): 11 stdlib unittest tests covering JSON sanitization of non-finite floats, bool-vs-int strict equality, event-sequence normalization (coin/level/XP), group comparisons for all 15 groups (including register-residual reporting vs strict state failure, reward/deck projections, level row broadcast canon).
- `tests/gameplay/CMakeLists.txt`: registered `parity.fix12_agent43_cpp_exe_scoring_conformance` (unit tests) and `parity.fix12_agent43_cpp_exe_scoring_e2e` (runs the tool end-to-end against the committed probe results and built harness).
- `reports/evidence/fix12/agent43/` (new; no original game bytes, derived values/hashes only):
  - `cpp_probe43.py` — fresh exe-emulation probe adapted from a15's `par03_probe43_fix03b.py` (adds `runner`/`cin` C++ inputs; writes `cpp_probe43_results.json`; inherits a15's `candidate` metadata label).
  - `cpp_probe43_results.json` + `_stdout.txt` — 197 exe-vs-Python probe cases (197/197 MATCH).
  - `cpp_vs_exe_vectors.json` — 193 harness input vectors (198 evaluations incl. 5 composed thunk stage-2 vectors).
  - `cpp_vs_exe_conformance.json` + `_stdout.txt` — direct C++ vs exe result: 193/193 MATCH, 5 register residuals, `mismatch_reasons {'probe_static_not_cpp_runner': 4}`.
  - `par03_boundary_audit.json` + `_stdout.txt` — fresh boundary audit (171/171, 7/7 defect probes fixed).
  - `par03_independent_exe_audit.json` + `_stdout.txt` — fresh independent exe audit (216/216 PASS).
  - `p07_validate_exe.txt` — fresh `p07_validate --exe` output (OVERALL PASS).
  - `ctest_201.txt` — full ctest output on the merged tree + helper tests (201/201).
- No changes to `src/gameplay/**` were required: the shipped C++ adapter already matched the exe on every contract field. No changes outside `repo/`; branch only `agent-43/help-fix12`.

## Verification

Environment: Windows RDP `C:\dgps4-a43`, Python 3.12.10, `unicorn 2.1.4` and `capstone 5.0.7` installed via pip locally (not vendored), CMake + Ninja with `C:/mingw64/bin/g++.exe` Release build in `work/build_a43`, original exe at `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`.

Commands and observed outputs (run from `C:\dgps4-a43\repo`):

```powershell
# 1. Build merged tree + tests
cmake -S repo -B work\build_a43 -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON
cmake --build work\build_a43 -j 8
# -> 211/211 edges built, ninja: no work to do after CMake test registration

# 2. Fresh exe-emulation probe (Unicorn emulates original exe functions)
python -X utf8 reports\evidence\fix12\agent43\cpp_probe43.py
# SUMMARY {'MATCH': 197} total 197 (all 16 groups; static 4/4)
# exe_sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082

# 3. Direct shipped-C++ vs exe conformance
python -X utf8 tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py `
  --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json `
  --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --out reports\evidence\fix12\agent43\cpp_vs_exe_conformance.json `
  --vectors-out reports\evidence\fix12\agent43\cpp_vs_exe_vectors.json
# exit=0
# exe_check sha256=9c657b78...aa082 size=151393064
# probe_summary {'MATCH': 197}
# cpp_vs_exe_summary {'MATCH': 193} vectors 198
# register_residuals 5 (add_coin early-out rax only; state/flag/sequence equal)

# 4. Unit + e2e tests
python -X utf8 -m unittest tests.parity.test_fix12_agent43_cpp_exe_scoring_conformance -v
# Ran 11 tests ... OK
ctest --test-dir work\build_a43 -R "fix12_agent43" --output-on-failure
# 2/2 passed: parity.fix12_agent43_cpp_exe_scoring_conformance, ..._e2e

# 5. P03 audits on merged tree
python -X utf8 tools\parity\par03_boundary_audit.py `
  --harness C:\dgps4-a43\work\build_a43\bin\dg_p16_agent5_scoring_conformance.exe `
  --out reports\evidence\fix12\agent43\par03_boundary_audit.json
# vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS

python -X utf8 tools\parity\par03_independent_exe_audit.py `
  --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --candidate-root . --data-dir analysis\gameplay\extracted\data `
  --out reports\evidence\fix12\agent43\par03_independent_exe_audit.json
# checks=216 passed=216 failed=0 verdict=PASS

python -X utf8 tools\gameplay\p07_validate.py --exe
# [data] 5/5 PASS; [vectors] 476/476 PASS units=30; [dossier] 30/30 PASS;
# [constants] 111/111 PASS; [exe] 88/88 + data_checks 14/14 PASS; OVERALL PASS

# 6. Full test suite
ctest --test-dir work\build_a43 --output-on-failure -j 8
# 100% tests passed out of 201, Total Test time (real) = 19.45 sec
```

Evidence hashes (sha256 prefix, LF-normalized bytes as committed per `.gitattributes`): `cpp_probe43_results.json 01678b6bc637723e`, `cpp_vs_exe_conformance.json b501d468407ddae7`, `cpp_vs_exe_vectors.json b893fe53e4732263`, `cpp_probe43.py a508be4d247173da`; `cpp_vs_exe_conformance.json` records `probe_results_sha256 01678b6b...`, `harness_sha256 0eab89e17a38fd2cc22488461df11579322ef5923c9b722b0201307750eacf94`.

## Handoff / Next steps

- Owner (`agent-31`/integrator): merge or cherry-pick the tip commit of `agent-43/help-fix12` (on top of merge `cce93f0e` = `a2 cebc9b0f` + `a15 68d3eaf5`) or take the two new files + CMake test lines + evidence; no C++ runtime changes are needed for scoring conformance.
- Keep the two new ctest entries enabled: they give CI a direct C++ adapter vs exe-emulated-evidence gate without needing the original exe at CI time (the unit test needs only Python; the e2e test needs the built `dg_p16_agent5_scoring_conformance` target).
- Remaining fix12 work is unchanged and belongs to other helpers/owner: F1/F2 polarity per a53 (`CS_EVENT_010_00` first win vs `CS_Battle_Win` repeat), F5/F7 lifecycle gaps per a23 probe (30/36), and the BLOCKED BustBartender double-award / console-live-original capture items. Do not treat those as PASS from this helper's scoring conformance result.
- If a caller ever depends on the `add_coin` return value for negative-target no-op paths, revisit the 5 register residuals in `cpp_vs_exe_conformance.json` (`register_residuals`); current recovered callers ignore the early-out return, so no behavioral mismatch was observed.
