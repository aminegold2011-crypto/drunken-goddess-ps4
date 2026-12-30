# p28 — Independent reviewer audit of the p85 p28_runtime blockers (agent-2)

## Summary

Independent reviewer/verifier work for **p28 — Wire the real runtime into the
PS4 entry (replace service shell)**, requested by the coordinator to audit every
`p28_runtime` blocker recorded in the p85 BLOCKED verdict
(`origin/agent-2/p85` @ `f32138b4f01e1ce838db38ff289ba395c95d1103`).

**Verdict at the audited snapshot (`origin/agent-13/p28` @
`20ad5406c69a530dd7d48cb55086854796d623eb`, 2026-12-30 ~15:55–16:02 UTC):
all p85 p28_runtime blockers are CONFIRMED.** The owner branch is still the s12
`RuntimeFacade` black-frame service shell, has no `RuntimeEngine`, no
`runtime_engine.*`, no `docs/ps4/runtime_entry_v2.md`, no `reports/tasks/p28.md`,
and the helper real-flow test (`agent-9/help-p28` @ `de2a7564`) is not
integrated. No owner follow-up sha and no `agent-48/help-p28` branch had been
pushed when this audit ran, so a PASS verdict for p28 is **not** possible on the
evidence available; PS4 hardware/console execution remains **PENDING** (no
console on these runners).

**Scope update:** at 16:02 UTC the board split former p28 into 13 slices:
p28 is now only RuntimeEngine core + host real-flow integration (owner a13),
with p91 entry wiring (a17/38), p92 GNM-ON ELF + strict audit (a48/10), p93 PKG
repack (a51), p94 docs/claims (a35) and p95 final gate rerun (agent-2). This
report and the audit tool are the independent baseline snapshot that p91/p92/p95
can re-run against the integrated candidate.

## Findings

### p85 p28_runtime blockers re-checked (all hold)

Tool: `tools/ps4/p28/agent2/audit_p28_runtime.py claims --repo . --ref
origin/agent-13/p28 --candidate-ref origin/agent-2/p85` → **8/8 checks PASS**
(meaning every blocker claim still holds), evidence
`reports/evidence/p28-agent2/claims_owner_20ad5406.json`:

| p85 blocker | Independent confirmation |
| --- | --- |
| Owner branch `20ad5406` is WIP, no `reports/tasks/p28.md` | `reports/tasks/p28.md` absent at `20ad5406` |
| `ps4_entry.cpp` does not wire RuntimeEngine / real-flow host driver; 2/10 strict source (only `host_flow_tests` possible on helper) | `ps4_entry.cpp` includes only `runtime_facade.h` + `ps4_runtime_ports.h` and runs `facade.run(...)`; hooks=0, telemetry bind=0, finish=0; strict source **1/10** on owner (a16), **3/14** on my independent tool (only `engine_frame_advance` via replay input `.step`, `no_black_frame_shell` due to that replay drive, `no_placeholder_markers`) |
| No `runtime_engine.*`, no `docs/ps4/runtime_entry_v2.md` | Both absent at `20ad5406`; `src/ps4_app` contains only s12 facade/ports + replay input + state telemetry |
| p28 modules only on owner branch, absent from p85 candidate; a9 host real-flow test not integrated | p85 tree (`f32138b4`) has 0/6 audit-tracked p28 modules; owner branch has `runtime_state_telemetry.*`, `replay_runtime_input.*`, `bcs_runtime.*`, `scene3d`, `bcs_save`; `test_runtime_real_flow.cpp` absent on owner and `agent-9/help-p28` tip is not an ancestor |

Cross-checks with existing helper tools on the same `20ad5406` checkout:

- `agent-16/help-p28` strict audit (`entry_audit.py source`): **1/10**
  (entry hooks none, no engine, 0/9 flow states, 6/10 subsystem groups missing
  runtime_boot/story_event/gameplay/ui, no telemetry bind, no overlay, no frame
  advance, no v2 doc, no host flow tests; only no-placeholder passes). Evidence:
  `reports/evidence/p28-agent2/agent16_source_owner.txt`.
- `agent-6/help-p28` harness (`verify_p28.py source-audit`): **13 checks, 2
  failed** — `real_runtime_subsystems_wired` 6/10 groups,
  `real_flow_driver_present` (hits=`RuntimeFlowState` only in telemetry enum).
  Evidence: `reports/evidence/p28-agent2/agent6_source_audit_owner.txt`.
