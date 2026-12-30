# tam05 — TMP SRP ShaderGraph provenance, integrity, and runtime-defer gate (agent-18 helper)

## Summary

Helper slice on `tam05` (Taming Massage Parlor iOS Unity 6000.0.85f1 recompile), disjoint from
owner overlay/verification (agent-52/agent-54), URP wiring (agent-35), shader package vendoring
(agent-50/tam04), graph rename (agent-45), scene composition (agent-36), and UI shader probe
(agent-5).

Delivered a stdlib-only, deterministic static gate (`taming/assets/agent18_srp_graph_gate/`)
that audits the three TMP SRP `.shadergraph` assets in the new export: upstream provenance,
internal multi-JSON structure, material binding, and runtime reachability. Applied to the owner
overlay result `C:\taming\patched_new`, the gate verdict is **`RUNTIME_SAFE_TO_DEFER`**
(`defer_safe=true`; checks PASS=22, WARN=5, FAIL=0, INFO=4; `--strict` exit 0):

- All 3 graphs are **byte-identical** to public upstream `com.unity.textmeshpro@3.2.0-pre.15`
  Essential Resources; `SDFFunctions.hlsl` is byte-identical too.
- Internal structure has **0 errors** and all 10 `CustomFunctionNode`s per graph resolve their
  source GUID and defined HLSL functions.
- All 6 graph-referencing materials bind with the ShaderGraph main `fileID`
  (`-6465566751694194690`); only graph-defaulted Vector4 ST properties are omitted (hypothesized
  benign; **PENDING** Unity import).
- **No runtime path reaches any graph**: 9 build scenes, 34 prefabs, TMP Settings, 41 literal
  `Resources.Load` calls (35 distinct root assets), 32 dynamic `Resources.Load` calls
  (`Sprite`×16, `TextAsset`×12, `AudioClip`×3, `Texture2D`×1), and 2 literal `Shader.Find`
  calls (TMPro example scripts) are all graph-free; 15 TMP components and TMP default font use
  classic (non-graph) TMP shaders.
- Remaining warnings are **import prerequisites**, not runtime failures: missing URP/HDRP/
  ShaderGraph 17.0.4 packages in manifest, missing TMP ShaderGUI editor assembly, and the
  flattened graph filenames producing `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` generated
  names (rename fix owned by agent-45).
- No Unity 6000.0.85f1 editor import/compile/build was executed on this VM: **PENDING** (not
  claimed PASS).

## Findings

### Confirmed (static + hashes)

- **Pinned upstream provenance** (`com.unity.textmeshpro@3.2.0-pre.15` tarball `tmp3215.tgz`,
  9,088,530 B, sha256 `31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940`;
  extracted Essentials at `C:\taming\agent18\tmp3215\ess`, not committed):
  - `TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` (287,427 B, sha256
    `bf68062f68b38b588abd1c354f64e905f824d9a2c47f92ebdd70a32989eb2097`, GUID
    `e6420ccd8abdbd5498350958c47228b1`): 379 objects, 89 nodes, 91 edges, 35 properties,
    8 groups, 10 CFNs, 13 block nodes; target `HDTarget`/`HDLitSubTarget`;
    GUI `TMPro.EditorUtilities.TMP_SDF_HDRPLitShaderGUI`.
  - `TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph` (279,909 B, sha256
    `8a969c2d775079cce4e1c45d5eb6d3964b27d44dc884178363050c74fd5e9742`, GUID
    `c377a3cab4227c34895ddd22676675b1`): 368 objects, 84 nodes, 91 edges, 35 properties,
    8 groups, 10 CFNs, 8 block nodes; target `HDTarget`/`HDUnlitSubTarget`;
    GUI `TMPro.EditorUtilities.TMP_SDF_HDRPUnlitShaderGUI`.
  - `TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph` (283,866 B, sha256
    `e0148ce8e5904232a4e711376a45b7af2a007fb9690c5a69c1cb4952a696cdbf`, GUID
    `6fcdda86371d5994b91e1bd378aca5a5`): 373 objects, 88 nodes, 91 edges, 35 properties,
    8 groups, 10 CFNs, 12 block nodes; target `UniversalTarget`/
    `UniversalLitSubTarget`; GUI `TMPro.EditorUtilities.TMP_SDFShaderGUI`.
  - Upstream Essentials also ships `TMP_SDF-URP Unlit.shadergraph` (277,012 B, sha256
    `dc15b6819ad87a4b34ed888ae2c274624efc0ada902d1a9e7752d87922414dcc`); no stub was exported
    for it and it is not required in the project.
  - `Assets/Shader/SDFFunctions.hlsl` (GUID `96de908384869cd409c75efa351d5edf`, 6,021 B,
    sha256 `88cf0f62e4000b71750c059d0886b19504cd1cf10f39bb61ddc11b77a882d417`) matches the
    upstream `Assets/TextMesh Pro/Shaders/SDFFunctions.hlsl`; all 10 CFNs per graph resolve
    that GUID and every called function (`Composite`, `Layer1`, `Layer4`, `GetSurfaceNormal`,
    `ScreenSpaceRatio`, `ComputeSDF`, `ComputeSDF44`, `GenerateUV` ×2, `EvaluateLight`) is
    defined (0 CFN warnings).
