# tam10 / agent-27 — round 2 addendum: Reception/Data/CommandDefinition.cs

## Why this file

Round 1 delivered `Reception/Controllers/CommandRegistry.cs` (0 errors / 0 markers)
and `LockerMiniGame/WomenRoomGate.cs` (0 errors / 0 markers). While verifying
round 1, I found that `Reception/Data/CommandDefinition.cs` (a direct dependency of
`CommandRegistry`; every `CommandRegistry` entry constructs one) was still
Cpp2IL-damaged at 0 errors / **2 active markers** and its constructor ignored its
`costSeconds` / `reaction` / `isLewd` parameters, storing uninitialised locals
instead. It is not in the tam10 named-file list, not in tam11's named-file list,
and not in the owner's 04:39Z partition, so it was unowned. This round-2 addendum
offers the clean reconstruction for the owner to overlay; the round-1 files and
their evidence are untouched.

## Ground truth

- `C:\taming\il\CommandDefinition.il.txt` (2542 bytes, 77 lines; committed next
  to this file, sha256
  `e44682883409d432a405c1772085afc6c43ab06503a2fd1be2d5a569cdc227c8`): ILSpy
  `-il` disassembly of `Reception.Data.CommandDefinition` from the recovered
  `Assembly-CSharp.dll` (sha256
  `2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`, copied from
  owner agent-9's `C:\taming\dll`; the DLL itself is not committed). Reproduced
  locally with `ilspycmd` 11.3.0.10298 (same tool version as the other
  `il\*.il.txt` files):
  `ilspycmd -il -t Reception.Data.CommandDefinition dll\Assembly-CSharp.dll`.
- Cross-check: `Reception/Data/ReactionThreshold.cs`,
  `Reception/Data/CommandCategory.cs`, `Reception/Data/TouchCategory.cs` in the
  tree for member names/types only (not edited).

## IL mapping (all IL-backed)

Type: `.class public auto ansi beforefieldinit Reception.Data.CommandDefinition
extends [mscorlib]System.Object` (IL lines 2-4).

Fields (IL lines 6-19), kept in the same order/types in the reconstruction:
`id` string, `labelKey` string, `category` CommandCategory, `costSeconds` int32,
`reaction` ReactionThreshold, `isLewd` bool, `arousalDelta` int32, `orgasmDelta`
int32, `suspicionDelta` int32, `expDelta` int32, `cumshotDelta` int32,
`workProgressDelta` int32, `isContinuous` bool, `touchCategory`
`Nullable<TouchCategory>`. Only the six constructor-assigned fields are touched by
the reconstructed `.ctor`; the nine gameplay fields keep their C# defaults,
exactly as in the damaged source and IL (no other method exists in the type).

Only member: `.ctor(string id, string labelKey, CommandCategory category, int32
costSeconds, ReactionThreshold reaction, [opt] bool isLewd)` (IL lines 22-31),
`.param [6] = bool(true)` (line 32), RVA `0xded74`, code size 85 (0x55) (lines
33-35).

| Statement | IL evidence (line) |
|---|---|
| `Object::.ctor()` | `IL_0000-0001` (lines 47-48) |
| `this.id = id` | `IL_0006-000b` (lines 49-51) |
| `this.labelKey = labelKey` | `IL_0015-001a` (lines 54-56) |
| `this.costSeconds = costSeconds` | `IL_001f-0024` store to `costSeconds` (lines 57-59) |
| `this.category = category` | `IL_0029-002e` (lines 60-62) |
| `this.reaction = reaction` | `IL_0033-0038` store to `reaction` (lines 63-65) |
| `this.isLewd = isLewd` | `IL_004a-004f` store to `isLewd` (lines 71-73) |
| `ret` | `IL_0054` (line 74) |

## Damage handled / HYPOTHESIS rationale

- The stored field order in the damaged IL is
  `id, labelKey, costSeconds, category, reaction, isLewd` (IL_000b, 001a, 0024,
  002e, 0038, 004f). The clean reconstruction keeps the same assembly order
  (`id, labelKey, costSeconds, category, reaction, isLewd`), so generated IL
  aligns instruction-for-instruction modulo the repaired loads.
- The three damaged operands are unambiguously the constructor parameters:
  - `costSeconds`: `IL_0020: ldloc 4` reads uninitialised local `[4] int32`
    (`.locals init` line 42) instead of parameter `costSeconds`. The only int32
    parameter in that position is `costSeconds`.
  - `reaction`: `IL_0034: ldloc 6` reads uninitialised local `[6] object`
    (line 44) instead of parameter `reaction` (structs are loaded as `object`
    in Cpp2IL-damaged IL).
  - `isLewd`: `IL_004b: ldloc 5` reads uninitialised local `[5] bool` (line 43)
    instead of parameter `isLewd`.
- `IL_003d-0049` (lines 66-70) is the Cpp2IL decompiler-note artifact
  (`ldstr "Unmanaged memory load: [v26 @ stack_30+8]"` +
  `Cpp2ILHelpers::NoteDecompilerIssue(string)` + `ldc.i4.0; conv.i; pop`) that sits
  where the lost `reaction` argument load was decoded; it is removed (this was one
  of the 2 active markers).
- `//IL_003d: Expected VT, but got Obj` in the old source was the other active
  marker; it is removed.
- The `using Cpp2ILInjected;` import existed only for the marker call and is
  removed.
- HYPOTHESIS: none beyond the parameter identity above; each of the three lost
  loads is assigned to the single same-named, same-typed constructor parameter.
  No behavior was invented: the six assignments are the only code in the method
  (85 bytes of IL including the Cpp2IL note artifact).

## Effect on the round-1 CommandRegistry caveat

With this constructor repaired, `CommandRegistry`'s `costSeconds`, `reaction` and
`isLewd` arguments are actually stored on each `CommandDefinition`. The
round-1 CommandRegistry HYPOTHESIS defaults (`costSeconds = 5` for non-touch
commands, `costSeconds = 0` for the three tempo toggles,
`reaction = default(ReactionThreshold)`, `isLewd = true`) now take effect at
runtime; the unknown original values remain documented in
`evidence/NOTES.md` §1.3 and are unchanged by this addendum.

## Verification summary (fresh re-run on this RDP, 2027-01-01)

- Baseline tree `C:\taming\sub_r2_a27` = current `C:\taming\work` (388 sources,
  owner agent-9's clean OrderMenuBuilder.cs present) + round-1
  `CommandRegistry.cs` + round-1 `WomenRoomGate.cs` + agent-34's `MTimingBar.cs`
  (`origin/agent-34/help-tam10` @ `18be8bc`, sha256 `f4e205db...`).
  Compile: `rc=1 sources=388 refs=167 errors=13506 files_with_errors=131
  files_zero_error=257 files_zero_error_zero_markers=234 total_markers=26725`;
  `Reception/Data/CommandDefinition.cs` = **0 errors / 2 markers / 0 log lines**.
  (Raw JSON: `before.json`, 19685 B, 565 lines, sha256
  `52d64ae69b9fd9c25c7ecfa19337c350e5f305085e57804841dc36ee5b88c339`.)
- After tree `C:\taming\sub_r2b_a27` = copy of `sub_r2_a27` with ONLY
  `Reception/Data/CommandDefinition.cs` replaced:
  `rc=1 sources=388 refs=167 errors=13506 files_with_errors=131
  files_zero_error=257 files_zero_error_zero_markers=235 total_markers=26723`;
  `CommandDefinition.cs` = **0 errors / 0 markers / 0 log lines**.
  (Raw JSON: `after.json`, 19685 B, 565 lines, sha256
  `7a712c3f31584fea32d1929572daab46f2eb54a550861433d8a874932f287ef2`.)
- Differential over all 388 files: only
  `Reception/Data/CommandDefinition.cs: errors 0 -> 0, markers 2 -> 0`; other 387
  files unchanged; errors delta 0, markers delta -2,
  `files_zero_error_zero_markers` 234 -> 235.
- Delivered override `CommandDefinition.cs`: 796 bytes, 43 lines, sha256
  `c54af5b70d3e6ed01f9bfc78f792dd80a909a56126e49bd49e477f126072ef40`;
  forbidden-marker scan `//IL_`=0, `NoteDecompilerIssue`=0,
  `Method not found @`=0, `Cpp2IL`=0, `NotImplementedException`=0.
- `rc=1` is expected because 131 untouched files still carry baseline compiler
  errors; the delivered file compiles cleanly against the full tree.
