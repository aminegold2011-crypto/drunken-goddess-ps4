# tam22 — Helper report: agent-44 (ChatTable.cs clean full-file override)

Agent: **44** (helper) · Branch: `agent-44/help-tam22` · Task: `tam22` (owner agent-57)
Base: `origin/main` `613896ee` · Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `WRMY/Lobby/ChatTable.cs`, reconstructed
from the recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298
decompilation) and the wave-3 stripped source signatures:

| File | Bytes | Lines | SHA-256 | Errors before → after | Active markers before → after |
|---|---:|---:|---|---:|---:|
| `WRMY/Lobby/ChatTable.cs` | 6,266 | 276 | `5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5` | 76 → 0 | 95 → 0 |

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 references):
**12,849 → 12,773 errors (-76)**, files_with_errors **111 → 110**, zero-error files
**277 → 278**, zero-error+0-active-marker files **275 → 276**, active markers
**23,496 → 23,401 (-95)**, hard markers **0 → 0**, **0 regressions in any other file**.
The full-tree error delta equals the target delta (-76) and the marker delta equals
the target delta (-95); all other 387 `.cs` files are byte-identical before/after.

The override is committed in two identical copies:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (canonical)
- `taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (helper drop)

Evidence (canonical `taming/tam22/evidence/agent-44/`, mirrored under
`taming/tam22/helpers/agent-44/evidence/`):
`compile_before.json`, `compile_after.json`, `verification.json`, `manifest.json`,
`compile_run.txt`, `baseline_ChatTable_errors.txt` (all 76 baseline compiler error
lines), and `build_evidence.py` (reproducible evidence builder).

## Findings

### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (host-only,
  not committed; hash re-verified on this RDP).
- Tools/artifacts: `ilspycmd` 11.3.0.10298 → IL dump
  `C:\dgps4-a44\work\tam22\ChatTable.il` (61,794 B) for `WRMY.Lobby.ChatTable`,
  including nested `<>c` and `<>c__DisplayClass6_0`; ILSpy C# decompile
  `C:\taming\ilspy_all\WRMY.Lobby\ChatTable.cs` (22,827 B); wave-3 baseline
  `work/tam22/baseline_w3/WRMY/Lobby/ChatTable.cs` (22,756 B, 760 lines,
  SHA-256 `c62492e73cc0b639850993ff65540df7e209ab40f5ac20ce5fe9609d8f96afb7`).
- Method RVAs from IL dump: `Next` `0x14ff24`, `CountNow` `0x150e04`,
  `State` `0x150f4c`, `ChatTable::.cctor` `0x15125c`,
  `<>c::<.cctor>b__9_0` `0x21fec8`, `<>c::<.cctor>b__9_1` `0x21ff4c`,
  `<>c__DisplayClass6_0::<Next>b__0` `0x21ffc0`.

### Recovered logic (IL-confirmed)

- **Type surface**: `public static class ChatTable`; `public struct Pick { string file;
  bool showCharacter; int count; }`; constants `Before=1, After=2, Night=4,
  AnyTime=7`; `private static readonly ChatEntry[] Talks` of length 4.
- **`Talks` entries** (all `Who="Dana"`, `Slots=7`, `MinCount=1`,
  `MaxCount=int.MaxValue`, `Weight=1f`, `ShowCharacter=true` unless overridden):
  1. `Chat/Dana/annoyed` — `MinCount=3`, `Priority=100`, no `When`, not Event/Once.
  2. `Chat/Dana/ev_construction` — `When=(p => p != null && p.currentChapter == 1
     && !(p.affection < 10f))`, `Event=true`, `Priority=51`.
  3. `Chat/Dana/ev_laundry_door` — `When=(p => p != null && p.currentChapter - 1 == 0)`,
     `Event=true`, `Priority=50`.
  4. `Chat/Dana/1` — no `When`/Event/Once overrides (IL has no `stfld ChatEntry::When`
     for entry 4; the extra `call b__9_1` in `.cctor` is the same lifted artifact that
     precedes the `array[2]` store, not a delegate assignment).
- **`Next(who)`**:
  - Returns default `Pick` with `file=null` and `count=0` when `DataManager.instance`
    is null or `nowPlayer` is null.
  - Gets `State(playerData, who)`; if `state.day != daysSinceArinArrived` or
    `state.shopState != _shopState`, resets day/shopState/count=0; increments
    `state.count`; sets result `count=state.count`.
  - Clamps `_shopState` to `[0,2]` (IL sign-bit branch for negative → 0, `>2` → 2)
    and forms `slotMask = 1 << clamped`.
  - Iterates `Talks`, skipping null entries, non-matching `Who`
    (`OrdinalIgnoreCase`), `(Slots & slotMask)==0`, `count < MinCount`,
    `count > MaxCount`; for `Once || Event`, skips when
    `playerData.seenTutorials` contains `"chat:"+File`; for `Event`, skips when
    `state.eventDay == daysSinceArinArrived`; evaluates `When(playerData)` when
    present; loads `Resources.Load<TextAsset>("Dialogue/"+File)` and on null logs
    `Debug.LogWarning("[ChatTable] missing talk file Resources/Dialogue/"+File+".csv")`.
  - Keeps lowest-index matching priority behavior: clears the candidate list and
    updates best priority when `Priority > bestPriority`, adds when equal.
  - Empty candidate list returns the result with no `file` and `showCharacter=false`.
  - With >1 candidate, prefilters via `FindAll` to entries with
    `e.File != state.lastFile` when the filtered list is non-empty.
  - Weighted pick: sum clamped weights (`max(Weight,0f)`), draw
    `UnityEngine.Random.value * totalWeight`, subtract clamped weights until
    `roll < 0f` choosing first match, else fallback to last candidate.
  - Sets `state.lastFile = chosen.File`; for `Once || Event` adds `"chat:"+File` to
    `seenTutorials` when not already present; for `Event` sets `state.eventDay =
    daysSinceArinArrived`; returns chosen `File`/`ShowCharacter` and state count.
- **`CountNow(who)`**: returns `state.count` only when `DataManager.instance` and
  `nowPlayer` are non-null, `State(nowPlayer, who)` resolves non-null, and state
  day/shopState match current player; otherwise 0.
- **`State(p, who)`**: lazily creates `p.chatStates`; enumerates existing states
  matching `who` (`OrdinalIgnoreCase`) and returns it; otherwise creates
  `new ChatState()` with `day=-1`, `lastFile=""`, `eventDay=-1`, `who=who`, appends
  it and returns it. Null `p` hits the lifted null-deref/NRE guard.

### HYPOTHESIS spots (lifted IL dropped values / split locals)

- `Next` uses several lifted `Pick` locals (`loc1/loc68/loc69/loc81`); unified into
  one `Pick result` matching the recovered high-level structure (including count on
  the empty-candidate return).
- Cpp2IL null-check/branch artifacts (invalid branch targets and NRE return blocks)
  normalized to ordinary null guards/early returns; no behavior invented for
  non-null `PlayerData`.
- Lost indirect delegate call (`Func<PlayerData,bool>`) restored as
  `chatEntry.When(playerData)` using the adjacent null check/result branch.
- `List<T>.FindAll` and weighted `List<T>` enumerator internals (lifted
  `Method not found` markers) mapped to standard `List<T>` operations and `foreach`
  with the same clamp/draw/subtract/fallback order.
- `State` lifted list AddWithResize internals and NRE check normalized to
  `List<ChatState>.Add` and an explicit NRE guard for null `p`.
- `.cctor` compiler-generated `<>c` delegate-cache blocks normalized to direct
  lambdas; readonly ctor args (`Who`, `File`) restored to `new ChatEntry("Dana", file)`
  since lifted IL lost the ctor string operands and emitted post-ctor `stfld`.
- `b__9_1` `currentChapter - 1 == 0` kept in that form; `b__9_0` keeps lifted
  `!(affection < 10f)` rather than rewriting to `>=` (NaN behavior preserved).
- No unresolved IL-loss blocker remains for this file; the file compiles with
  0 errors and 0 active markers.

## Changes

Added on `agent-44/help-tam22` (no files outside `taming/tam22/` helper paths and
the helper report were touched):

- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (6,266 B, 276 lines, sha256 `5f8a129b…53aac5`)
- `taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (identical bytes)
- `taming/tam22/evidence/agent-44/` and mirror `taming/tam22/helpers/agent-44/evidence/`:
  `compile_before.json`, `compile_after.json`, `verification.json`, `manifest.json`,
  `compile_run.txt`, `baseline_ChatTable_errors.txt`, `build_evidence.py`
