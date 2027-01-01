# tam21 helper agent-55 — WRMY/Lobby/SensitivityPage.cs evidence

Deliverable override: `taming/tam21/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SensitivityPage.cs`
(sha256 `54dc97292c7ee8e22af1b421263554848507df0b38532f35309c47f2bf3265fd`, 18730 bytes).

## Files

- `compile_baseline.json` — `compile_real.py` result for the wave-3 clean baseline tree
  (`C:\taming\tam21\baseline`, 388 sources / 271 refs): 12,849 errors, 111 files with
  errors, 23,496 markers, 271 zero-error+zero-marker files; `WRMY/Lobby/SensitivityPage.cs`
  134 errors / 250 markers.
- `compile_candidate.json` — same harness on `C:\taming\tam21\cand` (baseline + only the
  SensitivityPage override): 12,715 errors, 110 files with errors, 23,246 markers,
  272 zero-error+zero-marker files; `WRMY/Lobby/SensitivityPage.cs` 0 errors / 0 markers.
- `verification.json` / `verification.txt` — per-file delta conservation and marker scans
  produced by `verify_agent55.py`.
- `verify_agent55.py` — comparison script (baseline vs candidate compile JSONs, tree diff,
  forbidden/hard marker scan). Re-run with:
  `python verify_agent55.py compile_baseline.json compile_candidate.json <baseline-tree> <candidate-tree> out.json out.txt`
  (note: `compile_baseline.json`/`compile_candidate.json` here are the raw harness outputs;
  keys may carry the tree folder prefix `baseline/` or `cand/`, which the script normalizes).
- `SensitivityPage.il.txt` — lifted Cpp2IL IL for the type (4,502 lines, 15 methods, RVAs
  0x18e99c..0x191990), the primary source of truth used for the reconstruction.
- `SensitivityPage.cs.sha256` — hash of the delivered override.

## Reproduction

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\tam21\baseline --log C:\taming\tam21\baseline.log --json C:\taming\tam21\baseline.json
python C:\taming\tools\compile_real.py --src C:\taming\tam21\cand --log C:\taming\tam21\cand.log --json C:\taming\tam21\cand.json
python C:\taming\tam21\verify_agent55.py C:\taming\tam21\baseline.json C:\taming\tam21\cand.json C:\taming\tam21\baseline C:\taming\tam21\cand C:\taming\tam21\evidence_agent55.json C:\taming\tam21\verify_agent55.txt
```

Observed output: `tam21 agent-55 verification: PASS`, delta `errors=-134 (expected -134)`,
`markers=-250 (expected -250)`, `changed_files=1 only_target_changed=True`,
`tree_diff=['WRMY/Lobby/SensitivityPage.cs']`, non-target deltas `errors=0 markers=0`,
forbidden markers 0, hard markers 0.

## HYPOTHESIS ledger (values lost from the lifted IL)

| Item | Lost source | Chosen value | Rationale |
|---|---|---|---|
| `BoxRect` | `.cctor` unmanaged static read `[181F45950]` | `Rect(632.5, 600, 460, 330)` | Aligns with Title/Lewdness column (x=`LineCX-230`, w=460); starts 19px under Tendency row bottom (581); ends 42px above panel bottom (972). |
| `Pink` | `.cctor` `[181F44CB0]` | `Color(0.93, 0.42, 0.58, 1)` | Pink accent for title/labels. |
| `Value` | `.cctor` `[181F44AA0]` | `Color(0.3, 0.22, 0.27, 1)` | Dark value ink. |
| `BoxInk` | `.cctor` uninitialized `Color` local | `Color(0.23, 0.17, 0.19, 1)` | Dark description ink. |
| `NewText` size/align/style | call sites pass uninitialized locals 100..103 | Title 36 Bold MiddleCenter; Label 24 Normal MiddleLeft; Value 24 Bold MiddleRight; Lewdness 36 Bold MiddleCenter; Tendency 24 Normal MiddleLeft; TendencyValue 24 Bold MiddleRight; Description 24 Normal UpperLeft | Trailing literal pairs at call sites are recovered w/h (460x52, 220x46, 120x46, 460x52, 238x46, 80x46); positions recovered from literals; Description initial size matches `FitDescription` reset (24). |
| Lewdness/Tendency/TendencyValue colors | no color load survives at call sites | Pink / Pink / Value | Follows the Title/Label/Value color pattern. |
| `Place` Vector2s | one uninitialized Vector2 local shared by all 5 setters | anchors `(0,1)`, pivot `(0,1)`, sizeDelta `(w,h)`, anchoredPosition `(x,-y)` | Layout constants are top-left coordinates measured downward inside the 1140x972 root (TitleY/LewdY/TraitY/RowY are rect centers). |
| `_root.anchoredPosition` | dropped static `Vector2.zero` load (IL_0df1-0e53) | `Vector2.zero` | Pivot/anchors are `(0.5,0.5)` (literal 0.5 at IL_02ad) and sizeDelta `(1140,972)`. |
| `DescKey` tier digits | `loc116.ToString()` with lost tier assignments (IL_063a-065b, IL_0660-0681, IL_0ac4) | 1 (<40), 2 (<60), 3 (>=60) | Three thresholds are recovered; natural 1-based suffixes (alternative 0/1/2). |
| `_values[i]` clamp assignments | lost stores after `Math.Floor(array[i]+0.0001f)` (IL_02a3-0311, IL_09d8-09f7) | `0` if <0, `100` if >100, else `(int)d`, then `n + "%"` | Mirrors the fully recovered `Pct` clamp. |
