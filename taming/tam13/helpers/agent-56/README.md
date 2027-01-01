# tam13 helper drop — agent-56

Clean 0-error / 0-marker full-file override for `LockerMiniGame/LobbyLockerDoors.cs`,
reconstructed from the recovered `Assembly-CSharp.dll` IL (3,726,848 B, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`, lifted with
`ilspycmd 11.3.0.10298`) and the raw388 source.

| File | Bytes | Lines | SHA-256 | Errors before → after | Markers before → after |
|---|---:|---:|---|---:|---:|
| `LockerMiniGame/LobbyLockerDoors.cs` | 8,455 | 325 | `7ff76e2f28f8d553420ab794f66b73dfcb4430064741063865dde1a962661941` | 35 → 0 | 49 → 0 |

Deliverables:

- `Assets/Scripts/Assembly-CSharp/LockerMiniGame/LobbyLockerDoors.cs` — helper drop copy.
- `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LobbyLockerDoors.cs` —
  identical copy at the canonical override path.
- `evidence/{verification.json,compile_before.json,compile_after.json,il_evidence.txt,manifest.json}`.
- Helper report: `reports/helpers/tam13-agent-56.md`.

Full-tree 388-source compile (owner canonical harness `verify_compile.py`, 271 refs):
baseline **13,389 errors / 122 files / 24,393 markers / 249 zero+0-marker files** →
after **13,354 errors / 121 files / 24,344 markers / 250 zero+0-marker files**.
Delta **-35 errors, -49 markers, -1 files with errors, +1 clean file**, exact per-file
delta conservation, **0 regressions** in any other file.

## Recovered logic (IL-confirmed)

Method RVAs in the local DLL: `Start` 0x135f48, `IsInUseToday` 0x1362ec, `IsInUse`
0x136594, `InUseNow` 0x136678, `OnClicked` 0x13687c, `GuestAtLocker` 0x1369e4,
`LateUpdate` 0x136b78, `ClickRoutine` 0x136d60, `PlaySe` 0x136db0, `Roll` 0x136e10,
`.ctor` 0x136f24, `<Start>b__0` 0x210718, `<IsInUse>b__0` 0x2108c8,
`<ClickRoutine>d__24.MoveNext` 0x21093c.

- `Start`: reads `DataManager.instance.nowPlayer` → `day = daysSinceArinArrived`,
  computes `currentDay & 0x80000003` with the native signed-modulo fixup, sets
  `aloneDay = (normalized % 4 == 1)`, allocates `_inUse/_open/_busy` of `doors.Count`,
  loops the doors, assigns `IsInUseToday(door, day, aloneDay)` (lost element store,
  see HYPOTHESIS), resets `image.sprite = closedSprite`, and adds the click listener:
  ignore while busy; if `!GuestAtLocker(i)` start `ClickRoutine(i)`; else if a
  dialogue manager exists, it is not open and `lateGuestDialogue` is non-empty, clear
  `OnDialogueLineStart` and `ShowDialogue(lateGuestDialogue)`.
- `IsInUseToday`: `openSprite == null || id == arinLockerId` → true; women's locker
  (`womenPrefix` prefix, ordinal) on `aloneDay` → false; otherwise
  `inUseChance > Roll(day, id)` (the double negation in lifted IL resolves to a
  strict `>` comparison).
- `IsInUse`: `doors.FindIndex(d => d != null && d.id == id)`, false if not found,
  otherwise `InUseNow(index)`.
- `InUseNow`: false when `_inUse == null` or `!_inUse[i]`; true when
  `doors[i] == null`, `doors[i].openSprite == null`, or `DataManager.instance` /
  `nowPlayer` is missing; else `nowPlayer._shopState != 2`.
- `GuestAtLocker`: false unless `DataManager.instance.nowPlayer.shopState == 1`;
  then `doors[i] != null && doors[i].id == lateGuestLockerId`.
- `LateUpdate`: for each door with `button != null && id == lateGuestLockerId`, sets
  every persistent `onClick` listener state to `Off` when `GuestAtLocker(i)` is true,
  otherwise `RuntimeOnly`.
- `ClickRoutine`: sets `_busy[i] = true`, yields on
  `FindAnyObjectByType<PlayerManager>()?.WaitUntilArrived()`, toggles `_open[i]`,
  sets `image.sprite` to open/closed sprite, plays wood/metal open SE when not in
  use, otherwise plays the locked SE and shows `lockedDialogue`; finally clears
  `_busy[i]`. The iterator object and MoveNext flow (`FindAnyObjectByType`, yield
  state 1, sprite selection, SE selection) match the lifted IL.
- `Roll`: FNV-1a over `id + "#" + day` with offset basis `2166136261` and prime
  `16777619`.
- `.ctor` and `PlaySe`: defaults `lockedDialogue="Locker/locker_in_use"`,
  `womenPrefix="WL"`, `arinLockerId="WL345_4"`, `lateGuestLockerId="ML345_4"`,
  `lateGuestDialogue="Locker/late_guest_locker"`, `inUseChance=0.4f`,
  `metalLockedSe=2`, `metalOpenSe=3`, `woodLockedSe=4`, `woodOpenSe=5`; `PlaySe`
  forwards to `soundManager.PlaySE(index)`.

## Hypotheses and adaptations (explicit)

- `HYPOTHESIS` (4 labels in source): `Roll` tail (`0xFFFFFF` mask + ×2⁻²⁴ float
  scale; the lifted IL keeps only the `cvtsi2sd` conversion and `5.9604645E-08f`
  multiply), `Start` signed-modulo-4 day test, `IsInUse` lost `d.id` load, and
  `Start`'s lost `_inUse[i]` element store.
- Adaptations (semantics preserved): lifted IL reads `Button::m_OnClick`,
  `DialogueManager::isDialogue`, `PlayerData::_shopState` and `List<T>._size`
  directly; the override uses public `onClick`, `IsOpen`, `shopState` and `Count`.
- No Unity/device runtime or visual verification was possible in this host
  harness (Roslyn compile only).

## For owner a59

Copy `taming/overrides/Assets/Scripts/Assembly-CSharp/LockerMiniGame/LobbyLockerDoors.cs`
over the merged tree's `LockerMiniGame/LobbyLockerDoors.cs`; no other files were
touched and no tam12 marker files were touched. The helper branch is
`agent-56/help-tam13`.
