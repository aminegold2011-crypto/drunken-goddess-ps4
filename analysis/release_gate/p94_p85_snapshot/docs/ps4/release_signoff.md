# PS4 hardware release sign-off

This table is the release gate for on-console PS4 validation of Drunken Goddess Reflux
(wave-5 real faithful port: original UE 5.8 shipping logic/assets + recovered game logic,
OpenOrbis/OpenGNM GNM rendering). It is filled from a verified `device_run.py` run record and
evidence manifest; raw logs/captures remain outside git. Canonical snapshot:
[project_status.md](../project_status.md); release reconciliation:
[RELEASE_NOTES.md](../RELEASE_NOTES.md); ports status: [real_port_plan.md](real_port_plan.md).

* Runbook: [`docs/ps4/device_testing.md`](device_testing.md)
* Run checklist template: [`docs/ps4/device_run_checklist.md`](device_run_checklist.md)
* Workflow: [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md)
* Generated per-run sign-off: `python scripts/ps4/device/device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict`

## Current status (reconciled 2026-12-30, tasks `p29`, `p33`, `p85`; table created by `q06`)

**No physical PS4 hardware run has been executed yet.** The helpers, evaluator, marker
contract and selftests are offline/synthetic-verified only
(`scripts/ps4/device/selftest.py`, loopback mocks + synthetic evidence). Wave-5 aligned the
canonical marker namespaces (`ui_2d:`, `video:`) in the PS4 smoke drivers and wired the
markers into the real PS4 ELF entry paths (`src/ps4_app/ps4_entry.cpp`,
`src/ps4_app/ps4_runtime_ports.cpp`, `src/ps4_app/device_markers.{h,cpp}`); console runs
remain **PENDING**. Every numbered row below is therefore **PENDING** (0 PASS / 12 PENDING /
0 FAIL); none of these items may be signed off from offline tests, emulator attempts, or
synthetic marker fixtures.

### p85 final release-gate verdict (branch `agent-2/p85`, 2026-12-30)

The fail-closed orchestrator `tools/ps4/release_gate/release_gate.py` evaluated the gate
tree with evidence bundle `analysis/release_gate/final/` (verdict JSON
`analysis/release_gate/final/release_gate_verdict.json`, schema
`dgps4.p85.release-gate-verdict.v1`):

* **Verdict: BLOCKED (exit 2)** — not release-ready, `host_checks_passed=false`.
* **Hardware gates: 0 PASS / 12 PENDING / 0 FAIL**; the sign-off record below remains
  placeholder/incomplete because no on-console evidence exists (p31 attempt verified
  `VERIFIED_TRUTHFUL`, 32,744 connect attempts / 0 open endpoints).
* Integrated on the gate branch: `p29` marker/telemetry/12-gate wiring (independently
  verified `PASS_WITH_PENDING`, 5 PASS / 0 FAIL / 1 PENDING, exit 0), `p30` real bundle v2
  + full-mode fake PKG v2 + published `ps4-fake-pkg-v2.0` / `bundle-uniform720-v2` release
  evidence (`origin/agent-4/p30` @ `75e58829`), `p32` wave-5 gap/parity register (927
  remaining items, 15/15 subsystems `partial`, 17 rejected inflated claims), `p33` docs
  reconciliation, `p36` device-evaluator hardening (HARDEN-1/2/3 fixed, selftest 116/116,
  hardening gaps 0), `p34` perf/memory branch (host + PS4 cross-build only; console
  performance PENDING), and independent S1-S7 helper evidence (agent-11 S4 reconciliation,
  agent-35/41 gate audits, agent-37 p30 release verification).
* Host blockers: `p28` real runtime WIP not complete/merged and no final ELF built from the
  merged tree; the published p30 full-mode PKG v2 was built with the earlier p21 GNM-ON
  runtime (not the p29-wired runtime), so a follow-up v2.1 repack is required; no-placeholder
  gate FAIL (44 blockers / 41 warnings / 85 findings across 211 files, 10/10 rules); parity
  not demonstrated (0 original goldens / 0 real frame pairs; synthetic/calibration only);
  docs audit 9 stale claims; 2 pre-existing main board-hygiene failures in
  `validate_repo --quick`.
* Full commands, exact hashes, counts and next steps: `reports/tasks/p85.md`.

### Wave-5 gate prerequisites (offline evidence only; console PENDING)

