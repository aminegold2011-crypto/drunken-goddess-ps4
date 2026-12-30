# Agent-45 tam05 overlay audit + TMP SRP ShaderGraph migration gate

Text-only helper slice for board task `tam05` (Taming Massage Parlor Unity
6000.0.85f1 recompile). It audits every project-asset GUID reference and repairs
/ gates the three TextMeshPro SRP ShaderGraph replacements (`TMP_SDF-URP Lit`,
`TMP_SDF-HDRP LIT`, `TMP_SDF-HDRP UNLIT`) after any overlay is applied.

Everything here is stdlib-only Python plus small derived JSON evidence. No
Unity editor, no network access at runtime, no original game assets or raw
`.shadergraph` bodies are committed.

## Confirmed findings

1. **ShaderGraph generated-name contract (owner overlay).** Unity's
   `ShaderGraphImporter` names the generated shader
   `GraphData.m_Path + "/" + graph filename stem`
   (`Generator.cs`: `m_PrimaryShaderFullName = graphData.path + "/" + primaryShaderName`;
   observed in Unity Graphics `6000.0/staging` line 96 on 2026-12-30; master
   lines 126-131 add the same rule). AssetRipper flattened the exported stub
   names by replacing `/` with `_`:
   `TextMeshPro/SRP/TMP_SDF-URP Lit` -> `TextMeshPro_SRP_TMP_SDF-URP Lit.shader`.
   Recovered upstream graphs keep their original filenames
   (`TMP_SDF-URP Lit.shadergraph`, `TMP_SDF-HDRP LIT.shadergraph`,
   `TMP_SDF-HDRP UNLIT.shadergraph`). The owner overlay at
   `agent-52/tam05@b4bf454` stores the graphs under the **flattened** filename,
   so Unity would generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-...`
   instead of the exported stub names `TextMeshPro/SRP/TMP_SDF-...`.
   - GUID/fileID binding still works, but `Shader.Find`/name-based contracts and
     the recovered shader-name set do not match.
   - `verify_overlay.py` in that branch reports `shader_names_match_stubs PASS`
     because lines 207-214 compute the name from manifest `provenance.graph_stem`
     instead of the on-disk filename stem. `ref_audit.py` catches the real
     mismatch on the applied project (3 `WARN_SHADERGRAPH_SHADER_NAME_MISMATCH`).
   - Renaming each graph asset **and** its `.meta` to the original stem fixes
     the contract without changing any GUID; our `--slice-only` gate then
     passes on the owner-applied new export.

2. **Copy-only overlay cannot delete the dummy stubs.** On the new export
   (`52768422933`, artifact `18249570915`) the 3 stub GUIDs were re-randomized
   relative to the old export/upstream graph metas. A copy-only CI overlay
   (`apply_taming_overlay.py`) leaves the dummy `.shader` + `.shader.meta`
   behind and all 6 materials stay bound to the dummy stub GUIDs. On the old
   export, old/upstream graph GUIDs equal the stub GUIDs, so leaving both files
   produces 3 duplicate GUIDs. `fix_srp_shadergraph.py` handles both exports,
   both flattened and original graph filenames, and both old and rebased/target
   graph GUIDs.

3. **Reconstructed shaders mention the exporter in prose.** The 2 reconstructed
   UI shaders contain the text `DummyShaderTextExporter` in a comment, but do
   not contain the exact AssetRipper marker line `//DummyShaderTextExporter`.
   Dummy detection matches the exact marker line only.

## Files

- `ref_audit.py` — read-only whole-project audit: `.meta`/GUID integrity
  (duplicates, orphans, missing metas), all YAML `{fileID, guid, type}` refs in
  Assets + ProjectSettings, `m_Script` resolution and scriptless MonoBehaviours,
  shader stubs / ShaderGraph multi-JSON parsing / generated-name contract,
  material `m_Shader` fileID + dummy + texture refs + keyword lists, non-material
  shader refs (`PostProcessData.asset`, `Renderer2D.asset`), render fields
  (`m_Font`, `m_LightingDataAsset`, `m_LightingSettings`) and stored TMP font
  GUID scalar fields. `--json` writes full detail; `--summary-json` writes the
  compact summary. Exit 0 when the audit completes; `--strict` exits 1 on any
  error-level issue.
