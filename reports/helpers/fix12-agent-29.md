# fix12 helper (agent-29) — stale pin/reference-flow refresh audit, D2 gap fix, independent verification on agent-20/fix12 f6a226f7

## Summary

Helper work on board task `fix12` (final integration + single pin regeneration)
against owner head `origin/agent-20/fix12` @
`f6a226f79b36752053781daa6dfc04982862a1cf` ("owner a20 WIP: merge a6 retry-save
state machine"): branch `agent-29/help-fix12`. No original gameplay code was
changed; all edits are on this helper branch for the owner to merge/cherry-pick
into the final single-regeneration tree.

Baseline on `f6a226f7` (fresh MinGW/Ninja Release build
`C:\dgps4-a29\work\a29_fix12_build`, 671 targets) reproduced the D2 gap flagged
by agent-45 and independently confirmed by agent-26/agent-33:

- `ctest`: 198 passed / **6 failed out of 204** (tests 139, 188, 189, 193, 202,
  203); every failure is a stale golden literal, not a gameplay/logic assertion
  mismatch (details below).
- `tools/parity/fix12_pin_consistency_audit.py`: `verdict=FAIL`, **22 stale
  literals out of 39 pin checks** across 9 files, **3/3 committed artifacts
  stale**, **5/5 p20 agent-21 reference-flow pins stale**, and committed
  `analysis/parity/p20_agent21_reference_flow_evidence.json` stale
  (`bar_round.entries 597 != 598`, `trace_hash a6ce4727d645f155 !=
  c187ff5fc44a2794`).
- Reference-flow unittest failed with `ReferenceFlowError: oracle assertions
  failed (2)` (`bar_round.completed` entries 598 / hash `c187ff5fc44a2794` and
  `bar_round.step_events` steps=598 vs hardcoded 597/`a6ce4727d645f155`).

I closed the D2 refresh gap in the audit tool so `--refresh` now also rewrites
the reference-flow pins and regenerates the reference-flow evidence on a
MinGW/Unix build tree (kept advisory on MSVC trees where `dg_*.lib` cannot link
the driver), preserved LF line endings on Windows, and then ran the actual
regeneration on `f6a226f7`. After refresh: audit `verdict=PASS` (40 pin checks,
0 stale; 10 reference-flow pin checks, 0 stale; 3/3 artifacts OK; evidence OK),
`ctest` **204/204 passed**, reference-flow oracle **63/63 checks passed**, and
p20 agent-47 scoring audit **79/79 PASS**. Independent original-exe verifiers
on this tree also all pass: par03 independent exe audit 216/216 PASS, p07
OVERALL PASS (vectors 476/476, constants 111/111, fingerprints 88/88 + data
checks 14/14), par03 boundary 171/171 + 178/178 checks + 7/7 defect probes
fixed, fix12 script-command spec 81/81 + 7/7, condition probe 11/11 + 7/7,
agent-43 C++ vs original exe 193/193 MATCH (197/197 probe MATCH).

## Findings

1. **FIXED on helper branch — D2 stale pins/artifacts/reference-flow evidence
   on `f6a226f7`.** Fresh merged values differ from the committed pre-merge
   pins by one r15 trace row and one p20 trace record:
   - r15 full round seed 20261229: **598 entries / 153 ticks / hash
     `c187ff5fc44a2794`** / normalized LF 37,580 B sha256
     `2791dec3a3edcf854ee04bccd9aeecc5eaca9dc3e6d97d5486ee05b2df0a3766`
     (was 597 / 153 / `a6ce4727d645f155`).
   - r15 full round seed 12345: **598 entries / 153 ticks / hash
     `607f895985e17c6e`** / 37,580 B sha256
     `04fa197db80f2e0dddeb8dded07db9689999c49b26a2e278d05b30f8cc4dd5d0`
     (was 597 / 153 / `581e1b878bc2cfbb`).
   - Verified trace delta vs `HEAD:analysis/gameplay/r15_full_round_trace.txt`:
     the only added row is a second `369|20|script_command|BustBartender|HideCoinUI`
     (decoded second HideCoinUI occurrence in `CS_EVENT_010_00` completion,
     merged via agent-44 r3 `bab0a457`); all other rows are content-identical
     renumbered. No tick change.
   - p20 full playthrough: **770 records (header 1 + body 768) / 106,429 B /
     sha256 `bedc572fca28e4a4699008bdecaed336174f25def9463efdc2b0bd3694b12ed2`**
     / final_tick 2795 / deterministic=True (was 769 / 767 with sha
     `f1d10cba...`). Golden counters: event 596, session entries 598, ticks 153,
     trace hash `c187ff5fc44a2794`, script executions 56, script commands 974,
     audio cues 13 (bgm 4, one-shot 9, scripts 4).
   - Reference flow (2 fresh runs): **818 records, 146,463 B, sha256
     `7e9af0ac7739a3572678d94f9b617b2a7453c82ea1f481add8e622d52bd55fef`**,
     bar_round entries 598 / ticks 153 / hash `c187ff5fc44a2794` /
     visited_states 15, oracle 63 checks all passed, deterministic=true.
     Evidence JSON sha256 `e61b595d9a554d0d298c978981f670cb6f383f4616d08c7066e064e44906a7d5`
     (8,016 B), regenerated run is byte-identical to the committed file.
   - Slot-2 save/load local-tick pins moved +1: 626/628 -> **627/629**
     (`tick_offset` 2556; save tick 3183, load tick 3185).

2. **FIXED on helper branch — audit refresh coverage, Windows LF safety, and
   reference-flow pre-patch ordering.**
   - `--refresh` previously did not rewrite reference-flow pins/evidence (left
     advisory) and `Path.write_text` on Windows rewrote LF files to CRLF
     (`core.autocrlf=false`). Both `refresh_pins` and the new
     `refresh_reference_flow_pins` now read/write bytes and only rewrite changed
     spans; the final branch has **zero CR bytes in every changed file**.
   - The reference-flow tool exits 1 when its own oracle literals are stale
     (reproduced: `ReferenceFlowError: oracle assertions failed (2)`), so
     `refresh_reference_flow` now pre-patches only the tool's
     `entries/ticks/trace_hash` literals before invoking it, restores the
     original tool bytes on any failure, verifies the fresh evidence's
     bar_round values equal the derived r15 pins + `oracle_all_passed` +
     `deterministic` + integer save/load tick deltas, and only then writes the
     evidence JSON and updates the remaining pins. Verified end-to-end by
     temporarily setting the tool literal `598 -> 597`: refresh restored the
     tool file byte-identically (sha256
     `F15D08C0CBBA012CCEDB80B4030F34885E1F2FF1441001AB47FA400DC086EE69`) and
     reported PASS (`reports/evidence/fix12/agent-29/pin_audit_refresh_stale_tool_proof.json`).
   - `reference_flow_build_ready()` requires `dg_boot_harness_cli` +
     `libdg_gameplay_session.a` + the tool; MSVC trees lacking `libdg_*.a` keep
     the reference-flow pins advisory instead of failing.

3. **CONFIRMED — no gameplay/runtime regression detected on `f6a226f7`; the 6
   ctest failures were pin-only.** Baseline failures:
   - `gameplay.session_controller` (test #139): `test_story_script_runner.cpp`
     639/642 and `test_main_game_session_scenario.cpp` 84/85/106/119/217/220
     (597 vs 598, old hashes, last-line entry `597|153|...`).
   - `dg_ps4_runtime_real_flow_tests` (#188): `test_runtime_real_flow.cpp:384`
     `round.trace.size() == 597` (round hash already fresh
     `c187ff5fc44a2794`).
   - `dg_ps4_runtime_engine_tests` (#189): `test_runtime_engine.cpp:204` stale
     hash.
   - `dg_fix12_agent51_overkill_bridge_tests` (#193): lines 248/249/333 stale
     entries/hash.
   - `dg_playthrough_tests` (#202): `test_playthrough.cpp:151/153` 598 != 597
     and hash mismatch.
   - `dg_playthrough_cli` (#203): CMake `PASS_REGULAR_EXPRESSION` expected
     `records=769 body_records=767`; fresh output is
     `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
     sha256=bedc572f...`.
   After pin refresh + rebuild: `ctest 204/204` passed (0 failed, ~17 s).

4. **CONFIRMED — original-exe / harness checks pass on this tree.** Run on
   `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
   (size 151,393,064, sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`); full
   commands/outputs in `reports/evidence/fix12/agent-29/upstream_original_exe_checks.txt`:
   par03 independent exe audit 216/216 PASS (groups incl. exe_identity 5/5,
   rodata 31/31, cooked_data 93/93, instruction_anchor 32/32, defect_anchor
   4/4); p07 validate OVERALL PASS (data hashes 5/5, vectors 476/476,
   constants 111/111, exe fingerprints 88/88 + data checks 14/14); par03
   boundary 171/171 boundary + 178/178 checks + 7/7 defect probes fixed
   (`BOUNDARY_PASS`); fix12 script-command spec 81/81 script checks, 7/7 exe
   checks, anchors 23/23, classes 57/57; condition-default probe 11/11 offline,
   7/7 exe, constructors 6/6; agent-43 C++ scoring conformance probe 197/197
   MATCH, C++ vs exe 193/193 MATCH on 198 vectors with the 5 pre-existing
   `add_coin_helper` negative-return register residuals documented.
   ctest #136/#137 (`parity.fix12_agent43_cpp_exe_scoring_conformance` + `_e2e`)
   passed in both baseline and final runs.

5. **OPEN / advisory for owner's final docs pass.**
   - `legacy_pin_scan` still lists 10 prose hits outside the pin registry:
     historical hash mentions in `docs/parity_playthrough.md`,
     `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`, and the audit tool's
     own legacy fixtures/test file. More importantly
     `docs/gameplay/session_controller.md` (lines 61/65/355/357/406) and
     `docs/parity_playthrough.md` (lines 26/32/140/153/213/216/266/288/293)
     still quote pre-merge numbers (`597`, `769/767`, `a6ce...`,
     `f1d10cba...`). These are prose, not assertions; I updated only comments
     immediately attached to refreshed test literals (including correcting the
     root cause to the decoded second HideCoinUI occurrence, not the a26
     retry-save merge). Owner should refresh the two docs in the final docs
     step after slices settle.
   - `tools/parity/p20_agent21_reference_flow/run_reference_flow.py` emits
     hardcoded provenance `original_game_files_available_on_host: false` and a
     caveat "No original shipping exe or cooked-data golden trace is present on
     the build host" even when the original cache exists. This is pre-existing
     schema/prose; the reference flow remains a host-module oracle, not
     original capture parity. I did not change the provenance schema; separate
     original-exe checks above were run on this host.
   - PS4 hardware / console execution is not tested by this host helper run.

## Changes

All on branch `agent-29/help-fix12` (base `f6a226f7`; 17 modified tracked files
+ new helper report/evidence):

- `tools/parity/fix12_pin_consistency_audit.py`: extended reference-flow
  registry from 5 to 10 pin patterns (entries, ticks, hash, bar_round_steps,
  save/load tick deltas); added `refresh_reference_flow_pins`,
  `reference_flow_build_ready`, `verify_reference_flow_evidence`,
  `refresh_reference_flow`; integrated reference-flow pins/evidence/refresh
  into `run_audit`/report/verdict (required only on MinGW/Unix-ready trees);
  added `session_trace_hash` pin in `tests/playthrough/test_playthrough.cpp`;
  byte-safe LF-preserving writes; missing-key handling in pin checks.
- `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`: header
  description now formats actual seed/entries/trace_hash; records
  `save_tick_delta`/`load_tick_delta` in composed metrics and evidence stages;
  oracle literals refreshed to 598/`c187ff5fc44a2794` (by the refresh tool).
- `tools/parity/p20_agent47_scoring_flow_audit.py`: constants updated to
  598/`c187ff5fc44a2794` and seed12345 598/`607f895985e17c6e`; `--session-trace-hash`
  help default formatted from constant; stale docstring/comment values refreshed.
- `tests/parity/test_fix12_pin_consistency_audit.py`: added
  `ReferenceFlowRefreshTests` (pin rewrite + LF preservation + idempotence;
  evidence verify good/stale/missing; build-ready detection; pre-patch tool
  ordering with mocked subprocess; failure restores tool) and registry match
  checks; 15 tests total.
- Refreshed in place by `--refresh` on `f6a226f7`:
  `analysis/gameplay/r15_full_round_trace.txt`,
  `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`,
  `analysis/parity/p20_agent21_reference_flow_evidence.json`.
- Pin literals refreshed in 9 test/tool files:
  `tests/gameplay/test_main_game_session_scenario.cpp`,
  `tests/gameplay/test_story_script_runner.cpp`,
  `tests/playthrough/test_playthrough.cpp`,
  `tests/playthrough/CMakeLists.txt`,
  `tests/ps4_app/test_fix12_agent51_overkill_bridge.cpp`,
  `tests/ps4_app/test_runtime_engine.cpp`,
  `tests/ps4_app/test_runtime_real_flow.cpp`,
  `tests/parity/test_p20_agent21_reference_flow.py`,
  `tests/parity/test_p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent47_scoring_flow_audit.py`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`.
  Comments adjacent to refreshed literals updated to match fresh values.
- New evidence:
  `reports/evidence/fix12/agent-29/pin_audit_before.json`,
  `pin_audit_refresh_initial.json`, `pin_audit_final.json`,
  `pin_audit_refresh_stale_tool_proof.json`,
  `ctest_before_failures.txt`, `ctest_final_tail.txt`,
  `p20_agent47_audit_after.json`, `upstream_original_exe_checks.txt`.

## Verification

Environment: CMake 3.31.6, Ninja 1.13.2, MinGW g++ 14.2.0 (Release host build
`C:\dgps4-a29\work\a29_fix12_build`), Python 3.12.10, capstone 5.0.7 /
pefile 2024.8.26 / unicorn 2.1.4 installed for original-exe tools.

Commands and observed results (final tree after all edits):

1. `python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a29\work\a29_fix12_build --refresh --json-out C:\dgps4-a29\work\a29_evidence\pin_audit_refresh4.json`
   -> `verdict=PASS`, 40 pins 0 stale, 10 reference-flow pins 0 stale,
   reference-flow refresh OK (evidence updated/validated), 3 artifacts OK.
2. Final non-refresh audit
   `python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a29\work\a29_fix12_build --json-out C:\dgps4-a29\work\a29_evidence\pin_audit_final.json`
   -> `fix12-pin-consistency-audit-v1: verdict=PASS`; outputs:
   r15 598/153/`c187ff5fc44a2794` (37,580 B sha256 `2791dec3...`), seed12345
   598/153/`607f895985e17c6e`, p20 770/768/106,429 B sha256 `bedc572f...`
   final_tick 2795 deterministic=True; `pins: 40 checked, 0 stale/missing`;
   `reference-flow pins (required): 10 checked, 0 stale`; artifacts 3/3 OK;
   10 advisory legacy prose hits.
3. `cmake --build C:\dgps4-a29\work\a29_fix12_build -j 12` -> rc=0.
4. `ctest --test-dir C:\dgps4-a29\work\a29_fix12_build -j 8 --output-on-failure`
   -> **100% tests passed, 0 tests failed out of 204** (`ctest_final.txt`;
   baseline `ctest_before.txt`: 97% passed, 6 failed out of 204).
5. `DG_P20_21_BUILD_DIR=C:\dgps4-a29\work\a29_fix12_build python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow tests.parity.test_p20_agent47_scoring_flow_audit tests.parity.test_fix12_pin_consistency_audit`
   -> **Ran 40 tests ... OK**; audit module alone 15 tests OK.
6. `python -X utf8 -m unittest tests.parity.test_p20_agent21_reference_flow -v`
   (baseline) reproduced `ReferenceFlowError: oracle assertions failed (2)`.
7. `python -X utf8 tools\parity\p20_agent21_reference_flow\run_reference_flow.py --repo-root . --build-dir C:\dgps4-a29\work\a29_fix12_build --output C:\dgps4-a29\work\a29_evidence\ref_flow_trace_final.jsonl --evidence C:\dgps4-a29\work\a29_evidence\ref_flow_evidence_final.json`
   -> `records=818 bytes=146463 sha256=7e9af0ac... runs=2 deterministic=true checks=63 passed`;
   output evidence JSON equals committed
   `analysis/parity/p20_agent21_reference_flow_evidence.json` (byte-equal
   content, sha256 `e61b595d...`).
8. `python -X utf8 tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl ...`
   -> `checks passed: 79/79`, `RESULT: PASS`.
9. Original-exe / harness checks (details/hashes in
   `reports/evidence/fix12/agent-29/upstream_original_exe_checks.txt`):
   par03 independent exe audit 216/216 PASS; p07 validate OVERALL PASS;
   par03 boundary 171/171 + 7/7 probes BOUNDARY_PASS; script-command spec
   81/81 + 7/7; condition probe 11/11 + 7/7; agent-43 C++ vs exe 193/193 MATCH
   (5 documented register residuals).
10. LF check: every changed tracked file and every new evidence file has zero
    CRLF/CR bytes (`git diff --name-only` scan + evidence scan).

## Handoff / Next steps

- Owner a20: merge/cherry-pick branch `agent-29/help-fix12` into the final
  `fix12` integration tree so the refreshes and audit-tool extension land
  together. If further slice merges change `r15`/p20/playthrough outputs after
  `f6a226f7`, run the single regeneration again on a MinGW/Unix host build tree:
  `python -X utf8 tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir <build> --refresh --json-out <out>`
  then rebuild + `ctest` + reference-flow unittest. Do not run `--refresh`
  expecting reference-flow evidence from an MSVC tree; those pins stay advisory
  there.
- Docs pass: update `docs/gameplay/session_controller.md` and
  `docs/parity_playthrough.md` stale prose (current values above); historical
  hash chains in `docs/parity_playthrough.md` / `test_fix12_agent20_r23_bridge.cpp`
  are advisory only.
- Optional low-priority: make the reference-flow evidence provenance caveat
  reflect whether the host has the original cache, or keep it explicitly as a
  tool-level "this oracle does not use the original exe" note.
- Residual blockers remain as on the owner tree (PS4 hardware/console not
  verified here; byte/capture residuals tracked by owner report). Helper
  deliverable on this branch is complete with evidence above; final fix12
  merge/closure remains owner a20's board step.
