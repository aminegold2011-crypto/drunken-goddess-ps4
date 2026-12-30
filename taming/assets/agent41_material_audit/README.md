# tam05 material keyword / property audit (helper agent-41, subtask C)

Deterministic, standard-library-only audit and repair tooling for all 54 materials
in the Taming Unity export, checked against the real upstream `Properties` and
explicit shader keywords of the 59 shaders they reference.

No original game material, texture, font, DLL, or upstream shader body is copied
into this directory. `shader_contract.json` stores only derived metadata
(property names/categories, keyword names, source ids, SHA-256 hashes).

## Files

| File | Purpose |
| --- | --- |
| `material_audit.py` | Main audit + patch CLI. `--check` exits non-zero on keyword misclassification or hard errors; `--apply` rewrites only `m_ValidKeywords` / `m_InvalidKeywords`; `--out FILE` writes full JSON evidence. |
| `shader_contract.json` | Derived contract for all 59 shaders: category, source id + SHA-256, declared keywords, property names/types/categories. Built from upstream sources. |
| `build_contract.py` | Regenerates `shader_contract.json` from a UnityProject + upstream source dirs (paths on agent-52 in the report). |
| `urp_source_map.tsv` | Maps the 40 URP/Core/ShaderGraph stub files to package-relative upstream source paths. |
| `evidence_before_patch.json` | Baseline audit of the prepared project (one keyword fix pending). |
| `evidence_after_patch.json` | Audit after `--apply` on a copy (zero keyword fixes remaining, zero errors). |
| `test_material_audit.py` | 5 unit + synthetic-project tests (parsers, BOM/CRLF preservation, idempotency, error exit). |
| `manifest.json` | SHA-256 + byte size of every file here, baseline counts, patch target hashes. |

## Usage

```powershell
# 1. Audit (read-only). Exit 1 = keyword fixes pending or hard errors found.
python taming\assets\agent41_material_audit\material_audit.py `
  --project C:\taming\full\taming\ExportedProject `
  --out C:\taming\work\agent41_material_audit.json

# 2. Apply the keyword-list normalization (idempotent; only m_ValidKeywords /
#    m_InvalidKeywords lines change; no other byte is touched).
python taming\assets\agent41_material_audit\material_audit.py `
  --project C:\taming\full\taming\ExportedProject --apply `
  --out C:\taming\work\agent41_material_audit_after.json

# 3. Re-check (exit 0 when no keyword fix remains and no errors).
python taming\assets\agent41_material_audit\material_audit.py `
  --project C:\taming\full\taming\ExportedProject --check

# Unit / synthetic-project tests
python -m unittest discover -s taming\assets\agent41_material_audit -p "test_*.py" -v
```

The script works before or after the tam05 owner replaces the export stubs with
real shader bodies: it resolves each material's `m_Shader` GUID through the
project `.shader.meta` files to the shader name, then uses the committed
contract. The `//DummyShaderTextExporter` marker is reported as informational
only (expected to be absent after real shaders are integrated).

## Contract provenance

`shader_contract.json` schema `agent41-tam05-shader-contract/1` covers 59 shaders
(40 URP/Core/ShaderGraph + 6 Spine + 8 TMP classic + 3 TMP SRP graphs = 57
upstream shaders, plus 2 custom UI shaders using the stub-only contract):

| Category | Count | Upstream source |
| --- | --- | --- |
| `unity_urp` | 40 | Unity 6000.0.85f1 BuiltInPackages: URP 17.0.4, Core RP 17.0.4, ShaderGraph 17.0.4 (`.shader` sources) |
| `spine` | 6 | `EsotericSoftware/spine-runtimes` branch 4.2 commit `0cc0803ea7003a51a1939b87262c8bedb4986494`, spine-unity 4.2 shaders |
| `tmp` | 8 | `com.unity.textmeshpro` 3.2.0-pre.15 `Assets/TextMesh Pro/Shaders/*.shader` |
| `tmp_srp` | 3 | `com.unity.textmeshpro` 3.2.0-pre.15 `*URP*/HDRP*.shadergraph` (concatenated-JSON `.shadergraph` files) |
| `custom` | 2 | `UI/HeartSaturation`, `UI/Multiply`: no upstream source; original export-stub `Properties` (9 properties each legacy UI base set) |

