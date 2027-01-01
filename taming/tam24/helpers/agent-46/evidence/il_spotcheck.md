# Agent-46 raw-IL spot checks (wave-3 integration review)

Tool: `C:\taming\ilspycmd\ilspycmd.cmd` 11.3.0.10298, recovered original
`C:\taming\GameAssemblies\Assembly-CSharp.dll` sha256
`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (3,726,848 B).

Raw IL dumps produced during this audit (not committed in full; hashes below):

| dump | command | bytes | sha256 |
|---|---|---:|---|
| `OSS_il.txt` | `ilspycmd -il -t WRMY.Lobby.OpeningStageScript` | 534,789 | `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471` |
| `LockerLobbyReturn_il.txt` | `ilspycmd -il -t LockerMiniGame.LockerLobbyReturn` | 77,127 | `1bced2096f5711499ece04dfe871f2f691cf743c8f56fcc8eb01e35a70d5eed5` |
| `ArinStandingLook_il.txt` | `ilspycmd -il -t LockerMiniGame.ArinStandingLook` | 62,214 | `ee1bb389d303d5417dd74bd3b3fd4caf2edb8c6536a78af657d61e99ff7c685c` |

## 1. tam17 `WRMY/Lobby/OpeningStageScript.cs` — owner a58/a42 override `930a4bfd` vs a50 fix `c671ba3a`

Method blocks parsed from `OSS_il.txt` (metadata header to `// end of method`):

| method | RVA | IL lines | raw IL observation | owner `930a4bfd` defect | a50 fix `c671ba3a` |
|---|---|---:|---|---|---|
| `Switch` | `0x1629d8` | 113 | `IL_0059 SetActive`; `IL_005e ldarg sway; ldarg on; and; stloc 9; ldloc 9; ldc.i4 0; ceq; ...`; `ldarg sway` x1, `and` x1, no boxing/null check | `object obj = sway & on; if (obj == null) return;` boxes a `bool` (never null) → Sway always starts | `if ((sway & on) == false) return;` |
| `<Jolt>d__9.MoveNext` | `0x227800` | 202 | `get_insideUnitCircle` x1 at `IL_011c`, `stloc 12` x1, `ldloc 12` x0; `stloc 15` x0, `ldloc 15` x4 (both `Nudge` calls `IL_0130/0134`, `IL_016f/0173` pass unassigned loc15 twice); `<basePos>5__3` stored once at `IL_0088`, never re-read; `px` field loads 0 | `vector=default` for both base and offset → `Nudge(rt,(0,0),(0,0),via)` → `anchoredPosition=(0,0)` teleport | `Nudge(rt, <basePos>5__3, insideUnitCircle * px, via)` (HYPOTHESIS on lost scale arithmetic) + end restore `Nudge(rt, <basePos>5__3, Vector2.zero, via)` |
| `<Whoosh>d__4.MoveNext` | `0x228ca8` | 434 | `<basePos>5__5` stored once (`IL_042e` from `rt.anchoredPosition`), never read; `ldloc 29` x5, `stloc 29` x0; both `Nudge` sites (`IL_02a0`, `IL_0393`) pass loc29 twice; `pop` x1 at `IL_0433` | `vector2=default` passed twice → rect teleported to (0,0) on non-viaFocus and `SetNudge(0,0)` on viaFocus | `Nudge(rt, <basePos>5__5, Vector2.zero, via)` at both sites (HYPOTHESIS; original offset/fade math remains an open IL-loss item) |
| `ApplyEffect` | `0x164918` | 651 | `ldloc 27` x3 (`IL_0025`, `IL_020a`, `IL_0319`), `stloc 27` x0; `stloc 30` x3; `ldloc 30` x1 at warning `IL_07c9`; `ldarg line` x0 | `string text2 = default; text = text2;` prints empty line/line-number in unknown-effect warning | `string text = line;` / `text = line;` at both reset paths (HYPOTHESIS) |
| `ShakesOnEntry` | `0x165608` | 105 | `IL_00c9 IndexOf`; `IL_00d7 ldc.i4 31; shr`; `IL_00e9 ldc.i4 1; xor`; returned in bool local without byte normalization | `(byte)((num >> 31) ^ 1) != 0` evaluates `(byte)(-2) = 0xFE != 0` → **true even when IndexOf returns -1** | `return num >= 0;` (HYPOTHESIS on original spelling; Roslyn probe emits `ldarg; ldc.i4.0; clt; ldc.i4.0; ceq; ret`, semantically equivalent) |