| Item | Snapshot status | Evidence / limitation |
| --- | --- | --- |
| `p28` real runtime wired into PS4 entry | WIP branch `agent-13/p28` @ `20ad5406` pushed (541 files, no report/ELF); helpers `agent-24`, `agent-6`, `agent-16` | Gate branch has p29 wiring but not the full p28 RuntimeEngine/ports integration; no final ELF built from p28. |
| `p29` markers/telemetry/evaluator wiring | DONE, branch `agent-18/p29` @ `719e5cba` merged into `agent-2/p85`; report `reports/tasks/p29.md` | Independent `verify_p29.py` on `719e5cba`: `PASS_WITH_PENDING` (5 PASS / 0 FAIL / 1 PENDING, exit 0); 12 gates wired to real PS4 ELF paths, host ctest 142/142 (144/144 on the merged p85 tree), selftest 116/116; on-console capture still PENDING. |
| `p32` wave-5 gap/parity audit | DONE, branch `agent-51/p32` @ `e9b7f2d0` merged into `agent-2/p85`; report `reports/tasks/p32.md` | `analysis/release_gaps_wave5.json` (621,220 B SHA-256 `e6d4163e...`): 15/15 subsystems `partial`, 927 remaining items, 79 branch gaps, 17 rejected claims, 12 gates 0 PASS / 12 PENDING; `docs/RELEASE_GAPS.md` rewritten for wave 5 with q08 appendix preserved (`check_release_gaps.py` 6/6 PASS); p85 adds a post-snapshot reconciliation block. |
| `p31` hardware validation | Claimed (agent-7); branch `agent-7/p31` @ `58e74e593261ee232b434716f025b18799656b57` pushed with blocked report `reports/tasks/p31.md` (19,262 B, SHA-256 `0fdf631cfac6f5160a4ccc894a1f146e44bdaeebac75f3ee189bbb0818d93db1`); board not done | **No PS4 console/GoldHEN available.** Reachability probe: 8,186 hosts x 4 ports = 32,744 connect attempts, **0 open endpoints**, `console_reachable=false`. Attempt run outside git (`run-p31-20261230`): 3-file manifest verifies (23,845 B, SHA-256 `8dc8e561...`); `device_run.py evaluate --full-startup --strict-frames --require-manifest` exit 3 / `overall=pending` / 0 pass / 0 fail / 10 pending; `signoff --strict` exit 3 / `overall=PENDING`. Report totals: **0 PASS / 12 PENDING / 0 FAIL**. Host-only fpPS4/shadPS4 attempts are not hardware evidence: p68 fpPS4 hangs at `madvise` (`/temp0` EACCES; no-op diagnostic reaches only old v1 shell frames with no `RESULT PASS`), p31 fpPS4 exits `0xE0465043`/`0xC0000005`/`0xD9` with no RESULT markers; shadPS4/lavapipe fails `Present: Swapchain presentation failed: ErrorMemoryMapFailed`. |
| `p82` device-marker contract | Branch `agent-32/p82` only | 12 gates / 48 markers; `validate-spec` 16/16 (stale docs anchors cleared by p29 leave only STALE-16 p30/p31), `marker_selftest.py`, `selftest.py`, `probe_run.py selftest`; synthetic fixtures labelled non-evidence; all 12 gates PENDING. |
| `p21` / `p67` GNM artifacts | Branches `agent-4/p21`, `agent-56/p67` | 5 + 37 `.sb` host-validated, GNM-ON ELFs/PKGs built; **console execution never observed**. |
| `p84` / `p66` / `p30` v2 release | DONE, `agent-4/p30` @ `75e58829` merged into `agent-2/p85`; report `reports/tasks/p30.md`; helper `agent-37` independently verified local final artifacts (`reports/helpers/p30-agent-37.md`) | Bundle v2 deterministic: 10 packs / 2,681 entries / 2,563,189,791 B (`analysis/bundle_v2` reference `11333767...`). Full PKG v2 `2,574,843,904 B` SHA-256 `9fa31ab52e22639e3ba320b28d2e3f486b3faf64b1975ae69367c6b661994866` (`part-aa` `56a2f7d0...` + `part-ab` `350c8e50...`), `pkg_validate` 28 OK / 0 FAIL, `pkg_extract` 106/106, `verify_p30_release.py` PASS 124/124 release mode + 173/173 with reference dir (agent-37 independent local copy). GitHub releases `ps4-fake-pkg-v2.0` (7 assets, 2,574,936,406 B) and `bundle-uniform720-v2` (102 assets, 2,564,463,802 B) uploaded and digest-verified by owner agent-4 (all 109 assets `state=uploaded`, remote size + `sha256:` digest match local 1:1; 12 small metadata assets re-downloaded and byte-matched), independent full remote binary re-download still pending. Runtime ELF `796913c1...` is the earlier p21 GNM-ON build, not the p29-wired runtime -> follow-up v2.1 repack required. |
| `p85` final gate | Owner agent-2, branch `agent-2/p85`; report `reports/tasks/p85.md` | Fail-closed orchestrator hardened against all agent-35/41 fail-open probes; evidence bundle in `analysis/release_gate/final/`; verdict BLOCKED (exit 2), 0 PASS / 12 PENDING hardware gates. |
| `q08` gap register | Historical 2026-12-29 (wave-4), retained as appendix of wave-5 [RELEASE_GAPS.md](../RELEASE_GAPS.md) | q08's 15 subsystems / 66 placeholder-unknown items / 12 PENDING gates are provenance only; current wave-5 register is `analysis/release_gaps_wave5.json` + agent-11 S4 reconciliation (`docs/ps4/release_gaps_wave5_reconciliation.md`, 66/66 items mapped, 8/8 blockers, docs_claims BLOCKED). |

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
| 1 | Boot / startup milestones (`boot`) | PENDING | `logs/telemetry.log` (or Klog fallback) passes `telemetry_check.py --full-startup`; all six built-in milestones in order within `[ASSUMED]` caps (`skeleton` profile is bring-up only) | - |
| 2 | GNM first-light (`gnm_firstlight`) | PENDING | `logs/firstlight.log` with `first-light: RESULT PASS` + `rejected=0`; valid `captures/gnm_firstlight.png`; PSBC shaders staged under `/app0/assets/shaders/` | - |
| 3 | 2D UI first render (`ui_2d`) | PENDING | `ui_2d: RESULT PASS` marker + valid `captures/ui_2d.png`; `dg_ps4_ui2d` emits canonical `ui_2d:` markers (on-console run pending) | - |
| 4 | Audio output (`audio`) | PENDING | token-boundary `open=true running=true sampleRate=48000 channels=2 deviceErrors=0`; 9 audio checks in runbook section 5.3; probe + runtime `prepareTitle` emit keys (console capture pending) | - |
| 5 | Video playback (`video`) | PENDING | `video: RESULT PASS` + valid `captures/video*`; `dg_ps4_video_smoke`/probe + runtime `stepFrame` (`VideoService` state) emit canonical `video:`; `docs/ps4/video_backend.md` section 7 checks complete | - |
| 6 | DualShock 4 input (`pad`) | PENDING | `pad: RESULT PASS` after physical mapping and deadzone checks; probe + runtime `stepFrame` emit marker on first real fresh sample (console capture pending) | - |
| 7 | Saves (`saves`) | PENDING | `saves: RESULT PASS` (or `save: RESULT PASS`) after save/load round-trip and corrupt-save recovery on the confirmed PS4 runtime save root `/data/DrunkenGoddessReflux/save`; runtime `enterInteractive` emits marker from real scratch-root `PersistenceService` self-check (console user-root check pending) | - |
| 8 | Telemetry and fatal path (`telemetry_fatal`) | PENDING | clean telemetry (0 FATAL, budgets/memory within caps, measured executable `MEMORY` snapshots) + `logs/fatal_injection.log` containing `[FATAL] crash: FATAL message=` from the PS4 ELF fatal path `drunken_goddess --simulate-fatal --telemetry-file <dedicated>` (not host `dg_telemetry_demo`) | - |
| 9 | On-console CLI commands (`console_commands`) | PENDING | `console_commands: RESULT PASS` in `logs/console_commands.log` from `drunken_goddess --console-commands-check --log-file <path>` (console execution pending) | - |
| 10 | Console and workstation cleanup (`cleanup`) | PENDING | `cleanup: RESULT PASS` in `logs/cleanup.log`; `/data/pkg` staging removed; XMB restored | - |
| 11 | Evidence manifest | PENDING | `evidence_manifest.py <run-dir> --verify --json` exits `0` on the final evidence tree (created after all evidence is final) | - |
| 12 | Workflow evaluation | PENDING | `device_run.py evaluate <run-dir> --full-startup --strict-frames --require-manifest --json` exits `0` (10/10 subsystems PASS, no failures, manifest verified) and `signoff --strict` exits `0` | - |

