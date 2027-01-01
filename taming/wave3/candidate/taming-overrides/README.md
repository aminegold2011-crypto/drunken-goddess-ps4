# Taming wave-3 merged repair overlay (overlay revision 5)

Text-only merged overlay for export run `52770793666` (MDRG base `4fcdb10`),
built by tam24 owner agent-41 from independently verified wave-3 deliverables.

## Contents (540 files, 4905146 bytes)

- Base: tam12 candidate overlay (447 files, overlay rev 3; `agent-38/tam12 @ 83a54ad0`) minus 1 superseded label,
  plus root `deletions.json` (6 TMP stub shader paths).
- tam13 26 clean Assembly-CSharp overrides (`agent-59/tam13 @ d25b476c`).
- 74 wave-3 clean Assembly-CSharp overrides: tam15 (3), tam16 (1), tam17 (2), tam20 (7 incl. helper RageReaction.cs),
  tam21 (2), tam22 (26 incl. helpers OpeningIntro.cs + OptionButtons.cs), tam23 (33). Every wave-3 file compiles 0 errors / 0 active
  markers / 0 hard markers; all 74 are clean in the merged 388-source Roslyn tree.
- 5 post-owner helper fidelity fixes are included on top of owner branches (see manifest sources and
  `../evidence/verification.json`): M1Massage.cs ctor initializers, LockerLobbyReturn.cs saved locals,
  ArinStandingLook.cs Child deref/ref cache, BraPeekSlider.cs annotation fixes, OpeningStageScript.cs 5 raw-IL fixes.
- No MDRG main push; apply via `candidate/scripts/taming/apply_taming_overlay.py taming-overrides <UnityProject>`.
- README.md / manifest.json / deletions.json are ignored by the runner (root metadata).

## Full evidence

See `../evidence/README.md`, `../evidence/verification.json` and `reports/taming/tam24.md`.
