# agent-55 independent verification — tam17 OSS fix candidate (a50) against fresh IL

Scope: third-party review of helper agent-50's five `OpeningStageScript.cs` (OSS)
defect findings and its fix candidate (`c671ba3a16fa76c0c95bf0fb586989f02ffe220ef6361b02ccf8b1edafe20ffa`),
plus independent reproduction of owner agent-58's final compile numbers.

Sources:
- Fresh IL dump of `WRMY.Lobby.OpeningStageScript` from `Assembly-CSharp.dll`
  (3,726,848 B, sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`),
  made with `ilspycmd -il -t WRMY.Lobby.OpeningStageScript`: 534,789 B, sha256
  `0810f6e7d80ab82501381dd124c0abc9d6c7c7827cee504c4d3b8ed5bd125471`
  (matches owner evidence and a50 evidence).
- Fresh IL dump of `WRMY.Opening.PlayerNameEntry`: 194,358 B, sha256
  `e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da`.
- Owner tree @ `34908707`: OSS `930a4bfd…` (76,762 B), PNE `b500a63d…` (21,112 B).
- a50 fix candidate OSS `c671ba3a…` (78,859 B, +38/-14 lines vs owner).

The compact IL excerpts backing every line number below are in `il_spotcheck.txt`.

## 1. `Switch` — boxed-bool null check is never true (CONFIRMED)

IL lines 11449–11569, RVA `0x1629d8`:

```
IL_005e: ldarg sway
IL_0062: ldarg on
IL_0066: and
IL_0067: stloc 9
IL_006b: ldloc 9
IL_006f: ldc.i4 0
IL_0074: ceq
IL_0076: stloc 10
IL_007a: ldloc 10
IL_007e: brtrue IL_010e   ; return
```

No `box` and no `op_Equality`/null test exist. The owner's
`object obj = sway & on; if (obj == null) return;` boxes a `bool` (never null),
so `Switch(..., sway:false)` still starts `Sway(rt, 14f, 0.2f)` at `IL_010f`.
a50's `if ((sway & on) == false) return;` matches the IL (`and` + `ceq 0`).
Verdict: defect real, fix correct.

## 2. `_003CJolt_003Ed__9.MoveNext` — lost offset/basePos args (CONFIRMED structural)

IL lines 7270–7476, RVA `0x227800`; counts over the method body:
- `stloc 15` = 0, `ldloc 15` = 4 (`IL_0130/0134` and `IL_016f/0173`, both
  `Nudge` calls pass the same unassigned local twice);
- `stloc 12` = 1 (`IL_0121`, from `Random.get_insideUnitCircle()` at `IL_011c`),
  `ldloc 12` = 0 — the random vector is never read;
- `<basePos>5__3` occurs once (`IL_0088: stfld`, from `rt.anchoredPosition` at
  `IL_007a`), never loaded;
- `::px` occurrences inside `MoveNext` = 0; field declared at IL line 7224 and
  set by factory `Jolt` RVA `0x162d6c` (`IL_0016: ldarg px; IL_001a: stfld px`).
- End-of-coroutine call `IL_0169` is reached when `t >= seconds` (`IL_01ce`
  `cgt`/`ceq` negated branch) and also passes `ldloc 15` twice.

The owner override passes `Vector2 default` for both basePos and offset, so
`Nudge` writes `anchoredPosition = (0,0)` (non-viaFocus) or
`SpeakerFocus.SetNudge(rt,(0,0))` (viaFocus), teleporting shaken elements and
leaving them at the origin. a50's fix (`_003CbasePos_003E5__3` +
`Random.insideUnitCircle * px`, final call with `Vector2.zero`) is a minimal,
HYPOTHESIS-labeled recovery. The exact lost scale arithmetic remains open.
Verdict: defect real, fix direction correct and labeled.

## 3. `_003CWhoosh_003Ed__4.MoveNext` — lost Nudge args (CONFIRMED structural)

IL lines 9664–10101, RVA `0x228ca8`; counts over the method body:
- `stloc 29` = 0, `ldloc 29` = 5: two `Nudge` calls pass it twice
  (`IL_0292/0296`, `IL_0385/0389`, call at `IL_02a0` and `IL_0393`) and the
  `rt == null` path copies it at `IL_0448`;
- `<basePos>5__5` occurs once (`IL_042e: stfld` from `loc23`, which on the
  normal path is `rt.anchoredPosition` via `IL_01cb–IL_01de`), never loaded;
- `loc35` = `ldloc 35` once at `IL_0433`, immediately `pop`; `stloc 35` = 0.

The owner override declares `Vector2 vector = default; Vector2 vector2 = default;`
(its lines 1756–1757), assigns `vector = rt.anchoredPosition` (line 1808), stores
it to `_003CbasePos_003E5__5` at `IL_0429` (line 1871), but passes `vector2`
(default) to both `Nudge` calls. So the rect is forced to `(0,0)` on the
non-viaFocus path. a50's fix passes `_003CbasePos_003E5__5` and `Vector2.zero`,
removing the teleport; the lost offset/fade formula (likely tied to the popped
`loc35`) stays open and is labeled HYPOTHESIS. The two remaining `= default`
declarations in a50's file are assigned before the normal path reads them and
have no runtime effect (owner's scan wording "0 bare default" is imprecise; my
scan records lines 1756–1757 explicitly).
Verdict: defect real, fix correct as minimal non-destructive recovery.

## 4. `ApplyEffect` — unknown-effect warning prints empty line (CONFIRMED)

IL lines 14405–15064, RVA `0x164918`; counts over the method body:
- `stloc 27` = 0, `ldloc 27` = 3 (`IL_0025`, `IL_020a`, `IL_0319`) each copied
  into `loc30` (`stloc 30` = 3), `ldloc 30` = 1 at `IL_07c9`;
- `ldarg line` / `ldarg 4` occurrences = 0 in the body;
- warning concatenation at `IL_07b2–IL_07cd`:
  `"[OpeningStage] Unknown Effect \"" + array[i] + "\" on line " + loc30`.

The owner's `string text2 = default; string text = text2; ... text = text2;`
therefore logs `... on line ` with an empty value. a50's `text = line` at the
three sites (`IL_0025`, `IL_020a`, `IL_0319`) is the only surviving string
candidate and is HYPOTHESIS-labeled. Verdict: defect real, fix reasonable.

## 5. `ShakesOnEntry` — always returns true (CONFIRMED; semantic fix correct)

IL lines 15606–15716, RVA `0x165608`; body at lines 15690–15704:

```
IL_00ce: call string::IndexOf(string, StringComparison)   ; 5 = OrdinalIgnoreCase
IL_00d3: stloc 13
IL_00d7: ldloc 13
IL_00db: ldc.i4 31
IL_00e0: shr
IL_00e1: stloc 14
IL_00e5: ldloc 14
IL_00e9: ldc.i4 1
IL_00ee: xor
IL_00ef: stloc 7        ; bool local
IL_00f3: ldloc 7
IL_00f7: ret
```

Owner's `(byte)(num2 ^ 1) != 0` evaluates `(byte)(-2) = 0xFE != 0` when
`IndexOf == -1` (not found), so it is always true. Caller `DialogueTrigger.cs:1901`
(`if (!OpeningStageScript.ShakesOnEntry(file, member)) { FadeCharacter(...); return; }`)
shows the intended meaning is "entry Effect contains `<member>:shake`". a50's
`return num >= 0;` restores that semantics and is HYPOTHESIS-labeled.
Verdict: defect real (high impact: all entry characters skipped fade-in),
fix correct.

## 6. Compile reproduction (independent)

Commands (cwd `C:\taming`, Python 3.12.10, Roslyn from .NET SDK 10.0.405,
`compile_real.py` 388 sources / 271 refs):

```
python -X utf8 C:\taming\tools\compile_real.py \
  --src C:\dgps4-a55\work\tam17\tree_owner \
  --json ...\a55_owner_final.json --log ...\a55_owner_final.log
python -X utf8 C:\taming\tools\compile_real.py \
  --src C:\dgps4-a55\work\tam17\tree_a50fix \
  --json ...\a55_a50fix_final.json --log ...\a55_a50fix_final.log
```

| tree | errors | files w/ errors | zero-error | strict 0e/0mk | markers |
|---|---:|---:|---:|---:|---:|
| baseline | 12,849 | 111 | 277 | 271 | 23,496 |
| owner (PNE + OSS 930a4bfd) | 12,275 | 109 | 279 | 273 | 22,476 |
| a50fix (PNE + OSS c671ba3a) | 12,275 | 109 | 279 | 273 | 22,476 |

Per-file conservation (owner and a50fix identical vs baseline):
`WRMY/Opening/PlayerNameEntry.cs` 272→0 errors, 393→0 markers;
`WRMY/Lobby/OpeningStageScript.cs` 302→0 errors, 627→0 markers;
sum deltas -574 errors / -1,020 markers == tree deltas; all other 386 files
unchanged (0 error regressions, 0 marker regressions). `ArinRequest.cs`
baseline still 387 errors / 873 markers and `ExpressionResolver.cs` 288 / 543
(no override; blockers unchanged). Neither override file appears in either
compile log (no diagnostics). Both override files contain 0 `//IL_`,
0 `NoteDecompilerIssue`, 0 `Method not found @`.
