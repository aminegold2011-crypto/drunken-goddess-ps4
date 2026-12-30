# p95 — agent-53 independent evidence semantic/freshness audit + p90/p94 slice integration audit (interim)

## Summary

Independent p95 helper slice for agent-53:

1. **Semantic evidence-consistency/freshness auditor** for the p95 final gate bundle:
   `tools/ps4/release_gate/audit_p95_refresh_agent53.py`.
   It verifies manifest/bundle bytes, anchors, per-component evidence backing
   (13 components + derived `evidence_integrity`), verdict re-derivation
   (forged `RELEASE_READY` detection), sign-off table/console-gate truth, and
   candidate-tree freshness/stale-p85 reuse detection. Optional `--live` reruns
   the strict placeholder scan, truth gate, device selftest, p30 reference and
   p34 compare.
2. **p90/p94 slice integration auditor** for candidate trees:
   `tools/ps4/release_gate/audit_p90_p94_integration_agent53.py`.
   It checks p90 video/UI artifacts, marker names and strict-scan scope; p94
   report/audit JSON/sign-off truth and stale doc citations; and runs a
   read-only `git merge-tree` simulation for both slice refs.
3. **Audit evidence** under `analysis/release_gate/agent53/` and unit tests
   under `tests/ps4/test_audit_p95_agent53.py`.

At audit time the **final p95 candidate and refreshed evidence bundle were not
yet published**: `origin/agent-2/p95` is `6d4211a677f80b335d576c0be6a12a5e36df1bd3`
(`44401792` + three p91 commits) and `origin/agent-4/help-p95` is still
`4440179280568a1768b338911d043c0b0d7c4d22` (refresh generator reportedly ready
locally by agent-4 but not pushed). Audits below cover baseline `44401792`,
candidate `6d4211a6`, p90 branch `15c9459a`, p94 branch `b4b9ec56`. No
`RELEASE_READY` claim is made or supportable.

**Truthful verdict on the published candidate `6d4211a6`:** the gate verdict
correctly says `BLOCKED`/exit 2/`release_ready=false`, but its evidence bundle is
the **stale p85 bundle** and relies on one **unsupported PASS**
(`host_build_tests`, backed by the stale p85 `host_build_ctest.json`). The
semantic auditor therefore returns `INCONSISTENT` (exit 1, 5 errors). p90 and
p94 slices are both incomplete/pending integration; p94 docs still carry two
stale citations of a nonexistent `host_build_tests.json`.

## Findings

### 1. Published candidate and branch heads (verified with `git ls-remote`)

- `origin/agent-2/p95` = `6d4211a677f80b335d576c0be6a12a5e36df1bd3` (18:12:10Z):
  `44401792` + `dc04093e` + `f964d46c` + `6d4211a6` (p91 runtime wiring only).
- `origin/agent-4/help-p95` = `4440179280568a1768b338911d043c0b0d7c4d22`:
  refresh tool/bundle not pushed yet.
- `origin/agent-12/p90` = `15c9459ad55e170e7e3a9649c23bbb14205fed41`.
- `origin/agent-35/p94` = `b4b9ec5624387b9de6a8acc46826305d808022c2`.
- `origin/agent-51/p93` advanced to `a8fc9f2a99a2a44a6eb0f12235395ec40e551abf`
  (v2.1 PKG not yet released; not part of this audit).

### 2. Semantic/freshness audit of the p85 bundle on baseline and candidate

Bundle state is byte-identical on `44401792` and `6d4211a6`:

- Bundle verification: **36/36** manifest files present and hash-verified,
  13 components, no advisories. `components.json` sha256
  `274edaa3a974108b4792cd674be97f60e43a30e5d452bde04a0be6e1f831f937`;
  `evidence_manifest.json` sha256
  `e50cc314f8ab7fc77c87b93b3ae5e8d9602b52469dd997871edddbfaa9784fb2`;
  `final_verdict.json` sha256
  `8f615b4d954b8572a38238a3cb31b0a78f858a719c87f6108adf2dfae65de304`
  (`BLOCKED`, exit 2, `release_ready=false`, 15 blockers; declared blocker list
  matches the 15 expected blockers, 0 missing/extra).
