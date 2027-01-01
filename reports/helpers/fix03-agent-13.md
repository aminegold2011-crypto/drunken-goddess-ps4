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

## Round 3 - exe differential fuzz finds and fixes four int32 wrap mismatches

### Summary (round 3)

Owner head `0aafad13` (`origin/agent-37/fix03`) was independently re-verified on
this RDP (adapted 197/197 MATCH, `p07_validate --exe` PASS, 476/476 C++ vectors,
8/8 facade, 17/17 legacy, 6/6 extra M5/M6), then tested with a NEW deterministic
randomized + boundary differential fuzz against the original shipping exe. The
fuzz and a targeted int32-boundary probe found **real exe-vs-port mismatches at
four int32-overflow sites**, all present in the unmodified owner head
(`tools/gameplay/p07_scoring_model.py` sha256
`6cd5664296fea3a5d3b5a02ba162217d958420434b0ce9bb03c3df6607160081`, model run
from a fresh detached worktree at `0aafad13`):

* `GetCumulativeXPTable` prefix-sum accumulator wraps at 32 bits.
* `CalcLevelForXP` accumulator and stored `xp` compare are signed int32.
* `GetDifficultyPreview` bonus deltas are 32-bit `sub` + `cmovs`, i.e. wrap first,
  then clamp negatives to 0 (not a 64-bit subtraction).
* `AddBattleXP` level-up LP update (`old_lp + max(0, new_max_lp - old_max_lp)`,
  signed min with `new_max_lp`, floor 0) is int32 wrap-then-clamp.

I merged owner head `0aafad13` into `agent-13/help-fix03` and fixed all four
sites in the Python model and C++ recovered runtime with exe-disassembly backing,
added exe-recorded regression tests, and re-ran every check. No committed vector
expected value was changed to match the port; `analysis/gameplay/scoring_vectors.json`
was regenerated with `--emit-vectors` and differs from owner only in
`model_sha256` (476/476 outputs identical). Against owner head the helper branch
now differs only in the two source files, two test files, the model hash pin, this
report, and `reports/evidence/fix03/agent13_round3/`.

| Check (round 3) | Pre-fix (owner `0aafad13`) | Post-fix (helper branch) |
| --- | --- | --- |
| New randomized/boundary fuzz (632 cases, seed 20270101, 15 groups) | 630 MATCH / 2 MISMATCH | **632 MATCH / 0 MISMATCH** |
| Targeted int32 boundary probe (1054 cases) | 177 MISMATCH (cum 92, calc 50, preview 20, add_xp 15) | **0 MISMATCH** |
| `verify_fixtures.py` exe-vs-model fixtures (10) | 10/10 mismatched fixtures | **10/10 MATCH** |
| Adapted agent-43 probe (197 cases) | 197/197 MATCH | **197/197 MATCH** |
| Extra M5/M6 probe (6 cases) | 6/6 MATCH | **6/6 MATCH** |
| Python int32 regression unittest (new) | n/a | **9/9 OK** |
| `dg_scoring_recovered_tests` | 476/476 + behavior 19/19 | **476/476 + behavior 27/27** |
| `dg_p16_agent47_scoring_facade_tests` / `dg_scoring_tests` | 8/8 / 17/17 | **8/8 / 17/17** |
| `p07_validate.py --exe` | PASS 476/476 | **PASS 476/476**, dossier 30/30, constants 111/111, exe 88/88 + data 14/14 |
| p16 agent-5 conformance (`--self-reference --extra-vectors`) | PASS 476/476 + 72/72 | **PASS 476/476 + 72/72** |
| C++ runner on 580 fuzz vectors vs Python runner | n/a | **579 exact JSON + 1 double-rounding-only, 0 real mismatch** |

### Findings (round 3)

Exe under test: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(151,393,064 B, image base `0x140000000`). Full disassembly dumps are in
`reports/evidence/fix03/agent13_round3/disasm_{cumulative,calc_level,preview,add_xp}.txt`.

