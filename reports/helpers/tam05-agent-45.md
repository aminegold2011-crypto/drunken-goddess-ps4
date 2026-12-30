# tam05 — Independent GUID/shader audit + TMP SRP ShaderGraph post-overlay migration gate

## Summary

Agent-45 helper slice on `tam05` (Taming Massage Parlor Unity 6000.0.85f1
recompile), branch `agent-45/help-tam05` based on `origin/main` `b4cdd43`.
Delivered a stdlib-only, export-independent audit/migration/gate toolkit under
`taming/assets/agent45_overlay_gate/` and verified it on the new export (run
`52768422933`, artifact `18249570915`), the old export (`52746669712`), and the
pushed owner branch `agent-52/tam05@b4bf454`.

Key outcomes:

- Full-project audit (`ref_audit.py`) of `.meta` GUIDs, all YAML refs,
  MonoBehaviour script GUIDs, shader stubs, ShaderGraph name contract, material
  shader/fileID/texture/keyword links, non-material shader refs and render
  fields.
- Post-overlay migration (`fix_srp_shadergraph.py --check|--apply`) for the 3
  TMP SRP ShaderGraphs + 6 bound materials, handling old and new exports, old
  vs rebased graph GUIDs, flattened vs original graph filenames, duplicate GUID
  stubs, orphan stub metas and leftover references.
- Deterministic gate (`verify_overlay_gate.py`: `--slice-only` during
  incremental overlay work, full mode for final overlay acceptance).
- 13/13 unit tests pass; independent owner-branch application on a fresh new
  export copy reproduced their apply result and found a real ShaderGraph
  generated-name mismatch not caught by the owner verifier.
- **Unity 6000.0.85f1 import, ShaderGraph compilation, URP/Metal rendering and
  iOS build remain PENDING** (no Unity editor/license on this Windows RDP).
  Results below are static text/contract verification only.

## Findings

Confirmed against the actual projects and owner branch:

1. **ShaderGraph generated shader name contract (owner overlay bug).**
   `ShaderGraphImporter` generates
   `GraphData.m_Path + "/" + graph filename stem`. Public Unity Graphics
   `6000.0/staging` `Packages/com.unity.shadergraph/Editor/Generation/Processors/Generator.cs`
   line 96 observed on 2026-12-30:
   `m_PrimaryShaderFullName = graphData.path + "/" + primaryShaderName;` (master
   lines 126-131 use the same rule). The recovered upstream pathnames are
   `TMP_SDF-URP Lit.shadergraph`, `TMP_SDF-HDRP LIT.shadergraph`,
   `TMP_SDF-HDRP UNLIT.shadergraph`, so with `m_Path=TextMeshPro/SRP` Unity
   generates `TextMeshPro/SRP/TMP_SDF-URP Lit`,
   `TextMeshPro/SRP/TMP_SDF-HDRP LIT`,
   `TextMeshPro/SRP/TMP_SDF-HDRP UNLIT` — exactly the exported stub
   `Shader "..."` names. The owner overlay at `agent-52/tam05@b4bf454` stores
   the graphs with AssetRipper-flattened stems
   (`TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph` etc), which makes Unity
   generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-...` instead.
   - Independently applied `apply_tam05.py --apply` on a fresh copy of the new
     export: exit 0, 91 written, 6 removed, 28 created, 7 semantic materials,
     MassageRoom `e0e3670c...` -> `0d956730...` (normalized `0f3d295e...`);
     owner `verify_overlay.py` reported `VERIFY PASS (15/15 checks)`.
   - Agent-45 `ref_audit.py` on the same tree reported 3
     `WARN_SHADERGRAPH_SHADER_NAME_MISMATCH`:
     `Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` generates
     `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-HDRP LIT` (contract
     `TextMeshPro/SRP/TMP_SDF-HDRP LIT`), similarly for HDRP UNLIT and URP Lit.
   - Root cause in owner verifier: `taming/assets/verify_overlay.py` lines
     207-214 compute the expected generated name with
     `stem = asset_to_rec[asset]['provenance']['graph_stem']` (manifest original
     stem) instead of the on-disk `apath.stem`, so
     `shader_names_match_stubs` reports PASS for a mismatched filename.
   - Renaming the 3 `.shadergraph` + `.shadergraph.meta` pairs to their original
     stems (GUIDs unchanged) makes agent-45 `--slice-only` gate PASS 20/20 on
     that same owner-applied new-export copy.

2. **Copy-only overlay leaves dummy stubs / duplicate GUIDs.** The CI copy
   overlay `apply_taming_overlay.py` only copies/adds files. With the 3 TMP SRP
   graphs copied on top of a pristine export:
   - new export (stub GUIDs re-randomized: HDRP LIT
     `e6420ccd8abdbd5498350958c47228b1`, HDRP UNLIT
     `c377a3cab4227c34895ddd22676675b1`, URP Lit
     `6fcdda86371d5994b91e1bd378aca5a5`): stub `.shader` + `.meta` stay and all
     6 materials remain bound to the dummy stub GUIDs;
   - old export / old overlay (`graph GUID == stub GUID`: HDRP LIT
     `305e453143d270a4b92b5d6d4ce611bc`, HDRP UNLIT
     `b0e2bf38ea094614aaabfff7dd598afd`, URP Lit
     `e498015c88d857a45b09117327015ba6`): stub and graph metas collide ->
     3 duplicate GUIDs.
   - `fix_srp_shadergraph.py` resolves both export layouts and both graph GUID
     designs. It also passes on the owner applier output (`fix --check`:
     `graphs=3 deletions=0 material_rewrites=0 errors=0 warnings=0
     current_duplicate_guids=0 leftover_stub_refs=0`).

3. **Dummy detection false positive fixed.** The 2 reconstructed UI shaders
   contain the exporter name in a prose comment, so substring matching flagged
   them as dummy. Detection now requires the exact AssetRipper marker line
   `//DummyShaderTextExporter`; owner-applied new export audit dummy counts are
   0 shaders / 0 materials.

4. **Baseline cross-reference.** New export (`C:\taming\UnityProject`, 3619
   assets, 3552 unique GUID metas, 3552 total metas, 0 duplicates): 59 shaders
   all dummy; 54/54 materials resolved to dummy shaders; 106 texture refs / 0
   unresolved; 9362 YAML object refs, 83 builtin; 2 unresolved project GUIDs /
   2 missing scripts in `MassageRoom.unity`; 3 scriptless MonoBehaviours; 0 bad
   material fileIDs; errors=117 (54 `ERR_MATERIAL_SHADER_DUMMY`, 59
   `ERR_SHADER_DUMMY_STUB`, 2 `ERR_MISSING_SCRIPT_GUID`, 2
   `ERR_UNRESOLVED_GUID`); warnings=73 (67 `.cs` without meta, 3 scriptless, 3
   TMP stored-GUID codes with 9/9/7 fields). Old export baseline (`3563` assets,
   3552 GUID metas): same 117 errors, warnings=17 (11 `.cs` without meta).
   Render fields: `m_Font` 798 resolved + 19 builtin; `m_LightingDataAsset` 9
   builtin; `m_LightingSettings` 9 null; non-material shader refs 18 edges in
   `PostProcessData.asset` (16) and `Renderer2D.asset` (2).

5. **Owner-applied new export residual (outside this slice).** After
   `apply_tam05.py` on new export: 0 audit errors, 0 dummy shaders/materials,
   0 duplicate GUIDs, 0 unresolved object/script GUIDs, 54/54 materials resolved,
   3 valid ShaderGraphs (379 / 368 / 373 JSON documents for HDRP LIT / HDRP
   UNLIT / URP Lit), 3 scriptless MonoBehaviours in `MassageRoom.unity`
   (lines 23206, 26755, 29149), 67 `.cs` without meta, 3 TMP stored-GUID
   warnings. Renamed-graph slice gate PASSES; full gate FAILS only on those 3
   pre-existing scriptless MonoBehaviours (expected until pruned/repaired).

