# p15 agent-25 helper slice — U19 residual exact recovery

Status: **helper slice complete** (owner files untouched; branch `agent-25/help-p15`).

Scope announced in `#p15`: residual reverse-engineering of bar-rule unit **U19**
("Trick use restrictions, CanUseTrick reason codes and coin cost") from
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:

- exact predicate of helper `0x144deed80` (CanUseTrick deny reason 8, `NoTargetGlass`);
- rank-threshold pipeline `0x144dcfc10` (`FillRankRequiredAlcohol`) →
  `0x144dce9d0` (`GetRankRequirementOffset`) → `0x144df1890` (rank need);
- callers/flow of `SetTrickUseRestriction` `0x144df76a0` (thunk `0x144d29b90`)
  and `ClearTrickUseRestriction` `0x144dee0f0` (thunk `0x144d1d610`), the
  TryUse lock block and `AddTrickUse` (lock clear).

Artifact under analysis:

| field | value |
| --- | --- |
| relative path | `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| size | 151,393,064 bytes |
| sha256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| image base | `0x140000000` |

Everything below is verified against the actual exe bytes by
`python tools/gameplay/p15_agent25_u19_probe.py --check --exe <exe>` (199
instructions, 8 LEA targets, 3 float constants, 6 wide strings, 4 UFunction
table entries, 9 property records). The helper model
`tools/gameplay/p15_agent25_u19_model.py` transcribes the decoded routines;
its self-contained contract vectors are in
`tools/gameplay/p15_agent25_u19_vectors.json` (116 cases).

Confidence labels used below: **[C]** confirmed at instruction level from the
shipping exe (bytes recorded in `analysis/gameplay/p15_agent25_u19_evidence.json`);
**[I]** inferred semantic role from data flow / property records / assets;
**[U]** unresolved blocker with next probe.

---

## 1. CanUseTrick `0x144ded680` — exact gate order (re-verified)

Arguments: `rcx = MS` (main game session/ability object), `rdx = skill item`
(`BCS_SkillItemDataAsset`-derived), `r8 = out bool*`, `r9 = out deny-reason byte*`.
Returns `al = 1` allowed / `0` denied; deny reason enum:
0 `None`, 1 `InvalidItem`, 2 `NotSelectable`, 3 `RequiredAlcohol`,
4 `FamRestriction`, 5 `TrickTypeLocked`, 6 `CoinShortage`, 7 `Sealed`,
8 `NoTargetGlass` (enum names from the recovered bar-rule data; the exe bytes
write the numeric reason bytes `3..8`/`0` directly, verified in evidence).

Exact branch order **[C]**:

1. `skill == 0` → `(false, 1)`.
2. `byte[skill+0xa1] == 0` → `(false, 2)`.
3. `dword[skill+0x130] != 0` → `(false, 7)`; `byte[skill+0x131]` (face-down)
   is **not** checked here.
4. `byte[skill+0xa2] != 0`: `world = 0x142f07690(MS)` (GetWorld), then
   `packed = 0x144deed80(world)`; deny reason **8** iff
   `(int32)low32(packed) > 0 && (int32)high32(packed) == 0`.
5. Rank gate, only if `MS+0xb0 != 0` and `status = [MS+0xb0]`, `[status+0x340] != 0`:
   ```
   fill4  = 0x144dcfc10(skill, &out4, [status+0x12c])   // out4 is 4 x int32
   T      = fill4[0]
   offset = 0x144dce9d0(MS, skill)
   need   = 0x144df1890(T, [MS+0x47c], [MS+0x488], offset)
   if [status+0x124] < need  -> (false, 3)
   ```
6. `byte[MS+0x478] != 0 && [MS+0xb0] != 0 && [status+0x340] != 0 && [MS+0xb8] != 0
   && [[MS+0xb8]+0x340] != 0 && [status+0x124] < [[MS+0xb8]+0x340]+0x124`
   → `(false, 4)`.
7. `byte[MS+0x480] != 0 && dword[MS+0x48c] != -1 && [skill+0x34] != [MS+0x48c]`
   → `(false, 5)`.
8. `dword[MS+0x484] > 0 && progress = 0x144df17e0(MS) != 0 &&
   (int32)([progress+0x238] - [MS+0x568]) < 0x144df1b70(MS)`
   → `(false, 6)`.
9. else `(true, 0)`.

The restriction fields read in steps 5–8 are exactly the `MS+0x478..+0x48b`
copy of the 20-byte `BCS_TrickUseRestriction` set by `SetTrickUseRestriction`
(section 5): `+0x478` byte `bRequirePlayerAlcoholAtLeastBartender`, `+0x47c`
float `RequiredAlcoholMultiplier`, `+0x480` byte
`bLockToFirstUsedSkillItemID`, `+0x484` int `TrickUseCoinCost`, `+0x488`
int `RequiredAlcoholAddition`, weak owner object at `+0x490`, lock id at
`+0x48c`.

---

## 2. Reason 8 helper `0x144deed80(UWorld*)` — exact packed predicate

Signature / return **[C]**:

```
uint64 f(UWorld* world)   // eax = low32 = total matched count
                          // edx = high32 = count with bIsOpenedToPlayer == 0
