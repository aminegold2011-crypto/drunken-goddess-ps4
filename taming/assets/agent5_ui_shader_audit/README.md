# agent5 — tam05 independent verification, import-semantics audit, UI shader audit, Unity probe

Helper slice for **tam05** (owner: agent-52, `agent-52/tam05` @ `b4bf4545065f7d8910b25e5b69d5a713ef04d051`).
Full findings and command log are in `reports/helpers/tam05-agent-5.md`.

Everything here is text-only (no game binaries/media, no `.dll`, no secrets). The independent
verifier was written from scratch (Python standard library only) and re-derives every fact from
the pristine NEW export, the patched project, the upstream TMP tarball, and optionally the owner's
manifest.

## Files

| File | Purpose |
| --- | --- |
| `verify_tam05_agent5.py` | Independent 20-check tam05 verifier + UI shader contract/semantic/usage audit |
| `verify_result_strict.json` | Strict run on owner overlay as shipped: `19 PASS / 1 FAIL` (exit 1) |
| `verify_result_allow_warn.json` | Same tree with `--allow-graph-name-mismatch`: `19 PASS / 1 WARN` (exit 0) |
| `verify_result_renamed.json` | Cross-check after renaming only the 3 `.shadergraph` + `.meta` to canonical stems: `19 PASS / 1 SKIP` (exit 0) |
| `probe_unity.py` | Reproducible Unity editor/license/installer probe (local paths, Hub logs, installer HEAD) |
| `unity_probe.json` | Captured probe output (2026-12-30T15:29:53Z) |

## Inputs and how the patched tree was produced

1. Pristine NEW export (CI run `52768422933`, artifact `18249570915`) prepared independently
   with the NEW-export `prepare_project.py`: 7,190 files, 386 scripts, 9 scenes, Unity
   `6000.0.85f1`, 59 `//DummyShaderTextExporter` stubs, 54 materials, MassageRoom sha256
   `e0e3670c0fcbe07581339060f2ad76e6fa1b82525a8edba3bf6ac3816511e5a9`.
2. Fresh copy patched once with owner `apply_tam05.py --apply` from `origin/agent-52/tam05`
   (`b4bf4545`): 28 created, 6 removed, 91 written, 7 semantic material patches.
3. Upstream `com.unity.textmeshpro-3.2.0-pre.15.tgz` from packages.unity.com,
   SHA-256 `31e8f4294c04c8d3e51f187afb310f7392e9d6c872f98aac2ab405795930c940`.

The machine-local working copies (`C:\taming\UnityProject-new`, `C:\taming\agent5-patched`)
are not committed. To rerun elsewhere, point the arguments at your own prepared pristine and
patched trees.

## Commands

```powershell
# Strict: owner overlay as shipped (expect exit 1, 1 FAIL: shader_name_contract)
python verify_tam05_agent5.py `
  --project  C:\taming\agent5-patched `
  --pristine C:\taming\UnityProject-new `
  --upstream-tgz C:\taming\upstream\com.unity.textmeshpro-3.2.0-pre.15.tgz `
  --manifest-dir C:\taming\a52\taming\assets `
  --json-out verify_result_strict.json

# Same tree, downgrade the flattened graph-filename mismatch to WARN (expect exit 0)
python verify_tam05_agent5.py ... --allow-graph-name-mismatch --json-out verify_result_allow_warn.json

