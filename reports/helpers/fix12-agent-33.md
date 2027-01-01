# fix12 — agent-33 independent helper verification of the final integrated tree (`af2ddd78`)

## Summary

Independent, evidence-first re-verification of the fix12 final integration
tree `af2ddd78` (source tree `5cb71c28`; `af2ddd78` itself only adds
`reports/tasks/fix12.md`) on a fresh RDP (`C:\dgps4-a33`), fresh CMake Release
build (`work\build_a33_fix12`, MinGW g++ 14.2.0, Ninja), fresh `ctest`, fresh
original-exe audits against `C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B), and a fresh original-asset `state_probe` run.

**Verdict: every verification claim in `reports/tasks/fix12.md` reproduced on
the final tree — product PASS with two non-product closure defects and one
stale helper audit that must be handled before `done fix12`:**

1. **Integration gap (owner action):** `origin/agent-13/fix12b` advanced to
   `2d999c83` (after the `40c8da8b` slice head that `af2ddd78` merged) and is
   **not** an ancestor of `af2ddd78`. The final tree still carries the old
   `reports/tasks/fix12b.md` (which wrongly calls `growth_is_level_up_only` an
   upstream wiring gap and recommends wiring `ShowLevelUp`), lacks
   `tools/gameplay/check_duplicate_dg_tests.py`, and `fix12.md` repeats the
   stale "wire `ShowGrowthScreen` / `growth_is_level_up_only`" guidance. Only
   the corrected report and the guard tool from `2d999c83` should be taken —
   **not** its `docs/parity_playthrough.md` row (that branch has stale
   597/`d4693f732f73531a`/614 data; the final tree's 598/`84d8b725fc947348`/615
   row is the correct one).
2. **Stale audit tool on final tree:** `tools/gameplay/fix12a_agent28_abort_callback_audit.py`
   reports 44/45 on `af2ddd78` because `gameover_callbacks_shared_completion`
   still expects the pre-fix12b 5-arg `CS_Battle_GameOver` call; the final tree
   intentionally uses the 6-arg form
   `run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`.
   Product behavior is correct (fresh original Kismet probe confirms
   OnCompleted/OnAborted/OnFailed all converge on the shared `@508` block); the
   audit expectation is stale. A minimal fix is pushed on this helper branch
   (45/45 PASS).
3. **Pin-registry gap (non-blocking today):** the pin audit's `PINS` (36) and
   `REFERENCE_FLOW_PINS` (5) do not cover
   `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp` (11 pin-like
   literals, 598/597/`84d8b725fc947348`). They currently match final pins and
   the test binary passes, but `--refresh` would not update that file.

No placeholder, fake pass, source regression, or unearned PASS was found.
PS4 hardware remains **PENDING (0/12)** as the owner report states; this
verification is host-only.

## Findings

### Confirmed reproduced on `af2ddd78` (fresh build, not owner evidence)

- Build: `cmake --build work\build_a33_fix12 -j 4` exit 0 (673 edges).
- `ctest`: **205/205 passed** (0 failed, 29.41 s).
- `dg_gameplay_session_tests.exe`: **69/69 tests passed, 0 failed checks**;
  emits the expected `fix12c_f6_witness: base_rows=64 raw_rows=210 counts new=49 continue=4 empty=11`
  line.
- Pin audit (no `--refresh`): `verdict=PASS`, **40 pins checked, 0 stale/missing**,
  3 artifacts OK, 10 advisory legacy literals (identical list to owner).
  Derived pins: r15(20261229) `598 / 153 / 84d8b725fc947348`, 37,580 B, sha256
  `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`;
  r15(12345) `598 / 153 / e8295db5d337a882`, 37,580 B, sha256 `d59f5e2c...`;
  p20 `770` records / `768` body / 106,429 B / sha256 `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`,
  final_tick `2795`, deterministic True; committed trace/golden files match
  (`p20_trace_golden.json` 2,624 B sha256 `7e396fa5...`).
- par03 boundary: 171 vectors / 178 checks, **171/171 pass**, defect probes
  **7/7 fixed** (M1 1/1, M2 1/1, M3 1/1, M5 3/3, M6 1/1), open=0,
  `BOUNDARY_PASS`.
- par03 independent exe audit vs original exe: **216/216 pass** (candidate_metadata
  17/17, cooked_data 93/93, defect_anchor 4/4, exe_identity 5/5, fresh_data_hash
  24/24, instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
- p20: trace `validate` PASS, `check-golden` PASS, 2 fresh `dg_playthrough`
  runs both `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load
  sha256=a079ce1b...` (106,429 B), determinism `runs=3 identical=true`,
  `run_parity.py validate` VALID (770 records, 12 screens), agent-47 scoring
  flow **79/79 PASS**, agent-35 acceptance audit **verdict PASS**, agent-31
  acceptance **PASS** (2 identical traces), agent-9 host integration **PASS**
  (checks=10, failed=[], skipped=[], gaps=[]), reference flow **818 records /
  146,463 B / sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`**,
  runs=2 deterministic, **63/63 oracle checks**; AV cue table OK sha256
  `5c38fa85...` 25,213 B; parity unittest **Ran 407 tests, OK (skipped=4)** (205 s).
