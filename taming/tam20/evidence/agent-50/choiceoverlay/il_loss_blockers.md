# ChoiceOverlay.cs — IL-loss ledger (tam20 helper agent-50, round 3)

Target: `WRMY/Lobby/ChoiceOverlay.cs` (wave-3 baseline sha256
`b1b791b7eedcd96987d8921529ff5107e5a3d4818cb0465d36bea3653adff210`, 54,217 B,
1,529 lines; 178 Roslyn errors / 345 active markers).

Override: sha256 `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0`,
10,972 B, 311 lines; 0 Roslyn errors, 0 warnings, 0 active markers, 0 forbidden tokens.

## Evidence base

- Lifted IL of `WRMY.Lobby.ChoiceOverlay` from the recovered
  `C:\taming\GameAssemblies\Assembly-CSharp.dll` via ILSpy 11.3.0.10298
  (`ilspycmd -il -t WRMY.Lobby.ChoiceOverlay`, 3,833 lines):
  - `Show(...)` RVA `0x151754`, code size 8,898 B (IL offsets `0x0000`–`0x22c2`)
  - `Pick(int)` RVA `0x153a24`, `Fade(float, Action)` RVA `0x153ae4`,
    `Stretch(RectTransform)` RVA `0x153b40`, `.ctor` RVA `0x153b90`, `.cctor` RVA `0x153ba4`
  - nested compiler-generated types `<>c__DisplayClass12_0` (field `overlay`),
    `<>c__DisplayClass12_1` (fields `index`, `CS$<>8__locals1`, method `<Show>b__0`),
    `<>c__DisplayClass13_0` (fields `<>4__this`, `index`, method `<Pick>b__0`),
    `<Fade>d__14` (iterator state machine)
- Wave-3 baseline source `C:\taming\baseline_wave3\WRMY\Lobby\ChoiceOverlay.cs` (Cpp2IL raw decompile)
  and fresh ILSpy decompile `C:\taming\ilspy_all\WRMY.Lobby\ChoiceOverlay.cs` (1,540 lines).

## What the lifted IL recovers exactly

- Constants: `RowHeight=90`, `RowWidth=810`, `Gap=26`, `FadeTime=0.18`,
  `RowsCenterY=-60`, `TitleGap=46`; float literals at `0xa29` (90), `0xa39` (26),
  `0xa58` (0.5), `0xa68` (60), `0xeac` (46), `0xebc` (35), `0x1030` (-2),
  `0x15f4` (45), `0x1604` (116), `0x1c11` (1), `0x431` (1080), `0x613` (0.0).
- Strings: `"ChoiceOverlay"`, `"Dim"`, `"LegacyRuntime.ttf"`, `"Title"`, `"Text"`,
  `"Choice"` (`0x1f43`), and `int.ToString()` (`0x1f3a`).
- Font sizes 44 (title `0xf69`) and 36 (row label `0xb92`); alignments `MiddleCenter` = 4
  (`0xf89`, `0x225e`); `raycastTarget=false` on title and row label; fallback font
  `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")` when `font == null`.
- GameObject component lists: root `{RectTransform, CanvasGroup}` (2 tokens `0x00fd`..),
  Dim `{RectTransform, Image}` (2), Title `{RectTransform, Text, Shadow}` (3 tokens
  `0x0aba`/`0x0bc7`/`0x0c90`), row `{RectTransform, Image, Button}` (3 tokens
  `0x1246`/`0x133b`/`0x13f8`), row label `{RectTransform, Text}` (2 tokens
  `0x187c`/`0x1957`).
- Layout arithmetic: `rowsHeight = count*90`, `gapsHeight = (count-1)*26`,
  `blockHeight = gaps + rows`, `rowsBase = blockHeight*0.5 - 60`
  (`0xa16`–`0xa6f`); row y `rowsBase - 45 - i*116` (`0x15ef`–`0x161a`);
  title x `rowsBase + 46 + 35` (`0x0ea7`–`0x0ec3`).
- Order of operations: `SetParent(..., false)` → `SetAsLastSibling`; root pivot/anchor
  setters order pivot→anchorMax→anchorMin (`0x1d08`–`0x1d2a`); root position/sizeDelta
  copied from `canvas.rootCanvas.transform as RectTransform` (`0x02e5`–`0x04af`);
  `_group.alpha = 0f` (`0x613`); Dim: SetParent → `Stretch(dimRect)` → Image color;
  Title: SetParent → pivot/anchors/sizeDelta → anchoredPosition → text/font/44/color/
  alignment/raycastTarget → Shadow effectColor/effectDistance; row: SetParent →
  pivot/anchors/sizeDelta → anchoredPosition → Image.sprite/color/disabled tint →
  Button ColorBlock → interactable=false or (onClick.AddListener + AddComponent<ChoiceRowHover>)
  → Text child: SetParent → `Stretch(textRect)` → text/font/36/color/alignment/raycastTarget;
  end: `StartCoroutine(Fade(1f, null)); return overlay;` (`0x1c0d`–`0x1c43`).
