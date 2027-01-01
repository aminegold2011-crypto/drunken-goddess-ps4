# Taming repair overlay (tam12 candidate, overlay revision 3)

Unified text-only overlay for export run `52770793666` (MDRG main `4fcdb10`).
Generated deterministically by `taming/tam12/agent-2/build_wave2_candidate.py` in the DG fleet repo.

## Contents (447 files, 3777935 bytes)

- **tam02** (`agent-59/tam02` @ `39551715`): wave-1 recovered scripts;
  excludes `Properties/AssemblyInfo.cs` and `_PrivateImplementationDetails_.cs`.
- **tam04** (`agent-56/tam04` @ `a794459a`): curated project/settings/plugin-meta/scene-meta fixes.
- **tam05** (`agent-52/tam05` @ `b4bf4545`): shader/support overlay + pruned `MassageRoom.unity`.
- **tam09**: 2 clean wave-2 `Assembly-CSharp` override(s): agent-38/tam09 @ 2b340958 (2 clean 0-err/0-marker Assembly-CSharp overrides: TargetManager.cs, Lobby/DateSkip/CalendarGridUI.cs)
- **tam10**: 12 clean wave-2 `Assembly-CSharp` override(s): agent-9/tam10 @ 96667641 (12 clean 0-err/0-marker Assembly-CSharp overrides; OrderMenuBuilder.cs is PARTIAL: 3 IL-lost switch methods + 3 state-dependent entries omitted, labelled in file)
- **tam11**: 10 clean wave-2 `Assembly-CSharp` override(s): agent-18/tam11 @ 5478b0fc (10 clean 0-err/0-marker Assembly-CSharp overrides; VersionLabel.cs and PoseChangeTalk.cs carry labelled HYPOTHESIS/unrecovered details; TowelOffer skipped; supersedes tam02 LockerMiniGame/LockerHotspot.cs)
- **tam12-shaders**: 2 extra overlay file(s): agent-52/help-tam12 @ 5718cb9d (2 reconstructed UI shaders UI_HeartSaturation.shader + UI_Multiply.shader reworded comment-only to drop literal DummyShaderTextExporter; shader code/property blocks unchanged; preflight dummy_shaders 2->0)
- **tam12-markers-partial**: 4 marker-file override(s) (PARTIAL, see labels below): tam12 marker-file IL-faithful hard-marker fixes on the tam02 wip_partial base (4 files, 5 hard markers cleared; labelled PARTIAL/UNRECOVERED, not full 0/0)
- `deletions.json`: 6 superseded TMP stub `.shader`/`.shader.meta` paths (unchanged from tam07).

### Wave-2 integration notes (latest clean override wins)

Superseded paths in this build:

- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs`: tam02 -> tam11
- `Assets/Shader/UI_HeartSaturation.shader`: tam05 -> tam12-shaders
- `Assets/Shader/UI_Multiply.shader`: tam05 -> tam12-shaders

- tam09/tam10/tam11 sources are 0-error / 0-active-marker files (verified by the tam12
  full-tree Roslyn run); no `wip_partial` file was promoted as a clean override.
- tam08 delivered no clean override (DemoShowcase remains WIP/partial and is not included).
- `Reception/Controllers/OrderMenuBuilder.cs` (tam10) is **PARTIAL**: three IL-lost
  switch methods (`AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed`) and three
  state-dependent entries are documented losses; the override is 0 errors/0 markers but
  is not a complete recovery.
- `WRMY/VersionLabel.cs` and `PoseChangeTalk.cs` (tam11) carry labelled HYPOTHESIS /
  UNRECOVERED details documented in tam11's report and in-file comments; `TowelOffer`
  was skipped by tam11.
- a52's 2 reconstructed UI shaders (`UI_HeartSaturation.shader`, `UI_Multiply.shader`)
  replace the tam05 copies; only the header comment was reworded to remove the literal
  `DummyShaderTextExporter` token flagged as a false-positive dummy shader warning.

### Labels (PARTIAL / UNRECOVERED overrides)

- `Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs`: PARTIAL/UNRECOVERED: 1 hard end-of-method marker(s) cleared with recovered Assembly-CSharp.dll IL (HandleClick RVA 0x2acec); file still carries 187 raw Cpp2IL decompiler markers/errors - NOT a full 0/0 recovery.
- `Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs`: PARTIAL/UNRECOVERED: 1 hard end-of-method marker(s) cleared with recovered Assembly-CSharp.dll IL (AddLayoutHeight RVA 0x3dab8); file still carries 121 raw Cpp2IL decompiler markers/errors - NOT a full 0/0 recovery.
- `Assets/Scripts/Assembly-CSharp/PoseChangeTalk.cs`: HYPOTHESIS/UNRECOVERED details documented in tam11 report and in-file comments; 0 Roslyn errors/0 markers.
- `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`: PARTIAL/UNRECOVERED: 2 hard end-of-method marker(s) cleared with recovered Assembly-CSharp.dll IL (StartOutfitChangeFlow b__2 RVA 0x1f0d54 + b__3 RVA 0x1f0dbc); file still carries 1476 raw Cpp2IL decompiler markers/errors - NOT a full 0/0 recovery.
- `Assets/Scripts/Assembly-CSharp/Reception/Controllers/OrderMenuBuilder.cs`: PARTIAL (tam10): 3 IL-lost switch methods (AddPoseTransitions, AddIfAllowed, IsPoseAllowed) and 3 state-dependent entries omitted; 0 Roslyn errors/0 markers but not a complete recovery.
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs`: PARTIAL/UNRECOVERED: 1 hard end-of-method marker(s) cleared with recovered Assembly-CSharp.dll IL (Refresh RVA 0x177244 false fall-through); file still carries 412 raw Cpp2IL decompiler markers/errors - NOT a full 0/0 recovery.
- `Assets/Scripts/Assembly-CSharp/WRMY/VersionLabel.cs`: HYPOTHESIS/UNRECOVERED details documented in tam11 report and in-file comments; 0 Roslyn errors/0 markers.

## Apply

Requires the patched `scripts/taming/apply_taming_overlay.py` in this candidate
(root `deletions.json` support; the unpatched main applier rejects the root file):

```sh
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
```

The workflow `.github/workflows/taming-ios.yml` defaults are `export_run_id: 52770793666`
and `overlay_revision: 3` so the Unity Library cache key is invalidated for this overlay.

## Verification status

See `reports/helpers/tam12-agent-2.md` and `taming/tam12/agent-2/evidence/`.
