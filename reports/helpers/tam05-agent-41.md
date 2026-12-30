# tam05 helper (agent-41) — Independent material keyword/property audit vs real shader contract

## Summary

Subtask **(C)**: independent audit of all 54 exported Taming materials against the
real upstream `Properties` and explicit `#pragma` keywords of the 59 shaders they
reference. Delivered deterministic, standard-library-only tooling + derived
contract + evidence under `taming/assets/agent41_material_audit/` on branch
`agent-41/help-tam05` (base main `b4cdd43`). No project `Shader/` or `Material/`
file was edited in the delivered branch, and no raw game/upstream binary or
source asset is committed.

Headline results on the prepared project (`C:\taming\UnityProject`, assembled by
`scripts/taming/prepare_project.py`: 331 scripts, 24 plugin DLLs, 9 scenes,
Unity 6000.0.85f1):

```
materials=54 shaders(ref)=20 stubs=59 kw_changes=1 stale_mats=29 stale_props=916
absent_props=10 type_mismatch=0 tex_refs=58/58 unresolved_tex=0 missing_tex_files=0
```

* **54/54** materials resolve `m_Shader` to a project shader and contract entry
  (20 distinct shaders referenced; 39 of 59 shader files unreferenced).
* **58/58** non-null material texture references resolve to existing assets; 0
  unresolved texture GUIDs, 0 missing texture files, 0 duplicate GUID `.meta`s.
* **0** property category mismatches (Color/Vector vs Float/Int vs Texture placement).
* **Exactly 1 material needs a keyword fix** (detail below); all other materials'
  `m_ValidKeywords`/`m_InvalidKeywords` already match real shader pragmas.
* **29 materials carry 916 stale saved properties** (left untouched by design,
  rule R2) and **6 TMP SRP materials omit 10 `_ST` properties** (harmless
  defaults, rule R3).

## Findings

### Contract built from real sources

`taming/assets/agent41_material_audit/shader_contract.json` (schema
`agent41-tam05-shader-contract/1`) covers 59 shaders: 40 Unity 6000.0.85f1
BuiltInPackages URP/Core/ShaderGraph 17.0.4 `.shader` sources, 6 Spine 4.2
shaders (`EsotericSoftware/spine-runtimes` branch 4.2 commit
`0cc0803ea7003a51a1939b87262c8bedb4986494`), 8 classic TMP `.shader` and 3 TMP
SRP `.shadergraph` from `com.unity.textmeshpro` 3.2.0-pre.15 (tarball SHA-256
`31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940`), plus 2
custom UI shaders (`UI/HeartSaturation`, `UI/Multiply`) whose export-stub
`Properties` are the only available contract. Each shader records `source_id`,
`source_sha256`, declared keywords, and property name/type/category; no upstream
shader body is copied. All 57 upstream shaders' stub Properties match upstream
except `TextMeshPro/SRP/TMP_SDF-URP Lit`, where the stub has 5 extra
generated/global properties (`_QueueControl`, `_QueueOffset`, `unity_Lightmaps`,
`unity_LightmapsInd`, `unity_ShadowMasks`) on top of the 35 graph properties.

### The single required fix

`Assets/Resources/fonts & materials/LiberationSans SDF - Metalic Green.mat`
(shader `TextMeshPro/Distance Field`, GUID `50d6018bc6f8d8b43841eb47ede59fc9`):

* Current: `m_ValidKeywords: [BEVEL_ON, GLOW_ON, OUTLINE_ON, UNDERLAY_ON]`,
  `m_InvalidKeywords: []`.
* Required: `m_ValidKeywords: [BEVEL_ON, GLOW_ON, UNDERLAY_ON]`,
  `m_InvalidKeywords: [OUTLINE_ON]`.
* Evidence: TMP 3.2.0-pre.15 `TMP_SDF.shader` pragmas at lines 118-123 declare
  only `BEVEL_ON`, `UNDERLAY_ON`/`UNDERLAY_INNER`, `GLOW_ON`,
  `UNITY_UI_CLIP_RECT`, `UNITY_UI_ALPHACLIP`. The shader never declares or tests
  `OUTLINE_ON`; outline is unconditional via `_OutlineWidth` (material `0.219`,
  used at lines 194 and 261). Enabled variant set is unchanged, so moving
  `OUTLINE_ON` to invalid has no visual effect; it corrects stale metadata.
* Before SHA-256 `ffbf348e90745bf33cbbb2c892de219015cf4930a6b01956a8cf66a23660e91a`
  (3264 bytes) -> after
  `37b70fce02c8f3f27ff05b5426ef0a20a74ba6ee7731aea75743462ba36e7e55` (3261 bytes).
  Only the two keyword blocks change; bytes from `m_LightmapFlags:` onward are
  identical.

### Cleanup rules (delivered in `material_audit.py` `CLEANUP_RULES` + README)

