# tam16 IL-loss blocker audit (cluster B) - agent-52 independent audit

Helper slice 3 deliverable: independent audit of the recovered `Assembly-CSharp.dll` IL
loss for the three wave-3 cluster-B targets, using fresh `ilspycmd -il` dumps of the
recovered DLL and the calibrated wave-3 Roslyn harness. No owner/helper claims were
reused as inputs; every number below was regenerated on this RDP.

## Inputs

- Recovered assembly: `C:\taming\GameAssemblies\Assembly-CSharp.dll` (3726848 B, sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`)
- IL dumper: ILSpy `ilspycmd` 11.3.0.10298 (`-il -t <type> Assembly-CSharp.dll`); dumps kept local under `work/tam16/il/` (large, not committed):
  - CommandExecutor: `CommandExecutor.il.txt` 2064316 B sha256 `5f782c9bc6242f04748d7850b905902130bbe29509918eb1c6cc9e9a4437b3ac`
  - MassageTutorial: `MassageTutorial.il.txt` 577671 B sha256 `d03848e84a0b28c3dd10ba534438cce88d4a6e5aa9d6718163b7921ce3525563`
  - MeasureDetailPage: `MeasureDetailPage.il.txt` 413509 B sha256 `5bafb2e590e94fc88aa343bcb3d291e1a4e3165aa7b322304b3206c1cd380240`
- Wave-3 baseline tree: raw388 + 4 parse fixtures + tam02(228) + tam09(2) + tam10(12) + tam11(10) + tam12_cand(253) + tam13(26) = 388 sources;
  tree sha256 `c9f8f268c9b4eaad41d802d81f8f25637c7095f6bfe00ecff22cf3c1e5d40203`; 271 refs; real Unsafe.dll sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`.
- Fresh baseline Roslyn compile reproduced on this RDP: 12849 errors / 111 files / 23496 active markers / 275 zero-error+0-marker / 0 hard markers (388 sources, 271 refs).
- `Cpp2ILInjected.Cpp2ILHelpers.NoteDecompilerIssue(string)` in the recovered DLL is a literal no-op
  (`IL_0000: ret`, code size 1, RVA 0x26be, checked with `ilspycmd -il -t Cpp2ILInjected.Cpp2ILHelpers`), so
  the `NoteDecompilerIssue` calls are inert markers of Cpp2IL IL loss, not runtime behavior.

## Summary

| File | Baseline supplier | Baseline sha256 (16) | Compile err/mk/hard | raw388 markers | baseline markers | ilspy_all markers | IL methods | IL methods w/ note | IL note calls | Unresolved addrs (MNF/unmanaged) |
|---|---|---|---|---|---|---|---|---|---|---|
| CommandExecutor | tam12_cand | `6be16383fd1bf876` | 422 / 1476 / 0 | 1480 | 1476 | 1542 | 569 | 193 | 583 | 59 (15/44) |
| MassageTutorial | raw388 | `5ced5b85ef9dc9d2` | 420 / 639 / 0 | 639 | 639 | 893 | 158 | 55 | 233 | 19 (15/4) |
| MeasureDetailPage | raw388 | `3aa4104bbdb51def` | 403 / 717 / 0 | 717 | 717 | 874 | 47 | 23 | 255 | 16 (13/3) |

Baseline file hashes (sha256) and raw388 hashes:
- **CommandExecutor** baseline `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d` (527872 B, 18672 lines); raw388 `138680243cb1a96b60ce116cdc4eeb8d2abaf5c90cff8f5e97b32914af451a7e` (528530 B, 18679 lines).
- **MassageTutorial** baseline `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c` (166704 B, 5940 lines); raw388 `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c` (166704 B, 5940 lines).
- **MeasureDetailPage** baseline `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e` (165655 B, 4482 lines); raw388 `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e` (165655 B, 4482 lines).

Marker composition (`//IL_`, `NoteDecompilerIssue`, `Method not found @` string occurrences):

| File | Variant | //IL_ | NoteDecompilerIssue | Method not found @ | total | hard markers |
|---|---|---|---|---|---|---|
| CommandExecutor | raw388 | 890 | 414 | 176 | 1480 | 2 |
| CommandExecutor | baseline | 890 | 410 | 176 | 1476 | 0 |
| CommandExecutor | ilspy_all | 952 | 414 | 176 | 1542 | 2 |
| MassageTutorial | raw388 | 361 | 194 | 84 | 639 | 0 |
| MassageTutorial | baseline | 361 | 194 | 84 | 639 | 0 |
| MassageTutorial | ilspy_all | 615 | 194 | 84 | 893 | 0 |
| MeasureDetailPage | raw388 | 427 | 244 | 46 | 717 | 0 |
| MeasureDetailPage | baseline | 427 | 244 | 46 | 717 | 0 |
| MeasureDetailPage | ilspy_all | 584 | 244 | 46 | 874 | 0 |

Hard-marker notes (`/*Error`, `Error near IL_`, `Stack underflow`, `void x =`):
- raw388 CommandExecutor has 2 hard markers (`/*Error: End of method reached without returning.*/;` at raw388 lines 10660 and 10675, in `<StartOutfitChangeFlow>b__2` / `b__3`).
  The tam12_cand baseline already replaced those two lambdas with `onOutfitChange(); onFinish();` + IL-evidence comments (raw388->baseline delta: -2 hard, -4 NoteDecompilerIssue), so baseline hard=0.
- raw388 MassageTutorial and MeasureDetailPage have 0 hard markers; baseline 0.
- ilspy_all (fresh ILSpy-11 decompile) reproduces the same 2 hard markers in CommandExecutor.

## Blocker taxonomy (IL-loss categories present in the 3 DLL IL dumps)

| NoteDecompilerIssue category | CommandExecutor | MassageTutorial | MeasureDetailPage | Meaning / recovery path |
|---|---|---|---|---|
| `Unmanaged memory load` | 179 | 78 | 176 | Cpp2IL could not resolve a data/stack-relative memory load; emitted placeholder load + note. Needs original data/register mapping; otherwise HYPOTHESIS. |
| `Method not found @` | 177 | 83 | 46 | Cpp2IL could not resolve the callee at native VA @ADDR; emitted call-site loss + note. Needs disassembly of the native function / matching managed signature; otherwise HYPOTHESIS. |
| `Warning` | 170 | 42 | 9 | Cpp2IL stack/local warning (non-empty stack, 'this' local missing, ...); body may be mis-typed/truncated. Must be reviewed against IL. |
| `Unknown call target` | 30 | 6 | 1 | Call target operand could not be classified (e.g. il2cpp_value_box). Needs IL pattern / helper identification. |
| `Indirect jump` | 9 | 4 | 3 | Delegate/virtual indirect jump not devirtualized. Needs call-site reconstruction (see tam12 lambda recovery). |
| `Not implemented instruction` | 9 | 2 | 10 | x86 instruction not implemented by Cpp2IL (e.g. sbb eax,eax, imul r8d, jp short, ucomisd...). Logic lost; needs manual translation/HYPOTHESIS. |
| `Indirect call` | 4 | 17 | 10 | Indirect delegate invoke not resolved (should have been resolved before IL gen). |
| `Invalid instruction` | 4 | 1 | 0 | Cpp2IL invalid instruction / jump target not found in method (e.g. jump target missing). |
| `other: Invalid numeric operand: "pussy.soaked"` | 1 | 0 | 0 | Cpp2IL mis-parsed an operand; one occurrence in CommandExecutor. |

Category counts are calls in the DLL IL; raw baseline C# contains fewer `NoteDecompilerIssue` calls
(see next section), so the committed marker count understates the true number of IL-loss sites.

## Decompiler-note drift: DLL IL notes vs baseline C# active markers

The DLL IL contains `NoteDecompilerIssue` call sites that are **absent** from the C# baseline sources.
Therefore a candidate override that only deletes visible markers / compiles clean can still sit on top of
unresolved IL loss that was never annotated in the source it was edited from. Verification must treat
clean compile as necessary but not sufficient, and reviewers must check recovered semantics against the
IL dump (this audit's per-method JSON) for the affected methods.

| File | IL note calls in DLL | Baseline C# NoteDecompilerIssue calls | Calls missing from baseline C# | Distinct missing | Calls extra in baseline C# |
|---|---|---|---|---|---|
| CommandExecutor | 583 | 414 | 173 | 16 | 4 |
| MassageTutorial | 233 | 194 | 42 | 6 | 3 |
| MeasureDetailPage | 255 | 244 | 11 | 5 | 0 |

Breakdown of missing/extra note messages (baseline vs DLL IL):
### CommandExecutor

Missing from baseline C# (present in DLL IL):
- 69 x `Warning: Method ends with non empty stack (-28), the output could be wrong!`
- 57 x `Warning: 'this' local not found (operand: rcx)`
- 17 x `Warning: Method ends with non empty stack (-48), the output could be wrong!`
- 5 x `Warning: Method ends with non empty stack (-58), the output could be wrong!`
- 3 x `Warning: Method ends with non empty stack (-38), the output could be wrong!`
- 3 x `Warning: Method ends with non empty stack (-A0), the output could be wrong!`
- 3 x `Warning: Method ends with non empty stack (-A8), the output could be wrong!`
- 3 x `Warning: Method ends with non empty stack (-E8), the output could be wrong!`
- 2 x `Indirect call: v4.invoke_impl (System.IntPtr) (should have been resolved before IL gen)`
- 2 x `Indirect jump: v52 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)`
- 2 x `Unmanaged memory load: [v12 @ rax_v2 (System.NotSupportedException)+8]`
- 2 x `Warning: Method ends with non empty stack (-68), the output could be wrong!`
- 2 x `Warning: Method ends with non empty stack (-88), the output could be wrong!`
- 2 x `Warning: Method ends with non empty stack (-90), the output could be wrong!`
- ... 4 more distinct messages, see `il_loss_audit.json`.
Extra in baseline C# (not in DLL IL note multiset):
- 1 x `Unmanaged memory load: [1829A6A47]`
- 1 x `Unmanaged memory load: [1829A6A48]`
- 1 x `Unmanaged memory load: [v187 @ rax_v6 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]`
- 1 x `Unmanaged memory load: [v212 @ rax_v9 (System.ValueTuple`3<System.Boolean, System.Boolean, System.Boolean>)+2]`

### MassageTutorial

Missing from baseline C# (present in DLL IL):
- 26 x `Warning: Method ends with non empty stack (-28), the output could be wrong!`
- 10 x `Warning: 'this' local not found (operand: rcx)`
- 3 x `Warning: Method ends with non empty stack (-38), the output could be wrong!`
- 1 x `Warning: Method ends with non empty stack (-180), the output could be wrong!`
- 1 x `Warning: Method ends with non empty stack (-98), the output could be wrong!`
- 1 x `Warning: Method ends with non empty stack (-A8), the output could be wrong!`
Extra in baseline C# (not in DLL IL note multiset):
- 1 x `Method not found @18032B9E0`
- 1 x `Unmanaged memory load: [1829A72C2]`
- 1 x `Unmanaged memory load: [1829A72C3]`

### MeasureDetailPage

Missing from baseline C# (present in DLL IL):
- 4 x `Warning: Method ends with non empty stack (-28), the output could be wrong!`
- 2 x `Indirect jump: v12 @ rax_v2 (System.IntPtr) (should have been resolved before IL gen)`
- 2 x `Warning: Method ends with non empty stack (-70), the output could be wrong!`
- 2 x `Warning: Method ends with non empty stack (-C0), the output could be wrong!`
- 1 x `Warning: Method ends with non empty stack (-78), the output could be wrong!`

## Compiler-generated vs game-code blockers

The IL dumps contain compiler-generated state machines / lambdas (nested type or method name contains `<`, `>`, or `d__`). Splitting note calls into compiler-generated vs game-code shows that a large share of the raw note counts is iterator/closure boilerplate rather than lost gameplay logic:

| File | Generated methods w/ notes | Generated note calls | Game-code methods w/ notes | Game-code note calls | Generated IEnumerator.Reset methods | Reset note calls | Addresses used only in Reset |
|---|---|---|---|---|---|---|---|
| CommandExecutor | 101 | 304 | 92 | 279 | 51 | 207 | 18032C750 |
| MassageTutorial | 22 | 77 | 33 | 156 | 10 | 40 | 18032C750 |
| MeasureDetailPage | 2 | 2 | 21 | 253 | 0 | 0 | - |

Observed IL pattern (confirmed from dump bodies, not inferred): every compiler-generated `System.Collections.IEnumerator.Reset` body contains `NoteDecompilerIssue("Method not found @18032C750")`, `newobj System.NotSupportedException::.ctor()`, stores, and a `throw`; the address `18032C750` appears **only** inside those Reset methods (CE 51 methods / 102 uses; MT 10 methods / 20 uses). This is standard C# iterator Reset boilerplate (`throw new NotSupportedException()`), not gameplay logic; HYPOTHESIS: 18032C750 is the IL2CPP runtime helper behind the NotSupportedException ctor/throw, but the boilerplate classification follows directly from the method bodies.

Similarly, `18032B9C0` / `18032C370` call sites in generated `MoveNext` and in game-code methods sit directly next to `newobj System.IndexOutOfRangeException::.ctor()` / `throw` blocks and exception-helper dispatch (`ldloc; throw`), consistent with IL2CPP exception/throw helpers rather than lost game methods (HYPOTHESIS on the exact helper identity; call-site pattern is observed IL).

Game-code method counts are therefore the better workload estimate for recovery:
- **CommandExecutor** game-code top methods: ExecuteOrder 45, ExecuteTouch 14, TriggerOutfitExpression 14, GetRageQuitTokens 9, ApplyTouchEffects 7, OnSexTick 7, OnStrainOutfitChoice 7, OnStrainAssShakeChoice 6.
- **MassageTutorial** game-code top methods: BuildUI 48, ApplyTexts 23, IsCalm 14, VisibleRect 11, CreateImage 6, CreateText 6, Update 6, ApplyHole 5.
- **MeasureDetailPage** game-code top methods: Bind 99, Refresh 38, FitColumns 37, CreateLayout 25, Format 14, Place 6, Step 6, CreateMarker 5.

## Per-file blocker detail

### CommandExecutor (`Reception/Controllers/CommandExecutor.cs`)

- Baseline: 422 Roslyn errors / 1476 active markers / 0 hard markers (supplier tam12_cand, sha256 `6be16383fd1bf876f4f59a23424319d8d57add32745723ccde1aa42ab64de30d`).
- DLL IL: 569 methods, 193 with >=1 note, 583 note calls; categories: Unmanaged memory load=179, Method not found @=177, Warning=170, Unknown call target=30, Indirect jump=9, Not implemented instruction=9, Indirect call=4, Invalid instruction=4, other: Invalid numeric operand: "pussy.soaked"=1.
- Unresolved native addresses: 59 distinct (15 Method-not-found, 44 unmanaged-load).
  Top addresses: `18032C750` x102, `1804332D0` x12, `180427E70` x10, `18032B9C0` x8, `18032C370` x7, `1803EDE40` x7, `18041E250` x7, `180482B60` x6, `180433420` x5, `180405B20` x4, `180433BF0` x3, `1829A69DE` x3, `1804333E0` x2, `180552BE0` x2, `1829A69AD` x2.

Methods with IL-loss notes (193 total, top 20 shown; full list in `il_loss_audit.json`):

| Method key | notes | categories | addresses |
|---|---|---|---|
| `CommandExecutor::ExecuteOrder` | 45 | Method not found @=23, Unmanaged memory load=16, Unknown call target=6 | 18032B9C0, 18032C370, 18041E250, 1804332D0 |
| `CommandExecutor::ExecuteTouch` | 14 | Unmanaged memory load=12, Method not found @=1, Indirect jump=1 | 18041E250, 1829A69E8 |
| `CommandExecutor::TriggerOutfitExpression` | 14 | Unmanaged memory load=13, Warning=1 |  |
| `CommandExecutor::GetRageQuitTokens` | 9 | Unmanaged memory load=9 |  |
| `'<WorkFocusFlowCoroutine>d__63'::System.Collections.IEnumerator.Reset` | 7 | Method not found @=3, Unmanaged memory load=2, Warning=2 | 18032B9C0, 18032C750 |
| `CommandExecutor::ApplyTouchEffects` | 7 | Unknown call target=4, Unmanaged memory load=2, Warning=1 | 1829A69EA, 1829A69F1 |
| `CommandExecutor::OnSexTick` | 7 | Unmanaged memory load=2, Unknown call target=2, Method not found @=2, Warning=1 | 1803EDE40, 1829A69CC, 1829A69F6 |
| `CommandExecutor::OnStrainOutfitChoice` | 7 | Unmanaged memory load=7 | 1829A69AF |
| `CommandExecutor::OnStrainAssShakeChoice` | 6 | Unmanaged memory load=5, Warning=1 |  |
| `CommandExecutor::OnStrainChoice` | 6 | Unmanaged memory load=5, Warning=1 |  |
| `CommandExecutor::OnStrainMasturbationChoice` | 6 | Unmanaged memory load=5, Warning=1 |  |
| `CommandExecutor::TriggerOrderExpression` | 6 | Unmanaged memory load=5, Warning=1 |  |
| `'<AfterCumshotCoroutine>d__105'::MoveNext` | 5 | Method not found @=4, Not implemented instruction=1 | 180433420, 180433BF0 |
| `CommandExecutor::ExecuteOutfit` | 5 | Unmanaged memory load=4, Method not found @=1 | 1804332D0, 1829A69AD, 1829A69AE |
| `CommandExecutor::OnMyDickStrainChoice` | 5 | Unmanaged memory load=4, Warning=1 |  |
| `'<AfterCumshotCoroutine>d__105'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<AllowedTouchCoroutine>d__75'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<AnalBigToggleCoroutine>d__45'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<AnalClenchCoroutine>d__44'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<CheckTouchHead3Coroutine>d__78'::MoveNext` | 4 | Method not found @=2, Unknown call target=2 | 180405B20 |

### MassageTutorial (`MassageTutorial.cs`)

- Baseline: 420 Roslyn errors / 639 active markers / 0 hard markers (supplier raw388, sha256 `5ced5b85ef9dc9d2f44d6340bf18ed338f68c839a78cdf9336719e3a6be0a22c`).
- DLL IL: 158 methods, 55 with >=1 note, 233 note calls; categories: Method not found @=83, Unmanaged memory load=78, Warning=42, Indirect call=17, Unknown call target=6, Indirect jump=4, Not implemented instruction=2, Invalid instruction=1.
- Unresolved native addresses: 19 distinct (15 Method-not-found, 4 unmanaged-load).
  Top addresses: `18032B9C0` x20, `18032C370` x20, `18032C750` x20, `18032B9E0` x4, `180502790` x3, `180502690` x2, `1805027D0` x2, `180502850` x2, `180512670` x2, `1807F5DA0` x2, `18101C140` x2, `1803B1560` x1, `1803EDD20` x1, `180502750` x1, `1811B2C80` x1.

Methods with IL-loss notes (55 total):

| Method key | notes | categories | addresses |
|---|---|---|---|
| `MassageTutorial::BuildUI` | 48 | Unmanaged memory load=29, Method not found @=16, Indirect call=1, Unknown call target=1, Warning=1 | 18032B9C0, 18032B9E0, 18032C370 |
| `MassageTutorial::ApplyTexts` | 23 | Unmanaged memory load=10, Method not found @=10, Indirect call=2, Warning=1 | 18032B9C0, 18032C370 |
| `'<GuideTip>d__82'::MoveNext` | 16 | Method not found @=8, Unmanaged memory load=4, Unknown call target=3, Indirect call=1 | 18032B9C0, 18032C370 |
| `MassageTutorial::IsCalm` | 14 | Method not found @=9, Unmanaged memory load=5 | 180502690, 180502790, 1805027D0, 180502850 |
| `MassageTutorial::VisibleRect` | 11 | Unmanaged memory load=5, Indirect call=3, Not implemented instruction=2, Method not found @=1 | 1811B2C80 |
| `'<DoStep>d__86'::MoveNext` | 7 | Indirect call=6, Unmanaged memory load=1 | 1829A72D9 |
| `MassageTutorial::CreateImage` | 6 | Method not found @=4, Unmanaged memory load=2 | 18032B9C0, 18032C370 |
| `MassageTutorial::CreateText` | 6 | Method not found @=4, Unmanaged memory load=2 | 18032B9C0, 18032C370 |
| `MassageTutorial::Update` | 6 | Unmanaged memory load=3, Method not found @=2, Warning=1 | 180512670 |
| `MassageTutorial::ApplyHole` | 5 | Unmanaged memory load=4, Warning=1 |  |
| `MassageTutorial::ScreenBounds` | 5 | Method not found @=2, Indirect call=1, Unmanaged memory load=1, Warning=1 | 18101C140 |
| `'<CardInRoutine>d__120'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<ClickStep>d__85'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<CloseRoutine>d__132'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<DoStep>d__86'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<FadeRoot>d__131'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<FollowSceneFade>d__130'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<GuideRoutine>d__81'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<GuideTip>d__82'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<TipRoutine>d__91'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `'<WaitMassage>d__83'::System.Collections.IEnumerator.Reset` | 4 | Method not found @=2, Warning=2 | 18032C750 |
| `MassageTutorial::CardPosition` | 3 | Unmanaged memory load=3 |  |
| `'<GuideRoutine>d__81'::MoveNext` | 2 | Unmanaged memory load=1, Indirect jump=1 |  |
| `'<TipRoutine>d__91'::MoveNext` | 2 | Unmanaged memory load=1, Indirect jump=1 |  |
| `'<WaitMassage>d__83'::MoveNext` | 2 | Unmanaged memory load=1, Indirect jump=1 |  |
| `MassageTutorial::'<ScreenBounds>g__Add|126_0'` | 2 | Unmanaged memory load=2 |  |
| `MassageTutorial::AutoNextRects` | 2 | Method not found @=1, Warning=1 | 18032B9E0 |
| `MassageTutorial::HandlePartChanged` | 2 | Method not found @=1, Warning=1 | 180502750 |
| `MassageTutorial::LateUpdate` | 2 | Method not found @=1, Warning=1 | 1803B1560 |
| `MassageTutorial::PainRects` | 2 | Invalid instruction=1, Unmanaged memory load=1 |  |
| `MassageTutorial::ShowCard` | 2 | Unknown call target=2 |  |
| `MassageTutorial::Start` | 2 | Method not found @=2 | 1807F5DA0 |
| `'<>c'::'<ArousalRects>b__98_0'` | 1 | Method not found @=1 | 18032B9E0 |
| `'<>c'::'<Replay>b__80_0'` | 1 | Unmanaged memory load=1 | 1829A72C3 |
| `'<>c'::'<Start>b__79_0'` | 1 | Unmanaged memory load=1 | 1829A72C2 |
| `'<ClickStep>d__85'::MoveNext` | 1 | Indirect call=1 |  |
| `'<CloseRoutine>d__132'::MoveNext` | 1 | Indirect call=1 |  |
| `'<FollowSceneFade>d__130'::MoveNext` | 1 | Method not found @=1 | 1803EDD20 |
| `MassageTutorial::.ctor` | 1 | Unmanaged memory load=1 | 181F45A80 |
| `MassageTutorial::Area` | 1 | Indirect jump=1 |  |
| `MassageTutorial::ArousalRects` | 1 | Warning=1 |  |
| `MassageTutorial::AutoConfirmRects` | 1 | Warning=1 |  |
| `MassageTutorial::AutoListRects` | 1 | Warning=1 |  |
| `MassageTutorial::AutoSMRects` | 1 | Warning=1 |  |
| `MassageTutorial::BondRects` | 1 | Warning=1 |  |
| `MassageTutorial::ClothesRects` | 1 | Warning=1 |  |
| `MassageTutorial::ConfirmRects` | 1 | Warning=1 |  |
| `MassageTutorial::GaugeRects` | 1 | Warning=1 |  |
| `MassageTutorial::ListRects` | 1 | Warning=1 |  |
| `MassageTutorial::NextRects` | 1 | Warning=1 |  |
| `MassageTutorial::OnDestroy` | 1 | Warning=1 |  |
| `MassageTutorial::PartRects` | 1 | Indirect call=1 |  |
| `MassageTutorial::Replay` | 1 | Warning=1 |  |
| `MassageTutorial::SMRects` | 1 | Warning=1 |  |
| `MassageTutorial::SlotRects` | 1 | Warning=1 |  |