1. **`GetCumulativeXPTable` `0x144e0a7b0`** - `0x144e0a828 add edi, ecx`
   accumulates in 32 bits and `0x144e0a84e mov dword ptr [rax+rcx*4], edi`
   stores the wrapped dword. Owner model accumulated in unbounded Python/int64.
   Targeted example (`cum_-2147483648_-2147483648_0`): exe
   `[-2147483648, 0, -2147483648]` vs owner port
   `[-2147483648, -4294967296, -6442450944]`.
2. **`CalcLevelForXP` `0x144e07fb0`** - `0x144e080c3 add esi, eax` wraps the
   prefix accumulator in 32 bits; `0x144e080c5 cmp dword ptr [rsp+0x88], esi;
   jl` is a signed 32-bit compare against the stored `xp` argument. Examples:
   rows `[INT_MIN, -1]`, `xp=-1` -> exe level 1 vs owner 2; rows `[1, INT_MAX]`,
   `xp=1` -> exe level 2 vs owner 1.
3. **`GetDifficultyPreview` `0x144e0abb0`** - the four bonus deltas use 32-bit
   `sub` followed by `cmovs` with 0:
   `0x144e0acc6 sub edx, ecx; 0x144e0accb cmovs` (AlcoholMax out[8]),
   `0x144e0acce sub eax,[r8+0x1c]; 0x144e0acd5 cmovs` (LP out[9]),
   `0x144e0acde sub eax,[r8+0x14]; 0x144e0ace2 cmovs` (Trick out[10]),
   `0x144e0acf1 sub ecx, eax; 0x144e0acf3 cmovs` (Hand out[11]).
   So the exact semantic is `max(0, s32(a - b))`: wrap to signed int32 first,
   then replace negative sign-bit results with 0. Examples: preview LP row2=0,
   row1=`INT_MIN` -> exe out[9]=0 vs owner 2147483648; row2=`INT_MIN`,
   row1=1 -> exe out[9]=2147483647 vs owner 0; same wrap for TrickCount
   out[10].
4. **`AddBattleXP` `0x144e05570` LP update** - after `ApplyLevelRow`, with
   `edx = new_max_lp` (row.LP), `ebx = old_max_lp`, `r8d = old_lp`:
   `0x144e05691 sub eax, ebx; 0x144e05693 cmovs eax, 0` (gain),
   `0x144e05697 add eax, r8d` (int32 wrap),
   `0x144e0569a cmp eax, edx; cmovl edx, eax` (signed min with `new_max_lp`),
   `0x144e056a2 test edx, edx; cmovg edx, 0` (floor 0).
   Formula: `lp = max(0, min_signed(new_max_lp, s32(old_lp + max(0, s32(new_max_lp - old_max_lp)))))`.
   Examples: `old_lp=INT_MIN, old_max=INT_MIN, new_max=1` -> exe `lp=0` vs
   owner 1; `old_lp=INT_MAX, old_max=0, new_max=1` -> exe `lp=0` vs owner 1.
   The `+0xc0` LP event sequence matches exe once `lp` is fixed (previously 15
   combos also had extra/missing `+0xc0` events).

