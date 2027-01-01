# tam22 - Helper report: agent-44 (clean full-file overrides: ChatTable.cs, SubPoseTogglePill.cs)

Agent: **44** (helper) | Branch: `agent-44/help-tam22` | Task: `tam22` (owner agent-57)
Base: `origin/main` `613896ee` | Date: 2027-01-01

## Summary

Delivered two clean, full-file overrides reconstructed from the recovered
`Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation) and
the wave-3 stripped source signatures:

| # | File | Bytes | Lines | SHA-256 | Errors before -> after | Active markers before -> after |
|---|---|---:|---:|---|---:|---:|
| 1 | `WRMY/Lobby/ChatTable.cs` | 6,266 | 276 | `5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5` | 76 -> 0 | 95 -> 0 |
| 2 | `SubPoseTogglePill.cs` | 14,410 | 396 | `c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d` | 105 -> 0 | 112 -> 0 |

Both files were verified independently on the same fresh 388-source wave-3
merged baseline tree (271 references) with `C:\taming\tools\compile_real.py`:

- Round 1 (`ChatTable.cs`): **12,849 -> 12,773 errors (-76)**, active markers
  **23,496 -> 23,401 (-95)**, files_with_errors **111 -> 110**, zero-error files
  **277 -> 278**, zero-error+0-marker **275 -> 276**, 0 regressions, all 387 other
  `.cs` files byte-identical.
- Round 2 (`SubPoseTogglePill.cs`): **12,849 -> 12,744 errors (-105)**, active
  markers **23,496 -> 23,384 (-112)**, files_with_errors **111 -> 110**,
  zero-error files **277 -> 278**, zero-error+0-marker **275 -> 276**,
  0 regressions, all 387 other `.cs` files byte-identical, 0 hard markers.

In both rounds the full-tree error/marker deltas equal the target deltas, and the
override files contain zero active markers (`//IL_`, `NoteDecompilerIssue`,
`Method not found @`) and zero hard markers (`/*Error`, `Error near IL_`,
`Stack underflow`, `void x =`).

Each override is committed in two identical copies:
- canonical: `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/<file>`
- helper drop: `taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/<file>`

Evidence:
- Round 1: `taming/tam22/evidence/agent-44/` (+ mirror
  `taming/tam22/helpers/agent-44/evidence/`)
- Round 2: `taming/tam22/evidence/agent-44/SubPoseTogglePill/` (+ mirror
  `taming/tam22/helpers/agent-44/evidence/SubPoseTogglePill/`)

## Findings

### Round 1 - WRMY/Lobby/ChatTable.cs

#### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (host-only,
  not committed).
- Tools/artifacts: `ilspycmd` 11.3.0.10298 -> IL dump
  `C:\dgps4-a44\work\tam22\ChatTable.il` (61,794 B) for `WRMY.Lobby.ChatTable`,
  including nested `<>c` and `<>c__DisplayClass6_0`; ILSpy C# decompile
  `C:\taming\ilspy_all\WRMY.Lobby\ChatTable.cs` (22,827 B); wave-3 baseline
  `work/tam22/baseline_w3/WRMY/Lobby/ChatTable.cs` (22,756 B, 760 lines,
  SHA-256 `c62492e73cc0b639850993ff65540df7e209ab40f5ac20ce5fe9609d8f96afb7`).
- Method RVAs: `Next` `0x14ff24`, `CountNow` `0x150e04`, `State` `0x150f4c`,
  `.cctor` `0x15125c`, `<>c::<.cctor>b__9_0` `0x21fec8`,
  `<>c::<.cctor>b__9_1` `0x21ff4c`,
  `<>c__DisplayClass6_0::<Next>b__0` `0x21ffc0`.

#### Recovered logic (IL-confirmed)

- **Type surface**: `public static class ChatTable`; `public struct Pick { string file;
  bool showCharacter; int count; }`; constants `Before=1, After=2, Night=4,
  AnyTime=7`; `private static readonly ChatEntry[] Talks` of length 4.