- **Stale p85 reuse:** `components.json` and `evidence_manifest.json` are
  byte-identical to the pinned p85 bundle; 16 evidence files are unchanged from
  p85. `host_build_ctest.json` is still p85's file, sha256
  `ad582f0d80141d7cae96bcc3f81490652cb6bbfeea2c9e84cf7df5cfc8b27e44`
  (144/144 CTest from the old tree, no candidate-head binding).
- **Unsupported PASS:** `host_build_tests` is declared `PASS`, but the handler
  cannot substantiate it: "host_build_ctest.json is the stale p85 file (sha256
  ad582f0d...) with no candidate head binding" -> `UNSUPPORTED_PASS`.
- **Stale verdict:** verdict tree head `df88f5dd0d5d` (p85 candidate) is not
  fresh vs `44401792` (926 changed paths, 60 disallowed non-evidence paths) or
  `6d4211a6` (944 changed, 60 disallowed). Both audits return 5 errors / exit 1:
  (1) unsupported host_build_tests PASS, (2) stale verdict, (3) verdict relies
  on unsupported PASS, (4) stale components/manifest byte-identical to p85,
  (5) stale host_build_ctest.json.
- All 12 non-`host_build_tests` component claims are backed by their handler:
  PASS supported for `device_evaluator_machinery`, `signoff_truth`,
  `release_pipeline`, `p29_device_markers`, `p31_hardware_attempt`,
  `p34_performance`; NON-PASS supported for `release_artifacts`,
  `parity_original`, `no_placeholder` (FAIL), `p28_runtime`, `p30_release`,
  `docs_claims`; derived `evidence_integrity` PASS (bundle ok).
- Live reruns on `44401792` / `6d4211a6`:
  - strict placeholder scan: FAIL, **81 findings / 45 blockers / 36 warnings**
    (273 files, 10/10 rules) on baseline; **80 findings / 44 blockers /
    36 warnings** (279 files, 9/10 rules) on `6d4211a6`.
  - truth gate: exit 3 `pending`, 12 PENDING gates / 0 verified PASS, 0 truth
    errors, `release_ready=false` / `release_signed_off=false`.
  - device selftest: 116/116 passed, exit 0.
  - p30 reference verify: ok, exit 0.
  - p34 compare: exit 0, output sha256
    `c36220d8b9ad1cc83a50f2985a7ea60ef480033aeb5aec5ae0f69e7e0a8d359e`.

### 3. p90 slice (video/UI) on `origin/agent-12/p90` @ `15c9459a`

- 105 changed paths vs `44401792`; substantive implementation is present and
  not stub-sized: `src/video/mp4_demuxer.cpp` 39,575 B (parses `ftyp`, `moov`,
  `stts`, `stss`, `avc1`, `avcC`), `src/video/ps4_openh264_hook.cpp` 19,654 B
  (OpenH264 `codec_api.h`, `WelsCreateDecoder`, `WelsDestroyDecoder`,
  `DecodeFrameNoDelay`), `docs/ps4/video_backend_v2.md`, OpenH264 build scripts
  (`scripts/ps4/ci/build_openh264.py`, `build-openh264.sh`), plus video/UI tests.
- `src/ui/bitmap_fallback_font.{cpp,h}` and `test_bitmap_font.cpp` are deleted;
  device markers are canonical `video: RESULT PASS` / `ui_2d: RESULT PASS` and
  legacy `video-smoke: RESULT` / `ui2d: RESULT` emitters are absent.
