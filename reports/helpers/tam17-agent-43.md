# tam17-agent-43 — independent IL-loss blocker audit: ArinRequest.cs + ExpressionResolver.cs

## Summary

HELPER agent-43 on Taming wave-3 task `tam17` (cluster C), branch `agent-43/help-tam17`.
Independent audit scope (agreed with the owner's help request): produce a per-method,
evidence-backed IL-loss blocker audit for the two assigned blocker files
`ArinRequest.cs` (387 errors / 873 markers) and
`Reception/Controllers/ExpressionResolver.cs` (288 / 543), using real IL dumped from the
recovered `Assembly-CSharp.dll`, and deliver either clean overrides or transparent
blocker evidence.

**Verdict: both files are BLOCKED; no override source is shipped for either file.**
The loss is in the recovered IL itself. Native Cpp2IL diagnostics are present as
`ldstr "Unmanaged memory load: ..."` / `ldstr "Method not found @..."` /
`ldstr "Not implemented instruction: ..."` followed by
`call Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)` **in place of the lost
operations/calls**. C#-level repair, ILSpy11 re-decompilation, or deleting the markers
cannot restore those operations faithfully.

| target | wave-3 Roslyn errors | active markers (`//IL_` + NDI + MNF) | IL methods total | note-bearing IL methods | verdict |
|---|---:|---:|---:|---:|---|
| `ArinRequest.cs` | 387 | 873 (486 + 271 + 116) | 229 | 64 | **BLOCKED** — 38 `il_loss_blocked`, 19 Reset boilerplate (HYPOTHESIS only), 5 MNF-only (HYPOTHESIS only), 2 warnings-only; 165 no-notes |
| `Reception/Controllers/ExpressionResolver.cs` | 288 | 543 (382 + 159 + 2) | 43 | 31 | **BLOCKED** — 29 `il_loss_blocked`, 2 MNF-only (HYPOTHESIS only); 12 no-notes |

## Findings

### 1. Fresh canonical wave-3 baseline reproduced exactly

Harness rebuilt from scratch on this RDP at `C:\taming` (copied from agent-42's harness
after the RDP restore). Baseline tree `C:\dgps4-a43\work\tam17\baseline_src` is
`C:\taming\raw388` (388 `.cs`) with parse fixtures, tam02, tam12 and tam13 overrides
applied on top (existing files overwritten in place), 271 reference DLLs.

```powershell
python C:\taming\compile_real.py --src work\tam17\baseline_src `
  --log work\tam17\logs\baseline.log --json work\tam17\evidence\baseline_compile.json
# rc=1, sources=388, refs=271, errors=12849, files_with_errors=111,
# files_zero_error=277, files_zero_error_zero_markers=275, markers total=23496
```

Top codes: CS0030 6795, CS1061 1463, CS0019 1235, CS0266 769, CS0037 685, CS0122 680,
CS0029 294, CS0023 211, CS0104 169, CS0117 147. Both target baseline files are
byte-identical to `raw388` (no tam02/tam12/tam13 override exists for either file).

| target | errors | `//IL_` | NDI | MNF | error code breakdown |
|---|---:|---:|---:|---:|---|
| `ArinRequest.cs` | 387 | 486 | 271 | 116 | CS0030 229, CS1061 53, CS0037 39, CS0019 21, CS0029 12, CS0122 9, CS1678 6, CS1510 5, CS1661 5, CS0079 2, CS0266 2, CS0023 2, CS0165 1, CS0117 1 |
| `ExpressionResolver.cs` | 288 | 382 | 159 | 2 | CS0030 220, CS0019 41, CS0266 10, CS1061 8, CS0023 5, CS1510 4 |

### 2. Toolchain and input hashes

- Roslyn compiler: `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`, run through
  `dotnet` host 11.0.101 (`dotnet --version` = `11.0.101`), invoked by
  `C:\taming\compile_real.py`.
- Decompiler/IL dumper: `C:\taming\ilspycmd\ilspycmd.cmd` = `ilspycmd: 11.3.0.10298`.
- Python 3.12.10.
- Recovered assembly: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 bytes,
  sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.

| artifact | sha256 | bytes |
|---|---|---:|
| `ArinRequest.cs` (raw388 == baseline) | `1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4` | 224,111 |
| `ilspy_all/ArinRequest.cs` | `9afe757d7a7dfb0ffb5eed1c59481c03275280f0cbf2be0ade2d352e22d5df26` | 247,502 |
| `il/ArinRequest.il` (ilspycmd `-il`) | `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9` | 744,547 |
| `Reception/Controllers/ExpressionResolver.cs` (raw388 == baseline) | `3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c` | 118,755 |
| `ilspy_all/Reception.Controllers/ExpressionResolver.cs` | `11c634e6cc03258ab3b01e0f3c8459ad7c1f09ef6c935e42e6fd8f31466a5fd6` | 118,806 |
| `il/ExpressionResolver.il` | `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8` | 227,425 |
| `evidence/baseline_compile.json` | `f3cadd014abec8f5ecf4f7b304d8bcb61eeb683c11a9c4dd00762cc2913a35ef` | 20,590 |

### 3. IL-level evidence (`ilspycmd -il` from recovered Assembly-CSharp.dll)

| metric | ArinRequest | ExpressionResolver |
|---|---:|---:|
| IL methods total | 229 | 43 |
| methods with `NoteDecompilerIssue` calls | 64 | 31 |
| methods without notes | 165 | 12 |
| total note call sites in IL | 327 | 166 |
| unmanaged memory load | 133 | 149 |
| method not found @address | 116 | 2 |
| not implemented instruction | 2 (`psrldq xmm6,8` x2 in `Generate` RVA `0x433f8`) | 5 (`imul edi` x2, `imul ecx`, `sbb eax,eax` x2) |
| indirect call | 9 | 0 |
| unknown call target operand | 8 (`il2cpp_value_box`) | 0 |
| indirect jump | 1 (`<IssueRoutine>d__122::MoveNext` RVA `0x1bdaa8`) | 3 (`GetTokens_OutfitExposed`, `GetTokens_GuestService`, `GetTokens_B2`) |
| warning: non-empty stack at method end | 39 | 7 |
| other warnings | 19 | 0 |
| distinct MNF addresses | 16 | 1 (`180552BE0`) |

Cross-check of C# NDI text vs IL non-warning note calls:
- `ExpressionResolver`: 159 C# NDI == 159 IL non-warning note calls (exact multiset match).
- `ArinRequest`: 271 C# NDI vs 269 IL non-warning note calls; the +2 are exactly the two
  `Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10/+18]` strings, which
  occur once in IL method `'<>c'::'<Judge>b__109_1'` (RVA `0x1bbc9c`, 26 IL instructions)
  but twice in `raw388` C# because `raw388` duplicates the lambda body inline inside
  `Judge()` (lines 4492-4511) while also declaring the real method at lines 58-77. The
  duplication is itself a decompilation artifact, not extra logic.

Representative inline IL loss (`ArinRequest.il`, `<Judge>b__109_1`):

```il
IL_000f: ldstr "Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10]"
IL_0014: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
IL_001b: ldstr "Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+18]"
IL_0020: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
```

The diagnostic is the *replacement* for the missing load/call, so no C# rewrite can
recover the original operation without an outside source of truth.

### 4. Per-method tier verdicts (full rows in `*.methods.csv`)

Tier definitions:
- `il_loss_blocked`: recovered IL contains `unmanaged_memory_load`, `not_implemented_instruction`,
  `indirect_jump`, `indirect_call`, or `unknown_call_target_operand` (metadata/control-flow loss).
- `trivial_reset_boilerplate_recoverable_with_HYPOTHESIS`: only MNF `18032C750` in a
  compiler-generated `IEnumerator.Reset` wrapper (standard `throw new NotSupportedException()`).
- `mnf_only_recoverable_with_HYPOTHESIS`: only MNF address(es), no other loss category;
  target must be reconstructed from context and is unproven.
- `warnings_only_untrusted_stack`: IL ends with non-empty stack warning (output unreliable).
- `no_notes`: no diagnostic calls in the IL method (does not guarantee compile or semantic
  fidelity).

| tier | ArinRequest | ExpressionResolver |
|---|---:|---:|
| `il_loss_blocked` | 38 | 29 |
| `trivial_reset_boilerplate_recoverable_with_HYPOTHESIS` | 19 | 0 |
| `mnf_only_recoverable_with_HYPOTHESIS` | 5 | 2 |
| `warnings_only_untrusted_stack` | 2 | 0 |
| `no_notes` | 165 | 12 |
| **total** | **229** | **43** |

ArinRequest's 19 trivial Reset wrappers all have code size 66, 16 IL instructions and
4 note calls each (MNF `18032C750` x2 + `warning_non_empty_stack_at_method_end` +
`warning_other`). RVAs: `0x1bc750, 0x1bccc4, 0x1bcff8, 0x1bd65c, 0x1bda24, 0x1bdb30,
0x1bdda4, 0x1be14c, 0x1be880, 0x1becf0, 0x1bef5c, 0x1bf374, 0x1bf69c, 0x1bf9a0,
0x1c0210, 0x1c051c, 0x1c071c, 0x1c0958, 0x1c0f14`. All 38 occurrences of MNF
`18032C750` in `ArinRequest.cs` are those 2-per-wrapper notes.

MNF-only methods:
- ArinRequest: `'<StartFace>d__93'::MoveNext` (RVA `0x1c07a0`, `180512670`),
  `ArinRequest::BeginCombo` (`0x3f684`, `1803F2F90`+`18101C140`),
  `ArinRequest::MildestUnlocked` (`0x44bec`, `1803F2F90`+`18101C140`),
  `ArinRequest::HasUnlockedAction` (`0x44de4`, `1803F2F90`+`18101C140`),
  `ArinRequest::HandleSelectionChanged` (`0x4553c`, `18101C140`).
- ExpressionResolver: `ExpressionResolver::GetTouchExpressionCategory` (`0x103800`,
  2009 code bytes / 506 IL instructions, MNF `180552BE0`) and
  `ExpressionResolver::GetB2ContextForTouch` (`0x103fe8`, 878 B / 227 ins, MNF `180552BE0`).
- Warnings-only: `'<MemoInRoutine>d__174'::MoveNext` (RVA `0x1bde28`) and
  `ArinRequest::FadeMemo` (RVA `0x4751c`), each ending with a non-empty stack warning.

### 5. Worst IL methods (full 229 / 43 rows in the CSV files)

ArinRequest top 15 substantive methods by `NoteDecompilerIssue` calls:

| method | RVA | code B | IL ins | notes | loss categories | MNF addresses |
|---|---:|---:|---:|---:|---|---|
| `ArinRequest::BuildMemo` | 0x45740 | 4529 | 1144 | 30 | MNF=19, unmanaged=10 | 18032B9C0, 18032B9E0, 18032C370, 1803EDE40 |
| `ArinRequest::BuildTalkButton` | 0x42018 | 4716 | 1241 | 27 | unmanaged=20, MNF=4, indcall=2 | 18032B9E0, 18032C370 |
| `ArinRequest::RefreshMemo` | 0x47028 | 1254 | 334 | 26 | unmanaged=18, indcall=4, unkcall=2, MNF=1 | 18101C140 |
| `'<MemoOutRoutine>d__176'::MoveNext` | 0x1be1d0 | 1678 | 464 | 21 | unmanaged=20, MNF=1 | 1803B1560 |
| `ArinRequest::Generate` | 0x43e98 | 2707 | 713 | 15 | unmanaged=10, MNF=4 | 180512670, 18101C140 |
| `ArinRequest::CanIssue` | 0x40c14 | 879 | 223 | 12 | MNF=8, unmanaged=4 | 180502790, 1805027D0, 180502850, 180512670 |
| `ArinRequest::UpdateIdleTalkButton` | 0x41528 | 872 | 242 | 9 | unmanaged=7, indcall=1 | — |
| `ArinRequest::Generate` | 0x433f8 | 2706 | 709 | 9 | unmanaged=3, MNF=3, notimpl=2 | 181004BF0, 18101C140 |
| `ArinRequest::TrackPose` | 0x3f33c | 475 | 124 | 6 | unmanaged=3, MNF=2 | 180512670 |
| `ArinRequest::CreateText` | 0x46900 | 1009 | 254 | 6 | MNF=4, unmanaged=2 | 18032B9C0, 18032C370 |
| `ArinRequest::ClearEntries` | 0x46d00 | 507 | 137 | 6 | unmanaged=4, MNF=1 | 18101C140 |
| `'<TalkRoutine>d__142'::MoveNext` | 0x1c09dc | 1301 | 340 | 5 | unmanaged=2, MNF=2, indcall=1 | 181007A10, 181004BF0 |
| `ArinRequest::LateUpdate` | 0x3e6a0 | 2325 | 656 | 5 | MNF=3, unmanaged=1 | 18032B9E0, 18101C140 |
| `ArinRequest::CanRepeat` | 0x44938 | 679 | 175 | 5 | unmanaged=3, MNF=1 | 18101C140 |
| `'<CutRoutine>d__135'::MoveNext` | 0x1bc138 | 1526 | 377 | 4 | unkcall=2 (`il2cpp_value_box`), MNF=1, unmanaged=1 | 180512670 |

Other unknown-call-target sites (`il2cpp_value_box`): `ArinRequest::RandomKey`
(`0x45348`), `ArinRequest::RefreshMemo` (`0x47028`), `<GreetingRoutine>d__95::MoveNext`
(`0x1bd07c`), `<SayParts>d__136::MoveNext` (`0x1c0294`).

ExpressionResolver top 20 of 31 note-bearing methods by note count (remaining 11:
7 single-unmanaged-load methods `GetTokens_UndressedHidden`, `GetTokens_UndressedVisible`,
`GetTokens_WorkDisturbed`, `GetTokens_PlayerMasturbatingBehind`, `GetTokens_SpermSplashed`,
`GetTokens_SpermSplashed_B2` (1334 B / 353 ins), `GetTokens_B2_Default`; 2 not-implemented
`DetermineB2ContextFromState` (`0x1045b8`, lost `sbb eax,eax`) and `GetRotationMode`
(`0x1062e0`, lost `sbb eax,eax`); 2 MNF-only `GetTouchExpressionCategory` /
`GetB2ContextForTouch`):

| method | RVA | code B | IL ins | notes | loss categories |
|---|---:|---:|---:|---:|---|
| `ExpressionResolver::ResolveCurrent` | 0x1046c0 | 5069 | 1386 | 79 | unmanaged=78 |
| `ExpressionResolver::.cctor` | 0x106a78 | 1277 | 369 | 27 | unmanaged=26 |
| `ExpressionResolver::GetTokens_TouchRefusal` | 0x101fb8 | 435 | 127 | 9 | unmanaged=8 |
| `ExpressionResolver::GetTokens_Refusal` | 0x105e84 | 662 | 177 | 9 | unmanaged=8 |
| `ExpressionResolver::GetMasturbationRotationToken` | 0x106878 | 497 | 133 | 7 | unmanaged=4, notimpl=2 (`imul edi` x2) |
| `ExpressionResolver::GetTokens_Detected` | 0x102f54 | 319 | 85 | 4 | unmanaged=3 |
| `ExpressionResolver::GetTokens_OutfitExposed` | 0x10272c | 212 | 60 | 3 | unmanaged=2, indjump=1 |
| `ExpressionResolver::GetTokens_GuestService` | 0x102894 | 576 | 145 | 3 | unmanaged=2, indjump=1 |
| `ExpressionResolver::GetTokens_EroZoneTormented` | 0x1019cc | 598 | 151 | 2 | unmanaged=1 |
| `ExpressionResolver::GetTokens_B2` | 0x104364 | 169 | 39 | 2 | unmanaged=1, indjump=1 |
| `ExpressionResolver::GetSubmissionLevel` | 0x10084c | 267 | 76 | 1 | notimpl=1 (`imul ecx`) |
| `ExpressionResolver::GetTokens_WorkFocus` | 0x100c54 | 403 | 99 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_OrderReceived` | 0x100df4 | 746 | 182 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_ShamefulOrder` | 0x1010ec | 467 | 117 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_ShamefulOrderStop` | 0x1012cc | 243 | 62 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_ShamefulPose` | 0x1013cc | 351 | 87 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_BodyTouched` | 0x101538 | 550 | 133 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_EroZoneTouched` | 0x10176c | 594 | 143 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_Inserted` | 0x101c30 | 446 | 109 | 1 | unmanaged=1 |
| `ExpressionResolver::GetTokens_Removed` | 0x101dfc | 432 | 106 | 1 | unmanaged=1 |

Every non-trivial token-resolution helper is blocked; only `GetBlushLevel` (lines 134-146,
IL RVA `0x100bd8`, 110 code bytes / 32 IL instructions, 0 notes) is shape-clean with
0 errors / 0 markers. The 12 ER IL methods with no notes correspond exactly to the 12
NDI-free C# methods (`ConvertCategory` + the 11 type-comment methods, including
`GetBlushLevel`).

### 6. Even shape-clean code can be behaviorally lost (ArinRequest ctor)

`ArinRequest::.ctor` (RVA `0x47808`, 350 code bytes, 0 NDI calls) loads six `ldc.i8`
constants, discards each with `pop`, then stores the **uninitialized** `Color` local `[1]`
into all five `Color` fields (declaration at `.locals init [1]`; no `initobj`/ctor call for
local 1 exists in the method):

| IL offset | constant (hex) | emitted store |
|---|---:|---|
| IL_0048 | `3860602666` = `0xE61C1F2A` | `pop` (no following store) |
| IL_00d6 | `3263954944` = `0xC28C0000` | `pop`; then `memoFontSize = 28` |
| IL_00eb | `4284633841` = `0xFF6252F1` | `pop`; then `memoColor = ldloc 1` |
| IL_00ff | `4290304756` = `0xFFB8DAF4` | `pop`; then `titleColor = ldloc 1` |
| IL_0113 | `4285253887` = `0xFF6BC8FF` | `pop`; then `entryColor = ldloc 1` |
| IL_0127 | `4284700389` = `0xFF6356E5` | `pop`; then `doneColor = ldloc 1`; `overColor = ldloc 1` |

HYPOTHESIS: the `0xFF......` values are packed ARGB color literals whose `Color`
conversion/constructor calls were lost. Not provable from the shipped artifacts, so the
ctor cannot be called faithful either (its single Roslyn error is `base._002Ector()` CS0117).

### 7. C# error attribution (raw388 baseline)

| class | ArinRequest methods | ArinRequest errors | ExpressionResolver methods | ExpressionResolver errors |
|---|---:|---:|---:|---:|
| methods with NDI marker calls | 61 | 350 | 31 | 250 |
| NDI-free methods with `//IL_` type comments | 15 | 27 | 11 | 38 |
| NDI-free and `//IL_`-free ("shape clean") | 98 | 5 | 1 | 0 |
| errors outside parsed methods (property accessors) | — | 5 | — | 0 |
| **total** | **174 parsed** | **387** | **43 parsed** | **288** |

ArinRequest notes:
- 1 extra NDI call (`Unmanaged memory load: [1829A6F7C]`, line 3538) sits in the
  `PoseOrderDue` property getter outside the 174 parsed methods (270 NDI in parsed
  methods + 1 = 271).
- 5 unassigned CS0030 (`NullReferenceException` to `int`) are in property getters:
  `IsAsleep` line 3529, `PoseOrderDue` line 3562, `WillReactAfterCombo` line 3581,
  `HoldsTargets` line 3598, `IsDozing` line 3638 (all emit
  `return (byte)(int)new NullReferenceException() != 0`). The audit's C# splitter
  (`cs_split.py`) does not parse multi-line expression-bodied properties or map the
  static constructor `.cctor` to the C# type-name constructor; those gaps are recorded
  here explicitly rather than hidden.
- Shape-clean methods with errors are only `RequestList` (4 CS1061 on mangled
  `List<object>._size` casts, lines 6801-6840) and the `ArinRequest` ctor (1 CS0117,
  lines 8013-8048).
- Top C# error methods (full list in `ArinRequest.csharp_methods.csv`, 78 methods with
  markers/errors): `BuildTalkButton` (5272-5939) 77 errors / 27 NDI / 97 `//IL_`;
  `LateUpdate` (3824-4119) 49 / 4 / 48; `BuildMemo` (7003-7551) 44 / 29 / 52;
  `Generate` (5980-6259) 34 / 8 / 15; `Generate` (6261-6610) 21 / 14 / 30;
  `RefreshMemo` (7771-7927) 21 / 25 / 19; `MoveNext` (3085-3232) 16 / 5 / 8;
  `CreateText` (7553-7677) 15 / 6 / 14; `MoveNext` (1506-1723) 14 / 21 / 21.

