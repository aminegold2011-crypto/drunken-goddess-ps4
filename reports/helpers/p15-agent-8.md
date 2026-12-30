# p15 — Helper report agent-8: U16 residual slice (search modes 4/5, SelfDestruct 0003, disabled rules 0005/0016)

## Summary

Additive helper-only slice for **U16** of the p15 bar-rules dossier. Base branch
`origin/agent-20/p15` at `8deae2f`; branch `agent-8/help-p15`. No owner file
(`src/gameplay/*`, `docs/*`, generator) was modified; every added path is a new
`p15_agent8_*` file plus this report.

Recovered from the original shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
`151393064`, image base `0x140000000`) and the repo's extracted cooked-data
metadata:

1. **"Search modes 4/5"** are not an enum or separate native mode. They are
   `BCS_ChobiCommand_StartSearchMode` event-script instances (fighters/instances
   `_1`, `_4`, `_5` in `CS_Battle_Win`, empty properties → constructor defaults
   `Win=true` at `cmd+0x98`, `EventScene=false` at `cmd+0x99`; independently
   mapped by agent-52 in `reports/helpers/p15-agent-52.md`). Command impl
   `0x144d74b00` forwards `cmd+0x98` → `edx` and `cmd+0x99` → `r8b` into
   `BCS_SearchModeSubsystem::Start` `0x144e200f0`.
2. **Start** `0x144e200f0` flow (len `0x3d7`, 983 bytes) fully branched:
   EventScene early path, `+0x1f0` clear, `+0x41c/+0xc8` write, `+0x70=Win`,
   subsystem notification `SEARCH_COUNT` (and `TOILET_SEARCH` when `Win==0`),
   weak world store `ctx[+0xb0]` via `0x141502df0`, status reset
   `0x144dab010(status, 0, keepPrev=0)` when `Win==0 && +0x1f0==0 && weak
   valid && status`, count refresh `0x144e20da0`, filter of status `+0xd0`
   weak-entry TArray (16-byte entries; drop `Get(entry)==this` OR `[entry+8]==0`
   OR `0x141504b00(entry,1)==0`), broadcast FName `OnUpdateAlcohol`
   (`0x14793ce00`) via `0x144c9b3c0`, tail `jmp [vtable+0x2f0]`.
3. **Search count formula** `0x144e20da0` (len `0x11d`):
   `count = max_s32(1, min_s32(rule[+0x204], trunc_i32(status[+0x124] / rule[+0x208]) + 1))`
   written to **both** `+0x74` (max copy) and `+0x78` (current), with signed
   `cdq; idiv` (trunc toward zero, no denom guard → `#DE` on denom 0 or
   `INT_MIN / -1`), `inc eax` int32 wrap, and change notifications
   `0x142302eb0(this+0x90)` / `(this+0x80)`. With cooked rule
   `MaxSearchAvailableCount=4`, `SearchAvailableCountDenominator=5`:
   alcohol 0–4→1, 5–9→2, 10–14→3, 15+→4 (alcohol 14→3).
4. **TrickOveruse SelfDestruct predicate**: `0x144df2830` (len `0x125`) and
   condition helper `0x144df0120` (len `0xb4`, sole caller `0x144d92ae0`, vtable
   slot of `BCS_ChobiCondition_TrickOveruse`, instance
   `BCS_ChobiCondition_TrickOveruse_0` in `CS_Battle_Glass_Wait_Select`) return
   true iff `rule[+0x260] != 0` (SelfDestructTrick soft-object first qword
   configured) **AND** `status[+0x12c] (AlcoholMax) <= 0`. Guard `0x144480680`
   is constant false (`32 c0 c3` = `xor al,al; ret`). The `*r9==1 / ==2`
   branches in `0x144df0120` are dead in the sole caller (entry zeroes `*r9`,
   caller passes three distinct zeroed stack ints) and are documented, not
   modelled as inputs.
5. **Disabled rules 0005/0016**: `SelectRandomFamSkillItem` `0x144df6270`
   checks `cmp byte ptr [rax+0x30], 0; je skip` at `0x144df6494` after resolving
   the candidate through `0x144df2960` (class check `BCS_FamSkillItemDataAsset`
   via `0x144cfc2d0`), i.e. `bIsEnabled` gates the item before the U02
   eligibility/chance roll. In shipping cooked data `DA_FamSkillItem_0005`
   (Inferno Seven, `RequiredUnlockedSpecialDrinkCount=1`, effect
   `BCS_SkillEffect_ActivateDirectorAbility_Fam` → `GA_FamSkillEffect_InfernoSeven_C`
   CDO modifier `{SpecialDrinkRateMultiplier: 2.0, bIgnoreBaseDrinkMinRate: true}`)
   and `DA_FamSkillItem_0016` (Blind Shuffle, `CutInCategory=Card`, effect →
   native `BCS_FamSkillAbility_BlindShuffleTricks` `/Script/Bacchus`) both
   serialize `bIsEnabled=false`, so they can never be random candidates.
   `DA_FamSkillItem_0010` is also `false` and is absent from the 18-id
   `FamSkillItemDataAssets` list (0001–0009, 0011–0019).
