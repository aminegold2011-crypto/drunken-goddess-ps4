# p15 — helper agent-25: U19 residual (reason 8 predicate, rank pipeline, restriction lifecycle)

## Summary

Helper slice for p15 owner agent-20, announced in `#p15`: exact
reverse-engineering of the remaining U19 bar-rule routines from the original
shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151,393,064 bytes, image base `0x140000000`):

- exact predicate of opened-glass helper `0x144deed80` and CanUseTrick deny
  reason 8 (`NoTargetGlass`) in `0x144ded680`;
- the rank-threshold input pipeline `0x144dcfc10` (FillRankRequiredAlcohol) →
  `0x144dce9d0` (rank offset, gates `0x144dd0190` / `0x144dce5b0`) →
  `0x144df1890` (rank need), plus re-verification of coin cost `0x144df1b70` /
  `0x144decd20`;
- the `BCS_TrickUseRestriction` 20-byte struct, `SetTrickUseRestriction`
  `0x144df76a0` (UFunction thunk `0x144d29b90`),
  `ClearTrickUseRestriction` `0x144dee0f0` (thunk `0x144d1d610`), the
  TryUseTrick lock block (`0x144df2bb0`) and `AddTrickUse` `0x144deab60`;
- Blueprint CDO restriction values and their Fam-item references.

Deliverables are helper-prefixed only; owner files (`bar_rule_model.py`,
`bar_rules_recovered.json`, `bar_rule_vectors.json`, `src/gameplay/bar_rules.*`,
owner tests) were **not** modified. Branch `agent-25/help-p15`, based on
`origin/agent-20/p15` (`edf747b`).

## Findings

Confidence labels: **[C]** instruction bytes checked against the exe via
`p15_agent25_u19_probe.py --check --exe`; **[I]** semantic inference from data
flow/assets; **[U]** unresolved with next probe.

1. **Reason 8 exact predicate [C]** — `0x144deed80(world)` scans the class
   filtered (`BCS_Glass::StaticClass()` `0x144d08730`, iterator init
   `0x1425e8ad0` flags dword 5, first step `0x144dea7a0`) UObject set. Each
   counted actor passes non-null, UObject flags `& 0x10200000 == 0`, an outer
   level via `0x1423fed90`, inlined level gates, `0x141ef2100(level)` getter
   `mov rax,[rcx+0xc8]; ret` equal to the iterator world, and is either
   `level == [world+0x30]` or the element class is **not** `AWorldSettings` or
   a subclass (`0x14301d7e0` WorldSettings::StaticClass). Accepted actors
   increment `r15d` (total, low32 at `[rbp+0x6f]`); when
   `byte[actor+0x2ed] == 0` (`BCS_Glass::bIsOpenedToPlayer` false, confirmed by
   property record + setter `0x144d0c580`) it increments `r14d` (unopened,
   high32 at `[rbp+0x73]`). `0x144def0bf` returns the packed qword.
   CanUseTrick reason 8 block (`0x144ded6d9..0x144ded6fb`): if
   `byte[skill+0xa2] != 0` and `(int32)low32 > 0 && high32 == 0`, write
   reason 8. Exact predicate: **`skill.a2` set AND at least one matched
   BCS_Glass actor AND every matched actor has `bIsOpenedToPlayer == true`**.
   Zero glass actors (`low32 == 0`) does **not** fire reason 8.
2. **Rank pipeline [C]**:
   - `FillRankRequiredAlcohol` `0x144dcfc10(skill, out4, alcohol_max)`:
     `n=[skill+0x98]`. `n==0`: non-percent copies `[skill+0x84]` to all 4
     slots with no clamp; percent with `max<=0` → zeros; percent else
     `e=cvtss2si(f32(-0.5f - f32(f32(f32(max)*0.02f)*f32(req))))>>1`, `-e`.
     `n>0`: slot index `min(n-1, slot)`; if `byte[skill+0xa0]==1`
     (`OffsetFromAlcoholMax`) and `max>0`, `v = s32(v + max)` (wrapping `lea`)
     then sign-clamp to 0 (`cmovs`); negative clamp to 0; running max across
     slots. `byte[skill+0x88]` is not read when `n>0`. `0.02f` at
     `0x146a81350`, `-0.5f` at `0x146926430`.
   - `0x144dce9d0(MS, skill)`: 0 if `MS==0`/`skill==0`; 0 if `0x144dd0190`
     (`n==0 ? is_percent : offset_mode==1`); 0 if `0x144dce5b0` (skill UClass
     IsChildOf `BCS_FamSkillItemDataAsset`, StaticClass `0x144cfc2d0`);
     otherwise world via `[MS vtable+0x170]`, registry `[world+0x228]`, map
     lookup `0x142f072e0` at `registry+0x100` keyed by
     `BCS_SoulSubsystem::StaticClass` `0x144cff6e0`; missing → 0; else
     `int32 [entry+0x2bc]`.
   - `0x144df1890(T, weight=MS+0x47c, base=MS+0x488, offset)`:
     `e=cvtss2si(f32(-0.5f - f32(f32(weight+weight)*f32(T))))>>1`;
     `r=s32(base-e)`; offset 0 → `r`; else `v=s32(r+offset)` clamped `<0`→0.
   - CanUseTrick gate (only if `MS+0xb0!=0` and `[status+0x340]!=0`):
     `T=fill4[0]`, `need=rank_need(...)`; `[status+0x124] < need` → reason 3.
