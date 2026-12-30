# tam04 agent-48 helper: plugin DLL / `.dll.meta` / AssemblyInfo / UnityConsentModule evidence matrix

HELPER slice for `tam04` (owner `agent-56`, branch `agent-56/tam04` @ `a794459`,
report `reports/taming/tam04.md`). This directory is **evidence only** - it does
not modify `taming/project/`, the owner overlay, or any project file.

## Scope

Per owner instruction, the "delete 19-21 stub plugin DLLs + remap scene GUIDs"
proposal from the earlier audit is **not** an overlay change (copy-only overlay,
`validate_taming_project.py` requires >= 20 plugin DLLs and forbids deletions).
This slice preserves the complete, reproducible evidence matrix for:

* all 25 managed plugin DLLs in the raw AssetRipper export (run `52768422933`,
  artifact `18249570915`) and the 24 remaining after `prepare_project.py`;
* every `.dll.meta` GUID / Editor flag / normalized template before and after
  the owner overlay;
* duplicate `AssemblyInfo.cs` and `UnityEngine.UnityConsentModule.dll` handling;
* exact reference counts (scene / prefab / asset) and fileID -> type mapping;
* the quantitative infeasibility proof for deleting the plugin DLLs;
* an independent reproduction of the CI `4fcdb10` baseline drift (also found by
  agent-15 / agent-34; plugin/DLL invariants are identical on both baselines).

## Baseline (reproduced independently on agent-48)

| Item | Value |
| --- | --- |
| Export | `taming-unity-export` artifact `18249570915`, run `52768422933` |
| Outer zip | 271,248,264 B sha256 `20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30` |
| Inner `taming-unity-export.zip` | 268,010,617 B sha256 `b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02` |
| CI baseline `8a37e22` prepare | `extracted=7194 dropped=4 plugin_metas_patched=24`, 387 scripts / 397 `.cs`, 3552 metas, 68 missing `.cs.meta` |
| CI main `4fcdb10` prepare | `extracted=7194 dropped=5 plugin_metas_patched=24`, 386 scripts / 396 `.cs`, the extra drop is zero-byte `_PrivateImplementationDetails_.cs` and its (previously generated) `.cs.meta` is in `DROPPED_FILES` |
| Owner overlay | branch `agent-56/tam04` @ `a794459a0000219a6783af2b0c034406849584d4`, `taming/project/` 96 files / 927,819 B = 28 replace + 68 add, 0 delete, manifest sha256 `3f2f7f9e...` |
| Overlay apply (CI `apply_taming_overlay.py`) | `overlay OK: files=96 bytes=927819 dry_run=False` on both prepared baselines |
| Owner `verify_project.py` | PASS 95 checks on `8a37e22` baseline (`cs=397`); FAIL 1 check on `4fcdb10` (`scripts.zero_byte_has_meta`, `cs=396`) |

## Findings

### 1. Plugin DLL inventory

Raw export: **25 DLLs** -> prepared: **24 DLLs** -> owner overlay: **24 DLLs**
(the overlay contains no DLL payloads). All 25 raw metas use one normalized
template (`Editor: enabled: 0`, `Any: enabled: 1`); `prepare_project.py` patches
the 24 kept metas to `Editor: enabled: 1`; the overlay replaces exactly those 24
metas with the same normalized template (`Editor: 1`, `Any: 1`, sha256
`2070e5d80f09006827ba873e81170b79fab5b386510198519876d1e74ba3d18a`) and the
same GUIDs. Every plugin meta GUID equals `.NET Guid(md5(assemblyName))`: 25/25
raw, 24/24 prepared, 24/24 post-overlay. DLL bytes and GUIDs are byte-identical
before and after the overlay for all 24 DLLs.

| Classification | Count | Action | DLLs |
| --- | ---: | --- | --- |
| `upm_package` | 19 | delete + real UPM package (not feasible in tam04) | UnityEngine.UI, Unity.TextMeshPro, Unity.InputSystem(+ForUI), URP Universal.Runtime / 2D.Runtime / ShaderLibrary, SRP Core Runtime / Runtime.Shared / GPUDriven.Runtime, 2D Animation / Common / SpriteShape, Burst / Burst.Unsafe, Collections / Collections.LowLevel.ILSupport, Mathematics, InternalAPIEngineBridge.001 |
| `empty_stub` | 1 | delete recommended | `System.Runtime.CompilerServices.Unsafe.dll` (1,536 B, 0 IL methods, only `<Module>`; 0 refs) |
| `il2cpp_generated` | 1 | delete recommended | `__Generated.dll` (2,048 B, 7 typedefs, 2 IL methods; 0 refs) |
| `third_party` | 3 | keep (blocker: metadata-only stubs, real DLLs unavailable) | `DOTween.dll` (587,264 B, 44 "Method not found @" strings), `spine-csharp.dll` (692,224 B, 48 MNF), `spine-unity.dll` (636,416 B, 42 MNF) |
| `engine_module` (raw only) | 1 | dropped by `prepare_project.py` | `UnityEngine.UnityConsentModule.dll` (3,072 B, GUID `9787c21d59084dd58641426c3f092241`, 5 typedefs / 6 methods / 2 empty, 0 refs) + its `.meta` |