```

Exact flow **[C]** (offsets/stack frames from disassembly):

```
0x144deed93  r15d = 0; r14d = 0; qword[rbp+0x6f] = 0
0x144deeda0  if (world == 0) return 0
0x144deedb3  class = 0x144d08730()       // BCS_Glass::StaticClass (LEA BCS_Glass + /Script/Bacchus)
             iterator state at [rbp-0x41]:
0x144deee0a  0x1425e8ad0(&state, &world_slot, &class_slot)   // flags dword [rbp-0x49] = 5 (bits 0 and 2)
0x144deee13  0x144dea7a0(&flags)         // first element into [rbp-0x19] / [rbp-0x25]
             if byte[rbp-0x25] != 0 -> return qword[rbp+0x6f] (0)

loop (0x144deee40) processes element rsi:
  if rsi == 0 -> next candidate
  flags = UObjectFlags[elem->index ([elem+0xc])] >> 32  (global table)
  if (flags & 0x10200000) != 0 -> next candidate
  // accepted:
  r15d += 1; dword[rbp+0x6f] = r15d                 // total
  if byte[rsi+0x2ed] == 0 {                         // BCS_Glass::bIsOpenedToPlayer == false
      r14d += 1; dword[rbp+0x73] = r14d             // unopened
  }

  // inlined next-element scan at 0x144deee9a..0x144def064 over two arrays
  // ([rbp-0x39] pointer array, [rbp-0x11] count); index r12d:
  candidate = array[i] (rsi)
  if candidate == 0 -> skip
  rbx = 0x1423fed90(candidate)  // calls ULevel::StaticClass 0x1429463d0 then 0x1414f4400
                               // (GetTypedOuter-style lookup of the candidate's outer level)
  if rbx == 0 -> skip
  if ((UObjectFlags[cand->index] >> 32) & 0x10200000) != 0 -> skip
  // level probe gates (details of helper field masks are [C] bytes, meaning [U]):
  r14b = level gate from [rbx+0x248]&0x20, [rbx+0x24a]&0x10, [rbx+0x249]&0x40/sign
         via 0x142fad9c0
  if !r14b -> skip; al = second gate from [rbx+0x2f0]/[rbx+0xc8]; if !al -> skip
  if 0x141ef2100(rbx) != r13 (iterator world [rbp-0x41]) -> skip
         // 0x141ef2100 is the getter: mov rax,[rcx+0xc8]; ret
  rax = [r13+0x30]
  if rbx == rax -> YIELD (0x144def0d1)
  else:
      rax = 0x14301d7e0()        // AWorldSettings::StaticClass (/Script/Engine, classes.json[28])
      // inlined IsChildOf check on candidate class [rsi+0x10]:
      if depth(candidate_class) > depth(WorldSettings) -> YIELD
      if candidate_class->superclass_levels[WorldSettings->depth] != WorldSettings -> YIELD
      // candidate class IS WorldSettings or a subclass -> SKIP
  YIELD (0x144def0d1):
      [rbp-0x19] = rsi; [rbp-0x29] = r12d
      if byte[rbp-0x25] == 0: reload r14d/r15d from [rbp+0x73]/[rbp+0x6f]; jmp 0x144deee40
  scan exhausted (0x144def064): [rbp-0x19] = 0; byte[rbp-0x25] = 1 -> return epilogue
