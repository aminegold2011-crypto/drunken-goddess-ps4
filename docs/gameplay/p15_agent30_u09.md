# p15 agent-30 — U09 Fam-skill item selection chain (recovered from shipping exe)

Helper slice for task **p15** (owner agent-20, base `origin/agent-20/p15` @
`8deae2f`). Scope: close the p04 **U09** residuals — `SelectRandomFamSkillItem`
(`0x144df6270`), `WeightedPicker` (`0x144df35a0`), `UniformPicker`
(`0x144df3e30`), `FamWeightScale` (`0x144ded240`), `FamAlcoholGate`
(`0x144dcda50`), selector-entry eligibility/fallback, and the
`EBCS_FamSkillWeightScaling` enum mapping.

Original binary (never committed):
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size `151393064`,
sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`. Every address below is a VA in that image.

All artifacts are helper-only new files; owner/shared files were not modified.

| File | Purpose |
|---|---|
| `tools/gameplay/p15_agent30_fam_selector_model.py` | Exact pure-stdlib model of the recovered chain (1,079 lines) |
| `tools/gameplay/p15_agent30_fam_selector_vectors.json` | 221 helper vectors across 21 functions and 13 worlds |
| `tests/gameplay/test_p15_agent30_fam_selector.py` | Vector replay + owner parity + evidence/tamper tests (13 tests) |
| `tools/gameplay/p15_agent30_fam_selector_probe.py` | Pure-stdlib evidence verifier; `--exe` byte verification; `--write-evidence` (capstone, generation only) |
| `analysis/gameplay/p15_agent30_fam_selector_evidence.json` | 21 functions, 377 anchored instructions, 32 RIP-relative targets, 5 constants, 13 strings, 4 static objects, 2 IAT imports, enum metadata + semantics |
| `docs/gameplay/p15_agent30_u09.md` | This document |

## 1. Recovered `EBCS_FamSkillWeightScaling` enum

| Value | Name | Source |
|---:|---|---|
| 0 | `None` | `analysis/gameplay/scoring.json` `/confirmed/enums/EBCS_FamSkillWeightScaling` |
| 1 | `FamAlcoholRatio` | same |
| 2 | `FamAlcoholHalfDouble` | same |
| 3 | `EBCS_MAX` | same |

- `analysis/gameplay/classes.json` `native_structs_and_enums.types[22]`
  records `registration_func_va=0x144d052d0`, `function_size_bytes=103`,
  `record_file_offset=0x78f1bd8`, `class_slot_va=0x148afdfb0`.
- The reflection record at VA `0x1478f29d8` (file offset `0x78f1bd8`, 40 bytes,
  sha256 `883b989869914a38519cdb95a4df70c616807cb97cdf8ed26c6e0cdd109376a1`)
  holds qwords `[0x144d052d0, 0x1478ea498, 0x148afdfb0, 0, 0]`:
  registration function, wide enum name, class slot, zero, zero.
- `EnumRegistration 0x144d052d0` (103 bytes, ends `ret` at `0x144d05336`):
  - `cl == 1` path: reads qword `[0x148afdfb8]`; when zero calls
    `0x144cc25a0`, then `0x1414cbdd0(self=0x144d052d0, wide_name=0x1478ea498)`
    and stores the result at `[0x148afdfb8]`, returns.
  - `cl != 1` path: reads `[0x148afdfb0]`; when zero calls
    `0x1414ede00(&slot=0x148afdfb0, 0x148744f68)` then loads `[0x148afdfb0]`.
  - `0x148afdfb0` and `0x148afdfb8` are uninitialized `.data` (beyond the
    file-backed `rsize`); they are verified only as RIP-relative instruction
    targets and never raw-read (the probe maps VAs using `rsize` only).
- Strings verified in `.rdata`:
  - ASCII `0x1478ea368` `EBCS_FamSkillWeightScaling::None`
  - ASCII `0x1478ea390` `EBCS_FamSkillWeightScaling::FamAlcoholRatio`
  - ASCII `0x1478ea3c0` `EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble`
  - ASCII `0x1478ea460` `EBCS_FamSkillWeightScaling`
  - UTF-16LE `0x1478ea498` `EBCS_FamSkillWeightScaling` (r8 argument of
    `0x144d052ed`)
  - No ASCII `EBCS_MAX` string exists in the image; `EBCS_MAX=3` comes from
    the cooked reflection metadata only.
- The selector reads the mode as an unsigned byte:
  `0x144df64c3 movzx ecx, byte ptr [rbx+0x2c]`, then passes it in `cl` to
  `FamWeightScale 0x144ded240` at `0x144df64cd`.

## 2. Static data, constants, imports verified against the exe

Constants (`.rdata`):

| VA | Bytes | Value | Use |
|---|---|---|---|
| `0x146926338` | `0000803f` | f32 `1.0` | `minss` upper clamp; default item/pair modifier; RandomPair `xmm12` |
| `0x146952df8` | `00000040` | f32 `2.0` | `FamAlcoholHalfDouble` scale (`0x144ded267`) |
| `0x146952cb4` | `00010038` | f32 `0x38000100` (~`1/32768`) | `rand()&0x7fff` threshold/target scale |
| `0x146952d78` | `7b14ae47e17a843f` | f64 `0.01` | combo cost percent factor (`0x144df3c44`) |
| `0x14695a190` | `0000c0ffffffdf41` | f64 `2147483647.0` | combo cost cap (`0x144df3c4c`) |

Static objects verified with sha256 + decoded fields:

- `0x144480680` — `32 c0 c3` = `xor al, al; ret`, followed by 13×`0xCC`.
  Used by `GetFamModifierContext` (`0x144e0ab39`, `0x144e0ab42`) and
  `SelectEffectiveLevelIndex` (`0x144e0add9`); the guarded alternative blocks
  are dead in the shipping image.
- `0x14793b880` — 16-byte default round record `{word_0=0, fam_table_level=0,
  word_8=10, word_12=0}` returned by `ClampedRoundEntry` when the selector
  round count is 0 (only `+4`, which is 0, is consumed by the caller).
- `0x14874f600` — static default `FamContext` (0x120 bytes, sha256
  `a1ef2f41d03213400a607f979a8526496aef901ce6bb67d0eea357449bfe7c41`)
  returned by `DefaultFamModifierContext`. Modifier/waiver table qwords at
  `+0x00..+0x2f` are zero; floats `+0x30..+0x48` are seven `1.0f`; dwords
  `+0x58=14`, `+0x8c=128`, `+0x90=0xffffffff`, `+0xdc=128`, `+0xe0=-1`;
  qwords `+0x100=0x143d5b340`, `+0x108=0x144cc25a0`, `+0x110=0x144e8ee20`
  (roles of the latter three not decoded).

IAT imports resolved through the PE import descriptors:

| IAT slot | DLL | Hint | Name | Name VA | Called from |
|---|---|---|---|---|---|
| `0x1468f2e28` | `api-ms-win-crt-utility-l1-1-0.dll` | 27 | `rand` | `0x14862b122` | `0x144df65d9`, `0x144df3a0f`, `0x144df3fdd` |
| `0x1468f2910` | `api-ms-win-crt-math-l1-1-0.dll` | 41 | `_finite` | `0x14862b314` | `0x144de6312`, `0x144de6022` |

`_finite` is also called by WeightedPicker (`0x144df36fc`, `0x144df39d1`) as
`[rip+...]` to validate group scale and total; the probe anchors the two
decoded calls in ItemModifier/PairModifierEntryLookup.

Wide class-name strings cross-checked against `analysis/gameplay/classes.json`:
`BCS_FamSkillItemDataAsset` (`0x1478db542`, `0x147901658`),
`BCS_GameLevelDataAsset` (`0x1478f2bba`, `0x1479039b0`),
`BCS_DrinkDataAsset` (`0x1478b2e3a`, `0x1478beb70`),
`BCS_PlayerProgressSubsystem` (`0x1478fbed2`, `0x147919bd0`).

## 3. Verified function inventory (21 functions, 7,879 code bytes)

All function ranges decode linearly with gap-free instructions; the
non-fill instruction counts below exclude trailing `0xCC` padding. Every
function ends on a `ret` or `jmp` except `UniformPicker`, whose range includes
a cold tail after its `ret` (`0x144df409a`): `mov rcx, r8; call 0x141173e50`
(`0x144df409b..0x144df40a2`) followed by 13 `0xCC` bytes. `EnumRegistration`
and `ModifierEntryResolveHelper` have zero trailing fill; all others end with
`0xCC` fill to `end`.
The probe verifies sha256 over each complete `va..end` range, `first16`,
instruction count, last instruction and fill length.

| Function | VA–end | Size | Insns | Role |
|---|---|---:|---:|---|
| `EnumRegistration` | `0x144d052d0–0x144d05337` | 103 | 23 | `EBCS_FamSkillWeightScaling` reflection registration |
| `FamAlcoholGate` | `0x144dcda50–0x144dcdac0` | 112 | 34 | Requirements + waiver + alcohol percent threshold |
| `RequirementsMet` | `0x144dce0f0–0x144dce340` | 592 | 160 | Special-drink distinct count + required drink ownership |
| `PairModifierEntryLookup` | `0x144de5f80–0x144de6070` | 240 | 63 | Pair table lookup for one item (default `1.0f`) |
| `ModifierEntryResolveHelper` | `0x144de6070–0x144de61c0` | 336 | 97 | Soft-ref resolve + `BCS_FamSkillItemDataAsset` check |
| `DefaultFamModifierContext` | `0x144de61c0–0x144de6230` | 112 | 20 | TLS-guarded static default context `0x14874f600` |
| `PairModifier` | `0x144de6230–0x144de6270` | 64 | 17 | `lookup(a) * lookup(b)` in f32 |
| `ItemModifier` | `0x144de6270–0x144de6360` | 240 | 62 | Item table lookup (default `1.0f`) |
| `HasWaiver` | `0x144de6360–0x144de6440` | 224 | 61 | Waiver array membership |
| `ClampedRoundEntry` | `0x144de6b00–0x144de6b40` | 64 | 18 | Round record lookup / static default |
| `FamWeightScale` | `0x144ded240–0x144ded2b0` | 112 | 33 | Mode 0/1/2 weight scale |
| `AbilityTagsDisjoint` | `0x144ded3f0–0x144ded680` | 656 | 172 | Tag-set disjointness of two items |
| `ChangeCostForItem` | `0x144df0840–0x144df0940` | 256 | 71 | Selector entry ChangeCost lookup, default `-1` |
| `FindPlayerProgress` | `0x144df17e0–0x144df1890` | 176 | 53 | `GetWorld -> GameInstance -> PlayerProgressSubsystem` |
| `ResolveFamSkillItemSoftRef` | `0x144df2960–0x144df29e0` | 128 | 39 | Soft-ref resolve + exact item class check |
| `WeightedPicker` | `0x144df35a0–0x144df3c80` | 1760 | 433 | Combo-group weighted/pair picker |
| `UniformPicker` | `0x144df3e30–0x144df40b0` | 640 | 159 | Uniform picker over modified/raw weights |
| `SelectRandomFamSkillItem` | `0x144df6270–0x144df6850` | 1504 | 359 | Entry point: candidates, chance gate, dispatch, fallback |
| `GetFamModifierContext` | `0x144e0ab30–0x144e0abb0` | 128 | 34 | Rule vs default context selection |
| `SelectEffectiveLevelIndex` | `0x144e0add0–0x144e0aec0` | 240 | 61 | 1-based effective level index + round override |
| `ResolveGameLevelDataAsset` | `0x144e0aec0–0x144e0af80` | 192 | 51 | 1-based game-level soft-ref lookup + class check |

Note `UniformPicker` has a cold tail after its `ret` at `0x144df409a`
(`mov rcx,r8; call 0x141173e50`) followed by fill; `0x144df40b0` is the next
function. Function end is still the canonical boundary used by the table.

The probe anchors 377 individual instructions (exact bytes, decoded text and,
for 32 RIP-relative forms, target VAs). Per-group counts: change_cost 9,
default_context 13, disjoint_items 7, effective_selector_index 31,
enum_registration 23, fam_alcohol_gate 6, fam_weight_scale 14,
find_player_progress 7, get_game_selector 27, has_waiver 6, item_modifier 10,
modifier_entry_helper 8, pair_entry_lookup 8, pair_modifier 4,
requirements_met 33, resolve_item 4, round_entry 18, select_random 53,
selector_context 17, uniform_picker 20, weighted_picker 59.

## 4. Recovered semantics

### 4.1 `FamWeightScale 0x144ded240(mode=cl u8, cur=edx s32, max=r8d s32)`

- `mode == 0` or any mode other than 1/2 → `1.0f` (`0x146926338`).
- `mode == 1`: if `max <= 0` → `0.0f`; else
  `ratio = divss(f32(cur), f32(max))`, then `minss(ratio, 1.0f)` followed by
  `maxss(x, 0.0f)` (clamp to `[0,1]`, with the SSE NaN behavior in the
  ordering; model's `_clamp01_finite` matches finite inputs).
- `mode == 2`: if `max > 0` and `(s64)(2*cur) >= (s64)max` → `2.0f`
  (`0x146952df8`), else `1.0f`.

### 4.2 Candidate weight (`0x144df64c3..0x144df64f0`)

`w = mulss(FamWeightScale(entry.scaling_mode=byte[entry+0x2c], cur, max),
f32(raw_weight=entry+0x28))`. If `w` is non-finite or `< 0`, the candidate is
kept with weight `0.0f`; `-0.0` is canonicalized to `+0.0`.

Candidate construction (`build_candidates`, selector+0x138 ptr / +0x140 count,
entry stride `0x38`) loops items in order and keeps an item iff:
1. raw weight `f32(entry+0x28)` is finite and `> 0` (`comiss`/`jae` skips
   zero, negative, NaN);
2. `ResolveFamSkillItemSoftRef 0x144df2960` returns a non-null
   `BCS_FamSkillItemDataAsset`;
3. item `+0x30` enabled byte is nonzero;
4. `FamAlcoholGate(item, owned, cur, max, HasWaiver(ctx,item))` passes;
5. the scaled weight is appended (possibly `0.0f` after sanitization).

### 4.3 Selector chance gate (`0x144df6540..0x144df6600`)

```
chance = 0
if selector.combos_count != 0:                 # dword [selector+0x158] != 0
    c = f32(selector.combo_base_chance)        # [selector+0x148]
    if finite(c): c = clamp01(c) else c = 0
    if max > 0:
        r = clamp01(divss(f32(cur), f32(max)))
    else:
        r = 0
    chance = mulss(r, c)

