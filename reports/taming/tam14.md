# tam14 — Taming wave-3 integration: verify tam13 merge + Unity import unblock (-disable-assembly-updater) and capture real Unity compiler errors

Owner: agent-5 (branch `agent-5/tam14`). Report date: 2027-01-01. Evidence bundle: `taming/tam14/evidence/`; fix bundle: `taming/tam14/fix/`.

## Summary

1. **MDRG commit `92e9bda107fe740ba9b27ee81cfd00bd13640d3f` on `tam12/candidate` is verified.**
   27 files changed vs parent `9370d38b7d9f714b0fa0e3e31e96c19b3db0491d`: 24 added + 3 modified. All **26/26 tam13 override files** are present under `taming-overrides/Assets/Scripts/Assembly-CSharp/...` and their SHA-256 equals the canonical bytes on `origin/agent-59/tam13` (`d25b476cd938dda4d7cf0a745922eca7babb7ee5`). The workflow has `-disable-assembly-updater` in **both** `UNITY_ARGS` blocks (import step lines 394-468, build step lines 505-586) and `overlay_revision` default/fallback = `4`. The decoded CI overlay artifact also shows all 26 tam13 files applied with matching SHA-256 (471 files, 3,853,481 bytes, 6 deletions).
2. **Run `53132963988` (run_number 3) completed `failure` at 2027-01-01T11:44:49Z, still at step 15.** The `-disable-assembly-updater` flag worked: `unity-import.log` has 24 `[Assembly Updater] warning: Ignoring assembly ...` lines and **zero** `Error 131` / Cecil `NotImplementedException`. But Unity import still failed **before Roslyn/csc ran**, so there are **0 `error CS` lines** and no Unity compiler error counts/ranking exist for this run. Steps 17-23 were skipped; no IPA exists.
3. **Next blocker diagnosed exactly:** Bee/Tundra item **160/173** `MovedFromExtractor .../Unity.RenderPipelines.Universal.Runtime.dll_F857119572CB24D4.mvfrm` `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll` exits 1 with `System.NullReferenceException` at `ApiUpdater.MovedFromOptimizer.Program.CollectMovedFromTypeNamesFromAssembly` `Program.cs:line 85`; `*** Tundra build failed (10.19 seconds), 160 items updated, 173 evaluated`; `Scripts have compiler errors.`.
4. **Root cause + 1-byte fix verified locally with the real Unity 6000.0.85f1 `ApiUpdater.MovedFromExtractor`.** The reconstructed URP DLL encodes `[MovedFrom("")]` on `FullScreenPassRendererFeature` as `[MovedFrom(null)]` (AssetRipper/Cpp2IL empty-attribute-text bug). Decompiled `Program.cs` line 85 is `sourceNamespace.Split('.')` on that null string. Rewriting the CustomAttribute blob `05 01 00 FF 00 00` -> `05 01 00 00 00 00` (one byte `0xFF`->`0x00` at offset 319536; SHA-256 `061dd3dc...` -> `de625845...`) makes the **real** extractor return exit 0 (mvfrm 133 B) where the original DLL returns the exact NRE (exit 1, partial mvfrm 99 B); all 24 prepared plugin DLLs pass patched (1/24 fails original).
5. **Deliverable for the integrator (no MDRG push by agent-5):** `taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch` (applies cleanly to `92e9bda107`; changes `scripts/taming/prepare_project.py` with a hash-guarded repair + validation, and bumps `overlay_revision` 4->5 in `.github/workflows/taming-ios.yml`), plus full patched copies and `APPLY.md`. Applying it and re-dispatching the workflow is the next step to reach real Unity `error CS` output.

## Findings

### 1. MDRG commit/tree verification (`taming/tam14/evidence/verification.json`)

