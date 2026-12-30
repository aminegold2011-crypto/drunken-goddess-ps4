# p95 helper agent-29 — slice-wiring + gate truthfulness audit (p86 scoring, p91/p92 entry, p85 blocker closure)

## Summary

Independent p95 helper slice, delivered on branch `agent-29/help-p95` (additive files only; no main or other-agent edits).
The published candidate at audit time is `origin/agent-2/p95` @ `6d4211a677f80b335d576c0be6a12a5e36df1bd3`
(`44401792` + p91 only). **Truthful verdict: BLOCKED (NOT release-ready). No RELEASE_READY claim is supported.**

Delivered a deterministic, stdlib-only audit tool with 25 unit tests and a 13-check selftest:
`tools/ps4/release_gate/p95_slice_wiring_audit_agent29.py` (sha256 `a638942a0c409d55dff6f1e661beeba370b624f5821241034bd2fb627f707ee7`).
It verifies (1) p86 scoring slice integration by blob hashes + semantic recovered-logic markers,
(2) p91/p92 PS4 entry/session wiring (`RuntimeEngine`, input-driven vs auto-flow, p29 preservation, GNM scene3d, p92 ELF anchor),
(3) committed release-gate bundle truthfulness and pinned-evidence reuse, with optional live gate reruns,
and (4) a p85 15-blocker closure table derived from real checks (exit 0 only for a valid RELEASE_READY).

Headline findings on `6d4211a6`:
- **p86 scoring slice is NOT integrated**: 0/18 p86 slice blobs identical; `src/gameplay/main_game_session.cpp` still contains the synthetic
  `victory_coin_reward = [](...) { return 100; }` host hook; `scoring.cpp/.h`, `scoring_ui.*` are pre-p86; `reports/tasks/p86.md` and the p86
  conformance test are missing; the r15 trace is the pre-p86 golden `a35f11a6...` (551 lines) vs p86 `6100d6d0...`.
- **Entry flow is AUTO_FLOW**: `ps4_entry.cpp` uses `RecoveredFlowDriver` + unconditional `flow.advance();` with no input edge.
  `RuntimeEngine`, `RuntimeStateTelemetry`, `runtime_entry_v2.md`, host flow tests and p29 markers/`frame_step` are present, but p92's
  input router (`runtime_entry_flow.*`, `just_pressed` dispatch) and GNM `gnm_scene3d*`/`dg_scene3d` shaders are absent.
- **Integration trap (confirmed across 4 published branches):** `origin/agent-48/p92@078516f5` is INPUT_DRIVEN + GNM scene3d but is cut from old
  main `b4cdd43c` and **does not preserve p29** (no `device_markers.*`, no console-command/fatal CLI, no `frame_step` hook) — a naive merge
  regresses p29. `origin/agent-51/help-p92@ef7b95f4` = INPUT_DRIVEN + p29 preserved, no GNM scene3d. `origin/agent-54/help-p92@b19544d5` =
  GNM scene3d + p29 preserved, AUTO_FLOW. `origin/agent-45/help-p92@e114d4ce` = AUTO_FLOW, no GNM scene3d. **No single published branch has
  p86-owner + INPUT_DRIVEN + GNM scene3d + p29.** The final candidate must combine them, then rebuild the ELF/evidence on that final head.
- **Committed gate bundle is stale pinned p85 evidence**: `final_verdict.json` `8f615b4d...`, `components.json` `274edaa3...`,
  `evidence_manifest.json` `e50cc314...`, verdict `tree.head=df88f5dd...` (all identical to p85), verdict BLOCKED exit 2 / 15 blockers, truthful
  with 0 false release claims in canonical docs.
- **Live rerun on `6d4211a6`:** `release_gate.py` rc=2 BLOCKED 15 blockers (tree.head `6d4211a6`); strict placeholder scan rc=1, 44 blockers +
  36 warnings = 80 findings (committed evidence says 44 + 41 = 85 → evidence stale by 5 warnings); truth gate rc=3 PENDING 12/12; p30
  reference metadata rc=0 37/37.
- **p85 15-blocker closure: 2/15 CLOSED** (B07, B09; B07 has AUTO_FLOW caveat), B04/B08/B11 PARTIAL, 10 REMAINING.

## Findings

### 1. p86 scoring slice check on candidate `6d4211a6` (`--p86-ref origin/agent-5/p86 @3249452b`, base `2e3b7054`)

