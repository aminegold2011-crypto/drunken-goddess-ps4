# Taming repair overlay (wave-3 merged candidate, overlay revision 5)

Text-only overlay for export run `52770793666` (MDRG base `4fcdb10`),
built on the tam12 candidate (agent-38/tam12 @ 83a54ad056, overlay revision 3) plus
tam13 (26 clean overrides) and the audited wave-3 merged overrides.

## Contents (539 files, 4875874 bytes)

- base tam12 overlay (447 files): tam02, tam04, tam05, tam09, tam10, tam11, tam12-markers (see manifest sources/labels);
- **tam13** (26 clean 0-error/0-marker Assembly-CSharp overrides, agent-59/tam13 @ d25b476c):
  24 new paths + 2 replacing tam12 files (`Hstatus2Manager.cs`, `MeasureManager.cs`);
- **wave-3 merged overrides** (73 files, copied from the verified candidate tree):
  - 66 owner-delivered overrides byte-identical to their task branches (tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33; minus 5 refined below);
  - 2 helper-only clean overrides unintegrated in owner branches: `RageReaction.cs` (agent-42/help-tam20),
    `WRMY/Opening/OpeningIntro.cs` (agent-55/help-tam22);
  - 5 verified replacements of owner-delivered bytes (all compile 0 errors / 0 markers in the merged tree):
    - `M1Massage.cs`: **owner tam22 override quarantined** (dropped baseline .ctor -> runtime NRE); candidate restores ctor;
    - `WRMY/Lobby/OpeningStageScript.cs`: agent-50/help-tam17 OSS fix candidate (fixes 5 IL mismatches);
    - `LockerMiniGame/LockerLobbyReturn.cs`: agent-46/help-tam23 round3 + agent-54 annotation (fixes 4 saved-local defects);
    - `LockerMiniGame/ArinStandingLook.cs`: agent-46/help-tam23 round3 refinement;
    - `BraPeekSlider.cs`: agent-46/help-tam23 round3 (HYPOTHESIS annotations).
- `deletions.json`: 6 superseded TMP stub shader/.meta paths (unchanged from tam12/tam07).

## Apply

```sh
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
```

Note: `.github/workflows/taming-ios.yml` is intentionally NOT bundled here. The MDRG branch
`tam12/candidate @ 92e9bda107` already carries the Unity workflow fix (overlay_revision 4);
do not overwrite it. Bump its `overlay_revision` input/default from 4 to 5 when dispatching
`taming-ios.yml` so the Unity Library cache key is invalidated.

## Verification

Host Roslyn on 388-source post-tam13 baseline with tam13 calibrated `compile_real.py`:
12,849e/111f/23,496mk -> **6,349e / 38 files_with_errors / 350 zero-error / 344 zero-error+0-marker / 12,092mk / 0 hard**.
Delta **-6,500e / -11,404mk**, exact conservation, 0 regressions. No Unity/device build claimed.
Evidence: `taming/wave3/evidence/` (README, manifest.json, verification.json, blockers.json, pushlist.json).