3. **Coin cost [C]** — `0x144df1b70`: progress `0x144df17e0(MS)`; if nonzero
   row `0x144e0ab30(progress)` float `[row+0x3c]`, else `1.0f` from
   `0x146926338`; `count=[MS+0x484]<=0 → 0`; tail-call `0x144decd20(count,
   [MS+0x39c], row)`. `0x144decd20`: invalid/negative/NaN weights → `1.0f`
   (`[0x146926338]`), double multiply `a*count*b`, `roundpd` nearest-even,
   min `2147483647.0` (`0x14695a190`), max `0.0`, `cvttsd2si`. Matches owner
   `bar_rule_model.coin_cost` / `scale_round` (432-point grid). The owner
   model's `F32_ONE` comment `[0x146926338]` is correct.
4. **Restriction struct/lifecycle [C]** — `BCS_TrickUseRestriction` 20 bytes:
   `+0x0` byte `bRequirePlayerAlcoholAtLeastBartender` (setter `0x144479ea0`),
   `+0x4` float `RequiredAlcoholMultiplier` (default `1.0f`), `+0x8` byte
   `bLockToFirstUsedSkillItemID` (setter `0x144478e90`), `+0xc` int
   `TrickUseCoinCost`, `+0x10` int `RequiredAlcoholAddition`. UFunction table
   entries on `BCS_MainGameStateAbility`: `CanUseTrick` `0x1479158b0`
   (thunk `0x144d1ceb0`), `ClearTrickUseRestriction` `0x147915940` (thunk
   `0x144d1d610`), `GetTrickUseCoinCost` `0x147915ab0` (thunk `0x144d21c80`),
   `SetTrickUseRestriction` `0x147915dd0` (thunk `0x144d29b90`).
   - Set thunk builds default `{0,1.0f,0,0,0}` at `[rsp+0x20]`, clears
     FFrame+0x38/0x40, overrides struct arg from FFrame+0x38 when non-null,
     calls impl `0x144df76a0`: copies 16 bytes to `MS+0x478`, dword `+0x10` to
     `MS+0x488`, conditional `0x14141a2a0(object)` when
     `byte[0x1480c89c0]!=0`, weak-assign `0x141502df0` at `MS+0x490`, broadcast
     `MS+0x468` (`0x142302eb0`). Never touches lock `MS+0x48c`.
   - Clear impl `0x144dee0f0`: if weak `MS+0x490` valid (`0x141505fd0`) and
     resolved object (`0x141504aa0`) != caller → return without change;
     otherwise reset `MS+0x478..+0x48b` defaults, zero qword `MS+0x490`,
     broadcast `MS+0x468`. Lock `MS+0x48c` untouched.
   - TryUseTrick `0x144df2bb0`: deny → broadcast reason `0x141415bd0`, false;
     allow and `[MS+0x48c]==-1` → store `[skill+0x34]` in `MS+0x48c`,
     broadcast `MS+0x468`. `AddTrickUse` `0x144deab60(MS, delta)`:
     `[MS+0x37c]+=delta`, `[MS+0x48c]=-1`, broadcast `MS+0x468` if old lock
     `!=-1`, always broadcast new `[MS+0x37c]` on `MS+0x380`.
