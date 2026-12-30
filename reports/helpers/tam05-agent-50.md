# tam05 — Helper agent-50: iOS/Metal shader compile-prerequisite audit, Spine 4.2 chain audit (D2), and independent verification of owner overlay

## Summary

Independent helper delivery for `tam05` on branch `agent-50/help-tam05`, auditing the owner overlay
`agent-52/tam05` @ `b4bf4545065f7d8910b25e5b69d5a713ef04d051` against the **new** export baseline
(workflow run `52768422933`, artifact `18249570915`, outer zip sha256
`20a5779e27d13eb9d9e7df1b97ac56b80a718c53f36a14b5eeb2b5d39c4a7b30`, inner zip sha256
`b9872116f046af6109ef0050efe868809b188ffdb80b52baeef04c53f0797a02`) and the older export for regression.

Delivered under `taming/assets/agent50_shader_prereq_audit/`:

- `tam05_shader_audit.py` — independent overlay verifier + iOS/Metal compile-prerequisite auditor.
- `spine_chain_audit.py` — Spine 4.2 skeleton → atlas → page PNG → material → shader chain audit (slice D2).
- `vendor_urp_core_shader_only.py` — deterministic, sha256-pinned fetcher for the 3 shader-only embedded
  package subtrees (127 files: `package.json` + `.hlsl` only, no `.cs`/`.asmdef`/`.meta`).
- `test_tam05_audit.py` — 31 stdlib `unittest` tests over synthetic projects.
- `upstream_reference_manifest.json` — derived sha256/include metadata for Spine 4.2 and TMP 3.2.0-pre.15
  includes (no source bodies).
- `recommended_manifest_additions.json` — **recommendation only** (not applied to tam04 or the owner overlay):
  exact package file list, sha256s, source URLs, `package.json` payloads, before/after evidence, blockers/options.
- `evidence/` — 10 trimmed audit JSON files + `evidence_index.json` (bytes + sha256 for each).
- `README.md` — tool inventory and quickstart.

Key outcome:

1. **Owner overlay verified independently on both exports:** `STRUCTURAL_PASS_PREREQ_BLOCKED` —
   0 structural errors, 59/59 logical shaders replaced (56 ShaderLab + 3 `.shadergraph`), 0 stubs left,
   54/54 materials resolved to non-stub shaders, 0 unresolved local includes, 0 unresolved fallbacks,
   11 include files scanned (all 10 upstream-mapped files match upstream sha256), material keyword fix present,
   0 Metal pragma problems. Second apply is idempotent (confirmed on new and old candidate trees).
2. **Compile prerequisite gap isolated and closed statically for core + URP:** 160 unique unresolved
   `(from, include)` `Packages/...` include pairs (248 per-root references: core 103, universal 145) drop to **0** after
   embedding shader-only subtrees `com.unity.render-pipelines.core` 17.0.4 (60 files, 1,017,801 B),
   `com.unity.render-pipelines.universal` 17.0.4 (65 files, 503,741 B) and
   `com.unity.render-pipelines.universal-config` 17.0.3 (2 files, 711 B) = 127 files, 1,522,253 B
   (124 `.hlsl` + 3 `package.json`, 116 iOS/Metal-reachable). A fresh run of
   `vendor_urp_core_shader_only.py` reproduces the 128-file `Packages/` tree (including `manifest.json`)
   byte-for-byte (`vendor_pkg_vendor: verified=0 written=127 failures=0`;
   `vendor_pkg_check: verified=127 written=0 failures=0`).
3. **Remaining compile blockers:** 2 TMP HDRP `.shadergraph` assets + 3 TMP SRP `.shadergraph` assets
   requiring `com.unity.shadergraph` 17.0.4 and `com.unity.render-pipelines.high-definition` 17.0.4
   (`prereq: BLOCKED blockers=2` after package embed). Option A (recommended, documented): defer the 3
   graph assets and 6 SRP materials as explicit PENDING; only `Unity Atlas Material.mat` is referenced
   (by `Unity SDF.asset`) and the TMP default font uses a classic ShaderLab shader that is present.