## Sign-off rules

* A subsystem is **PASS** only when `device_run.py evaluate` verifies its on-console evidence
  and the run's `evidence_manifest.json` still verifies (`--verify` exit `0`). **PENDING is not a
  pass.** A tampered, missing or extra evidence file makes evaluation fail (exit `2`).
* `device_run.py signoff <run-dir> --strict` exits `0` only when overall status is `PASS`,
  `3` when anything is pending, and `2` on any failure or manifest mismatch.
* Startup profile: **only `--full-startup` is a release pass.** It requires all six built-in
  milestones (`process_start`, `platform_ready`, `package_ready`, `title_ready`,
  `interactive_ready`, `startup_complete`) within the `[ASSUMED]` hard caps in
  `docs/architecture/telemetry.md`. The default `skeleton` profile (three milestones) matches the
  host-only `src/main.cpp` skeleton and is **bring-up only**. The PS4 ELF entry is
  `src/ps4_app/ps4_entry.cpp` + `RuntimeFacade`/`Ps4RuntimePorts` and emits all six built-in
  milestones on normal startup; timing caps must be re-validated on console.
* Release evaluation additionally requires `--strict-frames` and a verified manifest
  (`--require-manifest`); `signoff --strict` exits `0` only on an overall PASS run.
* Canonical emitter status: `gnm_firstlight` is implemented by `dg_ps4_firstlight`;
  `ui_2d` by `dg_ps4_ui2d`; `video` by `dg_ps4_video_smoke`, `dg_ps4_probe --mode device`, and
  the PS4 ELF (`Ps4RuntimePorts::stepFrame` from real `VideoService` state); `audio` keys, `pad`
  and `cleanup` by `dg_ps4_probe --mode device` and the PS4 ELF (`prepareTitle` audio keys,
  `stepFrame`/`shutdownTitle` pad, `shutdownTitle` cleanup after real teardown); `saves` by the
  PS4 ELF (`enterInteractive` scratch-root `PersistenceService` round-trip + backup recovery);
  `console_commands` by `drunken_goddess --console-commands-check`; fatal injection by
  `drunken_goddess --simulate-fatal --telemetry-file <dedicated file>`. Marker formatters and
  probes live in `src/ps4_app/device_markers.{h,cpp}`; wiring is host-tested
  (`dg_device_markers_tests`, `dg_ps4_app_tests`). All of these emitters are **not yet executed
  on a real console**; until on-console runs are captured and evaluated, every hardware gate
  remains **PENDING**. `gnm_firstlight` also needs PSBC `.sb` shaders staged under
  `/app0/assets/shaders/`.