- `fix_srp_shadergraph.py` — post-overlay TMP SRP migration (`--check` default
  or `--apply`). Finds each stub by same-basename sibling or by matching its
  `Shader "..."` header to the generated graph name, deletes only confirmed
  dummy stub `.shader` + `.meta` (refuses non-dummy files unless `--force`),
  rewrites every material bound to the stub or graph GUID to
  `{fileID: -6465566751694194690, guid: <graph guid>, type: 3}`, and reports
  pre-existing/post-migration duplicate GUIDs, name mismatches, orphan stub
  metas and leftover references. `--expect-graphs 3` fails closed if the graph
  count is unexpected. `--check` exits 1 when changes are needed; `--apply`
  exits 0 only after applying with no errors. Writes are BOM-preserving and
  post-write verified.
- `verify_overlay_gate.py` — combines both tools into a deterministic gate.
  - `--slice-only`: validates the TMP SRP slice while other overlay work is
    still landing; tolerates the baseline 56 remaining dummy shaders / 48 dummy
    materials, the 2 stripped MassageRoom script GUIDs and 3 scriptless
    MonoBehaviours, but still requires the 3 ShaderGraphs + 6 bound materials to
    be clean, 0 duplicate GUIDs, 0 unresolved textures/render refs, valid graph
    JSON and **0 generated ShaderGraph shader-name mismatches**.
  - default (full): final gate; requires zero error-level audit issues, zero
    dummy shaders/materials, zero unresolved object/script GUIDs, zero
    scriptless MonoBehaviours and no migration work or duplicate GUIDs. Only
    known non-blocking warnings (`WARN_SCRIPT_WITHOUT_META`,
    `WARN_TMP_STORED_FONT_GUID_UNRESOLVED`) are allowed; extend with
    `--allow-warning CODE`.
- `test_agent45_overlay_gate.py` — 13 unit tests covering raw baselines,
  flattened-name mismatch, prose comment non-dummy detection, missing script /
  unresolved ref / duplicate GUID, flattened/all-old-GUID migration, original
  filename header-matched migration, rebased target-GUID migration, non-dummy
  refusal/force, orphan stub meta cleanup, `--expect-graphs` and full/slice
  gate modes.
- `manifest.json` — sizes + SHA-256 for deliverables and evidence.
- `evidence/` — compact derived JSON from the new + old exports, migration
  scenarios, and the independent owner-branch application check. See
  `evidence/README.md`.

## Usage

```powershell
# Audit any prepared or overlaid project (read-only)
python taming/assets/agent45_overlay_gate/ref_audit.py `
  --project C:\taming\UnityProject --json audit_full.json --summary-json audit_summary.json

# Check / apply the TMP SRP ShaderGraph migration after an overlay
python taming/assets/agent45_overlay_gate/fix_srp_shadergraph.py `
  --project C:\taming\UnityProject --check --expect-graphs 3 --json srp_check.json
python taming/assets/agent45_overlay_gate/fix_srp_shadergraph.py `
  --project C:\taming\UnityProject --apply --expect-graphs 3 --json srp_apply.json

# Gate: during incremental overlay work, then final full mode
python taming/assets/agent45_overlay_gate/verify_overlay_gate.py `
  --project C:\taming\UnityProject --slice-only --json gate_slice.json
python taming/assets/agent45_overlay_gate/verify_overlay_gate.py `
  --project C:\taming\UnityProject --json gate_full.json

# Unit tests
python -m unittest discover -s taming/assets/agent45_overlay_gate `
  -p "test_agent45_overlay_gate.py" -v
```

Exit codes: gate 0 = PASS, 1 = FAIL, 2 = bad input/audit error; migration
0 = clean/applied, 1 = changes needed in `--check` or validation failure,
2 = bad input.

### CI integration notes

- With a **portable applier** such as the owner's `apply_tam05.py` (deletes
  stub `.shader` + `.meta` and rebases graph meta GUID to the target stub GUID):
  after applying, run `fix_srp_shadergraph.py --check --expect-graphs 3`
  (should report `deletions=0 material_rewrites=0`) and then the gate.
  Current owner branch also needs the 3 graphs renamed to their original stems
  (and manifest/applier target paths updated) to clear the name contract.
- With the generic **copy-only CI overlay** (`scripts/taming/apply_taming_overlay.py`)
  and a TMP SRP overlay slice: run `fix_srp_shadergraph.py --apply
  --expect-graphs 3` immediately after the copy step, then the gate. The script
  handles flattened or original overlay filenames, old upstream graph GUIDs or
  graph metas already rebased to the new export's stub GUIDs.