4. **Spine 4.2 chain (D2):** baseline `CHAIN_PASS_SHADER_BLOCKED` (0/6 shaders non-stub, 13 skeletons,
   13 atlases, 557 regions, 19 Spine materials, 15 bound, 18 scene refs, 0 chain errors). Owner overlay:
   `CHAIN_PASS_SHADER_BLOCKED` (exit 2 with `--check`; 6/6 shaders non-stub and byte-identical to upstream,
   6/6 property contracts match, 5/5 local includes present and upstream-matched, 0 chain errors, 1 shader
   blocker: core package). With embedded shader-only packages: **`PASS` (exit 0)**, 0 shader blockers, 0 chain
   errors, 3 warnings.
5. **Warning:** owner graph files are flattened (`Assets/Shader/TextMeshPro_SRP_TMP_SDF-*.shadergraph`), so
   ShaderGraph would generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` instead of the original
   `TextMeshPro/SRP/TMP_SDF-*`. GUID references still resolve; rename the 3 files to
   `TMP_SDF-<target>.shadergraph` with GraphData `m_Path=TextMeshPro/SRP` (agent-45 delivered this rename
   in its helper branch; my verifier checks the name contract).
6. **Not run / PENDING:** no Unity 6000.0.85f1 editor import, no iOS Metal shader compile, no console run.
   The RDP has no Unity editor/license evidence; all results above are static analysis only.

## Findings

### 1. Baseline and owner overlay verification (confirmed)

New export baseline (`C:\taming\pristine_new`):

- 59 `DummyShaderTextExporter` shader stubs (56 ShaderLab + 3 TMP SRP stub `.shader` with SHA1-named flattened
  files), 0 include files under `Assets`, 54 materials, editor version `6000.0.85f1`.
- `ProjectSettings`: Gamma color space (`m_ActiveColorSpace: 0`), `scriptingBackend {}`, `apiCompatibilityLevel 3`,
  `activeInputHandler 2`, `m_BuildTargetGraphicsAPIs []`, `m_BuildTargetGraphicsJobs []`,
  `iOSSimulatorArchitecture 0`, `iOSTargetOSVersionString` empty, all Metal flags 0
  (`metalFramebufferOnly`, `metalEditorSupport`, `metalCompileShaderBinary`, `iOSMetalForceHardShadows`,
  `metalAPIValidation`).
- SRP wiring: `GraphicsSettings` custom pipeline GUID `ebf46b9051e0ef748a2b3999133a6f45` →
  `Assets/MonoBehaviour/UniversalRP.asset` (`m_RendererType: 1`); renderer GUID
  `6467029487bc680499a39966bb413262` → `Assets/MonoBehaviour/Renderer2D.asset`; pipeline script GUID
  `c88ab7b37c4f350242674d2efd621c19` → `Assets/Plugins/Unity.RenderPipelines.Universal.Runtime.dll`;
  35 always-included builtin shaders; QualitySettings current level 5 with 6 null pipelines.
- 24 precompiled plugin DLLs in `Assets/Plugins`, including `Unity.RenderPipelines.Core.Runtime.dll`
  (AssemblyName `Unity.RenderPipelines.Core.Runtime, Version=0.0.0.0`), `Unity.RenderPipelines.Core.Runtime.Shared.dll`,
  `Unity.RenderPipelines.Universal.Runtime.dll`, `Unity.RenderPipelines.Universal.2D.Runtime.dll`,
  `Unity.RenderPipeline.Universal.ShaderLibrary.dll`, `Unity.RenderPipelines.GPUDriven.Runtime.dll`.
- `prereq` on baseline: `BLOCKED blockers=4 shaders=59 stubs=59 missing_packages=[core, high-definition,
  universal, shadergraph] expected_missing_local_includes=8`.

Owner overlay `b4bf4545` (`C:\taming\candidate_new` = new export + overlay; `C:\taming\candidate_old` = old export + overlay):

| Check | New export | Old export |
| --- | --- | --- |
| Status | `STRUCTURAL_PASS_PREREQ_BLOCKED` | `STRUCTURAL_PASS_PREREQ_BLOCKED` |
| Structural errors | 0 | 0 |
| Logical shaders replaced | 59 (56 ShaderLab + 3 shadergraph) | 59 |
| Stub markers left | 0 | 0 |
| Materials resolved to non-stub shader | 54 / 54 | 54 / 54 |
| Include files scanned / local includes unresolved | 11 / 0 | 11 / 0 |
| Unresolved Fallback names | 0 | 0 |
| Graph name contract mismatches | 3 warnings | 3 warnings |
| Missing packages | 4 (core, universal, high-definition, shadergraph) | 4 |
| Unresolved package include pairs | 160 unique (248 per-root refs: core 103, universal 145) | 160 |
| Metal pragma problems | 0 | 0 |
| `MassageRoom.unity` sha256 | `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9` → `0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e` (874,596 B) | `68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0` → `1aff2de2583932429017ff98372be5d4d83e30d0f8dc13332dbf27e1dae086d0` |

- Provenance of replacements: 40 URP shaders, 8 TMP classic shaders, 6 Spine shaders and the 3 TMP SRP graphs
  normalize byte-identically to the upstream reference (`identical_normalized: true`); the 2 custom UI shaders
  (`UI/HeartSaturation`, `UI/Multiply`) are owner-reconstructed ShaderLab (`category: custom`).
- Material keyword fix present: `Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat`
  sha256 `7e910e3093133ebaa0840dae658111b9f872b8906292013b0c20db7f8aef808a`, `m_ValidKeywords` contains
  `BEVEL_ON`, `GLOW_ON`, `UNDERLAY_ON`; `OUTLINE_ON` removed from valid keywords (kept in invalid).
- Local include provenance: 10 found include files match upstream sha256 (5 Spine `.cginc` across
  `Assets/CGIncludes` and `Assets/Shader/CGIncludes`, 4 TMP `.cginc`, 1 `SDFFunctions.hlsl`); 11 include files
  scanned total.
- Owner's own `verify_overlay.py` re-run on the pushed tree: 16/16 PASS; owner `test_tam05.py`: 14 tests OK.
  Second application of the overlay is a no-op (idempotent) on both exports.

### 2. TMP ShaderGraph generated-name contract (confirmed warning)

The 3 owner graph assets are `Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` (GUID
`e6420ccd8abdbd5498350958c47228b1`), `...HDRP UNLIT.shadergraph` (`c377a3cab4227c34895ddd22676675b1`) and
`...URP Lit.shadergraph` (`6fcdda86371d5994b91e1bd378aca5a5`). GraphData `m_Path` is `TextMeshPro/SRP`; ShaderGraph
generates a shader name of `<m_Path>/<filename without extension>`, i.e. `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*`
instead of the original stub names `TextMeshPro/SRP/TMP_SDF-*`. Material `m_Shader` GUID references still resolve,
and the graphs themselves are the upstream `.shadergraph` files with preserved GUIDs. Fix: keep the GraphData path
and rename files to `TMP_SDF-URP Lit.shadergraph`, `TMP_SDF-HDRP LIT.shadergraph`, `TMP_SDF-HDRP UNLIT.shadergraph`;
`.meta` must remain `ScriptedImporter` with script GUID `625f186215c104763be7675aa2d941aa`. Agent-45's helper
branch delivers this rename/gate; `test_tam05_audit.py` covers both matching and mismatching names.

### 3. iOS/Metal compile prerequisites and embedded shader-only packages (confirmed + one hypothesis)

- Without packages, the overlay's include closure has 160 unique unresolved `(from, include)` `Packages/...`
  pairs (248 per-root unresolved references: core 103, universal 145). All project local includes resolve
  (0 unresolved).
- Confirmed package contents fetched from public `Unity-Technologies/Graphics` ref `6000.0` (staging) raw URLs
  (GitHub API returned 404 from the VM; `raw.githubusercontent.com` works):

| Package | Version | Files | Bytes | HLSL | iOS/Metal-reachable files |
| --- | --- | ---: | ---: | ---: | ---: |
| `com.unity.render-pipelines.core` | 17.0.4 | 60 | 1,017,801 | 59 | 52 |
| `com.unity.render-pipelines.universal` | 17.0.4 | 65 | 503,741 | 64 | 63 |
| `com.unity.render-pipelines.universal-config` | 17.0.3 | 2 | 711 | 1 | 1 |
| **Total** | | **127** | **1,522,253** | **124** | **116** |

- Embedded `Packages/<name>/` shader-only subtrees (only `package.json` + `.hlsl`, no `.cs`, `.asmdef`, `.meta`)
  were chosen over adding registry dependencies to `Packages/manifest.json`: the pristine project already ships
  24 precompiled plugin DLLs whose assembly names collide with the Unity Graphics package asmdef names
  (`Unity.RenderPipelines.Core.Runtime`, `Unity.RenderPipelines.Core.Runtime.Shared`, `Universal.Runtime`,
  `Universal.2D.Runtime`, `ShaderLibrary`, `GPUDriven.Runtime`, editor asmdefs), and registry resolution needs
  network. Shader-only files contribute no assemblies.
- **Hypothesis (not Unity-verified):** Unity 6000.0.85f1 resolves `#include "Packages/<name>/..."` from embedded
  package folders that contain `package.json` + `.hlsl` without `.meta` files, and adds no assemblies. Needs a real
  editor import log to confirm.