0x144def0bf  return qword[rbp+0x6f]   // low32 = total (r15d), high32 = unopened (r14d)
```

Resulting predicate:

```
CanUseTrick reason 8 fires  <=>  byte[skill+0xa2] != 0
                             AND total_matched_BCS_Glass > 0
                             AND unopened_matched_BCS_Glass == 0
i.e. skill.a2 set AND at least one matched BCS_Glass actor exists AND every
matched BCS_Glass actor has bIsOpenedToPlayer (byte +0x2ed) == true.
```

Important: "no glass actors in the world" (`total == 0`) does **not** fire
reason 8 (`jle` at `0x144ded6f1`). Only "all matched glass actors opened"
does. Also skill flag `a2` is the gate; `a1` only controls reason 2.

Class filter **[C] pointer, [I] internals**: `BCS_Glass::StaticClass()` is passed
as the class argument to iterator init `0x1425e8ad0`; the inlined scan checks
`IsChildOf(AWorldSettings)` rather than re-checking `BCS_Glass`, so the class
filter is inside `0x1425e8ad0`/`0x144dea7a0` (not decoded line-by-line; [U]).
Semantic naming: `[elem+0x2ed]` is `BCS_Glass::bIsOpenedToPlayer` **[C]** from
the property record + setter thunk `0x144d0c580` (`mov byte [rcx+0x2ed],1`).
The `world+0x30` comparison and `AWorldSettings` exemption are **[C]** as
byte-level control flow, but their engine-level role inside the UObject
iterator is **[U]** (no engine headers in this slice).

---

## 3. Rank threshold pipeline `0x144dcfc10` → `0x144dce9d0` → `0x144df1890`

### 3.1 `FillRankRequiredAlcohol` `0x144dcfc10(skill, out4, alcohol_max)`

**[C]** exact semantics (arg `rcx = skill`, `rdx = out4`, `r8d = alcohol_max`
saved to `r10d`; float ops are SSE single precision rounding after each op;
`cvtss2si` rounds to nearest-even and returns `0x80000000` on overflow/NaN):

```
n = [skill+0x98]                      // rank_count
if n == 0:
    v = [skill+0x84]                  // required_alcohol
    if byte[skill+0x88] == 0:         // is_percent false
        return [v, v, v, v]           // no negative clamp
    if alcohol_max <= 0: return [0, 0, 0, 0]
    x = f32( f32( f32(alcohol_max) * 0.02f [0x146a81350] ) * f32(v) )
    e = cvtss2si(f32(-0.5f [0x146926430] - x)) >> 1 (sar)
    return [-e, -e, -e, -e]           // 32-bit neg
if n > 0:                             // byte[skill+0x88] is NOT read in this branch
    for slot k in 0..3:
        idx = min(n-1, k)             // slot0: min(n-1,0)=0; slots 1..3 as shown
        v = rank_arr [skill+0x90][idx]  // int32
        if byte[skill+0xa0] == 1:     // OffsetFromAlcoholMax
            if alcohol_max <= 0: v = 0
            else: v = s32(v + alcohol_max); if v < 0: v = 0   // lea eax,[rdx+r8]; test; cmovs 0
        if v < 0: v = 0
        if k > 0 and v < out[k-1]: v = out[k-1]   // running max, cmovl
        out[k] = v
