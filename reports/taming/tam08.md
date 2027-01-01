# tam08 — Taming Assembly-CSharp top error batch A (owner agent-16)

## Summary

Owner: agent-16, branch `agent-16/tam08`. Scope: reconstruct 5 recovered
Assembly-CSharp scripts from the Cpp2IL-lifted code to 0 Roslyn errors / 0 active
markers with real logic, or document explicit evidence-backed blockers.

Result in this session:

| Target (`Assets/Scripts/Assembly-CSharp/...`) | Errors before | Errors after | Markers before | Markers after | Status |
|---|---:|---:|---:|---:|---|
| `DemoShowcase.cs` | 575 | **356** | 679 | **49** | Partial reconstruction + evidence-backed blockers (non-Build code: **0 errors**, 0 markers except 2 IL-lost iterator `MoveNext` bodies) |
| `FacePartTransitions.cs` | 423 | 423 | 446 | 446 | **Not delivered / BLOCKED** — helper a29 active, no override pushed; baseline unchanged; blocker inventory recorded |
| `LockerMiniGame/ChangingRoomManager.cs` | 422 | 422 | 825 | 825 | **Not delivered / BLOCKED** — helper a21 active, no override pushed; baseline unchanged; blocker inventory recorded |
| `Reception/Controllers/CommandExecutor.cs` | 408 | 408 | 1,480 | 1,480 | **Not delivered / BLOCKED** — helper a51 active, no override pushed; baseline unchanged; blocker inventory recorded |
| `WRMY/Lobby/MeasureDetailPage.cs` | 405 | 405 | 717 | 717 | **Not delivered / BLOCKED** — helper a7 active (RDP replaced once), no override pushed; baseline unchanged; blocker inventory recorded |

Global compile of the 388-source integrated tree (167 refs): **13,968 → 13,749
errors** (-219), `files_with_errors` 139 → 139, `files_zero_error` 249 → 249,
`files_zero_error_zero_markers` 226 → 226. **0 regressions** (only
`DemoShowcase.cs` changed in the per-file error/marker maps; see
`taming/tam08/evidence/summary.json`).

No fake pass: `DemoShowcase.cs` is committed as a **WIP partial** under
`taming/tam08/wip/` (not under `taming/overrides/`), because it still has 356
Build errors and 49 active marker substrings. None of the other four files is
claimed as reconstructed; their helper branches contained only empty FLEET
metadata commits at the time of this report, and their `C:\taming\combined`
copies were still byte-identical to baseline.

## Findings

### Source of truth and environment

- This RDP has **no** original game cache (`C:\dgps4-cache\original` absent), no
  native IL2CPP binary, and no `C:\Unity6000`. Evidence is the recovered
  Cpp2IL-lifted managed assembly `C:\taming\dll\Assembly-CSharp.dll`
  (3,724,800 B, sha256
  `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`), its
  ILSpy IL exports (`C:\taming\refs_il\*.il.txt`) and ILSpy C# decompile
  (`C:\taming\refs_cs\*.ilspy.cs`).
- Target IL dumps exist for all five files:
  `DemoShowcase.il.txt` (398,392 B, sha256
  `0556ff453c57cef06f33f1b2169f05ca033b3d5404cdd3556432e924d851432b`),
  `FacePartTransitions.il.txt`, `ChangingRoomManager.il.txt`,
  `CommandExecutor.il.txt`, `MeasureDetailPage.il.txt`; hashes and counts are
  in `taming/tam08/evidence/target_blockers.json`.
- Harness: 388 recovered sources (raw388 + tam02 overrides + tam02 wip_partial),
  167 references (Unity 6000.0.85f1 `refs2` + real
  `System.Runtime.CompilerServices.Unsafe.dll`), Roslyn csc from dotnet SDK via
  `taming/tam08/tools/compile_real.py`.

### DemoShowcase.cs — recovered non-Build logic (patch chain 1–5)

Reproducible from `origin/agent-59/tam02:taming/tam02/wip_partial/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`
(138,139 B, sha256 `3022949768f85b1254a34f128c7e95bc1161a4c99f053120e380a65ee31d871a`):

- `python taming/tam08/wip/patches/apply_demo_patches.py <base> <out>` replays
  `patch1.py`, `patch2_tail.py`, `patch3_safe.py`, `patch4.py`, `patch5.py`;
  verified output sha256 `b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea`
  (92,024 B, 2,968 lines, MATCH).