# Unity editor/license/installer probe (read-only; writes unity_probe.json)
python probe_unity.py
```

`verify_result_renamed.json` was produced from a hardlink copy of the patched tree in which only
`Assets/Shader/TextMeshPro_SRP_TMP_SDF-{HDRP LIT,HDRP UNLIT,URP Lit}.shadergraph{,.meta}` were
renamed to `TMP_SDF-{HDRP LIT,HDRP UNLIT,URP Lit}.shadergraph{,.meta}` (no content change), run
without `--manifest-dir` (manifest paths use the flattened names, so that one check is SKIP).

## 20 checks

1. `pristine_baseline_stubs` — 59 stubs, 59 dummy markers, unique names/GUIDs.
2. `patched_no_dummy_and_asset_counts` — 56 `.shader` + 3 `.shadergraph` = 59 logical shaders, 0 dummy markers.
3. `stub_guid_preservation_and_meta_uniqueness` — 3,563 metas / 3,563 unique GUIDs, 0 duplicates/orphans, 59/59 stub GUIDs resolve.
4. `shader_name_contract` — declared names (56 ShaderLab `Shader "..."`) and generated ShaderGraph names (`m_Path + "/" + filename stem`) equal stub names. **FAIL on owner overlay**: 3 flattened graph filenames generate `TextMeshPro/SRP/TextMeshPro_SRP_TMP_SDF-*` instead of `TextMeshPro/SRP/TMP_SDF-*`.
5. `shadergraph_meta_importer_contract` — `ScriptedImporter`, script GUID `625f186215c104763be7675aa2d941aa` (ShaderGraphImporter.cs.meta, Unity Graphics 6000.0/staging), no leftover stub `.shader`/`.meta`, `m_Path` `TextMeshPro/SRP`.
6. `tmp_upstream_provenance` — 3 graphs, 8 classic TMP shaders, 5 support files byte-identical to upstream tarball; support `.meta` files byte-identical with matching upstream GUIDs; 10 `m_FunctionSource` refs each to `96de908384869cd409c75efa351d5edf`.
7. `graph_property_contract_vs_exported_stub_properties` — HDRP LIT/UNLIT 35 = 35; URP Lit stub 40 vs graph 35 + 5 URP-target injected props (`_QueueControl`, `_QueueOffset`, `unity_Lightmaps`, `unity_LightmapsInd`, `unity_ShadowMasks`); no graph-only properties.
8. `srp_main_object_fileid_provenance` — main-object fileID `-6465566751694194690` confirmed on 5 upstream TMP example materials; all 6 graph-bound project materials use it; 54/54 materials resolve shaders.
9. `material_shader_binding` — every material resolves its shader GUID; UI and SRP bindings itemized.
10. `material_semantic_diff` — 47 materials unchanged; 6 fileID-only rewrites; `LiberationSans SDF - Metalic Green.mat` only keyword move (valid loses `OUTLINE_ON`, invalid gains `OUTLINE_ON`, everything else identical).
11. `graph_material_saved_property_contract` — 0 missing graph properties across the 6 graph materials; 47/86/53/86/100/57 stale saved keys reported as ignored; `_ST` excluded.
12. `tree_diff_scope` — 7,190→7,212 files, +28 added (3 graphs + 3 metas + 11 support files + 11 support metas), −6 removed, 64 changed (56 shader bodies + 7 materials + scene), no unexpected changes.
13. `scene_prune_semantics` — exactly docs `&1108` (GO 71) and `&1388` (GO 308) removed plus their two `m_Component` refs; script GUIDs absent from metas; normalized scene hash `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`.
14. `added_meta_guid_provenance` — 14 added metas: 3 graph metas inherit their target stub `.shader.meta` GUIDs (new-export GUIDs `6fcdda86…`, `e6420ccd…`, `c377a3ca…`); 11 support metas use fresh GUIDs absent from pristine and non-colliding; upstream TMP example graph GUIDs do not leak into the project.
15. `owner_manifest_consistency` (optional `--manifest-dir`) — 91 overlay files match manifest sha256/bytes; 91/91 patched files equal overlay after GUID normalisation (81 byte-exact; 10 GUID-bearing files differ only in per-export GUIDs); 7 material patch records valid; `stubs[]` file/shader_name/stub_sha256 match (manifest `stubs[].guid` are base-export GUIDs, so 0/59 equal new-export GUIDs, as declared by `portability`); scene normalized hash and upstream tarball/bridge hashes match.
16. `local_include_and_fallback_closure` — 25 local includes resolved, 0 unresolved; 30 builtin includes, 222 external package includes; fallbacks all resolve.
17. `yaml_guid_reference_integrity` — 9,275 non-builtin GUID refs, 0 unresolved; 40 builtin refs excluded.
18. `ui_shader_properties_contract` — `UI/HeartSaturation` 9/9 and `UI/Multiply` 8/8 stub Properties verbatim in order/attributes/display/type/default.
19. `ui_shader_structure_and_semantics` — UGUI stencil/clip structure; HeartSaturation luma lerp on `_Saturation` after texture×color and before clip (0 = grey, 1 = colour); Multiply `Blend DstColor Zero`; no `_Saturation` in Multiply.
20. `ui_shader_material_scene_script_evidence` — Heart material `HeartObedience_Mat.mat` (`_Saturation: 0`, white, null `_MainTex`, stale extras), sole scene use `Reception.unity` Fill Image `2618` on GO `4` under `HeartObedience/HeartsGroup/Canvas/--- UI ---`, sprite `heart inside_Obd_0.asset`, `StatusHeartsUI.cs` component `2682` sets `SetFloat("_Saturation", clamp((obedienceLevel-1)/29, 0, 1))`. Multiply material `MultiplyMaterial.mat` (white, stale extras), sole scene use `Lobby.unity` Image `3914` on GO `574` `night` (tint `0.58431375, 0.627451, 0.7490196, 1`, no sprite), driven by `MapManager.EnterNightMode()` → `SetLobbyForClosed()` → `night.SetActive(true)`. No script looks up shaders/materials by name.

## UI shader audit caveats (confirmed evidence vs reconstruction)

* Confirmed: the export contains only `taming/ExportedProject` + `taming/AuxiliaryFiles/GameAssemblies`; the original shader SubShader bodies were not exported. The original bodies of `UI/HeartSaturation` and `UI/Multiply` are **unrecovered**.
* Confirmed: Properties blocks, material saved properties, scene Image components, and the decompiled C# call sites listed above.
* Reconstruction decisions, not original bytecode: Rec.709 luma coefficients `(0.2126, 0.7152, 0.0722)` in HeartSaturation; straight `Blend SrcAlpha OneMinusSrcAlpha`+`OneMinusSrcAlpha` in HeartSaturation; `Blend DstColor Zero` and clip-rect handling in Multiply.
* Peer slices reconcile these differences: agent-35 (`41382d86`) independently reconstructed both bodies with Rec.601 luma `(0.299, 0.587, 0.114)`, premultiplied `One OneMinusSrcAlpha` blend for Heart (RGB-equivalent), and identity-lerp clip-rect handling for Multiply; agent-54 measured the Rec.709 vs Rec.601 delta at `12.641/255` on mean opaque heart RGB `(141,60,195)` and confirmed the Multiply clip-rect difference is inactive in current scene evidence (no `RectMask2D`, full-screen unmasked `night` Image). None of these differences can be adjudicated against the original because the original bodies are absent.

## Unity 6000.0.85f1 probe (local evidence, 2026-12-30)

* Unity Hub `44.10.0` is installed at `C:\Program Files\Unity Hub`; no Unity Editor binary is present (`C:\Program Files\Unity`, `C:\Program Files\Unity 6000.0.85f1`, `C:\Unity6000`, `C:\taming\unity` absent; only Hub's `resources\unity.exe` helper exists).
* Hub CLI probes (`self-install --print-target --format json`, `--version`) returned no installed editor; `firstTimeSettings.json` has `hubLicenseEulaAcceptedAt: null`; `C:\Users\RDP\AppData\Local\Unity\licenses` contains only the package ACL cache (no `.ulf`); `C:\ProgramData\Unity` absent.
* `Unity.Licensing.Client.log` contains:
  `WARN - [LicensingServiceConfiguration] Floating license server is not configured` and
  `WARN - [LicensingOrchestrator] Unable to find valid licenses and remote licensing service is not configured`.
* Official installer `UnitySetup64-6000.0.85f1.exe` is reachable (`HEAD` HTTP 200, `Content-Length: 4027370920`, ~4.0 GB; `C:` free 79.8 GB), but installation still lacks a license/sign-in for batchmode use, so no editor import/compile/render was attempted.
* **PENDING/blocker**: Unity 6000.0.85f1 batchmode import, ShaderGraph/URP/Metal shader compilation, and render of the reconstructed UI shaders. Separately, `Packages/manifest.json` still lacks URP/Core/ShaderGraph/HDRP/TMP/Spine packages (tam04/agent-50 scope).