### MeasureDetailPage (`WRMY/Lobby/MeasureDetailPage.cs`)

- Baseline: 403 Roslyn errors / 717 active markers / 0 hard markers (supplier raw388, sha256 `3aa4104bbdb51def8a222adbf44693109b515c44addd7c970c16f1f61223f04e`).
- DLL IL: 47 methods, 23 with >=1 note, 255 note calls; categories: Unmanaged memory load=176, Method not found @=46, Indirect call=10, Not implemented instruction=10, Warning=9, Indirect jump=3, Unknown call target=1.
- Unresolved native addresses: 16 distinct (13 Method-not-found, 3 unmanaged-load).
  Top addresses: `18032B9C0` x14, `18032C370` x14, `18032B9E0` x7, `181F44CD0` x7, `1803B1308` x2, `181F44DC0` x2, `1800043E0` x1, `18032B990` x1, `1803B1560` x1, `1803B1E84` x1, `1803B1F0C` x1, `1803B36D8` x1, `1803B3778` x1, `1803EDE40` x1, `180C6BDF0` x1.

Methods with IL-loss notes (23 total):

| Method key | notes | categories | addresses |
|---|---|---|---|
| `MeasureDetailPage::Bind` | 99 | Unmanaged memory load=69, Method not found @=29, Indirect call=1 | 1800043E0, 18032B9C0, 18032B9E0, 18032C370 |
| `MeasureDetailPage::Refresh` | 38 | Unmanaged memory load=29, Indirect call=8, Unknown call target=1 |  |
| `MeasureDetailPage::FitColumns` | 37 | Unmanaged memory load=34, Indirect call=1, Method not found @=1, Warning=1 | 180C6BDF0 |
| `MeasureDetailPage::CreateLayout` | 25 | Unmanaged memory load=21, Method not found @=4 | 18032B9C0, 18032B9E0, 18032C370, 181F44DC0 |
| `MeasureDetailPage::Format` | 14 | Method not found @=5, Not implemented instruction=5, Unmanaged memory load=4 | 1803B1308, 1803B1E84, 1803B1F0C, 1803EDE40, 181F44CD0 |
| `MeasureDetailPage::Place` | 6 | Method not found @=3, Unmanaged memory load=2, Warning=1 | 18032B9C0, 18032B9E0, 18032C370 |
| `MeasureDetailPage::Step` | 6 | Unmanaged memory load=6 | 181F44CD0 |
| `MeasureDetailPage::CreateMarker` | 5 | Unmanaged memory load=4, Indirect jump=1 | 181F44DC0 |
| `MeasureDetailPage::MakeTexture` | 5 | Not implemented instruction=2, Method not found @=1, Unmanaged memory load=1, Warning=1 | 1803B36D8, 181F44CD0 |
| `MeasureDetailPage::Segment` | 5 | Not implemented instruction=3, Unmanaged memory load=1, Method not found @=1 | 1803B3778 |
| `MeasureDetailPage::Animate` | 3 | Unmanaged memory load=2, Method not found @=1 | 1803B1560 |
| `'<>c__DisplayClass78_0'::'<OnClick>b__0'` | 1 | Indirect jump=1 |  |
| `'<>c__DisplayClass79_0'::'<OnEvent>b__0'` | 1 | Indirect jump=1 |  |
| `MeasureDetailPage::.ctor` | 1 | Method not found @=1 | 18032B990 |
| `MeasureDetailPage::Back` | 1 | Warning=1 |  |
| `MeasureDetailPage::Breast` | 1 | Warning=1 |  |
| `MeasureDetailPage::NewText` | 1 | Warning=1 |  |
| `MeasureDetailPage::Open` | 1 | Warning=1 |  |
| `MeasureDetailPage::PlaceLine` | 1 | Unmanaged memory load=1 | 181F44CD0 |
| `MeasureDetailPage::Set` | 1 | Warning=1 |  |
| `MeasureDetailPage::SetPage` | 1 | Unmanaged memory load=1 |  |
| `MeasureDetailPage::Update` | 1 | Warning=1 |  |
| `MeasureDetailPage::WithSize` | 1 | Unmanaged memory load=1 | 1829A6FDB |