Full per-DLL matrix (bytes, sha256, GUID, Editor flags raw/prepared/post, stub IL
stats, refs by extension, refs by fileID with mapped types):
`evidence/plugin_dll_matrix.md` and `evidence/plugin_dll_matrix.json`.

### 2. Duplicate `AssemblyInfo.cs` and `UnityEngine.UnityConsentModule.dll`

* Raw export contains exactly 2 `AssemblyInfo.cs` files:
  `Assets/Scripts/Assembly-CSharp/Properties/AssemblyInfo.cs` and
  `Assets/Plugins/Assembly-CSharp-firstpass/Properties/AssemblyInfo.cs`.
  Both are 130 B, byte-identical (sha256
  `d22a60bf5ec1732d361798e77474f1fe3a190c6d75fbf587c6ca31b6c1bad488`), each
  defines only `[assembly: AssemblyVersion("0.0.0.0")]`, and neither has a
  `.meta`. Raw export has 2 `[assembly:]` sites -> duplicate `AssemblyVersion`.
* Raw export contains `UnityEngine.UnityConsentModule.dll` + `.dll.meta`; it is
  an engine module (`[assembly: UnityEngineModuleAssembly]`-style module stub,
  GUID `9787c21d59084dd58641426c3f092241`), referenced nowhere (0 refs).
* `prepare_project.py` drops both AssemblyInfo files, the consent DLL + meta
  (`dropped=4` on `8a37e22`; `dropped=5` on `4fcdb10` adding the zero-byte
  `_PrivateImplementationDetails_.cs`). Post-prepare and post-overlay checks:
  0 `AssemblyInfo.cs` files, 0 `[assembly:]` sites, consent DLL/meta absent.
  The copy-only overlay cannot delete these; handling correctly belongs to
  `prepare_project.py`.

### 3. Reference accounting (post-overlay `8a37e22` project)

* 2,902 GUID references to plugin DLL metas across all YAML text assets:
  **2,178 in 9 scenes** (`m_Script`), 643 in prefabs, 81 in `.asset` files.
* 8 DLLs are referenced project-wide; **6 DLLs are referenced in scenes**:
  UnityEngine.UI 2,116; spine-unity 29; Unity.TextMeshPro 15;
  Unity.InputSystem 9; Unity.RenderPipelines.Universal.Runtime 8;
  Unity.RenderPipelines.Universal.2D.Runtime 1.
  Prefab/asset-only: Unity.RenderPipelines.Core.Runtime 129 (127 prefab / 2
  asset), DOTween 1 asset. `spine-csharp`, the two empty/generated stubs and 14
  UPM stubs have 0 references.
* 19 UPM stub DLLs carry **2,846** refs; kept 3 DLLs carry **56** (DOTween 1 +
  spine-unity 55); empty/generated stubs carry 0.
* Scene `m_Script` totals cross-check the owner MassageRoom repair:
  prepared baseline 2,687 = 2,178 DLL + 504 `.cs` + 3 `m_Script: {fileID: 0}`
  (scriptless) + 2 unresolved GUIDs; post-overlay 2,682 = 2,178 DLL + 504 `.cs`
  + 0 unresolved / 0 scriptless. Scene DLL reference counts are unchanged by
  the overlay.
* `plugin_ref_types.json` maps 8 DLL GUIDs / 94 fileIDs to 94 type names; all
  94/94 names exist in the corresponding stub DLL `TypeDef` tables
  (`evidence/plugin_ref_types_check.json`).

### 4. Why deleting 19-21 plugin DLLs is infeasible in tam04

1. `validate_taming_project.py` requires `len(plugin_dlls) >= 20`; deleting the
   19 UPM duplicates leaves **5**, deleting 19 + Unsafe + `__Generated` leaves
   **3** -> preflight hard failure.
2. The overlay is copy-only (`apply_taming_overlay.py` copies `Assets/`,
   `Packages/`, `ProjectSettings/`; no deletions) and the owner overlay manifest
   has 0 deletes.
3. Deleting the 5 scene-referenced UPM DLLs orphans **2,149** scene `m_Script`
   entries (UI 2,116 + TMP 15 + InputSystem 9 + URP 8 + URP2D 1); project-wide
   2,846 refs on the 19 UPM stubs would need remapping to real package `.cs.meta`
   GUIDs, and the 3 third-party DLLs (DOTween/Spine) are metadata-only stubs whose
   real assemblies are not available from the Unity install.