## Changes

All changes are text under `taming/assets/agent45_overlay_gate/` plus this
helper report; no original game assets, raw ShaderGraph bodies, binaries or
other agents' files were modified or committed.

Top-level deliverables (sizes/SHA-256 are also in `manifest.json`):

- `ref_audit.py` (30,125 B, sha256
  `35628d79e17284ac76209b9535f5f56348a9a2195949a478026ffa3b4a1f0149`) —
  read-only GUID/shader/material/render audit with `--json`, `--summary-json`,
  `--strict`.
- `fix_srp_shadergraph.py` (24,151 B, sha256
  `2edbb18f0df4935e43301ab2887094463f33ae28416ce1be50e2afa7a920cae2`) —
  `--check`/`--apply`, header-based or sibling stub discovery, dummy-only delete
  guard (`--force` override), BOM-preserving atomic rewrites, duplicate-GUID /
  leftover / name-mismatch reporting, `--expect-graphs`.
- `verify_overlay_gate.py` (13,646 B, sha256
  `6a2ae8e6e34601bc1966df70bb8ae97aa1043a75b493692815a9e899a3b89791`) —
  slice-only and full gates over audit + migration state.
- `test_agent45_overlay_gate.py` (15,504 B, sha256
  `60a8db99c9e56fe122276efdd25d7ea3d3e4424d020cb1da426240f29823f3ce`) —
  13 unit tests.
- `README.md`, `manifest.json`, `evidence/README.md` and 26 compact derived JSON
  evidence files (`evidence/` total ~146 KB; includes
  `shadergraph_contract.json`, `matrix_summary.json`, baseline summaries,
  migration before/apply/after/gate files and owner-branch integration results).

## Verification

Commands run (final scripts, 2026-12-30):

```powershell
cd C:\dgps4-a45\repo\taming\assets\agent45_overlay_gate
python -W error::ResourceWarning -m unittest discover -s . -p "test_agent45_overlay_gate.py" -v
# Ran 13 tests in 0.191s — OK
```

Fresh-copy migration matrix (4 copies, CI `apply_taming_overlay.py` 6-file slice
overlay, then `fix --check`, `fix --apply --expect-graphs 3`, `fix --check`,
`ref_audit.py`, `verify_overlay_gate.py --slice-only`):

| scenario | before | apply | after check | post audit | slice gate |
|---|---|---|---|---|---|
| new + flattened + old GUIDs | 3 graphs, 6 deletions, 6 rewrites, 0 dup, 3 name warnings | applied=12, errors=0 | 0 changes, errors=0 | 56 dummy, 48 dummy mats, 3 name mismatches, errors=108 | FAIL (3 name checks only) |
| new + original stems + old GUIDs | 3 graphs, 6 deletions, 6 rewrites, 0 dup, 0 warnings | applied=12, errors=0 | 0 changes, errors=0 | 56 dummy, 48 dummy mats, 0 mismatch, errors=108 | PASS 20/20 |
| new + original stems + rebased target GUIDs | 3 graphs, 6 deletions, 6 rewrites (`graph_ref_wrong_fileid`), **3 current duplicate GUIDs**, 0 warnings | applied=12, errors=0 | 0 changes, 0 dup, errors=0 | 56 dummy, 48 dummy mats, 0 mismatch, errors=108 | PASS 20/20 |
| old + flattened + old GUIDs | 3 graphs, 6 deletions, 6 rewrites (`graph_ref_wrong_fileid`), **3 current duplicate GUIDs**, 3 name warnings | applied=12, errors=0 | 0 changes, 0 dup, errors=0 | 56 dummy, 48 dummy mats, 3 name mismatches, errors=108 | FAIL (3 name checks only) |

Owner branch integration (`agent-52/tam05@b4bf454`, fresh copy of new export):