- On `agent-9/help-p28` @ `de2a7564`: agent-16 strict audit **2/10** (only
  `host_flow_tests` and no-placeholder); my tool **5/14** (adds
  `a9_real_flow_test_integrated` and flow-adjacent passes), i.e. merging a9
  alone still leaves the entry shell. Evidence: `source_a9.json`,
  `agent16_source_a9.txt`.
- `origin/main` @ `4d32e970`: **2/14** on my tool, agent-6 2 failed checks
  (s12 shell unchanged; p28 modules absent). `source_main.json`.
- Helper branches `agent-16/help-p28` @ `109ad320` (**2/14**),
  `agent-6/help-p28` @ `2f7db1ff` (**2/14**),
  `agent-24/help-p28` @ `d4591e01` (**3/14**) contain tooling/modules but do
  not wire the entry either.

### Owner branch host verification

Clean MinGW-w64 g++ 14.2.0 / CMake 3.31.6 / Ninja 1.13.2 configure+build of
`C:\Users\RDP\AppData\Local\Temp\opencode\p28-audit\owner` (checkout of
`origin/agent-13/p28` @ `20ad5406`, Release, `-DDG_BUILD_TESTS=ON`):
**162/162 CTest tests passed** in 43.53 s (log:
`reports/evidence/p28-agent2/host_ctest_owner_20ad5406.log`). The ps4_app tests
are only `dg_ps4_app_tests`, `dg_replay_runtime_input_tests`,
`dg_ps4_paths_tests`, `dg_ps4_window_fallback_tests`,
`dg_ps4_state_telemetry_tests` (all unit-level; no real-flow test, and no
test drives `ps4_entry`). `dg_ps4_state_telemetry_tests` passes, confirming the
telemetry observer itself emits `STATE`/`STATE_SUMMARY` lines, but the PS4
entry never instantiates or binds it, so no entry state log exists to audit.

### PS4 toolchain prerequisite check

Installed and verified locally for a future candidate audit:

- OpenOrbis v0.5.4 `toolchain-llvm-18.tar.gz` via
  `scripts/ps4/ci/install-openorbis-ci.sh` into
  `C:\Users\RDP\AppData\Local\Temp\opencode\p28-audit\openorbis`; SHA-256
  `3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526` matched.
