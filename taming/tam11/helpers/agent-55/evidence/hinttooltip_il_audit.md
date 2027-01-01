# HintTooltip owner override — independent IL audit (agent-55, tam11)

Target: `WRMY/Lobby/HintTooltip.cs` in `origin/agent-18/tam11` @ `19dca64e`
(git blob `d41220b5d048f45e718ff7a256038dae352dfff7`, override SHA-256
`729bce766580d7d9c172484fb0a3fbc76145dc4f0347125649f8fa0b4cd7318b`).

Evidence: recovered IL `C:/taming/ilref/HintTooltip.il.txt` (72,539 B,
SHA-256 `1938983702ce70d1694c16534a51a1f42b33189857aaf6f9cc0b9ac52827198b`),
generated with ilspycmd 11.3.0.10298 from the recovered managed assembly
`C:/taming/dll/Assembly-CSharp.dll`. Baseline Cpp2IL C#:
`C:/taming/combined/WRMY/Lobby/HintTooltip.cs` (SHA-256
`6b80ed6ae085cefbb3e9f1f0a9807ffc11424f683982dddc7b3071ba847252fb`).

## 1. Compile verification

Overlaying the five owner overrides on the unmodified 388-file combined baseline
reproduced 0 errors / 0 harness markers for all five files (HintTooltip 75/167 ->
0/0; tree 13,968 -> 13,858 errors, 139 -> 135 files with errors, 226 -> 231
zero-error-zero-marker files, no worsened file or marker count). The name-based
marker scan (`//IL_`, `NoteDecompilerIssue`, `Method not found @`) is clean;
manual scan also found no `Cpp2IL`, `_002Ector`, `Unmanaged memory`,
`Indirect call`, `TODO`, `placeholder`, `NotImplemented` except the single
intentional `HYPOTHESIS` comment on Bg/Ink.

## 2. Methods and constants confirmed against recovered IL

