# agent-10 tam05 helper: finalize the overlay with canonical TMP SRP ShaderGraph names

Text-only helper slice for board task `tam05` (The Taming Massage Parlor, Unity
6000.0.85f1 iOS recompile). It fixes the one remaining source-level naming defect in
the owner overlay package `agent-52/tam05 @ b4bf4545065f7d8910b25e5b69d5a713ef04d051`
so the package itself, not only a post-apply fixup, generates the original TMP
ShaderGraph shader names.

## Confirmed finding

Unity's `ShaderGraphImporter` derives the generated shader name from
`GraphData.m_Path + "/" + graph filename stem` (`Generator.cs`:
`m_PrimaryShaderFullName = graphData.path + "/" + primaryShaderName`). The owner
overlay stored the three recovered TMP SRP graphs under AssetRipper's flattened
names (`TextMeshPro_SRP_TMP_SDF-*.shadergraph`), so Unity would generate
`TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` instead of the original stub names
`TextMeshPro/SRP/TMP_SDF-*`.

Reproduced on a fresh NEW export (run `52768422933`, artifact `18249570915`):

* owner overlay as shipped: `apply_tam05.py --apply` = 91 written / 28 created /
  6 removed / 7 semantic mats, `verify_overlay.py` = **16/16 PASS** (the owner
  verifier masked the defect: it computed the generated name from manifest
  `provenance.graph_stem` and looked up the graph path from the flattened stub
  filename), while agent-45's independent gate `verify_overlay_gate.py
  --slice-only` = **FAIL 3/20** (`WARN_SHADERGRAPH_SHADER_NAME_MISMATCH` x3 on
  `TextMeshPro_SRP_TMP_SDF-{HDRP LIT,HDRP UNLIT,URP Lit}.shadergraph`);
* after `finalize_tam05.py --apply`, fresh apply + all three independent checks:
  owner `verify_overlay.py` **16/16 PASS**, agent-45 gate **PASS 20/20**,
  agent-5 strict independent verifier **PASS 20/20**.

Additional observation: the owner report quotes manifest SHA-256 `c2d34524...`,
but the actual committed blob `origin/agent-52/tam05:taming/assets/tam05_manifest.json`
is 113,864 bytes / SHA-256 `00e90ce7b2564c8c5f4a77f89dcd26ba22080ec54a56ac7854901e67bd6356ff`
(no CRLF). The helper's before/after hashes are computed from the real blob.

## What `finalize_tam05.py` changes (10 actions, transactional preflight)

1. Renames 3 graph assets + 3 `.meta` files in `overlay/Assets/Shader/` from the
   flattened names to the canonical upstream stems; file bytes and GUIDs are
   unchanged, and recorded manifest SHA-256/bytes are checked before any write:

   | flattened (owner) | canonical (finalized) |
   | --- | --- |
   | `TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph` | `TMP_SDF-HDRP LIT.shadergraph` |
   | `TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph` | `TMP_SDF-HDRP UNLIT.shadergraph` |
   | `TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph` | `TMP_SDF-URP Lit.shadergraph` |

2. `tam05_manifest.json`: text-level replacement of the 3 flattened graph names
   (`.shadergraph` + `.shadergraph.meta` paths, `removed_files[].replaced_by` and
   reasons); formatting and every recorded file SHA-256/bytes stay untouched
   (`00e90ce7...` -> `ba63fd4c...`).
3. `build_overlay.py`: derives the graph filename from the upstream pathname stem
   (`Path(src['pathname']).stem + '.shadergraph'`) instead of the flattened stub
   file stem (`e72de904...` -> `233fa4c4...`).
4. `verify_overlay.py`: resolves graph targets from manifest `tmp_shadergraph`
   records by `provenance.derived_shader_name`, and computes the generated shader
   name from the on-disk filename stem (`apath.stem`) so a flattened/misnamed graph
   fails `shader_names_match_stubs` (`99cc5bcc...` -> `85fea3d8...`).
5. `test_tam05.py`: resolves graph targets by shader name and asserts
   `Path(graph_target).stem == provenance.graph_stem` (`5d1e8112...` -> `e6c675c7...`).

The full unified diff against the owner package is in `PATCH.diff`; graph bytes
are unchanged (SHA-256 `bf68062f...` HDRP LIT, `8a969c2d...` HDRP UNLIT,
`e0148ce8...` URP Lit; metas `e2acde7a...`, `8ff2be38...`, `781865e9...`).

## Usage

```powershell
# copy of taming/assets from agent-52/tam05 (or an integrator checkout)
Copy-Item -Recurse <owner>\taming\assets C:\work\assets_final
python taming\assets\agent10_tam05_finalize\finalize_tam05.py --assets-dir C:\work\assets_final            # dry-run
python taming\assets\agent10_tam05_finalize\finalize_tam05.py --assets-dir C:\work\assets_final --apply --json-out finalize.json
python taming\assets\agent10_tam05_finalize\finalize_tam05.py --assets-dir C:\work\assets_final --apply --require-final  # idempotent no-op
python C:\work\assets_final\test_tam05.py          # 14 tests
python C:\work\assets_final\apply_tam05.py --project <Unity project> --apply
python C:\work\assets_final\verify_overlay.py --project <Unity project> --baseline-project <pristine>
```

Conflicts (tampered overlay bytes, both names present, wrong preserved meta GUID,
mixed raw/final script state, manifest/files state mismatch) abort with exit 1
before any write. A second `--apply` on a finalized tree writes nothing
(`already_final`).

Integration options for the integrator: either run `finalize_tam05.py` once on the
owner package copy before merging agent-52/tam05, or lift the 8 changed files
(6 renames + `tam05_manifest.json`, `build_overlay.py`, `verify_overlay.py`,
`test_tam05.py`) from `PATCH.diff` and the rename table. Projects already patched
with the flattened owner overlay should be re-applied from pristine with the
finalized package or migrated with agent-45's `fix_srp_shadergraph.py` (not
modified here).

## Verification (fresh NEW export, Windows, Python 3.12.10)

| check | owner overlay as shipped | finalized overlay |
| --- | --- | --- |
| `apply_tam05.py --apply` run 1 | `written=91 created=28 removed=6 materials=7` | same |
| `apply_tam05.py --apply` run 2 | 0 writes | `unchanged=91 already_removed=6` (0 writes) |
| owner `verify_overlay.py` (with `--baseline-project`) | 16/16 PASS | 16/16 PASS |
| agent-45 `verify_overlay_gate.py --slice-only` | FAIL 3/20 (3 name mismatches) | **PASS 20/20** (0 failed) |
| agent-5 `verify_tam05_agent5.py` strict | (19 PASS / 1 FAIL per its report) | **PASS 20/20** |
| owner `test_tam05.py` on finalized assets | n/a | 14 tests OK |
| `tests/test_finalize_tam05.py` | n/a | 6 tests OK |

Evidence JSON/logs are under `evidence/` (see `evidence/README.md`). MassageRoom
post-prune SHA-256 on the new export is unchanged: `0d956730...` (normalized
`0f3d295e...`); 0 unresolved YAML GUID refs; 59/59 stub GUIDs resolve; 54/54
materials resolve; 58/58 texture refs resolve.

## Not done / blockers (honest scope)

* **Unity 6000.0.85f1 batchmode import/compile/iOS Metal render remains PENDING**
  (no editor/license on this RDP; not re-probed here; agent-5's probe covers it).
  All verification above is deterministic static/file-level.
* Missing package closure (`Packages/manifest.json` URP/Core/ShaderGraph/TMP/Spine),
  URP `UniversalRenderPipelineGlobalSettings.asset` truncation, the 2 reconstructed
  UI shader bodies, and TMP dynamic-font GUID fixes are owned by other slices
  (agent-50/tam04, agent-35, agent-25); this helper does not modify them.
* The 3 HDRP/URP TMP graphs still require `com.unity.shadergraph` (+ HDRP for 2
  graphs) or deferral per agent-18's runtime-reachability gate.