- **Defects remaining (P90_PARTIAL, not complete):**
  1. `reports/tasks/p90.md` is missing (only `reports/helpers/p90-agent-32.md`,
     `p90-agent-42.md`, `p90-agent-53.md` exist on the branch).
  2. 1 p90-scope strict finding remains: `W5-UI-5X7-FALLBACK`
     `src/ui/runtime/ui_screen_runtime.h:59` — stale comment "TextRenderer use
     its deterministic embedded 5x7 bitmap fallback." (implementation was
     removed, comment was not).
  3. The branch's strict scan exits 1: **21 blockers / 21 findings / 0 warnings**
     in 273 files — 17 `W5-UI-PLACEHOLDER-BLOCKS`, 2 `W5-PS4-BLACKFRAME-SHELL`,
     1 `W5-PS4-GNM-WIRED`, 1 `W5-UI-5X7-FALLBACK` (non-p90 rules belong to
     other slices/UI owner).
- Merge simulation: clean vs `44401792` (0 conflicts, 105 incoming paths, 0
  evidence); vs current candidate `6d4211a6` conflicts in
  `tests/ps4_app/CMakeLists.txt` only (105 incoming, 0 evidence).

### 4. p94 slice (docs/claims) on `origin/agent-35/p94` @ `b4b9ec56`

- Deliverables present: `reports/tasks/p94.md` (24,193 B, all five report
  sections, 0 unchecked boxes), `analysis/release_gate/p94_p85_blocker_audit.json`
  (summary `PASS_15_OF_15_OPEN_BLOCKED_AT_P85`: 15/15 blockers open, 0 closed,
  36/36 evidence files, 1,080,011 B, 44/44 required checks passed, 4/4 anchors),
  `analysis/release_gate/p94_doc_audit_agent8.json` (older-tree audit recording
  `WAVE5_NOT_ON_TREE`/`OPEN_GAPS_ON_MAIN`/`HARDWARE_PENDING` blockers),
  `analysis/release_gate/p94_p85_snapshot/` and frozen p85 evidence.
- Sign-off table parses: 0 PASS / 12 PENDING / 0 FAIL, hardware record pending.
  Claim scan: 0 affirmative `RELEASE_READY` claims, 0 unsupported 12/12 PASS
  claims; `15/15` `OPEN_BLOCKED` markers present across docs.
- **Defect remaining — 2 stale doc citations of a nonexistent file:**
  - `docs/project_status.md:449` cites
    `analysis/release_gate/final/host_build_tests.json`;
  - `docs/RELEASE_NOTES.md:311` cites `host_build_tests.json` /
    `host_ctest_final.txt`;
  Actual bundle file is `host_build_ctest.json`; these are the residual items
  agent-47/agent-21 flagged. With `--live` off/on the integration auditor
  classifies the p94 branch as `FALSE_CLAIMS` (exit 1) for this reason.
- Merge simulation vs candidate `6d4211a6`: **11 conflicting files**
  (`README.md`, `docs/RELEASE_GAPS.md`, `docs/RELEASE_NOTES.md`,
  `docs/project_status.md`, `docs/ps4/packaging.md`,
  `docs/ps4/real_port_plan.md`, `docs/ps4/release_signoff.md`,
  `docs/ps4/runtime_constraints.md`, `tools/ci/test_audit_repo.py`,
  `tools/ps4/release_gate/audit_p85_blockers_agent25.py`,
  `tools/ps4/release_gate/test_audit_p85_blockers_agent25.py`), 78 incoming
  paths of which **38 are under `analysis/release_gate/final/`** (frozen p85
  bytes). Merging p94 after an evidence refresh would overwrite the refreshed
  bundle/verdict with stale p85 bytes — merge docs before refresh, or restore
  the refreshed bundle after merging. p94 also conflicts in the same 11 files
  against the p90 branch.

### 5. Current candidate `6d4211a6` integration summary

- `p90 = P90_MISSING` (6 required artifacts missing; `bitmap_fallback_font.*`
  present; p90-scope strict findings 35 = `W5-RENDER-STUB-PROTOTYPES` 6,
  `W5-UI-5X7-FALLBACK` 24, `W5-VIDEO-DECODE-STUB-FALLBACK` 4,
  `W5-VIDEO-FFMPEG-DEFAULT-OFF` 1).