| Item | IL evidence | Owner code | Verdict |
|---|---|---|---|
| Metadata constants | `.field private static literal` SortingOrder=20 (L7), FontSize=26 (L8), PadX=18 (L9), PadY=10 (L10) | same values | PASS |
| `Show` guard | IL_0161 `String.IsNullOrEmpty(message)`, IL_0172 brtrue -> ret | `if (string.IsNullOrEmpty(message)) return;` | PASS |
| `Show` lazy create | IL_000a op_Equality(_instance,null), Create() at IL_0037 only when null | `if (_instance == null) Create();` | PASS |
| `Show` font choice | IL_004b DataManager.instance != null -> GetCurrentFont (IL_007d) else `_instance._text.font` (IL_0094/99) | same ternary | PASS |
| `Show` set text/font | IL_00b4 set_font, IL_00cb set_text(message) | same | PASS |
| `Show` sizing | IL_00e7/0107 preferredWidth/Height; set_sizeDelta at IL_0122. The `new Vector2(preferredWidth + PadX*2, preferredHeight + PadY*2)` construction is lost by Cpp2IL (no `ldc.r4 18` in IL; loc16 never stored). | `new Vector2(preferredWidth + PadX * 2f, preferredHeight + PadY * 2f)` | INFERRED (literals PadX/PadY exist in metadata; standard padding formula) |
| `Show` activate+follow | IL_0148 SetActive(true), IL_0157 Follow() | same | PASS |
| `Hide` | IL_0005 op_Inequality(_instance,null), IL_004e SetActive(false) | same | PASS |
| `Update` | RVA 0x179fbc calls Follow | `Follow();` | PASS |
| `Create` root | IL_01d8/0210 ldstr "HintTooltip", IL_01e1 `new GameObject(string, Type[])`, ldtoken Canvas (IL_0005/004e) + CanvasScaler (IL_00fd); Type[] store lost (@18032B9C0) | `new GameObject("HintTooltip", typeof(Canvas), typeof(CanvasScaler))` | PASS (Type[] operand loss consistent with 2 types) |
| `Create` canvas | IL_026c renderMode=0, IL_027a sortingOrder=20, IL_02d0 m_UiScaleMode=1, IL_02dd set_referenceResolution, IL_02e6 matchWidthOrHeight=0.5 | ScreenSpaceOverlay, 20, ScaleWithScreenSize, (1920,1080), 0.5f | PASS except x=1920: `ldc.r4 1080` occurs 15x, `1920` is absent from the IL (static Vector2 constant operand lost). 1920 standard 16:9 Full HD => INFERRED |
| `Create` instance | IL_02f4 AddComponent<HintTooltip>, IL_0fe0 stsfld _instance, IL_0ff2..037a root.transform type-checked cast to RectTransform -> _canvasRt | identical | PASS |
| `Create` box | IL_065c ldstr "Box", IL_03bb Type[2] (RectTransform + Image IL_0533), IL_089e SetParent(root.transform, false) [ldc.i4 0], IL_0a09 GetComponent<Image>, IL_0a6a sprite=Rounded(), IL_0a73 type=1 (Sliced), IL_0a93 color=Bg, IL_0ab9 raycastTarget=false | identical | PASS for calls/constants; anchorMin=(0.5,0.5), anchorMax=(0.5,0.5), pivot=(0,1) all pass uninitialized loc107 => vector values LOST, standard centered-box/top-left-pivot choice INFERRED |
| `Create` text GO | IL_0d1e/0d5f ldstr "Text", IL_0c.. Type[2] (RectTransform+Text), IL_0e18 SetParent(box.transform, false), IL_12c6 GetComponent<Text> | identical | PASS |
| `Create` text rect | IL_125e anchorMin, IL_129e anchorMax, IL_12b0 offsetMax, IL_12bd offsetMin all use loc107 / lost static Vector2 fields (`Il2CppStaticFields<Vector2>)+C]`) | zero/one/zero/zero stretch-fill | INFERRED (constants lost; stretch fill standard) |
| `Create` font | IL_12d9 DataManager.instance null check, IL_0e5e GetCurrentFont, IL_0e71 ldstr "LegacyRuntime.ttf", IL_0e76 GetBuiltinResource<Font> | identical | PASS |
| `Create` text props | IL_0ed3 fontSize=26, IL_1312 color=Ink, IL_132c alignment=4 (MiddleCenter), IL_133a horizontalOverflow=1 (Overflow), IL_1348 verticalOverflow=1 (Overflow), IL_0f03 raycastTarget=false, IL_0f45 stfld _text, IL_0f4a/0f53 root.SetActive(false) | identical | PASS |
| `Rounded` | IL_0022/0027 new Texture2D(32,32,4=RGBA32,false), IL_006a wrapMode=1 (Clamp), IL_006f Color32[1024], loop 32x32, IL_0147/0266 Color32 write (cvttss2si lost), IL_01ab SetPixels32, IL_01b4 Apply, IL_01ca Sprite.Create 7-arg with ppu 100 | Texture2D(32,32,RGBA32,false), Clamp, Color32[1024], 32x32 loop, SetPixels32/Apply, Sprite.Create(...,100f,0,FullRect,zero) | PASS for calls/constants; arithmetic partially lost below |
| `Rounded` clamp/alpha math | IL_028d x+0.5, IL_02ba y+0.5, clamp tests vs 10 (IL_00f4/0201/029d) and 22 (IL_00be/0099/00e6), IL_021e unresolved `@1804A2640` (inferred Mathf.Sqrt), IL_0228 10 - dist, IL_023d +0.5, IL_0248/0102 clamp01 branches | px/py+0.5, Clamp(px,10,22), Clamp(py,10,22), Sqrt(dx^2+dy^2), Clamp01(10-dist+0.5)*255 | PASS supported: identical algorithm shape is recovered verbatim in sibling `WRMY/Lobby/XwitterPage.cs` `Rounded()` circle (63.5 radius, `63.5f - dist + 0.5f`, `new Color32(255,255,255,a)`, Sprite.Create ppu 100) |
| `Rounded` sprite args | IL_01be..01db 7-arg Sprite.Create; Rect(0,0,32,32), pivot(0.5,0.5), extrude 0, FullRect, border zero operands lost | defaults as listed | INFERRED (matches sibling XwitterPage Sprite.Create defaults) |
| `.cctor` CursorOffset | IL_0023 `ldc.i4 1102053376` (0x41B00000 = 22f) stsfld CursorOffset; IL_002d `ldc.i8 3251634176` (= 0xC1D00000 = -26f in low dword, popped) | `new Vector2(22f, -26f)` | PASS (two 32-bit constants packed/split by Cpp2IL) |
| `.cctor` Bg/Ink | IL_0037 `ldloc 2; stsfld Bg`; IL_0040 `ldloc 2; stsfld Ink`; local 2 (`UnityEngine.Color`) is NEVER constructed/stored; no `ldc.r4` for any Color channel exists anywhere in the file (all `ldc.r4` values in IL: 1080, 1, 0.5, 10, 22, 100) | Bg=(0.10,0.08,0.07,0.92), Ink=(0.95,0.96,0.97,1), comment says documented hypothesis | **UNRECOVERABLE from this DLL IL** — see §3 |