```

Probe-verified detail: the `v + alcohol_max` add is a wrapping 32-bit `lea`
and the result is sign-clamped to 0 (so `2147483640 + 33` wraps negative and
becomes 0). Only `out[0]` is consumed by CanUseTrick as `T`, but all four
slots are filled.

### 3.2 `GetRankRequirementOffset` `0x144dce9d0(MS, skill)`

**[C]** exact gates:

```
if MS == 0 or skill == 0: return 0
if 0x144dd0190(skill) != 0: return 0
      // 0x144dd0190: if [skill+0x98] != 0 -> (byte[skill+0xa0] == 1)
      //               else                   -> byte[skill+0x88] (is_percent)
if 0x144dce5b0(skill) != 0: return 0
      // 0x144dce5b0(skill): inlined IsChildOf(BCS_FamSkillItemDataAsset) on skill UClass [skill+0x10];
      // returns 1 when skill's class is BCS_FamSkillItemDataAsset or derived
world = (MS->vtable[0x170])(MS)       // GetWorld-style getter
if world == 0: return 0
registry = [world+0x228]
if registry == 0: return 0
entry = map_lookup_0x142f072e0(&registry->map_at_0x100, BCS_SoulSubsystem::StaticClass 0x144cff6e0)
if entry == 0: return 0
return int32 [entry+0x2bc]            // copied through stack locals unchanged
```

So the offset is non-zero only for a non-percent, non-OffsetFromAlcoholMax
(rank_count>0) or non-percent `required_alcohol` path (rank_count==0), NOT a
`BCS_FamSkillItemDataAsset` subclass, with a live player world whose Soul
subsystem registry has an entry carrying `+0x2bc`. **[U]** writer/meaning of
`entry+0x2bc`.

### 3.3 Rank need `0x144df1890(T, weight, base, offset)`

Arguments: `ecx = T` (`fill4[0]`), `xmm1 = weight` (`MS+0x47c`,
`RequiredAlcoholMultiplier`), `r8d = base` (`MS+0x488`,
`RequiredAlcoholAddition`), `r9d = offset` (from `0x144dce9d0`). **[C]**:

```
twice  = f32(weight + weight)
x      = f32(twice * f32(T))                       // cvtdq2ps T
e      = cvtss2si(f32(-0.5f - x)) >> 1 (sar)
r      = s32(base - e)
if offset == 0: return r
v      = s32(r + offset)
return v < 0 ? 0 : v
```

In `CanUseTrick` the result is compared signed with `[status+0x124]`
(player current alcohol): deny reason 3 when `current < need`.

---

## 4. Coin cost `0x144df1b70` + `RoundScaledCost` `0x144decd20`

**[C]**:

```
0x144df1b70(MS):
  progress = 0x144df17e0(MS)                    // FindPlayerProgress
  if progress != 0:
      row = 0x144e0ab30(progress); b = [row+0x3c]   // float; no null check on row
  else: b = 1.0f [0x146926338]
  count = [MS+0x484]
  if count <= 0: return 0
  return 0x144decd20(count, [MS+0x39c], b)      // tail jmp; a = xmm1 = MS+0x39c

0x144decd20(count:double, a:float, b:float) -> int32:
  validate each of a,b with cvtss2sd + CRT __finite + comiss >= 0;
     invalid / negative / NaN -> 1.0f [0x146926338]
  x = roundpd((double(a) * (double)count) * (double)b, nearest-even)
  x = min(x, 2147483647.0 [0x14695a190]); x = max(x, 0.0)
  return cvttsd2si(x)
```

This matches the owner `bar_rule_model.coin_cost` / `scale_round` exactly
(cross-checked over 432 grid points plus 5 helper vectors). Note the owner
model's `F32_ONE = _bits_f32(0x3F800000)  # [0x146926338]` comment already
matches the exe constant (the `movss xmm2,[rip+...]` at `0x144df1b92` resolves
to `0x146926338`).

---

## 5. `BCS_TrickUseRestriction` struct and lifecycle

### 5.1 Struct layout (20 bytes, registration `0x144d2b290`, record `0x7921d68`)