* Do not sign off a release on offline selftests alone. Offline verification confirms only that
  the helpers, parser, manifest and evaluator behave correctly on mock/synthetic inputs.
  Synthetic fixtures emitted by prototype tools (`emit_run`, `device_markers.py emit`) are
  explicitly **not** hardware evidence. Emulator runs, diagnostic stubs and old v1 service-shell
  frames are not evidence for any gate.

## Hardware release sign-off record (fill on completion)

| Field | Value |
| --- | --- |
| Run ID | `<run-id>` |
| Date (UTC) | `<YYYY-MM-DDTHH:MM:SSZ>` |
| Console model / firmware | `<CUH-xxxx / exact FW>` |
| GoldHEN build / exploit entry | `<version / entry>` |
| Artifact `IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg` SHA-256 | `<64 hex>` |
| Artifact `drunken_goddess.elf` SHA-256 (if used) | `<64 hex>` |
| Evidence manifest SHA-256 | `<64 hex>` |
| Startup profile | `full-startup` (release required; `skeleton` is bring-up only) |
| `device_run.py evaluate` overall | `<PASS>` (exit 0) |
| `device_run.py signoff --strict` | `<exit 0>` |
| Open risks / follow-ups | `<list>` |
| Signed off by | `<operator / integrator>` |

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-29 | `q06` | Created release sign-off table; all 12 hardware gates PENDING; workflow/evaluator offline-verified. |
| 2026-12-30 | `p29` (helper agent-11) | Reconciled wave-5 release rules: `--full-startup` only, real PS4 ELF entry, canonical marker emitters, `--strict-frames --require-manifest` evaluation; all gates remain PENDING. |
| 2026-12-30 | `p29` (owner agent-18) | Wired `device_markers.{h,cpp}` into the PS4 ELF: runtime `audio:`/`pad:`/`video:`/`saves:`/`cleanup:` emitters, `--console-commands-check`, `--simulate-fatal`, measured executable `MEMORY` snapshots, `--max-frames`; host tests + docs reconciled. On-console execution still PENDING; all 12 gates remain PENDING. |
| 2026-12-30 | `p33` | Reconciled for wave-5 real port: 0 PASS / 12 PENDING / 0 FAIL, no physical console, wave-5 task branches unmerged; documented prerequisite status (p28/p29/p82/p21/p67/p84/p66/p85) and p31's pushed blocked hardware attempt (no console reachable, evaluate/signoff exit 3 PENDING); confirmed q08 gap register is historical only. |
| 2026-12-30 | `p85` | Final gate run (`release_gate.py` hardened against agent-35/41 fail-open probes): verdict BLOCKED (exit 2), host_checks_passed=false; 0 PASS / 12 PENDING / 0 FAIL unchanged; integrated p29/p30/p32/p33/p34/p36 + agent-11 S4 + helper evidence; documented remaining ELF/PKG-runtime (v2.1 repack), no-placeholder, parity, docs and board-hygiene blockers in `reports/tasks/p85.md` and `analysis/release_gate/final/release_gate_verdict.json`. |
