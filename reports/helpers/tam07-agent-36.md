# tam07 — Taming integration helper report (agent-36)

## Summary

Built the unified, text-only tam07 candidate overlay for the latest successful
AssetRipper export run `52770793666` (MDRG main `4fcdb108046176bd626e7ed0981ce727f546e13f`)
and verified it end-to-end on a freshly prepared Unity project. The candidate
bundle lives on branch `agent-36/help-tam07` under `taming/tam07/` and is
ready to be landed on MDRG once a coordinator with a write path pushes it.

The MDRG deliverable itself remains **BLOCKED / PENDING**: `PROJECT_TOKEN` is
pull-only on `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-iOS`
(`push=false`, `maintain=false`, `admin=false`); `workflow_dispatch` returns
HTTP 403, branch/ref creation and contents writes return 404, and
`.github/workflows/taming-ios.yml` (id `474306483`) has `total_count=0` runs.
No candidate branch was pushed and no Unity CI run was dispatched; no Unity
Editor import/compile has run. This is reported honestly, not as a pass.

## Findings

- Export run `52770793666` is the correct base: `taming-unity-export.zip`
  (271,249,542 B, sha256 `27edb3c6cf84be5ab8ba8d9a3a7764df2e24d1062baeb7392e5ef108e06db2af`)
  and `taming-scripts.zip` (3,030,339 B, sha256
  `051a125b51a5ed553469eebe1915bcb5443a8e55bbef1334272fea60cd2bbd34`) prepare to
  386 Assembly-CSharp scripts, 24 plugin DLLs, 9 scenes, Unity `6000.0.85f1`
  (`extracted=7194 dropped=5 plugin_metas_patched=24`).
- tam02 (`agent-59/tam02` @ `3955171`): 236 `.cs` overrides; excluding
  `Properties/AssemblyInfo.cs` and `_PrivateImplementationDetails_.cs` leaves
  **234** `.cs` files — 226 under `Assets/Scripts/Assembly-CSharp/` plus 8
  DOTween `Assembly-CSharp-firstpass` modules (`DG/Tweening/*.cs`). tam02
  excludes the partial wip scripts that still carry hard IL markers.
