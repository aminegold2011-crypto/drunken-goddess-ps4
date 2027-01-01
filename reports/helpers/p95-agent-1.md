# p95 helper (agent-1) — p87 slice integration into p95 candidate + final gate status

## Summary

Concrete subtask delivered: resolved the known p95 integration gap by merging
`origin/agent-50/p87` (`385fbe40a29e99262612b801a440b06528920ec8`) into the p95
candidate `origin/agent-2/p95` (`a900566a502579624460917ada274978ec62195b`) in a
scratch worktree, refreshed the affected tests/pins/docs, and verified the result.

- Merge commit: `534cdf2869e8dab7e706a7f42fc43d7362542e3c` (parents `a900566a` +
  `385fbe40`; merge base `c108c543e0efdf735ae3db858076a084a1d36599`).
- Merge brings 8 p87 commits / 60 changed files vs `a900566a` (18 added, 42
  modified), including the recovered level/round/cost runtime state, FAM/skill
  session, rule-0002 MultiplyGlassAlcohol x3 gauge, and p87 harnesses.
- Clean clang 20.1.8 / Ninja 1.13.2 / CMake 3.31.6 Release build and CTest:
  **198/198 PASS** (was 197/198 before the test-pin refreshes below).
- **Verdict remains NOT RELEASE_READY (truthful BLOCKED).** On the merged tree
  `tools/ps4/release_gate/release_gate.py` exits 2 with 15 blockers on the
  committed `analysis/release_gate/final` bundle (stale v2/p21-ELF artifact
  evidence, 0/12 console gates, 0 original golden traces/screenshots, p28 WIP,
  docs/claims drift, stale placeholder bundle). No release sign-off is claimed.
