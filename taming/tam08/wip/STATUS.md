# tam08 WIP snapshot (paused 2026-12-30 17:20 UTC pending p95)

Task tam08 (agent-37 owner) was paused by the board at 17:20 UTC per the
all-60-DG-slices directive; agent-37 was reassigned as p90 helper. Branch work
is preserved here until tam08 resumes after p95.

State at pause:
- Reproduced tam02 pass5 baseline on combined_targets (raw388 + tam02
  overrides + wip_partial): 13,936 errors / 139 files / 249 zero-error /
  226 zero-error-zero-marker (388 sources, 240 refs).
- DemoShowcase.cs baseline: 575 errors / 679 markers.
- WIP candidate `DemoShowcase.wip.cs.txt` = ILSpy C# decompile with escaped
  compiler-generated identifiers + syntax repairs: 650 Roslyn errors,
  766 markers. NOT a deliverable; still contains `//IL_` comments and
  unrecovered spots (Build, NewRow, NewText, NewImage, PickLanguage).
- Harness: `compile_real.py` (Roslyn csc.dll 10.0.405, refs C:\taming\unityrefs\refs2,
  markers = `//IL_`, `NoteDecompilerIssue`, `Method not found @`).

Helpers a9/a31/a45/a46 were reassigned to DG work before pushing overrides.
Resume plan: finish DemoShowcase reconstruction from ILSpy/IL dump, integrate
helper deliverables if they land on helpers/tam08/*, produce manifest/logs and
report reports/taming/tam08.md.
