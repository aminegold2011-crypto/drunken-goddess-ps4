# FaceController access repair companion (agent-47, tam20)

Problem found while reviewing the BodyPoseController.cs reconstruction (baseline
150 errors / 177 markers; agent-49 WIP 91 errors):

- Recovered `Assembly-CSharp` IL for `BodyPoseController` (and one site in
  `MassageEnding`) directly executes `ldfld` / `call` against `FaceController`
  members that the dumped metadata marks `private`:
  `faceSkeleton`, `pussyToggle`, `currentPose`, `currentIsSub2_2`,
  `currentIdleName`, `NeedsFace` (getter), `ResolveIdleName()`,
  `ResolveAnimation(int,bool)` and the `AnnoyedOverlayOn` setter.
- C# cannot compile those accesses (68 diagnostics inside BodyPoseController:
  67 x CS0122 + 1 x CS0272, plus 1 x CS0122 in MassageEnding.cs). The original
  binary had no such access violation, so this is a recovered-metadata
  accessibility loss (same class of repair as tam02's 527 CS0122 access
  repairs).

Fix: visibility-only widening of those 9 member declarations in
`FaceController.cs` (`private` -> `public`, setter `private set` -> `set`).
No logic, literal, signature (other than accessibility) or attribute changed.

## Evidence (fresh full-tree Roslyn, 388 sources / 271 refs, baseline 12849e/23496mk)

- `verification.json` — hashes, 9 exact line edits, normalized per-file deltas.
- Baseline: 12,849 errors / 111 files / 23,496 markers.
- Baseline + this FaceController file only: **12,780 errors (-69)**,
  111 files, 23,496 markers (unchanged).
  - `BodyPoseController.cs`: 150 -> 82 (-68; all CS0122/CS0272 on FaceController cleared)
  - `MassageEnding.cs`: 131 -> 130 (-1 CS0122)
  - `FaceController.cs` own errors: 147 -> 147 (unchanged)
  - No other file changed; delta sum == -69 (conserved); zero regressions.
- With agent-49's WIP BodyPoseController checkpoint (sha256 in verification.json):
  91 -> 23 errors (remaining: 21 CS0030, 1 CS1061, 1 CS0023; plus 50 `//IL_`
  comments, 45 `NoteDecompilerIssue`, 4 `Method not found @` and 31
  `throw new` placeholders still to reconstruct).

## Integration

- Merge together with any tam20 BodyPoseController override (or with tam21's
  clean FaceController.cs, which must itself expose these 9 members `public`).
- Applying this patch to the raw baseline FaceController leaves FaceController's
  own 147 errors (tam21 cluster) untouched; it is an access-repair companion,
  not a claim that FaceController is clean.