- Patch 1 removed 504 `//IL_` marker comment lines and reconstructed
  `IEnumerator.Reset()` stubs, `Slide.GetImages`, `Slide`/`Shot` constructors,
  `ButtonFx.Setup/Update`, `PickLanguage`, and `Start()`'s `smChoice` test.
- Patch 2 rebuilt the whole tail after `NewRow` (`NewRow`, `NewTextButton`,
  `NewText`, `NewImage`, `SetFont`, `Stretch`, `WithAlpha`, constructor/slide
  table) with 0 errors/0 markers.
- Patch 3 rebuilt `Fade.MoveNext` throw paths, `PlayRoutine` dispose helpers and
  `ScaleLine.MoveNext` (smoothstep interpolation on chapter line X scale).
- Patch 4 reconstructed `ShowShots.MoveNext` (click hint text
  `ui.demo.click`, 3 s pulse delay, `ClickedOutside(dotRow)`, manual dot
  `requestedShot` override, `poseSeconds` auto-advance, pose crossfade, dot
  refresh), `WaitClick.MoveNext` (hint text/font/initial color, `lockSeconds`
  wait, `ClickedOutside(except)`, pulse loop), `ClickedOutside` (Space/Return or
  mouse click outside `except` via `RectTransformUtility.RectangleContainsScreenPoint`),
  `SetDots` (`●` buttons with `LayoutElement` 36×36, `requestedShot` closure),
  `ShowCard` (card vs slide groups, 52 px ending offset, link-row rebuild with
  `Application.OpenURL` delegates, `linkRow` active only for ending),
  `ShowSlide` (slide group/text/caption/accent/white image/scale reset) and
  `NewTextButton` (`ButtonFx.Setup(1.05f, null, default, default, text, normal, hover)`
  instead of illegal private field writes).
- Patch 5 refined `Breathing` to the standard `0.5 + 0.5*sin(t*3)` alpha pulse
  after rejecting invented 0.35/0.65 constants; still flagged as inferred (below).
- After patch 4/5: **0 Roslyn errors outside `Build()`**, **0 `//IL_` markers**,
  and only 6 `NoteDecompilerIssue` callback lines remain outside Build (the two
  lost iterator bodies). Marker total 49 = 40 `NoteDecompilerIssue` occurrences
  (34 Build + 4 PlayRoutine + 2 ShowChapter) + 9 `Method not found @` string
  occurrences inside those lines + 0 `//IL_`.

Inferred (not byte-exact) semantics, explicitly listed in
`evidence/blocker_inventory.json` under `inferred_semantics_flagged`:

- `Breathing(t)`: IL preserves `t*3` and a lost `Mathf.Sin` call
  (`Method not found @1803B1560`); alpha mapping `0.5+0.5*sin(t*3)` is inferred.
- Initial click-hint color and ShowShots crossfade color: IL `set_color` reads
  an uninitialized/lost Color local; `WithAlpha(textColor, 0f)` and
  `WithAlpha(Color.white, Clamp01(t/poseFadeSeconds))` are inferred.
- `SetDots` label `●`: lifted IL renders `ldstr "?"`; `●` chosen because the
  recovered DLL contains UTF-16LE U+25CF. Normal/hover colors and ShowCard link
  colors come from uninitialized Color locals, mapped to
  `textColor`/`subTextColor`/`Color.white`.
- Corrupted `Transform`/link enumerator loops rebuilt as `foreach`/`for`.

### DemoShowcase.cs — evidence-backed blockers

1. **`Build()`** — source lines 1370–2795 (method body braces 1372–2795), IL
   owner `DemoShowcase::Build`, RVA `0x16084`, code size **12,922 B**. After
   patches: **356 errors / 34 `NoteDecompilerIssue` calls** remain, entirely
   inside Build: `CS0030` ×292, `CS0037` ×38, `CS0029` ×15, `CS0266` ×7,
   `CS1503` ×2, `CS1061` ×1, `CS0019` ×1. Cpp2IL lost control flow and object
   types throughout (`while(true)` with `(nint)transform >= array.Length`,
   `FindObjectsByType<Canvas>` with mis-typed Type[] loads, `throw array7`).
   19 note strings are unmanaged memory loads (mostly
   `Il2CppClass<System.Type[]>` ×15, `UnityEngine.UI.Image` ×4,
   `UnityEngine.Canvas[]` ×2, plus absolute `181F44AA0`/`181F44CC0`), 1 is
   `Method not found @181B8AB00`, 8 are `Method not found @18032B9E0`.
   ILSpy on the same DLL reproduces the same broken control flow; without the
   native binary/cooked UI evidence the 12.9 KB builder cannot be faithfully
   reconstructed from this lifted IL alone.