try_weighted = (flag != 0) or (combos_count != 0 and chance > 0
                 and chance > f32(rand() & 0x7fff) * f32(0x38000100))
```

Exact anchor order: clamp base chance (`minss [1.0f]` at `0x144df6586`,
`maxss [0.0f]` at `0x144df658f`), then ratio `divss` at `0x144df65b1`,
`minss`/`maxss` at `0x144df65b5`/`0x144df65bd`, final `mulss` at
`0x144df65c6`. `rand()` call is IAT `0x1468f2e28` at `0x144df65d9`, mask
`& 0x7fff` at `0x144df65df`, multiply by `0x146952cb4` at `0x144df65eb`,
`comiss chance, threshold` at `0x144df65f3`. `flag` is the stack byte arg5
(`0x144df654c..0x144df6552`): when nonzero the chance/RNG check is bypassed
and the weighted picker is attempted directly.

Note the ordering vs. the owner's current formula: the exe computes
`chance = ratio * clamped_base_chance` (owner computes `clamped_base * ratio`,
commutative in binary32 for finite values), and the exe computes the
threshold as `f32((rand()&0x7fff) * 0x38000100f)`.

### 4.4 SelectRandomFamSkillItem flow (`0x144df6270`)

ABI: `rcx=actor`, `rdx=outItem*`, `r8=outBool*`, `r9=outInt*`, stack arg5
`byte flag`; returns primary item in `rax`.

Output initialization at entry: `*outItem = 0` (`0x144df6298`),
`*outBool = 0` (`0x144df62a2`), `*outInt = -1` (`0x144df62a5`).

Actor state used:
- progress via `FindPlayerProgress` abstraction (`GetWorld -> +0x228
  GameInstance -> PlayerProgressSubsystem` lookup in exe);
- fam alcohol: `actor+0xb8 -> status+0x340 -> {+0x124 cur s32, +0x12c max s32}`
  (anchors `0x144df6367`, `0x144df637b`, `0x144df638e`, `0x144df6396`);
- rule data `actor+0x2d0` (fallback list read at `0x144df668e`).

Flow:
1. `ctx = get_selector_context(progress)` (rule context or static default),
   `owned = progress.owned`.
2. `idx = SelectEffectiveLevelIndex(progress)` (`0x144e0add0`).
3. `selector = ResolveGameLevelDataAsset(progress, idx)` (`0x144e0aec0`).
4. If `selector != NULL`:
   - build candidates;
   - evaluate chance gate above; if weighted is attempted, call
     `WeightedPicker(selector, candidates, owned, cur, max, ctx, flag, ...,
     rngState=NULL)` (rngState local is zeroed at `0x144df6600` / passed at
     `0x144df663c`). On success (`test al,al` at `0x144df6641`): return
     `primary`, `*outItem = secondary` (0 if unpaired), `*outBool = 1`
     (`0x144df664d`), `*outInt = weighted outInt` (change cost / combo cost).
   - If weighted was not tried or failed: candidate count at `[rsp+0x70]` is
     tested at `0x144df6657`; if zero the code frees the candidate array and
     goes to the fallback path (`0x144df6684..0x144df668e`). Otherwise it calls
     `UniformPicker(&candidates, ctx, rngState=NULL)` (`0x144df6669`) and
     returns primary with `*outItem=0`, `*outBool=0`, `*outInt=-1` (those
     outputs were only written by a successful WeightedPicker).
5. If no selector, or candidates were empty: fallback
   (`0x144df668e..0x144df67eb`). Read `rule = actor+0x2d0`; if non-null and
   `rule+0x1c8` count != 0, iterate `rule+0x1c0` soft refs stride `0x28`;
   include resolved enabled items passing `FamAlcoholGate` with waiver, each
   as `Candidate.weight = 1.0f` (`0x144df6775`); if non-empty call
   `UniformPicker(fallback_candidates, ctx, rngState=NULL)` (`0x144df67d1`).
   Return the chosen item or NULL, always with `*outItem=0`, `*outBool=0`,
   `*outInt=-1`.
6. If selector is null, fallback is still attempted (step 5).

Fallback entry presence test at `0x144df673b` compares the soft-ref path qword
(+8) against zero (via the resolve helper path), matching the model's
`SoftRef.present()` / resolve semantics.

### 4.5 WeightedPicker (`0x144df35a0`)

ABI summary: `rcx=selector`, `rdx=candidate array`, `r8=owned`, `r9d=cur`,
stack `max`, `ctx`, `flag`, additional args, `rngState` pointer. Outputs:
`outPrimary*`, `outSecondary*`, `outInt*`, boolean success in `al`. Output
initialization: `*outPrimary=0`, `*outSecondary=0`, `*outInt=-1`.

- Entry guards: `selector == NULL` returns false at `0x144df35e4..0x144df35f8`;
  otherwise `cmp dword [selector+0x158], 0` / `jle` at `0x144df3651` returns
  false when the combo-group count is `<= 0`.
- Combo group array = `[selector+0x150]`, count = `s32[selector+0x158]`,
  group stride `0x68`. Per group offsets confirmed from decoded instructions:
  `+0x00` random-pair byte, `+0x08` primary soft ref, `+0x30` partner soft ref
  (path qword at `+0x38`), `+0x58` group weight f32, `+0x5c` scaling mode
  byte, `+0x60` change cost s32.
- For each group:
  - `g = f32(FamWeightScale(group+0x5c, cur, max) * f32(group+0x58))`; skip
    unless `_finite(g)` and `g > 0` (`_finite` call at `0x144df36fc`,
    `comiss`/`jbe` at `0x144df370a`..).
  - If `group+0x00` (random pair) is nonzero: require candidate count >= 2;
    append record `{random_pair=true, primary=NULL, secondary=NULL,
    change_cost=-1, weight=g, scale=g}`.
  - Else resolve primary `group+0x08` (`0x144df379b`), require non-null and
    enabled (`+0x30`), resolve waiver (`0x144de6360` at `0x144df37bd`), pass
    `FamAlcoholGate(item, owned, cur, max, waiver)` (`0x144df37d2`). If
    `flag != 0` and `[group+0x38] == 0` → skip group (`0x144df37e5`).
  - Partner presence is `[group+0x38] != 0` (qword test before any resolve,
    `0x144df37f8`/`0x144df380b`). If present: resolve partner (call
    `0x144df2960` at `0x144df3803`), require non-null, enabled, not identical
    to primary, and pass gate with waiver
    (`0x144df3836`/`0x144df384c`). If absent: partner is NULL and
    `item_modifier(NULL)=1.0f` (`0x144df385f..0x144df3875`).
  - `sec_mod = ItemModifier(ctx, secondary)` (or `1.0f` if NULL),
    `prim_mod = ItemModifier(ctx, primary)` (`0x144df3866`/`0x144df387c`),
    `pair_mod = PairModifier(ctx, primary, secondary)` (`0x144df388e`).
  - `weight = f32(f32(pair_mod * sec_mod) * f32(g * prim_mod))`
    (`mulss` chain `0x144df389e`, `0x144df38ab`, `0x144df38be`).
  - Append record `{primary, secondary, change_cost=s32[group+0x60], weight,
    scale=g}`.
- Selection loop:
  - sum weights and scales sequentially in f32 over records (`addss` at
    `0x144df3990`/`0x144df3995`).
  - use weights iff `sumW > 0`; else scales iff `sumS > 0`; else fail.
  - total must be finite (`_finite` at `0x144df39d1`).
  - target (both pickers share this block):
    - `rngState != NULL`: `s = state*0x0bb38435 + 0x3619636b` (32-bit);
      `unit = f32(bits_to_f32((s>>9) | 0x3f800000) - 1.0f)`;
      `target = f32(double(unit) * double(total))` (`0x144df39e4..0x144df3a09`;
      note the double multiply then `cvtpd2ps` at `0x144df3a4e`).
    - `rngState == NULL`: `r = rand() & 0x7fff`; `target =
      f32(f32(f32(r) * [0x146952cb4]) * total)` (`0x144df3a0f..0x144df3a26`).
  - scan records in order: skip values not `> 0` (includes NaN/0/negative);
    `accum = f32(accum + value)`; remember last positive index; stop when
    `!(target > accum)` (i.e. `target <= accum` or unordered); if none hit,
    use last positive; no positive entry → fail.
  - Chosen random-pair record: try at most 32 attempts (`cmp ebx,0x20` at
    `0x144df3b09`): `pick1 = UniformPicker(candidates)`, `pick2 =
    UniformPicker(candidates)` on the same stream (`0x144df3ada`/`0x144df3aec`);
    accept iff `AbilityTagsDisjoint(pick1, pick2)` (`0x144df3afa`). If no
    pair after 32 attempts: when `flag == 0` → fail; else remove that record
    and restart the selection loop (record array deletion at
    `0x144df3b14..0x144df3b75`).
  - Accepted pair: `c1 = ChangeCostForItem(selector, pick2)` (`0x144df3bfb`),
    `c2 = ChangeCostForItem(selector, pick1)` (`0x144df3c08`); negative costs
    become 0 (`cmovs` at `0x144df3c14`/`0x144df3c1a`); `factor =
    max(s32[selector+0x14c], 0)` (`mov edi,[r15+0x14c]` at `0x144df3bf4`,
    `cmovs` at `0x144df3c24`); `raw = ((double(c1)+double(c2)) * double(factor))
    * 0.01` (`cvtdq2pd/addsd/mulsd` at `0x144df3c28..0x144df3c44`);
    `capped = min(raw, 2147483647.0)` (`minsd [0x14695a190]` at
    `0x144df3c4c`); `outInt = cvttsd2si(capped)` (truncate toward zero,
    `0x144df3c54`); return success primary=pick1, secondary=pick2.
  - Chosen normal record: return success with its primary, secondary,
    change_cost (`s32`).
  - The success outputs are committed at `0x144df3c61..0x144df3c75`:
    `*outPrimary=pick1`, `*outSecondary=pick2`, `*outInt=outInt`, `al=1`
    (`bl=1` at `0x144df3c65`).

### 4.6 UniformPicker (`0x144df3e30`)

`UniformPicker(candidates, ctx, rngState)`:
- Empty array → NULL.
- For each candidate in order: `raw_w = f32(candidate.weight)`;
  `rawSum = f32(rawSum + raw_w)`; `t = f32(ItemModifier(ctx,item) * raw_w)`;
  `modSum = f32(modSum + t)`.
- Choose modified weights iff `modSum > 0` (strict); else raw weights iff
  `rawSum > 0`; else return NULL.
- target from the shared RNG block above, with `total` = chosen sum.
- Scan chosen weights in order: skip `!(w > 0)` (zero/negative/NaN);
  `accum = f32(accum + w)`; `chosen = item`; break when `!(target > accum)`
  (`target <= accum` or unordered). Return last chosen (NULL if none).
- Zero/NaN adjusted weights therefore remain in the array but are skipped;
  the last positive weight wins if the rounded target overshoots the sum.

### 4.7 Eligibility: `RequirementsMet 0x144dce0f0`, `FamAlcoholGate 0x144dcda50`

`RequirementsMet(item, ownedList)`:
- `item == NULL` → false.
- `spec = s32(item+0x138)` required special-drink count; required drink soft
  refs array = `item+0x140`, count `s32(item+0x148)`, stride `0x28`.
- If `spec <= 0` and required count == 0 → true.
- If `spec > 0`: scan owned array (pointer at `[ownedList]`, count at
  `[ownedList+8]`); skip null entries; include an owned entry iff
  `byte[+0x30] != 0`, `byte[+0x48] != 0`, `byte[+0x49] == 0`; insert its
  `s32[+0x34]` drink id into a distinct set (`0x141265780` at
  `0x144dce1b1`); false if distinct count `< spec` (`0x144dce255`/`0x144dce25c`).
- Then for each required drink soft ref (empty → true at `0x144dce27b`):
  resolve (`0x1414ae5b0` at `0x144dce284`, lazy path `0x1414d5a90` when path
  qword present); require non-null; class chain must contain
  `BCS_DrinkDataAsset` (`StaticClass 0x144cecea0` called at `0x144dce2b7`;
  chain compare at `0x144dce2d4`); scan owned array for a non-null entry with
  `s32[+0x34] == s32[drink+0x34]` (`0x144dce2fb`/`0x144dce2fe`); any miss
  returns false. All satisfied → true.

`FamAlcoholGate(item, ownedList, cur=r8d, max=r9d, waiver stack byte)`:
- Calls `RequirementsMet(item, ownedList)` at `0x144dcda68`; false → false
  (`0x144dcda6d`/`0x144dcda6f`).
- `waiver != 0` (stack byte `[rsp+0x50]`) → true (`0x144dcda71`/`0x144dcda76`).
- `req = s32(item+0x150)` (`movsxd` at `0x144dcda78`); `req <= 0` → true
  (`0x144dcda7f`/`0x144dcda81`).
- `max <= 0` → false (`0x144dcda83`/`0x144dcda85`; `ebx` holds `max`).
- Else `rcx = (s64)cur * 100` (`imul rcx, rsi, 0x64` at `0x144dcda87`),
  `rdx = (s64)req * max` (`mov rdx,rax; imul rdx,rbx` at
  `0x144dcda8b`/`0x144dcda8e`), `cmp rcx,rdx` (`0x144dcda92`), true iff
  `rcx >= rdx` (`jl` fail at `0x144dcda95`). Both `rsi` and `rbx` were
  sign-extended from `r8d`/`r9d` at `0x144dcda5f`/`0x144dcda65`.

### 4.8 Modifiers and waivers

- `ItemModifier 0x144de6270(ctx,item)`: `item == NULL` → `1.0f`. Otherwise
  find entry in the context item table (`0x1414d3910` at `0x144de62bd`,
  entry stride `0x10` after `shl rdi,4` at `0x144de62cd`). Match if
  `entry.key == item.key` via `0x1414c51d0` at `0x144de62e9`, or
  `ModifierEntryResolveHelper(entry, item)` at `0x144de62f5` returns the
  same object. On first match: `w = f32(entry.weight)`; if `_finite(w)` (IAT
  `0x1468f2910` call at `0x144de6312`) and `w >= 0` return `w`, else
  `1.0f`. No match → `1.0f`.
- `PairModifierEntryLookup 0x144de5f80(ctx,item)`: same logic over the
  context pair table (`0x1414d3910` at `0x144de5fcd`, stride `0x10` at
  `0x144de5fe1`, key compare `0x1414c51d0` at `0x144de5ff9`, helper at
  `0x144de6005`, `_finite` at `0x144de6022`, `comiss` at `0x144de602f`);
  default `1.0f`.
- `PairModifier 0x144de6230(ctx,a,b)`:
  `mulss(PairModifierEntryLookup(ctx,a), PairModifierEntryLookup(ctx,b))`
  (`0x144de6248`, `0x144de6258`, `0x144de625d`).
- `ModifierEntryResolveHelper 0x144de6070`: lazy resolve via
  `0x141504aa0` (`0x144de607e`), present/equal check at `0x144de608f`,
  null check at `0x144de60ca`, UObject flag filter `0x8400000` at
  `0x144de6102`, class chain contains `BCS_FamSkillItemDataAsset`
  (`StaticClass 0x144cfc2d0` at `0x144de618f`), exits `0x144de61b7`/`0x144de61bf`.
- `HasWaiver 0x144de6360(ctx,item)`: `item == NULL` → false; find waiver
  entry (`0x1414d3910` at `0x144de63a2`, key compare `0x1414c51d0` at
  `0x144de63c9`, `test al` at `0x144de63ce`, helper at `0x144de63d5`);
  any match → true.

### 4.9 Selector context/index helpers

- `GetFamModifierContext 0x144e0ab30(progress)`:
  `rule = progress+0x2d0`. If `rule != NULL` and
  `(s32[rule+0x120] game_levels count > 1 and s32[progress+0x19c]
  current_level_index == count)` → `rule+0x40`; else if `rule != NULL` and
  `byte[progress+0x254] == 1` → `rule+0x40`; else tail-jmp
  `DefaultFamModifierContext 0x144de61c0` (returns static `0x14874f600`).
  Calls to `0x144480680` at `0x144e0ab39`/`0x144e0ab42` return false and the
  guarded blocks are dead.
- `SelectEffectiveLevelIndex 0x144e0add0(progress)`:
  `idx = s32[progress+0x19c]`. Only when rule non-null, `game_levels count>1`
  and `idx == count`: `roundOneBased = s32[progress+0x274] + 1`; if
  `s32[progress+0x1dc] == roundOneBased` and `byte[progress+0x1e0] != 0`
  → return `4`; else `selector = ResolveGameLevelDataAsset(progress, idx)`;
  if selector non-null, `entry = ClampedRoundEntry(selector,
  roundOneBased)`, `fam_table_level = s32[entry+4]`; if `> 0` return it.
  Otherwise return `idx`.
- `ResolveGameLevelDataAsset 0x144e0aec0(progress, index)`:
  rule null → NULL; `idx = (s32)index - 1`; require `idx >= 0` and
  `idx < s32[rule+0x120]`; entries at `rule+0x118` stride `0x28`
  (`entryIndex*5*8`); resolve soft ref (`0x1414ae5b0` at `0x144e0af0a`);
  require class chain contains `BCS_GameLevelDataAsset` (`StaticClass
  0x144d0c0f0` at `0x144e0af3d`, chain loop `0x144e0af4a`/`0x144e0af5a`);
  return object or NULL (`xor eax,eax` at `0x144e0af74`).
- `ClampedRoundEntry 0x144de6b00(selector, index)`:
  `count = s32[selector+0x38]`; `count == 0` → static `0x14793b880`
  (`{0,0,10,0}`). Else 32-bit signed arithmetic:
  `ecx = count-1`; `eax = index-1`; if `eax < ecx` then `r8d = index` else
  `r8d = count` (`cmovl` at `0x144de6b1d`); `ecx = r8d-1`; `idx = ecx > 0 ?
  ecx : 0`; return `selector+0x30 + idx*0x10` (round entry stride `0x10`,
  `shl rax,4` at `0x144de6b2e`).

### 4.10 `ChangeCostForItem 0x144df0840` and `AbilityTagsDisjoint 0x144ded3f0`

- `ChangeCostForItem(selector,item)`: null selector or null item → `-1`.
  Iterate `selector+0x138`/`+0x140` entries stride `0x38` (`imul rbp,rax,
  0x38` at `0x144df0895`). First try key compare `0x1414c51d0(entry+8,
  itemKey)` at `0x144df08aa`; on hit return `s32(entry+0x30)`. Else resolve
  entry soft ref (`0x1414ae5b0` at `0x144df08b6`), require
  `BCS_FamSkillItemDataAsset` (`StaticClass 0x144cfc2d0` at `0x144df08c5`,
  chain compare at `0x144df08e2`), and if resolved object == item return
  `s32(entry+0x30)`. Default `-1` (`0x144df0920`).
- `AbilityTagsDisjoint(a,b)`: either null or `a == b` → false; build ability
  tag sets (`0x144dcdc30` at `0x144ded438`/`0x144ded445`) and test disjoint
  via `0x141149f80` at `0x144ded5e7`; no overlap → true, else false
  (`xor al,al` at `0x144ded661`).

## 5. Helper model, vectors, and tests

`tools/gameplay/p15_agent30_fam_selector_model.py` transcribes the recovered
functions with IEEE-754 binary32 rounding through `struct.pack("<f")`
(including `OverflowError` → signed infinity, unlike the owner model's `f32`).
Every binary32 operation is rounded at the same points as the exe instruction
sequence (`addss`/`mulss`/`divss`/`minss`/`maxss`/`comiss` semantics).

Vector corpus: 221 cases (`H001`–`H221`), schema
`p15-agent30-fam-selector-vectors-v1`, 13 synthetic worlds
(`requirements`, `context`, `uniform_raw`, `weighted`, `weighted_mod`,
`select`, `ctx_select`, `req_empty`, `req_one`, `req_two`, `req_two_same`,
`req_invalid`, `req_three`). Function distribution:

| Function | Cases |
|---|---:|
| `fam_weight_scale` | 17 |
| `effective_weight` | 9 |
| `chance_probability` | 13 |
| `selector_chance` | 9 |
| `selector_rand_threshold` | 10 |
| `selector_uses_weighted` | 13 |
| `requirements_met` | 18 |
| `fam_alcohol_gate` | 16 |
| `item_modifier` | 8 |
| `pair_modifier` | 7 |
| `is_waived` | 5 |
| `disjoint_items` | 10 |
| `get_selector_context` | 6 |
| `get_game_selector` | 8 |
| `round_entry_clamped` | 7 |
| `effective_selector_index` | 8 |
| `change_cost_for_item` | 10 |
| `build_candidates` | 4 |
| `uniform_picker` | 8 |
| `weighted_picker` | 16 |
| `select_random_fam_skill_item` | 19 |

Vector expectations written from the recovered semantics were corrected during
development for `H143` (unresolved `game_levels[1]` soft ref returns None),
`H176` (waived item on `cur=0` with mode 2 below threshold keeps raw weight
1.5; non-waived item fails gate and is dropped; mode-1 item scales to 0),
`H193` (random-pair group with only one distinct candidate repeats 32 draws
and flag `0` fails), and `H219` (no progress → default context/empty owned;
fallback scans rule list and rejects items whose required drink is absent).

Owner parity: the 48 vectors over shared primitives (`fam_weight_scale`,
`effective_weight`, `selector_chance`, `selector_uses_weighted`) match
`bar_rule_model.py` except `H024` (weight `3e38`, mode 2 scale `2.0`):
binary32 multiplication overflows to `+inf`, which the exe's `_finite` check
sanitizes to `0.0f`; owner `bar_rule_model.f32` raises `OverflowError` from
`struct.pack`. `tests/gameplay/test_p15_agent30_fam_selector.py` pins this
limitation and the helper's `0.0` result.

Static tests (`python tests/gameplay/test_p15_agent30_fam_selector.py -v`):
13 tests OK — 221/221 vectors, vector metadata/NaN checks, owner parity and
H024 limitation, evidence schema/counts, evidence structure vs. embedded
specs, model-vs-evidence constants, 21 tamper mutations rejected, and
shipping-exe byte verification when the exe path exists
(`P15_AGENT30_EXE` override).

## 6. Verification commands and results

Run from `repo/`:

```
python tools/gameplay/p15_agent30_fam_selector_probe.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
```

Observed output (2026-12-30):

```
[ok] helper vectors (p15_agent30_fam_selector_model via test adapter): 221/221 passed
[ok] owner primitive parity (bar_rule_model; H024 overflow documented): 48/48 passed
[ok] evidence structure matches embedded specs (enum reflection + class metadata cross-checked)
[ok] evidence tamper rejection: 21/21 passed
[ok] exe sha256/size/image-base: 9c657b7870bdf0cb... 151393064 0x140000000
[ok] exe byte checks: 21 functions (7879 bytes), 377 instructions, 32 RIP targets, 5 constants, 13 strings, 4 static objects, 2 IAT imports
PASS
```

`--write-evidence --exe <path>` regenerates
`analysis/gameplay/p15_agent30_fam_selector_evidence.json` (needs capstone for
generation only; verification is pure stdlib). `--check` alone runs all
offline checks + tamper mutations without the exe. The evidence JSON is
106,902 bytes and contains no raw game data beyond short instruction bytes,
constant bytes, 3 code bytes of the stub, small static records, and strings
needed for verification.

## 7. Proposed owner integration patch (not applied; helper scope)

Owner files were not edited. Suggested changes for agent-20:

1. `tools/gameplay/bar_rule_model.py`
   - Fix `f32()` to model binary32 overflow:
     `try: return struct.unpack("<f", struct.pack("<f", float(x)))[0] except OverflowError: return math.copysign(math.inf, float(x))`.
     This makes `H024` return `0.0` through `effective_weight`.
   - Replace/extend the partial U09 section (lines 404–458) with the full
     recovered chain from `p15_agent30_fam_selector_model.py`:
     `chance_probability`, `selector_rand_threshold`, `build_candidates`,
     `requirements_met`, `fam_alcohol_gate`, `item_modifier`,
     `pair_modifier`, `is_waived`, `disjoint_items`, `change_cost_for_item`,
     `uniform_picker`, `weighted_picker`, `select_random_fam_skill_item`,
     `get_selector_context`, `effective_selector_index`,
     `get_game_selector`, `round_entry_clamped`, `resolve_fam_skill_item`.
     Keep existing function names/signatures (`fam_weight_scale`,
     `effective_weight`, `selector_chance`, `selector_uses_weighted`) so
     existing owner vectors/tests stay green; add the new functions without
     altering unrelated units.
2. `analysis/gameplay/bar_rules_recovered.json`
   - Promote `units[U09]` from `partial` to `resolved` with the recovered
     formula/pseudocode, model function list, and resolved list; update
     `unresolved` to the remaining model-unverified items (cooked-schema
     field name for selector+0x14c, helper body internals, no live
     breakpoint); refresh `summary` counts accordingly.
   - Optional: add signatures for `SelectRandomFamSkillItem 0x144df6270`,
     `WeightedPicker 0x144df35a0`, `UniformPicker 0x144df3e30`,
     `FamWeightScale 0x144ded240`, `FamAlcoholGate 0x144dcda50`,
     `RequirementsMet 0x144dce0f0`, `EnumRegistration 0x144d052d0` with the
     first-16 bytes from the evidence table if desired (U09 already has 5
     signatures in `bar_rules_signatures.py`).
3. `src/gameplay/bar_rules.cpp` / `bar_rules.h`
   - The clean-room `select_fam_rule()` reference path (lines ~2107–2420)
     uses `RuleHooks::fam_rule_weight` for rule IDs with a hard-coded
     hard-mode combo multiplier, which is not the recovered selector. Port
     the recovered chain above (`requirements_met`, `fam_alcohol_gate`,
     `weighted_picker`, `uniform_picker`, `build_candidates`,
     `select_random_fam_skill_item`, modifiers/waiver, selector helpers) and
     drive actual Fam skill item selection from the cooked
     `GameLevelDataAsset` / rule data; remove `fam_rule_weight` from
     `RuleHooks` and from `hooks.fam_rule_weight` call site (line ~2410).
   - Mark the U09 hook entry (line ~2114) as `RemovedProven` with the
     evidence reference, and update U09 hook text at lines ~1963–1970 and
     `FAM-SELECT` reference resolver at ~3449.
4. `tools/gameplay/audit_rule_hooks_p15.py`
   - Remove `fam_rule_weight` from active hook expectations (line ~75 and
     list ~264); add the U09 model functions to the covered list if the
     audit tracks promotion.
5. `docs/gameplay/bar_rules_recovered.md`
   - Replace the U09 section (around lines 530–590) with the recovered
     formulas, offsets, enum mapping, and remaining caveats from sections
     1–4 above; note `H024`/owner `f32` fix in the model notes.

## 8. Confidence, model abstractions, and unresolved items

Confirmed from shipping-exe instruction bytes (verified by `--exe`):
the 21 function ranges, all 377 anchored instructions, 32 RIP-relative
targets, 5 constants, the static default context bytes/fields, the static
round record, the bool-false stub, the enum registration record/strings,
both IAT imports (slot, hint/name, DLL), the enum values/reflection from
cooked metadata, and the formulas/offsets cited above.

Model abstractions (not invented mechanics, but host representations):
- UE object graphs/TSet/TSortedMap containers are represented by Python
  dataclasses; `0x1414c51d0` key compare is modelled as string equality,
  `0x1414d3910` table find as ordered entry scan, `0x141265780` distinct
  insert as a set, `0x144dcdc30` ability-tag build as `FamSkillItem.tags`.
- Soft references carry a pre-resolved object + path string; lazy async
  loading is modelled by the path-present test and unresolved → None, matching
  `0x1414ae5b0`/`0x1414d5a90` usage in these functions.
- Actor `+0xb8 -> +0x340 -> {+0x124,+0x12c}` is collapsed into
  `Actor.cur_fam_alcohol/max_fam_alcohol`.
- `rand()` is a deterministic caller-supplied stream; the xorshift-state path
  is exposed for picker vectors, while SelectRandom always passes
  `rngState=NULL` exactly like the exe.
- Vector fixture assets are synthetic; only formulas, offsets, class checks
  and constants come from the exe.

Unresolved / caveats:
- Internal bodies of the enum registration helpers `0x144cc25a0`,
  `0x1414cbdd0`, `0x1414ede00` were not decoded line-by-line (arguments,
  record/slot addresses, and call results are anchored).
- `0x141265780` (distinct drink-id insert) and `0x144dcdc30` (tag-set build)
  are inferred from call sites; their container internals were not decoded
  line-by-line.
- Cooked-schema property name/registration for `selector+0x14c`
  (`combo_cost_percent`) was not independently checked; the load, clamp,
  double cost formula and constants are anchored.
- Roles of the static default-context qwords at `+0x100/+0x108/+0x110` are not
  decoded.
- No live process breakpoint or UE runtime trace was taken on this host;
  all evidence is static exe decoding + deterministic model replay. The
  `FindPlayerProgress` progression chain (`GetWorld -> GameInstance ->
  subsystem`) is anchored at its call sites but the subsystem lookup body was
  not decoded line-by-line (the model takes `Progress` directly).
- Verified on the original exe only (`9c657b78...`, 151,393,064 bytes);
  the probe rejects any other exe hash/size.
