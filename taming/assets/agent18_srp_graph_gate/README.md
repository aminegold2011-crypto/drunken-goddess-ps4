# agent18_srp_graph_gate — TMP SRP ShaderGraph provenance, integrity, and runtime-defer gate

Board task: `tam05` (Taming Massage Parlor iOS Unity 6000.0.85f1 recompile) — helper slice by agent-18.

Read-only, stdlib-only, deterministic static audit for the three TMP SRP ShaderGraph assets in
the exported Unity project (`Assets/Shader/TextMeshPro_SRP_TMP_SDF-*.shadergraph`). It answers
three questions with rerunnable evidence:

1. **Provenance** — are the `.shadergraph` files and `SDFFunctions.hlsl` byte-identical to the
   public upstream TMP package?
2. **Internal integrity** — is each multi-JSON ShaderGraph stream structurally complete
   (object IDs, slots, edges, properties, groups, custom-function source, targets)?
3. **Runtime usage / defer safety** — can any graph-shader material be reached from build
   scenes, prefabs, TMP Settings, script `Resources.Load` literals, or script `Shader.Find`
   names? If not, the graphs are **statically safe to defer** while the import prerequisites
   are resolved.

This slice does **not** modify overlays or duplicate peer work: owner overlay/verification
(agent-52/agent-54), URP wiring repair (agent-35), shader package vendoring (agent-50/tam04),
graph rename fix (agent-45), scene composition (agent-36), and UI shader probe (agent-5) are
separate. No game assets are committed here; evidence files contain only derived hashes and
small structural facts.

## Files

| File | Purpose |
|---|---|
| `srp_graph_gate.py` | Audit/gate CLI (also importable module) |
| `test_srp_graph_gate.py` | 11 synthetic-fixture unit tests (no network, no game files) |
| `evidence/patched_new_summary.json` | Gate summary for new export + owner overlay applied (`C:\taming\patched_new`) |
| `evidence/patched_new_audit.json` | Compact full audit (checks, graphs, runtime closure, material audit) for `patched_new` |
| `evidence/pristine_new_summary.json` | Gate summary for pristine new export (`C:\taming\pristine_new`) |
| `evidence/pristine_new_audit.json` | Compact full audit for `pristine_new` |
| `README.md` | This document |

## Usage

Run from anywhere; no network is required (upstream hashes are pinned in the script).

```powershell
# Patched project (owner overlay applied) against pristine export + extracted TMP Essentials
python taming\assets\agent18_srp_graph_gate\srp_graph_gate.py `
  --project C:\taming\patched_new `
  --pristine C:\taming\pristine_new `
  --upstream-ess C:\taming\agent18\tmp3215\ess `
  --label patched_new `
  --json C:\taming\agent18\gate_patched_new.json `
  --summary-json taming\assets\agent18_srp_graph_gate\evidence\patched_new_summary.json

# Pristine export baseline
python taming\assets\agent18_srp_graph_gate\srp_graph_gate.py `
  --project C:\taming\pristine_new `
  --pristine C:\taming\pristine_new `
  --upstream-ess C:\taming\agent18\tmp3215\ess `
  --label pristine_new `
  --json C:\taming\agent18\gate_pristine_new.json `
  --summary-json taming\assets\agent18_srp_graph_gate\evidence\pristine_new_summary.json
```

Options:

- `--project <dir>` (required): Unity project root containing `Assets/`.
- `--pristine <dir>` (optional): pristine export used to compare the graph's inherited meta GUID
  and generated shader name against the original `.shader` stub declared name/GUID.
- `--upstream-ess <dir>` (optional): extracted `TMP Essential Resources.unitypackage` directory
  (dirs containing `pathname` + `asset`). Verifies the pinned hashes against actual upstream
  files. Without it, provenance is checked against the embedded sha256 constants only.
- `--json <file>`: write the full JSON report.
- `--summary-json <file>`: write only the compact `summary` object.
- `--label <name>`: project label stored in the report (avoids absolute paths in evidence).
- `--strict`: exit `1` when any check has `FAIL` status (exit `0` otherwise; exit `2` for invalid
  project/arguments). Warnings (import prerequisites, naming, default omission, unresolved
  upstream artifact) do not fail `--strict`; they are reported explicitly.
