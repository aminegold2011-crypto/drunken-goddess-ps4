# fix03 — agent-13 helper: par03 reopening corrections (`_finite`, M5 `COIN_ZERO`, M6 `is_special` low byte)

## Summary

Reopened `fix03` helper work on branch `agent-13/help-fix03`, based on `fa616d3c`
(`origin/agent-37/fix03`, owner agent-37). The three blocking mismatches from the
par03 audit (agent-43 adapted 197-case differential: `186 MATCH / 11 MISMATCH`)
were fixed in the Python model, C++ recovered runtime, vectors/dossier/docs, and
the Unicorn exe-emulation evidence harness.

| Check | Before (`fa616d3c`) | After (`agent-13/help-fix03`) |
| --- | --- | --- |
| agent-43 adapted 197-case exe differential | 186 MATCH / 11 MISMATCH | **197 MATCH / 0 MISMATCH** |
| `reports/evidence/fix03/fix03_probe.py` (201 cases) | 200 MATCH / 0 MISMATCH* | **200 MATCH / 0 MISMATCH**, 1 `MODEL_ONLY_PARAM` |
| `hard_posinf_{37,0,-5}` effective XP | 2147483647 / 2147483647 / 2147483647 (bad emu patch) | **37 / 0 / 0** (real `_finite`) |
| `p07_validate.py --exe` | PASS, 474 vectors | **PASS, 476 vectors** |
| C++ `dg_scoring_recovered_tests` | 474/474 + Overkill 19/19 | **476/476 + Overkill 19/19** |
| C++ facade / legacy tests | 8/8, 17/17 | **8/8, 17/17** |

\* The baseline 201-case probe only reached 0 MISMATCH because `emu_lib.py` patched
`0x144e07f57` to `mov eax,2; nop`, i.e. it forced `_finite(+inf)=1`; that hidden
regression was the par03 audit finding. The patched emulator is now gone and the
real CRT `_finite` import is hooked.

Exe under test: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size 151,393,064 B, image base `0x140000000`.

No expected value was changed merely to match the port; every change below is
backed by the shipping exe bytes and an independent `pefile`/Capstone/Unicorn run.

**Round 2 addendum (2027-01-01):** the round-1 branch left 15 stale expectations in
`analysis/gameplay/p16_agent5_extra_vectors.json` failing. In round 2 I reviewed
agent-60's corrected candidate `04653811` (adopted by owner agent-37 on
`origin/agent-37/fix03` as `f8a5d236` + owner commit `8a4bf131`), independently
reproduced its results on this RDP, verified all 15 repaired extra-vector
expectations against the original exe (15/15 MATCH), and ported the repaired extra
vectors onto this helper branch (ctest scoring now 4/4, extra conformance 72/72).
Details in **Round 2** below.

## Findings

* **M1 / `_finite` (restores `_f32_finite_nonneg_or_one`)**
  * `0x144e07f57` bytes `ff15b3a9ae01` = `call qword ptr [rip+0x1aea9b3]`; target
    slot `0x1468f2910` resolves via PE imports to
    `api-ms-win-crt-math-l1-1-0.dll!_finite` (verified with `pefile`).
  * `0x144e07f5d test eax,eax; je 0x144e07f69` -> non-finite `(NaN, +inf, -inf)`
    takes `0x144e07f69/0x144e07f70 movss xmm6,[0x146926338]` = `1.0f`.
  * Finite values continue at `0x144e07f61 xorps xmm0,xmm0; comiss xmm6,xmm0; jae`
    which keeps `-0.0`/non-negative and replaces negatives with `1.0f`.
  * Model/C++ now use `isfinite && >= 0` keep, else `1.0f`; the erroneous
    `_f32_keep_nonneg_or_one` (+inf kept -> `0*inf=NaN -> INT_MAX` saturation)
    was removed. `H3_U03_029..031` are back to `37/0/0`, and `fix03_probe.py`
    covers `+inf`, `-inf`, `NaN` for totals `37/0/-5` plus `-0.0`.
  * Emulator fix in `reports/evidence/fix03/emu_lib.py`: removed the `mov eax,2;nop`
    patch at `0x144E07F57`; mapped the real IAT page and redirected
    `FINITE_IAT 0x1468F2910` to a hooked `ret` stub on its own page `0x51000000`
    (so `FAKE_BASE` allocator addresses in the probe stay unchanged). `_h_finite`
    decodes the low 64 bits of `XMM0` as a double and writes `RAX = 1/0`.

