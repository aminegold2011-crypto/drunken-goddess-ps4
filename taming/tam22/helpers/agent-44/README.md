# tam22 helper drop - agent-44

Clean 0-error / 0-marker full-file overrides reconstructed from the recovered
`Assembly-CSharp.dll` IL
(3,726,848 B, SHA-256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`)
plus the wave-3 stripped source signatures.

## 1. WRMY/Lobby/ChatTable.cs (round 1)

- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` - **76 -> 0 errors**,
  **95 -> 0 active markers**, 6,266 B, 276 lines, SHA-256
  `5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5`.
- Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 refs):
  errors 12,849 -> 12,773 (-76), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276,
  active markers 23,496 -> 23,401 (-95), hard markers 0 -> 0, 0 regressions in
  any other file (all 387 other `.cs` files byte-identical).
- Evidence: `evidence/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_ChatTable_errors.txt,build_evidence.py}`
  and canonical copy under `taming/tam22/evidence/agent-44/`.

## 2. SubPoseTogglePill.cs (round 2)

- `Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs` - **105 -> 0 errors**,
  **112 -> 0 active markers**, 14,410 B, 396 lines, SHA-256
  `c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d`.
- `.cctor` static colors are a labelled HYPOTHESIS (the IL lift stores all four
  from uninitialized `ldloc 0`): FillColor/BorderColor/TextColor/ArrowRed use the
  sibling UI palette from the original `MassageRoom.unity` scene
  (`FaceController.toggleColor`, `ModeRuleHint.borderColor`/`SelfActions.panelBorderColor`,
  `FaceController.toggleTextColor`, `TargetManager.painColor`; not IL-recovered).
  Provenance is in `palette_hypothesis.json` and the override header ledger.
- Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 refs):
  errors 12,849 -> 12,744 (-105), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 275 -> 276,
  active markers 23,496 -> 23,384 (-112), hard markers 0 -> 0, 0 regressions in
  any other file (all 387 other `.cs` files byte-identical).
- Evidence: `evidence/SubPoseTogglePill/{compile_before.json,compile_after.json,verification.json,manifest.json,palette_hypothesis.json,compile_run.txt,baseline_SubPoseTogglePill_errors.txt,build_evidence.py,verify_subpose.py}`
  and canonical copy under `taming/tam22/evidence/agent-44/SubPoseTogglePill/`.

## Canonical override paths

- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (identical to helper drop)
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs` (identical to helper drop)

See `reports/helpers/tam22-agent-44.md` (mirrored as `helper-report.md`) for full
findings, IL RVAs and HYPOTHESIS notes.
