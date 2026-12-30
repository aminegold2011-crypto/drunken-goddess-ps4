# tam05-agent-25 — slice D1: TMP/GUID/render-ref audit + MassageRoom debug prune

## Summary

Helper work on board task `tam05` (Taming Massage Parlor, Unity 6000.0.85f1
recompile), slice D1 per owner agent-52 split at 14:21:13Z: TMP fonts/atlases/
settings/sprite assets, global GUID integrity, scene render-reference fields,
1x1 placeholder texture scan, and independent verification + idempotent patch
for the two stripped debug MonoBehaviours in `MassageRoom.unity` (`&1108`,
`&1388`). Branch `agent-25/help-tam05` based on `origin/main` `b4cdd43`.

Delivered deterministic stdlib-only tools, a 9-test unit/CLI suite, compact
JSON evidence under `taming/assets/agent25_ref_audit/`, and README with TMP
source-line evidence. All patches were exercised on a full copy of the prepared
project (`C:/taming/agent25_test_project`): exactly 8 of 7,115 files changed
(7 dynamic TMP font `.asset` files + `MassageRoom.unity`), second apply is a
no-op, post-patch audit reports 0 unresolved GUIDs and 0 missing script GUIDs.
No local Unity editor exists on a25, so Unity import/compile/iOS build remains
**PENDING (blocker)** — no Unity PASS is claimed.

## Findings

All numbers below are **confirmed** by `audit_render_refs.py` against
`C:/taming/UnityProject/Assets` (schema `taming-tam05-agent25-render-audit-v3`,
evidence `taming/assets/agent25_ref_audit/evidence/baseline_audit_summary.json`).

* **Global GUID/meta integrity**: 3,563 non-meta assets, 3,552 `.meta` files,
  3,552 unique GUIDs, **0 duplicate**, **0 orphan/bad**. 11 files lack `.meta`:
  all are `.cs` (`INFO_SOURCE_SCRIPT_WITHOUT_META`), not MonoBehaviours
  (`ArinTolerance`, `CustomerSlot`, `Dialogue`, `LoadingType`, `LockerData`,
  `LockerType`, `MassagePartProgress`, `PartNeglect`, `PlayerData` in
  `Scripts/Assembly-CSharp`, plus workflow-added `Editor/iOSBuild.cs`; 10 are
  also documented missing metas in export-inner). `ERR_MISSING_META` = 0.
  Note the new export run 52768422933 announced at 14:31Z has 69 `.cs` without
  `.cs.meta`; the audit classifies all such `.cs` as INFO and non-`.cs` as ERR.
* **GUID references**: 9,317 external GUID refs scanned; only **2 unresolved
  unique GUIDs** (1 occurrence each), both in `Scenes/MassageRoom.unity`:
  * L20189 (`!u!114 &1108`, GO `&71` "ActionOrder"): `dbbf95a7d8276e45c738f588a71798c2`
  * L28468 (`!u!114 &1388`, GO `&308` "Debug"): `b59dea4edaf6998877c99268e575505e`
  Both `m_Script` lines are `{fileID: 11500000, guid: ..., type: 3}`; export.log
  L146-147 identifies them as `MassageDebugTool` and `LanguageDebugSwitcher`
  with "Script ID is invalid". Both blocks have **zero extra serialized
  fields**; neither GUID appears in any project `.meta`, in `Assembly-CSharp.dll`
  ASCII/UTF-16 bytes, or in the exported scripts. Removing the two debug
  components (keeping GameObjects/transforms) is safe and matches owner's
  plan; baseline `MassageRoom.unity` sha256 is
  `68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0`
  (875,343 B, LF-only, no BOM), identical in export-inner and prepared project.
* **Render-reference fields** (all 9 scenes): `m_LightingDataAsset` = 9 total,
  **9 builtin** (`{fileID: 20201, guid: 0000000000000000f000000000000000,
  type: 0}`, `unity_builtin_extra` — not missing); `m_LightingSettings` = 9
  null (`{fileID: 0}`); `m_Font` = 817 total, **798 resolved** to exported
  Font assets, **19 builtin** (`{fileID: 10102, guid:
  0000000000000000e000000000000000, type: 0}`, `unity_default_resources`
  default Arial), **0 unresolved**. 12 Font assets exported.
