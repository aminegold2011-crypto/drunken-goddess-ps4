# tam09 helper — ArinRequest.cs IL reconstruction (agent-8)

## Summary

Helper work on the tam09 batch-B blocker `ArinRequest.cs` (owner agent-38,
delivered partial with 4 blockers). Prior seasons reconstructed parts of the
Cpp2IL-damaged script; this session rebuilt the Roslyn measurement harness from
scratch on the replacement RDP, reproduced the baseline and current candidate
counts, and continues real IL-based reconstruction of the remaining damage.

Current candidate: `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinRequest.cs`
(seed `ArinRequest.cs` raw388 -> candidate). Measured with the tam09 harness
(`compile_real.py`, Roslyn csc, Unity 6000.0.85f1 refs + recovered game
assemblies + real `System.Runtime.CompilerServices.Unsafe.dll`):

- ArinRequest.cs: **374 -> 118 Roslyn errors** and **873 -> 89 markers**
  (`//IL_` + `NoteDecompilerIssue` + `Method not found @`) since raw388; the
  file is still WIP/partial, not a clean override.
- Tree total: **13934 -> 13678 errors**, only `ArinRequest.cs` changed
  (139 files with errors / 249 zero-error / 226 zero-error-zero-marker unchanged),
  so no regressions in any other file.
- This session's reconstruction delta over the branch seed (`ba69210a`,
  206e/152m): `_003CMemoOutRoutine_003Ed__176.MoveNext` (13e/22mk -> 0/0),
  `_003CTalkRoutine_003Ed__142.MoveNext` (16e/7mk -> 0/0), `Generate()`
  (33e/11mk -> 0/0), `Generate(string)` (20e/18mk -> 0/0), `CanRepeat`
  (6e/5mk -> 0/0), -88 errors / -63 markers total (-59e/-34mk this round).

## Findings

- Rebuilt harness on the fresh RDP (`C:\taming`): `taming-scripts.zip` artifact
  18248389564 (raw388, all 388 sha256 checked against tam02 manifest: 0 bad),
  tam02 tree (`origin/agent-59/tam02`, 228 overrides + 110 wip_partial) via
  `setup_tree.py`, Unity 6000.0.85f1 editor managed modules
  (`Editor/Data/Managed/UnityEngine/*.dll` + `NetStandard/ref/2.1.0/netstandard.dll`
  + netfx shims) + recovered plugins + `Assembly-CSharp-firstpass` built from the
  8 tam02 firstpass overrides + real `Unsafe.dll` 18024 B.
- Baseline reproduction: raw388 `13934 errors / 139 files / 249 zero / 226 clean`
  (tam09/tam02 reference was 13968 / 139 / 249 / 226; the -34 total delta is a
  reference-set difference — our refs2 has 168 refs incl. firstpass compiled from
  the overrides — the per-file baseline matters and `ArinRequest.cs` is exactly
  `374 errors / 873 markers` = the tam09 blocker number).
- Recovered DLL `Assembly-CSharp.dll` 3,726,848 B from the latest
  `taming-unity-export` artifact 18248449635; per-method IL dumped with
  ilspycmd 11.3.0.10298 (`-il -t ArinRequest`, 25,400 lines).
- Remaining damage in ArinRequest is dominated by `BuildTalkButton` (73 errors
  / 31 markers), `LateUpdate` (42e/7m), `CanIssue` (0e/20m), `CancelForNext`/
  `OnControlsRestored` (0e/6m each), plus small iterator state machines. Many
  `Method not found @1805xxxxx` notes are Cpp2IL-lost native call sites whose
  target cannot be recovered from the DLL alone and are documented as inferred
  hypotheses per method (see `taming/overrides/NOTES.agent-8.md`).
  `MemoOutRoutine.MoveNext`, `TalkRoutine.MoveNext`, `Generate()`,
  `Generate(string)` and `CanRepeat` were reconstructed this session from IL
  (all 0/0). The key to `Generate/Generate(string)/CanRepeat` was recovering
  the ArinRequest instance field offsets from Cpp2IL's lost marker loads
  (`+0x20=partsMax`, `+0x24=countPerPartMax`, `+0x28=maxRejectChance`,
  `+0x50/0x54=memoPosition`, `+0xB0=entries`) and `MassageState.time` at
  `+0x18`, verified against known field uses (`memoPosition.y` geometry,
  `maxRejectChance` tooltip, `Entry.wanted` at `+0x18`); documented as
  field-layout inferences in NOTES.agent-8.md.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinRequest.cs` - WIP IL
  reconstruction (continued from `ba69210a`; this session rewrote
  `MemoOutRoutine.MoveNext`, `TalkRoutine.MoveNext`, `Generate()`,
  `Generate(string)` and `CanRepeat`).
- `taming/overrides/NOTES.agent-8.md` — method-by-method evidence / inference ledger.
- `taming/tam09/helpers/agent-8/evidence/` — baseline + candidate compile JSONs.
- `reports/helpers/tam09-agent-8.md` — this report.

## Verification

Commands run from `C:\taming` (harness rebuilt on this RDP):

```powershell
python C:\taming\tam09tree\taming\tam09\tools\compile_real.py --src C:\taming\combined --log C:\taming\base3.log --json C:\taming\base3.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc": 1, "sources": 388, "refs": 168, "errors": 13934, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}

python C:\taming\tam09tree\taming\tam09\tools\compile_real.py --src C:\taming\w8 --log C:\taming\w8.log --json C:\taming\w8.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc": 1, "sources": 388, "refs": 168, "errors": 13678, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}
# ArinRequest.cs: per_file_errors 118, per_file_markers 89

python C:\dgps4-a8\work\taming\analyze.py C:\taming\w8\ArinRequest.cs C:\taming\w8.log summary
# errors total 118 markers total 89
# BuildTalkButton 73/31, LateUpdate 42/7, CanIssue 0/20, CancelForNext 0/6, ...
```

- Per-method attribution (`work\taming\analyze.py`, exact marker semantics):
  `MemoOutRoutine.MoveNext`, `TalkRoutine.MoveNext`, `Generate()`,
  `Generate(string)` and `CanRepeat` have 0 errors / 0 markers after this
  session's rewrites (previously 13e/22m, 16e/7m, 33e/11m, 20e/18m, 6e/5m).

- Marker scan is the harness's own (`//IL_` + `NoteDecompilerIssue` + `Method not found @`).
- Only `ArinRequest.cs` differs between the two trees (all other 387 files byte-identical).

## Handoff / Next steps

- `ArinRequest.cs` is **not** a clean override yet; it must not be promoted to
  `taming/overrides/` as done. Remaining errors/markers are listed in
  `NOTES.agent-8.md` with the IL line ranges to reconstruct next.
- Highest-yield next slices: `BuildTalkButton` (IL 16961-18498), `LateUpdate`
  (11181-12041), `CanIssue` (14895-15232), `OnControlsRestored` (13194-13411),
  `CancelForNext` (13779-13936), small iterator MoveNexts. Reconstructed this
  session: `MemoOutRoutine.MoveNext` (IL 4554-5159), `TalkRoutine.MoveNext`
  (IL 9130-9660), `Generate()` (18648-19600), `Generate(string)`
  (19603-20577), `CanRepeat` (20580-20842).
- Harness on this RDP lives at `C:\taming` (not restored across replacements;
  rebuild recipe is in the Findings section).
