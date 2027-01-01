# fix12c — helper agent-39: independent F6 emulation witness, reset/current_game_level test, LP + add_battle_xp verification, honest blocked residuals

## Summary

HELPER verification on branch `agent-39/help-fix12c`, based on owner
`agent-22/fix12c` @ `04cb1fcf` (`origin/agent-22/fix12c`; done ref
`origin/done/fix12c` @ `20d0c7a9`). I independently reviewed and re-verified all
four fix12c scope items against the pinned original Shipping exe and recovered
host code, and found **no remaining mismatch** in the F6 reader, the LP
ctor/reset/new-game residual, `current_game_level`, or
`MemoryProgressService::add_battle_xp`.

Deliverables added on the helper branch:

- **New independent F6 emulation-witness probe**
  `tools/parity/fix12_agent39_retry_emulation_witness.py` with tests
  `tests/parity/test_fix12_agent39_retry_emulation_witness.py` and committed
  evidence under `reports/evidence/fix12/agent-39/`. It does not just compare
  tables: it Capstone-decodes the original Shipping exe instructions of
  `GetRetryOpenLevelOptions` impl `0x144e65a70..0x144e65be6`, `ChallengeCheck`
  `0x144e0c370..0x144e0c39b` and `ShippingDemoFlag` `0x144480680` and
  **emulates** them instruction-by-instruction (tiny stubs only for the GI
  getter `0x143d87310`, subsystem getter `0x144da8e20`, FString ctor/free and
  alloc/memcpy helpers) over 384 cross-product rows plus 24 raw-argument rows.
  Result: **0 mismatches**, full precedence confirmed.
- **Independent static anchors** (Capstone-decoded from the same exe): 19/19 F6
  anchors, 18/18 related anchors covering the ctor (`+0x19c=1`, LP/MaxLP=0),
  `ApplyLevelRow`, reset-core final-level Hard override, sole `+0x3f0` writer,
  `StartNewGameWithDifficulty` writes, and `AddBattleXP` run-alcohol/INT_MAX/
  `ApplyLevelRow` sequence.
- **Coverage gap fixed in C++ tests**:
  `tests/gameplay/test_main_game_session_results.cpp` now tests the
  reset/new-game recompute with `current_game_level == 5` (final game level)
  forcing Hard on a stored Normal difficulty: XP=63 yields level 2 / LP=0 /
  MaxLP=0 instead of Normal level 3 / LP=1, and the override persists across
  `start_new_game_with_difficulty(Normal)` because reset does not write
  `+0x19c`. +29 lines.
- **Evidence-hash fix in owner ledger**: regenerated
  `reports/evidence/fix12/agent22c/f6_witness_ledger.json` with the tool using
  the committed `f6_witness_ctest.txt`; verdict PASS. The committed ledger had
  stale `ctest_output` bytes/sha (5556 B / `2cad39ab…`, a CRLF working-copy
  hash) vs the committed blob (5451 B / `e02c0693…`) and the pre-helper
  results-test hash; regeneration updates only those two hash entries.
- **AddBattleXP verification**: C++ conformance runner
  `dg_p16_agent5_scoring_conformance.exe --vectors repo\analysis\gameplay\scoring_vectors.json`
  matched **414/414** expected outputs, including **H3 add_battle_xp 28/28**;
  `MemoryProgressService::add_battle_xp` is present
  (`src/gameplay/main_game_session.cpp:403-445`) and wired to
  `rec_scoring::add_battle_xp`.
- **Blocked residuals re-confirmed truthfully**: `B_RETRY_OPTION_BYTES`,
  `B_RUNTIME_CAPTURE`, `B_SHOW_GROWTH_LEFT` and PS4 console evidence remain
  BLOCKED; no fake pass is claimed.

## Findings

### 1. F6 `GetRetryOpenLevelOptions` — verified by instruction-level emulation of original exe bytes

Pinned exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

- `.pdata`: impl `0x144e65a70..0x144e65be6` unwind `0x1481efe1c`;
  `ChallengeCheck` `0x144e0c370..0x144e0c39b` unwind `0x148175954`; thunk
  `0x144d208e0..0x144d2095a` unwind `0x148175e24`; demo flag `0x144480680`
  has **no** pdata entry and its shipped bytes are `32 c0 c3` (`xor al, al; ret`
  → returns 0 / not demo).
- Literals read from `.rdata`: `From=Continue?` @ `0x14793e968`,
  `From=NewGame?` @ `0x14793e988`.