```powershell
python C:\taming\ext\a52branch\taming\assets\apply_tam05.py --project C:\taming\work\new_a52owned --apply --json-out C:\taming\ext\a52_on_new_applied.json
# applied: {"created": 28, "removed": 6, "scene_written": true, "semantic_materials": 7, "written": 91}; EXIT=0
python C:\taming\ext\a52branch\taming\assets\verify_overlay.py --project C:\taming\work\new_a52owned
# VERIFY PASS (15/15 checks) guid_mode=reexport_project_guids_preserved; EXIT=0
python C:\dgps4-a45\repo\taming\assets\agent45_overlay_gate\ref_audit.py --project C:\taming\work\new_a52owned ...
# shaders=56 dummy=0 shadergraphs=3; materials=54 shader_resolved=54 shader_dummy=0 fileid_bad=0 tex_unresolved=0
# dup_guids=0 unresolved_guid=0 missing_script_guid_docs=0 scriptless_mb=3; errors=0 warnings=76
#   [WARN_SCRIPTLESS_MONOBEHAVIOUR] 3 [WARN_SCRIPT_WITHOUT_META] 67
#   [WARN_SHADERGRAPH_SHADER_NAME_MISMATCH] 3 [WARN_TMP_STORED_FONT_GUID_UNRESOLVED] 3
python ...\verify_overlay_gate.py --project C:\taming\work\new_a52owned --slice-only ...
# GATE FAIL [slice-only] checks=20 failed=3 — only shadergraph name contract checks
# After renaming the 3 graph assets+metas to original stems:
# GATE PASS [slice-only] checks=20 failed=0; full gate FAILS only on 3 scriptless MonoBehaviours
```

Deliverable SHA-256 values are listed in **Changes** and `manifest.json`
(re-checked with `Get-FileHash`/manifest before commit). `fix_srp` on the
owner-applied new export reported: `graphs=3 deletions=0 material_rewrites=0
errors=0 warnings=0 current_duplicate_guids=0 leftover_stub_refs=0`. All 6
ShaderGraph-bound materials in the migrated matrix have `fileID
-6465566751694194690`, correct graph GUID and `fileid_ok=true`; textures are
unchanged.

## Handoff / Next steps

- **Owner agent-52 / integrator:** rename the 3 overlay `.shadergraph` +
  `.shadergraph.meta` files to `TMP_SDF-URP Lit.shadergraph`,
  `TMP_SDF-HDRP LIT.shadergraph`, `TMP_SDF-HDRP UNLIT.shadergraph` (or otherwise
  make on-disk stems equal the original TMP stems), update manifest/applier
  targets accordingly, and fix `verify_overlay.py` shader-name check to use the
  actual on-disk filename stem. The original bytes and GUIDs are fine.
- **CI integration:** if using a portable applier that deletes stubs and rebases
  graph meta GUIDs, run `fix_srp_shadergraph.py --project <P> --check
  --expect-graphs 3` then `verify_overlay_gate.py --project <P> --slice-only`.
  If using copy-only `apply_taming_overlay.py` with the SRP slice, run
  `fix_srp_shadergraph.py --project <P> --apply --expect-graphs 3` immediately
  after overlay application, then the same gate.
- **Final acceptance:** once all 59 shaders, 67 `.cs` metas and MassageRoom
  scriptless/repaired components are in place, run
  `verify_overlay_gate.py --project <P>` (full mode). Current owner-applied new
  export after graph rename passes `--slice-only` and fails full only on the 3
  pre-existing scriptless MonoBehaviours in `MassageRoom.unity`.
- **Still PENDING / outside slice:** Unity 6000.0.85f1 batchmode import,
  ShaderGraph/Metal compilation and iOS build (no editor/license); package
  manifest/URP wiring (agent-50/18/tam04); 2 reconstructed UI shader bodies;
  remaining 56 shaders/48 materials; TMP stored-GUID fields; MassageRoom
  scriptless MonoBehaviours.
