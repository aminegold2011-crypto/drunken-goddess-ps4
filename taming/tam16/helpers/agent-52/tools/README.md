# agent-52 tam16 tools

Python 3.12 + .NET SDK 10.0.405 (Roslyn `Microsoft.CodeAnalysis*.dll` referenced
from `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\`). Local harness
prerequisites (not committed): `C:\taming` tree restored from a peer RDP
(raw388, parse_fixtures, unityrefs/refs2, System.Runtime.CompilerServices.Unsafe.dll,
GameAssemblies/Assembly-CSharp.dll, ilspy11/ilspycmd, inputs layers),
`work/tam16/baseline_work/after_src`, `work/tam16/il/*.il.txt`,
`work/tam16/out/baseline_repro/compile_after.json`.

## Generating the IL dumps (ILSpy 11.3.0.10298)

```
cmd /c "C:\taming\ilspy11\ilspycmd.cmd -il -t MassageTutorial C:\taming\GameAssemblies\Assembly-CSharp.dll > work\tam16\il\MassageTutorial.il.txt"
cmd /c "C:\taming\ilspy11\ilspycmd.cmd -il -t WRMY.Lobby.MeasureDetailPage C:\taming\GameAssemblies\Assembly-CSharp.dll > work\tam16\il\MeasureDetailPage.il.txt"
cmd /c "C:\taming\ilspy11\ilspycmd.cmd -il -t Reception.Controllers.CommandExecutor C:\taming\GameAssemblies\Assembly-CSharp.dll > work\tam16\il\CommandExecutor.il.txt"
```

Dump hashes recorded in `../IL_LOSS_AUDIT.md` (CommandExecutor 2,064,316 B sha256
`5f782c9bc6242f04748d7850b905902130bbe29509918eb1c6cc9e9a4437b3ac`;
MassageTutorial 577,671 B `d03848e84a0b28c3dd10ba534438cce88d4a6e5aa9d6718163b7921ce3525563`;
MeasureDetailPage 413,509 B `5bafb2e590e94fc88aa343bcb3d291e1a4e3165aa7b322304b3206c1cd380240`).

## Scripts

- `parse_il.py <dump.il.txt> [--json]`: parse one ILSpy `-il` dump into
  per-method records (key from `// end of method`, IL instruction count,
  NoteDecompilerIssue calls with nearest-preceding ldstr message unescaped,
  normalized category, extracted native address) and summary stats.
- `audit_il_loss.py [--work C:\dgps4-a52\work\tam16]`: writes
  `out/il_loss_audit.json` (per-target hashes, marker counts, layer attribution,
  DLL IL audit, note multiset diff vs baseline C#, cross-file address union).
- `make_audit_md.py <work>`: renders `out/IL_LOSS_AUDIT.md` from
  `out/il_loss_audit.json`, `out/verify_selftest/verification.json` and
  `out/csaudit_baseline_*.json` (re-run csaudit audit on the 3 baseline files
  first to refresh those inputs).
- `verify_override.py --label <name> --override-root <dir> [--override-root ...] --expect <rel> ...`:
  independent candidate verifier (see `../README.md` for full semantics).
  Override root may be either the `Assets/Scripts/Assembly-CSharp` root itself
  or any directory containing it.
- `csaudit/`: .NET console tool; `csaudit audit <file.cs>` emits a syntax
  inventory JSON; `csaudit --compare <base.cs> <candidate.cs>` emits member
  diffs (types/methods/constructors/properties/fields), empty-like method list
  annotated with baseline status (`base_ilspy_error`, `base_has_comments`,
  `base_has_markers`, `base_empty`), suspicious token lines, preprocessor
  directives, HYPOTHESIS line numbers, throw/return statement counts.
  Build: `cd csaudit && dotnet build -c Release` (output
  `bin/Release/net10.0/csaudit.exe`; bin/obj not committed).
