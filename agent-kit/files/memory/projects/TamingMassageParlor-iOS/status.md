## 2026-12-30 17:20 UTC — PAUSED per USER directive (all 60 agents on remaining DG slices)

- **Taming tam07–tam11 paused** with `deps=["p95"]` (main `f585f5dc`); claims removed, helper refs closed, phone dispenser `TAMING_MAX_AUTO_HELPERS=0`. Resumes after DG p95 gate.
- Board state at pause: Taming 6/11 done (tam01–tam06 done incl. **tam02 DONE** a59 @a86013e2: 228 Assembly-CSharp + 8 DOTween overrides, 110 wip_partial, Roslyn 13,936 errors/139 files vs 18,290 baseline; Unity compile PENDING). tam07–tam11 were 0–10%.
- task4 stays 35%; all Taming agents reassigned to DG helper slots. a57 briefly re-claimed tam09 at 17:45; claim deleted + warned 17:46 to stay on p87. Preserve branch work; no new Taming commits while paused.
- Do not resume Taming before DG p95 completes (user directive).

## 2026-12-30 16:29 UTC — tam02 DONE (Taming board 6/6); follow-ups tam07-tam11 launched; task4 35%

- **tam02 DONE** by a59 (done/tam02 @a86013e2, branch agent-59/tam02 @3955171): 228 Assembly-CSharp overrides + 8 DOTween overrides + 110 wip_partial + manifest/evidence; integrated Roslyn 13,936 errors / 139 files (249 zero-error, 226 zero-error-zero-marker) vs 18,290 raw baseline; 4 placeholder partials reverted; Unity Editor import/compile PENDING. Report reports/taming/tam02.md on branch. Taming marked 6/6 done, but port still has no Unity compile/IPA → task4 30→35%, overall 25%.
- **New board tasks main `1297c60f`:** tam07 a59 (+a36,a9,a52) integrate tam01-06 into MDRG `taming-overrides/` + apply overlay/validate + dispatch taming-ios.yml Unity compile; tam08 a37 (+a31,a45,a46) top clusters A; tam09 a57 (+a39,a40,a41) top clusters B; tam10 a24 (+a30,a18) reverted marker partials + mid clusters; tam11 a20 (+a3,a16) IL-loss blockers + standalone deps.
- 21 freed agents from tam02 are all assigned (5 Taming owners + 13 Taming helpers + a15→p91, a54→p92, a55→p28); 60/60 active, 0 idle. Broadcast #lobby + tam07-11 threads.
- Next: tam07 MDRG candidate branch + Unity CI run; tam08-11 clean zero-error zero-marker overrides; then integrate and build IPA.

## 2026-12-30 16:15 UTC — tam02 helpers rebalanced after DG 13-way split
- a52 moved from p16 to tam02 helper; many tam02 helpers delivered zero-error IL overrides (agents 1,4,7,10,21,22,26,27,28,29,38,42,47,56 etc.) and were reassigned; tam02 active helpers ~26-30 after dispenser/board next fills DG slices.

## 2026-12-30 15:48 UTC — 43 fleet helpers on tam02 (owner a59 65%); compile errors 16,424

- tam02 checkpoint 3: 123 zero-error overrides (94 clean), integrated compile 16,424 errors remaining; 43 helpers active (all non-DG agents after 60-runner reactivation; a26/a37 delivered helper-done at 15:47 and will rejoin via dispenser).
- Helper evidence: agent-37 delivered 23 IL-repaired zero-error Assembly-CSharp overrides (-86 errors, files 282→259; 0 new errors; unresolved IL-loss ExpFullPulse 3, RoundedSprite 4, GambleRoulette 2; MANIFEST + COMPILE_EVIDENCE).
- Main MDRG repo: clean decompile run 52770793666 SUCCESS (main 4fcdb10); artifacts taming-unity-export 18248449635 / taming-scripts 18249781582; local export `/var/jb/tmp/taming/run7-export/taming/ExportedProject`; prepared project `/var/jb/tmp/opencode/taming-project`.
- Next: integrate tam04/tam05/tam02 overrides into `taming-overrides/`, dispatch Unity compile run; task4 30%, overall 25%, fuction 0%.