- Emulated precedence (384 rows, 0 mismatches vs Python transcription of host
  `rec_scoring::get_retry_open_level_options`):
  1. `!has_gi || !subsystem_present` → `From=NewGame?`
  2. `ChallengeCheck(subsystem, challenge_flag_3f0, demo_build)` true
     (shipping demo=false and low byte `+0x3f0 == 1`) → `""`
  3. low byte `+0x1b7 != 0` → `From=Continue?` (checked **before** `+0x1d4`/`+0x1b5`)
  4. low byte `+0x1d4 != 0 || +0x1b5 != 0` → `""`
  5. else → `From=NewGame?`
- Counts over the 384-row emulation witness: `{"": 33, "From=Continue?": 56,
  "From=NewGame?": 295}`; executed 47..94 x86 instructions per row. Every row
  filled decoy subsystem bytes `+0x1b0/+0x1b4/+0x1b6/+0x1b8/+0x1c8/+0x41a/+0x41c`
  with `0xAA`; none influenced the result.
- `ChallengeCheck` emulation 12/12 over challenge bytes `{0,1,2,255}` × demo
  mode `{shipping bytes, hook true, hook false}`; only `challenge==1 && !demo`
  returns true. Counterfactual demo hook true bypasses challenge; Shipping
  bytes always return 0.
- Raw-argument masking: 24 rows over raw values `-1,0,1,2,0xFF,0x100,0x101,0x1FF`
  for challenge/continue fields matched the host 0xFF masks (emulation writes
  only the low byte to subsystem memory; high/negative bits ignored).
- Cross-checks: agent-22's committed 32-row truth table 32/32 matched, and the
  emulated table vs a22's rows 32/32 matched (a22 counts
  `{"": 11, "From=Continue?": 4, "From=NewGame?": 17}`, 13 extra cases
  recorded); U16 vectors 15/15 matched.
- Host duplicates agree with the recovered precedence:
  `src/gameplay/scoring_recovered.cpp:1332-1347`,
  `src/scoring_ui/recovered_result_composition.cpp:467-494`, and
  `src/gameplay/main_game_session.cpp:638-646` (default policy).

### 2. `current_game_level` + LP residual — host code matches original, reset final-level override was untested

- Original ctor `0x144d11460` (decoded): `0x144d11472: xor edi, edi`;
  `0x144d11474: mov dword ptr [rbx + 0x19c], 1` (level 1);
  `0x144d11683: mov qword ptr [rbx + 0x244], rdi` → LP `+0x244` and MaxLP
  `+0x248` both 0; `0x144d1168a: mov qword ptr [rbx + 0x24c], 1` (level 1, XP 0);
  `0x144d11695: mov byte ptr [rbx + 0x254], dil` (difficulty 0). This matches
  `ProgressSnapshot` defaults `lp=0, max_lp=0, player_level=1, total_xp=0,
  current_game_level=1, difficulty=Normal`.
- `ApplyLevelRow` `0x144e05e50` (decoded): `0x144e05efc: mov eax, [rdi+0x1c]`
  (row LP), `0x144e05f04: mov [rbx+0x248], eax`, `0x144e05f0d: mov [rbx+0x244], eax`.
- `ResetOrTransitionCore` `0x144e106f0` reset path (decoded inline):
  `0x144e11142` writes `+0x254`; `0x144e11151` writes `+0x250`
  (`max(0, saved xp)`); `0x144e1118d..0x144e111a5` computes the effective
  difficulty: `ecx = [rax+0x120]` (game level count); if `ecx > 1` and
  `[rdi+0x19c] == ecx` → difficulty 1 (Hard); otherwise stored `+0x254`.
  Then `0x144e111b5` calls `0x144e0ad70` (GetEffectiveTotalXP),
  `0x144e111c5` calls `0x144e07fb0` (CalcLevelForXP), stores level `+0x24c` at
  `0x144e111e9`, calls `0x144e0b130` and `0x144e111ff: call 0x144e05e50`
  (ApplyLevelRow). No write to `+0x19c`; no `+0x244/+0x248` writes outside
  ApplyLevelRow.
- `StartNewGameWithDifficulty` `0x144e13350` (decoded): clears `+0x1b0`
  (`0x144e1339f`), clears `+0x1d4` (`0x144e133a5`), writes difficulty `+0x254`
  at `0x144e133b8` (restoring old byte at `0x144e133cf` if reset fails),
  calls `0x144e106f0` at `0x144e133c1`; no `+0x19c` write.