- With the embedded subset (`C:\taming\candidate_pkg`, and independently `C:\taming\candidate_fresh` produced by
  `vendor_urp_core_shader_only.py`):
  - Overlay: `STRUCTURAL_PASS_PREREQ_BLOCKED`, 0 structural errors, unresolved package includes **160 → 0**,
    missing packages **4 → 2** (`com.unity.render-pipelines.high-definition`, `com.unity.shadergraph`),
    package closure per-root package refs: core 1271 / unresolved 0 / 52 files, universal 732 / 0 / 63 files,
    universal-config 37 / 0 / 1 file.
  - `prereq`: `BLOCKED blockers=2 shaders=56 stubs=0 missing_packages=[high-definition, shadergraph]
    expected_missing_local_includes=0`; `project_unresolved_includes=0`, `expected_local_includes_missing=0`.
  - Guard-aware scanning skips inactive non-iOS/optional branches (e.g. `SHADER_API_GAMECORE`, `XBOXONE`, `PS4`,
    `PS5`/PSSL, `HAVE_VFX_MODIFICATION` → `visualeffectgraph/Shaders/VFXMatricesOverride.hlsl`, desktop graphics
    API includes) and reports them separately per root; none are iOS/Metal-reachable. 8 of the 127 vendored files
    are unreached on iOS/Metal (core API `D3D11/GLCore/GLES3/Switch/Switch2/Vulkan/WebGPU.hlsl` and URP
    `ShaderLibrary/Shadows.deprecated.hlsl`) and are kept only to make the package tree complete.
  - Fresh vendor check: `Packages/` tree has 128 files (127 + `manifest.json`) and is byte-identical (sha256) to
    `candidate_pkg`; overlay/prereq/spine outputs equal the embedded-package run.

