# tam15 helper agent-49 — DemoShowcase.cs reconstructability audit

Audit of the **DemoShowcase.cs** full-file override candidate from
`origin/agent-18/help-tam13` @ `523ff0f2` against the recovered
`Assembly-CSharp.dll` IL, on the canonical wave-3 baseline (388 sources, 271 refs).
Round 2 adds the owner-requested method-by-method verification
(`PickLanguage`, `Slide::GetImages`, `DemoShowcase::.ctor`, `ButtonFx::Update`, `Build`).

## Verdict

- **Compile/markers: PASS** — on the canonical wave-3 baseline
  (12,849 errors / 111 files with errors / 23,496 markers / 275 zero-error+0-marker)
  the a18 override gives `DemoShowcase.cs` **593 -> 0 errors**, **679 -> 0 markers**,
  **0 regressions** in the other 387 files; totals **12,256 errors / 110 files / 278 zero / 276 zero+0-marker**.
- **IL fidelity: CONDITIONAL / PARTIAL** — 3 methods had unrecoverable IL damage:
  `Build()` (RVA `0x16084`, 12,922 B; stack arguments erased -> layout numbers HYPOTHESIS;
  no surviving call site -> lazy call HYPOTHESIS), `<PlayRoutine>d__53::MoveNext`
  (RVA `0x1b5a30`, 118 B stub; body lost -> flow/timings/text keys HYPOTHESIS),
  `<ShowChapter>d__55::MoveNext` (RVA `0x1b5eb4`, 106 B stub; body lost -> flow/timings HYPOTHESIS).
  In addition, **7 inferred-semantics sites are not tagged `HYPOTHESIS` in a18's source**:
  6 inherited from the tam08 WIP (Breathing pulse, click-hint initial color, ShowShots
  crossfade, SetDots/ShowCard colors, loop rebuilds) plus **`ButtonFx::Update`** (hover/press
  tween), found by the owner-requested round-2 verification.
- **Round-2 method verdicts (49/49 checks PASS):**
  - `DemoShowcase::PickLanguage` — `IL_CONFIRMED`: `int[3] order = { UIText.Language, 2, 1 }`,
    null/empty guard, first loop returns `images[order[i]]`, fallback loop returns first non-null, else `null`.
  - `Slide::GetImages` — `IL_CONFIRMED_STRUCTURE_PLUS_FORCED_FIELD_FILL`: `new List<Sprite>()`,
    2x `PickLanguage`, 2x `List<Sprite>.Add`, `morePoses` loop; the unmanaged-load-erased argument
    is filled as `morePose.images` (the only `Sprite[]` member of `Shot`).
  - `DemoShowcase::.ctor` — `IL_CONFIRMED`: 15 `ldstr` in order (8 `ui.demo.*` keys, Patreon/Ci-en/X
    labels + URLs, `Scenes/StartMenu`), 4x `Sprite[5]` `Shot.images`, `fadeSeconds 0.5`,
    `poseSeconds 3.5`, `poseFadeSeconds 0.8`, `chapterHoldSeconds 2.5`, `chapterFadeSeconds 0.8`,
    `requestedShot -1`, `showOnLoadAfterChoice true`, and all 7 packed Color32 constants
    (backgroundColor `0xFF0A0B0E`, frameColor `0xFFAED2E8`, textColor `0xFFD8E8F3`,
    subTextColor `0xFF96A9B9`, sColor `0xFF6252F1`, mColor `0xFFD07037`, chapterColor `0xFF6EC2E6`).
  - `ButtonFx::Update` — `PARTIAL_IL_LOSS_UNTAGGED_INFERENCE_IN_A18`: lifted IL keeps the fields
    (`hovering`/`pressing`/`k`/`fill`/`label`), `unscaledDeltaTime`, `ldc.r4` 7/18/3/1/-1/0,
    `Vector3.one`, `localScale`, smoothstep `k*k*(3-2k)` and 2x `Graphic::set_color`, but loses
    `Mathf.Abs`/`Clamp01`/`Sign`, the `0.04f` press factor, the `hoverScale` multiplier and
    `Color.Lerp` targets. a18's tween formula is inferred and untagged; blocker reclassified
    `isolated_il_note -> partial_il_loss` (blocker counts now partial 6 / isolated 17 / body_lost 2 / pseudo 1).
  - `DemoShowcase::Build` — `PARTIAL_PSEUDO_IL_STACK_ARG_DAMAGE`: RVA `0x16084`, 12,922 B,
    34 `NoteDecompilerIssue` (9 unresolved + 25 unmanaged), counts `GetTypeFromHandle` 73,
    `SetParent` 8, `Stretch` 8, `NewText` 7, `NewImage` 5, `NewRow` 2, `SetActive` 3,
    20 `stfld` sites over 19 distinct fields (`zoomRoot` twice), constants 0.585/0.245/0.165/0.33/0.42/-4,
    no surviving `Build()` caller; stack arguments erased -> layout/geometry HYPOTHESIS.
  - **Placeholder / fake-pass scan clean:** 0 TODO/FIXME/NotImplemented/placeholder/HACK/unsafe/
    Cpp2IL/`//IL_`/NoteDecompilerIssue/`Method not found @` in a18; all 7 `NotSupportedException`
    throws are inside compiler-generated `IEnumerator.Reset()`; the single `return null;` is
    `PickLanguage`'s IL-confirmed fallback; 20 explicit `throw new NullReferenceException()` vs 13
    in raw baseline are Cpp2IL null-check expansions, not placeholders.
