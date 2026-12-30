# Agent-45 evidence index

Small derived JSON only (metadata/counts/plans), generated 2026-12-30 from:

- new export: run `52768422933`, artifact `18249570915`, prepared at
  `C:\taming\UnityProject` (386 scripts, 24 DLLs, 9 scenes, 59 dummy shaders);
- old export: run `52746669712`, artifact `18239028385`, prepared at
  `C:\taming\old\UnityProject` (cross-export portability check);
- owner branch snapshot: `agent-52/tam05@b4bf4545065f7d8910b25e5b69d5a713ef04d051`;
- overlay slice: 3 TMP SRP `.shadergraph` + `.shadergraph.meta` from the owner
  overlay, tested under three layouts:
  - flattened stems + old/upstream graph GUIDs (`srp_overlay`);
  - original TMP stems + old/upstream graph GUIDs (`srp_overlay_orig`);
  - original TMP stems + graph meta GUIDs rebased to the new-export stub GUIDs
    (`srp_overlay_rebased`);
- CI copy-only overlay tool:
  `C:\taming\ci-repo\scripts\taming\apply_taming_overlay.py` (6 files,
  `--min-files 6`).

Raw export/project trees, ShaderGraph bodies, `.shader` / `.mat` bodies and
Unity packages are **not** committed here; only derived counts/plans.

## Files

- `baseline_new_summary.json`, `baseline_old_summary.json` — compact
  `ref_audit.py --summary-json` output for the two pristine exports.
- `matrix_summary.json` — machine-readable summary of the 4 migration scenarios
  (before plan, apply result, post-check, audit, slice-gate outcome).
- `new_flat_before.json` / `_apply.json` / `_aftercheck.json` / `_gate_slice.json`
  — new export + flattened old-GUID overlay:
  `fix` plan 3 graphs / 6 deletions / 6 rewrites / 3 `WARN_GRAPH_SHADER_NAME_MISMATCH`;
  apply 12, errors 0; post-check 0 changes; gate FAILS only the 3 name checks
  (expected; Unity would generate `TextMeshPro/SRP/TextMeshPro_SRP_...`).
- `new_renamed_before.json` / `_apply.json` / `_aftercheck.json` / `_gate_slice.json`
  — new export + original TMP graph filenames + old graph GUIDs: header-match
  stub discovery, apply 12, post-check clean, `shadergraph_name_mismatches=0`,
  slice gate PASS 20/20.
- `new_rebased_before.json` / `_apply.json` / `_aftercheck.json` / `_gate_slice.json`
  — new export + original filenames + rebased target-stub GUIDs: before has 3
  current duplicate GUIDs and 6 `graph_ref_wrong_fileid` rewrites; after 0
  duplicate GUIDs, slice gate PASS 20/20.
- `old_flat_before.json` / `_apply.json` / `_aftercheck.json` / `_gate_slice.json`
  — old export + flattened old-GUID overlay: before has 3 current duplicate
  GUIDs and 6 `graph_ref_wrong_fileid` rewrites; after 0 duplicates, `fileid_bad=0`,
  slice gate FAILS only the 3 name checks.
- `owner_new_applied.json` — `apply_tam05.py --apply` result on a fresh copy of
  the new export (91 written, 6 removed, 28 created, 7 semantic materials;
  scene `e0e3670c...` -> `0d956730...`, normalized `0f3d295e...`).
- `owner_new_gate_slice.json` — agent-45 slice gate on the owner-applied new
  export with owner's flattened graph filenames: FAIL only on the 3
  `WARN_SHADERGRAPH_SHADER_NAME_MISMATCH` checks; 0 audit errors, 0 dummy,
  0 duplicate GUIDs, 0 unresolved script/object GUIDs, 54/54 materials resolved.
- `owner_new_renamed_gate_slice.json` — same applied copy after renaming the 3
  graphs + metas to original stems: PASS 20/20.
- `owner_new_renamed_gate_full.json` — full gate on that renamed owner copy:
  FAIL only on the 3 pre-existing scriptless MonoBehaviours in
  `MassageRoom.unity` (out of this slice).
- `owner_new_fixcheck.json` — `fix_srp_shadergraph.py --check` on the
  owner-applied new export: 3 graphs, 0 deletions, 0 rewrites, 0 errors.
- `shadergraph_contract.json` — compact metadata for the 3 ShaderGraphs, their
  baseline stub names/GUIDs/hashes old vs new, generated-name mismatch, 6 bound
  materials with fileID contract, and the owner verifier review note

Reproduce with the commands in `../README.md`; e.g.:

```powershell
python taming/assets/agent45_overlay_gate/fix_srp_shadergraph.py `
  --project C:\taming\work\final_new_renamed --check --expect-graphs 3 `
  --json new_renamed_before.json
python taming/assets/agent45_overlay_gate/verify_overlay_gate.py `
  --project C:\taming\work\final_new_renamed --slice-only --json new_renamed_gate_slice.json
```