- `--quiet`: suppress stdout summary.

Tests:

```powershell
python -m unittest discover -s taming\assets\agent18_srp_graph_gate -p "test_*.py" -v
```

Result on 2026-12-30: **11 tests, OK** (Python 3.12.10, Windows).

## Verdicts

| Verdict | Meaning |
|---|---|
| `NO_GRAPHS` | No `.shadergraph` assets present (pristine export baseline) |
| `GRAPH_STRUCTURAL_FAIL` | JSON/graph/meta/SDFFunctions/material-fileID structural FAIL — do not treat as import-ready |
| `RUNTIME_IMPACT` | A graph is reachable from a runtime root, `Shader.Find` name match, TMP component uses a graph shader, or TMP default font uses a graph shader — must fix before runtime |
| `RUNTIME_DEFER_UNPROVEN` | No direct runtime hit, but a dynamic `Resources.Load`/`Shader.Find` call is graph-capable/unspecified or TMP default-font resolution is unproven — static proof incomplete |
| `RUNTIME_SAFE_TO_DEFER` | All structural/provenance checks have no FAIL and all runtime roots are proven unable to reach the graphs — graph import work can be deferred safely |

`summary.defer_safe` is `true` only for `RUNTIME_SAFE_TO_DEFER`.

## What the gate checks

Per `.shadergraph`:

- **Multi-JSON parse** — concatenated JSON-object stream with optional UTF-8 BOM; first object
  must be `UnityEditor.ShaderGraph.GraphData`; 32-hex `m_ObjectId` uniqueness/format.
- **Reference integrity** — every non-empty `{"m_Id": ...}` in `GraphData` and all objects
  resolves (`m_ActiveTargets`, `m_ActiveSubTarget`, `m_Properties`, `m_Nodes`, `m_GroupDatas`,
  `m_Edges` node refs, `m_Group`, property nodes, block refs); every node `m_Slots` ref resolves
  to a slot object carrying an integer `m_Id`; every edge slot integer exists on that node and
  has the right slot direction (`output=1`, `input=0`); `PropertyNode.m_Property` points to a
  `UnityEditor.ShaderGraph.Internal.*ShaderProperty`.
- **Declared properties and defaults** — collects `m_OverrideReferenceName` /
  `m_DefaultReferenceName` and simple default values (`m_Value`) for material comparison.
- **Custom Function Nodes** — counts `CustomFunctionNode`s, resolves `m_FunctionSource` GUID to
  its project file, hashes that file, and verifies each function name is defined in the source
  (tolerant of `_float`/`_half`/`_real` variants; flags unresolved GUIDs/placeholder inline
  bodies).
- **Targets** — records `HDTarget`/`UniversalTarget` + active subtarget class, maps pipeline to
  pinned URP/HDRP package dependencies, records `m_CustomEditorGUI` classes.
- **Provenance** — sha256/byte size against pinned TMP 3.2.0-pre.15 Essential Resources graphs;
  optional `--upstream-ess` byte check; pristine stub GUID lookup and declared shader name vs
  generated graph name (`m_Path + "/" + file_stem`); warns if owner overlay flattened filenames
  change the generated name relative to the pristine stub declaration.
- **Embedded default-value GUIDs** — extracts `guid` values embedded in escaped default
  JSON (`m_SerializedTexture`/mesh) and classifies them as Unity builtin extra, upstream TMP
  reference (`8f586378...` LiberationSans SDF), upstream-embedded unresolved hint
  (`dda5bcb0...`), project-resolved, or unknown.

Project-level:

- **Asset meta index** — unique meta GUIDs, orphan metas, assets without meta.
- **SDFFunctions.hlsl** — resolves `96de908384869cd409c75efa351d5edf` and compares sha256/bytes
  to upstream.
- **Build scenes** — parses `ProjectSettings/EditorBuildSettings.asset`; enabled scene paths
  exist and listed GUIDs match `.meta` GUIDs.