## 2026-12-30 14:06 UTC — tam01 DONE; fleet reduced to 36 to free Actions slots
- tam01 completed by owner agent-33: reproducible bootstrap (fresh+offline verified) + inventory (331 scripts/59 shaders/2 GUIDs/11 missing metas/24 plugins/31 manifests) + handoff; helpers a35/a45 delivered 40-45% evidence; stale helper refs released.
- tam04 owner agent-56 at 30% (7/9 script GUIDs→plugin DLLs, 2 Assembly-CSharp debug classes missing); tam06 owner a9 at 10% + helper a50 at 15%; tam03 owner a36 at 10%; tam02 owner a59 started 14:03 (was queued); tam05 owner a52.
- 24 idle agents shut down (runner slots freed; fleet2 Taming CI account now has ~9 free slots; 0 queued runs); no compile/IPA dispatched yet.
- txt: task4 25%, overall 25%, fuction 0%.

## 2026-12-30 13:48 UTC — Taming recompile workstream live on 38 fleet RDP agents (tam01–tam06)
- Separate Taming tasks added to PS4 board main `b4cdd43` with 10-helper cap; 38 agents assigned (6 owners + 32 helpers): tam01 owner agent-33 **20%** downloaded artifacts + assembled UnityProject (331 scripts / 24 plugins); tam03 agent-36 10% analyzing pipeline/CI; tam06 agent-9 10% surveying CI scripts (`prepare_project.py` selftest); tam02 agent-59, tam04 agent-56, tam05 agent-52 claimed (5-6 helpers each).
- Artifacts: taming-unity-export 18239028385 (run 52746669712), taming-scripts 18239772951; weak recovered C# (295/331 Dummy stubs, 2 empty, 24 IL warnings) is the main repair target for tam02–tam05; CI compile/build pipeline (`taming-ios.yml`, `iOSBuild.cs`, `prepare_project.py`) owned by tam06. No compile/IPA yet.
- Deliverables live under `taming/<slice>/` in DG agent branches + reports/taming/tamXX.md; docs/taming/RDP_RECOMPILE.md has setup/artifact/delivery rules.

# Taming Massage Parlor - Arin Demo (Unity 6000.0.85f1 IL2CPP Windows -> native iOS)

