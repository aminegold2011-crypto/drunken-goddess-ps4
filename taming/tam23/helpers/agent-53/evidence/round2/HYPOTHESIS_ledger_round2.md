# tam23 round 2 - HYPOTHESIS / IL-loss ledger (agent-53)

Recovered assembly: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 bytes,
SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.
Evidence basis: raw Cpp2IL-lifted IL dumped with
`ilspycmd -il -t <type>` (29/29 pool_v5 target types) and ILSpy 11 output under
`C:\taming\ilspy_all`. Round 1 (PainFlash, MassageGaugeUI, ArinFaceScript) is
documented in `../HYPOTHESIS_ledger.md` and is unchanged in round 2.

## Reception/Data/GameState.cs (4 HYPOTHESIS tags; 1524c974..., 12,532 B, 616 lines)

| # | Site | IL evidence | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `IsRoute1AtCounter` (existing owner hypothesis, L273) | unresolved field comparison `== 2` in lifted IL | `route1Status == GuestRoute1Status.AtCounter` |
| 2 | `FormatOrgasm` (L467) | raw IL formats `"{0:F1}%"` with lost boxed arg (uninitialized local 8, IL L1301) | `$"{orgasm:F1}%"` |
| 3 | `ApplyWaitDecay` (existing owner hypothesis, L559) | lost call `@180405B020` on `num2` | `Mathf.RoundToInt` |
| 4 | `ChangeArousal` (L572) | raw IL local 1 (lost comparison) gates branches that assign `100` (upper) and `0` (lower) around `num`; exact predicates lost | clamp to `[0, 100]` |

Directly IL-proven fixes (no HYPOTHESIS needed):
- `IsBoobOrNippleMasturbating` RVA `0xe0128` and `IsPussyMasturbating` RVA
  `0xe01bc`: raw IL does integer `sub 5` then `ceq 0`; owner emitted
  `object obj = currentMasturbation - 5; return obj == null` (boxed int boxed to
  object, never null). Fixed to `currentMasturbation == MasturbationType.NipplePussy`
  (enum 5) in the else branch.
- Removed two tautological `(nint)0 == 0 { _ = 1; }` guards (raw lost
  `Unmanaged memory load [1829A699A]`).
- Note: raw `ChangeArousal` inlines threshold logic; private
  `CheckArousalThreshold` has zero call sites in lifted `GameState.il`; the owner's
  call to it with `prev`/`num` was kept.

## Hstatus1Manager.cs (4 HYPOTHESIS tags; 54302792..., 12,765 B, 389 lines)

| # | Site | IL evidence | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `UpdateHstatus1` anchors L179 | local 14 `Vector2` read 3x (IL L619) with no store in reconstructed IL | default `(0, 0)` anchors as in owner candidate |
| 2 | `CollectRows` L203 | RVA `0x1fe34`, 3694 B, 58 locals; closure local 58 uninitialized and read 13x (IL L1048); ILSpy failed | rewrite using the 14 `ldstr` keys present in raw IL (`hstatus1.label.*`, `status.times`); row composition/order/`topGap` unverified |
| 3 | `g__Add|42_0` L278 | locals 0-4 (`object`) and 10 uninitialized (IL L2735-2763) | value/paragraph/topGap closure reconstruction |
| 4 | `LastMasturbation` L307 | RVA `0x20cb0`, 1465 B, 58 locals; local 45 `object` uninitialized (IL L2450) | formatting reconstruction |

Directly IL-proven fixes (no HYPOTHESIS needed):
- `UpdateHstatus1` RVA `0x1fbb4`: raw IL selects `textJP` with `num == 0` and
  EN/KR/TW/CN with `num - 1/2/3/4 == 0`. Owner emitted `object obj = num - k;
  obj == null` (boxed int never null), so only JP was active. Fixed to
  `num == 1..4`.
- Removed four dead `return (string[][])(object)new IndexOutOfRangeException()`
  fallbacks; array length is always 1 so the bounds branch is always true.