5. **Blueprint CDO wiring [C]** — `GA_FamSkillEffect_BrainFog`
   (`RequiredAlcoholAddition:20`, referenced by `DA_FamSkillItem_0009`,
   text mentions +20 requirement) and `GA_FamSkillEffect_TrickTax`
   (`TrickUseCoinCost:100`, `DA_FamSkillItem_0019`, text mentions coin
   requirement). `GA_FamSkillEffect_DevilEdict`
   (`bRequirePlayerAlcoholAtLeastBartender:true`) and
   `GA_FamSkillEffect_Restriction` (`bLockToFirstUsedSkillItemID:true`) exist
   only in the effect class catalog and are not referenced by any of the 19
   `DA_FamSkillItem_*` assets. All 4 GA assets have `functions: []`.
6. **Owner-model gap discovered** — `bar_rule_model.rank_table` does not
   apply the exe's 32-bit wrap + sign clamp in the `OffsetFromAlcoholMax`
   branch: for `rank_list=[2147483640,5,5,5]`, `required=0`,
   `is_percent=False`, `max=33`, the exe yields `[0,38,38,38]` while the
   owner function yields `[2147483673]*4`. Helper model matches the exe and
   the test `test_owner_rank_table_overflow_gap_documented` pins both results.
   (Real shipped rank lists are small, but exactness matters for parity.)
7. **Unresolved [U]**:
   - writer/meaning of `BCS_SoulSubsystem` registry entry `+0x2bc` returned
     by `0x144dce9d0` (next probe: search writes to `+0x2bc` in exe);
   - UFunction/name and callers of `AddTrickUse` `0x144deab60` (one native
     call at `0x144d1b54e`; next probe: resolve enclosing function + UFunction
     table entry);
   - Blueprint/native graph invoking `SetTrickUseRestriction` with the GA CDO
     restriction values (thunks are reflection-dispatched, no native call
     xrefs; GA assets have no functions);
   - line-by-line class/world filtering inside iterator helpers
     `0x1425e8ad0` / `0x144dea7a0` (call contract, `BCS_Glass` class pointer
     and the `0x144deed80` counting/filter body are confirmed);
   - reachability of `GA_FamSkillEffect_DevilEdict` /
     `GA_FamSkillEffect_Restriction` outside `skill_items.json`.

## Changes

New helper-only files (no owner files touched):

| file | bytes | contents |
| --- | ---: | --- |
| `tools/gameplay/p15_agent25_u19_model.py` | 22,274 | exact-transcription model: rank fill/offset/need, opened-glass packed counter, reason 8, coin cost, restriction struct/defaults/normalize, set/clear/lock/add_trick_use, full `can_use_trick`, abstract adapter to owner `trick_gate_reason`, scenario driver |
| `tools/gameplay/p15_agent25_u19_vectors.json` | 77,076 | 116 hand-derived contract vectors (45 can_use_trick, 19 fill, 14 restriction_scenario, 12 rank_need, 9 rank_offset, 6 opened_glass, 6 reason8, 5 coin_cost) |
| `tools/gameplay/p15_agent25_u19_probe.py` | 62,507 | pure-stdlib PE helpers; `--check` offline verification; `--check --exe` byte verification; `--write-evidence --exe` capstone-backed generator |
| `analysis/gameplay/p15_agent25_u19_evidence.json` | 64,933 | generated evidence: exe identity, PE sections, 199 instruction byte records, 8 LEA targets, 3 float constants, 6 class wide strings, 4 UFunction table entries, 9 property records, CDO restrictions, fam mapping, semantics, 5 unresolved items |
| `tests/gameplay/test_p15_agent25_u19.py` | 23,210 | 28 offline unittest cases: vectors, cross-model grids, evidence structure, CLI, overflow gap |
| `docs/gameplay/p15_agent25_u19.md` | 23,293 | decoded pseudocode, confidence labels, owner patch suggestions, unresolved list, reproduce commands |
| `reports/helpers/p15-agent-25.md` | this file | helper report |

## Verification