ExpressionResolver notes:
- Single shape-clean method: `GetBlushLevel` (lines 134-146). The 11 NDI-free `//IL_`
  methods hold 38 errors across 10 methods: `GetSexRotationToken` 10,
  `GetTokens_GuestServiceMasturbation` 6, `GetOutfitExpressionCategory` 5,
  `HasAnyDetectedGuest`/`HasAnyGuestInStep3`/`ResolveGuestServiceContextFromState` 4 each,
  `IsShamefulPoseState` 2, `GetSubmissionLevelForGuestTouching`/`GetArousalLevel`/
  `GetOrgasmStage` 1 each; the 11th, `ConvertCategory`, has 0 errors.
- Top C# error methods: `GetTokens_SpermSplashed_B2` (1598-1804) 43 errors / 1 NDI;
  `ResolveCurrent` (2267-2930) 38 / 78; `GetMasturbationRotationToken` (3297-3367) 21 / 6;
  `ExpressionResolver` constructor (`.cctor`, 3369-3511) 20 / 26;
  `GetTokens_EroZoneTormented` (648-740) 16 / 1; `GetSexRotationToken` (3237-3295) 10 / 0;
  `GetSubmissionLevel` (18-53) 8 / 1; `GetRotationMode` (3151-3235) 8 / 1.

