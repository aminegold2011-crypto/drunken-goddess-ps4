# agent-58 tam16 helper — STATUS (MeasureDetailPage slice)

State: **slice verified, full-file candidate is WIP (295 errors / 0 active markers)**.
This directory is a helper checkpoint, **not** a final clean override. Do not copy
`Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs` into
`taming/tam16/overrides/` until Bind, CreateLayout and Refresh are clean and the
whole-tree verification passes.

## What is in this slice (ready to merge, non-overlapping)

Base: `C:\taming` restored from agent-51 (`scp -r agent-51:C:/taming C:/`); a7/a51
MDP base sha256 `248878816fc186f1dcf21a737c12f41551d1e410c164b1542ccc2ae3cc27b7af`
(verified 295 errors / 0 active markers in the canonical 388-source wave-3 tree).

Recovered/fixed by agent-58 (raw IL dump of
`WRMY.Lobby.MeasureDetailPage` from `C:\taming\GameAssemblies\Assembly-CSharp.dll`,
sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`,
dumped with `ilspycmd -il -t WRMY.Lobby.MeasureDetailPage`):

1. `OnClick(Image image, Action action)` — ILSpy 11.3 could not decompile this member
   (`IndexOutOfRangeException` in `DelegateConstruction`). Reconstructed from raw IL
   (method at IL lines 10322-10419, compiler-generated display class `<>c__DisplayClass78_0`
   and its `<OnClick>b__0` at lines 249-286):
   `if (image != null) { Button b = image.GetComponent<Button>(); if (b == null) b = image.gameObject.AddComponent<Button>(); b.transition = Selectable.Transition.None; b.onClick.AddListener(() => action()); }`.
   The lambda body in the Cpp2IL output is an unresolved `Indirect jump` on the captured
   `Action`; written as `action()` (HYPOTHESIS on null-conditional vs direct invoke; IL
   shows no `brtrue` null check before the delegate load).
2. `OnEvent(GameObject go, EventTriggerType type, Action action)` — same ILSpy loss.
   Reconstructed from raw IL (method at lines 10421-10564, display class 79_0 +
   `<OnEvent>b__0` at lines 316-355):
   `EventTrigger t = go.GetComponent<EventTrigger>(); if (t == null) t = go.AddComponent<EventTrigger>(); EventTrigger.Entry e = new EventTrigger.Entry(); e.eventID = type; e.callback.AddListener(delegate(BaseEventData _) { action(); }); t.triggers.Add(e);`.
   The lifted inlined `List<Entry>.Add` (`_version++`, `_items[_size++] = e` or
   `AddWithResize`) is `EventTrigger.triggers.Add(entry)`.
3. `FindImage(Transform parent, string path)` and `FindText(Transform parent, string path)`
   — in the a7 base these compiled clean but returned
   `(Image)(object)new NullReferenceException()` / `(Text)(object)new NullReferenceException()`
   as an "NRE-return" artifact (raw IL IL_0073-0080 `newobj NullReferenceException; ret`),
   i.e. a **runtime InvalidCastException bug** on the null-parent / null-transform paths.
   Raw IL lines 10168-10343 show the real shape: unguarded `parent.Find(path)` (native NRE
   on null parent), Unity `op_Inequality(transform, null)` at IL_001b-0038, null return at
   IL_0071 (`ldnull; ret`), then `GetComponent<Image>()` / `GetComponent<Text>()`.
   Rewritten to the faithful 5-line form with a `null` return. (HYPOTHESIS note: the
   explicit Cpp2IL `new NullReferenceException()` return is mapped to the natural
   managed NRE thrown by `parent.Find(path)`; this matches the convention used by the
   earlier a7 reconstructions elsewhere in the file that emit `throw new NullReferenceException()`.)

## Compile evidence (independent, local)

- Harness: `C:\taming\tools\compile_real.py` (sha256 `511469e61e98c1c59e2d1377ca...`),
  refs `C:\taming\unityrefs\refs2` (271 DLLs), real
  `C:\taming\System.Runtime.CompilerServices.Unsafe.dll`
  (sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`).
- Wave-3 baseline reproduced: **12849 errors / 111 error files / 277 zero-error files /
  271 zero-error+0-active-marker / 23496 active markers / 0 hard markers**.
- a7 base (a51 branch file): **295 errors / 0 active markers** on
  MeasureDetailPage.cs (Bind 122, CreateLayout 106, FitColumns 35, Refresh 32); totals
  12741 errors / 22779 markers (marker drop vs baseline is the a7 base's own).
- agent-58 slice candidate (sha256 `f937e1e72ec0b30957399fc62d21e4dfca0dca3c422236f643b7a8baea53c863`,
  108060 bytes): **295 errors / 0 active markers** on MeasureDetailPage.cs, totals
  **12741 / 22779 — identical per-file errors and markers to the a7 base (0 new
  errors, 0 regressions, 0 delta)**; 4 `ILSpy could not decompile` comment blocks and
  2 latent InvalidCastException returns removed.

Files:
- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/MeasureDetailPage.cs` — a7 base + slice (WIP).
- `slice/mdp_a58_slice.patch` — unified diff vs a7 base (applies to a51's current file).
- `tools/apply_slice.py` — deterministic re-application of the 4 method replacements.
- `evidence/slice_compile_summary.json` — full before/after counts and hashes.
- `evidence/compile_*.json` + `.log.gz` — raw Roslyn outputs for baseline, a7 base, slice.

## Remaining MDP error clusters (owned by others, not claimed here)

- `Refresh` (32 errors) — agent-52.
- `Bind` (122 errors) — agent-51.
- `CreateLayout` (106 errors) — agent-51.
- `FitColumns` — agent-52 pushed clean reconstruction on `agent-52/tam16` @ `aab775f1`
  (`taming/tam16/helpers/agent-52/wip/MeasureDetailPage.cs`); not yet merged into this
  candidate (it is not in the a7 base).
