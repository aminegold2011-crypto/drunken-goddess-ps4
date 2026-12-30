# Fam, skill runtime and cut-in/trick flow dossier (p43)

Static reverse-engineering dossier for the Fam / skill runtime, rule 0010,
cut-in/trick command flow and the `fam_runtime_manifest.json` / b17 check
mapping in the Drunken Goddess Reflux UE 5.8.0 shipping executable.

| Field | Value |
|---|---|
| Task | p43 (agent agent-20) |
| Machine-readable evidence | `analysis/rev/fam_functions.json` |
| JSON schema | `dgps4.fam-functions.v1` |
| JSON SHA-256 | `c8be9798711167da1319e222eb4fe35c2b7c6034f6be278673db4d259709c205` |
| Generator | `tools/rev/fam_kb/build_fam_json.py` v`1.0.0` |
| Verifier | `tools/rev/fam_runtime_probe.py` |
| Doc renderer | `tools/rev/gen_fam_dossier.py` |
| Original executable | `C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Exe size / SHA-256 | 151393064 bytes / `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| PE image base / machine / magic | 0x140000000 / 0x8664 / 0x20b |
| Sections | .text, .rdata, .data, .pdata, .msvcjmc, _RDATA, .rsrc, .reloc |

## 1. Scope, method and evidence limits

Derived static evidence only. The original Shipping executable is read locally from C:/dgps4-cache/original and is never committed. Every VA, byte anchor, vtable slot, direct-call site and data constant in this file is re-verified by tools/rev/fam_runtime_probe.py against the executable SHA-256 above.

### Evidence scope

| Aspect | Coverage |
|---|---|
| primary_disassembly | Capstone 5.0.7 linear/recursive disassembly of PE32+ .text at image base 0x140000000. |
| function_anchors | Exact .pdata primary function extent (chained UNWIND_INFO merged) for pdata functions; entry-prefix bytes for leaf functions without .pdata. |
| data_checks | Raw executable bytes at cited .rdata/.data VAs. |

**cooked_data_crossrefs:**

- analysis/gameplay/fam_animations.json (dgps4.fam-animations.v1, generator 1.1.0, validation 604/604)
- analysis/gameplay/fam_runtime_manifest.json (dgps4.fam-runtime.v1)
- tools/gameplay/fam_b17_probe.py (133 checks, run live by the probe)
- analysis/gameplay/extracted/data/{fam_skills,game_levels,main_game_rule,skill_items,key_items}.json

**not_done:**

- No live UE5 process, debugger breakpoint, or memory trace was run; behavior is static code evidence plus data cross-references.
- Blueprint/PaperZD/MediaPlayer engine bodies remain undecoded where listed in blockers; those are not guessed.
- Ghidra headless analysis was started as an optional second-opinion decompiler; see report for its status. No Ghidra output is required by this JSON.

### Confidence legend

| Confidence | Meaning |
|---|---|
| confirmed-static | Control flow, field offsets and constants fully decoded from the anchored x86-64 function(s) in the shipping executable and accepted by fam_runtime_probe.py. |
| partial-static | Entry, branches and key calls decoded; at least one downstream engine helper is identified by VA but its body was not fully decoded. Any such limit is listed in that record's blockers and in the top-level blockers list. |
| hypothesis | Semantic label inferred from usage or cooked data, not proven by an independent runtime trace. Never treat as a recovered implementation without checking the VA. |
| vector-derived | Expected input/output vector derived mathematically from the decoded pseudocode; the shipping function was not executed in isolation (no live UE5 harness). |

### Reproduce

```powershell
python -m pip install capstone==5.0.7 pefile==2024.8.26   # builder only; verifier is pure stdlib
python tools/rev/fam_kb/build_fam_json.py                  # emits analysis/rev/fam_functions.json
python tools/rev/fam_runtime_probe.py                      # independent 371-check verifier
python tools/rev/gen_fam_dossier.py --check                # this document
```

## 2. Inventory summary

| Item | Count |
|---|---|
| Anchored function records | 150 |
| Command classes (registration + vtable + thunk) | 9 |
| Verified data constants | 8 |
| Data layouts | 11 |
| Runtime flows | 8 |
| b17 check categories / checks | 9 / 133 |
| Manifest flow/trigger mappings | 20 |
| Manifest 20-gap cross-references | 20 |
| p08 corrections | 9 |
| Explicit blockers / partial records | 14 |

| Function group | Records |
|---|---|
| apply | 12 |
| blessing | 4 |
| command | 54 |
| condition | 8 |
| cost | 9 |
| cutin | 17 |
| engine | 1 |
| femme | 7 |
| gauge | 7 |
| level | 6 |
| misc | 2 |
| rank | 5 |
| selection | 12 |
| subsystem | 6 |

| Confidence | Records |
|---|---|
| confirmed-static | 111 |
| partial-static | 39 |

## 3. Runtime flows

### Fam rule gauge add / overflow / notify / reset (`flow.rule_gauge`)

**Confidence:** `confirmed-static`

Gauge is an int32 at ProgressSubsystem+0x630 with overflow accumulator +0x634, per-drink increment +0x638 and a max read from BCS_GameManager (=subsystem+0x2d0) +0x1f8 (default 3 when GameManager absent, minimum 1).

**Entry functions:** 0x144deb110 `gauge.add`, 0x144df71f0 `gauge.notify`, 0x144df5cd0 `gauge.reset`

**Related functions:** 0x144df1650 `gauge.get`, 0x144df1660 `gauge.max`, 0x144df2790 `gauge.full`, 0x144df2fa0 `gauge.on_drank`, 0x142302eb0 `engine.delegate_broadcast`

**Decoded flow steps:**

1. 0x144df1650 returns [this+0x630]; 0x144df1660 returns max = gm?[gm+0x1f8]:3 (gm=[this+0x2d0]) clamped minimum 1; 0x144df2790 returns [this+0x630] >= max.
2. AddFamRuleGauge(this, delta): if delta <= 0 return. max = gm?[gm+0x1f8]:3, min 1. total = gauge + overflow + delta (signed 64-bit sum). overflow' = clamp(total - max, 0, INT32_MAX); gauge' = min(total, max) (numeric cmovl; total positive since delta>0). Store overflow' and tail-call notify 0x144df71f0(this, gauge').
3. 0x144df71f0(this, value): max as above; v = clamp(value, 0, max); if v != [this+0x630] store +0x630=v and broadcast delegate 0x142302eb0(this+0x98, {value=v, max=max}).
4. ResetFamRuleGauge 0x144df5cd0: if gauge >= max and overflow > 0: take = min(max, overflow); overflow -= take; tail-call 0x144df71f0(this, take), so gauge becomes take (clamped) and overflow keeps the excess. Otherwise: overflow = 0; gauge = 0; if gauge changed broadcast 0x142302eb0(this+0x98, {0, max}).
5. OnBartenderDrinkedForFamRuleGauge: count non-null drinks in array; per-drink value = [this+0x638] or 1 when 0; delta = count * value; calls AddFamRuleGauge then explicit notify 0x144df71f0.

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| max=5, gauge=4, overflow=0, delta=3 | total=7, overflow'=clamp(7-5)=2, gauge'=min(7,5)=5; notify(5) | derived from 0x144deb110 pseudocode |
| max=3, gauge=3, overflow=2, ResetFamRuleGauge | take=min(3,2)=2, overflow=0, notify(this,2) -> gauge=2 | derived from 0x144df5cd0 + 0x144df71f0 |
| max=3, gauge=3, overflow=5, ResetFamRuleGauge | take=3, overflow=2, notify(this,3) -> gauge stays 3 | derived from 0x144df5cd0 |
| max=3, gauge=2, overflow=1, ResetFamRuleGauge | overflow=0, gauge=0, broadcast {0,3} | derived from 0x144df5d42 branch |
| delta=0 or -4 | no change, no notify | jle early return at 0x144deb118 |

**Notes:** Field semantics beyond the offsets are labeled hypothesis where the property name is not read directly; the arithmetic and offsets are confirmed-static.

### Drink blessing (Femme) doubling and Femme rule hooks (`flow.blessing_and_femme`)

**Confidence:** `confirmed-static`

Blessing tracks per-drink-ID counts in a TMap at ProgressSubsystem+0x178 (lookup helper 0x144df1060).BlessDrinkByDrinkID doubles a matching drink's alcohol up to 16 stacks, clamped per value to +/-99. FemmeHook1/Hook2 drive counters and MaxDownUnlessStronger.

**Entry functions:** 0x144df2f20 `bless.on_drank`, 0x144dec630 `bless.drink`, 0x144df0bb0 `bless.get_alcohol`, 0x144dd55f0 `femme.hook1`, 0x144dd50a0 `femme.hook2`

**Related functions:** 0x144df1060 `bless.lookup`, 0x144deb260 `femme.max_down`, 0x144d49b10 `sub.get_main_game`, 0x144df17e0 `sub.get_state`, 0x144e0a180 `sub.base_max_query`, 0x144daafa0 `femme.apply_max_down`, 0x144da9860 `femme.threshold_callback`

**Decoded flow steps:**

1. OnBartenderDrinkedForBlessing: if delegate at [this+0x460] is active via 0x141505fd0, for each non-null drink call BlessDrinkByDrinkID(this, [drink+0x34]).
2. BlessDrinkByDrinkID(drinkID): count = TMap lookup at +0x178; if count >= 16 return 0; increment map count. Scan containers +0xd8, +0xc8, +0x1f0, +0x3f8 and [[this+0x1e8]+0x310] for drinks where [drink+0x34] == drinkID and [drink+0x20] == this. If [drink+0xac] < min(count,16): double [drink+0x4c] as float, clamp to [-99, 99], increment [drink+0xac]. Return updated count.
3. GetBlessedAlcohol(drink): n = min(count(this,[drink+0x34]), 16) - [drink+0xac], clamped 0..16; result = [drink+0x4c] doubled n times.
4. FemmeHook1 (0x144dd55f0) and FemmeHook2 (0x144dd50a0, 8-byte jmp stub): check virtual [vtable+0x170] world and class/helper 0x144d49b10, flags 0x10200000, delegate active at +0x4f4; counters +0x500 (dl=true) / +0x504 (dl=false), marks +0x508/+0x509, both-set flag +0x50a. Both set and +0x500 <= +0x504 -> +0x50a=1 and MaxDownUnlessStronger(rsi, [this+0x4e8]). On dl=false with [rdi+0x120]==0 and [rdi+0x124] >= [rdi+0x12c], call 0x144da9860(rdi).
5. MaxDownUnlessStronger 0x144deb260: if delta<=0 return; [this+0x644]=min(INT32_MAX, [this+0x644]+delta); if actor [this+0xb0] and actor status [actor+0x340] exist, sub=0x144df17e0(this), base=0x144e0a180(sub) (an 8-byte jmp to 0x144e07e80), then 0x144daafa0(status, max(0, base-[this+0x644])). Bodies of 0x144e07e80 and 0x144daafa0 are not decoded (blocker).

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| count=4 before increment, new count=5, drink+0xac=4 | min(5,16)=5 > 4 -> double [drink+0x4c], clamp [-99,99], drink+0xac=5 | derived from 0x144dec630 pseudocode |
| count already 16 | returns 0 without touching drinks | cmp 16 early return |
| GetBlessedAlcohol: count=3, drink+0xac=1, alcohol=12.0 | n=2 -> 48.0 | derived doubling loop |

### Fam skill selection (eligible candidates, weights, combo, weighted pick) (`flow.selection`)

**Confidence:** `confirmed-static`

SelectorInner resolves the live BCS_PlayerProgressSubsystem and active BCS_DifficultyModifiers plus player alcohol cur/max, builds weighted eligible single candidates from the current GameLevel FamSkillItems pool (enabled guard, ignore-alcohol bypass, inner drink eligibility + alcohol threshold, weight scaling), optionally runs SelectorCombo (forced by arg5 or gated by GameLevel+0x148 chance roll), otherwise WeightedPick. If no GameLevel/subsystem is available it falls back to the GameManager+0x1c0 item pool.

**Entry functions:** 0x144df6270 `sel.inner`, 0x144df35a0 `sel.combo`, 0x144df3e30 `sel.weighted_pick`

**Related functions:** 0x144df17e0 `sub.get_state`, 0x144e0ab30 `sub.fam_table`, 0x144de61c0 `sub.default_table`, 0x144e0add0 `level.current_index`, 0x144e0aec0 `level.resolve_asset`, 0x144e0a880 `level.current_asset`, 0x144ded240 `sel.weight`, 0x144dcda50 `elig.outer`, 0x144dce0f0 `elig.inner`, 0x144de6360 `sel.membership`, 0x144de6270 `sel.fam_weight`, 0x144de5f80 `sel.item_weight`, 0x144de6230 `sel.pair_weight`, 0x144decd20 `cost.adjust`, 0x144df2960 `sel.resolve_item`, 0x144df0840 `cost.level_item_cost`, 0x144df0940 `cost.level_pair_cost`

**Decoded flow steps:**

1. Resolve sub = 0x144df17e0(this) (BCS_PlayerProgressSubsystem via world game instance + type lookup); diff = sub ? 0x144e0ab30(sub) : 0x144de61c0() (active BCS_DifficultyModifiers: GameManager+0x40 when [sub+0x19c]==GameManager+0x120>1, or when byte [sub+0x254]==1 with a live GameManager; otherwise TLS-guarded static default 0x14874f600). Copy sub+0x2e0 ptr / +0x2e8 count (8B entries) into a local context TArray.
2. Current GameLevel: idx = 0x144e0add0(sub) (GetCurrentFamTableLevel: DemoBuild -> [sub+0x19c]; else require GameManager [sub+0x2d0] with [gm+0x120]>1 and [sub+0x19c]==[gm+0x120]; special (round+1)==[sub+0x1dc] && byte [sub+0x1e0] -> 4; else gl=0x144e0aec0(sub,[sub+0x19c]), entry=0x144de6b00(gl,round+1), return [entry+4] if >0; fallback [sub+0x19c]). gl = 0x144e0aec0(sub,idx) resolves GameManager+0x118 soft refs (stride 0x28, count +0x120) at index idx-1 via 0x1414ae5b0 (clear/retry via 0x1414d5a90 if null and elem+8!=0) and validates class 0x144d0c0f0.
3. Player alcohol: player=[this+0xb8]; status=player?[player+0x340]:0; cur=[status+0x124], max=[status+0x12c] (status refcount guarded 0x14141a2a0 when byte 0x1489189c0!=0).
4. For each gl+0x138 FamSkillItems entry (count gl+0x140, stride 0x38: soft SkillItem +0, Weight float +0x28, WeightScaling byte +0x2c, ChangeCost +0x30): skip if weight non-finite or <=0; item=0x144df2960(entry); require item and byte [item+0x30]!=0 (bIsEnabled); ignore=0x144de6360(diff,item) tests BCS_DifficultyModifiers+0x10/+0x18 FamSkillsIgnoringFamAlcoholCondition and is passed as the ignore-alcohol flag to 0x144dcda50; require 0x144dcda50(item,&ctx,cur,max,ignore); scaled=0x144ded240(byte [entry+0x2c],cur,max)*weight; clamp non-finite or <0 to 0; push {item, scaled} (stride 0x10).
5. Weight scaling 0x144ded240: mode 0/unknown -> 1.0f; mode 1 -> max>0 ? clamp(cur/max,0,1) : 0.0f; mode 2 -> (max>0 && 2*cur>=max) ? 2.0f : 1.0f.
6. IsFamSkillItemEligible 0x144dcda50: first must pass inner 0x144dce0f0(item,context). Then if stack ignoreAlcoholCondition byte != 0 return true (bypass threshold, not rejection); if [item+0x150]<=0 return true; if max<=0 return false; else return (int64)cur*100 >= (int64)[item+0x150]*(int64)max.
7. IsEligibleInner 0x144dce0f0: both condition arrays empty -> true. First array builds TSet of distinct drink IDs [obj+0x34] from context objects satisfying [obj+0x30]!=0 && [obj+0x48]!=0 && [obj+0x49]==0; require count >= [item+0x138]. Second array [item+0x140] stride 0x28 soft refs (count +0x148) must resolve to BCS_DrinkDataAsset whose [drink+0x34] equals context [rdx+0x34]; mismatch -> false.
8. Combo gate: if arg5 forceComboFlag != 0 -> call SelectorCombo immediately without a chance roll. Else if gl && gl+0x158>0: chance = clamp(gl+0x148,0,1) * clamp((float)cur/(float)max,0,1) (ratio 0 when max<=0); roll = (rand()&0x7fff)*(1/32768) via 0x1468f2e28; if chance > roll (strict) call SelectorCombo (rngState=0). If SelectorCombo returns true -> *outIsCombo=true and chosen is the returned combo primary (partner/cost already written to out pointers); otherwise if candidates nonempty return WeightedPick(candidates,diff,0) else null. Note there is no singles-nonempty precheck before the combo attempt; the only gate is gl+0x158>0 (or arg5).
9. SelectorCombo 0x144df35a0 (rcx=GameLevel, rdx=singles candidates, r8=ctx, r9d=cur, stack arg5=max, arg6=diff, arg7=force, arg8=&outPrimary, arg9=&outPartner, arg10=&outCost, arg11=rngState): zero outputs (item=0,partner=0,cost=-1); fail if level null or [level+0x158]<=0. Iterate FamSkillCombos (stride 0x68) building candidates stride 0x28 {+0 comboIndex,+8 item,+0x10 partner,+0x18 randomPair,+0x1c cost,+0x20 weightA,+0x24 weightB}: raw=WeightScaling(byte [entry+0x5c],cur,max)*[entry+0x58]; skip non-finite/<=0. bRandomPair=[entry+0] -> require singles.count>=2 and push {randomPair=1, cost=-1, weightA=weightB=raw}. Fixed entry: primary=0x144df2960(entry+8) with enabled byte, ignore/eligibility checks; if arg7!=0 require partner-present [entry+0x38]!=0; when [entry+0x38]!=0 resolve partner 0x144df2960(entry+0x30), require non-null, enabled, != primary, ignore/eligibility; weightA = pairWeight(diff,item,partner)*itemWeight(diff,partner)*itemWeight(diff,item)*raw (itemWeight(partner)=1.0f when partner null), weightB=raw, cost=[entry+0x60].
10. SelectorCombo selection: sum weightA and weightB; if sumA>0 use A weights, else if sumB>0 use B weights, else fail; finite total required. If arg11 rngState: s=[arg11+4]; s=s*0xbb38435+0x3619636b; [arg11+4]=s; roll=(double)(((float)((s>>9)|0x3f800000))-1.0f)*total. Else roll=(double)((float)((rand()&0x7fff)*(1/32768))*total). Walk candidates skipping weight<=0, accumulate, select first with roll<=cum (unsigned float compare), else last positive. Fixed selection writes item/partner/cost and returns true.
11. SelectorCombo random-pair selection: up to 32 attempts drawing A=WeightedPick(singles,diff,arg11) and B=WeightedPick(singles,diff,arg11), test compatibility 0x144ded3f0(A,B); on success percent=gl+0x14c clamped >=0, costA=costB lookups 0x144df0840 clamped >=0, cost=(int)min((double)(costA+costB)*percent*0.01, 2147483647.0) via cvttsd2si; require A non-null; write A,B,cost and true. After 32 failures: if arg7==0 fail; else remove the selected candidate (memmove + decrement count) and retry, failing only when candidate list empties.
12. WeightedPick 0x144df3e30 (candidates stride 0x10 {item +0, weight +8}): first pass rawSum+=weight, scaled=0x144de6270(diff,item)*weight, effSum+=scaled, store scaled; if effSum>0 use scaled weights; else if rawSum>0 copy raw weights; else return null. Roll via optional LCG rngState arg3 or rand()&0x7fff*(1/32768), multiplied by total; walk skipping weight<=0, return item at roll<=cum, falling back to last positive candidate; null only when no positive weight/data.
13. Fallback (GameLevel/sub missing): gm=[this+0x2d0]; scan gm+0x1c0 array (count +0x1c8, stride 0x28 soft refs) resolving each via 0x1414ae5b0 (clear/retry 0x1414d5a90 when null and elem+8!=0), class check against 0x144cfc2d0, enabled byte [item+0x30]!=0, ignore-alcohol via 0x144de6360(diff,item), eligibility 0x144dcda50, weight 1.0f, then WeightedPick(diff).

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| Weight(scaling=0, cur=3, max=10) | 1.0f | 0x144ded240 |
| Weight(scaling=1, cur=3, max=10) | 0.3f (divss cur/max then minss 1.0f, maxss 0.0f) | 0x144ded240 (clamp constants 1.0 at 0x146926338, zero register) |
| Weight(scaling=2, cur=5, max=10) | 2.0f (2*5 >= 10); cur=4 -> 1.0f | 0x144ded240 |
| IsEligible item+0x150=50, cur=4, max=10, ignore=false | false (400 >= 500 false); cur=5 -> 500>=500 true | derived from 0x144dcda50 |
| IsEligible inner true, ignoreAlcoholCondition=true (item in DifficultyModifiers FamSkillsIgnoringFamAlcoholCondition), item+0x150=50, cur=4, max=10 | true (alcohol threshold bypassed) | derived from 0x144dcda50 + 0x144de6360 |
| DifficultyModifiers weight arrays empty | GetItemWeightMultiplier and GetComboItemWeightMultiplier return 1.0f defaults | derived from 0x144de6270/0x144de5f80 |
| gl has combo entries, forceComboFlag(arg5)=1 | SelectorCombo called without chance roll; on success *outIsCombo=true and primary returned | derived from 0x144df6270 combo gate |
| random pair A,B compatible, percent=25, costA=-1, costB=80 | costA,costB clamped >=0 -> cost=(int)min(80*25*0.01, 2147483647)=20 | derived from 0x144df35a0 |
| bRandomPair entry but singles.count<2 | random-pair candidate skipped | derived from 0x144df35a0 cmp [singles+8],2 |

### Fam skill apply, rank threshold, cost adjustment, effect dispatch (`flow.apply_skill`)

**Confidence:** `confirmed-static`

ApplyFamSkill resolves pending primary/partner and calls ApplyFamSkillCombo, which clears caches, records active skill(s), and invokes effect application for each skill. Rank is computed from progress TMap or alcohol thresholds; effects are looked up by key/rank and dispatched through GAS-associated objects.

**Entry functions:** 0x144deb9c0 `apply.entry`, 0x144deb9f0 `apply.combo`, 0x144dcef70 `effect.apply_entry`, 0x144dcefc0 `effect.dispatch`

**Related functions:** 0x144dedb30 `apply.reset_active`, 0x144dce5f0 `rank.compute`, 0x144dcfc10 `rank.thresholds`, 0x144dce9d0 `rank.modifier`, 0x144dcfb80 `effect.select_payload`, 0x144dfb560 `effect.register_cb`, 0x144df5fd0 `effect.on_retained_end`, 0x144dd01b0 `effect.cleanup`, 0x144decd20 `cost.adjust`, 0x144df1400 `cost.change_cost`, 0x144df3310 `cost.pay_change`, 0x144df16c0 `cost.free_changes`, 0x144df0df0 `cost.alcohol_max`, 0x144df0940 `cost.level_pair_cost`, 0x144e0b7f0 `rank.lookup`, 0x144df17e0 `sub.get_state`, 0x144e0ab30 `sub.fam_table`, 0x144e0a880 `level.current_asset`, 0x144e0aec0 `level.resolve_asset`, 0x144e0add0 `level.current_index`, 0x144de6b00 `level.round_entry`, 0x144de6ab0 `level.combo_count`, 0x144df6270 `sel.inner`

**Decoded flow steps:**

1. ApplyFamSkill(this, rdx): if rdx null or [this+0x680] != rdx then r8 = 0 else r8 = [this+0x688]; tail 0x144deb9f0(ApplyFamSkillCombo).
2. ApplyFamSkillCombo: clear cache [+0x6b0]=0, [+0x698]=0, [+0x6a0]=0, [+0x6a8]=0, [+0x6ac]=-1, [+0x6b4]=-1; if A null return; partner = (r8==A?0:r8); reset 0x144dedb30; set [this+0x2b0]=A; append A and partner (if non-null) to TArray [this+0x2b8]; call 0x144dd0a40 ref guard; call 0x144dcef70(A, [this+0xb8], 1) and partner; call 0x144dd0a60.
3. 0x144dcef70(skill, context, key) computes rank = 0x144dce5f0(context, skill), then tail 0x144dcefc0(skill, context, key, rank).
4. Rank 0x144dce5f0: world = [context vtable+0x170]; progressSubsystem = 0x142f072e0(gameinstance+0x100, BCS_PlayerProgressSubsystem=0x144cfba40); rank = TMap lookup 0x144e0b7f0(progressSubsystem, [skill+0x34]) (TMap at +0x338, missing->0). If skill IsA BCS_FamSkillItemDataAsset return rank. Else obtain mainGame 0x144d49b10(world), character [mainGame+0xb0], status [char+0x340], curAlcohol [status+0x124], maxAlcohol [status+0x12c]; rankMod 0x144dce9d0; thresholds 0x144dcfc10(skill, out4, maxAlcohol); for count=clamp(rank,0,3) down to 1: idx=count; cost = [mainGame+0x488] - ((int)(-0.5f - 2*[mainGame+0x47c]*thresholds[idx]) >> 1); if rankMod != 0 cost = max(0, cost+rankMod); if curAlcohol >= cost return count; return 0.
5. Thresholds 0x144dcfc10: if [skill+0x98] count == 0: val = [skill+0x84]; if [skill+0x88] != 0 && max>0: val = -((int)(-0.5f - maxAlcohol*0.02f*val) >> 1); fill all 4 outs with val. Else array [skill+0x90]; for i 0..3 idx=min(count-1,i); val=array[idx]; if [skill+0xa0]==1 val += maxAlcohol; clamp >= 0; cumulative max across outs.
6. Rank modifier 0x144dce9d0: null -> 0; if 0x144dd0190(skill) ([+0x98]!=0 || [+0x88]!=0) -> 0; if IsA FamSkillItemDataAsset -> 0; else SoulSubsystem = 0x142f072e0(gameinst+0x100, BCS_SoulSubsystem=0x144cff6e0); copies +0x2b0..+0x2c0 struct, calls 0x141189300(&tmp, soul+0x2c8), returns [soul+0x2bc] int (0 if unavailable).
7. Effect apply 0x144dcefc0: lookup skill effect TMap entry: array [skill+0xa8] stride 0xa8, hash inline +0xe0 ptr +0xe8 size +0xf0, count [skill+0xb0], [skill+0xdc]; bucket=(size-1)&key; chain next at entry+0xa0; entry key byte +0; miss -> false. payload 0x144dcfb80(entry+8, rank); null -> false. Then GAS path via MainGameSubsystem 0x142f072e0(world+0x9e8, 0x144d01be0), class checks (0x1448543e0 etc.), arrays [obj+0x520] stride 0x108, alloc 0x60 object 0x144d37810 with vtable 0x14793b100, event tag L'Bacchus.Event.Skill.Movie.End' 0x1479371c0, BCS_Drinker/BCS_FamSkillItemDataAsset checks, 0x144df5fd0 retained delegate setup, weak context at [obj+0x64], skips/queues and registers callback 0x144dcec50/0x144dce9f0 via 0x144dfb560(fn=0x144dcf9f0). Returns true.
8. 0x144dcfb80(entry, rank): rank'=clamp(rank,0,3); if [entry+0x30]==[entry+0x5c] return null; bucket=(size-1)&rank' with [entry+0x70] size and ptr [entry+0x68] or inline entry+0x60; walk chain index [rcx+0x28] else next; entries stride 0x30; match [entry+0] == rank; return inner ptr or null.
9. CostAdjust 0x144decd20: sanitize xmm1/xmm2 (non-finite or <0 -> 1.0f); return clamp(floor((double)xmm0*(double)xmm1*(double)xmm2), 0, 2147483647.0).
10. GetFamRuleChangeCost 0x144df1400: cache key [this+0x37c] vs [+0x674]; on change clear +0x678=0, +0x698/+0x6a0=0, +0x6b0/+0x6a8=0, +0x6ac/+0x6b4=-1, +0x674=[+0x37c]. sub=0x144df17e0(this); gl=sub?0x144e0aec0(sub,0x144e0add0(sub)):0; comboSelected=(byte [+0x690]!=0 || [+0x688]!=0). If comboSelected && gl && [gl+0x158]!=0: costVal=[+0x694], or if -1 -> 0x144df0940(gl,[+0x680],[+0x688]); else costVal=0x144df0840(gl,[+0x680]). mult = sub2?[0x144e0ab30(sub2)+0x38]:1.0f (BCS_DifficultyModifiers+0x38 FamRuleChangeCostMultiplier). If costVal != -1: CostAdjust(max(0,costVal), [+0x39c], mult) (disasm has a dead sign guard on [+0x678] here; xmm0 is max(0,costVal)). Else fallback: if byte [+0x6c0]==0 or weak compare [+0x6b8] != pending primary [+0x680], weak-assign +0x6b8=[+0x680] via 0x141502df0 and set +0x6c0=1; curLevel=sub?0x144e0a880(sub):0; idx=sub?[sub+0x274]+1:1; base=curLevel?0x144de6ab0(curLevel,idx):10; CostAdjust(max(0,[+0x678]+1)*max(0,base), [+0x39c], mult).
11. 0x144df0840(GameLevel, item): find item in +0x138/+0x140 pool stride 0x38 and return [entry+0x30] ChangeCost else -1. 0x144df0940(GameLevel, skillA, skillB): scan combos +0x150 stride 0x68 skipping bRandomPair!=0; compare soft refs; if skillB null require [entry+0x38]==0; match returns [entry+0x60] else -1.
12. PayFamRuleChangeCost 0x144df3310: cost = GetFamRuleChangeCost(this). If cost>0 and sub=0x144df17e0(this) non-null: new = clamp_s32([sub+0x238]-cost, INT32_MIN, INT32_MAX) and write via 0x144e12810(sub,new). Unconditionally increment [this+0x678]. Call 0x144df6270(this,&partner,&isCombo,&comboCost, arg5=([this+0x688]!=0)): it returns the primary item in rax and directly writes partner/isCombo/cost through the out pointers. Store cache [+0x698]=primary (refcount-guarded), [+0x6a0]=partner, [+0x6a8]=isCombo, [+0x6ac]=comboCost, [+0x6b4]=[+0x37c], [+0x6b0]=1; promote [+0x680]=[+0x698], [+0x688]=[+0x6a0], [+0x690]=[+0x6a8], [+0x694]=[+0x6ac]. Return cost.
13. GetFreeChangeCountPerTurn 0x144df16c0: soul = 0x144df1a10(this); if null return 0; else max(0, [soul+0x2b4]+[soul+0x24c]) (0x144e2da80).
14. GetCurrentFamAlcoholMax 0x144df0df0: sub=0x144df17e0(this); idx=sub?[sub+0x274]+1:1; if !sub return 12; gl=0x144e0a880(sub); if !gl return 12; diff=0x144e0ab30(sub); entry=0x144de6b00(gl,idx); base=[entry+8] FamAlcoholMax; mult=[diff+0x48] FamAlcoholMaxMultiplier, sanitized to 1.0f if non-finite or <0; v=(int)cvtsd2si(2.0*(double)mult*(double)base - 0.5) (MXCSR rounding, default nearest-even); return max(1, v>>1).

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| CostAdjust(x=10, base=-1.0f, mult=2.0f) | base sanitized to 1.0f -> floor(10*1*2)=20 | derived from 0x144decd20 |
| CostAdjust(x=3, base=0.5f, mult=0.5f) | floor(0.75)=0 | derived |
| GetFamRuleChangeCost primary costVal=100, +0x39c=1.0, diff+0x38=1.0 | CostAdjust(100,1,1)=100 | derived from 0x144df1400 |
| GetFamRuleChangeCost costVal=-1, +0x678=2, GetRoundCostBase=10, +0x39c=1.0, mult=1.0 | CostAdjust(max(0,3)*max(0,10))=30 | derived from 0x144df1400 fallback |
| GetCurrentFamAlcoholMax base=4, mult=1.0 | 2*1.0*4-0.5=7.5 -> cvtsd2si nearest-even=8 -> 8>>1=4 -> max(1,4)=4 under default MXCSR | derived from 0x144df0df0; MXCSR rounding mode affects tie cases |
| threshold default value=50, percent flag=1, maxAlcohol=100 | val = -((int)(-0.5f - max*0.02f*value) >> 1) (negated arithmetic shift; exact rounding verified by instruction sequence, symbolic vector only) | derived from 0x144dcfc10 pseudocode |

**Notes:** The effect-apply GAS object wiring is decoded at control-flow level; engine GAS effect internals are outside this task and listed as partial in the blocker list.

### PlayFamTrickCutIn / PreloadFamTrickCutIn command flow and subsystem playback (`flow.cutin_commands`)

**Confidence:** `partial-static`

Cut-in commands resolve BCS_FamTrickCutInDataAsset, compute the active trick category byte from active skill items, select the cut-in payload, and drive BCS_ChobiFullscreenFlipbookSubsystem playback/preload.

**Entry functions:** 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144d58ca0 `cutin.play_entry`, 0x144d58ce0 `cutin.play_impl`

**Related functions:** 0x144d56740 `cmd.ctx.get`, 0x144d56ca0 `cmd.player.weak_get`, 0x144df0ed0 `cmd.active_skills`, 0x144df1ad0 `cmd.pending_pair`, 0x144dce340 `trick.combine_category`, 0x144dce450 `trick.lookup_cutin`

**Decoded flow steps:**

1. PlayFamTrickCutIn Execute 0x144d6c2b0: resolve asset from cmd+0x98 via 0x144484390(..., class 0x144d01cd0) and validate IsA; ctx=0x144d56740(cmd); player=0x144d56ca0(ctx); world=[cmd vtable+0x170]; subsystem=0x142f072e0(world+0x9e8, class 0x144ce79b0).
2. Active list = 0x144df0ed0(player,&out); category = 0x144dce340(list); loc = 0x144dce450(asset, category). If found: 0x144d58ca0(subsystem, &loc, cmd, asset+0x78 duration, &outInt). On true: scriptInstance = 0x1414f4400(cmd, class 0x14447c740), weak subsystem, append completion task 0x144d6be80(script+0x70, &weak, script, {locPtr,outInt}). Execute always returns false.
3. PreloadFamTrickCutIn Execute 0x144d6c8e0: same asset/ctx/player/subsystem; pending pair via 0x144df1ad0(player,&out); category 0x144dce340; loc 0x144dce450; call 0x144d590d0(subsystem, loc); returns false.
4. 0x144d58ca0 (tail 0x144d58ce0): if subsystem+0x122 disabled or path empty return false; resolve 0x1414d2570(path). If UPaperFlipbook and (flags+0xc & 0x8400000)==0 -> 0x144d58b80 fast flipbook path; else media path: status 0x144d59680, copy path to +0xb8/+0xd8, duration +0xf8, increment playback counter +0x118, id +0x11c, active flag +0x120=1, *outInt=id, async preload 0x144d580a0 into +0x78, emit 'Failed' on failure.
5. 0x144d59260 flipbook start: binds weak world/camera manager 0x142884850/0x1428848a0, calls 0x142faecc0, 0x144d06970, 0x143dc77f0, 0x143da5680; stores +0x50/+0x58/+0x68; calls 0x144e566f0 with timeline params +0xfc..+0x108; installs delegates at flipbook+0x330 (fn 0x144d58670) and +0x360 (fn 0x144d586c0); virtual [actor vt+0x300] with event tag 0x3a and Flush; returns true.
6. 0x144d58710 stop/cleanup: clears +0x11c, +0x120/+0x121; cancels handle +0x78; releases preload +0x88 when finished path matches +0x98/+0xb8; clears path fields +0xb8/+0xd8/+0xc0 and resets timeline floats to 1.0f; notifies virtual [flipbook vt+0x308]; releases delegates +0x330/+0x360; clears +0x50/+0x58/+0x60/+0x68.
7. 0x144d59680 status dispatch: compares L'Finished' at 0x1467d661f, calls 0x144d58710(sub, isFinished), builds FString, dispatches callback array +0x38 (count +0x40, 16B entries) via virtual [cb+0x50](cb,id,FString); +0x4c recursion guard.
8. 0x144d590d0 preload dedupe: compare [sub+0x98], release [sub+0x88] via 0x142ed7f40, async preload 0x144d580a0.
9. 0x144d580a0 async preload action (0x49a, 321 insns): copies TArray/event data, allocs via 0x14115d520, 0x1467d6535, 0x141385a30, 0x1411dc6f0, alloc 0x28 object vtable 0x146dd6210, dispatches via 0x142ed9570. Internals partial (engine async task).
10. 0x144d6be80 completion task: alloc 0x30 object vtable 0x1479388b0, weak subsystem at +0x18, double at +0x20, int id +0x28, append 16-byte {obj,dword} to ScriptInstance+0x70 TArray via 0x14113f360.

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| active skill items: one Bottle (category 1) and one Rule (category 2) | 0x144dce340 returns BottleRule=5 | pair combiner + b17 native.trick_pair_combiner checks |
| two items both category 0 | category 0 (None) special-case | 0x144dce340 special-case exactly 2 items & one category 0 |

**Notes:** Command vtable slot84 is Execute and always returns false so the script event-graph continues (observed return path in both Execute bodies). 0x144d580a0 and 0x144db02b0 engine helper internals are partial.

### PlayFamAnim / NoVoice / KeepCamera / PreloadFamAnim command flow (`flow.anim_commands`)

**Confidence:** `partial-static`

PlayFamAnim resolves BCS_FamAnimationDataAsset, starts playback via 0x144daf560/0x144daf620, stores handle +0xb8, binds HandlePlayed/HandleFinished delegates, and schedules completion delay via 0x144d563d0. NoVoice/KeepCamera/PreloadFamAnim override specific slots.

**Entry functions:** 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6b8f0 `cmd.nv.slot93`, 0x144d6b940 `cmd.nv.slot94`, 0x144d6aba0 `cmd.kc.slot21`, 0x144d6c720 `cmd.preloadanim.exec`

**Related functions:** 0x144d6a1e0 `cmd.pfa.cleanup`, 0x144d6a5d0 `cmd.pfa.post_finished`, 0x144d6a610 `cmd.pfa.post_played`, 0x144d6a980 `cmd.kc.slot85`, 0x144d6b130 `cmd.kc.slot92`, 0x144d6ad30 `cmd.kc.slot93`, 0x144d6c580 `cmd.preloadanim.ctor`, 0x144d6c5d0 `cmd.preloadanim.cancel`, 0x144d6c870 `cmd.preloadanim.slot92`, 0x144cdbb40 `cmd.pfa.handler_finished`, 0x144cdbd60 `cmd.pfa.handler_played`, 0x144cdbb80 `cmd.kc.handler_finished`, 0x144cdbcb0 `cmd.preloadanim.handler_opened`, 0x144cd9a70 `cmd.nv.dtor`

**Decoded flow steps:**

1. PlayFamAnim Execute 0x144d6a3b0: cleanup 0x144d6a1e0(cmd); [+0xc0]=0; ctx=0x144d56740(cmd); actor=0x144d56c10(ctx); require [cmd+0xa0] and [cmd+0x98]. If [cmd+0x98] is class 0x14447cc20 use [+0xa0]+8 directly with 0x144daf560; else resolve BCS_FamAnimationDataAsset 0x144ce4430 via 0x144484390 and require IsA -> 0x144daf620(cmd, asset, 0). Store handle [cmd+0xb8]; if non-null call [cmd vt+0x2e8](cmd,handle).
2. Delay: xmm0=[cmd+0xac]; [+0xc0]=1; [+0xc1]=[cmd+0xa8]; if [+0xac]>0 && [+0xa8]!=0 delay=max(0,[+0xb0])+[+0xac] else [+0xac]; call 0x144d563d0(cmd, delay). Bind 'HandlePlayed' 0x147938790 to [handle+0x30] and 'HandleFinished' 0x1479387a0 to [handle+0x58] via 0x144c9b3c0; call [handle vt+0x2a0]; return true.
3. Handlers: 0x144cdbb40 (HandleFinished) increments [rdx+0x20] non-null count then jmp 0x144d6a5d0; 0x144cdbd60 (HandlePlayed) increments same then jmp 0x144d6a610. 0x144d6a5d0: if [cmd+0xc0] nonzero clear and cleanup then base slot92 0x144d56700. 0x144d6a610: if [cmd+0xc0] nonzero call virtual [cmd vt+0x2f0], check [cmd+0xb0]>0, resolve actor/ctx and call 0x144dae870(handle) and 0x144da0a40(actor,[cmd+0xb0],info).
4. Cleanup 0x144d6a1e0 removes cmd from 'HandlePlayed' array [handle+0x30] count +0x38 stride16 via 0x141486b20 and 'HandleFinished' array [handle+0x58] count +0x60; clears [cmd+0xb8].
5. PlayFamAnim slot85 0x144d6a180: if [cmd+0xc0] && [cmd+0xc1] -> clear +0xc0 and call 0x144dae1b0([+0xb8]); else clear +0xc0; cleanup; jmp base slot85 0x144d563a0. Slot92 0x144d6a6e0: call 0x144dae1b0([+0xb8]) then cleanup; tail base slot92.
6. NoVoice slot93 0x144d6b8f0: [cmd+0x110] word=0; if rdx non-null set [rdx+0xb1]=1 and [rdx+0xb2]=[cmd+0xc8]; if [cmd+0xe5]!=0 register 0x144485b40(&cmd+0x40, fn 0x144d6b840). Slot94 0x144d6b940: one-shot guard +0x110 sets 1; calls 0x144d6b840 then 0x144d6ba00; if [cmd+0xd0]/[cmd+0xd8] resolve class 0x1423e3b80 via 0x144484390 + IsA, call 0x144d70d40(cmd, obj, 0, [cmd+0xe0], [cmd+0xe4]). 0x144d6b840 checks [cmd+0xe5] && !+0x111, resolves camera manager 0x142884850 with class check 0x144cfbcb0, calls 0x144db60e0(cameraMgr,1,&cmd+0xe8,0,...). 0x144d6ba00 internal body partial. Slot95 0x144cd9a70 destructor scaffold.
7. KeepCamera slot21 0x144d6aba0: remove 'HandleKeepCameraProxyFinished' 0x1479387b0 from [cmd+0x128]+0x58 array; clear +0x128; if +0x118 call 0x144d6b6a0(cmd+0x118, L'Destroyed' 0x146992d70) then clear; tail 0x141452fb0. Slot96 0x144cdbb80 HandleKeepCameraProxyFinished increments [rdx+0x20] then jmp 0x144d6b0a0. Slots 85/92/93 = 0x144d6a980/0x144d6b130/0x144d6ad30 (partial).
8. PreloadFamAnim ctor 0x144d6c580 defaults +0xa0=1, +0x98=0, +0xa8=0, +0xb0=0, +0xa4=15.0f, vt 0x147875bb0. Cleanup 0x144d6c610 removes 'HandleOpened' 0x147938908 from handle+0x30 array and clears +0xa8. Cancel slot85 0x144d6c5d0: +0xb0=0; if +0xa8 call 0x144daffe0; cleanup; tail base 0x144d563a0. Execute 0x144d6c720: cleanup; +0xb0=0; ctx/actor; require +0x98; 0x144db02b0(cmd,[cmd+0x98]) -> handle [+0xa8]; null -> false. If +0xa0==0: virtual [handle vt+0x2a0]; clear +0xa8; false. Else +0xb0=1, 0x144d563d0(cmd, [+0xa4]); bind HandleOpened to handle+0x30 via 0x144c9b3c0; call [handle vt+0x2a0]; true. Slot92 0x144d6c870 partial; HandleOpened 0x144cdbcb0 handler.

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| PlayFamAnim delay [+0xac]=0.5, [+0xa8]=1, [+0xb0]=0.25 | delay = max(0,0.25)+0.5 = 0.75 | derived from 0x144d6a3b0 |
| PreloadFamAnim default [+0xa4]=15.0f | 0x144d563d0(cmd, 15.0f) when enabled | ctor constant 0x41f00000 and Execute |

**Notes:** PlayFamAnim handler VAs 0x144cdbb40/0x144cdbd60/0x144cdbb80 are print/play delegate entries; these are distinct from 0x144cdbba0, which p08 misattributed and is in fact PreloadMovie::HandleOpenFinished.

### PlayFamFlipbook / PlayFullscreenMovie command flow (`flow.flipbook_movie_commands`)

**Confidence:** `partial-static`

PlayFamFlipbook resolves up to two UPaperFlipbook assets and forwards to 0x144cf5940 (which dispatches a virtual call at vtable+0x250 on the actor). PlayFullscreenMovie resolves the movie asset, calls subsystem play helper 0x144d5a180, optionally creates a script wait task, and registers a completion callback.

**Entry functions:** 0x144d6bde0 `cmd.flipbook.exec`, 0x144d812a0 `cmd.movie.exec`

**Related functions:** 0x144d6bd30 `flipbook.resolve_asset`, 0x144cf5940 `flipbook.play_virtual`, 0x144d80f90 `cmd.movie.ctor`, 0x144d5a180 `movie.play_helper`, 0x144d80dc0 `cmd.movie.wait_task`, 0x144d80150 `movie.register_cb`, 0x144d81550 `cmd.movie.done_cb`

**Decoded flow steps:**

1. PlayFamFlipbook Execute 0x144d6bde0: ctx=0x144d56740; actor=0x144d56c10(ctx); resolve A=0x144d6bd30(cmd+0x98,cmd) (UPaperFlipbook class 0x144c31740 via 0x144484390+IsA); require A; if [cmd+0xa8] and [cmd+0xa8]+8 non-null resolve B similarly else null; call 0x144cf5940(actor, A, B, byte [cmd+0xb8]); always return false.
2. 0x144cf5940(actor, A, B, flag): saves A/B/flag on stack, resolves class descriptor via 0x1414ca620, then invokes [actor vtable+0x250] with args (class descriptor, &A, &B, flag). Body is a virtual dispatcher; concrete actor override not identified.
3. PlayFullscreenMovie ctor 0x144d80f90 defaults: word +0xa8=1 (+0xa8=1,+0xa9=0), +0xaa=0, +0xac=15.0f, +0xb4=0, +0xb8=0, +0xc0=0; asset slot +0x98.
4. PlayFullscreenMovie Execute 0x144d812a0: if weak [cmd+0xb0] non-null call 0x144c5a0f0(mgr+0x38, [cmd+0xb8]); clear +0xb8/+0xb0/+0xc0; resolve asset +0x98 via 0x144484390 class thunk 0x143c1d6a0 + IsA; world->subsystem [world+0x9e8]; call 0x144d5a180(subsystem, asset, cmd, r9b=[cmd+0xa9], stack byte [cmd+0xaa], &outId). If false return false.
5. If [cmd+0xa8]!=0 or [cmd+0xa9]!=0: script = 0x1414f4400(cmd, class 0x14447c740); register task 0x144d80dc0(script+0x70, &weakSub, script, {weakSub,outId}); if [cmd+0xa8]!=0: store weak sub at +0xb0, id at +0xc0, register completion callback 0x144d80150(subsystem+0x38, &weak, cmd, fn 0x144d81550), schedule delay 0x144d563d0(cmd, [+0xac]=15.0f), return true; else false.
6. 0x144d5a180 (0x5c5, partial), 0x144d80dc0 (0x1c7, task creation), 0x144d81550 (0x32, callback) are identified but not fully decoded; 0x144d5a180 calls into MediaPlayer/flipbook subsystem and reports success/out id.

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| PlayFullscreenMovie default ctor values with asset resolved | wait flag +0xa8=1, +0xa9=0, delay=15.0f, playback path requests script wait | derived from ctor/Execute |

**Notes:** 0x144cf5940 is only a virtual dispatcher, so concrete flipbook playback semantics belong to the actor implementation and remain partial.

### Condition predicates, trick cut-in branch semantics, chooser evaluation (`flow.trick_conditions_and_chooser`)

**Confidence:** `confirmed-static`

FamTableLevel condition evaluates a compare between computed FamTableLevel (ResolveCurrentFamTableLevel 0x144e0b900, which tail-calls GetCurrentFamTableLevel 0x144e0add0) and serialized Value using Op; FamTrickCutIn condition compares computed category from 0x144dce340 against Value. Comparators support ops 0..5, out-of-range false.

**Entry functions:** 0x144d91720 `cond.tablelevel.eval`, 0x144d91840 `cond.cutin.eval`, 0x144d61630 `cmp.i64`, 0x14448d300 `cmp.i32`, 0x144dce340 `trick.combine_category`

**Related functions:** 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91800 `cond.cutin.ctor`, 0x14447e970 `cond.base.ctor`, 0x144ce1ef0 `cond.chobi.ctor`

**Decoded flow steps:**

1. BCS_ChobiCondition_FamTableLevel ctor 0x144d916e0 defaults Op byte +0x38 = 0 (Equal), Value dword +0x3c = 1, vt 0x1478987d0. Evaluator 0x144d91720: world [vtable+0x170], subsystem via 0x142f072e0(gi+0x100, 0x144cfba40), computed level = 0x144e0b900(this): unless DemoBuild/GameManager/guard fail, resolves current GameLevel via 0x144e0aec0(ctx,[ctx+0x19c]) and returns 4 when round entry [entry+0] >= 2 and > subsystem+0x1d8, else tails 0x144e0add0 (DemoBuild -> [ctx+0x19c]; live guard requires gm=[ctx+0x2d0], [gm+0x120]>1, [ctx+0x19c]==[gm+0x120]; special (round+1)==[ctx+0x1dc] && byte [ctx+0x1e0]!=0 -> 4; else round entry [entry+4] if >0 or [ctx+0x19c]). ecx=Op [this+0x38], edx=level, r8d=Value [this+0x3c]; tail 0x14448d300 (32-bit compare).
2. BCS_ChobiCondition_FamTrickCutIn ctor 0x144d91800 defaults Op byte +0x38=0, Value byte +0x39=0, vt 0x147898ac8. Evaluator 0x144d91840: computes category 0x144dce340(active items from 0x144df0ed0); ecx=Op, edx=category, r8b=Value; tail 0x144d61630 (64-bit compare; r8b zero-extended).
3. Comparators 0x144d61630 (i64) and 0x14448d300 (i32): jump table by Op 0..5 {Equal, NotEqual, Less, LessOrEqual, Greater, GreaterOrEqual}; return setcc(lhs, rhs); Op outside 0..5 returns false.
4. Cooked trick script: entry If BCS_ChobiCondition_FamTrickCutIn with no serialized props resolves to computed_trick == None(0) -> Then PlayFullscreenMovie T_FAM_RULE_CUTIN; Else switch computed trick: Bottle->single Bottle sound, Rule->single Rule sound, Card->single Card sound, Case_3 nested If FamTableLevel >= 4 -> combo sound FemmeTrick_Combo2 else Combo1; trailing If FamTableLevel == 4 -> Then PlayFamAnim DA_FamAnim_Idle_C_06_Loop.
5. Chooser CT_MovieSource_Fam_V3 / _Demo is pure data tables; tools/gameplay/fam_chooser_eval.py (sha256 73fc701c...) self-tests 143/143 vectors; no shipping native chooser function is anchored in the exe, so chooser evaluation remains data-driven tool evidence, not an exe function.

**Vectors (derived from decoded pseudocode; not executed in the shipping binary):**

| Input | Expected | Basis |
|---|---|---|
| FamTableLevel Op=Equal(0), computed=4, Value=4 | true | comparator case 0 sete |
| Op=GreaterOrEqual(5), computed=3, Value=4 | false; computed=4 -> true | combo branch |
| Op=99 | false | out-of-range jump-table default |
| FamTrickCutIn Value=None(0), computed=Bottle(1) | false; computed=None(0) -> true | entry branch |

## 4. Rule 0010, disabled-pool skills and legacy placeholders

### Rule 0010 — `/Game/Bacchus/Gameplay/MainGame/SkillItem/FamSkill/DA_FamSkillItem_0010`

| Field | Value |
|---|---|
| bIsEnabled | False |
| SkillItemID | 10 |
| ItemName_key | SYS_01RUL_10_00 |
| CutInCategory | None |
| SkillDataMap | 1 entry (ActiveSkill) with RankDataMap SkillEffects lists empty |

- **Class:** `BCS_FamSkillItemDataAsset`
- **Main game rule reference:** Not present in DA_MainGameRule.FamSkillItemDataAssets (18 entries serialized).
- **Native consequence:** SelectorInner skips any item with [item+0x30]==0 (bIsEnabled false) before eligibility checks; the DifficultyModifiers FamSkillsIgnoringFamAlcoholCondition list only bypasses the alcohol threshold inside 0x144dcda50 after the enabled guard and inner eligibility, so it cannot rescue a disabled item. Disabled items are also omitted from the enabled-item cache built by 0x144e06b10 which reads property 'bIsEnabled'. Therefore rule 0010 cannot be offered by the native selector while disabled.
- **Confidence:** confirmed-static (cooked data + selector guard 0x144df6270 / filter 0x144e06b10)

### Other disabled-pool items (bIsEnabled=false)

| Asset | bIsEnabled | Serialized in GameLevel pools | CutInCategory | Note |
|---|---|---|---|---|
| DA_FamSkillItem_0005 | False | 01, 02, 03, 04, 05 | None | Still serialized in all five GameLevel FamSkillItems pools (weight 1.0, ChangeCost 50), skipped by native enabled guard. |
| DA_FamSkillItem_0016 | False | 04, 05 | EBCS_FamTrickCategory::Card | Serialized in levels 04-05 (weight 1.5, ChangeCost 200), skipped by native enabled guard. |

### Legacy placeholders

- Assets: `DA_SkillItem_0006`, `DA_SkillItem_0007`, `DA_SkillItem_0008`
- Present in: `analysis/gameplay/extracted/data/skill_items.json`
- Replacement: Three DA_KeyItem assets in key_items.json: DA_KeyItem_GoddessFragment, DA_KeyItem_Gold, DA_KeyItem_Silver (BCS_KeyItemDataAsset).
- External gameplay refs: `0`
- Confidence: confirmed-static (cooked data; no GameLevel/FamSkillItem references)

### Dead event reference

- Target: `CS_EVENT_060_00` — absent from iostore, pak, and decoded scripts; dangling RunScript export 44 in CS_Serach_ConfirmFinishSearch under DemoBuild+HasKey case
- DemoBuild guard: `0x144d90f80` — jmp 0x144480680 -> xor al,al; ret (always false)
- Contrast: CS_EVENT_060_01 exists and is referenced by CS_EVENT_070_00 export 43.
- Confidence: confirmed-static

### Trick assets

- `DA_FamTrickCutIn`: {"entries":9,"frames":42,"fps":24,"duration_seconds":1.75}
- `DA_FamSkillItem_Deck`: {"name":"DA_FamSkillItem_Deck","slot_count":20,"populated_slot_count":0}

## 5. Command classes, vtables, registrations and thunks

| Class | Parent | Registration VA | Thunk VA | Constructor VA | Vtable VA | Notes |
|---|---|---|---|---|---|---|
| BCS_ChobiCommand | — | 0x144cbeda0 | 0x144cc9480 | 0x144d56330 | 0x14785dfa8 | Base script command vtable; slot84 is base Execute, slot85 base cleanup, slot92 base cancel/finish helper. |
| BCS_ChobiCommand_PlayFamTrickCutIn | BCS_ChobiCommand | 0x144cd7f50 | 0x144cd8dd0 | 0x144d6c0e0 | 0x147873888 | Slot84 Execute = 0x144d6c2b0; command tree PlayFamTrickCutIn handler. |
| BCS_ChobiCommand_PreloadFamTrickCutIn | BCS_ChobiCommand | 0x144cd7d90 | 0x144cd8e90 | 0x144d6c8b0 | 0x147875ef0 | Slot84 Execute = 0x144d6c8e0; preloads cut-in payload for the pending selected skill pair. |
| BCS_ChobiCommand_PlayFamAnim | BCS_ChobiCommand | 0x144cd6730 | 0x144cd8d90 | 0x144d6a120 | 0x147872b68 | Slot84 Execute = 0x144d6a3b0; slot96 = HandleFinished 0x144cdbb40; slot98 = HandlePlayed 0x144cdbd60. Slot95 holds non-code data pointer 0x14755d6b8 (ASCII 'HandleFinished' name string), not a code slot. |
| BCS_ChobiCommand_PlayFamAnimNoVoice | BCS_ChobiCommand_PlayFamAnim | 0x144cd7400 | 0x144cd8db0 | 0x144d6b7c0 | 0x147872ec0 | Inherits Execute/cancel/slot92; overrides slot93 voice-flag hook, slot94 setup, slot95 destructor. |
| BCS_ChobiCommand_PlayFamAnimKeepCamera | BCS_ChobiCommand_PlayFamAnim | 0x144cd75c0 | 0x144cd8da0 | 0x144d6a900 | 0x1478731b8 | Slot21 cancels/delegates KeepCameraProxy cleanup; slot96 = HandleKeepCameraProxyFinished 0x144cdbb80. Slot95 holds non-code data pointer 0x14786c650 (ASCII 'HandleKeepCamera' name string), not a code slot. |
| BCS_ChobiCommand_PreloadFamAnim | BCS_ChobiCommand | 0x144cd7a90 | 0x144cd8e80 | 0x144d6c580 | 0x147875bb0 | Slot84 Execute = 0x144d6c720; slot85 cancel = 0x144d6c5d0; slot92 deferred cleanup = 0x144d6c870; HandleOpened = 0x144cdbcb0. |
| BCS_ChobiCommand_PlayFamFlipbook | BCS_ChobiCommand | 0x144cd7cb0 | 0x144cd8dc0 | 0x144d6bda0 | 0x147873558 | Slot84 Execute = 0x144d6bde0; resolves up to two UPaperFlipbook refs and forwards to player helper 0x144cf5940. |
| BCS_ChobiCommand_PlayFullscreenMovie | BCS_ChobiCommand | 0x144cd84d0 | 0x144cd8df0 | 0x144d80f90 | 0x147873ef0 | Slot84 Execute = 0x144d812a0; this is the command used in the cut-in ThenCommands branch for T_FAM_RULE_CUTIN. |

### `BCS_ChobiCommand`

- Registration `0x144cbeda0` size 225 sha256 `fa89945d27d046e9d31288651045b2ab29f2af6a9b9cd54eacd07a75067969e1` entry `4c8bdc4883ec7884c90f85a700000048`
- Thunk `0x144cc9480` bytes `488b094885c90f85a4ce0800c3` -> constructor `0x144d56330`
- Vtable `0x14785dfa8` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144486700 | 0x144486700 (not a p43 function record) |
| 85 | 0x144d563a0 | 0x144d563a0 `cmd.base.slot85` |
| 92 | 0x144d56700 | 0x144d56700 `cmd.base.slot92` |

### `BCS_ChobiCommand_PlayFamTrickCutIn`

- Registration `0x144cd7f50` size 221 sha256 `07319e3526cafbaf9c82736b25a22683b175f7b25200463c902c5669cf45314c` entry `4c8bdc4883ec7884c90f85a300000048`
- Thunk `0x144cd8dd0` bytes `488b094885c90f8504330900c3` -> constructor `0x144d6c0e0`
- Vtable `0x147873888` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d6c2b0 | 0x144d6c2b0 `cmd.cutin.exec` |
| 85 | 0x144d563a0 | 0x144d563a0 `cmd.base.slot85` |
| 92 | 0x144d56700 | 0x144d56700 `cmd.base.slot92` |

### `BCS_ChobiCommand_PreloadFamTrickCutIn`

- Registration `0x144cd7d90` size 221 sha256 `9d1dc3077b253abdc949b40e0b575439a29b13f39c98d161ab9b2b621ea93f5e` entry `4c8bdc4883ec7884c90f85a300000048`
- Thunk `0x144cd8e90` bytes `488b094885c90f85143a0900c3` -> constructor `0x144d6c8b0`
- Vtable `0x147875ef0` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d6c8e0 | 0x144d6c8e0 `cmd.cutin.preload_exec` |
| 85 | 0x144d563a0 | 0x144d563a0 `cmd.base.slot85` |
| 92 | 0x144d56700 | 0x144d56700 `cmd.base.slot92` |

### `BCS_ChobiCommand_PlayFamAnim`

- Registration `0x144cd6730` size 225 sha256 `fc41c7d2fed3a4f01f2feaa686ea22f3f69c17c31edec187388eb8f8bfd6575b` entry `4c8bdc4883ec7884c90f85a700000048`
- Thunk `0x144cd8d90` bytes `488b094885c90f8584130900c3` -> constructor `0x144d6a120`
- Vtable `0x147872b68` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d6a3b0 | 0x144d6a3b0 `cmd.pfa.exec` |
| 85 | 0x144d6a180 | 0x144d6a180 `cmd.pfa.slot85` |
| 92 | 0x144d6a6e0 | 0x144d6a6e0 `cmd.pfa.slot92` |
| 93 | 0x144479830 | 0x144479830 (not a p43 function record) |
| 94 | 0x144479830 | 0x144479830 (not a p43 function record) |
| 96 | 0x144cdbb40 | 0x144cdbb40 `cmd.pfa.handler_finished` |
| 98 | 0x144cdbd60 | 0x144cdbd60 `cmd.pfa.handler_played` |

### `BCS_ChobiCommand_PlayFamAnimNoVoice`

- Registration `0x144cd7400` size 221 sha256 `866d7facceb3481519524486adf5b67e8b767d5e86aaac9b3e0d87d6465a3206` entry `4c8bdc4883ec7884c90f85a300000048`
- Thunk `0x144cd8db0` bytes `488b094885c90f85042a0900c3` -> constructor `0x144d6b7c0`
- Vtable `0x147872ec0` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d6a3b0 | 0x144d6a3b0 `cmd.pfa.exec` |
| 85 | 0x144d6a180 | 0x144d6a180 `cmd.pfa.slot85` |
| 92 | 0x144d6a6e0 | 0x144d6a6e0 `cmd.pfa.slot92` |
| 93 | 0x144d6b8f0 | 0x144d6b8f0 `cmd.nv.slot93` |
| 94 | 0x144d6b940 | 0x144d6b940 `cmd.nv.slot94` |
| 95 | 0x144cd9a70 | 0x144cd9a70 `cmd.nv.dtor` |

### `BCS_ChobiCommand_PlayFamAnimKeepCamera`

- Registration `0x144cd75c0` size 225 sha256 `76848b90dbfa6618bad50bdd8f47dd3e7d6a871eaf6042cba8432cbef26104e8` entry `4c8bdc4883ec7884c90f85a700000048`
- Thunk `0x144cd8da0` bytes `488b094885c90f85541b0900c3` -> constructor `0x144d6a900`
- Vtable `0x1478731b8` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x144d6aba0 | 0x144d6aba0 `cmd.kc.slot21` |
| 84 | 0x144d6a3b0 | 0x144d6a3b0 `cmd.pfa.exec` |
| 85 | 0x144d6a980 | 0x144d6a980 `cmd.kc.slot85` |
| 92 | 0x144d6b130 | 0x144d6b130 `cmd.kc.slot92` |
| 93 | 0x144d6ad30 | 0x144d6ad30 `cmd.kc.slot93` |
| 94 | 0x144d6b940 | 0x144d6b940 `cmd.nv.slot94` |
| 96 | 0x144cdbb80 | 0x144cdbb80 `cmd.kc.handler_finished` |

### `BCS_ChobiCommand_PreloadFamAnim`

- Registration `0x144cd7a90` size 225 sha256 `f8ec96eea165be9f7387eff6e349de2013a33125ac5ce9be53d0ec10ecca29e5` entry `4c8bdc4883ec7884c90f85a700000048`
- Thunk `0x144cd8e80` bytes `488b094885c90f85f4360900c3` -> constructor `0x144d6c580`
- Vtable `0x147875bb0` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d6c720 | 0x144d6c720 `cmd.preloadanim.exec` |
| 85 | 0x144d6c5d0 | 0x144d6c5d0 `cmd.preloadanim.cancel` |
| 92 | 0x144d6c870 | 0x144d6c870 `cmd.preloadanim.slot92` |
| 94 | 0x144cdbcb0 | 0x144cdbcb0 `cmd.preloadanim.handler_opened` |

### `BCS_ChobiCommand_PlayFamFlipbook`

- Registration `0x144cd7cb0` size 221 sha256 `2c1ede760334b1a09afc5cfe3ac2e77e3c87d7737d8cca09088d2f02d654eb8d` entry `4c8bdc4883ec7884c90f85a300000048`
- Thunk `0x144cd8dc0` bytes `488b094885c90f85d42f0900c3` -> constructor `0x144d6bda0`
- Vtable `0x147873558` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d6bde0 | 0x144d6bde0 `cmd.flipbook.exec` |
| 85 | 0x144d563a0 | 0x144d563a0 `cmd.base.slot85` |
| 92 | 0x144d56700 | 0x144d56700 `cmd.base.slot92` |

### `BCS_ChobiCommand_PlayFullscreenMovie`

- Registration `0x144cd84d0` size 221 sha256 `3f9ec2612ab3723b515ee0ab4cc15201e0d0535587a2ac45568f281bebb54bed` entry `4c8bdc4883ec7884c90f85a300000048`
- Thunk `0x144cd8df0` bytes `488b094885c90f8594810a00c3` -> constructor `0x144d80f90`
- Vtable `0x147873ef0` verified slots:

| Slot | Target VA | Function record |
|---|---|---|
| 21 | 0x141452fb0 | 0x141452fb0 (not a p43 function record) |
| 84 | 0x144d812a0 | 0x144d812a0 `cmd.movie.exec` |
| 85 | 0x144d80ff0 | 0x144d80ff0 (not a p43 function record) |
| 92 | 0x144d81590 | 0x144d81590 (not a p43 function record) |


## 6. Data layouts

### FBCS_FamSkillWeightMultiplierEntry (in BCS_DifficultyModifiers.FamSkillWeightMultipliers at +0x00)

- Stride: `0x30`
- Evidence: 0x144de6270 key lookup array iteration; stride computed rax+rax*2 then shl 4 = 0x30; float at entry+0x28; compare e+8 via 0x1414c51d0 and resolve entry via 0x144de6070
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x00 | weak/object ref part | Resolved item key path via 0x144de6070(entry); pointer checked directly at +0 | confirmed-static |
| 0x08 | soft ref/path | Soft item key compared by 0x1414c51d0(entry+8,&temp) against the target item | confirmed-static |
| 0x28 | float | Item weight multiplier; non-finite or <0 falls back to 1.0f | confirmed-static |

### FBCS_FamSkillIgnoringAlcoholEntry (in BCS_DifficultyModifiers.FamSkillsIgnoringFamAlcoholCondition at +0x10)

- Stride: `0x28`
- Evidence: 0x144de6360 iteration (lea rcx,[rax+rax*4]; *8 = 0x28), count at difficultyModifiers+0x18; compare entry+8 via 0x1414c51d0 and resolve entry via 0x144de6070
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x00 | weak/object ref part | Resolved item key path via 0x144de6070(entry) | confirmed-static |
| 0x08 | soft ref/path | Soft item key matched by 0x1414c51d0(entry+8,&temp); a match means the item bypasses the alcohol threshold check in 0x144dcda50 | confirmed-static |

### FBCS_FamSkillComboWeightMultiplierEntry (in BCS_DifficultyModifiers.FamSkillComboWeightMultipliers at +0x20)

- Stride: `0x30`
- Evidence: 0x144de5f80 lookup on [diff+0x20]/[diff+0x28] count, stride rax+rax*2 shl 4 = 0x30, float +0x28
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x00 | weak/object ref part | Resolved item key path via 0x144de6070(entry) | confirmed-static |
| 0x08 | soft ref/path | Soft item key compared by 0x1414c51d0(entry+8,&temp) | confirmed-static |
| 0x28 | float | Combo-item weight multiplier; non-finite or <0 falls back to 1.0f | confirmed-static |

### BCS_DifficultyModifiers (embedded in BCS_GameManager+0x40; static default at 0x14874f600, 256B)

- Evidence: 0x144e0ab30 returns gm+0x40 or 0x144de61c0(); consumers 0x144de6270/0x144de6360/0x144de5f80/0x144de6230; fields +0x38/+0x48 read in 0x144df1400/0x144df0df0; exe strings contain FamRuleChangeCostMultiplier/FamAlcoholMaxMultiplier
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x00 | array pointer | FamSkillWeightMultipliers entry pointer (FBCS_FamSkillWeightMultiplierEntry, stride 0x30) | confirmed-static |
| 0x08 | int32 | FamSkillWeightMultipliers entry count | confirmed-static |
| 0x10 | array pointer | FamSkillsIgnoringFamAlcoholCondition entry pointer (FBCS_FamSkillIgnoringAlcoholEntry, stride 0x28) | confirmed-static |
| 0x18 | int32 | FamSkillsIgnoringFamAlcoholCondition entry count | confirmed-static |
| 0x20 | array pointer | FamSkillComboWeightMultipliers entry pointer (FBCS_FamSkillComboWeightMultiplierEntry, stride 0x30) | confirmed-static |
| 0x28 | int32 | FamSkillComboWeightMultipliers entry count | confirmed-static |
| 0x38 | float | FamRuleChangeCostMultiplier passed as m2 to CostAdjust in GetFamRuleChangeCost | confirmed-static |
| 0x48 | float | FamAlcoholMaxMultiplier scaling round FamAlcoholMax in GetCurrentFamAlcoholMax (sanitized to 1.0f if non-finite/<0) | confirmed-static |

### BCS_PlayerProgressSubsystem (fields used by Fam runtime)

- Evidence: 0x144e0c060 init + callers below; offsets are object-relative decimal-hex
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x98 | delegate/signal target base | Passed as rcx+0x98 to 0x142302eb0 when gauge changes (gauge, max payload) | confirmed-static |
| 0xa0 | delegate/event target | Broadcast target for {old,new} familiar-change event via 0x142302eb0 in init | confirmed-static |
| 0xb0 | player actor pointer | Actor checked by MaxDownUnlessStronger / IsFamOverkill; actor+0x340 is status | confirmed-static |
| 0xb8 | player actor/status owner pointer | Passed to skill effect/rank context; [this+0xb8]+0x340 is DrinkerStatus | confirmed-static |
| 0x19c | int32 | Current FamTableLevel: guard compared with GameManager+0x120 count, passed to 0x144e0aec0 by 0x144e0a880, fallback return in 0x144e0add0/0x144e0b900 | confirmed-static |
| 0x1a8 | helper object | Constructed in init via 0x144d4c5a0(0x148651ad0,&out,this,0x144e0bd20) | confirmed-static |
| 0x1d8 | int32 | InternalLevel threshold in ResolveCurrentFamTableLevel 0x144e0b900 (return 4 when round entry+0 > this and >=2) | confirmed-static |
| 0x1dc | int32 | Round cutoff compared with round+1 in 0x144e0add0 special branch and 0x144e0b900 guard | confirmed-static |
| 0x1e0 | byte | Flag checked with (round+1)==[0x1dc] in 0x144e0add0 special-case return 4; exact gameplay meaning unconfirmed | hypothesis |
| 0x1e8 | int32 | Cached familiar-change event value computed by 0x144e07e80(this); compared/broadcast in init | confirmed-static |
| 0x1ec | byte | Familiar-change event init/evaluated flag (init computes event when ==0) | confirmed-static |
| 0x238 | int32 | Currency/points copied from BCS_GameManager+0xdc in init; debited by PayFamRuleChangeCost via 0x144e12810 | confirmed-static |
| 0x23c | int32 | Int copied from BCS_GameManager+0xf4 in init; exact property name not reflection-resolved | hypothesis |
| 0x254 | byte | When ==1 with a live GameManager, forces GetActiveDifficultyModifiers to return GameManager+0x40 | confirmed-static |
| 0x274 | int32 | Zero-based round index; +1 used as 1-based round entry index in 0x144e0add0/0x144e0b900/0x144df0df0/0x144df1400 (0x144e0aec0 receives [0x19c], not this) | confirmed-static |
| 0x2b0 | array/state | Active skill state field read together with +0x2b8 in 0x144e07e80 max/event computation | confirmed-static |
| 0x2b8 | array/state | Active skill state field adjacent to +0x2b0 | confirmed-static |
| 0x2d0 | BCS_GameManager* | Live GameManager cached in init via 0x144e03a70; source of gauge max, difficulty modifiers, overkill threshold, GameLevelDatas and fallback item pool | confirmed-static |
| 0x2d8 | object pointer | Validated object resolved from GameManager+0x158 soft ref in init (class hierarchy check 0x1427bf8f0); null when invalid/absent | confirmed-static |
| 0x2e0 | array pointer | Context/unlocked object TArray copied by SelectorInner for eligibility checks (8B entries); count +0x2e8 | confirmed-static |
| 0x2e8 | int32 | Context TArray count | confirmed-static |
| 0x338 | TMap<int skillID,int rank> | Rank map read by 0x144e0b7f0: hash at +0x340, bucket ptr +0x378, count +0x380; entries 16B {key,rank} | confirmed-static |
| 0x37c | int32 | Session/turn key; change resets cost/selection caches at 0x144df1400 | confirmed-static |
| 0x39c | float | Base cost multiplier passed as xmm1 to CostAdjust | confirmed-static |
| 0x3f8 | GameData soft ref | GameData_Demo (0x14793cba0) when DemoBuild 0x144480680 else GameData (0x14692b208), resolved in init via 0x14115f9e0 | confirmed-static |
| 0x460 | delegate | Checked active by 0x141505fd0 before OnBartenderDrinkedForBlessing processes drinks | confirmed-static |
| 0x4e8 | object/arg passed to MaxDownUnlessStronger | Second argument to 0x144deb260 from Femme hook; exact class not name-resolved | confirmed-static |
| 0x4f4 | delegate | Checked active by 0x141505fd0 in Femme hooks | confirmed-static |
| 0x500 | int32 | Femme counter incremented when dl=true (hook1/hook2 path) | confirmed-static |
| 0x504 | int32 | Femme counter incremented when dl=false | confirmed-static |
| 0x508 | byte | Femme mark set when dl=true path runs | confirmed-static |
| 0x509 | byte | Femme mark set when dl=false path runs | confirmed-static |
| 0x50a | byte | Femme both-marks condition satisfied (set to 1 when +0x500 <= +0x504) | confirmed-static |
| 0x630 | int32 | Current Fam rule gauge; getter 0x144df1650 | confirmed-static |
| 0x634 | int32 | Gauge overflow accumulator carried across AddFamRuleGauge calls | confirmed-static |
| 0x638 | int32 | Per-drink gauge gain; default 1 when 0 | confirmed-static |
| 0x63c | delegate/array | Per-drink gauge hook delegate read by OnBartenderDrinkedForFamRuleGauge | confirmed-static |
| 0x644 | int32 | Cumulative max-down amount added by MaxDownUnlessStronger | confirmed-static |
| 0x674 | int32 | Last [0x37c] key seen by GetFamRuleChangeCost cache | confirmed-static |
| 0x678 | int32 | Reroll/change counter incremented unconditionally by PayFamRuleChangeCost; fallback cost uses max(0,(count+1)) | confirmed-static |
| 0x680 | ObjectPtr | Pending/promoted primary skill item | confirmed-static |
| 0x688 | ObjectPtr | Pending/promoted partner skill item | confirmed-static |
| 0x690 | byte | Promoted combo-selected flag (from Selector outIsCombo) | confirmed-static |
| 0x694 | int32 | Promoted selected combo cost/cache (-1 when none) | confirmed-static |
| 0x698 | ObjectPtr | Cached selection primary before promotion | confirmed-static |
| 0x6a0 | ObjectPtr | Cached selection partner before promotion | confirmed-static |
| 0x6a8 | byte | Cached selection outIsCombo before promotion | confirmed-static |
| 0x6ac | int32 | Cached selection cost before promotion (-1 when none) | confirmed-static |
| 0x6b0 | byte | Cached selection valid flag, set by PayFamRuleChangeCost | confirmed-static |
| 0x6b4 | int32 | Session key captured with cached selection (cleared to -1) | confirmed-static |
| 0x6b8 | weak pointer | Last primary item observed in fallback cost branch; +0x6c0 validity byte | confirmed-static |

### BCS_GameLevelDataAsset (fields used by Fam runtime)

- Evidence: 
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x30 | array pointer | Round entries, 16-byte stride: +0 InternalLevel, +4 FamTableLevel, +8 FamAlcoholMax, +0xc round combo/reroll count | confirmed-static |
| 0x38 | int32 | Round entry count; 0 selects static default entry 0x14793b880 in 0x144de6b00 | confirmed-static |
| 0x50 | int32 | Default round combo/reroll count when entry+0xc <= 0 (returned by GetRoundCostBase 0x144de6ab0) | confirmed-static |
| 0x138 | array pointer | FamSkillItems entries stride 0x38; +0 soft SkillItem, +0x28 float Weight, +0x2c byte WeightScaling, +0x30 int ChangeCost | confirmed-static |
| 0x140 | int32 | FamSkillItems count | confirmed-static |
| 0x148 | float | Combo chance multiplier (clamped 0..1) in SelectorInner | confirmed-static |
| 0x14c | int32 | RandomFamSkillPairCostPercent: random-pair cost = (int)min((costA+costB)*value*0.01, 2147483647.0) with negative inputs clamped to 0 (name from p08 reflection, behavior confirmed here) | confirmed-static |
| 0x150 | array pointer | FamSkillCombos entries stride 0x68: +0 bRandomPair byte, +8 primary ref, +0x30 partner ref, +0x38 partner-present count, +0x58 Weight float, +0x5c WeightScaling byte, +0x60 ChangeCost int | confirmed-static |
| 0x158 | int32 | FamSkillCombos count; 0 disables combo selection branch | confirmed-static |

### BCS_GameManager (live object at BCS_PlayerProgressSubsystem+0x2d0)

- Evidence: 0x144e0c060 init caches GameManager via 0x144e03a70 at subsystem+0x2d0; 0x144e0aec0/0x144e0ab30/0x144df1660/0x144df26b0/0x144df6270 read fields below
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x40 | BCS_DifficultyModifiers (embedded) | Active difficulty modifiers returned by GetActiveDifficultyModifiers 0x144e0ab30 | confirmed-static |
| 0xdc | int32 | Currency/points copied to BCS_PlayerProgressSubsystem+0x238 at init | confirmed-static |
| 0xec | int32 | Overkill threshold (default 10 when GameManager absent, minimum 1) read by IsFamOverkill 0x144df26b0 | confirmed-static |
| 0xf4 | int32 | Int copied to BCS_PlayerProgressSubsystem+0x23c at init; property name unresolved | hypothesis |
| 0x118 | array pointer | GameLevelDatas soft ref entries stride 0x28; resolved by GetGameLevelDataAssetByIndex 0x144e0aec0 (element payload at +8) | confirmed-static |
| 0x120 | int32 | GameLevelDatas count | confirmed-static |
| 0x158 | soft object ref | Soft object resolved via 0x1414ae5b0(&gm+0x158) (retry after clear 0x1414d5a90 at +0x160 when null) and class-validated via 0x1427bf8f0 at init; stored at subsystem+0x2d8 only when nonzero | confirmed-static |
| 0x160 | qword (soft ref payload) | Soft ref payload word tested nonzero to gate GameManager+0x158 resolution; cleared via 0x1414d5a90(&gm+0x160,0,0) before retry | confirmed-static |
| 0x1c0 | array pointer | Fallback FamSkillItemDataAsset soft refs stride 0x28 scanned by SelectorInner when GameLevel missing; class 0x144cfc2d0; count +0x1c8 | confirmed-static |
| 0x1c8 | int32 | Fallback skill ref count | confirmed-static |
| 0x1f8 | int32 | Fam rule gauge max; default 3 when GameManager absent, clamped min 1 | confirmed-static |

### BCS_FamSkillItemDataAsset (fields used by Fam runtime)

- Evidence: 
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x30 | bool/byte | bIsEnabled; selector requires non-zero | confirmed-static |
| 0x34 | int32 | SkillItemID; key for progress rank map and drink matching in eligibility context | confirmed-static |
| 0x48 | byte | FamTrickCategory byte read by pair combiner 0x144dce340 | confirmed-static |
| 0x84 | int32 | Default rank cost threshold value (when +0x98==0) | confirmed-static |
| 0x88 | byte | Percent flag for default threshold; scales by maxAlcohol*0.02*value | confirmed-static |
| 0x90 | int32[4] | Per-rank threshold array pointer/values; count +0x98 | confirmed-static |
| 0x98 | int32 | Threshold array count; nonzero selects array path | confirmed-static |
| 0xa0 | byte | When 1, add maxAlcohol to each array threshold | confirmed-static |
| 0xa8 | array pointer | Skill effect entries stride 0xa8; +0 key byte, +8 payload 0x98B, +0xa0 next int, map metadata +0xe0..+0xf0 | confirmed-static |
| 0xb0 | int32 | Skill effect entry count (hash at +0xdc) | confirmed-static |
| 0x2c8 | TMap | GAS retained-skill-effect map/state keyed during effect application | confirmed-static |
| 0x134 | byte | Minimum required distinct unlocked drinks (eligibility inner count check uses item+0x138? see eligibility record) | hypothesis |
| 0x138 | int32 | Required unlocked drink count for eligibility | confirmed-static |
| 0x140 | array pointer | Required drink soft refs stride 0x28; count +0x148 | confirmed-static |
| 0x148 | int32 | Required drink ref count | confirmed-static |
| 0x150 | int32 | Alcohol-percent threshold compared with cur*100 >= threshold*max | confirmed-static |
| 0x154 | byte | EBCS_FamTrickCategory (0..3) read by cut-in category combiner | confirmed-static |

### BCS_FamTrickCutInDataAsset

- Evidence: 
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x28 | array entries | Lookup entries stride 0x38: +0 key byte (EBCS_FamTrickCutIn), +8..+0x20 16-byte soft path copied via 0x144c88440, +0x30 next int; hash metadata +0x60/+0x68/+0x70 | confirmed-static |
| 0x78 | float | Duration passed to subsystem play helper 0x144d58ca0 | confirmed-static |

### BCS_ChobiFullscreenFlipbookSubsystem (cut-in playback state)

- Evidence: 
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x38 | callback array | Status callback entries 16B; count at +0x40, dispatched by 0x144d59680 | confirmed-static |
| 0x4c | byte | Recursion guard during status dispatch | confirmed-static |
| 0x78 | async handle | Active async preload/play handle canceled via 0x142ec7fe0/0x142ed7f40 | confirmed-static |
| 0x88 | preload object | Owned preload resource for current path (+0x98 string); released via 0x142ed7f40 | confirmed-static |
| 0x118 | int32 | Playback counter/next id; incremented on media/flipbook play | confirmed-static |
| 0x11c | int32 | Current request id | confirmed-static |
| 0x120 | byte | Media playback active flag | confirmed-static |
| 0x121 | byte | Flipbook fast-path playback active flag | confirmed-static |
| 0x122 | byte | Disable playback flag: helper returns false immediately | confirmed-static |
| 0x50 | weak world/camera refs | Bound flipbook world/camera/actor references set by 0x144d59260; cleared by 0x144d58710 | confirmed-static |
| 0xfc | float x4 | Timeline parameters passed to 0x144e566f0 and restored to 1.0f defaults on stop | confirmed-static |

### BCS_DrinkerStatus (at player/character +0x340)

- Evidence: 
- Confidence: `see fields`

| Offset | Type | Meaning | Confidence |
|---|---|---|---|
| 0x120 | byte/flag | IsFamOverkill on the actor status reads byte +0x120: nonzero suppresses the overkill result; on the player status 0x144daa4d0(status) returns the 32-bit overkill value (body undecoded). Exact semantic name unresolved. | partial-static |
| 0x124 | int32 | Current alcohol; eligibility curAlcohol and Femme hook compare | confirmed-static |
| 0x12c | int32 | Max alcohol; eligibility maxAlcohol and Fam alcohol max threshold | confirmed-static |

## 7. Verified constants

| Name | VA | Size | Value | Bytes hex | SHA-256 | Role |
|---|---|---|---|---|---|---|
| float_one | 0x146926338 | 4 | 1.0f | 0000803f | e00e5eb9444182f352323374ef4e08ebcb784725fdd4fd612d7730540b3e0c8c | Weight default / CostAdjust sanitized fallback / BCS_DifficultyModifiers multiplier defaults. |
| float_two | 0x146952df8 | 4 | 2.0f | 00000040 | d88c86f15bbea365d658ad95a81d45367c465f7af6f7264fb077f01747ddc77d | WeightScaling mode 2 return when 2*cur >= max. |
| float_0_02 | 0x146a81350 | 4 | 0.02f | 0ad7a33c | 8b35fe1a9b331dc0217e0419be35288af59676e9c57022a334110ab0e4799df4 | Threshold percent scaling in skill threshold evaluator (0x144dcfc10). |
| float_minus_0_5 | 0x146926430 | 4 | -0.5f | 000000bf | c34fde18c1b8ec18aa9dd952cdbbcce00cf0505358e6cfcce5a6fe795e1d019b | Threshold/rank and CostAdjust rounding helper constant. |
| double_0_5 | 0x146926380 | 8 | 0.5 | 000000000000e03f | 4cfa5b42ca669328764e67cd9a34bb8f90b16ed7ca8d85e8443783d7ccce15ed | Half-unit bias in integer doubling/floor patterns (e.g. GetCurrentFamAlcoholMax cvtsd2si formula). |
| double_int_max | 0x14695a190 | 8 | 2147483647.0 | 0000c0ffffffdf41 | d31fd89040be33e989108350841a8f9f32d17dcb74dd708fa0303f4aaa5c1b5a | CostAdjust and random-pair cost result upper bound. |
| float_minus_1 | 0x14693de90 | 4 | -1.0f | 000080bf | c68830a25204a09f8e77aada6bc5807f607cccaaa0ebb2a7122d317584478a8b | Script delay helper default/parameter constant. |
| default_difficulty_modifiers_object | 0x14874f600 | 256 |  | 0000000000000000000000000000000000000000000000000000000000000000… | ceb1bdb6daac67b05c69a0518bafcff5282ebba077cc3a3515d5cd9ae0d2fe61 | Static default BCS_DifficultyModifiers object returned by 0x144de61c0 (TLS-guarded) when no live GameManager difficulty modifiers are active. |

## 8. b17 check mapping (133 checks)

Every check id emitted by `tools/gameplay/fam_b17_probe.py` is assigned to exactly one category below; the verifier reruns the live b17 probe and requires exact coverage of all 133 ids.

| Category | Checks | Exe functions |
|---|---|---|
| native | 34 | 0x14447e970 `cond.base.ctor`, 0x144ce1ef0 `cond.chobi.ctor`, 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91800 `cond.cutin.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x144d91840 `cond.cutin.eval`, 0x144dce340 `trick.combine_category`, 0x144d61630 `cmp.i64`, 0x14448d300 `cmp.i32`, 0x144e0b900 `level.table_level_getter` |
| manifest | 3 | — |
| cs_event_060_00 | 6 | 0x144d90f80 `demo.guard` |
| cs_event_060_01 | 2 | — |
| cutin | 7 | 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x144d91800 `cond.cutin.ctor`, 0x144d91840 `cond.cutin.eval`, 0x144d812a0 `cmd.movie.exec`, 0x144d6a3b0 `cmd.pfa.exec` |
| curves | 33 | — |
| bindings | 34 | 0x144d812a0 `cmd.movie.exec`, 0x144d6bde0 `cmd.flipbook.exec`, 0x144cf5940 `flipbook.play_virtual`, 0x144d58ca0 `cutin.play_entry` |
| chooser | 10 | — |
| schema | 4 | 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91800 `cond.cutin.ctor` |

### b17 category `native` (34 checks)

Native condition defaults and evaluations are confirmed from exe; b17's native.* checks verify these byte-level facts. All referenced VAs are function anchors verified by the probe.

**Exe functions:**

- `0x14447e970` — CBS_Condition base constructor: base ctor call 0x1414e9bf0, vtable 0x147565030, bNegate +0x28=0, ActiveInstance +0x2c=0 (0x14447e970 `cond.base.ctor`)
- `0x144ce1ef0` — BCS_ChobiCondition constructor: calls CBS_Condition, vtable 0x147894038 (0x144ce1ef0 `cond.chobi.ctor`)
- `0x144d916e0` — BCS_ChobiCondition_FamTableLevel constructor: calls 0x1414f2300 + BCS_ChobiCondition; vtable 0x1478987d0; Op +0x38=0 Equal; Value +0x3c=1 (0x144d916e0 `cond.tablelevel.ctor`)
- `0x144d91800` — BCS_ChobiCondition_FamTrickCutIn constructor: vtable 0x147898ac8; Op +0x38=0 Equal; Value +0x39=0 None (0x144d91800 `cond.cutin.ctor`)
- `0x144d91720` — FamTableLevel evaluator: subsystem 0x144cfba40, getter 0x144e0b900 -> edx, Op +0x38, Value +0x3c, tail 0x14448d300 i32 compare (0x144d91720 `cond.tablelevel.eval`)
- `0x144d91840` — FamTrickCutIn evaluator: 0x144df0ed0 active list, 0x144dce340 category, Op +0x38, Value +0x39, tail 0x144d61630 i64 compare (0x144d91840 `cond.cutin.eval`)
- `0x144dce340` — Pair combiner from up to 2 item category bytes at +0x154; outputs EBCS_FamTrickCutIn 0..9 (special-cases two category-0 items to 0) (0x144dce340 `trick.combine_category`)
- `0x144d61630` — compare_i64(Op ecx, lhs rdx, rhs r8): jump table cases 0..5; out-of-range false (0x144d61630 `cmp.i64`)
- `0x14448d300` — compare_i32(Op ecx, lhs edx, rhs r8d): jump table cases 0..5; out-of-range false (0x14448d300 `cmp.i32`)
- `0x144e0b900` — ResolveCurrentFamTableLevel consumed by FamTableLevel evaluator: unless DemoBuild/GameManager/guard fail (gm=[this+0x2d0], [gm+0x120]>1, [this+0x19c]==[gm+0x120]) and round+1 != [this+0x1dc], returns 4 when current GameLevel round entry InternalLevel >=2 and > subsystem+0x1d8; otherwise tail-calls GetCurrentFamTableLevel 0x144e0add0 (0x144e0b900 `level.table_level_getter`)

**Check ids:**

- `native.cbs_condition_ctor.base_call`
- `native.cbs_condition_ctor.vtable`
- `native.cbs_condition_ctor.bNegate_zero`
- `native.cbs_condition_ctor.active_instance_zero`
- `native.bcs_condition_ctor.calls_cbs_condition`
- `native.bcs_condition_ctor.vtable`
- `native.fam_table_level_ctor.base_setup`
- `native.fam_table_level_ctor.base_ctor`
- `native.fam_table_level_ctor.vtable`
- `native.fam_table_level_ctor.op_default_zero`
- `native.fam_table_level_ctor.value_default_one`
- `native.fam_trick_cutin_ctor.base_setup`
- `native.fam_trick_cutin_ctor.base_ctor`
- `native.fam_trick_cutin_ctor.vtable`
- `native.fam_trick_cutin_ctor.op_and_value_default_zero`
- `native.fam_table_level_eval.vtable_slot`
- `native.fam_table_level_eval.reads_0x228`
- `native.fam_table_level_eval.calls_level_getter`
- `native.fam_table_level_eval.loads_op_byte`
- `native.fam_table_level_eval.loads_value_dword`
- `native.fam_table_level_eval.jumps_to_comparator`
- `native.fam_trick_cutin_eval.calls_helper_0x144dce340`
- `native.fam_trick_cutin_eval.calls_0x144df0ed0`
- `native.fam_trick_cutin_eval.loads_op_byte_twice`
- `native.fam_trick_cutin_eval.loads_value_byte_twice`
- `native.fam_trick_cutin_eval.jumps_to_comparator`
- `native.trick_pair_combiner.reads_0x154`
- `native.trick_pair_combiner.limits_to_two`
- `native.trick_pair_combiner.all_constant_return_values`
- `native.trick_pair_combiner.returns_7_8`
- `native.cmp64.cases`
- `native.cmp64.out_of_range_false`
- `native.cmp32.cases`
- `native.cmp32.out_of_range_false`

### b17 category `manifest` (3 checks)

Schema/validation consistency checks over the cooked-data inventories; no exe code involved. p43 cross-references these inventories to runtime functions via manifest_trigger_mapping and manifest_gap_crossref.

**Data references:**

- `analysis/gameplay/fam_animations.json schema dgps4.fam-animations.v1 generator 1.1.0 validation 604/604`
- `analysis/gameplay/fam_runtime_manifest.json schema dgps4.fam-runtime.v1`

**Check ids:**

- `manifest.schema`
- `manifest.generator_version`
- `manifest.validation_ok`

### b17 category `cs_event_060_00` (6 checks)

Dead cooked-script target: 0 hits in IoStore (4,201 packages), pak (4,633 rows), decoded scripts (126 assets). The sole RunScript export 44 lives in CS_Serach_ConfirmFinishSearch under a DemoBuild+HasKey case that can never execute in the shipping build (guard always false). No native function can execute this reference; it is absent data, not a missing port feature.

**Exe functions:**

- `0x144d90f80` — DemoBuild guard: jmp 0x144480680 (xor al,al; ret) -> always false, making the DemoBuild+HasKey case that references CS_EVENT_060_00 unreachable (0x144d90f80 `demo.guard`)

**Check ids:**

- `cs_event_060_00.iostore_package_absent`
- `cs_event_060_00.pak_entry_absent`
- `cs_event_060_00.decoded_asset_absent`
- `cs_event_060_00.only_dangling_reference_asset`
- `cs_event_060_00.dangling_runscript_export`
- `cs_event_060_00.manifest_unresolved_targets`

### b17 category `cs_event_060_01` (2 checks)

Contrast case confirming the event-script inventory can see sibling script CS_EVENT_060_01; the absence of CS_EVENT_060_00 is real rather than an extraction miss.

**Data references:**

- `analysis/iostore/packages.jsonl contains CS_EVENT_060_01`
- `analysis/gameplay/event_scripts_decoded.json contains CS_EVENT_060_01`
- `referenced by CS_EVENT_070_00 export 43`

**Check ids:**

- `cs_event_060_01.iostore_package_present`
- `cs_event_060_01.decoded_asset_present`

### b17 category `cutin` (7 checks)

Serialized command-tree checks are anchored to the native constructor defaults/evaluators that give them meaning. Branch dispatch itself (If/Else/Switch execution order) lives in the script VM/Blueprint layer and remains inferred (gap 0/7); command implementations are decoded in this JSON.

**Exe functions:**

- `0x144d916e0` — FamTableLevel ctor supplies default Op=Equal for the trailing If that serializes only Value=4 (0x144d916e0 `cond.tablelevel.ctor`)
- `0x144d91720` — FamTableLevel evaluator runs the ==4 predicate (0x144d91720 `cond.tablelevel.eval`)
- `0x144d91800` — FamTrickCutIn ctor supplies default Op=Equal, Value=None for the entry If with no serialized properties (0x144d91800 `cond.cutin.ctor`)
- `0x144d91840` — FamTrickCutIn evaluator runs computed_trick == None; False routes to Else switch / PlayFamTrickCutIn (0x144d91840 `cond.cutin.eval`)
- `0x144d812a0` — PlayFullscreenMovie Execute handles ThenCommands movie T_FAM_RULE_CUTIN (0x144d812a0 `cmd.movie.exec`)
- `0x144d6a3b0` — PlayFamAnim Execute handles trailing animation DA_FamAnim_Idle_C_06_Loop (0x144d6a3b0 `cmd.pfa.exec`)

**Check ids:**

- `cutin.entry_if_class`
- `cutin.entry_then_movie`
- `cutin.entry_else_switch_before_trick`
- `cutin.switch_case_conditions`
- `cutin.combo_explicit_condition`
- `cutin.trailing_condition_serialized`
- `cutin.trailing_then_anim`

### b17 category `curves` (33 checks)

Data-only curve inventory checks. No anchored exe function samples these curves; curve evaluation and BP timeline sampling remain an explicit blocker (manifest gap 11).

**Data references:**

- `analysis/gameplay/fam_animations.json playback.curve_vectors (6 curve assets, 13 FRichCurveKey records)`
- `cooked curve assets CurveFloat_GlassMoveToCenter, CurveFloat_WaitSelectedGlass_EmissivePlane, CurveFloat_WinItemDrop, CurveVector_CameraOffset_Drink, CurveVector_FamAnim_DrinkStrong, CurveVector_FamAnim_Idle_C_01`

**Check ids:**

- `curves.asset_count`
- `curves.assets_len`
- `curves.CurveFloat_GlassMoveToCenter.keys`
- `curves.CurveFloat_GlassMoveToCenter.manifest_present`
- `curves.CurveFloat_GlassMoveToCenter.manifest_package_path`
- `curves.CurveFloat_GlassMoveToCenter.manifest_curve_property`
- `curves.CurveFloat_GlassMoveToCenter.manifest_keys`
- `curves.CurveFloat_WaitSelectedGlass_EmissivePlane.keys`
- `curves.CurveFloat_WaitSelectedGlass_EmissivePlane.manifest_present`
- `curves.CurveFloat_WaitSelectedGlass_EmissivePlane.manifest_package_path`
- `curves.CurveFloat_WaitSelectedGlass_EmissivePlane.manifest_curve_property`
- `curves.CurveFloat_WaitSelectedGlass_EmissivePlane.manifest_keys`
- `curves.CurveFloat_WinItemDrop.keys`
- `curves.CurveFloat_WinItemDrop.manifest_present`
- `curves.CurveFloat_WinItemDrop.manifest_package_path`
- `curves.CurveFloat_WinItemDrop.manifest_curve_property`
- `curves.CurveFloat_WinItemDrop.manifest_keys`
- `curves.CurveVector_CameraOffset_Drink.keys`
- `curves.CurveVector_CameraOffset_Drink.manifest_present`
- `curves.CurveVector_CameraOffset_Drink.manifest_package_path`
- `curves.CurveVector_CameraOffset_Drink.manifest_curve_property`
- `curves.CurveVector_CameraOffset_Drink.manifest_keys`
- `curves.CurveVector_FamAnim_DrinkStrong.keys`
- `curves.CurveVector_FamAnim_DrinkStrong.manifest_present`
- `curves.CurveVector_FamAnim_DrinkStrong.manifest_package_path`
- `curves.CurveVector_FamAnim_DrinkStrong.manifest_curve_property`
- `curves.CurveVector_FamAnim_DrinkStrong.manifest_keys`
- `curves.CurveVector_FamAnim_Idle_C_01.keys`
- `curves.CurveVector_FamAnim_Idle_C_01.manifest_present`
- `curves.CurveVector_FamAnim_Idle_C_01.manifest_package_path`
- `curves.CurveVector_FamAnim_Idle_C_01.manifest_curve_property`
- `curves.CurveVector_FamAnim_Idle_C_01.manifest_keys`
- `curves.manifest_key_set`

### b17 category `bindings` (34 checks)

Media/flipbook/audio binding checks are cooked-data/package inventories. Their exe consumers are the playback command entry points and subsystem dispatcher above. MediaPlayer/PaperZD engine behavior and audio SoundCue->payload/voice selection remain inferred/undecoded (gaps 1,3,14).

**Exe functions:**

- `0x144d812a0` — PlayFullscreenMovie Execute: media-backed animation/movie request path (0x144d812a0 `cmd.movie.exec`)
- `0x144d6bde0` — PlayFamFlipbook Execute: flipbook asset path (0x144d6bde0 `cmd.flipbook.exec`)
- `0x144cf5940` — Flipbook virtual dispatcher [actor vt+0x250] (0x144cf5940 `flipbook.play_virtual`)
- `0x144d58ca0` — Fullscreen flipbook subsystem play entry: media vs flipbook branch (0x144d58ca0 `cutin.play_entry`)

**Check ids:**

- `bindings.media_sources`
- `bindings.movies`
- `bindings.movies_matched`
- `bindings.media_shared_da_count`
- `bindings.media_unique_sources`
- `bindings.media_unreferenced_by_da`
- `bindings.cutin_movie_script_reference`
- `bindings.typeb_source`
- `bindings.typeb_filename`
- `bindings.typeb_file_path`
- `bindings.typeb_virtual_path_matches`
- `bindings.typeb_stem_mismatch`
- `bindings.typeb_das`
- `bindings.typeb_sha_matches_video_manifest`
- `bindings.typeb_ucas_ref_path`
- `bindings.flipbook_total`
- `bindings.flipbook_by_area`
- `bindings.flipbook_das`
- `bindings.flipbook_unique_refs`
- `bindings.flipbook_all_refs_resolve`
- `bindings.idle_c_06_loop_backend`
- `bindings.idle_c_06_loop_media_source`
- `bindings.idle_c_06_loop_loop`
- `bindings.idle_c_06_loop_media_frames`
- `bindings.idle_c_06_loop_duration`
- `bindings.idle_c_02_backend`
- `bindings.idle_c_02_flipbook`
- `bindings.idle_c_02_frames`
- `bindings.idle_c_02_duration`
- `bindings.audio_total`
- `bindings.audio_folders`
- `bindings.audio_se_refs`
- `bindings.audio_se_unreferenced`
- `bindings.audio_voice_direct_playse`

### b17 category `chooser` (10 checks)

Chooser row evaluation is a host reimplementation verified against 143 vectors, not an exe function. No native chooser evaluator VA is anchored; execution inside the PS4 sequence runtime remains a parity gap (manifest gaps 2,15).

**Data references:**

- `tools/gameplay/fam_chooser_eval.py sha256 73fc701c6e84570ab7f4cc18f9a2198b43cf8659a95f82aaf722e707f35adf48 (143/143 self-test cases; V3 124, Demo 19)`
- `CT_MovieSource_Fam_V3 / CT_MovieSource_Fam_V3_Demo tables from fam_animations.json`

**Check ids:**

- `chooser.eval_self_test_cases`
- `chooser.eval_self_test_failed`
- `chooser.eval_exact_only_mismatches`
- `chooser.eval_by_table_v3`
- `chooser.eval_by_table_demo`
- `chooser.v3_root_rows`
- `chooser.demo_root_rows`
- `chooser.v3_idle_rows`
- `chooser.demo_idle_rows`
- `chooser.samples`

### b17 category `schema` (4 checks)

Enum/property schema checks derived from cooked reflection data and confirmed by the native constructors' field writes.

**Exe functions:**

- `0x144d916e0` — FamTableLevel property layout/defaults: Op +0x38, Value +0x3c, bNegate +0x28, ActiveInstance +0x2c (0x144d916e0 `cond.tablelevel.ctor`)
- `0x144d91800` — FamTrickCutIn property layout/defaults: Op +0x38, Value +0x39, bNegate +0x28, ActiveInstance +0x2c (0x144d91800 `cond.cutin.ctor`)

**Check ids:**

- `schema.ECBS_CompareOp`
- `schema.EBCS_FamTrickCutIn`
- `schema.FamTableLevel_properties`
- `schema.FamTrickCutIn_properties`


## 9. `fam_runtime_manifest.json` flow/trigger mapping

`fam_runtime_manifest.json` (`dgps4.fam-runtime.v1`, sha-pinned by the verifier) has no top-level `triggers` key; the table and records below map its actual flow-bearing sections.

| Manifest path | Status | Value (compact) | Exe functions |
|---|---|---|---|
| (top-level) triggers | absent | — | — |
| trick.flow_script | command_implementations_confirmed_static | "CS_Battle_FamRule_CutIn command tree (CS_* script package)" | 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144d812a0 `cmd.movie.exec`, 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6bde0 `cmd.flipbook.exec` |
| trick.entry_wait_seconds | native_delay_primitive_decoded_script_usage_inferred | 0.33 | 0x144d563d0 `cmd.delay` |
| trick.fullscreen_movie | partial_engine_helper | "T_FAM_RULE_CUTIN" | 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper` |
| trick.fullscreen_chroma_key | parameter_consumer_not_decoded | true | 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper` |
| trick.fullscreen_wait | decoded_static | false | 0x144d812a0 `cmd.movie.exec`, 0x144d80150 `movie.register_cb`, 0x144d81550 `cmd.movie.done_cb`, 0x144d563d0 `cmd.delay` |
| trick.single_sounds | data_only_script_layer | {"Bottle":"FemmeTrick_Bottle","Rule":"FemmeTrick_Rule","Card":"FemmeTrick_Card"} | — |
| trick.combo_threshold / combo_threshold_op | decoded_static | {"threshold":4,"op":"ECBS_CompareOp::GreaterOrEqual"} | 0x144d91720 `cond.tablelevel.eval`, 0x14448d300 `cmp.i32`, 0x144e0b900 `level.table_level_getter`, 0x144d916e0 `cond.tablelevel.ctor` |
| trick.combo_then_sound / combo_else_sound | predicate_decoded_audio_data_only | {"then":"FemmeTrick_Combo2","else":"FemmeTrick_Combo1"} | 0x144d91720 `cond.tablelevel.eval`, 0x14448d300 `cmp.i32` |
| trick.trailing_level_value / trailing_op_present | decoded_static | {"value":4,"op_present":false,"resolved_op":"Equal(0)"} | 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x144e0b900 `level.table_level_getter`, 0x14448d300 `cmp.i32` |
| trick.trailing_animation | decoded_static_helper_partial | "DA_FamAnim_Idle_C_06_Loop" | 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6a180 `cmd.pfa.slot85`, 0x144d6a1e0 `cmd.pfa.cleanup`, 0x144cdbb40 `cmd.pfa.handler_finished`, 0x144cdbd60 `cmd.pfa.handler_played` |
| trick.cutins | decoded_static_engine_async_partial | "9 cut-in entries in DA_FamTrickCutIn; each 42 frames @24 fps = 1.75 s" | 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144df0ed0 `cmd.active_skills`, 0x144df1ad0 `cmd.pending_pair`, 0x144dce340 `trick.combine_category`, 0x144dce450 `trick.lookup_cutin`, 0x144d58ca0 `cutin.play_entry`, 0x144d59260 `cutin.flipbook_start`, 0x144d58710 `cutin.stop`, 0x144d59680 `cutin.status_dispatch` |
| trick.skill_items | decoded_static | "19 FamSkillItemDataAsset entries referenced by trick/switching" | 0x144df6270 `sel.inner`, 0x144dcda50 `elig.outer`, 0x144df17e0 `sub.get_state`, 0x144de6360 `sel.membership`, 0x144dce0f0 `elig.inner`, 0x144df35a0 `sel.combo`, 0x144df3e30 `sel.weighted_pick`, 0x144deb9c0 `apply.entry`, 0x144deb9f0 `apply.combo` |
| trick.deck | data_blocker_confirmed | {"name":"DA_FamSkillItem_Deck","slot_count":20,"populated_slot_count":0} | 0x144df6270 `sel.inner`, 0x144de6b00 `level.round_entry`, 0x144e06b10 `sub.enabled_cache` |
| trick.branch_note / trailing_condition_note | predicates_decoded_caller_trace_pending | "Entry If defaults -> no-trick movie branch vs in-scene cut-in; trailing ==4 -> idle loop" | 0x144d91800 `cond.cutin.ctor`, 0x144d91840 `cond.cutin.eval`, 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval` |
| animations[] (72 DAs: 62 media, 10 flipbook; phase, backend, loop, duration, modifiers) | command_entrypoints_decoded_engine_loop_unresolved | "Inventory with per-asset backend/media_source/flipbook/loop/modifiers" | 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6bde0 `cmd.flipbook.exec`, 0x144cf5940 `flipbook.play_virtual`, 0x144d812a0 `cmd.movie.exec`, 0x144d58ca0 `cutin.play_entry` |
| characters (rig, transforms, mouth table, alcohol_max=15, level_up_threshold=5, offset max=2, media_players) | partial_consumer_fields_decoded_rig_lipsync_unresolved | "Serialized defaults in manifest.characters" | 0x144df26b0 `femme.overkill`, 0x144dd55f0 `femme.hook1`, 0x144dcda50 `elig.outer`, 0x144df0df0 `cost.alcohol_max` |
| media_sources[] (54 movies: dimensions, fps, frame_count, hashes, audio streams) | engine_playback_partial | "Movie inventory incl. T_FAM_RULE_CUTIN 1920x1080 @24fps 42 frames 1.749958s" | 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper` |
| flipbooks[] (30 flipbooks: area, fps, num_frames, sprites, runs) | partial_engine_flipbook_rendering | "Flipbook inventory; e.g. Idle_C_02 duration/data" | 0x144d6bde0 `cmd.flipbook.exec`, 0x144d6bd30 `flipbook.resolve_asset`, 0x144cf5940 `flipbook.play_virtual`, 0x144d59260 `cutin.flipbook_start` |
| chooser (CT_MovieSource_Fam_V3 / _Demo, fallback DA_FamAnim_Idle_A_00, phase_mapping) | host_tool_only | "2 chooser tables, row/column rule data" | — |

### `(top-level) triggers`

- Present: `False` — analysis/gameplay/fam_runtime_manifest.json has no top-level 'triggers' key. The brief's 'flow/trigger fields' are interpreted as the manifest's actual flow-bearing sections: trick (flow_script, entry_wait_seconds, fullscreen_*, combo_*, trailing_*, cutins, skill_items, deck), animations, characters, media_sources, flipbooks and chooser. All are mapped below; nothing is invented for a missing key.
- Status: ``
- Exe functions: —
- Interpretation: 

### `trick.flow_script`

- Value: `"CS_Battle_FamRule_CutIn command tree (CS_* script package)"`
- Status: `command_implementations_confirmed_static`
- Exe functions: 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144d812a0 `cmd.movie.exec`, 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6bde0 `cmd.flipbook.exec`
- Interpretation: The script tree dispatches command exports; each command class is implemented by the registered native command whose Execute slot (vtable slot 84) is listed above. Script VM/branch execution itself is not a single anchored function here.

### `trick.entry_wait_seconds`

- Value: `0.33`
- Status: `native_delay_primitive_decoded_script_usage_inferred`
- Exe functions: 0x144d563d0 `cmd.delay`
- Interpretation: Command delay scheduling helper 0x144d563d0(cmd, seconds) is the native timing primitive used by PlayFamAnim (delay [+0xac] plus optional [+0xb0]) and PlayFullscreenMovie ([+0xac] default 15.0f). Whether the 0.33 s entry wait is implemented via this helper or the BP/script graph is not directly proven because the tree has no serialized wait field on PlayFamTrickCutIn; treat 0.33 as script/BP-level timing (gap 0/7/19), with 0x144d563d0 as the native delay primitive.

### `trick.fullscreen_movie`

- Value: `"T_FAM_RULE_CUTIN"`
- Status: `partial_engine_helper`
- Exe functions: 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper`
- Interpretation: ThenCommands of the entry If calls PlayFullscreenMovie command (Execute 0x144d812a0) with media asset request; 0x144d812a0 resolves the asset, calls subsystem play helper 0x144d5a180 and schedules optional wait callback. 0x144d5a180 internals are partial.

### `trick.fullscreen_chroma_key`

- Value: `true`
- Status: `parameter_consumer_not_decoded`
- Exe functions: 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper`
- Interpretation: Chroma-key rendering parameter belongs to media playback/rendering inside 0x144d5a180 and MediaPlayer plugin; the request passes command flags/bytes (+0xa9, +0xaa) but the chroma-key field consumer was not isolated. Engine/PS4 rendering remains inferred (gap 1/13).

### `trick.fullscreen_wait`

- Value: `false`
- Status: `decoded_static`
- Exe functions: 0x144d812a0 `cmd.movie.exec`, 0x144d80150 `movie.register_cb`, 0x144d81550 `cmd.movie.done_cb`, 0x144d563d0 `cmd.delay`
- Interpretation: PlayFullscreenMovie ctor defaults word +0xa8=1 (+0xa8 wait, +0xa9 flag, +0xaa flag, +0xac=15.0f delay), but the cooked trick request sets wait=false; Execute only creates the script wait task / completion callback when [+0xa8]!=0 or [+0xa9]!=0. With wait=false and [+0xa9]=0 the native wait/callback branch is skipped.

### `trick.single_sounds`

- Value: `{"Bottle":"FemmeTrick_Bottle","Rule":"FemmeTrick_Rule","Card":"FemmeTrick_Card"}`
- Status: `data_only_script_layer`
- Exe functions: —
- Interpretation: PlaySE/sound-cue selection is serialized in the switch cases for computed trick values Bottle(1), Rule(2), Card(3). No native SoundCue selection function was anchored; audio payload/voice selection is an explicit gap (3/14).

### `trick.combo_threshold / combo_threshold_op`

- Value: `{"threshold":4,"op":"ECBS_CompareOp::GreaterOrEqual"}`
- Status: `decoded_static`
- Exe functions: 0x144d91720 `cond.tablelevel.eval`, 0x14448d300 `cmp.i32`, 0x144e0b900 `level.table_level_getter`, 0x144d916e0 `cond.tablelevel.ctor`
- Interpretation: Nested If condition BCS_ChobiCondition_FamTableLevel with Value=4, Op=GreaterOrEqual(5) is evaluated by 0x144d91720: getter 0x144e0b900 returns current FamTableLevel (GameManager [this+0x2d0] with [gm+0x120]>1 and [this+0x19c]==[gm+0x120], round-entry check then tail to 0x144e0add0), tail 0x14448d300 compares level >= 4.

### `trick.combo_then_sound / combo_else_sound`

- Value: `{"then":"FemmeTrick_Combo2","else":"FemmeTrick_Combo1"}`
- Status: `predicate_decoded_audio_data_only`
- Exe functions: 0x144d91720 `cond.tablelevel.eval`, 0x14448d300 `cmp.i32`
- Interpretation: Branch predicate mapped to native comparator; the audio cue selection branch is script data and payloads are absent (gaps 3/14).

### `trick.trailing_level_value / trailing_op_present`

- Value: `{"value":4,"op_present":false,"resolved_op":"Equal(0)"}`
- Status: `decoded_static`
- Exe functions: 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x144e0b900 `level.table_level_getter`, 0x14448d300 `cmp.i32`
- Interpretation: FamTableLevel constructor default Op byte +0x38 = 0 (Equal); with serialized Value=4 the trailing If predicate is current_table_level == 4. Evaluator 0x144d91720 + getter 0x144e0b900 (GameManager guard [this+0x2d0]/[gm+0x120], tail 0x144e0add0) + 32-bit comparator 0x14448d300 execute it.

### `trick.trailing_animation`

- Value: `"DA_FamAnim_Idle_C_06_Loop"`
- Status: `decoded_static_helper_partial`
- Exe functions: 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6a180 `cmd.pfa.slot85`, 0x144d6a1e0 `cmd.pfa.cleanup`, 0x144cdbb40 `cmd.pfa.handler_finished`, 0x144cdbd60 `cmd.pfa.handler_played`
- Interpretation: ThenCommands PlayFamAnim resolves BCS_FamAnimationDataAsset and starts playback via 0x144daf620, stores handle +0xb8, binds HandlePlayed/HandleFinished, schedules delay; cancel/cleanup slot85 0x144d6a180 and 0x144d6a1e0 decoded.

### `trick.cutins`

- Value: `"9 cut-in entries in DA_FamTrickCutIn; each 42 frames @24 fps = 1.75 s"`
- Status: `decoded_static_engine_async_partial`
- Exe functions: 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144df0ed0 `cmd.active_skills`, 0x144df1ad0 `cmd.pending_pair`, 0x144dce340 `trick.combine_category`, 0x144dce450 `trick.lookup_cutin`, 0x144d58ca0 `cutin.play_entry`, 0x144d59260 `cutin.flipbook_start`, 0x144d58710 `cutin.stop`, 0x144d59680 `cutin.status_dispatch`
- Interpretation: PlayFamTrickCutIn/PreloadFamTrickCutIn resolve the cut-in data asset, compute category from active/pending skills (pair combiner 0x144dce340), look up payload in the asset hash map (0x144dce450), then play/preload via BCS_ChobiFullscreenFlipbookSubsystem helper 0x144d58ca0. Flipbook fast path 0x144d59260 / stop 0x144d58710 / status 0x144d59680 decoded; async preload 0x144d580a0 partial.

### `trick.skill_items`

- Value: `"19 FamSkillItemDataAsset entries referenced by trick/switching"`
- Status: `decoded_static`
- Exe functions: 0x144df6270 `sel.inner`, 0x144dcda50 `elig.outer`, 0x144df17e0 `sub.get_state`, 0x144de6360 `sel.membership`, 0x144dce0f0 `elig.inner`, 0x144df35a0 `sel.combo`, 0x144df3e30 `sel.weighted_pick`, 0x144deb9c0 `apply.entry`, 0x144deb9f0 `apply.combo`
- Interpretation: Skill eligibility/selection/apply are decoded across selector (0x144df6270), combo selector (0x144df35a0), weighted pick (0x144df3e30), apply chain (0x144deb9c0/0x144deb9f0) and disabled guard [item+0x30]!=0.

### `trick.deck`

- Value: `{"name":"DA_FamSkillItem_Deck","slot_count":20,"populated_slot_count":0}`
- Status: `data_blocker_confirmed`
- Exe functions: 0x144df6270 `sel.inner`, 0x144de6b00 `level.round_entry`, 0x144e06b10 `sub.enabled_cache`
- Interpretation: Selector iterates GameLevel FamSkillItems pools (+0x138 ptr / +0x140 count) and, when no GameLevel is available, the GameManager ([subsystem+0x2d0]) fallback array +0x1c0/+0x1c8, not DA_FamSkillItem_Deck. Empty deck composition remains a data blocker (gap 4/16).

### `trick.branch_note / trailing_condition_note`

- Value: `"Entry If defaults -> no-trick movie branch vs in-scene cut-in; trailing ==4 -> idle loop"`
- Status: `predicates_decoded_caller_trace_pending`
- Exe functions: 0x144d91800 `cond.cutin.ctor`, 0x144d91840 `cond.cutin.eval`, 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`
- Interpretation: Native default/evaluator evidence confirms the branch predicates; runtime callers that compute the trick enum and table level are still not traced end-to-end (gap 5/8/9).

### `animations[] (72 DAs: 62 media, 10 flipbook; phase, backend, loop, duration, modifiers)`

- Value: `"Inventory with per-asset backend/media_source/flipbook/loop/modifiers"`
- Status: `command_entrypoints_decoded_engine_loop_unresolved`
- Exe functions: 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6bde0 `cmd.flipbook.exec`, 0x144cf5940 `flipbook.play_virtual`, 0x144d812a0 `cmd.movie.exec`, 0x144d58ca0 `cutin.play_entry`
- Interpretation: Animation requests map to PlayFamAnim (0x144d6a3b0, media/animation data asset) and PlayFamFlipbook (0x144d6bde0 -> virtual dispatcher 0x144cf5940) command implementations. Loop=UseMediaPlayerSetting default false is not read by these commands; playback loop semantics live in the animation object/MediaPlayer and remain unresolved (gap 10).

### `characters (rig, transforms, mouth table, alcohol_max=15, level_up_threshold=5, offset max=2, media_players)`

- Value: `"Serialized defaults in manifest.characters"`
- Status: `partial_consumer_fields_decoded_rig_lipsync_unresolved`
- Exe functions: 0x144df26b0 `femme.overkill`, 0x144dd55f0 `femme.hook1`, 0x144dcda50 `elig.outer`, 0x144df0df0 `cost.alcohol_max`
- Interpretation: DrinkerStatus alcohol fields +0x124 (current) and +0x12c (max) are consumed by IsEligible 0x144dcda50, Femme hook 0x144dd55f0 and IsFamOverkill 0x144df26b0. Rig transforms, mouth-table lip sync and DrinkerStatus transitions remain serialized defaults only (gap 17).

### `media_sources[] (54 movies: dimensions, fps, frame_count, hashes, audio streams)`

- Value: `"Movie inventory incl. T_FAM_RULE_CUTIN 1920x1080 @24fps 42 frames 1.749958s"`
- Status: `engine_playback_partial`
- Exe functions: 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper`
- Interpretation: Media assets are requested through PlayFullscreenMovie Execute 0x144d812a0; decode/playback is delegated to subsystem helper 0x144d5a180 + MediaPlayer engine (partial/inferred).

### `flipbooks[] (30 flipbooks: area, fps, num_frames, sprites, runs)`

- Value: `"Flipbook inventory; e.g. Idle_C_02 duration/data"`
- Status: `partial_engine_flipbook_rendering`
- Exe functions: 0x144d6bde0 `cmd.flipbook.exec`, 0x144d6bd30 `flipbook.resolve_asset`, 0x144cf5940 `flipbook.play_virtual`, 0x144d59260 `cutin.flipbook_start`
- Interpretation: Flipbook command resolves UPaperFlipbook assets and forwards to actor virtual dispatcher; subsystem fast path 0x144d59260 binds timeline/delegates. Sprite pixel payloads are external (gap 12).

### `chooser (CT_MovieSource_Fam_V3 / _Demo, fallback DA_FamAnim_Idle_A_00, phase_mapping)`

- Value: `"2 chooser tables, row/column rule data"`
- Status: `host_tool_only`
- Exe functions: —
- Interpretation: Chooser evaluation is implemented only in tools/gameplay/fam_chooser_eval.py (143/143 self-test); no native exe evaluator VA is anchored in this task. Runtime integration/parity remains open (gaps 2/15).

## 10. Manifest 20-gap cross-reference

| # | p59 classification | p59 status | p43 status | Resolved-by | Blockers |
|---|---|---|---|---|---|
| 0 | runtime_behavior_inferred | serialized_defaults_confirmed_bytecode_undecoded | partially_addressed_condition_native_defaults_and_command_handlers_decoded_callers_still_undecoded | 9 | blueprint_bytecode |
| 1 | engine_behavior_inferred | data_contract_known_engine_execution_pending | partially_addressed_command_entrypoints_and_subsystem_dispatch_decoded_engine_internals_partial | 7 | engine_runtime_parity, cutin_engine_helpers_partial, flipbook_virtual_dispatch |
| 2 | reimplemented_data_driven_self_tested | host_evaluator_self_tested_runtime_integration_pending | unchanged_no_native_evaluator_anchored | 0 | engine_runtime_parity |
| 3 | payload_not_extracted | metadata_confirmed_payload_and_voice_selection_pending | partially_addressed_novoice_command_fields_and_hooks_decoded_voice_selection_and_payload_still_pending | 6 | audio_payloads_and_voice_selection, command_flag_semantics |
| 4 | blocked_missing_runtime_data | blocked_cooked_asset_empty | confirmed_selector_pools_not_deck_asset_runtime_composition_still_missing | 4 | deck_runtime_composition |
| 5 | partially_resolved_contract | inputs_identified_caller_trace_pending | partially_addressed_input_computation_functions_decoded_callers_not_all_traced | 8 | cutin_runtime_inputs_callers |
| 6 | dead_reference_confirmed | resolved_unreachable_dead_reference | confirmed_dead_reference_and_demobuild_guard | 2 | — |
| 7 | runtime_behavior_inferred | flow_data_known_bytecode_undecoded | partially_addressed_native_command_implementations_decoded_branch_ordering_still_inferred | 8 | blueprint_bytecode, cutin_runtime_inputs_callers |
| 8 | resolved_native_default | resolved_native_default | native_default_and_both_branch_commands_decoded_caller_bool_still_required | 5 | cutin_runtime_inputs_callers, blueprint_bytecode |
| 9 | resolved_native_default | resolved_native_default | native_default_and_getter_evaluator_decoded | 4 | cutin_runtime_inputs_callers |
| 10 | resolved_runtime_default_with_override | runtime_default_documented_with_override | no_native_consumer_decoded_for_loop_setting_default_still_unresolved | 3 | engine_runtime_parity, blueprint_bytecode |
| 11 | data_decoded_not_evaluated | data_decoded_runtime_evaluation_pending | no_native_curve_evaluator_anchored_unchanged | 0 | curve_timeline_evaluation |
| 12 | data_driven_external_pixels | frame_mapping_data_driven_ps4_render_pending | playback_command_and_subsystem_flipbook_path_decoded_pixel_rendering_external | 5 | engine_runtime_parity |
| 13 | runtime_interface_gap | request_emitted_runtime_layer_pending | native_fullscreen_movie_command_decoded_helper_partial_ps4_layer_pending | 6 | fullscreen_movie_layer, cutin_engine_helpers_partial |
| 14 | payload_not_extracted | cue_selection_known_payload_extraction_pending | predicate_for_combo_sound_branch_decoded_audio_payloads_and_cue_play_still_pending | 4 | audio_payloads_and_voice_selection |
| 15 | runtime_parity_gap | host_evaluator_parity_ps4_sequence_execution_pending | unchanged_data_tool_only | 0 | engine_runtime_parity |
| 16 | blocked_missing_runtime_data | blocked_cooked_asset_empty | confirmed_duplicate_of_gap4_runtime_composition_missing | 2 | deck_runtime_composition |
| 17 | serialized_defaults_only | defaults_carried_construction_and_transitions_undecoded | partially_addressed_drinkerstatus_fields_consumed_by_fam_rules_decoded_rig_lipsync_transitions_pending | 5 | rig_lipsync_drinker_status, blueprint_bytecode |
| 18 | request_metadata_only | flags_carried_semantics_undecoded | substantially_addressed_command_handlers_and_fields_decoded_some_helpers_partial | 15 | command_flag_semantics |
| 19 | documented_reconstruction | deterministic_reconstruction_documented | partially_addressed_cutin_command_is_nonblocking_and_completion_task_subpath_decoded_wait_still_reconstruction | 6 | blueprint_bytecode, cutin_runtime_inputs_callers |

### Gap 0 — runtime_behavior_inferred

- **Manifest gap text:** Blueprint function bodies/bytecode (BP_BT0000, GA_MainGame_*, animation object BPs, widgets) are not decompiled; condition defaults and predicates are confirmed from native C++ constructors/evaluators, but gameplay callers and Blueprint graph logic are inferred from serialized defaults, component graphs and SCS nodes.
- **Gap SHA-256:** `8b8b44972584f59f4d3f8fd9ef8b26ee5b2b0a9ef86026a326620b39ee95501d`
- **p59 status:** `serialized_defaults_confirmed_bytecode_undecoded`
- **p43 status:** `partially_addressed_condition_native_defaults_and_command_handlers_decoded_callers_still_undecoded`
- **Resolved-by functions:** 0x14447e970 `cond.base.ctor`, 0x144ce1ef0 `cond.chobi.ctor`, 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x144d91800 `cond.cutin.ctor`, 0x144d91840 `cond.cutin.eval`, 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6c2b0 `cmd.cutin.exec`, 0x144d812a0 `cmd.movie.exec`
- **Blockers:** `blueprint_bytecode`
- **p43 finding:** Confirmed native condition constructors/evaluators/comparators and decoded native implementations of the Fam command classes (PlayFamAnim/NoVoice/KeepCamera/PreloadFamAnim/Flipbook/FullscreenMovie/CutIn/PreloadCutIn). BP graph logic that orders commands and computes gameplay inputs remains undecompiled.
- **Remaining:** Decompile UE5 Blueprint bytecode or trace original runtime for BP_BT0000, GA_MainGame_*, animation object BPs and widgets.

### Gap 1 — engine_behavior_inferred

- **Manifest gap text:** MediaPlayer/PaperZD/PaperFlipbook C++ runtime behavior lives in engine/plugin code and is inferred from serialized properties and observed references, not executed on a PS4.
- **Gap SHA-256:** `0d692aa80d4d674fab1dac74a75516430de511598970223e79afac3d7db99e63`
- **p59 status:** `data_contract_known_engine_execution_pending`
- **p43 status:** `partially_addressed_command_entrypoints_and_subsystem_dispatch_decoded_engine_internals_partial`
- **Resolved-by functions:** 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6bde0 `cmd.flipbook.exec`, 0x144cf5940 `flipbook.play_virtual`, 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper`, 0x144d58ca0 `cutin.play_entry`, 0x144d59260 `cutin.flipbook_start`
- **Blockers:** `engine_runtime_parity`, `cutin_engine_helpers_partial`, `flipbook_virtual_dispatch`
- **p43 finding:** Entry commands resolve assets and forward to subsystem/actor helpers; PlayFamFlipbook 0x144d6bde0 ends in a virtual dispatcher 0x144cf5940 [actor vt+0x250]. Media playback helper 0x144d5a180, async preload 0x144d580a0, and concrete actor flipbook override are not fully decoded; engine/PS4 execution not performed.
- **Remaining:** Decode MediaPlayer/PaperZD engine implementations or validate media/flipbook playback on PS4 against reference traces.

### Gap 2 — reimplemented_data_driven_self_tested

- **Manifest gap text:** Chooser evaluation is implemented from serialized rows/column settings and GameplayTag containment semantics in tools/gameplay/fam_chooser_eval.py; it passes its 143 self-test vectors but is not executed by the Unreal runtime on PS4.
- **Gap SHA-256:** `96b22ba641c668c5a71c5104201e2e8ab9b843a2f6b1d7840ae8b75ad6259e4d`
- **p59 status:** `host_evaluator_self_tested_runtime_integration_pending`
- **p43 status:** `unchanged_no_native_evaluator_anchored`
- **Resolved-by functions:** —
- **Blockers:** `engine_runtime_parity`
- **p43 finding:** No native exe function is anchored for chooser row evaluation in this task; the 143/143 result belongs to the Python tool. The skill selector 0x144df6270 is a separate weighted skill chooser, not the animation chooser.
- **Remaining:** Integrate the row evaluator into the PS4 runtime (or locate the native chooser evaluator via breakpoints on chooser table access) and verify parity against the original build.

### Gap 3 — payload_not_extracted

- **Manifest gap text:** Raw audio payloads are not included; only SoundWave metadata durations and EventScript PlaySE name references are reported, and Voice clip selection inside the dialogue/voice system is not decoded.
- **Gap SHA-256:** `972eb8c12feb9f95f21f48634ac69efaa1066c57eb765746658155051136e04a`
- **p59 status:** `metadata_confirmed_payload_and_voice_selection_pending`
- **p43 status:** `partially_addressed_novoice_command_fields_and_hooks_decoded_voice_selection_and_payload_still_pending`
- **Resolved-by functions:** 0x144d6b8f0 `cmd.nv.slot93`, 0x144d6b940 `cmd.nv.slot94`, 0x144d6b840 `kc.camera_helper`, 0x144d6ba00 `nv.state_setup`, 0x144d70d40 `nv.voice_helper`, 0x144db02b0 `preload.resolve_handle`
- **Blockers:** `audio_payloads_and_voice_selection`, `command_flag_semantics`
- **p43 finding:** PlayFamAnimNoVoice slot93 0x144d6b8f0 writes voice flags (+0xb1=1, +0xb2=[+0xc8]) on the target handle and slot94 0x144d6b940 resolves voice/camera objects and calls helper 0x144d70d40 (candidate voice-play helper) / 0x144d6ba00. These helpers and SoundCue->SoundWave selection are not fully decoded; no audio payload is extracted.
- **Remaining:** Decode 0x144d6ba00 / 0x144d70d40 / 0x144db60e0 fully, extract SoundWave payloads and resolve SoundCue/voice clip selection.

### Gap 4 — blocked_missing_runtime_data

- **Manifest gap text:** Cooked template DA_FamSkillItem_Deck has 20 empty slots; runtime deck composition is not present in the asset and remains unresolved.
- **Gap SHA-256:** `eaabd75313646415f4c9ae01e718f454c53cc7f435de54af5a74889caa54201e`
- **p59 status:** `blocked_cooked_asset_empty`
- **p43 status:** `confirmed_selector_pools_not_deck_asset_runtime_composition_still_missing`
- **Resolved-by functions:** 0x144df6270 `sel.inner`, 0x144de6b00 `level.round_entry`, 0x144df35a0 `sel.combo`, 0x144e06b10 `sub.enabled_cache`
- **Blockers:** `deck_runtime_composition`
- **p43 finding:** SelectorInner iterates GameLevel FamSkillItems (+0x138 ptr/+0x140 count, stride 0x38) or, when no GameLevel is resolved, the GameManager ([subsystem+0x2d0]) fallback array +0x1c0 (count +0x1c8, stride 0x28 soft refs). It does not read DA_FamSkillItem_Deck; the cooked deck asset is empty (20/20 slots).
- **Remaining:** Locate runtime deck-building code or a save/live fixture that populates DA_FamSkillItem_Deck.

### Gap 5 — partially_resolved_contract

- **Manifest gap text:** Runtime inputs to the cut-in conditions (the computed EBCS_FamTrickCutIn value from up to two item categories and the current FamTableLevel) are identified from native evaluator helpers but not traced through every gameplay caller/save-data path.
- **Gap SHA-256:** `eac03f5c414632f6b7d6ba3f369de33635c2f8555f7bc3bdebba5f56295ee29d`
- **p59 status:** `inputs_identified_caller_trace_pending`
- **p43 status:** `partially_addressed_input_computation_functions_decoded_callers_not_all_traced`
- **Resolved-by functions:** 0x144d91840 `cond.cutin.eval`, 0x144d91720 `cond.tablelevel.eval`, 0x144df0ed0 `cmd.active_skills`, 0x144df1ad0 `cmd.pending_pair`, 0x144dce340 `trick.combine_category`, 0x144e0b900 `level.table_level_getter`, 0x144e0a880 `level.current_asset`, 0x144e0add0 `level.current_index`
- **Blockers:** `cutin_runtime_inputs_callers`
- **p43 finding:** FamTrickCutIn evaluator 0x144d91840 gets active skill list via 0x144df0ed0 then category via 0x144dce340 (reads skill item +0x154, combines up to two items to 0..9). FamTableLevel evaluator 0x144d91720 reads getter 0x144e0b900 which requires GameManager [this+0x2d0] with [gm+0x120]>1 and [this+0x19c]==[gm+0x120], then resolves the current GameLevel round entry and may return 4 or tail-call 0x144e0add0. Save-data/BP callers that populate these states are not fully traced.
- **Remaining:** Trace gameplay callers/save paths that set ProgressSubsystem state used by 0x144df0ed0 and 0x144e0b900.

### Gap 6 — dead_reference_confirmed

- **Manifest gap text:** The CS_EVENT_060_00 RunScript target is absent from the full cooked Windows package set and is recorded as a dead reference; any editor-only or removed script content cannot be recovered from the shipping build.
- **Gap SHA-256:** `d8f9c9ab1011485455dd0ba2f6361751db69f10687e029bf23a261bab921eb23`
- **p59 status:** `resolved_unreachable_dead_reference`
- **p43 status:** `confirmed_dead_reference_and_demobuild_guard`
- **Resolved-by functions:** 0x144d90f80 `demo.guard`, 0x144480680 `demo.always_false`
- **Blockers:** —
- **p43 finding:** CS_EVENT_060_00 has zero hits in IoStore (4,201 packages), pak rows (4,633) and decoded scripts (126); the only reference is export 44 of CS_Serach_ConfirmFinishSearch under DemoBuild+HasKey. DemoBuild 0x144d90f80 jumps to 0x144480680 which is xor al,al; ret (always false), so the reference is unreachable in shipping. Sibling CS_EVENT_060_01 exists and is referenced by CS_EVENT_070_00 export 43.
- **Remaining:** None for shipping; record as dead reference (b17 cs_event_060_00.* checks).

### Gap 7 — runtime_behavior_inferred

- **Manifest gap text:** Blueprint function bodies/bytecode are not decompiled; animation playback and cut-in flow are inferred from serialized properties and the CS_Battle_FamRule_CutIn command tree, not executed from cooked Blueprints.
- **Gap SHA-256:** `88ed533393b53df9086fceb582149288d0097aabd71c5adb578b7d1b700903e5`
- **p59 status:** `flow_data_known_bytecode_undecoded`
- **p43 status:** `partially_addressed_native_command_implementations_decoded_branch_ordering_still_inferred`
- **Resolved-by functions:** 0x144d6a3b0 `cmd.pfa.exec`, 0x144d6bde0 `cmd.flipbook.exec`, 0x144d812a0 `cmd.movie.exec`, 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144d58ca0 `cutin.play_entry`, 0x144d590d0 `cutin.preload`, 0x144d59680 `cutin.status_dispatch`
- **Blockers:** `blueprint_bytecode`, `cutin_runtime_inputs_callers`
- **p43 finding:** Decoded the native command Execute bodies and cut-in subsystem play/preload/status helpers. Script If/Else/Switch ordering and BP-side animation calls remain serialized-data inference; command tree has no explicit wait flag on PlayFamTrickCutIn.
- **Remaining:** Decompile BP bytecode or capture original-runtime trace of the command sequence and animation object calls.

### Gap 8 — resolved_native_default

- **Manifest gap text:** BCS_ChobiCondition_FamTrickCutIn on the CS_Battle_FamRule_CutIn entry If serializes no properties; b17 native ctor/evaluator analysis confirmed defaults Op=Equal, Value=None -> predicate computed_trick == None, so ThenCommands (fullscreen movie) is the no-trick branch and ElseCommands (in-scene DA_FamTrickCutIn flipbook) is the non-None-trick branch. The runtime still requires FamTrickCutInRequest::cutin_movie_branch (true = movie/no-trick branch, false = in-scene cut-in branch) because gameplay callers computing the trick enum are not decompiled.
- **Gap SHA-256:** `1b215660c2c1ba113ce02083ca11c458dd97b3f45f6bb11a26cc9a38f11b7789`
- **p59 status:** `resolved_native_default`
- **p43 status:** `native_default_and_both_branch_commands_decoded_caller_bool_still_required`
- **Resolved-by functions:** 0x144d91800 `cond.cutin.ctor`, 0x144d91840 `cond.cutin.eval`, 0x144d812a0 `cmd.movie.exec`, 0x144d6c2b0 `cmd.cutin.exec`, 0x144dce450 `trick.lookup_cutin`
- **Blockers:** `cutin_runtime_inputs_callers`, `blueprint_bytecode`
- **p43 finding:** FamTrickCutIn ctor sets Op +0x38=0 Equal and Value +0x39=0 None; evaluator 0x144d91840 compares computed category from 0x144dce340 with 0 via 0x144d61630. Then branch command PlayFullscreenMovie Execute 0x144d812a0 and Else switch/PlayFamTrickCutIn Execute 0x144d6c2b0 are decoded. The request still needs cutin_movie_branch because the BP caller that computes the category is not decompiled.
- **Remaining:** Decompile or trace gameplay caller computing EBCS_FamTrickCutIn to supply cutin_movie_branch without a request override.

### Gap 9 — resolved_native_default

- **Manifest gap text:** The trailing CS_Battle_FamRule_CutIn root If stores BCS_ChobiCondition_FamTableLevel Value=4 with no Op; b17 native ctor analysis confirmed the default Op=Equal, so the predicate is current table level == 4. The runtime default matches and remains replaceable through FamTrickCutInRequest::trailing_level_predicate.
- **Gap SHA-256:** `a9a9acc62c2ff937462ce621f7ef3b67555065e13a547472f40b06acb28daec0`
- **p59 status:** `resolved_native_default`
- **p43 status:** `native_default_and_getter_evaluator_decoded`
- **Resolved-by functions:** 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x14448d300 `cmp.i32`, 0x144e0b900 `level.table_level_getter`
- **Blockers:** `cutin_runtime_inputs_callers`
- **p43 finding:** FamTableLevel ctor 0x144d916e0 writes Op +0x38=0 (Equal), Value +0x3c=1 default (overridden by serialized Value=4). Evaluator 0x144d91720 calls getter 0x144e0b900 (GameManager guard [this+0x2d0]/[gm+0x120], current GameLevel round-entry check, else tail 0x144e0add0) and tail-jumps to 32-bit comparator 0x14448d300. Predicate == 4 confirmed.
- **Remaining:** Trace current-level caller state (gap 5 overlaps); condition function itself is resolved.

### Gap 10 — resolved_runtime_default_with_override

- **Manifest gap text:** 23 of 62 media-backed animation DAs use Loop=UseMediaPlayerSetting and MP_MainGame_Fam_00/01 serialize no Loop property; the runtime default for those assets is loop=false with loop_source=media_player_setting_unresolved, overridable per play.
- **Gap SHA-256:** `135eaad20fb8f03cb38a5e1789ab0143526fbf139daf54e465cc61eda83ff459`
- **p59 status:** `runtime_default_documented_with_override`
- **p43 status:** `no_native_consumer_decoded_for_loop_setting_default_still_unresolved`
- **Resolved-by functions:** 0x144d6a3b0 `cmd.pfa.exec`, 0x144daf560 `anim.start_direct`, 0x144daf620 `anim.start_asset`
- **Blockers:** `engine_runtime_parity`, `blueprint_bytecode`
- **p43 finding:** PlayFamAnim Execute reads asset/handle and delay fields but does not read the loop property; looping is inside the animation object/MediaPlayer engine layer (partial/undecoded). The runtime default loop=false remains a documented override, not a recovered native rule.
- **Remaining:** Decode animation object/MediaPlayer loop handling or trace original runtime playback of a UseMediaPlayerSetting asset.

### Gap 11 — data_decoded_not_evaluated

- **Manifest gap text:** Curve keyframes are decoded in fam_animations.json playback.curve_vectors (6 curve assets, 13 FRichCurveKey records) but are not yet evaluated by the runtime; BP_FamAnim_Timeline_C and DisplayTransform values are carried as data modifiers only.
- **Gap SHA-256:** `a0d471ce033faf50bdef2d700fded022546acd2efc0ff8579c1b2e86771dab35`
- **p59 status:** `data_decoded_runtime_evaluation_pending`
- **p43 status:** `no_native_curve_evaluator_anchored_unchanged`
- **Resolved-by functions:** —
- **Blockers:** `curve_timeline_evaluation`
- **p43 finding:** b17 curves.* checks are data-inventory checks (33); no anchored exe function samples these FRichCurve keys. Curve evaluation remains outside the recovered function set.
- **Remaining:** Decode BP_FamAnim_Timeline_C callers / curve sampling or trace runtime curve evaluation.

### Gap 12 — data_driven_external_pixels

- **Manifest gap text:** PaperFlipbook sprite/texture pixel payloads are not embedded here; flipbook frame timing/run mapping is data-driven and pixels are resolved by texture name through FamFlipbookTimeline::texture_at() (decoded game textures are assembled later).
- **Gap SHA-256:** `f790f80128de9c4d9d01313980f165e95a80e079186cde81633bbbfc9016e797`
- **p59 status:** `frame_mapping_data_driven_ps4_render_pending`
- **p43 status:** `playback_command_and_subsystem_flipbook_path_decoded_pixel_rendering_external`
- **Resolved-by functions:** 0x144d6bde0 `cmd.flipbook.exec`, 0x144d6bd30 `flipbook.resolve_asset`, 0x144cf5940 `flipbook.play_virtual`, 0x144d58b80 `cutin.flipbook_fast`, 0x144d59260 `cutin.flipbook_start`
- **Blockers:** `engine_runtime_parity`
- **p43 finding:** PlayFamFlipbook resolves UPaperFlipbook refs and dispatches virtually; subsystem fast path 0x144d59260 stores flipbook/actor refs and invokes timeline 0x144e566f0 with params +0xfc..+0x108. Sprite pixels remain external to the exe and are assembled by the asset pipeline.
- **Remaining:** PS4 flipbook rendering/texture assembly from decoded sprites; see gap 1.

### Gap 13 — runtime_interface_gap

- **Manifest gap text:** Fullscreen cut-in movie T_FAM_RULE_CUTIN is emitted as a FullscreenMovie request (chroma_key=true, wait=false); the sequence runtime does not own a separate fullscreen movie layer, though the movie is playable through d11 via FamCharacterRuntime::open_media_player().
- **Gap SHA-256:** `65e52b944afb2faa836228320f56118e116626f0ff1576671b58fafda4a3f5b9`
- **p59 status:** `request_emitted_runtime_layer_pending`
- **p43 status:** `native_fullscreen_movie_command_decoded_helper_partial_ps4_layer_pending`
- **Resolved-by functions:** 0x144d80f90 `cmd.movie.ctor`, 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper`, 0x144d80dc0 `cmd.movie.wait_task`, 0x144d80150 `movie.register_cb`, 0x144d81550 `cmd.movie.done_cb`
- **Blockers:** `fullscreen_movie_layer`, `cutin_engine_helpers_partial`
- **p43 finding:** PlayFullscreenMovie ctor defaults +0xa8 word=1, +0xaa=0, +0xac=15.0f; Execute 0x144d812a0 cancels prior request, resolves asset, calls 0x144d5a180, and only creates wait tasks/callback when wait flags set. Cooked request wait=false. 0x144d5a180/0x144d80dc0/0x144d81550 bodies are partial (engine/script task creation).
- **Remaining:** Route the fullscreen request to the real media layer and verify PS4 movie decode/rendering; decode helper internals as needed.

### Gap 14 — payload_not_extracted

- **Manifest gap text:** Audio payloads are not extracted; trick cut-in sound selection emits SoundCue names only (FemmeTrick_Bottle/Rule/Card/Combo1/Combo2).
- **Gap SHA-256:** `9a0091d8e8b74477d7ba0da213bb3798ff1a4b6ef4d7abdf67ff078a0de0b26a`
- **p59 status:** `cue_selection_known_payload_extraction_pending`
- **p43 status:** `predicate_for_combo_sound_branch_decoded_audio_payloads_and_cue_play_still_pending`
- **Resolved-by functions:** 0x144d916e0 `cond.tablelevel.ctor`, 0x144d91720 `cond.tablelevel.eval`, 0x14448d300 `cmp.i32`, 0x144e0b900 `level.table_level_getter`
- **Blockers:** `audio_payloads_and_voice_selection`
- **p43 finding:** The combo sound branch predicate is current FamTableLevel >= 4 via 0x144d91720/0x144e0b900/0x14448d300 (GameManager guard [this+0x2d0]/[gm+0x120], GetCurrentFamTableLevel 0x144e0add0 fallback); single-sound switch cases select Bottle/Rule/Card. SoundCue playback/payload resolution is script/audio-engine side and no native SoundCue selection function was anchored.
- **Remaining:** Extract real audio payloads and decode PlaySE/SoundCue/Voice selection.

### Gap 15 — runtime_parity_gap

- **Manifest gap text:** Chooser row evaluation is implemented and self-tested in tools/gameplay/fam_chooser_eval.py (143 vectors), but the PS4 sequence runtime carries ordered phase DA lists from CT_MovieSource_Fam_V3 and does not execute the evaluator itself.
- **Gap SHA-256:** `a354d41e321e3cc2c0ff226c71d883a2343e35db45cb2d63091d8ae1b28917d8`
- **p59 status:** `host_evaluator_parity_ps4_sequence_execution_pending`
- **p43 status:** `unchanged_data_tool_only`
- **Resolved-by functions:** —
- **Blockers:** `engine_runtime_parity`
- **p43 finding:** Same scope as gap 2: no native chooser evaluator anchored; the recovered 0x144df6270 is the skill selector, independent of animation chooser tables.
- **Remaining:** Execute the chooser evaluator inside the sequence runtime and validate against original traces; or locate the native evaluator.

### Gap 16 — blocked_missing_runtime_data

- **Manifest gap text:** DA_FamSkillItem_Deck has 20 empty slots in the cooked asset; runtime deck composition is absent.
- **Gap SHA-256:** `aee642f6aa7ca17eb7229d208d84a5db518e78230dce729712e4d83717e94628`
- **p59 status:** `blocked_cooked_asset_empty`
- **p43 status:** `confirmed_duplicate_of_gap4_runtime_composition_missing`
- **Resolved-by functions:** 0x144df6270 `sel.inner`, 0x144de6b00 `level.round_entry`
- **Blockers:** `deck_runtime_composition`
- **p43 finding:** Duplicate of gap 4: selector uses GameLevel pools and the GameManager ([subsystem+0x2d0]) +0x1c0/+0x1c8 fallback array; empty deck template has no native reader in the decoded selector path.
- **Remaining:** Same as gap 4.

### Gap 17 — serialized_defaults_only

- **Manifest gap text:** Character rig BP_BT0000 component transforms, mouth-table clip names and DrinkerStatus thresholds (AlcoholMax=15, LevelUpThreshold=5, offset max=2) are carried as serialized defaults; Blueprint construction scripts, lip-sync sampling and DrinkerStatus transitions are not decoded.
- **Gap SHA-256:** `99c03f575dc2dfa6e7cf3f248eea252075ceb99707768f95e71bfaaa7204c838`
- **p59 status:** `defaults_carried_construction_and_transitions_undecoded`
- **p43 status:** `partially_addressed_drinkerstatus_fields_consumed_by_fam_rules_decoded_rig_lipsync_transitions_pending`
- **Resolved-by functions:** 0x144df26b0 `femme.overkill`, 0x144dd55f0 `femme.hook1`, 0x144dcda50 `elig.outer`, 0x144df0df0 `cost.alcohol_max`, 0x144deb260 `femme.max_down`
- **Blockers:** `rig_lipsync_drinker_status`, `blueprint_bytecode`
- **p43 finding:** DrinkerStatus offsets used by Fam rules are decoded: +0x124 current alcohol, +0x12c max alcohol, +0x120 flag read (actor status byte nonzero suppresses IsFamOverkill; player status is passed to 0x144daa4d0 whose body is undecoded). IsFamOverkill threshold reads GameManager [subsystem+0x2d0] +0xec (default 10, min1), not a GameLevel field; GetCurrentFamAlcoholMax computes Fam alcohol cap (default 12). Rig transforms, mouth-clip sampling and DrinkerStatus transition logic are not decoded.
- **Remaining:** Decode BP_BT0000 construction, lip-sync sampling and DrinkerStatus transitions (or trace them).

### Gap 18 — request_metadata_only

- **Manifest gap text:** PlayFamAnimNoVoice, PlayFamAnimKeepCamera and PreloadFamAnim command parameter semantics are not decoded; requests carry them as metadata flags (`no_voice`, `keep_camera`, `tag`) without inventing behaviour.
- **Gap SHA-256:** `ef5f9a1b56f03c0a616ead05c84ed0a4428b5b8a1b2a76b29d194fea6b2b6427`
- **p59 status:** `flags_carried_semantics_undecoded`
- **p43 status:** `substantially_addressed_command_handlers_and_fields_decoded_some_helpers_partial`
- **Resolved-by functions:** 0x144d6b7c0 `cmd.nv.ctor`, 0x144d6b8f0 `cmd.nv.slot93`, 0x144d6b940 `cmd.nv.slot94`, 0x144d6ba00 `nv.state_setup`, 0x144d6a900 `cmd.kc.ctor`, 0x144d6aba0 `cmd.kc.slot21`, 0x144d6a980 `cmd.kc.slot85`, 0x144d6b130 `cmd.kc.slot92`, 0x144d6ad30 `cmd.kc.slot93`, 0x144d6c580 `cmd.preloadanim.ctor`, 0x144d6c5d0 `cmd.preloadanim.cancel`, 0x144d6c720 `cmd.preloadanim.exec`, 0x144d6c870 `cmd.preloadanim.slot92`, 0x144cdbb80 `cmd.kc.handler_finished`, 0x144cdbcb0 `cmd.preloadanim.handler_opened`
- **Blockers:** `command_flag_semantics`
- **p43 finding:** Decoded command constructors, vtables, Execute/slot overrides/field offsets: NoVoice slot93 0x144d6b8f0 sets [rdx+0xb1]=1, [rdx+0xb2]=[cmd+0xc8], optional callback; slot94 0x144d6b940 one-shot sets +0x110 and resolves camera/voice helpers 0x144d6b840/0x144d6ba00/0x144d70d40 (0x144d6ba00 internal partial). KeepCamera ctor 0x144d6a900, slot21 0x144d6aba0 removes KeepCameraProxyFinished delegate, HandleKeepCameraProxyFinished 0x144cdbb80 -> 0x144d6b0a0. PreloadFamAnim ctor defaults +0xa0=1 enabled, +0xa4=15.0f delay, handle +0xa8, active +0xb0; Execute 0x144d6c720 resolves via 0x144db02b0, binds HandleOpened 0x144cdbcb0, schedules delay; cancel 0x144d6c5d0 and cleanup 0x144d6c610 decoded. Helpers 0x144d6ba00, 0x144db02b0, 0x144daffe0, 0x144db60e0, 0x144d70d40 and slots 0x144d6c870/0x144d6a980/0x144d6b130/0x144d6ad30 remain partial.
- **Remaining:** Decode remaining helper bodies and verify flag semantics against original-runtime trace. Requests may now store exact command fields rather than opaque metadata.

### Gap 19 — documented_reconstruction

- **Manifest gap text:** Blocking in-scene cut-in playback (42 frames at 24 fps = 1.75 s) before the trailing FamTableLevel check and idle loop is a deterministic reconstruction: the command tree does not serialize a wait flag on PlayFamTrickCutIn and Blueprint execution order is not decoded.
- **Gap SHA-256:** `45b8ee338e2f8e8cfcb81bce808fab87ed68be07cb5f2e2b46d5f46f3de69009`
- **p59 status:** `deterministic_reconstruction_documented`
- **p43 status:** `partially_addressed_cutin_command_is_nonblocking_and_completion_task_subpath_decoded_wait_still_reconstruction`
- **Resolved-by functions:** 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6c8e0 `cmd.cutin.preload_exec`, 0x144d58ca0 `cutin.play_entry`, 0x144d59260 `cutin.flipbook_start`, 0x144d59680 `cutin.status_dispatch`, 0x144d6be80 `cutin.completion_task`
- **Blockers:** `blueprint_bytecode`, `cutin_runtime_inputs_callers`
- **p43 finding:** PlayFamTrickCutIn Execute 0x144d6c2b0 always returns false (non-blocking command return; no wait flag field read in Execute). It starts playback via 0x144d58ca0, and on success appends completion-task 0x144d6be80 into ScriptInstance+0x70. Flipbook stop/status dispatch 0x144d58710/0x144d59680 decoded. The 1.75 s blocking wait before trailing check is still not proven from native code/BP ordering; keep as documented reconstruction until BP bytecode/runtime trace.
- **Remaining:** Trace original runtime frame timing or decompile script/BP wait logic; verify whether trailing check waits on playback completion callback.

## 11. p08 corrections

Independent verification of earlier p08 attributions found the following corrections; each row is anchored in the exe by the verifier.

### `0x144cdbba0`

- **Earlier claim:** PlayFamTrickCutIn handler (earlier p08 attribution)
- **Actual role:** BCS_ChobiCommand_PreloadMovie::HandleOpenFinished
- **Evidence:** Registration/thunk/vtable mapping of all Fam command classes; PreloadMovie handler belongs to PreloadMovie command, not PlayFamTrickCutIn. PlayFamTrickCutIn vtable 0x147873888 slots: 21=0x141452fb0, 84=0x144d6c2b0 Execute, 85=0x144d563a0, 92=0x144d56700.

### `0x144cdbb40`

- **Earlier claim:** actual PlayFamAnim HandleFinished
- **Actual role:** PlayFamAnim::HandleFinished (vtable slot 96, 0x147872b68+0x300) -> increments [rdx+0x20] and jumps 0x144d6a5d0
- **Evidence:** Vtable slot enumeration + body decode.

### `0x144cdbd60`

- **Earlier claim:** actual PlayFamAnim HandlePlayed
- **Actual role:** PlayFamAnim::HandlePlayed (vtable slot 98, 0x147872b68+0x310) -> increments [rdx+0x20] and jumps 0x144d6a610
- **Evidence:** Vtable slot enumeration + body decode.

### `0x144cdbb80`

- **Earlier claim:** actual PlayFamAnimKeepCamera HandleKeepCameraProxyFinished
- **Actual role:** PlayFamAnimKeepCamera::HandleKeepCameraProxyFinished (slot 96) -> increments [rdx+0x20] and jumps 0x144d6b0a0
- **Evidence:** Vtable 0x1478731b8 slot 96.

### `0x144cdbcb0`

- **Earlier claim:** actual PreloadFamAnim HandleOpened
- **Actual role:** PreloadFamAnim::HandleOpened (slot 94) bound to handle+0x30
- **Evidence:** Constructor 0x144d6c580 vtable 0x147875bb0 slot 94, Execute 0x144d6c720 binds string 0x147938908.

### `0x147875e98 (p41 table_va for PreloadFamAnim)`

- **Earlier claim:** suspected vtable address
- **Actual role:** name/registration string table area, not the class vtable; real vtable is 0x147875bb0
- **Evidence:** Registration 0x144cd7a90 -> thunk 0x144cd8e80 -> ctor 0x144d6c580 writes qword vtable 0x147875bb0.

### `rule 0010 disablement / 0005 / 0016`

- **Earlier claim:** prior docs claimed bIsEnabled unresolved / disabled items handled only in runtime metadata
- **Actual role:** cooked assets bIsEnabled=false; native selector requires [item+0x30]!=0 and 0x144e06b10 reads property 'bIsEnabled'
- **Evidence:** selector 0x144df6270 item loop guard; 0x144e06b10 property-name lookup; fam_skills.json/game_levels.json cross-check.

### `0x144df0df0 (p08 GetCurrentFamAlcoholMax)`

- **Earlier claim:** p08 semantics: returns 12 if missing, else max(1, int(round(FamAlcoholMax * multiplier))) using float->double cvtss2sd and cvttsd2si
- **Actual role:** Returns 12 only when subsystem or GameLevel is missing; otherwise sanitizes mult=[DifficultyModifiers+0x48] to 1.0f when non-finite or negative and returns max(1, (int)cvtsd2si(2.0*(double)mult*(double)base - 0.5) >> 1). This is MXCSR-rounded cvtsd2si on twice the product minus 0.5 (default nearest-even), not cvttsd2si truncation or round(base*mult): base=4, mult=1.0 gives 7.5 -> 8 -> >>1 = 4, and half-step multipliers resolve at 0.5 granularity.
- **Evidence:** 0x144df0e5c-0x144df0eaf: cvtps2pd mult; call qword [0x1468f2910] (finite check) then comiss mult,0.0f, else movss mult=[0x146926338]=1.0f; cvtps2pd mult; addsd xmm1,xmm1; cvtdq2pd base; mulsd; subsd qword [0x146926380]=0.5; cvtsd2si rax,xmm1; sar rax,1; cmp rax,rbp(1); cmovl eax,ebp. Constants 0x146926380=000000000000e03f, 0x146926338=0000803f probe-verified.

### `0x144df6c00 / 0x144df3310 (p08 SelectRandomFamSkillItem wrapper and PayFamRuleChangeCost selector call)`

- **Earlier claim:** p08 semantics: call 0x144df6270(this,&item,&isCombo,&partner,arg5=0 / arg5=(partner(+0x688)!=0)), storing current fields +0x680 item/+0x688 partner/+0x690 isCombo/+0x694 comboCost
- **Actual role:** 0x144df6270 signature is (this, Item** outPartner /*rdx*/, uint8* outIsCombo /*r8*/, int32* outCost /*r9*/, uint8 forceFlag /*[rsp+0x20]*/), returning the primary Item* in rax; it pre-zeroes *outPartner/*outIsCombo and sets *outCost=-1. Wrapper 0x144df6c00 calls it with (&partner,&isCombo,&cost) and forceFlag=0; PayFamRuleChangeCost 0x144df3310 calls it with (&partner,&isCombo,&cost) and forceFlag=([this+0x688]!=0), then caches primary/partner/isCombo/cost at +0x698/+0x6a0/+0x6a8/+0x6ac, epoch at +0x6b4, valid at +0x6b0, and promotes them to +0x680/+0x688/+0x690/+0x694. Neither caller passes an item out-pointer; the primary is the rax return value.
- **Evidence:** 0x144df6298-0x144df62a5 zeros [rdx]/[r8] and writes -1 to [r9]; wrapper 0x144df6c8e-0x144df6ccc: rdx=rsp+0x70 (loaded to +0x688), r8=rsp+0x60 (loaded to +0x690), r9=rsp+0x68 (loaded to +0x694), [rsp+0x20]=0 from xor ecx,ecx; Pay 0x144df336b-0x144df33a2: cmp qword [rbx+0x688],0 -> setne arg5, rdx=rsp+0x60 (loaded to +0x6a0), r8=rsp+0x50 (loaded to +0x6a8), r9=rsp+0x58 (loaded to +0x6ac); stores at 0x144df33c0-0x144df3474.

## 12. Explicit blockers

| Blocker | Status | Scope | Related functions |
|---|---|---|---|
| bIsEnabled_selection_path | open | rule 0010 / 0005 / 0016 / disabled pool items | 0x144df6270 `sel.inner`, 0x144e06b10 `sub.enabled_cache`, 0x144de6360 `sel.membership`, 0x144d279a0 `sub.select_random_item` |
| deck_runtime_composition | open | manifest gaps 4, 16 | 0x144df6270 `sel.inner`, 0x144df35a0 `sel.combo`, 0x144de6b00 `level.round_entry` |
| blueprint_bytecode | open | manifest gaps 0, 7, 8, 9, 10, 17, 19 | 0x144d6c2b0 `cmd.cutin.exec`, 0x144d6a3b0 `cmd.pfa.exec`, 0x144d812a0 `cmd.movie.exec` |
| engine_runtime_parity | open | manifest gaps 1, 2, 10, 12, 15 | 0x144d5a180 `movie.play_helper`, 0x144cf5940 `flipbook.play_virtual`, 0x144d59260 `cutin.flipbook_start`, 0x144d6ba00 `nv.state_setup` |
| audio_payloads_and_voice_selection | open | manifest gaps 3, 14 | 0x144d6b8f0 `cmd.nv.slot93`, 0x144d6b940 `cmd.nv.slot94`, 0x144d6ba00 `nv.state_setup`, 0x144d70d40 `nv.voice_helper` |
| cutin_runtime_inputs_callers | open | manifest gaps 5, 8, 9, 19 | 0x144d91840 `cond.cutin.eval`, 0x144d91720 `cond.tablelevel.eval`, 0x144e0b900 `level.table_level_getter`, 0x144df0ed0 `cmd.active_skills`, 0x144dce340 `trick.combine_category` |
| curve_timeline_evaluation | open | manifest gap 11 | — |
| fullscreen_movie_layer | open | manifest gap 13 | 0x144d812a0 `cmd.movie.exec`, 0x144d5a180 `movie.play_helper`, 0x144d80dc0 `cmd.movie.wait_task`, 0x144d80150 `movie.register_cb`, 0x144d81550 `cmd.movie.done_cb` |
| rig_lipsync_drinker_status | open | manifest gap 17 | 0x144df26b0 `femme.overkill`, 0x144dd55f0 `femme.hook1`, 0x144dcda50 `elig.outer`, 0x144df0df0 `cost.alcohol_max` |
| command_flag_semantics | partially_resolved | manifest gap 18 (PD: partially resolved by p43) | 0x144d6b8f0 `cmd.nv.slot93`, 0x144d6b940 `cmd.nv.slot94`, 0x144d6aba0 `cmd.kc.slot21`, 0x144d6c720 `cmd.preloadanim.exec`, 0x144d6ba00 `nv.state_setup`, 0x144db02b0 `preload.resolve_handle`, 0x144daffe0 `anim.release_preload_handle`, 0x144db60e0 `nv.camera_apply`, 0x144d70d40 `nv.voice_helper`, 0x144d6c870 `cmd.preloadanim.slot92`, 0x144d6a980 `cmd.kc.slot85`, 0x144d6b130 `cmd.kc.slot92`, 0x144d6ad30 `cmd.kc.slot93`, 0x144d6b0a0 `kc.after_finished` |
| cutin_engine_helpers_partial | partial | cut-in subsystem / fullscreen | 0x144d580a0 `cutin.async_preload`, 0x144d5a180 `movie.play_helper`, 0x144d80dc0 `cmd.movie.wait_task`, 0x144d81550 `cmd.movie.done_cb` |
| flipbook_virtual_dispatch | partial | PlayFamFlipbook helper | 0x144cf5940 `flipbook.play_virtual` |
| effect_gas_internals_partial | partial | skill effect apply | 0x144dcefc0 `effect.dispatch`, 0x144dd01b0 `effect.cleanup`, 0x144dcfb80 `effect.select_payload`, 0x144dfb560 `effect.register_cb`, 0x144df5fd0 `effect.on_retained_end` |
| ghidra_optional_crosscheck | attempted_not_completed | tooling note, not a code blocker | — |

### `bIsEnabled_selection_path` — open

- **Scope:** rule 0010 / 0005 / 0016 / disabled pool items
- **Detail:** SelectorInner 0x144df6270 requires [item+0x30]!=0 (bIsEnabled) before eligibility; the DifficultyModifiers FamSkillsIgnoringFamAlcoholCondition list +0x10/+0x18 only passes an ignore-alcohol flag to 0x144dcda50 (bypasses the alcohol threshold after inner checks) and cannot rescue a disabled item. 0x144e06b10 builds an enabled-item cache reading property 'bIsEnabled'. The separate path SelectRandomFamSkillItem (0x144d279a0 -> 0x144df6c00, reading [rbx+0x6b0]/[rbx+0x698]) that may consume the filtered list vs raw GameLevel pool was not traced in p43.
- **Next probe:** Disassemble and trace 0x144d279a0 -> 0x144df6c00 and its callers; confirm the disabled items 0005/0016 and rule 0010 are never offered through any selection path.

### `deck_runtime_composition` — open

- **Scope:** manifest gaps 4, 16
- **Detail:** DA_FamSkillItem_Deck has 20 empty slots; selector reads GameLevel pools / fallback array, not this asset.
- **Next probe:** Find deck-building gameplay code or live/save fixture that populates DA_FamSkillItem_Deck.

### `blueprint_bytecode` — open

- **Scope:** manifest gaps 0, 7, 8, 9, 10, 17, 19
- **Detail:** UE5 Blueprint bytecode (BP_BT0000, GA_MainGame_*, animation object BPs, widgets, animation chooser callers) is not decompiled; call ordering/timing and request inputs are inferred from serialized command trees.
- **Next probe:** Decompile UE 5.8 BP bytecode or capture original-runtime traces for command order, animation calls and cut-in wait.

### `engine_runtime_parity` — open

- **Scope:** manifest gaps 1, 2, 10, 12, 15
- **Detail:** MediaPlayer/PaperZD/PaperFlipbook runtime semantics, loop setting resolution, and chooser evaluation inside the PS4 runtime are inferred/reconstructed or host-tool-only.
- **Next probe:** Validate media/flipbook playback and chooser evaluation on PS4/host harness against original runtime behavior; decode engine helpers as needed.

### `audio_payloads_and_voice_selection` — open

- **Scope:** manifest gaps 3, 14
- **Detail:** No SoundWave payloads extracted; SoundCue->SoundWave mapping and dialogue/voice clip selection are not decoded. NoVoice command fields +0xb1/+0xb2/+0xc8/+0xd0/+0xd8/+0xe0/+0xe4/+0xe5/+0x100/+0x108/+0x110/+0x111 are mapped but downstream helpers are partial.
- **Next probe:** Decode 0x144d6ba00/0x144d70d40/0x144db60e0 and audio system selection; extract real audio payloads.

### `cutin_runtime_inputs_callers` — open

- **Scope:** manifest gaps 5, 8, 9, 19
- **Detail:** Condition evaluator inputs are decoded (active skill list -> category combiner; current level getter), but callers/save paths that populate ProgressSubsystem state and the runtime cutin_movie_branch/trailing predicate inputs are not all traced. The 1.75 s blocking wait is still reconstruction.
- **Next probe:** Trace gameplay callers/save paths for EBCS_FamTrickCutIn and current FamTableLevel; capture original-runtime frame timing for trailing check vs cut-in completion.

### `curve_timeline_evaluation` — open

- **Scope:** manifest gap 11
- **Detail:** 6 curve assets / 13 keys decoded in fam_animations.json but no native evaluator anchored; BP_FamAnim_Timeline_C not decompiled.
- **Next probe:** Decode BP_FamAnim_Timeline_C callers or trace curve sampling/interpolation.

### `fullscreen_movie_layer` — open

- **Scope:** manifest gap 13
- **Detail:** PlayFullscreenMovie native command decoded; helper internals 0x144d5a180/0x144d80dc0/0x144d81550 partial; PS4 sequence runtime lacks a fullscreen movie layer for T_FAM_RULE_CUTIN.
- **Next probe:** Decode helper bodies and route fullscreen request to media player layer; verify PS4 playback.

### `rig_lipsync_drinker_status` — open

- **Scope:** manifest gap 17
- **Detail:** BP_BT0000 construction transforms, mouth-table lip-sync sampling and DrinkerStatus transitions are not decoded; only Fam-rule-consumed status fields are mapped.
- **Next probe:** Decode BP_BT0000/lip-sync/DrinkerStatus transitions or capture runtime trace.

### `command_flag_semantics` — partially_resolved

- **Scope:** manifest gap 18 (PD: partially resolved by p43)
- **Detail:** Command constructors/vtables/Execute and main slot overrides are decoded with exact offsets. Still partial: 0x144d6ba00, 0x144db02b0, 0x144daffe0, 0x144db60e0, 0x144d70d40, 0x144d6c870, 0x144d6a980, 0x144d6b130, 0x144d6ad30, 0x144d6b0a0.
- **Next probe:** Decode remaining helper/slot bodies; verify flag effects (voice suppression, keep camera, preload delay 15.0f) on original runtime.

### `cutin_engine_helpers_partial` — partial

- **Scope:** cut-in subsystem / fullscreen
- **Detail:** Async preload action 0x144d580a0, fullscreen play helper 0x144d5a180, script wait task 0x144d80dc0 and completion callback 0x144d81550 are anchored and flow-mapped but engine-level internals are not fully decoded.
- **Next probe:** Decode these helpers or confirm engine async/task behavior from PDB/source-equivalent public UE code and original-runtime trace.

### `flipbook_virtual_dispatch` — partial

- **Scope:** PlayFamFlipbook helper
- **Detail:** 0x144cf5940 is a virtual dispatcher invoking [actor vtable+0x250] with (class descriptor, &A, &B, flag); concrete actor override is not identified.
- **Next probe:** Resolve actor class of 0x144d56c10(ctx) and its vtable+0x250 implementation.

### `effect_gas_internals_partial` — partial

- **Scope:** skill effect apply
- **Detail:** Effect entry lookup, rank payload selection, GAS object allocation/class checks, event tag L'Bacchus.Event.Skill.Movie.End', weak context and callback registration at 0x144dfb560 are decoded at control-flow level. Cleanup 0x144dd01b0 and GAS engine effect internals remain partial.
- **Next probe:** Decode 0x144dd01b0 and GAS retained-effect lifecycle; verify effects on original runtime.

### `ghidra_optional_crosscheck` — attempted_not_completed

- **Scope:** tooling note, not a code blocker
- **Detail:** Optional Ghidra 12.2 headless auto-analysis was started (project ghidra_proj, Decompiler warnings on some functions) but did not complete within the working session (large 151 MB Shipping exe). All JSON findings rest on Capstone + PE/pdata evidence re-verified by tools/rev/fam_runtime_probe.py, not on Ghidra output.
- **Next probe:** If pseudo-C cross-check is wanted, let the headless project finish or run targeted scripts/DumpDecomp.java on selected VAs.

## 13. Function reference (150 records)

### Group `apply` (12 records)

#### `effect.apply_entry` — ApplyFamSkillEffectForRank

- **VA:** `0x144dcef70`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 69 bytes
- **Anchor SHA-256:** `a72ea4455cec0b9b6694c3af67c41776aaaf28ab36ad07bcb9d707c64a5ef4a3`  **Entry bytes:** `48895c24084889742410574883ec2048`
- **Role:** Computes rank via 0x144dce5f0 then tail-calls effect dispatcher 0x144dcefc0.

Pseudocode:

```text
rank=0x144dce5f0(context,skill); jmp 0x144dcefc0(skill,context,key,rank)
```

#### `effect.dispatch` — ApplyFamSkillEffectDispatch

- **VA:** `0x144dcefc0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 2600 bytes
- **Anchor SHA-256:** `65758ec77fb40e12e537f459bc270ee041be44821e65e5d993452e36ab66b3a4`  **Entry bytes:** `488954241048894c240855535657488d`
- **Role:** Looks up effect entry by key in skill effect map, selects rank payload, allocates GAS object and registers retained-effect callbacks.

Pseudocode:

```text
entry lookup: arr=[skill+0xa8] stride 0xa8, hash +0xe0 ptr +0xe8 size +0xf0, count [skill+0xb0] vs [skill+0xdc]; bucket=(size-1)&key; chain next at entry+0xa0; key byte +0; miss->false. payload=0x144dcfb80(entry+8,rank); if (!payload) return false; GAS path: world->MainGameSubsystem 0x142f072e0(world+0x9e8,0x144d01be0); class checks (0x1448543e0 etc.); [obj+0x520] stride 0x108; alloc 0x60 via 0x144d37810, vtable 0x14793b100; event tag L'Bacchus.Event.Skill.Movie.End'(0x1479371c0) via 0x141304720+0x144394060; class checks 0x144ce7a90/0x144cfe830; 0x144df5fd0 retained delegate setup; weak context [obj+0x64]; queue or 0x144d18470; TMap at skill+0x2c8 via 0x14485e9b0/0x144dcec50; register callback 0x144dfb560(ctx,fn=0x144dcf9f0,vtable 0x14793b168); return true
```

Fields / offsets:

- `skill+0xa8 array stride 0xa8`
- `skill+0xb0 count`
- `skill+0xdc hash count`
- `skill+0xe0 hash inline`
- `skill+0xe8 ptr`
- `skill+0xf0 size`
- `entry+0 key`
- `entry+8 payload 0x98B`
- `entry+0xa0 next`
- `skill+0x2c8 GAS TMap`
- `obj vtable 0x14793b100`
- `callback vtable 0x14793b168`
- `string L'Bacchus.Event.Skill.Movie.End' 0x1479371c0`

Record blockers:

- GAS engine effect execution and 0x144dd01b0 cleanup are partial; object allocation/delegate wiring decoded at call level

Related functions: 0x144dcfb80 `effect.select_payload`, 0x144dfb560 `effect.register_cb`, 0x144df5fd0 `effect.on_retained_end`, 0x144dcf9f0 `effect.callback`

#### `effect.callback` — RetainedSkillEffectCallback

- **VA:** `0x144dcf9f0`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 18 bytes
- **Anchor SHA-256:** `e404fd9e431619fbd43d66e83b184da36e97028a4e347d3340f67d3ca72b1c33`  **Entry bytes:** `488b09807948007509c6414801e9ae07`
- **Role:** Registered callback: one-shot flag at ctx+0x48 then jumps cleanup 0x144dd01b0.

Pseudocode:

```text
if ([ctx+0x48]==0) { [ctx+0x48]=1; jmp 0x144dd01b0; } return
```

Fields / offsets:

- `ctx+0x48 flag`

Record blockers:

- 0x144dd01b0 cleanup partial

#### `effect.select_payload` — SelectSkillEffectPayloadForRank

- **VA:** `0x144dcfb80`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 111 bytes
- **Anchor SHA-256:** `c7bcf7f28662fb15fd536d01b05fbcc70409685d5b01f4fb1911bbae8dac957b`  **Entry bytes:** `b8030000004c8bc93bd00f4cc24533db`
- **Role:** Selects rank payload from effect entry: rank clamped 0..3, bucket via hash/chain, entries stride 0x30, match rank key.

Pseudocode:

```text
rank=clamp(rank,0,3); if ([entry+0x30]==[entry+0x5c]) return null; size=[entry+0x70]; bucket=(size-1)&rank; map = [entry+0x68] ? [entry+0x68] : entry+0x60; walk chain (next index at entry+0x28 or map next); entries stride 0x30; if [entry+0]==rank return entry+? payload ptr; return null
```

Fields / offsets:

- `entry+0x30`
- `entry+0x5c`
- `entry+0x60 inline map`
- `entry+0x68 ptr`
- `entry+0x70 size`
- `entry+0x28 chain`
- `bucket entry stride 0x30, key +0`

#### `effect.cleanup` — CleanupRetainedSkillEffect

- **VA:** `0x144dd01b0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 267 bytes
- **Anchor SHA-256:** `5be1448c793f4e7d0106c5f859cc24d9ea6f0955e6924b8c9e9b5d73219f51b6`  **Entry bytes:** `48895c2408574883ec20488bd94883c1`
- **Role:** Cleanup path for retained effect: resolves weak state, validates state+0x2d0 version/map, looks up entries +0x300.. and releases via 0x1411a2ed0.

Pseudocode:

```text
state=0x141504aa0(ctx+0x10); if (state && [state+0x2d0]) { validate version; lookups at state_map+0x300...; calls 0x1411a2ed0(...) cleanup callbacks; } return
```

Fields / offsets:

- `ctx+0x10 weak state`
- `state+0x2d0`
- `map offsets +0x300..`

Record blockers:

- Full cleanup internals not decoded

#### `apply.guard_enter` — ApplyRecursionGuardEnter

- **VA:** `0x144dd0a40`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 28 bytes
- **Anchor SHA-256:** `0eb282cdb8e6ae9a49a7db2fe41507416c30afcef144f0a54addf15d76c4d8d3`  **Entry bytes:** `8b056202d30385c0750688055c02d303`
- **Role:** Increments global ref-counted recursion guard 0x148b00ca8/0x148b00cac around apply.

Pseudocode:

```text
increment guard count at 0x148b00ca8/0x148b00cac
```

Fields / offsets:

- `global guard 0x148b00ca8, 0x148b00cac`

#### `apply.guard_exit` — ApplyRecursionGuardExit

- **VA:** `0x144dd0a60`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 17 bytes
- **Anchor SHA-256:** `d6f166d1ef7323a1a355d1590d2dd0d0828481c0cf88c960fcbb5d31b33c35e3`  **Entry bytes:** `832d4102d303017507c6053c02d30300`
- **Role:** Decrements/clears the global apply guard.

Pseudocode:

```text
decrement guard count at 0x148b00ca8/0x148b00cac
```

Fields / offsets:

- `global guard 0x148b00ca8, 0x148b00cac`

#### `apply.entry` — BCS_PlayerProgressSubsystem::ApplyFamSkill

- **VA:** `0x144deb9c0`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 26 bytes
- **Anchor SHA-256:** `927e4a77409233f8130c0f3b79197ba11609391daa0922b357daf17889aae411`  **Entry bytes:** `4885d27415483b9180060000750c4c8b`
- **Role:** Entry: resolves pending partner for a given primary skill (or zero) and tail-calls ApplyFamSkillCombo.

Pseudocode:

```text
if (!rdx || [this+0x680]!=rdx) r8=0; else r8=[this+0x688]; jmp 0x144deb9f0(this,rdx,r8)
```

Fields / offsets:

- `+0x680 pending primary`
- `+0x688 pending partner`

#### `apply.combo` — BCS_PlayerProgressSubsystem::ApplyFamSkillCombo

- **VA:** `0x144deb9f0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 401 bytes
- **Anchor SHA-256:** `63bb65a380822d62cf6a1d1eb6a6e6a3b4895853b9386af7e1bc8e16efb50578`  **Entry bytes:** `48895c241048896c2418565741564883`
- **Role:** Clears selection caches, stores active primary/partner, and invokes effect application for each.

Pseudocode:

```text
[+0x6b0]=0; [+0x698]=0; [+0x6a0]=0; [+0x6a8]=0; [+0x6ac]=-1; [+0x6b4]=-1; if (!A) return; partner=(r8==A)?0:r8; 0x144dedb30(this); [this+0x2b0]=A; append A to TArray [this+0x2b8]; if (partner) append partner; 0x144dd0a40(); 0x144dcef70(A,[this+0xb8],1); if (partner) 0x144dcef70(partner,[this+0xb8],1); 0x144dd0a60();
```

Fields / offsets:

- `+0x2b0 active primary`
- `+0x2b8 active skill TArray`
- `+0x6b0/+0x698/+0x6a0/+0x6a8/+0x6ac/+0x6b4 cache`
- `+0xb8 player context`

Related functions: 0x144dedb30 `apply.reset_active`, 0x144dcef70 `effect.apply_entry`, 0x144dd0a40 `apply.guard_enter`, 0x144dd0a60 `apply.guard_exit`

#### `apply.reset_active` — ResetActiveFamSkills

- **VA:** `0x144dedb30`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 94 bytes
- **Anchor SHA-256:** `bb99bd34fc2e3eaae7a294231dcaae588d2c9c08d28e3050e945650f5bcc39e8`  **Entry bytes:** `48895c2408574883ec304c8d89b80200`
- **Role:** Resets active skill array +0x2b8 and clears +0x2b0.

Pseudocode:

```text
0x1411400d0(this+0x2b8, 0); [this+0x2b0]=0;
```

Fields / offsets:

- `+0x2b8 TArray`
- `+0x2b0`

#### `effect.on_retained_end` — OnRetainedSkillEffectEndedSetup

- **VA:** `0x144df5fd0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 460 bytes
- **Anchor SHA-256:** `748ca90eb5939fc0a73722c10ff5544d13baeb12ade113ae84fd89b2b7da822b`  **Entry bytes:** `4885d20f84c201000053554883ec5880`
- **Role:** Delegate setup on object+0x5b8 after retained effect removal.

Pseudocode:

```text
entry 0x144df5fd0; binds/initializes delegate at object+0x5b8 for skill-effect end (call site from effect.dispatch)
```

Fields / offsets:

- `obj+0x5b8 delegate`

Record blockers:

- Body not fully decoded

#### `effect.register_cb` — RegisterRetainedEffectCallback

- **VA:** `0x144dfb560`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 201 bytes
- **Anchor SHA-256:** `3bb8cb4d4338f246914f3a456fc6561d22629902a68cb0c76806044891cb9bbc`  **Entry bytes:** `40534883ec2080b9a004000000498bd8`
- **Role:** Appends callback descriptor (stride 0x30) to object+0x548 array with 0x1030 tag grow when owner matches +0x4a0/+0x4b0; otherwise destroys fn struct.

Pseudocode:

```text
if ([obj+0x4a0]!=0 && [obj+0x4b0]==owner) { grow array obj+0x548 stride 0x30 via 0x14113f360; register {fn,ctx,vtable 0x14793b168}; } else destroy fn struct [rax+0x10];
```

Fields / offsets:

- `obj+0x548 callback array stride 0x30`
- `obj+0x4a0/+0x4b0 owner check`
- `fn struct vtable 0x14793b168`

Record blockers:

- 0x14113f360 grow internals engine-level not decoded

### Group `blessing` (4 records)

#### `bless.drink` — BCS_PlayerProgressSubsystem::BlessDrinkByDrinkID

- **VA:** `0x144dec630`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 1684 bytes
- **Anchor SHA-256:** `1d2bb38d2723a660cd3ac3ffaf6e9183229a1f9c91c2ef9da8faf6c2d671c094`  **Entry bytes:** `48895c24184889742420555741544155`
- **Role:** Increments blessing count for drinkID up to 16 and doubles matching drinks' alcohol (clamped +/-99) up to min(count,16) applications.

Pseudocode:

```text
count=0x144df1060(this,drinkID); if (count>=16) return 0; count++; insert/update map; for each container in {this+0xd8,this+0xc8,this+0x1f0,this+0x3f8,[this+0x1e8]+0x310}: for each drink: if ([drink+0x34]==drinkID && [drink+0x20]==this) { if ([drink+0xac] < min(count,16)) { [drink+0x4c]=clamp([drink+0x4c]*2.0f,-99,99); [drink+0xac]++; } } return count
```

Fields / offsets:

- `map +0x178`
- `drink+0x34 ID`
- `drink+0x20 owner subsystem`
- `drink+0x4c float alcohol`
- `drink+0xac int blessed times`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| count=4 before increment -> new count=5; drink+0xac=4 | min(5,16)=5>4 -> double alcohol, clamp, drink+0xac=5 | static-derived |
| count already 16 | return 0, no drink changes | static-derived |

Record blockers:

- Exact container types of +0xd8/+0xc8/+0x1f0/+0x3f8 are not name-resolved; scan and matching offsets confirmed.

Related functions: 0x144df1060 `bless.lookup`

#### `bless.get_alcohol` — GetBlessedAlcohol

- **VA:** `0x144df0bb0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 81 bytes
- **Anchor SHA-256:** `a59b155b3a76f74f9115d6e46141a8205897ed216cfbef8a9c33568656fcfd4e`  **Entry bytes:** `40534883ec20488bda4885d2750833c0`
- **Role:** Returns alcohol value after pending blessing doublings: doubles base [drink+0x4c] by max(0,min(count,16)-[drink+0xac]) times.

Pseudocode:

```text
n=min(0x144df1060(this,[drink+0x34]),16)-[drink+0xac]; if (n<0) n=0; if (n>16) n=16; v=[drink+0x4c]; repeat n times v*=2.0; return v
```

Fields / offsets:

- `drink+0x4c`
- `drink+0xac`
- `drink+0x34`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| count=3, drink+0xac=1, alcohol=12.0 | n=2 -> 48.0 | static-derived |

#### `bless.lookup` — GetBlessingCountByDrinkID (TMap lookup)

- **VA:** `0x144df1060`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 91 bytes
- **Anchor SHA-256:** `9d53205a22a169fbf0b50e460e38a5d624cd65bf3d798082ed8d854bc19c0c48`  **Entry bytes:** `8b81800100004c8bc93b81ac01000074`
- **Role:** TMap lookup at subsystem+0x178 returning blessing stack count for a drink ID.

Pseudocode:

```text
hash/bucket lookup: inline map fields +0x180 (count?), +0x1ac, +0x1b8 ptr, +0x1c0 size; returns int count or 0 if missing
```

Fields / offsets:

- `map at +0x178: +0x180 count? +0x1ac sentinel, +0x1b8 buckets, +0x1c0 size`

#### `bless.on_drank` — OnBartenderDrinkedForBlessing

- **VA:** `0x144df2f20`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 126 bytes
- **Anchor SHA-256:** `ad0527d37bb89d6cf5d8cde479ef4be97b6c90ba09f26b87771696560aa4d9cb`  **Entry bytes:** `48896c2418564883ec20488be9488bf2`
- **Role:** If blessing delegate at +0x460 is active, applies BlessDrinkByDrinkID to each non-null drink.

Pseudocode:

```text
if (!0x141505fd0(this+0x460)) return; for each non-null drink in array: 0x144dec630(this,[drink+0x34]);
```

Fields / offsets:

- `+0x460 delegate`
- `drink+0x34 drinkID`

### Group `command` (54 records)

#### `cmd.nv.dtor` — PlayFamAnimNoVoice::dtor/scalar-deleting

- **VA:** `0x144cd9a70`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 159 bytes
- **Anchor SHA-256:** `0e1e6a7961fc2da204738bae49704f335dbcf5d89a65508ea364df8ec50d7a85`  **Entry bytes:** `48895c2408574883ec20488d053797b9`
- **Role:** Slot 95 destructor scaffold: validates +0x120 guard, restores vtables NoVoice->PlayFamAnim->base, calls base cleanup 0x144cc9a50 and conditional free.

Pseudocode:

```text
if ([cmd+0x120]) ...; reset vtables to 0x147872b68 then 0x14785dfa8; call 0x144cc9a50; if (flag) 0x144d37880/free; return
```

Fields / offsets:

- `cmd+0x120 guard dword`

Related functions: 0x144cc9a50 (not a p43 function record), 0x141151540 (not a p43 function record)

#### `cmd.pfa.handler_finished` — PlayFamAnim::HandleFinished delegate

- **VA:** `0x144cdbb40`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 26 bytes
- **Anchor SHA-256:** `df2ff1380d78f9840b6471cf7e54cf7b6066e105b113fd8fe73fade506f758b9`  **Entry bytes:** `488b42204533c04885c0410f95c04c03`
- **Role:** Delegate target registered on handle+0x58 'HandleFinished'; increments count at [handle+0x20] then jumps to 0x144d6a5d0.

Pseudocode:

```text
[rdx+0x20] += ([rdx+0x20]!=0); jmp 0x144d6a5d0
```

Fields / offsets:

- `handle+0x20 count/active ref`

#### `cmd.kc.handler_finished` — PlayFamAnimKeepCamera::HandleKeepCameraProxyFinished

- **VA:** `0x144cdbb80`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 26 bytes
- **Anchor SHA-256:** `5ea5fa1c1783d369bdc26be1548450d3846ca0dfc7ff3a58d469a13fdab3ce3d`  **Entry bytes:** `488b42204533c04885c0410f95c04c03`
- **Role:** Delegate registered on proxy+0x58; increments count and jumps to 0x144d6b0a0.

Pseudocode:

```text
[rdx+0x20] += ([rdx+0x20]!=0); jmp 0x144d6b0a0
```

Fields / offsets:

- `proxy+0x20 count`

Record blockers:

- 0x144d6b0a0 body not decoded

#### `cmd.preloadanim.handler_opened` — PreloadFamAnim::HandleOpened delegate

- **VA:** `0x144cdbcb0`  **Confidence:** `partial-static`  **Anchor:** `linear_entry_prefix` size 26 bytes
- **Anchor SHA-256:** `e5bcfd6f65cd6ee6aede7628f12466ab07b6f6e1682878257194d8c919cb579b`  **Entry bytes:** `488b42204533c04885c0410f95c04c03`
- **Role:** Delegate bound to handle+0x30 as 'HandleOpened' (0x147938908); body not separately decoded.

Pseudocode:

```text
entry 0x144cdbcb0 linear function; registered by 0x144d6c720
```

Record blockers:

- 0x144cdbcb0 body not decoded

#### `cmd.pfa.handler_played` — PlayFamAnim::HandlePlayed delegate

- **VA:** `0x144cdbd60`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 26 bytes
- **Anchor SHA-256:** `254910647ac4202fdf8d914162f75045e34c1b1a6c6d200be548386453fa3947`  **Entry bytes:** `488b42204533c04885c0410f95c04c03`
- **Role:** Delegate target registered on handle+0x30 'HandlePlayed'; increments count at [handle+0x20] then jumps to 0x144d6a610.

Pseudocode:

```text
[rdx+0x20] += ([rdx+0x20]!=0); jmp 0x144d6a610
```

Fields / offsets:

- `handle+0x20`

#### `cmd.base.ctor` — BCS_ChobiCommand::ctor

- **VA:** `0x144d56330`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 112 bytes
- **Anchor SHA-256:** `10f2c47b30c254c542d839ebe6070618a984a667cff4cc0cfa24b3194f3ec12c`  **Entry bytes:** `48895c2408574883ec20488bd9e8bebf`
- **Role:** Base command constructor called by all Fam command constructors; writes base vtable 0x14785dfa8.

Pseudocode:

```text
call 0x1414f2300(this); call 0x14447e910(this); call 0x144ce7f70(); refcount 0x14141a2a0; *(this) = 0x14785dfa8; return this
```

Fields / offsets:

- `vtable=0x14785dfa8`
- `base class BCS_ChobiCommand`

Related functions: 0x14447e910 (not a p43 function record), 0x1414f2300 (not a p43 function record)

#### `cmd.base.slot85` — BCS_ChobiCommand::slot85

- **VA:** `0x144d563a0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 34 bytes
- **Anchor SHA-256:** `6019cccee0b8584c30b45c31a3516905854be557b69935a9add9aa0d1dabc4cd`  **Entry bytes:** `40534883ec20488bd9e8b2010000488b`
- **Role:** Base vtable slot 85 target inherited by most Fam commands (cleanup path after Execute/cancel).

Pseudocode:

```text
entry at 0x144d563a0; invoked via vtable slot 85; full body not separately decoded because derived slots 85 route here or override it
```

Record blockers:

- Base slot 85 body not fully decoded; semantics inferred from call placement only.

#### `cmd.delay` — ScheduleCommandDelay

- **VA:** `0x144d563d0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 398 bytes
- **Anchor SHA-256:** `acb3d7a9803860cfd105dce51da9efc61f23ca6b8c180903c153100d442be263`  **Entry bytes:** `40534883ec600f29742440488bd90f28`
- **Role:** Native command delay/timer scheduling helper taking float seconds in xmm0; used by PlayFamAnim and PlayFullscreenMovie.

Pseudocode:

```text
entry 0x144d563d0(cmd rcx, float seconds xmm0); creates/arms script command timer/delegate; body has 0x18e pdata bytes (not line-by-line reproduced here)
```

Fields / offsets:

- `float seconds parameter xmm0`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| PlayFamAnim delay fields +0xac=0.5, +0xa8=1, +0xb0=0.25 | caller computes 0.75f and calls 0x144d563d0 | 0x144d6a3b0 |

#### `cmd.base.slot92` — BCS_ChobiCommand::slot92

- **VA:** `0x144d56700`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 53 bytes
- **Anchor SHA-256:** `242172f2c49fef4e9d0492f85c676b3afc0954ed8ab59880ed0d41440daaa44e`  **Entry bytes:** `40534883ec2080b99000000000488bd9`
- **Role:** Base vtable slot 92 target inherited by commands that do not override deferred cancel/completion.

Pseudocode:

```text
entry at 0x144d56700; invoked via vtable slot 92; body not separately decoded
```

Record blockers:

- Base slot 92 body not fully decoded.

#### `cmd.ctx.get` — BCS_ChobiCommand::GetContext

- **VA:** `0x144d56740`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 5 bytes
- **Anchor SHA-256:** `18b70d4e90995c308fff7f13d10ba52a4c6a0faa5d55a1d1606d8f1ebd3209ca`  **Entry bytes:** `e95baf0000`
- **Role:** Leaf thunk that returns the script execution context used by command bodies.

Pseudocode:

```text
jmp 0x144d616a0
```

Notes: 6-byte unconditional jump; target 0x144d616a0 implemented below.

#### `cmd.player.validate` — ResolveCmdPlayerActor

- **VA:** `0x144d56c10`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 121 bytes
- **Anchor SHA-256:** `3df6078f2a212475288a3509483b2c22e5ee8eba0e0b6dd3d2048a789348545b`  **Entry bytes:** `4883ec284881c1e0010000e880de7afc`
- **Role:** Resolves ctx+0x1e0 weak pointer to a validated actor pointer.

Pseudocode:

```text
call 0x141504aa0(ctx+0x1e0 weak get); validate/return actor
```

Fields / offsets:

- `ctx+0x1e0`

#### `cmd.player.weak_get` — GetCmdPlayerActorWeak

- **VA:** `0x144d56ca0`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 12 bytes
- **Anchor SHA-256:** `cd48ab5b249b2e81d3891b3cadcf9f6060d76364506aba41b91c3dad0de97942`  **Entry bytes:** `4881c1e0010000e9f4dd7afc`
- **Role:** Weak-pointer resolution of the player actor from ctx+0x1e0.

Pseudocode:

```text
rcx += 0x1e0; jmp 0x141504aa0 (weak get)
```

Fields / offsets:

- `ctx+0x1e0 weak player actor ref`

#### `cmd.ctx.get_impl` — GetScriptContext implementation

- **VA:** `0x144d616a0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 117 bytes
- **Anchor SHA-256:** `4a9f325ed88ec7faab253f80ccf1156858b8545c78fdc9d65b37dc4522fd9d79`  **Entry bytes:** `40534883ec20488bd94885c9745c33c9`
- **Role:** Resolves and validates the active UCBS_ScriptInstance from a command/context argument using class 0x14447c740.

Pseudocode:

```text
if (!rcx) return null; x = 0x144ce7f70(0); if (global_flag && x) refcount_inc(x); r = 0x144486a90(rcx, &x); if (!r) return null; cls = 0x144ce7f70(0); if (cls && r && class chain valid) return r; return null
```

Fields / offsets:

- `checks class descriptor 0x14447c740 / 0x144ce7f70()`

#### `cmd.ctx.get_impl2` — GetScriptContext alternate entry

- **VA:** `0x144d61720`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 117 bytes
- **Anchor SHA-256:** `830d52c019bb95c67ed78ddcb959cbe8a45cb045c2bd8c7684b109ef86c4cc76`  **Entry bytes:** `40534883ec20488bd94885c9745c33c9`
- **Role:** Alternate context resolution entry used by condition/command helpers; shares class-validation pattern with 0x144d616a0.

Pseudocode:

```text
entry 0x144d61720; resolves/validates script context object (class 0x14447c740 family) with refcount guard; full tail not separately inspected
```

Notes: Called by FamTrickCutIn evaluator 0x144d91840 (b17 native.fam_trick_cutin_eval.calls_helper).

#### `cmd.pfa.ctor` — PlayFamAnim::ctor

- **VA:** `0x144d6a120`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 81 bytes
- **Anchor SHA-256:** `dcb85cc2fd3a95b6f57e6ea51d11a91a11ddcd4de6dd9b2e42ef33794da0fdcd`  **Entry bytes:** `40534883ec20488bd9e802c2feff488d`
- **Role:** Constructor for PlayFamAnim; writes vtable 0x147872b68.

Pseudocode:

```text
call 0x144d56330; call 0x14115eda0; *(this)=0x147872b68; return this
```

Fields / offsets:

- `vtable=0x147872b68`

#### `cmd.pfa.slot85` — PlayFamAnim::slot85

- **VA:** `0x144d6a180`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 81 bytes
- **Anchor SHA-256:** `cd4384bbfbaed6acaa5d4c822a23ae8425e5190c44f57306df8d9c969e7527cb`  **Entry bytes:** `40534883ec2080b9c000000000488bd9`
- **Role:** Slot 85 override: cancels or finishes playback depending on +0xc0/+0xc1 then cleans up.

Pseudocode:

```text
if ([cmd+0xc0] && [cmd+0xc1]) { [cmd+0xc0]=0; 0x144dae1b0([cmd+0xb8]); } else [cmd+0xc0]=0; 0x144d6a1e0(cmd); jmp 0x144d563a0
```

Fields / offsets:

- `cmd+0xc0`
- `cmd+0xc1`
- `cmd+0xb8`

#### `cmd.pfa.cleanup` — PlayFamAnim::Cleanup

- **VA:** `0x144d6a1e0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 449 bytes
- **Anchor SHA-256:** `ea02e188a686157a1a5a8e225dc16d9a70c6cd856f3811235245db4cf2dc590c`  **Entry bytes:** `405641564883ec384c8bb1b800000048`
- **Role:** Removes cmd from playback handle delegate arrays and clears cmd+0xb8.

Pseudocode:

```text
h=[cmd+0xb8]; 0x141486b20(h+0x30, cmd); 0x141486b20(h+0x58, cmd); [cmd+0xb8]=0
```

Fields / offsets:

- `handle+0x30 'HandlePlayed' callback array (count +0x38, stride 0x10)`
- `handle+0x58 'HandleFinished' callback array (count +0x60)`

#### `cmd.pfa.exec` — PlayFamAnim::Execute

- **VA:** `0x144d6a3b0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 539 bytes
- **Anchor SHA-256:** `d4b3ad3258c1e42d428dbc20a5842d777b31758ec0f76dcc828de7f2092f6cf2`  **Entry bytes:** `48895c2410488974241848897c242041`
- **Role:** Slot 84 Execute: resolves BCS_FamAnimationDataAsset, starts playback, binds HandlePlayed/HandleFinished delegates and schedules delay.

Pseudocode:

```text
0x144d6a1e0(cmd); [cmd+0xc0]=0; ctx=0x144d56740(cmd); actor=0x144d56c10(ctx); if (![cmd+0xa0] || ![cmd+0x98]) return false; if (*[cmd+0x98]==class 0x14447cc20) handle=0x144daf560([cmd+0xa0]+8); else { asset=0x144484390(cmd+0x98,cmd,0x144ce4430); if (!IsA(asset,0x144ce4430)) return false; handle=0x144daf620(cmd,asset,0); } [cmd+0xb8]=handle; if (handle) [cmd vt+0x2e8](cmd,handle); xmm0=[cmd+0xac]; [cmd+0xc0]=1; [cmd+0xc1]=[cmd+0xa8]; if ([+0xac]>0 && [+0xa8]!=0) delay=max(0,[+0xb0])+[+0xac]; else delay=[+0xac]; 0x144d563d0(cmd,delay); bind 'HandlePlayed'(0x147938790) to [handle+0x30], 'HandleFinished'(0x1479387a0) to [handle+0x58] via 0x144c9b3c0; [handle vt+0x2a0](); return true
```

Fields / offsets:

- `cmd+0x98 asset arg`
- `cmd+0xa0 secondary object`
- `cmd+0xb8 playback handle`
- `cmd+0xa8 bool delay flag`
- `cmd+0xac float delay`
- `cmd+0xb0 float extra delay`
- `cmd+0xc0 active flag`
- `cmd+0xc1 bool flag`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| +0xac=0.5, +0xa8=1, +0xb0=0.25 | delay=0.75 | max(0,[+0xb0])+[+0xac] |

Record blockers:

- 0x144daf560/0x144daf620 playback object internals not decoded

Related functions: 0x144d6a1e0 `cmd.pfa.cleanup`, 0x144d563d0 `cmd.delay`, 0x144cdbb40 `cmd.pfa.handler_finished`, 0x144cdbd60 `cmd.pfa.handler_played`

#### `cmd.pfa.post_finished` — PlayFamAnim::OnHandleFinished

- **VA:** `0x144d6a5d0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 49 bytes
- **Anchor SHA-256:** `adb909d27eb1a9f0b0ecf06ed13dd1e5ca3462497af57ee4917e406bf4683aad`  **Entry bytes:** `40534883ec2080b9c000000000488bd9`
- **Role:** Shared finished transition: if active, cleanup and tail base slot92.

Pseudocode:

```text
if (![cmd+0xc0]) return; [cmd+0xc0]=0; 0x144d6a1e0(cmd); jmp 0x144d56700
```

Fields / offsets:

- `cmd+0xc0`

#### `cmd.pfa.post_played` — PlayFamAnim::OnHandlePlayed

- **VA:** `0x144d6a610`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 195 bytes
- **Anchor SHA-256:** `a01cbab39555e4deb6bfb44394a723fc5aca9c005ce4215027db54e69b09be7a`  **Entry bytes:** `40534883ec2080b9c000000000488bd9`
- **Role:** Shared played transition: clears active, notifies virtual slot +0x2f0, and if [cmd+0xb0]>0 invokes actor callback 0x144da0a40.

Pseudocode:

```text
if (![cmd+0xc0]) return; [cmd vt+0x2f0](cmd); if (0.0f < [cmd+0xb0]) { ctx=0x144d56740(cmd); actor=0x144d56c10(ctx); 0x144dae870(handle); 0x144da0a40(actor,[cmd+0xb0],info); }
```

Fields / offsets:

- `cmd+0xc0`
- `cmd+0xb0`

Record blockers:

- 0x144da0a40 callback body not decoded

#### `cmd.pfa.slot92` — PlayFamAnim::slot92

- **VA:** `0x144d6a6e0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 72 bytes
- **Anchor SHA-256:** `7fc814e4bbbd934f00193fa381f1286939181f750b6310987d8adc9e67eb05d7`  **Entry bytes:** `40534883ec2080b9c000000000488bd9`
- **Role:** Slot 92 override: releases playback handle and cleans up, then tail-calls base slot92.

Pseudocode:

```text
0x144dae1b0([cmd+0xb8]); 0x144d6a1e0(cmd); jmp 0x144d56700
```

Fields / offsets:

- `cmd+0xb8`

#### `cmd.kc.ctor` — PlayFamAnimKeepCamera::ctor

- **VA:** `0x144d6a900`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 56 bytes
- **Anchor SHA-256:** `4a7ebbf74280c7c97a00383f33165e41017243bf28a08d5e487352b560124284`  **Entry bytes:** `40534883ec20488bd9e8b20e0000488d`
- **Role:** Constructor for PlayFamAnimKeepCamera; calls NoVoice ctor and writes vtable 0x1478731b8.

Pseudocode:

```text
call 0x144d6b7c0(NoVoice ctor); *(this)=0x1478731b8; return this
```

Fields / offsets:

- `vtable=0x1478731b8`

#### `cmd.kc.slot85` — PlayFamAnimKeepCamera::slot85

- **VA:** `0x144d6a980`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 335 bytes
- **Anchor SHA-256:** `e226bb7aa54f679b8b4f11a21d3b709048db3457079cc68bd41686652847db8d`  **Entry bytes:** `405356574883ec40488bf14c897c2430`
- **Role:** Slot 85 override (keep-camera specific); body partially decoded.

Pseudocode:

```text
entry 0x144d6a980; slot 85 override, 0x14f pdata bytes; calls into keep-camera cleanup
```

Record blockers:

- 0x144d6a980 body not fully decoded

#### `cmd.kc.slot21` — PlayFamAnimKeepCamera::slot21

- **VA:** `0x144d6aba0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 335 bytes
- **Anchor SHA-256:** `969c9318cbd40ca9855d3c214e95dc0db66bbcca9a8cfaa9c2b9b5ede493043e`  **Entry bytes:** `405356574883ec40488bf14c897c2430`
- **Role:** Vtable slot 21 override: removes KeepCameraProxyFinished delegate, clears +0x128, cancels proxy activity via 0x144d6b6a0(L'Destroyed'), then tail base 0x141452fb0.

Pseudocode:

```text
weak=0x141504aa0(cmd+0x128?); if (proxy) { name=0x141304350('HandleKeepCameraProxyFinished' 0x1479387b0); 0x141486b20(proxy+0x58, cmd); [cmd+0x128]=0; } if ([cmd+0x118]) { 0x144d6b6a0(cmd+0x118, L'Destroyed' 0x146992d70); [cmd+0x118]=0; } jmp 0x141452fb0
```

Fields / offsets:

- `cmd+0x128 weak proxy ref`
- `cmd+0x118 active object`
- `proxy+0x58 delegate array`

Related functions: 0x144d6b6a0 (not a p43 function record), 0x141452fb0 (not a p43 function record)

#### `cmd.kc.slot93` — PlayFamAnimKeepCamera::slot93

- **VA:** `0x144d6ad30`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 480 bytes
- **Anchor SHA-256:** `6475e03d0474467f252fd834dcfa6f38371e45593783849a684dea545fb2bda5`  **Entry bytes:** `405641574883ec6848899c2490000000`
- **Role:** Slot 93 override (keep-camera proxy setup); body partially decoded.

Pseudocode:

```text
entry 0x144d6ad30; slot 93 override, 0x1e0 pdata bytes
```

Record blockers:

- 0x144d6ad30 body not fully decoded

#### `kc.after_finished` — PlayFamAnimKeepCamera::OnProxyFinishedImpl

- **VA:** `0x144d6b0a0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 78 bytes
- **Anchor SHA-256:** `d55773d8de36b4db475df7a5b49126987daa5080105b3783d06f67f13bc840a0`  **Entry bytes:** `40534883ec20488b99180100004885db`
- **Role:** Continuation target of HandleKeepCameraProxyFinished 0x144cdbb80.

Pseudocode:

```text
entry 0x144d6b0a0(cmd, ...); keep-camera proxy finish handling; body not decoded
```

Record blockers:

- Body not decoded

#### `cmd.kc.slot92` — PlayFamAnimKeepCamera::slot92

- **VA:** `0x144d6b130`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 335 bytes
- **Anchor SHA-256:** `4833812794df0c8ba6c65871533b7ddef93a685ead79659f9b0a046188a3a8ee`  **Entry bytes:** `405356574883ec40488bf14c897c2430`
- **Role:** Slot 92 override (keep-camera specific); body partially decoded.

Pseudocode:

```text
entry 0x144d6b130; slot 92 override, 0x14f pdata bytes
```

Record blockers:

- 0x144d6b130 body not fully decoded

#### `cmd.nv.ctor` — PlayFamAnimNoVoice::ctor

- **VA:** `0x144d6b7c0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 122 bytes
- **Anchor SHA-256:** `5bfdca6dc7d53f2082f7b80c20f894e13e49bdf952b1f98739d0c0c81555f9cb`  **Entry bytes:** `40534883ec20488bd9e852e9ffff488d`
- **Role:** Constructor for PlayFamAnimNoVoice; calls PlayFamAnim ctor and writes vtable 0x147872ec0.

Pseudocode:

```text
call 0x144d6a120(PlayFamAnim ctor); call 0x14115eda0; *(this)=0x147872ec0; return this
```

Fields / offsets:

- `vtable=0x147872ec0`

#### `kc.camera_helper` — PlayFamAnimNoVoice::CameraCallbackHelper

- **VA:** `0x144d6b840`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 164 bytes
- **Anchor SHA-256:** `c604168bd1a7cd5c13c5b7e4fde863f98076eb12c072f34a487faf120535bb1a`  **Entry bytes:** `40534883ec4080b9e500000000488bd9`
- **Role:** Guard helper invoked by NoVoice slot94/registered callback: checks +0xe5/+0x111 guard and calls camera manager helper 0x144db60e0.

Pseudocode:

```text
if ([cmd+0xe5] && !([cmd+0x111])) { [cmd+0x111]=1; camMgr=0x142884850(); if (IsA(camMgr,0x144cfbcb0)) 0x144db60e0(camMgr,1,cmd+0xe8,0,...); }
```

Fields / offsets:

- `cmd+0xe5 bool`
- `cmd+0x111 guard byte`
- `cmd+0xe8 struct`
- `camera manager class 0x144cfbcb0`

Record blockers:

- 0x144db60e0 body partial

#### `cmd.nv.slot93` — PlayFamAnimNoVoice::slot93

- **VA:** `0x144d6b8f0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 76 bytes
- **Anchor SHA-256:** `e8229674d28cd73e9766b463217022e3126d5ab19c4b463679d77d75cdb997bd`  **Entry bytes:** `4883ec2866c7811001000000004c8bc1`
- **Role:** Slot 93 override: clears [cmd+0x110] word; if target handle non-null sets voice flags +0xb1/+0xb2 and registers voice callback when +0xe5 is set.

Pseudocode:

```text
[cmd+0x110]=0; if (rdx) { [rdx+0xb1]=1; [rdx+0xb2]=[cmd+0xc8]; if ([cmd+0xe5]!=0) 0x144485b40(cmd+0x40, fn 0x144d6b840); } return
```

Fields / offsets:

- `cmd+0x110 one-shot flag word`
- `cmd+0xc8 byte`
- `cmd+0xe5 bool`
- `target+0xb1/+0xb2`

Record blockers:

- Semantic names of +0xe5 and target+0xb1/+0xb2 are inferred from call site (hypothesis), while field writes are confirmed.

#### `cmd.nv.slot94` — PlayFamAnimNoVoice::slot94

- **VA:** `0x144d6b940`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 180 bytes
- **Anchor SHA-256:** `089754b26bd5726134b71b29d5c6d9883aac5743f3ca177aa37a5382f25a234d`  **Entry bytes:** `40534883ec3080b91001000000488bd9`
- **Role:** Slot 94 override: one-shot voice/camera setup; calls 0x144d6b840 and 0x144d6ba00, then voice object helper 0x144d70d40 when object class matches 0x1423e3b80.

Pseudocode:

```text
if ([cmd+0x110]!=0) return; [cmd+0x110]=1; 0x144d6b840(cmd); 0x144d6ba00(cmd); if ([cmd+0xd0] or [cmd+0xd8]) { obj=0x144484390(cmd+0xd0/[+0xd8],cmd,0x1423e3b80); if (IsA(obj,0x1423e3b80)) 0x144d70d40(cmd,obj,0,[cmd+0xe0],[cmd+0xe4]); }
```

Fields / offsets:

- `cmd+0x110 guard flag`
- `cmd+0xd0/+0xd8 object refs`
- `cmd+0xe0 int`
- `cmd+0xe4 byte`

Record blockers:

- 0x144d6ba00 (state/reference setup), 0x144d6b840 (camera helper wrapper), 0x144d70d40 (voice object helper) bodies not fully decoded

#### `nv.state_setup` — PlayFamAnimNoVoice::StateSetupHelper

- **VA:** `0x144d6ba00`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 811 bytes
- **Anchor SHA-256:** `e6e8f71deffaae780c0bb2422b3f765052e2b4c1b2885e953b6ee6c5e446e696`  **Entry bytes:** `4c8bdc49895b1849897b2055498d6bc8`
- **Role:** NoVoice slot94 helper: builds engine structs via 0x14447c650/0x14448bba0 and checks objects at +0x100/+0x108; 0x32b bytes, 196 insns.

Pseudocode:

```text
entry 0x144d6ba00(cmd); 0x14447c650/0x14448bba0 struct setup; if ([cmd+0x100] or [cmd+0x108]) resolves objects; internals partial
```

Fields / offsets:

- `cmd+0x100 object ref`
- `cmd+0x108 object ref`

Record blockers:

- 196-instruction body not fully decoded

#### `cmd.flipbook.ctor` — PlayFamFlipbook::ctor

- **VA:** `0x144d6bda0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 64 bytes
- **Anchor SHA-256:** `a0fd9c46759bada4e4796869891ebf565f0bafea805f08fe4c5e0927c05ccc18`  **Entry bytes:** `40534883ec20488bd9e882a5feff488d`
- **Role:** Constructor for PlayFamFlipbook; writes vtable 0x147873558.

Pseudocode:

```text
call 0x144d56330; call 0x14115eda0; *(this)=0x147873558; return this
```

Fields / offsets:

- `vtable=0x147873558`

#### `cmd.flipbook.exec` — PlayFamFlipbook::Execute

- **VA:** `0x144d6bde0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 148 bytes
- **Anchor SHA-256:** `95f2a41f10858cb01442fe3f91112fb3d977480273607eef8440a8873b26c36a`  **Entry bytes:** `48895c24084889742410574883ec2048`
- **Role:** Slot 84 Execute: resolves up to two UPaperFlipbook assets and calls 0x144cf5940; returns false.

Pseudocode:

```text
ctx=0x144d56740(cmd); actor=0x144d56c10(ctx); A=0x144d6bd30(cmd+0x98,cmd); if (!A) return false; if ([cmd+0xa8] && *([cmd+0xa8]+8)) B=0x144d6bd30([cmd+0xa8],cmd); else B=0; 0x144cf5940(actor,A,B,[cmd+0xb8]); return false
```

Fields / offsets:

- `cmd+0x98 flipbook A ref`
- `cmd+0xa8 second flipbook ref pair`
- `cmd+0xb8 flag byte`

Record blockers:

- 0x144cf5940 is a virtual dispatcher [actor vt+0x250]; concrete actor implementation not decoded

Related functions: 0x144cf5940 `flipbook.play_virtual`, 0x144d6bd30 `flipbook.resolve_asset`

#### `cmd.cutin.ctor` — PlayFamTrickCutIn::ctor

- **VA:** `0x144d6c0e0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 45 bytes
- **Anchor SHA-256:** `09f49c318b9753530f59d15029adaf68d1103ed13194fb53052e0dc8d147a6b5`  **Entry bytes:** `40534883ec20488bd9e842a2feff488d`
- **Role:** Constructor for BCS_ChobiCommand_PlayFamTrickCutIn; writes vtable 0x147873888.

Pseudocode:

```text
call 0x144d56330(base ctor); call 0x14115eda0; *(this)=0x147873888; return this
```

Fields / offsets:

- `vtable=0x147873888`

#### `cmd.cutin.exec` — PlayFamTrickCutIn::Execute

- **VA:** `0x144d6c2b0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 601 bytes
- **Anchor SHA-256:** `ca460946110084e9e1f17f1de4bfa465c4fc84e9072bd08755d01b68093d8389`  **Entry bytes:** `4056574883ec78488bf133c9e80f5af9`
- **Role:** Vtable slot 84 Execute for PlayFamTrickCutIn: resolves cut-in asset and plays the currently computed trick category; always returns false.

Pseudocode:

```text
asset=0x144484390(cmd+0x98,cmd,class 0x144d01cd0); if !IsA(asset,0x144d01cd0) return false; ctx=0x144d56740(cmd); player=0x144d56ca0(ctx); world=[cmd vt+0x170]; sub=0x142f072e0(world+0x9e8,0x144ce79b0); list=0x144df0ed0(player,&list); cat=0x144dce340(list); loc=0x144dce450(asset,cat); if (loc) { ok=0x144d58ca0(sub,&loc,cmd,[asset+0x78],&outId); if (ok) { script=0x1414f4400(cmd,0x14447c740); weak_sub=sub; 0x144d6be80(script+0x70,&weak_sub,script,&{loc,outId}); } } return false
```

Fields / offsets:

- `cmd+0x98 asset soft/object ref`
- `asset+0x78 float duration`
- `script+0x70 task TArray`

Record blockers:

- 0x144d58ca0 engine helper is decoded at flow level; 0x144d580a0 async task internals partial

Related functions: 0x144df0ed0 `cmd.active_skills`, 0x144dce340 `trick.combine_category`, 0x144dce450 `trick.lookup_cutin`, 0x144d58ca0 `cutin.play_entry`, 0x144d6be80 `cutin.completion_task`

#### `cmd.preloadanim.ctor` — PreloadFamAnim::ctor

- **VA:** `0x144d6c580`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 72 bytes
- **Anchor SHA-256:** `6ac51e553dcdad9b4df22e357ffebd0bda7d44037a638055bec1a64b6a4206f2`  **Entry bytes:** `40534883ec20488bd9e8a29dfeff488d`
- **Role:** Constructor for PreloadFamAnim; initializes default fields and writes vtable 0x147875bb0.

Pseudocode:

```text
call 0x144d56330; [this+0xa0]=1; [this+0x98]=0; [this+0xa8]=0; [this+0xb0]=0; [this+0xa4]=15.0f; *(this)=0x147875bb0; return this
```

Fields / offsets:

- `+0x98 asset ref`
- `+0xa0 bool enable default 1`
- `+0xa4 float delay default 15.0f (0x41f00000)`
- `+0xa8 playback handle`
- `+0xb0 active byte`

#### `cmd.preloadanim.cancel` — PreloadFamAnim::slot85

- **VA:** `0x144d6c5d0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 54 bytes
- **Anchor SHA-256:** `50bee33a710703b040f2e2abf00f36ecb6cb9d2a7717b1f3ea7437b97f5b9eb0`  **Entry bytes:** `40534883ec20488bd9c681b000000000`
- **Role:** Slot 85 cancel: clears active, releases handle through 0x144daffe0, cleans up and tail base slot85.

Pseudocode:

```text
[cmd+0xb0]=0; if ([cmd+0xa8]) 0x144daffe0(cmd,[cmd+0xa8]); 0x144d6c610(cmd); jmp 0x144d563a0
```

Fields / offsets:

- `cmd+0xa8 handle`
- `cmd+0xb0 active`

Record blockers:

- 0x144daffe0 body not decoded

#### `cmd.preloadanim.cleanup` — PreloadFamAnim::Cleanup

- **VA:** `0x144d6c610`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 271 bytes
- **Anchor SHA-256:** `d07716e0352ff49de14dd3a2508463ad8428d586cdd4a8861c474dd9c9094ea5`  **Entry bytes:** `405641564883ec284c8bb1a800000048`
- **Role:** Removes cmd from handle+0x30 'HandleOpened' delegate array and clears handle pointer.

Pseudocode:

```text
if ([cmd+0xa8]) 0x141486b20([cmd+0xa8]+0x30, cmd); [cmd+0xa8]=0
```

Fields / offsets:

- `handle+0x30 'HandleOpened' array`

#### `cmd.preloadanim.exec` — PreloadFamAnim::Execute

- **VA:** `0x144d6c720`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 258 bytes
- **Anchor SHA-256:** `a94cd430a7286cfb74d1baf234e31f5dbcdfca688b8fd5a6a416595a8c473fcb`  **Entry bytes:** `48895c2410574883ec20488bf9e8defe`
- **Role:** Slot 84 Execute: resolves/creates playback handle via 0x144db02b0, optionally starts playback, binds HandleOpened and schedules delay.

Pseudocode:

```text
0x144d6c610(cmd) cleanup; [cmd+0xb0]=0; ctx=0x144d56740; actor=0x144d56c10(ctx); if (![cmd+0x98]) return false; handle=0x144db02b0(cmd,[cmd+0x98]); [cmd+0xa8]=handle; if (!handle) return false; if ([cmd+0xa0]==0) { [handle vt+0x2a0](handle); [cmd+0xa8]=0; return false; } [cmd+0xb0]=1; 0x144d563d0(cmd,[cmd+0xa4]); bind 'HandleOpened'(0x147938908) to handle+0x30 via 0x144c9b3c0; [handle vt+0x2a0](handle); return true
```

Fields / offsets:

- `cmd+0x98 asset`
- `cmd+0xa0 enable`
- `cmd+0xa4 delay 15.0f`
- `cmd+0xa8 handle`
- `cmd+0xb0 active`

Record blockers:

- 0x144db02b0 body not decoded; HandleOpened handler 0x144cdbcb0 body not decoded

Related functions: 0x144d6c610 `cmd.preloadanim.cleanup`, 0x144db02b0 `preload.resolve_handle`, 0x144cdbcb0 `cmd.preloadanim.handler_opened`, 0x144d563d0 `cmd.delay`

#### `cmd.preloadanim.slot92` — PreloadFamAnim::slot92

- **VA:** `0x144d6c870`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 63 bytes
- **Anchor SHA-256:** `c267286da7a3cc84402fcafe6be3c1c74d30733b172f97f23fc00a70d40597c2`  **Entry bytes:** `40534883ec2080b9b000000000488bd9`
- **Role:** Slot 92 override; partial body.

Pseudocode:

```text
entry 0x144d6c870; slot 92 override, 0x3f pdata bytes
```

Record blockers:

- 0x144d6c870 body not decoded

#### `cmd.cutin.preload_ctor` — PreloadFamTrickCutIn::ctor

- **VA:** `0x144d6c8b0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 45 bytes
- **Anchor SHA-256:** `8b1e4253b242844eb77d49286b8c2c05c028bf32f9ef3872c798f1701dacf885`  **Entry bytes:** `40534883ec20488bd9e8729afeff488d`
- **Role:** Constructor for PreloadFamTrickCutIn; writes vtable 0x147875ef0.

Pseudocode:

```text
call 0x144d56330; call 0x14115eda0; *(this)=0x147875ef0; return this
```

Fields / offsets:

- `vtable=0x147875ef0`

#### `cmd.cutin.preload_exec` — PreloadFamTrickCutIn::Execute

- **VA:** `0x144d6c8e0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 385 bytes
- **Anchor SHA-256:** `4aa9401a174696983391ab5c93b82cb11a9b7376a69859ba479d455d66d42c6f`  **Entry bytes:** `48895c24184889742420574883ec4048`
- **Role:** Slot 84 Execute: preloads cut-in payload for the pending selected skill pair and returns false.

Pseudocode:

```text
asset=0x144484390(cmd+0x98,cmd,0x144d01cd0); if !IsA return false; ctx=0x144d56740(cmd); player=0x144d56ca0(ctx); world=[cmd vt+0x170]; sub=0x142f072e0(world+0x9e8,0x144ce79b0); pair=0x144df1ad0(player,&pair); cat=0x144dce340(pair); loc=0x144dce450(asset,cat); 0x144d590d0(sub,loc); return false
```

Fields / offsets:

- `cmd+0x98 asset`
- `player pending pair via 0x144df1ad0`

Related functions: 0x144df1ad0 `cmd.pending_pair`, 0x144dce340 `trick.combine_category`, 0x144dce450 `trick.lookup_cutin`, 0x144d590d0 `cutin.preload`

#### `nv.voice_helper` — PlayFamAnimNoVoice::VoiceObjectHelper

- **VA:** `0x144d70d40`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 568 bytes
- **Anchor SHA-256:** `757343757007c3f6f5012ba55c1cb617ad20a65121eeddc6f43df083c476d345`  **Entry bytes:** `40555657415641574881ec9000000045`
- **Role:** Called by NoVoice slot94 when voice-object class 0x1423e3b80 IsA matches; args (cmd, obj, 0, [cmd+0xe0], [cmd+0xe4]).

Pseudocode:

```text
entry 0x144d70d40(cmd,obj,r8=0,r9d=[cmd+0xe0],stack=[cmd+0xe4]); body not fully decoded (candidate voice playback/selection helper)
```

Fields / offsets:

- `cmd+0xe0 int`
- `cmd+0xe4 byte`
- `class 0x1423e3b80`

Record blockers:

- Body not decoded; exact voice selection semantics unconfirmed

#### `cmd.movie.wait_task` — PlayFullscreenMovie::CreateWaitTask

- **VA:** `0x144d80dc0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 455 bytes
- **Anchor SHA-256:** `6f445658e590a1f7de56e4465f6320e2c010229ab16ec8585a3bc472af02a2cb`  **Entry bytes:** `488bc4564883ec5048895808488bf248`
- **Role:** Registers a script wait task for a fullscreen movie request (0x1c7 pdata bytes, 124 insns); internals partial.

Pseudocode:

```text
entry 0x144d80dc0(scriptArray, weakSub, script, id); builds task objects and appends to script+0x70; full body partial
```

Record blockers:

- 0x144d80dc0 full body not decoded

#### `cmd.movie.ctor` — PlayFullscreenMovie::ctor

- **VA:** `0x144d80f90`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 93 bytes
- **Anchor SHA-256:** `183afafac5c67ef93ce0cd75cb7e7bdfbbf6a0ed3ee2fd05cecc3f04b3c3c4e2`  **Entry bytes:** `40534883ec20488bd9e89253fdff488d`
- **Role:** Constructor for PlayFullscreenMovie; sets wait/flag defaults and delay 15.0f; vtable 0x147873ef0.

Pseudocode:

```text
call 0x144d56330; call 0x14115eda0; *(this)=0x147873ef0; word[+0xa8]=1 (a8=1,a9=0); [+0xaa]=0; [+0xac]=15.0f; [+0xb4]=0; [+0xb8]=0; [+0xc0]=0; return this
```

Fields / offsets:

- `+0x98 asset ref`
- `+0xa8 wait bool default 1`
- `+0xa9 byte default 0`
- `+0xaa byte default 0`
- `+0xac float delay default 15.0f`
- `+0xb0 weak subsystem`
- `+0xb8 callback id`
- `+0xc0 request id`

#### `cmd.movie.exec` — PlayFullscreenMovie::Execute

- **VA:** `0x144d812a0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 675 bytes
- **Anchor SHA-256:** `62abfe100e03c26acabf9598ade12d3770d2af88aba79d261327cc367d0b4e9d`  **Entry bytes:** `4053565741574883ec48488bd94881c1`
- **Role:** Slot 84 Execute: cancels prior request, resolves movie asset, calls subsystem 0x144d5a180, registers wait task/callback when wait flags set.

Pseudocode:

```text
if (weak [cmd+0xb0]) 0x144c5a0f0(mgr+0x38,[cmd+0xb8]); clear +0xb8/+0xb0/+0xc0; asset=0x144484390(cmd+0x98,cmd,class thunk 0x143c1d6a0); if (!IsA) return false; world=[cmd vt+0x170]; sub=world->sub[0x9e8]; if (!0x144d5a180(sub,asset,cmd,[cmd+0xa9],[cmd+0xaa],&outId)) return false; if ([cmd+0xa8] || [cmd+0xa9]) { script=0x1414f4400(cmd,0x14447c740); 0x144d80dc0(script+0x70,&weak_sub,script,&{weak_sub,outId}); if ([cmd+0xa8]) { store weak sub +0xb0; [cmd+0xc0]=outId; 0x144d80150(sub+0x38,&weak,cmd,fn 0x144d81550); 0x144d563d0(cmd,[cmd+0xac]); return true; } } return false
```

Fields / offsets:

- `cmd+0x98 asset`
- `cmd+0xa8 wait`
- `cmd+0xa9/+0xaa flags passed to 0x144d5a180`
- `cmd+0xac delay 15.0f`
- `cmd+0xb0 weak sub`
- `cmd+0xb8 old callback id`
- `cmd+0xc0 active request id`

Record blockers:

- 0x144d5a180 (play helper), 0x144d80dc0 (wait task creation), 0x144d80150/0x144d81550 (callback registration) bodies partial/not decoded

Related functions: 0x144d5a180 `movie.play_helper`, 0x144d80dc0 `cmd.movie.wait_task`, 0x144d81550 `cmd.movie.done_cb`, 0x144d563d0 `cmd.delay`

#### `cmd.movie.done_cb` — PlayFullscreenMovie::CompletionCallback

- **VA:** `0x144d81550`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 50 bytes
- **Anchor SHA-256:** `f61c636e5168c4a8c4e1962cc0d61115289c3adb7cb4aa9e33939b791eea610c`  **Entry bytes:** `40534883ec20488bd93b91c000000075`
- **Role:** Callback target registered by 0x144d80150 for movie completion (0x32 bytes).

Pseudocode:

```text
entry 0x144d81550; small 50-byte completion callback; body not fully decoded
```

Record blockers:

- 0x144d81550 body not fully decoded

#### `anim.release_handle` — ReleaseFamAnimationHandle

- **VA:** `0x144dae1b0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 118 bytes
- **Anchor SHA-256:** `1b08d9edcfff5a8811f8eea9a7670069c0c1073eaaa6dd1413f3465367c9e9e5`  **Entry bytes:** `40534883ec2080b9b300000000488bd9`
- **Role:** Called from PlayFamAnim slots 85/92 with handle +0xb8 to release playback.

Pseudocode:

```text
call site 0x144d6a180/0x144d6a6e0: 0x144dae1b0(handle); body not decoded
```

Record blockers:

- Helper body not decoded

#### `anim.start_direct` — StartFamAnimationFromDescriptor

- **VA:** `0x144daf560`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 184 bytes
- **Anchor SHA-256:** `f6a5cd45bd5c9d33dca14b2207096f8018f77935842909bea965fad90748eb06`  **Entry bytes:** `48895c2410555641564883ec204c8bf1`
- **Role:** Playback-start helper called by PlayFamAnim::Execute when cmd+0x98 is a BCS_ScriptInstance/descriptor (class 0x14447cc20), using [+0xa0]+8.

Pseudocode:

```text
call site 0x144d6a3b0: handle=0x144daf560([cmd+0xa0]+8); body not decoded
```

Record blockers:

- Helper body not decoded

#### `anim.start_asset` — StartFamAnimationFromAsset

- **VA:** `0x144daf620`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 217 bytes
- **Anchor SHA-256:** `57c84e4076190f5835c0fa3ced42f3a16831e2e6e5f61d658320e7f5b279ae0d`  **Entry bytes:** `48896c2410565741564883ec204c8bf1`
- **Role:** Playback-start helper called by PlayFamAnim::Execute with (cmd, animation asset, 0); returns handle stored at cmd+0xb8.

Pseudocode:

```text
call site 0x144d6a3b0: handle=0x144daf620(cmd,asset,0); body not decoded
```

Record blockers:

- Helper body not decoded

#### `anim.release_preload_handle` — ReleasePreloadHandleHelper

- **VA:** `0x144daffe0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 48 bytes
- **Anchor SHA-256:** `18a959158680c56e07e992c212ea1980675ccaa75b392ba3c9e9c52610aec1cb`  **Entry bytes:** `40534883ec2080796800488bd9751bc6`
- **Role:** Called by PreloadFamAnim slot85 cancel with cmd and handle +0xa8 to release preload handle.

Pseudocode:

```text
entry 0x144daffe0(cmd,handle); body not decoded
```

Record blockers:

- Body not decoded

#### `preload.resolve_handle` — ResolvePreloadPlaybackHandle

- **VA:** `0x144db02b0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 289 bytes
- **Anchor SHA-256:** `022c339396f7eada53a74499058c70e0bd6569c1d8cd39b202e66298ac16275b`  **Entry bytes:** `48895c241848896c2420564881ecc000`
- **Role:** Called by PreloadFamAnim Execute to resolve/create playback handle from asset arg; result stored +0xa8.

Pseudocode:

```text
entry 0x144db02b0(cmd, asset); returns handle stored [cmd+0xa8]; body not decoded (0x121 bytes)
```

Record blockers:

- 0x121-byte body not decoded

#### `nv.camera_apply` — CameraManagerApplyHelper

- **VA:** `0x144db60e0`  **Confidence:** `partial-static`  **Anchor:** `linear_entry_prefix` size 61 bytes
- **Anchor SHA-256:** `ed92e9ab9f946e9a5734ff433c4e460c08449b014abd236d549e4bc4cf2ab59d`  **Entry bytes:** `440fb65424384533dbf30f105424300f`
- **Role:** Called by NoVoice camera helper 0x144d6b840 with camera manager, flag 1, cmd+0xe8 struct and args.

Pseudocode:

```text
entry 0x144db60e0(camMgr,1,cmd+0xe8,0,...); body not decoded
```

Record blockers:

- Body not decoded

### Group `condition` (8 records)

#### `cond.base.ctor` — CBS_Condition::ctor

- **VA:** `0x14447e970`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 43 bytes
- **Anchor SHA-256:** `be450e2acc5e4db0e16a93f93b4a99761699dcdc711ea4e19617f91177248207`  **Entry bytes:** `40534883ec20488bd9e872b206fd488d`
- **Role:** Base condition constructor: calls base ctor 0x1414e9bf0, writes vtable 0x147565030, zeroes bNegate +0x28 and ActiveInstance +0x2c.

Pseudocode:

```text
call 0x1414e9bf0(this); *(this)=0x147565030; [this+0x28]=0; [this+0x2c]=0; return this
```

Fields / offsets:

- `bNegate +0x28 byte`
- `ActiveInstance +0x2c weak ptr`
- `vtable 0x147565030`

#### `cmp.i32` — CompareInt32Op

- **VA:** `0x14448d300`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 28 bytes
- **Anchor SHA-256:** `81218efc963df362ff3c62c41632503bd14dcd37a68aff2a20f22df2e281ab94`  **Entry bytes:** `80f90577414c8d0df42cb7fb0fb6c141`
- **Role:** Op dispatch for 32-bit comparison: cases 0..5; out-of-range returns false.

Pseudocode:

```text
switch(ecx) { 0: ==; 1: !=; 2: <; 3: <=; 4: >; 5: >=; default: false } on edx vs r8d
```

Fields / offsets:

- `jump table 0x14448d34c`
- `Op enum 0..5`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| Op=5, lhs=3, rhs=4 | false | setl |
| Op=99 | false | default |

#### `cond.chobi.ctor` — BCS_ChobiCondition::ctor

- **VA:** `0x144ce1ef0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 33 bytes
- **Anchor SHA-256:** `795d24f73641244850a52797382076eb26860cfa2bf27b2abfb1f29abb73cbbc`  **Entry bytes:** `40534883ec20488bd9e872ca79ff488d`
- **Role:** Chobi condition constructor: calls CBS_Condition ctor and writes vtable 0x147894038.

Pseudocode:

```text
call 0x14447e970(this); *(this)=0x147894038; return this
```

Fields / offsets:

- `vtable 0x147894038`

#### `cmp.i64` — CompareInt64Op

- **VA:** `0x144d61630`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 28 bytes
- **Anchor SHA-256:** `e59e21e274bbc9ead21a92f93ace39bffb3cbab59eee3af717e5098706475b62`  **Entry bytes:** `80f90577414c8d0dc4e929fb0fb6c141`
- **Role:** Op dispatch for 64-bit comparison: cases 0..5 Equal/NotEqual/Less/LessOrEqual/Greater/GreaterOrEqual; out-of-range returns false.

Pseudocode:

```text
switch(ecx) { case 0: return rdx==r8; case 1: return rdx!=r8; case 2: return rdx<r8; case 3: return rdx<=r8; case 4: return rdx>r8; case 5: return rdx>=r8; default: return false; }
```

Fields / offsets:

- `jump table 0x144d6167c`
- `Op enum ECBS_CompareOp 0..5`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| Op=5, lhs=4, rhs=4 | true | setge |
| Op=6 | false | out-of-range default |

#### `cond.tablelevel.ctor` — BCS_ChobiCondition_FamTableLevel::ctor

- **VA:** `0x144d916e0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 55 bytes
- **Anchor SHA-256:** `cec21e526959981e4f0a0a9a9a11a485a78856fe1f10875483a80b805760de9d`  **Entry bytes:** `40534883ec20488bd9e8120c76fc488b`
- **Role:** FamTableLevel condition constructor: sets Op=Equal(0) at +0x38, Value=1 at +0x3c, vtable 0x1478987d0.

Pseudocode:

```text
call 0x1414f2300(this); call 0x144ce1ef0(base); *(this)=0x1478987d0; [this+0x38]=0; [this+0x3c]=1; return this
```

Fields / offsets:

- `Op +0x38 byte default 0 Equal`
- `Value +0x3c int32 default 1`
- `vtable 0x1478987d0`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| cooked trailing If serializes Value=4, no Op | Op defaults to Equal(0), Value=4 -> predicate level == 4 | b17 native.fam_table_level_ctor + cutin checks |

#### `cond.tablelevel.eval` — BCS_ChobiCondition_FamTableLevel::Evaluate

- **VA:** `0x144d91720`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 212 bytes
- **Anchor SHA-256:** `cfa7d642bf6b4dc59e4677786495a0a6111bbeb95b41078321a03c3afa5b0a1b`  **Entry bytes:** `4889742410574883ec20488b01488bf1`
- **Role:** Evaluates current FamTableLevel (via 0x144e0b900) OP Value with 32-bit comparator 0x14448d300.

Pseudocode:

```text
world=[this vt+0x170]; subsystem=0x142f072e0(world,class 0x144cfba40); level=0x144e0b900(subsystem); ecx=[this+0x38]; edx=level; r8d=[this+0x3c]; jmp 0x14448d300;
```

Fields / offsets:

- `+0x38 Op`
- `+0x3c Value`
- `vtable+0x170 world`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| Op=Equal, level=4, Value=4 | true | comparator case 0 |
| Op=GreaterOrEqual, level=3, Value=4 | false | comparator case 5 |

Related functions: 0x144e0b900 `level.table_level_getter`, 0x14448d300 `cmp.i32`

#### `cond.cutin.ctor` — BCS_ChobiCondition_FamTrickCutIn::ctor

- **VA:** `0x144d91800`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 50 bytes
- **Anchor SHA-256:** `3b4d9d3055509143ea3cb227448b0b8e1137f2e93822e28740ea7e3bb34adad9`  **Entry bytes:** `40534883ec20488bd9e8f20a76fc488b`
- **Role:** FamTrickCutIn condition constructor: Op +0x38=0 Equal, Value +0x39=0 None, vtable 0x147898ac8.

Pseudocode:

```text
call 0x1414f2300; call 0x144ce1ef0; *(this)=0x147898ac8; [this+0x38]=0; [this+0x39]=0; return this
```

Fields / offsets:

- `Op +0x38 byte default 0 Equal`
- `Value +0x39 byte default 0 None`
- `vtable 0x147898ac8`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| cooked entry If no serialized props | Op=Equal, Value=None -> computed trick category == 0 | b17 native.fam_trick_cutin_ctor + cutin checks |

#### `cond.cutin.eval` — BCS_ChobiCondition_FamTrickCutIn::Evaluate

- **VA:** `0x144d91840`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 124 bytes
- **Anchor SHA-256:** `729d658a2df2ce024aa0ba1237f56079d9155606780b6a93735db20501c9772b`  **Entry bytes:** `40534883ec30488bd9e8324ffcff4885`
- **Role:** Evaluates computed EBCS_FamTrickCutIn category OP Value with 64-bit comparator 0x144d61630.

Pseudocode:

```text
ctx=0x144d56780(this); player=0x144d56ca0(ctx); list=0x144df0ed0(player,&list); cat=0x144dce340(list); ecx=[this+0x38]; edx=cat; r8b=[this+0x39]; jmp 0x144d61630
```

Fields / offsets:

- `+0x38 Op`
- `+0x39 Value`
- `active list 0x144df0ed0`
- `category 0x144dce340`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| Value=None(0), computed=Bottle(1) | false (then Else switch) | comparator Equal |
| Value=Bottle(1), computed=Bottle(1) | true | switch case Bottle |

Related functions: 0x144d56780 (not a p43 function record), 0x144d56ca0 `cmd.player.weak_get`, 0x144df0ed0 `cmd.active_skills`, 0x144dce340 `trick.combine_category`, 0x144d61630 `cmp.i64`

### Group `cost` (9 records)

#### `cost.adjust` — BCS_PlayerProgressSubsystem::CostAdjust

- **VA:** `0x144decd20`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 177 bytes
- **Anchor SHA-256:** `bed11e5281e0d05db06994ae29d670d5f64c950e9599363577071b8718126636`  **Entry bytes:** `4883ec680f297424500f28f20f297c24`
- **Role:** Sanitizes multipliers (non-finite or <0 -> 1.0f) and returns clamp(floor(x*m1*m2), 0, 2147483647).

Pseudocode:

```text
m1=sanitize(xmm1); m2=sanitize(xmm2); d=(double)xmm0*(double)m1*(double)m2; return clamp((int)floor(d),0,2147483647.0)
```

Fields / offsets:

- `double 2147483647.0 at 0x14695a190`
- `float -0.5 at 0x146926430`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| x=10, base=-1.0f, mult=2.0f | 20 | base sanitized to 1.0f |
| x=3, base=0.5f, mult=0.5f | 0 (floor 0.75) |  |
| x=-5, base=1, mult=1 | 0 (clamped) |  |

#### `cost.level_item_cost` — GetGameLevelSkillChangeCost

- **VA:** `0x144df0840`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 251 bytes
- **Anchor SHA-256:** `be298a015e75420c64fd62d6605099c37890f3ea46598028fe053d3896907987`  **Entry bytes:** `4c8bdc49895b1049897318574883ec40`
- **Role:** Finds item entry in GameLevel FamSkillItems pool (stride 0x38) and returns +0x30 ChangeCost or -1.

Pseudocode:

```text
for entry in gl+0x138[0..gl+0x140] stride 0x38: if (soft compare entry->item == item) return [entry+0x30]; return -1
```

Fields / offsets:

- `gl+0x138/+0x140`
- `entry+0x30 cost`

#### `cost.level_pair_cost` — GetGameLevelComboChangeCost

- **VA:** `0x144df0940`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 412 bytes
- **Anchor SHA-256:** `8b5c0912a1c63c9ed5e197f22e6b4151ed67d2fc560cf0e961cc9456dcd7324b`  **Entry bytes:** `488bc448895810488968184889702057`
- **Role:** Scans GameLevel FamSkillCombos (stride 0x68) for matching non-random primary/partner pair and returns entry+0x60 cost or -1.

Pseudocode:

```text
for entry in gl+0x150[0..gl+0x158] stride 0x68: if ([entry+0] bRandomPair!=0) continue; match primary soft ref [entry+8]; if (skillB==null) require [entry+0x38]==0 else match partner [entry+0x30]; if match return [entry+0x60]; return -1
```

Fields / offsets:

- `gl+0x150/+0x158`
- `entry+0 bRandomPair`
- `entry+8 primary`
- `entry+0x30 partner`
- `entry+0x38`
- `entry+0x60 cost`

#### `cost.alcohol_max` — GetCurrentFamAlcoholMax

- **VA:** `0x144df0df0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 219 bytes
- **Anchor SHA-256:** `0fc794b9f083c1e243d1eb7d238ab2680596d9bda508e674151bf5c4f6808360`  **Entry bytes:** `48895c241048896c2418574883ec3048`
- **Role:** Computes current Fam alcohol max: subsystem 0x144df17e0(this), round index [sub+0x274]+1 (default 1), current GameLevel 0x144e0a880(sub), round entry+8 (FamAlcoholMax) scaled by BCS_DifficultyModifiers+0x48 (FamAlcoholMaxMultiplier, sanitized to 1.0f if non-finite or negative), then (int)cvtsd2si(2.0*mult*base - 0.5) >> 1 with minimum 1; returns 12 if subsystem or GameLevel unavailable.

Pseudocode:

```text
sub=0x144df17e0(this); idx=sub?[sub+0x274]+1:1; sub=0x144df17e0(this); if (!sub) return 12; gl=0x144e0a880(sub); if (!gl) return 12; diff=0x144e0ab30(sub); entry=0x144de6b00(gl,idx); base=[entry+8]; mult=[diff+0x48]; if (!finite(mult)||mult<0.0f) mult=1.0f; v=(int)cvtsd2si(2.0*(double)mult*(double)base - 0.5); return max(1, v>>1)
```

Fields / offsets:

- `sub+0x274 zero-based round index`
- `entry+8 FamAlcoholMax`
- `diff+0x48 FamAlcoholMaxMultiplier`
- `double 0.5 at 0x146926380`
- `default return 12`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| base=4, mult=1.0, default MXCSR | 2.0*1.0*4.0-0.5=7.5 -> cvtsd2si=8 -> 8>>1=4 -> max(1,4)=4 | static-derived from 0x144df0e81-0x144df0eaf; MXCSR rounding mode affects tie cases |

Related functions: 0x144df17e0 `sub.get_state`, 0x144e0a880 `level.current_asset`, 0x144e0ab30 `sub.fam_table`, 0x144de6b00 `level.round_entry`

Notes: Instruction at 0x144df0ea1 is cvtsd2si (not cvttsd2si as p08 labeled): conversion honors MXCSR rounding mode (default round-to-nearest-even). Vector base=4,mult=1.0 -> 7.5 -> 8 -> 8>>1=4 under default MXCSR.

#### `cost.change_cost` — GetFamRuleChangeCost

- **VA:** `0x144df1400`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 578 bytes
- **Anchor SHA-256:** `9b5d62f6cbfb989bf353c58940127cee772263691ef3718466ef6a6599339687`  **Entry bytes:** `48895c241048896c2418488974242057`
- **Role:** Computes Fam rule-change cost. Primary: if a combo is selected (byte +0x690 or partner +0x688 nonnull) and the GameLevel has combo entries, use cached combo cost +0x694 unless -1, else lookup pair cost 0x144df0940; otherwise lookup single item change cost 0x144df0840. Applies CostAdjust(max(0,costVal), +0x39c, difficultyModifiers+0x38 or 1.0f). Fallback when costVal==-1: CostAdjust(max(0,[+0x678]+1) * max(0,GetRoundCostBase(currentGameLevel, round+1 or default 10)), +0x39c, mult).

Pseudocode:

```text
if ([this+0x674] != [this+0x37c]) { [this+0x678]=0; [this+0x698]=0; [this+0x6a0]=0; [this+0x6b0]=0; [this+0x6a8]=0; [this+0x6ac]=-1; [this+0x6b4]=-1; [this+0x674]=[this+0x37c]; } pendingPrimary=[this+0x680]; sub=0x144df17e0(this); gl=sub?0x144e0aec0(sub,0x144e0add0(sub)):0; comboSelected=(byte [this+0x690]!=0 || [this+0x688]!=0); if (comboSelected && gl && [gl+0x158]!=0) { costVal=[this+0x694]; if (costVal==-1) costVal=0x144df0940(gl,pendingPrimary,[this+0x688]); } else costVal=0x144df0840(gl,pendingPrimary); sub2=0x144df17e0(this); mult=sub2?[0x144e0ab30(sub2)+0x38]:1.0f; if (costVal != -1) { x=max(0,costVal); return 0x144decd20(x,[this+0x39c],mult); } if (byte [this+0x6c0]==0 || 0x141504aa0(&[this+0x6b8])!=pendingPrimary) { weak-assign [this+0x6b8]=pendingPrimary via 0x141502df0 (refcount guard 0x14141a2a0); [this+0x6c0]=1; } sub=0x144df17e0(this); curLevel=sub?0x144e0a880(sub):0; idx=sub?[sub+0x274]+1:1; base=curLevel?0x144de6ab0(curLevel,idx):10; x=max(0,[this+0x678]+1); y=max(0,base); return 0x144decd20(x*y,[this+0x39c],mult)
```

Fields / offsets:

- `+0x37c/+0x674 cache key`
- `+0x678 reroll/change counter`
- `+0x680 pending primary item`
- `+0x688 pending partner item`
- `+0x690 combo-selected byte`
- `+0x694 cached combo cost (-1 = lookup)`
- `+0x39c base cost multiplier`
- `+0x698/+0x6a0/+0x6a8/+0x6ac/+0x6b0/+0x6b4 selection cache`
- `+0x6b8/+0x6c0 weak pending-primary cache`
- `subsystem resolved via 0x144df17e0(this)`
- `sub+0x274 zero-based round index`
- `gl+0x158 combo entry count`
- `diff+0x38 FamRuleChangeCostMultiplier (via 0x144e0ab30)`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| costVal=100, +0x39c=1.0, diff+0x38=1.0 | CostAdjust(100,1,1)=100 | static-derived |
| costVal=-1, +0x678=2, curLevel nonnull and GetRoundCostBase returns 10, +0x39c=1, mult=1 | CostAdjust(max(0,3)*max(0,10))=30 | static-derived |
| costVal=-1, curLevel null, +0x678=0 | base defaults 10 -> 1*10=10 | static-derived 0x144df15e4 mov ecx,0xa |

Related functions: 0x144df0940 `cost.level_pair_cost`, 0x144df0840 `cost.level_item_cost`, 0x144decd20 `cost.adjust`, 0x144de6ab0 `level.combo_count`, 0x144e0ab30 `sub.fam_table`, 0x144e0a880 `level.current_asset`, 0x144df17e0 `sub.get_state`, 0x144e0aec0 `level.resolve_asset`, 0x144e0add0 `level.current_index`

Notes: Disassembly loads [this+0x678], clamps it nonnegative and tests sign before the primary return, but the code is dead-sign-guarded and xmm0 passed to CostAdjust is max(0,costVal); the reroll count multiplies only in the fallback costVal==-1 branch.

#### `cost.free_changes` — GetFreeChangeCountPerTurn

- **VA:** `0x144df16c0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 39 bytes
- **Anchor SHA-256:** `45719ad2545d53a99a33b6e76a9378d05d1711fd48c9073e3d4736f7ea573b24`  **Entry bytes:** `4883ec28e8470300004885c07414488b`
- **Role:** Returns soul free-change counter clamped >=0 from SoulSubsystem: [soul+0x2b4]+[soul+0x24c].

Pseudocode:

```text
soul=0x144df1a10(this); if (!soul) return 0; return max(0, 0x144e2da80(soul))
```

Fields / offsets:

- `soul+0x2b4`
- `soul+0x24c`

#### `cost.soul_lookup` — GetSoulSubsystemFromContext

- **VA:** `0x144df1a10`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 174 bytes
- **Anchor SHA-256:** `e8c2fcd9a7902bfe69f6ce023fdc6b4ee3656177b908c81d84400f3eba308b41`  **Entry bytes:** `48895c2408574883ec20488bd9e86e5c`
- **Role:** Resolves BCS_SoulSubsystem (class 0x144cff6e0) from world/player context via 0x142f07690.

Pseudocode:

```text
world=0x142f07690(this); return find subsystem world class 0x144cff6e0
```

Fields / offsets:

- `class 0x144cff6e0`

#### `cost.pay_change` — PayFamRuleChangeCost

- **VA:** `0x144df3310`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 372 bytes
- **Anchor SHA-256:** `556c636fa3c8be74ae57b9faecfed3233a7fc387433df4876a8baa8a3f396d3a`  **Entry bytes:** `405356574883ec30488bd9e8e0e0ffff`
- **Role:** Pays the computed Fam rule-change cost from BCS_PlayerProgressSubsystem currency +0x238 (copied from GameManager+0xdc at subsystem init), calls 0x144e12810 to write the new currency, always increments change counter +0x678, calls selector 0x144df6270 (returns primary, writes partner/isCombo/cost, forceComboFlag = [this+0x688]!=0), stores the result cache and promotes it to pending selection fields, then returns cost.

Pseudocode:

```text
cost=0x144df1400(this); if (cost>0 && sub=0x144df17e0(this)) { newVal=clamp([sub+0x238]-cost,-2147483648,2147483647); 0x144e12810(sub,newVal); } [this+0x678]++; leader=0x144df6270(this,&partner,&isCombo,&comboCost, arg5=([this+0x688]!=0)); [this+0x698]=leader (refcount guard 0x14141a2a0); [this+0x6a0]=partner; [this+0x6a8]=isCombo; [this+0x6ac]=comboCost; [this+0x6b4]=[this+0x37c]; [this+0x6b0]=1; [this+0x680]=[this+0x698]; [this+0x688]=[this+0x6a0]; [this+0x690]=[this+0x6a8]; [this+0x694]=[this+0x6ac]; return cost
```

Fields / offsets:

- `subsystem+0x238 currency (from BCS_GameManager+0x2d0's +0xdc at init)`
- `+0x678 change counter incremented unconditionally`
- `+0x698 primary cache (return of selector)`
- `+0x6a0 partner cache`
- `+0x6a8 isCombo cache`
- `+0x6ac combo/cost cache`
- `+0x6b0/+0x6b4 cache-valid/key`
- `+0x680/+0x688/+0x690/+0x694 promoted pending selection`
- `arg5 forceComboFlag = [this+0x688]!=0`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| cost=10, subsystem+0x238=50, selector returns primary P/partner Q/combo=true/cost=10 | subsystem+0x238=40; +0x678 incremented; +0x698=P,+0x6a0=Q,+0x6a8=1,+0x6ac=10; pending fields promoted; returns 10 | static-derived |

Related functions: 0x144df1400 `cost.change_cost`, 0x144df6270 `sel.inner`, 0x144e12810 (not a p43 function record), 0x144df17e0 `sub.get_state`

#### `cost.soul_bonus` — GetSoulFreeChangeBonus

- **VA:** `0x144e2da80`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 13 bytes
- **Anchor SHA-256:** `f394c29ad132d825ea17edbbc14857616d0d61b9680faf814bced369615bc973`  **Entry bytes:** `8b81b402000003814c020000c3`
- **Role:** Leaf sum of soul fields +0x2b4 and +0x24c.

Pseudocode:

```text
return [rcx+0x2b4]+[rcx+0x24c]
```

Fields / offsets:

- `+0x2b4`
- `+0x24c`

### Group `cutin` (17 records)

#### `flipbook.play_virtual` — PlayFlipbookVirtualDispatch

- **VA:** `0x144cf5940`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 66 bytes
- **Anchor SHA-256:** `7b47562d2d180dee0aa6369ec3ce99a284e11d7925b207dfac4d0091ee034349`  **Entry bytes:** `40534883ec404889542420488bd9488b`
- **Role:** Saves A/B/flag and invokes virtual [actor vtable+0x250] with class descriptor from 0x1414ca620.

Pseudocode:

```text
stack={A,B,flag}; cls=0x1414ca620(); [rcx vt+0x250](actor, cls, &A, &B, flag); return
```

Fields / offsets:

- `actor vt+0x250`

Record blockers:

- Concrete actor class and vt+0x250 implementation not identified

#### `cutin.async_preload` — AsyncPreloadCutInAsset

- **VA:** `0x144d580a0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 1178 bytes
- **Anchor SHA-256:** `56e0bc8a30c7bed60d385c08d70e6bbb47315e8def7572a616fd3abd5346a6ee`  **Entry bytes:** `48895c2408488974241048897c24184c`
- **Role:** Allocates and dispatches an async preload action for a cut-in payload path/event; engine async task internals partial.

Pseudocode:

```text
copy TArray/event data; 0x14115d520 alloc; 0x1467d6535; 0x141385a30; 0x1411dc6f0; alloc 0x28 object vtable 0x146dd6210; 0x142ed9570 async dispatch; ...
```

Fields / offsets:

- `async object vtable 0x146dd6210`

Record blockers:

- 0x49a-byte async action body not fully decoded

#### `cutin.stop` — BCS_ChobiFullscreenFlipbookSubsystem::StopCutInPlayback

- **VA:** `0x144d58710`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 605 bytes
- **Anchor SHA-256:** `54c74dce81caa164185d8be102055ca7f925262f27dd1699b7df27ef6b31f63f`  **Entry bytes:** `48895c2418488974242041564883ec60`
- **Role:** Stops/reset playback: cancels async handle, clears flags/paths/timeline, removes delegates and notifies flipbook.

Pseudocode:

```text
[+0x11c]=0; [+0x120]=0; [+0x121]=0; if (async active) 0x142ec7fe0([+0x78]) else 0x142ed7f40([+0x78]); if (finished && [sub+0x88] && path matches +0x98/+0xb8) release +0x88 and clear; clear +0xc0/+0xb8/+0xd8/+0xe8; reset timeline [+0xfc..0x108]=1.0f; [flipbook vt+0x308] notify(...,[sub+0x68]); release delegates flipbook+0x330/+0x360; clear +0x50/+0x58/+0x60/+0x68
```

Fields / offsets:

- `sub+0x78 handle`
- `sub+0x88 preload`
- `sub+0x98/+0xb8/+0xd8/+0xe8 path strings`
- `sub+0xfc..0x108`
- `flipbook+0x330/+0x360`

#### `cutin.flipbook_fast` — BCS_ChobiFullscreenFlipbookSubsystem::StartFlipbookCutIn

- **VA:** `0x144d58b80`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 276 bytes
- **Anchor SHA-256:** `9dfcabe7f2792dca3b72df79143a0e1b22de8f8caa78c5532506a79392e57386`  **Entry bytes:** `48895c241048896c241848897c242041`
- **Role:** Flipbook fast path: calls flipbook start 0x144d59260, sets +0x121 active, else stop 0x144d58710.

Pseudocode:

```text
ok=0x144d59260(sub,flipbook,cmd,duration); if (ok) [sub+0x121]=1 else 0x144d58710(sub,0); status 0x144d59680(...); return ok
```

Fields / offsets:

- `sub+0x121 flipbook active`

#### `cutin.play_entry` — PlayFullscreenCutIn

- **VA:** `0x144d58ca0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 56 bytes
- **Anchor SHA-256:** `34ccdf2ebd585dfb65b0f78ee4dcc7354f5bcb6cd19de9dc9328f82474b511e8`  **Entry bytes:** `4883ec48488d442430c6442430004889`
- **Role:** Entry wrapper jumping to full play implementation with same args.

Pseudocode:

```text
jmp 0x144d58ce0
```

#### `cutin.play_impl` — BCS_ChobiFullscreenFlipbookSubsystem::PlayCutInImpl

- **VA:** `0x144d58ce0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 993 bytes
- **Anchor SHA-256:** `f3fbcf972eaa2ee6c946c4a054d06c45cc971784c94a6b77ed09afbc73bd7a83`  **Entry bytes:** `488bc455535641554156488d68b14881`
- **Role:** Plays cut-in payload: resolve path; if UPaperFlipbook with flag condition use fast flipbook path, else media path with async preload and status events.

Pseudocode:

```text
if ([sub+0x122] disabled || path empty) return false; obj=0x1414d2570(path); if (obj IsA UPaperFlipbook 0x144c31740 && ([obj+0xc]&0x8400000)==0) { ok=0x144d58b80(sub,obj,cmd,xmm3,&outId); if (ok) copy path to +0xb8 etc; return ok; } // media path: status 0x144d59680; copy path +0xb8/+0xd8; [sub+0xf8]=duration; [sub+0x118]++; id=[sub+0x11c]=[+0x118]; [sub+0x120]=1; *outInt=id; 0x144d580a0(sub,&sub+0x78) async preload; if failed status L'Failed'; return (id matches)
```

Fields / offsets:

- `sub+0x122 disabled`
- `sub+0x78 async handle`
- `sub+0x88 preload object`
- `sub+0x98/+0xb8/+0xd8 paths`
- `sub+0xf8 duration`
- `sub+0x118 counter`
- `sub+0x11c id`
- `sub+0x120 media active`
- `sub+0x121 flipbook active`

Record blockers:

- 0x144d580a0 async preload internals partial; media rendering engine external

Related functions: 0x144d58b80 `cutin.flipbook_fast`, 0x144d59260 `cutin.flipbook_start`, 0x144d59680 `cutin.status_dispatch`, 0x144d580a0 `cutin.async_preload`

#### `cutin.preload` — BCS_ChobiFullscreenFlipbookSubsystem::PreloadCutIn

- **VA:** `0x144d590d0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 388 bytes
- **Anchor SHA-256:** `05020f39bd2e553bb45dba0eb82d57d83a3be1de9d5917f6dcb043c6d548e7dc`  **Entry bytes:** `48895c2418574881ec9000000080b922`
- **Role:** Deduplicates preload by comparing path at +0x98, releases previous preload +0x88 via 0x142ed7f40, and starts async preload 0x144d580a0.

Pseudocode:

```text
if (path == [sub+0x98] && preload present) return; if ([sub+0x88]) 0x142ed7f40([sub+0x88]); store path; 0x144d580a0(sub, path, ...);
```

Fields / offsets:

- `sub+0x88 preload object`
- `sub+0x98 preload path`

Record blockers:

- 0x144d580a0 async internals partial

#### `cutin.flipbook_start` — BCS_ChobiFullscreenFlipbookSubsystem::StartFlipbookPlayback

- **VA:** `0x144d59260`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 1045 bytes
- **Anchor SHA-256:** `af5be2ba34f679e6a98ab26308f2228b3b7964e6cdee1e4d6a8aee6422d6a468`  **Entry bytes:** `48895c24205556574154415541564157`
- **Role:** Starts flipbook/timeline playback: binds weak world/camera/actor refs, calls timeline helper 0x144e566f0 with params +0xfc..+0x108, installs flipbook delegates, notifies actor event 0x3a.

Pseudocode:

```text
bind weak world 0x142f07690/0x1428848a0; call 0x142faecc0, 0x144d06970, 0x143dc77f0, 0x143da5680; store +0x50/+0x58/+0x68; 0x144e566f0(...params from sub+0xfc..0x108); install delegate at flipbook+0x330(fn 0x144d58670) and +0x360(fn 0x144d586c0); [actor vt+0x300](0x3a, Flush); return true
```

Fields / offsets:

- `sub+0x50/+0x58/+0x68 refs`
- `sub+0xfc..0x108 timeline floats`
- `flipbook+0x330/+0x360 delegates`
- `actor vt+0x300`

Record blockers:

- 0x144e566f0 timeline body and actor vt+0x300 implementation external/undecoded

Related functions: 0x144e566f0 (not a p43 function record), 0x144d58670 (not a p43 function record), 0x144d586c0 (not a p43 function record)

#### `cutin.status_dispatch` — BCS_ChobiFullscreenFlipbookSubsystem::DispatchPlaybackStatus

- **VA:** `0x144d59680`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 363 bytes
- **Anchor SHA-256:** `975b0dd792c226f2035a543b953801601c7780c617ba6165978abf0e6e1c3d5b`  **Entry bytes:** `4053574883ec3880b92101000000488b`
- **Role:** Dispatches status string: L'Finished' triggers stop(isFinished), builds FString, calls callback array +0x38 via virtual slot +0x50.

Pseudocode:

```text
isFinished = (str == L'Finished'); if (isFinished) 0x144d58710(sub, true); fstr=build FString; for cb in sub+0x38[0..+0x40] stride 0x10: [cb vtable+0x50](cb, id, fstr); guard +0x4c;
```

Fields / offsets:

- `sub+0x38 callback array`
- `sub+0x40 count`
- `sub+0x4c recursion guard`
- `L'Finished' at 0x1467d661f`
- `callback virtual +0x50`

#### `movie.play_helper` — PlayFullscreenMovieAsset

- **VA:** `0x144d5a180`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 1477 bytes
- **Anchor SHA-256:** `f1953ebe1dccb281cfe794a2e1b4d9bb81a024dbb47c323d215784a8f7fa8a86`  **Entry bytes:** `48895c24205556574154415541564157`
- **Role:** Subsystem helper invoked by PlayFullscreenMovie::Execute to start movie playback; returns success and out id.

Pseudocode:

```text
entry 0x144d5a180(sub,asset,cmd,flag1,flag2,&outId); resolves media source/MediaPlayer state and starts playback; full 0x5c5-byte body not fully decoded
```

Record blockers:

- Engine media playback internals not decoded; return/outId contract confirmed from caller 0x144d812a0

#### `flipbook.resolve_asset` — ResolveFlipbookAssetArg

- **VA:** `0x144d6bd30`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 106 bytes
- **Anchor SHA-256:** `041ff043ab0840da8aff4b140cf65b44f5349b54409a7b6b9fc49168a40d09a2`  **Entry bytes:** `48895c2408574883ec20488bf9488bda`
- **Role:** Resolves a soft/object argument via 0x144484390 and validates UPaperFlipbook class 0x144c31740.

Pseudocode:

```text
obj=0x144484390(arg,cmd,0x144c31740); return IsA(obj,0x144c31740) ? obj : null
```

Fields / offsets:

- `class 0x144c31740`

#### `cutin.completion_task` — QueueCutInCompletionTask

- **VA:** `0x144d6be80`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 605 bytes
- **Anchor SHA-256:** `114621ebabd0e17cad061d156e8b5832d01dd737890e6c2d1c0068c104593917`  **Entry bytes:** `488bc441574883ec60488958084c8bfa`
- **Role:** Allocates a 0x30 task object (vtable 0x1479388b0) holding weak subsystem, double duration and int id, and appends {obj,dword} to ScriptInstance+0x70 TArray.

Pseudocode:

```text
obj=alloc(0x30); *(obj)=0x1479388b0; weak assign obj+0x18=sub; [obj+0x20]=double duration; [obj+0x28]=id; append 16B {obj, dword} to script+0x70 TArray via 0x14113f360; return
```

Fields / offsets:

- `task vtable 0x1479388b0`
- `obj+0x18 weak sub`
- `obj+0x20 double`
- `obj+0x28 int id`
- `script+0x70 TArray`

#### `movie.register_cb` — RegisterMovieCompletionCallback

- **VA:** `0x144d80150`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 443 bytes
- **Anchor SHA-256:** `6bfd67600f2895f4da1aa64c58e14aaadfab94163bd14254fffe781ef303a2c4`  **Entry bytes:** `488bc4564883ec5048895808488bf248`
- **Role:** Registers movie completion callback into subsystem+0x38 with target fn 0x144d81550.

Pseudocode:

```text
entry 0x144d80150(sub+0x38,&weak,cmd,fn 0x144d81550); append callback descriptor to sub+0x38 array (stride 0x10, count +0x40)
```

Fields / offsets:

- `sub+0x38 callback array`
- `sub+0x40 count`

Record blockers:

- Body not fully decoded

#### `trick.combine_category` — CombineFamTrickCategory

- **VA:** `0x144dce340`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 271 bytes
- **Anchor SHA-256:** `fc59e45466ecec45c7784f74d9d89cca8caf9a987aab797cfa4fc9d8f28d5640`  **Entry bytes:** `48895c2410488b1133db486341084532`
- **Role:** Computes EBCS_FamTrickCutIn byte 0..9 from up to two active/pending skill items' category byte +0x154.

Pseudocode:

```text
collect non-null items (max 2); if count==0 return 0; if count==1 return item1.[+0x154] (0..3); if count>=2: c1=[item1+0x154], c2=[item2+0x154]; if c1==0 && c2==0 return 0 special case exactly two category-0 -> 0? else sort min/max and map pair to 4..9 via add al,7 (BottleRule=5, BottleCard=6, RuleRule=7, RuleCard=8, CardCard=9); return category
```

Fields / offsets:

- `skill item category byte +0x154`
- `enum EBCS_FamTrickCutIn 0..9`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| one Bottle(1) | 1 | b17 native pair combiner |
| Bottle(1)+Rule(2) | 5 | b17 native pair combiner |
| Rule(2)+Card(3) | 8 | b17 native pair combiner |
| two items both 0 | 0 | b17 special-case note |

#### `trick.lookup_cutin` — FindCutInPayloadForCategory

- **VA:** `0x144dce450`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 349 bytes
- **Anchor SHA-256:** `f1adc23048ecb39133d92bb47d39313f2cd31d3fc3b3a8d1fa79d8a650743f49`  **Entry bytes:** `40534881ec800000004533d2488bda4c`
- **Role:** Looks up cut-in payload in BCS_FamTrickCutInDataAsset map: entries stride 0x38 key byte +0, 16B soft path +8..+0x20 copied via 0x144c88440, next +0x30; hash inline +0x60 ptr +0x68 size +0x70.

Pseudocode:

```text
if ([asset+0x30]==[asset+0x5c]) return false; size=[asset+0x70]; bucket=(size-1)&category; map=[asset+0x68]?[asset+0x68]:asset+0x60; chain walk with entry key byte +0; on match copy 0x18-byte payload (soft path) to out via 0x144c88440 and return true; else false
```

Fields / offsets:

- `asset+0x28 array stride 0x38`
- `asset+0x30 count`
- `asset+0x60 inline map`
- `asset+0x68 ptr`
- `asset+0x70 size`
- `entry+0 key`
- `entry+8 soft path 16B`
- `entry+0x30 next`

Related functions: 0x144c88440 (not a p43 function record)

#### `cmd.active_skills` — GetActiveFamSkillItems

- **VA:** `0x144df0ed0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 147 bytes
- **Anchor SHA-256:** `84dce747fef06430bf83952b2a9e79f6ccaedd975034776a7d6beebb91fab259`  **Entry bytes:** `48895c2410488974241848897c242041`
- **Role:** Fills TArray with active skill item pointers from subsystem (used by cut-in category computation).

Pseudocode:

```text
copy active skill array into out TArray via 0x14113f360; returns out pointer (0x93 pdata bytes)
```

Fields / offsets:

- `active array source +0x2b8/+0x2b0`

#### `cmd.pending_pair` — GetPendingFamSkillPair

- **VA:** `0x144df1ad0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 159 bytes
- **Anchor SHA-256:** `e84d43f69677c5a9cc5a7f6566e6f35e7106980d41f97fe562473755d853560c`  **Entry bytes:** `48895c240848896c2410488974241857`
- **Role:** Copies pending primary/partner pair (+0x680/+0x688) into out TArray for preload cut-in category computation.

Pseudocode:

```text
append [this+0x680] and [this+0x688] (if non-null) into out TArray via 0x14113f360; return out
```

Fields / offsets:

- `+0x680 pending primary`
- `+0x688 pending partner`

### Group `engine` (1 records)

#### `engine.delegate_broadcast` — DelegateBroadcastHelper

- **VA:** `0x142302eb0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 538 bytes
- **Anchor SHA-256:** `8c3c705ed065cd694367537c9770771b2034673d25eef44ce04f81705bdfcf19`  **Entry bytes:** `4c8bdc5355565741564881eca0000000`
- **Role:** Engine delegate broadcast helper called by gauge notify/reset with subsystem+0x98 and a {value,max} payload.

Pseudocode:

```text
engine helper 0x142302eb0(target, &payload); broadcasts registered delegate listeners; body not decoded in p43
```

Fields / offsets:

- `delegate target this+0x98`
- `payload {int value,int max}`

Record blockers:

- UE delegate engine internals not decoded

### Group `femme` (7 records)

#### `femme.threshold_callback` — FemmeThresholdCallback

- **VA:** `0x144da9860`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 173 bytes
- **Anchor SHA-256:** `29954e5cc3c500d7aa0a1e81e4b82e4fe294787168589a421844d3989d0981ce`  **Entry bytes:** `48895c24104889742418574883ec2048`
- **Role:** Called by FemmeHook1 when dl=false, status flag +0x120==0 and current alcohol >= max alcohol.

Pseudocode:

```text
entry 0x144da9860(rdi); side-effect callback; body not decoded
```

Record blockers:

- Body not decoded

#### `femme.apply_max_down` — ApplyMaxDownAmount

- **VA:** `0x144daafa0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 109 bytes
- **Anchor SHA-256:** `8eb4ddc9d8faf062777500d4da5e13f795344490bb9d375c5b80d5b9c315e6d8`  **Entry bytes:** `40534883ec2033c0488bd985d20f48d0`
- **Role:** Called by MaxDownUnlessStronger with max(0, baseMax-[this+0x644]).

Pseudocode:

```text
entry 0x144daafa0(value); applies computed max-down; body not decoded
```

Record blockers:

- Body not decoded

#### `femme.hook2` — FemmeHook2 stub

- **VA:** `0x144dd50a0`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 7 bytes
- **Anchor SHA-256:** `e195f1c82c3498b95437c325bbdc00d53f27988c4121b355ab2b828c353cb8f4`  **Entry bytes:** `b201e949050000`
- **Role:** 8-byte jump stub to FemmeHook1 (delegate/alt entry).

Pseudocode:

```text
jmp 0x144dd55f0
```

#### `femme.hook1` — BCS_PlayerProgressSubsystem::FemmeHook1

- **VA:** `0x144dd55f0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 527 bytes
- **Anchor SHA-256:** `aa4ab7ab2e43b0e30d92a5de88d958981e75312ff550f44bbf3c02ec9bd639e2`  **Entry bytes:** `40535541564883ec20488b010fb6ea4d`
- **Role:** Femme rule hook updating counters/delegate and calling MaxDownUnlessStronger and 0x144da9860 on threshold condition.

Pseudocode:

```text
world=[rcx vt+0x170]; check helper 0x144d49b10 and flags 0x10200000; if (!0x141505fd0(this+0x4f4)) return; reset counters when key [rsi+0x37c] changes; if (dl=true) { [this+0x500]+=r8d; [this+0x508]=1; } else { [this+0x504]+=r8d; [this+0x509]=1; } if ([+0x508] && [+0x509] && [+0x500] <= [+0x504]) { [this+0x50a]=1; 0x144deb260(this,[this+0x4e8]); } if (dl=false && [rdi+0x120]==0 && [rdi+0x124] >= [rdi+0x12c]) 0x144da9860(rdi);
```

Fields / offsets:

- `+0x4f4 delegate`
- `+0x4e8 arg to MaxDownUnlessStronger`
- `+0x500 int dl=true counter`
- `+0x504 int dl=false counter`
- `+0x508 byte mark`
- `+0x509 byte mark`
- `+0x50a byte both-condition flag`
- `rdi = DrinkerStatus-like (+0x120/+0x124/+0x12c)`

Record blockers:

- 0x144da9860 body and 0x144d49b10 full semantics not decoded

#### `femme.max_down` — BCS_PlayerProgressSubsystem::MaxDownUnlessStronger

- **VA:** `0x144deb260`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 145 bytes
- **Anchor SHA-256:** `382c6cf6870563cb7392739a96d25d50becea0f9290eea17ce262366a78e5d5a`  **Entry bytes:** `85d20f8e88000000574883ec204c6381`
- **Role:** Accumulates max-down amount at +0x644 (delta<=0 returns immediately) and, when actor+0xb0 and its status exist, resolves subsystem 0x144df17e0(this), queries base max via 0x144e0a180, and applies max(0, base - cumulative) to the actor status via 0x144daafa0.

Pseudocode:

```text
if (delta<=0) return; [this+0x644]=min(0x7fffffff, [this+0x644]+delta); actor=[this+0xb0]; if (!actor || ![actor+0x340]) return; sub=0x144df17e0(this); if (!sub) return; status=[actor+0x340]; base=0x144e0a180(sub); 0x144daafa0(status, max(0, base-[this+0x644]))
```

Fields / offsets:

- `+0x644 cumulative max-down`
- `+0xb0 actor`
- `actor+0x340 status object`
- `subsystem resolved via 0x144df17e0(this)`
- `0x144e0a180 jmp 0x144e07e80`
- `0x144daafa0 applies reduced max`

Record blockers:

- 0x144e0a180 is an 8-byte jump to 0x144e07e80; body of 0x144e07e80 (max query) and 0x144daafa0 (status max setter) are not decoded

Related functions: 0x144df17e0 `sub.get_state`, 0x144e0a180 `sub.base_max_query`, 0x144daafa0 `femme.apply_max_down`

#### `femme.overkill` — IsFamOverkill

- **VA:** `0x144df26b0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 219 bytes
- **Anchor SHA-256:** `21052aaa00b161cb5a1f0ce575d6e82c36c5037bba9af380f5881753b3be4a26`  **Entry bytes:** `48895c24084889742410574883ec2048`
- **Role:** Overkill predicate: resolves player (this+0xb8) status [player+0x340], reads overkill value via 0x144daa4d0(status), threshold from GameManager (this+0x2d0)+0xec (default 10, min 1), and requires actor (this+0xb0) status with byte +0x120 == 0. Returns true iff playerStatus && actor && actorStatus && value>=threshold && actorStatus byte+0x120 == 0.

Pseudocode:

```text
player=[this+0xb8]; status=player?[player+0x340]:0; if (guard byte 0x1489189c0 && status) 0x14141a2a0(status); value=status?0x144daa4d0(status):0; gm=[this+0x2d0]; threshold=gm?max(1,[gm+0xec]):10; actor=[this+0xb0]; flag=(actor && [actor+0x340] && byte [[actor+0x340]+0x120]!=0); return status && actor && [actor+0x340] && value>=threshold && !flag
```

Fields / offsets:

- `+0xb8 player object`
- `+0xb0 actor`
- `[player+0x340] player status`
- `[actor+0x340] actor status`
- `actorStatus+0x120 nonzero suppresses overkill`
- `+0x2d0 BCS_GameManager*`
- `GameManager+0xec overkill threshold default 10 min 1`
- `0x1489189c0 refcount guard byte`
- `0x144daa4d0 overkill value read (body undecoded)`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| player+0x340 and actor+0x340 nonnull, 0x144daa4d0 returns threshold, byte[actorStatus+0x120]==0 | true | static-derived |
| same but byte[actorStatus+0x120]!=0 | false | static-derived |
| gm null, value=9 | false (default threshold 10) | static-derived |

Record blockers:

- 0x144daa4d0 body is not decoded; return value role (named overkill here) is inferred from caller only. Semantic name of actorStatus+0x120 nonzero suppression is unresolved; only the compare/nonzero check is confirmed.

Related functions: 0x144daa4d0 (not a p43 function record), 0x14141a2a0 (not a p43 function record)

#### `sub.base_max_query` — BaseMaxAlcoholQuery

- **VA:** `0x144e0a180`  **Confidence:** `partial-static`  **Anchor:** `linear_entry_prefix` size 5 bytes
- **Anchor SHA-256:** `d8770b6ef3fea36fb3f462b0bf823d1b23e862be934b0e6ad7b624d5ca8a5631`  **Entry bytes:** `e9fbdcffff`
- **Role:** Called by MaxDownUnlessStronger to query base max value before applying cumulative max-down.

Pseudocode:

```text
entry 0x144e0a180(this/state); returns base max used as max(0, baseMax-[+0x644]); body not decoded
```

Record blockers:

- Body not decoded

### Group `gauge` (7 records)

#### `gauge.add` — BCS_PlayerProgressSubsystem::AddFamRuleGauge

- **VA:** `0x144deb110`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 30 bytes
- **Anchor SHA-256:** `b12fd2b45ceaf675bcb5b7c7b6ff4a03073e85a57c9ceacde18403a2197b2b2b`  **Entry bytes:** `4c63c24c8bd185d27e6a488b91d00200`
- **Role:** Adds delta to Fam rule gauge with overflow carry and clamping, then tail-calls notify 0x144df71f0. Max comes from BCS_GameManager at subsystem+0x2d0 (+0x1f8), default 3, minimum 1.

Pseudocode:

```text
if (delta<=0) return; gm=[this+0x2d0]; max=gm?[gm+0x1f8]:3; max=max(max,1); total=[this+0x630]+[this+0x634]+delta; newOverflow=clamp(total-max,0,0x7fffffff); newGauge=min(total,max) (clamped >=0); [this+0x634]=newOverflow; return 0x144df71f0(this,newGauge)
```

Fields / offsets:

- `+0x630 int gauge`
- `+0x634 int overflow`
- `+0x2d0 BCS_GameManager*`
- `GameManager+0x1f8 gauge max (default 3, min 1)`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| max=5, gauge=4, overflow=0, delta=3 | overflow=2, notify(5) | static-derived |
| delta=0 | no change | static-derived |

Related functions: 0x144df71f0 `gauge.notify`

#### `gauge.get` — GetFamRuleGauge

- **VA:** `0x144df1650`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 7 bytes
- **Anchor SHA-256:** `4286c3e3ccc8c05dc85499f23d3ca270170eb2c701b5b0bd6d5c17c72d8a9ffb`  **Entry bytes:** `8b8130060000c3`
- **Role:** Returns [this+0x630].

Pseudocode:

```text
eax=[rcx+0x630]; ret
```

Fields / offsets:

- `+0x630`

#### `gauge.max` — GetFamRuleGaugeMax

- **VA:** `0x144df1660`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 29 bytes
- **Anchor SHA-256:** `0866b08d091b503eef3592f71541d54f33c8103a9c02f75854a297f3dac1d5ee`  **Entry bytes:** `488b81d00200004885c074118b80f801`
- **Role:** Returns gauge max from GameManager (=subsystem+0x2d0)+0x1f8, default 3, minimum 1.

Pseudocode:

```text
gm=[this+0x2d0]; eax=gm?[gm+0x1f8]:3; return max(eax,1)
```

Fields / offsets:

- `+0x2d0 BCS_GameManager*`
- `GameManager+0x1f8 gauge max`

#### `gauge.full` — IsFamRuleGaugeFull

- **VA:** `0x144df2790`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 38 bytes
- **Anchor SHA-256:** `47bc820c9756c9f21a7c43b6757817ace42655f22ccd0ada4dfc380aef5dfef5`  **Entry bytes:** `488b81d00200004885c0741a8b80f801`
- **Role:** Returns [this+0x630] >= max where max is GameManager (=subsystem+0x2d0)+0x1f8, default 3, minimum 1.

Pseudocode:

```text
gm=[this+0x2d0]; max=gm?[gm+0x1f8]:3; max=max(max,1); return [this+0x630] >= max
```

Fields / offsets:

- `+0x630`
- `+0x2d0 BCS_GameManager*`
- `GameManager+0x1f8 gauge max`

#### `gauge.on_drank` — OnBartenderDrinkedForFamRuleGauge

- **VA:** `0x144df2fa0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 267 bytes
- **Anchor SHA-256:** `b9deb5ba46ec5858e57911b4a50f1d1bdf5e65c5be56a0a6bb415b70d48aad8b`  **Entry bytes:** `48895c240848896c2410488974241857`
- **Role:** Counts non-null drinks, computes delta=count*(+0x638 or 1), calls AddFamRuleGauge and notifies.

Pseudocode:

```text
if ([this+0x63c] delegate etc) ...; count=count non-null drinks; step=[this+0x638]?[this+0x638]:1; delta=count*step; 0x144deb110(this,delta); 0x144df71f0(this,[this+0x630]);
```

Fields / offsets:

- `+0x638 per-drink default 1`
- `+0x63c delegate/hook`
- `+0x630`

#### `gauge.reset` — BCS_PlayerProgressSubsystem::ResetFamRuleGauge

- **VA:** `0x144df5cd0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 199 bytes
- **Anchor SHA-256:** `b9801a35b852314cdfc2abfaa8a830a5da6dd1cf2eba3aacd9af7c01e31a7928`  **Entry bytes:** `4883ec28488b81d0020000ba03000000`
- **Role:** Gauge rollover/reset: if gauge >= max and overflow > 0, takes min(max,overflow) out of overflow (+0x634 -= take) and tail-calls notify 0x144df71f0(this, take), which clamps/stores it into gauge +0x630 and broadcasts on change; otherwise clears overflow and gauge to 0 and broadcasts {0,max} at +0x98 if gauge changed. Max from GameManager (=subsystem+0x2d0)+0x1f8, default 3, minimum 1.

Pseudocode:

```text
gm=[this+0x2d0]; max=gm?[gm+0x1f8]:3; max=max(max,1); if ([this+0x630]>=max && [this+0x634]>0) { take=min(max,[this+0x634]); [this+0x634]-=take; return 0x144df71f0(this,take); } [this+0x634]=0; if ([this+0x630]!=0) { [this+0x630]=0; 0x142302eb0(this+0x98,&{0,max}); }
```

Fields / offsets:

- `+0x630`
- `+0x634`
- `+0x2d0 BCS_GameManager*`
- `GameManager+0x1f8 gauge max`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| max=3, gauge=3, overflow=2 | take=2, overflow=0, notify(this,2) -> gauge=2 | static-derived 0x144df5d28-0x144df5d3d + 0x144df71f0 |
| max=3, gauge=3, overflow=5 | take=3, overflow=2, notify(this,3) -> gauge stays 3 | static-derived |
| max=3, gauge=2, overflow=1 | overflow=0, gauge=0, broadcast {0,3} | static-derived 0x144df5d42-0x144df5d92 |

#### `gauge.notify` — NotifyFamRuleGaugeChanged

- **VA:** `0x144df71f0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 104 bytes
- **Anchor SHA-256:** `7a473fdebe638c8a79db410cc96b0033319b31580288f6acc2cfac7e4531759c`  **Entry bytes:** `4883ec284c8b81d00200004d85c07409`
- **Role:** Clamps value to [0,max], stores if changed and broadcasts delegate at subsystem+0x98 with {value,max}. Max from GameManager (=subsystem+0x2d0)+0x1f8, default 3, minimum 1.

Pseudocode:

```text
gm=[this+0x2d0]; max=gm?[gm+0x1f8]:3; max=max(max,1); v=min(arg,max); v=v>0?v:0; if (v != [this+0x630]) { [this+0x630]=v; 0x142302eb0(this+0x98,&{v,max}); }
```

Fields / offsets:

- `this+0x630 gauge`
- `this+0x2d0 BCS_GameManager*`
- `GameManager+0x1f8 gauge max`
- `this+0x98 delegate signal`
- `payload {int value,int max}`

### Group `level` (6 records)

#### `level.combo_count` — BCS_PlayerProgressSubsystem::GetRoundCostBase

- **VA:** `0x144de6ab0`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 21 bytes
- **Anchor SHA-256:** `1c0363adc7cf614c9a4f56ef0615c12ccec95e94c452c7d3b86a9a9ca97e4630`  **Entry bytes:** `448b49384c8bc14585c97509488d05bd`
- **Role:** Returns the round cost base: selected round entry +0xc (RerollCostBaseOverride) when >0, else GameLevel+0x50 (RerollCostBase); uses static default entry 0x14793b880 when round count is 0.

Pseudocode:

```text
count=[gl+0x38]; if (count==0) entry=0x14793b880; else { i=min(count-1,max(0,idx-1)); entry=[gl+0x30]+16*i; } v=[entry+0xc]; return v>0 ? v : [gl+0x50]
```

Fields / offsets:

- `gl+0x30 round entries`
- `gl+0x38 round count`
- `entry+0xc RerollCostBaseOverride`
- `gl+0x50 RerollCostBase`
- `static default entry 0x14793b880`

#### `level.round_entry` — GetRoundEntry

- **VA:** `0x144de6b00`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 20 bytes
- **Anchor SHA-256:** `abf12ed40512a2334ff4d300cae2628b4daa4ca5b134df71a10ea8a1dd6aa9fc`  **Entry bytes:** `448b41384c8bc94585c07508488d056d`
- **Role:** Selects round entry at clamp(idx-1, 0..count-1) from GameLevel+0x30 (stride 16) or static default entry 0x14793b880 when count 0.

Pseudocode:

```text
if ([gameLevel+0x38]==0) return 0x14793b880; i=min(count-1,max(0,idx-1)); return [gameLevel+0x30]+16*i
```

Fields / offsets:

- `gameLevel+0x30 round ptr`
- `gameLevel+0x38 round count`
- `entry: +0 InternalLevel, +4 FamTableLevel, +8 FamAlcoholMax, +0xc RerollCostBaseOverride`
- `default entry 0x14793b880`

#### `level.current_asset` — BCS_PlayerProgressSubsystem::GetCurrentGameLevel

- **VA:** `0x144e0a880`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 11 bytes
- **Anchor SHA-256:** `a4a4f023dba0bbb7d3bc24dcb4ecf809742a02e56d3dcc668df67d5413d53836`  **Entry bytes:** `8b919c010000e935060000`
- **Role:** Leaf helper: tail-jumps 0x144e0aec0(this, [this+0x19c]) to resolve the GameLevelDataAsset for the current FamTableLevel.

Pseudocode:

```text
edx=[this+0x19c]; jmp 0x144e0aec0
```

Fields / offsets:

- `this+0x19c current FamTableLevel`

Related functions: 0x144e0aec0 `level.resolve_asset`

#### `level.current_index` — BCS_PlayerProgressSubsystem::GetCurrentFamTableLevel

- **VA:** `0x144e0add0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 230 bytes
- **Anchor SHA-256:** `211df909bf558e4697bf6b793141be36d67495be720aa75f4c23e7af91a93fc8`  **Entry bytes:** `40534883ec20488bd9e8a25867ff84c0`
- **Role:** Computes the active FamTableLevel: normally returns [this+0x19c]; in the live GameManager late-table state it looks up the current round entry and returns [entry+4] when >0, with a special-case return of 4 when round+1 == [this+0x1dc] and byte [this+0x1e0]!=0.

Pseudocode:

```text
if (DemoBuild 0x144480680) return [this+0x19c]; gm=[this+0x2d0]; if (!gm || [gm+0x120]<=1 || [this+0x19c]!=[gm+0x120]) return [this+0x19c]; if (DemoBuild 0x144480680) return [this+0x19c]; gm=[this+0x2d0]; if (!gm || [gm+0x120]<=1 || [this+0x19c]!=[gm+0x120]) goto normal_resolve; if (([this+0x274]+1)==[this+0x1dc] && byte [this+0x1e0]!=0) return 4; normal_resolve: gl=0x144e0aec0(this,[this+0x19c]); if (gl) { e=0x144de6b00(gl,[this+0x274]+1); if ([e+4]>0) return [e+4]; } return [this+0x19c]
```

Fields / offsets:

- `this+0x19c current FamTableLevel (guard and fallback)`
- `this+0x2d0 BCS_GameManager*`
- `GameManager+0x120 GameLevelDatas count`
- `this+0x274 zero-based round index`
- `this+0x1dc/+0x1e0 special-case round/flag`
- `round entry+4 FamTableLevel`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| gm+0x120=2, this+0x19c=2, this+0x274=3 (round=4), this+0x1dc=4, byte this+0x1e0=1 | returns 4 via special-case branch | derived from 0x144e0add0 branch |
| gm+0x120=2, this+0x19c=2, special-case not taken, round entry+4=4 | returns 4 via round entry; if entry+4<=0 falls back to this+0x19c | derived from 0x144e0add0 normal_resolve |

Related functions: 0x144e0aec0 `level.resolve_asset`, 0x144de6b00 `level.round_entry`

Notes: Labels for +0x274/+0x1dc/+0x1e0 are inferred from usage and p08/host recovery; offsets and control flow are confirmed-static. 0x144e0aec0 receives [this+0x19c], not the round index.

#### `level.resolve_asset` — GetGameLevelDataAssetByIndex

- **VA:** `0x144e0aec0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 187 bytes
- **Anchor SHA-256:** `3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384`  **Entry bytes:** `4883ec284c8b81d00200004d85c00f84`
- **Role:** Resolves GameLevelDatas[idx-1] soft reference from GameManager+0x118 (stride 0x28) via 0x1414ae5b0 (retrying once after 0x1414d5a90) and validates BCS_GameLevelDataAsset class 0x144d0c0f0.

Pseudocode:

```text
gm=[ctx+0x2d0]; if (!gm) return 0; if (idx-1<0 || idx-1>=[gm+0x120]) return 0; elem=[gm+0x118]+(idx-1)*0x28; obj=0x1414ae5b0(elem); if (!obj && [elem+8]!=0) { 0x1414d5a90(elem+8,0,0); obj=0x1414ae5b0(elem); } if (obj && IsA(obj,0x144d0c0f0)) return obj; return 0
```

Fields / offsets:

- `ctx+0x2d0 BCS_GameManager*`
- `GameManager+0x118 soft GameLevelDatas array stride 0x28`
- `GameManager+0x120 count`
- `class 0x144d0c0f0`

#### `level.table_level_getter` — BCS_PlayerProgressSubsystem::ResolveCurrentFamTableLevel

- **VA:** `0x144e0b900`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 169 bytes
- **Anchor SHA-256:** `ce40ba7f413fa4860cf6af0da9d6fbb952a0e956232ab1936aa292a6576263aa`  **Entry bytes:** `40534883ec20488bd9e8724d67ff84c0`
- **Role:** FamTableLevel condition getter consumed by 0x144d91720: in the live GameManager late-table state returns 4 when the current round InternalLevel ([entry+0], >=2) exceeds [this+0x1d8]; otherwise tail-calls 0x144e0add0(this).

Pseudocode:

```text
if (DemoBuild 0x144480680) goto tail 0x144e0add0; gm=[this+0x2d0]; if (!gm || [gm+0x120]<=1 || [this+0x19c]!=[gm+0x120] || ([this+0x274]+1)==[this+0x1dc]) goto tail 0x144e0add0; gl=0x144e0aec0(this,[this+0x19c]); if (gl) { e=0x144de6b00(gl,[this+0x274]+1); v=[e+0]; if (v>=2 && v>[this+0x1d8]) return 4; } return 0x144e0add0(this)
```

Fields / offsets:

- `this+0x2d0 BCS_GameManager*`
- `GameManager+0x120 GameLevelDatas count`
- `this+0x19c current FamTableLevel`
- `this+0x274 zero-based round index`
- `this+0x1dc round cutoff`
- `this+0x1d8 InternalLevel threshold`
- `round entry+0 InternalLevel`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| gm+0x120=2, this+0x19c=2, this+0x274=3, this+0x1dc!=4, this+0x1d8=3, entry+0=4 | returns 4 (4>=2 and 4>3) | derived from 0x144e0b900 guard + entry check |
| gm+0x120=2, this+0x19c=2, same guard, entry+0=3 | tail-calls 0x144e0add0 (returns current FamTableLevel) | derived from 0x144e0b900 |

Related functions: 0x144e0add0 `level.current_index`, 0x144e0aec0 `level.resolve_asset`, 0x144de6b00 `level.round_entry`

### Group `misc` (2 records)

#### `demo.always_false` — ReturnFalseStub

- **VA:** `0x144480680`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 3 bytes
- **Anchor SHA-256:** `01cb47d078b4841b8408ec4fe278efa83115c6f6e101972987507d2b2b57dcf0`  **Entry bytes:** `32c0c3`
- **Role:** Always-false predicate (xor al,al; ret) used by DemoBuild guard; proves DemoBuild-only branches unreachable in shipping build.

Pseudocode:

```text
xor al, al; ret
```

#### `demo.guard` — IsDemoBuildGuard

- **VA:** `0x144d90f80`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 5 bytes
- **Anchor SHA-256:** `cdea7921c8cb5a3a0d4aab478acadb3dfde220e795aea1790fb93ecfb9f64154`  **Entry bytes:** `e9fbf66eff`
- **Role:** DemoBuild predicate used by PlayerProgressSubsystem paths; unconditional jump to always-false stub 0x144480680.

Pseudocode:

```text
jmp 0x144480680
```

### Group `rank` (5 records)

#### `rank.compute` — ComputeSkillRankForContext

- **VA:** `0x144dce5f0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 618 bytes
- **Anchor SHA-256:** `3165c7461f02cc82e93584dd78fade55bdaf30392b5c55446ac5cad53521fe3e`  **Entry bytes:** `4c8bdc5641564883ec78488b05ff07a2`
- **Role:** Determines effective rank 0..3 for a skill: progress-map rank for FamSkillItemDataAsset, else highest alcohol-cost threshold satisfied.

Pseudocode:

```text
world=[context vt+0x170]; gi=[world+0x228]; prog=0x142f072e0(gi+0x100,0x144cfba40); rank=0x144e0b7f0(prog,[skill+0x34]); if (IsA(skill,0x144cfc2d0)) return rank; mainGame=0x144d49b10(world); char=[mainGame+0xb0]; status=[char+0x340]; cur=[status+0x124]; max=[status+0x12c]; rankMod=0x144dce9d0(context,skill); thresholds=0x144dcfc10(skill,out4,max); base=[mainGame+0x488]; mult=[mainGame+0x47c]; for (count=clamp(rank,0,3); count>0; count--) { idx=count; cost=base - ((int)(-0.5f - 2.0f*mult*thresholds[idx])>>1); if (rankMod!=0) cost=max(0,cost+rankMod); if (cur>=cost) return count; } return 0
```

Fields / offsets:

- `world+0x228 gameinstance`
- `prog+0x338 rank map`
- `mainGame+0xb0 char`
- `char+0x340 status`
- `status+0x124/+0x12c alcohol`
- `mainGame+0x47c float`
- `mainGame+0x488 int`
- `skill+0x34 ID`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| rank=1, thresholds[1]=t, base=B, mult=M, rankMod=0 | cost = B - ((int)(-0.5f - 2.0f*M*t) >> 1); rank 1 returned iff curAlcohol >= cost | static-derived symbolic formula from 0x144dce5f0; verify float->int rounding against runtime before hardcoding numbers |

Related functions: 0x144e0b7f0 `rank.lookup`, 0x144dcfc10 `rank.thresholds`, 0x144dce9d0 `rank.modifier`

#### `rank.modifier` — ComputeSkillRankCostModifier

- **VA:** `0x144dce9d0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 550 bytes
- **Anchor SHA-256:** `ef73859a2a60180b92c0c71abe4c659e1b908a44f7b940e1e95402277a13caa0`  **Entry bytes:** `48895c2418488974242055574156488d`
- **Role:** Computes soul-based cost modifier; returns 0 when skill has own thresholds or is FamSkillItemDataAsset, else reads SoulSubsystem +0x2bc after struct copy/call.

Pseudocode:

```text
if (!skill) return 0; if (0x144dd0190(skill)) return 0; if (IsA(skill,0x144cfc2d0)) return 0; soul=find BCS_SoulSubsystem(0x144cff6e0); copy struct +0x2b0..+0x2c0 to tmp; 0x141189300(&tmp, soul+0x2c8); return [soul+0x2bc]
```

Fields / offsets:

- `soul+0x2b0..0x2c0 struct`
- `soul+0x2c8`
- `soul+0x2bc int`

#### `rank.thresholds` — ComputeSkillRankThresholds

- **VA:** `0x144dcfc10`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 465 bytes
- **Anchor SHA-256:** `8b8752b1099c312a1c7b16650adb73344d51120cee23c79e18d15383cf91af40`  **Entry bytes:** `48895c24088b8198000000458bd04c8b`
- **Role:** Builds 4 threshold values from skill default or array and optional maxAlcohol scaling/addition, clamping >=0 with cumulative max across entries.

Pseudocode:

```text
out[4]; cnt=[skill+0x98]; if (cnt==0) { val=[skill+0x84]; if ([skill+0x88]!=0 && max>0) val = -((int)(-0.5f - (float)max*0.02f*(float)val) >> 1); out[0..3]=val; } else { arr=[skill+0x90]; for i=0..3 { idx=min(cnt-1,i); val=arr[idx]; if ([skill+0xa0]==1) val+=max; if (val<0) val=0; out[i]=val; if (i>0 && out[i]<out[i-1]) out[i]=out[i-1]? } }
```

Fields / offsets:

- `skill+0x84 default threshold`
- `skill+0x88 percent flag`
- `skill+0x90 array`
- `skill+0x98 count`
- `skill+0xa0 add-max byte`
- `0x146a81350=0.02f`
- `0x146926430=-0.5f`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| cnt=0, value=50, percent=1, maxAlcohol=100 | val = -((int)(-0.5f - max*0.02f*value) >> 1) — exact truncation/shift result depends on float->int conversion and arithmetic shift; symbolic vector only | static-derived from 0x144dcfc10; verify with runtime trace before hardcoding a rounding expectation |

#### `rank.custom_threshold` — HasOwnThresholdConfig

- **VA:** `0x144dd0190`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 17 bytes
- **Anchor SHA-256:** `57a9f7f97da898366755d0dd22ff7e8934269a819f73bab41e9ece5e8a4cee8e`  **Entry bytes:** `83b9980000000075080fb68188000000`
- **Role:** Returns true when skill+0x98 != 0 or skill+0x88 != 0 (array or percent thresholds present).

Pseudocode:

```text
return [rcx+0x98]!=0 || [rcx+0x88]!=0
```

Fields / offsets:

- `skill+0x98`
- `skill+0x88`

#### `rank.lookup` — GetSkillRankFromProgressMap

- **VA:** `0x144e0b7f0`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 91 bytes
- **Anchor SHA-256:** `3ae39ba8d468ecf353d9d540379e32966cbf66f32084bc529eefa58fb0cb062d`  **Entry bytes:** `8b81400300004c8bc93b816c03000074`
- **Role:** TMap lookup at subsystem+0x338 keyed by skill ID returning int rank (0 when missing).

Pseudocode:

```text
map at this+0x338: hash +0x340, buckets +0x378, count +0x380; entries 16B {int key,int rank}; find [skill+0x34] -> rank else 0
```

Fields / offsets:

- `+0x338 TMap`
- `+0x340 hash`
- `+0x378 buckets`
- `+0x380 count`

### Group `selection` (12 records)

#### `sub.select_random_item` — BCS_PlayerProgressSubsystem::SelectRandomFamSkillItem

- **VA:** `0x144d279a0`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 44 bytes
- **Anchor SHA-256:** `bee23ae3fa2b56400c01545e40c7ca2208e05d02ad22ecc7682c11e29fbb0b4c`  **Entry bytes:** `40534883ec20488b42204533c94885c0`
- **Role:** Candidate selection entry identified by p59; calls 0x144df6c00 and reads cache [rbx+0x6b0]/[rbx+0x698].

Pseudocode:

```text
entry 0x144d279a0 -> 0x144df6c00; reads [rbx+0x6b0]/[rbx+0x698]; relation to filtered enabled list vs raw GameLevel pool not yet traced
```

Fields / offsets:

- `+0x6b0 cached selection flag`
- `+0x698 cached selection primary`

Record blockers:

- p59 open blocker bIsEnabled_selection_path: not yet traced to filtered subsystem container vs raw level pool

#### `elig.outer` — BCS_PlayerProgressSubsystem::IsFamSkillItemEligible

- **VA:** `0x144dcda50`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 107 bytes
- **Anchor SHA-256:** `3343d32c934321fa79cdb34c0970e172cdad3ac69a9af00bb56f3c4f76010f48`  **Entry bytes:** `48895c24084889742410574883ec2049`
- **Role:** Eligibility wrapper for a Fam skill item: first calls inner drink/context eligibility 0x144dce0f0; if passed, stack arg5 ignoreAlcoholCondition=true bypasses the alcohol threshold check, item+0x150<=0 also passes, max<=0 fails, else checks cur*100 >= [item+0x150]*max as signed 64-bit products.

Pseudocode:

```text
if (!0x144dce0f0(item,context)) return false; if (byte [rsp+0x50] ignoreAlcoholCondition) return true; if ((int)[item+0x150]<=0) return true; if ((int)max<=0) return false; return (int64)(int)cur*100 >= (int64)(int)[item+0x150]*(int64)(int)max
```

Fields / offsets:

- `rcx=item`
- `rdx=context`
- `r8d=curAlcohol`
- `r9d=maxAlcohol`
- `stack arg5 [rsp+0x50]=ignoreAlcoholCondition flag (from 0x144de6360 membership)`
- `item+0x150 int alcohol threshold`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| item+0x150=50, cur=4, max=10, ignore=false | 400 >= 500 false; cur=5 -> 500>=500 true | static-derived |
| inner eligibility true, ignoreAlcoholCondition=true, item+0x150=999, max>0 | true (alcohol threshold bypassed, not rejected) | static-derived 0x144dcda76 jne true |

#### `elig.inner` — IsEligibleInner

- **VA:** `0x144dce0f0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 591 bytes
- **Anchor SHA-256:** `3d7657d893a174fb150162eef07733f8fd811bc1b43360b7d218545974145d44`  **Entry bytes:** `48895c241855565741564157488d6c24`
- **Role:** Eligibility inner: distinct unlocked-drink count >= item+0x138 and required drink soft refs all match context drinks.

Pseudocode:

```text
if both arrays empty -> true; build TSet<int> of drink IDs [obj+0x34] from context objects where obj && [obj+0x30]!=0 && [obj+0x48]!=0 && [obj+0x49]==0 via 0x141265780; if set.Num() < [item+0x138] return false; for each entry in item+0x140 (stride 0x28, count item+0x148): obj=0x1414ae5b0(entry); require IsA BCS_DrinkDataAsset 0x144cecea0 and [obj+0x34]==context[rdx+0x34] else false; return true
```

Fields / offsets:

- `item+0x138 required distinct count`
- `item+0x140 array ptr stride 0x28`
- `item+0x148 count`
- `context obj+0x34 drink ID, +0x30/+0x48/+0x49 flags`

#### `sel.item_weight` — BCS_DifficultyModifiers::GetComboItemWeightMultiplier

- **VA:** `0x144de5f80`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 227 bytes
- **Anchor SHA-256:** `3b0d52278fe671a95be96b26bd0c422bf14646894f6e5271348ff402119b4f4e`  **Entry bytes:** `48895c2410564883ec50488bf2488bd9`
- **Role:** Looks up a combo item's weight multiplier in BCS_DifficultyModifiers.FamSkillComboWeightMultipliers at diff+0x20 (ptr) / +0x28 (count), stride 0x30, float at entry+0x28. Null item or missing/invalid entry returns 1.0f; non-finite or negative weights sanitize to 1.0f.

Pseudocode:

```text
d=[rcx]; if (!item) return 1.0f; temp=0x1414d3910(item); for e in [d+0x20][0..[d+0x28]) stride 0x30: if (0x1414c51d0(e+8,&temp) || 0x144de6070(e)==item) { v=[e+0x28]; if (finite(v) && v>=0.0f) return v; return 1.0f; } return 1.0f; cleanup temp
```

Fields / offsets:

- `diff+0x20 combo weight entry ptr`
- `diff+0x28 count`
- `entry stride 0x30`
- `entry+8 soft/object ref`
- `entry+0x28 float multiplier`
- `default 1.0f`

Related functions: 0x1414d3910 (not a p43 function record), 0x1414c51d0 (not a p43 function record), 0x144de6070 (not a p43 function record)

#### `sel.pair_weight` — BCS_DifficultyModifiers::GetComboWeightMultiplier

- **VA:** `0x144de6230`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 63 bytes
- **Anchor SHA-256:** `970603646a0ec779d72a5e151638c2930115e649befd96fb17c4044c9a6ce16b`  **Entry bytes:** `40534883ec3048894c2440498bd8488d`
- **Role:** Pair weight helper: returns GetComboItemWeightMultiplier(diff, itemA) * GetComboItemWeightMultiplier(diff, itemB) by calling 0x144de5f80 twice with a pointer to the local diff pointer.

Pseudocode:

```text
localDiff=diff; a=0x144de5f80(&localDiff,itemA); b=0x144de5f80(&localDiff,itemB); return a*b
```

Fields / offsets:

- `diff ptr passed indirectly to 0x144de5f80`
- `itemA/itemB`

Related functions: 0x144de5f80 `sel.item_weight`

#### `sel.fam_weight` — BCS_DifficultyModifiers::GetItemWeightMultiplier

- **VA:** `0x144de6270`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 227 bytes
- **Anchor SHA-256:** `94f25b62160c9ea85fc26061477d3805f53613461ac2dd3187a37d63fe6a7232`  **Entry bytes:** `4889742410574883ec50488bf2488bf9`
- **Role:** Looks up an item's weight multiplier in BCS_DifficultyModifiers.FamSkillWeightMultipliers (array at diff+0x00, count diff+0x08, stride 0x30, float at +0x28). Null item or missing/invalid entry returns 1.0f; non-finite or negative weights sanitize to 1.0f.

Pseudocode:

```text
if (!item) return 1.0f; temp=0x1414d3910(item); for e in [diff][0..[diff+8]) stride 0x30: if (0x1414c51d0(e+8,&temp) || 0x144de6070(e)==item) { v=[e+0x28]; if (finite(v) && v>=0.0f) return v; return 1.0f; } return 1.0f; cleanup temp via 0x1411c4430
```

Fields / offsets:

- `diff = BCS_DifficultyModifiers* (TArray at +0x00 ptr/+0x08 count)`
- `weight entry stride 0x30`
- `entry+8 soft/object ref`
- `entry+0x28 float multiplier`
- `default 1.0f at 0x146926338`

Related functions: 0x1414d3910 (not a p43 function record), 0x1414c51d0 (not a p43 function record), 0x144de6070 (not a p43 function record)

#### `sel.membership` — BCS_DifficultyModifiers::IsFamSkillIgnoringAlcoholCondition

- **VA:** `0x144de6360`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 176 bytes
- **Anchor SHA-256:** `95a666798691b43b0a1f4306d1271b2ff22f2d17bb5060d409be9120ac81bbef`  **Entry bytes:** `4889742410574883ec40488bfa488bf1`
- **Role:** Checks item membership in BCS_DifficultyModifiers.FamSkillsIgnoringFamAlcoholCondition (+0x10 array, stride 0x28, count +0x18) using soft-ref compare 0x1414c51d0 or resolved pointer 0x144de6070. True means bypass the alcohol threshold, NOT reject the item: result is passed as ignoreAlcoholCondition to 0x144dcda50.

Pseudocode:

```text
if (!item) return false; temp=0x1414d3910(item); for e in diff+0x10[0..diff+0x18) stride 0x28: if (0x1414c51d0(e+8,&temp) || 0x144de6070(e)==item) return true; return false
```

Fields / offsets:

- `diff+0x10 ignore-alcohol entry array`
- `diff+0x18 entry count`
- `entry stride 0x28`
- `entry+8 soft/object ref`

Related functions: 0x1414d3910 (not a p43 function record), 0x1414c51d0 (not a p43 function record), 0x144de6070 (not a p43 function record)

#### `sel.weight` — Weight

- **VA:** `0x144ded240`  **Confidence:** `confirmed-static`  **Anchor:** `linear_entry_prefix` size 48 bytes
- **Anchor SHA-256:** `bb79ece0eabd8831cf6384097194296df830a7574075d624c786d9288e6993ad`  **Entry bytes:** `440fb6c984c9745a4183e90174224183`
- **Role:** Weight scaling function: mode 0/unknown -> 1.0f; mode 1 -> clamp(cur/max,0,1) or 0 when max<=0; mode 2 -> 2.0f if max>0 && 2*cur>=max else 1.0f.

Pseudocode:

```text
if (mode==0 || mode>2) return 1.0f; if (mode==1) { if (max<=0) return 0.0f; return clamp((float)cur/(float)max, 0.0f, 1.0f); } if (mode==2) { if (max>0 && 2*cur>=max) return 2.0f; return 1.0f; }
```

Fields / offsets:

- `arg: byte scaling, int cur, int max`
- `constants 0x146926338=1.0f, 0x146952df8=2.0f, 0x146952cb4=1/32768`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| mode=0, cur=3, max=10 | 1.0f |  |
| mode=1, cur=3, max=10 | 0.3f |  |
| mode=1, cur=3, max=0 | 0.0f |  |
| mode=2, cur=5, max=10 | 2.0f |  |
| mode=2, cur=4, max=10 | 1.0f |  |

#### `sel.resolve_item` — ResolveFamSkillItemEntry

- **VA:** `0x144df2960`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 123 bytes
- **Anchor SHA-256:** `8c91d3721d6d381ea5a1d18a2ff705922eda6aa4d7ab89eab9d33a5a8a106c60`  **Entry bytes:** `48895c2408574883ec20488bf9e83ebc`
- **Role:** Resolves soft SkillItem ref from a GameLevel FamSkillItems entry and validates class BCS_FamSkillItemDataAsset 0x144cfc2d0.

Pseudocode:

```text
obj=0x1414ae5b0(entry); if (!obj) return null; if (!IsA(obj,0x144cfc2d0)) return null; return obj
```

Fields / offsets:

- `class 0x144cfc2d0`

#### `sel.combo` — BCS_PlayerProgressSubsystem::SelectorCombo

- **VA:** `0x144df35a0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 1756 bytes
- **Anchor SHA-256:** `860027eb55b6f41f9e303e19fd03ee6ee2f7fdc6be28a9843f1cbeaa933e72ca`  **Entry bytes:** `4c89442418488954241048894c240855`
- **Role:** Selects a FamSkill combo entry from GameLevel FamSkillCombos: builds combo candidates (fixed pair, primary-only, or random-pair special), picks with inline two-weight cumulative random walk, resolves random pairs via up to 32 compatible picks, and computes fixed or percent-based change cost. Args: rcx=GameLevel, rdx=singles candidates TArray (stride 0x10), r8=eligibility context, r9d=curAlcohol, stack arg5=maxAlcohol, arg6=diff (BCS_DifficultyModifiers*), arg7=forceComboFlag, arg8=&outPrimary, arg9=&outPartner, arg10=&outCost, arg11=rngState. Returns true and writes outputs on success.

Pseudocode:

```text
zero *outPrimary=0,*outPartner=0,*outCost=-1. if (!level || [level+0x158]<=0) return false. cands=[]; for each entry in level+0x150[0..level+0x158) stride 0x68: raw=WeightScaling(byte [entry+0x5c],cur,max)*[entry+0x58]; if (!finite(raw)||raw<=0) continue; if ([entry+0]!=0 bRandomPair) { if (singles.count<2) continue; cands.push({comboIndex,item=0,partner=0,randomPair=1,cost=-1,weightA=raw,weightB=raw}); } else { item=0x144df2960(entry+8); if (!item||byte [item+0x30]==0) continue; ignore=0x144de6360(diff,item); if (!0x144dcda50(item,context,cur,max,ignore)) continue; if (arg7!=0 && [entry+0x38]==0) continue; partner=null; if ([entry+0x38]!=0) { partner=0x144df2960(entry+0x30); if (!partner||byte [partner+0x30]==0||partner==item) continue; ignoreB=0x144de6360(diff,partner); if (!0x144dcda50(partner,context,cur,max,ignoreB)) continue; } partnerWeight=partner?0x144de6270(diff,partner):1.0f; itemWeight=0x144de6270(diff,item); pairWeight=0x144de6230(diff,item,partner); combined=pairWeight*partnerWeight*itemWeight*raw; cands.push({comboIndex,item,partner,randomPair=0,cost=[entry+0x60],weightA=combined,weightB=raw}); } if (cands.count==0) return false; sumA=sum(+0x20); sumB=sum(+0x24); if (sumA>0) {useB=false; total=sumA;} else if (sumB>0) {useB=true; total=sumB;} else return false; if (!finite(total)) return false; if (arg11) { s=[arg11+4]; s=s*0xbb38435+0x3619636b; [arg11+4]=s; roll=(double)((float)((s>>9)|0x3f800000)-1.0f)*(double)total; } else roll=(double)((float)((rand()&0x7fff)*(1/32768))*total); walk cands: skip weight<=0; cum+=chosenWeight(useB?+0x24:+0x20); if (roll<=cum) select candidate; else lastPositive fallback; if none fail; if selected.randomPair==0 { *outPrimary=selected.item; *outPartner=selected.partner; *outCost=selected.cost; return true; } else { repeat up to 32 times: A=0x144df3e30(singles,diff,arg11); B=0x144df3e30(singles,diff,arg11); if (0x144ded3f0(A,B)) { percent=[level+0x14c]; if (percent<0) percent=0; costA=0x144df0840(level,A); costB=0x144df0840(level,B); if (costA<0) costA=0; if (costB<0) costB=0; cost=(int)min((double)(costA+costB)*(double)percent*0.01, 2147483647.0); if (!A) return false; *outPrimary=A; *outPartner=B; *outCost=cost; return true; } } if (arg7==0) return false; remove selected candidate from cands (memmove, count--); if (cands.count==0) return false; retry weighted select from the top; }
```

Fields / offsets:

- `level+0x150 ptr/+0x158 count FamSkillCombos stride 0x68`
- `entry+0 bRandomPair`
- `entry+8 primary soft ref`
- `entry+0x30 partner soft ref`
- `entry+0x38 partner-present count`
- `entry+0x58 Weight`
- `entry+0x5c WeightScaling`
- `entry+0x60 ChangeCost`
- `candidate stride 0x28: +0x00 comboIndex, +0x08 item, +0x10 partner, +0x18 randomPair byte, +0x1c cost, +0x20 weightA, +0x24 weightB`
- `level+0x14c RandomFamSkillPairCostPercent`
- `0x144df0840 per-item change cost lookup`
- `arg11 rngState+4 LCG state (0xbb38435, 0x3619636b)`
- `constants 1.0f 0x146926338, 0.01 0x146952d78, 2147483647.0 0x14695a190`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| fixed combo entry Cost=120, Weight=1.0, scaling mode 0, enabled eligible pair | weightA = pairWeight*partnerWeight*itemWeight*1.0; weightB=1.0; selected cost=120, partner=entry partner | static-derived |
| bRandomPair entry, singles.count<2 | entry skipped, no random-pair candidate added | static-derived 0x144df371a cmp [r14+8],2 jl skip |
| random pair A,B compatible, level+0x14c=25, costA=-1, costB=80 | negatives clamp to 0 -> cost=(int)min((0+80)*25*0.01,2147483647)=20; outputs A,B,20,true | static-derived 0x144df3bea-0x144df3c77 |
| random-pair 32 attempts all incompatible, arg7(forceComboFlag)=0 | return false | static-derived 0x144df3b0e je fail |
| random-pair 32 attempts all incompatible, arg7(forceComboFlag)!=0 | selected candidate removed and selection retried; fail only when candidate list becomes empty | static-derived 0x144df3b14-0x144df3b77 |

Record blockers:

- 0x144ded3f0 RandomPairCompatibilityPredicate body is not included in this record set (p08 lists its VA); compatibility semantics are delegated to that predicate, only the call/retry control flow is verified here.

Related functions: 0x144de6230 `sel.pair_weight`, 0x144de6270 `sel.fam_weight`, 0x144ded240 `sel.weight`, 0x144df0840 `cost.level_item_cost`, 0x144df3e30 `sel.weighted_pick`, 0x144ded3f0 (not a p43 function record)

#### `sel.weighted_pick` — BCS_PlayerProgressSubsystem::WeightedPick

- **VA:** `0x144df3e30`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 628 bytes
- **Anchor SHA-256:** `e547847d2f46c676e96988466d21550747edfb7c9695fda558d50f03162cd3e4`  **Entry bytes:** `4c8bdc49895b1857415641574881ec90`
- **Role:** Weighted random selection over item candidates (stride 0x10: {object* item +0x00, float weight +0x08}). First pass multiplies each weight by GetItemWeightMultiplier(diff,item) 0x144de6270 and sums scaled weights; if scaled sum<=0 but raw sum>0, copies raw weights instead; else returns null. Rolls using optional LCG rngState (arg3) or rand()&0x7fff, then walks cumulative weights and returns the item.

Pseudocode:

```text
rawSum=0; effSum=0; scaled=[]; for c in candidates: rawSum+=c.weight; s=0x144de6270(diff,c.item)*c.weight; effSum+=s; scaled.push(s); if (effSum>0) {weights=scaled; total=effSum;} else if (rawSum>0) {weights=[c.weight for c in candidates]; total=rawSum;} else return 0; if (arg3 rngState) { s=[arg3+4]; s=s*0xbb38435+0x3619636b; [arg3+4]=s; roll=(double)((float)((s>>9)|0x3f800000)-1.0f)*(double)total; } else roll=(double)((float)((rand()&0x7fff)*(1/32768))*total); roll=(float)roll; cum=0; last=0; for i,c in enumerate(candidates): w=weights[i]; if (w<=0) continue; cum+=w; last=c.item; if (roll<=cum) return c.item; return last (null only if no positive candidate/data)
```

Fields / offsets:

- `candidates TArray ptr+0 count+8, stride 0x10 {item +0x00, weight +0x08}`
- `diff BCS_DifficultyModifiers*`
- `rngState arg3 (LCG uses [rngState+4], multiplier 0xbb38435, add 0x3619636b)`
- `constants 1/32768 0x146952cb4, 1.0f 0x146926338`
- `temp float array via 0x1411400d0/0x14113f360, freed 0x1411c4430`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| candidates weights [1,1], scaled weights [2,1], arg3=0, rand&0x7fff=0 | total=3, roll=0, first positive candidate chosen (roll<=cum) | static-derived |
| all scaled weights <=0 but rawSum>0 | raw weights copied and used; total=rawSum | static-derived 0x144df3f4f-0x144df3f92 |
| zero candidates or positive total impossible | return null after cleanup | static-derived 0x144df3f94/0x144df4054 |

Record blockers:

- When arg3=rngState, only the LCG state update/bit packing is static-confirmed; callers pass 0 in current selector paths, so the rand() branch is the runtime-used one.

Related functions: 0x144de6270 `sel.fam_weight`, 0x1468f2e28 (not a p43 function record)

#### `sel.inner` — BCS_PlayerProgressSubsystem::SelectorInner

- **VA:** `0x144df6270`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 1495 bytes
- **Anchor SHA-256:** `4c7caee499d2110e09ef396626c4a53c99dfe6a44f1656d8e720cf5db1b5e008`  **Entry bytes:** `488bc44c8948204c8940184889501048`
- **Role:** Main skill selector, returns chosen primary item: resolves live subsystem/difficulty modifiers and player alcohol cur/max, copies subsystem unlocked/context TArray (+0x2e0/+0x2e8), builds weighted eligible singles from GameLevel FamSkillItems, optionally attempts combo selection 0x144df35a0 (forced when arg5!=0 or gated by combo chance random roll), else weighted-picks singles 0x144df3e30, and falls back to GameManager+0x1c0 item pool when GameLevel is missing/empty. Outputs partner (*rdx), isCombo (*r8), cost (*r9).

Pseudocode:

```text
outs: *rdx=0, *r8=false, *r9=-1. sub=0x144df17e0(this); if (sub) { diff=0x144e0ab30(sub); copy TArray [sub+0x2e0 ptr]/[sub+0x2e8 count] into local context array (8B entries); } else { diff=0x144de61c0(); context empty; } player=[this+0xb8]; status=player?[player+0x340]:0; cur=status?[status+0x124]:0; max=status?[status+0x12c]:0. sub=0x144df17e0(this); gl=(sub?0x144e0aec0(sub,0x144e0add0(sub)):0). if (gl) { candidates=[]; for e in gl+0x138[0..gl+0x140) stride 0x38: w=[e+0x28]; if (!finite(w)||w<=0) continue; item=0x144df2960(e); if (!item||byte [item+0x30]==0) continue; ignore=0x144de6360(diff,item); if (!0x144dcda50(item,&context,cur,max,ignore)) continue; scaled=0x144ded240(byte [e+0x2c],cur,max)*w; if (!finite(scaled)||scaled<0) scaled=0; candidates.push({item,scaled}); if (arg5!=0) { comboOK=0x144df35a0(gl,&candidates,&context,cur,max,diff,arg5,&chosen,&outPartner,&outCost,0); } else if ([gl+0x158]>0) { c1=clamp([gl+0x148],0,1); c2=max>0?clamp((float)cur/(float)max,0,1):0; chance=c1*c2; if (chance>0) { roll=(rand()&0x7fff)*(1/32768); if (chance>roll) comboOK=0x144df35a0(gl,&candidates,&context,cur,max,diff,0,&chosen,&outPartner,&outCost,0); } } if (comboOK) { *r8=true; return chosen; } if (candidates.count>0) return 0x144df3e30(&candidates,diff,0); } gm=[this+0x2d0]; if (!gm || [gm+0x1c8]==0) return 0; fallback=[]; for e in gm+0x1c0[0..gm+0x1c8) stride 0x28 { obj=0x1414ae5b0(e); if (!obj && [e+8]!=0) { 0x1414d5a90(e+8,0,0); obj=0x1414ae5b0(e); } if (!obj) continue; if (!class_check_0x144cfc2d0(obj)) continue; if (byte [obj+0x30]==0) continue; ignore=0x144de6360(diff,obj); if (!0x144dcda50(obj,&context,cur,max,ignore)) continue; fallback.push({obj,1.0f}); } if (fallback.count>0) return 0x144df3e30(&fallback,diff,0); return 0
```

Fields / offsets:

- `sub=0x144df17e0(this) (BCS_PlayerProgressSubsystem*)`
- `diff=0x144e0ab30(sub) or default 0x144de61c0()`
- `sub+0x2e0 ptr / +0x2e8 count context TArray (8B entries)`
- `this+0xb8 player`
- `[player+0x340] status`
- `status+0x124 curAlcohol`
- `status+0x12c maxAlcohol`
- `gl+0x138 ptr / +0x140 count FamSkillItems stride 0x38`
- `entry+0x28 Weight`
- `entry+0x2c byte WeightScaling`
- `item+0x30 enabled byte`
- `gl+0x148 combo chance percent`
- `gl+0x158 combo entry count`
- `GameManager [this+0x2d0]+0x1c0 ptr/+0x1c8 count fallback item soft refs stride 0x28`
- `class 0x144cfc2d0 BCS_FamSkillItemDataAsset`

Vectors:

| Input | Expected | Basis |
|---|---|---|
| gl has combo entries, forceComboFlag(arg5)=0, chance <= roll | combo selector not called; weighted pick among eligible singles | static-derived from 0x144df65d4/jbe |
| gl has combo entries, forceComboFlag(arg5)=1 | 0x144df35a0 attempted immediately without chance roll; on success *outIsCombo=true and chosen primary returned | static-derived from 0x144df6552/jne |
| eligible singles list empty, GameLevel missing/null | fallback scans GameManager+0x1c0 with weight 1.0f and returns weighted pick or null | static-derived from 0x144df668e fallback |

Record blockers:

- RNG primitive 0x1468f2e28 (called as rand() and masked 0x7fff) is an engine/CRT import; its internal distribution is not reversed, though call sites confirm roll=(rand&0x7fff)*(1/32768) and strict chance>roll.

Related functions: 0x144df17e0 `sub.get_state`, 0x144e0ab30 `sub.fam_table`, 0x144e0add0 `level.current_index`, 0x144e0aec0 `level.resolve_asset`, 0x144de6360 `sel.membership`, 0x144dcda50 `elig.outer`, 0x144df35a0 `sel.combo`, 0x144df3e30 `sel.weighted_pick`, 0x144ded240 `sel.weight`, 0x144de61c0 `sub.default_table`, 0x144dce0f0 `elig.inner`

### Group `subsystem` (6 records)

#### `sub.get_main_game` — GetMainGameContextHelper

- **VA:** `0x144d49b10`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 127 bytes
- **Anchor SHA-256:** `1c6bf6dfd2ce4f933ef6d662159c6db02983bd492c81b223a7c6968f5f6cb9d1`  **Entry bytes:** `48895c2408574883ec20488bf933c9e8`
- **Role:** Resolves main game/player context from world; used by rank compute and Femme hook.

Pseudocode:

```text
entry 0x144d49b10(world); resolves main game object; callers read [ret+0xb0] character and [ret+0x47c]/[+0x488] rank constants
```

Fields / offsets:

- `+0xb0 character`
- `+0x47c float rank multiplier`
- `+0x488 int rank base cost`

Record blockers:

- Helper body not fully decoded

#### `sub.default_table` — GetDefaultDifficultyModifiers

- **VA:** `0x144de61c0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 98 bytes
- **Anchor SHA-256:** `c57886c03683553d7cc8af9ff03fe693879fb625db9e67c7c74cf4d514785af5`  **Entry bytes:** `4883ec288b0d26d1d80365488b042558`
- **Role:** TLS-guarded accessor for the static default BCS_DifficultyModifiers object at 0x14874f600 (256 bytes); returns that object after one-time TLS initialization.

Pseudocode:

```text
tlsValue=*(gs:[0x58]+0x132c) (TLS slot index from 0x148b732f0); if (epoch 0x148b00d18 <= tlsValue) return 0x14874f600; 0x1467caa68(&epoch); if (epoch == -1) return 0x14874f600; 0x1467ca930(0x1468e04b0); 0x1467ca9fc(&epoch); return 0x14874f600
```

Fields / offsets:

- `static default BCS_DifficultyModifiers object 0x14874f600 (256 bytes)`
- `TLS guard offset 0x132c with epoch 0x148b00d18`

#### `sub.get_state` — BCS_PlayerProgressSubsystem::GetSubsystemCtx

- **VA:** `0x144df17e0`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 174 bytes
- **Anchor SHA-256:** `734799fd8031db1aa3f038bbd9660de8bc73356597037662db1db1020ff0296f`  **Entry bytes:** `48895c2408574883ec20488bd9e89e5e`
- **Role:** Resolves the live BCS_PlayerProgressSubsystem (class 0x144cfba40) from this context: world via 0x142f07690(this), game instance world+0x228, class validation with refcount guard 0x14141a2a0, then tail-calls 0x142f072e0(gameInstance+0x100, class). Returns the subsystem pointer, not a GameLevel.

Pseudocode:

```text
world=0x142f07690(this); if (!world) return 0; gi=[world+0x228]; if (!gi) return 0; cls=0x144cfba40(0); if (guard byte 0x1489189c0 != 0) { if (!cls) return 0; 0x14141a2a0(cls); } else if (!cls) return 0; cls2=0x144cfba40(0); if (!cls2) return 0; if ([cls2+0x38] > [cls+0x38] || [cls+0x30][[cls2+0x38]] != cls2+0x30) return 0; return 0x142f072e0(gi+0x100, cls)
```

Fields / offsets:

- `world via 0x142f07690(this)`
- `game instance world+0x228`
- `subsystem class 0x144cfba40`
- `game-instance subsystem container gi+0x100`
- `class-hierarchy guard byte 0x1489189c0`

#### `sub.enabled_cache` — BCS_PlayerProgressSubsystem::RebuildEnabledItemCache

- **VA:** `0x144e06b10`  **Confidence:** `partial-static`  **Anchor:** `pdata_full_function` size 2113 bytes
- **Anchor SHA-256:** `33e656cb9270abb2daeaf56cd91e96fbc95142e3aad177614365b38be620699f`  **Entry bytes:** `488bc45557488da858ffffff4881ec98`
- **Role:** Builds/filters enabled skill items reading reflected property 'bIsEnabled'; confirms native filter exists for disabled Fam items.

Pseudocode:

```text
reads property name 'bIsEnabled' via reflection helpers; iterates cooked containers and rebuilds enabled item list; large 0x841-byte function (call sites include 0x141304350, 0x144cecea0, 0x144e03ff0, 0x144e0f210)
```

Fields / offsets:

- `property name 'bIsEnabled'`
- `enabled item container`

Record blockers:

- Consumers of the filtered list vs raw GameLevel pool are still not fully traced (p59 blocker bIsEnabled_selection_path, 0x144d279a0 -> 0x144df6c00).

#### `sub.fam_table` — BCS_PlayerProgressSubsystem::GetActiveDifficultyModifiers

- **VA:** `0x144e0ab30`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 116 bytes
- **Anchor SHA-256:** `909afb2999b34de370c949181048aaf6771b894fbed5a01efdacda78465fddd5`  **Entry bytes:** `40534883ec20488bd9e8425b67ff84c0`
- **Role:** Returns the active BCS_DifficultyModifiers: embedded GameManager+0x40 when the live GameManager is in the late-table state ([gm+0x120]>1 and [this+0x19c]==[gm+0x120]) or force flag byte +0x254==1 with a GameManager; otherwise, and always on DemoBuild, the static default via 0x144de61c0().

Pseudocode:

```text
if (DemoBuild 0x144480680) return 0x144de61c0(); if (DemoBuild 0x144480680) return 0x144de61c0(); gm=[this+0x2d0]; if (gm && [gm+0x120]>1 && [this+0x19c]==[gm+0x120]) return gm+0x40; if (byte [this+0x254]==1 && gm) return gm+0x40; return 0x144de61c0()
```

Fields / offsets:

- `this+0x2d0 BCS_GameManager*`
- `GameManager+0x120 GameLevelDatas count`
- `this+0x19c current FamTableLevel`
- `byte this+0x254 force-live-table flag`
- `returns GameManager+0x40 embedded BCS_DifficultyModifiers or default 0x144de61c0()`

Related functions: 0x144de61c0 `sub.default_table`, 0x144480680 `demo.always_false`

#### `sub.init` — BCS_PlayerProgressSubsystem::Initialize/Constructor

- **VA:** `0x144e0c060`  **Confidence:** `confirmed-static`  **Anchor:** `pdata_full_function` size 566 bytes
- **Anchor SHA-256:** `4f0901e9406e76622775c9b3de90770208402d813d2f38a37124993f82198ce2`  **Entry bytes:** `40574883ec20488bf948895c2438488b`
- **Role:** PlayerProgressSubsystem setup: constructs helper 0x144e0bd20 at +0x1a8, soft-resolves GameData (GameData_Demo when DemoBuild 0x144480680, else GameData) into +0x3f8, registers soul-modifier callback, caches BCS_GameManager (+0x2d0) plus its +0xdc/+0xf4/+0x158 fields, evaluates the familiar-change event, rebuilds enabled-item cache and registers world callback 0x144e0bcb0.

Pseudocode:

```text
0x144d4c5a0(0x148651ad0,&out,this,0x144e0bd20) -> [this+0x1a8]=*out; 0x14115f9e0(this+0x3f8, DemoBuild 0x144480680 ? GameData_Demo 0x14793cba0 : GameData 0x14692b208); find class 0x144cff6e0 via 0x142f097b0, validate and register HandleSoulModifiersChanged 0x14793cb60 (0x141304350, 0x144c97f10 on [soul+0x68]); call 0x144e06b10; gm=0x144e03a70(); store [this+0x2d0]=gm with refcount guard; if (gm) { [this+0x238]=[gm+0xdc]; [this+0x23c]=[gm+0xf4]; if ([gm+0x160]!=0) { resolve soft ref [gm+0x158] via 0x1414ae5b0 (retry after 0x1414d5a90 if [elem+8]!=0); validate class hierarchy via 0x1427bf8f0; [this+0x2d8]=valid?obj:null; } } if (byte [this+0x1ec]==0) { ev=0x144e07e80(this); if (ev!=[this+0x1e8]) { [this+0x1e8]=ev; broadcast {old,new} via 0x142302eb0(this+0xa0,&pair); } } call 0x144e062e0(this); world=0x1411fe200(); register 0x144e0bcb0 at world+8 via 0x144485b40
```

Fields / offsets:

- `+0x1a8 helper constructed by 0x144e0bd20`
- `+0x3f8 GameData soft ref (GameData_Demo/GameData)`
- `+0x2d0 BCS_GameManager*`
- `+0x238/+0x23c ints copied from GameManager+0xdc/+0xf4`
- `+0x2d8 object validated from GameManager+0x158 (class descriptor check 0x1427bf8f0)`
- `+0x1e8/+0x1ec familiar-change event cache/init flag`
- `+0xa0 event delegate`

Record blockers:

- Property names for +0x1a8/+0x238/+0x23c/+0x2d8 are not reflection-resolved; only offsets and data sources are confirmed. Event payload type/name of 0x144e07e80 is unresolved.

Related functions: 0x144e06b10 `sub.enabled_cache`, 0x144480680 `demo.always_false`

## 14. Cross-check with p08 and p57 deliveries

### p08 - Fam/skill runtime recovery (`agent-23/p08`)

| Field | Value |
|---|---|
| Branch / commit | `agent-23/p08` @ `81eb9d0f65635313f2b3f5d9c8555adfbe09d5ff` |
| Artifact | `analysis/gameplay/fam_runtime_recovered.json` (135823 B, SHA-256 `5d908cc6e22194e0b23206c1ae44cdd335c1ac5e1c55424189bef103108e196a`) |
| Function counts | p08 73 / p43 150; shared VAs 61, p43-only 89 |
| Naming | 61 VAs are shared at the same address; 46 carry different symbolic labels (p08 uses UFUNCTION-style names, p43 uses recovered class/semantic ids) and 0 show an address conflict. |
| Rule 0010 | Both deliveries independently resolve DA_FamSkillItem_0010 as a disabled placeholder (bIsEnabled=false, no CutInCategory, empty effects, missing SYS_01RUL_10_00/01, omitted from MainGameRule list 1-9,11-19 and from the Suggest switch); it must not be aliased to 0018. |
| Handler resolution | p08 final omits the earlier chat-attributed handler VAs 0x144cdbba0/0x144cdbb40/0x144cdbd60/0x144cdbb80/0x144cdbcb0; its PlayFamAnim* handlers 0x144d6a5d0/0x144d6a610/0x144d6b0a0/0x144d6c830 are the redirect targets listed in p08_corrections (0x144cdbb40->0x144d6a5d0, 0x144cdbd60->0x144d6a610, 0x144cdbb80->0x144d6b0a0). |
| Verification | Cross-check computed from origin/agent-23/p08:analysis/gameplay/fam_runtime_recovered.json against p43 functions[].va; no p08 file was modified. |

### p57 - 3D/content inventory (`agent-30/p57`)

| Field | Value |
|---|---|
| Branch / commit | `agent-30/p57` @ `4f64772be1887db132aa5b4a41de655d68c32b3d` |
| Artifact | `analysis/models/scene3d_inventory.json` |
| Fam animation data assets | 83 total ({'comicMovie': 73, 'flipbookPair': 10}) |
| fam_animations.json rows | 72 ({'media': 62, 'flipbook': 10}); extra DA_ComicMovie_* = 11 |
| DA_FamTrickCutIn entries | 9 |
| Note | p57 inventories 83 BCS_FamAnimationDataAsset exports (73 comicMovie + 10 flipbookPair); 72 are rows in fam_animations.json (62 media / 10 flipbook, matching p43's animations[] mapping) and 11 DA_ComicMovie_* comic data assets are outside fam_animations.json but resolve to original movies (73/73 movie resolution in p57). p43's manifest animations[] mapping covers the 72 rows; the 9 DA_FamTrickCutIn entries are cross-listed in both. |

## 15. Verification record

- `python tools/rev/fam_runtime_probe.py` re-reads the original exe (SHA-256 pinned), verifies every function anchor byte hash, call site encoding, vtable slot, thunk rel32 target, registration anchor, data constant, runtime-flow VA reference, b17 133-check coverage, manifest gap text/hash alignment, rule 0010/legacy cooked fields, and runs `tools/gameplay/fam_b17_probe.py` live (133/133).
- Expected summary: 371 checks, 371 passed, 0 failed.
- Generator determinism: `tools/rev/fam_kb/build_fam_json.py` run twice emits identical bytes; `tools/rev/gen_fam_dossier.py --check` confirms this document matches the JSON.