### 8. Method-not-found address cross-reference (388-file raw388 corpus)

`recovered` = a zero-marker override exists at the same relative path in tam02/tam12/tam13.

ArinRequest's 16 MNF addresses:

| address | raw388 files | raw388 occurrences | raw388 files with zero-marker override |
|---|---:|---:|---:|
| 18032B9C0 | 89 | 534 | 14 |
| 18032B9E0 | 93 | 276 | 17 |
| 18032C370 | 80 | 511 | 12 |
| 18032C750 | 108 | 748 | 35 |
| 1803320F0 | 17 | 42 | 4 |
| 1803B1560 | 28 | 45 | 6 |
| 1803EDE40 | 24 | 57 | 6 |
| 1803F2F90 | 42 | 74 | 12 |
| 180502650 | 3 | 5 | 0 |
| 180502790 | 7 | 17 | 0 |
| 1805027D0 | 6 | 12 | 0 |
| 180502850 | 7 | 11 | 0 |
| 180512670 | 7 | 31 | 0 |
| 181004BF0 | 8 | 11 | 1 |
| 181007A10 | 5 | 13 | 1 |
| 18101C140 | 51 | 136 | 11 |

`ArinRequest.cs` itself is never recovered. Addresses `180502650`, `180502790`,
`1805027D0`, `180502850`, `180512670` have **0** recovered files across the corpus;
`180512670` appears 14 times in `ArinRequest.cs` itself (`Generate`, `CutRoutine.MoveNext`,
`CanIssue`, `TrackPose`, `LateUpdate`, ...).

