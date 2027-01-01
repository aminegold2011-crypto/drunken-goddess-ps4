# tam15 — Helper report: agent-49 (DemoShowcase.cs reconstructability audit)

## Summary

Audited the only clean full-file `DemoShowcase.cs` candidate on the fleet — agent-18's
tam13 override (`origin/agent-18/help-tam13` @ `523ff0f2`, 53,265 B, sha256
`bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 8 HYPOTHESIS labels,
0 active markers) — against the recovered `Assembly-CSharp.dll` IL and the **canonical
wave-3 baseline** (388 sources, 271 refs), which I reproduced exactly locally:
12,849 errors / 111 files with errors / 23,496 markers / 277 zero-error / 275
zero-error+0-marker. Agent-18 had only validated on the older legacy baseline (575 errors).

Result: the candidate compiles **0 errors / 0 active markers** on the canonical baseline
(`DemoShowcase.cs` 593→0 errors, 679→0 markers; totals 12,849→12,256 errors, 111→110 files
with errors, 277→278 zero-error, 275→276 zero-error+0-marker, **0 regressions** in any of
the other 387 files). I re-verified all 65 checkable IL claims in a18's evidence against a
fresh local IL dump (65 PASS / 0 FAIL), built a per-method blocker inventory (92 IL
methods, 142 `NoteDecompilerIssue` sites across 26 methods), and cross-checked the tam08
WIP from which the code was derived. Fidelity verdict: **CONDITIONAL / PARTIAL** — three
methods had genuinely lost/damaged IL (`Build`, `PlayRoutine.MoveNext`,
`ShowChapter.MoveNext`) whose reconstruction is HYPOTHESIS; six inferred semantics
inherited from tam08 are not tagged HYPOTHESIS in a18 source; seven runtime text keys are
unverified. I delivered both the verbatim candidate and a HYPOTHESIS-labelled copy
(logic unchanged, same 0/0 compile, 16 labels) plus full evidence/blockers/tools.

## Findings

### Canonical baseline and compile delta

- Reproduced canonical wave-3 baseline with `compile_real.py` (Roslyn csc, dotnet SDK
  10.0.405, 271 refs): `{"rc":1,"sources":388,"refs":271,"errors":12849,
  "files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":275}`;
  marker total 23,496 (matches tam13 owner a59 / helper a32 baseline).
- Tree = 388 sources; baseline manifest sha256 `7592800b57f02d96260f815d9c3756df85343f7f12d18343a380317f04c68301`;
  raw `DemoShowcase.cs` 138,228 B sha256 `b9141298f24ddd2d5600375809a34b1a0b1f55a5e1e5630e46f13ff1d981e2fe`, 593 errors, 679 markers.
- Candidate tree (`cand_a18`) differs from baseline in exactly one file (`DemoShowcase.cs`).
- Compile: `{"rc":1,"sources":388,"refs":271,"errors":12256,"files_with_errors":110,
  "files_zero_error":278,"files_zero_error_zero_markers":276}`.
- Per-file diff baseline→candidate: errors only `DemoShowcase.cs 593→0`; markers only
  `DemoShowcase.cs 679→0`; error regressions = none; marker regressions = none.
- a18 source safety scans: `//IL_` 0, `NoteDecompilerIssue` 0, `Method not found @` 0,
  `unsafe` 0, `Cpp2IL` 0, `HYPOTHESIS` 8.
- Fresh ILSpy11 alternative (`C:\taming\ilspy_all\DemoShowcase.cs`, 4,570 lines, 766 markers):
  compiles with **18 errors, all CS1525** `(T)(ref x)` artifacts (files with errors 1,
  zero-error 387). Fixing the 18 ref-casts would reach 0 errors but leave 766 active
  markers (591 `//IL_` + 120 `NoteDecompilerIssue` + 55 `Method not found @`), so it is
  not a 0/0 deliverable.

### IL source and evidence verification

- Local DLL: `Assembly-CSharp.dll` 3,726,848 B sha256
  `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9` (same 3,726,848 B
  variant a18 used; differs from the 3,724,800 B brief variant — Build RVA 0x16084 /
  12,922 B matches; MoveNext RVAs are +0x1d0 vs brief).
- I generated a fresh full IL dump with `ilspycmd 11.3.0.10298 -il`: 27,212,913 B sha256
  `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7` — **exactly matches**
  a18's dump hash. Filtered DemoShowcase class IL (LF, trailing newline stripped):
  385,550 B sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83`,
  also matching a18's evidence (`il_evidence_check.txt`: **65/65 PASS, 0 FAIL**).
- Confirmed: `Build` RVA `0x16084`, code 12,922 B, dump lines 6493–10498, 3,321 IL lines,
  34 `NoteDecompilerIssue` sites (9 unresolved calls, 25 unmanaged loads); 20 GameObject
  `ldstr` names in IL order; call counts (`GetTypeFromHandle` 73, `SetParent` 8, `Stretch` 8,
  `NewText` 7, `NewImage` 5, `NewRow` 2, `RoundedSprite.Apply` 1, `SetOverrideSorting` 1,
  `sortingOrder` 500, `set_renderMode` arg 0 = ScreenSpaceOverlay, `CanvasScaler` scale mode 1,
  `ScreenMatchMode` 1, referenceResolution 1080, `AspectRatioFitter` mode 3 / ratio 1.7777778,
  `FontStyle` 1 = Bold, `newobj GameObject` 8, `SetActive` 3, `blocksRaycasts`/`interactable`
  3 each, `Graphic.set_color` 2); all 19 `DemoShowcase` field stores; constants 0.585, 0.245,
  0.165, 0.33, 0.42, −4; **no surviving `Build` call site** (only method end at line 10498).
- `PlayRoutine.MoveNext`: RVA `0x1b5a30`, 118 B, lines 1850–1906, 30 IL lines; 3 unmanaged
  loads + 1 indirect jump + `ldc.i4 11; cgt` state range. `ShowChapter.MoveNext`: RVA
  `0x1b5eb4`, 106 B, lines 2509–2564, 26 IL lines; 1 unmanaged load + 1 indirect jump +
  `ldc.i4 8; cgt`. Both bodies are irrecoverably lost stubs — only fields, state count and
  method references survive.
- `.ctor` IL contains the 8 `ui.demo.*` static keys (`s_normal`, `s1`, `m_normal`, `m1`
  title/caption; IL order differs from prose listing only).

### Per-method IL-loss blockers

Full machine-readable inventory: `taming/tam15/helpers/agent-49/evidence/blockers_demoshowcase.json`.
DemoShowcase class IL = 92 methods, 8,458 IL lines, 142 notes:
55 unresolved calls, 59 unmanaged loads, 3 indirect jumps, 2 indirect calls, 2 invalid
instructions, 21 stack/operand warnings. 66 methods are note-free.

- **True blockers (3):**
  1. `DemoShowcase::Build` — pseudo-IL stack-argument erasure: all layout geometry/font/
     alignment values are inferred (HYPOTHESIS); lazy call from PlayRoutine state 0 is
     HYPOTHESIS because Build has no caller.
  2. `<PlayRoutine>d__53::MoveNext` — body lost (118 B stub); 11-state flow, page order,
     fades, 0.8 s click lock, end/outro text keys HYPOTHESIS.
  3. `<ShowChapter>d__55::MoveNext` — body lost (106 B stub); 8-state flow, 0.5 s / 0.35 s
     timings, chapter number 1, `ui.chapter.label`/`ui.chapter.1` keys HYPOTHESIS.
- **Partial IL loss resolved by tam08 WIP (5 + isolated notes):** `SetDots` (18 notes),
  `ShowCard` (21), `NewRow` (7), `NewText` (7), `NewImage` (7), plus isolated notes in
  `Slide::GetImages` (3), `ButtonFx::Update` (2), `ShowShots.MoveNext` (1),
  `WaitClick.MoveNext` (1), `Breathing` (1), `Start`/`PickLanguage`/`NewTextButton`
  (stack warnings), ctor/Reset stubs. Unresolved addresses: `@18032C750` x14,
  `@18032B9E0` x13, `@18032B9C0` x8, `@18032C370` x6, `@180002430` x4, `@1803B1560` x3,
  `@18101C140` x2, `@1803F2F90` x2, `@180335080` x2, `@181B8AB00` x1.
- **WIP→a18 change surface:** only `Build`, `PlayRoutine.MoveNext`, `ShowChapter.MoveNext`
  plus removal of `using Cpp2ILInjected;` differ; all other methods are byte-identical to
  tam08 WIP (`tam08_wip_DemoShowcase.cs`, 89,056 B sha256 `351ac731...`, 2,968 lines;
  its 49 markers were exactly Build 43 + PlayRoutine 4 + ShowChapter 2).
- **Untagged inferred semantics inherited from tam08:** a18's 8 HYPOTHESIS labels do not
  cover six inferences that tam08 documented only in its report/blocker_inventory:
  `Breathing` pulse `0.5+0.5*sin(t*3)` (a18 L1441–1447, note comment but no HYPOTHESIS tag),
  click-hint initial color `WithAlpha(textColor,0)` (L939, L1114), ShowShots crossfade
  `WithAlpha(Color.white, Clamp01(t/poseFadeSeconds))` (L1018), SetDots normal/hover
  colors (L1469–1470), ShowCard link colors (L1535), rebuilt foreach/for loops (L1451,
  L1466, L1524). Also tam08's report prose says the SetDots label was reconstructed as
  U+25CF `●`, but committed code in baseline raw L1716, WIP L1274 and a18 L1475 all use
  `"?"`, matching SetDots IL line 5574 `ldstr "?"` — the prose is stale; the code is fine.
- **Unverified text keys:** `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`,
  `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1` are not in
  the recovered DLL UTF-16LE string scan (only `ui.demo.click` and `ui.chapter` prefix are);
  a18's claim that they exist in Taming `UITexts` is prior-session evidence only, and
  `git grep` on origin/main and origin/agent-18/help-tam13 finds them only in a18's own
  branch/report. No Taming UITexts export was available locally to re-verify.

## Changes

All on branch `agent-49/help-tam15` under `taming/tam15/helpers/agent-49/` and this report:

- `candidate/a18-verbatim/DemoShowcase.cs` — verbatim a18 override (sha256
  `bdfe1ff8...`, 53,265 B, 1,915 lines) verified 0/0 on canonical baseline.
- `candidate/a49-hypothesis-labelled/DemoShowcase.cs` — a18 logic with 8 added
  `// HYPOTHESIS:` comments on the inherited inferred sites (16 HYPOTHESIS labels,
  54,134 B, 1,922 lines, sha256 `e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722`);
  recompiled: identical 0/0 and 12,256/110/278/276 totals, 0 regressions.
