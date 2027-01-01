# PS4 hardware release sign-off

This table is the release gate for on-console PS4 validation of Drunken Goddess Reflux
(faithful reverse-engineered wave-5 port; supersedes the wave 1-4 clean-room prototype).
It is filled from a verified `device_run.py` run record and evidence manifest; raw
logs/captures remain outside git. Canonical snapshot:
[project_status.md](../project_status.md); release reconciliation (v2.0 prereleases
published and verified, v2.1 repack pending): [RELEASE_NOTES.md](../RELEASE_NOTES.md);
ports status: [real_port_plan.md](real_port_plan.md).

* Runbook: [`docs/ps4/device_testing.md`](device_testing.md)
* Run checklist template: [`docs/ps4/device_run_checklist.md`](device_run_checklist.md)
* Workflow: [`scripts/ps4/device/README.md`](../../scripts/ps4/device/README.md)
* Generated per-run sign-off: `python scripts/ps4/device/device_run.py signoff <run-dir> --out <run-dir>/signoff.md --strict`

## Current status (reconciled 2027-01-01, task `p95`; table created by `q06`)

**No physical PS4 hardware run has been executed.** Wave-5 work is integrated
on the `agent-2/p95` candidate branch (p87 merge + P95-30 cross-review + data
pins/tests refresh); `origin/main` still has no wave-5 integration. The p85 gate
(`agent-2/p85` @ `f32138b4`) delivered verdict **BLOCKED (exit 2)** with 15
explicit blockers, 14 components (8 PASS / 5 BLOCKED / 1 FAIL `no_placeholder`)
and 12/12 console gates PENDING. The `p95` final-gate rerun on `agent-2/p95`
re-ran the host Release build/CTest (198/198 PASS), refreshed the final
evidence bundle under `analysis/release_gate/final/`, and re-verified the
user-crash-fix package. Truthful verdict remains **BLOCKED (exit 2,
`release_ready=false`)**: **0/12 console gates PASS** (12 PENDING / 0 FAIL; no
PS4 hardware evidence exists), and the release/provenance/parity/p34/docs
components remain open. Every numbered row below is therefore **PENDING**
(0 PASS / 12 PENDING / 0 FAIL); none of these items may be signed off from
offline tests, emulator attempts, synthetic marker fixtures, or v2.0
prerelease artifacts.
Full evidence: [`analysis/release_gate/final_verdict.json`](../../analysis/release_gate/final_verdict.json)
(p95 refreshed run; 15-blocker closure table and exact commands in
[`reports/tasks/p95.md`](../../reports/tasks/p95.md)),
[`analysis/release_gate/p94_p85_blocker_audit.json`](../../analysis/release_gate/p94_p85_blocker_audit.json)
(p85 baseline audit: 15/15 blockers `OPEN_BLOCKED`, 36/36 evidence files,
4/4 anchors, 44/44 checks).

### Wave-5 gate prerequisites (reconciled 2027-01-01)