ExpressionResolver's single MNF address:

| address | raw388 files | raw388 occurrences | recovered files |
|---|---:|---:|---|
| 180552BE0 | 6 | 12 | 1 (`Reception/Controllers/SuspicionCalc.cs`) |

Files containing `180552BE0`: `Reception/Data/TouchPoseTable.cs` (5),
`Reception/Controllers/CommandExecutor.cs` (2), `Reception/Controllers/ExpressionResolver.cs`
(2), `Reception/Controllers/SuspicionCalc.cs` (1, recovered), `Reception/UI/CommandBox.cs`
(1), `WRMY/Lobby/HStatus.cs` (1). `ExpressionResolver.cs` is not recovered. `180552BE0`
does not occur in `OpeningStageScript.cs`, `PlayerNameEntry.cs` or `ArinRequest.cs`
(0 occurrences each).

### 9. Variant compiles and diagnostic marker-strip experiment (full 388-source tree)

| candidate | ArinRequest errors / markers | ExpressionResolver errors / markers | tree total errors / files with errors | note |
|---|---:|---:|---:|---|
| wave-3 baseline (raw388) | 387 / 873 | 288 / 543 | 12849 / 111 | canonical |
| ILSpy11 raw overrides (`evidence/ilspy_arer.json`) | 11 / 1003 | 0* / 543 | 11 / 1 | *AR has 11 syntax-only CS1525 `Invalid expression term 'ref'` on `(T)(ref x)`; with syntax errors present csc reports none of the other files' semantic errors, so ER 0 is not a real pass |
| normalized ILSpy11 (`norm_ilspy.py`, `evidence/norm_arer.json`) | 494 / 387 | 288 / 161 | 12956 / 111 | NDI+MNF markers remain; AR errors worse than raw baseline |
| diagnostic `strip_raw` (`evidence/strip_raw.json`) | 387 / 0 | 288 / 0 | 12849 / 111 | delete NDI + `//IL_` lines from raw388 targets: markers gone, errors unchanged |
| diagnostic `strip_ilspy` (`evidence/strip_ilspy.json`) | 11 / 0 | 0* / 0 | 11 / 1 | markers gone, 11 syntax errors remain |
| diagnostic `strip_ilspy_syntaxfix` (`evidence/strip_ilspy_syntaxfix.json`) | 732 / 0 | 288 / 0 | 13194 / 111 | also rewrite the 11 `(T)(ref x)` -> `(T)x`: real semantic errors surface (AR 732 > baseline 387) |

