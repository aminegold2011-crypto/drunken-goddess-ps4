# DemoShowcase.cs per-method IL-vs-source audit (tam15 helper agent-49)

Audited candidate: agent-18 tam13 override (`origin/agent-18/help-tam13` @ `523ff0f2`), 53,265 B, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`.

Source of truth: recovered `Assembly-CSharp.dll` 3,726,848 B sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`, `ilspycmd 11.3.0.10298 -il` full dump 27,212,913 B sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`; filtered class IL 385,550 B LF sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83` (line numbers below are filtered-class IL lines).

## 1. Compile verification on canonical wave-3 baseline (388 sources, 271 refs)

| Tree | Errors | Files with errors | Zero-error files | Zero-error + 0-marker | DemoShowcase errors | DemoShowcase markers |
|---|---:|---:|---:|---:|---:|---:|
| canonical baseline | 12849 | 111 | 277 | 275 | 593 | 679 |
| + a18 override | 12256 | 110 | 278 | 276 | 0 | 0 |
| + a49 HYPOTHESIS-labelled copy | 12256 | 110 | 278 | 276 | 0 | 0 |

- Per-file diff baseline -> a18: {'DemoShowcase.cs': [593, 0]} (errors), {'DemoShowcase.cs': [679, 0]} (markers); regressions: none in any of the other 387 files.
- Per-file diff baseline -> a49-labelled: {'DemoShowcase.cs': [593, 0]} (errors), {'DemoShowcase.cs': [679, 0]} (markers); regressions: none.
- Baseline marker total 23496 = 23,496 (matches canonical baseline).
- Fresh ILSpy11 decompile alternative: `C:\taming\ilspy_all\DemoShowcase.cs` (4,570 lines, 766 markers) compiles with **18 errors (all CS1525 `(T)(ref x)` artifacts)**, files with errors 1, zero-error 387. Fixing 18 ref-casts would reach 0 errors but leave 766 active markers; it is NOT a 0/0 deliverable.

## 2. IL inventory and evidence verification

- DemoShowcase class IL: 92 methods, 8458 IL lines, 142 `NoteDecompilerIssue` sites across 26 methods.
- Note categories: {'unresolved_call': 55, 'unmanaged_load': 59, 'stack_or_operand_warning': 21, 'indirect_jump': 3, 'invalid_instruction': 2, 'indirect_call': 2} (sum 142).
- a18 IL evidence claims re-verified against the local dump: **65/65 PASS** (0 FAIL) — see `il_evidence_check.txt`.

## 3. Per-method IL-loss blockers (26 IL methods carry notes: 6 partial_il_loss, 17 isolated_il_note, 2 body_lost_stub, 1 pseudo_il_stack_arg_damage)