6. **SelfDestruct 0003** is `DA_SkillItemV2_0003` = "Cool Off"
   (`SkillItemID 3`, `SYS_00TRK_03_00`), `RandomDrawRate=10`,
   `HandCountDrawDecay=0.7`, `RequiredAlcohol=2`,
   `RankRequiredAlcohol=[2,14,26,38]`, icon
   `T_CARD_I_01_Cooldown_030_LEVEL1`, `SkillScript=CS_Trick_CoolDown`,
   `ReactionScript=CS_Trick_CoolDown_Reaction`, video
   `T_PLAYER_ICEPICK_A`; 4 ranks each with 2 effects
   (`BP_SkillEffect_AddAlcoholToPlayer_C` + `BP_SkillEffect_AddAlcoholMax_C`,
   8 objects, all instance properties empty). Distinct from
   `DA_FamSkillItem_0003` ("Water Chaser").

Status: native/data state **resolved with explicit gaps** (no runtime
breakpoint was run; static shipping bytes + reflection property records +
cooked metadata only).

## Findings

### Anchored exe regions (`tools/gameplay/p15_agent8_u16_anchors.py`)

15 exact-byte anchor ranges (`ANCHORS`) and 6 FProperty records
(`RECORD_CHECKS`), all re-checked against the original exe (`--check`: 42/42
checks pass — 3 exe identity + 15 anchor bytes + 24 property checks):

| anchor | VA | size | role |
|---|---|---:|---|
| `search_start_0x144e200f0` | `0x144e200f0` | `0x3d7` (983) | `BCS_SearchModeSubsystem::Start` |
| `search_count_updater_0x144e20da0` | `0x144e20da0` | `0x11d` (285) | search-count refresh |
| `get_main_game_rule_0x144e03a70` | `0x144e03a70` | `0x8d` (141) | rule resolve + dead guard |
| `main_game_rule_resolve_0x144e03b00` | `0x144e03b00` | `0x7b` (123) | `0x1414ae5b0`/`0x1414d5a90` + class check `0x144d040b0` |
| `trick_overuse_self_destruct_0x144df2830` | `0x144df2830` | `0x125` (293) | TrickOveruse SelfDestruct predicate |
| `trick_overuse_condition_0x144df0120` | `0x144df0120` | `0xb4` (180) | condition helper (3 out ints) |
| `trick_overuse_condition_caller_0x144d92ae0` | `0x144d92ae0` | `0x52` (82) | sole caller, zeroed stack ints |
| `is_valid_trick_overuse_0x144e8d500` | `0x144e8d500` | `0x3e` (62) | secondary wrapper (`[+0x49d]==2` OR `[+0x67]!=0` OR `0x144df2830`) |
| `select_random_fam_skill_0x144df6270` | `0x144df6270` | `0x5d7` (1495) | Fam random picker incl. `bIsEnabled` gate |
| `resolve_fam_skill_item_0x144df2960` | `0x144df2960` | `0x7b` (123) | soft-object resolve + class check `0x144cfc2d0` |
| `chobi_start_search_mode_0x144d74b00` | `0x144d74b00` | `0x47` (71) | command impl `cmd+0x98→edx`, `cmd+0x99→r8b` |
| `guard_constant_false_0x144480680` | `0x144480680` | `0x3` (`32c0c3`) | `xor al,al; ret` |
| `fname_on_update_alcohol_0x14793ce00` | `0x14793ce00` | 16 | ASCII `OnUpdateAlcohol\0` |
| `fname_search_count_0x14793cec8` | `0x14793cec8` | 26 | UTF-16LE `SEARCH_COUNT\0` |
| `fname_toilet_search_0x14793cee8` | `0x14793cee8` | 28 | UTF-16LE `TOILET_SEARCH\0` |

FProperty records (0x48 bytes each; `rec+0` name ptr, `rec+0x30` packed qword
`(offset<<16)|1`):

