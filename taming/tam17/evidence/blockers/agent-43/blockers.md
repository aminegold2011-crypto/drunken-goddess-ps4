# tam17 agent-43 - independent IL-loss blocker audit: ArinRequest.cs + ExpressionResolver.cs

## Status

**BOTH FILES BLOCKED as clean 0-error / 0-active-marker overrides.** No override source
file is shipped for either target; the canonical wave-3 baseline tree keeps the raw388
revised-Cpp2IL files unchanged.

| target | wave-3 Roslyn errors | active markers (//IL_ + NDI + MNF) | verdict |
|---|---:|---:|---|
| `ArinRequest.cs` | 387 | 873 (486 + 271 + 116) | BLOCKED - 38 IL-loss-blocked methods, 19 trivial Reset wrappers, 5 MNF-only, 2 stack-warning methods |
| `Reception/Controllers/ExpressionResolver.cs` | 288 | 543 (382 + 159 + 2) | BLOCKED - 29 IL-loss-blocked methods, 2 MNF-only |

The blocker is not merely poor C# formatting. The recovered `Assembly-CSharp.dll` IL
itself contains `ldstr "Unmanaged memory load: [...]"` / `ldstr "Method not found @..."` /
`ldstr "Not implemented instruction: ..."` followed by
`call Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)` **in place of the missing
operations**. Deleting the diagnostic calls removes the markers but not the missing
loads/calls/branches, so compile-clean marker deletion is not a faithful reconstruction.

## Toolchain and harness

- Fresh RDP harness rebuilt at `C:\taming` from agent-42's copy; full source tree
  `C:\dgps4-a43\work\tam17\baseline_src` = copy of `C:\taming\raw388` (388 `.cs`) with
  parse fixtures, tam02, tam12 and tam13 overrides applied on top (existing files
  overwritten in place, no extra files added), 388 sources and 271 reference DLLs.
- Compiler: `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll` via
  `C:\taming\compile_real.py`; dotnet host 11.0.101, Python 3.12.10.
- Decompiler/IL dumper: `C:\taming\ilspycmd\ilspycmd.cmd` (ILSpy 11.3.0.10298).
- Recovered DLL: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 bytes,
  sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.

### Commands run

```powershell
# canonical wave-3 baseline
python C:\taming\compile_real.py --src work\tam17\baseline_src `
  --log work\tam17\logs\baseline.log --json work\tam17\evidence\baseline_compile.json
# baseline: {"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,
#            "files_zero_error":277,"files_zero_error_zero_markers":275}
# markers total 23496; top codes CS0030 6795, CS1061 1463, CS0019 1235, CS0266 769,
# CS0037 685, CS0122 680, CS0029 294, CS0023 211, CS0104 169, CS0117 147

# IL dumps (stderr empty)
C:\taming\ilspycmd\ilspycmd.cmd -il -t ArinRequest C:\taming\GameAssemblies\Assembly-CSharp.dll > work\tam17\il\ArinRequest.il
C:\taming\ilspycmd\ilspycmd.cmd -il -t Reception.Controllers.ExpressionResolver C:\taming\GameAssemblies\Assembly-CSharp.dll > work\tam17\il\ExpressionResolver.il

# fresh independent audit (this directory's tools/audit_il_loss.py)
python tools\audit_il_loss.py --type ArinRequest --rel ArinRequest.cs --ilspy-rel ArinRequest.cs `
  --il il\ArinRequest.il --baseline-src baseline_src --baseline-log logs\baseline.log `
  --work work\blockers\ar --out evidence\blockers\agent-43\ArinRequest.json `
  --clean-roots inputs\tam02\taming\overrides\Assets\Scripts\Assembly-CSharp `
  --clean-roots inputs\tam12\taming\tam12\candidate\taming-overrides `
  --clean-roots inputs\tam13\taming\overrides `
  --extra-json ilspy11_raw=evidence\ilspy_arer.json --extra-json ilspy11_norm=evidence\norm_arer.json
python tools\audit_il_loss.py --type Reception.Controllers.ExpressionResolver `
  --rel Reception/Controllers/ExpressionResolver.cs --ilspy-rel Reception.Controllers\ExpressionResolver.cs `
  --il il\ExpressionResolver.il ... (same options, output ExpressionResolver.json)
python tools\build_matrix.py             # writes *.methods.csv, *.csharp_methods.csv, SUMMARY.json
python tools\strip_marker_diag.py        # diagnostic marker-strip compiles (NOT deliverables)
```

## Input hashes

| artifact | sha256 | bytes |
|---|---|---:|
| `ArinRequest.cs` (raw388 == baseline file) | `1f58c3e76ca3ac2f130774bb41a388539e4ee635d0050dc105ef7dce852b4bb4` | 224111 |
| `ilspy_all/ArinRequest.cs` | `9afe757d7a7dfb0ffb5eed1c59481c03275280f0cbf2be0ade2d352e22d5df26` | 247502 |
| `il/ArinRequest.il` | `ca0eed7e23c216d9ffa4eccea7bfeb985793facc57bb73a44dbf78bbb293e8d9` | 744547 |
| `Reception/Controllers/ExpressionResolver.cs` (raw388 == baseline file) | `3f6e91ed24bf85b9f41f016461a78ce8ecefe35b2ee3e2ebb786337bf0e75d3c` | 118755 |
| `ilspy_all/Reception.Controllers/ExpressionResolver.cs` | `11c634e6cc03258ab3b01e0f3c8459ad7c1f09ef6c935e42e6fd8f31466a5fd6` | 118806 |
| `il/ExpressionResolver.il` | `4021b1e1763b34511b44fad78e36172767c46548b05e82228727ad5f1b71f4e8` | 227425 |
| `evidence/baseline_compile.json` | `f3cadd014abec8f5ecf4f7b304d8bcb61eeb683c11a9c4dd00762cc2913a35ef` | 20590 |

Identical-to-raw388 check for both wave-3 baseline files: **true** (no tam02/tam12/tam13
override exists for either target).

## Baseline measurements on the canonical wave-3 tree

| target | errors | //IL_ | NDI | MNF | non-warning note categories | error codes |
|---|---:|---:|---:|---:|---|---|
| `ArinRequest.cs` | 387 | 486 | 271 | 116 | unmanaged load 135, MNF 116, indirect call 9, unknown call target 8, not implemented 2, indirect jump 1 | CS0030 229, CS1061 53, CS0037 39, CS0019 21, CS0029 12, CS0122 9, CS1678 6, CS1510 5, CS1661 5, CS0079 2, CS0266 2, CS0023 2, CS0165 1, CS0117 1 |
| `ExpressionResolver.cs` | 288 | 382 | 159 | 2 | unmanaged load 149, not implemented 5, indirect jump 3, MNF 2 | CS0030 220, CS0019 41, CS0266 10, CS1061 8, CS0023 5, CS1510 4 |

## IL dump evidence (`ilspycmd -il` from recovered Assembly-CSharp.dll)

| metric | ArinRequest | ExpressionResolver |
|---|---:|---:|
| IL methods total | 229 | 43 |
| methods with notes | 64 | 31 |
| methods without notes | 165 | 12 |
| `NoteDecompilerIssue` call sites in IL | 327 | 166 |
| - unmanaged memory load | 133 | 149 |
| - method not found @address | 116 | 2 |
| - indirect call | 9 | 0 |
| - unknown call target operand | 8 | 0 |
| - not implemented instruction | 2 | 5 |
| - indirect jump | 1 | 3 |
| - warning: non-empty stack at method end | 39 | 7 |
| - other warnings | 19 | 0 |
| distinct MNF addresses | 16 | 1 |

Cross-check of C# note text vs IL non-warning notes:
- `ExpressionResolver`: 159 C# NDI == 159 IL non-warning note calls (exact multiset match).
- `ArinRequest`: 271 C# NDI vs 269 IL non-warning note calls; the +2 are exactly
  `Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10]` and `+18`, which occur
  once in IL method `'<>c'::'<Judge>b__109_1'` (26 IL instructions) and twice in raw388 C#
  because raw388 duplicates the lambda body inline inside `Judge()` (lines 4492-4511)
  while also declaring the real method at lines 58-77 with mangled `Unsafe.Write` output.
  This duplication is itself an artifact of the recovered decompilation, not extra logic.

### The lost operations are inside the IL stream

Representative IL from `ArinRequest.il` (`<Judge>b__109_1`, RVA 0x1bbc9c):

```il
IL_000f: ldstr "Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+10]"
IL_0014: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
IL_001b: ldstr "Unmanaged memory load: [methodInfo @ r8 (Il2CppMethodInfo)+18]"
IL_0020: call void Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)
```

`Method not found @18032C750` appears 38 times in `ArinRequest.cs` in 19 explicit
`IEnumerator.Reset` wrappers (2 per wrapper, e.g. `<CutRoutine>d__135::Reset` RVA 0x1bc750,
66 bytes, 16 IL instructions); in IL the diagnostic sits between the
`NotSupportedException` construction and `throw`.

### Even marker-free-looking methods can be behaviorally lost

`ArinRequest::.ctor` (RVA 0x47808, 350 code bytes) has no NDI marker, yet its IL loads six
`ldc.i8` color-like constants, discards them with `pop`, then stores an **uninitialized**
`Color` local `[1]` (declared at `.locals init [1]`, never initialized by any instruction)
into all five `Color` fields:

| IL offset | i8 constant (hex) | emitted store |
|---|---:|---|
| IL_0048 | `3860602666` = `0xE61C1F2A` | `pop` (no following store) |
| IL_00d6 | `3263954944` = `0xC28C0000` | `pop`, then `memoFontSize = 28` |
| IL_00eb | `4284633841` = `0xFF6252F1` | `pop`; `memoColor = ldloc 1` |
| IL_00ff | `4290304756` = `0xFFB8DAF4` | `pop`; `titleColor = ldloc 1` |
| IL_0113 | `4285253887` = `0xFF6BC8FF` | `pop`; `entryColor = ldloc 1` |
| IL_0127 | `4284700389` = `0xFF6356E5` | `pop`; `doneColor = ldloc 1`; `overColor = ldloc 1` |

HYPOTHESIS: the `0xFF......` constants are packed ARGB color literals; `Color` value
conversion/constructor calls were lost. Unproven from artifacts, so the ctor cannot be
called faithful either. Its single Roslyn error is `base._002Ector()` (CS0117).

## Per-method verdicts

Tier definitions:
- `il_loss_blocked`: recovered IL has `unmanaged_memory_load`, `not_implemented_instruction`,
  `indirect_jump`, `indirect_call`, or `unknown_call_target_operand` (metadata/control-flow loss).
- `trivial_reset_boilerplate_recoverable_with_HYPOTHESIS`: only MNF `18032C750` in a
  compiler-generated `IEnumerator.Reset` wrapper (standard `throw new NotSupportedException()`).
- `mnf_only_recoverable_with_HYPOTHESIS`: only MNF address(es), no other loss category;
  call target must be reconstructed from context and is unproven.
- `warnings_only_untrusted_stack`: IL ends with non-empty stack warning (output unreliable).
- `no_notes`: no native diagnostic calls in the IL method (does not guarantee C# compile
  or semantic fidelity; many are compiler-generated ctors/Dispose/getters).

| tier | ArinRequest methods | ExpressionResolver methods |
|---|---:|---:|
| `il_loss_blocked` | 38 | 29 |
| `trivial_reset_boilerplate_recoverable_with_HYPOTHESIS` | 19 | 0 |
| `mnf_only_recoverable_with_HYPOTHESIS` | 5 | 2 |
| `warnings_only_untrusted_stack` | 2 | 0 |
| `no_notes` | 165 | 12 |
| **total** | **229** | **43** |

Full per-method rows (all 229 / 43 IL methods): `ArinRequest.methods.csv`,
`ExpressionResolver.methods.csv`. MNF-only methods:
- ArinRequest: `'<StartFace>d__93'::MoveNext`, `ArinRequest::BeginCombo`,
  `ArinRequest::MildestUnlocked`, `ArinRequest::HasUnlockedAction`,
  `ArinRequest::HandleSelectionChanged`.
- ExpressionResolver: `ExpressionResolver::GetTouchExpressionCategory`,
  `ExpressionResolver::GetB2ContextForTouch` (both MNF `180552BE0`).
- Warnings-only: `'<MemoInRoutine>d__174'::MoveNext` (RVA 0x1bde28) and
  `ArinRequest::FadeMemo` (RVA 0x4751c).

### ArinRequest - highest-loss IL methods (top 15 substantive; 19 Reset wrappers omitted here)

| method | RVA | code B | IL ins | notes | loss categories | MNF addresses | verdict |
|---|---:|---:|---:|---:|---|---|---|
| `ArinRequest::BuildMemo` | 0x45740 | 4529 | 1144 | 30 | MNF=19, unmanaged=10 | 18032B9C0, 18032B9E0, 18032C370, 1803EDE40 | il_loss_blocked |
| `ArinRequest::BuildTalkButton` | 0x42018 | 4716 | 1241 | 27 | unmanaged=20, MNF=4, indcall=2 | 18032B9E0, 18032C370 | il_loss_blocked |
| `ArinRequest::RefreshMemo` | 0x47028 | 1254 | 334 | 26 | unmanaged=18, indcall=4, unkcall=2, MNF=1 | 18101C140 | il_loss_blocked |
| `'<MemoOutRoutine>d__176'::MoveNext` | 0x1be1d0 | 1678 | 464 | 21 | unmanaged=20, MNF=1 | 1803B1560 | il_loss_blocked |
| `ArinRequest::Generate` | 0x43e98 | 2707 | 713 | 15 | unmanaged=10, MNF=4 | 180512670, 18101C140 | il_loss_blocked |
| `ArinRequest::CanIssue` | 0x40c14 | 879 | 223 | 12 | MNF=8, unmanaged=4 | 180502790, 1805027D0, 180502850, 180512670 | il_loss_blocked |
| `ArinRequest::UpdateIdleTalkButton` | 0x41528 | 872 | 242 | 9 | unmanaged=7, indcall=1 | - | il_loss_blocked |
| `ArinRequest::Generate` | 0x433f8 | 2706 | 709 | 9 | unmanaged=3, MNF=3, notimpl=2 (`psrldq xmm6,8` x2) | 181004BF0, 18101C140 | il_loss_blocked |
| `ArinRequest::TrackPose` | 0x3f33c | 475 | 124 | 6 | unmanaged=3, MNF=2 | 180512670 | il_loss_blocked |
| `ArinRequest::CreateText` | 0x46900 | 1009 | 254 | 6 | MNF=4, unmanaged=2 | 18032B9C0, 18032C370 | il_loss_blocked |
| `ArinRequest::ClearEntries` | 0x46d00 | 507 | 137 | 6 | unmanaged=4, MNF=1 | 18101C140 | il_loss_blocked |
| `'<TalkRoutine>d__142'::MoveNext` | 0x1c09dc | 1301 | 340 | 5 | unmanaged=2, MNF=2, indcall=1 | 181004BF0, 181007A10 | il_loss_blocked |
| `ArinRequest::LateUpdate` | 0x3e6a0 | 2325 | 656 | 5 | MNF=3, unmanaged=1 | 18032B9E0, 18101C140 | il_loss_blocked |
| `ArinRequest::CanRepeat` | 0x44938 | 679 | 175 | 5 | unmanaged=3, MNF=1 | 18101C140 | il_loss_blocked |
| `'<CutRoutine>d__135'::MoveNext` | 0x1bc138 | 1526 | 377 | 4 | unkcall=2 (`il2cpp_value_box`), MNF=1, unmanaged=1 | 180512670 | il_loss_blocked |

All 19 Reset wrappers have code size 66, 16 IL instructions, 4 note calls
(MNF 18032C750 x2 + `warning_non_empty_stack_at_method_end` + `warning_other`).
RVAs: 0x1bc750, 0x1bccc4, 0x1bcff8, 0x1bd65c, 0x1bda24, 0x1bdb30, 0x1bdda4, 0x1be14c,
0x1be880, 0x1becf0, 0x1bef5c, 0x1bf374, 0x1bf69c, 0x1bf9a0, 0x1c0210, 0x1c051c, 0x1c071c,
0x1c0958, 0x1c0f14.

Other not-implemented/unknown-call sites in ArinRequest:
- `ArinRequest::Generate` RVA 0x433f8: `psrldq xmm6,8` x2.
- `ArinRequest::RefreshMemo` RVA 0x47028, `ArinRequest::RandomKey` RVA 0x45348,
  `'<CutRoutine>d__135'::MoveNext` RVA 0x1bc138, `'<GreetingRoutine>d__95'::MoveNext`
  RVA 0x1bd07c, `'<SayParts>d__136'::MoveNext` RVA 0x1c0294: unknown call target
  `il2cpp_value_box`.
- `'<IssueRoutine>d__122'::MoveNext` RVA 0x1bdaa8: unresolved indirect jump `v54 @ rcx_v3`.

### ExpressionResolver - top 20 of 31 note-bearing IL methods by note count

| method | RVA | code B | IL ins | notes | loss categories | verdict |
|---|---:|---:|---:|---:|---|---|
| `ExpressionResolver::ResolveCurrent` | 0x1046c0 | 5069 | 1386 | 79 | unmanaged=78 | il_loss_blocked |
| `ExpressionResolver::.cctor` | 0x106a78 | 1277 | 369 | 27 | unmanaged=26 | il_loss_blocked |
| `ExpressionResolver::GetTokens_TouchRefusal` | 0x101fb8 | 435 | 127 | 9 | unmanaged=8 | il_loss_blocked |
| `ExpressionResolver::GetTokens_Refusal` | 0x105e84 | 662 | 177 | 9 | unmanaged=8 | il_loss_blocked |
| `ExpressionResolver::GetMasturbationRotationToken` | 0x106878 | 497 | 133 | 7 | unmanaged=4, notimpl=2 (`imul edi` x2) | il_loss_blocked |
| `ExpressionResolver::GetTokens_Detected` | 0x102f54 | 319 | 85 | 4 | unmanaged=3 | il_loss_blocked |
| `ExpressionResolver::GetTokens_OutfitExposed` | 0x10272c | 212 | 60 | 3 | unmanaged=2, indjump=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_GuestService` | 0x102894 | 576 | 145 | 3 | unmanaged=2, indjump=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_EroZoneTormented` | 0x1019cc | 598 | 151 | 2 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_B2` | 0x104364 | 169 | 39 | 2 | unmanaged=1, indjump=1 | il_loss_blocked |
| `ExpressionResolver::GetSubmissionLevel` | 0x10084c | 267 | 76 | 1 | notimpl=1 (`imul ecx`) | il_loss_blocked |
| `ExpressionResolver::GetTokens_WorkFocus` | 0x100c54 | 403 | 99 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_OrderReceived` | 0x100df4 | 746 | 182 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_ShamefulOrder` | 0x1010ec | 467 | 117 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_ShamefulOrderStop` | 0x1012cc | 243 | 62 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_ShamefulPose` | 0x1013cc | 351 | 87 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_BodyTouched` | 0x101538 | 550 | 133 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_EroZoneTouched` | 0x10176c | 594 | 143 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_Inserted` | 0x101c30 | 446 | 109 | 1 | unmanaged=1 | il_loss_blocked |
| `ExpressionResolver::GetTokens_Removed` | 0x101dfc | 432 | 106 | 1 | unmanaged=1 | il_loss_blocked |

Remaining 11 note-bearing IL methods (rows 21-31, not in the top-20 table above; exact
rows in `ExpressionResolver.methods.csv`):
- 7 one-unmanaged-load methods: `GetTokens_UndressedHidden` (0x102178, 559 B / 135 ins),
  `GetTokens_UndressedVisible` (0x1023b4, 451 B / 110 ins), `GetTokens_WorkDisturbed`
  (0x10280c, 124 B / 32 ins), `GetTokens_PlayerMasturbatingBehind` (0x1030a0, 247 B / 63 ins),
  `GetTokens_SpermSplashed` (0x1031a4, 265 B / 68 ins), `GetTokens_SpermSplashed_B2`
  (0x1032bc, 1334 B / 353 ins), `GetTokens_B2_Default` (0x10441c, 399 B / 98 ins).
- 2 not-implemented methods: `DetermineB2ContextFromState` (0x1045b8, 249 B / 67 ins, lost
  `sbb eax,eax`) and `GetRotationMode` (0x1062e0, 1060 B / 277 ins, lost `sbb eax,eax`).
- 2 MNF-only methods: `GetTouchExpressionCategory` (0x103800, 2009 B / 506 ins) and
  `GetB2ContextForTouch` (0x103fe8, 878 B / 227 ins), both MNF `180552BE0` (1 note each).

### C# error attribution (raw388 baseline)

| class | ArinRequest methods | ArinRequest errors | ExpressionResolver methods | ExpressionResolver errors |
|---|---:|---:|---:|---:|
| methods with NDI marker calls | 61 | 350 | 31 | 250 |
| NDI-free methods with //IL_ type comments | 15 | 27 | 11 | 38 |
| NDI-free and //IL_-free ("shape clean") | 98 | 5 | 1 | 0 |
| errors outside parsed methods (property accessors) | - | 5 | - | 0 |
| **total** | **174 parsed** | **387** | **43 parsed** | **288** |

ArinRequest extras:
- 1 additional NDI call (`Unmanaged memory load: [1829A6F7C]`, line 3538) sits in the
  `PoseOrderDue` property getter, outside the 174 parsed methods (hence 270 NDI in parsed
  methods + 1 = 271).
- 5 unassigned errors are CS0030 (`NullReferenceException` to `int`) in property getters:
  `IsAsleep` line 3529, `PoseOrderDue` line 3562, `WillReactAfterCombo` line 3581,
  `HoldsTargets` line 3598, `IsDozing` line 3638.
- Shape-clean methods with errors are only `RequestList` (4 CS1061 on mangled
  `List<object>._size` / `List<string>` casts) and the constructor (1 CS0117
  `base._002Ector`); the rest of the 98 shape-clean methods are compiler-generated
  Dispose/ctors/getters or helpers. The ctor still has the lost Color initialization
  documented above, so "shape clean" is not equal to faithful.
- `ExpressionResolver` has one shape-clean parsed method, `GetBlushLevel` (lines 134-146,
  0 errors, 0 NDI, 0 //IL_). Its 11 NDI-free methods with //IL_ comments hold 38 errors
  across 10 methods: `GetSexRotationToken` 10, `GetTokens_GuestServiceMasturbation` 6,
  `GetOutfitExpressionCategory` 5, `HasAnyDetectedGuest`/`HasAnyGuestInStep3`/
  `ResolveGuestServiceContextFromState` 4 each, `IsShamefulPoseState` 2, and
  `GetSubmissionLevelForGuestTouching`/`GetArousalLevel`/`GetOrgasmStage` 1 each; the
  11th, `ConvertCategory`, has 0 errors.

### C# hot methods (top 15 by NDI; full list in *.csharp_methods.csv)

ArinRequest:

| C# method | lines | errors | NDI | //IL_ | MNF |
|---|---|---:|---:|---:|---:|
| BuildMemo | 7003-7551 | 44 | 29 | 52 | 19 |
| BuildTalkButton | 5272-5939 | 77 | 27 | 97 | 4 |
| RefreshMemo | 7771-7927 | 21 | 25 | 19 | 1 |
| MoveNext | 1506-1723 | 14 | 21 | 21 | 1 |
| Generate | 6261-6610 | 21 | 14 | 30 | 4 |
| CanIssue | 4764-4861 | 1 | 12 | 1 | 8 |
| Generate | 5980-6259 | 34 | 8 | 15 | 3 |
| UpdateIdleTalkButton | 5007-5094 | 2 | 8 | 7 | 0 |
| CreateText | 7553-7677 | 15 | 6 | 14 | 4 |
| MoveNext | 3085-3232 | 16 | 5 | 8 | 2 |
| ClearEntries | 7679-7734 | 7 | 5 | 5 | 1 |
| TrackPose | 4197-4243 | 0 | 5 | 3 | 2 |
| LateUpdate | 3824-4119 | 49 | 4 | 48 | 3 |
| CanRepeat | 6612-6712 | 7 | 4 | 8 | 1 |
| MoveNext | 243-384 | 2 | 4 | 11 | 1 |

ExpressionResolver:

| C# method | lines | errors | NDI | //IL_ | MNF |
|---|---|---:|---:|---:|---:|
| ResolveCurrent | 2267-2930 | 38 | 78 | 63 | 0 |
| ExpressionResolver (.cctor) | 3369-3511 | 20 | 26 | 20 | 0 |
| GetTokens_TouchRefusal | 873-942 | 8 | 8 | 7 | 0 |
| GetTokens_Refusal | 3019-3113 | 8 | 8 | 7 | 0 |
| GetMasturbationRotationToken | 3297-3367 | 21 | 6 | 21 | 0 |
| GetTokens_GuestService | 1218-1307 | 7 | 3 | 9 | 0 |
| GetTokens_Detected | 1470-1518 | 5 | 3 | 5 | 0 |
| GetTokens_OutfitExposed | 1169-1198 | 3 | 3 | 7 | 0 |
| GetTokens_B2 | 2155-2175 | 3 | 2 | 5 | 0 |
| GetTokens_SpermSplashed_B2 | 1598-1804 | 43 | 1 | 52 | 0 |
| GetTokens_EroZoneTormented | 648-740 | 16 | 1 | 16 | 0 |
| GetSubmissionLevel | 18-53 | 8 | 1 | 10 | 0 |
| GetRotationMode | 3151-3235 | 8 | 1 | 11 | 0 |
| GetTokens_SpermSplashed | 1559-1596 | 5 | 1 | 5 | 0 |
| GetTokens_WorkFocus | 148-206 | 4 | 1 | 4 | 0 |

## Method-not-found address cross-reference (raw388 corpus = 388 files)

`recovered` = a zero-marker override exists at the same relative path in tam02/tam12/tam13.

ArinRequest's 16 addresses:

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

- `ArinRequest.cs` itself is never among the recovered files (no zero-marker override).
- `18032C750`: all 38 C# occurrences are the 2-per-wrapper notes in the 19
  `IEnumerator.Reset` methods (verified by enclosing-method breakdown); only the two
  notes per wrapper exist, and replacing with the standard
  `throw new NotSupportedException()` is the HYPOTHESIS repair.
- `180502650`, `180502790`, `1805027D0`, `180502850`, `180512670` have **0** recovered
  files across the 388-source corpus; `180512670` is used 14 times in ArinRequest itself
  (`Generate`, `CutRoutine.MoveNext`, `CanIssue`, `TrackPose`, etc.).

ExpressionResolver's single address:

| address | raw388 files | raw388 occurrences | recovered files |
|---|---:|---:|---|
| 180552BE0 | 6 | 12 | 1 (`Reception/Controllers/SuspicionCalc.cs`) |

Remaining files with `180552BE0`: `Reception/Data/TouchPoseTable.cs` (5),
`Reception/Controllers/CommandExecutor.cs` (2), `Reception/Controllers/ExpressionResolver.cs` (2),
`Reception/UI/CommandBox.cs` (1), `Reception/Controllers/...` one more; `ExpressionResolver.cs`
is not recovered.

## Variant compiles and diagnostics (same full 388-source tree)

| candidate | ArinRequest errors / markers | ExpressionResolver errors / markers | tree errors / files with errors | note |
|---|---:|---:|---:|---|
| wave-3 baseline (raw388) | 387 / 873 | 288 / 543 | 12849 / 111 | canonical baseline |
| ILSpy11 raw overrides (no edits) | 11 / 1003 | 0* / 543 | 11 / 1 | *only syntax phase: csc reports 11 CS1525 `(T)(ref x)` in ArinRequest and suppresses all semantic diagnostics across the tree |
| normalized ILSpy11 (`norm_ilspy.py`, strips //IL_ + rewrites casts) | 494 / 387 | 288 / 161 | 12956 / 111 | NDI+MNF markers remain; errors worse than raw for AR, identical for ER |
| diagnostic `strip_raw` (delete NDI + //IL_ lines from raw388 targets) | 387 / 0 | 288 / 0 | 12849 / 111 | markers gone, errors unchanged -> marker deletion is not repair |
| diagnostic `strip_ilspy` (delete NDI + //IL_ lines from ILSpy11 raw) | 11 / 0 | 0* / 0 | 11 / 1 | *again syntax-suppressed; not a real pass |
| diagnostic `strip_ilspy_syntaxfix` (also rewrite 11 `(T)(ref x)` -> `(T)x` in AR) | 732 / 0 | 288 / 0 | 13194 / 111 | real semantic errors surface: AR 732 (>387 baseline), ER 288 (=baseline) |

Notes:
- `strip_ilspy` and the earlier `ilspy11_raw` compile are misleading if read naively:
  with any syntax error present, csc emits only syntax diagnostics, so the other 387
  files report zero errors. Once the 11 AR syntax artifacts are rewritten, the full tree
  shows 13,194 errors (`strip_ilspy_syntaxfix.json`), with only AR changing (+345 over
  baseline). This confirms ILSpy11 raw recovery does not remove the underlying loss and
  is not a clean candidate.
- Diagnostic variants under `cand/strip_diag/` are **not deliverables** and were not
  committed as overrides; only JSON/log evidence is kept.

## Cross-check against independent tam09 evidence

Compared with `origin/agent-38/tam09:taming/tam09/evidence/blockers/{ArinRequest,ExpressionResolver}.json`
(fetched read-only into `work/tam17/evidence/tam09_*.json`):
- IL method maps agree 1:1: ArinRequest 229 methods (64 with notes, 165 without, 327 note
  calls), ExpressionResolver 43 methods (31 with notes, 12 without, 166 note calls);
  every method name and `note_calls` value matches, 0 mismatches.
- raw388 note category counts match exactly for both files.
- ExpressionResolver normalized candidate is **byte-identical** to the tam09 normalized
  candidate: sha256 `df9c624d6b8b7e8aac253c8508059be00c45a158895bfddca9ae6a71f7794109`,
  99,507 bytes, 288 errors, 161 markers.
- ArinRequest normalized candidate differs only because tam09's older raw388 revision
  (`91cba369...`, 224,039 B, 374 errors) differs from the canonical wave-3 raw388
  (`1f58c3e7...`, 224,111 B, 387 errors); markers (873) and note categories are identical.
- Fresh wave-3 baseline reproduces the canonical tree numbers exactly
  (12849 errors / 111 files / 23496 markers / 275 zero-error-zero-marker files).

## Verdict and handoff

- **ArinRequest.cs: BLOCKED.** 38 of 229 IL methods are IL-loss blocked (including all
  business-heavy methods: BuildMemo, BuildTalkButton, RefreshMemo, LateUpdate, Generate,
  CanIssue, CreateEntry/ClearEntries, all routine state machines), carrying 350 of 387
  C# errors directly in 61 NDI-marked methods plus 27 type-comment errors and 5 property
  getter errors. 133 unmanaged loads, 116 MNF sites across 16 addresses (5 addresses with
  zero recovered corpus precedent), 9 indirect calls, 8 unknown call targets, 2
  not-implemented SSE instructions and 1 unresolved indirect jump occur inside the
  recovered IL itself. 19 Reset wrappers are trivially recoverable with HYPOTHESIS, and
  5 MNF-only small methods need context-based reconstruction, but that cannot cure the
  38 blocked methods.
- **ExpressionResolver.cs: BLOCKED.** 29 of 43 IL methods are IL-loss blocked, including
  every non-trivial token helper (ResolveCurrent 78 unmanaged loads, .cctor 26, Refusal/
  TouchRefusal 8 each, MasturbationRotationToken with 2 not-implemented `imul edi`,
  GetSubmissionLevel with lost `imul ecx`, DetermineB2ContextFromState/GetRotationMode
  with lost `sbb eax,eax`, three unresolved indirect jumps). 149 unmanaged loads, 5 not
  implemented instructions, 3 indirect jumps, 2 MNF `180552BE0` sites; 250/288 errors sit
  in the 31 NDI-marked methods and the remaining 38 in 11 type-comment methods.
- Do **not** ship a marker-stripped or ILSpy raw candidate for either file: diagnostic
  compiles prove it leaves missing operations and still fails or hides errors. Keep both
  as transparent blockers in the tam17 report unless original native metadata/IL is
  supplied to resolve the marked losses, or the owner explicitly accepts
  HYPOTHESIS-level reconstruction for the 38 + 29 blocked methods (a separate decision,
  not source-faithful recovery).

Artifacts: `ArinRequest.json`, `ExpressionResolver.json` (full per-method IL/C# data),
`ArinRequest.methods.csv`, `ExpressionResolver.methods.csv` (all IL methods),
`ArinRequest.csharp_methods.csv`, `ExpressionResolver.csharp_methods.csv`,
`SUMMARY.json`, `baseline_compile.json`, `ilspy_arer.json`, `norm_arer.json`,
`strip_diag.json`, `strip_*.json`, and reproducible scripts under `tools/`.
