# agent-25 / tam05 slice D — rendering-asset reference audit & MassageRoom prune

Deterministic, stdlib-only tools and evidence for board task `tam05`
(Taming Massage Parlor Unity 6000.0.85f1 recompile), helper slice D1:

* TMP font assets / atlases / TMP Settings / TMP sprite assets
* global GUID referential integrity and render-reference fields
  (`m_LightingDataAsset`, `m_LightingSettings`, `m_Font`)
* 1x1 / placeholder texture scan
* independent verification and idempotent patch for the two stripped debug
  MonoBehaviours in `Assets/Scenes/MassageRoom.unity` (components `&1108`,
  `&1388`)

Baseline under audit: `C:/taming/UnityProject/Assets` prepared from the
previous taming-unity-export artifact (3,563 non-meta assets + 3,552 `.meta`
files = 7,115 files total, `files_compared: 7115` in
`evidence/changed_files_manifest.json`). The owner's rebuilt overlay and the new
IL-recovery export (run 52768422933, artifact 18249570915, announced 14:31Z on
#tam05) are a later basis; both patch tools are rerunnable/idempotent on it.

## Scripts

All scripts are Python 3 standard library only, default to dry-run/read-only and
write UTF-8 JSON with sorted keys.

### `audit_render_refs.py`

```powershell
python taming\assets\agent25_ref_audit\audit_render_refs.py `
  --project C:\taming\UnityProject `
  --summary-json audit_summary.json
# optional: --json full.json (large, includes per-shader/material arrays)
# optional: --strict (exit 1 if any ERR_*); --quiet
```

Schema `taming-tam05-agent25-render-audit-v3`.

### `fix_tmp_font_guids.py`

Rewrites the two stale stored source-font GUID fields on **dynamic** TMP font
assets (`m_AtlasPopulationMode: 1`) to the GUID of the already-resolved
`m_SourceFontFile` object reference + exported `.ttf/.otf`:

* `m_SourceFontFileGUID:`
* `m_CreationSettings.sourceFontFileGUID:`

Static fonts (`m_AtlasPopulationMode: 0`, `m_SourceFontFile: {fileID: 0}`) are
skipped (their stored GUID is upstream TMP legacy metadata and is not a
reference to an exported asset). Only the GUID token on those two lines is
replaced; BOM/line endings/length remain unchanged, writes are atomic temp +
`os.replace`, all files are pre-validated, and a second run is a no-op.

```powershell
python taming\assets\agent25_ref_audit\fix_tmp_font_guids.py --project C:\taming\UnityProject            # dry-run diff
python taming\assets\agent25_ref_audit\fix_tmp_font_guids.py --project C:\taming\UnityProject --check    # exit 1 if pending
python taming\assets\agent25_ref_audit\fix_tmp_font_guids.py --project C:\taming\UnityProject --apply --json plan.json
```

### `prune_massageroom_debug_components.py`

Removes exactly two zero-field `MonoBehaviour` documents from
`Assets/Scenes/MassageRoom.unity` and their two matching
`- component: {fileID: ...}` entries in the owning GameObjects, preserving the
GameObjects, transforms, all other components and every other byte:

| Component | Script GUID | GameObject | Class (from export.log L146-147) |
|---|---|---|---|
| `!u!114 &1108` | `dbbf95a7d8276e45c738f588a71798c2` | `&71` `ActionOrder` | `MassageDebugTool` |
| `!u!114 &1388` | `b59dea4edaf6998877c99268e575505e` | `&308` `Debug` | `LanguageDebugSwitcher` |

Pre-validation refuses to write unless: the scene is the expected one with a
unique document ID set; both target `m_Script` lines are exactly
`{fileID: 11500000, guid: <guid>, type: 3}`; each target has zero extra
serialized fields; each owning GameObject has the expected fileID/name and
exactly one matching `m_Component` entry; the component fileID is referenced
nowhere else; and each script GUID is absent from all project `.meta` files.
It is idempotent (`already_pruned` = no-op) and fails on a partial state.
`--verify` exits 0 only when already pruned and clean.

```powershell
python taming\assets\agent25_ref_audit\prune_massageroom_debug_components.py --project C:\taming\UnityProject             # dry-run
python taming\assets\agent25_ref_audit\prune_massageroom_debug_components.py --project C:\taming\UnityProject --apply `
  --expected-sha256 68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0
python taming\assets\agent25_ref_audit\prune_massageroom_debug_components.py --project C:\taming\UnityProject --verify
```

### `test_agent25_ref_audit.py`

Synthetic mini-project unit/CLI suite covering audit link classification,
TMP dynamic-vs-static parsing, 1x1 white sprite classification, missing-meta
`cs` vs non-`cs`, missing-script vs scriptless MonoBehaviour docs, render
fields, font GUID fix dry-run/check/apply/idempotency/BOM+CRLF preservation/
refusal on unresolved source, and prune dry-run/apply/verify/idempotency/BOM+
CRLF preservation/refusals (extra field, partial state, resolved GUID,
`--expected-sha256` gate).

```powershell
python -m unittest discover -s taming\assets\agent25_ref_audit -p "test_*.py" -v
# Ran 9 tests ... OK
```

## Confirmed baseline findings (from `evidence/baseline_audit_summary.json`)

* Assets 3,563 non-meta files; 3,552 `.meta` files with 3,552 unique GUIDs;
  0 duplicate GUIDs; 0 orphan/bad metas; 11 files without meta — all `.cs`
  (`INFO_SOURCE_SCRIPT_WITHOUT_META`), not MonoBehaviours (10 data/enum classes
  in `Scripts/Assembly-CSharp`, plus workflow-added `Editor/iOSBuild.cs`), so no
  scene/prefab can reference them by GUID. `ERR_MISSING_META` = 0.
* 9,317 external GUID references scanned; 2 unresolved unique GUIDs, 1
  occurrence each, both in `Scenes/MassageRoom.unity` (the two debug
  MonoBehaviours above). 0 other unresolved GUIDs.
* Render fields across all 9 scenes:
  * `m_LightingDataAsset`: 9 total, 9 `builtin` (`{fileID: 20201, guid:
    0000000000000000f000000000000000, type: 0}`, `unity_builtin_extra`) - not
    missing.
  * `m_LightingSettings`: 9 total, 9 null (`{fileID: 0}`).
  * `m_Font`: 817 total, 798 resolved to exported Font assets, 19 `builtin`
    (`{fileID: 10102, guid: 0000000000000000e000000000000000, type: 0}`,
    `unity_default_resources` default Arial); 0 unresolved. 12 exported Font
    assets total.
* Materials/shaders (owner overlay scope, not modified here): 54 materials,
  54 shader GUIDs resolved, 58/58 material texture refs resolved, 20 refs point
  to the 7 intentionally cleared dynamic TMP atlases (classified `INFO`, not
  error). 59 shaders, 59 `DummyShaderTextExporter` stubs and 54 materials on
  those stubs remain expected baseline errors until the owner overlay lands.
* TMP font assets (9): 2 static, 7 dynamic.
  * Static: `LiberationSans SDF` (250 glyphs / 250 chars, fallback ->
    `LiberationSans SDF - Fallback`), `Unity SDF` (1 glyph / 1 char, no source
    font ref, legacy stored GUIDs left untouched).
  * Dynamic (7): `Moneygraphy-Rounded SDF`, `Anton SDF`, `Bangers SDF`,
    `Electronic Highway Sign SDF`, `LiberationSans SDF - Fallback`,
    `Oswald Bold SDF`, `Roboto-Bold SDF`; `m_AtlasPopulationMode: 1`,
    `m_ClearDynamicDataOnBuild: 1`, 0 glyphs/0 chars, 1x1 transparent 90-byte
    atlas PNGs (`isReadable: 1`). All 7 `m_SourceFontFile` object refs resolve
    to exported `.ttf` GUIDs, while stored `m_SourceFontFileGUID` and
    `m_CreationSettings.sourceFontFileGUID` differ from the actual ref GUID
    (upstream-original project GUIDs). `m_CreationSettings.
    referencedFontAssetGUID` is also stale upstream data (INFO, unrelated to
    runtime source loading).
* TMP sprite assets (3): `Default Sprite Asset` (14/14), `DropCap Numbers`
  (14/14), `EmojiOne` (16/16) sprite characters/glyphs; materials and 512x512
  sprite-sheet PNGs resolve. `Resources/TMP Settings.asset`: all refs resolve
  (default font `LiberationSans SDF`, sprite `EmojiOne`, stylesheet, line-breaking
  assets). Manual settings-path audit (latent, not currently exercised): the
  serialized paths use title case (`Fonts & Materials/`, `Sprite Assets/`,
  `Color Gradient Presets/`) while the actual `Resources/` directories are
  lowercase (`fonts & materials/`, `sprite assets/`, `color gradient presets/`);
  `m_StyleSheetsResourcePath` is empty (actual `style sheets/`). TMP 3.2.0-pre.15
  `TMP_Text.cs` L7407/7440/7504/7794/7988 uses these settings paths only for
  rich-text `<font=...>`, `<sprite=...>`, `<gradient=...>` (and material `<font>`)
  `Resources.Load`; a full scan found **0** occurrences of those resource-loading
  tags in Assets text/scripts (only `<b>` and `<color=...>` in
  `localization/MassageTexts.txt`), so this is a latent iOS case-sensitive risk,
  not a current missing-reference error. Recommended overlay cleanup: lowercase
  the three settings paths.
* PNG scan: 898 PNGs, valid headers, 0 corrupted; 8 one-pixel PNGs = 7 dynamic
  TMP cleared atlases + `Texture2D/White1px.png` (89 B, 1x1 RGB opaque white
  `00ffffff`, referenced by `Sprite/White1px.asset`; classified
  `intentional_1x1_opaque_white_sprite`). Unclassified placeholders = 0.
* MonoBehaviours in scenes: 2 missing-script docs (`&1108`, `&1388`), 3
  scriptless docs with `m_Script: {fileID: 0}` in MassageRoom (docs 1209 GO
  157, 1333 GO 268, 1412 GO 330 restored TMP components, tam04 scope).

## Why the 1x1 dynamic atlases are expected (source-backed, pending Unity runtime test)

TMP 3.2.0-pre.15 source (`C:/taming/agent25_tmp320/package/`, package for
Unity 6000.0.85f1):

* `Scripts/Editor/TMP_PreBuildProcessor.cs:23-25`: on build, for dynamic/dynamic
  OS font assets with `clearDynamicDataOnBuild` and non-zero atlas width, calls
  `fontAsset.ClearCharacterAndGlyphTablesInternal()`.
* `Scripts/Editor/TMP_EditorResourceManager.cs:34`: same clearing condition
  (`atlasTexture.width > 1`) in editor resource-change callbacks.
* The exporter/prepared asset already has 0 glyphs/chars and 1x1 atlas; TMP
  runtime `LoadFontFace()` (`TMP_FontAsset.cs:1173-1205`) loads dynamic fonts
  from the serialized `m_SourceFontFile` object (line 1184); only in
  `UNITY_EDITOR` when it is null does it fall back to `SourceFont_EditorRef`
  (`SourceFont_EditorRef` getter lines 41-54 -> `GetSourceFontRef` callback ->
  `TMP_EditorResourceManager.GetSourceFontRef` lines 204-208 using
  `AssetDatabase.GUIDToAssetPath`).
* Dynamic glyph addition reinitializes a <=1 px atlas to the serialized
  `m_AtlasWidth`/`m_AtlasHeight` (1024x1024): `TMP_FontAsset.cs:1899-1906`,
  similarly 2126, 2407, 2614, 2984.
* `m_CreationSettings.sourceFontFileGUID` is only consumed by legacy migration
  (`TMP_FontAsset.cs:3728-3731`); `SetSourceFontGUID` is editor-only
  (`TMP_EditorResourceManager.cs:215-218`).

Conclusion: the 1x1 atlas PNGs are intentional cleared dynamic state, not
missing/corrupt placeholder art. The stale stored source-font GUIDs are
editor-side metadata; fixing them makes editor `SourceFont_EditorRef` resolve
correctly. **Runtime behavior is not yet verified in a real Unity 6000.0.85f1
player/build on this VM (no Unity editor installed; owner's copy lost in reset)
— treat runtime atlas reinitialization as a source-backed hypothesis pending
Unity/iOS build test.**

## Applied-result evidence on a full copy (`C:/taming/agent25_test_project`)

Commands were run against a byte copy of the baseline `Assets/` (7,115 files).
Before/after tree comparison (`evidence/changed_files_manifest.json`):
**7,115 compared, 7,107 unchanged, exactly 8 changed**, no added/removed files.

* 7 dynamic TMP `.asset` files: only 2 lines changed each (same byte length,
  BOM/line endings unchanged; baseline LF, no BOM).
* `Assets/Scenes/MassageRoom.unity`: sha256
  `68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0` ->
  `1aff2de2583932429017ff98372be5d4d83e30d0f8dc13332dbf27e1dae086d0`,
  875,343 -> 874,596 bytes, 31,863 -> 31,837 LF lines (26 removed lines: 2
  `m_Component` entries + 2 x 12-line MonoBehaviour docs), 0 CRLF, no BOM.
  (Matches owner agent-52's planned prune design; base sha256 confirms same
  input.)
* Output evidence files:
  * `evidence/baseline_audit_summary.json` — compact baseline audit.
  * `evidence/patched_audit_summary.json` — after both fixes:
    `missing_script_guid_docs=0`, unresolved GUIDs=0, no dynamic source-GUID
    warnings; remaining errors are only 59 dummy shader + 54 material shader
    dummy (owner overlay scope), warnings 3 scriptless MonoBehaviours, infos 45.
  * `evidence/tmp_font_guid_fix_check_before.json` (`--check` exit 1, 7 pending),
    `evidence/tmp_font_guid_fix_apply.json` (exit 0), and
    `evidence/tmp_font_guid_fix_apply_second.json` (idempotent, 0 pending,
    7 already consistent).
  * `evidence/prune_dry_run_plan.json` (plan, 0 errors, 26 removed lines),
    `evidence/prune_apply_second_idempotent.json` (already_pruned),
    `evidence/prune_verify_after.json` (`--verify` exit 0).
  * `evidence/changed_files_manifest.json` (sha256 + byte/LF counts for all
    changed files).

## Limitations / handoff

* No local Unity 6000.0.85f1 editor: no real import/compile/iOS build PASS is
  claimed. All "OK" results are script/unit/synthetic-tree verification.
* Baseline is the current prepared `C:\taming\UnityProject`; the new
  IL-recovery export (run 52768422933) and owner's 59-shader/material/MassageRoom
  overlay must be re-audited with `audit_render_refs.py` after landing. New
  export notes 69 `.cs` without `.cs.meta` and same debug MonoBehaviour
  failures; `audit_render_refs.py` reports missing-meta `.cs` as INFO and
  missing-script GUIDs as ERR if still present.
* Out of scope/not duplicated: Spine atlas/skeleton + 59-shader overlay +
  package/iOS/Metal prerequisites (agent-50 D2), material keyword contract
  (agent-41), custom shaders/URP assets (agent-35), broad missing-script/shader
  cross-ref (agent-45), tam04 scene overlay (agent-56).