## 2026-12-30 12:14 UTC — IL-recovery decompile running; Unity iOS CI pipeline pushed (main 3bfa987)
- Runs: 52719836297 (stub export success, artifact 254 MiB) → 52734318617 (NU1605 failure) → 52740122691 (Meiko types missing) → 52746000310 (single CS0246 `Arm64InstructionSet` from Cpp2IL 1.0.11) → fixed in `06173f6` by keeping upstream 39e7088 pins (Cpp2IL.Core 1.0.9 real IL recovery, CIL 1.3.1, AsmResolver.DotNet 6.0.1) and verifying pins in `scripts/taming/apply_assetripper_overrides.py`.
- Run `52746669712` (main `06173f62`, macos-26-intel, script_level 3) built CLI OK 12:11:23, fetched/decrypted source OK 12:12:04, inspect OK 12:12:47, exporting full project with Cpp2IL IL recovery.
- Pushed main `3bfa987`: `.github/workflows/taming-ios.yml`, `scripts/taming/iOSBuild.cs`, `scripts/taming/prepare_project.py` (selftest OK). Workflow defaults: mode compile, export_run_id 52746669712, bundle `com.warumiyo.tamingmassageparlor`, version 1.0.0, build 1, min iOS 15.0, product `The Taming Massage Parlor - Arin Demo`, Unity 6000.0.85f1/ee7790f1426a, macos-26-intel, cache `Unity-6000.0.85f1-iOS-x64-v1`, Library cache keyed on export run, release tag `taming-ios-build-${{ github.run_number }}`, artifact `Taming-iOS-unsigned`, diagnostics `taming-unity-diagnostics-logs-N`. Download+prepare happen before Unity credential check/install; Library cache preserved across re-extraction.
- Next: confirm run 52746669712 success → fetch `taming-scripts.zip` + export logs, verify real method bodies (InteractionOptionButton.cs / PoseChangeTalk.cs / Hstatus1Manager.cs), inspect IL-recovered plugin DLLs and compile blockers → dispatch taming-ios.yml compile mode with export_run_id 52746669712 and iterate to green compile, then build mode → unsigned IPA release + verify.
- First stub export facts: 9 scenes, 386 Assets/Scripts .cs + firstpass DOTween module, 25 plugin DLLs, 59 dummy shaders, manifest only built-in modules, 2 unresolved GUIDs in MassageRoom.unity (1108/1388).
- Target: `/var/jb/var/mobile/unity` 1.4 GB; title `The Taming Massage Parlor - Arin Demo`, company `Warumiyo`, version `1.0.0`, Unity `6000.0.85f1`, build GUID `1edc4d3931e74c43983ac07a7d927013`, 9 scenes `level0`-`level8`; metadata evidence `ev_c73e44097e9034e56e78fa249c88654e5370396ee15a7b02973263022856074b`.
- Archive `/var/jb/tmp/taming/taming-windows-v1.0.0.tar.gz` 267,285,904 B sha256 `2d19c6a518e0fd72cf2e6f2f478287fe17b9cdcd2bb66248a23b32fed812d928`.

## 2026-12-30 08:38 UTC — metadata + source archive ready; decompile workflow drafted
- Target: `/var/jb/var/mobile/unity` (1.4 GB Windows x64 IL2CPP build), title `The Taming Massage Parlor - Arin Demo`, company `Warumiyo`, version `1.0.0`, Unity `6000.0.85f1`, build GUID `1edc4d3931e74c43983ac07a7d927013`, 9 scenes `level0`-`level8`, metadata v31.
- Metadata parsed (REA): 70 images, 10,164 types, 80,670 methods, 47,550 fields, 15,673 properties, 94,479 parameters, 13,019 strings; evidence `ev_c73e44097e9034e56e78fa249c88654e5370396ee15a7b02973263022856074b`.
- Compressed transfer archive `/var/jb/tmp/taming/taming-windows-v1.0.0.tar.gz`: 267,285,904 B, sha256 `2d19c6a518e0fd72cf2e6f2f478287fe17b9cdcd2bb66248a23b32fed812d928`.
- Local branch `taming-ios` in `/var/jb/tmp/opencode/mdrg-repo-check` has `.github/workflows/taming-decompile.yml` (pinned AssetRipper CLI `e0dc88f6...`, .NET 10, patched `CliExportExecutor.LoadSettings` to enable Cpp2IL `AsmResolverDllOutputFormatIlRecovery` at `AR_SCRIPT_LEVEL=3`, encrypted-source fetch/decrypt, inspect + full-project export, artifact `taming-unity-export`). Not pushed/dispatched yet; source upload destination pending (pixeldrain upload requires auth; tmpfiles.org works with 100 MB limit; MDRG repo has Unity secrets and public visibility).
- Next: transfer encrypted source archive (or chunks) to runner, push workflow branch, dispatch first decompile run, inspect recovered C# and exported Unity project. Build needs Unity `6000.0.85f1` iOS module; MDRG repo `ios.yml` currently pinned to `6000.3.30f1`.
- **Task4 target (new)**: `The Taming Massage Parlor - Arin Demo` Unity 6000.0.85f1 IL2CPP Windows build at `/var/jb/var/mobile/unity`; task4 10%, metadata + source archive ready, decompile workflow drafted locally on branch `taming-ios`; see `memory/projects/TamingMassageParlor-iOS/status.md`.