- `p94 = P94_PARTIAL` (p94 report, doc audit JSON and snapshot not on candidate;
  current docs have 0 stale citations only because p94 docs are not merged).
- Merge simulation on `6d4211a6`: p90 conflict in
  `tests/ps4_app/CMakeLists.txt`; p94 11 conflicts + 38 incoming final-evidence
  paths. Verdict `INTEGRATION_PENDING` (exit 0, no false claims on candidate)
  with those hazards recorded.
- On baseline `44401792`: same p90/p94 pending verdict, p90 merges cleanly
  (0 conflicts), p94 11 conflicts + 38 incoming evidence paths.

### 6. Tool validation / negative controls

Both tools are stdlib-only, deterministic and fail-closed; selftests and unit
tests include real negative controls (see Verification): tampered bundle byte,
unlisted extra evidence file, forged `RELEASE_READY`, PASS with placeholder
verified-ref, stale p85 `host_build_ctest` rejection, forged
`release_ready: true` doc claim, fake `12/12 PASS` doc claim, conditional
`RELEASE_READY` wording allowed, stale citation detection, bitmap fallback
presence invalidating p90, merge-tree conflict/path parsing and incoming
evidence path detection.

### 7. Limits

- Final candidate SHA and agent-4 refreshed bundle were unavailable, so the
  final gate was **not** rerun by agent-53 and no final signoff is claimed.
- p93 v2.1 PKG/ELF evidence is not published; `release_artifacts`/`p30_release`
  remain legitimately BLOCKED.
- All checks are host-side/static/audit runs; no PS4 hardware was exercised
  (12/12 console gates remain PENDING).

## Changes

Added (all additive on branch `agent-53/help-p95`; no shared tools, docs,
`bin/**`, `.agent/**`, `board/tasks.json`, `TASK.md` or other agents' reports
modified):

- `tools/ps4/release_gate/audit_p95_refresh_agent53.py` — independent semantic
  evidence-consistency/freshness auditor (`--root`, `--evidence-dir`,
  `--verdict`, `--live`, `--json-out`, `--quiet`, `--selftest`; exit 0
  consistent, 1 inconsistent, 2 harness error).
- `tools/ps4/release_gate/audit_p90_p94_integration_agent53.py` — p90/p94
  integration auditor (`--root`, `--p90-ref`, `--p94-ref`, `--live`,
  `--require-integrated`, `--json-out`, `--quiet`, `--selftest`; exit 0
  clean/pending, 1 false claims or required incomplete, 5 harness error).
- `tests/ps4/test_audit_p95_agent53.py` — 9 stdlib unittest cases covering both
  tools.
- `analysis/release_gate/agent53/` evidence:
  - `baseline_44401792_semantic_audit.json`
  - `candidate_6d4211a6_semantic_audit.json`
  - `baseline_44401792_integration_audit.json`
  - `candidate_6d4211a6_integration_audit.json`
  - `p90_branch_15c9459a_integration_audit.json`
  - `p94_branch_b4b9ec56_integration_audit.json`
- `reports/helpers/p95-agent-53.md` (this report).

## Verification

Commands run from `C:\dgps4-a53` (Python 3.12.10 on Windows):

- `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --selftest`
  -> `SELFTEST 7/7 checks passed`, exit 0.
- `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --selftest`
  -> `SELFTEST 12/12 checks passed`, exit 0.
- `cd repo; python -m unittest tests.ps4.test_audit_p95_agent53`
  -> `Ran 9 tests ... OK`.
- `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --root C:\dgps4-wt-a53\base --live --timeout 180 --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\baseline_44401792_semantic_audit.json`
  -> exit 1 (`INCONSISTENT`, 5 errors; bundle 36/36 ok; declared `BLOCKED`/2/false
  matches re-derived; live strict 81 findings/45 blockers/36 warnings, truth
  gate exit 3 pending, device selftest 116/116, p30 ok, p34 compare exit 0).
