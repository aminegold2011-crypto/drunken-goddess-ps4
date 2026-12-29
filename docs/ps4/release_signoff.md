# PS4 hardware release sign-off

This table is the release gate for on-console PS4 validation of Drunken Goddess Reflux
(fresh clean-room PS4 port). It is filled from a verified `device_run.py` run record and
evidence manifest; raw logs/captures remain outside git.

* Runbook: [`docs/ps4/device_testing.md`](device_testing.md)
* Run checklist template: [`docs/ps4/device_run_checklist.md`](device_run_checklist.md)
* Workflow: [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md)
* Generated per-run sign-off: `python scripts/ps4/device/device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict`

## Current status (as of 2026-12-29, tasks `q06`/`q07`)

**No physical PS4 hardware run has been executed yet.** The helpers, evaluator and selftests are
offline-verified only (`scripts/ps4/device/selftest.py`, loopback mocks + synthetic evidence).
`s12`'s runtime entry ELF and `s15`'s standalone probe payload are committed, but neither has
been installed/run on a console. Every row below is therefore **PENDING**; none of these items
may be signed off from offline tests alone.

| # | Gate | Status | Required evidence | Verified run / manifest SHA-256 |
| --- | --- | --- | --- | --- |
| 1 | Boot / startup milestones (`boot`) | PENDING | `logs/telemetry.log` (or Klog fallback) passes `telemetry_check.py`; skeleton or full-startup profile as planned | - |
| 2 | GNM first-light (`gnm_firstlight`) | PENDING | `logs/firstlight.log` with `first-light: RESULT PASS` + `rejected=0`; valid `captures/gnm_firstlight.png`; PSBC shaders staged | - |
| 3 | 2D UI first render (`ui_2d`) | PENDING | `ui_2d: RESULT PASS` marker + valid `captures/ui_2d.png`; device UI harness wired | - |
| 4 | Audio output (`audio`) | PENDING | `open=true running=true sampleRate=48000 channels=2 deviceErrors=0`; 9 audio checks in runbook section 5.3 | - |
| 5 | Video playback (`video`) | PENDING | `video: RESULT PASS` + valid `captures/video*`; `docs/ps4/video_backend.md` section 7 checks complete | - |
| 6 | DualShock 4 input (`pad`) | PENDING | `pad: RESULT PASS` after physical mapping and deadzone checks | - |
| 7 | Saves (`saves`) | PENDING | `saves: RESULT PASS` after save/load round-trip and corrupt-save recovery on a confirmed PS4 save root | - |
| 8 | Telemetry and fatal path (`telemetry_fatal`) | PENDING | clean telemetry (0 FATAL, budgets/memory within caps) + `logs/fatal_injection.log` containing `[FATAL] crash: FATAL message=` | - |
| 9 | On-console CLI commands (`console_commands`) | PENDING | `console_commands: RESULT PASS` in `logs/console_commands.log` | - |
| 10 | Console and workstation cleanup (`cleanup`) | PENDING | `cleanup: RESULT PASS` in `logs/cleanup.log`; `/data/pkg` staging removed; XMB restored | - |
| 11 | Evidence manifest | PENDING | `evidence_manifest.py <run-dir> --verify --json` exits `0` on the final evidence tree | - |
| 12 | Workflow evaluation | PENDING | `device_run.py evaluate <run-dir> --json` exits `0` (10/10 subsystems PASS, no failures, manifest OK) | - |

## Sign-off rules

* A subsystem is **PASS** only when `device_run.py evaluate` verifies its on-console evidence
  and the run's `evidence_manifest.json` still verifies (`--verify` exit `0`). **PENDING is not a
  pass.** A tampered, missing or extra evidence file makes evaluation fail (exit `2`).
* `device_run.py signoff <run-dir> --strict` exits `0` only when overall status is `PASS`,
  `3` when anything is pending, and `2` on any failure or manifest mismatch.
* Startup profile: the default `skeleton` profile checks `process_start`, `platform_ready`,
  `startup_complete` (what the host skeleton in `src/main.cpp` emits). The `--full-startup`
  profile additionally requires `package_ready`, `title_ready` and `interactive_ready`; the
  PS4 entry (`s12`, `src/ps4_app/ps4_entry.cpp`) emits all six via
  `RuntimeFacade`/`AppTelemetry` (and `dg_headless_loop` does too), so use `--full-startup` for
  its console run. Console timing against the planning budgets in
  `docs/architecture/telemetry.md` is still PENDING hardware.
* Subsystems `ui_2d`, `audio`, `video`, `pad`, `saves`, `console_commands` and `cleanup` require
  console execution, device marker lines and valid captures that are **not yet available** (see
  the status table in `docs/ps4/device_testing.md` section 2.4). `s12` wires audio, input and
  video services into the PS4 entry, but these gates remain PENDING until device harness markers
  and on-console evidence exist. Their PASS criteria and marker contract are fixed by
  `device_run.py`; `gnm_firstlight` additionally needs PSBC `.sb` shaders and an on-console run.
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
| Startup profile | `skeleton` / `full-startup` |
| `device_run.py evaluate` overall | `<PASS>` (exit 0) |
| `device_run.py signoff --strict` | `<exit 0>` |
| Open risks / follow-ups | `<list>` |
| Signed off by | `<operator / integrator>` |

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-29 | `q06` | Created release sign-off table; all 12 hardware gates PENDING; workflow/evaluator offline-verified. |
| 2026-12-29 | `q07` | Re-checked status wording against merged `s12`/`s15`; clarified PS4 full-startup milestone emission and remaining console evidence; all 12 gates remain PENDING. |