- The user-reported PS4 crash on interim TEST-ONLY package
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`
  is **not** fixed or verified by this helper change; the final v2.1 single-file
  p93 package is not present/published in this tree.

## Findings

1. **p87 slice was genuinely missing from p95.** Merging p87 adds the recovered
   `p87_agent43_fam_level_state`, `fam_skill_runtime`, `p16_agent37_fam_session`
   modules, gauge rule-0002 `MultiplyGlassAlcohol` scaling (0001 x2, 0002 x3),
   level/round runtime refresh on Start/PlayDrinkToBoard/CustomDeck, and the
   D1 `GetRerollCost` cache/free-reroll/cost-multiplier path.
2. **Conflicts (8 files) and resolutions:**
   - `analysis/gameplay/p16_agent57_cleanroom_inventory.json`: neither side
     taken blindly. p87's copy was already stale on its own tree (34 missing
     anchors; `--check` rc1). p95's inventory passed at `a900566a` but pinned
     the old Fam dossier (`86e603aa...`). Refreshed from the baseline `0b1f537`
     target snapshot + current dossiers with
     `python tools/gameplay/p16_agent57_cleanroom_audit.py --root <snap> --write-inventory`:
     231 findings, 0 missing anchors, 0 unclassified, new sha256
     `601945631c17def94e769cafdb9765562f90ec0dfb435269aff1dad785619ad3`;
     Fam dossier pin updated to `cd39ced1...` (137,106 B). Added three explicit
     allowlist rules in the audit tool for p87's recovered-code comments
     (`Host policy: like a Blueprint HUD query...`, `unresolved beyond the
     recovered Kismet call sites...`, `replaces the CDO RerollCost
     placeholder...`); p95 doc updated with new inventory hash and refresh log.
   - `analysis/gameplay/p87_fam_level_conformance.json` and
     `tools/gameplay/p87_fam_level_conformance.py`: took p87's updated pins
     (dossier sha `cd39ced1...`, model sha `3da815c5...`); verifier passes.
   - `analysis/gameplay/r15_full_round_trace.txt`: regenerated from the merged
     `dg_gameplay_session_trace full_round` CLI — 560 entries, hash
     `be9a6e1aeb039f74`, 33,305 B LF, sha256
     `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`.
   - `docs/gameplay/session_controller.md`: kept p95's newer p05/p86 rewrite
     and hand-applied p87's recovered level-data mirrors/gauge semantics and
     refreshed golden metrics (560 entries / `be9a6e1aeb039f74`, seed 12345
     `59fceb22cffdb6e5`).
   - `src/gameplay/bar_rules.cpp`: merged p87 gauge math
     (`step_multiplier = behavior.valid && behavior.abv_multiplier > 0 ?
     behavior.abv_multiplier : 1`, replacing p95's `doubles_gauge_progress ? 2
     : 1`), p87 `FAM-GAUGE`/`U12` evidence rows, and native
     `fam_gauge_add(clamped_before, 0, glasses * step_multiplier, 3)`; kept
     p95's already-resolved U13 removal and `FAM-GAUGE-NATIVE` row.
   - `tests/gameplay/test_main_game_session_scenario.cpp`: kept p95's newer
     559-entry p20-based test and refreshed the expected golden to the merged
     behavior: 560 entries (p87 adds the Start `level_runtime` line and changes
     Fam drink denominators from the old 14 to recovered L1R1 FamAlcoholMax=6),
     hash `be9a6e1aeb039f74`, seed 12345 hash `59fceb22cffdb6e5`.
   - `tests/gameplay/test_p16_agent45_signed_number.py`: took p87's copy; both
     sides asserted the same 18 resolved / 12 partial / 15 blockers counts.
3. **Additional test-only adaptions after the merge (real recovered behavior,
   not pass-forcing):**
   - `tests/gameplay/test_main_game_session_flow.cpp`: the
     `r15_select_glass_bartender_branches` Cheer-safe branch used drink 40
     (strong) under the old clean-room FamAlcoholMax=14; with recovered L1R1
     FamAlcoholMax=6 it busted (`fam_intoxication=9`). Changed the fixture
     drink to weak drink 10 so the branch still exercises the T07/Cheer-safe
     path.
   - `tests/ps4_app/test_runtime_real_flow.cpp`: expected round trace size
     559 -> 560 with updated golden comment.
   - `tests/playthrough/CMakeLists.txt`: CLI regex `records=732
     body_records=730` -> `records=733 body_records=731` (p87 adds one body
     record; `dg_playthrough` now prints `ok=1 records=733 body_records=731
     final_tick=2674 final_screen=load`).
4. **Pre-existing p95 parity/evidence drift observed (not caused by p87 alone,
   still blocking):** fresh `dg_playthrough` trace on the merged tree is
   `ok=1 records=733 body_records=731 ... sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
   (99,258 B), while committed `analysis/parity/p20_full_playthrough.trace.jsonl`
   is sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`
   (99,102 B, internal session 559/`f142f4ea...`, save_profile_bytes 5752 vs
   fresh 4623/`7d65aa32...`). `docs/parity_playthrough.md` and p20 parity
   tools still pin the old 559-entry hash; p95 owner must refresh or explicitly
   gate them.
5. **p87 harness integration status:** pure-data and C++ harnesses pass; the
   original-EXE native probes and p87's wiring-pin check cannot pass unchanged
   on an integrated tree (details below).

## Changes

- Merge commit `534cdf28` with p87's 8 commits integrated and the conflict
  resolutions/refreshes above; adds the p87 modules, data, tests, tools, and
  report.
- Updated:
  - `analysis/gameplay/p16_agent57_cleanroom_inventory.json`
  - `analysis/gameplay/r15_full_round_trace.txt`
  - `docs/gameplay/session_controller.md`
  - `docs/gameplay/p16_agent57_cleanroom_audit.md`
  - `tools/gameplay/p16_agent57_cleanroom_audit.py` (3 explicit p87 comment
    allowlist entries)
  - `tests/gameplay/test_main_game_session_scenario.cpp`
  - `tests/gameplay/test_main_game_session_flow.cpp`
  - `tests/ps4_app/test_runtime_real_flow.cpp`
  - `tests/playthrough/CMakeLists.txt`
- This helper report: `reports/helpers/p95-agent-1.md`.

## Verification

All commands run on the merged tree (scratch worktree `C:\dgps4-a1\work\p95`),
Windows host, Python 3.12.10, clang 20.1.8, CMake 3.31.6, Ninja 1.13.2.

- Configure/build:
  - `cmake -S p95 -B build-p95 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER="C:/Program Files/LLVM/bin/clang++.exe"` -> exit 0.
  - `cmake --build build-p95 -j 8` -> exit 0.
- Full tests: `ctest --test-dir build-p95 --output-on-failure -j 4` ->
  **100% tests passed, 0 failed out of 198** (31.53 s); includes
  `gameplay.p87_agent43_level_state_tests`, `gameplay.session_controller`
  (29/29 session tests), `dg_ps4_runtime_real_flow_tests`,
  `dg_playthrough_cli`, `dg_playthrough_tests`.
- p87 pure-data / host harnesses:
  - `python tools\gameplay\p87_fam_level_conformance.py` -> PASS,
    levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132
    change_vectors=84, sha256 `4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414`, rc 0.
  - `python tools\gameplay\p87_agent43_level_state_vectors.py` -> up to date,
    720 vector entries, sha256 `f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a`, rc 0.
  - `python tools\gameplay\p87_agent41_verify.py --no-native` -> PASS
    check_calls=7 equal_assertions=118 failed_checks=0, rc 0.
  - `python tools\gameplay\p16_agent59_fam_data_audit.py` -> checks=22
    failures=0, rc 0.
  - `python tools\gameplay\p87_agent1_state_contract_verify.py` -> all vector
    groups 0 mismatches (state_rows=5192, gauge_sequences=376,
    reroll_sequences=152, rule_change_cost=2048, selector_contract=884,
    wiring_checks=14 with 0 logic failures), but `wiring_ok=false` / rc 1 due
    to 5 expected file-hash pin mismatches on integrated files
    (`CMakeLists.txt`, `src/gameplay/CMakeLists.txt`,
    `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`,
    `tests/gameplay/CMakeLists.txt`); `--check` rc 1 for the same reason
    ("evidence JSON differs from fresh verification run"). These pins are
    p87-branch-specific and need a p95-integrated refresh, not a code fix.
  - `python tools\rev\p87_agent11_level_cost_probe.py --check`,
    `python tools\rev\p87_agent57_level_cost_native.py --check`,
    `python tools\rev\p87_agent39_level_cost_native.py` -> rc 2/1: fresh RDP
    lacks the original EXE at
    `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
    (installed Python deps pefile 2024.8.26, capstone 5.0.7, unicorn 2.1.4 so
    the only remaining block is the absent original cache/EXE).