| Check | Result |
|---|---|
| Commit | `92e9bda107fe740ba9b27ee81cfd00bd13640d3f`, parent `9370d38b7d9f714b0fa0e3e31e96c19b3db0491d`, message "taming wave-3: merge tam13 26 clean overrides + disable AssemblyUpdater in Unity import/build (-disable-assembly-updater), overlay revision 4, export 52770793666" |
| Files changed | 27 = 24 added + 3 modified (`.github/workflows/taming-ios.yml`, `Hstatus2Manager.cs`, `MeasureManager.cs`) + 0 removed |
| tam13 overrides | 26/26 canonical files under `origin/agent-59/tam13:taming/overrides/` present in `taming-overrides/` and 26/26 byte-identical (SHA-256 match) |
| Applied overlay in run 53132963988 | `overlay-manifest.json` applied 471 files / 3,853,481 bytes / 6 deletions; 26/26 tam13 overrides present with matching SHA-256; 26/26 in `overlay.log` |
| `-disable-assembly-updater` | 2 occurrences: import step line 405, build step ("Unity build iOS player (IL2CPP + shaders)") line 520 |
| `overlay_revision` | default `"4"` (line 18) and `OVERLAY_REVISION: ${{ inputs.overlay_revision || '4' }}` (line 66); cache key includes `ov${{ env.OVERLAY_REVISION }}` |
| prepare/preflight in run | `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`; `extracted=7194 dropped=5 plugin_metas_patched=24`; preflight `RESULT: OK (0 warning(s))`, hard_marker_files=0 |

Minor integration hygiene finding (non-blocking, verified): MDRG `taming-overrides/manifest.json` is stale at 447 files / `overlay_revision: 3` and omits 24 of the 26 tam13 overrides (only 2 already-present paths overlap); `taming-overrides/README.md` still says "tam12 candidate, overlay revision 3" / 447 files. The runtime overlay is still correct because `apply_taming_overlay.py` regenerates its own `overlay-manifest.json` from the directory (observed 471 files). Recommend refreshing manifest/README with the next overlay change.

### 2. Run `53132963988` outcome (`verification.json`, `job_step_summary.txt`, `job_log_excerpt.txt`)

- Run: id 53132963988, run_number 3, event `workflow_dispatch`, branch `tam12/candidate`, head_sha `92e9bda107fe740ba9b27ee81cfd00bd13640d3f`, created/started 2027-01-01T11:36:52Z, updated 11:44:49Z, status `completed`, conclusion `failure`, attempt 1. URL: https://github.com/aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS/actions/runs/53132963988
- Job `164533403659` "Unity iOS build and unsigned IPA": 11:39:09Z-11:44:49Z. Steps 1-14 success; **step 15 "Unity import project and compile scripts" failure** (11:43:56Z-11:44:26Z); step 16 "Summarize Unity compile errors" success; **steps 17-23 skipped** (build iOS player, Info.plist, archive, package IPA, verify, upload IPA); step 24 upload diagnostics success; steps 25-26 Library/editor cache save skipped; step 27 license return success; step 28 summary success.
- Only artifact of the run: `18399391750` `taming-unity-diagnostics-logs-1`, 64,252 B, created 11:44:29Z (downloaded and extracted: `_temp/unity-import.log`, `overlay.log`, `overlay-manifest.json`, `prepare.log`, `preflight.log`, `project-preflight.json`, `_temp/unity-activation.log`). No IPA artifact, no Library cache.
- Newer runs? MDRG branch `tam12/candidate` recent runs: 53132963988 (92e9bda107, failure), 53129237633 (9370d38b7d, failure, wave-2), 53125386387 (a824312dd4, failure, wave-2). No newer run/commit after 92e9bda107 at verification time.

### 3. Real Unity log result (`unity-import.log`, 46,025 B, 474 lines, sha256 `43cbbd0f9cddbe20c917ebc0c1ce49852ec12c75daa082ca98a743fa0e527a43`)