- **Graph structural errors: 0** in all three (object IDs unique 32-hex, targets/subtargets,
  properties/nodes/groups/slots/edges all resolve; 0 subgraph objects). The 2 structural
  warnings per graph are filename stem mismatch and generated name mismatch only.
- **Pristine stub inheritance**: pristine export (`C:\taming\pristine_new`) had three
  `//DummyShaderTextExporter` `.shader` stubs declaring `TextMeshPro/SRP/TMP_SDF-*` and the same
  GUIDs; owner overlay replaced them with graphs preserving meta GUIDs. The overlay flattened
  filenames to `TextMeshPro_SRP_TMP_SDF-*`, so ShaderGraph will derive generated names
  `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*`. The rename fix already produced by agent-45
  (`taming/assets/agent45_overlay_gate/fix_srp_shadergraph.py`, branch `agent-45/help-tam05`)
  addresses this; not duplicated here and not yet merged.
- **Materials bound to graphs (6)**, all under `Assets/Resources/fonts & materials/`, all
  `m_Shader.fileID = -6465566751694194690` resolving by GUID:
  - URP Lit: `Bangers SDF Logo - URP.mat` (80 saved props), `Roboto-Bold SDF - URP.mat` (86);
    both omit graph-defaulted `_FaceTex_ST`=(2,2,0,0), `_OutlineTex_ST`=(1,1,0,0).
  - HDRP UNLIT: `Roboto-Bold SDF - HDRP Unlit.mat` (119), `Unity Atlas Material.mat` (119);
    both omit `_FaceTex_ST`=(1,1,0,0), `_OutlineTex_ST`=(1,1,0,0) (graph defaults).
  - HDRP LIT: `Unity SDF - HDRP LIT - Bloom.mat` (134), `Unity SDF - HDRP LIT - Outline.mat`
    (91); both omit `_OutlineTex_ST`=(1,1,0,0) (graph default).
- **Runtime closure (static)** on `patched_new`:
  - 9 enabled build scenes all exist and GUIDs match metas (`Assets/Scenes/OpeningTitle.unity`,
    `StartMenu.unity`, `Opening.unity`, `Lobby.unity`, `MassageRoom.unity`, `Reception.unity`,
    `DateSkip.unity`, `Assets/LockerMiniGame/Scenes/LockerMiniGame.unity`,
    `Assets/LockerMiniGame/ChangingRoom/Scenes/ChangingRoomMiniGame.unity`), 34 prefabs,
    TMP Settings `Assets/Resources/TMP Settings.asset`.
  - 41 literal `Resources.Load*` calls → 36 resolved calls producing 44 asset matches (sprite
    paths resolve to both `.asset` and `.png`) = 35 distinct root assets; 5 unresolved literals
    are TMPro example paths (`Fonts/ARIAL` ×3, `Fonts & Materials/LiberationSans SDF - BEVEL`)
    and `OpeningTyping` audio (`OpeningIntro.cs:1605`). None are `.shadergraph` or graph
    materials; graph-materials are not in the resolved root set.
  - 32 dynamic `Resources.Load` calls: `Sprite` ×16, `TextAsset` ×12, `AudioClip` ×3,
    `Texture2D` ×1; 0 calls are typed Material/Shader/Font/`TMP_FontAsset`/unspecified.
  - 15 TMP components in build scenes+prefabs (15 enabled, 0 graph shaders): 9 use
    `LiberationSans SDF - Fallback.asset` → `TextMeshPro_Mobile_Distance Field.shader`;
    6 use `Moneygraphy-Rounded SDF.asset` → `TextMeshPro_Distance Field.shader` (font-asset
    material and `m_sharedMaterial` agree).
  - TMP Settings default font: `LiberationSans SDF.asset` → `LiberationSans SDF Material_0.mat`
    → classic `TextMeshPro_Mobile_Distance Field.shader` (not a graph). Default sprite
    `EmojiOne.asset`, default style sheet `Default Style Sheet.asset`; all 6 GUIDs referenced by
    TMP Settings resolve (LineBreaking txts, `Unity.TextMeshPro.dll` GUID
    `67dfb1fdfb2b407222eda8e23ac8b724`, font, style sheet, sprite).
  - Graph reverse closure: all 3 graphs unreachable from runtime roots; the only chains are
    Resources-folder assets (`Unity SDF.asset` ↔ `Unity Atlas Material.mat` for HDRP UNLIT;
    the other five graph materials with no further referrers).
  - Script `Shader.Find`: 2 literal calls (`TMPro/Examples/Benchmark03.cs:68` →
    `TextMeshPro/Distance Field`, `:77` → `TextMeshPro/Mobile/Distance Field SSD`), 0 match any
    graph candidate name; 0 dynamic calls; 0 `.cs` mentions of graph/material names.
