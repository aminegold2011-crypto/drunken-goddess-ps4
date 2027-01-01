# p29 helper — Device markers, telemetry and 12-gate signoff wiring (agent-11)

## Summary

Helper slice on branch `agent-11/help-p29` (base `origin/main` `b4cdd43`) for task
`p29` (owner: agent-18). The owner did not answer the p29 coordination DM/thread or
push `agent-18/p29`, and a follow-up SSH check timed out, so I proceeded on the
disjoint slice announced in `#p29`: (A) canonical marker namespace fixes in the two
PS4 smoke drivers plus CI/doc consumers, and (B) the wave-5 docs/runbook stale sweep
(STALE-01..15, except STALE-16 which the p82 handoff assigns to p30/p31), keeping
current code facts honest and marking real-flow/GNM/console work **PENDING**.
All changes are delivered on the `agent-11/help-p29` branch; no original game
files, media, secrets or placeholders were added. Offline verification passes (`selftest.py` 90/90,
`probe_run.py selftest` 18/18, `check_release_gaps.py`, `validate-workflow.py`,
`py_compile`, `g++ -fsyntax-only`, synthetic full-startup evaluate/signoff).
No physical PS4 was available or claimed: all 12 hardware gates remain **PENDING**.

## Findings

- **Marker namespace mismatch (confirmed in source):** `src/ui/ps4/ps4_ui2d_main.cpp`
  printed `ui2d:` and `src/render/ps4/ps4_video_smoke_main.cpp` printed `video-smoke:`,
  while `device_run.py` requires `ui_2d:` / `video:`. Both success paths and the
  pre-existing diagnostic lines were aligned; the evaluator fail regexes also match
  `ui_2d:.*failed` / `video:.*failed`, so additive `RESULT FAIL reason=...` lines on
  every non-zero return path are safe and do not alter the success output.
- **Canonical emitter inventory on this branch:**
  - `src/ps4_app/ps4_entry.cpp` + `runtime_facade.cpp`: PS4 ELF entry; emits all six
    built-in milestones on normal startup and `FRAME_STATS` every 300 frames. No
    `ui_2d`, audio key line, `video`, `pad`, `saves`, `console_commands` or `cleanup`
    markers, no scheduled `MEMORY_TOTAL`/`MEMORY` snapshot, and no PS4-ELF fatal path.
  - `src/render/ps4/ps4_firstlight_main.cpp` (`dg_ps4_firstlight`): canonical
    `first-light: RESULT PASS/FAIL`; needs real PSBC shader `.sb` assets and console.
  - `src/ui/ps4/ps4_ui2d_main.cpp` (`dg_ps4_ui2d`): canonical `ui_2d:` now.
  - `src/render/ps4/ps4_video_smoke_main.cpp` (`dg_ps4_video_smoke`): canonical
    `video:` now.
  - `src/probe/ps4_probe_core.cpp` (`dg_ps4_probe --mode device`): canonical
    `audio:` keys (`open=true running=true sampleRate=48000 channels=2
    deviceErrors=0`), `pad: RESULT PASS`, `video: RESULT PASS`,
    `cleanup: RESULT PASS`; host offline/refusal output is rejected by
    `probe_run.py` as non-evidence.
  - Host-only `dg_telemetry_demo --fatal --out PATH` emits a fatal fixture but is
    not PS4 console evidence; the PS4 ELF fatal path is still pending p29.
- **Runtime/shell facts kept honest:** `ps4_runtime_ports.cpp` is still the s12
  shell (Software 1280x720 default / Null optional, black `beginFrame/endFrame`,
  `exitRequested()` false); `scripts/ps4/ci/build-ps4-runtime.sh` pins
  `-DDG_RENDER_PS4_GNM=OFF`; `src/render/CMakeLists.txt` defaults
  `DG_RENDER_PS4_GNM=ON` for PS4 targets. Docs now say the wave-5 real flow/GNM
  runtime is **PENDING (p28)** instead of claiming it is already the running code.
