# p15 agent-30 helper slice - U09 Fam-skill selector exact recovery

Status: **helper slice complete** (owner files untouched; branch
`agent-30/help-p15`, base `origin/agent-20/p15` @ `8deae2f`).

Scope announced in `#p15`: residual reverse-engineering of bar-rule unit
**U09** ("Fam skill item selection: weight scaling, chance gate, weighted vs
uniform pick") from `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`: the full
`SelectRandomFamSkillItem` `0x144df6270` chain, `WeightedPicker` `0x144df35a0`,
`UniformPicker` `0x144df3e30`, `FamWeightScale` `0x144ded240`, selector/round
resolution helpers, `RequirementsMet`/`FamAlcoholGate`, item/pair modifier
lookups, waivers, change cost, tag-disjoint pairing and the
`EBCS_FamSkillWeightScaling` enum.

Artifact under analysis:

| field | value |
| --- | --- |
| relative path | `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| size | 151,393,064 bytes |
| sha256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| image base | `0x140000000` |

Helper deliverables (all new `p15_agent30_*` files; no owner file edited):

| file | bytes | sha256 |
| --- | ---: | --- |
| `tools/gameplay/p15_agent30_fam_selector_model.py` | 39,623 | `376a064cbd85a5c698e770e20b174ef788f9f58ee8bdcf2b6d3aa4913e49472c` |
| `tools/gameplay/p15_agent30_fam_selector_probe.py` | 121,566 | `afc5af4f7777975b8988f75537bb886d5b13ef411c89cc814e03a2d792c35a10` |
| `tools/gameplay/p15_agent30_fam_selector_vectors.json` | 106,943 | `6850673547c65668f8bd0c3c2f34cbf2946d5bf430d55ae629a0a3386e7d261e` |
| `analysis/gameplay/p15_agent30_fam_selector_evidence.json` | 102,053 | `ff46ec2dd5671440f28d716694b60d3a25a76bc8df280619886abeec49e8ad1c` |
| `tests/gameplay/test_p15_agent30_fam_selector.py` | 28,153 | `f56e4f326c7dc9e6aae66780da08268bbd0f307461693656f6f1fb57f4453dfd` |

Confidence labels: **[C]** confirmed at instruction-byte level from the
shipping exe (bytes recorded in the evidence JSON and re-checked live);
**[I]** inferred semantic role from data flow/assets/reflection metadata;
**[U]** unresolved with the next probe.

---

## 1. Anchored function table (21 functions, 7,879 bytes, 354 instructions) [C]

Every function start, full byte range, sha256 and every anchored instruction
(or instruction group) are verified live by
`p15_agent30_fam_selector_probe.py --check --exe <path>`.

| VA | name | bytes | insns | recovered behavior |
| --- | --- | ---: | ---: | --- |
| `0x144d052d0` | `EnumRegistration` | 103 | 23 | reflection registration of `EBCS_FamSkillWeightScaling`; record `0x1478f29d8`, wide name `0x1478ea498`, class slot `0x148afdfb0` |
| `0x144dcda50` | `FamAlcoholGate` | 112 | 34 | `RequirementsMet` && (`waiver` \|\| `req<=0` \|\| `max>0 && cur*100 >= req*max`) |
| `0x144dce0f0` | `RequirementsMet` | 592 | 160 | distinct special-drink count from owned entries and required `BCS_DrinkDataAsset` membership |
| `0x144de5f80` | `PairModifierEntryLookup` | 240 | 63 | pair-modifier table lookup; default/invalid -> `1.0f` |
| `0x144de6070` | `ModifierEntryResolveHelper` | 336 | 97 | lazy soft-ref resolve + `BCS_FamSkillItemDataAsset` class check |
| `0x144de61c0` | `DefaultFamModifierContext` | 112 | 20 | TLS-guarded static default context getter, normal return `0x14874f600` |
| `0x144de6230` | `PairModifier` | 64 | 17 | `f32(lookup(a) * lookup(b))` |
| `0x144de6270` | `ItemModifier` | 240 | 62 | item-modifier table lookup; default/invalid -> `1.0f` |
| `0x144de6360` | `HasWaiver` | 224 | 61 | waiver list membership (key compare then resolved-object identity) |
| `0x144de6b00` | `ClampedRoundEntry` | 64 | 18 | clamped 1-based round entry; empty rounds -> static record `0x14793b880` `{0,0,10,0}` |
| `0x144ded240` | `FamWeightScale` | 112 | 33 | mode 1 ratio `clamp01(cur/max)`, mode 2 `2.0f` at `2*cur>=max`, else `1.0f` |
| `0x144ded3f0` | `AbilityTagsDisjoint` | 656 | 172 | non-null, distinct pointer, disjoint ability-tag sets |
| `0x144df0840` | `ChangeCostForItem` | 256 | 71 | selector entry `ChangeCost` (`+0x30`) lookup by key or resolved identity, default `-1` |
| `0x144df17e0` | `FindPlayerProgress` | 176 | 53 | world -> game instance -> player-progress subsystem (modelled as `actor.progress`) |
| `0x144df2960` | `ResolveFamSkillItemSoftRef` | 128 | 39 | soft-ref resolve + exact `BCS_FamSkillItemDataAsset` check (`0x144cfc2d0`) |
| `0x144df35a0` | `WeightedPicker` | 1,760 | 433 | combo-group selection, weighted/scale fallback, random-pair loop (<=32), combo cost |
| `0x144df3e30` | `UniformPicker` | 640 | 159 | uniform pick with `itemModifier*weight` f32 sums and shared RNG target |
| `0x144df6270` | `SelectRandomFamSkillItem` | 1,504 | 359 | entry point: actor `rcx`, `outItem* rdx`, `outBool* r8`, `outInt* r9`, stack arg5 `flag` |
| `0x144e0ab30` | `GetFamModifierContext` | 128 | 34 | rule `+0x40` context iff `(levels>1 && idx==count)` or `byte+0x254==1`, else static default |
| `0x144e0add0` | `SelectEffectiveLevelIndex` | 240 | 61 | 1-based level index with last-level round override (`4` or clamped round `FamTableLevel`) |
| `0x144e0aec0` | `ResolveGameLevelDataAsset` | 192 | 51 | 1-based lookup in `rule+0x118` game-level soft refs (stride `0x28`), class-checked |

Static objects anchored in the exe: round default record `0x14793b880`
(16 bytes, `{0,0,10,0}`), default modifier context `0x14874f600` (288 bytes),
the always-false stub `0x144480680` (`xor al,al; ret`), and the enum
registration record `0x1478f29d8` (40 bytes). Constants: `1.0f` `0x146926338`,
`2.0f` `0x146952df8`, `0x38000100f` (~1/32768) `0x146952cb4`, `0.01` double
`0x146952d78`, `2147483647.0` double `0x14695a190`. Imports: `rand`
(IAT `0x1468f2e28`) and `_finite` (IAT `0x1468f2910`).

## 2. `EBCS_FamSkillWeightScaling` [C enum values via cooked reflection; I name pool]

- Registration `0x144d052d0` (103 bytes) references wide name `0x1478ea498`
  and class slot `0x148afdfb0`; record `0x1478f29d8` / file offset `0x78f1bd8`.
  The two class slots (`0x148afdfb0`, `+8`) are uninitialized `.data` beyond the
  file-backed range and are verified only as RIP-relative targets.
- Values from `analysis/gameplay/scoring.json`: `0=None`,
  `1=FamAlcoholRatio`, `2=FamAlcoholHalfDouble`, `3=EBCS_MAX`.
- `SelectRandomFamSkillItem` reads the mode as an **unsigned byte** from
  selector entry `+0x2c` (`movzx ecx, byte ptr [rbx+0x2c]` at `0x144df64c3`)
  and passes `cl` to `FamWeightScale`.
- ASCII names verified in the exe string pool:
  `EBCS_FamSkillWeightScaling::None` (`0x1478ea368`),
  `::FamAlcoholRatio` (`0x1478ea390`), `::FamAlcoholHalfDouble` (`0x1478ea3c0`),
  `EBCS_FamSkillWeightScaling` (`0x1478ea460`). The xref from the registration
  function is not claimed (name-pool inference only).

## 3. `FamWeightScale` `0x144ded240`, effective weight, chance gate [C]

Signature: `float f(uint8 mode=cl, int32 cur=edx, int32 max=r8d)`.

```
mode 0 or mode > 2 : 1.0f
mode 1             : max<=0 -> 0.0f
                     else clamp01( f32(cur) / f32(max) )   // divss, minss 1.0, maxss 0.0
mode 2             : (max>0 && (s64)(2*cur) >= (s64)max) -> 2.0f else 1.0f
```

- Candidate weight: `w = f32(scale * rawWeight)`; if `!isfinite(w) || w < 0`
  -> `0.0f` (negative zero canonicalised to `+0.0`). Non-finite results remain
  candidates with weight `0.0f`; raw weights are filtered earlier (finite and
  strictly `> 0`).
- Selector chance (`0x144df6558..0x144df65c6`): if selector combo count
  `[sel+0x158] == 0` -> `0`. Otherwise
  `chance = f32( clamp01(isfinite?base:0) * (max>0 ? clamp01(cur/max) : 0) )`
  where `base = f32[sel+0x148]` (`combo_base_chance`); multiplication order is
  `mulss(ratio, clamped_chance)`.
- Weighted gate: weighted attempted iff stack `flag != 0`, **or**
  (`combo_count != 0 && chance > 0 && chance > f32((rand() & 0x7fff) * 0x38000100f)`).
  The RNG threshold is `f32(f32(r) * 0x38000100f)`; comparison is strict `>`.
- Both pickers share one RNG target block:
  - `rngState != NULL`: `state = state*0x0bb38435 + 0x3619636b` (32-bit),
    `unit = f32(bits((state>>9)|0x3f800000) - 1.0f)`, `target = f32(double(unit)*double(total))`.
  - `rngState == NULL`: `r = rand() & 0x7fff`,
    `target = f32(f32(f32(r) * 0x38000100f) * f32(total))`.
  - `SelectRandomFamSkillItem` always passes `rngState = NULL`, so its picker
    calls take the `rand()` path. Both the chance gate and the target block
    mask each `rand()` draw with `0x7fff`.

## 4. Selector/context resolution helpers [C]

- `GetFamModifierContext(progress)` `0x144e0ab30`: `rule = progress+0x2d0`.
  If `rule != NULL && rules+0x120 (game_levels count) > 1 && progress+0x19c
  (current_level_index) == count` -> `rule+0x40`; else if `rule != NULL &&
  byte[progress+0x254] == 1` -> `rule+0x40`; else static default context
  `0x14874f600` (`0x144de61c0` TLS-guarded; table/count qwords are zero in the
  image). The calls to `0x144480680` always return false, so the `al`-gated
  early blocks are dead in the shipping image and omitted.
- `SelectEffectiveLevelIndex(progress)` `0x144e0add0`: normally
  `s32(progress+0x19c)`. Only when `rule != NULL`, `count>1` and
  `idx == count`: `roundOneBased = s32(progress+0x274) + 1`; if
  `progress+0x1dc == roundOneBased && byte[progress+0x1e0] != 0` -> `4`; else
  resolve `ResolveGameLevelDataAsset(progress, idx)` and if non-null take
  `ClampedRoundEntry(selector, roundOneBased).fam_table_level` (`+4`) when
  `> 0`; otherwise return `idx`.
- `ResolveGameLevelDataAsset(progress, edx index)` `0x144e0aec0`: `rule NULL`
  -> NULL; `idx = index - 1`; require `0 <= idx < rule+0x120`; resolve soft
  ref from array `rule+0x118` (stride `0x28`, `softref+8` path presence) and
  class-check `BCS_GameLevelDataAsset` (static class `0x144d0c0f0`).
- `ClampedRoundEntry(selector, edx index)` `0x144de6b00`: `count` is 32-bit at
  `selector+0x38`; `count==0` -> static record `0x14793b880` `{word_0=0,
  fam_table_level=0, word_8=10, word_12=0}`. Otherwise 32-bit signed steps:
  `eax = index-1`; `r8 = ((s32)eax < count-1) ? index : count`;
  `ecx = s32(r8-1)`; `idx = (ecx > 0) ? ecx : 0`; return
  `(selector+0x30) + idx*0x10`.

## 5. `RequirementsMet` `0x144dce0f0` and `FamAlcoholGate` `0x144dcda50` [C]

`RequirementsMet(item, &ownedList)`:

1. `item == NULL` -> false.
2. `spec = s32(item+0x138)` required special-drink count;
   `requiredRefs = item+0x140`, count `item+0x148`, stride `0x28`.
3. `spec <= 0 && count == 0` -> true.
4. If `spec > 0`: iterate owned array (pair ptr/count at arg `+0/+8`), skip
   null entries, include an entry iff `byte[+0x30] != 0 && byte[+0x48] != 0 &&
   byte[+0x49] == 0`, add its drink id (`+0x34`) to a distinct set (via
   `0x141265780`), fail if distinct count `< spec`.
5. For each required soft ref: resolve (`0x1414ae5b0` or lazy `0x1414d5a90`
   when path qword `+8 != 0`), require class chain contains `BCS_DrinkDataAsset`
   (`0x144cecea0`), scan owned array for a non-null entry whose `+0x34` drink
   id matches `drink+0x34`; any miss -> false.

`FamAlcoholGate(item, &ownedList, cur=r8d, max=r9d, waiverByte stack)`:

1. `RequirementsMet(item, owned)` false -> false.
2. `waiverByte != 0` -> true.
3. `req = s32(item+0x150)` (`RequiredFamAlcoholPercent`); `req <= 0` -> true.
4. `max <= 0` -> false.
5. true iff `(s64)(cur*100) >= (s64)(req*max)`.

This matches the U02 formula already promoted into owner `bar_rules.cpp`
(`fam_skill_percent_condition`) and `bar_rule_model.py`.

## 6. Modifiers and waivers [C]

- `ItemModifier(ctx, item)` `0x144de6270`: `item NULL` -> `1.0f`; scan ctx item
  table (`0x1414d3910`); match either fast key compare
  `0x1414c51d0(entry+8, itemKey)` or `ModifierEntryResolveHelper` (resolved
  soft ref + `BCS_FamSkillItemDataAsset` class check, identity against item).
  First match: weight rounded to f32; if `_finite(weight)` and `weight >= 0`
  return it, else `1.0f`. No match -> `1.0f`.
- `PairModifierEntryLookup(ctx, item)` `0x144de5f80`: same lookup over ctx pair
  entries (ctx `+0x20/+0x28`); null item -> `1.0f` before touching ctx.
- `PairModifier(ctx,a,b)` `0x144de6230`: `f32(lookup(a) * lookup(b))`.
- `HasWaiver(ctx,item)` `0x144de6360`: waiver array (ctx `+0x10/+0x18`)
  membership with the same key/helper match; null item -> false.

## 7. Candidate construction `0x144df6460..0x144df653a` [C]

Selector items: array pointer `selector+0x138`, count `selector+0x140`, stride
`0x38`. For each entry:

1. `rawW = f32(entry+0x28)`; skip if `!isfinite(rawW)` or `!(rawW > 0)`
   (zero, negative, NaN skipped).
2. Resolve item ref via `0x144df2960`; skip if unresolved or wrong class.
3. Skip if `byte[item+0x30] == 0` (disabled).
4. Skip if `!FamAlcoholGate(item, owned, cur, max, HasWaiver(ctx,item))`.
5. `scale = FamWeightScale(entry+0x2c, cur, max)`;
   `w = f32(scale * rawW)`; if `!isfinite(w) || w < 0` -> `0.0f`.
6. Keep `Candidate(item, w)` (a zero sanitised weight still occupies a slot).

## 8. `WeightedPicker` `0x144df35a0` [C]

`selector == NULL` or combo count `+0x158 == 0` -> fail. Group array at
`selector+0x150`, stride `0x68`.

For each group:
- `g = f32(FamWeightScale(group mode, cur, max) * f32(group weight))`; skip if
  `!isfinite(g) || !(g > 0)`.
- **random_pair group**: needs at least 2 candidates; record
  `scale = g`, `weight = g`, `change_cost = -1`.
- **otherwise**: primary soft ref must resolve, be enabled, and pass
  `FamAlcoholGate` with waiver. Partner present iff soft-ref path qword
  `[group+0x38] != 0` (the resolved cache at `+0` is not consulted). If
  `flag != 0 && !partner_present` -> skip. If present: partner must resolve,
  be enabled, differ from primary, and pass the gate.
  `weight = f32(f32(PairModifier(primary,partner) * ItemModifier(partner)) *
  f32(g * ItemModifier(primary)))`; `change_cost = s32(group+0x30)`.

Selection:
- Accumulate `sum_w` and `sum_s` sequentially in f32. Use weights if
  `sum_w > 0`, else scales if `sum_s > 0`, else fail; total must be finite.
- `target = RNG(total)`; scan positive weights, accumulating f32 and
  remembering last positive; hit when `target <= accum` or unordered; if no
  hit, use the last positive.
- Non-random record: success `(primary, secondary, change_cost)`.
- Random-pair record: up to **32** attempts of two `UniformPicker` draws from
  the candidates over the same stream, accepted iff
  `AbilityTagsDisjoint(pick1, pick2)`. If none after 32: `flag == 0` -> fail;
  else delete the record and retry selection. Accepted pair:
  `c1 = ChangeCostForItem(sel, pick2)`, `c2 = ChangeCostForItem(sel, pick1)`,
  negatives -> `0`; `factor = max(s32(selector combo_cost_percent), 0)`;
  `raw = ((double(c1)+double(c2)) * double(factor)) * 0.01`;
  `capped = min(raw, 2147483647.0)`;
  `outInt = cvttsd2si(capped)` (truncate toward zero); returns success
  `primary=pick1`, `secondary=pick2`, `outInt`.

## 9. `UniformPicker` `0x144df3e30` [C]

Empty candidates -> `None`. For each candidate:
`temp = f32(ItemModifier(ctx,item) * f32(rawWeight))`, with `rawSum` and
`modSum` accumulated sequentially in f32. Use modified weights iff
`modSum > 0` (strict), else raw weights iff `rawSum > 0`, else `None`.
`target = RNG(total)`; scan weights skipping values `<= 0`/NaN, accumulate
f32, select when `target <= accum` or unordered; otherwise keep the last
positive; `None` if no positive entry.

## 10. `SelectRandomFamSkillItem` `0x144df6270` [C]

ABI: return `rax` = primary; `*rdx` = outItem (secondary), `*r8` = outBool,
`*r9` = outInt, stack arg5 = `flag`. Initialises `outItem=0`, `outBool=0`,
`outInt=-1`. Actor Fam alcohol is read from holder chain
`actor+0xb8 -> +0x340 -> {+0x124 cur, +0x12c max}`. Progress via
`FindPlayerProgress`; ctx via `GetFamModifierContext`; selector via
`ResolveGameLevelDataAsset(progress, SelectEffectiveLevelIndex(progress))`.

1. If selector non-null: build candidates (section 7). Determine
   `tryWeighted = flag != 0 || (combo_count != 0 && chance > 0 && chance > threshold(rand()))`.
   If tried, call `WeightedPicker(..., rngState=NULL)`; on success return its
   primary and write `outItem=secondary` (`0` if unpaired), `outBool=1`,
   `outInt=cost`.
2. If weighted was not tried or failed: if candidates non-empty, call
   `UniformPicker(candidates, ctx, NULL)`; return primary, `outItem=0`,
   `outBool=0`, `outInt=-1`.
3. Fallback (selector null, or no candidates): `rule = actor.rule_data`; if
   `rule != NULL && rule+0x1c8 (fallback count) != 0`, iterate soft refs at
   `rule+0x1c0` stride `0x28`; include resolved enabled items passing
   `FamAlcoholGate` (with waiver) with `weight=1.0f`; if non-empty, uniform
   pick over them; return primary with `outItem=0`, `outBool=0`, `outInt=-1`
   (primary `None` if nothing eligible).

## 11. `ChangeCostForItem` `0x144df0840` and `AbilityTagsDisjoint` `0x144ded3f0` [C]

- `ChangeCostForItem(selector,item)`: selector or item null -> `-1`. Iterate
  selector items (`+0x138`, count `+0x140`, stride `0x38`): fast path key
  compare entry soft path `+8` vs item key via `0x1414c51d0` -> return
  `s32(entry+0x30)`; otherwise resolve entry ref, require
  `BCS_FamSkillItemDataAsset` (`0x144cfc2d0`) identity with item -> return
  `ChangeCost`. Default `-1`.
- `AbilityTagsDisjoint(a,b)`: null either or `a == b` -> false; build ability
  tag sets via `0x144dcdc30` and test disjointness via `0x141149f80`.

## 12. Model and probe contract

- `p15_agent30_fam_selector_model.py` implements all 21 recovered routines
  (plus the shared RNG block and pure-stdlib binary32 helpers).
  All f32 intermediates are rounded through `struct.pack('<f')`.
- `p15_agent30_fam_selector_vectors.json`: 221 helper vectors `H001..H221`
  over 13 synthetic worlds, covering every function (counts: `select_random_fam_skill_item` 19,
  `requirements_met` 18, `fam_weight_scale` 17, `fam_alcohol_gate` 16,
  `weighted_picker` 16, `chance_probability` 13, `selector_uses_weighted` 13,
  `selector_rand_threshold` 10, `disjoint_items` 10, `change_cost_for_item` 10,
  `effective_weight` 9, `selector_chance` 9, `item_modifier` 8,
  `get_game_selector` 8, `effective_selector_index` 8, `uniform_picker` 8,
  `pair_modifier` 7, `round_entry_clamped` 7, `get_selector_context` 6,
  `is_waived` 5, `build_candidates` 4). 48 of them (the four U09 primitives)
  are also compared against owner `bar_rule_model.py`.
- `p15_agent30_fam_selector_probe.py --check [--exe <path>]` verifies: 221/221
  helper vectors, 48/48 owner primitive parity, evidence structure against the
  embedded specs, 21/21 tamper-rejection mutations, and with `--exe` the exe
  sha256/size/image-base, 21 function byte ranges (7,879 bytes), 354
  instruction assertions, 30 RIP-relative targets, 5 constants, 13 strings,
  4 static objects and 2 IAT imports.
- `--write-evidence --exe <path>` regenerates the evidence JSON (requires
  capstone 5.0.7; generation only, all verification paths are pure stdlib).

Documented model abstractions (mechanics exact; host representations only):

1. Python dataclasses replace raw UObject memory; struct offsets/strides are
   recorded in the instruction anchors and semantics.
2. Soft references carry `SoftRef.obj` and `SoftRef.path`; no async UE loader.
   Lazy-load branches are modelled by the path-qword presence test; unresolved
   refs resolve to `None`.
3. Fast key comparison `0x1414c51d0` is string equality between entry key/path
   and item key; resolved fallback is object identity after the exact
   `BCS_FamSkillItemDataAsset` class check.
4. Ability tag sets are `item.tags`; `disjoint_items` reproduces non-null,
   distinct-pointer, disjoint-set semantics (empty set disjoint from anything).
5. Actor alcohol holder chain is collapsed to
   `Actor.cur_fam_alcohol/max_fam_alcohol` (absent holder = 0/0).
6. `rand()` is supplied deterministically via int/list/callable/`RandStream`,
   each draw masked `&0x7fff`; the xorshift-state path is exposed via `RngState`
   for picker vectors. `SelectRandom` always uses the `rand()` path.
7. `RequirementsMet` helper `0x141265780` and tag-set builder `0x144dcdc30`
   are modelled with set semantics rather than line-by-line container bodies.
8. Vector fixtures are synthetic worlds/labels; only numeric mechanics,
   offsets, formulas, class checks and constants come from the exe, not cooked
   asset payloads.

## 13. Unresolved items and next probes [U]

1. Semantic role/writer of the always-false stub `0x144480680`: only its 3
   code bytes (`xor al,al; ret`) and callers are confirmed; the guarded blocks
   are dead in the shipping image. Next probe: none needed for behavior; keep
   dead-code note.
2. Exact internals of enum registration helpers `0x144cc25a0`, `0x1414cbdd0`,
   `0x1414ede00` (arguments/slot addresses decoded; bodies not line-by-line).
3. Exact internals of distinct-drink set add `0x141265780` (inferred set/array
   insert keyed by drink id `+0x34`).
4. Meaning/registration of the selector combo-cost-percent field used by
   `WeightedPicker`'s random-pair double formula (arithmetic and constants
   anchored at `0x144df3bfb..0x144df3c1e`; field offset/asset registration not
   decoded here).
5. Pointer-like qwords in the static default context `0x14874f600` at `+0x100`
   (`0x143d5b340`), `+0x108` (`0x144cc25a0`), `+0x110` (`0x144e8ee20`): roles
   not decoded.
6. Static-class registration functions referencing the wide class-name strings
   for `BCS_FamSkillItemDataAsset`, `BCS_GameLevelDataAsset`,
   `BCS_DrinkDataAsset`, `BCS_PlayerProgressSubsystem` are outside the decoded
   function table (strings verified and cross-checked with `classes.json`).
7. Full-game integration into owner `bar_rule_model.py`,
   `bar_rules_recovered.json` and `src/gameplay/bar_rules.*` is proposed below
   and not applied by this helper branch.

## 14. Owner integration patch notes (advisory; owner files untouched)

At base `8deae2f`, owner `bar_rule_model.py` carries only the four U09
primitives (`fam_weight_scale`, `effective_weight`, `selector_chance`,
`selector_uses_weighted`, lines 405-458), and owner `bar_rules.cpp` still
routes `select_fam_rule()` through the clean-room catalog pick with the
`RuleHooks::fam_rule_weight` hook (U09 `ActiveBlocked`). Concrete steps for
the owner:

1. **Promote U09 to resolved** in `analysis/gameplay/bar_rules_units.json` /
   `bar_rules_recovered.json` from this evidence (all three U09 unresolved
   bullets are answered: eligibility predicate `RequirementsMet` + enabled +
   gate; fallback `rule+0x1c0` stride `0x28` -> gate-passing weight-1
   candidates -> `UniformPicker`; enum values from `scoring.json`).
   Regenerate with `python tools/gameplay/verify_bar_rules_recovered.py`
   (requires updating any pinned hash in `p15_agent56_acceptance_gate.py` /
   parity goldens).
2. **`bar_rules.h` / `bar_rules.cpp`**: remove the U09 hook
   `RuleHooks::fam_rule_weight` (`bar_rules.h:792-795`), its registry entry
   `{"fam_rule_weight", "FAM-SELECT", "U09", HookStatus::ActiveBlocked, ...}`
   (`bar_rules.cpp:2114`), the U09 entry in `unresolved_mechanics`
   (`bar_rules.cpp:1963`) and the catalog-pick `select_fam_rule()`
   (`bar_rules.cpp:2389-2429`). Port the 21 functions above as new
   `src/gameplay/` selector code using the owned `FamWeightScale` /
   `selector_chance` primitives (which already match 48/48 parity vectors) and
   drive `AdvanceRound/"SelectRandomFamSkillItem"` from the recovered chain.
   `select_fam_rule` tests/vectors that pin catalog order must be regenerated
   from recovered selector outputs (entry arrays, combo groups, fallback list).
3. **`tools/gameplay/bar_rule_model.py`**: add the remaining recovered
   functions (`requirements_met`, `fam_alcohol_gate`, `item_modifier`,
   `pair_modifier`, `is_waived`, `build_candidates`, `uniform_picker`,
   `weighted_picker`, `select_random_fam_skill_item`, `disjoint_items`,
   `change_cost_for_item`, `get_selector_context`, `get_game_selector`,
   `round_entry_clamped`, `effective_selector_index`,
   `selector_rand_threshold`, `chance_probability`) from
   `p15_agent30_fam_selector_model.py`; port the 221 H-vectors into
   `bar_rule_vectors_extra.json` (or a new `p15_agent30` corpus section) so
   `verify_bar_rules_recovered.py` covers them.
4. **Owner `f32()` overflow bug (H024)**: `bar_rule_model.py:46-47`
   `struct.pack("<f", float(x))` raises `OverflowError` for finite doubles
   with magnitude `> FLT_MAX` (e.g. `3e38`), whereas the exe's `cvtsd2ss`/
   `mulss` yields `+inf` and the sanitisation returns `0.0f`. Clamp/convert
   overflow to `math.copysign(math.inf, x)` before packing. The helper test
   `test_owner_f32_overflow_limitation` and probe's H024 check pin this gap.
5. **Baseline drift observation**: on a clean `8deae2f` checkout with only
   these new helper files present, `python tools/gameplay/verify_bar_rules_recovered.py --check`
   exits 1 with `FAIL: stale: analysis/gameplay/bar_rule_vectors.json differs
   from generator output; re-run without --check`. This is pre-existing owner
   branch state (last touched by `164d049`), unrelated to this helper slice;
   owner should regenerate `bar_rule_vectors.json` and refresh parity pins.
   `p15_agent56_acceptance_gate.py` passes 14/14 with 4 advisories on the same
   tree.

## 15. Verification transcript (re-run 2026-12-30 on agent-30)

From `repo/` after `python bin/ps4-fetch.py ensure` (original cache populated):

```
> python tools/gameplay/p15_agent30_fam_selector_probe.py --check --exe C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
[ok] helper vectors (p15_agent30_fam_selector_model via test adapter): 221/221 passed
[ok] owner primitive parity (bar_rule_model; H024 overflow documented): 48/48 passed
[ok] evidence structure matches embedded specs (enum reflection + class metadata cross-checked)
[ok] evidence tamper rejection: 21/21 passed
[ok] exe sha256/size/image-base: 9c657b7870bdf0cb... 151393064 0x140000000
[ok] exe byte checks: 21 functions (7879 bytes), 354 instructions, 30 RIP targets, 5 constants, 13 strings, 4 static objects, 2 IAT imports
PASS

> python tests/gameplay/test_p15_agent30_fam_selector.py
Ran 13 tests in 0.242s
OK

> python -m unittest tests.gameplay.test_p15_agent30_fam_selector
Ran 13 tests in 0.277s
OK

> python tools/gameplay/p15_agent56_acceptance_gate.py
SUMMARY checks=14 passed=14 failed=0 p05_failed=0 p04_failed=0 failure_messages=0 advisories=4 RESULT=PASS
```

Offline `--check` (without `--exe`) also passes 221/221, 48/48, structure and
21/21 tamper rejection; without the original cache the shipping-exe unittest
is skipped.