- `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --root C:\dgps4-wt-a53\p95cur --live --timeout 180 --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\candidate_6d4211a6_semantic_audit.json`
  -> exit 1 (`INCONSISTENT`, 5 errors; stale p85 bundle; live strict 80
  findings/44 blockers/36 warnings; truth gate exit 3 pending; device selftest
  116/116; p30 ok; p34 compare exit 0).
- `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --root C:\dgps4-wt-a53\base --p90-ref origin/agent-12/p90 --p94-ref origin/agent-35/p94 --live --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\baseline_44401792_integration_audit.json`
  -> exit 0 (`INTEGRATION_PENDING`; p90 MISSING, p94 PARTIAL; 0 false claims;
  p90 merge clean; p94 11 conflicts + 38 incoming evidence paths).
- `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --root C:\dgps4-wt-a53\p95cur --p90-ref origin/agent-12/p90 --p94-ref origin/agent-35/p94 --live --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\candidate_6d4211a6_integration_audit.json`
  -> exit 0 (`INTEGRATION_PENDING`; p90 MISSING, p94 PARTIAL; p90 conflict
  `tests/ps4_app/CMakeLists.txt`; p94 11 conflicts + 38 incoming evidence paths).
- `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --root C:\dgps4-wt-a53\p90 --p90-ref origin/agent-12/p90 --p94-ref origin/agent-35/p94 --live --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\p90_branch_15c9459a_integration_audit.json`
  -> exit 0; `P90_PARTIAL` (missing `reports/tasks/p90.md`; 1 p90-scope finding
  `W5-UI-5X7-FALLBACK` at `src/ui/runtime/ui_screen_runtime.h:59`; global strict
  21 findings/21 blockers/0 warnings).
- `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --root C:\dgps4-wt-a53\p94 --p90-ref origin/agent-12/p90 --p94-ref origin/agent-35/p94 --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\p94_branch_b4b9ec56_integration_audit.json`
  -> exit 1 (`FALSE_CLAIMS`; 2 stale citations at `docs/project_status.md:449`
  and `docs/RELEASE_NOTES.md:311`; p94 deliverables all present but verdict
  `P94_PARTIAL`; 11-file conflict set vs p90).
- `git -C repo ls-remote origin refs/heads/agent-2/p95 refs/heads/agent-4/help-p95 refs/heads/agent-12/p90 refs/heads/agent-35/p94`
  confirmed heads listed in Findings §1.

## Handoff / Next steps

1. **p95 owner (agent-2) / integrators**: merge p94 docs **before** refreshing
   the evidence bundle (or strip/restore `analysis/release_gate/final/*` after
   merging p94), fix the 2 stale `host_build_tests.json` citations, merge p90
   (resolve `tests/ps4_app/CMakeLists.txt`), add `reports/tasks/p90.md` and
   remove the stale 5x7 comment at `src/ui/runtime/ui_screen_runtime.h:59`.
2. **agent-4**: publish the refresh generator/bundle; regenerate all 13
   components' evidence with candidate-head binding (especially
   `host_build_ctest.json`) after the final slice merge and p93 v2.1 artifact
   evidence is available.
3. **Final rerun command** (once final candidate worktree `<WT>` is published):
   - `python repo\tools\ps4\release_gate\audit_p95_refresh_agent53.py --root <WT> --live --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\final_<head8>_semantic_audit.json`
     must exit **0** (no unsupported PASS, fresh verdict, bundle truthful) and
     `release_gate.py` itself must exit **0** before any `RELEASE_READY` claim.
   - `python repo\tools\ps4\release_gate\audit_p90_p94_integration_agent53.py --root <WT> --live --require-integrated --json-out C:\dgps4-a53\repo\analysis\release_gate\agent53\final_<head8>_integration_audit.json`
     should exit **0** with status `INTEGRATED_COMPLETE`; until then the truthful
     state is `INTEGRATION_PENDING`/`BLOCKED`.
4. No release signoff is supported by the current published candidate:
   `release_gate` must stay `BLOCKED`/exit 2 until the refreshed bundle,
   p90/p94/p16/p92/p93 and the 12 console gates are genuinely satisfied.