- **Unverified text keys**: `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`,
  `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1` are not in
  the recovered DLL string scan; they are only claimed as prior-session Taming UITexts evidence
  in a18's report. `ui.demo.click` is present.

## Deliverables

| Path | Description |
|---|---|
| `evidence/demoshowcase_audit.json` | Structured audit: IL inventory, 65/65 evidence checks, compile deltas, per-method a18-vs-IL mapping, inferred-semantics cross-check, WIP->a18 diff, requested-method verification, verdict, provenance. |
| `evidence/blockers_demoshowcase.json` | 26 IL methods carrying 142 `NoteDecompilerIssue` sites, categorised into `body_lost_stub` (2), `pseudo_il_stack_arg_damage` (1: Build), `partial_il_loss` (6, incl. ButtonFx::Update), `isolated_il_note` (17), with exact dump lines, RVAs, code sizes, messages and a18 resolutions. |
| `evidence/demoshowcase_method_audit.md` | Readable per-method audit + verdict (incl. section 3b round-2 verification). |
| `evidence/il_evidence_check.txt` | Line-by-line verification of agent-18's `il_evidence.txt` claims against the local IL dump (65 PASS / 0 FAIL). |
| `evidence/requested_methods_verification.json` / `.md` | Owner-requested round-2 verification of `PickLanguage`, `GetImages`, `.ctor`, `ButtonFx.Update`, `Build` (49/49 checks PASS) + placeholder/fake-pass scan. |
| `candidate/a18-verbatim/DemoShowcase.cs` | Verbatim a18 tam13 override, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 53,265 B, 1,915 lines, 8 HYPOTHESIS labels, 0 markers. |
| `candidate/a49-hypothesis-labelled/DemoShowcase.cs` | Same logic with 9 additional `// HYPOTHESIS:` comments covering all 7 untagged inferred-semantics sites (6 tam08-inherited + ButtonFx.Update; 17 labels total), sha256 `1d3ea3e89f9ab2776530c18eb0b94c014cddded1755e25e5fdd35ee9ae1069b1`, 54,429 B, 1,923 lines, 0 markers, same compile result. |
| `tools/*.py` | Audit scripts (`parse_demo_il`, `extract_cs_methods`, `audit_demoshowcase`, `finalize_evidence`, `verify_requested_methods`; paths point at the local harness and can be adjusted for reruns). |

## Key evidence

- DLL: 3,726,848 B sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.
- Full IL dump (`ilspycmd 11.3.0.10298 -il`, 27,212,913 B): sha256 `1ad39138f3654cb1440b1f920bbd70bd6f117535b8986cd94ef3e4f3f461fbb7`.
- Filtered class IL (LF, trailing newline stripped): 385,550 B sha256 `77eb0560fc4740c70707983769db6035c339e93c5f4fa2c15b8c40b36bc91c83`.
- DemoShowcase IL: 92 methods, 8,458 IL lines, 142 `NoteDecompilerIssue` sites:
  55 unresolved calls, 59 unmanaged loads, 3 indirect jumps, 2 indirect calls,
  2 invalid instructions, 21 stack warnings.
- Unresolved call addresses: `@18032C750` x14, `@18032B9E0` x13, `@18032B9C0` x8,
  `@18032C370` x6, `@180002430` x4, `@1803B1560` x3, `@18101C140` x2,
  `@1803F2F90` x2, `@180335080` x2, `@181B8AB00` x1.
- WIP -> a18 touches only `Build`, `<PlayRoutine>d__53::MoveNext`, `<ShowChapter>d__55::MoveNext`
  plus removal of `using Cpp2ILInjected;`; all other methods are byte-identical to tam08 WIP.
- Fresh ILSpy11 decompile alternative (`ilspy_all/DemoShowcase.cs`, 766 markers) compiles with
  18 CS1525 errors only (18 `(T)(ref x)` ref-cast artifacts); fixing those would give 0 errors
  but still 766 active markers, so it is not a 0/0 deliverable.
- Compile harness this run: `C:\taming\compile_real.py` with Roslyn csc from dotnet SDK 11.0.101
  and 271 refs from `C:\taming\unityrefs\refs2`; baseline log reproduced 12,849/111/277/275.

## Recommended owner action

Integrate `candidate/a49-hypothesis-labelled/DemoShowcase.cs` (or the verbatim a18 file) as
`taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`; keep the partial-fidelity
caveat and runtime text-key validation as open items. If a18 verbatim is used, carry the
`ButtonFx.Update` HYPOTHESIS label and the other 6 inferred-semantics labels.
