# tam10 / agent-34 — MTimingBar.cs reconstruction notes

Scope: only `Assets/Scripts/Assembly-CSharp/MTimingBar.cs` was edited (own copy
`C:\taming\sub_a34` of `C:\taming\work`). No other tree file was modified.

Ground truth used:
- `C:\taming\il\MTimingBar.il.txt` (4921 lines): ILSpy IL disassembly of the recovered
  `Assembly-CSharp.dll` (recovered IL; Cpp2IL has damaged/incomplete expression IL).
- `C:\taming\decomp\MTimingBar.ilspy.cs`: ILSpy C# decompilation of the same DLL.
- Source/IL cross-checks: `MRouteMassage.cs`, `RoundedSprite.cs`, `Letterbox16x9.cs`,
  `LanguageManager.cs`, and the clean `GaugeBar.cs` / `SMChoiceIcon.cs`.

Result: **278 errors / 357 markers → 0 errors / 0 active markers** in MTimingBar.cs,
no regressions in the other 387 files (see `before.json`, `after.json`,
`compile_excerpt.txt`, `MANIFEST.json`).

## 1. Recovered structure (IL-backed)

- `public class MTimingBar : MonoBehaviour` — `.class` lines 2-4.
- `public struct Zone { float start; float end; Color color; string labelKey; }` —
  sequential sealed value type, fields lines 6-15.
- Nested `[CompilerGenerated] private sealed class '<Run>d__17'` implementing
  `IEnumerator<object>, IEnumerator, IDisposable` — lines 17-22; fields lines 27-41:
  `<>1__state`, `<>2__current`, public `<>4__this`, `titleKey`, `zones`, `speed`,
  `speedVariance`, and private `width/inset/sweep/forward/sweepSpeed/hit/baseColor/f`
  (`<hit>5__7` confirmed at line 39; not `<hit>7__7>`).
- `[IteratorStateMachine(typeof(<Run>d__17))]` on
  `public IEnumerator Run(List<Zone> zones, float speed, string titleKey = null,
  float speedVariance = 0.25f)` — lines 3393-3406; defaults are explicit in IL
  (`.param [3] = nullref`, `.param [4] = float32(0.25)`), and IL_0005-0065 sets
  `zones`, `speed`, `titleKey`, `speedVariance`, `<>1__state = 0`, `<>4__this`.
- Main fields: `bar`, `zoneRoot`, `needle` (RectTransform), `title` (Text), `titleKey`
  (string), readonly `List<(Text text, string key)> zoneLabels` (TupleElementNames
  attribute lines 1035-1038) and readonly `List<GameObject> zoneObjects` (line 1039).
- `public int Result { get; private set; }` — public `get_Result` lines 1042-1059,
  private `set_Result` lines 1061-1082, backed by `<Result>k__BackingField` (line 1026).
- Constructor lines 4875-4912 allocates both readonly lists and calls
  `MonoBehaviour::.ctor`; Cpp2IL scrambled the block order (base call at IL_001f,
  list allocations at IL_0005 / IL_002a), reconstructed as field initializers.

Hand-written iterator shim: the recovered IL has a single
`private final hidden virtual bool MoveNext()` with `.override System.Collections.IEnumerator::MoveNext()`
(lines 84-87, typical Roslyn iterator output). Because C# does not let a private
`MoveNext()` satisfy the interface implicitly, the hand-written class keeps
`private bool MoveNext()` and adds a thin explicit
`bool IEnumerator.MoveNext() => MoveNext();`. `Dispose()` is empty (IL lines 69-82),
`Reset()` throws `NotSupportedException` (IL lines 946-990), and both `Current`
getters return `<>2__current` (IL lines 926-944, 992-1010). The IL constructor calls
`Dispose()` before assigning state (IL_0001) — a Cpp2IL artifact; the clean constructor
only assigns `<>1__state`.

## 2. Method-by-method IL mapping

### Awake / OnDestroy
- `Awake` IL lines 1084-1110: `LanguageManager::add_OnLanguageChanged` with
  `newobj Action(MTimingBar.ApplyTexts)` (IL_0010-001b).
