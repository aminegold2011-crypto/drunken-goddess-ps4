# tam20 helper agent-42 — RageReaction.cs

Clean full-file override for `RageReaction.cs` (Assembly-CSharp, Taming Unity recompile wave-3 cluster F), reconstructed from the shipped `Assembly-CSharp.dll` IL (`C:\taming\raw388\RageReaction.cs` + fresh ILSpy 11.3.0.10298 decompile).

## Result (full-tree Roslyn compile, 388 sources / 271 refs)

| metric | baseline | after override | delta |
|---|---|---|---|
| target errors | 159 | 0 | -159 |
| target warnings | 13 (12 CS8500, 1 CS1718) | 0 | -13 |
| target active markers | 278 | 0 | -278 |
| full-tree errors | 12,849 | 12,689 | -160 |
| full-tree warnings | 935 | 922 | -13 |
| files with errors | 111 | 110 | -1 |
| zero-error files | 277 | 278 | +1 |
| zero-error + 0-marker files (normalized) | 271 | 272 | +1 |
| tree active markers | 23,496 | 23,218 | -278 |
| regressions in other files | — | 0 | — |

Baseline target marker breakdown: `//IL_` 153 + `NoteDecompilerIssue` 79 + `Method not found @` 46 = 278. After: 0 errors, 0 warnings, 0 active markers in `RageReaction.cs`.

Error delta conservation: 160 = 159 target + 1 collateral. The only non-target change is unmodified `PartCondition.cs` (raw388), which instantiates the compiler-generated nested iterator `RageReaction.<WaitLine>d__76` on line 242 (cols 24 and 72) and assigns its `<>4__this` at line 245 (col 17) — 3 CS0122 errors before. Replacing that compiler-generated type with a natural C# `yield` iterator turns both line-242 references into cascading CS0426 errors (2 errors after): **118 -> 117 errors (-1), markers unchanged (194)** — non-regression collateral, details in `collateral_partcondition.txt`. No file gained an error or marker. All other 386 files (outside target and PartCondition) are byte-identical to baseline and unchanged in the compile.

Override scan: 0 forbidden tokens (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`, `throw new`), 0 active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`), 14 `HYPOTHESIS` body sites (lines 204, 244, 269, 295, 313, 504, 556, 572, 578, 688, 735, 772, 800, 958). No `unsafe`, no `[IteratorStateMachine]`, natural C# `yield` iterators replace all 8 compiler-generated nested state classes. Outer API preserved: 43/43 methods, 38/38 fields (22 serialized + 16 private, attributes/defaults identical), 14 properties.

## Files

- `../../overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs` — canonical override (sha256 `83b9d677211b33c41cdd7a25bc384fafa4d392f2c535f4494309c99fbba98a19`, 26,195 bytes, 1,045 lines).
- `../../helpers/agent-42/Assets/Scripts/Assembly-CSharp/RageReaction.cs` — identical helper drop copy.
- `compile_before.json` / `compile_after.json` — full raw compile_real.py JSON (before: `files_zero_error_zero_markers` reported 272; after: reported 273).
- `verification.json` — `ok: true` record: sha256, normalized deltas, target+collateral conservation, regressions, non-target changes, override scan.
- `target_before_diagnostics.txt` — all 172 baseline Roslyn diagnostic lines for `RageReaction.cs` (159 errors + 13 warnings).
- `target_after_diagnostics.txt` — confirms 0 candidate diagnostics (0 errors, 0 warnings).
- `collateral_partcondition.txt` — exact before/after diagnostics for the non-target `PartCondition.cs` change.
- `blockers.json` — machine-readable IL-loss ledger: 12 MNF addresses (46 occurrences), 20 unmanaged-load messages (22 occurrences), 4 indirect calls, 2 invalid instructions, 5 `il2cpp_value_box` unknown targets, 14 HYPOTHESIS sites, Play state-machine note, residual limitations.
- `il_loss_blockers.md` — human-readable ledger: per-address notes, unmanaged/indirect list, HYPOTHESIS table, Play loss, Awake invalid instruction, iterator replacement, residual limitations.
- `compile_run.txt` — exact commands, outputs, toolchain and summary-count quirk note.
- `manifest.json` — sha256/sizes of every artifact and source, counts, toolchain, deliverables.
- `tools/verify_helper.py` — verification script (normalized maps, target+collateral conservation, regressions, marker/forbidden-token scan).

## Reproduction

```powershell
# baseline (wave-3 tree, 388 .cs, target sha256 752fd8e4753f2c432c88b6ee143a47e1ba49654a4c5c917859e8398b71522ee3)
cd C:\taming\baseline_wave3
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log out\baseline.log --json out\baseline.json
# candidate: copy baseline_wave3 to a scratch dir and replace only RageReaction.cs with the override
cd <scratch>\cand
python C:\taming\tools\compile_real.py --src <scratch>\cand --log out\candidate.log --json out\candidate.json
python taming\tam20\evidence\agent-42\tools\verify_helper.py `
  --before-json taming\tam20\evidence\agent-42\compile_before.json `
  --after-json taming\tam20\evidence\agent-42\compile_after.json `
  --target RageReaction.cs --before-src C:\taming\baseline_wave3 `
  --override taming\tam20\overrides\Assets\Scripts\Assembly-CSharp\RageReaction.cs `
  --out taming\tam20\evidence\agent-42\verification.json
```

Toolchain: dotnet SDK 10.0.405 (`csc.dll`), 271 Unity 6000.0.85f1 reference assemblies (`C:\taming\unityrefs\refs2`), real `System.Runtime.CompilerServices.Unsafe.dll`, ILSpy 11.3.0.10298, Cpp2IL raw decompile (`C:\taming\raw388`), Python 3.12.10.

## Notes

- A previous agent-42 session on a replaced RDP hit the provider limit before delivery; this override was rebuilt from the restored `C:\taming` tree (`raw388`, `ilspy_all`, `baseline_wave3`) and re-verified on the fresh baseline. Baseline compile matches the canonical tam20 numbers (12,849 errors / 111 files / 23,496 markers).
- `compile_real.py` summary `files_zero_error_zero_markers` reports 272 -> 273 because nested `per_file_markers` keys use forward slashes while `per_file_errors` keys use backslashes; the one nested file with 0 markers and 1 error (`WRMY/Lobby/LobbyEasterEggs.cs`) is miscounted as clean in both runs. Normalized per-file maps give 271 -> 272 (+1) for zero-error+0-marker files, which `verification.json` reports alongside the raw summary field.
- Largest uncertainty: `RageReaction.<Play>d__43.MoveNext` is entirely lost in the shipped IL (`Invalid instruction: 63`, `0x1805A73E8`, raw388 line 874); the natural `Play` iterator is an explicitly labelled HYPOTHESIS reconstruction (see `blockers.json` / `il_loss_blockers.md`). All other HYPOTHESIS sites are erased constants/expressions listed in the ledger.
- No method, field, property or attribute of the baseline outer class was dropped. No placeholders, decompiler helper calls, raw-IL markers or exception placeholders remain in the override.