- `evidence/demoshowcase_audit.json` — structured audit (IL inventory, 65 evidence
  checks, compile deltas, 55 a18-method↔IL mappings, inferred-semantics cross-check,
  WIP→a18 hunks, labelled-candidate compile, provenance + log hashes).
- `evidence/blockers_demoshowcase.json` — 26 blockers with RVA, code size, dump lines,
  note messages, category and a18 resolution status.
- `evidence/demoshowcase_method_audit.md`, `evidence/il_evidence_check.txt`.
- `tools/{parse_demo_il,extract_cs_methods,audit_demoshowcase,finalize_evidence}.py`.

No edits to board files, bin/**, other agents' reports, or main.

## Verification

- Baseline compile (workdir `C:\dgps4-a49\work\tam15`):
  `python C:\taming\compile_real.py --src baseline --log logs\baseline.log --json logs\baseline.json`
  → 12849 err / 111 files / 277 zero / 275 zero+0mk (23,496 markers).
- Candidate compile:
  `python C:\taming\compile_real.py --src cand_a18 --log logs\a18.log --json logs\a18.json`
  → 12256 err / 110 files / 278 zero / 276 zero+0mk; per-file diff only `DemoShowcase.cs`.
- Labelled candidate compile:
  `python C:\taming\compile_real.py --src cand_a49_labeled --log logs\a49_labeled.log --json logs\a49_labeled.json`
  → 12256 err / 110 files / 278 zero / 276 zero+0mk; diff only `DemoShowcase.cs 593→0` errors, `679→0` markers.
- Fresh IL dump: `C:\taming\ilspy11\ilspycmd.cmd -il C:\taming\GameAssemblies\Assembly-CSharp.dll`
  → 27,212,913 B, sha256 `1ad39138...`.
- `python tools\parse_demo_il.py analysis\demoshowcase_il_inventory.json` → 92 methods,
  8458 IL lines, 55 unresolved / 59 unmanaged / 3 indirect jump.
- `python tools\audit_demoshowcase.py` → 65/65 evidence checks PASS, 0 FAIL; blockers 26
  (2 body_lost_stub, 1 pseudo_il_stack_arg_damage, 5 partial_il_loss, 18 isolated_il_note);
  WIP→a18 only 3 damaged methods touched = True.
- `python tools\finalize_evidence.py` → labelled candidate sha256 `e058ca31...`,
  markers 0, HYPOTHESIS 16, regressions none; tree manifests recorded.
- Cross-check: tam08 `target_blockers.json` independently reports the same 142
  `NoteDecompilerIssue` calls / 59 unmanaged / 3 indirect jumps on the same DLL variant
  (its filtered IL copy 398,392 B sha256 `0556ff45...`).
- Not verified: Unity import/compile of the override, runtime behavior, device layout
  screenshots, and the 7 text keys above — host-only Roslyn harness.

## Handoff / Next steps

1. Owner agent-21: integrate `candidate/a49-hypothesis-labelled/DemoShowcase.cs` (or the
   verbatim a18 file) as `taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`;
   record it as a clean 0/0 compile override with PARTIAL fidelity caveats, not as fully
   IL-recovered behavior.
2. Validate the 7 runtime text keys against the live Taming `Localization/UITexts` table
   before running the demo; if any key is missing or different, fix `PlayRoutine.MoveNext`
   / `ShowChapter.MoveNext` accordingly (both are HYPOTHESIS reconstructions).
3. Add device/Editor screenshot comparison for `Build()` layout numbers (HYPOTHESIS) and
   verify the lazy `Build()` call site (Build has no surviving caller in IL).
4. Keep `Breathing`, click-hint/crossfade/SetDots/ShowCard colors and rebuilt loops flagged
   as inferred (the labelled copy does this at source level).
5. For a46/verifier: cross-check my JSON and, if a fresh ILSpy11-derived candidate is
   preferred, it needs the 18 CS1525 ref-cast fixes plus resolution of 766 active markers —
   not a 0/0 deliverable as-is.
