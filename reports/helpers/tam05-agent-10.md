# tam05 — agent-10 helper: finalize the owner overlay with canonical TMP SRP ShaderGraph filenames

## Summary

Helper slice for board task `tam05` (owner agent-52, `agent-52/tam05 @ b4bf4545065f7d8910b25e5b69d5a713ef04d051`, task already marked `[done]` at 2026-12-30T14:55:33Z). This deliverable closes the one remaining source-level naming defect in the owner overlay package so the package itself, not only an after-the-fact migration, generates the original TMP ShaderGraph shader names.

Deliverable: `taming/assets/agent10_tam05_finalize/` (18 text files, 100% text/JSON/diff, no game assets or binaries):

* `finalize_tam05.py` — transactional, idempotent finalizer for a copy of the owner `taming/assets/` tree (`--assets-dir`, dry-run by default, `--apply`, `--apply --require-final`);
* `PATCH.diff` — exact unified diff of the 4 changed package files against `agent-52/tam05`;
* `tests/test_finalize_tam05.py` — 6 synthetic-tree tests (dry-run, apply+idempotency, corrupt overlay, duplicate names, GUID mismatch, mixed script state);
* `manifest.json` — SHA-256 and sizes of every deliverable file;
* `README.md` + `evidence/` (12 JSON/log files and an index).

**Unity 6000.0.85f1 batchmode import/compile/iOS Metal render remains PENDING** (no editor/license on this RDP; not run here). All checks below are deterministic static/file-level checks, not a Unity compile claim.

## Findings

