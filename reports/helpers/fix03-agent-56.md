# fix03 — helper agent-56: independent re-verification of reopened scoring core corrections (`_finite`, M5, M6)

## Summary

Independent re-run and review of the reopened fix03 corrections on owner
`agent-37/fix03` (`8a4bf131` first, then the pushed head `0aafad13`
`0aafad13055789a4ca2dc5d5458b7ad8a1e9d207`, tree
`8aa420228325462dc7f46cd4884a7d66cfa86cac`; delta `8a4bf131..0aafad13` touches
only `reports/evidence/fix03/par03_probe43_fix03b.py` and
`reports/tasks/fix03.md`). All work was done on my own fresh RDP (`C:\dgps4-a56`)
against a freshly fetched original exe (`C:\dgps4-cache\original`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, image base `0x140000000`) and a fresh out-of-tree CMake/Ninja
build (g++ 15.2.0).

Verdict: **PASS** — every reopened acceptance item reproduced independently;
no blocking finding. **0 MISMATCH** on the adapted 197-case exe differential
(`fa616d3c` baseline 186 MATCH / 11 MISMATCH), real `_finite` gate restored,
M5 (`COIN_ZERO` value 1) and M6 (`is_special & 0xFF`) closed with vectors,
`p07_validate --exe` PASS, C++ tests / full ctest 198/198 PASS. Console/PS4
hardware execution of the scoring core remains PENDING (host-only verification,
same as owner). Two non-blocking notes are recorded under Findings.

## Findings

### Original-exe anchors independently confirmed (own PE mapping + Capstone)

`reports/evidence/fix03/agent56/verify_exe.py` -> `verify_exe_output.txt`:

* `0x144e07f57` bytes `ff15b3a9ae01` = `call qword ptr [rip+0x1aea9b3]` ->
  target `0x1468f2910`, resolved through the PE import table to
  `api-ms-win-crt-math-l1-1-0.dll!_finite`; fallback `1.0f` at `0x146926338` =
  `0000803f`; `0x144e07f5d test eax,eax; je 0x144e07f69`, then
  `0x144e07f61 xorps/comiss/jae` keeps finite `>= 0` (incl. `-0.0`).
* `0x144e128c6` bytes `41b801000000` = `mov r8d,1` (COIN_ZERO `AddSaveStat`
  value); `0x144e12810` bytes `41b001e908000000` = `mov r8b,1; jmp 0x144e12820`
  (`SetCoin` wrapper calling the same helper at `0x144e12820`).
* `0x144deceb6` bytes `807e48007403` = `cmp byte ptr [rsi+0x48],0; je +3`
  (`is_special` low-byte gate).
* `0x144480680` bytes `32c0c3` = `xor al,al; ret` (ShippingDemoFlag constant 0,
  justifying the single MODEL_ONLY demo_build case).
* Host CRT check: `ucrtbase.dll!_finite(1.5/0.0/-0.0/-2.0)=1`,
  `_finite(+inf/-inf/nan)=0`.

### Direct emulation probe of the `_finite` gate (own script)

`reports/evidence/fix03/agent56/direct_finite_probe.py` runs the unmodified
`GetEffectiveTotalXP` (`0x144e07f00`) with the IAT slot pointed at a counted
`ret` stub. The call-site bytes stay `ff15b3a9ae01` before/after, the hook is
invoked once per call, and exe == port for `+inf` -> 37, `-inf` -> 37, `nan` ->
37, `-0.0` -> 0 (`37 * -0.0 = -0.0`), `-2.0` -> 37 (fallback 1.0), `0.0` -> 0,
`1.5` -> 55, `3.0e38` (finite f32 overflow product) -> 2147483647. Control:
an "always finite" hook on `+inf` reproduces `2147483647`, i.e. the exact
`fa616d3c` regression, confirming the root cause and that the current
implementation no longer has it.

### Adapted 197-case differential on latest owner head (own RDP)

Ran `reports/evidence/fix03/par03_probe43_fix03b.py` from a worktree at
`0aafad13` (after confirming `8a4bf131` too), with the `C:\dgps4-a37` junction
removed so the repo-relative `CAND` was exercised:

```text
SUMMARY {'MATCH': 197} total 197
  static 4, effective_total_xp 19, thunk 5, get_difficulty 8,
  calc_level_for_xp 26, get_cumulative_xp_table 6, get_difficulty_preview 6,
  apply_level_row 11, add_battle_xp 19, apply_coin_gained_multiplier 16,
  get_excess_alcohol 6, is_fam_overkill 9, calc_victory_coin_reward 18,
  add_coin_helper 19, set_coin_wrapper 4, calc_drink_deck_bonus 21
```

Regenerated results are byte-identical (LF-normalized) to the committed
archive: sha256 `3c13b38ce56a3ba279166fe640acd5a9fa029b1602262213a5ad3ff9d2d96b3e`,
109,847 B; all 197 per-case records equal (`owner_committed_results.json`
comparison in worktree scratch). Windows `write_text` emits CRLF so the raw
in-place regeneration hashes to `a8eeb721...`; LF normalization reproduces the
declared pin exactly.