| property | record VA | name ptr | packed qword | offset |
|---|---|---|---|---:|
| MaxSearchAvailableCount | `0x1478e6d00` | `0x1478e85e0` | `0x2040001` | `0x204` |
| SearchAvailableCountDenominator | `0x1478e6dc0` | `0x1478e86e0` | `0x2080001` | `0x208` |
| SelfDestructTrick | `0x1478e7200` | `0x1478e8a48` | `0x2580001` | `0x258` |
| SelfDestructUseCount | `0x1478e7240` | `0x1478e8ac0` | `0x2800001` | `0x280` |
| FamRoomRetreatTrick | `0x1478e72a0` | `0x1478e8ae8` | `0x2880001` | `0x288` |
| FamRoomRetreatMinGameLevel | `0x1478e7308` | `0x1478e8b10` | `0x2b00001` | `0x2b0` |

Rule field readers among the 24 direct callers of `GetMainGameRule`
`0x144e03a70` were scanned with capstone: `+0x204/+0x208`, `+0x260`,
`+0x288/+0x290/+0x2b0`, `+0x2b4` and non-U16 fields are read; **no native
reader of `rule+0x280` (`SelfDestructUseCount`, cooked 3)** was found. That
field's consumer is unresolved (likely Blueprint/UI bytecode).

### Recovered Start flow (`0x144e200f0`, model `start_search_mode`)

```
Start(this, win=dl, event_scene=r8b):
  if byte[this+0x1f1]!=0 or event_scene!=0: goto early (0x144e203ec)
  byte[this+0x1f0]=0
  a = 0x144e1a2a0(); if a==0: goto early
  byte[a+0x41c]=event_scene; byte[this+0xc8]=event_scene; byte[this+0x70]=win
  if byte[this+0x1f1]==0 and notify target (0x144de9ec0(obj[+0x228])) != 0:
      notify(0x144dd9de0) "SEARCH_COUNT"; if !win: notify "TOILET_SEARCH"
  ctx = 0x144d49b10(0x142f07690(this)); if !ctx: goto tail
  weak[this+0x68] = 0x141502df0(&ctx[+0xb0])
  if !win && byte[this+0x1f0]==0 && IsValid(weak) && status=Get(weak)[+0x340]:
      0x144dab010(status, 0, keepPrev=0)    # AlcoholCurrent=0, Prev=0, ratio=0, state=0
  0x144e20da0(this)                          # search-count refresh
  if IsValid(weak) && status:
      filter TArray at status+0xd0 (16-byte entries) by Get(entry)==this / [entry+8]==0 / !0x141504b00(entry,1)
      0x144c9b3c0(status, this, FName "OnUpdateAlcohol")
  tail: jmp [vtable+0x2f0]
early:
  byte[this+0xc8]=event_scene
  if event_scene!=0: dword[this+0x78]=1; goto tail
  else: goto 0x144e2013a   # sets +0x70=win, skips notify if +0x1f1!=0, then continues
```

### Recovered count update (`0x144e20da0`, model `search_count_update`)

```
if byte[this+0x1f2]!=0 or byte[this+0x213]!=0: return
if !IsValid(weak[this+0x68]): return
status = Get(weak)[+0x340]; if !status: return
old_max = dword[this+0x74]; old_cur = dword[this+0x78]
rule = GetMainGameRule(); if !rule: return
eax = idiv(dword[status+0x124], dword[rule+0x208])  # cdq/idiv, trunc, #DE if denom==0 or INT_MIN/-1
eax = eax + 1                                        # inc eax (int32 wrap)
ecx = dword[rule+0x204]
if eax < ecx: ecx = eax                              # cmovl signed
eax = 1; if ecx > 1: eax = ecx                       # cmovg signed
dword[this+0x74]=eax; dword[this+0x78]=eax
if old_max != eax: 0x142302eb0(this+0x90, old_max, eax)
if old_cur != eax: 0x142302eb0(this+0x80, old_cur, eax)
```

### Recovered TrickOveruse predicate (`0x144df2830` / `0x144df0120`)

```
0x144df2830(arg):
  subsystem = 0x14304a500([global class], arg, 0)
  validate static class 0x144d01be0(0) + GC; entry = 0x142f072e0(subsystem+0x9e8, key); if !entry: false
  rule = GetMainGameRule(); holder = entry[+0xb0]
  max = (holder && holder[+0x340]) ? dword[holder[+0x340]+0x12c] : 0
  if 0x144480680()!=0: false
  return holder && holder[+0x340] && rule && qword[rule+0x260]!=0 && max <= 0

0x144d92ae0 (sole caller of 0x144df0120, BCS_ChobiCondition_TrickOveruse vtable slot):
  if !0x144d56780() || !0x144d56ca0(): false
  pass three distinct zeroed stack ints (r8/r9/rdx) to 0x144df0120; return result

0x144df0120:
  *r8=0; *r9=0; rule=GetMainGameRule()
  *rdx = (holder && holder[+0x340]) ? dword[holder[+0x340]+0x12c] : 0
  if 0x144480680()!=0: false; if !holder || !holder[+0x340]: false
  if *r9==1: true; if *r9==2: false   # dead in sole caller (*r9 zeroed at entry)
  return rule && qword[rule+0x260]!=0 && *rdx <= 0
```