- `OnDestroy` lines 1111-1136: matching `remove_OnLanguageChanged` (IL_0009).

### ApplyTexts (IL lines 1138-1355)
- `PlayerPrefs.GetInt("Language", 0)` IL_01cb-01da (ldstr "Language", ldc.i4 0).
- `LanguageManager.GetFont(language)` IL_000a-0013.
- `title != null` check (op_Inequality IL_0023), `string.IsNullOrEmpty(titleKey)` IL_0055,
  fallback `""` (IL_0077) vs `LanguageManager.GetText(titleKey)` IL_0090, then
  `Text::set_text` IL_00a8; if font != null, `Text::set_font` IL_00e3.
- `zoneLabels` enumeration: null check on text IL_0107, `LanguageManager.GetText(key)`
  IL_0128, `Text::set_font` IL_0196 when font != null.
- Cpp2IL damage here: `Method not found @181004BF0` (IL_00ed) and an unresolved
  indirect call (IL_0157, "...should have been resolved before IL gen") stand in for
  the tuple/enumerator access and `Text::set_text` on zone labels. Reconstructed as
  `text.text = LanguageManager.GetText(key)` inside the `foreach ((Text text, string key) ...)`.

### Create (IL lines 1357-1745)
- `Letterbox16x9.MainCanvas()` IL_0351; null check → return null (IL_035f throw stub).
- `new GameObject("MTimingBar", typeof(RectTransform), typeof(Image))` IL_0159;
  `Letterbox16x9.ContentRoot(canvas.transform)` IL_021e; `SetParent(parent, false)`
  IL_0256.
- Root image color = **background** is IL-backed, not guessed: `Graphic::set_color`
  is called at IL_0264/0268 with `ldloca 49`, and the same `ldloca 49` is passed as
  the 3rd argument to `Build(size, offset, background)` at IL_02f8-0304.
- Four root layout setters at IL_03d3/03e5/03f7/0409 (anchorMin/anchorMax/
  offsetMin/offsetMax) with damaged vector locals → inferred full-stretch
  (anchors `zero`/`one`, offsets `zero`).
- `AddComponent<Canvas>()` IL_0271, `overrideSorting = true` IL_02a0,
  `sortingOrder = 100` IL_02a9/02ae, `AddComponent<GraphicRaycaster>()` IL_02bc,
  `AddComponent<MTimingBar>()` IL_02c9, `Build(...)` IL_0304, `SetActive(false)`
  IL_0312, return the component.

### Run (IL lines 3393-3451)
- New `<Run>d__17(0)` (IL_0043-005b) with `zones`, `speed`, `titleKey`, `speedVariance`
  assigned (IL_0005-003e, control flow flattened); matches `Run`.

### Build (IL lines 1747-3392)
- "Bar": `new GameObject("Bar", typeof(RectTransform), typeof(Image))` IL_016e;
  `SetParent(transform, false)` IL_02e6; `sizeDelta = size` IL_0338;
  `anchoredPosition = offset` IL_038a.
- Bar image: `GetComponent<Image>` IL_0393; `RoundedSprite.Apply(image, 6f, false)`
  IL_03a5-03af (ldc.r4 6, ldc.i4 0); `Graphic::set_color` with `background` sourced
  at IL_03fa (`ldarg background; ldfld Color::r`) and `ldloca 142` at IL_040b/040f;
  `raycastTarget = false` IL_0435.
- "Zones" RectTransform: `SetParent(bar, false)` IL_069e; four setters
  anchorMin/anchorMax/offsetMin/offsetMax at IL_06bc etc. with damaged locals,
  reconstructed full-stretch zero offsets (equiv. to `Stretch(zoneRoot, 0f)`).