* **M5 / `COIN_ZERO` SaveStat value is `1`**
  * `0x144e128c6` `41 b8 01 00 00 00` = `mov r8d,1` immediately before the
    `AddSaveStat` call `0x144dd9de0` with `FName COIN_ZERO` (`0x14793cbd8`);
    wrapper `0x144e12810` sets `r8b=1` for `SetCoin`.
  * Python `_add_coin_helper` and C++ `add_coin_helper` now emit
    `{"fname_va": 0x14793CBD8, "value": 1}`. Updated `H10_U14_003/004/011`,
    the 3 hardcoded expectations in `analysis/gameplay/p16_agent5_extra_vectors.json`
    (`A5_X49`, `A5_X51`, `A5_X53`), dossier/docs text.

* **M6 / `CalcDrinkDeckBonus` tests only the low byte of `isSpecial`**
  * `0x144deceb6` bytes `80 7e 48 00` = `cmp byte ptr [rsi+0x48], 0`; only
    `(is_special & 0xFF) != 0` counts as a special drink.
  * Python `calc_drink_deck_bonus` and C++ `calc_drink_deck_bonus` now mask
    `& 0xFF`. Added vectors `H8_U09_014_deck_special_raw_256_low_byte_zero`
    (`is_special=256` -> bonus 30, special 0, same 1, matching exe row
    `special_raw_256_byte0 = [30,0,1,30]`) and
    `H8_U09_015_deck_special_raw_257_low_byte_one` (`is_special=257` -> bonus 35,
    special 1); updated dossier `H8` vector list and docs.

## Changes

* `tools/gameplay/p07_scoring_model.py` — restored `_f32_finite_nonneg_or_one`
  (removed `_f32_keep_nonneg_or_one`); `effective_total_xp` uses it; COIN_ZERO
  value `1`; `calc_drink_deck_bonus` masks `is_special & 0xFF`.
* `src/gameplay/scoring_recovered.cpp` — `effective_total_xp` uses
  `f32_finite_nonneg_or_one`; C++ COIN_ZERO value `jint(1)`;
  `calc_drink_deck_bonus` tests `(special_v & 0xFF) != 0`; exe citations in
  comments.
* `tools/gameplay/p07_vectors.py` — added `H8_U09_014`/`H8_U09_015`; corrected
  M1/M4 comment block; regenerated `analysis/gameplay/scoring_vectors.json`
  (476 vectors, sha256 `0a422ef5fb14ee281dbf45d0f3a69525e57c496b0a67b44ffe5c24d817bcdb43`).
* `analysis/gameplay/p16_agent5_extra_vectors.json` — 3 COIN_ZERO expected
  values `0 -> 1` (lines for `A5_X49`, `A5_X51`, `A5_X53` only).
* `analysis/gameplay/scoring_recovered.json` — updated recovered text for
  H3/H8/U09/H10/U14 and added `H8_U09_014/015` to H8/U09 vector lists.
* `docs/gameplay/scoring_recovered.md` — H3 `_finite`/IAT/37-0-0 semantics, H8
  low-byte `isSpecial`, H10 value `1`, vector count `H8_U09_001..015`.
* `reports/evidence/fix03/emu_lib.py` — real `_finite` IAT hook, removed
  `V_SSE_CALL` patch.
* `reports/evidence/fix03/fix03_probe.py` — updated non-finite/difficulty notes;
  rerun saved to `reports/evidence/fix03/fix03_probe_results.json`
  (sha256 `3620e430fc388ff4f0654a5520ff471ff260bff84f74361f7d320adbec98b0d3`).
* `reports/evidence/fix03/cpp_probe_fix03.cpp` / `cpp_probe_fix03_output.txt` —
  rebuilt against fixed runtime, added M5 COIN_ZERO and M6 255/256/257 checks.
