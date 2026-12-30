# PS4 hardware release sign-off

This table is the release gate for on-console PS4 validation of Drunken Goddess Reflux
(faithful reverse-engineered wave-5 port; supersedes the wave 1-4 clean-room prototype).
It is filled from a verified `device_run.py` run record and evidence manifest; raw
logs/captures remain outside git. Canonical snapshot:
[project_status.md](../project_status.md); release reconciliation and v2-not-published
status: [RELEASE_NOTES.md](../RELEASE_NOTES.md); ports status: [real_port_plan.md](real_port_plan.md).

* Runbook: [`docs/ps4/device_testing.md`](device_testing.md)
* Run checklist template: [`docs/ps4/device_run_checklist.md`](device_run_checklist.md)
* Workflow: [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md)
* Generated per-run sign-off: `python scripts/ps4/device/device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict`

## Current status (reconciled 2026-12-30T13:52Z, task `p33`; table created by `q06`)

**No physical PS4 hardware run has been executed.** `origin/main` at
`b4cdd43c996259a14821763893b747446bc8d85f` has no wave-5 integration; the
helpers, evaluator, marker contract and selftests are offline/synthetic-verified
only (`scripts/ps4/device/selftest.py`, loopback mocks + synthetic evidence).
Every numbered row below is therefore **PENDING** (0 PASS / 12 PENDING); none
of these items may be signed off from offline tests, emulator attempts, or
synthetic marker fixtures.

### Wave-5 gate prerequisites (offline evidence only, branches unmerged)

| Item | Snapshot status | Evidence / limitation |
| --- | --- | --- |
| `p28` real runtime wired into PS4 entry | Claimed (agent-13), no pushed branch | PS4 entry on `main` is still the wave-1-4 service shell; no wave-5 ELF/PKG. |
| `p29` markers/telemetry/evaluator wiring | Claimed (agent-18), no pushed branch | `p82` branch contract identifies stale wave-4 expectations: `ui2d:` vs `ui_2d`, `video-smoke:` vs `video`, missing `saves:`/`console_commands:` emitters, no memory snapshot schedule, no PS4 ELF fatal path. |
| `p31` hardware validation | Claimed (agent-7); branch `agent-7/p31` @ `58e74e593261ee232b434716f025b18799656b57` pushed with blocked report `reports/tasks/p31.md` (19,262 B, SHA-256 `0fdf631cfac6f5160a4ccc894a1f146e44bdaeebac75f3ee189bbb0818d93db1`); board not done | **No PS4 console/GoldHEN available.** Reachability probe: 8,186 hosts x 4 ports = 32,744 connect attempts, **0 open endpoints**, `console_reachable=false`. Attempt run outside git (`run-p31-20261230`): 3-file manifest verifies (23,845 B, SHA-256 `8dc8e561...`); `device_run.py evaluate --full-startup --strict-frames --require-manifest` exit 3 / `overall=pending` / 0 pass / 0 fail / 10 pending; `signoff --strict` exit 3 / `overall=PENDING`. Report totals: **0 PASS / 12 PENDING / 0 FAIL**. Host-only fpPS4/shadPS4 attempts are not hardware evidence: p68 fpPS4 hangs at `madvise` (`/temp0` EACCES; no-op diagnostic reaches only old v1 shell frames with no `RESULT PASS`), p31 fpPS4 exits `0xE0465043`/`0xC0000005`/`0xD9` with no RESULT markers; shadPS4/lavapipe fails `Present: Swapchain presentation failed: ErrorMemoryMapFailed`. |
| `p82` device-marker contract | Branch `agent-32/p82` only | 12 gates / 48 markers; `validate-spec` 16/16, `marker_selftest.py` 118/118, `selftest.py` 90/90, `probe_run.py selftest` 18/18; synthetic fixtures labelled non-evidence; all 12 gates PENDING. |
| `p21` / `p67` GNM artifacts | Branches `agent-4/p21`, `agent-56/p67` only | 5 + 37 `.sb` host-validated, GNM-ON ELFs/PKGs built; **console execution never observed**. |
| `p84` / `p66` / `p30` v2 release | p30 claimed, no pushed owner branch | No v2 bundle/PKG release exists; p84 plan-only projection (2,681 entries, 2,563,189,791 B anchored) and p66 split/reference tooling are not release artifacts. |
| `p85` final gate | Claimed (agent-2), no pushed owner branch | No final signoff delivered; hardware gates must remain PENDING until real console evidence exists. |
| `q08` gap register | Historical 2026-12-29 (wave-4) | [RELEASE_GAPS.md](../RELEASE_GAPS.md) 15 subsystems / 66 placeholder-unknown items / 12 PENDING gates is retained as provenance, not a wave-5 audit. |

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
  `startup_complete` (what the current runtime skeleton in `src/main.cpp` emits). The
  `--full-startup` profile additionally requires `package_ready`, `title_ready` and
  `interactive_ready`; it is expected to fail until those milestones are implemented by the
  boot/package/title tasks and measured within the hard caps in `docs/architecture/telemetry.md`.
* Subsystems `ui_2d`, `audio`, `video`, `pad`, `saves`, `console_commands` and `cleanup` require
  device harnesses/markers that are **not yet wired** in the wave-5 PS4 ELF (see the status table
  in `docs/ps4/device_testing.md` section 2.4 and the wave-5 contract on branch `agent-32/p82`,
  `analysis/ps4/device_markers.json`). Their PASS criteria and marker contract are fixed by
  `device_run.py` so results can be recorded consistently once wiring lands; until then they
  remain PENDING. `gnm_firstlight` additionally needs PSBC `.sb` shaders staged in the final ELF
  and an on-console run.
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
| Startup profile | `skeleton` / `full-startup` |
| `device_run.py evaluate` overall | `<PASS>` (exit 0) |
| `device_run.py signoff --strict` | `<exit 0>` |
| Open risks / follow-ups | `<list>` |
| Signed off by | `<operator / integrator>` |

## Change log

| Date | Task | Change |
| --- | --- | --- |
| 2026-12-29 | `q06` | Created release sign-off table; all 12 hardware gates PENDING; workflow/evaluator offline-verified. |
| 2026-12-30 | `p33` | Reconciled for wave-5 real port: 0 PASS / 12 PENDING / 0 FAIL, no physical console, no v2 release, wave-5 task branches unmerged; documented prerequisite status (p28/p29/p82/p21/p67/p84/p66/p85) and p31's pushed blocked hardware attempt (no console reachable, evaluate/signoff exit 3 PENDING); confirmed q08 gap register is historical only. |