- **Dummy stub cleanup baseline**: pristine had 59 standalone `//DummyShaderTextExporter`
  markers; patched has 0. Two hand-reconstructed shaders (`UI_HeartSaturation.shader`,
  `UI_Multiply.shader`) mention the exporter name only in explanatory comments and contain
  `SubShader`/`Pass`/HLSL code — not stubs. Asset index: 3,630 assets, 3,563 unique meta GUIDs,
  0 duplicates, 0 orphan metas, 67 assets without meta (all `.cs`).
- **Import prerequisites / warnings (5)**:
  1. `Packages/manifest.json` has 31 builtin `com.unity.modules.*` entries only; URP 17.0.4,
     HDRP 17.0.4, ShaderGraph 17.0.4 are absent from manifest and `Packages/`.
  2. 24 precompiled `Assets/Plugins/*.dll` include 7 render-pipeline/TMP runtime DLLs
     (`Unity.RenderPipeline.Universal.ShaderLibrary`, `Unity.RenderPipelines.Core.Runtime`,
     `Unity.RenderPipelines.Core.Runtime.Shared`, `Unity.RenderPipelines.GPUDriven.Runtime`,
     `Unity.RenderPipelines.Universal.2D.Runtime`, `Unity.RenderPipelines.Universal.Runtime`,
     `Unity.TextMeshPro`); package strategy (shader-only embed vs full UPM) remains
     agent-50/tam04 scope and risks duplicate assemblies if full packages are added alongside
     these DLLs.
  3. Graph targets reference `TMPro.EditorUtilities.TMP_SDFShaderGUI`,
     `TMP_SDF_HDRPLitShaderGUI`, `TMP_SDF_HDRPUnlitShaderGUI`; no TMP/ShaderGraph/URP/HDRP
     editor assembly (`.dll`/`.asmdef`) is present in `Assets/` or `Packages/`.

### Hypothesis (not confirmed)

- Omitting graph-defaulted `_FaceTex_ST`/`_OutlineTex_ST` in the 6 graph materials is benign
  because Unity supplies shader property defaults; **PENDING** Unity import/compile.
- Upstream embedded GUID `dda5bcb0d1e9515498f6e4e038bbefe6` (×4 occurrences per graph, same in
  all 4 upstream TMP graphs; also seen in ShaderGraph 17.0.4 samples) is absent from project
  metas, TMP Essentials metas, and Unity builtin-extra GUIDs; suspected stale default texture
  hint from upstream. **PENDING** Unity import.

### Blocker / PENDING

- No Unity 6000.0.85f1 editor/license on this VM → batchmode import, ShaderGraph compile,
  material default resolution, and duplicate-assembly checks are **PENDING** (agent-5/agent-35
  probe).
- Graph rename to upstream stems not merged; agent-45's fix pending integration.

## Changes