- Host `MemoryProgressService::reset_recovered_progress_baseline()`
  (`main_game_session.cpp:454-495`) computes `get_difficulty(probe,&rule,false)`,
  clamps XP to `>=0`, computes effective XP/level, clamps level, and sets
  LP=MaxLP to the DT row LP; `start_new_game_with_difficulty`
  (`main_game_session.cpp:507-519`) writes the new difficulty then calls the
  same recompute. This matches the original reset path.
- **Gap found and fixed**: existing tests covered final-level Hard override
  only in `add_battle_xp`, not in reset/new-game recompute. Added reset test
  asserts XP=63 / stored Normal / `current_game_level=5` → total 63, level 2,
  LP 0, MaxLP 0; `current_game_level` stays 5; then
  `start_new_game_with_difficulty(Normal)` keeps level 2 / LP 0 / MaxLP 0
  (Normal would give level 3 / LP 1 at XP=63). Passed in
  `dg_gameplay_session_tests` 51/51.
- Sole `+0x3f0` writer anchor `0x144e134b7: mov byte ptr [rbx+0x3f0], bpl`
  (inside `0x144e13420`; also manages `+0x3d8/+0x3e0/+0x3e8`); a40's wider scan
  reported 35 writer sites / 15 decoy writes (CHECK PASS).

### 3. `MemoryProgressService::add_battle_xp` — present, semantics confirmed by original disasm + 28/28 H3 vectors

- Original `AddBattleXP` `0x144e05570` decoded: reads run alcohol `+0x258` at
  `0x144e0557a` and zeroes it at `0x144e05585` (`xor ebp, ebp` at
  `0x144e05580`); negative amount clamps to 0 (`0x144e05591: cmovs r8d, ebp`);
  `<= 0` or rows `+0x2d8 == null` early-out (`0x144e05598`/`0x144e055a5`);
  total XP `+0x250` adds amount and saturates at `0x7fffffff`
  (`0x144e055b9: add rdx, rax`, `0x144e055d0: cmovl eax, edx`, stored at
  `0x144e055d3`); calls `0x144e0ad70` (effective XP), `0x144e0aad0`
  (GetDifficulty), `0x144e07fb0` (CalcLevelForXP); compares candidate level vs
  stored `+0x24c` (`0x144e05622`); on level-up updates level, calls
  `0x144e05e50` ApplyLevelRow (`0x144e0567c`) and applies LP carry clamp
  (`0x144e05681..0x144e056ad`).
- Host `MemoryProgressService::add_battle_xp` present
  (`src/gameplay/main_game_session.cpp:403-445`): copies
  total_xp/level/lp/max_lp/difficulty/`current_game_level`/run_alcohol_consumed
  into `rec_scoring::PlayerState`, calls
  `rec_scoring::add_battle_xp(state, amount, &rows, &rule)`, writes back
  total_xp/level/lp/max_lp/run_alcohol_consumed.
- C++ conformance runner output compared to
  `analysis/gameplay/scoring_vectors.json`: 414/414 outputs matched, including
  **H3 28/28**; `p07_validate.py --exe` OVERALL PASS (vectors 414/414, units 30).
- Residual (documented in code): the once-ever `+0x41a` broadcast flag is not
  surfaced through the `ProgressService` interface.

### 4. Owner evidence ledger consistency

- At `04cb1fcf`, `reports/evidence/fix12/agent22c/f6_witness_ledger.json`
  recorded `cpp_verification.ctest_output` as `bytes=5556,
  sha256=2cad39ab039ca7230266e52c39f7861103efcff49dff016f83a68c6df862b4f0`,
  but the committed `f6_witness_ctest.txt` blob is 5451 bytes, sha256
  `e02c0693e28ab1866c9255a002408d3fb8d9fe909627ea1d72cd632d77d10faf` (the
  5556-byte value is the CRLF working-copy size; `.gitattributes` stores LF).
- Rerunning `tools/parity/fix12_agent22c_retry_witness_ledger.py` with the
  committed ctest output gives verdict PASS and updates that hash plus the
  results-test hash (due to my +29 line test addition:
  128,636 B / `e75eb061…` → 130,150 B / `0a82fef2…`). Only these two entries
  change in the ledger JSON; the regenerated ledger is committed so hashes
  match files on the branch.

### 5. Truthfully BLOCKED residuals (unchanged, no fake pass)

- `B_RETRY_OPTION_BYTES`: live per-result subsystem flag byte state/timing at
  the `GetRetryOpenLevelOptions` call was not captured from the original
  runtime; static writer sites and the 16-case post-reset outcome table are
  pinned (a40 probe CHECK PASS).
