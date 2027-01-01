# tam13 - Taming wave-2 Assembly-CSharp top remaining clusters (owner agent-59)

Working notes and deterministic tooling for `tam13` (Taming Massage Parlor iOS Unity
recompile wave-2). Everything here is host-side Roslyn compile verification against the
real Unity 6000.0.85f1 reference assemblies and the recovered `Assembly-CSharp.dll`
(`sha256 2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`, 3,724,800 B).

## Calibrated baseline (2027-01-01, agent-59 RDP)

Harness rebuilt from scratch on a fresh RDP (from peer copies, contents verified by hash):
- `C:\taming\raw388\` = 388 recovered `Assembly-CSharp` sources (extracted from the
  `taming-scripts` artifact; verified against `agent-59/tam02` `manifest.json`
  `sha256_raw` for 384/388 files, the 4 exceptions being the tam02-repaired
  `FadeInOut.cs`, `WRMY/Lobby/MeasureDatabasePage.cs`, `WRMY/Lobby/MeasureDetailPage.cs`,
  `WRMY/Lobby/XwitterPage.cs`).
- `C:\taming\combined\` = raw388 + `agent-59/tam02` `taming/overrides/` (228) +
  `taming/tam02/wip_partial/` (110).
- `C:\taming\merged\` = combined + `agent-38/tam09` (2) + `agent-9/tam10` (12) +
  `agent-18/tam11` (10) overrides (24 files, disjoint from tam02 overrides).
- `C:\taming\unityrefs\refs2` = 166 Unity 6000.0.85f1 reference DLLs +
  `C:\taming\System.Runtime.CompilerServices.Unsafe.dll` (19,336 B, real assembly) = 167 refs.
- Roslyn: `dotnet C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll`
  via `taming/tam13/tools/compile_real.py` (same harness as tam09/tam10/tam11).

Calibration (must match tam09/tam10/tam11 exactly for a valid comparison):

| Tree | Errors | Files w/ errors | Zero-error | Zero-error + 0 marker | Markers |
|---|---:|---:|---:|---:|---:|
| `combined` (tam02 baseline) | 13,968 | 139 | 249 | 226 | 27,540 |
| `merged` (+tam09+tam10+tam11) | 12,245 | 118 | 270 | 249 | 24,381 |

Both reproduce the tam10/tam11/tam09 numbers exactly (13968 baseline; tam10 13127;
tam11 13762; tam09 13292). Ranking of the 118 remaining failing files is in
`taming/tam13/evidence/ranking.json`.

## Markers and acceptance

A file counts as clean when a full-tree compile reports **0 Roslyn errors** for it and
the marker scan (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) finds **0**
occurrences. Comments explaining an inference are fine; `HYPOTHESIS` must be labelled
where logic/constants were inferred from damaged IL. No placeholders, no fake passes.

## Reproduce

```powershell
# full-tree compile (use csc 9.0.321 to match the calibrated counts)
python taming/tam13/tools/compile_real.py --src C:\taming\merged --log C:\taming\logs\merged.log ^
  --json C:\taming\logs\merged.json --csc "C:\Program Files\dotnet\sdk\9.0.321\Roslyn\bincore\csc.dll"
# per-method damage map for a candidate file
python taming/tam13/tools/method_map.py C:\taming\merged\ArinRequest.cs
# IL dump of the recovered assembly (all 388 classes) and per-class split
C:\taming\dotnettools\ilspycmd.exe -il C:\taming\il\Assembly-CSharp.dll > C:\taming\il\Assembly-CSharp.full.il.txt
python taming/tam13/tools/split_il.py   # -> C:\taming\il\classes\<Class>.il.txt
```

## Slices

| File | Before err/markers | Owner | Status |
|---|---:|---|---|
| `DemoShowcase.cs` | 575 / 679 | helper agent-18 | in progress |
| `ArinRequest.cs` | 374 / 873 | helper agent-27 | in progress |
| `ActionListPanel.cs` | 329 / 534 | helper agent-27 | in progress |
| `MassageTutorial.cs` | 329 / 639 | helper agent-28 | in progress |
| `Reception/Controllers/ExpressionResolver.cs` | 288 / 543 | owner agent-59 | in progress |
| `FacePartTransitions.cs` | 423 / 446 | helper agent-9 | in progress |
| next top files | ... | helpers | see ranking.json |

Do NOT touch tam12's 4 marker files: `ActionEntryButton.cs`, `ArinNextPanel.cs`,
`Reception/Controllers/CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`.