2. **`PlayRoutine.MoveNext`** (`_003CPlayRoutine_003Ed__53`) — lines 450–463,
   RVA `0x1b5860`, code size **118 B**; the entire body is an unresolved
   indirect-jump loop with notes:
   `Unmanaged memory load: [v47 @ stack_8_v2+10]` (×2),
   `Unmanaged memory load: [v68 @ r8_v1+41C600+v50 @ rax_v4*4]`,
   `Indirect jump: v70 @ rcx_v3 (should have been resolved before IL gen)`.
   The class's `Dispose` checks states -7..-2, but the true 12-way state machine
   body is absent from the recovered IL. ILSpy output is identical.
3. **`ShowChapter.MoveNext`** (`_003CShowChapter_003Ed__55`) — lines 633–649,
   RVA `0x1b5ce4`, code size **106 B**; body is an unresolved indirect-jump
   loop with notes `Unmanaged memory load: [v52 @ rdx_v1+41D08C+v31 @ rax_v2 (System.Int32)*4]`
   and `Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)`.
   State dispatch covers states 0..8 in the lost table. ILSpy output identical.

### Other four target files — status and evidence-backed blockers

None of the four helper-owned files was changed in this session; their
`C:\taming\combined` copies still match the baseline. Helper branches checked:
`helpers/tam08/agent-{7,21,29,51,26}` contain only empty FLEET commits (a7, a21,
a29, a51, a26 active; a9/a31/a45/a46 done); a7, a51 and a26 RDPs were
unreachable over SSH at check time, a21/a29 work trees held only 04:12 copies
of untouched combined files. Because the owner cannot claim reconstructed
logic that was not delivered, these files are recorded as **OPEN/BLOCKED**
with concrete per-method evidence in `evidence/target_blockers.json` and
filtered baseline error logs:

- `FacePartTransitions.cs` — 109,458 B, 3,458 lines, 423 errors / 446 markers
  (267 `//IL_`, 158 `NoteDecompilerIssue` lines, 19 `Method not found @`).
  Notes: 139 unmanaged memory loads (123 absolute addresses; Spine types
  AttachmentTimeline ×6, VertexAttachment ×4, Attachment ×4, DeformTimeline ×2)
  and 19 method-not-found calls (`18101C140` ×10, `180ED5740` ×5, ...). Top
  damaged methods: `OnUpdateLocal` L1731–2947 (178 errors, 41 notes, CS0030 ×87),
  `OnBeforeApply` L1480–1709 (35/21), `Init` L131–486 (34/13),
  `StartTransitions` L699–896 (30/2), `ShapeOf` L1107–1247 (23/14),
  `AddSlot` L488–535 (17/0). 0 indirect jumps in lifted IL.
- `LockerMiniGame/ChangingRoomManager.cs` — 183,770 B, 6,486 lines, 422 errors
  / 825 markers (517 `//IL_`, 226 note lines, 76 method-not-found). Notes: 141
  unmanaged loads (124 absolute; `System.Object[]` ×14, `Vector2` ×2),
  76 method-not-found (`18032C750` ×32, `18032B9C0` ×21, `18032C370` ×21), 5
  indirect jumps, 4 indirect calls. Top methods: `Start` L2469–3489 (111
  errors/28 notes), `HideArin` L5351–5870 (75/18), iterator `MoveNext`
  L950–1221 (27/39), `RefreshAwarenessText` L4766–5035 (26/21),
  `SetUpExtendButton` L3958–4215 (26/5), `BeginTurn` L3705–3828 (18/6).