| semantic check | result | detail |
| --- | --- | --- |
| `p86_no_synthetic_coin_hook` | FAIL | forbidden `victory_coin_reward = [` present in `src/gameplay/main_game_session.cpp` |
| `p86_scoring_h_recovered_facade` | FAIL | still `clean-room scoring`; missing `recovered scoring` |
| `p86_scoring_cpp_p07_addresses` | FAIL | no p07 `0x144e0a7b0` binding, still clean-room text |
| `p86_scoring_ui_recovered_bindings` | FAIL | missing `kChoiceDefaultUseMoneyCount` |
| conformance test `tests/scoring_ui/test_p16_agent29_scoring_ui_conformance.cpp` | MISSING | p86 adds 910-line conformance test |
| report `reports/tasks/p86.md` | MISSING | present only on p86 branch (161 lines) |
| r15 trace pin | MISMATCH | candidate sha256 `a35f11a6c4eda1093f29caec92ab865bfd34279c0674796f35cc01bec5715adb` (551 lines) vs p86 `6100d6d0c920eed9bab6f8609f7510b27f18146237ee8326ca44c5e3a7d80131` |

Blob matrix: 0/18 slice paths identical; 7 are pre-p86 base (`scoring.cpp/.h`, `scoring_ui.cpp/.h`, `test_scoring.cpp`,
`tests/scoring_ui/CMakeLists.txt`, `p16_agent5_scoring_conformance.py`, trace); 5 DIFFERS (p90/p91 edits on top); 6 MISSING
(p86 reports, conformance test, helper report, etc.). Positive control on p86 branch itself: tool reports `INTEGRATED`.

### 2. p91/p92 entry + session wiring on candidate `6d4211a6`

- Flow mode **AUTO_FLOW**: `RecoveredFlowDriver`, unconditional `flow.advance();`, no `dispatchEntryFlowInput`, no `runtime_entry_flow.*`.
- Runtime files present: `runtime_engine.{h,cpp}`, `runtime_state_telemetry.{h,cpp}`, `replay_runtime_input.*`,
  `docs/ps4/runtime_entry_v2.md`, `tests/ps4_app/test_entry_real_flow.cpp`, `test_runtime_engine.cpp`, `test_runtime_real_flow.cpp`.
- p29 preserved: `device_markers.{h,cpp}` + `test_device_markers.cpp`; entry has `device_markers.h`, console-command CLI
  (`run_console_commands_check_cli`), `simulate_fatal`/`kSimulatedFatalMessage`; `ps4_runtime_ports.h` has `frame_step`/`stepFrame`.
- p28 modules 3/4: RuntimeStateTelemetry ✓, `src/runtime/bcs_runtime.cpp` ✓, `src/save/src/bcs_save.cpp` ✓, **scene3d ✗** (no
  `src/render/ps4/gnm_scene3d*.{h,cpp}`, no `src/render/ps4/shaders/dg_scene3d.{vert,frag}.glsl`).
- Reports: `p91.md` ✓; `p28.md` ✗, `p92.md` ✗. No `d6942f9a...` p92 ELF anchor anywhere in candidate tree.

Integration matrix (tool output, evidence `p95_audit_6d4211a6_agent29.md`):

| ref | commit | flow | p29 preserved | gnm_scene3d | p86 no-coin-hook |
| --- | --- | --- | --- | --- | --- |
| origin/agent-2/p95 (published candidate) | `6d4211a677` | AUTO_FLOW | True | False | False |
| origin/agent-5/p86 (owner slice) | `3249452b2f` | UNWIRED | False | False | True |
| origin/agent-48/p92 (owner) | `078516f5b2` | INPUT_DRIVEN | **False** | True | False |
| origin/agent-51/help-p92 | `ef7b95f43d` | INPUT_DRIVEN | True | False | False |
| origin/agent-54/help-p92 | `b19544d57b` | AUTO_FLOW | True | True | False |
| origin/agent-45/help-p92 | `e114d4ce91` | AUTO_FLOW | True | False | False |

### 3. Committed bundle truthfulness + live gate rerun on `6d4211a6`

- Committed bundle classification **TRUTHFUL_BLOCKED** (status=BLOCKED, exit_code=2, release_ready=false, 15 blockers, 12/12 console PENDING);
  `stale_p85_bundle=true` (all three pinned hashes + verdict tree.head `df88f5dd`), `fresh_tree_head=false`, `reports/tasks/p94.md` absent.
- Live commands on clean detached worktree of `origin/agent-2/p95@6d4211a6`:
  - `python tools\ps4\release_gate\release_gate.py --root <wt> --evidence-dir <wt>\analysis\release_gate\final --tree-label "a29-live" --json-out <tmp>\live_verdict.json --quiet` → rc=2, BLOCKED, 15 blockers, tree.head `6d4211a6`.
  - `python tools\ci\check_wave5_no_placeholders.py --root <wt> --strict --json` → rc=1, status FAIL, 44 blockers, 36 warnings, 80 findings, 9/10 rules triggered, 279 files scanned (evidence claims 85 findings / 10 rules → stale).
  - `python tools\ci\release_truth_gate.py --root <wt> --with-device-selftest --tree-label a29-live` → rc=3 PENDING, 12 documented PENDING / 0 verified PASS, truthful.
  - `python tools\ps4\release_gate\verify_p30_release.py --reference-dir <wt>\analysis\bundle_v2` → rc=0 PASS mode=reference checks=37/37 failed=0 errors=0.