| IL method | RVA | code B | IL lines | dump lines | unresolved | unmanaged | other | blocker kind | a18 counterpart | a18 hyp |
|---|---|---:|---:|---|---:|---:|---:|---|---|---:|
| `Slide::GetImages` | 0x1b4cb4 | 398 | 105 | 55-218 | 1 | 1 | {'stack_or_operand_warning': 1} | isolated_il_note | Slide::GetImages L31-54 | 0 |
| `Slide::.ctor` | 0x1b4e50 | 78 | 19 | 220-259 | 1 | 0 | - | isolated_il_note | (none in a18) | 0 |
| `Shot::.ctor` | 0x1b4eac | 45 | 11 | 270-299 | 1 | 0 | - | isolated_il_note | (none in a18) | 0 |
| `ButtonFx::Update` | 0x1b4fbc | 916 | 263 | 479-846 | 0 | 1 | {'stack_or_operand_warning': 1} | partial_il_loss | ButtonFx::Update L135-162 | 0 |
| `'<>c__DisplayClass69_0'::'<NewTextButton>b__0'` | 0x1b53fc | 64 | 15 | 995-1032 | 0 | 0 | {'indirect_jump': 1} | isolated_il_note | (none in a18) | 0 |
| `'<Fade>d__57'::System.Collections.IEnumerator.Reset` | 0x1b5714 | 66 | 16 | 1367-1411 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `'<HoldOrClick>d__54'::System.Collections.IEnumerator.Reset` | 0x1b5928 | 66 | 16 | 1660-1704 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `'<PlayRoutine>d__53'::MoveNext` | 0x1b5a30 | 118 | 30 | 1850-1906 | 0 | 3 | {'indirect_jump': 1} | body_lost_stub | _003CPlayRoutine_003Ed__53::MoveNext L449-598 | 3 |
| `'<PlayRoutine>d__53'::System.Collections.IEnumerator.Reset` | 0x1b5b00 | 66 | 16 | 1954-1998 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `'<ScaleLine>d__56'::System.Collections.IEnumerator.Reset` | 0x1b5e30 | 66 | 16 | 2373-2417 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `'<ShowChapter>d__55'::MoveNext` | 0x1b5eb4 | 106 | 26 | 2509-2564 | 0 | 1 | {'indirect_jump': 1} | body_lost_stub | _003CShowChapter_003Ed__55::MoveNext L768-850 | 1 |
| `'<ShowChapter>d__55'::System.Collections.IEnumerator.Reset` | 0x1b5f40 | 66 | 16 | 2586-2630 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `'<ShowShots>d__58'::MoveNext` | 0x1b5fc4 | 1749 | 454 | 2725-3325 | 1 | 0 | - | isolated_il_note | _003CShowShots_003Ed__58::MoveNext L916-1037 | 0 |
| `'<ShowShots>d__58'::System.Collections.IEnumerator.Reset` | 0x1b66bc | 66 | 16 | 3347-3391 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `'<WaitClick>d__63'::MoveNext` | 0x1b6740 | 746 | 194 | 3485-3751 | 1 | 0 | - | isolated_il_note | _003CWaitClick_003Ed__63::MoveNext L1101-1152 | 0 |
| `'<WaitClick>d__63'::System.Collections.IEnumerator.Reset` | 0x1b6a4c | 66 | 16 | 3773-3817 | 2 | 0 | {'stack_or_operand_warning': 2} | isolated_il_note | (none in a18) | 0 |
| `DemoShowcase::PickLanguage` | 0x1482c | 600 | 156 | 4041-4260 | 0 | 0 | {'stack_or_operand_warning': 1} | isolated_il_note | DemoShowcase::PickLanguage L1266-1266; DemoShowcase::PickLanguage L1268-1268; DemoShowcase::PickLanguage L1270-1295 | 0 |
| `DemoShowcase::Start` | 0x14b28 | 409 | 103 | 4367-4522 | 0 | 0 | {'stack_or_operand_warning': 1} | isolated_il_note | DemoShowcase::Start L1310-1332 | 0 |
| `DemoShowcase::Breathing` | 0x1515c | 44 | 13 | 5037-5072 | 1 | 0 | - | isolated_il_note | DemoShowcase::Breathing L1441-1447 | 0 |
| `DemoShowcase::SetDots` | 0x15194 | 1423 | 378 | 5074-5597 | 5 | 10 | {'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1} | partial_il_loss | DemoShowcase::SetDots L1449-1481 | 0 |
| `DemoShowcase::ShowCard` | 0x157a0 | 1628 | 423 | 5654-6249 | 6 | 12 | {'invalid_instruction': 1, 'indirect_call': 1, 'stack_or_operand_warning': 1} | partial_il_loss | DemoShowcase::ShowCard L1495-1538 | 0 |
| `DemoShowcase::Build` | 0x16084 | 12922 | 3321 | 6493-10498 | 9 | 25 | - | pseudo_il_stack_arg_damage | DemoShowcase::Build L1603-1742 | 3 |
| `DemoShowcase::NewRow` | 0x1930c | 1083 | 271 | 10500-10872 | 5 | 2 | - | partial_il_loss | DemoShowcase::NewRow L1744-1758 | 0 |
| `DemoShowcase::NewTextButton` | 0x19754 | 570 | 135 | 10874-11077 | 0 | 0 | {'stack_or_operand_warning': 1} | isolated_il_note | DemoShowcase::NewTextButton L1760-1775 | 0 |
| `DemoShowcase::NewText` | 0x1999c | 1105 | 277 | 11079-11464 | 5 | 2 | - | partial_il_loss | DemoShowcase::NewText L1777-1793 | 0 |
| `DemoShowcase::NewImage` | 0x19dfc | 1012 | 256 | 11466-11822 | 5 | 2 | - | partial_il_loss | DemoShowcase::NewImage L1795-1805 | 0 |

### True IL-loss blockers (bodies/layout not recoverable from IL)

1. **`DemoShowcase::Build`** — RVA `0x16084`, 12,922 B, IL dump lines 6493-10498, 3,321 IL lines, 34 NoteDecompilerIssue sites (9 unresolved calls, 25 unmanaged loads). Structure, GameObject names/order, component graph, 20 stfld sites over 19 distinct fields (zoomRoot stored twice), 73 GetTypeFromHandle calls, helper call counts, enum/constant arguments are **IL-confirmed**. The lifted pseudo-IL erases the stack arguments of NewText/NewImage/NewRow/Stretch calls, so all layout geometry/font sizes/alignments are **HYPOTHESIS**. `Build` has **no surviving call site** in the class IL; a18's lazy call from PlayRoutine state 0 is **HYPOTHESIS**.
2. **`<PlayRoutine>d__53::MoveNext`** — RVA `0x1b5a30`, **118 B**, IL dump lines 1850-1906, 30 IL lines. Body lost: only 3 unmanaged-memory-load stubs + 1 unresolved indirect jump + state-range check `state <= 11` survive. Fields (`pages`, `<>7__wrap2`, `shots`, `isS`, `showChapter`) and `Dispose`/`<>m__Finally1` prove a foreach/try-finally. a18's 11-state flow, page order, fades, timings (0.8 s click lock) and text keys are **HYPOTHESIS** (3 HYPOTHESIS labels, 0 markers by replacing the lost body).
3. **`<ShowChapter>d__55::MoveNext`** — RVA `0x1b5eb4`, **106 B**, IL dump lines 2509-2564, 26 IL lines. Body lost: 1 unmanaged-memory-load + 1 indirect jump + state-range check `state <= 8` survive. Fields (`line`, `draw`, `shrink`) survive. a18's 8-state flow, 0.5 s draw / 0.35 s shrink timings, chapter number 1 and keys `ui.chapter.label`/`ui.chapter.1` are **HYPOTHESIS** (1 HYPOTHESIS label).

### Partial IL damage resolved by the tam08 WIP rewrite (a18 carries them marker-free, 0 HYPOTHESIS labels)

`SetDots` (18 notes), `ShowCard` (21), `NewRow` (7), `NewText` (7), `NewImage` (7), `Slide::GetImages` (3), `ButtonFx::Update` (2, reclassified `isolated_il_note` -> `partial_il_loss` by owner-requested verification), `ShowShots.MoveNext` (1), `WaitClick.MoveNext` (1), `Breathing` (1), plus 16 isolated stack-warning/reset/ctor/helper notes (see `blockers_demoshowcase.json`). These methods are compile-clean and marker-free; most IL notes are inlined Cpp2IL helper/metadata artifacts, but a18 carries seven **inferred semantics** sites that are not tagged `HYPOTHESIS` (six listed in tam08's report plus `ButtonFx.Update`, found in round 2):

- Breathing(t): IL keeps t*3 and a lost Mathf.Sin call (Method not found @1803B1560); alpha pulse 0.5+0.5*sin(t*3) inferred (tam08 patch 5). (a18 lines [1441, 1447]; HYPOTHESIS labelled in a18: False) — IL line 5037-5072 has unresolved_call @1803B1560 (Mathf.Sin); 0 markers in a18 because the lost call is replaced by the inferred formula.
- WaitClick.MoveNext / ShowShots.MoveNext initial clickHint color: IL set_color reads uninitialized local; WithAlpha(textColor, 0f) inferred. (a18 lines [939, 1114]; HYPOTHESIS labelled in a18: False) — a18 L939 and L1114 use WithAlpha(demoShowcase.textColor, 0f); no HYPOTHESIS tag.
- ShowShots.MoveNext pose crossfade: IL set_color reads lost Color local; WithAlpha(Color.white, Clamp01(t/poseFadeSeconds)) inferred. (a18 lines [1018]; HYPOTHESIS labelled in a18: False) — a18 L1018; no HYPOTHESIS tag.
- SetDots normal/hover colors: Color locals uninitialized in lifted IL; mapped to textColor / subTextColor. (a18 lines [1469, 1470]; HYPOTHESIS labelled in a18: False) — a18 L1469-1470; no HYPOTHESIS tag.
- ShowCard ending link button colors: Color locals uninitialized in lifted IL; mapped to textColor / Color.white. (a18 lines [1535]; HYPOTHESIS labelled in a18: False) — a18 L1535; no HYPOTHESIS tag.
- SetDots / ShowCard link iteration loops rebuilt as foreach/for after lifted IL loop corruption. (a18 lines [1451, 1466, 1524]; HYPOTHESIS labelled in a18: False) — a18 L1451 foreach (Transform child in dotRow), L1466 for (i < shots.Count), L1524 foreach (Link link in links).
- ButtonFx.Update hover/press tween: lifted IL erases Mathf.Abs/Clamp01/Sign, the 0.04f press factor, the hoverScale multiplier and Color.Lerp targets; a18's tween formula is inferred (owner-requested verification, a49 round 2). (a18 lines [135, 162]; HYPOTHESIS labelled in a18: False) — IL ButtonFx::Update lines 479-846: Mathf::Abs=0, Mathf::Clamp01=0, Mathf::Sign=0, Color::Lerp=0, ldc.r4 0.04=0, hoverScale=0; skeleton fields/constants/dt*7/dt*18/smoothstep/Vector3.one/localScale/2x Graphic::set_color survive.
- tam08 report prose claims SetDots label was reconstructed as U+25CF bullet, but committed code uses "?". (a18 lines [1475]; HYPOTHESIS labelled in a18: False) — IL SetDots line 5574 is ldstr "?"; baseline raw L1716, tam08 WIP L1274, a18 L1475 all use "?". tam08 report prose is stale/inaccurate; code is IL-consistent.

## 3b. Owner-requested method verification (a49 round 2)

- Checks: **49/49 PASS, 0 FAIL** — see `requested_methods_verification.md` / `.json`.
- Method verdicts:
  - `DemoShowcase::PickLanguage`: `IL_CONFIRMED` (a18 lines 1270-1295, a18 HYPOTHESIS labels 0, a49 labelled copy 0)
  - `Slide::GetImages`: `IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL` (a18 lines 31-54, a18 HYPOTHESIS labels 0, a49 labelled copy 0)
  - `DemoShowcase::.ctor`: `IL_CONFIRMED` (a18 lines 1831-1914, a18 HYPOTHESIS labels 0, a49 labelled copy 0)
  - `ButtonFx::Update`: `PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18` (a18 lines 135-162, a18 HYPOTHESIS labels 0, a49 labelled copy 1)
  - `DemoShowcase::Build`: `PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE` (a18 lines 1603-1742, a18 HYPOTHESIS labels 3, a49 labelled copy 4)
- Key findings: PickLanguage order `int[3]{UIText.Language,2,1}` and Slide::GetImages are IL-confirmed (GetImages fills the unmanaged-load-erased argument with `morePose.images`, forced by `Shot.images`); `DemoShowcase::.ctor` is IL-confirmed including 8 `ui.demo.*` keys, 3 links/urls, 4x `Sprite[5]`, 0.5/3.5/0.8/2.5/0.8 float constants, requestedShot -1, showOnLoadAfterChoice true and 7 packed Color32 constants; ButtonFx::Update loses Mathf.Abs/Clamp01/Sign, the 0.04f press factor, hoverScale multiplier and Color.Lerp targets in the lifted IL, so a18's tween is inferred and was untagged (now HYPOTHESIS-labelled in the a49 copy); Build is PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE (structure/constants/call counts IL-confirmed, stack arguments erased).
- Placeholder/fake-pass scan: 0 TODO/FIXME/NotImplemented/placeholder/HACK/unsafe/Cpp2IL///IL_/NoteDecompilerIssue/Method not found @ in a18; 7 NotSupportedException throws all inside compiler-generated IEnumerator.Reset(); single `return null;` is PickLanguage's IL-confirmed fallback; 20 explicit `throw new NullReferenceException()` vs 13 baseline are Cpp2IL null-check expansions.

## 4. WIP -> a18 change surface

- tam08 WIP (`tam08_wip_DemoShowcase.cs`, 89,056 B sha256 `351ac731...`, 2,968 lines) -> a18 (1,915 lines): 1439 removed / 386 added lines; methods touched: ['DemoShowcase/_003CPlayRoutine_003Ed__53::MoveNext [449-598]', 'DemoShowcase/_003CShowChapter_003Ed__55::MoveNext [768-850]', 'DemoShowcase::Build [1603-1742]']; only the three damaged methods touched: **True**; removed `using Cpp2ILInjected;`: **True**.
- WIP markers were exactly 49, all in `Build` (43), `PlayRoutine.MoveNext` (4), `ShowChapter.MoveNext` (2) — matching tam08 report.

## 5. Verdict

- **Compile/markers:** PASS — 0 errors / 0 active markers, 593->0 errors and 679->0 markers for DemoShowcase.cs, 0 regressions in 387 other files on canonical baseline (12849->12256 errors, 111->110 files with errors, 277->278 zero-error, 275->276 zero-error+0-marker).
- **IL fidelity:** CONDITIONAL / PARTIAL FIDELITY: acceptable as a clean 0-error/0-marker compile candidate with transparent blocker inventory and HYPOTHESIS labels on the three damaged methods; NOT fully IL-recovered because 2 iterator bodies are entirely lost and Build argument slots are erased, and ButtonFx.Update tween formula is inferred. Recommendation: keep the 8 HYPOTHESIS labels, add HYPOTHESIS labels/notes for the 7 inferred semantics (a49 delivers a labelled copy with 17 labels), and validate the Taming UITexts keys (ui.demo.end.title/sub, ui.demo.outro.title/sub, ui.demo.click_title, ui.chapter.label, ui.chapter.1) plus device screenshots/flow before calling it verified behavior.
- **Unverified runtime text keys (NOT in recovered DLL string scan; prior-session Taming UITexts claim only):** `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`, `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1`. `ui.demo.click` is present.
- **Labelled copy delivered by a49:** `candidate/a49-hypothesis-labelled/DemoShowcase.cs` = a18 file + HYPOTHESIS comments only, 17 HYPOTHESIS labels, same compile result (0/0, 12256/110/278/276), 54429 B, 1923 lines, sha256 `1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1`.