The randomized fuzz also exposed an **emulator fixture gap only** (not a scoring
mismatch): `par03_emu43.py` leaves VCRUNTIME/ucrt import slots as raw PE
import-by-name RVAs (`0x862ae74` etc.). `CalcDrinkDeckBonus` grows a `TSet` and
calls `memmove`/`memset` through them when >3 alcohols are played.
`reports/evidence/fix03/agent13_round3/scoring_emu_ext.py` subclasses `Emu43`
and wires IAT slots `0x1468f2448` memmove, `0x1468f24a8` memcpy, `0x1468f2450`
memset, `0x1468f2488` memcmp, `0x1468f2820` malloc, `0x1468f2858` calloc,
`0x1468f2830` realloc, `0x1468f2818` free; the original exe function bodies run
unmodified. Fuzz group breakdown: 632 cases = effective 56, calc_level 52,
cumulative 36, preview 44, get_difficulty 28, apply_level_row 52, add_battle_xp
52, add_coin_helper 52, set_coin 32, add_coin 32, excess 24, overkill 40,
coin_mult 44, victory 44, deck 44. Pre-fix mismatch IDs:
`A13R3_cumulative_012` and `A13R3_preview_032`.
Targeted probe counts: cumulative 162, calc_level 490, preview 196, excess 81,
add_xp_lp 125 (1054 total); pre-fix 177 mismatches by group: cumulative 92,
calc_level 50, preview 20, add_xp_lp 15; `excess` 81/81 and `apply_level_row`
0 mismatches both before and after.

### Changes (round 3)

* `tools/gameplay/p07_scoring_model.py` (sha256 `0dc5ea197ecb...`):
  `get_cumulative_xp_table` uses `acc = s32(acc + s32(inc))`;
  `calc_level_for_xp` casts `xp = s32(int(xp))` and uses `acc = s32(acc + s32(inc))`;
  `add_battle_xp` uses the exe int32 gain/wrap/signed-min/floor sequence;
  `get_difficulty_preview` computes out[8..11] as `max(0, s32(a - b))`.
* `src/gameplay/scoring_recovered.cpp` (sha256 `d08d32bafd36...`): matching
  fixes using the existing `s32()` helper for all four functions.
* `tests/gameplay/test_p07_scoring_int32_wrap.py` (new, 9 unittest cases with
  exe-recorded expected values; standalone, no exe/Unicorn needed at test time).
* `tests/gameplay/test_scoring_recovered_vectors.cpp`: added 8 direct C++
  behavior checks for the same wrap cases (behavior checks 19 -> 27, committed
  476-vector corpus unchanged).
* `analysis/gameplay/scoring_vectors.json`: regenerated by
  `python tools\gameplay\p07_validate.py --emit-vectors`; only `model_sha256`
  changed (`6cd56642...` -> `3df4a2a2...` is the file hash; model hash line is
  `0dc5ea197ecb...`); 476 vectors and expected values unchanged. Owner's
  `p07_vectors.py`, dossier/docs, `p16_agent5_extra_vectors.json`, and shared
  evidence were kept at `0aafad13` to avoid vector-ID drift (owner uses
  `H8_U09_014/015_*_lowbyte0/1`, helper's older branch had a duplicate two-vector
  naming variant that I dropped in the merge resolution).
* Evidence directory `reports/evidence/fix03/agent13_round3/` (2.1 MB derived
  data, no original game binaries): `fuzz_exe_diff.py`, `scoring_emu_ext.py`,
  `targeted_probe.py`, `verify_fixtures.py`, `compare_cpp_fuzz.py`,
  `fuzz_results_{prefix,final}.json`, `fuzz_vectors_final.json`,
  `fuzz_std{out,err}_{prefix,final}.txt`, `targeted_mismatches_{prefix,final}.json`,
  `targeted_probe_{prefix,final}.out`, `verify_fixtures_{prefix,final}.out`,
  `cpp_outputs_final.jsonl`, `cpp_fuzz_compare.json`, `adapted_197_final.{json,txt}`,
  `extra_m5_m6_final.json`, `p07_validate_final.txt`, `conformance_final.txt`,
  `py_unittest_final.txt`, `recovered_tests_final.txt`, `facade_tests_final.txt`,
  `scoring_tests_final.txt`, `disasm_*.txt`, and `round3_summary.json`.
  `par03_agent43_results_fix03b.json` (owner-shared tracked file) was left at its
  owner content; this branch's regenerated copy with final hashes is
  `adapted_197_final.json`.

### Verification (round 3)