- Python unit tests:
  - `python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit` ->
    17 tests OK (1 skipped: target files differ from baseline `0b1f537` by design).
  - `python -m unittest tests.gameplay.test_p16_agent45_signed_number` -> 8
    tests OK (1 skipped).
  - `python tools\gameplay\p16_agent57_cleanroom_audit.py --root <baseline
    snapshot> --check` -> OK, 231 findings, unclassified=0.
- Release gates on merged tree:
  - `python tools\ci\check_wave5_no_placeholders.py --strict` -> PASS,
    blockers=0 warnings=0 findings=0 files_scanned=292, rc 0.
  - `python tools\ci\release_truth_gate.py` -> PENDING, exit 3; 12/12 console
    gates PENDING, 0 verified PASS.
  - `python tools\ps4\release_gate\verify_p30_release.py --reference-dir
    analysis\bundle_v2` -> PASS mode=reference checks=37/37 failed=0, rc 0.
  - `python tools\ps4\release_gate\release_gate.py --evidence-dir
    analysis\release_gate\final --json-out <temp>` -> **BLOCKED, rc 2,
    release_ready=false, 15 blockers** on the committed stale bundle:
    published PKG v2 embeds p21 ELF `796913c1...` (not final p29/p28/v2.1),
    0/12 console gates PASS, 0 original golden traces / 0 real screenshot
    pairs, p14 parity tool absent, placeholder evidence 85 findings (stale
    bundle; strict live scan is PASS), p28 runtime WIP/absent, p30 branch
    unmerged, docs_claims/register drift.
- `dg_playthrough` fresh trace: `ok=1 records=733 body_records=731
  final_tick=2674 final_screen=load sha256=47417b66...` (see drift finding
  above; committed p20 golden `8b579471...` not refreshed).

## Handoff / Next steps

1. **Agent-2 (p95 owner):** adopt merge commit
   `534cdf2869e8dab7e706a7f42fc43d7362542e3c` (this branch
   `agent-1/help-p95` contains it plus this report) into `agent-2/p95`, e.g.
   merge/fast-forward after fetching `agent-1/help-p95`. Re-run the full gate
   after refreshing evidence; do not sign RELEASE_READY on the committed bundle.
2. **Refresh parity/evidence before final gate:** update
   `analysis/parity/p20_full_playthrough.trace.jsonl`, `docs/parity_playthrough.md`,
   and the p20 evidence/pins to the merged 560-entry session hash
   `be9a6e1aeb039f74` / 733-record playthrough (or rerun
   `p95_refresh_final_evidence_agent4.py` / `p95_final_gate_rerun_agent4.py`
   after deciding the canonical save-profile baseline), then rerun
   `release_gate.py` until exit 0. Keep stale-bundle claims explicit until then.
3. **p93 final v2.1 / crash fix:** the final single-file v2.1 PKG (321 extras
   including 3 pinned boot files, final ELF `be81fbd2...`, uniform720 bundle)
   is still not published in this tree; interim `6c411665...` crash must be
   verified fixed on console before release. No PS4 console hardware evidence
   exists here (0/12).
4. **Native p87 probes:** on a host with `C:\dgps4-cache\original` (or
   `DGPS4_ORIGINAL_EXE`), rerun `p87_agent11_level_cost_probe.py --check`,
   `p87_agent57_level_cost_native.py --check/--cpp-check`, and
   `p87_agent39_level_cost_native.py`; consider refreshing p87 agent-1 wiring
   pins to the integrated p95 files after owner merge.
5. No unchecked checklist items were left in this report; all results above
   were observed on this fresh RDP (`C:\dgps4-a1`), not copied from another
   host.