Marker stripping and ILSpy11 raw output are **not** valid repairs and are kept only as
diagnostic evidence under `C:\dgps4-a43\work\tam17\cand\strip_diag\` (not committed, not
shipped as overrides). They confirm compile-clean numbers can be manufactured while the
documented IL losses remain.

### 10. Cross-check against independent tam09 evidence

Compared with `origin/agent-38/tam09:taming/tam09/evidence/blockers/{ArinRequest,ExpressionResolver}.json`
(fetched read-only to `work/tam17/evidence/tam09_*.json`):
- IL method maps agree 1:1: ArinRequest 229 methods (64 with notes, 165 without, 327 note
  calls), ExpressionResolver 43 methods (31 with notes, 12 without, 166 note calls); every
  method name and `note_calls` value matches (0 mismatches).
- raw388 note category counts match exactly for both files.
- ExpressionResolver normalized candidate is **byte-identical** to the tam09 normalized
  candidate: sha256 `df9c624d6b8b7e8aac253c8508059be00c45a158895bfddca9ae6a71f7794109`,
  99,507 bytes, 288 errors / 161 markers.
- ArinRequest normalized candidate differs only because tam09's older raw388 revision
  (`91cba369...`, 224,039 B, 374 errors) differs from canonical wave-3 raw388
  (`1f58c3e7...`, 224,111 B, 387 errors); markers (873) and note categories are identical.

## Changes

Added to `repo/` on branch `agent-43/help-tam17` (no other files touched; no overrides):

- `taming/tam17/evidence/blockers/agent-43/blockers.md` — full narrative blocker audit
  (27,414 bytes, sha256 `4b441ddff01a8c90c7d0e3534de9ebc541d17758784f8196a8844ee4546bd66c`).
- `.../ArinRequest.json` (317,744 B), `.../ExpressionResolver.json` (104,183 B) — full
  per-method IL + C# audit data (RVAs, code/IL sizes, note calls, categories, MNF
  addresses, verdict tiers, MNF corpus xref, variants).
- `.../ArinRequest.methods.csv` (229 IL rows), `.../ExpressionResolver.methods.csv` (43),
  `.../ArinRequest.csharp_methods.csv` (174 parsed C# methods),
  `.../ExpressionResolver.csharp_methods.csv` (43), `.../SUMMARY.json`.
- `.../baseline_compile.json`, `.../ilspy_arer.json`, `.../norm_arer.json`,
  `.../strip_diag.json`, `.../strip_raw.json`, `.../strip_ilspy.json`,
  `.../strip_ilspy_syntaxfix.json` — compile evidence for baseline and diagnostic variants.
- `.../tools/{audit_il_loss.py,cs_split.py,build_matrix.py,strip_marker_diag.py,diff_notes.py}`
  — reproducible audit/matrix/diagnostic scripts (run from the `work/tam17` layout; the
  committed copies document exact logic; `strip_marker_diag.py` is diagnostic-only).

No `taming/tam17/overrides/` files were written by this helper; the owner (agent-58) and
helpers a42/a55 own PNE/OSS reconstruction. No files owned by other tasks were modified.

## Verification

Commands actually run and outcomes:

1. `python C:\taming\compile_real.py --src work\tam17\baseline_src --log work\tam17\logs\baseline.log --json work\tam17\evidence\baseline_compile.json`
   → `rc=1`, `errors=12849`, `files_with_errors=111`, `files_zero_error=277`,
   `files_zero_error_zero_markers=275`, markers `23496`.
2. `C:\taming\ilspycmd\ilspycmd.cmd -il -t ArinRequest C:\taming\GameAssemblies\Assembly-CSharp.dll` and
   `-il -t Reception.Controllers.ExpressionResolver ...` → dumps `work/tam17/il/ArinRequest.il`
   (744,547 B) and `ExpressionResolver.il` (227,425 B).
3. `python tools\audit_il_loss.py --type ArinRequest ...` and
   `--type Reception.Controllers.ExpressionResolver ...` with `--clean-roots` =
   tam02, tam12, tam13 and `--extra-json` = `ilspy11_raw`, `ilspy11_norm` →
   `ArinRequest.json`, `ExpressionResolver.json`.
4. `python tools\build_matrix.py` → CSV matrices + `SUMMARY.json`.
5. `python tools\strip_marker_diag.py` → diagnostic variant compiles (`strip_raw` 12849/111,
   `strip_ilspy` 11/1, `strip_ilspy_syntaxfix` 13194/111; see table in Findings §9).
6. `git show origin/agent-38/tam09:...` read-only cross-check (via fetched files
   `work/tam17/evidence/tam09_*.json`): 0 IL-method/note-count mismatches; ER normalized
   sha256 identical (`df9c624d...`).

Full per-method evidence is in `taming/tam17/evidence/blockers/agent-43/blockers.md` and
the CSV/JSON files listed above. No hard tooling failures occurred for the audit itself;
two `python bin\fleet-talk.py read --thread tam17` attempts were extremely slow due to the
large fleet talk ref history and produced no output before delivery (not needed for the
audit). All numeric claims above come from the committed JSON/CSV outputs, not estimates.

## Handoff / Next steps

- **Owner agent-58:** cite this audit in `reports/taming/tam17.md` and do **not** ship
  `ArinRequest.cs` or `ExpressionResolver.cs` as 0-error/0-marker overrides. Both are
  evidence-backed IL-loss blockers; the baseline raw388 files remain unchanged for them
  (before sha256 recorded above; there is no after override to delta).
- If a clean override is later attempted, it requires an external source of truth for the
  lost operations: native metadata/method resolution + an IL-lifting path that can
  interpret the lost unmanaged loads/calls/SSE ops/indirect jumps, **or** an explicit
  decision to HYPOTHESIS-reconstruct the 38 + 29 `il_loss_blocked` methods (not
  source-faithful). The 19 ArinRequest `IEnumerator.Reset` wrappers can be standardised
  as `throw new NotSupportedException();` under HYPOTHESIS only and do not cure the 38
  blocked methods; the 5 ArinRequest MNF-only methods and 2 ExpressionResolver MNF-only
  methods also need unproven context reconstruction.
- `180552BE0` (ER's MNF address, shared with `TouchPoseTable`/`CommandExecutor`) and
  `180512670`/`180502xxx` (AR's zero-precedent MNF addresses) are useful clues for anyone
  building PNE/OSS overrides from the same tables.
- PNE/OSS overrides from a42/a55 were not part of this audit and not yet present on origin
  at audit time (no `agent-58/tam17` branch in the 14:45Z `ls-remote` snapshot; helper refs
  unchanged). Agent-43 is available for independent verification if those overrides are
  pushed.

---

# Round 2 addendum (2027-01-01) — independent verification of owner final delivery

## Summary

Owner delivery audited: `origin/agent-58/tam17` @ `3490870` (claim
`claims/tam17` @ `6dd51e1`, 90%, in_progress) containing clean PNE override
(owner a58), clean OSS override (helper a42, copied unchanged) and the round-1
AR/ER blocker audit. Independent fresh-harness rebuild and full-tree Roslyn
compiles on this RDP **reproduce every compile/marker/hash/manifest number in
the owner report exactly**.

Code review + runtime execution of the delivered OSS override, however,
found **3 runtime-behaviour defects that pass the compile/marker gate** (the
delivered OSS override crashes with `InvalidCastException` on its own
dialogue-script loading path). Details, IL references, reproduction logs and
a reviewed patch are in `taming/tam17/evidence/agent-43-round2/`.

**Round-2 verdict:**

- Owner compile/marker/hash/conservation/manifest claims: **VERIFIED exact**.
- PNE override: **PASS on IL spot-checks** (no runtime-invalid generic casts
  or exception-object returns; inferred visuals consistently HYPOTHESIS).
- OSS override `930a4bfd...`: **FAIL on runtime review as delivered** (F1
  fatal, F2 wrong row keys on fallback, F3 `Switch` guard never returns). The
  reported "independently verified" status covers compile/marker/hash only;
  no runtime/playthrough evidence exists in the owner delivery.
- AR/ER blockers: unchanged, still BLOCKED (round 1 audit stands; no override
  files present).

## Round-2 Findings

1. **Verified exactly (my fresh compiles vs owner JSONs).**
   Baseline 12,849 errors / 111 files with errors / 277 zero-error / 271 strict
   / 23,496 markers; final (PNE+OSS) 12,275 / 109 / 279 / 273 / 22,476.
   Summary, `per_file_errors`, `per_file_markers` and `per_code` are equal
   between my compiles and `evidence/baseline_compile.json` /
   `evidence/final_compile.json`. Conservation exact (PNE -272/-393, OSS
   -302/-627, total -574/-1,020); 0 regressions and 0 unmapped keys across the
   other 386 files. Manifest: 39 entries (37 evidence = 853,275 B + 2
   overrides = 97,874 B; 951,149 B total), 0 sha256/byte mismatches, 0 missing.
   Override hashes match: PNE `b500a63d...` 21,112 B; OSS `930a4bfd...`
   76,762 B, byte-identical to `agent-42/help-tam17`. Final compile log has 0
   mentions of either override. No AR/ER override files; baseline AR
   `1f58c3e7...` 224,111 B and ER `3f6e91ed...` 118,755 B unchanged.
2. **F1 (HIGH, fatal) — 8 invalid generic casts in OSS override.**
   Lines 2234, 2595 (`(Dictionary<object,object>)(object)members`),
   2813, 2889, 2954 (`...dictionary`), 2862/2865 (`(List<object>)(object)list`),
   3009 (`...row` where `Row : Dictionary<string,string>`). They compile but
   throw `InvalidCastException` at runtime; the recovered IL has corrupted
   call tokens (`List`1<object>::set_Item`, `Dictionary`2<object,object>::set_Item`
   in `LoadStageFile`/`MakeRow`/`LoadColumns`) while locals/fields are typed
   (`List<string>`, `Dictionary<string,Row>`, `Dictionary<string,GameObject>`).
   Runtime repro from **verbatim** delivered excerpts (`runtime_repro/`):
   `ShakesOnEntry`/`LoadStageFile` throws
   `InvalidCastException: Unable to cast List<string> to List<object>`;
   `LoadColumns` fallback throws `Row` -> `Dictionary<object,object>`. So
   `Load()` fails for any real resource, and `Events()` calls `Load()` first.
3. **F2 (HIGH) — `LoadColumns` row keys from stale local.**
   Line 2949 `string key = num2.ToString();` with `num2 = num` after each
   store (matching corrupt IL `ldloca 9`/`stloc 9`/`stloc 8`). Empirically
   3 data rows → `keys=[0,1] count=2` (row 1 overwritten; rows shifted), so
   `rows.TryGetValue(line.ToString())` in `Events` closures misses/mis-maps
   lines on the no-`_stage` fallback. Changing to `key = num.ToString()`
   gives `keys=[0,1,2] count=3` (HYPOTHESIS-labelled in patch).
4. **F3 (MEDIUM, visual) — `Switch` guard never returns.**
   Lines 2111-2115 `object obj = sway & on; if (obj == null) return;`: boxed
   bool is never null, so Sway starts even when `sway == false`. IL
   `Switch` IL_005e-007e is the boolean test `sway & on` (`ldc.i4 0; ceq;
   brtrue IL_010e` = ret). Fix `if (!(sway & on)) return;`.
5. **F4 (residual, low/medium) — fake-NRE artifacts kept in OSS.**
   33 `new NullReferenceException()` + 3 `new IndexOutOfRangeException()`
   (baseline 92/16), including `(Transform)(object)new NullReferenceException()`
   (2334), `(Row)(object)new NullReferenceException()` (3018),
   `(string)(object)new NullReferenceException()` (3037) and iterator/factory
   returns; casting an exception to another type throws `InvalidCastException`.
   Most paths are unreachable in normal flow (Cpp2IL artifacts preserved, not
   introduced), but `RootOf`/`ShakesOnEntry` tails likely mean "return
   null/false" in the original. Clean up with runtime evidence in follow-up.
6. **PNE spot-checks pass.** Fresh IL (`ilspycmd 11.3.0.10298`, 6,002 lines,
   sha256 `e7297e4a...`): `MaxLengthByLanguage = {7,12,5,6,6}` from
   `InitializeArray` blob `3F47267C...`; `Allowed` ranges U+AC00..U+D7A3
   (wrapped `(ushort)(c+0x5400) <= 0x2BA3`, constants 21504/11171), U+3041..3096,
   U+30A1..30FA, U+30FC, U+4E00..9FFF, U+3005; key codes 13/271; `lineSpacing
   = 1.3f`; all `ui.name.*` keys. `onSubmit` listener identity is HYPOTHESIS.
   No runtime-invalid casts/exception returns like OSS. Inferred visual
   constants remain explicitly HYPOTHESIS in source + ledger.
7. **Reviewed fix candidate compiles identically.** `oss_typed_fix.patch`
   (116 lines) fixes F1+F2+F3. Patched OSS = 80,063 B, sha256
   `c5470601230561d883aca665917ed32cb1326fa813926d8ec3bb2c8950475aad`;
   full 388-source compile gives 12,275 / 109 / 279 / 273 with per-file and
   per-code dicts identical to the delivered final tree, OSS 0/0, 0 log lines.

## Round-2 Changes

Branch `agent-43/help-tam17` adds only (no owner/override/board edits):

- `taming/tam17/evidence/agent-43-round2/README.md` — round-2 summary/verdict.
- `taming/tam17/evidence/agent-43-round2/review_findings.md` — F1-F4, PNE
  spot-checks, IL references, repro output, patch rationale.
- `taming/tam17/evidence/agent-43-round2/r2_verification.json` — my compile JSON
  vs owner JSON equality, delta/conservation, manifest audit, marker/HYPOTHESIS
  scans, baseline hashes, log scans.
- `taming/tam17/evidence/agent-43-round2/oss_typed_fix.patch` — reviewed OSS
  patch (F1+F2+F3).
- `taming/tam17/evidence/agent-43-round2/compile_fixed_candidate.json` — patched
  candidate hash + full-tree compile proof (same dicts as final).
- `taming/tam17/evidence/agent-43-round2/runtime_repro/` — `make_repro.py`,
  `make_fixed_oss.py`, `delivered_repro.cs`, `typed_fix_repro.cs`,
  `full_fix_repro.cs`, `REPRO_OUTPUT.txt`, `README.md`.
- This addendum in `reports/helpers/tam17-agent-43.md`.

## Round-2 Verification

Commands (this RDP, `C:\dgps4-a43\work\tam17_r2`, Python 3.12.10, dotnet
11.0.101 / SDK 10.0.405, `ilspycmd 11.3.0.10298`):

```text
cd C:\taming; python -X utf8 C:\taming\tools\compile_real.py --src C:\dgps4-a43\work\tam17_r2\tree_baseline --json ...\r2_baseline.json --log ...\r2_baseline.log
  -> rc=1, sources=388, refs=271, errors=12849, files_with_errors=111, files_zero_error=277, files_zero_error_zero_markers=271