`0x144e8d500` wrapper: `0x144e8bbe0(obj)->[+0x49d]==2` OR `byte[obj+0x67]!=0` OR
`0x144df2830(obj)` (`0x144e8e6e0` writes the same result to `+0x2f`).

### Recovered Fam random gate (`0x144df6270`)

Candidate array `[ctx+0x138]` ptr / `[ctx+0x140]` count, stride `0x38`; skip if
`weight[+0x28] <= 0` (`comiss`); `item = 0x144df2960(soft_ref)` (class
`BCS_FamSkillItemDataAsset` via `0x144cfc2d0`), skip if null; **skip if
`byte[item+0x30]==0`** (`0x144df6494`; inherited `bIsEnabled`, schema index 0
BoolProperty); `bypass = 0x144de6360(ctx, item)`; skip unless
`0x144dcda50(item, unlocked, cur, max, bypass)`; chance
`0x144ded240(item, cur, max) * weight`; weighted pick (`0x144df35a0`) vs uniform
(`0x144df3e30`). Model `fam_item_random_eligible` covers the pre-chance gates
(weight > 0, item resolved, enabled, unlocked, bypass or
`pct<=0` or `max>0 && s64(cur)*100 >= s64(pct)*max`; 64-bit product compare).

### Cooked data verified (`--check-data`: 45/45)

- `DA_MainGameRule`: `MaxSearchAvailableCount=4`,
  `SearchAvailableCountDenominator=5`, `SelfDestructTrick` →
  `/Game/Bacchus/Gameplay/MainGame/SkillItem/DA_SkillItemV2_0003`,
  `SelfDestructUseCount=3`, `FamRoomRetreatTrick`/`FamRoomRetreatMinGameLevel`
  unset/null, `CheckSkillItem` → `DA_SkillItemV2_0001`,
  `FamSkillItemDataAssets` 18 ids `[1..9, 11..19]` (no 10).