- **Graph-referencing materials** — materials whose `m_Shader.guid` is a graph GUID; requires
  `fileID == -6465566751694194690` (ShaderGraph main shader ID); compares saved material
  property names against declared graph properties; missing declared props are checked for
  simple graph defaults (omission of default-valued `_FaceTex_ST`/`_OutlineTex_ST` Vector4s).
- **TMP component census** — scans build scenes + prefabs for TMP MonoBehaviours (script GUID =
  `Unity.TextMeshPro.dll` meta GUID, has `m_fontAsset`), resolves font asset material and
  `m_sharedMaterial` shaders; FAIL if any uses a graph shader.
- **TMP Settings** — finds `Assets/Resources/TMP Settings.asset`; resolves default font asset →
  material → shader; FAIL if graph shader; records default sprite/style sheet references.
- **Runtime reverse closure** — builds YAML GUID reference index for all YAML asset types,
  starts from build scenes, all prefabs, TMP Settings, and literal `Resources.Load*` resolved
  roots; BFS from each graph GUID through referrers; reports reachability paths and
  Resources-folder-only chains.
- **Script `Resources.Load` analysis** — captures literal paths + generic type; dynamic calls
  classified by generic type. `AudioClip`/`TextAsset`/`Sprite`/`Texture2D` cannot return a
  material/shader/font asset; unspecified/`Object`/`Material`/`Shader`/`TMP_FontAsset`/`Font`/
  `ScriptableObject`/`MonoBehaviour` are flagged as graph-capable/ambiguous.
- **Script `Shader.Find` analysis** — literal names compared against candidate graph shader
  names (current generated name, upstream-corrected name, `m_Path + upstream stem`, pristine stub
  declared name); FAIL on match, WARN on dynamic calls, PASS otherwise. Script text mentions of
  graph/material names are also recorded.
- **Dummy shader stub count** — counts canonical standalone `//DummyShaderTextExporter` marker
  lines; explanatory comments in hand-reconstructed shaders are listed separately and are not
  counted as stubs.
- **Import prerequisites** — compares `Packages/manifest.json` and `Packages/<pkg>` against
  UPM package/version requirements for the graph targets; reports precompiled plugin DLLs,
  render-pipeline/TMP runtime DLLs, and missing editor assemblies for graph `m_CustomEditorGUI`
  classes.

## Pinned upstream provenance

- TMP package: `com.unity.textmeshpro@3.2.0-pre.15`
  - URL: `https://download.packages.unity.com/com.unity.textmeshpro/-/com.unity.textmeshpro-3.2.0-pre.15.tgz`
  - tarball sha256: `31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940`
  - extracted `Package Resources/TMP Essential Resources.unitypackage` →
    `C:\taming\agent18\tmp3215\ess` (local extraction; not committed).
- Graphs in project (byte-identical to upstream Essentials):
  - `TMP_SDF-URP Lit.shadergraph` — 283,866 B — `e0148ce8e5904232a4e711376a45b7af2a007fb9690c5a69c1cb4952a696cdbf`
  - `TMP_SDF-HDRP LIT.shadergraph` — 287,427 B — `bf68062f68b38b588abd1c354f64e905f824d9a2c47f92ebdd70a32989eb2097`
  - `TMP_SDF-HDRP UNLIT.shadergraph` — 279,909 B — `8a969c2d775079cce4e1c45d5eb6d3964b27d44dc884178363050c74fd5e9742`
- Upstream Essentials also contains `TMP_SDF-URP Unlit.shadergraph` — 277,012 B —
  `dc15b6819ad87a4b34ed888ae2c274624efc0ada902d1a9e7752d87922414dcc`; it is **not** present
  in the project (AssetRipper exported no stub for it) and is not required.
- `SDFFunctions.hlsl` — 6,021 B — GUID `96de908384869cd409c75efa351d5edf` —
  `88cf0f62e4000b71750c059d0886b19504cd1cf10f39bb61ddc11b77a882d417` (byte-identical to
  upstream `Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl`).