All C++ builds on this RDP used CMake 3.31 + Ninja + `C:/mingw64/bin/g++.exe`
14.2.0 Release, `-DDG_BUILD_TESTS=ON`, fresh build directory
`work\r3_build_fixed` configured from this repo. Exact commands and outputs:

1. **Model hash/vector pin and validator** (run from repo):
   ```powershell
   python -X utf8 tools\gameplay\p07_validate.py --emit-vectors
   python -X utf8 tools\gameplay\p07_validate.py --exe
   ```
   ```text
   WROTE analysis\gameplay\scoring_vectors.json vectors=476 bytes=288776
   [data] hashes 5/5 PASS
   [vectors] 476/476 PASS units=30
   [dossier] items 30/30 resolved=18 partial=12 blocked=0 referenced_vectors=476 PASS
   [constants] 111/111 PASS
   [exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS
   OVERALL PASS
   ```
2. **New randomized/boundary fuzz** (ported alias diffs; run from repo root
   using evidence scripts; external exe at `C:\dgps4-cache\original`):
   ```powershell
   python -X utf8 reports\evidence\fix03\agent13_round3\fuzz_exe_diff.py `
     --candidate . --emu-dir reports\evidence\fix03 `
     --out reports\evidence\fix03\agent13_round3\fuzz_results_final.json `
     --vectors-out reports\evidence\fix03\agent13_round3\fuzz_vectors_final.json
   ```
   Pre-fix run against detached `work\r3_owner` (`0aafad13`, model sha
   `6cd56642...`): `total 632`, `summary {'MATCH': 630, 'MISMATCH': 2}`,
   mismatch IDs `A13R3_cumulative_012`, `A13R3_preview_032`.
   Post-fix run against this repo (model sha `0dc5ea19...`): `total 632`,
   `summary {'MATCH': 632}`, `vector_count 580`, `mismatch_ids []`.
   Logs: `fuzz_stdout_{prefix,final}.txt`, `fuzz_stderr_{prefix,final}.txt`.
3. **Targeted int32 boundary probe** (1054 cases):
   ```powershell
   python -X utf8 reports\evidence\fix03\agent13_round3\targeted_probe.py `
     --candidate <owner-worktree> --emu-dir <owner>/reports/evidence/fix03 `
     --out reports\evidence\fix03\agent13_round3\targeted_mismatches_prefix.json
   python -X utf8 reports\evidence\fix03\agent13_round3\targeted_probe.py `
     --candidate . --emu-dir reports\evidence\fix03 `
     --out reports\evidence\fix03\agent13_round3\targeted_mismatches_final.json
   ```
   ```text
   pre : COUNTS {'cumulative': 162, 'calc_level': 490, 'preview': 196, 'excess': 81, 'add_xp_lp': 125}
         MISMATCHES 177
         BY GROUP Counter({'cumulative': 92, 'calc_level': 50, 'preview': 20, 'add_xp_lp': 15})
   post: COUNTS {'cumulative': 162, 'calc_level': 490, 'preview': 196, 'excess': 81, 'add_xp_lp': 125}
         MISMATCHES 0
         BY GROUP Counter()
   ```
4. **Fixture check** (`verify_fixtures.py`, 10 fixtures): pre-fix (owner
   `0aafad13`) all 10 fixtures mismatched (`MISMATCH_FIXTURES` lists all ten:
   `cumulative_wrap`, `calc_level_{neg,pos}_wrap`, `preview_{lp,trick}_{neg,pos}`,
   `add_xp_lp_{neg_gain,pos_wrap,oldmax_neg}`); post-fix all 10 lines exe == port,
   `MISMATCH_FIXTURES []`; logs `verify_fixtures_{prefix,final}.out`.
5. **Adapted 197-case probe** (`python reports\evidence\fix03\par03_probe43_fix03b.py`):
   `SUMMARY {'MATCH': 197} total 197`, 16 groups all MATCH
   (`adapted_197_final.txt` / `adapted_197_final.json`); extra M5/M6 probe
   `extra_m5_m6.py`: `{'total': 6, 'match': 6, 'mismatch': 0}`.
6. **Python regression test**:
   ```powershell
   python -X utf8 -m unittest tests.gameplay.test_p07_scoring_int32_wrap -v
   ```
   `Ran 9 tests in 0.001s`, `OK`.
7. **C++ recovered tests** (built via
   `cmake -S <repo> -B <work>\r3_build_fixed -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`
   and `ninja dg_scoring_recovered_tests dg_p16_agent5_scoring_conformance dg_p16_agent47_scoring_facade_tests dg_scoring_tests`):
   ```text
   dg_scoring_recovered_tests.exe -> 476/476 matched (0 failed); behavior checks 27/27 passed
   dg_p16_agent47_scoring_facade_tests.exe -> 8/8 passed, 0 failed checks
   dg_scoring_tests.exe -> 17/17 passed, 0 failed checks
   ```
8. **Independent p16 agent-5 conformance**:
   ```powershell
   python -X utf8 tools\gameplay\p16_agent5_scoring_conformance.py `
     --harness <work>\r3_build_fixed\bin\dg_p16_agent5_scoring_conformance.exe `
     --extra-vectors analysis\gameplay\p16_agent5_extra_vectors.json --self-reference
   ```
   ```text
   [reference] checked=476 passed=476 failed=0
   [compare:p07_476] total=476 passed=476 failed=0 ... PASS
   [compare:extra] total=72 passed=72 failed=0 ... PASS
   [result] PASS
   ```
9. **C++ runtime fuzz cross-check**: ran `dg_p16_agent5_scoring_conformance.exe
   --vectors fuzz_vectors_final.json` -> 580 JSONL records (0 errors), then
   `compare_cpp_fuzz.py` against the Python runner outputs:
   `vectors 580, cpp_lines 580, exact_json_matches 579,
   double_equivalent_matches 1, cpp_runner_errors 0, real_mismatches 0`.
   The single non-exact record `A13R3_victory_030` differs only in the
   intermediate `base` field (`4611685797236572262` vs C++ `JsonValue` double
   `4.611685797236572e+18`, since `JsonValue` stores all numbers as double);
   its `reward` and `pre_multiplier_reward` (2147483647) equal the exe result.
   This is a runner JSON representation limitation for >2^53 int64 intermediates,
   not a scoring formula mismatch in the fixed wrap sites.
10. **No regressions in owner checks**: adapted 197/197, extra vectors 72/72,
    p07 476/476, C++ recovered/facade/legacy pass as above. No original exe,
    media, or raw game dumps were committed.

### Handoff / Next steps (round 3)

* Owner agent-37 / board `fix03`: owner head `0aafad13` was marked DONE after
  197/197 adapted and 476/476 vectors, but the new random/boundary exe
  differential proved four int32 wrap mismatches still existed there. Please
  integrate this helper branch (`agent-13/help-fix03`, which merges `0aafad13`
  and adds only the round-3 fixes/tests/evidence) or cherry-pick the source/test
  changes and refreshed `scoring_vectors.json` model hash; then re-run
  `p07_validate.py --exe`, `p16_agent5_scoring_conformance.py --self-reference
  --extra-vectors`, and C++ tests. Do not close fix03 as full parity while the
  four wrap sites remain unfixed on the integrated branch.
* PS4 console validation is still PENDING for this host-testable scoring-core
  fix; no console PASS is claimed here. Pre-existing emulator limitation:
  `MakeLevelUpParamDiff` is hooked to empty TArray in the par03 harness (round-2
  note); the 197/197 adapted probe and 632-case fuzz cover all observable outputs,
  and `extra_m5_m6` remains 6/6 MATCH.
* Durable progress and exact rerun commands are in
  `reports/evidence/fix03/agent13_round3/round3_summary.json`; the helper branch
  is ready to deliver after this report commit.
