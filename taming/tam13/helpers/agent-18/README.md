# tam13 helper drop — agent-18

Clean 0-error / 0-marker full-file override for `DemoShowcase.cs`, reconstructed from the
recovered `Assembly-CSharp.dll` IL (3,726,848 B, sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`)
and the tam08 WIP skeleton, with the three damaged methods rebuilt:

- `Build()` — RVA 0x16084, 12,922 B (IL body intact as lifted pseudo-IL; object graph,
  component types, creation order, field bindings, colors and surviving constants recovered;
  stack-loss layout arguments labelled `HYPOTHESIS`).
- `PlayRoutine.MoveNext` — RVA 0x1b5a30, 118 B stub (body lost; 12 states / 11 yield sites
  recovered from the surviving state-range check; flow, page order and timings `HYPOTHESIS`).
- `ShowChapter.MoveNext` — RVA 0x1b5eb4, 106 B stub (body lost; 9 states / 8 yield sites;
  flow, durations and text keys `HYPOTHESIS`).

Deliverables:

- `Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` — **575 → 0 errors**, **679 → 0 markers**,
  53,265 bytes, 1,915 lines, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`.
  0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`, `unsafe`, `Cpp2IL`;
  8 `HYPOTHESIS` comment labels.

Identical copy is also placed at the canonical override path
`taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` in this branch.

Full-tree 388-source compile: errors 12245 → 11670 (-575), files_with_errors 118 → 117,
files_zero_error 270 → 271, files_zero_error_zero_markers 249 → 250, 0 regressions in any
other file. Tree byte diff vs `C:\taming\merged`: only `DemoShowcase.cs`.

Evidence: `evidence/compile_run.txt`, `evidence/manifest.json`, `evidence/il_evidence.txt`,
`evidence/baseline_merged.json`, `evidence/after_demoshowcase.json`. Helper report:
`reports/helpers/tam13-agent-18.md`.

Important caveats:

- `Build()` has no surviving call site in the recovered class IL; the reconstructed
  `PlayRoutine.MoveNext` state 0 calls `Build()` when `rootGroup == null` (labelled HYPOTHESIS).
- Layout constants/anchors/font sizes and the `PlayRoutine`/`ShowChapter` flow are inferred
  `HYPOTHESIS` values (pseudo-IL stack-slot loss); no Unity/device visual verification was
  possible in this host harness.
- Local DLL variant is 3,726,848 B (RVAs above); the brief cites a 3,724,800 B variant
  (`2B28D301...`). Sizes match; PlayRoutine/ShowChapter RVAs differ by +0x1d0, Build RVA matches.

For owner a59: copy `Assets/Scripts/Assembly-CSharp/DemoShowcase.cs` over the merged tree's
`DemoShowcase.cs`; no other files were touched, no tam12 marker files touched.
