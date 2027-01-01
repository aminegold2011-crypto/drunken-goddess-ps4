# fix12e helper agent-57 — W1/ShowOverkillBonus verification, stale-pin refresh and restored counter assertions

## Summary

Verified the W1/ShowOverkillBonus slice on the fix12e owner head (a33
`be02991b`, rebased cleanly onto a33 final `bd369576`; no source/test content
from a33's final commits overlapped this branch). W1 end-to-end behavior is
correct on the merged a57 R3 + a20 F1/F2 + fix03 tree, but the branch had two
test-side gaps:

1. **Six ctests (197/203) failed only on stale inherited pins** from a20's F2
   refresh (`32` ticks / `576` entries / `3a80607ffc002bcb` / seed-12345
   `4e4b5d9d06901372` / playthrough `records=748 body_records=746`). The
   actual deterministic merged-tree values are **153 ticks / 597 entries /
   `d4693f732f73531a`** (seed 12345 **`d0bde3b8aeb579cc`**), playthrough
   **769 records / 767 body / 106311 B / sha256 `a419bbc5...`**, matching
   helper agent-47's `b590bd1f` on the same union. All six are refreshed
   here; r15 and p20 artifacts/docs are refreshed and validate.
2. **The W1 `ShowOverkillBonus` counter was unasserted.** The production
   counter `RuntimeEngineStatus::gameplay_script_show_overkill_bonus_commands`
   is still computed in `src/ps4_app/runtime_engine.cpp` and declared in
   `runtime_engine.h`, but no test checked it after a20's pin refresh dropped
   `CHECK_EQ(..., 2)`. On this tree its true value is **1** (only
   `CS_EVENT_010_00` `If_1` Then runs `TiltBoard_0` + `ShowOverkillBonus_0`;
   `CS_Battle_Win` is not dispatched by the fresh-save F2 round). Assertions
   are restored in both `test_runtime_engine.cpp` and
   `test_fix12_agent51_overkill_bridge.cpp` section C, plus typed
   `show_overkill_bonus` event/class counts for the T26 execution.

Branch `agent-57/help-fix12e` sits on a33 final head `bd369576`.

## Findings

- **W1 wiring works on fix12e** (no changes to `src/` needed):
  - `runtime_engine.cpp` passes `condition_state = story_state` into
    `runner_options` and routes `on_overkill_evaluated` to
    `runtime_gameplay->apply_battle_overkill`; `main_game_session.cpp` Cheer
    evaluates overkill and emits the `overkill` trace row; `condition_providers.cpp`
    maps `FamOverkill` to `state.battle.fam_overkill`;
    `story_script_runner.cpp` snapshots `RuntimeState` per execution so turn-4
    true is visible to T26's `If_1` result script before turns 5/6 reset it.
  - Fresh session trace (`dg_gameplay_session_trace full_round --seed
    20261229`) includes `overkill ... excess=112 margin=10 overkill=true
    alcohol_score=120`, `script_command|BustBartender|ShowOverkillBonus` and
    `...|HideOverkillBonus` on turn 4 (trace rows 350/364/369), turns 5/6
    `overkill=false`; total 6 evaluations / 1 true.
  - Bridge test section A: standalone `CS_Battle_Win` executes
    `BCS_ChobiCommand_ShowOverkillBonus_0` once from `If_9`/FamOverkill
    branch; section B/C: full round has 56 scripts / 974 commands / 0 faults,
    W1 `If_1` Then executes `TiltBoard_0` + `ShowOverkillBonus_0` once in
    `CS_EVENT_010_00`.
- **Stale pins on `be02991b` (all inherited from a20's F2 refresh, no
  behavioral failures):** failing ctests were #139
  `gameplay.session_controller` (48/50, 12 failed checks), #187
  `dg_ps4_runtime_real_flow_tests` (2), #188 `dg_ps4_runtime_engine_tests`,
  #192 `dg_fix12_agent51_overkill_bridge_tests` (4), #201
  `dg_playthrough_tests` (1), #202 `dg_playthrough_cli` (regex).
- **fix12e scoring changes do not alter traces:** fix03 (`0aafad13`) does not
  touch `get_excess_alcohol`, `is_fam_overkill`, or `apply_fam_overkill`;
  actual r15 597/d4693f732f73531a equals agent-47 `b590bd1f`.
- **a20 owner branch note (unverified here):** a20 reported owner head
  `agent-20/fix12` @ `bab0a457` additionally carries a44 HideCoinUI x2 count
  with r15 `598/7c7c78ab`. These pins are exact for a33 fix12e head
  `bd369576`; if a44's extra row lands in the final merge tree, the
  integrator must regenerate once more and refresh to 598/`7c7c78ab` (do not
  apply 597/`d4693f...` blindly on that tree).
- **Residuals unchanged:** host/static evidence only (PS4 console and live
  original capture BLOCKED); `scoring::evaluate_overkill` passes synthetic
  player status `byte_0x120=0` (session does not track the player byte, out of
  W1 scope); original double-award bytecode/branch/runtime-capture questions
  remain open.

## Changes

No `src/` changes. Test/doc/golden/evidence updates only:

- `tests/gameplay/test_main_game_session_scenario.cpp` — 597/153 pins,
  `d4693f732f73531a`, seed 12345 `d0bde3b8aeb579cc`, last trace line
  `597|153|transition|GameOver|...`, comments.
- `tests/gameplay/test_story_script_runner.cpp` — 153/597/`d4693f732f73531a`.
- `tests/ps4_app/test_runtime_real_flow.cpp` — ticks 153, size 597.
- `tests/ps4_app/test_runtime_engine.cpp` — hash `d4693f732f73531a`; added
  `CHECK_EQ(status.gameplay_script_show_overkill_bonus_commands, 1);` after
  the 974-commands check.
- `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp` — section B
  153/597/`d4693f732f73531a`; section C hash + restored
  `gameplay_script_show_overkill_bonus_commands == 1`; added
  `event_count("show_overkill_bonus") == 1` and
  `class_count("BCS_ChobiCommand_ShowOverkillBonus") == 1` for the section B
  full-round `CS_EVENT_010_00` execution.
- `tests/playthrough/test_playthrough.cpp` — `session_entries` 597 (comment
  refreshed; audio/script counters already 13/4/56/974).
- `tests/playthrough/CMakeLists.txt` — regex `records=769 body_records=767`.
- `analysis/gameplay/r15_full_round_trace.txt` — regenerated from fresh build:
  37,533 B, 597 entries, 153 ticks, hash `d4693f732f73531a`, sha256
  `162868c6aa1799742baa4dbeb8f8048dc503aab3677f6fff164ceae44257bc8c`
  (byte-identical to agent-47 `b590bd1f`).
- `docs/gameplay/session_controller.md` — 597/153/`d4693f732f73531a` /
  `d0bde3b8aeb579cc` / trace bytes + sha256 in golden table and summary text.
- p20 refresh (byte-identical to agent-47 `b590bd1f`, validated by fresh
  `dg_playthrough` run): `analysis/parity/p20_full_playthrough.trace.jsonl`
  (769 records, 106311 B, sha256 `a419bbc5c4e0046e30c4cab21078041a25fc5af0b9642301750ffc682f8e8dd7`),
  `analysis/parity/p20_trace_golden.json`,
  `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `docs/parity_playthrough.md`, `tests/parity/test_p20_agent21_reference_flow.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`.
- Evidence under `reports/evidence/fix12/agent-57/r4_fix12e_*` (baseline
  failing ctest/outputs, fixed ctest/outputs, audits, p20 validate/audit,
  agent-21 reference flow check, session trace).

## Verification

Toolchain: CMake (`C:\Program Files\CMake\bin\cmake.exe`), Ninja, MinGW
`C:/mingw64/bin/c++.exe`, Release, `-DDG_BUILD_TESTS=ON`.

- Fresh build of fix12e tree in `work/a57_build_fix12e` (667 targets, no-op
  after 14-step incremental rebuild on final head).
- Baseline `ctest` on `be02991b`: exit 8, `97% tests passed, 6 tests failed
  out of 203` (`r4_fix12e_ctest.txt`).
- After fix: `ctest --test-dir work/a57_build_fix12e --output-on-failure -j 4`
  exit 0, **`100% tests passed, 0 tests failed out of 203`** (21.7 s;
  `r4_fix12e_after_fix_ctest.txt`).
- Direct binaries exit 0:
  - `dg_fix12_agent51_overkill_bridge_tests`: PASS (full round 56 scripts /
    974 commands, 59 commands in `CS_EVENT_010_00`, ShowOverkillBonus
    counter 1, 0 faults)
    (`r4_fix12e_after_fix_overkill_bridge_tests.txt`).
  - `dg_ps4_runtime_engine_tests`: PASS
    (`r4_fix12e_after_fix_runtime_engine_tests.txt`).
  - `dg_ps4_runtime_real_flow_tests`: all checks passed, `round_hash=d4693f732f73531a`
    (`r4_fix12e_after_fix_real_flow_tests.txt`).
- Static/exe audits on final tree: `tools/parity/fix12_agent57_overkill_branch_audit.py`
  17/17 PASS (`r4_fix12e_branch_audit_a57.json`); `fix12_agent57_overkill_exe_audit.py`
  against original exe sha256 `9c657b78...` 8/8 PASS (`r4_fix12e_exe_audit_a57.json`).
- r15 CLI: `dg_gameplay_session_trace.exe full_round --seed 20261229
  --story-bundle analysis/gameplay/story_bundle.json` → 597 entries, 153
  ticks, hash `d4693f732f73531a`, file blob `88812230efd50d1a7bf83a90cffebb449944d4de`
  equals agent-47 blob; updated r15 file sha256 `162868c6...`.
- p20: `p20_trace_tool.py validate` PASS (769 records, 106311 B,
  sha256 `a419bbc5...`); `check-golden` PASS;
  `p20_agent47_scoring_flow_audit.py --trace ... --session-trace-hash
  d4693f732f73531a` **79/79 PASS**; `run_parity.py validate` VALID;
  agent-21 reference flow integration suite with
  `DG_P20_21_BUILD_DIR=work/a57_build_fix12e`: **16/16 OK**; fresh 2-run
  reference flow produces **817 records / 146282 B / sha256
  `6c3473508a39fdd9eaa91c5a23838f7bbf27089fee054db6d5c7307edb670125`**,
  evidence JSON byte-equal to committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json`, 63/63 oracle
  checks (`r4_fix12e_agent21_reference_flow_check.txt`).
- Session trace evidence:
  `reports/evidence/fix12/agent-57/r4_fix12e_session_trace_full_round.txt`.

## Handoff / Next steps

- **a33 / a20 integration:** cherry-pick or merge `agent-57/help-fix12e` onto fix12e to make `ctest` green (203/203) and restore the
  ShowOverkillBonus counter assertions. If integrating with a20's owner
  `bab0a457` (a44 HideCoinUI x2, reported 598/`7c7c78ab`), regenerate r15/p20
  once on that final tree and adjust the 597/`d4693f...` pins accordingly.
- **Still blocked, unchanged:** PS4 console/hardware run, live original
  runtime capture, and original double-award bytecode/runtime confirmation;
  W1 is verified by host tests, static audits, and original-exe disassembly
  only.
- Message a33/owner with this branch head and the 203/203 result; no `src/`
  behavior changed in this branch.