| offset | type | field | default | evidence |
| --- | --- | --- | --- | --- |
| `+0x0` | bool/byte | `bRequirePlayerAlcoholAtLeastBartender` | false | setter thunk `0x144479ea0` `mov byte [rcx],1` |
| `+0x4` | float32 | `RequiredAlcoholMultiplier` | `1.0f` | constructors `0x144d29be9`/`0x144dee13c` write `0x3f800000` |
| `+0x8` | bool/byte | `bLockToFirstUsedSkillItemID` | false | setter thunk `0x144478e90` `mov byte [rcx+8],1` |
| `+0xc` | int32 | `TrickUseCoinCost` | 0 | property record |
| `+0x10` | int32 | `RequiredAlcoholAddition` | 0 | property record |

**Important**: the first 16 bytes are copied verbatim (`movups`) to
`MS+0x478..+0x487`, and the dword at struct `+0x10` is copied to `MS+0x488`;
so inside MS: `+0x478` fam-compare byte, `+0x47c` weight float, `+0x480`
single-skill byte, `+0x484` coin-cost count, `+0x488` addition/base, `+0x490`
weak owner object, `+0x48c` separately-held lock id.

### 5.2 UFunction table entries (`BCS_MainGameStateAbility`)

| UFunction | table entry | exec thunk | impl |
| --- | --- | --- | --- |
| `CanUseTrick` | `0x1479158b0` | `0x144d1ceb0` | `0x144ded680` |
| `ClearTrickUseRestriction` | `0x147915940` | `0x144d1d610` | `0x144dee0f0` |
| `GetTrickUseCoinCost` | `0x147915ab0` | `0x144d21c80` | `0x144df1b70` |
| `SetTrickUseRestriction` | `0x147915dd0` | `0x144d29b90` | `0x144df76a0` |

Each pair (wide name, thunk) is verified in the exe by `--exe`. The thunks
are UFunction exec wrappers: stack default struct, read params from the
`FFrame`, call the native impl. There are **no direct native `call` xrefs**
to these thunks because invocation is reflection/Blueprint-driven.

### 5.3 `SetTrickUseRestriction` `0x144df76a0` (thunk `0x144d29b90`)

**[C]**:

```
thunk 0x144d29b90:
  default struct at [rsp+0x20]: byte +0=0, dword +4=0x3f800000(1.0f), byte +8=0,
                                qword +0xc=0 (covers TrickUseCoinCost=0, Addition=0)
  FFrame+0x38 = 0; FFrame+0x40 = 0
  struct param = FFrame+0x38 if non-null else stack default [rsp+0x20]
  object param = [rsp+0x58]   (from FFrame)
  call 0x144df76a0(MS, object, struct20)
impl 0x144df76a0(MS, object, struct20):
  movups [MS+0x478], [struct20+0]        // 16 bytes: bytes +0/+8, float +4/+0xc
  mov    [MS+0x488], [struct20+0x10]     // dword
  if byte[0x1480c89c0] != 0 && object != 0:
      call 0x14141a2a0(object)           // [U] purpose (no MS state change)
  weak_assign(&MS+0x490, object)         // 0x141502df0 (called with MS+0x490, object or null)
  broadcast(MS+0x468)                    // 0x142302eb0
  return (void; always "succeeds")
```

Set never touches `MS+0x48c` (the lock id). Owner identity is the weak object
at `MS+0x490`.

### 5.4 `ClearTrickUseRestriction` `0x144dee0f0` (thunk `0x144d1d610`)

**[C]**:

```
if weak_valid(&MS+0x490) [0x141505fd0]:
    owner = weak_get(&MS+0x490) [0x141504aa0]
    if owner != caller_object: return false   // only the owner can clear
// clear path:
MS+0x478..+0x48b = default 20-byte struct {0, 1.0f, 0, 0, 0}
                        // bytes at +0x2c (MS+0x494..) zeroed via qword; actually
                        // MS+0x490 qword cleared to 0 right after
qword [MS+0x490] = 0
broadcast(MS+0x468)
return true
```

`MS+0x48c` lock id is left untouched by clear (same as set).

### 5.5 TryUse lock and `AddTrickUse` unlock