| Item | Snapshot status | Evidence / limitation |
| --- | --- | --- |
| `p28` real runtime wired into PS4 entry | **Claimed (agent-13, 25%), branch `agent-13/p28` @ `20ad5406c69a530dd7d48cb55086854796d623eb`; WIP, no `reports/tasks/p28.md`** | p85 audit: PS4 entry on owner branch does not wire RuntimeEngine / real-flow host driver (2/10 source symbols); runtime modules absent from p85 tree; no `runtime_engine.*` / `docs/ps4/runtime_entry_v2.md`. Split follow-ups `p91` (entry wiring, 5%) and `p92` (GNM-ON ELF/audit, 5%) claimed. `origin/main` still has the wave-1-4 service shell. |
| `p29` markers/telemetry/evaluator wiring | **Done as branch `agent-18/p29` @ `719e5cba4372972d73d987e848b837a8956d6f7c`; merged on p85 candidate tree and `agent-4/p30`; not merged to `main`** | p85 `p29_device_markers` PASS in candidate tree: canonical emitters + `--simulate-fatal` entry wiring; emitter contract 12/12; console PENDING. **Published PKG v2.0 does not contain p29 emitters** (it embeds the p21 ELF `796913c1...`); v2.1 repack (`p93`) required. |
| `p31` hardware validation | **Done as branch `agent-7/p31` @ `58e74e593261ee232b434716f025b18799656b57` with blocked report `reports/tasks/p31.md` (19,262 B, SHA-256 `0fdf631cfac6f5160a4ccc894a1f146e44bdaeebac75f3ee189bbb0818d93db1`)** | **No PS4 console/GoldHEN available.** Reachability probe: 8,186 hosts x 4 ports = 32,744 connect attempts, **0 open endpoints**, `console_reachable=false`. Attempt run outside git (`run-p31-20261230`): 3-file manifest verifies (23,845 B, SHA-256 `8dc8e561...`); `device_run.py evaluate --full-startup --strict-frames --require-manifest` exit 3 / `overall=pending` / 0 pass / 0 fail / 10 pending; `signoff --strict` exit 3 / `overall=PENDING`. Report totals: **0 PASS / 12 PENDING / 0 FAIL**. Host-only fpPS4/shadPS4 attempts are not hardware evidence: p68 fpPS4 hangs at `madvise` (`/temp0` EACCES; no-op diagnostic reaches only old v1 shell frames with no `RESULT PASS`), p31 fpPS4 exits `0xE0465043`/`0xC0000005`/`0xD9` with no RESULT markers; shadPS4/lavapipe fails `Present: Swapchain presentation failed: ErrorMemoryMapFailed`. |
| `p82` device-marker contract | Done as branch `agent-32/p82` (not merged to `main`) | 12 gates / 48 markers; `validate-spec` 16/16, `marker_selftest.py` 118/118, `selftest.py` 90/90, `probe_run.py selftest` 18/18; synthetic fixtures labelled non-evidence; all 12 gates PENDING. |
| `p21` / `p67` GNM artifacts | Done as branches `agent-4/p21`, `agent-56/p67` (not merged to `main`) | 5 + 37 `.sb` host-validated; GNM-ON ELFs/PKGs built; **console execution never observed**. |
| `p30` / `p84` / `p66` v2 release | **p30 done (branch `agent-4/p30` @ `75e58829e1b0ba9230b0bef297bdadaef59a6fe2`); p84/p66 done** | `bundle-uniform720-v2` (102 assets, 2,564,463,802 B) and `ps4-fake-pkg-v2.0` (7 assets, 2,574,936,406 B) published as prereleases and live-verified (109/109 assets). **v2.1 repack with final p29+p28 runtime required** (`p93`, 15%); branches not merged to `main`. |
| `p85` final gate | **Done as branch `agent-2/p85` @ `f32138b4f01e1ce838db38ff289ba395c95d1103`** | Verdict **BLOCKED** (exit 2, `release_ready=false`), 15 blockers (all `OPEN_BLOCKED`), 14 components (8 PASS / 5 BLOCKED / 1 FAIL `no_placeholder`), host CTest 144/144 PASS, evidence 36 manifest files / 1,080,011 B verified, console gates 12/12 PENDING. Superseded by the p95 rerun row below. |
| `p94` docs/evidence reconciliation | Done as branch `agent-35/p94` | Reconciled README/status/RELEASE_NOTES/signoff/plan/packaging to p85 evidence; docs claims branch-local until integration merge. Historical q08 gap register retained as provenance. |
| `p95` final gate rerun & crash-fix sign-off | **Done as branch `agent-2/p95` (p87 merge + P95-30 + refreshed data pins/tests + refreshed final evidence bundle); not merged to `main`** | Merged p87 (`385fbe40`) and P95-30 cross-review; refreshed `data/gameplay` source pins and tests (`compile_gameplay_data.py --check` rc0; P95-30 crossreview **PASS 14 PASS / 2 WARN / 0 FAIL**; host CTest **198/198 PASS**); refreshed `analysis/release_gate/final` evidence bundle. **User-crash root cause (interim TEST-ONLY `6c411665...`):** missing 3 boot files (`analysis/gameplay/blueprint_probe.json`, `analysis/gameplay/extracted/event_scripts/title.json`, `analysis/video/video_inventory.json`), stale action-policy movie manifest `1df0c144...` instead of uniform720 `370f53cf...`, and MSYS-mangled ELF/eboot shader path `C:/Program Files/Git/app0/assets/shaders` (build-time path-conversion guard in `683910ea`). Canonical single-file PKG `c1d9a22a...` (2,784,952,320 B; official `https://gofile.io/d/mIkbc6ge`, mirrors `shdjU7So`/`bIQhZEZ8`; ELF `a1b86d9f...`, eboot `38ff5b9e...`) was freshly downloaded from the official link and independently verified; the extracted payload's boot slice reaches title (`reached_title=true`, ticks=2482, trace `f476557f2ade1144`), while the 3-file-removed negative control fails with `AssetMissing: missing asset: Boot.umap` (rc1). **Not closed:** physical PS4 boot/crash re-test is PENDING (no console); embedded ELF `a1b86d9f` has `DG_VIDEO_ENABLE_OPENH264=OFF` (PS4 movie decode hook null; a29 OPENH264=ON build not embedded); canonical packaging tree provenance is not a from-source rebuild of the evidenced tip. Verdict remains **BLOCKED**; see [`reports/tasks/p95.md`](../../reports/tasks/p95.md). |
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
  device harnesses/markers emitted by the final wave-5 PS4 ELF (see the status table in
  `docs/ps4/device_testing.md` section 2.4 and the wave-5 contract on branch `agent-32/p82`,
  `analysis/ps4/device_markers.json`). `p29` (branch-only, merged in the p85 candidate tree)
  wires the canonical emitters, but the published v2.0 PKG embeds the p21 ELF without them, so
  a v2.1 repack (`p93`) and an on-console run are required before any row can pass. Their PASS
  criteria and marker contract are fixed by `device_run.py` so results can be recorded
  consistently once the final ELF is installed; until then they remain PENDING.
  `gnm_firstlight` additionally needs PSBC `.sb` shaders staged in the final ELF and an
  on-console run.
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
| 2026-12-30 | `p33` | Reconciled for wave-5 real port: 0 PASS / 12 PENDING / 0 FAIL, no physical console, no v2 release, wave-5 task branches unmerged; documented prerequisite status (p28/p29/p82/p21/p67/p84/p66/p85) and p31's pushed blocked hardware attempt (no console reachable, evaluate/signoff exit 3 PENDING); confirmed q08 gap register is historical only. Superseded by p94 below. |
| 2026-12-30 | `p94` | Reconciled against p85 final gate (branch `agent-2/p85` @ `f32138b4`, verdict **BLOCKED** exit 2, 15 blockers all `OPEN_BLOCKED`, 14 components 8 PASS / 5 BLOCKED / 1 FAIL, host CTest 144/144, 12/12 console gates still **PENDING**, 0 PASS / 12 PENDING / 0 FAIL). v2.0 prereleases (`bundle-uniform720-v2`, `ps4-fake-pkg-v2.0`) are published and artifact-verified (109/109 assets) but the PKG embeds the p21 ELF `796913c1...` without p29 markers/p28 runtime, so v2.1 repack (`p93`) is pending; p31/p29/p30/p85 branches are done but unmerged to `main`. No gate status changed; hardware evidence remains mandatory. |
| 2027-01-01 | `p95` | Reran final gate on merged `agent-2/p95` candidate (p87 + P95-30 + refreshed data pins/tests, host CTest 198/198; refreshed `analysis/release_gate/final` bundle). Verdict **BLOCKED** (exit 2, `release_ready=false`); **12/12 console gates still PENDING** (0 PASS / 0 FAIL). Recorded the user-crash root cause and independent verification of canonical v2.1 single-file PKG `c1d9a22a...` (fresh official-link download, boot-slice reaches title, 3-boot-file negative control fails `AssetMissing`); physical PS4 boot/crash re-test and from-source provenance remain open. No hardware gate status changed; hardware evidence remains mandatory. |