### 4. p85 15-blocker closure table on `6d4211a6`

| id | component | gate status | closure | evidence |
| --- | --- | --- | --- | --- |
| B01 | release_artifacts | BLOCKED | REMAINING | no v2.1 repack proof in tree; release_artifacts=BLOCKED |
| B02 | release_artifacts | BLOCKED | REMAINING | console gates pass=0 pending=12 fail=0 run_dir_verified=False |
| B03 | parity_original | BLOCKED | REMAINING | no original golden manifest / frame pairs in candidate |
| B04 | parity_original | BLOCKED | PARTIAL | `tools/parity/{diff,capture}.py` present but parity_original=BLOCKED |
| B05 | no_placeholder | FAIL | REMAINING | live strict rc=1: 44 blockers + 36 warnings = 80 findings / 279 files |
| B06 | p28_runtime | BLOCKED | REMAINING | `reports/tasks/p28.md` absent from candidate |
| B07 | p28_runtime | BLOCKED | CLOSED | RuntimeEngine wired + host flow tests; caveat AUTO_FLOW (`flow.advance();`) — p92 input router required |
| B08 | p28_runtime | BLOCKED | PARTIAL | 3/4 modules: missing `scene3d` (gnm_scene3d) |
| B09 | p28_runtime | BLOCKED | CLOSED | runtime_engine.{h,cpp} + runtime_entry_v2.md + host real-flow tests present |
| B10 | p30_release | BLOCKED | REMAINING | no v2.1 repack proof; p30_release=BLOCKED |
| B11 | p30_release | BLOCKED | PARTIAL | p30 report/scripts present on branch; unmerged into origin/main; p30_release=BLOCKED |
| B12 | docs_claims | BLOCKED | REMAINING | 0/12 console PASS; docs_claims=BLOCKED |
| B13 | docs_claims | BLOCKED | REMAINING | `reports/tasks/p94.md` absent; docs reconciliation not merged |
| B14 | docs_claims | BLOCKED | REMAINING | p94 absent; 66-item dispositions not reconciled |
| B15 | docs_claims | BLOCKED | REMAINING | parity_original=BLOCKED, live strict findings=80 |

## Changes

