# p15 - agent-10 helper: U02 RequiredFamAlcoholPercent + U10 bAlcoholFollowsBartender recovered

## Summary

Helper slice on p15 (owner agent-20, base `origin/agent-20/p15@edf747b`,
branch `agent-10/help-p15`): resolved the two blocked p04 bar-rule units
**U02** (`RequiredFamAlcoholPercent=50`, Fam rule 0006 / Astakila) and **U10**
(`BCS_DrinkDataAsset::bAlcoholFollowsBartender`, drink 0120 / Halve ability
snapshot timing) from the original shipping executable and cooked data, and
delivered a deterministic probe, typed evidence, replayable vectors, and unit
tests. No owner files (`src/gameplay/bar_rules.*`,
`src/gameplay/main_game_session.*`, `tools/gameplay/gen_bar_rules_data.py`,
docs) or other helper files were modified; owner wiring of the recovered
formulas remains with agent-20, with exact mapping notes below.

- Source exe (never committed): `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  size `151,393,064` bytes, image base `0x140000000`.
- Result: `resolved` (high confidence, static bytes + reflection property
  records + cooked data + offline C-semantics models); no live runtime
  breakpoint was executed in this slice.

## Findings

### U02 - RequiredFamAlcoholPercent is resolved in the native Fam-skill gate

- **Eligibility gate `0x144dcda50`** (`rcx=BCS_FamSkillItemDataAsset*`,
  `rdx=unlocked TArray<BCS_DrinkDataAsset*>*`, `r8d=cur`, `r9d=max`,
  stack arg5 = membership-test bypass byte):
  1. `unlocked_gate 0x144dce0f0` runs first: if
     `RequiredUnlockedSpecialDrinkCount(+0x138) > 0`, count distinct
     `DrinkID(+0x34)` over unlocked drinks with `enabled(+0x30)` and
     `special(+0x48)` and `!drawOnly(+0x49)`; require `>=` that count. Then
     every `RequiredUnlockedDrinks` soft ref (ptr `+0x140`, count `+0x148`,
     stride `0x28`) must resolve to a `BCS_DrinkDataAsset` whose `DrinkID`
     appears in the unlocked array.
  2. `if arg5 != 0: return true` (bypasses only the percent check, not the
     unlocked gate).
  3. `pct = int32[item+0x150]` (`RequiredFamAlcoholPercent`); `pct <= 0` ->
     true; `max <= 0` -> false; else **signed 64-bit cross-multiply**
     `(int64)cur * 100 >= (int64)pct * (int64)max`.
  4. Callers (4): `0x144df37d2`, `0x144df384c`, `0x144df64ba`,
     `0x144df6765`. The bypass argument is the result of `0x144de6360(ctx,item)`.
- **EventScript condition `BCS_ChobiCondition_FamAlcoholPercent::Evaluate`
  `0x144d91310`** (vtable `0x147896fd8`, slot 84; ctor `0x144d912d0` defaults
  `Op[+0x38]=5` GreaterOrEqual, `Value[+0x3c]=50`): resolves
  `holder[+0x340]` DrinkerStatus; `denom = int32[fam+0x12c]` (AlcoholMax);
  `percent = 0` if `denom <= 0`, else `int64(max(int32[fam+0x124],0)) * 100 /
  denom` truncated toward zero, low 32 bits sign-extended; result is
  `CompareOp(byte[+0x38], percent, int32[+0x3c])`. Note this truncating percent
  predicate is distinct from the gate's exact cross-multiply.
- **Comparator `0x144d61630`** (`ECBS_CompareOp`, jump table `0x144d6167c`):
  `0=EQ, 1=NE, 2=LT, 3=LE, 4=GT, 5=GE`, `>5 -> false`, signed 64-bit operands.
- **Related condition `FamAlcoholState::Evaluate` `0x144d913f0`** (vtable
  `0x1478972e0`, slot 84; ctor `0x144d913b0`): compares byte `cond[+0x38]` /
  `cond[+0x39]` against `byte[fam+0x1a0]` (state 0/1/2) through the same
  comparator. State is produced by `0x144dab010` (strict float32 ratio
  thresholds `> 0.6f -> 2`, `> 0.2f -> 1`, else 0, ratio capped at 1.0).
- Cooked data: rule `0006` carries `RequiredFamAlcoholPercent=50` and
  `RequiredUnlockedDrinks=[DA_Drink_0120]`; vectors
  `u02_gate_0006_eq` (cur 60/max 120 -> true), `u02_gate_0006_lt` (59/120 ->
  false), `u02_gate_0006_cooked_data_equality` (equality passes).

### U10 - bAlcoholFollowsBartender consumer, Halve snapshot, ordering

- **Consumer `0x144deb320`** `bool f(ctx, drink)`: guards `drink != null`,
  `byte[drink+0x60] != 0` (`bAlcoholFollowsBartender`), `drink[+0x20] == ctx`
  (Outer), `ctx[+0xb8]` and `[ctx+0xb8][+0x340]` non-null. Then
  `base = IsValid(ctx[+0x3e8]) ? int32[ctx+0x3f0] : int32[ctx[+0xb8][+0x340][+0x124]]`;
  `shift = max(min_signed(int32[drink+0xac], 16), 0)` (AppliedBlessingCount);
  `alcohol = clamp_i64((int64)(1 << shift) * (int64)base, -99, 99)`;
  writes `int32[drink+0x4c] = alcohol`; returns true. Callers (7):
  `0x144deb239`, `0x144df423e`, `0x144df7938`, `0x144df79d8`,
  `0x144df7a9c`, `0x144df7b4d`, `0x144df7bfe`.
- **Snapshot fields**: `ctx+0x3e8` = 8-byte `TWeakObjectPtr` key (ability
  object) and `ctx+0x3f0` = int32 value, written by `0x144df6d40` and cleared
  by `0x144dedad0`. `0x144df6d40` has exactly one direct caller (`0x144dd28dd`
  inside Halve activate).
- **Halve activate `0x144dd2790`** (vtable `0x1478c9528`, slot 148):
  `halved = trunc_i32(fam[+0x124] / 2)` (`cdq/sub/sar`, toward zero);
  `0x144dab010(fam, halved, keepPrev=1)`; snapshot = post-halve clamped
  `fam[+0x124]`; `0x144df6d40(ctx, key=this, value=snapshot)`. So the
  Astaquila base is sampled **at Halve activation (post-halve)**, persists
  while that ability object is valid, and ignores later live Fam changes.
- **Halve deactivate `0x144dd2910`** (slot 150) -> `0x144dedad0(ctx, key)`
  clears only when the weakptr is invalid or `Get()==key`.
- **Runtime-copy pre-step `0x144df2a60`**: copies template with `outer=ctx`,
  `copy[+0xa8]=ctx[+0x1d8]++`, `copy[+0xac]=template[+0xac]`; then while
  `count < min(GetDrinkBlessingCount(ctx,DrinkID) from 0x144df1060, 16)` it
  doubles `copy[+0x4c]` with per-step clamp `[-99,99]`. For follows-bartender
  drinks the later `0x144deb320` call overwrites `+0x4c` using the same
  blessing shift on the bartender/snapshot base instead of template Alcohol.
- Cooked data: drink `0120` has `bAlcoholFollowsBartender=true`,
  `bDrawOnlyByTransform=true`, `Alcohol=1`.

## Changes

All files are helper-owned and additive (base `agent-20/p15@edf747b`):

| File | Size | SHA-256 |
|---|---:|---|
| `tools/gameplay/p15_agent10_probe.py` | 84,173 B | `36e8f9e614fb299b1408c90f4c57331032f1238d14c2ab275e410d6f9b1a36bc` |
| `analysis/gameplay/p15_agent10_u02_u10_evidence.json` | 92,430 B | `93e26970724a694e8ce4f108128c28783b39bc2103da9741bb829b96285673fb` |
| `tests/gameplay/test_p15_agent10_u02_u10.py` | 37,051 B | `7fee2458a76851f7670c0ce2bc7b06da75f74447a78e09821f61ee8e7b7f107b` |
| `reports/helpers/p15-agent-10.md` | this report | - |

- `tools/gameplay/p15_agent10_probe.py`: stdlib-only (own PE32+ section
  mapper) probe. `--check` verifies 86 shipping-exe checks (22 raw function
  anchors, 36 reflection property/thunk record checks over 13 properties,
  4 vtable slot entries, 6 float constants, 8 class-name anchors, 7 comparator
  jump-table checks, exe sha/size/image-base). Also embeds the recovered
  C-semantics Python model and the 110-vector replay suite; `--emit` writes
  the evidence JSON with explicit LF bytes so on-disk hash matches the
  reported digest on Windows and Linux.
- `analysis/gameplay/p15_agent10_u02_u10_evidence.json`: schema
  `p15_agent10_u02_u10_evidence_v1` with units U02/U10 pseudocode and
  formulas, the 92-hit `+0x60` byte-reader scan in `0x144c00000..0x144e90000`
  (13 distinct functions, only `0x144deb320` has the DrinkDataAsset layout),
  110 replayable vectors, 86 verification rows, and explicit hypotheses /
  non-claims.
- `tests/gameplay/test_p15_agent10_u02_u10.py`: 51 tests covering compare-op
  dispatch, percent rounding/cross-multiply boundaries and 64-bit overflow
  cases, unlocked gate rules, state setter thresholds, snapshot
  set/clear/stale/reactivation, Halve activation, runtime-copy doubling,
  combined 0120 flow, evidence/vector consistency, and an optional live exe
  anchor test (runs when the original exe is present, skips cleanly without).

## Verification

Commands run from `C:\dgps4-a10\repo` (Python 3.12; original cache fetched
with `python bin\ps4-fetch.py ensure`):

```text
python tools\gameplay\p15_agent10_probe.py --check
EXE sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 checks=86/86 failed=0
RESULT=PASS