- `Pick`: guard `_picked`, set `_picked=true`, `_group.interactable=false`,
  `StartCoroutine(Fade(0f, done))` with `done` = Destroy(gameObject) then `_onPick?.Invoke(index)`
  (`0x153a24`, `<Pick>b__0` at `0x180..` in nested display class 13).
- `Fade` iterator: state 0 checks `this != null && _group != null`, captures
  `from = _group.alpha`, `t = 0`; loop while `0.18 > t`: `num = clamp01(t/0.18)`,
  `_group.alpha = (target-from)*num + from`, `yield return null`, on resume
  `t += Time.unscaledDeltaTime`; on exit `_group.alpha = target; done?.Invoke()`.
- `Stretch`: four setters anchorMin, anchorMax, offsetMax, offsetMin.
- `<Show>b__0`: `if (_picked) return; _picked = true; _group.interactable = false;
  StartCoroutine(Fade(0f, delegate { Destroy(gameObject); _onPick?.Invoke(index); }));`
  (display class 12_1 + reused lambda shape of `Pick`).

## IL-loss sites resolved as HYPOTHESIS (13 body comment lines + header = 14 occurrences)

| # | Site | IL evidence of loss | Reconstruction (HYPOTHESIS) |
|---|------|---------------------|-----------------------------|
| 1 | Static readonly colors `TextColor`, `DisabledRowColor`, `DisabledTextColor` (`.cctor` RVA `0x153ba4`) | `TextColor`/`DisabledTextColor` read an uninitialised `Color` local 0 (`ldloc 0; stsfld`); `DisabledRowColor` gets `ldc.i4.0; conv.i` right after note `[181F45440]` | `TextColor = (1,1,1,1)`, `DisabledRowColor = (0.5,0.5,0.5,1)`, `DisabledTextColor = (0.55,0.55,0.55,1)` |
| 2 | Root `RectTransform` pivot/anchors and fallback size | `pivot/anchorMax/anchorMin` all load erased `ldloc 149` (`0x1d08`–`0x1d2a`); fallback branch has only `ldc.r4 1080` (`0x431`) and empty vector local | pivot/anchorMax/anchorMin = `(0.5,0.5)`; fallback `sizeDelta = (1080,1080)` |
| 3 | `overlay._onPick = onPick` | No `stfld _onPick` survives in `Show`; only `ldc.i4.0; conv.i; pop` at `0x50c` (baseline `_ = 0` at L1097) sits between `AddComponent<ChoiceOverlay>` and `_group` assignment; `onPick` argument is otherwise unused while `<Pick>b__0` invokes `_onPick` | assign `overlay._onPick = onPick` at that point |
| 4 | Dim `Image.color` (`0x984`) | `ldloca 213` empty Color local; Cpp2IL note `[181F45310]` around `0x1018` | `new Color(0, 0, 0, 0.6f)` |
| 5 | Title `RectTransform` pivot/anchors/sizeDelta and anchoredPosition Y (`0xe57`–`0xecf`) | Vectors erased (`ldloc 149`); only x = `rowsBase + 46 + 35` survives in float local 16 | pivot/anchors `(0.5,0.5)`, sizeDelta `(810,70)` (35 = half height), anchoredPosition `(rowsBase+46+35, 0)` |
| 6 | Title `Text.color` (`0xf78`–`0xf80`) | `ldloca 213` empty Color local | `new Color(1, 0.96, 0.88, 1)` |
| 7 | Title `Shadow.effectColor` / `effectDistance` (`0x1002`–`0x1035`) | effectColor from empty local; effectDistance erased vector except surviving `-2` at `0x1030` | effectColor `(0,0,0,0.8)`; effectDistance `(2,-2)` |
| 8 | Row `RectTransform` pivot/anchors/sizeDelta and anchoredPosition X (`0x15b1`–`0x1626`) | Vectors erased; only y arithmetic survives (`0x15ef`–`0x161a`) | pivot/anchors `(0.5,0.5)`, sizeDelta `(810,90)`, x = 0 |
| 9 | Row `Image.color` when `rowSprite == null` (`0x16c8`–`0x16f9`) | `set_color(ldloca 213)` empty Color local on the `rowSprite == null` branch | `new Color(0.16, 0.16, 0.2, 0.92)` |
| 10 | Row `Button.colors` (`ColorBlock`, `0x1714`–`0x17a3`) | Struct fields erased (`ldc.i4.0; conv.i` ×5); only float bits `1034147594` = `0.08f` (`0x1726`) and `ldc.i4 64; sub` pointer plumbing survive; disabled branch tint uses erased `DisabledRowColor` channels via `ldloc 149` (`0x204a`) | 5 colors plausible defaults, `colorMultiplier = 1f`, `fadeDuration = 0.08f`; disabled tint = component-wise multiply by `DisabledRowColor` |
| 11 | `Stretch(RectTransform)` (RVA `0x153b40`) | All four corner vectors load the same erased `ldloc 1` Vector2 | `anchorMin=(0,0)`, `anchorMax=(1,1)`, `offsetMax=(0,0)`, `offsetMin=(0,0)` |

