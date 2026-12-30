# PS4 hardware release sign-off

This table is the release gate for on-console PS4 validation of Drunken Goddess Reflux
(wave-5 real faithful port: original UE 5.8 shipping logic/assets + recovered game logic,
OpenOrbis/OpenGNM GNM rendering). It is filled from a verified `device_run.py` run record and
evidence manifest; raw logs/captures remain outside git.

* Runbook: [`docs/ps4/device_testing.md`](device_testing.md)
* Run checklist template: [`docs/ps4/device_run_checklist.md`](device_run_checklist.md)
* Workflow: [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md)
* Generated per-run sign-off: `python scripts/ps4/device/device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict`

## Current status (as of 2026-12-30, task `p29`; originally `q06` 2026-12-29)

**No physical PS4 hardware run has been executed yet.** The helpers, evaluator and selftests are
offline-verified only (`scripts/ps4/device/selftest.py`, loopback mocks + synthetic evidence).
Every row below is therefore **PENDING**; none of these items may be signed off from offline
tests alone. Wave-5 (`p29`) aligned the canonical marker namespaces (`ui_2d:`, `video:`) in the
PS4 smoke drivers and reconciled this table with the real PS4 ELF entry; console runs remain
**PENDING**.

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
