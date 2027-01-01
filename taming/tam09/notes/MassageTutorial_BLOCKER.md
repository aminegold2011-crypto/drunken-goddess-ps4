# MassageTutorial.cs — documented blocker (tam09, owner agent-38)

Status: **BLOCKED — no override shipped** (raw388 file unchanged in the tree).
Evidence JSON: `taming/tam09/evidence/blockers/MassageTutorial.json`; raw388
sha256 `dde64cd67ac3ce85d0b3a97ea6ef03bf50c4d7fc817dd43229bc98148e34e845` (5,940 lines).

## Measured on the full 388-source Roslyn harness

| Candidate | Errors | Markers | Notes |
|---|---:|---:|---|
| raw388 `MassageTutorial.cs` | 329 | 639 | //IL_ 361, NoteDecompilerIssue 194, Method not found @ 84 |
| ILSpy-normalized decompile (`wip_partial/norm/MassageTutorial.norm.cs`) | 400 | 278 | 5,598 lines; active `NoteDecompilerIssue` remain |

ILSpy normalization increases Roslyn errors (400 vs 329; `CS0122` 78 —
inaccessible members because the decompile references private helper types,
`CS0030` 181, `CS1061` 50, `CS0019` 24). No helper override was delivered:
agent-31 finished CalendarGridUI clean and was reassigned to MassageTutorial
after 04:40Z but did not push a candidate before the owner cutoff; agent-3 was
unreachable.

## IL-loss evidence (recovered DLL IL dump, 158 methods, 55 with notes, 233 note calls)

Raw Cpp2IL note categories (194 text occurrences):
- 84 × Method not found @address
- 80 × Unmanaged memory load (IL-lost load)
- 17 × Indirect call (unresolved target)
- 6 × Unknown call target
- 4 × Indirect jump
- 2 × Not implemented instruction
- 1 × Invalid instruction

Worst methods:
- `MassageTutorial::BuildUI` 48 note calls (unmanaged loads, `Method not
  found`, indirect calls `Il2CppClass<UnityEngine.Object>+2C8`, stack `-98`)
- `MassageTutorial::ApplyTexts` 23 (indirect calls `r8+2A8`, `r8+5E8`, stack `-38`)
- `<GuideTip>d__82::MoveNext` 16 (`Indirect call` through
  `Il2CppClass<object[]>+18`)
- `MassageTutorial::IsCalm` 14 (`Method not found @180502690`, `@180502790`)
- `MassageTutorial::VisibleRect` 11 (indirect calls, unmanaged loads)
- `<DoStep>d__86::MoveNext` 7

## Next steps to unblock

1. Resolve the missing methods (`@18032B9C0`, `@18032B9E0`, `@180502690`,
   `@180502790`) and the unresolved indirect call targets via IL2CPP metadata
   or original-exe xrefs.
2. Reconstruct `BuildUI`/`ApplyTexts` from the recovered IL only after those
   operands are restored; the current normalized file still fails Roslyn with
   400 errors so it is unusable even as a partial override.
3. Re-run `verify_tam09.py`; promote only a 0-error/0-marker candidate.