Negative control: same probe, same real-`_finite` emulator against baseline
`fa616d3c` model -> `SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197`
(`reports/evidence/fix03/agent56/baseline_probe_output.txt`), exactly the 11
cases in the par03 audit: 3 `effective_total_xp` +inf, 1
`get_difficulty_preview` +inf, 1 `add_battle_xp` +inf, 3 `add_coin_helper`
COIN_ZERO, 2 `set_coin_wrapper` COIN_ZERO, 1 `calc_drink_deck_bonus`
`is_special=256`.

Owner probe and supplementary M5/M6 probe reproduced identically:

* `fix03_probe.py --candidate <worktree>`: `{"total": 201, "match": 200,
  "mismatch": 0, "other": 1}`; only non-MATCH is
  `MODEL_ONLY_PARAM get_difficulty demo_build_model_only`; LF sha256
  `f3228698c0f79969c1f07111a002ae70ea7ea2a5b5d206d4b917dd5a42a14125`
  (114,484 B, identical to archived JSON).
* `extra_m5_m6.py`: `{"total": 6, "match": 6, "mismatch": 0}`; LF sha256
  `1b5207ead82fece5129f26355ae609890540af3be6f6c6a2229898736c872de7`
  (2,959 B, identical); covers `COIN_ZERO` value 1 on flag-set/gain-false helper
  and `is_special` 256/257/512/-1/65537 low-byte results.

### Vector/expectation review (no masked expectations)

`analysis/gameplay/scoring_vectors.json` vs `fa616d3c`: +2 vectors
(`H8_U09_014_deck_special_raw_256_lowbyte0`, `H8_U09_015_..._257_lowbyte1`),
10 expectation updates, all exe-verified: `H10_U14_003/004/011` COIN_ZERO
value `1`; `H3_U03_029..031` restored `2147483647 -> 37/0/0`;
`H3_U03_044/046` and `H6_U06_013/014` restored to the exe outputs
(`47/level 2`, preview `[2,20,37,50,16,0,0,3,1,0,0,1]` etc.). `p07_vectors.py`
diff is comments + the 2 new M6 vectors. No test removal or tolerance widening;
test/tool diffs are count/pin refreshes (`476/61/194301/20fbaaa6...`, deck
13->15, handled 94->96, out-of-slice 320->380, `/476`), and `p16_agent48`
harness now applies `& 0xFF` consistently with the exe. Python model and C++
`effective_total_xp`/`add_coin_helper`/`calc_drink_deck_bonus` match each other
and the exe.

### Informational / non-blocking notes

* **No-op early-out return register (disclosed by owner).** In the adapted
  probe's `return_value_mismatches` list, 5 `add_coin_helper` no-op cases
  (`old=0`, target <= 0) leave exe `eax = min(cap, edx)` (e.g. -5) while the
  port returns 0; state and events are identical (classified MATCH). I
  disassembled the callers of helper `0x144e12810`
  (`agent56/find_callers.py` / `find_callers_output.txt`): 5 of 7 sites
  overwrite/ignore EAX immediately; only `AddCoin 0x144d1b310` and
  `SetCoin 0x144d28010` pass it through, and on the non-early-out path EAX is
  whatever the last callee returned (broadcast/AddSaveStat/FName helper), so
  it is not a defined game-visible return value. Non-blocking.
* **Portability / hash convention.** `par03_probe43_fix03b.py` hard-coded
  `CAND=C:\dgps4-a37\repo` in `8a4bf131` (I initially ran it via a directory
  junction); owner fixed this in `0aafad13` (`WORK.parents[2]`), which I
  re-ran without the junction. Raw Windows output is CRLF; declared hashes are
  over LF-normalized bytes.

## Changes

Helper branch `agent-56/help-fix03` only (evidence + report; no scoring source
or expected values modified by me):

* `reports/helpers/fix03-agent-56.md` (this report).
* `reports/evidence/fix03/agent56/a56_verification_summary.json` — structured
  commands/results/hashes for every check below.
* `reports/evidence/fix03/agent56/verify_exe.py` + `verify_exe_output.txt` —
  independent PE mapping/Capstone/IAT anchor verification.
* `reports/evidence/fix03/agent56/direct_finite_probe.py` +
  `direct_finite_probe_output.txt` — direct `GetEffectiveTotalXP` `_finite`
  hook counter/control probe.
* `reports/evidence/fix03/agent56/find_callers.py` + `find_callers_output.txt`
  — xref/disasm review of `add_coin_helper` callers.
* `reports/evidence/fix03/agent56/probe43_rerun.txt`,
  `probe43_rerun_0aafad13.txt`, `baseline_probe_output.txt` — 197/197 and
  186/11 negative control outputs.
