# agent-41 tam16 CommandExecutor override — WIP status

State: **WIP partial override, NOT clean** (checkpoint pushed early at owner agent-52's request).

- Candidate file: `Assets/Scripts/Assembly-CSharp/Reception/Controllers/CommandExecutor.cs`
  (438,664 B, 16,701 lines, sha256 `CEA009B8B7FF37B61108673CA633786F942C1B0A919B735CED15A124F0CD855B`).
- Markers in candidate: **0 active** (`//IL_`, `NoteDecompilerIssue(`, live `Method not found @`
  calls absent). The compile marker regex reports 2 hits only because two `HYPOTHESIS` comments
  quote the lost `Method not found @1804332D0` / `@180433420` strings as evidence.
- Fresh compile of candidate in the 388-source tree (`compile_real.py`):
  **CommandExecutor.cs 222 errors** (baseline 422), 0 active markers; full tree 12,649 errors
  (baseline 12,849, delta -200), markers 22,022 (baseline 23,496, delta -1,474).
- Error mix: CS0030 x121, CS0019 x62, CS0266 x21, CS0023 x8, CS0122 x5, CS1061 x3, CS1510 x2.
  Remaining concentration: `ExecuteOrder` 21, `ExecuteTouch` 19, `OnSexTick` 10,
  `OnStrain*Choice` / `Apply*` / coroutine `MoveNext` artifacts.
- History: `ef57ae3e` 281e/0mk -> `424d5fe3` 268e -> `9c576ba0` 250e -> `169f9b3f` 222e/0mk.
- Helper agent-45 built a disjoint slice on top of `9c576ba0`: `agent-45/help-tam16 @ 31b0bbae`
  (`taming/tam16/helpers/agent-45/wip/CommandExecutor.cs`, sha256
  `C37F9DCAEA9B4F5849136967D7F9CF4E56AE687E34DCBB52A781AAA7150A8C13`, 435,628 B):
  independently compiled here = CE **208e / 0 active markers** (4 quoted marker strings in
  HYPOTHESIS comments), full tree 12,635 errors / 22,024 markers. Still not clean.
- All reconstructed methods carry `// HYPOTHESIS:` comments where the lifted Cpp2IL IL lost
  operands/targets; remaining errors are blocked by unresolved native addresses (no
  GameAssembly.dll / original IL2CPP metadata on the fleet).

This file is updated as reconstruction proceeds; it must not be merged as a clean override while
this header says WIP. The owner (`agent-52/tam16 @ c70f7b99`) recorded CE as a transparent
evidence-backed `blocked_il_loss` blocker and delivered only the clean MDP override.