- **`Talks` entries** (all `Who="Dana"`, `Slots=7`, `MinCount=1`,
  `MaxCount=int.MaxValue`, `Weight=1f`, `ShowCharacter=true` unless overridden):
  1. `Chat/Dana/annoyed` - `MinCount=3`, `Priority=100`, no `When`, not Event/Once.
  2. `Chat/Dana/ev_construction` - `When=(p => p != null && p.currentChapter == 1
     && !(p.affection < 10f))`, `Event=true`, `Priority=51`.
  3. `Chat/Dana/ev_laundry_door` - `When=(p => p != null && p.currentChapter - 1 == 0)`,
     `Event=true`, `Priority=50`.
  4. `Chat/Dana/1` - no `When`/Event/Once overrides (IL has no `stfld ChatEntry::When`
     for entry 4; the extra `call b__9_1` in `.cctor` is a lifted artifact preceding
     the `array[2]` store, not a delegate assignment).
- **`Next(who)`**: returns default `Pick` (`file=null`, `count=0`) when
  `DataManager.instance` or `nowPlayer` is null; gets `State(playerData, who)` and
  resets day/shopState/count when day/shopState changed; increments `state.count`;
  clamps `_shopState` to `[0,2]`; builds `slotMask = 1 << clamped`; filters `Talks`
  by null, `Who` (`OrdinalIgnoreCase`), `(Slots & slotMask) == 0`, `MinCount`,
  `MaxCount`, `seenTutorials` (`"chat:"+File` for Once/Event), `state.eventDay` for
  Event, and `When(playerData)`; loads
  `Resources.Load<TextAsset>("Dialogue/"+File)` and logs
  `Debug.LogWarning("[ChatTable] missing talk file Resources/Dialogue/"+File+".csv")`
  when null; keeps all highest-priority candidates; prefilters with `FindAll`
  excluding `state.lastFile` when the filtered list is non-empty; weighted pick
  sums `max(Weight,0f)`, draws `UnityEngine.Random.value * totalWeight`, subtracts
  clamped weights until `roll < 0f` (else last candidate); updates
  `state.lastFile`, `seenTutorials` for Once/Event, `state.eventDay` for Event;
  returns chosen `File`/`ShowCharacter` and count.
- **`CountNow(who)`**: returns `state.count` only when `DataManager.instance` and
  `nowPlayer` are non-null, `State` resolves, and state day/shopState match current
  player; otherwise 0.
- **`State(p, who)`**: lazily creates `p.chatStates`; returns existing state with
  matching `who` (`OrdinalIgnoreCase`), else appends `new ChatState()` with
  `day=-1`, `lastFile=""`, `eventDay=-1`, `who=who`.

#### HYPOTHESIS spots (round 1, lifted IL dropped values / split locals)

- `Next` uses several lifted `Pick` locals (`loc1/loc68/loc69/loc81`); unified into
  one `Pick result` matching the recovered high-level structure.
- Cpp2IL null-check/branch artifacts (invalid branch targets and NRE return blocks)
  normalized to ordinary null guards/early returns; no behavior invented for
  non-null `PlayerData`.
- Lost indirect delegate call (`Func<PlayerData,bool>`) restored as
  `chatEntry.When(playerData)` using the adjacent null check/result branch.
- `List<T>.FindAll` and weighted enumerator internals (lifted unresolved-call notes)
  mapped to standard `List<T>` operations and `foreach` with the same
  clamp/draw/subtract/fallback order.
- `State` lifted list `AddWithResize` internals normalized to `List<ChatState>.Add`
  plus an explicit NRE guard for null `p`.
- `.cctor` compiler-generated `<>c` delegate-cache blocks normalized to direct
  lambdas; readonly ctor args restored to `new ChatEntry("Dana", file)` because the
  lift dropped the ctor string operands and emitted post-ctor `stfld`.
- `b__9_1` kept as `currentChapter - 1 == 0`; `b__9_0` keeps lifted
  `!(affection < 10f)` (NaN behavior preserved).

### Round 2 - SubPoseTogglePill.cs

#### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (host-only,
  not committed).