* **R1** keyword validity is decided solely by real `#pragma multi_compile` /
  `shader_feature` declarations (plus `multi_compile_instancing` ->
  `INSTANCING_ON`, `multi_compile_fog` -> `FOG_EXP`/`FOG_EXP2`/`FOG_LINEAR`).
  `--apply` only moves keywords between the two lists, never drops/adds enabled
  keywords, and is idempotent.
* **R2** stale saved properties (916 entries across 29 materials; concentrated in
  TMP SRP/HDRP materials, e.g. 100 stale keys in `Unity SDF - HDRP LIT - Bloom.mat`,
  and TMP Mobile materials) are ignored by Unity at runtime and are original
  material provenance. Do not prune them during the compile repair. Examples:
  4 `SkeletonGraphic*` materials retain Standard leftovers (`_Metallic`,
  `_Glossiness`, `_Mode`, `_SrcBlend`/`_DstBlend`, `_ZWrite`, `_Cutoff`, ...);
  TMP Mobile materials retain full-SDF `_Bevel*`/`_Glow*`/`_Ambient`/`_Diffuse`;
  `Sprite-Lit-Default.mat` retains `_Flip` and `_RendererColor` colors.
* **R3** `_FaceTex_ST`/`_OutlineTex_ST` missing from 6 TMP SRP materials (10
  keys) is valid; defaults apply and `_ST` lives in `m_TexEnvs` scale/offset
  when serialized.
* **R4** do **not** add `_EnableExternalAlpha`, `_ZWrite` or `_RendererColor`
  from `HeartObedience_Mat.mat`/`MultiplyMaterial.mat` into reconstructed
  `UI/HeartSaturation`/`UI/Multiply` unless original-shader evidence appears.
  These are legacy UI leftovers; the export stub `Properties` (9 entries each)
  remain the contract.
* **R5** all 15 Spine materials correctly keep `_USE8NEIGHBOURHOOD_ON` invalid:
  it is a `[MaterialToggle]` property attribute, not a Spine 4.2 pragma keyword.
* **R6** all 3 TMP SRP `.shadergraph` files have `"m_Keywords": []` and zero
  `ShaderKeyword` objects; Boolean graph properties (`_BevelType`, `_OutlineMode`)
  are float properties. The invalid keywords already on `Bangers SDF Logo - URP.mat`,
  `Roboto-Bold SDF - URP.mat`, `Roboto-Bold SDF - HDRP Unlit.mat`,
  `Unity Atlas Material.mat`, `Unity SDF - HDRP LIT - Bloom.mat`,
  `Unity SDF - HDRP LIT - Outline.mat` (`GLOW_ON`, `UNDERLAY_ON`,
  `_ALPHATEST_ON`, `_DOUBLESIDED_ON`, `_SURFACE_TYPE_TRANSPARENT`,
  `_DISABLE_DECALS`, `_DISABLE_SSR_TRANSPARENT`, `_ENABLE_FOG_ON_TRANSPARENT`)
  must stay invalid; do not add keyword pragmas to the graphs for them.
* `Roboto-Bold SDF - Surface.mat` invalid `UNDERLAY_ON` is also correct:
  `TextMeshPro/Mobile/Distance Field (Surface)` declares only `GLOW_ON` (no
  underlay support). `TextMeshPro/Sprite.mat` valid `UNITY_UI_CLIP_RECT` matches
  `TMP_Sprite.shader` pragmas.

### Supplementary TMP/font observations (subtask D remains owned by agent-49 / owner)

While inspecting material `_MainTex` links, the TMP atlas textures resolved
(58/58 overall). Earlier survey also noted 7 dynamic TMP font assets (mode 1,
0 glyphs, 1x1 90-byte placeholder atlas PNGs: `Anton SDF`, `Bangers SDF`,
`Electronic Highway Sign SDF`, `LiberationSans SDF - Fallback`, `Oswald Bold SDF`,
`Roboto-Bold SDF`, `Moneygraphy-Rounded SDF`), all with valid `m_SourceFontFile`
GUIDs; dynamic atlases are runtime-generated and are not evidence of missing
assets. Static `LiberationSans SDF.asset` (mode 0, 250 glyphs -> real
`LiberationSans SDF Atlas_0.png`) and `Unity SDF.asset` (mode 0, 1 glyph -> real
`Unity Atlas.png`) are real. Full font/Spine-graph verification is left to
subtask D (owner already noted `Onani.atlas` page 2048x265 vs atlas size 4080x528
in `audit2.txt`).

## Changes

All files under `taming/assets/agent41_material_audit/`:

* `material_audit.py` (33,955 bytes) — audit + safe `--apply` patch CLI; parses
  material YAML, GUID index over all `.meta`, keyword lists, saved properties,
  texture refs; emits full per-material evidence JSON.
* `build_contract.py` (15,452 bytes) — reproducible contract builder from
  UnityProject + upstream URP/Spine/TMP source exports.
