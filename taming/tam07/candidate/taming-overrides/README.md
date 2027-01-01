# Taming repair overlay (tam07 candidate, overlay revision 2)

Unified text-only overlay for export run `52770793666` (MDRG main
`4fcdb10`). Generated deterministically by
`taming/tam07/build_candidate.py` in the DG fleet repo.

## Contents (420 files, 2810463 bytes)

- `Assets/Scripts/Assembly-CSharp/**/*.cs` - **234** recovered
  scripts from tam02 (`agent-59/tam02`); excludes `Properties/AssemblyInfo.cs`
  and `_PrivateImplementationDetails_.cs` (dropped by `prepare_project.py`).
- **94** curated project/settings/plugin-meta/scene-meta fixes from
  tam04 (`agent-56/tam04`); excludes the stale
  `Assets/Scripts/Assembly-CSharp/_PrivateImplementationDetails_.cs.meta` and the
  old-baseline `Assets/Scenes/MassageRoom.unity` (GUID-randomised vs run
  52770793666).
- **92** files from tam05 (`agent-52/tam05`, `apply_tam05.py` on a
  fresh run-52770793666 project): 56 replacement `.shader` files, 3 TMP
  `.shadergraph` + 3 `.shadergraph.meta` (same GUIDs as the removed stubs),
  9 `.cginc`, 2 `.hlsl`, 7 semantic material patches and the pruned
  `Assets/Scenes/MassageRoom.unity` (sha256
  `9173c31bcb6150a2641b4c52516d7b7b89fe4fbd275593ccb20767f4b48fbddd`,
  GUID-normalised `0f3d295e786b2f3197fe6b8fd524966f21a9d5ca6ac88d603b05147ff230fd78`,
  removing uncalled `MassageDebugTool`/`LanguageDebugSwitcher` components).
- `deletions.json` - the 3 superseded stub `.shader` files and their `.shader.meta`
  files (6 paths) replaced by the `.shadergraph` assets (same GUIDs).

## Apply

Requires the patched `scripts/taming/apply_taming_overlay.py` in this candidate
(optional root `deletions.json` support; old script rejects the root file):

```sh
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
```

The workflow `.github/workflows/taming-ios.yml` defaults are bumped to
`export_run_id: 52770793666` and `overlay_revision: 2` so the UI
cache key is invalidated.

## Verification status

On a freshly prepared run-52770793666 project the overlay applies cleanly
and tam05 verification passes 15/15 checks (59/59 stub GUIDs resolved, 0
unresolved YAML GUID references). `validate_taming_project.py` still reports
**1 error (4 files)**: `ActionEntryButton.cs`, `ArinNextPanel.cs`,
`Reception/Controllers/CommandExecutor.cs` (2 markers) and `WRMY/Lobby/HStatusPage.cs`
retain raw Cpp2IL hard markers because tam02 did not deliver clean overrides for
them; Unity Editor import/compile is therefore expected to fail preflight until
tam08-tam11/tam12 overrides land. `validate_taming_project.py` also emits a
non-fatal warning for 2 shaders whose header comments mention the generator
string `DummyShaderTextExporter` (bytes are tam05-exact; verify_overlay reports
0 dummy markers).