- a22c F6 witness ledger: **PASS** against fresh session test output (observed
  exact expected line; 64 base + 210 raw rows, 32+16 probe rows).
- Original-exe / original-asset audits (fresh runs, original exe hash
  `9c657b78...`): `p07_validate.py --exe` OVERALL PASS (476/476 vectors,
  constants 111/111, fingerprints 88/88, data_checks 14/14);
  `fix12_script_command_spec.py` PASS 81 script + 7 exe checks (anchors 23/23,
  classes 57/57); `fix12_condition_default_probe.py` PASS 11/11 + 7/7
  (constructors 6/6); event-id audit PASS; overkill branch 17/17; overkill exe
  8/8; a53 polarity 36/36; a6 coin flow 93/93; a19 result 7 checks 0 mismatches
  (trace hash `84d8b725fc947348`); a22 retry PASS (capstone 5.0.7, 10/10 u16
  vectors); a6 retry PASS (100/100 bytes, 17/17 calls, 2/2 jumps); a56 restart
  26/26; a52 polarity 42/42; F5 evidence audit 154/154; a54 cfg 27 witnesses /
  20 invariants PASS; a49 fade 22/22; a36 anchors pass; a9 save/load audit
  26/26; a40 retry writers PASS (7/7 entries, 115/115 byte anchors, 19/19 calls,
  9/9 pdata, 10/10 xrefs, writer_scan 10/10); a43 C++/exe conformance passed as
  ctest `parity.fix12_agent43_cpp_exe_scoring_conformance`.
- Fresh original `state_probe` from the shipping paks: 5-asset probe (BustBoth,
  BustBartender, EVENT_010, Battle_Win, Battle_Draw) loaded=5 failed=0, sha256
  `8f53290c025558b668f1f49caf4f09140d47edbb3c6d33f974a725201bfb608f`,
  `fix12a_agent47_original_kismet_probe.py` **22/22 PASS**; 10-asset probe
  (adds GameOver, Lose, EVENT_020, EVENT_110, BustPlayer) loaded=10 failed=0.
  Direct read of `GA_MainGameState_GameOver`: OnCompleted `@279` -> `@508`,
  OnAborted `@343` (by way of `@688`/`@707`) -> `@508`, OnFailed `@407` (via
  `@384`/`@489`) -> `@508`, confirming all three converge on the shared block
  (so the 6-arg `on_done` routing in the port matches the original).
- Duplicate `DG_TEST` guard from a13 `2d999c83` run against the final tree:
  **143 files, 459 tests, 0 duplicates** (`duplicate_dg_tests_final.json`).

### Mismatches / gaps to resolve before closure