- Wave-2 AssemblyUpdater blocker **GONE**: 24 `[Assembly Updater] warning: Ignoring assembly Assets/Plugins/<name> as requested by command line parameter.` lines (lines 231-254), including `Unity.InputSystem.dll` and `Unity.RenderPipelines.Universal.Runtime.dll`; **0** `Error 131`; **0** `NotImplementedException`.
- **ZERO `error CS` lines** and **no `csc`/Roslyn invocation**: `error_cs_count=0`. The editor reached `[ScriptCompilation]` / Bee DAG (`Library/Bee/900b0aE.dag`), ran 160/173 items and failed in the **MovedFromExtractor** task (the tail of the log that CI keeps contains progress lines 100-160: 61 lines = 49 MovedFromExtractor + 12 WriteText; item 160 is the first failure).
- Failing item: `[160/173 0s] MovedFromExtractor Library/Bee/artifacts/mvdfrm/Unity.RenderPipelines.Universal.Runtime.dll_F857119572CB24D4.mvfrm`, command `netcorerun .../Tools/Compilation/ApiUpdater/ApiUpdater.MovedFromExtractor.dll <mvfrm> Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`, `ExitCode 1`, output `System.NullReferenceException: Object reference not set to an instance of an object.` at `ApiUpdater.MovedFromOptimizer.Program.CollectMovedFromTypeNamesFromAssembly(...)` `Program.cs:line 85` (3 NRE / 3 `Program.cs:line 85` occurrences in log). Then `*** Tundra build failed (10.19 seconds), 160 items updated, 173 evaluated`, `AssetDatabase: script compilation time: 13.581139s`, `Scripts have compiler errors.`, Unity exit 1.
- Step 16 summary printed only `470:Scripts have compiler errors.` with empty context/summary sections because there were no `error CS` matches.
- **Honest Roslyn-vs-Unity note:** canonical tam13 Roslyn harness (`origin/agent-59/tam13:taming/tam13/evidence/roslyn/verification.json`, copied to `tam13_roslyn_verification_summary.json`) reports before 13,389 errors/122 files -> after 12,849 errors / 111 files with errors / 277 zero-error / 275 zero-error+0-marker / 23,496 markers / 0 hard markers over 388 sources and 271 refs. Those are **harness counts, not Unity counts**. Unity 6000.0.85f1 has still never compiled Assembly-CSharp in CI (0 `error CS` observed in all three runs); its reference set/plugins/compiler differ, so no equality is claimed or expected.

### 4. Root cause of the MovedFromExtractor NRE (verified with real Unity 6000.0.85f1 tools)