- `B_RUNTIME_CAPTURE`: no live original Windows-runtime capture or PS4 console
  capture was performed; all evidence is static original-exe bytes +
  recovered vectors + host unit tests.
- `B_SHOW_GROWTH_LEFT`: out-of-slice; `ShowGrowthScreenLeftOnly` body remains
  undecoded (names for `+0x1b0/+0x1b4/+0x1b6/+0x1c8` unrecovered).
- PS4 console evidence pending (host build only; `target_ps4` OFF).
- Host assumptions noted for handoff: `challenge_choice_only` is a documented
  host policy bridge that forces challenge `+0x3f0` to 1 (`main_game_session.cpp:641`);
  I found no static proof linking WB_GameOver `bChallengeChoiceOnly` to subsystem
  `+0x3f0`. `set_current_game_level` has no production caller in `src/` (only
  tests call it), so production currently never reaches the final-level Hard
  override through `current_game_level` (default 1); semantics are implemented
  and now tested.

## Changes

- Added `tools/parity/fix12_agent39_retry_emulation_witness.py` (Capstone decode
  + x86-64 emulation witness, anchors, raw-masking table, cross-checks).
- Added `tests/parity/test_fix12_agent39_retry_emulation_witness.py` (6 stdlib
  unit tests: schema/pins/totals, canonical hash, 384-row precedence, 18
  related anchors, text artifacts, live original-exe reproduction).
- Added `reports/evidence/fix12/agent-39/retry_emulation_witness.json` (129,153 B,
  sha256 `68bbab42f84e4b0e53348b1b773210741e9bfa6fbf05df5f7b6c19bc0ee87247`),
  `.txt` (29,409 B) and `retry_emulation_witness_stdout.txt`.
- Edited `tests/gameplay/test_main_game_session_results.cpp`: reset/new-game
  final-level Hard-override test block (+29 lines).
- Edited `tools/parity/README.md`: documented the new probe.
- Regenerated `reports/evidence/fix12/agent22c/f6_witness_ledger.json` (tool
  output, verdict PASS; two hash entries updated as described above).
- Added this report `reports/helpers/fix12c-agent-39.md`.

## Verification

All commands run on Windows host (agent-39 RDP), original exe at the pinned
cache path, build directory `C:\dgps4-a39\work\build_fix12c_head_a39` configured
from the edited repo tree with CMake/Ninja/MinGW Release (`DG_BUILD_TESTS=ON`,
`target_ps4` OFF; CMake reported FFmpeg not found so the software video decode
hook is not compiled in this host build — unrelated to this slice).

Commands and observed results:

1. Configure/build:
   `cmake -S repo -B work\build_fix12c_head_a39 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=ON`
   then `ninja -C work\build_fix12c_head_a39 -j 8` — build OK (667 edges,
   final `dg_runtime_app_tests.exe` linked).
2. `ctest --test-dir work\build_fix12c_head_a39 -j 4` — **100% tests passed,
   0 failed out of 201** (final rerun Total Test time 14.90 s; logs
   `work\a39_fix12c\ctest_head*.log`). Final `ninja -C work\build_fix12c_head_a39 -j 8`
   reported `no work to do` after all edits.
3. `work\build_fix12c_head_a39\bin\dg_gameplay_session_tests.exe` —
   **Summary: 51/51 tests passed, 0 failed checks**; includes
   `r15_progress_add_battle_xp_recovered_semantics` (with the new reset
   final-level block) and `fix12c_f6_retry_open_level_witness_table` printing
   `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`.
4. `work\build_fix12c_head_a39\bin\dg_p16_agent5_scoring_conformance.exe --vectors repo\analysis\gameplay\scoring_vectors.json` —
   exit 0; parsed 414 JSON outputs, **414/414 matched** `expected` values in
   `scoring_vectors.json`, **H3 28/28 matched** (log
   `work\a39_fix12c\scoring_conformance.log`).
5. `python tools\parity\fix12_agent39_retry_emulation_witness.py --out reports\evidence\fix12\agent-39` —
   `VERDICT: PASS`; exe pin OK; pdata impl
   `0x144e65a70..0x144e65be6` unwind `0x1481efe1c`, challenge
   `0x144e0c370..0x144e0c39b` unwind `0x148175954`, thunk
   `0x144d208e0..0x144d2095a` unwind `0x148175e24`, demo_flag None;
   anchors 19/19; related anchors 18/18; literals `From=Continue?` /
   `From=NewGame?`; shipping demo flag `32c0c3`; ChallengeCheck emulation 12/12;
   emulation witness rows 384 mismatches 0 counts
   `{"": 33, "From=Continue?": 56, "From=NewGame?": 295}` steps 47..94;
   raw argument masking rows 24 mismatches 0; agent-22 crosscheck rows 32/32,
   emulated_vs_a22 32; U16 vectors 15/15; canonical_sha256
   `4da3f7a7f8ac6564ea3918e9ea4c78e6563643c03ff2967f3854a1f6324940f7`.