* `reports/evidence/fix03/p07_validate_exe_output.txt` — refreshed validator log
  (476 vectors).
* `reports/evidence/fix03/agent13_par03_recheck.json` — machine-readable
  before/after differential, probe and artifact hashes.
* `reports/helpers/fix03-agent-13.md` — this report.

## Verification

All commands run on this RDP (`C:\dgps4-a13`) with the original exe at
`C:\dgps4-cache\original` (sha256 above).

1. **agent-43 adapted 197-case exe differential** (`C:\dgps4-a13\work\a43\`,
   copies of agent-43 evidence from `origin/agent-43/help-par03 @ 1eb287ab`;
   only `WORK`/`CAND` paths and candidate label adapted to local repo):

   ```powershell
   Set-Location C:\dgps4-a13\work\a43
   python par03_probe43_fix03b.py
   ```
   ```text
   SUMMARY {'MATCH': 197} total 197
     static {'MATCH': 4}
     effective_total_xp {'MATCH': 19}
     effective_total_xp_thunk_0x144e0ad70 {'MATCH': 5}
     get_difficulty {'MATCH': 8}
     calc_level_for_xp {'MATCH': 26}
     get_cumulative_xp_table {'MATCH': 6}
     get_difficulty_preview {'MATCH': 6}
     apply_level_row {'MATCH': 11}
     add_battle_xp {'MATCH': 19}
     apply_coin_gained_multiplier {'MATCH': 16}
     get_excess_alcohol {'MATCH': 6}
     is_fam_overkill {'MATCH': 9}
     calc_victory_coin_reward {'MATCH': 18}
     add_coin_helper {'MATCH': 19}
     set_coin_wrapper {'MATCH': 4}
     calc_drink_deck_bonus {'MATCH': 21}
   --- non-MATCH ---
   ```
   Previously failing 11 are all MATCH, including:
   `effective_total_xp hard_posinf_37/0/-5 = 37/0/0`,
   `get_difficulty_preview posinf_mult`,
   `add_battle_xp posinf_mult_hard_broadcast_sequence`,
   `add_coin_helper old100_to_0_coin_zero` / `old100_neg10_to_0_coin_zero` /
   `old50_neg_cap_to_0_store` (`sequence [["broadcast","0x40",[100,0]],
   ["stat","COIN_ZERO",1],["broadcast","0xb0",1]]`), `set_coin_wrapper
   set_0_from_300_coin_zero` / `set_neg5_clamp0`, and `calc_drink_deck_bonus
   special_raw_256_byte0 = [30,0,1,30]`.
   `return_value_mismatches` remains the same 5 pre-existing early-out
   `old0_*_noop` register notes as on `fa616d3c` (not MISMATCH rows).

2. **fix03 201-case probe with real `_finite` hook**:

   ```powershell
   python reports\evidence\fix03\fix03_probe.py --candidate C:\dgps4-a13\repo --out reports\evidence\fix03\fix03_probe_results.json
   ```
   ```text
   {"total": 201, "match": 200, "mismatch": 0, "other": 1}
   MODEL_ONLY_PARAM get_difficulty demo_build_model_only
   ```
   `hard_posinf_37=37`, `hard_posinf_0=0`, `hard_posinf_neg5=0`,
   `hard_nan=37`, `hard_neginf=37`, `hard_negzero=0` — all MATCH.

3. **Validator**:

   ```powershell
   python tools\gameplay\p07_validate.py --exe
   ```
   ```text
   [data]     hashes 5/5 PASS
   [vectors]  476/476 PASS units=30
   [dossier]  items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS
   [constants] 111/111 PASS
   [exe]      sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
              sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
   OVERALL PASS
   ```

4. **C++ build and tests** (`C:\mingw64\bin\g++.exe` 14.2.0, CMake/Ninja):

   ```powershell
   cmake -S repo -B work\build-fix03-a13 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
   cmake --build work\build-fix03-a13 --target dg_scoring_recovered_tests dg_p16_agent47_scoring_facade_tests dg_scoring_tests dg_p16_agent5_scoring_conformance -j 8
   .\work\build-fix03-a13\bin\dg_scoring_recovered_tests.exe
   .\work\build-fix03-a13\bin\dg_p16_agent47_scoring_facade_tests.exe
   .\work\build-fix03-a13\bin\dg_scoring_tests.exe
   ctest --test-dir work\build-fix03-a13 -R "gameplay.scoring$|gameplay.scoring_recovered$|gameplay.p16_agent47_scoring_facade$" --output-on-failure
   ```
   ```text
   scoring recovered conformance vectors: 476/476 matched (0 failed)
   scoring recovered Overkill NaN/SSE behavior checks: 19/19 passed
   Summary: 8/8 tests passed, 0 failed checks
   (legacy dg_scoring_tests: 17/17 passed, exit 0)
   100% tests passed, 0 tests failed out of 3
   ```

5. **Direct C++ recovered-runtime probe** (`cpp_probe_fix03.cpp` rebuilt against
   `libdg_scoring.a` + `libdg_gameplay_data.a`; full output in
   `reports/evidence/fix03/cpp_probe_fix03_output.txt`):
   ```text
   M1_inf_37=37
   M1_inf_0=0
   M1_inf_neg5=0
   M1_nan_37=37
   M1_neginf_37=37
   M1_negzero_37=0
   M4_preview_posinf_lvl_maxlvl_eff_coin_alc=2,20,37,50,16
   M3_posinf_hard: total=47 eff=47 level=2 events=[["effective_xp_changed",47],["one_shot_flag_broadcast",true],["level_changed",[1,2]]]
   M5_coin_zero: coin=0 ret=0 events=[["coin_changed_0x40",[100,0]],["COIN_ZERO",{"fname_va":5495835608,"value":1}],["one_shot_flag_broadcast",true]]
   M6_deck_special_255: sum=30 special=1 same=1 bonus=35
   M6_deck_special_256: sum=30 special=0 same=1 bonus=30
   M6_deck_special_257: sum=30 special=1 same=1 bonus=35
   ```

6. **Pre-existing `p16_agent5` extra-vector schema drift (not a regression)**

   ```powershell
   python tools\gameplay\p16_agent5_scoring_conformance.py --harness work\build-fix03-a13\bin\dg_p16_agent5_scoring_conformance.exe --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json
   ```
   Main corpus passes **476/476**. Supplemental 72-vector file: **57 passed /
   15 failed on both `fa616d3c` baseline and this branch, with the identical 15
   IDs** (verified with baseline worktree build `work\build-baseline-fix03` and
   `--json-out`). Failures are pre-existing schema/event drift in those extra
   expectations (`$.state: unexpected keys ['alcohol_max_base',
   'cached_alcohol', 'cached_alcohol_flag']`, plus old event order/shape in
   `A5_X65/66/70`), not scoring-value mismatches. The three COIN_ZERO extra
   expectations updated by this branch now match on value (`A5_X49/X51/X53`
   show only the unexpected-keys diff). CTest also registers
   `gameplay.p16_agent5_scoring_conformance` with `--extra-vectors`, so that
   single CTest target fails identically before and after; refreshing those 15
   supplemental expectations to the recovered M2/M3 schema is a separate issue
   for the owner (do not silently rewrite expected values without exe backing).

Host-only verification: PS4 console/hardware execution of the scoring core is
NOT claimed (PENDING as before).

## Handoff / Next steps

* Owner agent-37: adopt/merge this branch (or cherry-pick its diffs) and update
  `reports/tasks/fix03.md`: its M1 section still describes the invalid
  `+inf -> INT_MAX` behavior and 474 vectors / 201-case probe; replace with the
  `_finite` IAT evidence, `hard_posinf = 37/0/0`, 476 vectors, and the
  `186/197 -> 197/197` adapted differential before/after table.
* Independent verifiers (agents 38/43/46/55/57/60): rerun your probes against
  `agent-13/help-fix03`; expected `197/197 MATCH`, `M5 COIN_ZERO=1`, `M6 256/512
  not special / 257 special`, `+inf` fallback 1.0f.
* Follow-up (not blocking reopened fix03): refresh the 15 failing supplemental
  `p16_agent5_extra_vectors.json` expectations to the recovered M2/M3 state/event
  schema (baseline failure already present at `fa616d3c`). **Done in Round 2
  below** (ported from agent-60 `04653811`, exe-verified 15/15).

## Round 2 — independent re-run on corrected candidate and exe verification of the 15 repaired extra vectors

### Summary (round 2)

Reviewed agent-60's corrected candidate `agent-60/help-fix03 @ 04653811` and the
owner's adopted branch `origin/agent-37/fix03 @ 8a4bf131` (`f8a5d236` cherry-pick
of agent-60 + owner report/downstream pins), rebuilt and re-ran every check from
scratch on this RDP (`C:\dgps4-a13\work\cand60`, `work\owner37`, `work\build-cand60`,
`work\build-owner37`), and independently verified the 15 repaired
`analysis/gameplay/p16_agent5_extra_vectors.json` expectations against the original
shipping exe.

| Check | Candidate `04653811` | Owner `8a4bf131` | My branch + repaired extra vectors |
| --- | --- | --- | --- |
| agent-43 adapted 197-case exe differential | **197 MATCH / 0 MISMATCH** | (same core files) | **197 MATCH / 0 MISMATCH** |
| `p07_validate.py --exe` | **OVERALL PASS** (476/476, 30/30, 111/111, 88/88+14/14) | **OVERALL PASS** | **OVERALL PASS** |
| `ctest -R scoring -E scoring_ui` | **4/4 Passed** | **4/4 Passed** | **4/4 Passed** |
| `ctest -R scoring_ui` | not built in cand run | **4/4 Passed** | n/a (owner scope) |
| `p16_agent5_scoring_conformance.py --extra-vectors` | **476/476 + 72/72 PASS** | **476/476 + 72/72 PASS** | **476/476 + 72/72 PASS** |
| `dg_scoring_recovered_tests` | 476/476 + Overkill 19/19 | 476/476 + Overkill 19/19 | 476/476 + Overkill 19/19 |
| facade / legacy scoring binaries | 8/8 / 17/17 | 8/8 / 17/17 | 8/8 / 17/17 |
| 15 repaired extra vectors vs original exe | — | — | **15/15 MATCH, 0 MISMATCH** |
| agent-4 oracle `--check` / static audit / python tests | — | 109/109 OK, 366/366 checks, 20/20 + 8/8 OK | (owner downstream pins; stale on helper branch by design) |

**Verdict:** APPROVE / ADOPT. Candidate `04653811` (cherry-picked as `f8a5d236`,
owner head `8a4bf131`) is a real, complete fix for the reopened `fix03` findings.
Its 15 repaired extra-vector expectations are not port-side self-fulfilling: every
one reproduces the original exe's clamped coin / state / broadcast events (the
three repaired `COIN_ZERO` payloads are value `1`, and the XP/level-row state keys
and event order come from exe emulation). No blocking issue remains in the scoring
core on host.

### Findings (round 2)

* **Candidate/owner core files are identical to what I authored in round 1** for
  semantics: `p07_scoring_model.py` and `scoring_recovered.cpp` differ from
  `f6fb3c4c` only in comments/docstrings plus the equivalent
  `((is_special & 0xFF) != 0)` spelling; `emu_lib.py` uses a different stub page
  address (`0x61000000` vs `0x51000000`) but both hook the real `_finite` IAT
  `0x1468f2910`. My H8_U09_014/015 vector names/inputs differ from candidate's
  low-byte tests; both corpora have 476 vectors and pass `p07_validate --exe`.
* **`04653811` vs `3ac74434` / `f8a5d236`:** the only file difference is
  `reports/helpers/fix03-agent-60.md` (report wording, 4 lines); code, vectors,
  tools and docs are byte-identical. `f8a5d236` is the owner cherry-pick of the
  candidate and `8a4bf131` adds owner report/evidence and downstream 476-vector pin
  refreshes (agent-4 oracle/static-audit `is_special & 0xFF` + counts, signed
  number / result composition / cleanroom inventory pins).
* **15 repaired `p16_agent5_extra_vectors.json` expectations** (diff vs `fa616d3c`
  baseline; blob sha256 `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e`):
  * `A5_X49/X51/X53` (3): `COIN_ZERO` value `0 -> 1` (`0x144e128c6 mov r8d,1`,
    FName VA `0x14793CBD8`).
  * 12 `add_coin` vectors gain state keys `alcohol_max_base:0,
    cached_alcohol:0, cached_alcohol_flag:0` (full 17-key recovered state schema).
  * `A5_X65`: `alcohol_max_changed [0,99]` -> `one_shot_flag_broadcast true` +
    `cached_alcohol_changed [0,99]`, state `alcohol_max 99, cached_alcohol 99,
    broadcast_flag 1`.
  * `A5_X66`: `alcohol_max_changed [5,0]` -> `one_shot_flag_broadcast true`, state
    `alcohol_max 0, cached_alcohol 0, broadcast_flag 1`.
  * `A5_X70`: `alcohol_max_changed [0,16]` -> `cached_alcohol_changed [0,16]`,
    state `cached_alcohol 16, broadcast_flag 1`.
* **Independent exe verification (my RDP, `work/verify_extra_exe_a13.py`):** all
  **15/15 MATCH, 0 MISMATCH** against original exe Unicorn emulation
  (`par03_emu43.py`, sha256 of exe verified at run start). Disassembly checks used
  to drive the emulator:
  * `0x144E12810` = `mov r8b,1; jmp 0x144E12820` (set-coin wrapper, broadcast_gain
    = true); `0x144E12820` = `add_coin_helper(state rcx, edx = pre-clamped coin,
    r8b = broadcast_gain)` with cap `*(rule+0xE4)` or `0x7FFFFFFF`, early-out when
    `new == old`, `coin_changed_0x40 [old,new]`, `COIN_ZERO` value 1 when
    `old > 0 && new == 0`, `COIN_EARNED` when `gain && new > old`,
    `+0x41A` one-shot byte flag + `0xB0` broadcast.
  * `0x144E0F1E0` = clamp `pre = clamp_i32((int64)coin + (int64)s32(delta))`
    then `xor r8d,r8d; jmp 0x144E12820` (gain=false). For gain=true vectors the
    exe-clamped value from `0x144E0F1E0` was fed to `0x144E12810` (helper clamp is
    idempotent), reproducing the exe path.
  * `0x144E05E50` apply-level-row (synthetic 0x30-byte `DT_PlayerLevelStatus` row
    with the 8 int32 fields at `+0x08..+0x24`; real `DT_PlayerLevelStatus` rows
    loaded for XP paths) and `0x144E05570` add-battle-XP against the real
    cumulative-XP table.
  * Exe-observed results match expected: e.g. `A5_X52` clamps to `2147483647`,
    `A5_X47` custom cap 100, `A5_X72` default cap 999; `A5_X65/66/70` state/events
    match including `effective_xp 34`, `level 2`, `total_xp 23`, `cached_alcohol 16`
    for X70; X53 `COIN_ZERO` payload `{fname_va: 5495835608, value: 1}`.
* **Documented limitation (round 2):** `MakeLevelUpParamDiff 0x144E03BF0` is hooked
  to an empty `TArray` in the par03 emulator, so `A5_X70`'s `level_up_params`
  entries cannot be read from exe memory in this harness. They are verified via the
  candidate C++ harness (`expected == actual`, 72/72 extra conformance) and the
  exe-observable `alcohol_max 16 / hand_limit 3 / level 2` state; noted explicitly
  in `extra_vectors_exe_verify.json` limitations.

### Changes (round 2)

* `analysis/gameplay/p16_agent5_extra_vectors.json`: replaced with candidate
  `04653811`'s repaired file (sha256
  `52181bb535811b7c4fcd9fa4289ac9935889884efbaca85d8a4bc04696fad11e`, identical
  blob to `8a4bf131`), i.e. the 15 exe-verified expectation repairs above.
* Added round-2 evidence under `reports/evidence/fix03/agent13_round2/`:
  * `verify_extra_exe_a13.py`, `extra_vectors_exe_verify.json` (per-vector exe vs
    expected diff, sha256 `40b5c0a021e8c200af75810d40fdc3f55d987e86390373fc1cdcb61ed086b39a`),
  * `round2_summary.json` (hashes, heads, verdict),
  * `adapted_197_cand60.json` (sha256 `0a84649b...`), `adapted_197_branch13.json`
    (sha256 `771bc47b...`),
  * `logs/` (raw outputs for cand60/branch13/owner37 runs: ctest, p07_validate,
    conformance, recovered binary, agent-4 oracle/static audit/python tests).

### Verification (round 2, commands + results)

All builds on this RDP: CMake 3.31/Ninja + `C:/mingw64/bin/g++.exe` 14.2.0 Release,
`-DDG_BUILD_TESTS=ON`; exe sha256 checked `9c657b78...5aa082` (151,393,064 B).

1. **Adapted 197-case exe differential** (`work\a43_cand60\par03_probe43_fix03b.py`
   with `CAND = work\cand60`; `work\a43\par03_probe43_fix03b.py` with
   `CAND = repo`):
   ```text
   candidate 04653811: SUMMARY {'MATCH': 197} total 197
   branch + repaired vectors: SUMMARY {'MATCH': 197} total 197
   ```
2. **15 repaired extra vectors vs original exe:**
   ```powershell
   python work\verify_extra_exe_a13.py
   ```
   ```text
   A5_X47..A5_X72 (15 changed IDs): all MATCH, state_diffs={}, events_equal=True, extra_diffs={}
   SUMMARY {"total": 15, "match": 15, "mismatch": 0}
   ```
3. **Owner branch `8a4bf131` full scoring surface** (`work\owner37`, fresh
   `work\build-owner37`):
   ```text
   ctest -R scoring -E scoring_ui         -> 4/4 Passed
   ctest -R scoring_ui                    -> 4/4 Passed
   python tools\gameplay\p07_validate.py --exe -> OVERALL PASS
   conformance --extra-vectors            -> p07_476 476/476 PASS; extra 72/72 PASS
   dg_scoring_recovered_tests             -> 476/476 + Overkill 19/19
   facade / legacy scoring                -> 8/8 / 17/17
   test_p16_agent4_result_ui_audit.py     -> 20 tests OK
   test_p16_agent45_signed_number.py      -> 8 tests OK
   p16_agent4_result_ui_oracle.py --check -> crosschecked 109, differences=0, OK
   p16_agent4_static_audit.py             -> 366 checks, 0 failed
   ```
   Raw logs: `reports/evidence/fix03/agent13_round2/logs/owner37_*.txt`.
4. **My branch after porting repaired extra vectors** (`repo`, rebuild
   `work\build-fix03-a13` targeted binaries):
   ```text
   ctest -R scoring -E scoring_ui -> 4/4 Passed
   p07_validate.py --exe          -> OVERALL PASS (476/476 ...)
   conformance --extra-vectors    -> 476/476 PASS; extra 72/72 PASS
   dg_scoring_recovered_tests     -> 476/476 + Overkill 19/19
   ```
   Raw logs: `logs/branch13_*.txt`. Note my helper branch intentionally does not
   duplicate the owner's downstream pin refreshes (agent-4 oracle/static audit and
   scoring_ui pins), which live in `8a4bf131` and pass there.

### Handoff (round 2)

* Owner agent-37 (`8a4bf131`): verified independently; no changes requested. All
  round-2 checks pass on this RDP; 15/15 repaired extra vectors match the original
  exe. The one un-emulated field (`MakeLevelUpParamDiff` level-up param display
  rows) is covered by the candidate C++ vector path, not exe memory — keep it
  listed as a harness limitation, not a pass claim.
* My helper branch `agent-13/help-fix03` carries the exe-verified repaired
  `p16_agent5_extra_vectors.json` (same blob as `8a4bf131`) plus round-2 evidence;
  it can be merged or ignored since the owner already has the identical file.