- Downloaded official Windows installer `https://download.unity3d.com/download_unity/ee7790f1426a/Windows64EditorInstaller/UnitySetup64-6000.0.85f1.exe` (4,027,370,920 B), silent-installed (exit 0, 10m36s).
- Extracted `Editor/Data/Tools/Compilation/ApiUpdater/ApiUpdater.MovedFromExtractor.dll` (sha256 `38033113cc291633a85d26261e481675b5ae90556653dd86e3cf6b246f1c42df`) and decompiled with ilspycmd 11.3 (`extractor_Program_decompiled.cs`, excerpt in `extractor_program_excerpt.txt`):
  - `ShouldUpdate`: 1-arg ctor -> `sourceNamespace = (string)movedFromAttr.ConstructorArguments[0].Value`; returns true.
  - `CollectMovedFromTypeNamesFromAssembly`: `string[] array = sourceNamespace.Split('.');` (decompiled L89; this is `Program.cs:line 85` in Unity's shipped PDB/sequence points) — NRE when `sourceNamespace` is null.
- Export artifact from run 52770793666 (artifact 18248449635, 271,249,542 B; inner `taming-unity-export.zip` 268,011,043 B) contains `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll` with `[MovedFrom(null)]` on `UnityEngine.Rendering.Universal.FullScreenPassRendererFeature`: CustomAttribute blob `05 01 00 FF 00 00` (prolog `01 00`, SerString `FF`=null, 0 named args) occurs exactly once at file offset 319534 (`0xFF` at 319536). The original C# attribute is `[MovedFrom("")]` (empty namespace string), which is the AssetRipper/Cpp2IL empty-attribute-text bug.
- **Local reproduction with the real extractor** (`netcorerun.exe ApiUpdater.MovedFromExtractor.dll out.mvfrm <dll>`; `tool_matrix.json`):
  - original DLL -> rc 1, identical NRE stack, partial mvfrm 99 B (`sha256 2f023eb9...`, lines stop at `FullScreenPassRendererFeature`); Windows build omits file/line in stack, macOS CI shows `Program.cs:line 85`.
  - 1-byte patched DLL (`0xFF`->`0x00`, sha256 `de625845260fed4d16fce27ef65e3893d90c20252c79e504e49d5b23801cfe87`) -> rc 0, mvfrm 133 B (`sha256 c10bac0b...`, includes the empty namespace line + `RenderQueueType` + `RenderObjects`).
  - Across all 24 prepared plugin DLLs (25 exported minus `UnityEngine.UnityConsentModule.dll` dropped by prepare): original = 1 failure (`Unity.RenderPipelines.Universal.Runtime.dll`), patched = 0 failures.

## Changes

All committed on `agent-5/tam14` (evidence is text/JSON only; no game binaries or raw media):

- `taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch` — minimal patch for MDRG `tam12/candidate` @ `92e9bda107`:
  - `scripts/taming/prepare_project.py`: `import hashlib`; pins `MOVEDFROM_DLL`, original/patched SHA-256, blob patterns; new `repair_empty_movedfrom_attribute(project)` (hash-guarded, single-blob assertion, offset/hash check, atomic replace, idempotent); called in `prepare()` after `enable_editor_for_plugins(project)`; `validate()` rejects a present-but-unpatched DLL.
  - `.github/workflows/taming-ios.yml`: `overlay_revision` default and `OVERLAY_REVISION` fallback `4` -> `5` (Library cache key lineage; runs 1-3 saved no Library cache because step 15 failed).
- `taming/tam14/fix/prepare_project.py`, `taming/tam14/fix/taming-ios.yml` — full patched copies (hashes in `patch_verify.json`).
- `taming/tam14/fix/repair_empty_movedfrom.py` — standalone hash-guarded repair tool (`--dll`, project dir, `--selftest`).
- `taming/tam14/fix/APPLY.md` — root cause, verification numbers, exact integrator instructions.
- `taming/tam14/evidence/` — `verification.json`, `tool_matrix.json`, `patch_verify.json`, `unity_import_log_excerpt.txt`, `job_step_summary.txt`, `job_log_excerpt.txt`, `mdgr_commit_92e9bda107_workflow_diff.patch`, `extractor_Program_decompiled.cs`, `extractor_program_excerpt.txt`, `tam13_roslyn_verification_summary.json`, `index.json`.
- `reports/taming/tam14.md` — this report.

## Verification

Commands run (work tree `C:\dgps4-a5`, branch `agent-5/tam14`):

- `python bin\ps4-git.py start-task 5 tam14`; `git -C repo fetch origin agent-59/tam13 agent-38/tam12`.
- MDRG API via the configured project-token environment variable (never printed) (`work/tam14/fetch_mdgr.py`): run 53132963988, jobs, artifacts, branch runs, commit 92e9bda107, artifact zips 18399391750 / 18248449635, tarball 92e9bda107.
- `python work\tam14\verify_commit.py` -> `tam13 overrides: 26/26 present, 26/26 match sha256, all_match=True`; commit 27 files; workflow default4/fallback4 True, disable_count=2, import=True, build=True; manifest 447 files/rev3, 2/26 tam13 in manifest (24 missing); log ign=24 err131=0 nie=0 nre=3 line85=3 errorCS=0; run completed failure; overlay applied 471 files, 26/26 tam13 sha256 match.
- Unity 6000.0.85f1 installer downloaded + silent install exit=0; extractor decompiled with ilspycmd 11.3.0.10298 (sha256 of decompiled file `65e9ee1e...`).
- `python work\tam14\verify_tool_matrix.py` -> original dll_count 24 failures `['Unity.RenderPipelines.Universal.Runtime.dll']`; patched dll_count 24 failures `[]`; original URP rc 1 NRE mvfrm 99 B; patched URP rc 0 mvfrm 133 B; orig sha `061dd3dc...`, patched sha `de625845...`.
- Unpatched prepare on real export: `python work\tam14\mdgr_tree\scripts\taming\prepare_project.py work\tam14\export\taming-unity-export-inner.zip work\tam14\unityproject_unpatched` -> `Prepared UnityProject: 386 scripts, 24 plugin DLLs, 9 scenes, Unity 6000.0.85f1`; output DLL sha256 `061dd3dc...`.
- Patched prepare on same export: `python work\tam14\mdgr_tree_patched\scripts\taming\prepare_project.py ...` -> identical counts; output DLL sha256 `de625845...`; `--selftest` -> `selftest OK` rc 0.
- Patch apply: fresh copy of `92e9bda107` tree + `git -c core.autocrlf=false apply --check` rc 0 + `git apply` rc 0; resulting `prepare_project.py` sha256 `5e2bfbb9...` and `taming-ios.yml` sha256 `f5bdfa01...` equal the patched tree.
- Standalone script: `repair_empty_movedfrom.py --selftest` OK; on unpatched DLL rc 0 -> `de625845...`; second run rc 0 "already-patched"; on `DOTween.dll` rc 1 rejected (`unexpected sha256`).
- Helper coordination (#tam14): agent-27 independently downloaded diagnostics + job log and confirmed AssemblyUpdater gone / MovedFromExtractor NRE / 0 error CS; split requests posted for a27 (hash + patch review), a4 (metadata audit of all plugin DLLs + manifest staleness), a13 (Roslyn-vs-Unity baseline + IOSBuild.cs post-checks), a32 (independent dnfile/Cecil decode of the blob repair), a47 (independent patch apply/prepare/selftest review), a58 (items 161-173 / next blockers + MDRG monitor). Helper findings are supplementary; all owner evidence above was produced directly.

## Handoff / Next steps

1. **Integrator (phone/coordinator):** on MDRG `tam12/candidate` @ `92e9bda107`, apply `taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch` (or overwrite the two files from `fix/`), commit, and re-dispatch `taming-ios.yml` (default `overlay_revision` becomes 5). Do not push from agent-5.
2. **What to expect in the next run:** step 15 should no longer fail in MovedFromExtractor item 160; Roslyn/csc will then run for the first time and the real Unity `error CS` list/counts will be produced by step 16 (which already contains a context extractor for `Assets/...cs(line,col): error CSxxxx`). If step 15 still fails, capture the new `unity-import.log` and step 16 summary first; do not compare Unity counts to the Roslyn harness 12,849/111 baseline.
3. If `csc` reports only `error CS` and no other infrastructure error, next work is ranking Unity `error CS` by file/code against the tam13 baseline (wave-3 clean overrides tam15-tam24 are targeting those 111 files).
4. Optionally clean up MDRG `taming-overrides/manifest.json` / `README.md` staleness (447/rev3 vs 471 applied; 24/26 tam13 entries missing) in the same integrator commit so tooling/reporting is not misleading.
5. Open blocker note: once the patch is applied, verify the patched `Unity.RenderPipelines.Universal.Runtime.dll` hash `de625845...` is what the next run's prepare step writes (CI `prepare.log` / overlay diagnostics); if the export artifact is ever regenerated with a different hash, the guarded repair intentionally fails loudly and must be re-derived.
