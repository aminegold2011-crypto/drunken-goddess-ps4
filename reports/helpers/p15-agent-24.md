# p15 helper (agent-24)  -  U08 residual slice: draw-weight decay, draw selection, LastDrink / Doping scope

## Summary

Helper slice for task `p15` (owner: agent-20), unit **U08** only. Scope agreed in
`#p15`: recover from the original shipping executable

* the exact draw-weight decay formula behind `HandCountDrawDecay`,
* how draw weights are computed and selected from (base weight source, RNG,
  fallback, hand fill and hand-slot replacement, role of `RandomDrawRate`),
* the `BCS_DrinkerStatusComponent::LastDrink` scope (when entries are appended
  vs cleared) that determines the Doping glass-counter value.

Source binary: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(`sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
size `151393064`, image base `0x140000000`). All findings below are confirmed
from disassembly of that binary unless explicitly labelled hypothesis or
unresolved. Everything is derived from the original game. No original game
files were committed.

Artifacts delivered (new files only, helper-prefixed):

* `tools/gameplay/p15_agent24_draw_model.py`  -  pure-stdlib model (f32 rounding).
* `tools/gameplay/p15_agent24_u08_probe.py`  -  self-check probe; embeds the
  instruction/constant/table spec; `--check`, `--check --exe <exe>` (stdlib
  only), `--write-evidence --exe <exe>` (capstone 5.0.7).
* `analysis/gameplay/p15_agent24_u08_evidence.json`  -  decoded evidence (113
  instructions, 19 code edges, 5 constants, 2 UFunction tables / 25 entries,
  3 class wide strings).
* `analysis/gameplay/p15_agent24_u08_vectors.json`  -  55 deterministic vectors.
* `tests/gameplay/test_p15_agent24_u08.py`  -  42 unittest cases (all pass).
* `reports/helpers/p15-agent-24.md`  -  this report.

## Findings

All addresses are VAs in the shipping image (preferred base `0x140000000`).

### F1. Exact draw-weight decay formula  -  `0x144dcfe70..0x144dcff18` (confirmed, high)

Signature: `rcx = BCS_SkillItemDataAsset* skill`, `edx = int32 baseWeight`,
`r8 = TArray<SkillItem*>* hand` (8-byte element pointers, data at `[r8]`,
count at `[r8+8]`); returns `float` in `xmm0`.

```
0x144dcfe7c  test edx,edx                  ; baseWeight signed check
0x144dcfe81  cmovs edx,r9d                 ; r9d=0 -> base = max(base, 0)
0x144dcfe89  cvtdq2ps xmm6,xmm6            ; w = (float)max(baseWeight,0)
0x144dcfe8c  test rcx,rcx ; 0x144dcfe8f je 0x144dcff0c   ; skill == null -> return w
0x144dcfe91  movss xmm2,[rcx+0x80]         ; decay = skill->HandCountDrawDecay
0x144dcfe99  movss xmm1,[0x146926338]      ; 1.0f
0x144dcfea1  comiss xmm2,xmm1 ; 0x144dcfea4 jae 0x144dcff0c ; decay >= 1.0f -> return w
0x144dcfea9  comiss xmm6,xmm0(0) ; 0x144dcfeac jbe 0x144dcff0c ; w <= 0 -> return w
0x144dcfec0..0x144dcfedb  hand loop, 8-byte stride:
    rdx = hand[i]; if rdx == null skip
    eax = dword [skill+0x34]               ; SkillItemID
    if dword [rdx+0x34] == eax: r9d++      ; copies++
0x144dcfedd  test r9d,r9d ; 0x144dcfee0 je 0x144dcff0c ; copies == 0 -> return w
0x144dcfee2  minss xmm2,xmm1               ; decay = min(decay, 1.0f)
0x144dcfee6  movd xmm1,r9d ; 0x144dcfeeb cvtdq2ps xmm1,xmm1 ; (float)copies
0x144dcfeee  maxss xmm2,[0x1469262c8]      ; decay = max(decay, 0.01f)
0x144dcfef6  movaps xmm0,xmm2
0x144dcfef9  call 0x1467d65f5              ; powf(decay, copies) via IAT 0x1468f2980
0x144dcfefe  mulss xmm0,xmm6               ; result = powf(decay,copies) * w
```

Constants verified in file: `0x146926338 = 0000803f` (1.0f),
`0x1469262c8 = 0ad7233c` (0.01f), `0x146952cb4 = 00010038` (1/32767f).
`powf` IAT slot `0x1468f2980` (`a6b0620800000000`); thunk `0x1467d65f5`.

Exact formula:

```
w = (float)max(baseWeight, 0)
if skill == null or decay >= 1.0f or w <= 0.0f or copies == 0:
    return w
return w * powf(max(min(decay, 1.0f), 0.01f), (float)copies)
```

where `decay = skill->HandCountDrawDecay` (`+0x80`) and `copies` = number of
non-null hand elements whose `SkillItemID` (`+0x34`) equals the skill's
`SkillItemID`. Note the clamp order: `decay >= 1.0f` returns early with the
unmodified weight; the `min(...,1.0f)` is then redundant for the powf path but
present; lower clamp is `0.01f` (so `0.0`/negative decay becomes `0.01`).

### F2. `BCS_DrinkDataAsset::GetAdditionalSkillRandom`  -  native `0x144dc3400..0x144dc37aa` (exec thunk `0x144cf7650` -> call at `0x144cf76c8`)

Confirmed high:

* **Base weight** is the per-entry int `Weight` of `AdditionalSkills` (`data at this+0x90`, `count at this+0x98`, stride 16: `+0` skill pointer, `+8` int Weight). Disasm: `0x144dc35d4 mov rdi,[r14+0x90]`, `0x144dc35df movsxd r14,[r14+0x98]`, `0x144dc3634 mov edx,[rdi+8]`, `0x144dc363c cmovs edx,ebx` (max with 0), `0x144dc363f call 0x144dcfe70`.
* `rdx` context -> virtual `[vtable+0x170]` -> weak ptr `+0x228` -> `0x142f072e0(obj+0x100, resolved)` yields an object whose hand array (`+0x300` data / `+0x308` count) is copied as 8-byte pointers into a local hand array. If context is null the hand is empty.
* Each non-null skill becomes a candidate; null skill entries are skipped; weights are summed in float (`0x144dc3667 addss xmm7,xmm6`); candidate count in `esi` (`0x144dc368f test esi,esi; jle return null`).
* If `total > 0` (`0x144dc3697 comiss xmm7,xmm8 ; ja 0x144dc36de`): weighted path.

```
roll = (float)(rand() & 0x7fff) * (1/32767f) * totalWeight   ; 0x144dc36de..0x144dc3703
cumulative = 0
for each candidate in order:
    if weight > 0:                     ; comiss xmm0,xmm8 ; jbe skip
        cumulative += weight           ; 0x144dc3721
        chosen = candidate
        if roll < cumulative: break    ; 0x144dc3728 comiss xmm2,xmm1 ; jb
return chosen                          ; last positive-weight candidate if none broke
```

* If `total <= 0` and candidates exist: **uniform fallback over all non-null
  candidates** (including zero/negative computed weights):

```
idx = min(trunc((float)(rand() & 0x7fff) * (float)n * (1/32767f)), n - 1)
```
  (`0x144dc369d lea ebx,[rsi-1]`; `0x144dc36a0` rand IAT `0x1468f2e28`;
  `0x144dc36a6 and eax,0x7fff`; `mulss` by `(float)n` then by
  `[0x146952cb4]`; `0x144dc36c5 cvttss2si`; `cmp eax,ebx; cmovl ebx,eax`;
  returns `candidates[ebx]->Skill`).
* No candidates (all null/empty) -> null.

**Important semantic correction:** `RandomDrawRate` (`+0x7c`) is **not** the
numeric weight base in this path (nor in the hand-generation path below). The
shipped drinks happen to carry `AdditionalSkills` weights `70/20/10`, which
coincide with the skill assets' `RandomDrawRate` values `70/20/10`; the two are
different fields. `RandomDrawRate` is only observed as a signed `> 0`
inclusion gate in the replacement path (F4).

### F3. `BCS_DrinkDataAsset::GetAdditionalSkills`  -  native `0x144dc37b0..0x144dc3932` (exec thunk `0x144cf76f0`)

Confirmed high: zeroes output TArray, iterates `AdditionalSkills` (stride 16),
appends each non-null skill pointer not already present by pointer, then
appends `AdditionalSpecialSkill` (`this+0xa0`) if non-null and not already
present. Helper model `get_additional_skills` reproduces the order/uniqueness.

### F4. Weighted hand fill  -  `0x144e0ffa0..0x144e10682` (caller `0x144df8240` at `0x144df8861`)

Confirmed high: clears hand state (`+0x300`, `+0x310`, `+0x320`, `+0x330`,
`+0x328=-1`).

* Candidate build from drink pool `[+0x2d0]` (`+0x100/+0x108`, stride `0x28`):
  element class must be `BCS_DrinkDataAsset` (`0x144cecea0`) and
  `byte [drink+0x48] != 0` (`0x144e100f6`); iterate `AdditionalSkills`: require
  `Weight > 0` (`0x144e10130 cmp dword [rdi+8],0`), non-null skill and
  `SkillItemID (+0x34) != 0` (`0x144e10146`); resolve the SkillItemID via the
  map/TSet at progress `+0x4c0` using `0x144e09fe0` (`0x144e101b4`,
  `0x144e10335`); candidate(s) appended with weight = `AdditionalSkills.Weight`.
* Pass count `n = clamp(dword [progress+0x278] + dword [progress+0x27c], 0, 5)`
  (`0x144e1022c`, `0x144e10238`; cap 5 at `0x144e10586`).
* Free-slot check each pass: `[+0x234] + bonus(0x144e0b870->+0x250) - handCount
  [+0x308] > 0` (`0x144e102a0..0x144e102bf`); stop when `<= 0`.
* Per pass, recompute decayed weights with `0x144dcfe70(candidate, weight,
  &handCopy)` (`0x144e10453`) using the **current** hand array (so copies
  added by earlier picks decay later picks in the same fill). If `total <= 0`
  stop without calling rand (`0x144e1049a comiss xmm7,xmm8 ; jbe 0x144e10654`).
* Weighted roll: `roll = ((float)(rand()&0x7fff) * (1/32767f)) * total`
  (`0x144e104a4` rand IAT, `0x144e104b0 and`, `0x144e104c5`, `0x144e104ca`),
  cumulative `addss` (`0x144e104ed`), `comiss roll, cumulative; jb` pick
  (`0x144e104f1`), else last positive-weight candidate.
* Create chosen item with `0x144e0cbd0(progress, chosen, 0)` (`0x144e1050c`);
  if non-null append to hand (with AddRef/GC bookkeeping). The loop counter is
  incremented unconditionally at `0x144e10583..0x144e10594` even when create
  returns null (0x144e10517 skips only the append).
* After loop (regardless of picks/stop): if byte `[+0x41a] == 0`, set `+0x41a=1`
  and broadcast delegate `+0xb0`; always broadcast delegate `+0x178`
  (`0x144e105b2..0x144e105e3`).

### F5. Hand-slot replacement  -  `0x144e082f0..0x144e089d2`

Confirmed high: called from `0x144d1d0e0` at `0x144d1d152` (exec thunk for
`ClearCurrentSkillItems` in the `BCS_PlayerProgressSubsystem` table at
`0x147919408`) and from `0x144dd20f0` at `0x144dd222c`.

* Phase 1 candidates: skills array `[+0x2f0/+0x2f8]`; keep only signed
  `dword [skill+0x7c] > 0` (`0x144e0837c cmp dword [rbx+0x7c],r12d` /
  `0x144e08380 jle 0x144e08432`), `byte [skill+0xa1] != 0` (`0x144e08386`),
  and `0x144dd00d0(skill)` true (`0x144e08396`). Dedup by `SkillItemID`
  (`+0x34`).
* Phase 2: if player branch is active (`virtual [+0x170] -> 0x144d49b10`,
  virtual `[vtable+0x2e8]` true and `[obj+0xe0] != [obj+0x10c]`) drinks come
  from `0x144df10e0(obj, &arr)`, else fallback array `[+0x2e0]/+0x2e8`; each
  drink requires `byte [drink+0x48] != 0` and `byte [drink+0x49] == 0`; take
  `AdditionalSpecialSkill` (`+0xa0`) (`0x144e085cc`); require
  `byte [special+0xa1] != 0` (`0x144e085dc`) and `0x144dd00d0(special)`
  (`0x144e085ec`); dedup by `SkillItemID`; append.
* If no candidates: skip replacement loop and broadcasts (`0x144e0875d test
  ecx,ecx ; je 0x144e08957`).
* Replacement loop over hand slots `[+0x300]/+0x308`: skip null; require
  `byte [slot+0xa1] != 0` (`0x144e087b4`) and `0x144dd00d0(slot)`
  (`0x144e087c4`); uniform pick from candidates:
  `idx = min(trunc((float)(rand()&0x7fff) * (float)n * (1/32767f)), n-1)`
  (`0x144e087de` rand IAT `0x1468f2e28`, `0x144e087e4 and eax,0x7fff`,
  `0x144e087e9..0x144e08806`, `xmm6 = 1/32767f` loaded at `0x144e08788` from
  `0x146952cb4`).
* `new = 0x144e0cbd0(progress, candidates[idx], 0)` (`0x144e08820`); if
  non-null: append old slot to replaced history `[+0x310]` (`0x144e08872`),
  trim history to last `0x40` entries when count exceeds 64
  (`0x144e0888e cmp eax,0x40`), write new slot at `hand[i]` (`0x144e088e2`).
* After loop: if `[+0x41a] == 0` set it to 1 and broadcast `+0xb0`; broadcast
  `+0x178` and `+0x188` (`0x144e08905..0x144e08952`).
* `0x144dd00d0..0x144dd0183` is the shared eligibility predicate: reads skill
  TSet/TMap state at `+0xa8..+0xf0`; returns true when entry byte == 1
  (`0x144dd016a cmp byte [rcx+r9],1`) or bool flag `+0x88` when count == 0.
  Decoded at byte/flag level only (medium confidence); modeled as an input
  flag `eligible`.

`RandomDrawRate` conclusion: in all recovered draw/replacement code the only
use of `[skill+0x7c]` is the signed `> 0` inclusion gate in phase 1 above.
No numeric multiplier consumer of `RandomDrawRate` was located (scan-based; a
whole-program dataflow audit was not done  -  see Unresolved).

### F6. `LastDrink` scope and Doping counter (confirmed, high)

Reflection table `BCS_DrinkerStatusComponent` at `0x1478c0ae0`, 19 entries,
class wide string immediately after the table at `0x1478c0c10`. Relevant
entries: `Drink` thunk `0x144cf70e0`, `GetLastDrink` thunk `0x144cf80b0`,
`Reset` thunk `0x144cf9f60`.

* **`GetLastDrink`** (thunk `0x144cf80b0` at `0x144cf80d5` calls native
  `0x144daa520`): resolves player via `[this+0xb0]` -> `0x144d49b10`; key =
  `dword [player+0x37c]` (`0x144daa551`); looks up the TMap at `this+0x138`
  (size `+0x140`, buckets `+0x178`, entry stride `0x20`, key at entry+0, next
  hash `+0x18`, value TArray header at entry+8: data `+8`, count `+0x10`,
  capacity `+0x14`); copies the found array to the output struct via
  `0x144af5a90` (`0x144daa631`); returns empty if player invalid, map empty,
  key missing or `[this+0x340] != this`.
* **`Drink`** (thunk `0x144cf70e0` at `0x144cf7251` calls native wrapper
  `0x144da9a40`; wrapper at `0x144da9b0a` calls body `0x144da9b50`): after
  processing effect floats (clamped to `[-99, 99]`), if player valid it does
  `entry = TMap::FindOrAdd(0x144da8d80)` on `this+0x138` with key
  `player+0x37c` (`0x144da9c73..0x144da9c87`); if incoming drinks count is
  non-zero: `0x14113f800` grows the entry's TArray by incoming count and
  returns old count (`0x144da9cb5`), then `0x144af5a90` copies the incoming
  8-byte pointers to `data + oldCount*8` (`0x144da9cca`). Existing elements
  are preserved: **`Drink` appends** the glasses of each call to the player's
  LastDrink array and never clears it. Incoming count 0 touches the map entry
  via FindOrAdd but appends nothing.
* **`Reset`** (thunk `0x144cf9f60`, `jmp 0x144daae90` at `0x144cf9f75`):
  sets `[this+0x188] = 1`, zeros `+0x124`, `+0x19c`, word `+0x120`, and
  clears the TMap at `+0x138` via `0x144aed530` (clear elements)
  (`0x144daaed9`) and `0x144ae9470` (free buckets) (`0x144daaeec`).

Consequence for Doping (`BP_SkillEffect_AddDrawCardByAlcoh_C` reads
`GetLastDrink().Drinks.Length` to spawn `BCS_DrawCardEffect_Random` with N
copies of the liver item): the count is the **cumulative number of glasses
appended to the player's LastDrink array since the last `Reset`**, across all
`Drink` calls, including the glasses of the current call. It is *not* "only the
latest Drink call", but it is also cleared whenever `Reset` runs. The helper's
`last_drink_append` / `last_drink_get` / `last_drink_reset` and the three
`ld_*` vectors encode this. `doping_liver_item_id(rank) = 101 + clamp(rank,0,3)`
and `doping_draw_count(n) = n if n >= 1 else 0` cross-check exactly against
`bar_rule_model` and all 11 existing U08 vectors (`W241..W251`).

### F7. Data / reflection cross-check (confirmed)

Reflection table `BCS_DrinkDataAsset` at `0x1478beb10`, 6 entries, class wide
string at `0x1478beb70` (immediately after the table):

| idx | name | thunk |
|---|---|---|
| 0 | `GetAdditionalSkillRandom` | `0x144cf7650` |
| 1 | `GetAdditionalSkills` | `0x144cf76f0` |
| 2 | `GetBlessingMultiplier` | `0x144cf78f0` |
| 3 | `HasAdditionalSkill` | `0x144cf8a40` |
| 4 | `PlayEffects` | `0x144cf9910` |
| 5 | `ResetToDefault` | `0x144cf9fe0` |

Class wide strings: `BCS_DrinkDataAsset` `0x1478beb70`,
`BCS_DrinkerStatusComponent` `0x1478c0c10`, `BCS_SkillItemDataAsset`
`0x14791fc50`.

Committed extracted data (`analysis/gameplay/extracted/data/`):

* `skill_items.json`: `DA_SkillItemV2_0001` id 1, `RandomDrawRate` 70, no
  `HandCountDrawDecay`; `0002` id 2, RDR 20, decay 0.7; `0003` id 3, RDR 10,
  decay 0.7.
* `drinks.json`: 12 drinks; all 12 carry `AdditionalSkills =
  [(DA_SkillItemV2_0001, 70), (DA_SkillItemV2_0002, 20),
  (DA_SkillItemV2_0003, 10)]`; 7 carry `AdditionalSpecialSkill`.

Example: with two copies of `0002` in hand, decayed weight of `0002` =
`20 * 0.7^2 = 9.8` (base weight from drink `AdditionalSkills`, not
`RandomDrawRate` 20  -  coincidentally equal here); `0003` has no copies in that
hand so its weight is 10; `0001` has no `HandCountDrawDecay` property in the
extracted data, so with the model's no-decay default (1.0) its weight stays 70.
The class CDO default for `HandCountDrawDecay` was not separately traced (see
Unresolved); the shipped `DA_SkillItemV2_0001` behaviour (weight 70 unchanged)
is consistent with a default `>= 1.0` or with decays only applying when the
field is set.

## Changes

New files on branch `agent-24/help-p15` (based on `origin/agent-20/p15`
`8deae2f`), no owner/shared files modified:

| file | purpose |
|---|---|
| `tools/gameplay/p15_agent24_draw_model.py` | pure-stdlib f32 model of decay, selection, hand fill, replacement, LastDrink, Doping helpers |
| `tools/gameplay/p15_agent24_u08_probe.py` | `--check`, `--check --exe`, `--write-evidence --exe`; embedded exe spec |
| `analysis/gameplay/p15_agent24_u08_evidence.json` | exe-derived evidence (file sha256 `63a56976f425efaaec4f1a61da675f547eafe51b0e88e4b2cd42472a6f49fba8`) |
| `analysis/gameplay/p15_agent24_u08_vectors.json` | 55 deterministic vectors (18 draw_weight, 12 select, 9 hand_fill, 5 replace, 3 last_drink, 6 gate, 1 doping_count, 1 doping_liver_id) |
| `tests/gameplay/test_p15_agent24_u08.py` | 42 unittest cases |
| `reports/helpers/p15-agent-24.md` | this report |

### Owner / integrator patch suggestions (not applied by helper)

1. **`src/gameplay/bar_rules.cpp` U08 register (lines 1953-1962)**  -  replace stale
   text ("Reference weight = RandomDrawRate * 0.7^copies ... not traced") with:
   base weight = per-drink `AdditionalSkills` int `Weight` (clamped `>=0`);
   decayed weight = `w * powf(clamp(HandCountDrawDecay, 0.01, 1.0), copies)`
   only when `decay < 1.0f && w > 0 && copies > 0`; `copies` = non-null hand
   items with matching `SkillItemID`; `RandomDrawRate` is a signed `>0`
   inclusion gate in replacement (`0x144e082f0`), not a numeric weight.
2. **`skill_draw_weight` / `draw_random_skill` (lines 3259-3304)**  -  if owner
   aligns the host model, pass the drink-entry `Weight` as base weight, clamp
   decay to `[0.01, 1.0]`, and apply `pow(decay, copies)` with float32
   semantics; keep `RandomDrawRate` out of the numeric weight. Note the
   original's direct drink draw (`GetAdditionalSkillRandom`) uses the drink's
   own `AdditionalSkills` list (3 entries in shipped data) with a uniform
   fallback when total weight `<= 0`, while `draw_random_skill` currently
   weights all Active catalog skills by `RandomDrawRate`; shipped values
   coincide (70/20/10), so this is a semantic/data-source divergence to
   reconcile, not a numeric change for the current data.
3. **RNG policy**  -  original uses `(rand() & 0x7fff) * (1/32767f)` weighted
   roll (`0x144cd... / 0x144e104a4 / 0x144e087de`) with strict `roll <
   cumulative` and last-positive fallback; host `weighted_pick` (lines 51-77)
   uses a `1/1,000,000` host-policy scale (already documented as host policy).
   No change required for host policy, but if exactness is desired use the
   `0x7fff * 1/32767f` scale.
4. **`RuleHooks::draw_weight` (line 2112-2113)**  -  status note can cite this
   helper evidence; hook remains available.
5. **Docs**  -  update `analysis/gameplay/bar_rules_recovered.json` U08
   `unresolved` entries (lines 888-889/2138-2139) and `next_probe` (lines
   892/2142): decay formula and `GetLastDrink` accumulation are now confirmed;
   remaining unresolved items are the ones listed below. `bar_rules.cpp`
   `doping_draw_count` comment can state the value is `GetLastDrink().Drinks.Length`,
   i.e. cumulative glasses appended since last `Reset`.

## Verification

Environment: Windows, Python `3.12.10` (x64), `capstone 5.0.7` (generation
only), `pefile 2024.8.26` (not required by the probe). Commands run from
`C:\dgps4-a24\repo`:

```
> python tools\gameplay\p15_agent24_u08_probe.py --check
[ok] helper U08 vectors (p15_agent24_draw_model): 55/55 passed
[ok] owner/model cross-check + extracted data + U08 owner vectors: 41/41 passed
[ok] evidence structure + embedded spec + findings/unresolved
PASS

> python tools\gameplay\p15_agent24_u08_probe.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
[ok] helper U08 vectors (p15_agent24_draw_model): 55/55 passed
[ok] owner/model cross-check + extracted data + U08 owner vectors: 41/41 passed
[ok] evidence structure + embedded spec + findings/unresolved
[ok] exe sha256/size/image-base: 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 151393064 0x140000000
[ok] exe byte checks: 113 instructions, 19 edges, 5 constants, 25 table entries, 3 strings
PASS

> python tests\gameplay\test_p15_agent24_u08.py -v
Ran 42 tests ... OK

> python -m unittest tests.gameplay.test_p15_agent24_u08 -v
Ran 42 tests ... OK

> python tools\gameplay\p15_agent24_u08_probe.py --write-evidence --exe <shipping exe>
wrote analysis/gameplay/p15_agent24_u08_evidence.json (113 instructions, 19 edges, 5 constants, 25 table entries, 3 strings)
```

Determinism: rerunning `--write-evidence` reproduces the identical evidence
file (`sha256 63a56976f425efaaec4f1a61da675f547eafe51b0e88e4b2cd42472a6f49fba8`;
vectors file `sha256 c5b1a5a3b7eb5f2d49ccea13367e804e90adc91f7c028b0fd6d5846829c32e05`).
The probe's `--exe` byte check re-read every listed instruction/edge/constant/
table entry/wide string from the binary and all matched.

Vector/check summary:

* 55/55 helper vectors pass (`draw_weight` 18, `select_additional_skill_random`
  12, `weighted_hand_draw` 9, `replace_hand_slots` 5, `last_drink` 3,
  `random_draw_rate_gate` 6, `doping_count` 1, `doping_liver_item_id` 1).
* 41/41 cross-model/data checks pass: helper `doping_*` vs
  `bar_rule_model.doping_*` over ranks `-3..8`, all 11 existing U08 vectors
  `W241..W251`, extracted `skill_items.json` / `drinks.json` consistency, and
  data-driven selection endpoint checks.
* 113 instructions across 9 groups (`decay` 15, `getaddrandom` 21,
  `getaddskills` 9, `handgen` 23, `replace` 23, `getlast` 8, `drink` 6,
  `reset` 4, `helper` 4); 19 call/jmp edges; 5 constants; 25 reflection table
  entries; 3 class wide strings.

## Handoff / Next steps

* Integrator: merge `agent-24/help-p15` (new files only) or cherry-pick the
  report/evidence as needed; no owner files were touched so there should be no
  conflict with `agent-20/p15@8deae2f`.
* Owner agent-20: apply/consider the patch suggestions above  -  the key
  functional correction is that draw-weight base is the drink
  `AdditionalSkills.Weight` (not `RandomDrawRate`), decay is
  `powf(clamp(HandCountDrawDecay,0.01,1.0), copies)` gated on `decay < 1.0`,
  `w > 0`, `copies > 0`, and `RandomDrawRate` is only a `> 0` inclusion gate
  in hand replacement. Shipped data makes old and new numeric results coincide,
  but the source fields differ.
* Mark U08 decay formula and LastDrink scope resolved in
  `bar_rules_recovered.json` (or owner's replacement docs); the remaining U08
  unknowns are listed in `analysis/gameplay/p15_agent24_u08_evidence.json`
  `unresolved`:
  * context parameter class of `GetAdditionalSkillRandom` (rdx)  -  only used
    to resolve the hand array; modeled by hand item IDs;
  * `RandomDrawRate` scan caveat  -  only signed `> 0` gate observed in
    `0x144e082f0`, no numeric consumer found via scan; a full dataflow audit
    was not performed;
  * UCRT `powf` bit-exact rounding (model rounds double pow to f32; vectors
    use 1e-4 tolerance);
  * no Blueprint call site for `BCS_DrinkerStatusComponent::Reset` in decoded
    p04 blueprints (4 `GetLastDrink`, 4 `Drink`, 1 `WouldBustOnDrink` refs);
    reset cadence is inferred from native `Reset` semantics;
  * `0x144e0ffa0` `+0x4c0` map lookup / `0x144e09fe0` item resolution and
    `0x144e0b870` bonus-limit object summarized structurally only (does not
    affect weight/pick math);
  * `0x144dd00d0` predicate semantics decoded only at byte/flag level (modeled
    as an `eligible` flag);
  * `DA_SkillItemV2_0001` has no explicit `HandCountDrawDecay` property in
    extracted data; default CDO value for the decay field was not separately
    traced (modeled as 1.0/no decay, matching `RandomDrawRate` 70 unchanged).
* Next probes if needed: disassemble CDO of `BCS_SkillItemDataAsset` for the
  default `HandCountDrawDecay` value; inspect `BCS_PlayerProgressSubsystem`
  callers of `0x144d1d0e0` (ClearCurrentSkillItems) to see when replacement
  runs relative to draw; scan BP graph for `DrinkerStatusComponent::Reset`
  call sites outside p04 blueprints.