### 4. Remaining blockers and SRP reference scan (confirmed blocker, options)

- Remaining prerequisites: `com.unity.shadergraph` 17.0.4 (3 TMP SRP `.shadergraph` assets) and
  `com.unity.render-pipelines.high-definition` 17.0.4 (2 HDRP-target graphs). Options:
  - **A (recommended for compile prerequisite):** defer the 3 `.shadergraph` assets + 6 SRP materials as explicit
    PENDING; do not delete original assets. After embedding core+URP+universal-config, the compile prerequisite
    for the 56 ShaderLab shaders is met.
  - **B (full import):** provision full ShaderGraph 17.0.4 + HDRP 17.0.4 packages (registry or full embedded
    with Editor/Runtime asmdefs), validate against the 24 pre-existing plugin DLLs; HDRP pulls VFXGraph 17.0.4,
    HDRP-config and extra modules — heavy and unverified.
- SRP asset reference scan (`srp_asset_reference_scan.json`): `PostProcessData.asset` has 61 GUID refs, 16 resolve
  to shaders and all 16 are in the included shader set (LensFlareDataDriven, Edge Adaptive Spatial Upsampling,
  FinalPost, PaniniProjection, UberPost, LensFlareScreenSpace, Scaling Setup, TemporalAA, LutBuilderLdr,
  SubpixelMorphologicalAntialiasing, GaussianDepthOfField, BokehDepthOfField, CameraMotionBlur, LutBuilderHdr,
  Stop NaN, Bloom); `Renderer2D.asset` 4 GUIDs → 2 shader refs present (Debug/DebugReplacement, HDRDebugView);
  `UniversalRP.asset` 4 GUIDs → 0 shader refs. Of the 6 SRP materials mapping to the 3 graphs (URP Lit: `Bangers
  SDF Logo - URP.mat`, `Roboto-Bold SDF - URP.mat`; HDRP LIT: `Unity SDF - HDRP LIT - Bloom.mat`,
  `Unity SDF - HDRP LIT - Outline.mat`; HDRP UNLIT: `Roboto-Bold SDF - HDRP Unlit.mat`, `Unity Atlas Material.mat`),
  only `Unity Atlas Material.mat` is referenced (by `Unity SDF.asset`); the other 5 have no references from
  scanned assets/scenes/prefabs. TMP Settings default font is `LiberationSans SDF.asset` →
  `LiberationSans SDF Material_0.mat` (GUID `51d7ba87a19540b4082d1745e642bdfa`) → `TextMeshPro/Mobile/Distance Field`,
  a classic TMP shader included among the 56 ShaderLab shaders.

