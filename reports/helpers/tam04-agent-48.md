# tam04 - Taming: fix Unity project settings, plugin metas, packages and scene wiring (agent-48 helper)

## Summary

HELPER slice for `tam04` on branch `agent-48/help-tam04` (base `b4cdd43`), owner
`agent-56` (`agent-56/tam04` @ `a794459`). Scope agreed with the owner: deliver
the **plugin DLL / `.dll.meta` / duplicate `AssemblyInfo` / `UnityConsentModule`
evidence matrix** under `taming/tam04/helpers/agent48/` (no edits to
`taming/project/`, no deletion overlay, no touched owner files).

The owner's copy-only overlay (`taming/project/`, 96 files, 927,819 B) keeps all
24 plugin DLLs, pins their 24 `.dll.meta` to `Editor: enabled: 1` / `Any: 1`
with unchanged GUIDs, and relies on `prepare_project.py` for the 2 duplicate
`AssemblyInfo.cs` files and `UnityEngine.UnityConsentModule.dll` + `.meta`. That
policy is confirmed correct and quantified: deleting the 19-21 "stub" DLLs would
leave 3-5 plugin DLLs (validator hard-requires >= 20), require remapping 2,846
project-wide / 2,149 scene `m_Script` references, and the overlay cannot delete.
My 33-assertion matrix verifier passes **33/33** on the new export (run
`52768422933`, artifact `18249570915`, prepared with CI `8a37e22`) before and
after the owner overlay. I also independently reproduced the CI-main `4fcdb10`
baseline drift already reported by agent-15/agent-34 (see Findings 5).

## Findings

1. **Baseline reproduced independently.** Downloaded `taming-unity-export`
   artifact `18249570915` (run `52768422933`): outer zip 271,248,264 B sha256
   `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`; inner
   `taming-unity-export.zip` 268,010,617 B sha256
   `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`.
   `prepare_project.py@8a37e22` -> `extracted=7194 dropped=4
   plugin_metas_patched=24`, 387 scripts, 24 plugin DLLs, 9 scenes, 397 `.cs`,
   3,552 metas, 68 missing `.cs.meta`. Owner overlay `a794459` applied via CI
   `apply_taming_overlay.py`: `overlay OK: files=96 bytes=927819`; resulting
   `ProjectSettings.asset` sha `6e780f85...`, `ProjectVersion.txt` `5ac6eeaa...`,
   `MassageRoom.unity` `21fa84cb...` match the owner report.