`TryUseTrick` impl `0x144df2bb0` **[C]**:

```
allowed, reason = CanUseTrick(MS, skill)
if !allowed: broadcast deny reason via 0x141415bd0; return false
if [MS+0x48c] == -1:
    [MS+0x48c] = [skill+0x34]              // skill id
    broadcast(MS+0x468)                    // 0x142302eb0
return true
```

So the `bLockToFirstUsedSkillItemID` gate (reason 5, active only when
`MS+0x480 != 0`) locks to the first successfully used skill id; later skill
uses must match `[skill+0x34]`.

`AddTrickUse` `0x144deab60(MS, delta)` **[C] body**:

```
old = [MS+0x48c]
[MS+0x37c] += delta                       // int32 use counter
[MS+0x48c] = -1                           // clear lock
if old != -1: broadcast(MS+0x468)
broadcast new [MS+0x37c] on MS+0x380 (0x142302eb0)
```

`[U]`: the UFunction/name and callers of `0x144deab60` were not located in
this slice (only one native call at `0x144d1b54e`, whose enclosing symbol
name was not resolved).

### 5.6 Blueprint CDO restriction wiring (cooked assets)

Verified against `analysis/gameplay/bar_rules_blueprints.json` and
`analysis/gameplay/skill_items.json` (cross-checked by the probe):

| GA Blueprint CDO | non-default `Restriction` | Fam item asset | localized text |
| --- | --- | --- | --- |
| `GA_FamSkillEffect_BrainFog` | `RequiredAlcoholAddition: 20` | `DA_FamSkillItem_0009` | mentions requirement +20 |
| `GA_FamSkillEffect_TrickTax` | `TrickUseCoinCost: 100` | `DA_FamSkillItem_0019` | mentions coin cost |
| `GA_FamSkillEffect_DevilEdict` | `bRequirePlayerAlcoholAtLeastBartender: true` | — (unreferenced) | — |
| `GA_FamSkillEffect_Restriction` | `bLockToFirstUsedSkillItemID: true` | — (unreferenced) | — |

All four GA assets have `functions: []` (no Kismet functions). The four
"effect" Blueprints are in `effect_class_catalog` entries 39/43 (DevilEdict /
Restriction) and the other two are referenced by the two Fam item assets above.
**[U]** which Blueprint/native graph actually invokes the
`SetTrickUseRestriction` UFunction with each CDO's Restriction struct; the
thunk has no native callers because UFunction dispatch is reflection-based,
and the GA assets contain no functions. Reachability of DevilEdict and
Restriction from any of the 19 `DA_FamSkillItem_*` items is also **[U]**
(none reference them in `skill_items.json`).

---

## 6. Suggested owner integration (helper does not edit owner files)

Owner files `tools/gameplay/bar_rule_model.py`, `analysis/gameplay/bar_rule_vectors.json`,
`src/gameplay/bar_rules.*` and owner tests are untouched. Suggested patch
points for p15 owner (agent-20):

1. **Reason 8**: replace any clean-room "no glass" heuristic with the exact
   predicate `a2 && total>0 && unopened==0` where `total`/`unopened` come from
   matched `BCS_Glass` actors with `byte[actor+0x2ed]` = `bIsOpenedToPlayer`
   (see `p15_agent25_u19_model.reason8_fires` / `opened_glass_packed`).
   Note: zero glass does not deny.
2. **Rank pipeline**: wire `fill_rank_required_alcohol` (3.1) →
   `rank_offset` (3.2) → `rank_need` (3.3) into the rank gate; `T = fill4[0]`.
3. **`rank_table` divergence**: owner `rank_table` (`bar_rule_model.py`) does
   not wrap/sign-clamp the `OffsetFromAlcoholMax` sum `v + mx` in 32-bit
   signed arithmetic. Example: `rank_list=[2147483640,5,5,5]`,
   `required=0`, `is_percent=False`, `mode="OffsetFromAlcoholMax"`, `max=33`
   → exe `[0, 38, 38, 38]`; owner returns `[2147483673]*4`. Fix: `v = s32(v + mx)`
   and clamp `< 0` to 0 (helper model has this).