- "Needle": `SetParent(bar, false)` IL_0a0d; anchorMax IL_0a72; anchorMin IL_0a81;
  sizeDelta IL_0af0. `18f` survives at IL_0a90 (`ldloc 135; ldc.r4 18; add`).
  Cpp2IL spills `-4f` around call setup (e.g. IL_0703/0795/0846/09ca); the sign is
  not reliable, so needle width is inferred as `4f` (sensible bar needle width,
  same value as the recovered sweep inset), anchors inferred `(0, 0.5)` left-center,
  sizeDelta `(4f, 18f)`. No pivot/anchoredPosition setters exist in Build (defaults).
- Needle Image: `Graphic::set_color` with damaged color local → inferred
  `Color.white`; `raycastTarget = false` IL_0ba2; `AddComponent<Outline>()` IL_0bab;
  `Shadow::set_effectColor` IL_0be8 with damaged color → inferred `Color.black`.
- Title: `NewText("Title", bar, 30, color, alignment)` IL_0c08-0c15 (int 30 survives);
  color/alignment args are damaged → inferred `Color.white` and
  `TextAnchor.MiddleCenter` (standard bar title). Five rect setters follow at
  IL_0cc3/0d6e/0e19/0ec4/0f6f with damaged vectors → inferred full-stretch zero
  offsets + pivot `(0.5, 0.5)`. `Text::set_fontStyle` IL_0fc4/0fc9 with
  `ldc.i4 1` → `FontStyle.Bold` (IL-backed). `AddComponent<Outline>()` IL_1071,
  `set_effectColor` IL_10c6 with damaged color → inferred `Color.black`.

### SetZones (IL lines 3453-4523)
- Destroy old zone objects: `UnityEngine.Object::Destroy` IL_0051; clear
  `zoneObjects`/`zoneLabels` (IL uses Cpp2IL `Array.Clear` artifacts at IL_00d1/0170).
  The Cpp2IL per-dereference null guards on `zoneObjects` were dropped; the list is
  readonly and initialized in the constructor.
- `foreach (Zone zone in zones)` (IL enumerator MoveNext at IL_0b7e; Cpp2IL
  flattened the loop body out of order).
- "Zone": `new GameObject("Zone", typeof(RectTransform), typeof(Image))` IL_03ab/03b4;
  `SetParent(zoneRoot, false)` IL_0470; anchorMin IL_047d, anchorMax IL_048f,
  offsetMin/offsetMax IL_0b22/0b37 (damaged vectors). Inferred visual geometry:
  `anchorMin = (zone.start, 0f)`, `anchorMax = (zone.end, 1f)`, zero offsets —
  the only use of the struct's `start`/`end` besides the hit test, so zones map to
  the bar's normalized horizontal range. `Image::set_color` IL_04a1 uses zone.color;
  `raycastTarget = false` IL_04c7.
- Label only when `!string.IsNullOrEmpty(zone.labelKey)` (IL_060e):
  `NewText("Label", zoneRect, 22, zone.color, alignment)` IL_0626-063c (int 22
  survives; zone.color from loop; alignment damaged → inferred `MiddleCenter`).
  Five label rect setters IL_06c3/0715/0767/07b9/080b with damaged vectors → inferred
  full-stretch zero offsets + pivot `(0.5, 0.5)`.
  `zoneLabels.Add((label, zone.labelKey))` (ValueTuple ctor IL_081c/0867/0947);
  `AddComponent<Outline>()` IL_08b0; `set_effectColor` IL_08f0 damaged →
  inferred `Color.black`.
- `needle.SetAsLastSibling()` at IL_091e after the loop.

### NewText (IL lines 4524-4836)
- `new GameObject(name, typeof(RectTransform), typeof(Text))` IL_01b0;
  `SetParent(parent, false)` IL_0252; `GetComponent<Text>` IL_025b.
- `fontSize` IL_02ae, `color` IL_02bb, `alignment` IL_02c8 all from the parameters.
- `horizontalOverflow = (HorizontalWrapMode)1` (Overflow) IL_02d6/02db;
  `verticalOverflow = (VerticalWrapMode)1` (Overflow) IL_02e4/02e9;
  `raycastTarget = false` IL_02fc; return IL_0305.

### Stretch (IL lines 4838-4873)
- Signature confirmed: `private static void Stretch(RectTransform rect, float inset)`
  (IL lines 4838-4842).
