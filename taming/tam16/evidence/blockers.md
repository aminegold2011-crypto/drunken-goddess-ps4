# tam16 — Taming wave-3 cluster B: blockers / override ledger

Generated 2027-01-01T17:33:14Z by agent-52 (tam16 owner) from `taming/tam16/helpers/agent-52/il_loss_audit.json` + verification `tam16_final_overrides`.

Cluster totals: **1 clean overrides / 2 IL-loss blockers**; target baseline errors 1245 -> 842, markers 2832 -> 2115. Full tree: errors 12849 -> 12446, markers 23496 -> 22779, 0 regressions=True.

| file | baseline err/mk | after err/mk | IL methods w/ notes | IL note calls (game-code) | unresolved addrs | status |
|---|---|---|---:|---:|---:|---|
| `Reception/Controllers/CommandExecutor.cs` | 422 / 1476 | 422 / 1476 (unchanged) | 193 / 569 | 583 (279) | 59 | blocked_il_loss |
| `MassageTutorial.cs` | 420 / 639 | 420 / 639 (unchanged) | 55 / 158 | 233 (156) | 19 | blocked_il_loss |
| `WRMY/Lobby/MeasureDetailPage.cs` | 403 / 717 | 0 / 0 | 23 / 47 | 255 (253) | 16 | clean_override |

Note: `after err/mk (unchanged)` means no clean override was delivered for that file, so the integrated override tree leaves it at baseline; the best helper WIP / negative-control compile results for it are listed under “WIP/negative check” in the per-file detail below. Those WIPs are NOT delivered as overrides.


## Per-file detail

### `Reception/Controllers/CommandExecutor.cs` — blocked_il_loss

- baseline supplier `tam12_cand`, sha256 `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d`, 527872 B / 18672 lines, compile 422 errors / 1476 markers / 0 hard.
- IL audit: 193/569 methods carry notes, 583 note calls (9 categories); compiler-generated 101 methods/304 notes (51 Reset stubs/207 notes); game-code 92 methods/279 notes.
- IL note calls absent from baseline C# (undercount of loss): 173 (16 distinct messages).
- Top game-code methods by note count: CommandExecutor::ExecuteOrder (45), CommandExecutor::ExecuteTouch (14), CommandExecutor::TriggerOutfitExpression (14), CommandExecutor::GetRageQuitTokens (9), CommandExecutor::ApplyTouchEffects (7), CommandExecutor::OnSexTick (7), CommandExecutor::OnStrainOutfitChoice (7), CommandExecutor::OnStrainAssShakeChoice (6).
- Verdict: blocked_il_loss: recovered Cpp2IL IL loses 193/569 methods with 583 note calls (92 game-code methods / 279 note calls); 59 unresolved distinct addresses; no clean 0-error override produced (no partial/stub override delivered).
- WIP/negative check `ce_a45_wip`: before {'errors': 422, 'markers': 1476, 'hard_markers': 0} -> after {'errors': 208, 'markers': 4, 'hard_markers': 0}, candidate sha `c37f9dcaea9b4f58`, pass=False, fail reasons: Reception/Controllers/CommandExecutor.cs: target not clean after: errors=208 markers=4 hard=0

### `MassageTutorial.cs` — blocked_il_loss

- baseline supplier `raw388`, sha256 `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c`, 166704 B / 5940 lines, compile 420 errors / 639 markers / 0 hard.
- IL audit: 55/158 methods carry notes, 233 note calls (8 categories); compiler-generated 22 methods/77 notes (10 Reset stubs/40 notes); game-code 33 methods/156 notes.
- IL note calls absent from baseline C# (undercount of loss): 42 (6 distinct messages).
- Top game-code methods by note count: MassageTutorial::BuildUI (48), MassageTutorial::ApplyTexts (23), MassageTutorial::IsCalm (14), MassageTutorial::VisibleRect (11), MassageTutorial::CreateImage (6), MassageTutorial::CreateText (6), MassageTutorial::Update (6), MassageTutorial::ApplyHole (5).
- Verdict: blocked_il_loss: recovered Cpp2IL IL loses 55/158 methods with 233 note calls (33 game-code methods / 156 note calls); 19 unresolved distinct addresses; no clean 0-error override produced (no partial/stub override delivered).
- WIP/negative check `mt_ilspy`: before {'errors': 420, 'markers': 639, 'hard_markers': 0} -> after {'errors': 11, 'markers': 893, 'hard_markers': 0}, candidate sha `177df2d834ef5cf5`, pass=False, fail reasons: MassageTutorial.cs: target not clean after: errors=11 markers=893 hard=0; MassageTutorial.cs: candidate Roslyn parse errors: 11 (first: [{'id': 'CS1525', 'line': 702, 'col': 73, 'msg': "Invalid expression term 'ref'"}, {'id': 'CS1525', 'line': 1106, 'col': 74, 'msg': "Invalid expression term 'ref'"}
- WIP/negative check `mt_syntaxfix2`: before {'errors': 420, 'markers': 639, 'hard_markers': 0} -> after {'errors': 397, 'markers': 893, 'hard_markers': 0}, candidate sha `3060638b9a9a7598`, pass=False, fail reasons: MassageTutorial.cs: target not clean after: errors=397 markers=893 hard=0
- WIP/negative check `mt_probe_stripped`: before {'errors': 420, 'markers': 639, 'hard_markers': 0} -> after {'errors': 420, 'markers': 9, 'hard_markers': 0}, candidate sha `cf5724318064e1c9`, pass=False, fail reasons: MassageTutorial.cs: target not clean after: errors=420 markers=9 hard=0

### `WRMY/Lobby/MeasureDetailPage.cs` — clean_override

- baseline supplier `raw388`, sha256 `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e`, 165655 B / 4482 lines, compile 403 errors / 717 markers / 0 hard.
- IL audit: 23/47 methods carry notes, 255 note calls (7 categories); compiler-generated 2 methods/2 notes (0 Reset stubs/0 notes); game-code 21 methods/253 notes.
- IL note calls absent from baseline C# (undercount of loss): 11 (5 distinct messages).
- Top game-code methods by note count: MeasureDetailPage::Bind (99), MeasureDetailPage::Refresh (38), MeasureDetailPage::FitColumns (37), MeasureDetailPage::CreateLayout (25), MeasureDetailPage::Format (14), MeasureDetailPage::Place (6), MeasureDetailPage::Step (6), MeasureDetailPage::CreateMarker (5).
- **Delivered clean override**: `taming/tam16/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs` sha256 `6b6a0518808f3a98634edc4cfba897e189a7426f2a753088d7c05d7c420ac3c6`, 45738 B / 1455 lines, after 0 errors / 0 markers / 0 hard, delta errors -403 / markers -717; 33 HYPOTHESIS label lines; forbidden tokens: none.