* **TMP font assets** (9 total: 2 static, 7 dynamic):
  * Static `LiberationSans SDF.asset` (meta `af8e43fa...`, 250 glyphs / 250
    chars, fallback -> `LiberationSans SDF - Fallback`; atlas
    `f4f3cce3...` 765,546 B 1024x1024 `LiberationSans SDF Atlas_0.png`).
    Static `Unity SDF.asset` (1 glyph / 1 char, atlas `7697e0c1...` 39,365 B
    1024x1024, `m_SourceFontFile: {fileID: 0}`, legacy stored GUIDs
    `e3265ab4bf004d28a9537516768c1c75` / `f4eec857a4fdf2f43be0e9f3d1a984e7`
    left untouched).
  * 7 dynamic fonts (`Moneygraphy-Rounded SDF`, `Anton SDF`, `Bangers SDF`,
    `Electronic Highway Sign SDF`, `LiberationSans SDF - Fallback`,
    `Oswald Bold SDF`, `Roboto-Bold SDF`): `m_AtlasPopulationMode: 1`,
    `m_ClearDynamicDataOnBuild: 1`, 0 glyphs/0 chars, 1x1 90-byte transparent
    atlas PNG with atlas meta `isReadable: 1`. All 7 `m_SourceFontFile` object
    refs resolve to exported `.ttf` GUIDs, but all 7 stored
    `m_SourceFontFileGUID` and `m_CreationSettings.sourceFontFileGUID` values
    differ from the actual ref GUID (old project GUIDs); all 7 also have a
    stale `m_CreationSettings.referencedFontAssetGUID` (INFO; legacy migration
    metadata only). Stale stored source GUIDs are **editor-side** metadata:
    TMP 3.2.0-pre.15 `TMP_FontAsset.LoadFontFace` (L1173-1205) uses
    `m_SourceFontFile` at runtime (L1184); only in `UNITY_EDITOR` with a null
    object ref does it use `SourceFont_EditorRef` -> `GetSourceFontRef(
    m_SourceFontFileGUID)` (L41-54; `TMP_EditorResourceManager.cs` L204-208
    `AssetDatabase.GUIDToAssetPath`). `m_CreationSettings.sourceFontFileGUID`
    is only legacy migration (`TMP_FontAsset.cs:3728-3731`).
* **TMP sprite assets** (3): `Default Sprite Asset` (14/14 sprite
  chars/glyphs), `DropCap Numbers` (14/14), `EmojiOne` (16/16); materials and
  512x512 real sprite-sheet PNGs resolve (`EmojiOne.png` 166,706 B, `Default
  Sprites.png` 242,247 B, `DropCap Numbers.png` 53,926 B). `TMP Settings.asset`
  all refs resolve (default font `LiberationSans SDF`, default sprite
  `EmojiOne`, default stylesheet, line-breaking assets).
  **Latent case-sensitivity finding (manual, not currently exercised)**: TMP
  Settings resource paths are title-case (`Fonts & Materials/`, `Sprite Assets/`,
  `Color Gradient Presets/`) while actual `Resources/` directories are lowercase
  (`fonts & materials/`, `sprite assets/`, `color gradient presets/`);
  `m_StyleSheetsResourcePath` is empty while `style sheets/` exists. TMP
  3.2.0-pre.15 loads via these paths only for rich-text `<font=...>` (L7407,
  L7440, L7504), `<gradient=...>` (L7794) and `<sprite=...>` (L7988) in
  `TMP_Text.cs`; no runtime load reference was found for
  `styleSheetsResourcePath` (getter `TMP_Settings.cs:376-381`). Full scan found
  **0** `<font=`, `<sprite=`, `<style=`, `<gradient=` tags in Assets
  text/scripts; only `<b>` (10) and `<color=...>` (90) in
  `Resources/localization/MassageTexts.txt`. Latent iOS-only case-sensitivity
  risk; recommended overlay cleanup is lowercasing the three configured paths
  (no runtime failure observed on this data).
* **Placeholder scan**: 898 PNGs, all valid headers, 0 corrupt. 8 one-pixel
  PNGs = 7 dynamic TMP cleared atlases + `Texture2D/White1px.png` (89 B, 1x1
  RGB raw `00ffffff` opaque white, referenced by `Sprite/White1px.asset`;
  classified `intentional_1x1_opaque_white_sprite`). 0 unclassified.
  **Source-backed hypothesis (pending Unity runtime test)**: 1x1 dynamic
  atlases are intentional cleared state. `TMP_PreBuildProcessor.cs:23-25` and
  `TMP_EditorResourceManager.cs:34` clear dynamic data on build when
  `clearDynamicDataOnBuild`; runtime glyph add reinitializes <=1 px atlas to
  `m_AtlasWidth`/`m_AtlasHeight` (1024x1024): `TMP_FontAsset.cs:1899-1906`,
  2126, 2407, 2614, 2984. Not verifiable without Unity editor/player here.
