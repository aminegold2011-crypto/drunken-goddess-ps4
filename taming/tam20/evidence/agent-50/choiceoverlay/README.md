# tam20 helper agent-50 - Round 3: WRMY/Lobby/ChoiceOverlay.cs

Clean full-file override for `WRMY/Lobby/ChoiceOverlay.cs` (cluster F wave-3 recompile),
reconstructed from the recovered `Assembly-CSharp.dll` IL.

- Baseline: sha256 `b1b791b7eedcd96987d8921529ff5107e5a3d4818cb0465d36bea3653adff210`, 54,217 B, 1,529 lines, **178 errors / 345 active markers**, 1 CS8500 warning.
- Override: sha256 `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0`, 10,972 B, 311 lines, **0 errors / 0 warnings / 0 active markers / 0 forbidden tokens**, 14 HYPOTHESIS lines.
- Full tree (388 sources, 271 refs): 12,849 -> 12,671 errors (-178); files with errors 111 -> 110; zero-error files 277 -> 278; normalized zero-error+0-marker files 271 -> 272; markers 23,496 -> 23,151 (-345).
- Conservation holds exactly; 0 regressions / 0 non-target changes across the other 387 files.

## Files in this directory

- `compile_before.json` - baseline full-tree compile (per-file errors/markers).
- `compile_after.json` - candidate full-tree compile with this override.
- `verification.json` - `ok: true` verification record (sha256, deltas, conservation, scan).
- `target_before_diagnostics.txt` - 179 baseline Roslyn diagnostic lines for ChoiceOverlay.cs.
- `target_after_diagnostics.txt` - 0 candidate diagnostics for ChoiceOverlay.cs.
- `compile_run.txt` - exact commands + outputs + toolchain.
- `blockers.json` / `il_loss_blockers.md` - IL-loss ledger (erased constants, unresolved native tokens, HYPOTHESIS sites, residual limitations).
- `manifest.json` - sha256/sizes/counts/inventory.

## Reproduce

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log out\baseline_local.log --json out\baseline_local.json
# copy C:\taming\baseline_wave3 to a candidate tree, replace only WRMY\Lobby\ChoiceOverlay.cs
python C:\taming\tools\compile_real.py --src <candidate_tree> --log out\choiceoverlay.log --json out\choiceoverlay.json
python taming\tam20\evidence\agent-50\tools\verify_choiceoverlay.py --before-json out\baseline_local.json --after-json out\choiceoverlay.json --before-src C:\taming\baseline_wave3 --target WRMY/Lobby/ChoiceOverlay.cs --override <override.cs> --out out\verification.json
```

Helper drop (canonical for owner integration) lives at
`taming/tam20/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChoiceOverlay.cs`.