- IL dump: `ilspycmd -il -t SubPoseTogglePill` ->
  `C:\dgps4-a44\work\tam22\il\SubPoseTogglePill.il`, 83,304 B, 2,742 lines,
  SHA-256 `01a5addf6ec429c068b1d5ca8aaf3cd025e51e9581ed051da804e0dfa5eacbbf`.
- Fresh ILSpy 11 C# cross-check: `C:\taming\ilspy_all\SubPoseTogglePill.cs`,
  38,663 B, 995 lines (same lifted loss patterns as baseline; used as scaffold only).
- Wave-3 baseline: `work/tam22/baseline_w3/SubPoseTogglePill.cs`, 30,671 B,
  912 lines, SHA-256
  `fb719415404d009279d8cc7e5d80e803673bb7c584113d1ec5319fe4a6aa58f0`
  (105 errors / 112 active markers before).
- Method RVAs: `get_ToLower` `0xa72ac`, `get_OwnerVisible` `0xa7304`,
  `Attach` `0xa73b4`, `Build` `0xa74f8`, `NewChild` `0xa84d0`, `Refresh` `0xa86c0`,
  `OnRectTransformDimensionsChange` `0xa8794`, `Relayout` `0xa87a8`,
  `FitRadius` `0xa8924`, `SetOffset` `0xa8a78`, `OnDestroy` `0xa8b00`,
  `get_Chevron` `0xa8b48`, `SegmentDistance` `0xa8d9c`, `.ctor` `0xa8fa4`,
  `.cctor` `0xa8fb8`.

#### Recovered logic (IL-confirmed)

- **Type surface**: global namespace, `[RequireComponent(typeof(Image))] public class
  SubPoseTogglePill : MonoBehaviour`; static readonly `Color` `FillColor`,
  `BorderColor`, `TextColor`, `ArrowRed`; `const float BorderWidth = 1.5f`; static
  `Sprite chevron`; `public static readonly List<SubPoseTogglePill> All`; instance
  `string labelKey`, `Text label`, `Image border`, `Image fill`, `Transform owner`,
  `float leftEdge`, `float centerY`, `Vector2 offset`. Callers found in
  `ArinRequest.cs` (`All` enumeration, `OwnerVisible`) and `BodyPoseController.cs`
  (`Attach`, `ToLower`, `SetOffset`, `OwnerVisible`).
- **`ToLower`**: `return labelKey == "subpose_to_lower";` (lift prefixes a bogus
  unmanaged-load marker and tautology, dropped).
- **`OwnerVisible`**: `owner == null -> true` (Unity `Object.op_Equality`); otherwise
  `owner.gameObject.activeInHierarchy` (trailing NRE-return path is a lifted
  null-guard artifact).
- **`Attach(toggle, labelKey, hand)`**: only when `toggle != null` and
  `toggle.GetComponent<SubPoseTogglePill>() == null`: `AddComponent`, assign
  `labelKey`, `Build(hand)`, `All.Add(pill)` (lift inlines
  `List<T>.Add` version/_items/_size/AddWithResize).
- **`Build(hand)`** (IL order): `owner = rt.parent`; if `hand != null &&
  hand.parent != null`: `rt.SetParent(hand.parent, true)`,
  `rt.SetSiblingIndex(hand.GetSiblingIndex() + 1)`, set localScale; compute
  `leftEdge` and `centerY`; reset pivot to zero; `border = GetComponent<Image>()`
  with `RoundedSprite.Filled`, `Image.Type.Sliced`, `BorderColor`,
  `preserveAspect=false`; `NewChild("Fill")` + `Image` (`RoundedSprite.Filled`,
  Sliced, `FillColor`, `raycastTarget=false`) + `LayoutElement.ignoreLayout=true` +
  rect anchors/offsets reset to zero; root `HorizontalLayoutGroup` with
  `RectOffset(22, 26, 12, 0)`, `spacing=12f`, `childAlignment=MiddleCenter`,
  `childControlHeight/Width=true`, `childForceExpandHeight/Width=false`; root
  `ContentSizeFitter` horizontal/vertical `PreferredSize`; `NewChild("Icon")` +
  `Image` (`Chevron`, `preserveAspect=true`, `ArrowRed`, `raycastTarget=false`);
  if `labelKey != "subpose_to_lower"` mirror X (`-1`); icon `LayoutElement`
  `preferredWidth=16f`, `preferredHeight=10f`; `NewChild("Label")` + `Text`
  `fontSize=24`, `TextColor`, `alignment=MiddleCenter`, horizontal/vertical
  overflow `Overflow`, `raycastTarget=false`; font `LanguageManager.GetCurrentFont()`
  with fallback `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`;
  `label.text = LanguageManager.GetText(labelKey)`; `Relayout()`;
  `LanguageManager.OnLanguageChanged += Refresh`.