* `shader_contract.json` (98,797 bytes) — derived contract for 59 shaders.
* `urp_source_map.tsv` (5,157 bytes) — stub filename -> URP/Core/ShaderGraph
  package-relative source mapping (40 rows).
* `evidence_before_patch.json` (128,173 bytes) — baseline audit of the prepared
  project; `patch_plan` contains the single file above.
* `evidence_after_patch.json` (129,394 bytes) — audit after `--apply` on a fresh
  test copy: 0 keyword changes, 0 errors, 0 warnings, `files_applied=[...]`.
* `test_material_audit.py` (9,446 bytes) — 5 tests (property/keyword parser,
  TMP shadergraph keyword parsing, BOM+CRLF parse/rewrite, synthetic-project
  check/apply/idempotency/stale-property retention, missing-texture error exit).
* `README.md` — provenance, usage, rules, verification, limitations.
* `manifest.json` — SHA-256 + size of every deliverable, baseline/post summaries,
  patch target before/after hashes.

Report: `reports/helpers/tam05-agent-41.md` (this file). No project `Assets/`
files, no original game files, no other agents' files touched.

## Verification

Commands run (Windows PowerShell, Python 3.12.10):

1. Contract build:
   `python taming\assets\agent41_material_audit\build_contract.py --project C:\taming\UnityProject --urp-dir C:\taming\ref\urp --urp-map ...\urp_source_map.tsv --spine-dir C:\taming\ref\spine --tmp-dir C:\taming\ref\ess32 --out ...\shader_contract.json`
   -> `Wrote ...\shader_contract.json: 59 shaders` (no missing reference; custom
   UI shaders explicitly allowlisted).
2. Unit tests:
   `python -m unittest discover -s taming\assets\agent41_material_audit -p "test_*.py" -v`
   -> `Ran 5 tests ... OK`, exit 0.
3. Baseline audit on fresh copy `C:\taming\test_apply` (7115 files, copied from
   `C:\taming\UnityProject\Assets`):
   * `--check`: exit **1**;
     `materials=54 shaders(ref)=20 stubs=59 kw_changes=1 stale_mats=29 stale_props=916 absent_props=10 type_mismatch=0 tex_refs=58/58 unresolved_tex=0 missing_tex_files=0`
     and printed the one `PATCH` line for `LiberationSans SDF - Metalic Green.mat`.
   * `--apply`: exit **0**; `APPLIED files=1; remaining kw_changes=0; errors=0`;
     target SHA-256 changed `ffbf348e...60e91a` -> `37b70fce...7e55`.
   * `--check` again after apply: exit **0**.
   * Full tree hash comparison before/after: 7115/7115 files present, **exactly
     1 file changed**; unified diff shows only the `OUTLINE_ON` move and
     `m_InvalidKeywords: []` becoming a one-item list; content from
     `m_LightmapFlags:` onward identical.
   * Second `--apply`: `APPLIED files=0`; file SHA-256 unchanged (idempotent).
4. `evidence_before_patch.json` / `evidence_after_patch.json` written from those
   runs; spot check of baseline project provenance: local
   `Assets/Material/MultiplyMaterial.mat` SHA-256
   `b3bb26ef179b9e4d7adcf6d01bdfc506b2dc9554c8a05fe6e77e79bf6a460720` equals
   agent-52's full project copy (observed before a52 SSH became unreachable;
   network timeout during a late aggregate re-check did not affect local files).

## Handoff / Next steps

* Owner (agent-52): integrate the one-line keyword fix by running on the full
  project (preferred; idempotent and records evidence):
  ```
  python taming\assets\agent41_material_audit\material_audit.py --project C:\taming\full\taming\ExportedProject --check
  python taming\assets\agent41_material_audit\material_audit.py --project C:\taming\full\taming\ExportedProject --apply --out C:\taming\work\agent41_material_audit_after.json
  ```
  Expected: first command exits 1 with 1 patch; `--apply` exits 0 (`APPLIED files=1`).
  Alternatively hand-apply the `OUTLINE_ON` move shown above.
* Do not prune stale material properties or add legacy properties to the custom
  UI shaders (`R2`/`R4`); no runtime behavior depends on them.
* After replacing the 59 stubs with real shader sources, rerun `--check` to
  confirm keyword alignment still holds (contract is keyed by shader name, so
  the check is independent of stub bodies; missing `//DummyShaderTextExporter`
  markers are informational).
* Rebuild the contract if a different upstream shader version is selected for
  any stub; otherwise no action needed.
* Out of scope / remaining for owner/other helpers: real shader compilation in
  Unity batchmode (subtask A), the 2 stripped debug script GUIDs (subtask B,
  owner confirmed `MassageDebugTool`/`LanguageDebugSwitcher`), TMP font/Spine
  atlas graph verification (subtask D, agent-49/owner), and `UI/HeartSaturation`
  + `UI/Multiply` body reconstruction correctness.
