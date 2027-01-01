# fix03 — Helper independent verification of reopened scoring-core corrections (`_finite` / M5 / M6) on agent-37/fix03 @ 8a4bf131

## Summary

Independent helper verification (agent-14) of the reopened `fix03` delivery on
`agent-37/fix03` @ `8a4bf1317a0d870c5e085b37bda5af19b97a8685`
(parent `f8a5d236`, base `fa616d3c56a9136029187b50a4b85e1a694a45bb`), executed in a
**fresh clean detached worktree** (`C:\dgps4-a14\work\fix03-8a4bf131`, `git status`
0 modified files) with a fresh host Release build against the original shipping
executable (`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B, image base `0x140000000`; fetched with `python bin\ps4-fetch.py ensure`).

**Result: ALL reopened acceptance criteria pass on 8a4bf131. No blocking bug or
mismatch was found.** Every claim below was reproduced with real commands on the
clean tree; baseline `fa616d3c` was used as a negative control.

| Check on clean 8a4bf131 | Result | Baseline fa616d3c |
| --- | --- | --- |
| Original-exe anchors (own pefile/capstone script) | **PASS** (IAT `_finite`, M5, M6) | — |
| Adapted agent-43 197-case exe differential | **197 MATCH / 0 MISMATCH** | 186 MATCH / 11 MISMATCH |
| Owner 201-case probe (`fix03_probe.py`, real IAT `_finite`) | **200 MATCH / 0 MISMATCH / 1 MODEL_ONLY** | — |
| `extra_m5_m6.py` | **6/6 MATCH** | — |
| Agent-14 new 62-case edge probe (own script) | **62/62 MATCH** | 43/62 MATCH (19 MISMATCH) |
| `p07_validate.py --exe` | **PASS** 476/476 vectors, 30/30 dossier, 111/111 constants, 88/88 + 14/14 exe | — |
| C++ scoring/recovered tests | **PASS** 476/476 + 19/19, 17/17, 8/8, 96/476 slice, 121/121 | — |
| Full `ctest` (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2) | **198/198 PASS**, 0 failed | — |
| `p16_agent5_scoring_conformance.py` harness | **476/476 + extra 72/72 PASS** | — |

No code changes were required from this helper. Only verification evidence and
this report are added on `agent-14/help-fix03`.

## Findings

### 1. Reopened exe anchors verified independently (not copied from owner evidence)

Script `reports/evidence/fix03/agent-14/agent14_anchor_verify.py` (pefile 2024.8.26 +
capstone 5.0.7) reads the original exe and prints derived facts only; output in
`agent14_anchor_output.txt` (`ANCHOR_VERIFY PASS`):

* **M1 / P02-C correction — real `_finite` gate at `0x144E07F00`**
  * `0x144e07f57` raw bytes `ff 15 b3 a9 ae 01` = `call qword ptr [rip+0x1aea9b3]`
    with target `0x144e07f57 + 6 + 0x01aea9b3 = 0x1468f2910`.
  * PE import table maps `0x1468f2910` to
    `api-ms-win-crt-math-l1-1-0.dll!_finite` (not a guessed target).
  * `0x144e07f4c movss xmm6, [rax+0x44]` (f32 XPMultiplier) then
    `0x144e07f51 cvtps2pd xmm0, xmm6` (single→double) before the call, so CRT
    `_finite(double)` receives the value in `XMM0` as a double. The emulator hook
    (`_h_finite` in `par03_emu43.py` and `emu_lib.py`) reads `XMM0` as a double
    and returns `math.isfinite(d)` — semantically correct.
  * `0x144e07f5d test eax,eax; 0x144e07f5f je 0x144e07f69`: `_finite` false for
    +inf/-inf/NaN jumps to `0x144e07f69 movss xmm6, [rip+0x1b1e3c7]` loading
    `0x146926338` bytes `00 00 80 3f` = `1.0f`.
  * `0x144e07f61 xorps xmm0,xmm0; 0x144e07f64 comiss xmm6,xmm0; 0x144e07f67 jae 0x144e07f71`:
    finite values >= 0 (including `-0.0`) are kept; negative finite values fall
    back to `1.0f`. Therefore +inf XPMultiplier behaves as 1.0f, **not** INT_MAX;
    the old "M1 saturation" claim was a harness false positive.
  * Tail `0x144e07f82..0x144e07fac`: `cvtps2pd`, `mulsd`, `roundpd floor`,
    `minsd [2147483647.0]`, `maxsd 0.0`, `cvttsd2si` — matches the port's
    double product + floor/clamp logic.
* **M5 — `COIN_ZERO` AddSaveStat payload value = 1**
  * `0x144e128c6` bytes `41 b8 01 00 00 00` = `mov r8d, 1` immediately before
    `mov rcx, rbp; mov rdx, [rax]; call 0x144dd9de0` (AddSaveStat).
  * `SetCoin` wrapper `0x144e12810`: `41 b0 01` (`mov r8b, 1`) + `jmp 0x144e12820`.
* **M6 — `CalcDrinkDeckBonus` `is_special` low-byte gate**
  * `0x144deceb6` bytes `80 7e 48 00 74 03` = `cmp byte ptr [rsi+0x48], 0;
    je +3; inc dword ptr [r15]` — only the low 8 bits of `is_special` count
    (256/512/65536 -> 0; 257/-1/65537 -> 1).

### 2. Emulator harness review (`_finite` hook is real, call site untouched)

* In both `par03_emu43.py` and the owner's `reports/evidence/fix03/emu_lib.py`
  the `0x144E07F57` call site is left **unmodified**; the IAT slot `0x1468F2910`
  is redirected to a `ret` stub (`0x51000100` in par03_emu43 / `0x61000000` in
  emu_lib) whose code hook sets `EAX = 1 if math.isfinite(double(XMM0)) else 0`.
* My edge probe asserts at runtime inside the emulator that the call-site bytes
  are still `ff15b3a9ae01` and the emulated IAT slot holds the stub pointer
  (`agent14_edge_fix_8a4bf131.json` -> `pre: iat_points_to_stub=true,
  call_site_unmodified=true`). No call-site patching remains.

### 3. Differential results (original exe emulation vs port model)

Commands (adapted probe copy patched only to read `DG_CAND` and output path; the
patched copy is committed as `reports/evidence/fix03/agent-14/agent14_adapted_probe_env.py`):

```powershell
$env:DG_CAND="C:\dgps4-a14\work\fix03-8a4bf131"; python agent14_adapted_probe_env.py
# SUMMARY {'MATCH': 197} total 197  (group counts all MATCH, 0 non-MATCH)
$env:DG_CAND="C:\dgps4-a14\work\fa616d3c-baseline"; python agent14_adapted_probe_env.py
# SUMMARY {'MATCH': 186, 'MISMATCH': 11} total 197
python fix03_probe.py --candidate C:\dgps4-a14\work\fix03-8a4bf131 --out agent14_p02c_results.json
# {"total": 201, "match": 200, "mismatch": 0, "other": 1}  (MODEL_ONLY demo_build_model_only)
python extra_m5_m6.py  # {'total': 6, 'match': 6, 'mismatch': 0}
python agent14_edge_probe.py              # fixed:   {'total': 62, 'match': 62, 'mismatch': 0}
# with DG_CAND=baseline fa616d3c:          {'total': 62, 'match': 43, 'mismatch': 19}
```

* Negative control on `fa616d3c` reproduces exactly the 11 known mismatches:
  `effective_total_xp hard_posinf_37/_0/_neg5`, `get_difficulty_preview
  posinf_mult`, `add_battle_xp posinf_mult_hard_broadcast_sequence`,
  `add_coin_helper old100_to_0/old100_neg10_to_0/old50_neg_cap_to_store`,
  `set_coin_wrapper set_0_from_300/set_neg5_clamp0`,
  `calc_drink_deck_bonus special_raw_256_byte0`.
* The single non-MATCH in the 201 probe is the documented model-only
  `get_difficulty demo_build_model_only`: shipped `ShippingDemoFlag`
  `0x144480680` is constant `xor al,al; ret` (unreachable demo branch in exe).
* My independent 62-case edge probe adds non-vector edge cases: `+inf` with
  total 100/-2147483648/2147483647; `-inf`, NaN, `-0.0` (totals 0/37/100),
  negative tiny finite, max f32 `3.402823466e38`, denormal, `0.5/2.5` floors;
  difficulty aliases `0x100/0x200/0x300/0x1FF/-255/-1` and null rule; 16 raw
  `is_special` values (0,1,2,255,256,257,511,512,65535,65536,65537,-1,-255,
  -256,-257,0x7FFFFFFF) plus mixed/multiplier decks; 12 `AddCoinHelper` and 7
  `SetCoin` paths. On 8a4bf131 all 62 MATCH; on fa616d3c 19 fail (3 +inf XP,
  is_special raw 256/512/65536/-256 cases, mixed deck, pair-special deck, 11
  coin-zero payload paths), proving the probe detects the bug class.

### 4. Source review of the fixes (8a4bf131 vs fa616d3c)

* `tools/gameplay/p07_scoring_model.py`: `_f32_finite_nonneg_or_one` is
  `v=f32(x); if not math.isfinite(v) or v < 0.0: return 1.0; return v`; the
  wrong `_f32_keep_nonneg_or_one` is removed and `effective_total_xp` uses it.
  `COIN_ZERO` event value is `1`; `calc_drink_deck_bonus` uses
  `int(comp.get("is_special", 0)) & 0xFF`.
* `src/gameplay/scoring_recovered.cpp`: `f32_finite_nonneg_or_one` identical
  semantics (`std::isfinite(v) && !(v < 0.0)`), used by `effective_total_xp`,
  coin-gain multiplier and deck multipliers; `COIN_ZERO` emits `jint(1)`;
  `calc_drink_deck_bonus` uses `(special_v & 0xFF) != 0` with exe VAs in
  comments.
* `tools/gameplay/p16_agent4_result_ui_oracle.py` masks `& 0xFF`;
  `tests/scoring_ui/test_p16_agent48_result_composition.cpp` parses the raw
  vector `is_special` with `(get_int(...) & 0xFF) != 0` into the 1-byte
  `DeckDrinkComponent::is_special` bool, matching `cmp byte [rsi+0x48],0`.
* Vector expectations checked against exe (not against the port):
  `H3_U03_029..034` = `37/0/0/37/37/0` for +inf(37)/+inf(0)/+inf(-5)/NaN/-inf/-0.0;
  `H10_U14_003/004/011` `COIN_ZERO` value `1`;
  `H8_U09_014/015` raw 256 -> `[30,0,1,30]`, raw 257 -> `[30,0→1,1,35]`.
* `analysis/gameplay/p16_agent5_extra_vectors.json`: stale entries refreshed
  (3 `COIN_ZERO` values 0->1, missing `alcohol_max_base`/`cached_alcohol`/
  `cached_alcohol_flag` state fields, M2/M3 ApplyLevelRow event/state
  expectations updated to the current runner). This is a runner-contract file
  checked by the harness (now 72/72 PASS); exe truth is independently covered by
  the 197/201/62-case exe differentials above.
* All LF-normalized file sha256 values claimed in `reports/tasks/fix03.md` match
  the clean worktree (model `6cd56642...`, `scoring_recovered.cpp` `154c0faa...`,
  vectors `fca68267...`, dossier `ec10a456...`, extra vectors `52181bb5...`,
  result-UI vectors `8b633cc9...`, `emu_lib.py` `d5f6eebb...`, `fix03_probe.py`
  `dd85bd5d...`, probe results `f3228698...`, adapted results `3c13b38c...`,
  extra_m5_m6 results `1b5207ea...`, cpp probe output `3d9de655...`).

### 5. Minor residual observations (non-blocking, no fix03 code defect)

1. **Stale parity doc wording:** `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:301`
   still describes fix03 as "Fix M1 XPMultiplier saturation", which contradicts
   the corrected par03 finding (M1 was a harness false positive; real behavior is
   `_finite` fallback 1.0f). This is in par03/audit doc scope, not fix03 code;
   recommend the par03 owner reword the row.
2. **Pre-existing pytest failures:** `python -m pytest tests/gameplay -q` on
   8a4bf131 gives `3 failed, 538 passed, 2 skipped, 599 subtests passed`; all 3
   failures are `tests/gameplay/test_p16_agent52_generated_data_literals.py`
   asserting 6 generated `*_data.inc` files while the tree has 7 (includes
   `scoring_recovered_data.inc`). I reproduced the identical 3 failures on
   baseline `fa616d3c`; unrelated to fix03 and tracked under fix07.
3. **Console/PS4 hardware:** host-only validation on this RDP; no PS4 console
   execution of the scoring core is claimed.
4. The owner's `reports/tasks/fix03.md` claims are consistent with my
   independent measurements; no inflated counts found (476 vectors, 197/197,
   200/201 with 1 model-only, ctest 198/198).

## Changes

Only helper evidence/report files on branch `agent-14/help-fix03` (no changes to
owner source, tests, main, or other agents' branches):

* `reports/helpers/fix03-agent-14.md` — this report.
* `reports/evidence/fix03/agent-14/agent14_anchor_verify.py` +
  `agent14_anchor_output.txt` — independent exe sha/IAT/bytes/disasm check.
* `reports/evidence/fix03/agent-14/agent14_adapted_probe_env.py` +
  `agent14_par03_baseline_fa616d3c.json` + `agent14_par03_fix_8a4bf131.json` —
  adapted 197-case probe (DG_CAND parameterised) and both runs.
* `reports/evidence/fix03/agent-14/agent14_edge_probe.py` +
  `agent14_edge_baseline_fa616d3c.json` + `agent14_edge_fix_8a4bf131.json` +
  `agent14_edge_probe_results.json` — new 62-case edge probe and baseline/fixed
  results (self-contained rerun: set `DG_CAND=<candidate tree>`, optional
  `DG_OUT=<result json>`; `par03_emu43.py` is the agent-43 emulator copied from
  the owner branch evidence dir and `agent14_adapted_probe_env.py` the env-var
  adapted probe).
* `reports/evidence/fix03/agent-14/agent14_p02c_results.json` (owner 201-case
  probe run on clean tree), `agent14_extra_m5_m6.json`, `agent14_p07_validate_exe.txt`,
  `agent14_p16_agent5_conformance.txt`, `agent14_cpp_tests.txt`,
  `agent14_cpp_probe_output_lf.txt`, `agent14_ctest_summary.txt`,
  `agent14_pytest_selected.txt`, `agent14_env.txt`.

## Verification

Environment: Windows RDP agent-14; Python 3.12.10; unicorn 2.1.4; capstone 5.0.7;
pefile 2024.8.26; MinGW g++ 14.2.0; CMake 3.31.6; Ninja 1.13.2.

```powershell
# clean tree at owner sha 8a4bf1317a0d870c5e085b37bda5af19b97a8685
git worktree add --detach C:\dgps4-a14\work\fix03-8a4bf131 8a4bf131
python bin\ps4-fetch.py ensure   # CORE READY: C:\dgps4-cache\original

python reports\evidence\fix03\agent-14\agent14_anchor_verify.py
# ANCHOR_VERIFY PASS

# adapted 197-case differential (baseline then fixed)
$env:DG_CAND="...\baseline-fa616d3c"; python agent14_adapted_probe_env.py  # 186 MATCH / 11 MISMATCH
$env:DG_CAND="...\fix03-8a4bf131";    python agent14_adapted_probe_env.py  # 197 MATCH / 0 MISMATCH

# owner 201 probe + extra M5/M6
python fix03_probe.py --candidate ...\fix03-8a4bf131 --out agent14_p02c_results.json
# total 201, match 200, mismatch 0, other 1 (MODEL_ONLY demo_build_model_only)
python extra_m5_m6.py   # {'total': 6, 'match': 6, 'mismatch': 0}

# agent-14 62-case edge probe
python agent14_edge_probe.py  # fixed 62/62 MATCH; baseline 43/62 (19 MISMATCH)

# validator + conformance
python tools\gameplay\p07_validate.py --exe
# [data] 5/5 PASS; [vectors] 476/476 PASS units=30; [dossier] 30/30; [constants] 111/111;
# [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS; OVERALL PASS
python tools\gameplay\gen_scoring_recovered_data.py --check  # sha256=0d4a4b27... ok
python tools\gameplay\p16_agent5_scoring_conformance.py --audit-corpus
# vectors=476 unique_ids=476 runners=61 units=30 canonical_sha256=20fbaaa6... model_sha256=6cd56642... PASS
python tools\gameplay\p16_agent4_static_audit.py  # total: 366 checks, 0 failed

# C++ clean Release build + tests
cmake -S ...\fix03-8a4bf131 -B ...\build-fix03-a14 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build ...\build-fix03-a14     # BUILD OK (658 targets)
ctest --test-dir ...\build-fix03-a14 --output-on-failure -j 8
# 100% tests passed, 0 tests failed out of 198
# dg_scoring_recovered_tests: 476/476 matched + 19/19 overkill
# dg_scoring_tests: 17/17; dg_p16_agent47_scoring_facade_tests: 8/8
# dg_scoring_ui_recovered_tests: 96/476 slice matched (deck=15, 380 out-of-slice)
# dg_scoring_ui_p16_agent7_crosscheck: 121/121 handled matched
python tools\gameplay\p16_agent5_scoring_conformance.py --harness ...\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
# [compare:p07_476] 476/476 PASS; [compare:extra] 72/72 PASS; [result] PASS
g++ -std=c++20 -O2 -I src reports\evidence\fix03\cpp_probe_fix03.cpp -o ...\cpp_probe_fix03_a14.exe ...\libdg_scoring.a ...\libdg_gameplay_data.a
...\cpp_probe_fix03_a14.exe   # exit 0; LF-normalized output sha256 3d9de655... == pinned cpp_probe_fix03_output.txt

# Python tests
python -m pytest tests/gameplay/test_p16_agent57_cleanroom_audit.py tests/gameplay/test_p16_agent45_signed_number.py tests/gameplay/test_p16_agent4_result_ui_audit.py -q
# 44 passed, 1 skipped, 39 subtests passed
python -m pytest tests/gameplay -q
# 3 failed, 538 passed, 2 skipped, 599 subtests passed (3 failures pre-existing on fa616d3c: test_p16_agent52... 7 vs 6 *.inc)
```

## Handoff / Next steps

* Owner agent-37 / integrator: fix03 reopened acceptance is independently
  confirmed on the exact head `8a4bf131`: adapted differential 197/197 (baseline
  186/11), owner probe 200/0/1, M5/M6 vectors exercised, `p07_validate --exe`
  PASS, C++/ctest 198/198 PASS. No further fix needed from this helper.
* par03 owner: reword `docs/ps4/ORIGINAL_VS_PORT_PARITY_AUDIT.md:301` ("M1
  XPMultiplier saturation" -> real `_finite` fallback semantics) so the parity
  table matches the corrected par03 finding.
* Residual scope: PS4 console execution of the scoring core remains PENDING (no
  console on this RDP); the 3 `test_p16_agent52_generated_data_literals.py`
  failures pre-exist on baseline and belong to fix07.
* Helper assignment complete; ending turn after `helper-done fix03 --agent 14`.
