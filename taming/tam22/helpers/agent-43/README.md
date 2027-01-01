# tam22 helper drop - agent-43

Clean 0-error / 0-active-marker full-file override reconstructed from the recovered
`Assembly-CSharp.dll` IL (3,726,848 B, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; Cpp2IL-lifted IL +
ILSpy 11.3.0.10298 decompilation) plus the raw stripped source signatures/tooltips:

- Round 3: `Assets/Scripts/Assembly-CSharp/MRouteMassage.cs` - **84 -> 0 errors**,
  **195 -> 0 active markers**, 18,128 bytes, 466 lines, sha256
  `940c8114916a50b370c48607f674a8860073e5bfd83b905779452b9021d5f073`.

Identical copies are committed at:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs` (canonical override path)
- `taming/tam22/helpers/agent-43/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs` (helper drop)

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 refs):
- errors 12,849 -> 12,765 (-84), files_with_errors 111 -> 110,
  files_zero_error 277 -> 278, zero-error+zero-marker 271 -> 272,
  active markers 23,496 -> 23,301 (-195), hard markers 0 -> 0,
  **0 regressions in any other file** (21/21 conservation checks pass).
- Per-code delta matches the baseline `MRouteMassage.cs` error histogram exactly:
  CS0030 41, CS0019 17, CS1061 13, CS0266 5, CS0122 3, CS0104 2, CS0117 2, CS0165 1 = 84.
- Only `MRouteMassage.cs` differs between the baseline and after trees (387 other files
  byte-identical); after-tree JSON tally identical across two independent compiles
  (csc error-line order varies between runs; error-line multiset identical).

Evidence (canonical `taming/tam22/evidence/agent-43/MRouteMassage/`, mirrored under
`taming/tam22/helpers/agent-43/evidence/MRouteMassage/`): `compile_before.json`,
`compile_after.json`, `verification.json`, `manifest.json`, `compile_run.txt`,
`baseline_MRouteMassage_errors.txt` (all 84 baseline error lines), and
`build_evidence.py` (reproducible evidence builder).

All HYPOTHESIS-labelled loss sites are listed in `manifest.json` and marked inline in the
source: `.ctor` Vector2/Color32 defaults (packed LE RGBA constants restored in field
declaration order), `Mathf.Lerp(field.x, field.y, t)` restorations, `needleSpeedVariance`
passed as the 4th `MTimingBar.Run` arg, `MTimingBar.Create(barSize, barOffset, barColor)`,
`onActionStarted?.Invoke(index, duration)` in the PlaySequence action callback, lost
`State.limit` store + boxed log args in `ApplyAction`, lost `duration`/`onLevelUp` args in
`AddMGauge`, and Cpp2IL null-check artifacts removed from `ResolveOn`. PlaySequence and
RebelRoutine are written as ordinary C# iterators/closures so the compiler emits its own
nested state-machine/display types; no other file references the lifted compiler-generated
nested types.