- Target package metadata (derived facts only; retrieved from
  `Unity-Technologies/Graphics` branch `6000.0/staging`, commit
  `52dcb5726277b769559de8bf0155f7b021bea913`):
  - `com.unity.shadergraph` 17.0.4 → core 17.0.4, searcher 4.9.3
  - `com.unity.render-pipelines.universal` 17.0.4 → core 17.0.4, shadergraph 17.0.4,
    universal-config 17.0.3
  - `com.unity.render-pipelines.high-definition` 17.0.4 → core 17.0.4, shadergraph 17.0.4,
    visualeffectgraph 17.0.4, high-definition-config 17.0.4, modules video/animation/imageconversion
  - `com.unity.render-pipelines.core` 17.0.4 → burst 1.8.20, mathematics 1.3.2, ugui 2.0.0,
    collections 2.4.3, modules physics/terrain/jsonserialize, light-transport 1.0.1

## Confirmed findings from the new export run

All numbers below are from the final gate run on `C:\taming\patched_new`
(export run 52768422933 + owner overlay applied; 3,630 assets, 3,563 indexed meta GUIDs, 0
duplicate GUIDs, 0 orphan metas, 67 assets without meta — all `.cs` scripts as exported).

### Project graphs (confirmed static + documented provenance)

| Graph (project path) | Inherited GUID | Upstream match | Objects / nodes / edges / props / CFNs | Target |
|---|---|---|---|---|
| `Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` | `e6420ccd8abdbd5498350958c47228b1` | `TMP_SDF-HDRP LIT.shadergraph` | 379 / 89 / 91 / 35 / 10 | HDRP `HDTarget` + `HDLitSubTarget` |
| `Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph` | `c377a3cab4227c34895ddd22676675b1` | `TMP_SDF-HDRP UNLIT.shadergraph` | 368 / 84 / 91 / 35 / 10 | HDRP `HDTarget` + `HDUnlitSubTarget` |
| `Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph` | `6fcdda86371d5994b91e1bd378aca5a5` | `TMP_SDF-URP Lit.shadergraph` | 373 / 88 / 91 / 35 / 10 | URP `UniversalTarget` + `UniversalLitSubTarget` |

- Internal structural errors: **0** in all three graphs; structural warnings are the filename
  mismatch + resulting generated name mismatch only.
- All 10 `CustomFunctionNode`s per graph resolve `m_FunctionSource` =
  `96de908384869cd409c75efa351d5edf` → `Assets/Shader/SDFFunctions.hlsl`; every called function
  name (`Composite`, `Layer1`, `Layer4`, `GetSurfaceNormal`, `ScreenSpaceRatio`, `ComputeSDF`,
  `ComputeSDF44`, `GenerateUV` ×2, `EvaluateLight`) is defined in the HLSL (all `definition_found:
  true` in full audit; 0 CFN warnings). No subgraph objects.