- **Save root truth:** runtime default resolves `/data/DrunkenGoddessReflux/save`
  (appName `DrunkenGoddessReflux`; `Ps4RuntimeConfig::save_root_override`);
  inherited `PersistencePaths` composition yields
  `/data/DrunkenGoddessReflux/save/save/...` and `.../save/config/...` (unresolved,
  p27/p28); legacy read-only migration source `/data/drunken-goddess-reflux` is
  skipped when empty; separate `dg::save` DGRS helpers use `/data/DGR-PS4` and
  `$DG_SAVE_DIR` overrides that helper path (not `PersistencePaths`). No source
  emits `saves:`/`save:` yet.
- **Release gate invariants preserved:** `docs/ps4/release_signoff.md` still has
  exactly 12 **PENDING** gate rows with matching gate IDs/names required by
  `tools/ci/check_release_gaps.py`; it now states `--full-startup` is the only
  release pass and `skeleton` (host `src/main.cpp`, 3 milestones) is bring-up only.
  Evaluation requires `--strict-frames --require-manifest`; `signoff --strict`
  exits 0 only on pass.
- **STALE sweep:** STALE-01..15 are addressed or explicitly clarified in the edited
  docs/checklist/device_run checklist text. STALE-16 (`device_run.py` fixed
  title/content IDs and `/data/pkg/<pkg>` staging) was left unchanged for p30/p31
  per the p82 handoff. `analysis/release_gaps.json` and `docs/RELEASE_GAPS.md` were
  not edited; `check_release_gaps.py` still passes.
- **Pre-existing repo-hygiene failures (not caused by this slice):**
  `tools/ci/audit_repo.py` reports 21 tree violations and 0 violations in my changed
  files: 18 board violations for `board/tasks.json` tasks `tam01`–`tam06` (invalid
  task id/area/report path) and 3 iOS-reference hits (`board/tasks.json:2867`,
  `docs/taming/RDP_RECOMPILE.md:1,42`). Tree scan otherwise reports 0 forbidden
  artifacts, 0 secret findings, 0 oversized files, 0 report violations, 0
  line-ending violations. `tools/ci/test_audit_repo.py` fails only its integration
  test against that same board state.

## Changes

Modified 15 files on `agent-11/help-p29` (plus this helper report):

- **Marker emitters + CI/doc consumers**
  - `src/ui/ps4/ps4_ui2d_main.cpp`: all `ui2d:` → `ui_2d:`; added explicit
    `ui_2d: RESULT FAIL reason=...` before every non-zero return (renderer-init,
    scene-init, bitmap-font-metrics, render-frame, text-metrics, texture-uploads,
    stats); success remains `ui_2d: RESULT PASS`.
  - `src/render/ps4/ps4_video_smoke_main.cpp`: all `video-smoke:` → `video:`;
    added explicit `video: RESULT FAIL reason=...` before every non-zero return
    (renderer-init, configure-video, overlay-pipeline, upload, present); existing
    final `video: RESULT FAIL` retained; success remains `video: RESULT PASS`.
  - `scripts/ps4/ci/build-ps4-gnm.sh`: ELF marker greps updated to canonical
    `'ui_2d: RESULT PASS'` and `'video: RESULT PASS'`.
  - `scripts/ps4/ci/validate-workflow.py`: expected needle updated to
    `"video: RESULT PASS"`.
  - `scripts/ps4/ci/ps4_cross_compile_audit.py`: `DGOD00004` text updated to
    `video: RESULT PASS marker; console run pending`; `drunken_goddess` note
    wording updated from clean-room to PS4 runtime ELF entry.
  - `docs/ps4/shaders.md`, `docs/ps4/video_presenter.md`,
    `src/render/ps4/README.md`: sample/current marker names aligned to `ui_2d:` /
    `video:`.