## Cross-file unresolved address map

Union: 85 distinct unresolved addresses across the 3 files (34 Method-not-found, 51 unmanaged-load; disjoint).
Top shared addresses (by total uses):

| Address | uses | files | categories | methods (first file) |
|---|---|---|---|---|
| `18032C750` | 122 | CommandExecutor, MassageTutorial | Method not found @ | CommandExecutor:System.Collections.IEnumerator.Reset, CommandExecutor:System.Collections.IEnumerator.Reset, MassageTutorial:System.Collections.IEnumerator.Reset, MassageTutorial:System.Collections.IEnumerator.Reset |
| `18032B9C0` | 42 | CommandExecutor, MassageTutorial, MeasureDetailPage | Method not found @ | CommandExecutor:System.Collections.IEnumerator.Reset, CommandExecutor:ExecuteOrder, MassageTutorial:MoveNext, MassageTutorial:BuildUI |
| `18032C370` | 41 | CommandExecutor, MassageTutorial, MeasureDetailPage | Method not found @ | CommandExecutor:ExecuteOrder, MassageTutorial:MoveNext, MassageTutorial:BuildUI, MeasureDetailPage:Bind |
| `1804332D0` | 12 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:ExecuteOutfit |
| `18032B9E0` | 11 | MassageTutorial, MeasureDetailPage | Method not found @ | MassageTutorial:'<ArousalRects>b__98_0', MassageTutorial:AutoNextRects, MeasureDetailPage:Bind, MeasureDetailPage:CreateLayout |
| `180427E70` | 10 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:MoveNext |
| `1803EDE40` | 8 | CommandExecutor, MeasureDetailPage | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:MoveNext, MeasureDetailPage:Format |
| `18041E250` | 7 | CommandExecutor | Method not found @ | CommandExecutor:ExecuteOrder, CommandExecutor:ExecuteTouch |
| `181F44CD0` | 7 | MeasureDetailPage | Unmanaged memory load | MeasureDetailPage:Step, MeasureDetailPage:Format |
| `180482B60` | 6 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:MoveNext |
| `180433420` | 5 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:MoveNext |
| `180405B20` | 4 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:ApplyVibeTurnEffect |
| `180433BF0` | 3 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext, CommandExecutor:MoveNext |
| `180502790` | 3 | MassageTutorial | Method not found @ | MassageTutorial:IsCalm |
| `18101C140` | 3 | CommandExecutor, MassageTutorial | Method not found @ | CommandExecutor:MoveNext, MassageTutorial:ScreenBounds |
| `1829A69DE` | 3 | CommandExecutor | Unmanaged memory load | CommandExecutor:ApplyDanaPose, CommandExecutor:ApplyDanaPoseChangeVisuals |
| `1803B1308` | 2 | MeasureDetailPage | Method not found @ | MeasureDetailPage:Format |
| `1803B1560` | 2 | MassageTutorial, MeasureDetailPage | Method not found @ | MassageTutorial:LateUpdate, MeasureDetailPage:Animate |
| `1804333E0` | 2 | CommandExecutor | Method not found @ | CommandExecutor:MoveNext |
| `180502690` | 2 | MassageTutorial | Method not found @ | MassageTutorial:IsCalm |