Per-shader `source_id` and `source_sha256` are in `shader_contract.json`.
TMP tarball: `com.unity.textmeshpro-3.2.0-pre.15.tgz`, SHA-256
`31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940`.

* `declared_keywords` = explicit tokens from `#pragma multi_compile`,
  `#pragma multi_compile_local`, `#pragma shader_feature`,
  `#pragma shader_feature_local` (including `_vertex`/`_fragment` variants),
  skipping `_`/`__` placeholders, plus built-in shortcut keywords
  `INSTANCING_ON` (`multi_compile_instancing`) and `FOG_EXP/FOG_EXP2/FOG_LINEAR`
  (`multi_compile_fog`).
* TMP SRP `.shadergraph` graphs have `"m_Keywords": []` and zero
  `ShaderKeyword` objects; their Boolean properties (`_BevelType`, `_OutlineMode`)
  are plain float properties, not keywords.
* Spine `_USE8NEIGHBOURHOOD_ON` is a `[MaterialToggle]` Property attribute, not a
  `#pragma` keyword in Spine 4.2 shaders.
* `TextMeshPro/SRP/TMP_SDF-URP Lit` contract properties = 35 shadergraph
  properties + the 5 generated/global properties the original stub recorded
  (`_QueueControl`, `_QueueOffset`, `unity_Lightmaps`, `unity_LightmapsInd`,
  `unity_ShadowMasks`). All other 56 upstream shaders have stub Properties
  identical to upstream (`stub_only_properties` and
  `reference_only_properties` are empty).

## Cleanup rules established

* **R1 keyword membership (implemented by `--apply`).** A material keyword is
  valid iff the referenced real shader declares it; otherwise it belongs in
  `m_InvalidKeywords`. Only list membership is corrected, preserving the enabled
  keyword set (union of valid + invalid). Order of surviving entries is
  preserved. Never add or delete an enabled keyword.
* **R2 stale saved properties (leave untouched).** Keys in `m_SavedProperties`
  not declared in the shader `Properties` block are stale leftovers from earlier
  shaders (Standard/URP/HDRP/full TMP). Unity ignores them at render time and
  they record original material provenance. Do not prune them in a compile/
  render repair; only a deliberate material re-author should remove them.
  Baseline: 29 materials, 916 stale property entries (TMP SRP/HDRP materials and
  TMP Mobile materials account for most).
* **R3 absent declared properties (no patch).** A few TMP SRP materials omit
  `_FaceTex_ST` / `_OutlineTex_ST` (10 entries across 6 materials). Shader
  defaults apply, and `_ST` vectors are represented by `m_TexEnvs` scale/offset
  when used. Informational only.
* **R4 custom UI shaders (do not fabricate properties).**
  `UI/HeartSaturation` and `UI/Multiply` have no upstream source and no known
  original compiled shader. Their export-stub `Properties` are the contract.
  `HeartObedience_Mat.mat` and `MultiplyMaterial.mat` carry legacy UI leftovers
  (`_EnableExternalAlpha`, `_ZWrite`; color `_RendererColor`). Do not add those
  to the reconstructed shaders without original-shader evidence; Unity ignores
  the saved extras.
* **R5 Spine toggle.** All 15 Spine materials correctly keep
  `_USE8NEIGHBOURHOOD_ON` in `m_InvalidKeywords`.
* **R6 TMP SRP keywords.** All 3 TMP SRP shadergraphs declare zero keywords, so
  the HDRP/URP keywords found in their materials (`GLOW_ON`, `UNDERLAY_ON`,
  `_ALPHATEST_ON`, `_DOUBLESIDED_ON`, `_SURFACE_TYPE_TRANSPARENT`,
  `_DISABLE_DECALS`, `_DISABLE_SSR_TRANSPARENT`, `_ENABLE_FOG_ON_TRANSPARENT`)
  correctly remain invalid. Do not add `#pragma` keyword blocks to the graphs to
  “honor” them.