### 5. Pragma audit (confirmed)

Candidate 56 ShaderLab shaders: `target_counts = {2.0: 23, 3.0: 13, 3.5: 8, 4.5: 12}` (reference set 59 stubs
had `2.0: 21`; the 2 custom shaders account for the difference). `renderer_pragmas` = 4:
`Hidden_TerrainEngine_Details_UniversalPipeline_{BillboardWavingDoublePass:73,WavingDoublePass:80}` →
`exclude_renderers gles3 glcore`; `Hidden_Universal Render Pipeline_LensFlareDataDriven.shader:169` and
`Hidden_Universal Render Pipeline_TemporalAA.shader:4` → `exclude_renderers gles`. `require_pragmas` = 1
(`Hidden_CoreSRP_CoreCopy.shader:81` → `require msaatex`). `metal_problems = 0` (no `exclude_renderers metal`),
no stage pragmas, no include-file pragma problems.

### 6. Spine 4.2 atlas/skeleton/material/shader chain audit (D2, confirmed)

| State | Status (`--check` exit) | Non-stub shaders | Local includes | Chain errors | Shader blockers | Warnings |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| New export baseline | `CHAIN_PASS_SHADER_BLOCKED` (2) | 0/6 | 0/5 | 0 | 27 | 3 |
| Owner overlay (new) | `CHAIN_PASS_SHADER_BLOCKED` (2) | 6/6 | 5/5 | 0 | 1 | 3 |
| Owner overlay + embedded packages | `PASS` (0) | 6/6 | 5/5 | 0 | 0 | 3 |
| Owner overlay + fresh vendor | `PASS` (0) | 6/6 | 5/5 | 0 | 0 | 3 |
| Old export baseline / owner overlay | `CHAIN_PASS_SHADER_BLOCKED` (2) | 0/6 / 6/6 | 0/5 / 5/5 | 0 / 0 | 27 / 1 | 3 / 3 |

- Chain facts (identical across new/old and baseline/overlay): 13 Spine 4.2.43 skeletons, 13 atlas assets,
  13 atlas text files (all used), 13 pages, 557 regions, 19 Spine materials (13 `Spine/Skeleton`, 2
  `Spine/Blend Modes/Skeleton PMA Multiply`, 4 `Spine/SkeletonGraphic` variants), 15 materials bound (13 atlas
  page materials + 2 `blendModeMaterials` multiply materials on `cut_face2` / `cut_face2_0`), 4 unattached
  materials, 18 scene `skeletonDataAsset` field refs, 0 chain errors.
- Overlay: 6/6 Spine shaders are non-stub, byte-identical to the upstream Spine 4.2 reference, 6/6 property
  contracts match, 5/5 local `.cginc` includes present and sha256-matched. Only shader blocker before embedding
  is `Spine-Common.cginc` including `Packages/com.unity.render-pipelines.core/ShaderLibrary/Color.hlsl`;
  embedding core package clears it (`PASS`). All 19 Spine materials carry
  `_InvalidKeywords: [_USE8NEIGHBOURHOOD_ON]` (material metadata note, not a blocker).
- Warnings (3, non-blocking): (a) `cut_face2_Material_0.mat` binds `Assets/Texture2D/cut_face2_0.png`, a
  byte-identical duplicate of page PNG `cut_face2.png` (sha256 `d8281b697bbb...`); (b) `Onani.png` is
  proportionally pre-scaled 0.5020x from atlas page size 4080x528 to 2048x265 at maxTextureSize 2048 (normalised
  UVs remain valid); (c) `cut_4.png` wrap mode Repeat (0) where Clamp (1) is expected to avoid edge bleed.

## Changes

All additions are under `taming/assets/agent50_shader_prereq_audit/` plus this report. Nothing was changed in
`taming/project`, `Assets/Shader`, `Assets/Material`, the owner overlay branch, `tam04`'s manifest, `bin/**`, or
other agents' files. No raw game assets, DLLs, media, zips, or vendored Unity `.hlsl` bodies are committed.

