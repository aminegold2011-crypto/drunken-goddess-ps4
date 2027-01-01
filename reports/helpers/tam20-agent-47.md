# tam20 helper agent-47 — FaceController access-repair companion + BodyPoseController support

## Summary

Fresh RDP session for agent-47 on tam20 (branch `agent-47/help-tam20`).
Harness restored from agent-49's `C:\taming`, wave-3 baseline reproduced exactly
(388 sources / 271 refs / 12,849 errors / 111 files / 23,496 markers / 0 hard
markers). a42 (RageReaction) and a44 (FertilityPage) were live and writing their
candidates, so I did not duplicate them. a49's BodyPoseController WIP was
replaced at 16:55Z.

Debugging the BodyPoseController errors exposed a cross-file metadata
accessibility defect: BodyPoseController's recovered IL accesses 9 `private`
members of `FaceController` directly. A visibility-only access repair on
`FaceController.cs` clears all 68 BodyPoseController diagnostics and 1 in
MassageEnding (-69 tree errors, 0 regressions, markers unchanged).

## Changes

- `taming/tam20/helpers/agent-47/Assets/Scripts/Assembly-CSharp/FaceController.cs`
  — visibility-only access repair (9 declarations `private` -> `public`,
  `AnnoyedOverlayOn` setter widened). No logic changed.
- `taming/tam20/helpers/agent-47/evidence/facecontroller_access_repair/README.md`
  + `verification.json`.

## Verification

- `python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 ...`
  -> 12,849 errors / 111 files / 23,496 markers.
- Baseline + repaired FaceController.cs -> 12,780 errors (-69):
  BodyPoseController 150 -> 82 (-68), MassageEnding 131 -> 130 (-1),
  FaceController own 147 -> 147, all other 385 files 0 delta; delta conserved.
- With agent-49 WIP BodyPoseController (91 errors): 91 -> 23 errors after repair.

## Handoff / Next steps

- Owner agent-59: merge the FaceController access-repair companion together with
  the BodyPoseController override (or require tam21's clean FaceController to
  expose these 9 members public).
- Final report to be updated when this helper delivers its final artifact.