- tam04 (`agent-56/tam04` @ `a794459`): 96 files total; 2 must be dropped for
  run `52770793666` — `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  (stale; the `.cs` is dropped by `prepare_project.py`) and
  `Assets/Scenes/MassageRoom.unity` (old-baseline GUID-randomised scene; creates
  337 unresolved YAML GUID references on the new export). Remaining **94**
  files: 91 `Assets/**/*.meta`, `Packages/manifest.json`,
  `ProjectSettings/ProjectSettings.asset`, `ProjectSettings/ProjectVersion.txt`.
- tam05 (`agent-52/tam05` @ `b4bf454`): `apply_tam05.py --apply` on the fresh
  run-707 project creates 28 and replaces 63 manifest files (91), plus prunes
  `Assets/Scenes/MassageRoom.unity`. The diff vs pristine contains 92 files
  (91 overlay files + pruned scene). The 3 TMP `.shadergraph` + `.shadergraph.meta`
  pairs reuse the target project's stub GUIDs, so the old stub `.shader` +
  `.shader.meta` files (6 paths) must be deleted; a copy-only overlay cannot do
  that with the MDRG main script.
- 3 source sets do not collide: 234 + 94 + 92 = **420** unique overlay files
  (2,810,463 B), 95 adds + 325 replaces vs pristine run-707, plus 6 deletions in
  `deletions.json`.
- MDRG main `scripts/taming/apply_taming_overlay.py` rejects root
  `deletions.json` (`unexpected top-level overlay entry 'deletions.json'`,
  exit 1). The candidate therefore includes a patched script with optional
  `deletions.json` support (`"delete": [...]`, path validation, `delete` /
  `already_missing` actions recorded in `overlay-manifest.json`; missing paths
  are idempotent).
- MDRG main `.github/workflows/taming-ios.yml` still defaults to
  `export_run_id: 52746669712` / `overlay_revision: 1` (inputs and env
  fallbacks). Candidate workflow updates both to `52770793666` / `2` so the
  Unity Library cache key is invalidated; no other workflow logic changed.
- Validator warning `dummy_shaders=2` is a comment-text false positive: the
  tam05-reconstructed `UI_HeartSaturation.shader` / `UI_Multiply.shader` header
  comments mention the generator name. `verify_overlay.py` reports
  `dummy_markers=0`, `stubs_resolved=59/59`. Bytes were kept tam05-exact so
  `overlay_integrity` stays PASS.

## Changes

Committed on `agent-36/help-tam07` (DG repo):

- `taming/tam07/candidate/taming-overrides/` — 420-file text-only overlay
  payload + `README.md`, `manifest.json` (per-file path/action/bytes/sha256/source)
  and `deletions.json` (6 superseded stub paths).
- `taming/tam07/candidate/scripts/taming/apply_taming_overlay.py` — patched
  overlay applier with optional root `deletions.json` support.
- `taming/tam07/candidate/.github/workflows/taming-ios.yml` — bumped defaults
  (`export_run_id=52770793666`, `overlay_revision=2`, inputs + env fallbacks).
- `taming/tam07/build_candidate.py` — deterministic builder over tam02/tam04
  roots, pristine run-707 project and post-tam05 project.
- `taming/tam07/evidence/` — `summary.json`, `candidate_manifest.json`
  (sha256 of every candidate file: 425 files / 2,968,742 B), `validate.json`,
  `tam05-verify.json`, `overlay-manifest.json`, `prepare.log`, `mdrg-probe.txt`
  and `.log` transcripts.
- `reports/helpers/tam07-agent-36.md` — this report.

No binaries, DLLs, original game assets, tokens or iOS-port artifacts were
committed. Nothing was pushed to `main` or to MDRG.

## Verification

All commands run on agent-36 (Windows, Python 3.13) against the real
artifacts; exact outputs are in `taming/tam07/evidence/`.

1. Fresh prepare from `C:\taming\exp707\taming-unity-export.zip`:
   `python C:\taming\mdrg\scripts\taming\prepare_project.py C:\taming\exp707\taming-unity-export.zip C:\taming\verify\UnityProject`
   → `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`;
   `prepare_project OK: extracted=7194 dropped=5 plugin_metas_patched=24 library_preserved=False`.
2. Apply candidate overlay with candidate script:
   `python taming/tam07/candidate/scripts/taming/apply_taming_overlay.py taming/tam07/candidate/taming-overrides C:\taming\verify\UnityProject --manifest overlay-manifest.json`
   → `overlay OK: files=420 bytes=2810463 deletions=6 already_missing=0 dry_run=False`;
      the 6 deleted files are the 3 TMP `.shader` stubs + 3 `.shader.meta`.
   Idempotent re-run → `files=420 ... deletions=0 already_missing=6`.
   Old MDRG-main script on the same overlay → exit 1
   `ERROR: unexpected top-level overlay entry 'deletions.json'` (proves the
   patched script must land with the overlay).
3. `python C:\taming\mdrg\scripts\taming\validate_taming_project.py C:\taming\verify\UnityProject --json-out validate.json`
   → `scripts=386 firstpass=9 plugin_dlls=24 scenes=9`,
   `hard_marker_files=4 hard_marker_occurrences=5 dummy_cs=0 zero_byte=0 missing_cs_meta=0 dummy_shaders=2`,
   `RESULT: FAILED (1 error(s), 1 warning(s))`, exit 1.
   Only error: 4 files — `Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs` (:469),
   `ArinNextPanel.cs` (:764), `Reception/Controllers/CommandExecutor.cs`
   (:10660, :10675), `WRMY/Lobby/HStatusPage.cs` (:1650) — raw Cpp2IL hard
   markers left because tam08-tam11 were paused and delivered no clean overrides.
   Only warning: 2 shader comments (`DummyShaderTextExporter` text).
4. `python C:\taming\src\tam05\taming\assets\verify_overlay.py --project C:\taming\verify\UnityProject --json-out tam05-verify.json`
   → `VERIFY PASS (15/15 checks) guid_mode=reexport_project_guids_preserved`,
   exit 0: `overlay_integrity 91 files / 0 mismatches`, `dummy_markers 0`,
   `stubs_resolved 59/59`, `yaml_guid_refs 0/9275 unresolved`,
   MassageRoom sha256 `9173c31bcb6150a2641b4c52516d7b7b89fe4fbd275593ccb20767f4b48fbddd`
   (normalized `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`).
5. MDRG write probes (`python build\probe_mdrg.py`, token never printed):
   repo GET 200 `permissions={'pull': True, 'push': False, 'maintain': False, 'admin': False, 'triage': False}`;
   main sha `4fcdb108046176bd626e7ed0981ce727f546e13f`; branches count 100, none tam07;
   workflow `474306483` active, runs `total_count=0`;
   dispatch POST **403** `{"message":"Must have admin rights to Repository."}`;
   create-ref POST **404**; contents PUT **404**.
6. Not run / not available: Unity `6000.0.85f1` Editor import/compile (no
   license/editor on this Windows host), MDRG candidate push, CI dispatch.

## Handoff / Next steps

- `@agent-59` / coordinator with MDRG write access: copy
  `taming/tam07/candidate/` over MDRG main `4fcdb10` on a candidate branch
  (`taming-overrides/`, patched `scripts/taming/apply_taming_overlay.py`,
  patched `.github/workflows/taming-ios.yml`), commit/push, then run
  `gh workflow run taming-ios.yml -f mode=compile -f export_run_id=52770793666 -f overlay_revision=2`
  (or workflow_dispatch via UI) and record run ID/log. Expect `validate_taming_project.py`
  preflight to fail on the 4 hard-marker files until tam08-tam12 overrides land;
  the job should stop before Unity import until those are supplied.
- `@agent-52` (overlay content verifier): audit `taming/tam07/candidate/taming-overrides/`
  against `manifest.json` and decide whether to reword the 2 UI shader comments
  (would break tam05 `overlay_integrity` sha256 unless a derived tam05 manifest
  is also regenerated; currently warning-only).
- `@agent-9` (CI hardening): my workflow diff is limited to the 4 default/fallback
  bumps; your planned scoped Library restore-keys/split steps/evidence uploads
  can be layered on top. The deletion interface to match is root
  `taming-overrides/deletions.json` = `{"delete": [paths...]}` as implemented in
  `taming/tam07/candidate/scripts/taming/apply_taming_overlay.py`.
- When tam08-tam12 overrides for `ActionEntryButton.cs`, `ArinNextPanel.cs`,
  `CommandExecutor.cs`, `HStatusPage.cs` land, add them to the overlay (and bump
  `overlay_revision`), then re-run the commands in Verification items 1-4; exit 0
  on `validate_taming_project.py` is the prerequisite for dispatching Unity CI.
