# tam14 helper analysis — agent-58 (independent verification, items 161–173, next blockers, MDRG monitor)

Scope from agent-5's helper split: inspect what Bee items 161–173 likely were after
item 160, list next expected step-15 post-checks / blockers once MovedFromExtractor
passes, and monitor MDRG for a new commit/run after `92e9bda107`.  Everything below
was re-derived from artifacts downloaded independently by agent-58 (not copied from
agent-5's evidence): the MDRG `92e9bda107` tarball, GitHub Actions artifact
`18399391750` (diagnostics logs), artifact `18248449635` (Unity export), and the
real Unity 6000.0.85f1 `ApiUpdater.MovedFromExtractor.dll` / build-program binaries
copied read-only from agent-5's Windows Unity extract.

Structured results: `verification_agent58.json`,
`extractor_matrix_summary_agent58.json`, `extractor_matrix_24_plugins_agent58.json`,
`overrides_26_verified_agent58.json`, `CHECKSUMS.sha256` (all in this directory).

## 1. MDRG `92e9bda107` claims re-verified independently

| Item | Observed value |
|---|---|
| Commit / parent | `92e9bda107fe740ba9b27ee81cfd00bd13640d3f` / `9370d38b7d9f714b0fa0e3e31e96c19b3db0491d` |
| Tarball | 3,262,547 B, sha256 `ebbf460c251eac70c533325ec101fe6d16473c3a3da9d7fe7a7101ee49e0db04` |
| 26 tam13 overrides in `taming-overrides/Assets/Scripts/Assembly-CSharp/` | **26/26 byte-identical** to `origin/agent-59/tam13:taming/overrides/...` (compared with `git cat-file blob`; `git show` adds EOL conversion in this clone and must not be used for hashes) |
| `.github/workflows/taming-ios.yml` | 40,837 B, sha256 `7872460a9f6d6a8ed24750472e0e3a7e078388aa0c456cad8e8cbe012fbc8714` |
| `-disable-assembly-updater` | exactly 2 occurrences: L405 (import `UNITY_ARGS`) and L520 (build `UNITY_ARGS`) |
| `overlay_revision` (pre-patch) | input default `"4"` (L18–21); `OVERLAY_REVISION: ${{ inputs.overlay_revision || '4' }}` (L66); Library cache key `Library-Taming-iOS-${{ runner.arch }}-${{ env.EXPORT_RUN_ID }}-ov${{ env.OVERLAY_REVISION }}-v2` (L121) |
| `scripts/taming/prepare_project.py` | 13,831 B, sha256 `10af011ca179a591544e2ed21683058eb9f44a610eac4adc44279bda431ed98a` |

## 2. Diagnostics log re-verified (run 53132963988, job 164533403659)

Artifact `18399391750` (`diag_18399391750.zip`, 64,252 B, sha256
`470506d378c6e2b66a9646faffd3af50ba6fa78e2a6fc2cc86b3f477dcf2637c`);
`_temp/unity-import.log` 46,025 B / 474 lines, sha256
`43cbbd0f9cddbe20c917ebc0c1ce49852ec12c75daa082ca98a743fa0e527a43`.

- 24 `[Assembly Updater] warning: Ignoring assembly` lines; 0 `Error 131`; 0
  `NotImplementedException`; 3 `NullReferenceException`; 3 `Program.cs:line 85`;
  **0 `error CS\d+` lines; 0 `csc.dll` lines; 0 `Compiling C#` lines**;
  1 `Scripts have compiler errors.`
- Progress: items 1–160 executed = **148 `MovedFromExtractor` + 12 `WriteText`**.
  The 12 WriteText items are 4 per assembly (`.UnityAdditionalFile.txt`, `.rsp2`,
  `.dll.mvfrm.rsp`, `.rsp`) for `Assembly-CSharp-firstpass`, `Assembly-CSharp`,
  and `Assembly-CSharp-Editor`.
- 148 MFE items cover 147 distinct DLL names; `UnityEditor.iOS.Extensions.Xcode.dll`
  is extracted twice (items 3 and 37, two paths/hashes).  All 24 prepared plugin
  DLLs are among the 148; item 160 `Unity.RenderPipelines.Universal.Runtime.dll`
  is the only failure; the other 147 MFE items completed.
- Failure command: `netcorerun ApiUpdater.MovedFromExtractor.dll
  Library/Bee/artifacts/mvdfrm/Unity.RenderPipelines.Universal.Runtime.dll_F857119572CB24D4.mvfrm
  Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`, exit 1 NRE at
  `Program.cs:line 85` (`sourceNamespace.Split('.')` on null).
- `*** Tundra build failed (10.19 seconds), 160 items updated, 173 evaluated` —
  the log jumps from item 160 straight to the failure block; no item >160 ran.

## 3. Owner patch `taming/tam14/fix/` independently verified

| Check | Result |
|---|---|
| `movedfrom.patch` | 5,349 B, sha256 `8e3824268796e9757be2aae62b806abb5ed24fe0e8197ff4acff9409166fde6f` |
| `git -c core.autocrlf=false apply --check` on clean `92e9bda107` tree | rc 0 |
| Applied tree `scripts/taming/prepare_project.py` | 16,545 B, sha256 `5e2bfbb92970e6e4983317069816e770a83a71f9fc4ec8fa4f0abbd52f34b6b8` |
| Applied tree `.github/workflows/taming-ios.yml` | 40,837 B, sha256 `f5bdfa018d8aafd3fbbe31bea9dde668e15a781310cd2c925e83e414d837f116` |
| `fix/prepare_project.py` and `fix/taming-ios.yml` vs applied tree | identical sha256 (both True) |
| `fix/repair_empty_movedfrom.py` | 4,511 B, sha256 `b934dc1b4a61be3bd54df444e9026412e45c6f354d2d93a4a1295c07c722fe13` |
| `prepare_project.py --selftest` (patched) | `selftest OK`, rc 0 |
| `repair_empty_movedfrom.py --selftest` | `selftest OK ...`, rc 0 |
| prepare unpatched on real export zip | 386 scripts, 24 plugin DLLs, 9 scenes; URP sha256 `061dd3dc…` |
| prepare patched on real export zip | 386 scripts, 24 plugin DLLs, 9 scenes; URP sha256 `de625845…` |
| standalone repair idempotency on patched project | `already-patched ...`, rc 0, no change |
| standalone repair on clean copy | `patched ...`, rc 0, sha256 becomes `de625845…` |
| standalone repair with 1 appended byte | rejected: `ERROR: unexpected sha256 bf8e2d53…`, rc 1 |
| patched workflow revision | L66 fallback `'5'`; input default bumped `"4"` → `"5"` |

The hash-guarded single-DLL design is correct and safer than a global byte
replacement: the blob `05 01 00 FF 00 00` also occurs once each in **six other**
prepared plugin DLLs (`DOTween.dll`, `Unity.2D.Animation.Runtime.dll`,
`Unity.2D.SpriteShape.Runtime.dll`, `Unity.RenderPipelines.Core.Runtime.dll`,
`Unity.RenderPipelines.Universal.2D.Runtime.dll`, `UnityEngine.UI.dll`) and in
4/125 official Unity `Managed/UnityEngine` assemblies, and none of those crash the
extractor.  Only URP is targeted, with original/patched SHA-256 guards, a
`count(blob)==1` check, and an output-hash re-check.

### Real extractor reproduction (Unity 6000.0.85f1 tool, agent-58 local run)

`ApiUpdater.MovedFromExtractor.dll` sha256
`38033113cc291633a85d26261e481675b5ae90556653dd86e3cf6b246f1c42df` (18,944 B);
decompiled `Program.cs` sha256
`65e9ee1ed825f79a8d7bb9d213a0b0d7469b75955784ff1426dd0acf1928f8b0`.
Local run used `dotnet 11.0.101` with `DOTNET_ROLL_FORWARD=Major` against the real
extractor DLL and full `ApiUpdater` directory (all dependencies; `APIUpdater.Framework.dll`
is required).

| Input | rc | mvfrm |
|---|---|---|
| URP original (`061dd3dc…`, 335,360 B) | 1 | NRE `Program.CollectMovedFromTypeNamesFromAssembly`; partial 99 B, sha256 `2f023eb94533d8ffb94cc5356337caac05fba63aea2091eb63fd83ce26381958` |
| URP patched (`de625845…`, 335,360 B) | 0 | 133 B, sha256 `c10bac0b2a2d130fc66b2f4ee740dbf9ac2451411fa83f29cce37d65e998eadd`; lines `RenderObjectsPass, UnityEngine, Experimental, Rendering, Universal, FullScreenPassRendererFeature, (blank), RenderQueueType, RenderObjects` |
| All 24 prepared plugins, original | 1 failure (URP only; 23 rc 0) | — |
| All 24 prepared plugins, URP patched | **0 failures, 0 stderr** | — |
| 125 official Unity `Data/Managed/UnityEngine/*.dll` | **125/125 rc 0** | — |

Blob in URP: `05 01 00 FF 00 00` occurs exactly once at offset 319534 (0xFF at
319536); replaced with `05 01 00 00 00 00`.  Export inner zip
`taming-unity-export.zip` 268,011,043 B sha256
`7ea29ccc08cff0dfca9a2a08260c418829b16fd3d8ea6d15fa0b3e1b6d7b5a34`; outer export
artifact zip 271,249,542 B sha256
`27edb3c6cf84be5ab8ba8d9a3a7764df2e24d1062baeb7392e5ef108e06db2af` (both
match GitHub artifact digest).

## 4. Items 161–173: what the remaining 13 Bee tasks are

Method: decompiled the exact Unity 6000.0.85f1 build-program assemblies
(`ScriptCompilationBuildProgram.exe`, `Bee.DotNet.dll`, `Bee.Core.dll`,
`Bee.TundraBackend.dll`) with `ilspycmd 11.3.0.10298` and checked the task
registrations against the 173-item count and the observed 1–160 log.

Decompiled DAG construction (`ScriptCompilationBuildProgram.ScriptCompilation`,
`SetupDotNetAssemblyFor`, `SetupCombinedMovedTypesFileFor`, `DeployTo`;
`BuildPlayerDataGenerator.Setup`):

- Per assembly (3 in this project: `Assembly-CSharp-firstpass`,
  `Assembly-CSharp`, `Assembly-CSharp-Editor`):
  - 4 `WriteText` actions: `.UnityAdditionalFile.txt`, `.rsp2`, `.rsp`,
    `.dll.mvfrm.rsp` (12 total — matches the 12 observed items 137–144, 153–156).
  - 1 `Csc` action: `dotnet exec .../csc.dll @<asm>.rsp @<asm>.rsp2` (not run).
  - 1 `MovedFromExtractor-Combine` action: `netcorerun
    ApiUpdater.MovedFromExtractor.dll <asm>.dll.mvfrm @<asm>.dll.mvfrm.rsp`;
    the rsp lists each dependency `.mvfrm` path and the extractor concatenates
    those text files (`CollectMovedFromTypeNamesFromPreviouslyWrittenOutputFile`).
  - 1 `MovedFromExtractor` action per distinct runtime dependency whose file name
    starts with `Unity` (deduplicated by exact path in
    `m_MovedFromExtractorFilesFor`).
  - 2 `CopyFiles` actions via `DeployTo` for `DotNetAssembly.Paths = [Path,
    DebugSymbolPath]` (DLL + PDB; `XmlDocPath` is null) → 6 total.
- One optional global action: `BuildPlayerDataGenerator` (1 action when
  `extractTypeDB` — hardcoded true — and `inputAssemblies.Any()`, where
  `inputAssemblies` comes from `scriptCompilationData.AssembliesToScanForTypeDB`).

Task-count budget for `173 evaluated`:

| Task class | Count |
|---|---|
| `WriteText` | 12 (observed) |
| `MovedFromExtractor` | 148 (observed, items 1–160) |
| `MovedFromExtractor-Combine` | 3 (unexecuted) |
| `Csc` | 3 (unexecuted) |
| `CopyFiles` | 6 (unexecuted) |
| **Subtotal** | **172** |
| Remaining task | **1** → most likely `BuildPlayerDataGenerator` |

**Conclusion:** All 148 observed `MovedFromExtractor` actions were already
scheduled/completed or attempted by item 160; item 160 was the last observed MFE
(and, if `BuildPlayerDataGenerator` is registered, the last MFE overall).  The 13
remaining items 161–173 are the **post-extraction stage**: 3 `MovedFromExtractor-Combine`,
3 `Csc`, 6 `CopyFiles`, plus 1 `BuildPlayerDataGenerator` (or, if BPDG was not
registered, a single not-yet-run 149th MFE — Tundra logs only executed items, so the
unexecuted node cannot be enumerated; however all 19 `Unity*`-prefixed prepared
plugins — 18 `Unity.*` packages + `UnityEngine.UI.dll` — and all 122 referenced
official Managed/UnityEngine modules + 6 editor extension DLLs are already among the
147 observed names, leaving no obvious 149th Unity* candidate, so BPDG is the
strongly favoured reading).

None of items 161–173 ran: Tundra aborts the build after the first failing shell
command.  Consequence: **the 147 successful MFE runs do not mean compilation
succeeded**; `csc` never started (0 `csc.dll` / `Compiling C#` log lines) and the
`0 error CS` count in run 53132963988 is not a compile result.

## 5. Next expected step-15 post-checks once the MovedFrom fix lands

Workflow `taming-ios.yml` step 15 (`.github/workflows/taming-ios.yml` L392–467):

1. Unity batch process (`-batchmode -quit -disable-assembly-updater -executeMethod
   iOSBuild.PrepareProject`) must exit with code 0; a non-zero exit prints the last
   120 log lines and fails step 15 (L448–456).  Idle-log watchdog kills at 900 s
   and snapshots at 90 s (L420–445); step timeout is 60 min.
2. After exit 0, the workflow fails if the log matches
   `error CS[0-9]+|Scripts have compiler errors` (L457–461).  This is where real
   C# compile errors will show up (first time in this pipeline).
3. The workflow fails if the log lacks the exact line
   `[iOSBuild] Verified configured iOS PlayerSettings.` (L462–466).
4. `iOSBuild.PrepareProject` (installed as `Assets/Editor/iOSBuild.cs`) runs
   `ValidateBuildScenes` (9 enabled `EditorBuildSettings.scenes`, each imported +
   present on disk; verified locally in the prepared project: 9 enabled and all 9
   files exist) and `ConfigurePlayer` + `VerifyConfiguredProjectSettings`
   (~30 `expect(...)` assertions: companyName `Warumiyo`, productName, version
   `1.0.0`, bundle id `com.warumiyo.tamingmassageparlor`, build number `1`,
   target OS `15.0`, DeviceSDK, iPhone+iPad, full screen, landscape-only
   autorotation, IL2CPP, architecture 1, Release, stripping Disabled,
   stripEngineCode false, allowUnsafeCode true, usePlayerLog true, .NET Framework
   4.8, Gamma, Metal-only, automatic signing false, splash settings).
5. Step 16 (`always()`) summarizes `error CS`, `Scripts have compiler errors`,
   `Compilation failed` and context from `unity-import.log`; only if step 15
   succeeds (and `mode == build`) do steps 17–23 run: iOS player + IL2CPP +
   shaders, Info.plist metadata, archive, IPA package, verify, upload, release.

### Expected blockers after MovedFromExtractor passes

1. **Real compile errors (most likely next blocker).** The tam13 Roslyn harness
   baseline after the 26 overrides still has 12,849 errors across 111 files (388
   exported sources; 277 zero-error files, 275 zero-error + 0 markers, 23,496
   markers, 0 hard markers) — official scan, not Unity output.  Unity's real csc
   run covers 3 assemblies (386 `Assembly-CSharp` + 9 firstpass + Editor script)
   with 24 plugins and Unity's reference set, so actual counts will differ; the
   next run's step-15/16 logs will be the first true Unity compiler numbers.
   `Assembly-CSharp-firstpass` compiles first, then `Assembly-CSharp`, then
   `Assembly-CSharp-Editor` (which contains `iOSBuild.cs`); an error in the main
   assembly prevents `iOSBuild.PrepareProject` from running at all.
2. **Combine tasks should be fine.** All 3 Combine actions just concatenate the
   `.mvfrm` text files listed in their rsp; with all 148 MFE inputs present they
   should succeed.  The failed run's 99 B partial URP `.mvfrm` is not reused:
   Library cache save steps 25–26 were skipped, and the patch bumps
   `overlay_revision` 4→5, invalidating `...-ov5-v2`.
3. **PrepareProject verification failure** would fail the `[iOSBuild] Verified ...`
   check even if csc passed; local inspection of the prepared project shows the
   three identity fields and 9/9 scenes match, so this is lower risk than compile
   errors but still unobserved in CI.
4. Build steps 17–23 (IL2CPP, shader compilation, Info.plist, archive, IPA, upload)
   remain unobserved and untested.

## 6. Overlay manifest / README staleness (confirmed, non-blocking)

In the `92e9bda107` tree, `taming-overrides/` has 474 files = 471 payload files
+ `manifest.json` + `README.md` + `deletions.json`.  `manifest.json` still says
`overlay_revision: 3` and lists 447 files; README also says revision 3 / 447 files.

- 26 tam13 override files are present on disk and byte-match canonical
  `origin/agent-59/tam13`; only **2** (`Hstatus2Manager.cs`, `MeasureManager.cs`)
  are listed in `manifest.json`, and for those two the manifest SHA-256 is stale
  (differs from both the on-disk tam13 file and its entry); **24** tam13 override
  paths are absent from the manifest.
- In run 53132963988 the runtime `overlay-manifest.json` shows **471 files applied
  / 3,853,481 B / 6 deletions**, and all **26/26** tam13 override paths appear in
  `applied` with SHA-256 matching the canonical files.  So the stale manifest did
  not lose the overrides in this run, but it is misleading for diffing, review and
  cache reasoning.  Recommend regenerating `manifest.json`/README from the
  candidate builder (or adding a check comparing manifest paths/hashes against the
  directory).

## 7. MDRG monitoring status

- Last successful GitHub API reads (~12:42–12:50 UTC 2027-01-01):
  branch `tam12/candidate` = `92e9bda107fe740ba9b27ee81cfd00bd13640d3f`; latest run
  still `53132963988` (failure, job `164533403659`); no new commit or run after
  `92e9bda107`; owner's fix patch had **not** been applied yet.
- At ~12:53–12:58 UTC 2027-01-01, GitHub API and HTML for
  `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS`, its branches/runs, and
  `https://api.github.com/users/aminegold1970-bot` all returned **HTTP 404**
  (both authenticated and unauthenticated), while the same token user
  (`aminegold2011-crypto`) still accessed `drunken-goddess-ps4` successfully.
  Cause is unknown (account/repo rename, removal, or access change).  Until the
  MDRG repo is reachable again, whether the integrator applied the patch after
  12:50 UTC cannot be observed; this needs a re-check by the integrator/next round.