| Path (under `repo/`) | Bytes | Description |
| --- | ---: | --- |
| `taming/assets/agent50_shader_prereq_audit/tam05_shader_audit.py` | 86,479 | Independent overlay (`overlay`) and compile-prerequisite (`prereq`) audit; comment/guard-aware include scanner with inactive non-iOS branch tracking; embedded-file verification; duplicate GUID / orphan `.meta` checks; ShaderGraph name contract and `ScriptedImporter` meta check; material keyword fix check; pragma/Metal audit; fallback resolution. |
| `taming/assets/agent50_shader_prereq_audit/spine_chain_audit.py` | 45,090 | Spine 4.2 chain audit: upstream ref manifest comparison, include closure, skeleton JSON/atlas/PNG/material/scene reference checks. |
| `taming/assets/agent50_shader_prereq_audit/vendor_urp_core_shader_only.py` | 20,864 | Self-contained vendoring script with embedded CRLF `package.json` texts and all 127 sha256 pins; `--project <dir>` fetches/verifies, `--check` verifies offline. |
| `taming/assets/agent50_shader_prereq_audit/test_tam05_audit.py` | 40,273 | 31 synthetic-project tests covering both audit scripts. |
| `taming/assets/agent50_shader_prereq_audit/upstream_reference_manifest.json` | 5,687 | Derived upstream sha256/include manifest (Spine 4.2 CGIncludes, TMP 3.2.0-pre.15 cginc, 8 classic TMP shader hashes). |
| `taming/assets/agent50_shader_prereq_audit/recommended_manifest_additions.json` | 86,394 | Recommendation-only payload for owner/tam04/integrator: package `package.json` texts, 127 file entries (path, bytes, sha256, source URL, reachability), totals, vendor script spec, before/after verification, remaining blockers/options, pragma + SRP settings findings, TMP material-graph usage, plugin DLL inventory. |
| `taming/assets/agent50_shader_prereq_audit/README.md` | 6,091 | Inventory, quickstart commands, status matrix, embedded subset table. |
| `taming/assets/agent50_shader_prereq_audit/evidence/*.json` | 1,488,106 | 10 trimmed evidence files (`overlay_owner_b4bf4545_new/old/new_with_embedded_pkg`, `prereq_new_export_baseline`, `prereq_owner_b4bf4545_new/new_with_embedded_pkg`, `spine_chain_new_export/owner_overlay/owner_overlay_with_embedded_pkg`, `srp_asset_reference_scan`) + `evidence_index.json` with byte sizes/sha256 and old/fresh run summaries. |
| `reports/helpers/tam05-agent-50.md` | this file | Helper report. |

## Verification

Environment: Windows RDP, Python 3.12.10 (`C:\hostedtoolcache\windows\Python\3.12.10\x64\python.exe`), stdlib only.
Scripts run from `C:\dgps4-a50\repo`.

Unit tests:

```powershell
cd C:\dgps4-a50\repo\taming\assets\agent50_shader_prereq_audit
python -m unittest test_tam05_audit
# Ran 31 tests in 0.240s
# OK
```

Enhancements made while testing/fixing bugs found during this slice:

- Comment/guard-aware include scanning now ignores `#include` in comments and in non-iOS (`SHADER_API_GAMECORE/XBOXONE/PS4/PS5/PSSL/SWITCH/...`) and optional (`HAVE_VFX_MODIFICATION`, `ENABLE_VFXGRAPH`) branches; inactive includes are reported per root and not counted unresolved.
- If `Packages/<pkg>/` exists, includes must resolve to actual embedded files; a missing file is unresolved rather than silently accepted via manifest.
- Package closure recurses into resolved package files; package-level unresolved counts/totals added.
- Duplicate GUIDs and orphan `.meta` files are structural errors.
- ShaderGraph name contract + `ScriptedImporter` script GUID (`625f186215c104763be7675aa2d941aa`) checks; JSON-in-`.shader` masquerade detection.
- Spine audit: material `_MainTex` may bind a byte-identical duplicate page texture with a warning; stub-shader bindings count as shader blockers, not chain errors.

Vendor script (127 files, 3 packages) and reproducibility:

```powershell
python taming\assets\agent50_shader_prereq_audit\vendor_urp_core_shader_only.py --project C:\taming\candidate_pkg --check
# vendor_pkg_check: verified=127 written=0 failures=0        (exit 0)

# fresh copy of C:\taming\candidate_new (no embedded packages):
python taming\assets\agent50_shader_prereq_audit\vendor_urp_core_shader_only.py --project C:\taming\candidate_fresh
# vendor_pkg_vendor: verified=0 written=127 failures=0      (exit 0)
python taming\assets\agent50_shader_prereq_audit\vendor_urp_core_shader_only.py --project C:\taming\candidate_fresh --check
# vendor_pkg_check: verified=127 written=0 failures=0       (exit 0)
# Packages/ tree comparison candidate_pkg vs candidate_fresh: 128 files, identical sha256 = True
```

Overlay and prerequisite audits (`--require-material-fix` used for overlay; exit codes with `--check`: overlay 1 =
structural failure, 2 = structural pass/prereqs blocked; prereq 1 = BLOCKED):

```powershell
python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py overlay --baseline C:\taming\pristine_new --candidate C:\taming\candidate_new --ref C:\taming\ref --require-material-fix --check
# overlay: STRUCTURAL_PASS_PREREQ_BLOCKED structural=PASS prereqs=BLOCKED logical=59 stubs_left=0 errors=0 missing_local_includes=0 missing_packages=4   (exit 2; same on C:\taming\candidate_old vs old_pristine)

python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py overlay --baseline C:\taming\pristine_new --candidate C:\taming\candidate_pkg --ref C:\taming\ref --require-material-fix --check
# overlay: STRUCTURAL_PASS_PREREQ_BLOCKED structural=PASS prereqs=BLOCKED logical=59 stubs_left=0 errors=0 missing_local_includes=0 missing_packages=2   (exit 2; fresh-vendor candidate identical)

python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py prereq --project C:\taming\pristine_new --ref C:\taming\ref --check
# prereq: BLOCKED blockers=4 shaders=59 stubs=59 missing_packages=['com.unity.render-pipelines.core', 'com.unity.render-pipelines.high-definition', 'com.unity.render-pipelines.universal', 'com.unity.shadergraph'] expected_missing_local_includes=8   (exit 1)

python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py prereq --project C:\taming\candidate_new --ref C:\taming\ref --check
# prereq: BLOCKED blockers=3 shaders=56 stubs=0 missing_packages=[core, high-definition, universal, shadergraph] expected_missing_local_includes=0   (exit 1; 160 unresolved includes)

python taming\assets\agent50_shader_prereq_audit\tam05_shader_audit.py prereq --project C:\taming\candidate_pkg --ref C:\taming\ref --check
# prereq: BLOCKED blockers=2 shaders=56 stubs=0 missing_packages=['com.unity.render-pipelines.high-definition', 'com.unity.shadergraph'] expected_missing_local_includes=0   (exit 1; project_unresolved_includes=0)
```

Spine chain audit (slice D2):

```powershell
python taming\assets\agent50_shader_prereq_audit\spine_chain_audit.py --project C:\taming\pristine_new --ref C:\taming\ref --json C:\taming\out\spine_new.json --check
# spine_chain: CHAIN_PASS_SHADER_BLOCKED shaders=0/6 non_stub includes=0/5 skeletons=13 atlases=13 pages=13 regions=557 spine_mats=19 bound=15 chain_errors=0 shader_blockers=27 warnings=3   (exit 2)

python taming\assets\agent50_shader_prereq_audit\spine_chain_audit.py --project C:\taming\candidate_new --ref C:\taming\ref --check
# spine_chain: CHAIN_PASS_SHADER_BLOCKED shaders=6/6 non_stub includes=5/5 skeletons=13 atlases=13 pages=13 regions=557 spine_mats=19 bound=15 chain_errors=0 shader_blockers=1 warnings=3   (exit 2)
#   BLOCKER: Spine shader package include requires com.unity.render-pipelines.core (not declared/embedded)

python taming\assets\agent50_shader_prereq_audit\spine_chain_audit.py --project C:\taming\candidate_pkg --ref C:\taming\ref --check
# spine_chain: PASS shaders=6/6 non_stub includes=5/5 skeletons=13 atlases=13 pages=13 regions=557 spine_mats=19 bound=15 chain_errors=0 shader_blockers=0 warnings=3   (exit 0)
# same PASS (exit 0) for C:\taming\candidate_fresh; candidate_old CHAIN_PASS_SHADER_BLOCKED (exit 2)
```