Added under `taming/assets/agent18_srp_graph_gate/` (text/code only, no raw game assets; owner
overlay untouched; no other agent's files edited):

- `srp_graph_gate.py` — stdlib static gate CLI/module (87,477 B, sha256
  `027e2b7633e509869d52d94c4bde7c3fe9c313038119d67bc5df911db7aa7da5`). Checks: graph
  multi-JSON parse/structure/slots/edges/CFN/embedded GUIDs, pinned sha provenance, optional
  `--upstream-ess` byte verification, meta asset index, SDFFunctions provenance, build scenes,
  material fileID + declared/default property audit, TMP component/TMP Settings shader census,
  runtime reverse closure, literal/dynamic `Resources.Load` typing, literal/dynamic
  `Shader.Find`, canonical dummy-stub marker detection, package/editor-assembly prerequisites.
- `test_srp_graph_gate.py` — 11 stdlib `unittest` synthetic-fixture tests (16,328 B, sha256
  `dfadad9d5a3324cef8500ea2f5b3c8b203606ed47c56f74926bf344394ecbc37`).
- `README.md` — usage, verdicts, pinned provenance, confirmed findings, PENDING items (21,747 B,
  sha256 `694cce625667499030d63871966f4e6097aac6d4d672f5b68e81427eb749bfe6`).
- `evidence/patched_new_{audit,summary}.json` — derived compact gate outputs for
  `C:\taming\patched_new` (86,189 B / `e2699f148fb051fb76c7f796de366be43ec99cbc41aaf0f275d2c90dcd0315e3`;
  11,711 B / `b41e59d002572e47d0e55ea3153b42908fb52bddba4b1cb9412af75453543181`).
- `evidence/pristine_new_{audit,summary}.json` — baseline outputs for `C:\taming\pristine_new`
  (26,719 B / `f9fdfe4d8257556172298a96b3b0b7527b52305e600dcf588a9c2e4d3906b816`;
  1,971 B / `4e987bcbfb7b648dc9d0e64189cce9b3090cd70a85aa81db08b9f992434195bd`).

No overlay, manifest, shader, scene, or asset was modified by this slice.

## Verification

Environment: Windows, Python 3.12.10, git 2.56.1.windows.2; branch `agent-18/help-tam05` based
on `origin/main` `b4cdd43c`.

Commands and observed results (2026-12-30):

```powershell
python repo\taming\assets\agent18_srp_graph_gate\srp_graph_gate.py `
  --project C:\taming\patched_new --pristine C:\taming\pristine_new `
  --upstream-ess C:\taming\agent18\tmp3215\ess --label patched_new --strict --quiet `
  --json C:\taming\agent18\gate_patched_new.json `
  --summary-json C:\taming\agent18\gate_patched_new_summary.json
# strict exit 0; verdict RUNTIME_SAFE_TO_DEFER; PASS=22 WARN=5 FAIL=0 INFO=4
# WARN: 3x GRAPH_WARNINGS_* (filename/generated-name), PACKAGE_PREREQS, GRAPH_CUSTOM_EDITOR_GUI

python repo\taming\assets\agent18_srp_graph_gate\srp_graph_gate.py `
  --project C:\taming\pristine_new --pristine C:\taming\pristine_new `
  --upstream-ess C:\taming\agent18\tmp3215\ess --label pristine_new --strict --quiet `
  --json C:\taming\agent18\gate_pristine_new.json `
  --summary-json C:\taming\agent18\gate_pristine_new_summary.json
# strict exit 0; verdict NO_GRAPHS; PASS=3 WARN=0 FAIL=0 INFO=3; 59 dummy stubs; 15 TMP components classic

python -m unittest discover -s repo\taming\assets\agent18_srp_graph_gate -p "test_*.py" -v
# Ran 11 tests in 0.233s — OK
```

Full JSONs: `C:\taming\agent18\gate_patched_new.json` (137,701 B),
`gate_pristine_new.json` (53,563 B). Compact evidence was regenerated from these final runs
after the last script edits; hashes listed in Changes/README. Test suite covers multi-JSON
parse/BOM/errors, end-to-end safe fixture + `--strict` exit 0, prefab runtime reachability FAIL
+ strict exit 1, structural errors, bad edge slots/duplicate IDs, stub marker vs comment
mention, dynamic untyped `Resources.Load` unproven verdict, literal `Shader.Find` match FAIL,
missing declared property without default WARN, embedded GUID classification, and upstream
Essentials index. `git status` before commit showed only `taming/` untracked plus this report.

## Handoff / Next steps

- Integrator/tam04: treat the 3 TMP SRP graphs as statically upstream-authentic and
  runtime-dead (`RUNTIME_SAFE_TO_DEFER`); graph import work can be deferred behind the
  URP/HDRP/ShaderGraph package strategy decision (agent-50/tam04) and editor assembly
  availability.
- Agent-45 rename fix: merge/integrate `fix_srp_shadergraph.py`; after rename rerun
  `srp_graph_gate.py` on the updated overlay tree — expected WARN count drops 5 → 2
  (`PACKAGE_PREREQS`, `GRAPH_CUSTOM_EDITOR_GUI`).
- Agent-35 / agent-5 editor probe: once Unity 6000.0.85f1 batchmode is available, verify
  (a) whether missing upstream embedded GUID `dda5bcb0...` produces import errors, (b) graphs
  compile to `TextMeshPro/SRP/TMP_SDF-*`, (c) omitted `_FaceTex_ST`/`_OutlineTex_ST` resolve to
  graph defaults, (d) no duplicate assembly errors between UPM packages and the 24 precompiled
  plugin DLLs. None of these is claimed PASS here.
- Re-run gate after any overlay/package change with the two commands above; keep evidence JSON
  refreshed only from final runs and do not commit raw game assets or full dumps.
