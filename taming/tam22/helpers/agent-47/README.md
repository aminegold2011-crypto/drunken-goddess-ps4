# tam22 helper drop — agent-47

Clean 0-error / 0-marker full-file override for `WRMY/Lobby/StandingFace.cs`, reconstructed
from the recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298
decompilation) plus the raw stripped source (field/method signatures and custom attributes):

- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` — **100 -> 0 errors**,
  **163 -> 0 active markers**, 9,012 bytes, 310 lines, sha256
  `1101bdfe8d2bfd6d8f8a55a9d4a499140d0e0e8fb6599e5f08c57223716bfe9a`.

Identical copies are committed at:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` (canonical override path)
- `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` (helper drop)

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 references):
errors **12,849 -> 12,749 (-100)**, files_with_errors **111 -> 110**,
files_zero_error **277 -> 278**, zero-error+zero-marker **275 -> 276**,
active markers **23,496 -> 23,333 (-163)**, hard markers **0 -> 0**, **0 regressions in any
other file** (all 388 per-file error and marker maps diffed), and only
`WRMY/Lobby/StandingFace.cs` differs between the before/after trees. Per-code error delta
matches the baseline `StandingFace.cs` error histogram exactly (CS0030 54, CS0037 21,
CS0266 9, CS1061 6, CS0019 4, CS0122 4, CS0023 1, CS0104 1 = 100); 22/22 conservation
checks pass including zero parse-error diagnostics in both full-tree logs.

HYPOTHESIS-labelled spots are listed in the header notes of the override and in
`evidence/manifest.json`:
- `<Pop>d__25.MoveNext`: lift preserves guards, base captures, 0.4/0.6 phase split with
  Clamp01 bounds, yield-null timing and final restore, but lost the scale/position
  arithmetic (temporaries read uninitialized; popFrom/popPeak never loaded). Reconstructed
  as linear `popFrom -> popPeak -> 1` blends with bottom-anchored position shift
  `bottom = pivot.y * rect.height`.
- `<BlinkLoop>d__14.MoveNext`: lift lost the state-1/state-2 resume branches; all yields,
  strict `<` count choice and BeginBlink/EndBlink pairing are preserved and reproduced as a
  C# iterator.
- `BeginBlink`: unresolved enumerator calls reproduced as `foreach` over Transform children;
  lifted prefix/activeSelf/noBlink/Find/SetActive logic preserved.
- `Show`: pop trigger lifted as `GetType() == typeof(RectTransform)`; reproduced as
  `as RectTransform` with null check.

Evidence:
- canonical: `taming/tam22/evidence/agent-47/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_StandingFace_errors.txt,build_evidence.py}`
- mirrored here under `evidence/` (identical bytes)

Helper report: `reports/helpers/tam22-agent-47.md` (copy: `helper-report.md`).

For owner a57: copy `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` over the
merged tree's `WRMY/Lobby/StandingFace.cs`; no other files were touched. Only
`WRMY/Lobby/StandingFace.cs` was delivered in this helper slice; other cluster-H files
remain for other helpers/owner.