- Body: four setters anchorMin/anchorMax/offsetMin/offsetMax, all fed from the same
  damaged local 1 (lines 4855-4870). Reconstructed as anchors `zero`/`one`,
  `offsetMin = (inset, inset)`, `offsetMax = (-inset, -inset)` (inferred; consistent
  with the inlined zero-inset stretch on `zoneRoot` in Build).
- `MTimingBar::Stretch` appears only once in the whole IL file (its definition), so
  it is an unused helper in this assembly; kept for fidelity.

### MoveNext (IL lines 84-924, the state machine)
- State 0 (IL_0686-0774): `titleKey = <>...titleKey`, `SetZones(zones)`,
  `ApplyTexts()`, `gameObject.SetActive(true)`, `transform.SetAsLastSibling()`,
  `yield return null`, state 1.
- State 1 init (IL_0111-01c7): `width = zoneRoot.rect.width` (IL_0149,
  Rect::m_Width), `inset = 4f` (IL_0186 `ldc.r4 4`),
  `forward = true` (IL_0191), `sweepSpeed = Random.Range(1 - speedVariance,
  1 + speedVariance) * speed` (IL_0153-01bd; 1f add/sub and Random::Range IL_01a3).
- Each tick (state 1 falling into it, state 2 resume at IL_00c7,
  IL_07f1-0821): `sweep += Time.deltaTime * sweepSpeed`.
- Wrap at `sweep >= 1` (IL_0826-0839 → IL_01da-0250): `forward = !forward`
  (IL_0212), `sweep -= 1f` (IL_0218/021c), new random `sweepSpeed` (IL_023b-024c).
- Position: IL_0843-08aa preserves `local70 = sweep * 3.1415927f` (IL_0872),
  `local72 = local70 * 0.5f` (IL_0893), `t = 0.5f - local72` (IL_089e-08aa),
  then `if (!forward) t = 1f - t`. **No `Mathf` call survives anywhere in
  MTimingBar.il.txt** (`Mathf.Cos`, `Clamp01`, `Lerp` are missing/Cpp2IL-lost), and
  Vector2 local 71 is only read at `set_anchoredPosition` IL_02f1 without ever being
  constructed. A literal linear reading of `0.5 - 0.5*PI*sweep` would run from
  +0.5 to -1.0708 (overshoot beyond [0,1] and reverse past the left inset), so the
  reconstructed clean code uses the standard ping-pong cosine ease
  `t = 0.5f - Mathf.Cos(Mathf.Clamp01(sweep) * Mathf.PI) * 0.5f`,
  `x = Mathf.Lerp(inset, width - inset, t)`, `new Vector2(x, 0f)`. **This easing/
  interpolation expression is inferred from the surviving `PI`, `0.5f`, `0.5f - ...`
  and flip logic; the exact missing math calls cannot be proven from the damaged IL.**
- Input gate (IL_02fa-0349): `Input.GetMouseButtonDown(0)` or
  `Input.GetKeyDown(KeyCode.Space)` (ldc.i4 32); if neither, yield null state 2.
- Hit test: `Result = -1` (IL_0352/035b). Loop all zones (start IL_0360, condition
  IL_0456-0467, increment IL_08f9-0903); each zone whose interval contains `t` sets
  `Result = i` at IL_0444 and the loop continues (no break; last matching zone wins).
  The bogus `List<Zone>::get_Item` at IL_0885 inside the trig expression and the
  Cpp2IL null-check throw branches are artifacts dropped in clean code.
- Miss (`Result < 0`, IL_0463-047e): `yield return new WaitForSeconds(0.3f)` at
  IL_0488-04b1 with `ldc.r4 0.3`, state 4. State 4 resume (IL_007b-008a →
  IL_07b0 → IL_0639-0673): `state = -1`, `SetActive(false)`, return false.
- Hit: `hit = zoneObjects[Result].GetComponent<Image>()` IL_04b6-0522;
  `baseColor = hit.color` IL_0551-056a; `f = 0f` IL_055b-0560.