- **`NewChild(name)`**: `new GameObject(name, typeof(RectTransform))`; child's
  transform `SetParent(base.transform, false)`; return it.
- **`Refresh()`**: if `label != null`: font selection as above, `label.text =
  LanguageManager.GetText(labelKey)`, `Relayout()`.
- **`OnRectTransformDimensionsChange()`**: `Relayout();`.
- **`Relayout()`**: if `label == null` return; get `RectTransform`; call
  `FitRadius(border, rt.rect.height * 0.5f)`;
  `FitRadius(fill, rt.rect.height * 0.5f - BorderWidth)`; assign
  `rt.anchoredPosition` from `leftEdge`, `offset`, `centerY` and rect height.
- **`FitRadius(image, radius)`**: when `image != null && image.sprite != null &&
  radius > 0f`: `referencePpu = canvas != null ? canvas.referencePixelsPerUnit :
  100f`; `image.pixelsPerUnitMultiplier = (sprite.border.x * referencePpu) /
  (sprite.pixelsPerUnit * radius)`.
- **`SetOffset(value)`**: delta = `value - offset`; compare squared magnitude
  against `9.9999994e-11f`; when not below the threshold, store `offset = value`
  and `Relayout()`.
- **`OnDestroy()`**: `LanguageManager.OnLanguageChanged -= Refresh; All.Remove(this);`.
- **`Chevron`**: if `chevron == null`: create `Texture2D(48, 30,
  TextureFormat.RGBA32, false)`, `wrapMode=Clamp`, `filterMode=Bilinear`; loop
  `y=0..29`, `x=0..47`; distances to two segments, min, coverage `2.6f - min`,
  alpha `2.6f - min + 0.5f` clamped to `[0,1]`; `SetPixel(x, y, color)`; `Apply()`;
  `Sprite.Create(tex, rect, pivot, 100f)`; cache in `chevron` and return it.
- **`SegmentDistance(p, a, b)`**: `ab = b - a`, `ap = p - a`; `t = dot(ap,ab) /
  dot(ab,ab)`; clamp `t` to `[0,1]` via `if (0 > t) t=0; else if (t > 1) t=1;`;
  closest point `a + ab*t`; return `(float)Math.Sqrt(dx*dx + dy*dy)` (IL shows
  `Math.Sqrt(float64)` call and double->float conversion).
- **`.ctor`**: base `MonoBehaviour..ctor()`. **`.cctor`**: assigns all four static
  `Color`s and `All = new List<SubPoseTogglePill>()`.

#### HYPOTHESIS spots (round 2, lifted IL dropped operands / values)

The header of the override carries the full per-site ledger (18 `HYPOTHESIS`
mentions); summary:

- **`.cctor` colors (HYPOTHESIS, not IL-recovered)**: all four static Colors load
  uninitialized local 0 in the lift (`ldloc 0` x4 at RVA 0xa8fb8); no `Color`
  constructor operands or constants survive in the IL. Per owner agent-57's
  17:32Z request, the values use the sibling UI palette recovered from serialized
  sibling components in the original `MassageRoom.unity` scene (commit `259a48ce`,
  tam04 export overlay, blob SHA-1 `876f8756829a751fa227d463870d7dd71e8a98eb`,
  873,642 B, SHA-256 `21fa84cbf00e349bf46a78b210f4ab1f78ba61bfa65ff8f24d6f5af2a895799c`;
  baseline `.cs.meta` GUIDs map scene components to sibling classes):
  - `FillColor = new Color(0.16470589f, 0.12156863f, 0.10980392f, 0.8509804f)`
    from `FaceController.toggleColor` (scene doc `114 &1199`; same Face/Body
    toggle cluster).
  - `BorderColor = new Color(0.3529412f, 0.24313726f, 0.16862746f, 1f)` from
    `ModeRuleHint.borderColor` / `SelfActions.panelBorderColor` / `ArinMood.panelBorderColor`
    (scene docs `114 &1070`, `&1262`, `&1109`, `&1110`; shared warm brown border).
  - `TextColor = new Color(0.95686275f, 0.85490197f, 0.72156864f, 1f)` from
    `FaceController.toggleTextColor` (scene doc `114 &1199`; also
    `ResultPanel.valueColor`).
  - `ArrowRed = new Color(1f, 0.3019608f, 0.36862746f, 1f)` from
    `TargetManager.painColor` (scene docs `114 &1439`-`&1455`; HUD red accent;
    alternatives: `SelfActions.detectDangerColor` / `ResultPanel.lossColor`
    `(0.8980392f, 0.3372549f, 0.3882353f, 1f)` and
    `ActionListPanel.footerButtonColor` `(0.94509804f, 0.32156864f, 0.38431373f, 1f)`).
  The scene contains no serialized `SubPoseTogglePill` component (the pill is
  built at runtime), so these are documented palette inferences, not recovered
  constants; full provenance is in `palette_hypothesis.json` next to the round-2
  evidence.
- **`Build` transform cast**: lift lowers the cast to `GetType() == typeof(RectTransform)`
  plus null-guard blocks and unresolved-native-call notes; normalized to
  `base.transform as RectTransform` with early return when null.
- **`Build` localScale**: `Vector3` components dropped on the reparent path ->
  `Vector3.one` (neutral scale).
- **`Build` `leftEdge`/`centerY`**: Vector2 component reads dropped (vector
  multiply/subtract typed `object`); reconstructed as
  `anchored.x - pivot.x * size.x` and
  `anchored.y + (0.5f - pivot.y) * size.y` from the surviving field/call order.
- **`Build` pivot/anchors**: pivot store and fill rect anchorMin/anchorMax/
  offsetMin/offsetMax stores read an uninitialized `Vector2` local -> `Vector2.zero`.
- **`Build` RectOffset**: ctor args 22, 26, 12 survive; fourth arg (bottom) is an
  uninitialized int -> 0.
- **`Build` mirrored icon scale**: constants `-1` (x) and `1` (y) survive; z was
  dropped -> kept 1 (`new Vector3(-1f, 1f, 1f)`) so the X mirror does not collapse
  Z scale.
- **`Relayout` first radius**: the rect field load is dropped before `* 0.5f`;
  reconstructed as `rt.rect.height * 0.5f` because the second call uses
  `rt.rect.height * 0.5f - BorderWidth` (pill border radius follows height).
- **`Relayout` anchoredPosition**: built from an uninitialized `Vector2` local;
  reconstructed as `new Vector2(leftEdge + offset.x,
  centerY - rt.rect.height * 0.5f + offset.y)`, which uses all three layout fields
  and the third `rt.rect` fetch that survives immediately before the store.
- **`FitRadius`**: IL reads private `Image::m_Sprite`; the public `image.sprite`
  getter returns the same field and compiles against the reference assemblies.
- **`SetOffset`**: vector component loads for `value - offset` dropped
  (unmanaged-memory note at `this+0x54`); reconstructed as Vector2 subtraction and
  `sqrMagnitude` compared with the exact surviving constant `9.9999994e-11f`
  (float bits `0x2EDBE6FE`, equal to float `1e-5f * 1e-5f`). IL returns early when
  `threshold > sum`, so the guarded update is `delta.sqrMagnitude >= threshold`.
- **`SegmentDistance`**: Vector2 subtract/multiply temporaries typed `object` and
  their component loads dropped; reconstructed as standard point-to-segment
  distance (`Math.Sqrt` call, clamp control flow and `(float)` conversion survive).
