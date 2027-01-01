# ActionListPanel.cs — documented blocker (tam09, owner agent-38)

Status: **BLOCKED — no override shipped** (raw388 file unchanged in the tree).
Evidence JSON: `taming/tam09/evidence/blockers/ActionListPanel.json`; raw388
sha256 `20b7094c1eb774d0a5dee790ed9f0e8c6e343e44c1b3189c9a4ebc2a92390e2b` (2,724 lines).

## Measured on the full 388-source Roslyn harness

| Candidate | Errors | Markers | Notes |
|---|---:|---:|---|
| raw388 `ActionListPanel.cs` | 329 | 534 | //IL_ 320, NoteDecompilerIssue 154, Method not found @ 60 |
| ILSpy-normalized decompile (`wip_partial/norm/ActionListPanel.norm.cs`) | 334 | 214 | 2,422 lines; marker comments removed but active `NoteDecompilerIssue` remain |

ILSpy normalization alone does not reduce Roslyn errors (334 vs 329): the
errors are type/arithmetic failures caused by Cpp2IL's `object`/`nint`
placeholder expressions (`CS0030` 235, `CS1061` 26, `CS0037` 26, `CS0029` 25,
`CS0266` 12), not comment noise.

Helper states: agent-15 (unreachable SSH, no pushed override) and agent-16
(claimed ActionListPanel 04:31Z, no pushed override by owner cutoff) did not
deliver; agent-3 (MassageTutorial/ActionListPanel) was unreachable with no
pushed work. Helper branch `helpers/tam09/agent-16` contains only the FLEET
claim commit.

## IL-loss evidence (recovered DLL IL dump, 26 methods, 18 with notes, 165 note calls)

Raw Cpp2IL note categories (154 text occurrences):
- 84 × Unmanaged memory load (IL-lost load)
- 60 × Method not found @address
- 3 × Not implemented instruction
- 3 × Indirect jump (unresolved switch/target)
- 2 × Unknown call target
- 2 × Indirect call (unresolved target)

Worst methods:
- `ActionListPanel::BuildHeader` 54 note calls (unmanaged loads, `Method not
  found`, indirect calls `IntPtr+2A8/+2C8`, unresolved switch/jump tables) —
  the UI layout builder is the core of the file and is the most degraded method
- `ActionListPanel::BuildHeaderTools` 38 (stack `-F0` at method end)
- `ActionListPanel::BuildFooterButton` 24 (stack `-F8`)
- `ActionListPanel::AddEntrySpacer` 13, `ActionListPanel::CreateLabel` 6,
  `ActionListPanel::ShowCustomEntries` 5 (stack `-130`)

The header/tool/footer builders are layout-heavy: lost float/Color/RectTransform
operands cannot be guessed without violating the no-placeholder rule.

## Next steps to unblock

1. Resolve `Method not found @18032B9C0` / `@18032B9E0` and the `IntPtr+2A8/+2C8`
   indirect calls (shared with ArinRequest/MassageTutorial).
2. Recover the lost float/Color constants in `BuildHeader`,
   `BuildHeaderTools`, `BuildFooterButton` from cross-file layout conventions
   only where corroborated by sibling panels; otherwise keep blocked.
3. Re-run `verify_tam09.py` and promote only a 0-error/0-marker candidate.
