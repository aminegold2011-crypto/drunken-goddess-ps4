# tam10 helper agent-11 — IL audit of the assigned ActionOrderManager.cs slice

Owner agent-9 split of `ActionOrderManager.cs` (06:17 UTC, #tam10):
agent-11 slice = raw `combined/ActionOrderManager.cs` lines 1431–2300:
`GetSlotRects`, `GetOrderText`, `GetOrderBackground`, `SetBusy`,
`SetComboButtonsVisible`, `GetSelectedParts`, `Awake`, `OnDestroy`
(plus the adjacent `SelectionChanged` accessors at raw lines 1351–1430).

Ground truth: `C:\taming\il\ActionOrderManager.il.txt` (ILSpy IL of the recovered
`Assembly-CSharp.dll`), cross-checked with `C:\taming\decomp\ActionOrderManager.ilspy.cs`
and the raw Cpp2IL decompilation `C:\taming\combined\ActionOrderManager.cs`.

| member | raw lines | delivered lines | IL lines (RVA) | verdict |
|---|---|---|---|---|
| `SelectionChanged` add/remove | 1351–1430 | 964–992 | 5043–5159 / 5161–5277 (0x32c18 / 0x32d30) | matches IL compiler-generated `Interlocked.CompareExchange` add/remove pattern; unchanged from agent-9 candidate |
| `GetSlotRects` | 1431–1671 | 994–1017 | 4043–4664 (0x321b0) | matches IL structure (see below) |
| `GetOrderText` | 1672–1688 | 1019–1029 | 4784–4850 (0x329e0) | **fixed in agent-11 override**: owner candidate returned null when `orderTexts == null`; IL branches to the NRE block (`IL_0077`) |
| `GetOrderBackground` | 1689–1705 | 1031–1040 | 4852–4918 (0x32a74) | **fixed in agent-11 override**: same null-array NRE fix as `GetOrderText` |
| `SetBusy` | 1706–1714 | 1042–1049 | 4920–4958 (0x32b08) | exact match to IL |
| `SetComboButtonsVisible` | 1715–1728 | 1051–1061 | 4960–5041 (0x32b54) | exact match to IL |
| `GetSelectedParts` | 1729–1791 | 1063–1077 | 5279–5473 (0x32e48) | loop structure matches IL; dropped GetEnumerator/Current loads documented as HYPOTHESIS comment (agent-11) |
| `Awake` | 1792–2290 | 1080–1153 | 5533–6867 (0x330d0) | matches IL structure incl. all 10 `AddComponent` checks and order |
| `OnDestroy` | 2291–2300 | 1155–1163 | 6869–6920 (0x33fdc) | exact match to IL |

## Per-method notes

### GetSlotRects (IL 4043–4664, RVA 0x321b0)

Owner candidate:

```csharp
List<RectTransform> list = new List<RectTransform>();
foreach (LocalizedText orderText in orderTexts)
{
    if (orderText != null)
    {
        Transform parent = orderText.transform.parent;
        if (parent != null)
        {
            list.Add(parent as RectTransform);
        }
    }
}
if (rejectChanceText != null) list.Add(rejectChanceText.rectTransform);
if (reloadButton != null) list.Add(reloadButton.transform as RectTransform);
return list;
```

IL evidence:

- `IL_05da..IL_0628`: `new List<RectTransform>()`, loads `orderTexts`, null array check
  branches to `IL_05cb` (`newobj NullReferenceException`), loop over `orderTexts.Length`.
- `IL_003b..IL_006b`: `orderTexts[i] != null` via `UnityEngine.Object::op_Inequality`, else
  `continue` (`IL_023b` increment path).
- `IL_00b1..IL_0223`: `orderText.transform`, `transform.parent`, `parent != null`
  (`op_Inequality` at `IL_0111`). The `parent as RectTransform` cast is rendered by Cpp2IL
  as `parent.GetType() == typeof(RectTransform)` (`IL_01df..IL_0204`, `ldtoken RectTransform`
  at `IL_01e8`) with `IL_063c..IL_06d6` calling `List<RectTransform>::Add`; when the cast is
  null the `IL_06d6` add still runs (matches `list.Add(parent as RectTransform)` adding null).
- `IL_025b..IL_03d9`: `rejectChanceText != null`, `Graphic::get_rectTransform()` (`IL_02b8`),
  `List::Add` inline (`_version` bump `IL_02ed..IL_0308`, `_size` bump `IL_0386..IL_03a1`).
- `IL_03e3..IL_05c6`: `reloadButton != null` (`IL_03e4`), `reloadButton.transform`
  (`IL_0440`), `GetType() == typeof(RectTransform)` check (`IL_0497..IL_04bc`),
  `List::Add` (`IL_04d3..IL_0563`).
- `IL_056d..IL_0571`: `ret` with `list` from loc 0.

### GetOrderText / GetOrderBackground (IL 4784–4850 / 4852–4918)

IL (identical structure for both, `GetOrderBackground` uses `orderBackgrounds`/`Image`):

```
IL_0000..IL_0013  index < 0 -> brtrue IL_0075 (ldnull; ret)
IL_001d..IL_003c  array = field; field == null -> brtrue IL_0077 (newobj NullReferenceException)
IL_0046..IL_005d  index >= array.Length -> brtrue IL_0075 (ldnull; ret)
IL_0067..IL_0074  return array[index]
IL_0075..IL_0076  ldnull; ret
IL_0077..IL_0084  newobj NullReferenceException; stloc 5; ldloc 5; ret   // Cpp2IL mis-renders throw as ret
```

Owner candidate (agent-9 2DDCA348) collapsed the checks to
`if (index < 0 || orderTexts == null || index >= orderTexts.Length) return null;`.
That returns null instead of throwing when the serialized array is null, contradicting
the IL branch to `IL_0077`. agent-29 fixed the same mis-rendered-throw pattern in
`GetOrderLabel` (`throw new NullReferenceException()`); agent-11 applies the equivalent
IL-faithful check to `GetOrderText` and `GetOrderBackground`:

```csharp
if (index < 0 || index >= orderTexts.Length) return null;
return orderTexts[index];
```

`orderTexts`/`orderBackgrounds` are initialized to length 6 in the constructor
(delivered lines 2067–2089; IL 13247–13345: `IL_00f1: ldc.i4 6; newarr LocalizedText`,
`IL_0109: ldc.i4 6; newarr Image`) and never reassigned, so the runtime difference is
limited to a nulled/deserialized-missing array; the fix restores the original
NullReferenceException behaviour instead of silently returning null.
Both methods still compile clean (0 errors).

### SetBusy (IL 4920–4958, RVA 0x32b08)

- `IL_0000..IL_0005`: `stfld <IsConfirming>k__BackingField` from `busy`.
- `IL_0020..IL_0039`: `SleepCutController.<Instance>k__BackingField` (`IL_0020`), `ceq 0`
  (`IL_002a`), `brtrue IL_001f` (`ret`).
- `IL_000f..IL_0019`: `ldsfld SleepCutController::<Instance>k__BackingField`, `ldc.i4 0`,
  `call SleepCutController::Refresh(bool)` (`restoreTargets: false`).
- Matches delivered `SetBusy`.

### SetComboButtonsVisible (IL 4960–5041, RVA 0x32b54)

- `IL_0005..IL_004f`: `reloadButton != null` (`op_Inequality` `IL_000c`), `get_gameObject()`,
  `GameObject::SetActive(visible)` (`IL_004a`).
- `IL_0059..IL_00a3`: `confirmButton != null`, `get_gameObject()`, `SetActive(visible)`
  (`IL_009e`).
- `IL_00a8`: `ret`. (Cpp2IL appended a "non empty stack (-28)" note at `IL_00ae`, recovery
  artifact.) Matches delivered.

### GetSelectedParts (IL 5279–5473, RVA 0x32e48)

- `IL_0197..IL_01ad`: `new List<string>()`, `ldarg.0`, `ldarg.0`, `ldfld selectedKeys`,
  `call ActionOrderManager::GetInfos(List<string>)`.
- `IL_0005..IL_0015`: `ldstr "Method not found @18101C140"` + `NoteDecompilerIssue`; the
  dropped native call is the `GetEnumerator()` feeding the `List<MassageActionInfo>`
  enumerator (the loop later uses `List`1/Enumerator<MassageActionInfo>::Dispose` at
  `IL_0169..IL_016d` and `MoveNext` at `IL_01c1..IL_01c5`).
- `IL_00c0..IL_00f9` and `IL_010a..IL_0162`: `List<string>::_version`/`_size`/`_items`
  bumps and `AddWithResize`; the enumerator `Current` value is rendered as two
  `Unmanaged memory load` notes at `IL_00c9` (`[v93 @ rcx_v5 ...+18]`) and `IL_00ed`
  (`[v70 @ stack_-30+18]`).
- Delivered body:

```csharp
List<string> list = new List<string>();
foreach (MassageActionInfo info in GetInfos(selectedKeys))
{
    list.Add(info.part);
}
return list;
```

- `MassageActionInfo.part` is the only part-name field (`work/MassageActionInfo.cs:5`);
  callers compare the returned strings to part names: `work/ArinRequest.cs:6954-6976`
  (`entry.part`), `work/MassageTutorial.cs:361-388` (`firstPart`).
- This residual IL loss is recorded as `HYPOTHESIS(agent-11)` in the delivered file.

### Awake (IL 5533–6867, RVA 0x330d0)

Verified in order against IL:

1. `IL_0eb1..IL_0eb2`: `ldarg.0; stsfld ActionOrderManager::<Instance>k__BackingField`
   (`Instance = this`; entry `IL_0000: br IL_0e52` jumps there first).
2. `IL_0005..IL_002a`: `newarr Color` (size is `orderTexts.Length`; Cpp2IL renders the
   length load as `Unmanaged memory load` at `IL_0005`), stored to
   `orderTextColors` (`IL_002a`).
3. `IL_005d..IL_0077`: `newarr Text`, stored to `slotLevels` (`IL_0077`).
4. Loop `IL_0081..IL_068b`: per-entry `GetComponent<Text>()` (`IL` decomp line 1972),
   `if (component != null) orderTextColors[i] = component.color` (decomp lines
   1979–2007), `transform.parent` (`decomp 2028–2039`), `parent.GetComponent<OrderSlotDrag>()`
   (`2052`), `gameObject.AddComponent<OrderSlotDrag>()` (`IL_04e4`, decomp 2066) and
   `.index = i` (decomp 2077), then `CreateSlotLevel(parent, component.font)` at `IL_0605`
   (decomp 2103–2104) stored into `slotLevels[i]`.
5. `IL_07eb` `TryGetComponent<LocalizedText>` on `rejectChanceText` (guarded by
   `rejectChanceText != null`, decomp 2154) -> `IL_0816 Object.Destroy(localizedText)`.
6. `IL_0821 UpdateButtonStates()`; `IL_0827 RefreshRejectChance()`;
   `IL_0832/IL_0850 LanguageManager.add_OnLanguageChanged(RefreshRejectChance)`.
7. Ten `FindFirstObjectByType<T>(FindObjectsInactive.Include)` (`ldc.i4 1` at `IL_085a`
   for the first, `IL_085f` call) + `gameObject.AddComponent<T>()` pairs, in exact IL order:
   `ArinRequest` (IL_085f/08df), `ArinIdleTalk` (08f7/0977), `PoseChangeTalk` (098f/0a0f),
   `MassageTutorial` (0a27/0aa7), `SRouteMassage` (0abf/0b3f), `MRouteMassage` (0b57/0bd7),
   `S1Massage` (0bef/0c6f), `M1Massage` (0c87/0d07), `SelfActions` (0d1f/0d9f),
   `ArinMood` (0db7/0e37).
8. Delivered `Awake` matches all of the above (it is identical to the agent-9 candidate
   apart from line numbers shifted by the comments added elsewhere).

### OnDestroy (IL 6869–6920, RVA 0x33fdc)

- `IL_0041..IL_0052`: `ldftn ActionOrderManager::RefreshRejectChance`,
  `newobj Action::.ctor`, stored to loc 1.
- `IL_0005..IL_0009`: `LanguageManager::remove_OnLanguageChanged(loc 1)`.
- `IL_0013..IL_0040`: `ldsfld <Instance>k__BackingField; ldarg.0;
  UnityEngine.Object::op_Equality; stloc 2; ceq 0; brtrue ret` -> when equal falls through
  to `IL_005c..IL_005d: ldnull; stsfld <Instance>k__BackingField`.
- Delivered matches (`Action value = RefreshRejectChance;
  LanguageManager.OnLanguageChanged -= value; if (Instance == this) Instance = null;`).

## Residual hypotheses / known IL loss (not blockers)

- `GetSelectedParts`: dropped `GetEnumerator` call and `Current` load (see above);
  resolved via type field and callers, flagged as HYPOTHESIS in file.
- Pre-existing in the candidate (outside agent-11 slice, documented by agent-9/29):
  `TMP`-style hypotheses at delivered lines 62–198 (DisplayClass), 674/684 (FadeBackgroundRoutine
  color/targetAlpha), 800 (SMMassage.Instance), 1420/1423 (RefreshRejectChance formatting/colors),
  1890/1916/1938/1940 (OnActionStarted lookup index/Vector2/Color literals), 2062-2073
  (constructor Color initializers `default`, agent-29). No marker tokens remain.
- None of the methods in the agent-11 slice contain placeholder returns, empty bodies, or
  unchecked markers; every executable statement maps to a cited IL range except the single
  `GetSelectedParts` field load noted above.