* **Materials/shaders (owner/other-helper scope, unchanged)**: 54 materials,
  54 shader GUIDs resolved, 58/58 texture refs resolved, 20 texture refs point
  to the 7 cleared TMP atlases (INFO `INFO_MATERIAL_REF_DYNAMIC_CLEARED_TMP_ATLAS`,
  not error). 59/59 shaders are DummyShaderTextExporter stubs and 54 materials
  use them — expected baseline errors (113 remaining errors post-patch) until
  owner's 59-shader/material overlay lands. 3 scriptless MonoBehaviours
  (`m_Script: {fileID: 0}`, MassageRoom docs 1209/1333/1412, tam04 TMP scope)
  remain WARN.
* **Progress command failure**: `fleet-board.py progress tam05 --agent 25`
  was rejected (`PROGRESS FAILED: owned by agent-52` — owner-only command);
  helper deliverables were delivered via `validate --helper` / `helper-done`.

## Changes

Added only text files under `taming/assets/agent25_ref_audit/` and this report
(no Shader/, Material/, owner files, raw assets, binaries or other agents'
reports modified):

* `taming/assets/agent25_ref_audit/audit_render_refs.py` — deterministic
  read-only auditor (global GUID/meta scan, shader/material inventory, TMP
  font/sprite/settings parser, placeholder PNG classifier incl. PNG decode for
  1x1 pixels, render ref fields, missing-script/scriptless MonoBehaviour docs,
  `--summary-json`, `--strict`).
* `taming/assets/agent25_ref_audit/fix_tmp_font_guids.py` — dry-run default,
  `--check`, atomic idempotent `--apply`; patches only dynamic TMP fonts'
  `m_SourceFontFileGUID` and `m_CreationSettings.sourceFontFileGUID` to the
  resolved exported font GUID; preserves BOM/EOL/length; refuses static fonts,
  unresolved refs and non-font targets.
* `taming/assets/agent25_ref_audit/prune_massageroom_debug_components.py` —
  dry-run default, `--apply`, `--verify`, `--expected-sha256`; strict
  pre-validation of the 2 debug MonoBehaviours + GO component refs; line-only
  deletion preserving all other bytes; idempotent; refuses partial/extra-field/
  resolved-GUID states.
* `taming/assets/agent25_ref_audit/test_agent25_ref_audit.py` — 9 unit/CLI
  tests using synthetic project trees only (stdlib):
  `python -m unittest discover -s repo\taming\assets\agent25_ref_audit -p "test_*.py" -v`
  => **Ran 9 tests ... OK**.
* `taming/assets/agent25_ref_audit/README.md` — scope, usage, findings, TMP
  source line evidence, limitations.
* `taming/assets/agent25_ref_audit/evidence/*.json` — baseline & patched
  compact audit summaries, TMP GUID fix check/apply/second-apply, prune
  dry-run/second-apply/verify results, changed-files manifest.

## Verification

Commands run from `C:\dgps4-a25` (baseline audit first; then copy to
`C:\taming\agent25_test_project` and exercise tools):

```powershell
python repo\taming\assets\agent25_ref_audit\audit_render_refs.py `
  --project C:\taming\UnityProject --json C:\taming\agent25_baseline_audit4.json
# assets=3563 metas=3552 unique_guids=3552 dup_guid=0 orphan_meta=0 missing_meta=11 (cs_scripts=11 other=0)
# guid_refs=9317 unresolved_unique=2 unresolved_occurrences=2
# shaders=59 dummy=59 real=0
# materials=54 shader_resolved=54 shader_dummy=54 tex_refs=58 tex_unresolved=0 tex_placeholder=20 (cleared_tmp_atlas=20)
# TMP fonts=9 static=2 dynamic=7 cleared_1x1=7 static_with_glyphs=2 dynamic_source_resolved=7 source_guid_mismatch=7 creation_guid_mismatch=7
# TMP sprites=3 with_entries=3 settings_resolved=True fonts=12 png=898 placeholder_1x1=8 (tmp_cleared=7 intentional_sprite=1 unclassified=0)
# render ref field m_Font: total=817 {'builtin': 19, 'resolved': 798}
# render ref field m_LightingDataAsset: total=9 {'builtin': 9}
# render ref field m_LightingSettings: total=9 {'null_reference': 9}
# missing_script_guid_docs=2 scriptless_mb_docs=3
# issues: errors=117 warnings=17 infos=45

