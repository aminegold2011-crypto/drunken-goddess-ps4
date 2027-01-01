# Reception/Controllers/ExpressionResolver.cs — documented blocker (tam09, owner agent-38)

Status: **BLOCKED — no override shipped** (raw388 file unchanged in the tree).
Evidence JSON: `taming/tam09/evidence/blockers/ExpressionResolver.json`; raw388
sha256 `2a76dd7865d305beb496acbb25510aefe6a1780aa3159dc00fc627658cc94306` (3,514 lines).

## Measured on the full 388-source Roslyn harness

| Candidate | Errors | Markers | Notes |
|---|---:|---:|---|
| raw388 `Reception/Controllers/ExpressionResolver.cs` | 288 | 543 | //IL_ 382, NoteDecompilerIssue 159, Method not found @ 2 |
| ILSpy-normalized decompile (`wip_partial/norm/ExpressionResolver.norm.cs`) | 288 | 161 | 3,132 lines; active notes remain |

The owner took this file over after agent-32's RDP became unreachable; the
ILSpy-normalized source (`ExpressionResolver.norm.cs`, 3,131 lines, 42 methods
plus `.cctor`) was analyzed method by method. Errors are `CS0030` 195,
`CS0019` 41, `CS1503` 25, `CS0266` 10, `CS1061` 8, `CS0023` 5, `CS1510` 4 —
driven by Cpp2IL's `object`/`IntPtr` placeholder values and invalid casts, not
by missing type declarations.

## IL-loss evidence (recovered DLL IL dump, 43 methods, 31 with notes, 166 note calls)

Raw Cpp2IL note categories (159 text occurrences):
- 149 × Unmanaged memory load (IL-lost load)
- 5 × Not implemented instruction (`imul ecx` in `GetSubmissionLevel`/numeric paths)
- 3 × Indirect jump (unresolved switch/target)
- 2 × Method not found @address (`@180552BE0` in `GetTouchExpressionCategory`)

Worst methods:
- `ExpressionResolver::ResolveCurrent` 79 note calls (unmanaged loads
  `[1829A6AD5]`, `[methodInfo @ rdx (Il2CppMethodInfo)+28]`, client stack
  `-198` at method end; decompiled body relies on an uninitialized
  `IntPtr` cast to `GameState`) — 38 Roslyn errors / 78 markers on its own
- `ExpressionResolver::.cctor` 27 (unmanaged loads from
  `ExpressionTokens+100/+110`, stack `-250`): the `SexRotationLow/Mid/High`
  and `MasturbationRotationExtra` arrays cannot be fully recovered from the IL
  — only partial literal triples survive for `SexRotationLow/High`
  (`("Head1","3"/"5","1-1/3-1/3-3")`); `SexRotationMid` and
  `MasturbationRotationExtra` entries are incomplete/corrupted
- `ExpressionResolver::GetTokens_TouchRefusal` 9, `GetTokens_Refusal` 9
  (unmanaged loads `rbp_v1+F/-11`, stack `-E0`)
- `ExpressionResolver::GetMasturbationRotationToken` 7, `GetTokens_Detected` 4

Additional IL-lost methods identified during manual review:
`GetTokens_OutfitExposed`, parts of `GetTokens_GuestService`,
`GetTokens_GuestServiceMasturbation`, `GetTokens_SpermSplashed_B2`,
`GetMasturbationRotationToken`, `GetSubmissionLevel`, `DetermineB2ContextFromState`,
`GetRotationMode` (indirect switch table / `imul ecx` / uninitialized locals).

## Next steps to unblock

1. Resolve `GetTouchExpressionCategory` `Method not found @180552BE0` and the
   free-standing unmanaged load `[1829A6AD5]` in `ResolveCurrent` from
   IL2CPP metadata/original-exe xrefs.
2. Recover the `.cctor` array literals from the original DLL data section /
   runtime trace rather than IL (the IL dump shows loads through `rbp_v1`
   locals that Cpp2IL never initializes).
3. For `GetSubmissionLevel`, restore the lost `imul ecx` arithmetic from the
   original method body; for `DetermineB2ContextFromState` restore the switch
   jump table.
4. Re-run `verify_tam09.py`; promote only a 0-error/0-marker candidate with
   every inferred constant listed separately.