Full per-address/per-method map: `unresolved_address_index.json` and `il_loss_audit.json`.

Notable address facts:
- `18032C750` is the single dominant Method-not-found address in CommandExecutor (102 uses) and also appears in MassageTutorial (20 uses), but **all** of its uses are inside compiler-generated `System.Collections.IEnumerator.Reset` boilerplate (see compiler-generated vs game-code section), not gameplay logic. `18032B9C0`, `18032C370`, `18032B9E0` are shared across all three files and sit in exception-helper patterns (`IndexOutOfRangeException` / `throw`) as well as ordinary code, suggesting shared IL2CPP/runtime helpers rather than per-method unique game logic.
- The 0x18xxxxxxx addresses are reported by Cpp2IL as native VAs; mapping each to a specific managed callee requires the original native binary/data (not present in this recovered DLL) or IL call-site pattern matching. Anything reconstructed without that native proof must be marked HYPOTHESIS by the owner.

## Method inventory cross-check (Roslyn syntax, csaudit)

| File | Types | Methods | Ctors | Properties | Fields | Empty-like methods | Methods w/ markers | Non-generated empty-like | Suspicious tokens |
|---|---|---|---|---|---|---|---|---|---|
| CommandExecutor | 83 | 399 | 51 | 103 | 424 | 51 | 198 | 0 | {} |
| MassageTutorial | 14 | 121 | 12 | 26 | 140 | 10 | 58 | 0 | {} |
| MeasureDetailPage | 3 | 37 | 2 | 0 | 56 | 2 | 24 | 2 | {'ILSpy could not decompile': 2, 'Error decompiling': 4} |