- **F-1 (owner, integration):** final tree's `reports/tasks/fix12b.md` is the
  stale `40c8da8b` revision: lines 175-179 call `growth_is_level_up_only` an
  "Upstream wiring gap" and line 351 recommends a production writer. Corrected
  a13 report (`2d999c83`) with a45+a42 exe evidence says **do NOT wire
  `ShowLevelUp` into `ctx.growth_is_level_up_only`** (`SetLevelUpOnly
  0x144e65f50`; `ShowGrowthScreen::Execute 0x144d86f30` / `ShowLevelUp::Execute
  0x144d890b0` set the flag on their own widget; GameOver `@508` creates a fresh
  `WB_GameOver_C` with CDO default false; `CS_Battle_GameOver` decoded commands
  contain no `ShowLevelUp`/`ShowGrowthScreen`). It also documents a45-vs-a42
  disagreement on helper `0x144d61c90` that needs a runtime breakpoint trace,
  pre-existing `ShowGrowthScreen`/`ShowLevelUp` handler gaps, the inverted
  `IsLevelUpOnly` wording in generated scoring data, and the F5 audit's
  static `TEST_REQUIRED` list of only 6 tests. `fix12.md` lines 94 and 209
  repeat the stale "wire `ShowGrowthScreen` / `growth_is_level_up_only`"
  phrasing. The final tree also lacks `tools/gameplay/check_duplicate_dg_tests.py`.
  Do **not** merge `2d999c83`'s `docs/parity_playthrough.md` hunk: its
  bar_round row (597 / `d4693f732f73531a` / 614 records) is stale relative to
  the final integrated tree (598 / `84d8b725fc947348` / 153 ticks / 615 records,
  verified consistent with the committed golden).
- **F-2 (helper audit, fixed on this branch):** `fix12a_agent28_abort_callback_audit.py`
  failed `gameover_callbacks_shared_completion` on `af2ddd78` (44/45) because
  it required `len(args) == 5`; the final tree intentionally passes the 6th
  `on_failed` argument (`on_done`) added by a21's fix12b OnFailed routing
  (`src/gameplay/main_game_session.cpp:3095`). The check now accepts 5-arg or
  6-arg with `a[1]=="true"`, `a[2]=="on_done"`, `a[4]=="on_done"`, and (when
  present) `a[5]=="on_done"`; audit re-run: **45/45 PASS**.
- **F-3 (pin registry):** `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`
  contains 11 pin-like literals (`598`, `597`, `84d8b725fc947348`, ...) not
  listed in `PINS`/`REFERENCE_FLOW_PINS`, so `fix12_pin_consistency_audit.py`
  does not verify or refresh them. Values currently equal the final pins and
  `dg_fix12_agent9_saved_progress_bridge_tests.exe` passes ("all passed").
  Recommend registering these literals (or removing literal duplication) in a
  follow-up; not blocking since no stale value exists on `af2ddd78`.
- Slice reports retain their own historical evidence (e.g. fix12a's 45/45 a28
  audit was true on its slice tree); only the final-tree rerun is authoritative
  for closure.

## Changes

On branch `agent-33/help-fix12` (based on `af2ddd78`):

- `reports/helpers/fix12-agent-33.md`: this final-tree verification report
  (replaces the earlier-round report from commit `30310232`, which remains in
  git history along with its `*_a33.json` evidence files in
  `reports/evidence/fix12/agent-33/`).
- `reports/evidence/fix12/agent-33/verification_summary_final_af2ddd78.txt`:
  concise command/result ledger for every fresh run above.
- `reports/evidence/fix12/agent-33/pin_audit_verify.txt`: fresh pin audit output.
- `reports/evidence/fix12/agent-33/duplicate_dg_tests_final.json`: guard result
  on the final tree (459 tests, 0 duplicates).
- `reports/evidence/fix12/agent-33/kismet_probe_digest_a33.txt` and
  `state_probe_original_exe_a33.txt`: fresh original-asset probe evidence.
- `reports/evidence/fix12/agent-33/a28_audit_gameover_before_after.txt`:
  44/45 before vs 45/45 after the audit expectation fix.
- `tools/gameplay/fix12a_agent28_abort_callback_audit.py`: accept the 6-arg
  final `CS_Battle_GameOver` callback form (separate commit; does not touch
  product code or pins).

No product source, generated data, trace/golden, or owner report was modified.
Not integrated from `2d999c83` (owner to decide): corrected `fix12b.md`,
`check_duplicate_dg_tests.py`, and the `docs/parity_playthrough.md` row decision
described in F-1.

## Verification