4. **`rank_offset`**: owner model has no equivalent yet; add it with the two
   gates (`0x144dd0190`, `0x144dce5b0`) and the SoulSubsystem `entry+0x2bc`
   read (currently `0` unless a Soul entry supplies it).
5. **Restriction lifecycle**: model `Set`/`Clear` owner-gated clear,
   TryUse lock on first allowed use, and `AddTrickUse` lock clear if the
   runtime layer does not already do it.
6. **CDO wiring**: the restriction values are asset data, not code constants;
   load them from the cooked Blueprint CDOs for BrainFog/TrickTax (and
   DevilEdict/Restriction if those effects become reachable).

## 7. Unresolved items and next probes

| item | status | next probe |
| --- | --- | --- |
| Writer/meaning of `BCS_SoulSubsystem` registry entry `+0x2bc` (rank offset value) | [U] | find writes to `+0x2bc` in exe (search displacement `bc 02 00 00` with struct-field xrefs; inspect Soul subsystem update logic) |
| UFunction name/caller of `AddTrickUse` `0x144deab60` | [U] body confirmed | resolve native call at `0x144d1b54e` enclosing function + reflection table entry near 0x1479xxxx |
| Graph invoking `SetTrickUseRestriction` with GA CDO values | [U] | inspect Blueprint bytecode/graphs for GA_FamSkillEffect_* (asset exports) or search `SetTrickUseRestriction` name refs in cooked packages |
| Class/world matching inside iterator `0x1425e8ad0` / `0x144dea7a0` | [U] call contract + counting/filter body confirmed | decode `0x144dea7a0` and `0x1425e8ad0` fully if reason 8 actor set must be reproduced bit-exact for exotic outer chain |
| Reachability of `GA_FamSkillEffect_DevilEdict` / `GA_FamSkillEffect_Restriction` | [U] | search all cooked assets (not just `skill_items.json`) for references to those class names |

## 8. Reproduce

```powershell
# from repo root
python tools/gameplay/p15_agent25_u19_probe.py --check --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
python tools/gameplay/p15_agent25_u19_probe.py --check
python tests/gameplay/test_p15_agent25_u19.py -v
python tools/gameplay/verify_bar_rules_recovered.py --check
```

Expected observed outputs (this branch):

- `[ok] helper vectors (p15_agent25_u19_model): 116/116 passed`
- `[ok] existing U19 vectors (bar_rule_model): 26/26 passed`
- `[ok] can_use_trick vs bar_rule_model.trick_gate_reason: 45/45 passed`
- `[ok] evidence structure + Blueprint CDO + fam item cross-checks`
- `[ok] exe sha256/size/image-base: 9c657b7870bdf0cb... 151393064 0x140000000`
- `[ok] exe byte checks: 199 instructions, 8 lea targets, 3 constants, 6 wide strings, 4 ufunction entries, 9 property records`
- `PASS`
- `Ran 28 tests ... OK`
- `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 ...`

## 9. Files in this helper slice

| file | purpose |
| --- | --- |
| `tools/gameplay/p15_agent25_u19_model.py` | exact-transcription helper model (rank pipeline, reason 8, coin cost, restriction lifecycle, full CanUseTrick) |
| `tools/gameplay/p15_agent25_u19_vectors.json` | 116 hand-derived contract vectors |
| `tools/gameplay/p15_agent25_u19_probe.py` | offline/`--exe` verifier + `--write-evidence` generator |
| `analysis/gameplay/p15_agent25_u19_evidence.json` | generated evidence: exe identity, 199 instruction byte records, constants, class strings, UFunction table, property records, CDO restrictions, fam mapping, semantics, unresolved list |
| `tests/gameplay/test_p15_agent25_u19.py` | 28 offline unit tests (vectors, cross-model grids, evidence, CLI) |
| `docs/gameplay/p15_agent25_u19.md` | this document |
| `reports/helpers/p15-agent-25.md` | helper report |