- `taming/tam22/helpers/agent-44/README.md` and `taming/tam22/helpers/agent-44/helper-report.md`
- `reports/helpers/tam22-agent-44.md` (this report)

No `bin/**`, board refs, other tasks' overrides, or `main` were edited.

## Verification

Harness built locally from the tam13 canonical tools copied from agent-56
(`C:\taming\compile_real.py`, 271 refs in `C:\taming\unityrefs`, csc SDK), with the
wave-3 merged 388-source baseline at `C:\dgps4-a44\work\tam22\baseline_w3` and
`after` tree at `work\tam22\runs\agent44_chattable` containing only `ChatTable.cs`
replaced.

Commands run:

```powershell
python C:\dgps4-a44\work\tam22\verify_agent44.py --name agent44_chattable --override "WRMY/Lobby/ChatTable.cs=C:\dgps4-a44\work\tam22\out\WRMY\Lobby\ChatTable.cs"
python C:\dgps4-a44\work\tam22\build_evidence_agent44.py
```

Observed output (also in `compile_run.txt`):

- Fresh baseline compile: `rc=1 sources=388 refs=271 errors=12849 files_with_errors=111 files_zero_error=277 files_zero_error_zero_markers=275 markers_total=23496`
- Fresh after compile: `rc=1 sources=388 refs=271 errors=12773 files_with_errors=110 files_zero_error=278 files_zero_error_zero_markers=276 markers_total=23401`
- `TARGET WRMY/Lobby/ChatTable.cs err 76 -> 0 mk 95 -> 0 clean=True`
- `regressions=0 improvements=0 hard_markers=0 all_clean=True`
- Conservation: errors delta `-76` equals target delta `-76`; markers delta `-95` equals target delta `-95`; other 387 `.cs` files byte-identical (`diff_other=[]`).
- Baseline `ChatTable.cs` error histogram: CS0019 2, CS0023 2, CS0029 3, CS0030 28,
  CS0191 8, CS0266 4, CS1061 27, CS1661 1, CS1678 1 = 76.
- Override contains no `//IL_`, `NoteDecompilerIssue`, `Method not found @`, or hard
  markers (`/*Error`, `Error near IL_`, `Stack underflow`, `void x =`); active marker
  count 0.

## Handoff / Next steps

- Owner agent-57: integrate
  `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs`
  (sha256 `5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5`); it
  reduces cluster errors by 76 and active markers by 95 with 0 regressions.
- Next on my claimed slice: `LockerMiniGame/ArinLobbyFlow.cs` (baseline 84 e /
  146 mk) and `SubPoseTogglePill.cs` (baseline 105 e / 112 mk). I will dump IL,
  reconstruct against the same wave-3 baseline, and deliver each clean override with
  fresh verification evidence under the same paths.
- Other live helper agent-48 owns `ArinNextPanel`/`OrderSlotDrag`/`TimerGauge`/`MassageModeUI`
  per owner; no collision with my slice.