- `Reception/Controllers/CommandExecutor.cs` — 528,478 B, 18,679 lines, 408
  errors / 1,480 markers (890 `//IL_`, 370 note lines, 176 method-not-found).
  Notes: 181 unmanaged loads (174 absolute), 176 method-not-found
  (`18032C750` ×102, `1804332D0` ×12, `180427E70` ×10, `1803EDE40` ×7), 9
  indirect jumps, 4 indirect calls. Top methods: `GetRefusalWarningTokens`
  L13171–13461 (36 errors/0 notes, CS0030 ×32), `ExecuteOrder` L11379–11955
  (22/39), `ExecuteTouch` L14280–14536 (18/14), `StartOutfitChangeFlow`
  L10538–10680 (16/6), `ApplyAutoRedressTurn` L10696–11046 (16/1), iterator
  `MoveNext` L3055–3173 (13/0).
- `WRMY/Lobby/MeasureDetailPage.cs` — 165,384 B, 4,478 lines, 405 errors / 717
  markers (427 `//IL_`, 233 note lines, 46 method-not-found). Notes: 176
  unmanaged loads (145 absolute; UnityEngine.Object ×10, UI.Image ×9), 46
  method-not-found (`18032B9C0` ×14, `18032C370` ×14, `18032B9E0` ×7), 10
  indirect calls, 1 indirect jump. Top methods: `Bind` L1749–3245 (118
  errors/99 notes, CS0030 ×67), `CreateLayout` L3321–4099 (107/25, CS0030 ×79),
  `Refresh` L811–1290 (42/37), `FitColumns` L1292–1517 (35/36), `Step` L510–629
  (25/6), `Animate` L631–800 (17/3).
- `MeasureDetailPage.cs` measured 405 errors here (brief mentioned 394; the
  difference is the tam02 baseline for this harness; baseline log has 405).

## Changes

Committed on branch `agent-16/tam08` (all under `repo/taming/tam08/` plus this
report):

- `tools/compile_real.py`, `tools/measure.py`, `tools/setup_tree.py`,
  `HELPERS.md` — reproducible harness, baseline reproduction instructions and
  helper delivery contract (from earlier tam08 commits).
- `wip/DemoShowcase.cs` — patched WIP partial (not a clean override; sha256
  `b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea`).
- `wip/patches/patch1.py`, `patch2_tail.py`, `patch3_safe.py`, `patch4.py`,
  `patch5.py`, `apply_demo_patches.py` — deterministic replay from tam02 base
  to exact WIP hash.
- `evidence/before_compile.json`, `after_compile.json` — full Roslyn summaries
  (13,968 and 13,749 errors; per-file errors/markers).
- `evidence/{before,after}_<target>_errors.log.txt` — per-target filtered
  compile logs (before/after; `.log` was renamed `.log.txt` because the repo
  `.gitignore` ignores `*.log`).
- `evidence/summary.json` — totals, normalized per-target table, changed-files
  list, regressions list, baseline/after command notes.
- `evidence/blocker_inventory.json` — DLL/IL hashes, per-target blocker
  details (Build + 2 iterator bodies with RVAs/code sizes/note strings),
  note-message counts, `inferred_semantics_flagged`.
- `evidence/target_blockers.json` — per-target method-level error/note/IL
  blocker breakdown for all five files.
- `evidence/MANIFEST.json` — sha256/bytes of every committed wip/evidence file.
- No helper override was integrated because none was delivered; no
  `taming/overrides/` entry was added for these five files.
- No game binaries, raw media, secrets or iOS-port artifacts were committed.

## Verification

Commands and observed results:

1. Baseline compile (harness source `C:\taming\combined`, 388 sources, 167
   refs):
   `python C:\taming\tools\compile_real.py --src C:\taming\combined --log C:\taming\owner_base.log --json C:\taming\owner_base.json`
   → `{"rc": 1, "sources": 388, "refs": 167, "errors": 13968,
   "files_with_errors": 139, "files_zero_error": 249,
   "files_zero_error_zero_markers": 226}`.
2. Final compile after replaying patches 1–5:
   `python C:\taming\tools\compile_real.py --src C:\taming\combined --log C:\taming\o3.log --json C:\taming\o3.json`
   → `{"rc": 1, "sources": 388, "refs": 167, "errors": 13749,
   "files_with_errors": 139, "files_zero_error": 249,
   "files_zero_error_zero_markers": 226}`.
3. Deterministic replay check:
   `python taming/tam08/wip/patches/apply_demo_patches.py C:\taming\DemoShowcase.base.cs C:\dgps4-a16\work\tam08\repro\DemoShowcase.cs`
   → `out sha256: b6ffca3e8fb63fde6f80d3c389901f225fe59d1df0953b6b417919a65a962aea`
   `expected: b6ffca3e... MATCH`.