`Follow` (RVA 0x179fd0, 618 B): the Cpp2IL IL is badly mangled (locals typed
`object`, `Unsafe.As<object, UIntPtr>` comparisons, `Invalid comparison`
warnings, unmanaged static-field loads at IL_00f0/010e/0183). Confirmed pieces:
`Input.mousePosition` (IL_00e1), `RectTransformUtility.ScreenPointToLocalPointInRectangle(_canvasRt, ..., null, out local)` (IL_0023) with early return when false (IL_003b), `_canvasRt.rect` (IL_004b), `_box.sizeDelta` (IL_005f), `CursorOffset + localPoint` (IL_0100-0109), flip-x arithmetic `localPoint - CursorOffset - size` (IL_0163-017a) guarded by a `>` test (IL_0144-0159), a second flip-y branch (IL_0193-01b1) guarded by `vector > object6` (IL_01ba-01e6), two clamp-like compare sequences (IL_023f-025b and IL_01ba/00a9/0085) and `_box.anchoredPosition = ...` (IL_00cd-00d7). Owner's implementation
(`pos = localPoint + CursorOffset`; right-edge flip `pos.x = localPoint.x - CursorOffset.x - size.x`; bottom-edge flip `pos.y = localPoint.y - CursorOffset.y - size.y`; `Clamp(x, xMin, xMax - w)`; `Clamp(y, yMin + h, yMax)`) is the standard coherent reading of those fragments and matches the baseline Cpp2IL skeleton, but exact comparison directions/constant clamps for the y flip cannot be proven instruction-by-instruction from this truncated IL. Residual risk: LOW-MEDIUM (tooltip placement only, no game state).

## 3. Unrecoverable constants — Bg / Ink (action required by owner)

The `.cctor` genuinely lost both `Color` constructors. Neither value can be
recovered from the managed DLL IL. Owner's comment correctly discloses
"not IL-recovered constants", but:

1. **`Ink = (0.95f, 0.96f, 0.97f, 1f)` is corroborated.** The unmodified
   Cpp2IL baseline for sibling script `WRMY/Lobby/XwitterPage.cs` (lines 599-603)
   contains DLL-recovered static Color constants:
   `Back=(0.07,0.08,0.10,1)`, `Card=(0.13,0.15,0.18,1)`,
   `Ink=(0.95,0.96,0.97,1)`, `Sub=(0.55,0.6,0.66,1)`, `Accent=(0.16,0.62,0.96,1)`.
   HintTooltip is in the same namespace and its text field is also named `Ink`;
   the values are byte-for-byte the same. This is the best available evidence
   (cross-script recovered palette), not merely a guess. Recommend citing it.
2. **`Bg = (0.10f, 0.08f, 0.07f, 0.92f)` is NOT corroborated by anything in the
   recovered tree.** Exhaustive scan of the 388-file tree found no sibling
   constant using 0.10/0.08/0.07, 0.92 alpha, or a matching `Bg`/`TipBg`
   palette (EEPRoomTooltip's TipBg/TipText and ObedienceLevelHint's BoxColor are
   likewise IL-lost unmanaged loads). The alpha 0.92 does not appear in any
   `new Color(...)` in `WRMY/`. It is an invented value, not a recovered one.
   Options: keep it only if explicitly documented as an arbitrary unrecovered
   hypothesis (with the value marked as such in the report and listed in the
   tam11 unrecoverable-constants ledger), or use a neutral documented default.
   Either way it must not be presented as IL-recovered, and the comment must
   not reference a nonexistent report file.
3. **Missing report reference.** Owner's comment says
   "(see reports/taming/tam11.md)" but no `reports/taming/tam11.md` exists on
   `origin/agent-18/tam11` @ `19dca64e` (nor any other tam11 report); the
   hypothesis is therefore not yet documented anywhere durable. Owner must add
   the report/ledger entry (unrecoverable `.cctor` constants + lost vector
   defaults) before merge.
4. **Local host path in XML doc comment.** `C:\taming\refs_tam11\HintTooltip.il`
   in the class summary comment is a machine-specific path; prefer the relative
   evidence name (`taming/tam11/...`) or omit.

## 4. Verdict

- Compilation/standalone: **PASS** (0 errors, 0 markers, no regressions).
- Logic/IL fidelity: **PASS with documented inferred operands** (lost vector
  constants in Show/Create, lost sqrt VA, `Follow` truncated IL).
- Constants: **PARTIAL** — CursorOffset PASS; Ink corroborated by recovered
  XwitterPage.Ink; Bg uncorroborated invented value -> must be documented as an
  unrecoverable hypothesis in owner report; comment cleanup recommended.
- Recommend owner apply a comment/report-only update (no functional change
  required) and re-deliver. Not a blocker for 0-error/0-marker status, but do
  not describe HintTooltip's colors as recovered.