4. Adding colliding UPM packages while keeping the 24 DLLs would duplicate
   assembly names (e.g. `UnityEngine.UI.dll` and `com.unity.ugui`).

Conclusion: owner decision TAM04-18/TAM04-26 (keep 24 plugin DLLs, manifest = 34
built-in modules only, record the 33 non-module package pins as evidence for a
later slice) is the only contract-compliant choice for tam04.

### 5. CI baseline drift (`4fcdb10` vs `8a37e22`) - independent reproduction

CI repo main advanced after the owner baseline (commit `4fcdb10`, 14:32 UTC) and
now drops `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs`.
Applying the owner overlay to a `4fcdb10`-prepared project copies the overlay's
generated `_PrivateImplementationDetails_.cs.meta` (278 B sha256 `14b79ed9...`)
into a project that no longer has the `.cs`:

* `validate_taming_project.py@4fcdb10`: extra hard error
  `duplicate exported file must be dropped: Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta`
  (2 errors / 1 warning instead of 1 error / 2 upstream warnings), exit 1.
* owner `verify_project.py@a794459`: FAIL `scripts.zero_byte_has_meta` (94/95),
  exit 1, `cs=396`.

Already reported by agent-15 and agent-34; agent-48 reproduced it independently
(`evidence/ci_head_drift.json` + logs). The DLL/plugin-meta/ref matrix is
identical on both baselines; only the `.cs.meta` count differs (397 vs 396).

## Files

| Path | Purpose |
| --- | --- |
| `audit_plugins.py` | read-only audit of raw export zip and/or prepared project: DLL/IL stats, meta template, GUIDs, refs, AssemblyInfo, consent module, `.cs.meta`; `--check pre` enforces the 5 prepared-project checks |
| `verify_agent48.py --scan` | scans prepared/post projects -> `evidence/project_scan.json` (metas, `.cs`, scenes, `m_Script` resolution, refs by extension, refs by fileID) |
| `verify_agent48.py` | builds `evidence/plugin_dll_matrix.{json,md}` and runs 33 assertions (`evidence/matrix_verify.json`) |
| `plugin_ref_types.json` | DLL GUID -> fileID -> type names (used for matrix display; presence verified 94/94) |
| `plugin_ref_types_flat.json` | flat list form of the same mapping |
| `evidence/` | raw/prepared/post audit JSON+MD, project scan, matrix, CI drift logs, baseline metadata, verification outputs |

## Reproduce

```powershell
# 1. artifact 18249570915 (run 52768422933), sha256-checked, inner zip extracted
python C:\taming\ci-repo-8a37e22\scripts\taming\prepare_project.py <inner taming-unity-export.zip> C:\taming\new-UnityProject-8a37e22
# 2. apply owner overlay (git worktree of origin/agent-56/tam04 @ a794459)
python C:\taming\ci-repo-8a37e22\scripts\taming\apply_taming_overlay.py <worktree>\taming\project C:\taming\new-UnityProject-post-a48 --manifest overlay-manifest.json
# 3. audit + matrix + assertions
python audit_plugins.py --raw-export <inner taming-unity-export.zip> --json evidence/raw_export_audit.json --markdown evidence/raw_export_matrix.md
python audit_plugins.py --project C:\taming\new-UnityProject-8a37e22 --check pre --json evidence/baseline_prepared_audit.json --markdown evidence/baseline_prepared_matrix.md
python audit_plugins.py --project C:\taming\new-UnityProject-post-a48 --check pre --json evidence/post_overlay_audit.json --markdown evidence/post_overlay_matrix.md
python verify_agent48.py --scan --baseline-project C:\taming\new-UnityProject-8a37e22 --post-project C:\taming\new-UnityProject-post-a48 --post-4fcdb10-project C:\taming\new-UnityProject-post-4fcdb10
python verify_agent48.py
```

## Verification summary (all observed on agent-48, 2026-12-30)

* `audit_plugins.py` raw export: 25 DLLs (19 UPM / 1 empty / 1 generated / 3
  third-party / 1 engine module), 1 meta template, 25 GUIDs, 2 AssemblyInfo
  files + consent DLL/meta present.
* `audit_plugins.py --check pre` prepared `8a37e22`: **5/5 PASS**; post-overlay:
  **5/5 PASS**.
* `verify_agent48.py`: **33/33 PASS, 0 FAIL** (`evidence/matrix_verify.txt`).
* `plugin_ref_types` 94/94 type names present in stub DLL TypeDefs.
* Blocker / not verified: no Unity 6000.0.85f1 editor here (Unity import/build
  and runtime behaviour of metadata-only DOTween/Spine stubs remain CI/macOS
  PENDING); real DOTween/Spine assembly sources are not available locally.