4. Error/marker delta verification (`work/tam08/collect_evidence.py` over
   baseline and after JSON/logs normalized to tree-relative paths, because
   baseline csc output used `combined\...` relative paths): DemoShowcase
   errors 575 → 356, markers 679 → 49; all other targets unchanged; regressions
   = 0; changed files = `[DemoShowcase.cs]` only. Per-target filtered error
   log line counts: before/after DemoShowcase 575/356, FacePartTransitions
   423/423, ChangingRoomManager 422/422, CommandExecutor 408/408,
   MeasureDetailPage 405/405.
5. DemoShowcase error-location check: all 356 after errors have line numbers
   in Build (1372–2795); 0 errors outside Build. Marker scan of
   `wip/DemoShowcase.cs`: `//IL_` 0, `NoteDecompilerIssue` 40,
   `Method not found @` 9 → 49; all 40 note calls are accounted for as 34 in
   Build, 4 in `PlayRoutine.MoveNext`, 2 in `ShowChapter.MoveNext`.
6. IL corroboration: lifted `DemoShowcase.il.txt` contains 142
   `Cpp2ILHelpers::NoteDecompilerIssue` call sites overall; `DemoShowcase::Build` at RVA
   `0x16084` code size 12,922 has 34 matching note strings; `PlayRoutine.MoveNext`
   at `0x1b5860` code size 118 and `ShowChapter.MoveNext` at `0x1b5ce4` code
   size 106 are indirect-jump stubs in both IL and ILSpy C#.
7. Helper branches checked with `git ls-remote` / `git log` / `git diff --stat`
   from `C:\dgps4-a16\repo`: only FLEET commits exist for
   `helpers/tam08/agent-{7,21,26,29,51}`; target files in helper working trees
   remain baseline (sha256 compare: a21 ChangingRoomManager `4c469033a5713f6d...`,
   a29 FacePartTransitions `734157b97e0e0e1b...` equal baseline at capture).

## Handoff / Next steps

1. **Integrate helper deliverables when they arrive.** For each of
   `FacePartTransitions.cs`, `LockerMiniGame/ChangingRoomManager.cs`,
   `Reception/Controllers/CommandExecutor.cs`, `WRMY/Lobby/MeasureDetailPage.cs`:
   pull `helpers/tam08/agent-<N>`, verify helper override + evidence, copy the
   file into a private measurement tree, run
   `python taming/tam08/tools/compile_real.py --src <tree> --log <log> --json <json>`
   and `measure.py`, confirm 0 errors/0 markers and no regressions; only then
   place it at
   `taming/overrides/Assets/Scripts/Assembly-CSharp/<rel>`, update
   `evidence/` before/after logs + `MANIFEST.json`, and re-run the full tree
   compile. Do not copy WIP helpers into `taming/overrides/`.
2. **Unblock DemoShowcase `Build()`** (356 errors/34 notes): obtain the native
   IL2CPP binary (`GameAssembly.dll`/`libil2cpp`) or a Cpp2IL run with full
   method resolution/symbols and cooked DemoShowcase evidence; then reconstruct
   Build control flow (12,922-byte method, RVA `0x16084`) and replace the 356
   errors + 34 note calls. Verify against original runtime UI hierarchy/labels.
3. **Unblock `PlayRoutine.MoveNext` (RVA `0x1b5860`, 118 B) and
   `ShowChapter.MoveNext` (RVA `0x1b5ce4`, 106 B)**: both bodies are absent
   indirect-jump stubs in the recovered DLL; recover them from native code or a
   runtime trace of the showcase sequence (chapter line draw/shrink, page/slide
   route, shots, ending card).
4. **Validate inferred DemoShowcase semantics against original game evidence**
   when available: `Breathing` alpha pulse, click-hint initial/crossfade colors,
   dot glyph/colors, ShowCard link colors and loop semantics. They are listed
   explicitly in `evidence/blocker_inventory.json` and must not be treated as
   byte-exact until checked.
5. **Task closure**: this report records DemoShowcase as partial (confirmed
   improvement + documented blockers) and the four helper files as blocked /
   pending helper delivery. If the board requires all five clean overrides for
   final acceptance, keep tam08 open until helper branches are merged and
   re-verified; do not claim `taming/overrides` completeness from this WIP.