- Pristine export stubs (`C:\taming\pristine_new\Assets\Shader\TextMeshPro_SRP_*.shader`) gave
  the same GUIDs and declared names `TextMeshPro/SRP/TMP_SDF-*`; patched graphs inherit the meta
  GUIDs. Owner overlay flattened file stems, so current generated names become
  `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` (a warning, not a structural failure; rename fix is
  agent-45's scope).
- Embedded default-value GUIDs per graph: `0000000000000000e000000000000000` ×1 (Unity builtin
  extra preview mesh fileID 10210), `8f586378b4e144a9851e7b34d9b748ee` ×1 (upstream TMP
  LiberationSans SDF; project assets were re-GUIDed), `dda5bcb0d1e9515498f6e4e038bbefe6` ×4
  occurrences per graph (same 4 occurrences in all 4 upstream TMP graphs; not in project or TMP
  Essentials metas — upstream artifact, **PENDING** Unity import).

### Materials bound to graphs (confirmed static)

All 6 graph-referencing materials use `m_Shader: {fileID: -6465566751694194690}` and resolve to
the exact graph with the same meta GUID:

| Material | Graph | Saved props | Missing declared props (all graph-defaulted) |
|---|---|---|---|
| `Assets/Resources/fonts & materials/Bangers SDF Logo - URP.mat` | URP Lit | 80 | `_FaceTex_ST` (2,2,0,0), `_OutlineTex_ST` (1,1,0,0) |
| `Assets/Resources/fonts & materials/Roboto-Bold SDF - URP.mat` | URP Lit | 86 | `_FaceTex_ST` (2,2,0,0), `_OutlineTex_ST` (1,1,0,0) |
| `Assets/Resources/fonts & materials/Roboto-Bold SDF - HDRP Unlit.mat` | HDRP UNLIT | 119 | `_FaceTex_ST` (1,1,0,0), `_OutlineTex_ST` (1,1,0,0) |
| `Assets/Resources/fonts & materials/Unity Atlas Material.mat` | HDRP UNLIT | 119 | `_FaceTex_ST` (1,1,0,0), `_OutlineTex_ST` (1,1,0,0) |
| `Assets/Resources/fonts & materials/Unity SDF - HDRP LIT - Bloom.mat` | HDRP LIT | 134 | `_OutlineTex_ST` (1,1,0,0) |
| `Assets/Resources/fonts & materials/Unity SDF - HDRP LIT - Outline.mat` | HDRP LIT | 91 | `_OutlineTex_ST` (1,1,0,0) |

Default omission of those Vector4 ST properties is **hypothesized benign** (Unity falls back to
shader property defaults); final confirmation is **PENDING** Unity import.

### Runtime usage closure (confirmed static on patched_new)

- **Runtime roots**: 9 build scenes (all enabled; all 9 exist and GUIDs match metas), 34
  prefabs, TMP Settings `Assets/Resources/TMP Settings.asset`, and 35 distinct root assets from
  literal `Resources.Load` calls (41 literal calls: 36 resolve to 44 asset matches — sprite
  paths resolve to both `.asset` and `.png` — and 5 are unresolved: TMPro example paths
  `Fonts/ARIAL` ×3 and `Fonts & Materials/LiberationSans SDF - BEVEL`, plus
  `OpeningTyping` audio in `OpeningIntro.cs:1605`), plus 32 dynamic `Resources.Load` calls
  classified as `Sprite` ×16, `TextAsset` ×12, `AudioClip` ×3, `Texture2D` ×1 — none can
  return a Material/Shader/FontAsset.
- **TMP scene components**: 15 total (all enabled), 0 use graph-shader materials.
  - 9 components use `LiberationSans SDF - Fallback.asset` → `TextMeshPro_Mobile_Distance Field.shader`
    (9) / shared material on same classic mobile shader.
  - 6 components use `Moneygraphy-Rounded SDF.asset` → classic `TextMeshPro_Distance Field.shader`
    (6).
- **TMP Settings default font**: `LiberationSans SDF.asset` → `LiberationSans SDF Material_0.mat`
  → classic `TextMeshPro_Mobile_Distance Field.shader`; default sprite `EmojiOne.asset`,
  default style sheet `Default Style Sheet.asset`; all 6 referenced GUIDs resolve.
- **Graph reachability**: none of the three graphs is reachable from scenes, prefabs, TMP
  Settings, literal `Resources.Load` roots, or `Shader.Find` names.
  - Only Resources-folder reverse chains exist (assets in `Assets/Resources/fonts & materials/`
    referenced by no scene/prefab/settings/script literal): see `resources_folder_chain` in
    evidence. `Unity SDF.asset` (material `Unity Atlas Material.mat`) is referenced by 0
    scenes/prefabs/assets other than the chain itself.
- **Script `Shader.Find`**: 2 literal calls total (`TMPro/Examples/Benchmark03.cs` lines 68, 77:
  `TextMeshPro/Distance Field`, `TextMeshPro/Mobile/Distance Field SSD`); 0 match any graph
  candidate name; 0 dynamic calls. No `.cs` file mentions graph or graph-material names.
- **Dummy stubs**: 0 standalone `//DummyShaderTextExporter` marker lines remain in patched
  (pristine had 59). Two hand-reconstructed shaders
  (`Assets/Shader/UI_HeartSaturation.shader`, `Assets/Shader/UI_Multiply.shader`) mention the
  marker only in explanatory comments and contain full `SubShader`/`Pass`/HLSL code — not stubs.

**Verdict on patched_new: `RUNTIME_SAFE_TO_DEFER`** — checks PASS=22, WARN=5, FAIL=0, INFO=4.

### Import prerequisites / warnings (PENDING, not runtime blockers)

1. `Packages/manifest.json` contains only 31 builtin `com.unity.modules.*` entries. URP 17.0.4,
   HDRP 17.0.4, ShaderGraph 17.0.4 (and transitive core/searcher/config packages) are absent
   from manifest and `Packages/`. Project ships 24 precompiled `Assets/Plugins/*.dll` including
   7 render-pipeline/TMP runtime DLLs (`Unity.RenderPipelines.*`, `Unity.TextMeshPro`); a full
   package embed could conflict with those assemblies, so package strategy remains
   agent-50/tam04 scope.
2. Graph targets request TMP editor ShaderGUI classes (`TMPro.EditorUtilities.TMP_SDFShaderGUI`,
   `TMP_SDF_HDRPLitShaderGUI`, `TMP_SDF_HDRPUnlitShaderGUI`); no TMP/ShaderGraph editor
   assembly (`.dll`/`.asmdef`) is present in `Assets/` or `Packages/`.
3. Rename graphs to upstream stems (agent-45's
   `taming/assets/agent45_overlay_gate/fix_srp_shadergraph.py`) to restore generated names
   `TextMeshPro/SRP/TMP_SDF-URP Lit` etc. and the pristine stub declaration match.
4. Unknown upstream embedded GUID `dda5bcb0d1e9515498f6e4e038bbefe6`: present in upstream TMP
   graphs and ShaderGraph 17.0.4 samples; absent from TMP Essentials metas, project metas,
   and Unity builtin-extra GUIDs. Hypothesis: stale default texture hint; **PENDING** Unity
   editor import.
5. No Unity 6000.0.85f1 editor/import/compile/build was run; all above is static analysis.

### Pristine export baseline

`C:\taming\pristine_new` → verdict `NO_GRAPHS` (PASS=3, WARN=0, FAIL=0, INFO=3): 3,552 meta
GUIDs unique, 59 `//DummyShaderTextExporter` standalone stubs (all shaders), no
`SDFFunctions.hlsl`, 15 TMP components on classic fonts, 9 build scenes resolve, no graphs to
close.

## Regenerating evidence

The committed `evidence/*_audit.json` are compact copies of the full gate JSON (bulky
per-call `resolved` literal list and per-component entries removed; `graphs[].cfn.sources[]`
kept with `functions`; package prereq table retained only in the script constants). Full JSON
reports were written to `C:\taming\agent18\gate_patched_new.json` (137,701 B) and
`gate_pristine_new.json` (53,563 B) and are not committed. Committed evidence sha256:

- `evidence/patched_new_audit.json` — `e2699f148fb051fb76c7f796de366be43ec99cbc41aaf0f275d2c90dcd0315e3` (86,189 B)
- `evidence/patched_new_summary.json` — `b41e59d002572e47d0e55ea3153b42908fb52bddba4b1cb9412af75453543181` (11,711 B)
- `evidence/pristine_new_audit.json` — `f9fdfe4d8257556172298a96b3b0b7527b52305e600dcf588a9c2e4d3906b816` (26,719 B)
- `evidence/pristine_new_summary.json` — `4e987bcbfb7b648dc9d0e64189cce9b3090cd70a85aa81db08b9f992434195bd` (1,971 B)

## Handoff / next steps

- Integrator/tam04: treat the 3 TMP SRP graphs as **statically runtime-dead and upstream-authentic**;
  defer graph import fixes until URP/HDRP/ShaderGraph package strategy (agent-50/tam04) is chosen.
- Agent-45 rename fix remains the only graph-name warning; after it lands, rerun this gate on the
  renamed tree — expected WARN count drops from 5 to 2 (package prereqs, custom editor GUI).
- Agent-35 URP wiring / agent-5 editor probe: once a Unity 6000.0.85f1 editor is available, run
  batchmode import and confirm: (a) `dda5bcb0...` handling, (b) graph compile to
  `TextMeshPro/SRP/TMP_SDF-*`, (c) material default omission resolves to graph defaults, (d) no
  duplicate assembly errors against precompiled plugin DLLs. None of these is claimed PASS now.
