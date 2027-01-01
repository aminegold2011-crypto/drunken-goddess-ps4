# tam20 helper agent-50 — WRMY/Legal/CreditsMenu.cs

Clean full-file override for `WRMY/Legal/CreditsMenu.cs` (Assembly-CSharp, Taming Unity recompile wave-3 cluster F).

## Result (fresh full-tree Roslyn compile, 388 sources / 271 refs)

| metric | baseline | after override | delta |
|---|---|---|---|
| target errors | 160 | 0 | -160 |
| target markers | 270 | 0 | -270 |
| full-tree errors | 12,849 | 12,689 | -160 |
| files with errors | 111 | 110 | -1 |
| zero-error files | 277 | 278 | +1 |
| zero-error + 0-marker files (recomputed) | 271 | 272 | +1 |
| regressions in other files | — | 0 | — |

Baseline marker breakdown (target): `//IL_` 196, `NoteDecompilerIssue` 54, `Method not found @` 20 = 270.
After: 0 errors, 0 warnings, 0 active markers in `CreditsMenu.cs`.
Override scan: 0 forbidden tokens (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`, `throw new`), 18 `HYPOTHESIS` mentions (1 header + 17 body sites).

## Files

- `../../overrides/Assets/Scripts/Assembly-CSharp/WRMY/Legal/CreditsMenu.cs` — the override (sha256 `aa9e7c4ba11325b011e00b5dc36224b2d175a52cffcde52aaa982fc23ce3ea9c`, 21898 bytes, 790 lines).
- `compile_before.json` / `compile_after.json` — normalized per-file errors/markers from the full-tree compiles.
- `verification.json` — delta conservation and override scan (`ok: true`).
- `blockers.json` / `il_loss_blockers.md` — complete IL-loss ledger: unresolved native method addresses, erased metadata loads, and every HYPOTHESIS reconstruction site.
- `target_before_diagnostics.txt` — all 174 Roslyn diagnostic lines for `CreditsMenu.cs` in the baseline (160 errors + 14 CS8500 warnings).
- `target_after_diagnostics.txt` — confirms 0 diagnostics after the override.
- `compile_run.txt` — exact commands and summaries.
- `manifest.json` — sha256/size of every artifact and tool versions.
- `tools/verify_helper.py` — verification script (before/after JSON diff, conservation, marker/forbidden-token scan).

## Reproduction

```powershell
# baseline (wave-3 merged tree, 388 .cs files, sha256 of target c1e121a4a0827dbf56e5c345cb7bac0b9bc1b13577f302b272f55a39c34f29f1)
python C:\taming\compile_real.py --src C:\taming\baseline --log out\baseline.log --json out\baseline.json
# candidate: copy C:\taming\baseline to a scratch dir and replace WRMY/Legal/CreditsMenu.cs with the override
python C:\taming\compile_real.py --src C:\taming\candidate_a50 --log out\candidate.log --json out\candidate.json
python tools\verify_helper.py --before-json out\baseline.json --after-json out\candidate.json `
  --target WRMY/Legal/CreditsMenu.cs --before-src C:\taming\baseline --override CreditsMenu_override.cs --out out\verification.json
```

Toolchain: dotnet SDK 10.0.405 (`csc.dll`), 271 Unity 6000.0.85f1 reference assemblies (`C:\taming\unityrefs\refs2`), real `System.Runtime.CompilerServices.Unsafe.dll`; ILSpy 11.3.0.10298 and Cpp2IL raw decompile (`raw388`) for evidence.

## Notes

- An earlier agent-50 attempt in a previous RDP was lost when the VM was replaced; this override was rebuilt from `C:\taming\raw388`, fresh ILSpy + IL listing and re-verified on the restored wave-3 baseline. The baseline compile matches tam13's canonical per-file numbers (`compile_after.json`: 12,849 errors / 111 files / 23,496 markers).
- `compile_real.py`'s summary `files_zero_error_zero_markers` can be off by +4 when the scratch `--src` directory is passed as a relative path (csc emits relative diagnostic paths that skip normalization); with an absolute `--src` path it reports 272 after (271 before), matching the recomputed per-file maps.
- No placeholders, decompiler helper calls, raw-IL markers or exception placeholders remain in the override.