Independent cross-check: `origin/agent-55/help-tam17 @ e5b2a27e` (`reports/helpers/tam17-agent-55.md`)
reviews the same owner override and confirms all 5 defects and fix `c671ba3a`.
Owner `origin/agent-58/tam17 @ 34908707` still carries sha `930a4bfd...`; fix is
only on `origin/agent-50/help-tam17 @ a8ded440`.

## 2. tam23 round-3 overrides (`origin/agent-46/help-tam23 @ 8a9ca5df`)

`LockerLobbyReturn.cs` (`6bb49e99...`) raw-IL defects fixed vs owner `e4cdf3ea...`:

- `Start` RVA `0x1388fc`: `IL_0005` `stsfld LockerFlow.Pending = None`; later
  `IL_003c`, `IL_005a`, `IL_04e1`, `IL_0318`, `IL_039e`, `IL_040f` re-`ldsfld Pending`
  (all result branches dead when read literally) → saved `LockerReturn pending = LockerFlow.Pending`.
- `Start` `IL_0255..IL_0295`: `IL_025e stfld PlayerManager::fadeDuration` (zero),
  `IL_0274 ShowPlayer`, `IL_0290 ldfld fadeDuration` on already-zeroed field → saved
  `float fadeDuration` restored.
- `SnapMap` RVA `0x139150` (`IL_0018 stfld MapManager::moveDuration` zero; `IL_0043 ldfld moveDuration`)
  and `SnapPlayer` RVA `0x139378` (same `fadeDuration` zero/re-read pattern) → saved locals.
- `ArinStandingLook.cs` (`8a0e78f3...`): `Child` RVA `0x135064` has IL transform null
  test (`IL_002e get_transform; ... IL_003b ldc.i4 0; ceq; brtrue IL_00ce`); round-3
  aligns guard/annotations and tags ResetFace/ApplyGown/SetSunglasses/Child losses;
  `ResetFace` RVA `0x134c34` loads unassigned bool locals `loc4/loc5` (lifted as
  `default`), tagged HYPOTHESIS.
- `BraPeekSlider.cs` (`11c08c65...`): comment/annotation-only refinement over pool_v8;
  code lines identical.

Cross-check: `origin/agent-54/help-tam23 @ dc48bbcb` independently confirmed each
round-3 fix against raw IL (`reports/helpers/tam23-agent-54.md`). Its own extra
`LockerLobbyReturn.cs` variant `a0ca899a...` is round-3 plus one `arinSD` uninit-read
HYPOTHESIS comment (also valid if preferred); its older `SaveSlot.cs` private variant
must NOT replace owner `SaveSlot.cs` (owner widens `selected` and `UpdateLook()` to
`internal`, required by the `SaveLoadPanel.cs` pair; a55's older copy leaves them
`private` and would reintroduce 2 CS0122 errors).

## 3. tam22 `M1Massage.cs` — dropped constructor (runtime NRE despite 0e/0mk)

- Raw388 baseline `C:\taming\baseline_wave3\M1Massage.cs:1947-1953`:
  `public M1Massage() { List<M1Action> list = new List<M1Action>(); actions = list; undressPushed = new bool[2]; ... }`
- `ilspy_all/M1Massage.cs` ends with the same constructor assigning `actions` and `undressPushed`.
- Owner tam22 override `31a0a173...` lines 125/137 declare
  `private readonly List<M1Action> actions;` and `private readonly bool[] undressPushed;`
  with no initializer and no constructor; line 627 (`LoadTable`) calls `actions.Add(...)`
  and lines 225-226 (`Begin`) write `undressPushed[1]/[0]` → NullReferenceException at runtime.
- a49 fix (committed LF blob `1d0a855d...`, 17,552 B, 643 lines) restores both inline
  initializers; a42 alternative appends explicit `public M1Massage()` (339 B diff).
  My compile of fix solo: 12,748e / 23,255mk (target 101e/241mk → 0/0, 0 regressions);
  merged 74 metrics identical with or without fix (6256e / 11917mk).

## 4. tam22 `OptionButtons.cs` (a53 helper, `f2b2c0db...`)

- Baseline raw388 lines reproduce ctor assignment list; override ctor at lines
  1048-1069 restores all 20 assignments including `faceOutOffset = (-700, 0)` and
  `bodyOutOffset = (-1300, 0)` (decoded from `3291414528L`/`3298983936L`) and field
  initializer `wakeDozeRelaxation = 95f`.
- Declared-method regex compare vs `ilspy_all/OptionButtons.cs`: ILSpy 34 vs override
  30; missing only compiler-generated `MoveNext` (rewritten as C# `yield`) and 3
  display-class lambdas (inlined as lambdas); 0 extra methods, 10 HYPOTHESIS labels,
  0 active/hard markers.