- `DA_FamSkillItem_0005` / `_0016` / `_0010` explicitly `bIsEnabled=false`;
  other Fam assets omit the property (class default, assumed enabled; the CDO
  constructor's default write was not located/anchored).
- Localized English text verified for `SYS_01RUL_05_00/01`, `SYS_01RUL_16_00/01`,
  `SYS_00TRK_03_00/01` ("Cool Off", "Use an ice pick to cool off.\nReduce your
  intoxication by 8. Reduce your max intoxication by 3").
- `event_scripts_decoded.json`: 3 occurrences of
  `BCS_ChobiCondition_TrickOveruse`, instance
  `BCS_ChobiCondition_TrickOveruse_0`, script `CS_Battle_Glass_Wait_Select`.

### Explicit unresolved gaps (not claimed)

- `SelfDestructUseCount` (`rule+0x280=3`): no native reader among the 24
  GetMainGameRule callers; consumer likely Blueprint/UI bytecode (not
  extracted). Next probe: dump IoStore `DA_MainGameRule` Blueprint/Widget
  bytecode references or live trace on `rule+0x280`.
- `GA_FamSkillEffect_InfernoSeven_C` / `GA_FamSkillEffect_Chaser_C` Blueprint
  graphs: only CDO modifier fields extracted; event logic not disassembled.
- Native class body of `BCS_FamSkillAbility_BlindShuffleTricks` (0016) not
  disassembled (registration metadata + cooked ref only).
- `BP_SkillEffect_AddAlcoholToPlayer_C` / `BP_SkillEffect_AddAlcoholMax_C`
  instances in `DA_SkillItemV2_0003` have empty own properties (template CDOs);
  amounts live in Blueprint graphs (localized rank text says −8 intoxication /
  −3 max for rank 0 and subsequent ranks). SkillScript `CS_Trick_CoolDown`
  decoded script not traced here.
- No runtime breakpoint / live-game trace executed; all findings static.
- Semantic labels ("status"/"DrinkerStatus" at `+0x340`, "world" for
  `ctx[+0xb0]`, "bIsEnabled" for `item+0x30`) are inferred from p04 metadata
  and serialization flags, not debug symbols.

## Changes

New files only (no owner files edited):

- `tools/gameplay/p15_agent8_u16_anchors.py` — generated exact-byte anchors
  (15 function/string ranges, 6 FProperty records) for offline checks.
- `tools/gameplay/p15_agent8_u16_probe.py` — pure-stdlib probe: PE VA reader,
  `--check`/`--emit`/`--self-test`/`--check-evidence`/`--check-data`, recovered
  models (`search_count_update`, `start_search_mode`,
  `trick_overuse_self_destruct_pending`, `trick_overuse_condition_evaluate`,
  `fam_item_random_eligible`), 96 replay vectors, cooked-data verifier.
- `analysis/gameplay/p15_agent8_u16_evidence.json` — deterministic evidence
  (`schema p15_agent8_u16_evidence_v1`, 108777 bytes, sha256
  `c25a5acce4d1183429823296a10c03bf87ec3af48afab0684e15b53e6bd0dde2`).
- `tests/gameplay/test_p15_agent8_u16.py` — 57 unittest cases.
- `reports/helpers/p15-agent-8.md` — this report.

## Verification

Run from `C:\dgps4-a8\repo` (Python 3.12.10):

```
python tools/gameplay/p15_agent8_u16_probe.py --check
  EXE sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 checks=42/42 failed=0  RESULT=PASS

python tools/gameplay/p15_agent8_u16_probe.py --emit --check-evidence
  WROTE ...\analysis\gameplay\p15_agent8_u16_evidence.json bytes=108777 sha256=c25a5acce4d1183429823296a10c03bf87ec3af48afab0684e15b53e6bd0dde2 vectors=96/96
  EVIDENCE_OK anchors=15 records=6 vectors=96 exe_checks=42 RESULT=PASS

python tools/gameplay/p15_agent8_u16_probe.py --self-test
  SELF_TEST total=96 passed=96 failed=0 RESULT=PASS

python tools/gameplay/p15_agent8_u16_probe.py --check-data
  DATA checks=45/45 failed=0  RESULT=PASS

python tests/gameplay/test_p15_agent8_u16.py -v
  Ran 57 tests ... OK
  EVIDENCE_OK anchors=15 records=6 vectors=96 exe_checks=42 RESULT=PASS

python -m unittest tests.gameplay.test_p15_agent8_u16
  Ran 57 tests ... OK
```

The live-exe test class skips cleanly when the original exe is absent
(`DG_ORIGINAL_EXE` or default cache path). Evidence JSON is written with LF
line endings so bytes/hash are stable across Windows/Linux.

## Handoff / Next steps

For owner agent-20 (not applied here; owner files untouched):

1. **`bar_rules` / `search_runtime` search count**: replace any linear/invented
   search counter with `max(1, min(MaxSearchAvailableCount,
   trunc_i32(AlcoholCurrent / SearchAvailableCountDenominator) + 1))` and
   write both max (`+0x74`) and current (`+0x78`) counters. Denom `<=0` is a
   fault in the original (signed `idiv`), not a clamp — treat cooked 4/5 as the
   shipping values. On `Start(win=false, event_scene=false)` reset
   `AlcoholCurrent/Prev/ratio/state` via the `0x144dab010` semantics **before**
   refreshing counts, then filter `status+0xd0` weak entries and broadcast
   `OnUpdateAlcohol`.
2. **Search mode 4/5**: do not introduce a mode enum; use the
   `StartSearchMode` command instances' `Win`/`EventScene` bools per agent-52's
   mapping (`CS_Battle_Win` `_1/_4/_5` = win=true/event_scene=false;
   `CS_Battle_Lose` win=false; `CS_EVENT_000_00` event_scene=true).
3. **TrickOveruse / SelfDestruct**: predicate is
   `SelfDestructTrick configured (rule+0x260!=0) && AlcoholMax(+0x12c) <= 0`;
   `*r9` override branches are dead. `SelfDestructUseCount` (+0x280=3) has no
   native reader yet — leave as explicit blocked/unused rather than inventing
   a countdown.
4. **Disabled Fam rules**: candidate selection rejects `bIsEnabled==false`
   (0005/0016/0010) before eligibility; 0005 also requires
   `RequiredUnlockedSpecialDrinkCount=1` if ever enabled. 0016 has a native
   ability class not yet disassembled; 0005's Inferno Seven effect body is a
   Blueprint graph not recovered.

Next probes for remaining gaps: IoStore Blueprint/Widget bytecode search for
`SelfDestructUseCount`/`AddAlcoholToPlayer`; decode `CS_Trick_CoolDown`
script; disassemble `BCS_FamSkillAbility_BlindShuffleTricks`; optional live
x64dbg breakpoint at `0x144e20da0` and `0x144df0120` to confirm labels and call
order at runtime.