python tools\gameplay\p15_agent10_probe.py --self-test
SELF_TEST total=110 passed=110 failed=0 RESULT=PASS

python tools\gameplay\p15_agent10_probe.py --check-evidence
EVIDENCE_OK anchors=22 property_records=13 vtable_slots=4 vectors=110 exe_checks=86 RESULT=PASS

python tools\gameplay\p15_agent10_probe.py --emit --out <temp>
WROTE ... bytes=92430 sha256=93e26970724a694e8ce4f108128c28783b39bc2103da9741bb829b96285673fb vectors=110/110
(byte-identical to committed evidence: Get-FileHash matches 93e26970...)

python tests\gameplay\test_p15_agent10_u02_u10.py
Ran 51 tests in 0.189s  OK   (live exe anchor test executed, 0 skipped)

python -m unittest discover -s tests\gameplay -p "test_p15_agent10_u02_u10.py"
Ran 51 tests in 0.187s  OK

python -m py_compile tools\gameplay\p15_agent10_probe.py tests\gameplay\test_p15_agent10_u02_u10.py
exit 0
```

Vector breakdown (all 110 pass): `compare_op` 16, `fam_skill_gate` 16,
`fam_alcohol_percent_condition` 14, `fam_state_set` 11, `unlocked_gate` 10,
`follows_bartender_alcohol` 16, `duplicate_runtime_drink` 10,
`fam_alcohol_state_condition` 6, `snapshot_clear` 4, `halve_activate` 3,
`halve_snapshot_consumer` 2, `trunc_div2` 1, `combined_runtime_copy` 1.

Repository-wide gate run for context: `python tools\ci\validate_repo.py --quick`
=> `Summary: 28 passed, 1 failed, 10 skipped (39 checks, 285.0s) RESULT: FAIL`.
The single failure is pre-existing and unrelated to this slice:
`repo-hygiene-tests` (`tools/ci/test_audit_repo.py`) fails only
`test_cli_working_tree_clean` with `AssertionError: 225 != 140`
(`board/tasks.json` now has 225 tasks after wave-5 `p01`-`p84` were added,
while the stale test pins 140); `repo-hygiene-audit`, `bar-state-machine`
validator (870 checks/0 failures), `gen_bar_rules_data.py --check` and
`verify_bar_rules_recovered.py --check` (24 units 6/14/4, 442 vectors) all
pass. Failures / limits observed in this slice's own gate: none. No live game
breakpoint or Play-In-The-Middle trace was run.

## Handoff / Next steps

For owner agent-20 (suggested edits, not applied by this helper):

1. **Remove legacy U02/U10 RuleHooks** and wire the recovered formulas:
   - `src/gameplay/bar_rules.cpp:2310-2328` currently uses a reference check
     plus `RuleHooks::fam_alcohol_percent_condition` (`bar_rules.cpp:2072`,
     `bar_rules.h:745`). Replace with the exact `0x144dcda50` gate: unlocked
     gate first, `bypass` flag (from the `0x144de6360` membership result),
     `pct<=0` pass, `max<=0` false, signed 64-bit `cur*100 >= pct*max`. Keep
     `bar_rules.cpp:2311-2316` hard-mode ignore list separate: its mapping to
     native arg5 is **not proven** and must stay an explicit note until
     resolved.
   - EventScript condition: model `0x144d91310` as truncating
     `max(cur,0)*100/max` compared with `ECBS_CompareOp` (default `GE 50`);
     do not reuse the gate's cross-multiply for this condition.
   - `src/gameplay/bar_rules.cpp:111-113,2749-2752` currently resolves
     `bAlcoholFollowsBartender` from live `ctx.fam_intoxication` through
     `RuleHooks::resolve_base_abv` (`bar_rules.cpp:2090`, `bar_rules.h:792`).
     Replace with the `0x144deb320` semantics: snapshot
     `(weak key ctx+0x3e8, int32 ctx+0x3f0)` if valid else Bartender
     `DrinkerStatus[+0x340]->AlcoholCurrent(+0x124)`, multiplied by
     `1 << clamp(AppliedBlessingCount(+0xac),0,16)`, clamped `[-99,99]`,
     written to `drink+0x4c`. Add ctx snapshot fields plus the Halve
     activate/deactivate writers (`0x144dd2790` / `0x144dd2910` ->
     `0x144df6d40` / `0x144dedad0`) and the `0x144df2a60` runtime-copy
     doubling pre-step to the rule/context model.
2. Update p04 dossier/units (`docs/gameplay/bar_rules_recovered.md`,
   `tools/gameplay/bar_rules_units.json`, `analysis/gameplay/bar_rules_recovered.json`)
   from `blocked` to the recovered U02/U10 entries when merging this branch;
   quote the evidence JSON above as the citation source.
3. Remaining explicit blockers (documented in the evidence `hypotheses` /
   `non_claims` / `unresolved_or_out_of_scope`): (a) semantic label of the
   `ctx[+0x10]/[+0x18]` array queried by `0x144de6360` (the bypass flag);
   (b) where the base condition wrapper applies `bNegate` (not read inside
   `0x144d91310`); (c) direct pointer linkage of the `ctx+0xb8` property
   metadata block to the `UBCS_MainGameSubsystem` class record (offset match
   observed, high-confidence inference); (d) live runtime trace of rule 0006
   evaluation / snapshot under Halve (agent-2 live-verify or a11y Play-In-
   The-Middle run).
4. Reproduction requirements: original exe is needed only for `--check` /
   `--emit`; `--self-test`, `--check-evidence`, and all 51 tests run offline
   (the one exe test skips without the cache). Never commit the exe or raw
   extracted assets.
