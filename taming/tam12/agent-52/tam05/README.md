# tam05 — Taming rendering-asset repair overlay

Text-only overlay + deterministic tools for repairing the Taming Massage Parlor
Unity 6000.0.85f1 export (59 `DummyShaderTextExporter` shader stubs, 54 materials,
`MassageRoom.unity` unresolved debug components).  Full evidence and hashes are in
`reports/taming/tam05.md`; the machine-readable manifest is `tam05_manifest.json`.

## Do not raw-copy `overlay/`

Use `apply_tam05.py`.  The `overlay/` files are the base-export rendered bytes for
the 3 TMP `.shadergraph.meta` files and 7 patched `.mat` files; a re-export such as
run `52768422933` regenerates every project asset GUID, so those files must be
applied adaptively (see table).  The applier is the only supported integration path.

| Overlay target | Apply mode | Re-export behaviour |
| --- | --- | --- |
| 56 `.shader` bodies, 22 new support files | `file` | Replace stub only if bytes match recorded stub SHA-256; create new files only if absent (support `.meta` GUIDs collision-checked) |
| 3 TMP `.shadergraph` + `.shadergraph.meta` | `file` + `guid_preserving_meta` | Removes 3 stub `.shader` + 3 `.shader.meta`; graph meta inherits the target project's stub GUID (the GUID materials reference) |
| 7 material patches (6 SRP `m_Shader.fileID`, 1 TMP `OUTLINE_ON` keyword) | `semantic_material_patch` | Patch applied in place preserving the target material's own GUIDs; on base export result equals overlay bytes |
| `Assets/Scenes/MassageRoom.unity` | conditional prune | Removes only header-only unresolved MonoBehaviour docs (currently comp 1108/1388) whose script GUID resolves to no project `.meta`; skips if a future export resolves the script; aborts without writing on serialized fields/extra references |

## Commands

```powershell
# Rebuild overlay + manifest from C:\taming\pristine and recovered upstream sources
python repo\taming\assets\build_overlay.py

# Plan / apply (dry-run default; --apply writes). Any conflict aborts before writing.
python repo\taming\assets\apply_tam05.py --project C:\taming\UnityProject
python repo\taming\assets\apply_tam05.py --project C:\taming\UnityProject --apply --json-out applied.json

# Static verification (Unity not required; also checks optional baseline tree diff)
python repo\taming\assets\verify_overlay.py --project C:\taming\UnityProject --baseline-project C:\taming\pristine

# Unit tests (14 tests, stdlib unittest)
python repo\taming\assets\test_tam05.py
```

Both the base export (run `52746669712`) and the re-export with randomised GUIDs
(run `52768422933`) pass apply twice (second apply 0 writes) and `verify_overlay.py`
16/16 checks.

## Requirements / limits

* Unity 6000.0.85f1 batchmode import/compile/render is **PENDING** — no Unity editor
  or license is available on the agents; this overlay was verified statically.
* The overlay assumes the missing packages in `Packages/manifest.json`
  (`com.unity.render-pipelines.universal`, `.core`, `com.unity.shadergraph`,
  `com.unity.textmeshpro`, Spine) are added by the package/manifest slice (tam04 /
  agent-50); package includes are not bundled here.
* The two game-specific UI shaders (`UI/HeartSaturation`, `UI/Multiply`) have
  reconstructed bodies (property blocks verbatim from stubs) driven by material,
  scene and script evidence; original shader bodies were not exported.  See report.

## Preflight validator and reconstructed UI shader comments (tam12)

`scripts/taming/validate_taming_project.py` flags any `.shader` whose text contains
the literal token `DummyShaderTextExporter` as an AssetRipper stub.  The two
reconstructed shaders (`UI/HeartSaturation`, `UI/Multiply`) are real bodies, but
their header comment originally said "Property block is verbatim from the
DummyShaderTextExporter stub exported by AssetRipper", which tripped that
substring check as a false positive (2/56 stubs).  tam12 rewrote only that
comment line to "Property block is verbatim from the AssetRipper placeholder
shader exported for this asset." - shader code and property blocks are unchanged
(see `reports/helpers/tam12-agent-52.md`).  `tam05_manifest.json` hashes for the
two shaders were updated accordingly.