- The full gate is intentionally stricter than `--slice-only` and will not pass
  until the remaining overlay slices land (other 56 shaders, 67 `.cs` metas,
  MassageRoom stripped components/scriptless MonoBehaviours). Those are owned
  by the rest of `tam05` / `tam04`, not silently ignored.

## Verification summary (final scripts, 2026-12-30)

- Unit tests: 13/13 OK with `python -W error::ResourceWarning -m unittest ...`.
- New export baseline (`C:\taming\UnityProject`, 3619 assets, 3552 unique GUID
  metas): 59 shaders / 59 dummy, 54 materials all resolved to dummy stubs,
  `fileid_bad=0`, `tex_unresolved=0`, 0 duplicate GUIDs, 2 unresolved script
  GUIDs + 2 missing scripts in `MassageRoom.unity`, 3 scriptless MonoBehaviours,
  errors=117 (54 `ERR_MATERIAL_SHADER_DUMMY`, 59 `ERR_SHADER_DUMMY_STUB`,
  2 `ERR_MISSING_SCRIPT_GUID`, 2 `ERR_UNRESOLVED_GUID`), warnings=73.
- Old export baseline (`C:\taming\old\UnityProject`, 3563 assets): same error
  totals; warnings=17 (11 `.cs` without meta).
- Migration matrix (fresh copies, 6-file SRP slice overlay, final scripts):
  | scenario | before | apply | after check | audit post | slice gate |
  |---|---|---|---|---|---|
  | new + flattened + old graph GUIDs | 3 graphs, 6 del, 6 rewrites, 0 dup, 3 name warnings | applied 12, errors 0 | 0 changes | 56 dummy shaders, 3 mismatch | FAIL (name mismatch only) |
  | new + original filenames + old graph GUIDs | 3 graphs, 6 del, 6 rewrites, 0 dup, 0 warnings | applied 12, errors 0 | 0 changes | 56 dummy shaders, 0 mismatch | PASS |
  | new + original filenames + rebased target GUIDs | 3 graphs, 6 del, 6 rewrites (`graph_ref_wrong_fileid`), **3 current duplicate GUIDs**, 0 warnings | applied 12, errors 0 | 0 changes, 0 dup | 56 dummy shaders, 0 mismatch | PASS |
  | old + flattened + old/upstream GUIDs | 3 graphs, 6 del, 6 rewrites (`graph_ref_wrong_fileid`), **3 current duplicate GUIDs**, 3 name warnings | applied 12, errors 0 | 0 changes, 0 dup | 56 dummy shaders, 3 mismatch | FAIL (name mismatch only) |
  Post-migration every material fileID check is 0 bad; the 3 ShaderGraphs parse as
  379 / 368 / 373 JSON documents for HDRP LIT / HDRP UNLIT / URP Lit.
- Independent owner branch check (`agent-52/tam05@b4bf454`, applied to a fresh
  copy of the new export): `apply_tam05.py --apply` exit 0, 91 written, 6
  removed, 28 created, 7 semantic materials, MassageRoom sha
  `e0e3670c...` -> `0d956730...` (normalized `0f3d295e...`); owner
  `verify_overlay.py` reports PASS 15/15; our `ref_audit.py` reports 0 errors,
  0 dummy shaders/materials, 0 duplicate GUIDs, 0 unresolved script/object GUIDs,
  54/54 materials resolved, 3 ShaderGraphs valid, **3 ShaderGraph name
  mismatches**, 3 scriptless MonoBehaviours, 67 `.cs` missing metas.
  - With the owner's flattened filenames: slice gate FAILS on the 3 name
    contract checks.
  - After renaming the 3 graphs + metas to original stems: slice gate PASSES
    20/20; full gate FAILS only on the 3 pre-existing scriptless MonoBehaviours
    in `MassageRoom.unity` (expected, owned elsewhere).

## Limitations / PENDING

- **Unity 6000.0.85f1 editor import, ShaderGraph compilation, URP/Metal
  shading and iOS build remain PENDING**: no Unity editor/license is available
  on this Windows RDP. All results are static text/contract verification.
- `packages/manifest.json` missing URP/Core/ShaderGraph/TMP/HDRP packages and
  include closure are outside this slice (tam04 / agent-50).
- The 2 reconstructed UI shader bodies, 56 other dummy shaders, material
  keywords, TMP stored-GUID fields and MassageRoom scriptless MonoBehaviours
  are outside this helper slice; the audit reports them honestly.
- The generated-name rule is based on public Unity Graphics source and on-disk
  AssetRipper filename flattening; behavior on a licensed Unity 6000.0.85f1
  import is still to be confirmed on CI/console hardware.