cd C:\taming; python -X utf8 C:\taming\tools\compile_real.py --src C:\dgps4-a43\work\tam17_r2\tree_final --json ...\r2_final.json --log ...\r2_final.log
  -> rc=1, sources=388, refs=271, errors=12275, files_with_errors=109, files_zero_error=279, files_zero_error_zero_markers=273
python -X utf8 verify_r2.py -> out\r2_verification.json (all owner JSON dicts equal; manifest 39/0 mismatches; changed_files=2; regressions 0/0)
cd runtime_repro; dotnet run delivered_repro.cs / typed_fix_repro.cs / full_fix_repro.cs -> REPRO_OUTPUT.txt (F1/F2 reproduced; full fix passes)
cd C:\taming; python -X utf8 C:\taming\tools\compile_real.py --src C:\dgps4-a43\work\tam17_r2\tree_final_fix --json ...\r2_final_fix.json --log ...\r2_final_fix.log
  -> rc=1, 12275/109/279/273; per_file_errors/markers/per_code equal to r2_final; OSS 0 err / 0 markers; 0 log mentions
```

Repro output (verbatim in `runtime_repro/REPRO_OUTPUT.txt`): delivered
`ShakesOnEntry` stage path throws `InvalidCastException: Unable to cast
'List`1[System.String]' to 'List`1[System.Object]'`; columns path throws
`Row` → `Dictionary`2[System.Object,System.Object]`; typed fix returns
`True/True/False` and `LoadColumns` keys `[0,1]` count 2; full fix keys
`[0,1,2]` count 3. `r2_verification.json` also confirms 0 marker hits for
`//IL_`, `NoteDecompilerIssue`, `Method not found @` in both overrides, PNE 15
HYPOTHESIS lines, OSS 35, and no `(Dictionary<object`/`(List<object` in PNE.