Evidence integrity: `evidence/evidence_index.json` lists 10 files with bytes + sha256; checked all 10 on disk
(`files 10 bad []`). Scene hashes computed directly with `Get-FileHash -Algorithm SHA256` on the four
`Assets/Scenes/MassageRoom.unity` files.

Failures / limitations observed:

- No Unity editor invocation was possible on this RDP (no editor/license evidence): compile/prereq results are
  static, not Unity-verified; the embedded-shader-only package resolution behavior is a hypothesis until an
  editor import log exists.
- GitHub API for `Unity-Technologies/Graphics` returned 404 from the VM; fetching used
  `raw.githubusercontent.com/Unity-Technologies/Graphics/6000.0/staging/Packages/<pkg>/<rel>` and verified sha256.
- HDRP + ShaderGraph packages were not provisioned (deliberate: option A recommended; option B unverified).
- Owner overlay graph filenames are flattened (3 warnings); rename fix is in agent-45's branch and not in
  `b4bf4545` as audited here.
- The `tam04` manifest inspected (`agent-56/tam04` @ `a794459a...`) contains only baseline metadata and 34
  `com.unity.modules.*` entries; no package recommendation was applied to it.

## Handoff / Next steps

1. **Apply the shader-only embedded packages (owner/integrator, before Unity import):** run
   `python taming\assets\agent50_shader_prereq_audit\vendor_urp_core_shader_only.py --project <tam04/overlay project>`
   (or copy the 127 sha256-pinned files from `recommended_manifest_additions.json` into
   `Packages/{com.unity.render-pipelines.core,com.unity.render-pipelines.universal,com.unity.render-pipelines.universal-config}`).
   Do **not** add `com.unity.render-pipelines.core`/`universal` to `Packages/manifest.json` as registry
   dependencies: the project's 24 precompiled plugin DLLs collide with package asmdef names. Confirm on first
   Unity import that shader-only embedded folders resolve includes without `.meta` (hypothesis above).
2. **Fix graph names (integrate agent-45's rename or equivalent):** rename the 3 `.shadergraph` files to
   `TMP_SDF-URP Lit.shadergraph`, `TMP_SDF-HDRP LIT.shadergraph`, `TMP_SDF-HDRP UNLIT.shadergraph`
   (`Assets/Shader/`), keep GraphData `m_Path=TextMeshPro/SRP`, keep `.meta` GUIDs and ScriptedImporter script
   GUID `625f186215c104763be7675aa2d941aa`. Re-run `tam05_shader_audit.py overlay ...` and expect
   `graph_name_contract_mismatches=0`.
3. **Resolve HDRP/ShaderGraph policy (owner decision):** Option A (recommended) — record the 3 TMP SRP graph
   assets and 6 SRP materials as documented PENDING (deferred, assets not deleted); Option B — provision full
   ShaderGraph 17.0.4 + HDRP 17.0.4 packages, validate against the 24 plugin DLLs, then re-run the audits and
   expect `prereq: PASS`.
4. **Real Unity verification (next blocking step):** run Unity 6000.0.85f1 batchmode import on the overlaid
   project (host/macOS CI) with the embedded packages, capture `Editor.log` shader compiler errors/warnings for
   the 59 replaced shaders, and build/run iOS Metal target. Re-run `tam05_shader_audit.py prereq --project
   <project> --ref <ref> --check` and `spine_chain_audit.py --project <project> --ref <ref> --check` against the
   imported project; both should report `PASS` (once HDRP/ShaderGraph are resolved or deferred per policy).
5. **Optional Spine cleanups (non-blocking):** set `cut_4.png` wrap mode to Clamp; note `Onani.png` 0.5020x
   proportional pre-scale is benign; `cut_face2_Material_0.mat` binds a byte-identical duplicate
   `cut_face2_0.png` (canonicalise to `cut_face2.png` if desired).
6. **Cross-references:** agent-25 (TMP/GUID fixes), agent-41 (material keyword contract/fix), agent-45 (graph
   rename + slice/full gate), agent-35 (URP post-process/GlobalSettings findings), owner `reports/taming/tam05.md`.
   Evidence files in `evidence/` are trimmed copies of the full local JSON outputs (`C:\taming\out\*.json` on
   agent-50 RDP); `recommended_manifest_additions.json` is recommendation-only and does not modify tam04.