* `reports/evidence/fix03/agent56/{p07_validate_a56,gen_check_a56,audit_corpus_a56,static_audit_a56,oracle_check_a56,pytest_focused_a56,conformance_a56,cpp_probe_a56_output}.txt`,
  `ctest_a56_tail.txt`, `build_a56_summary.txt`, `build_a56_tail.txt` — tool
  and build/test outputs.

## Verification

All commands run on `C:\dgps4-a56` (worktree `work\wt_fix03_a56` at owner head
`0aafad13`; fresh original cache `C:\dgps4-cache\original`; fresh build
`work\a56_fix03\build`).

| Check | Command (abridged) | Result |
| --- | --- | --- |
| Exe anchors | `python verify_exe.py` | 5/5 byte checks OK; IAT `0x1468f2910` = `api-ms-win-crt-math-l1-1-0.dll!_finite`; fallback `1.0f` present; `ShippingDemoFlag` `xor al,al;ret` |
| Direct `_finite` probe | `python direct_finite_probe.py` | call site unmodified `ff15b3a9ae01` before/after; `+inf/-inf/nan/-0.0/-2.0/0.0/1.5/3.0e38` exe==port (`37/37/37/0/37/0/55/2147483647`); always-finite control = `2147483647` |
| Adapted 197-case (head) | `python par03_probe43_fix03b.py` | `SUMMARY {'MATCH': 197} total 197`; LF sha `3c13b38c...` identical to archive; 197/197 per-case records equal |
| Adapted 197-case (baseline) | same probe, `CAND=fa616d3c` worktree | `SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197` (negative control) |
| Owner 201-case probe | `python fix03_probe.py --candidate <wt> --out <tmp>` | `201 total, 200 match, 0 mismatch, 1 other (MODEL_ONLY demo_build)`; LF sha `f3228698...` identical |
| M5/M6 extra exe probe | `python extra_m5_m6.py` | `6/6 MATCH`; LF sha `1b5207ea...` identical |
| Validator | `python tools\gameplay\p07_validate.py --exe` | `OVERALL PASS`: hashes 5/5, vectors 476/476, dossier 30/30 (18/12/0, 476 referenced), constants 111/111, exe 88/88 + data_checks 14/14; output byte-identical sha `a706cc53...` |
| Generated data | `python tools\gameplay\gen_scoring_recovered_data.py --check` | `ok scoring_recovered_data.inc sha256=0d4a4b27...` |
| Corpus audit | `python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus` | PASS; 476 vectors / 61 runners / 30 units; canonical sha `20fbaaa6...`; model sha `6cd56642...` |
| Result-UI audit/oracle | `p16_agent4_static_audit.py`; `p16_agent4_result_ui_oracle.py --check` | 366 checks / 0 failed; 109 p07 vectors crosschecked, 0 diffs |
| Focused pytest | `python -m pytest test_p16_agent57_cleanroom_audit.py test_p16_agent45_signed_number.py test_p16_agent4_result_ui_audit.py -q` | `44 passed, 1 skipped, 39 subtests passed` |
| Pin hashes | sha256 of 15 declared files at head | 14/15 direct match; result JSON differed only due to my CRLF regeneration — committed git blob LF sha = `3c13b38c...` (declared pin) |
| C++ configure/build | `cmake -S <wt> -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON`; `cmake --build build -j 8` | 658 steps rc0; re-run `ninja: no work to do` |
| C++ tests | `ctest --test-dir build --output-on-failure -j 8` | `100% tests passed out of 198` in 26.05 s |
| Scoring targets | direct run of 5 binaries | recovered `476/476` + Overkill `19/19`; scoring `17/17`; facade `8/8`; result-UI recovered `2/2` (96/476 slice, 380 out-of-slice); agent7 crosscheck `2/2` (121/121) |
| Conformance harness | `p16_agent5_scoring_conformance.py --harness build\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json` | `p07_476: 476/476 PASS`; `extra: 72/72 PASS`; `[result] PASS` |
| C++ probe | compile `cpp_probe_fix03.cpp` against `libdg_scoring.a`+`libdg_gameplay_data.a`, run | output LF sha `3d9de655...`, byte-identical to owner's committed output (M1 inf/nan/-0/-2, M3 posinf total 47 level 2, M5 COIN_ZERO=1, M6 0/1/0/1/0/1/1) |
| Pre-existing literal audit | `python -m pytest tests/gameplay/test_p16_agent52_generated_data_literals.py -q` | 3 failed / 17 passed: asserts `files=6` while `a520f1f1`, `fa616d3c`, `8a4bf131` already contain 7 `src/gameplay/*_data.inc`; not introduced by fix03 |

Conclusion: reopened fix03 acceptance is independently met on owner head
`0aafad13` (and `8a4bf131`); the 11 par03 mismatches are fixed, the `+inf`
regression is gone (real `_finite` hook verified against the original exe and
host CRT), M5/M6 are closed with exe-verified vectors, and no expected values
were altered to fit the port.
