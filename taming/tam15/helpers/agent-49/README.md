# tam15 helper agent-49 — DemoShowcase.cs reconstructability audit

Audit of the **DemoShowcase.cs** full-file override candidate from
`origin/agent-18/help-tam13` @ `523ff0f2` against the recovered
`Assembly-CSharp.dll` IL, on the canonical wave-3 baseline (388 sources, 271 refs).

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
  In addition, 6 inferred semantics inherited from the tam08 WIP are **not** tagged
  `HYPOTHESIS` in a18's source (Breathing pulse, click-hint initial color,
  ShowShots crossfade, SetDots/ShowCard colors, loop rebuilds).
- **Unverified text keys**: `ui.demo.end.title`, `ui.demo.end.sub`, `ui.demo.outro.title`,
  `ui.demo.outro.sub`, `ui.demo.click_title`, `ui.chapter.label`, `ui.chapter.1` are not in
  the recovered DLL string scan; they are only claimed as prior-session Taming UITexts evidence
  in a18's report. `ui.demo.click` is present.

## Deliverables

| Path | Description |
|---|---|
| `evidence/demoshowcase_audit.json` | Structured audit: IL inventory, 65/65 evidence checks, compile deltas, per-method a18-vs-IL mapping, inferred-semantics cross-check, WIP->a18 diff, verdict. |
| `evidence/blockers_demoshowcase.json` | 26 IL methods carrying 142 `NoteDecompilerIssue` sites, categorised into `body_lost_stub` (2), `pseudo_il_stack_arg_damage` (1: Build), `partial_il_loss` (5), `isolated_il_note` (18), with exact dump lines, RVAs, code sizes and messages. |
| `evidence/demoshowcase_method_audit.md` | Readable per-method audit + verdict. |
| `evidence/il_evidence_check.txt` | Line-by-line verification of agent-18's `il_evidence.txt` claims against the local IL dump (65 PASS / 0 FAIL). |
| `candidate/a18-verbatim/DemoShowcase.cs` | Verbatim a18 tam13 override, sha256 `bdfe1ff8ecebfd5fdf65ef8cbcd6659cc7719b358d037d2962f77516a6ead262`, 53,265 B, 1,915 lines, 8 HYPOTHESIS labels, 0 markers. |
| `candidate/a49-hypothesis-labelled/DemoShowcase.cs` | Same logic with 8 additional `// HYPOTHESIS:` comments on the inherited inferred sites (16 labels total), sha256 `e058ca31b653655f4f2560c8403f558a56a66e6e994b535fc1d6522d22c3f722`, 54,134 B, 1,922 lines, 0 markers, same compile result. |
| `tools/*.py` | Audit scripts (paths point at the local harness; adjust `C:\taming` / `C:\dgps4-a49\work\tam15` for reruns). |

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

## Recommended owner action

Integrate `candidate/a49-hypothesis-labelled/DemoShowcase.cs` (or the verbatim a18 file) as
`taming/overrides/Assets/Scripts/Assembly-CSharp/DemoShowcase.cs`; keep the partial-fidelity
caveat and runtime text-key validation as open items.