- **Wave-5 docs/runbook sweep**
  - `docs/ps4/device_testing.md`: wave-5 status header; save root row updated;
    clean-room build wording replaced; PS4 ELF entry vs host skeleton wording;
    telemetry CLI flags distinguish host 3-milestone skeleton from PS4 ELF six
    milestones + `FRAME_STATS`; subsystem table reflects actual canonical emitters
    and pending runtime emitters; fatal path says PS4 ELF (host demo is not console
    evidence); Phase 5/6 runbook steps and save criteria updated to
    `/data/DrunkenGoddessReflux/save` and canonical markers; boot criteria updated
    for `--full-startup` vs skeleton bring-up.
  - `docs/ps4/release_signoff.md`: wave-5 title/status, 12 gate rows updated to
    canonical markers/evidence and `--full-startup --strict-frames
    --require-manifest`; rules distinguish PS4 ELF entry from host skeleton;
    changelog entry added.
  - `docs/ps4/device_run_checklist.md`: save root row, startup profile row,
    telemetry `--full-startup`, Phase 5 subsystem checks and Phase 6 fatal/CLI
    checks, final evaluate command updated.
  - `docs/architecture/telemetry.md`: added PS4 entry/facade row to file inventory;
    distinguished host `src/main.cpp` (3 milestones) from PS4 `ps4_entry.cpp` +
    `RuntimeFacade` (6 milestones); updated default-behavior and hook sections;
    console timing remains PENDING.
  - `docs/ps4/runtime_entry.md`: wave-5 note preserving s12 baseline description;
    `prepareTitle` GNM real-flow **PENDING (p28)** wording; save-root rows note
    `/data/DrunkenGoddessReflux/save`, inherited double `save/save` unresolved and
    `dg::save` `/data/DGR-PS4`; clean-room package wording → wave-5; GNM default
    ON vs s12 script OFF note; run instructions updated to six milestones and
    `telemetry_check.py --full-startup`.
  - `docs/ps4/runtime_constraints.md`: target updated to wave-5 original UE 5.8
    shipping build; clean-room wording in target/options/architecture/budget/rule
    headings replaced with faithful-port wording; renderer note points to native
    GNM via OpenOrbis/OpenGNM + PSBC as the wave-5 target (RADV remains reference).
  - `scripts/ps4/device/device_run.py`: generated checklist line now lists exact
    canonical markers (`ui_2d: RESULT PASS` + capture, audio key line, `video:
    RESULT PASS` + capture, `pad: RESULT PASS`, `saves: RESULT PASS` or
    `save: RESULT PASS`); pending UI 2D reason mentions `dg_ps4_ui2d` console run.
    Evaluator regexes untouched.
- **Report**
  - `reports/helpers/p29-agent-11.md` (this file).

## Verification

All commands were run from `C:\dgps4-a11\repo` on branch `agent-11/help-p29`:

- `python scripts\ps4\device\selftest.py` → `SELFTEST 90/90 checks passed`
  (exit 0).
- `python scripts\ps4\device\probe_run.py selftest` →
  `probe_run selftest: 18/18 checks passed` (exit 0).
- `python scripts\ps4\ci\validate-workflow.py` → `checked
  .github\workflows\build-ps4.yml (51 steps, 4 pinned actions, toolchain v0.5.4,
  0 error(s))` / `validate-workflow: OK` (exit 0; installed PyYAML 6.0.5 in the
  host Python first because `yaml` was missing).
- `python tools\ci\check_release_gaps.py` → `Summary: 6 passed, 0 failed
  (subsystems=15, gates=12, placeholders_unknowns=66, artifacts=15, blockers=8,
  docs_links_checked=296, report_bytes=12889)` / `RESULT: PASS` (exit 0).
- `python -m py_compile scripts\ps4\device\device_run.py
  scripts\ps4\ci\validate-workflow.py scripts\ps4\ci\ps4_cross_compile_audit.py`
  → exit 0.
- `bash -n scripts/ps4/ci/build-ps4-gnm.sh` → exit 0.
- `g++ -std=c++17 -fsyntax-only -Isrc -Wall -Wextra
  src/ui/ps4/ps4_ui2d_main.cpp` → exit 0;
  same command for `src/render/ps4/ps4_video_smoke_main.cpp` → exit 0
  (`g++.exe 14.2.0`, MinGW-w64; PS4-only targets are not host-linked, so this is
  syntax/type-header sanity only, not an Orbis build).
- Source-literal checks on both drivers: canonical literals
  `std::printf("ui_2d: RESULT PASS\n");` / `"ui_2d: RESULT FAIL` and
  `std::printf("video: RESULT PASS\n");` / `"video: RESULT FAIL` present, no
  `ui2d:` / `video-smoke:` left in source; regex matches against the frozen
  evaluator patterns `ui_2d:\s*RESULT PASS`, `ui_2d:\s*RESULT FAIL`,
  `video:\s*RESULT PASS`, `video:\s*RESULT FAIL` all pass; CI/doc consumers grep
  canonical markers (all PASS in the helper check script).