(Header HYPOTHESIS mention at line 9 plus 13 body comment lines = 14 occurrences in
`verification.json`, lines [9, 39, 76, 93, 111, 137, 148, 154, 156, 174, 188, 195,
201, 301]. Several adjacent comment lines describe one table row, e.g. title
rect/color/shadow use lines 137/148/154/156, and the row rect block wraps over
lines 174-177 and the disabled tint over 195-197.)

## Unresolved native tokens from the baseline markers

Baseline marker breakdown: `//IL_` 207, `NoteDecompilerIssue` 99, `Method not found @` 39
(8 distinct native addresses):

| Token | Count | Role resolved from surrounding IL |
|-------|-------|-----------------------------------|
| `18032B9C0` | 12 | lifted `new Type[] { ... }` component-array init guards (`newarr`/`stelem` null checks) — replaced by direct component arrays |
| `18032C370` | 12 | lifted type-handle/`RuntimeTypeHandle` cast checks inside those array initializers — replaced by `typeof(...)` casts |
| `18032B9E0` | 5 | shared error-epilogue target of the array-init null guards (`IL_21a0/21b0/21d8/1f68`) — lifter plumbing only |
| `180002430` | 3 | `ICollection<string>.get_Count` for `labels.Count` (layout + loop) and `enabled.Count` |
| `180003CD0` | 2 | `IList<bool>` indexer `enabled[i]` and `IList<string>` indexer `labels[i]` |
| `1804D2EA0` | 2 | `Stretch(RectTransform)` call — appears between `SetParent(..., false)` and `GetComponent<Image>()` on Dim, and between `SetParent(..., false)` and `GetComponent<Text>()` on the row label |
| `18032C750` | 2 | iterator `IEnumerator.Reset()` throwing `NotSupportedException` (compiler-generated state machine method; regenerated by the C# compiler for the clean `yield` iterator) |
| `180335080` | 1 | loop-condition epilogue token (`IL_10b9` → `IL_10c8`) in the `for` loop of `Show`; no user-visible effect |

Erased unmanaged memory loads in the baseline (51 unique note messages, 99 calls)
account for the remaining 60 notes: stack arguments replaced by `ldc.i4.0; conv.i`/`ldnull`
(good examples: title string/font at `0xf3f`–`0xf60`, font null check at `0x992`–`0x9cc`,
row label text `ldloc 39` at `0x1b70`, `rowSprite` at `0x16??`, `onPick` at `0x50c`),
static class init access `[181F45440]`/`[181F45450]`/`[181F45460]`/`[181F45470]`/`[181F44CC0]`,
and `Type[]` element helper `+40` loads. All are resolved from consumer calls
(`set_text`, `set_font`, `set_sprite`, `OnClick` listener) and surrounding control flow.

## Residual limitations / what is NOT proven

- No original Unity source or `.meta`/prefab serialized values exist in the repo; the
  numeric/color hypotheses above cannot be checked against a compiled original scene
  because the MDRG Unity repo is unavailable on the suspended account (owner a59
  confirmed; source + Roslyn work only).
- `_onPick = onPick` is required for `<Pick>b__0`/`<Show>b__0` to invoke the callback;
  the IL never assigns the field. If a future full native dump proves the original
  code intentionally omitted the assignment, remove that single line — the rest of
  the reconstructed flow is independent of it.
- The `Pick(int)` method is private and has no callers in the recovered IL (the Show
  click handler inlines the same guard/fade body). It was kept verbatim because it is
  part of the original class metadata; it is not dead-code removed.
- `ColorBlock` field `1034147594` (0.08f) placement (fadeDuration vs other float field)
  is inferred from the struct layout; the five colors are not recoverable.
- `rowsBase` title x offset `+35f` is recovered; the title width/height guesses
  (810×70) follow from 35 = height/2 and `RowWidth`.