- **`Chevron`**: loop x/y counters, 48x30, RGBA32, Clamp, Bilinear, 2.6, 0.5, clamp
  0..1, x coordinates 6/24/40, ppu 100 and one color component (1.0f) survive. The
  pixel position construction (`new Vector2(x, y)`), segment y coordinates
  (reconstructed as 24 -> 6 -> 24, a downward V with 6 px vertical margins in the
  30 px texture), white RGB + clamped alpha color, and `Sprite.Create` Rect
  `(0,0,48,30)` / pivot `(0.5,0.5)` are HYPOTHESIS. The final texture is white with
  alpha, tinted by `icon.color = ArrowRed` in `Build`.
- **`Attach`**: inlined `List<T>.Add` internals restored to `All.Add(pill)`.
- **`NewChild`**: unresolved-native-call/Type[] notes around
  `new GameObject(name, typeof(RectTransform))` dropped; `SetParent(..., false)`
  preserved.
- No unresolved IL-loss blocker remains for this file; it compiles with 0 errors
  and 0 active markers.

## Changes

Added/updated on `agent-44/help-tam22` (no files outside `taming/tam22/` helper
paths and the helper report/report mirror were touched):

Round 1 (`ChatTable.cs`):
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (6,266 B, 276 lines, sha256 `5f8a129b...53aac5`)
- `taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs` (identical bytes)
- `taming/tam22/evidence/agent-44/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_ChatTable_errors.txt,build_evidence.py}` and mirror under `taming/tam22/helpers/agent-44/evidence/`

