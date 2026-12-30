# tam05 — Taming: repair shaders, dummy shader stubs, materials and GUID references

## Summary

Delivered a text-only, deterministic rendering-asset repair overlay for the Taming
Massage Parlor Unity 6000.0.85f1 iOS export under `taming/assets/`:

* all **59** `DummyShaderTextExporter` stubs replaced with upstream sources
  (40 URP/Core/ShaderGraph, 6 Spine 4.2, 8 TMP Essential 2.0 classic shaders, 3 TMP
  3.2.0-pre.15 SRP `.shadergraph` assets) plus **2 reconstructed** game-specific UI
  shaders (`UI/HeartSaturation`, `UI/Multiply`);
* **11** missing include/support files and **11** support `.meta` files, closing the
  relative include graph (25 relative includes, 0 unresolved);
* **7** material patches (6 TMP SRP materials `m_Shader.fileID` `4800000` →
  `-6465566751694194690`; 1 TMP keyword move `OUTLINE_ON` valid → invalid in
  `LiberationSans SDF - Metalic Green.mat`, matching agent-41's audit);
* conditional prune of the **2** unresolved debug `MonoBehaviour` docs in
  `Assets/Scenes/MassageRoom.unity` (comp 1108 `ActionOrder` / script
  `dbbf95a7d8276e45c738f588a71798c2`; comp 1388 `Debug` / script
  `b59dea4edaf6998877c99268e575505e`), leaving 0 unresolved YAML GUID references.

The overlay is applied by `taming/assets/apply_tam05.py`, not by raw copy.  It is
portable across AssetRipper re-exports with regenerated GUIDs: material patches are
semantic and GUID-preserving, the 3 `.shadergraph.meta` files inherit the target
project's stub GUID, and the scene prune is GUID-independent.  Verified statically on
both the base export (run `52746669712`, artifact `18239028385`) and the new export
(run `52768422933`, artifact `18249570915`): apply twice (second run 0 writes) and
`verify_overlay.py` **16/16 PASS** on each; unit tests **14/14 OK**.

Unity batchmode import/compile/render on Unity 6000.0.85f1 is **PENDING (blocker)**:
no Unity editor/license is available on this host and `Packages/manifest.json` still
lacks the URP/Core/ShaderGraph/TMP/Spine packages (tam04/agent-50 scope).  The two UI
shader bodies are explicit reconstructions, not recovered original bytecode.

## Findings

### Confirmed baseline state (base export, 7,134 files, 399,235,670 bytes)

* `Assets/Shader/` held 59 `.shader` stubs, all containing
  `//DummyShaderTextExporter`, each with a `.meta`; 0 project duplicate GUIDs
  (3,552 unique metas).  Stub map: `C:\taming\a52-work\stubs.json`; all 59 names and
  GUIDs are preserved in `tam05_manifest.json` `stubs[]`.
* Full YAML reference scan: 9,277 GUID references, exactly 2 unresolved, both scene
  components above; after prune 9,275 references and 0 unresolved.
* 54 materials: all 54 `m_Shader` GUIDs resolve; 58 non-null `m_Texture` references
  all resolve to existing assets; 6 TMP SRP materials referenced their stub with
  `fileID: 4800000`, but the upstream TMP SRP assets are `.shadergraph` whose main
  `Shader` sub-asset is `-6465566751694194690` (ScriptedImporter `AddObjectToAsset`).
* `LiberationSans SDF - Metalic Green.mat` had `OUTLINE_ON` in `m_ValidKeywords`;
  `TMP_SDF.shader` (TextMeshPro/Distance Field) has no `OUTLINE_ON` pragma (outline
  is unconditional via `_OutlineWidth: 0.219`).  Agent-41's independent audit
  (`taming/assets/agent41_material_audit/`) produced the identical transform
  (`ffbf348e...` → `37b70fce...`), cross-checked in `build_overlay.py`.
* `MassageRoom.unity` base SHA-256
  `68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0`
  (875,343 bytes).  Both unresolved components are header-only (`serialized_fields:
  []`, `component_ref_count: 1`, `other_ref_count: 0`, `removal_safe: true`); classes
  hinted `MassageDebugTool` / `LanguageDebugSwitcher` from `export.log` (stripped
  debug scripts, absent from the decompiled assembly).  Independent agent-25 prune
  produced the same post-prune SHA-256 `1aff2de2...` (874,596 bytes).

### Confirmed upstream provenance

* **URP/Core/ShaderGraph 17.0.4** (Unity 6000.0.85f1 built-ins): 40 source files match
  stub shader names; sampled files are byte-identical to
  `Unity-Technologies/Graphics` branch `6000.0/staging`.  Their `.shader` bodies are
  emitted unchanged.
* **Spine 4.2** (commit `0cc0803ea7003a51a1939b87262c8bedb4986494`): 6 shaders + 4
  CGIncludes fetched/verified; CRLF/BOM normalised to LF by repo text policy; bodies
  otherwise unchanged.
* **TMP Essential Resources 2.0 / TMP 3.2.0-pre.15**: 39 asset+meta entries
  (`ess32`) byte-identical to the official package tarball (SHA-256 recorded in
  manifest `upstream_sources.tmp.tarball_sha256`).  3 SRP graphs are
  `TextMeshPro/SRP/TMP_SDF-HDRP LIT`, `... UNLIT`, `... URP Lit`; 10
  `m_FunctionSource` refs per graph resolve to `SDFFunctions.hlsl` GUID
  `96de908384869cd409c75efa351d5edf` (new support meta added).  TMP support files:
  `SDFFunctions.hlsl`, `TMPro.cginc`, `TMPro_Mobile.cginc`, `TMPro_Properties.cginc`,
  `TMPro_Surface.cginc`.  The `.shadergraph` JSON is byte-identical to upstream (LF
  policy only), including upstream default texture references `8f586378...`
  (3 occurrences, default Texture2D slot) and `dda5bcb0...` (12 occurrences,
  unconnected SampleTexture2D default) that do not resolve in this project; they are
  upstream defaults, not material/project references, and existing materials override
  `_MainTex`.
* **URP SMA bridge**: `SubpixelMorphologicalAntialiasingBridge.hlsl` from
  `Unity-Technologies/Graphics` `6000.0/staging` closes the relative include used by
  the flattened `Hidden/Universal Render Pipeline/SubpixelMorphologicalAntialiasing.shader`.
* **New export GUID randomisation (confirmed)**: downloaded run `52768422933`
  artifacts `18249570915` (export `taming-unity-export.zip`, 271,248,264 B) and
  `18248389564` (scripts) into `C:\taming\export-new\`.  Compared with base:
  59/59 stub `.shader` bodies byte-identical; 54/54 `.mat` files equal after GUID
  normalisation (byte diffs are GUID-only); `MassageRoom.unity` equal after GUID
  normalisation (new baseline SHA-256
  `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`, 875,343 B);
  same 2 unresolved script GUIDs; all 3,553 project GUIDs regenerated (59 stub
  `.shader.meta` GUIDs all differ, e.g. URP Lit `e498015c...` → `6fcdda86...`).
  New tree has 7,194 files (97 new vs base: more scripts/DLL; 37 base-only files
  including `Assets/Editor/iOSBuild.cs`).  This drove the portable apply modes below.

### Reconstructed UI shaders (not recovered originals)

* `UI/HeartSaturation` (stub GUID base `cb43dff02dfb3bd459995912d4e0cb52`, new export
  `4523aca8debd76a4cb9ab104615bd50a`): Properties block verbatim from stub; body
  reconstructed as UGUI stencil/clip shader with luma lerp controlled by
  `_Saturation` (0 = greyscale, 1 = colour), `_Color * vertex color`.  Evidence:
  `Assets/Material/HeartObedience_Mat.mat` `_Saturation: 0`; decompiled
  `Reception.UI.StatusHeartsUI.cs:193-194` calls `SetFloat("_Saturation", ...)`.
* `UI/Multiply` (stub GUID base `4f09a98a02ed9fa4798104e9cb0ee32e`, new export
  `a2457dd20e8f7394d926c6c35aa25290`): Properties block verbatim from stub; body
  reconstructed as UGUI stencil/clip shader with `Blend DstColor Zero` (destination
  multiplied by source colour).  Evidence: `MultiplyMaterial.mat` `_Color` white;
  `Lobby.unity` full-screen `night` Image uses material
  `17e2b3d1eca49e14c9304967eb4d6603` with `m_Sprite: {fileID: 0}` and tint
  `(0.58431375, 0.627451, 0.7490196, 1)`; `MapManager.EnterNightMode()` /
  `SetLobbyForClosed` drives the night overlay.  Confidence: reconstruction from
  material/scene/script evidence; original shader bodies were not exported and no
  original bytecode was recovered.  Agent-35's independent bodies were not yet
  delivered at report time; agent-54 was asked to compare.

### Blockers / unverified

* **Unity 6000.0.85f1 batchmode import/compile/render/render-to-Metal** not run: no
  Unity editor/license on a52 (and none observed on peers 41/25/50/56).  Static
  verification cannot prove Unity imports ShaderGraph/URP/Metal or compiles the
  reconstructed UI shaders.
* **`Packages/manifest.json`** only lists built-in modules; URP/Core/ShaderGraph/TMP/
  Spine packages are missing.  The overlay assumes those packages are added by the
  package slice (tam04/agent-50); external package includes are not vendored.
* **TMP SRP HDRP graphs**: agent-50 flagged 2 HDRP TMP graphs need HDRP package or
  exclusion; this overlay restores upstream bytes and does not alter HDRP package
  dependency.
* **CI overlay integration**: the existing CI copy-only overlay cannot delete the 6
  replaced stub files or apply GUID-portable material/meta patches; it must call
  `taming/assets/apply_tam05.py --apply` (or equivalent).
* New export contains 69 `.cs` files without `.cs.meta` and script/IL repair issues
  outside tam05 scope (tam02/tam04); this overlay does not repair C# scripts.

## Changes

All committed artifacts are text under `taming/assets/` plus this report
(`reports/taming/tam05.md`):

* `taming/assets/build_overlay.py` — deterministic builder from
  `C:\taming\pristine` + `C:\taming\ref`; LF-normalises every emitted file, records
  raw source SHA-256 and LF overlay SHA-256, writes `tam05_manifest.json`, maps every
  stub to an issue/provenance, cross-checks agent-41 manifest, computes scene prune
  metadata (`expected_after_sha256` and GUID-normalised
  `expected_after_normalized_sha256`).
* `taming/assets/tam05_lib.py` — GUID scan, YAML reference scan, unresolved scene
  component analysis, safe conditional prune, LF normalisation, GUID-normalised
  scene hash, semantic `patch_material_text()`.
* `taming/assets/apply_tam05.py` — preflight-then-write applier (`--apply`; default
  dry-run), with conflict-abort-before-any-write; implements portable modes:
  `file` replacement/create, `guid_preserving_meta`, `semantic_material_patch`,
  conditional scene prune; idempotent.
* `taming/assets/verify_overlay.py` — 16 static checks (overlay integrity, 0 dummy
  stubs, 56 `.shader` + 3 `.shadergraph` = 59 assets, GUID resolution/uniqueness,
  shader names, TMP graph JSON/SDF function GUIDs, graph internal GUIDs, relative
  include closure, 54 material shader refs + fileID histogram, semantic material
  patches, Metalic Green keywords, 58 texture refs, UI material contracts, scene
  prune, 0 unresolved YAML GUID refs, UI shader contract, optional baseline tree
  diff).
* `taming/assets/test_tam05.py` — 14 stdlib unittest cases including manifest/overlay
  hashes, LF compliance, stub GUID preservation, material preimage/agent-41 match,
  synthetic scene prune (safe, resolved-script skip, serialized-field conflict, extra
  reference unsafe), synthetic mini-fixture apply/idempotency/conflict, and a
  randomized-GUID portable apply fixture (graph meta inherits target GUID, material
  semantic patch preserves unrelated GUIDs, wrong shader GUID conflicts without
  writes).
* `taming/assets/overlay/` — 91 files (LF, hashes in manifest), by manifest
  category: `urp_shader 40`, `spine_shader 6`, `tmp_classic_shader 8`,
  `tmp_shadergraph 3`, `ui_reconstructed 2`, `shadergraph_meta 3`,
  `patched_material 7`, `tmp_support_sdf 1`, `tmp_support 4`, `tmp_support_meta 5`,
  `urp_support 1`, `support_meta 6`, `spine_support 5`.  Support files live under
  `Assets/Shader`, `Assets/Shader/CGIncludes`, and `Assets/CGIncludes` as required by
  relative includes; the 7 patched material files and 3 graph metas are base-export
  renderings and must be applied through `apply_tam05.py`.
* `taming/assets/tam05_manifest.json` — manifest SHA-256
  `c2d34524db6a8db43c9f9525d023ef521db7ec08b36fd4c1711b8c660a324979`:
  `stubs[59]`, `files[91]` with `apply_mode`/hashes/provenance, `removed_files[6]`
  (3 stub `.shader` + 3 stub `.shader.meta`), `material_patches[7]`, `scene_patch`,
  `helper_agent41_material_check` (`matches_our_transform: true`,
  `our_after_sha256 == helper_after_sha256 == 37b70fce...`), `portability` note.
* `taming/assets/agent41_material_audit/` — helper agent-41 audit/evidence/contract
  copied intact (reference; used for deterministic cross-check).
* `taming/assets/README.md` — usage, portable-mode table, warning not to raw-copy
  `overlay/`, package/Unity limits.
* `reports/taming/tam05.md` — this report.

Per-issue mapping is in `tam05_manifest.json` `issue`/`provenance` fields:
`SHADER_STUB_URP_UPSTREAM` (40), `SHADER_STUB_SPINE_UPSTREAM` (6),
`SHADER_STUB_TMP_UPSTREAM` (8), `SHADER_STUB_TMP_SHADERGRAPH_UPSTREAM` (3),
`SHADER_STUB_UI_RECONSTRUCTED_*` (2), `SHADER_STUB_TMP_SHADERGRAPH_META_REMAP` (3),
`TMP_SUPPORT_*` (10), `URP_RELATIVE_INCLUDE_BRIDGE` (1), `SPINE_CGINCLUDE` (5),
`NEW_SUPPORT_META` (6), `MATERIAL_SHADERGRAPH_MAIN_FILEID` (6),
`MATERIAL_KEYWORD_OUTLINE_ON` (1), scene prune (2 docs).

## Verification

All commands run on `C:\dgps4-a52` (Windows, Python 3.12.10).  No game binaries or
raw media were committed; only text assets/scripts/licenses-free evidence.

### Build and unit tests

```text
python repo\taming\assets\build_overlay.py
overlay files written: 91 under C:\dgps4-a52\repo\taming\assets\overlay
removed stub files: 6; material patches: 7
categories: {'urp_shader': 40, 'spine_shader': 6, 'tmp_classic_shader': 8, 'tmp_shadergraph': 3, 'ui_reconstructed': 2}
agent-41 helper Metalic Green match: {... 'matches_our_transform': True}

python repo\taming\assets\test_tam05.py
Ran 14 tests in 0.085s
OK
```

### Base export apply (fresh copy of `C:\taming\pristine` → `C:\taming\patched-old`)

```text
python repo\taming\assets\apply_tam05.py --project C:\taming\patched-old   # dry-run exit 0
planned/current state: {"create": 28, "remove": 6, "replace": 63, "scene_prune": 1}
scene: ... before 68637c62... after 1aff2de2583932429017ff98372be5d4d83e30d0f8dc13332dbf27e1dae086d0 ...

python repo\taming\assets\apply_tam05.py --project C:\taming\patched-old --apply
applied: {"created": 28, "removed": 6, "scene_written": true, "semantic_materials": 7, "written": 91}

python repo\taming\assets\apply_tam05.py --project C:\taming\patched-old --apply   # second run
planned/current state: {"already_removed": 6, "unchanged": 91}
scene: {"already_patched": true, "kind": "scene_unchanged", "sha256": "1aff2de2...", ...}
applied: {"created": 0, "removed": 0, "scene_written": false, "semantic_materials": 0, "written": 0}
```

### Base export verify

```text
python repo\taming\assets\verify_overlay.py --project C:\taming\patched-old --baseline-project C:\taming\pristine
[PASS] overlay_integrity {"overlay_files": 91, "mismatches": []}
[PASS] dummy_shaders_replaced {"dummy_markers": 0, "shader_files_in_Assets_Shader": 56, "shadergraph_files_in_Assets_Shader": 3, "total_shader_assets_in_Assets_Shader": 59}
[PASS] stub_guid_preservation {"guid_mode": "base_guid_preserved", "base_guid_matches": 59, "stubs_resolved": 59, "duplicate_guid_count": 0}
[PASS] shader_names_match_stubs {"shader_names_found": 59, "mismatches": []}
[PASS] tmp_shadergraphs_and_half {"graphs": 3, "function_source_refs": {"96de908384869cd409c75efa351d5edf": 30}, "sdf_functions_guid_resolved": true}
[PASS] graph_internal_guid_refs {"resolved": {"96de...": 30}, "upstream_unresolved_defaults": {"8f58...": 3, "dda5...": 12}}
[PASS] relative_include_closure {"relative_includes": 25, "unresolved": [], "builtin_includes": 30, "external_package_includes": {"com.unity.render-pipelines.core": 87, "com.unity.render-pipelines.universal": 135}}
[PASS] material_shader_refs {"materials": 54, "fileID_histogram": {"-6465566751694194690": 6, "4800000": 48}, "unresolved": []}
[PASS] material_semantic_patches {"base_bytes_exact": true, "patches": 7, "problems": []}
[PASS] metalic_green_keywords {"valid_keywords": ["BEVEL_ON", "GLOW_ON", "UNDERLAY_ON"], "invalid_keywords": ["OUTLINE_ON"]}
[PASS] material_texture_refs {"nonnull_texture_refs": 58, "resolved": 58, "unresolved": []}
[PASS] ui_material_contracts {...}
[PASS] massage_room_scene_patch {"bytes": 874596, "sha256": "1aff2de2583932429017ff98372be5d4d83e30d0f8dc13332dbf27e1dae086d0", "unresolved_monobehaviours": 0, "removed_component_docs_gone": true, "normalized_after_sha256": "0f3d295e..."}
[PASS] yaml_guid_refs {"total_project_guid_refs": 9275, "unresolved_count": 0}
[PASS] ui_reconstructed_shader_contract {"heart_props_ok": true, "multiply_props_ok": true, "multiply_blend": "Blend DstColor Zero", "bodies_original_recovered": false}
[PASS] baseline_tree_diff {"added": 28, "removed": 6, "changed": 64, "unexpected_added": [], "unexpected_removed": [], "unexpected_changed": [], "missing_planned_*": []}
VERIFY PASS (16/16 checks) guid_mode=base_guid_preserved
```

### New export apply/verify (randomized GUIDs, `C:\taming\export-new\ext\taming\ExportedProject` → `C:\taming\patched-new`)

```text
python repo\taming\assets\apply_tam05.py --project C:\taming\patched-new --apply
planned/current state: {"create": 28, "remove": 6, "replace": 63, "scene_prune": 1}
scene: ... before e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9 after 0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e ...
applied: {"created": 28, "removed": 6, "scene_written": true, "semantic_materials": 7, "written": 91}

python repo\taming\assets\apply_tam05.py --project C:\taming\patched-new --apply   # second run
planned/current state: {"already_removed": 6, "unchanged": 91}
scene: {"already_patched": true, "kind": "scene_unchanged", "sha256": "0d956730...", ...}
applied: {"created": 0, "removed": 0, "scene_written": false, "semantic_materials": 0, "written": 0}

python repo\taming\assets\verify_overlay.py --project C:\taming\patched-new --baseline-project C:\taming\export-new\ext\taming\ExportedProject
...
[PASS] stub_guid_preservation {"guid_mode": "reexport_project_guids_preserved", "base_guid_matches": 0, "stubs_resolved": 59, "duplicate_guid_count": 0}
[PASS] tmp_shadergraphs_and_half {"graphs": [{"asset": "...TMP_SDF-HDRP LIT.shadergraph", "meta_ok": true, "project_guid": "e6420ccd8abdbd5498350958c47228b1"}, {"asset": "...TMP_SDF-HDRP UNLIT.shadergraph", "meta_ok": true, "project_guid": "c377a3cab4227c34895ddd22676675b1"}, {"asset": "...TMP_SDF-URP Lit.shadergraph", "meta_ok": true, "project_guid": "6fcdda86371d5994b91e1bd378aca5a5"}], "sdf_functions_guid_resolved": true}
[PASS] material_semantic_patches {"base_bytes_exact": false, "base_bytes_exact_required": false, "patches": 7, "problems": []}
[PASS] massage_room_scene_patch {"bytes": 874596, "sha256": "0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e", "matches_expected_after_sha256": false, "matches_expected_after_normalized_sha256": true, "unresolved_monobehaviours": 0, "removed_component_docs_gone": true, "reexport_pruned": true}
[PASS] yaml_guid_refs {"total_project_guid_refs": 9275, "unresolved_count": 0}
[PASS] baseline_tree_diff {"added": 28, "removed": 6, "changed": 64, "unexpected_added": [], "unexpected_removed": [], "unexpected_changed": []}
VERIFY PASS (16/16 checks) guid_mode=reexport_project_guids_preserved
```

### Selected before/after SHA-256 hashes

| Target | Base pre | Base post | New pre | New post |
| --- | --- | --- | --- | --- |
| `MassageRoom.unity` | `68637c62...` (875,343 B) | `1aff2de2...` (874,596 B) | `e0e3670c...` (875,343 B) | `0d956730...` (874,596 B) |
| `LiberationSans SDF - Metalic Green.mat` | `ffbf348e...` | `37b70fce...` | `2cb59fe8...` | `7e910e30...` |
| `Bangers SDF Logo - URP.mat` | `a79d75a4...` | `e1425132...` | `5a1a4404...` | `dce7f831...` |
| `UI_HeartSaturation.shader` | `9c9bd471...` (1,476 B) | `db30164a...` (3,857 B) | `9c9bd471...` | `db30164a...` |
| `UI_Multiply.shader` | `f8bdbc96...` (1,423 B) | `b17d27bd...` (3,621 B) | `f8bdbc96...` | `b17d27bd...` |
| `TMP_SDF-URP Lit.shadergraph` | absent | `e0148ce8...` (283,866 B) | absent | `e0148ce8...` |
| `TMP_SDF-URP Lit.shadergraph.meta` | absent | `781865e9...` (base GUID `e498015c...`) | absent | `7da3b5c5...` (new GUID `6fcdda86...`) |

### Helper-audit cross-check (caveat documented)

Running agent-41's `material_audit.py --check` on both patched trees outputs
`materials=54 shaders(ref)=17 stubs=56 kw_changes=0 stale_mats=23 stale_props=497
absent_props=0 type_mismatch=0 tex_refs=58/58 unresolved_tex=0 missing_tex_files=0`
and exits 1 with 6 `missing_shader_reference` errors.  That script only scans
`*.shader` files (`material_audit.py:233`) and therefore cannot see the 3 TMP SRP
`.shadergraph` assets now replacing their stubs; its keyword audit itself reports
`kw_changes=0` (Metalic Green fix applied) and texture refs 58/58.  `verify_overlay.py`
resolves all 6 shader GUIDs and fileIDs to those `.shadergraph.meta` assets (54/54
resolved, 6/6 `-6465566751694194690`).

## Handoff / Next steps

1. Branch `agent-52/tam05` is delivered with `taming/assets/` and this report; run
   `python repo\taming\assets\apply_tam05.py --project <project> --apply` in the
   pipeline (do not copy `overlay/` directly).  On base and new exports it produces
   the exact hashes above; conflicts abort with exit 1 before writing.
2. Independent verifiers: agent-50 (prereq/include/overlay), agent-54 (new-export
   apply + UI shader body comparison), agent-45 (new-export GUID/shader cross-refs
   and shadergraph migration), agent-25 (TMP/font/GUID + scene prune) should run
   against the pushed branch SHA.  Their scripts must use the dynamic target GUIDs
   and must not expect base-export `.shadergraph.meta` GUIDs on new export.
3. Package/manifest slice (tam04/agent-50): add URP/Core/ShaderGraph/TMP/Spine
   packages to `Packages/manifest.json` (and resolve HDRP graph need or exclude HDRP
   TMP graphs) before Unity import can be attempted.
4. Unity 6000.0.85f1 batchmode check on a machine with editor/license:
   `Unity -batchmode -quit -projectPath <patched project> -logFile <log>`; then iOS
   target import/compile and render smoke test on Metal/URP.  This is the remaining
   PASS gate for tam05 (currently PENDING, static verification only).
5. Agent-35 independent `UI/HeartSaturation` / `UI/Multiply` bodies: compare against
   delivered versions; any semantic difference must be reconciled before calling
   the UI shader repair final (currently labeled reconstructed, not recovered).