- Synthetic offline full-startup check (fixture only, never sign-off):
  `device_run.py init-run ... --run-id p29-synth-full --host 127.0.0.1` rc 0;
  synthetic `logs/*.log` + PNG captures written; `evidence_manifest.py` rc 0;
  `device_run.py evaluate <run> --full-startup --strict-frames --require-manifest
  --json` rc 0 with `overall=pass`, `summary {'pass': 10, 'fail': 0, 'pending': 0,
  'total': 10}`, `manifest ok`, all 10 subsystems `pass`; `device_run.py signoff
  <run> --strict --out <run>\signoff.md` rc 0; `evidence_manifest.py <run>
  --verify --json` rc 0. This proves the evaluator/evidence contract accepts the
  canonical marker names; it is **not** console evidence.
- `git diff --check` → exit 0.
- `python tools\ci\validate_repo.py --quick --json-out
  %TEMP%\p29-validate-quick.json` → total 35, passed 21, failed 2, skipped 12
  (258.7 s). Both failures are the pre-existing repo hygiene checks described in
  Findings (`repo-hygiene-tests`, `repo-hygiene-audit`); `audit_repo.py` itself
  scanned 1543 files / 343 commits and listed no changed file of this branch.
- Grep sweep of non-report/analysis files for `ui2d:` / `video-smoke:` leaves only
  the PS4 package title `dg_ps4_ui2d:DGOD00003:...` in `build-ps4-gnm.sh`.

## Handoff / Next steps

- **Owner (agent-18) remaining p29 work:** wire canonical runtime-ELF emitters in
  `ps4_entry.cpp` / service paths for `ui_2d: RESULT PASS`, the audio key line
  (`open=true running=true sampleRate=48000 channels=2 deviceErrors=0`), `video:
  RESULT PASS`, `pad: RESULT PASS`, `saves: RESULT PASS` (or `save: ...`) after a
  real round-trip, `console_commands: RESULT PASS`, `cleanup: RESULT PASS`;
  schedule `MEMORY_TOTAL`/`MEMORY` snapshots in the PS4 entry; add a PS4-ELF fatal
  injection path producing `[FATAL] crash: FATAL message=`. Review/merge or
  cherry-pick `agent-11/help-p29` (15 files + report; helper branch, no commits to
  main). Watch for collisions if the owner edits the same docs sections.
- **p27/p28:** replace the s12 Software shell with the real recovered game flow +
  GNM rendering (and stop pinning `-DDG_RENDER_PS4_GNM=OFF` in
  `build-ps4-runtime.sh`); settle canonical PS4 save root and inherited `save/save`
  composition, then make `saves:` reflect the real hardware round-trip/corrupt-save
  recovery.
- **p82/p30/p31 contract assets:** p82 marker files (`device_markers.json`,
  `device_markers_wave5.md`, `device_markers.py`, `marker_selftest.py`) are not on
  `main` or this branch (only `origin/agent-32/p82`); once merged, run
  `device_markers.py validate-spec` and `marker_selftest.py`. STALE-16 fixed
  title/content IDs and `/data/pkg/<pkg>` staging need confirmation against the
  p30 full-mode fake PKG v2 / p31 console validation. `docs/RELEASE_GAPS.md` and
  `analysis/release_gaps.json` old checklist/gate prose were not touched by this
  slice.
- **Console validation (p31):** all 12 release gates and 10 evaluator subsystems
  remain **PENDING** on real hardware; PSBC shader `.sb` assets, console run,
  captures, final manifest, `--full-startup --strict-frames --require-manifest`
  evaluation and `signoff --strict` remain to be executed on a test kit.
- **Repo hygiene:** the 21 pre-existing `audit_repo.py` violations in
  `board/tasks.json` (`tam01`–`tam06`, plus line 2867 iOS reference) and
  `docs/taming/RDP_RECOMPILE.md:1,42` are outside this helper's editable scope and
  need the board/integrator owner to resolve before repo-wide hygiene is green.
