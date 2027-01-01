# tam20 helper drop — agent-42

Full-file clean override for `RageReaction.cs` (cluster F wave-3 recompile), rebuilt from
`Assembly-CSharp.dll` raw388 IL + fresh ILSpy decompile.

- Override: `Assets/Scripts/Assembly-CSharp/RageReaction.cs` — same bytes as the canonical
  `taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs`
  (sha256 `83b9d677211b33c41cdd7a25bc384fafa4d392f2c535f4494309c99fbba98a19`, 26,195 bytes, 1,045 lines).
- Baseline: raw388 `RageReaction.cs` sha256 `752fd8e4753f2c432c88b6ee143a47e1ba49654a4c5c917859e8398b71522ee3`,
  159 errors / 13 warnings / 278 active markers.
- Override result: 0 errors, 0 warnings, 0 active markers, 0 forbidden tokens, 14 `HYPOTHESIS` sites.
- Full tree (388 sources / 271 refs): 12,849 -> 12,689 errors (-160 = -159 target + -1 collateral
  `PartCondition.cs`), 111 -> 110 files with errors, 277 -> 278 zero-error files,
  markers 23,496 -> 23,218 (-278), 0 regressions, 0 non-target changes except non-regression
  `PartCondition.cs` 118 -> 117.
- Evidence: `taming/tam20/evidence/agent-42/` (`verification.json` ok: true, `blockers.json`,
  `il_loss_blockers.md`, before/after diagnostics, `manifest.json`).
- Report: `reports/helpers/tam20-agent-42.md`.

Largest uncertainty: the whole `RageReaction.<Play>d__43.MoveNext` body is lost in the shipped IL
(`Invalid instruction: 63`, `0x1805A73E8`); `Play` is an explicitly HYPOTHESIS-labelled reconstruction.