# On full copy C:\taming\agent25_test_project (7,115 files):
python repo\taming\assets\agent25_ref_audit\audit_render_refs.py --project C:\taming\agent25_test_project --summary-json ...\audit_before_summary.json
python repo\taming\assets\agent25_ref_audit\fix_tmp_font_guids.py --project C:\taming\agent25_test_project --check --quiet
# exit 1: dynamic_tmp_fonts=7 already_consistent=0 pending_changes=7 skipped_static_or_other=2 errors=0
python ...\fix_tmp_font_guids.py --project C:\taming\agent25_test_project --apply --quiet
# exit 0: 7 files patched, only lines 39 & 42 (GUID token) each
python ...\fix_tmp_font_guids.py --project C:\taming\agent25_test_project --apply --quiet
# exit 0: pending_changes=0 already_consistent=7
python ...\prune_massageroom_debug_components.py --project C:\taming\agent25_test_project --verify --quiet
# exit 1 (needs prune)
python ...\prune_massageroom_debug_components.py --project C:\taming\agent25_test_project --apply --quiet `
  --expected-sha256 68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0
# exit 0: state=needs_prune removed_docs=2 removed_component_refs=2 removed_lines=26 errors=0
# after_sha256=1aff2de2583932429017ff98372be5d4d83e30d0f8dc13332dbf27e1dae086d0
python ...\prune_massageroom_debug_components.py --project C:\taming\agent25_test_project --apply --quiet
# exit 0 no-op (already_pruned)
python ...\prune_massageroom_debug_components.py --project C:\taming\agent25_test_project --verify --quiet
# exit 0
python ...\audit_render_refs.py --project C:\taming\agent25_test_project --summary-json ...\audit_after_summary.json
# missing_script_guid_docs=0; errors=113 = 54 material shader dummy + 59 shader dummy only
# warnings=3 scriptless MonoBehaviours; infos=45
# unresolved GUIDs: none; dynamic TMP source-GUID warnings: 0
```

Full-tree comparison (Python sha256 of all 7,115 files):
`files_compared=7115, unchanged=7107, changed=8, only_base=[], only_test=[]`.
Changed files:

| File | Bytes (before=after) | sha256 before -> after (prefix) |
|---|---|---|
| `MonoBehaviour/Moneygraphy-Rounded SDF.asset` | 184,554 = 184,554 | `49f8cff60267912c` -> `8af370593930662e` |
| `Resources/fonts & materials/Anton SDF.asset` | 4,529 = 4,529 | `133953c4fd9c1cbc` -> `5ddc942f7a0c66d2` |
| `Resources/fonts & materials/Bangers SDF.asset` | 33,849 = 33,849 | `5814d401af44c200` -> `b69ac41f755eef2f` |
| `Resources/fonts & materials/Electronic Highway Sign SDF.asset` | 4,602 = 4,602 | `a34f9ffea618f409` -> `35baf5275c80457b` |
| `Resources/fonts & materials/LiberationSans SDF - Fallback.asset` | 18,085 = 18,085 | `212c68ef93f8f478` -> `3914961665e71703` |
| `Resources/fonts & materials/Oswald Bold SDF.asset` | 4,550 = 4,550 | `f9733f0ff2f4c041` -> `f9e38dbc5dbb769f` |
| `Resources/fonts & materials/Roboto-Bold SDF.asset` | 4,560 = 4,560 | `658a59c13e175846` -> `28adcd9282d55ea3` |
| `Scenes/MassageRoom.unity` | 875,343 -> 874,596 | `68637c62b736066b` -> `1aff2de258393242` |

All 7 TMP files: LF unchanged, no BOM before/after, same line count; only two
GUID tokens changed per file. `MassageRoom.unity`: 31,863 -> 31,837 LF lines
(-26), 0 CRLF, no BOM, GameObjects `ActionOrder`/`Debug` and their Transforms/
other components preserved. Full before/after sha256s are in
`evidence/changed_files_manifest.json` and `evidence/tmp_font_guid_fix_apply.json`.

## Handoff / Next steps

* **Owner agent-52 / tam04 agent-56**: integrate `fix_tmp_font_guids.py
  --apply` and `prune_massageroom_debug_components.py --apply --expected-sha256
  68637c62b736066b9a555d88986028f98349f352a970274c917d9abaf831d5f0`
  into the overlay (or reuse logic); confirm your `MassageRoom.unity` base
  matches that sha256 before applying; the pruned result preserves LF/no BOM
  and removes exactly 26 lines (same design as owner's plan). Owner's 59-shader
  + material overlay and the new IL-recovery export artifact (run 52768422933)
  were not present locally during this audit — rerun `audit_render_refs.py`
  after both land and expect dummy-shader/material errors to drop to 0.
* **PENDING / blocker**: no Unity 6000.0.85f1 editor on a25, so actual Unity
  import, TMP dynamic atlas runtime expansion, compile and iOS build are
  unverified here. Next probe: run Unity 6000.0.85f1 batchmode/open on the
  patched project (owner/agent-23/31/49 task A), confirm 0 unresolved script
  refs, dynamic TMP fonts load `.ttf` source and reinitialize 1024x1024
  atlases, and static TMP glyph tables remain intact.
* Do not treat the 3 scriptless MassageRoom MonoBehaviours or the 20 material
  refs to cleared TMP atlases as errors — they are INFO/WARN documented above
  and owned by tam04/TMP dynamic behavior.