6. `python -m unittest tests.parity.test_fix12_agent39_retry_emulation_witness -v` —
   6 tests OK (including live original-exe reproduction of committed evidence);
   combined
   `python -m unittest tests.parity.test_fix12_agent39_retry_emulation_witness tests.parity.test_fix12_agent40_retry_writers_probe`
   — 16 tests OK.
7. `python tools\parity\fix12_agent22_retry_open_level_options.py --exe <orig exe> --out work\a39_fix12c\a22_head_rerun` —
   `VERDICT: PASS` (u16 vectors 10/10 matched; Capstone ranges thunk 36 /
   impl 109 / ChallengeCheck 17 / ShippingDemoFlag 2 instructions).
8. `python tools\parity\fix12_agent40_retry_writers_probe.py --exe <orig exe> --check reports\evidence\fix12\agent-40\retry_writers_probe.json --quiet` —
   `CHECK PASS` (`named_entries=7/7 byte_anchors=115/115 call_checks=19/19
   pdata_chunks=9/9 xrefs=10/10 model_outcome_rows=16
   probe_canonical_sha256=bf93827b978bdce753f385891ccabf839c34c194dc2bb692143ea198e2d9e2e9`).
9. `python tools\parity\fix12_agent22c_retry_witness_ledger.py --ctest-output reports\evidence\fix12\agent22c\f6_witness_ctest.txt` —
   `F6 witness ledger verdict: PASS`, base rows 64 counts new=49 continue=4
   empty=11, agent22 probe ok rows 32 extra 13, a40 probe ok outcome_rows 16
   counts `{"": 8, "From=NewGame?": 6, "From=Continue?": 2}`, cpp witness
   checked=True.
10. `python tools\gameplay\p07_validate.py --exe <orig exe>` — `OVERALL PASS`:
    hashes 5/5, vectors 414/414 units=30, dossier items 30/30, constants
    111/111, exe 88/88 + data_checks 14/14, sha256
    `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
    size 151,393,064 image_base `0x140000000`.
11. p20 trace checks: `p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl`
    PASS (sha256 `f1d10cbae8fd421ed3849d76ebfe03b516045779e7d93b83eb03799a61adbe12`,
    106,311 bytes, 769 records); `check-golden` PASS; `p20_agent47_scoring_flow_audit.py`
    checks 79/79 PASS.

Failures encountered during work (fixed before final): my emulator initially
reset caller-supplied `rcx/rdx` after initialization (fixed by passing
`init_regs`); the first witness test run had a stale canonical pin and an
assertion ordering bug on no-GI rows (both fixed); `fix12_agent22c_retry_witness_ledger.py`
without `--ctest-output` fails by design and wrote a temporary FAIL (restored,
then regenerated with committed ctest output → PASS); I initially piped the
conformance executable through `Select-Object -First 3`, truncating its
stdout (rerun without early pipe close → 414/414).

## Handoff / Next steps

- Integrator (agent-20 / owner agent-22): merge or cherry-pick this helper
  commit on `agent-39/help-fix12c` on top of `agent-22/fix12c` `04cb1fcf`.
  It is additive (new probe/test/evidence, one test block, README line) plus
  the owner-ledger hash refresh; no production source lines changed.
- Owner/integrator: message the final helper SHA in `#fix12c` (a20 requested
  the final SHA for `fix12` integration). No production behavior change was
  needed for F6/LP/add_battle_xp in this slice; keep the documented blockers
  (`B_RETRY_OPTION_BYTES`, `B_RUNTIME_CAPTURE`, `B_SHOW_GROWTH_LEFT`, PS4
  console capture) marked BLOCKED until a real original-runtime/console capture
  exists.
- Follow-ups outside this helper slice (recorded, not changed): wire a
  production caller for `set_current_game_level` when the game-level flow
  advances so final-level Hard forcing is live outside tests; document or
  recover the WB_GameOver `bChallengeChoiceOnly` ↔ subsystem `+0x3f0` link if
  evidence is found; surface the AddBattleXP `+0x41a` broadcast flag if the
  ProgressService consumer needs it.