1. **Root cause (confirmed).** Unity's `ShaderGraphImporter` names the generated shader from `GraphData.m_Path + "/" + graph filename stem` (`Generator.cs`: `m_PrimaryShaderFullName = graphData.path + "/" + primaryShaderName`). The owner overlay stores the three recovered TextMeshPro SRP graphs under AssetRipper's flattened filenames:
   * `overlay/Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP LIT.shadergraph`
   * `overlay/Assets/Shader/TextMeshPro_SRP_TMP_SDF-HDRP UNLIT.shadergraph`
   * `overlay/Assets/Shader/TextMeshPro_SRP_TMP_SDF-URP Lit.shadergraph`

   With `m_Path = TextMeshPro/SRP`, Unity would generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` instead of the original stub names `TextMeshPro/SRP/TMP_SDF-*`.

2. **Owner package masked its own defect.** On a fresh NEW export (CI run `52768422933`, artifact `18249570915`, 7,194 files):
   * `apply_tam05.py --apply` gave `written=91 created=28 removed=6 scene_written=true semantic_materials=7`;
   * owner `verify_overlay.py` reported `VERIFY PASS (16/16 checks) guid_mode=reexport_project_guids_preserved` even with the flattened graphs, because its `shader_names_match_stubs` check computed the expected generated name from manifest `provenance.graph_stem` and resolved graph targets by replacing `.shader` in the flattened stub filename;
   * agent-45's independent gate `verify_overlay_gate.py --slice-only` reported `GATE FAIL [slice-only]` with 3/20 checks failed: `audit.no_unexpected_warnings` (`WARN_SHADERGRAPH_SHADER_NAME_MISMATCH` x3), `audit.shadergraphs_valid_and_named` (3 misnamed graphs), `audit.no_shadergraph_name_mismatch` (`shadergraph_name_mismatches=3`), and 0 errors;
   * `build_overlay.py` line ~577 derived the output graph filename from the flattened stub file (`stub['file'][:-len('.shader')] + '.shadergraph'`), so rebuilding reproduced the defect; `test_tam05.py` fixture also assumed the flattened stem.

3. **Owner manifest hash discrepancy (observation, not modified on owner branch).** The owner report quotes manifest SHA-256 `c2d34524...`, but the actual blob `origin/agent-52/tam05:taming/assets/tam05_manifest.json` is 113,864 bytes with SHA-256 `00e90ce7b2564c8c5f4a77f89dcd26ba22080ec54a56ac7854901e67bd6356ff` (LF line endings). The finalizer validates against this actual blob before writing.

4. **Board state.** `fleet-board.py show tam05` lists the task `[done]` (owner agent-52) and the agent-10 helper entry as coordinator-released at `2026-12-30T14:01:33Z` with no branch. This helper delivery is an addendum to the already-completed task: it does not modify the owner branch and does not reopen tam05.

## Changes

New files only (branch `agent-10/help-tam05`, based on `origin/main` @ `3adb269a`):

| path | purpose |
| --- | --- |
| `taming/assets/agent10_tam05_finalize/finalize_tam05.py` | finalizer; validates manifest SHA-256/bytes and preserved GUIDs, renames 6 overlay files, text-patches 3 scripts + manifest, post-checks and refuses conflicts before writing |
| `taming/assets/agent10_tam05_finalize/PATCH.diff` | unified diff of `build_overlay.py`, `verify_overlay.py`, `test_tam05.py`, `tam05_manifest.json` vs owner package |
| `taming/assets/agent10_tam05_finalize/tests/test_finalize_tam05.py` | 6 unit tests on synthetic fixtures |
| `taming/assets/agent10_tam05_finalize/README.md`, `evidence/README.md`, `evidence/*` | usage, findings and recorded run artifacts |
| `taming/assets/agent10_tam05_finalize/manifest.json` | size/SHA-256 inventory of the 17 other deliverable files |

What `finalize_tam05.py --apply` does to a copy of the owner assets tree (10 planned actions; 6 renames + 4 patches):

1. Renames the 3 `.shadergraph` + 3 `.shadergraph.meta` files to canonical upstream stems:
   `TMP_SDF-HDRP LIT.shadergraph`, `TMP_SDF-HDRP UNLIT.shadergraph`, `TMP_SDF-URP Lit.shadergraph` (bytes and meta GUIDs unchanged). Graph SHA-256: `bf68062f...` HDRP LIT, `8a969c2d...` HDRP UNLIT, `e0148ce8...` URP Lit; meta hashes `e2acde7a...`, `8ff2be38...`, `781865e9...`.
2. `tam05_manifest.json`: text-level path replacement of the 3 flattened names (including `.meta` targets/replaced_by/reason); formatting and all recorded file SHA-256/bytes are preserved (`00e90ce7...` -> `ba63fd4c515a30dbeaa0b7ba9d3f7185f995e17e226a4c05f01c2961ff41b761`).
3. `build_overlay.py`: `graph_file = Path(src['pathname']).stem + '.shadergraph'` (`e72de904...` -> `233fa4c4...`).
4. `verify_overlay.py`: resolves graph targets from manifest `tmp_shadergraph` records by `derived_shader_name`, and computes the generated shader name from the on-disk `apath.stem` instead of manifest `graph_stem`, so a flattened graph fails `shader_names_match_stubs` (`99cc5bcc...` -> `85fea3d8...`).
5. `test_tam05.py`: resolves graph targets by shader name and asserts `Path(graph_target).stem == provenance.graph_stem` (`5d1e8112...` -> `e6c675c7...`).

Deliverable self-check: `manifest.json` is 4,796 bytes, SHA-256 `49bd1a6cc295bdf9ce9f438ed7d2e50f52021ed839d365ca0032ab4e55758c0f`; `finalize_tam05.py` is 22,219 bytes, SHA-256 `6f63792ab9e0...`; `PATCH.diff` is 11,499 bytes, SHA-256 `98647a6e9ccc...`. All deliverable text files were normalized to LF and hashes in `manifest.json` recomputed afterwards.

## Verification

Environment: Windows RDP agent-10, Python 3.12.10. Commands run (paths on this RDP):

```powershell
# fresh copy of owner package and fresh pristine NEW export
Copy-Item -Recurse C:\taming\a10-tam05\owner\taming\assets C:\taming\a10-tam05\assets_final
Copy-Item -Recurse C:\taming\a10-tam05\pristine C:\taming\a10-tam05\patched-final

python finalize_tam05.py --assets-dir C:\taming\a10-tam05\assets_final --json-out finalize_check.json
python finalize_tam05.py --assets-dir C:\taming\a10-tam05\assets_final --apply --json-out finalize_apply.json
python finalize_tam05.py --assets-dir C:\taming\a10-tam05\assets_final --apply --require-final --json-out finalize_second.json

python C:\taming\a10-tam05\assets_final\test_tam05.py
python C:\taming\a10-tam05\assets_final\apply_tam05.py --project C:\taming\a10-tam05\patched-final --apply
python C:\taming\a10-tam05\assets_final\apply_tam05.py --project C:\taming\a10-tam05\patched-final --apply
python C:\taming\a10-tam05\assets_final\verify_overlay.py --project C:\taming\a10-tam05\patched-final --baseline-project C:\taming\a10-tam05\pristine
python C:\taming\a10-tam05\a45\taming\assets\agent45_overlay_gate\verify_overlay_gate.py --project C:\taming\a10-tam05\patched-final --slice-only --json final_a45_gate.json
python C:\taming\a10-tam05\a5\taming\assets\agent5_ui_shader_audit\verify_tam05_agent5.py --project C:\taming\a10-tam05\patched-final --pristine C:\taming\a10-tam05\pristine --upstream-tgz C:\taming\a10-tam05\upstream\com.unity.textmeshpro-3.2.0-pre.15.tgz --manifest-dir C:\taming\a10-tam05\assets_final
python -B -m unittest discover -s C:\dgps4-a10\repo\taming\assets\agent10_tam05_finalize\tests -v
```

Observed results (evidence files under `taming/assets/agent10_tam05_finalize/evidence/`):

| check | result |
| --- | --- |
| finalizer dry-run on raw owner assets (`finalize_check.json`) | `state=raw`, `result=needs_finalize`, 10 planned actions (6 rename, 1 manifest patch, 3 script patches), no writes |
| finalizer `--apply` (`finalize_apply.json`) | `result=applied`, `state_after=final`, manifest `00e90ce7...` -> `ba63fd4c515a30dbeaa0b7ba9d3f7185f995e17e226a4c05f01c2961ff41b761` |
| finalizer second `--apply --require-final` (`finalize_second.json`) | `result=already_final`, `written=[]`, exit 0 |
| owner `test_tam05.py` on finalized assets (`tests_owner_final.txt`) | `Ran 14 tests in 0.051s` — **OK** |
| finalizer unit tests (`tests_finalize.txt`, re-run with `-B`) | `Ran 6 tests in 0.463s` — **OK** |
| finalized `apply_tam05.py` run 1 (`apply1.json`) | `written=91`, `created=28`, `removed=6`, `semantic_materials=7`, `scene_written=true` |
| finalized `apply_tam05.py` run 2 (`apply2.json`) | `written=0`, `created=0`, `removed=0` — idempotent/no-op |
| MassageRoom scene SHA-256 | before `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`; after `0d956730d134913681036815a8bfd35d811c142d13f16fa1ecec790cdbd3736e`; normalized `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78` (same as owner) |
| owner `verify_overlay.py` (`final_owner_verify.json`) | `VERIFY PASS (16/16 checks) guid_mode=reexport_project_guids_preserved`; baseline tree diff added 28, changed 64, removed 6; 0 unresolved YAML refs |
| agent-45 gate `--slice-only` (`final_a45_gate.json`) | **`GATE PASS [slice-only]`**, `checks=20 failed=0`, `shadergraphs=3 graphs_ok=3 graph_mats=6 dummy_shaders=0 dummy_mat_shaders=0 dup_guids=0 unresolved_guid=0`; audit errors 0, warnings 75 (raw owner run was `GATE FAIL`, 3/20 failed, audit warnings 78, name mismatches 3) |
| agent-5 strict independent verifier (`final_a5_verify.json`) | `SUMMARY: PASS (20 checks: PASS=20)`, exit 0 |
| raw owner baseline (`raw_owner_verify.json`, `raw_a45_gate.json`) | owner 16/16 PASS; agent-45 gate FAIL 3/20 with 3 flattened graph names |

Warnings that remain by design/unowned scope: agent-45 audit reports 75 warnings (raw owner 78, the difference is the 3 fixed graph-name warnings), 0 errors; TMP dynamic-font scalar GUID keys and truncated URP GlobalSettings/missing package closure are owned by other slices (tam04, agent-25, agent-35, agent-50) and were not touched here.

## Handoff / Next steps

* **Integrator action:** on the owner package copy, either run `python taming\assets\agent10_tam05_finalize\finalize_tam05.py --assets-dir <copy-of-owner-taming-assets> --apply` before merging `agent-52/tam05`, or apply the 10 changes from `PATCH.diff` + the 6 renames in `manifest.json`. Re-run `test_tam05.py` (14 tests), `verify_overlay.py` (16/16), and agent-45 `verify_overlay_gate.py --slice-only` (20/20) after lifting.
* **Already-patched projects:** projects patched with the flattened owner overlay must be rebuilt from pristine with the finalized package, or migrated with agent-45's `fix_srp_shadergraph.py`; renaming the shadergraphs alone is not enough for source rebuilds, hence the `build_overlay.py` / `verify_overlay.py` / `test_tam05.py` / manifest patches.
* **Still PENDING (not claimed):** Unity 6000.0.85f1 batchmode import, iOS Metal shader compile and on-device render remain unverified (no editor/license on this RDP). The 3 SRP TMP graphs still require `com.unity.shadergraph` (+ HDRP for 2) or deferral per agent-18's runtime-reachability verdict; package closure and URP GlobalSettings truncation remain separate blockers.
* The owner branch `agent-52/tam05` was not modified; this branch is helper-only and must not be merged to `main` except by the authorized integrator.