All commands run on `C:\dgps4-a33` against `af2ddd78` with fresh build
`work\build_a33_fix12`; outputs kept under `work\a33_ev\`.

| check | command | result |
| --- | --- | --- |
| fresh Release build | `cmake -S repo -B work\build_a33_fix12 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` then `cmake --build work\build_a33_fix12 -j 4` | exit 0, 673 edges |
| full ctest | `ctest --test-dir work\build_a33_fix12 --output-on-failure -j 4` | **205/205 passed**, 0 failed, 29.41 s |
| session tests | `work\build_a33_fix12\bin\dg_gameplay_session_tests.exe` | **69/69 passed**, 0 failed checks |
| pin consistency | `python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build_a33_fix12` | **PASS**, 40 pins, 0 stale, 3 artifacts OK, r15 `598/153/84d8b725fc947348`, seed12345 `e8295db5d337a882`, p20 `770/768/106429/a079ce1b...` |
| par03 boundary | `python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness work\build_a33_fix12\bin\dg_p16_agent5_scoring_conformance.exe --out ...` | **171/171**, 7/7 defect probes, BOUNDARY_PASS |
| par03 exe audit | `python tools\parity\par03_independent_exe_audit.py --exe <original exe> --candidate-root . --data-dir analysis\gameplay\extracted\data` | **216/216 PASS** |
| p20 trace/golden/determinism | `p20_trace_tool.py validate|check-golden|determinism` + 2 fresh `dg_playthrough.exe --repo-root . --out <dir>` | PASS, `a079ce1b...`, 770 records, 106,429 B, final_tick 2795, runs=3 identical |
| p20 hosts | agent-47 (79/79), agent-35 (PASS), agent-31 (PASS x2), agent-9 (PASS 10 checks), reference flow (818/146463/`e11f4bbe...`/63 checks), AV cue table (`5c38fa85...`), `run_parity.py validate` (VALID) | all PASS |
| parity unittest | `python -m unittest discover -s tests\parity -p "test_*.py"` | **Ran 407 tests, OK (skipped=4)** |
| a22c witness ledger | `python tools\parity\fix12_agent22c_retry_witness_ledger.py --ctest-output <fresh session output> --out ... --out-text ...` | **PASS**, observed expected line |
| original-exe audits | p07_validate, script_command_spec, condition_default_probe, event_id, overkill branch/exe, a53, a6 coin/retry, a19, a22, a56, a52, F5, a54, a49, a36, a9 save/load, a40, a43 (ctest) | all PASS (see `verification_summary_final_af2ddd78.txt`) |
| original Kismet probe | `StateProbe.dll --assets @<5 assets>` then `fix12a_agent47_original_kismet_probe.py --probe-json ... --out ...` | loaded=5 failed=0; **22/22 PASS** |
| duplicate guard | copied `check_duplicate_dg_tests.py` from `2d999c83`, `python ... --tests-dir repo\tests --json` | 143 files, 459 tests, **0 duplicates** |
| a28 abort audit | `python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json ...` before/after patch | 44/45 (stale 5-arg check) -> **45/45 PASS** after patch |

## Handoff / Next steps

1. **Owner (agent-20) before `done fix12`:**
   - Integrate from `2d999c83` only `reports/tasks/fix12b.md` (corrected
     IsLevelUpOnly/a45-a42, F5 static-list limit, pre-existing residuals) and
     `tools/gameplay/check_duplicate_dg_tests.py`; keep the final
     `docs/parity_playthrough.md` row (598/`84d8b725fc947348`/615). Then update
     `reports/tasks/fix12.md` lines 94/209 to say "do NOT wire `ShowLevelUp`
     into `growth_is_level_up_only`; runtime breakpoint trace pending" instead
     of "wire ShowGrowthScreen / growth_is_level_up_only".
   - Cherry-pick this branch's `fix12a_agent28_abort_callback_audit.py` commit
     (or re-apply the 3-line check) so the a28 audit is truthfully 45/45 on the
     final tree; record the final-tree re-run in `fix12.md`.
   - Optionally register the 11 a9-bridge pin literals (F-3) or note the gap.
2. **No product-code action found:** after F-1/F-2 documentation/tooling fixes,
   fix12's host-side claims are independently reproduced on `af2ddd78`.
   Remaining real blockers are unchanged and honestly documented: PS4 hardware
   0/12, original runtime captures for B_RUNTIME_CAPTURE/B_RETRY_OPTION_BYTES/
   B_SHOW_GROWTH_LEFT/IsLevelUpOnly helper `0x144d61c90` discrepancy, and
   hardware-only captures.
3. F1-F8/P03-C dispositions in `fix12.md` were spot-checked against fresh
   probes/audits above (overkill gating, MarkFamWon polarity, coin flow order,
   result-script ordering, restart/abort routing, GameOver deferred completion,
   endings/fade dedup, Retry open-level options) — no contradiction with the
   original exe/data evidence found.