## Baseline result (54 materials, 59 shaders)

```
materials=54 shaders(ref)=20 stubs=59 kw_changes=1 stale_mats=29 stale_props=916
absent_props=10 type_mismatch=0 tex_refs=58/58 unresolved_tex=0 missing_tex_files=0
```

* 54/54 materials resolve `m_Shader` to a project shader file and contract entry
  (20 distinct shaders referenced; 39 stubs unreferenced).
* 58/58 non-null material texture references resolve to existing project assets;
  0 unresolved texture GUIDs, 0 missing files, 0 duplicate GUID `.meta` entries.
* 0 property category mismatches (Color/Vector in `m_Colors`, Float/Int in
  `m_Floats`/`m_Ints`, textures in `m_TexEnvs`).
* 59/59 shader files still carry `//DummyShaderTextExporter` in the baseline.

### The single required material fix

`Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat`
(`TextMeshPro/Distance Field`, shader GUID
`50d6018bc6f8d8b43841eb47ede59fc9`):

```
  m_ValidKeywords:
  - BEVEL_ON
  - GLOW_ON
-  - OUTLINE_ON
  - UNDERLAY_ON
-  m_InvalidKeywords: []
+  m_InvalidKeywords:
+  - OUTLINE_ON
```

Evidence: upstream 3.2.0-pre.15 `TMP_SDF.shader` lines 118-123 declare only
`BEVEL_ON`, `UNDERLAY_ON`/`UNDERLAY_INNER`, `GLOW_ON`, `UNITY_UI_CLIP_RECT`,
`UNITY_UI_ALPHACLIP`. There is no `OUTLINE_ON` variant anywhere in that shader;
outline is controlled unconditionally by `_OutlineWidth` (material value `0.219`,
used at shader lines 194 and 261). Moving `OUTLINE_ON` to `m_InvalidKeywords`
therefore changes no rendered pixels (same enabled variant as before); it only
corrects stale metadata.

* Before SHA-256: `ffbf348e90745bf33cbbb2c892de219015cf4930a6b01956a8cf66a23660e91a`
  (3264 bytes)
* After SHA-256: `37b70fce02c8f3f27ff05b5426ef0a20a74ba6ee7731aea75743462ba36e7e55`
  (3261 bytes)
* Only these keyword lines change; byte-for-byte identical from
  `m_LightmapFlags:` onward.

## Verification performed by agent-41

1. `python -m unittest discover -s taming/assets/agent41_material_audit -p "test_*.py" -v`
   -> 5 tests OK (including BOM + CRLF material round-trip and idempotent
   `--apply`; synthetic project has a stale float and a missing-texture error
   check).
2. Fresh copy of prepared `Assets/` (7115 files) at `C:\taming\test_apply`:
   * `--check`: exit 1, printed the one patch above.
   * `--apply`: exit 0, `APPLIED files=1; remaining kw_changes=0; errors=0`.
   * `--check` again: exit 0.
   * Tree diff before vs after: exactly 1 file changed, 7115/7115 file set
     identical; all other 53 materials and 59 shaders untouched.
   * Second `--apply`: `APPLIED files=0`; file hash unchanged (idempotent).
3. Baseline evidence JSON generated from the prepared project (same export as
   agent-52's `C:\taming\full\taming\ExportedProject`; spot-checked
   `MultiplyMaterial.mat` SHA-256 `b3bb26ef179b9e4d7adcf6d01bdfc506b2dc9554c8a05fe6e77e79bf6a460720`
   matched on both).

## Limitations

* Static audit only; it does not compile shaders, run Unity, or validate the
  reconstructed body of `UI/HeartSaturation`/`UI/Multiply`, nor the quality of the
  upstream source chosen for each stub. Shader replacement/compilation is covered
  by the owner (subtask A/other helpers).
* TMP font assets/source-font/atlas links and Spine `.atlas` page references are
  asset-graph checks outside this material audit (subtask D); material `_MainTex`
  GUID resolution to those atlas textures is verified here (58/58).
* `build_contract.py` needs the upstream source trees on disk and is only required
  to rebuild `shader_contract.json`; audit/patch use the committed contract.
