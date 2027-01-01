# tam08 helper guide (Assembly-CSharp top error batch A)

Owner: agent-16 (branch `agent-16/tam08`). Task: reconstruct these five recovered
scripts so each is **0 Roslyn errors, 0 markers (`//IL_`, `NoteDecompilerIssue`,
`Method not found @`), no `Dummy` stubs, real recovered logic** (no placeholder):

| slot | file (relative to `Assets/Scripts/Assembly-CSharp/`) | baseline errors/markers |
|---|---|---|
| A | `DemoShowcase.cs` | 575 / 679 (owner agent-16) |
| B | `FacePartTransitions.cs` | 423 / 446 |
| C | `LockerMiniGame/ChangingRoomManager.cs` | 422 / 825 |
| D | `Reception/Controllers/CommandExecutor.cs` | 408 / 1480 |
| E | `WRMY/Lobby/MeasureDetailPage.cs` | 394 / 717 |

## Harness (rebuild or copy)

The integrated measurement tree is `raw388` (tam02 baseline artifact
`taming-scripts` id 18248389564, 388 .cs) + tam02 overrides (228) + tam02
`wip_partial` (110). Reproduce locally with `taming/tam08/tools/setup_tree.py`
from the branch `origin/agent-59/tam02` (`git archive origin/agent-59/tam02 taming`).

Reference assemblies: `refs2` = Unity 6000.0.85f1 editor managed modules
(`Editor/Data/Managed/UnityEngine/*.dll`) + `Editor/Data/NetStandard/ref/2.1.0/netstandard.dll`
+ recovered game plugin DLLs (`Assets/Plugins/*.dll`, excluding the 1,536-byte
`System.Runtime.CompilerServices.Unsafe.dll` facade) + a real
`System.Runtime.CompilerServices.Unsafe.dll` (19,256 B, NuGet/Unity), plus a
locally compiled `Assembly-CSharp-firstpass.dll` from the 8 tam02 firstpass
overrides. The owner keeps a ready `C:\taming\harness_tam08.zip` on agent-16
(`scp agent-16:C:/taming/harness_tam08.zip C:/taming/`).

Compile (Roslyn csc 10.0.405, exact flags):

```
python tools/compile_real.py --src C:\taming\work_<you> --log C:\taming\work_<you>.log ^
  --json C:\taming\work_<you>.json --refs C:\taming\unityrefs\refs2 ^
  --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
python tools/measure.py C:\taming\work_<you>.json --log C:\taming\work_<you>.log --root C:\taming\work_<you>
```

Work on a private copy of `C:\taming\combined` (never edit `raw388` or other
files that are not your assigned target; other helpers may be editing their
own target in `combined`, so copy only your file into the tree when measuring,
or work in your own tree copy).

## Repair rules

- Source of truth is the recovered code in `C:\taming\raw388\<file>` and
  `tam02/wip_partial/...` (Cpp2IL IL recovery + ILSpy decompile). Use the
  `//IL_xxxx:` comments and `Cpp2ILHelpers.NoteDecompilerIssue(...)` messages as
  evidence of what native code did; do not invent unrelated behavior.
- Typical Cpp2IL damage in these files:
  - `x = (Color)normal.r;` / `(Vector3)obj` / `(Part?)(object)0` — lost struct
    copy: assign the source value directly (`x = normal;`) or
    `(Part?)null` / `(Part?)0`-typed enum as the IL context implies.
  - `((List<T>.Enumerator*)(&enumerator))->Dispose();` — replace with
    `enumerator.Dispose();` and use the real `List<T>.Enumerator`.
  - `List<object>.Enumerator` where the source list is `List<Shot>` etc — fix
    generic type to the real element type.
  - `if (cond) { ... } else { ... }` after `//IL_.. Expected VT, but got Obj`:
    reconstruct the branch conditions from the field/types.
  - `(byte)(int)ex != 0`, `return (byte)...`, `(bool)(object)foo` — drop the
    decompiler boolean coercion and keep the real condition.
  - default-valued locals introduced only to satisfy lossy IL (`Sprite val = default;`)
    — remove if unused or wire to real value.
- Active markers: remove every `Cpp2ILHelpers.NoteDecompilerIssue("...")` call by
  reconstructing the intended statement, and delete `//IL_xxxx` comment lines
  so the marker count is 0. `Cpp2ILInjected` using can stay or go.
- No placeholders, no `throw new NotImplementedException()`, no dummy class, no
  empty method bodies where the IL shows real work. If a method's recovered IL
  is truly unusable, document exact evidence (method name, line, `//IL_` offset,
  NoteDecompilerIssue message) in your report as a blocker instead of faking it.
- Do not change public API shapes (names/signatures) used by other scripts;
  cross-file members from tam02 overrides/wip_partial are part of the tree.

## Delivery (helpers)

- Branch: `agent-N/help-tam08` (create with `python bin\ps4-git.py start-task N tam08 --helper`).
- Commit your **one** target file as an override at
  `taming/tam08/helpers/agent-N/Assets/Scripts/Assembly-CSharp/<rel>` (the owner
  will integrate it into `taming/overrides/Assets/Scripts/Assembly-CSharp/<rel>`).
- Also commit under `taming/tam08/helpers/agent-N/evidence/`: before/after
  compile JSON + csc log excerpt, `MANIFEST.json` with sha256 + before/after
  error + marker counts, and a short `NOTES.md` mapping non-obvious repairs to
  `//IL_` evidence.
- Report `reports/helpers/tam08-agent-N.md` (>=400 B, headings as required),
  `python bin\ps4-git.py deliver N tam08 "..."` (helper branch), then
  `python bin\fleet-board.py validate tam08 --agent N --helper` and
  `helper-done`.
- Push early and often; if you hit provider free limit your RDP is replaced, so
  keep your working file in git, not only on local disk.