Non-generated empty-like methods found in the wave-3 baseline:
- MeasureDetailPage: `WRMY.Lobby.MeasureDetailPage::OnClick(Image,Action)` (empty-body, statements=0, has_comment=True, has_markers=False, line 3281)
- MeasureDetailPage: `WRMY.Lobby.MeasureDetailPage::OnEvent(GameObject,EventTriggerType,Action)` (empty-body, statements=0, has_comment=True, has_markers=False, line 3302)

The two MeasureDetailPage entries are ILSpy hard failures: raw388 lines 3281 (`OnClick`) and 3302 (`OnEvent`) contain
`// ILSpy could not decompile this member: Error decompiling @06000F4D ... IndexOutOfRangeException` inside empty
bodies with no line containing `//IL_`/`NoteDecompilerIssue`/`Method not found @` - i.e. they are invisible to marker-count
gates but are genuine IL-loss blockers (`<OnClick>b__0`/`<OnEvent>b__0` IL methods show an `Indirect jump` note each).
Any candidate must implement these two helpers and remove the ILSpy error comments; `verify_override.py` rejects both
the error comments and empty-like non-generated methods.

## Verification implications (what agent-52 will enforce on candidate overrides)
- 0 Roslyn errors, 0 active markers, 0 hard markers for each target on a fresh full-tree compile; 0 error/marker/hard regressions in all other 385 files.
- Exact per-file conservation of deltas and identical baseline tree digest.
- No deleted non-generated types/members, no hollowed or ILSpy-error methods left empty, no `ILSpy could not decompile`/`Error decompiling`/`NotImplementedException`/`TODO`/`FIXME`/`placeholder`/`stub` tokens, no `#if`/`#define`/`#error` preprocessor hiding.
- HYPOTHESIS labels are recorded and reviewed (not auto-fail, but must correspond to documented IL-loss sites, not invented logic).
- Method-level IL-loss cross-check against this audit: methods with `Method not found @` / unmanaged-load / unknown-call / not-implemented notes need explicit evidence or HYPOTHESIS notes in the override comments/report.