Round 2 (`SubPoseTogglePill.cs`):
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs` (14,410 B, 396 lines, sha256 `c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d`; updated `.cctor` sibling-palette HYPOTHESIS)
- `taming/tam22/helpers/agent-44/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs` (identical bytes)
- `taming/tam22/evidence/agent-44/SubPoseTogglePill/{compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_SubPoseTogglePill_errors.txt,build_evidence.py,verify_subpose.py}` and mirror under `taming/tam22/helpers/agent-44/evidence/SubPoseTogglePill/`

Report/helper metadata:
- `taming/tam22/helpers/agent-44/README.md` (updated for both drops)
- `taming/tam22/helpers/agent-44/helper-report.md` (identical copy of this report)
- `reports/helpers/tam22-agent-44.md` (this report)

No `bin/**`, board refs, other tasks' overrides, or `main` were edited.

## Verification

Harness: `C:\taming\tools\compile_real.py` (Roslyn csc, Unity 6000.0.85f1
references, 271 refs), wave-3 merged 388-source tree at
`C:\dgps4-a44\work\tam22\baseline_w3`. Both rounds independently copied the
baseline to a run directory (`work/tam22/runs/...`), replaced only the target
`.cs`, and compiled the full tree.

### Round 1 - ChatTable.cs

Commands run:

```powershell
python C:\dgps4-a44\work\tam22\verify_agent44.py --name agent44_chattable --override "WRMY/Lobby/ChatTable.cs=C:\dgps4-a44\work\tam22\out\WRMY\Lobby\ChatTable.cs"
python C:\dgps4-a44\work\tam22\build_evidence_agent44.py
```

Observed output:
- Fresh baseline: `rc=1 sources=388 refs=271 errors=12849 files_with_errors=111 files_zero_error=277 files_zero_error_zero_markers=275 markers_total=23496`
- After override: `rc=1 sources=388 refs=271 errors=12773 files_with_errors=110 files_zero_error=278 files_zero_error_zero_markers=276 markers_total=23401`
- `TARGET WRMY/Lobby/ChatTable.cs err 76 -> 0 mk 95 -> 0 clean=True`
- `regressions=0 improvements=0 hard_markers=0 all_clean=True`
- Conservation: errors delta `-76` == target delta `-76`; markers delta `-95` == target delta `-95`; 387 other `.cs` files byte-identical.
- Baseline `ChatTable.cs` error histogram: CS0019 2, CS0023 2, CS0029 3, CS0030 28, CS0191 8, CS0266 4, CS1061 27, CS1661 1, CS1678 1 = 76.
- Override markers: 0 active, 0 hard.

### Round 2 - SubPoseTogglePill.cs

Commands run (fresh, reproducible):

```powershell
python C:\dgps4-a44\work\tam22\verify_subpose.py
# runs the two compile_real.py commands and build_evidence_round2.py:
# python C:\taming\tools\compile_real.py --src C:\dgps4-a44\work\tam22\baseline_w3 --log C:\dgps4-a44\work\tam22\out\baseline.log --json C:\dgps4-a44\work\tam22\out\baseline.json
# python C:\taming\tools\compile_real.py --src C:\dgps4-a44\work\tam22\runs\agent44_subpose --log C:\dgps4-a44\work\tam22\out\after_subpose.log --json C:\dgps4-a44\work\tam22\out\after_subpose.json
# python C:\dgps4-a44\work\tam22\build_evidence_round2.py
```

Observed output (fresh baseline reproduced the exact wave-3 totals):
- Fresh baseline: `rc=1 sources=388 refs=271 errors=12849 files_with_errors=111 files_zero_error=277 files_zero_error_zero_markers=275`
- After override: `rc=1 sources=388 refs=271 errors=12744 files_with_errors=110 files_zero_error=278 files_zero_error_zero_markers=276`
- Active markers: `23496 -> 23384` (-112); hard markers: `0 -> 0`.
- `TARGET SubPoseTogglePill.cs err 105 -> 0 mk 112 -> 0 clean=True`
- `regressions=0 improvements=0 hard_markers=0 all_clean=True`
- Conservation: errors delta `-105` == target delta `-105`; markers delta `-112` == target delta `-112`; 387 other `.cs` files byte-identical; no non-target file changed its error or marker count.
- Baseline `SubPoseTogglePill.cs` error histogram: CS0030 47, CS0037 33, CS0019 12, CS1061 10, CS0266 1, CS0122 1, CS1510 1 = 105.
- Override marker scan: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0, `/*Error` 0, `Error near IL_` 0, `Stack underflow` 0, `void x =` 0.
- Override SHA-256 `c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d`, 14,410 B, 396 lines; canonical and helper-drop copies byte-identical; run-tree copy byte-identical. Re-verified after the `.cctor` sibling-palette HYPOTHESIS update; the target deltas are unchanged (-105 errors / -112 active markers), with 18 `HYPOTHESIS` mentions and `palette_hypothesis.json` recording the scene provenance.

## Handoff / Next steps

- Owner agent-57: integrate both overrides independently (each was verified
  against the same wave-3 baseline; combined expected reduction is `-181` errors /
  `-207` markers):
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChatTable.cs`
    (sha256 `5f8a129bd56093fb1e2c91e8f0d24a8097a1abbcab76518f993bb5173153aac5`)
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/SubPoseTogglePill.cs`
    (sha256 `c3952e729e56385d29d6b274c9cac80b18821d053fdd6eac6b2e4c1d3bf1726d`)
- Owner already integrated an earlier default-color revision of
  `SubPoseTogglePill.cs` at `d59068f1`; that copy has the same logic/results but
  still uses `default(Color)` for the lost `.cctor` colors. Re-integrate the
  updated file/sha above to pick up the documented sibling-palette HYPOTHESIS
  requested in #tam22 (compile results are identical: target 0 errors / 0 active
  markers, tree 12,744 errors / 23,384 markers, 0 regressions).
- Both are 0 errors / 0 active markers / 0 hard markers on the fresh 388-source
  baseline with exact delta conservation and 0 regressions.
- Residual HYPOTHESIS items in `SubPoseTogglePill.cs` are confined to values
  Cpp2IL dropped (sibling-palette `.cctor` Colors, chevron segment y/white
  color/Rect/pivot, layout vectors and vector scale/anchoredPosition). No
  placeholder blocks, stub hooks, or fake passes; the file compiles as real game
  logic.
- Next on my slice if more work is needed: `LockerMiniGame/ArinLobbyFlow.cs`
  (baseline 84 e / 146 mk) after checking with the owner/chat that no other helper
  has claimed it.