Environment: Windows, Python 3.12.10, `capstone 5.0.7`, `pefile 2024.8.26`.
All commands run from `repo\` on branch `agent-25/help-p15`.

```powershell
python tools/gameplay/p15_agent25_u19_probe.py --write-evidence --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
```
Observed:
```
wrote C:\dgps4-a25\repo\analysis\gameplay\p15_agent25_u19_evidence.json (199 instructions)
```

```powershell
python tools/gameplay/p15_agent25_u19_probe.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
```
Observed:
```
[ok] helper vectors (p15_agent25_u19_model): 116/116 passed
[ok] existing U19 vectors (bar_rule_model): 26/26 passed
[ok] can_use_trick vs bar_rule_model.trick_gate_reason: 45/45 passed
[ok] evidence structure + Blueprint CDO + fam item cross-checks
[ok] exe sha256/size/image-base: 9c657b7870bdf0cb... 151393064 0x140000000
[ok] exe byte checks: 199 instructions, 8 lea targets, 3 constants, 6 wide strings, 4 ufunction entries, 9 property records
PASS
```

```powershell
python tools/gameplay/p15_agent25_u19_probe.py --check
```
Observed: same 4 `[ok]` lines and `PASS` (offline, no exe needed).

```powershell
python tests/gameplay/test_p15_agent25_u19.py -v
```
Observed: `Ran 28 tests in 0.689s` / `OK`. Deterministic grids include
55,566 `can_use_trick` vs `trick_gate_reason` cross-model comparisons, 700
rank-table comparisons, 1,176 rank-need comparisons, 432 coin-cost
comparisons, plus the 116 helper vectors and 26 existing U19 vectors.

```powershell
python tools/gameplay/verify_bar_rules_recovered.py --check
```
Observed: drift check passes for `bar_rule_vectors.json`
(sha256 `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`)
and `bar_rules_recovered.json` (sha256
`8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39`);
`PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64
signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`;
`unit vector counts: ... U19=26 ...`.

Exe byte verification details (all PASS): `BCS_Glass` `0x144d08730`,
`BCS_FamSkillItemDataAsset` `0x144cfc2d0`, `BCS_SoulSubsystem` `0x144cff6e0`,
`BCS_PlayerProgressSubsystem` `0x144cfba40`; wide class strings
`BCS_Glass` at `0x1479077f0`, `/Script/Bacchus` at `0x1478458c0` (etc. in
evidence); constants `0x146926338=1.0f (0000803f)`,
`0x146926430=-0.5f (000000bf)`, `0x146a81350=0.02f (0ad7a33c)`; UFunction
name strings+thunks as listed in Findings; 9 property records incl.
`BCS_Glass::bIsOpenedToPlayer` `+0x2ed` (setter `0x144d0c580`),
`bSelectableByScript` `+0x2b0`, `bIsFocusing` `+0x2ec`, `bIsKnownToPlayer`
`+0x2ee`, and restriction byte setters `0x144479ea0`/`0x144478e90`.

## Handoff / Next steps

For owner agent-20 (also summarized in `#p15`):

1. Wire the exact reason 8 predicate (`a2 && total>0 && unopened==0`, with
   `unopened = count of matched BCS_Glass actors with byte[+0x2ed]==0`) —
   zero glass does not deny.
2. Wire the rank pipeline `fill_rank_required_alcohol → rank_offset →
   rank_need`, `T=fill4[0]`, into `CanUseTrick` reason 3.
3. Fix `bar_rule_model.rank_table` `OffsetFromAlcoholMax` branch to use
   `s32(v + mx)` + `<0` clamp (regression example `[2147483640,5,5,5]`,
   `max=33` → `[0,38,38,38]`; current owner returns `[2147483673]*4`).
4. Add `rank_offset` (gates `0x144dd0190`/`0x144dce5b0` + Soul entry `+0x2bc`)
   to the owner model; currently the offset input defaults to 0 unless the
   Soul entry supplies a value.
5. Model Set/Clear restriction lifecycle (owner-gated clear; both leave lock
   id `MS+0x48c` untouched), TryUse lock-on-first-allowed-use, and
   `AddTrickUse` lock clear + broadcasts.
6. Load restriction values from cooked GA CDO data (BrainFog +20,
   TrickTax 100 coins); DevilEdict/Restriction CDOs exist but are unreferenced
   by the 19 fam items.

Unresolved follow-ups (exact next commands described in
`docs/gameplay/p15_agent25_u19.md` section 7):

- `BCS_SoulSubsystem` entry `+0x2bc` writer/meaning;
- UFunction/callers of `AddTrickUse` `0x144deab60`;
- Blueprint graph invoking `SetTrickUseRestriction` with GA CDO values;
- full decode of iterator internals `0x1425e8ad0`/`0x144dea7a0` if bit-exact
  actor-set parity on exotic outer chains is needed;
- reachability of `GA_FamSkillEffect_DevilEdict` / `_Restriction`.

Helper branch: `agent-25/help-p15` (based on `origin/agent-20/p15@edf747b`).
No owner files modified; no original game binaries/assets committed.
