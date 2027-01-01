# Taming repair overlay (tam12 candidate, overlay revision 3)

Unified text-only overlay for export run `52770793666` (MDRG main `4fcdb10`).
Generated deterministically by `taming/tam12/build_candidate.py` in the DG fleet repo.

## Contents (447 files, 3778058 bytes)

- **tam02** (`agent-59/tam02` @ `39551715`): wave-1 recovered scripts;
  excludes `Properties/AssemblyInfo.cs` and `_PrivateImplementationDetails_.cs`.
- **tam04** (`agent-56/tam04` @ `a794459a`): curated project/settings/plugin-meta/scene-meta fixes.
- **tam05** (`agent-52/tam05` @ `b4bf4545`): shader/support overlay + pruned `MassageRoom.unity`.
  - preflight shader fixes from `agent-52/help-tam12` @ `5718cb9d` replaced: `Assets/Shader/UI_HeartSaturation.shader`, `Assets/Shader/UI_Multiply.shader` (header comment reword only; fixes 2 validator false-positive warnings).
- **tam09**: 2 clean wave-2 `Assembly-CSharp` override(s): agent-38/tam09 @ 2b340958 (2 clean 0-err/0-marker Assembly-CSharp overrides: TargetManager.cs, Lobby/DateSkip/CalendarGridUI.cs)
- **tam10**: 12 clean wave-2 `Assembly-CSharp` override(s): agent-9/tam10 @ 96667641 (12 clean 0-err/0-marker Assembly-CSharp overrides; OrderMenuBuilder.cs is PARTIAL: 3 IL-lost switch methods + 3 state-dependent entries omitted, labelled in file)
- **tam11**: 10 clean wave-2 `Assembly-CSharp` override(s): agent-18/tam11 @ 5478b0fc (10 clean 0-err/0-marker Assembly-CSharp overrides; VersionLabel.cs and PoseChangeTalk.cs carry labelled HYPOTHESIS/unrecovered details; TowelOffer skipped; supersedes tam02 LockerMiniGame/LockerHotspot.cs)
- **tam12-markers**: 4 marker-file override(s): see labels below and `manifest.json`.
- `deletions.json`: 6 superseded TMP stub `.shader`/`.shader.meta` paths (unchanged from tam07).

### Wave-2 integration notes (latest clean override wins)

- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/LockerHotspot.cs`: tam02 -> tam11
- tam09/tam10/tam11 sources are 0-error / 0-active-marker files (verified by the tam12
  full-tree Roslyn run); no `wip_partial` file was promoted. tam08 delivered no clean
  override (DemoShowcase remains WIP/partial and is not included).
- `Reception/Controllers/OrderMenuBuilder.cs` (tam10) is **PARTIAL**: three IL-lost
  switch methods (`AddPoseTransitions`, `AddIfAllowed`, `IsPoseAllowed`) and three
  state-dependent entries are documented losses; the override is 0 errors/0 markers but
  is not a complete recovery.
- `WRMY/VersionLabel.cs` and `PoseChangeTalk.cs` (tam11) carry labelled HYPOTHESIS /
  UNRECOVERED details documented in tam11's report and in-file comments; `TowelOffer`
  was skipped by tam11.

### Labels for tam12 marker-file overrides

- `Assets/Scripts/Assembly-CSharp/ActionEntryButton.cs`: tam12 MARKER-FIX ONLY: raw388 script with HandleClick RVA 0x2acec rewritten from recovered IL (customPress!=null return; customClick!=null invoke+return; else SelectAction). Remaining raw decompiler diagnostics not fully reconstructed.
- `Assets/Scripts/Assembly-CSharp/ArinNextPanel.cs`: tam12 MARKER-FIX ONLY: raw388 script with AddLayoutHeight RVA 0x3dab8 rewritten from recovered IL (AddComponent<LayoutElement>(); minHeight=height). Remaining raw decompiler diagnostics not fully reconstructed.
- `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`: tam12 MARKER-FIX ONLY: raw388 script with StartOutfitChangeFlow lambdas b__2 (RVA 0x1f0d54) and b__3 (RVA 0x1f0dbc) rewritten from recovered IL (onOutfitChange(); onFinish();). Remaining raw decompiler diagnostics not fully reconstructed.
- `Assets/Scripts/Assembly-CSharp/Reception/Controllers/OrderMenuBuilder.cs`: tam10 PARTIAL override: 3 IL-lost switch methods (AddPoseTransitions, AddIfAllowed, IsPoseAllowed) and 3 state-dependent entries omitted, labelled in file; 0 errors/0 markers but not a complete recovery.
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatusPage.cs`: tam12 MARKER-FIX ONLY: raw388 script with Refresh RVA 0x177244 false-path Cpp2IL stack-warning stub + stray end-of-method marker replaced by return; (IL-faithful: false path returns, equivalent to true path br IL_0593 ret; IL_05ef reached via earlier goto IL_0105 / goto IL_05ef). Remaining raw decompiler diagnostics not fully reconstructed.

## Apply

Requires the patched `scripts/taming/apply_taming_overlay.py` in this candidate
(optional root `deletions.json` support; old script rejects the root file):

```sh
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
```

The workflow `.github/workflows/taming-ios.yml` defaults are `export_run_id: 52770793666`
and `overlay_revision: 3` so the Unity Library cache key is invalidated for this overlay.

## Verification status

See `reports/taming/tam12.md` and `taming/tam12/evidence/` for exact verification evidence.