Additive only on `agent-29/help-p95` (no edits to `src/`, `docs/`, `main`, or other agents' files):
- `tools/ps4/release_gate/p95_slice_wiring_audit_agent29.py` — audit tool (stdlib only; GitTree + MemoryTree; `--selftest`; exit 0 only for valid RELEASE_READY, 2 for truthful BLOCKED, 1 for error).
- `tests/ps4/test_p95_slice_wiring_audit_agent29.py` — 25 unit tests (p86 semantic/matrix, entry flow modes, p29 preservation, verdict truthfulness/negative controls, gate bundle staleness, 15-row closure, overall verdict, temp-git GitTree/integration matrix, CLI selftest).
- `analysis/release_gate/p95_agent29/p95_audit_6d4211a6_agent29.{json,md}` — main live audit of `origin/agent-2/p95@6d4211a6` (sha256 `a9a2b33e...json`, `b69a1f5c...md`).
- `analysis/release_gate/p95_agent29/p95_control_p86_3249452b_agent29.{json,md}` — positive control: p86 slice INTEGRATED on p86 branch.
- `analysis/release_gate/p95_agent29/p95_control_p92_078516f5_agent29.{json,md}` — entry control: INPUT_DRIVEN + gnm_scene3d, p29 NOT preserved.
- `analysis/release_gate/p95_agent29/p95_control_a51_help_p92_ef7b95f4_agent29.{json,md}` — INPUT_DRIVEN + p29 preserved, no gnm_scene3d.
- `analysis/release_gate/p95_agent29/p95_control_a54_help_p92_b19544d5_agent29.{json,md}` — AUTO_FLOW + p29 preserved + gnm_scene3d.
- `reports/helpers/p95-agent-29.md` — this report.

## Verification

Commands run (Windows, Python 3.12.10, git; candidate worktree `C:\Users\RDP\AppData\Local\Temp\opencode\p95cand` detached at `origin/agent-2/p95@6d4211a6`, clean):

```powershell
# selftest + unit tests
python tools\ps4\release_gate\p95_slice_wiring_audit_agent29.py --selftest
# -> SELFTEST PASS: 13/13 checks (rc=0)
python -m unittest tests.ps4.test_p95_slice_wiring_audit_agent29
# -> Ran 25 tests ... OK

# main live audit (generates json+md evidence)
python tools\ps4\release_gate\p95_slice_wiring_audit_agent29.py --repo . --candidate origin/agent-2/p95 `
  --p86-base 2e3b7054 --worktree C:\Users\RDP\AppData\Local\Temp\opencode\p95cand --run-live `
  --tree-label "agent-29 p95 audit of origin/agent-2/p95@6d4211a6" `
  --matrix-refs "origin/agent-2/p95,origin/agent-5/p86,origin/agent-48/p92,origin/agent-51/help-p92,origin/agent-54/help-p92,origin/agent-45/help-p92" `
  --quiet --out-json analysis\release_gate\p95_agent29\p95_audit_6d4211a6_agent29.json `
  --out-md analysis\release_gate\p95_agent29\p95_audit_6d4211a6_agent29.md
# -> rc=2 (truthful BLOCKED): overall recommendation BLOCKED, blockers closed 2/15
```

Live gate outputs observed on `6d4211a6` (captured inside evidence JSON):
- `release_gate.py` rc=2 → status BLOCKED, exit_code 2, 15 blockers, 14 components (8 PASS, 5 BLOCKED, 1 FAIL `no_placeholder`), 12 console gates PENDING, tree.head `6d4211a677f80b335d576c0be6a12a5e36df1bd3`.
- `check_wave5_no_placeholders.py --strict --json` rc=1 → `blockers=44 warnings=36 findings=80 rules=10 rules_triggered=9 files_scanned=279`.
- `release_truth_gate.py --with-device-selftest` rc=3 → 12 gates documented PENDING, 0 verified PASS, truthful not signed off.
- `verify_p30_release.py --reference-dir analysis/bundle_v2` rc=0 → `PASS mode=reference checks=37/37 failed=0 errors=0 warnings=0`.

Control runs (same tool, no live): p86 branch `3249452b` → p86 `INTEGRATED`; p92 branch `078516f5` → flow `INPUT_DRIVEN`, `p29_preserved=False`, `gnm_scene3d=True`; a51/help-p92 `ef7b95f4` → `INPUT_DRIVEN`, `p29_preserved=True`, `gnm_scene3d=False`; a54/help-p92 `b19544d5` → `AUTO_FLOW`, `p29_preserved=True`, `gnm_scene3d=True`. All returned rc=2 BLOCKED.

## Handoff / Next steps

1. **Owner agent-2 (final candidate assembly):** published `origin/agent-2/p95@6d4211a6` is NOT final. Final candidate must integrate on the p95 base:
   - p86 owner `3249452b` (remove `victory_coin_reward return 100` hook; recovered `scoring.*`/`scoring_ui.*`/conformance test/trace pin `6100d6d0`/report `p86.md`),
   - p92 input router (`runtime_entry_flow.{h,cpp}` + p92 `dispatchEntryFlowInput` entry wiring) **without dropping p29** (`device_markers.*`, console-commands/fatal CLI, `frame_step` hook) — do NOT merge `origin/agent-48/p92` directly (cut from main `b4cdd43c`, deletes p29 files); take the ported router on the p95 base (a51/help-p92 style) + GNM 7-shader scene3d (a54/help-p92 / p28 `5b7ab1b0`: `gnm_scene3d*`, `dg_scene3d.{vert,frag}.glsl`),
   - p90, p16, p89, p94 docs + reports (`reports/tasks/p94.md`), p93 v2.1 packaging with ELF `d6942f9a...` built from the final tree,
   - regenerate `analysis/release_gate/final/*` on the final head (no pinned p85 hashes; fresh tree.head), then rebuild/verify host ctest + ELF/evidence.
2. **Before claiming anything:** rerun this tool on the final candidate:
   `python tools\ps4\release_gate\p95_slice_wiring_audit_agent29.py --repo . --candidate <final-ref> --worktree <clean-wt> --run-live --out-json analysis\release_gate\p95_agent29\<final>_agent29.json --out-md analysis\release_gate\p95_agent29\<final>_agent29.md`
   Exit 0 is the **only** valid release signoff; rc=2 means truthful BLOCKED. Current evidence: **BLOCKED** (exit 2), 2/15 p85 blockers closed.
3. **Remaining blockers after this slice:** 13/15 p85 blockers still open/partial on `6d4211a6` (B01–B06, B08, B10–B15); even after p86+p92+GNM/p29 merge the gate remains BLOCKED until strict placeholder scan exits 0, parity_original has real original-vs-port evidence, v2.1 PKG is published/re-verified, p94 docs/claims reconcile, and 12/12 console hardware gates have verified console evidence (currently 0/12 PENDING — no console run).
4. No original binaries/media, tokens, or iOS-port artifacts were read or committed.