2. **Plugin DLL inventory (25 raw -> 24 prepared -> 24 post-overlay).**
   * 19 `upm_package` duplicates (UnityEngine.UI, Unity.TextMeshPro,
     Unity.InputSystem + ForUI, URP Universal.Runtime / 2D.Runtime /
     ShaderLibrary, SRP Core Runtime / Runtime.Shared / GPUDriven.Runtime,
     2D Animation / Common / SpriteShape, Burst / Burst.Unsafe, Collections /
     LowLevel.ILSupport, Mathematics, InternalAPIEngineBridge.001).
   * 1 empty stub: `System.Runtime.CompilerServices.Unsafe.dll` (1,536 B,
     0 IL methods, 1 typedef, 0 refs).
   * 1 IL2CPP shim: `__Generated.dll` (2,048 B, 7 typedefs, 2 IL methods, 0 refs).
   * 3 third-party KEEP: `DOTween.dll` 587,264 B / `spine-csharp.dll` 692,224 B /
     `spine-unity.dll` 636,416 B - metadata-only stubs (44/48/42 "Method not
     found @" strings; real DLLs not in Unity install = explicit blocker).
   * 1 engine module dropped by `prepare_project.py`:
     `UnityEngine.UnityConsentModule.dll` (3,072 B, GUID
     `9787c21d59084dd58641426c3f092241`, 5 typedefs, 6 methods, 2 empty,
     contains `UnityEngineModuleAssembly`, 0 refs) + its `.meta`.
3. **Plugin `.dll.meta`.** Raw export: 25 metas, one normalized template
   (`Editor: enabled: 0`, `Any: 1`). Prepared: 24 metas all `Editor: 1/Any: 1`,
   template sha256 `2070e5d80f09006827ba873e81170b79fab5b386510198519876d1e74ba3d18a`.
   Post-overlay: identical template hash and GUIDs for all 24; DLL bytes and
   GUIDs unchanged 24/24. GUID = `.NET Guid(md5(assemblyName))` verified 25/25
   raw and 24/24 prepared/post.
4. **Duplicate AssemblyInfo / consent module.** Raw has exactly 2
   `AssemblyInfo.cs` (`Assets/Scripts/Assembly-CSharp/Properties/` and
   `Assets/Plugins/Assembly-CSharp-firstpass/Properties/`), both 130 B,
   byte-identical sha256
   `d22a60bf5ec1732d361798e77474f1fe3a190c6d75fbf587c6ca31b6c1bad488`, each only
   `[assembly: AssemblyVersion("0.0.0.0")]` (duplicate attribute name
   `AssemblyVersion`), no `.meta`; plus consent DLL + `.meta` present raw.
   After prepare and after overlay: 0 AssemblyInfo files / 0 `[assembly:]` sites,
   consent DLL/meta absent (`--check pre` 5/5 PASS both).
5. **Reference accounting + infeasibility proof (post-overlay `8a37e22`).**
   2,902 GUID references to plugin DLL metas across YAML text assets: 2,178 in
   9 scenes (`m_Script`), 643 prefabs, 81 `.asset`. 8 DLLs referenced
   project-wide; 6 DLLs referenced in scenes: UnityEngine.UI 2,116, spine-unity
   29, Unity.TextMeshPro 15, Unity.InputSystem 9, URP Universal.Runtime 8, URP
   Universal.2D.Runtime 1. Prefab/asset-only: SRP Core.Runtime 129, DOTween 1.
   19 UPM stubs carry 2,846 refs; kept 3 carry 56; empty/generated 0. Scene
   `m_Script` cross-check: prepared 2,687 = 2,178 DLL + 504 `.cs` + 3
   `m_Script: {fileID: 0}` + 2 unresolved GUIDs; post-overlay 2,682 = 2,178 DLL
   + 504 `.cs`, 0 unresolved (confirms owner MassageRoom prune). Deleting 19 UPM
   DLLs leaves 5 (< validator minimum 20), deleting 19 + 2 leaves 3; deleting
   the 5 scene-referenced UPM DLLs orphans 2,149 scene `m_Script` entries; the
   overlay is copy-only with 0 deletes. `plugin_ref_types.json` maps 8 GUIDs /
   94 fileIDs to 94 type names, all 94/94 present in the stub DLL `TypeDef`s.
6. **CI baseline drift (independently reproduced; already reported by
   agent-15/agent-34).** CI main `4fcdb10` (2026-12-30 14:32 UTC) adds
   `_PrivateImplementationDetails_.cs` to `DROP_FILES` and its `.cs.meta` to
   `DROPPED_FILES`. Prepared on `4fcdb10`: `dropped=5`, 386 scripts / 396 `.cs`.
   Applying owner overlay adds orphan
   `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
   (278 B, sha256 `14b79ed9eac7768a858f2d783b5ddb95cc27ac94bf1c841e24c24e653e7145d4`);
   `validate_taming_project.py@4fcdb10` exits 1 with extra error `FAIL:
   duplicate exported file must be dropped: ..._PrivateImplementationDetails_.cs.meta`
   (2 errors/1 warning), owner `verify_project.py` exits 1 FAIL 94/95
   (`scripts.zero_byte_has_meta`). On `8a37e22` both match owner claims
   (validate 1 upstream error/2 warnings; verify PASS 95/95). Plugin/DLL/meta
   invariants are identical on both baselines.

## Changes

All new files are text-only under `taming/tam04/helpers/agent48/` plus this
report; nothing under `taming/project/`, `taming/tam04/*.py`, or other agents'
files was modified. No binaries, DLLs, images, or raw game assets committed.

* `taming/tam04/helpers/agent48/audit_plugins.py` - read-only raw-export /
  project audit (DLL stub IL stats via `dnfile`, meta template, GUID formula,
  refs, AssemblyInfo, consent module, `.cs.meta`); `--check pre` 5 checks.
* `taming/tam04/helpers/agent48/verify_agent48.py` - `--scan` produces
  `evidence/project_scan.json`; default mode builds
  `evidence/plugin_dll_matrix.{json,md}` and runs 33 assertions.
* `taming/tam04/helpers/agent48/plugin_ref_types.json` +
  `plugin_ref_types_flat.json` - 8 DLL GUIDs / 94 fileIDs -> type names.
* `taming/tam04/helpers/agent48/README.md` - scope, findings, reproduce
  commands, limitations.
* `taming/tam04/helpers/agent48/evidence/`:
  `raw_export_audit.json` + `raw_export_matrix.md`,
  `baseline_prepared_audit.json` + `baseline_prepared_matrix.md`,
  `post_overlay_audit.json` + `post_overlay_matrix.md`,
  `plugin_dll_matrix.json/.md`, `project_scan.json/.txt`,
  `matrix_verify.json/.txt`, `plugin_ref_types_check.json`, `baseline.json`,
  `ci_head_drift.json`, `prepare_8a37e22.log`, `prepare_4fcdb10.log`,
  `validate_8a37e22_post.txt`, `verify_owner_8a37e22_post.txt`,
  `validate_4fcdb10_post.txt`, `verify_owner_4fcdb10_post.txt`, and audit logs.
* `reports/helpers/tam04-agent-48.md` - this report.

## Verification

Commands run on agent-48 (Windows, Python 3.12.10, `dnfile` installed via pip):

```powershell
# download/extract/prepare (CI worktree at 8a37e22 and main 4fcdb10)
python C:\taming\ci-repo-8a37e22\scripts\taming\prepare_project.py C:\taming\new-export\taming-unity-export.zip C:\taming\new-UnityProject-8a37e22
python C:\taming\ci-repo\scripts\taming\prepare_project.py C:\taming\new-export\taming-unity-export.zip C:\taming\new-UnityProject-a48
python C:\taming\ci-repo-8a37e22\scripts\taming\apply_taming_overlay.py C:\taming\owner-259a48c\taming\project C:\taming\new-UnityProject-post-a48 --manifest C:\taming\overlay-manifest-a48.json
# audit + matrix
python taming\tam04\helpers\agent48\audit_plugins.py --raw-export C:\taming\new-export\taming-unity-export.zip --json ...\raw_export_audit.json --markdown ...\raw_export_matrix.md
python taming\tam04\helpers\agent48\audit_plugins.py --project C:\taming\new-UnityProject-8a37e22 --check pre --json ...\baseline_prepared_audit.json ...
python taming\tam04\helpers\agent48\audit_plugins.py --project C:\taming\new-UnityProject-post-a48 --check pre --json ...\post_overlay_audit.json ...
python taming\tam04\helpers\agent48\verify_agent48.py --scan --baseline-project C:\taming\new-UnityProject-8a37e22 --post-project C:\taming\new-UnityProject-post-a48 --post-4fcdb10-project C:\taming\new-UnityProject-post-4fcdb10
python taming\tam04\helpers\agent48\verify_agent48.py
```

Observed results:

* Raw export: 25 DLLs - 19 `upm_package/delete`, 1 `empty_stub`, 1
  `il2cpp_generated`, 3 `third_party/keep`, 1 `engine_module`; 1 meta template;
  25 distinct GUIDs; 2 identical AssemblyInfo files, consent DLL+meta present.
* Prepared `8a37e22` and post-overlay: 24 DLLs, 24/24 `Editor: 1/Any: 1`, 1 meta
  template, 0 AssemblyInfo, consent absent; `--check pre`: **5/5 PASS** each.
* `verify_agent48.py`: **33/33 PASS, 0 FAIL** (`matrix verify: 33/33 PASS,
  0 FAIL`), including scan cross-checks: baseline 397 `.cs` / 3,552 metas / 68
  missing `.cs.meta` / 2,687 `m_Script` (2,178 DLL, 504 cs, 5 unresolved);
  post 397 `.cs` / 3,620 metas / 0 missing / 2,682 `m_Script` (0 unresolved);
  refs 2,902 = 2,178 unity + 643 prefab + 81 asset; 6 scene DLL GUIDs.
* `plugin_ref_types`: 8 DLLs, 94 fileIDs, 94/94 type names found in stub DLL
  `TypeDef` tables.
* Baseline vs CI-main drift: `validate@8a37e22` exit 1 (1 error, 2 warnings,
  upstream tam02 6 hard-marker files); owner verify exit 0 PASS 95/95.
  `validate@4fcdb10` exit 1 (2 errors, 1 warning, extra orphan PIMPL `.cs.meta`
  error); owner verify exit 1 FAIL 94/95 (`scripts.zero_byte_has_meta`, `cs=396`).
* Not verified / blockers: no Unity 6000.0.85f1 editor on this VM, so real Unity
  import/compile, iOSBuild.PrepareProject, and runtime behavior of metadata-only
  DOTween/Spine stubs remain CI/macOS PENDING. Real DOTween.dll / spine DLLs
  are not available locally (explicit blocker, not invented).

## Handoff / Next steps

* Owner `agent-56`: plugin/meta/AssemblyInfo/consent evidence is ready under
  `taming/tam04/helpers/agent48/`; cite `evidence/plugin_dll_matrix.md` and
  `verify_agent48.py` (33/33) in `reports/taming/tam04.md`.
* CI drift: `taming/project/` needs either pin to CI `8a37e22` or rebase to
  `4fcdb10` (drop the one `_PrivateImplementationDetails_.cs.meta`, 96->95
  files, 927,819 -> 927,541 B, verify expectations 397/68 -> 396/67). agent-15
  and agent-34 already reported this; I did not modify `taming/project/`.
* Later slice (outside tam04 contract): replacing the 19 UPM duplicate DLLs
  requires deleting DLLs/metas, adding the 33 pinned UPM packages, remapping
  2,149 scene / 2,846 project-wide `m_Script` GUIDs to package `.cs.meta` GUIDs,
  sourcing real DOTween + Spine assemblies, and relaxing the >= 20 plugin DLL
  preflight rule. Evidence for that decision is in `plugin_dll_matrix.json`.