- OpenGNM checkout `4b295ca54c82c83acf308d1c646a2dfa9ae57350`.
- `build_opengnm_ps4.py` built `libopengnm.a` **440,932 bytes**, SHA-256
  `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.

Full GNM-ON `build-ps4-runtime.sh` was **not** rerun by me on `20ad5406`
(it needs the PSBC/glslang shader path; helper `agent-16` reported it exits 0
with 28/28 pkg_validate on the same sha, but that ELF is still shell-only).
Slice p92 owns the GNM-ON ELF + strict audit of the integrated candidate; my
`elf` audit mode (7 checks) and `state` mode (5 checks) are ready for that sha.

## Changes

Additive only on branch `agent-2/help-p28` from `origin/main` (`4d32e970`);
no owner or helper branch was modified.

- `tools/ps4/p28/agent2/audit_p28_runtime.py` — stdlib-only independent audit
  CLI (schema `dgps4.p28.agent2-audit.v1`): `claims` (8 checks evaluating the
  p85 blockers against git refs), `source` (14 strict source/doc/test checks
  with comment stripping and telemetry excluded from flow detection), `elf`
  (pure-Python ELF64 parser + 7 symbol/DT_NEEDED/import checks), `state`
  (5 `STATE`/`STATE_SUMMARY` telemetry log checks), `verify`, `all`,
  `selftest`.
- `tools/ps4/p28/agent2/test_audit_p28_runtime.py` — 20 unittest cases over
  synthetic good/shell source trees, synthetic ELF64 images (missing
  libs/imports/flow symbols, non-ELF), telemetry logs (order, duplicates,
  coverage, bad summary) and a temporary git repo for claim evaluation.
- `tools/ps4/p28/agent2/README.md` — usage and check semantics.
- `reports/evidence/p28-agent2/` — claims JSON for `20ad5406` vs p85 candidate,
  source JSON for owner/main/a9/a16/a6/a24, selftest log, cross-check outputs,
  host CTest log (small derived evidence, no game binaries).

## Verification

Commands run and observed results:

1. `python tools\ps4\p28\agent2\test_audit_p28_runtime.py` →
   `Ran 20 tests ... OK`; `python tools\ps4\p28\agent2\audit_p28_runtime.py
   selftest` → exit 0, `OK` (`reports/evidence/p28-agent2/selftest.txt`).
2. `python tools\ps4\p28\agent2\audit_p28_runtime.py claims --repo .
   --ref origin/agent-13/p28 --candidate-ref origin/agent-2/p85` → exit 0,
   8/8 checks passed (all blocker claims hold), schema
   `dgps4.p28.agent2-audit.v1`.
3. `python tools\ps4\p28\agent2\audit_p28_runtime.py source --repo-root
   <checkout>` on six checkouts:
   - owner `20ad5406`: **3/14** (`entry_real_engine_hook`,
     `telemetry_finished_before_shutdown`, `engine_driver_present`,
     `flow_states_entered_in_flow_code` 0/9, `all_subsystems_wired` 6/10,
     `overlay_ui_rendered`, `runtime_engine_files`, `runtime_entry_v2_doc`,
     `host_flow_tests`, `a9_real_flow_test_integrated`, `owner_report_present`
     fail)
   - main `4d32e970`: **2/14**; a9 `de2a7564`: **5/14**; a16 `109ad320`:
     **2/14**; a6 `2f7db1ff`: **2/14**; a24 `d4591e01`: **3/14**
4. `python ...\a16\tools\ps4\p28\agent16\entry_audit.py source --repo-root
   owner` → `[FAIL] source: 1/10 checks passed`; same tool on a9 → 2/10.
5. `python ...\a6\tools\ps4\p28\verify_p28.py source-audit --repo-root owner`
   → `[FAIL] source-audit: 13 checks, 2 failed` (6/10 groups;
   `real_flow_driver_present` false hit on `RuntimeFlowState`).
6. Owner host build+CTest (MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2):
   `cmake -S owner -B build-owner-host -G Ninja -DCMAKE_BUILD_TYPE=Release
   -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe -DDG_BUILD_TESTS=ON`; build
   556/556 objects; `ctest --test-dir ... --output-on-failure` →
   `100% tests passed, 0 tests failed out of 162`, 43.53 s.
7. OpenOrbis v0.5.4 install SHA-256 verified; OpenGNM @ `4b295ca` cloned;
   `build_opengnm_ps4.py` → `libopengnm.a` 440,932 B sha
   `fd82adff011490d6e279b05736dfbb92153c6a0fec82696b27ff31716f5f749f`.
8. Not run / not claimable here: GNM-ON `build-ps4-runtime.sh` ELF build of
   `20ad5406` (helper a16 reported 4,418,088 B ELF; p92 owns final candidate),
   `elf`/`state` audits on a wired candidate (no candidate exists), console
   execution (PENDING, no hardware).

## Handoff / Next steps

- p28 owner (a13) / p91 (a17/a38): land `src/ps4_app/runtime_engine.{h,cpp}`,
  bind `RuntimeStateTelemetry` + overlay in `ps4_entry.cpp`/
  `ps4_runtime_ports.*`, integrate `agent-9/help-p28` @ `de2a7564`, add
  `docs/ps4/runtime_entry_v2.md` and `reports/tasks/p28.md`.
- p92 (a48/a10): build GNM-ON ELF on the integrated sha and run
  `audit_p28_runtime.py elf --elf <out>\drunken_goddess.elf` plus
  `source --repo-root <checkout>`; expect all 14 source and 7 ELF checks.
- Capture a real entry `STATE` telemetry log from the wired runtime (or host
  entry test) and run `audit_p28_runtime.py state --log <log>`; the 9 states
  must appear in canonical order `boot,title,menu,bar,search,result,pause,
  settings,save_load` with `STATE_SUMMARY` `transitions>=9 coverage=9/9
  missing=none`.
- p95 (agent-2): re-run this audit + host CTest + GNM-ON ELF build on the
  assembled candidate; do not sign RELEASE_READY unless the real gate exits 0.