## Handoff / Next steps

- **Owner agent-58:** before marking `tam17` done / merging `origin/agent-58/tam17`,
  apply `taming/tam17/evidence/agent-43-round2/oss_typed_fix.patch` (or
  equivalent typed-call fixes for F1/F2/F3) to the OSS override, re-run the
  full-tree compile (expected unchanged 12,275/22,476 and OSS 0/0), and run a
  host/Unity playthrough of opening-stage dialogue (both `_stage` CSV and
  columns-CSV fallback) to confirm F1/F2/F3 at runtime. Update the override
  hash/manifest/report accordingly (patched file sha256 `c5470601...`).
- **Owner report wording:** scope OSS status to "compiles with 0 errors/0
  markers and passes compile/marker/hash verification; runtime verification
  pending patch + playthrough". The manifest sentence should note 951,149 B
  includes the two overrides (evidence-only 853,275 B).
- **Follow-up F4:** replace fake-NRE exception-object returns/casts in OSS with
  explicit HYPOTHESIS dead-code/null-return handling during the runtime pass.
- **PNE:** accepted on IL spot-checks; no blocking findings. Its HYPOTHESIS
  visual/layout values remain to be compared against original-game captures
  when available (not present on this RDP).
- **AR/ER:** unchanged BLOCKED per round 1; do not ship overrides.
- Round-2 evidence total: 12 files, 79,573 B under
  `taming/tam17/evidence/agent-43-round2/` (text only, no game binaries).