- Flash loop (IL_0579-05ef, resume state 3 at IL_008f-00c2, condition IL_07cf-07e7):
  while `f < 0.45f`: `k = f / 0.45f` (IL_057a-0586; ldc.r4 0.45 IL_0580),
  clamp to [0,1] (damaged branches IL_058b-05c9), assign
  `hit.color = Color.Lerp(baseColor, Color.white, k)` — the `Color.Lerp` call itself
  is missing, `ldloca 8` is passed straight to `Graphic::set_color` at IL_05d8/061d,
  so the Lerp/white target is inferred, while the 0.45 duration, clamping structure
  and baseColor restore are IL-backed. Yield null state 3 (IL_05dd-05ef); state 3
  resume adds `Time.deltaTime` to `f` (IL_009e-00bd) and jumps back to the loop test.
- Finish (IL_05f4-0681): `hit.color = baseColor` (IL_061d), `hit = null` (IL_0624),
  `baseColor = default(Color)` (IL_062a-062f), `gameObject.SetActive(false)`
  (IL_066e), return false (IL_0678-0681).

## 3. Cpp2IL damage handled / dropped

- `NoteDecompilerIssue` calls, `//IL_` comments, `Method not found @...`,
  `Indirect call`, `Unmanaged memory load`, `Not implemented instruction` and
  `Warning: Method ends with non empty stack` markers removed: 0 remain.
- Removed artifact null throws (`NullReferenceException` at IL_0418/0779/10cc/...,
  `IndexOutOfRangeException` at IL_0930/095b/...) and redundant null guards on
  non-nullable `zones`/`zoneObjects`.
- Kept explicit `!= null` checks that correspond to real `UnityEngine.Object`
  operator checks or list-item guards in IL: `canvas == null`, `title != null`,
  `text != null`, `font != null`.
- No placeholders, dummy returns, `NotImplementedException`, or `throw` stubs.

## 4. Inferred vs recovered quick list

| Item | Status | Basis |
|---|---|---|
| Create root `color = background` | IL-backed | `ldloca 49` at IL_0264/0268 and IL_0300/0304 |
| Build bar color `background`, rounded 6f, raycast off | IL-backed | IL_03a5-03af, IL_03fa-040f, IL_0435 |
| MoveNext sweep constants 4f, PI, 0.5f, flip, 0.45f, 0.3f, Space=32 | IL-backed | IL_0186/02fa/0488/0580/0872/0893/08aa |
| Random sweep speed range (1±variance)*speed and wrap | IL-backed | IL_0153-01bd, IL_01da-0250 |
| TimedBar hit test last-match-wins, yield states 0-4, flash timing | IL-backed | MoveNext IL lines 84-924 |
| ApplyTexts title fallback/fonts | IL-backed | IL lines 1138-1355 |
| `Mathf.Cos` cosine easing + `Mathf.Clamp01` + `Mathf.Lerp` position | **Inferred** | Mathf calls lost; PI/0.5 constants survive; linear form overshoots |
| Vector2 `(x, 0f)` anchoredPosition construction | **Inferred** | local 71 never constructed in IL |
| Full-stretch rect layout for root, zoneRoot, title, zoneRect, label | **Inferred** | all rect setter vector locals damaged; standard UI layout |
| Title/needle colors white; outline colors black | **Inferred** | color locals damaged at set_color/set_effectColor sites |
| Title color/alignment args; label alignment arg | **Inferred** | NewText color/alignment args damaged; sizes 30/22 survive |
| Needle width 4f (height 18f IL-backed) and left-center anchors | **Inferred** | 18f survives IL_0a90; `-4f` spill sign unreliable; anchor vectors damaged |
| Zone anchorMin `(start,0)`, anchorMax `(end,1)` | **Inferred** (semantics) | vectors lost; only visual use of Zone.start/end |
| Stretch inset body | **Inferred** | all four setters use one damaged local; signature IL-backed |
| Explicit `IEnumerator.MoveNext()` forwarding shim | Source-level shim | IL has one private final virtual MoveNext with interface override |
