# p06 helper (agent-13): AcquireSoul, eligibility, search draw RNG and BuildSearchAssignments

Scope: recovered original logic for `BCS_SoulSubsystem` in the shipping Windows
UE 5.8 executable (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064
bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`),
plus the original `T_SRS_G_NoGradient` texture cross-check.

Evidence artifacts (all derived, no game binary/image committed):

* `tools/rev/p06_agent13_emu.py` — Unicorn emulation of original bodies
  0x144e293e0 (AcquireSoul), 0x144e2d9e0 (GetEffectiveRequiredCoin),
  0x144e2f600 (eligibility), 0x144e2c080 (DrawSearchAssignments),
  0x144e2f820 (grouped uniform pick), 0x144e2a3f0 (BuildSearchAssignments
  wrapper), 0x144e31de0 (recent list append), 0x144e36370 (spawn gate).
* `analysis/rev/p06_agent13_emu_vectors.json` — static facts + 17 AcquireSoul,
  14 eligibility, 7 draw and 2 Build wrapper vectors executed on original bytes.
* `tools/rev/p06_agent13_nogradient_check.py` +
  `analysis/rev/p06_agent13_nogradient.json` — independent resolution of the
  “missing `T_SRS_G_NoGradient`” gap item.
* `tests/rev/test_p06_agent13_soul_award_draw.py` — 16 offline tests validating
  the JSON and cross-checking every Draw/Build vector with an independent
  Python model.

> This document supersedes the earlier statement in
> `docs/gameplay/search_runtime.md` that the native `BuildSearchAssignments`
> RNG was not decompiled (and the SplitMix64 prototype note). The original
> wrapper calls CRT `rand()` once and feeds the value into the LCG below.

## 1. AcquireSoul — `0x144e293e0` (confirmed, emulated on original bytes)

Signature seen from calls: `void AcquireSoul(this, soul_id)`; return value is
not a boolean (rejected paths leave arbitrary `rax`, e.g. `0x0` or
`0x20003c00`).

Order of operations (all checks executed before any state mutation):

1. `FindSoulByID(this, soul_id)` via direct call at `0x144e2940b` to
   `0x144e2d440` (stubbed). Null -> return without changes.
2. `soul[+0x30]` enabled byte == 0 -> return without changes.
3. Category `soul[+0x3c]`: if `!= 1` (non-unique), look up `soul_id` in the
   acquired-count map at `this+0x78`. Count value loaded as int32; negative
   values clamp to 0 (`cmovs`); if `> 0` -> return. Category `1` (unique)
   skips this check entirely, so a unique soul can be acquired repeatedly and
   its count still increments.
4. `progress = GetProgress(this)` (0x144e2dc40). Base required coin =
   `soul[+0xf0]` (int32, negative clamped to 0).
5. Effective multiplier = `progress_specialdrink_struct[+0x40]` from
   `GetEffectiveRateStruct(progress)` (0x144e0ab30, stubbed). If that float is
   non-finite (`_finite` check) or `< 0`, fallback to `1.0f` at `0x146926338`.
6. `required = clamp(floor(double(base) * double(multiplier)), 0, 2147483647)`
   using `roundpd ..., 1` at ~`0x144e29480` and the double constant
   `2147483647.0` at `0x14695a190`. Confirmed examples: 33 * 1.5 = 49.5 -> 49;
   INT_MAX * 2.0 -> INT_MAX; base -100 -> 0.
7. Read current coins at `progress+0x238`. If `coins < required` -> return.
   Equality (`coins == required`) succeeds and leaves 0.
8. Success path:
   * Snapshot take (2 calls to 0x144e2a860) + snapshot diff (1 call to
     0x144e2b520) — stubbed; diff format string `%d:%d->%d` at `0x14793d288`.
   * If `required > 0`: `SetCoin(progress, coins - required)` via 0x144e12810
     (stub reproduces clamp/write). Zero required skips `SetCoin` entirely.
   * Acquired-count map increment for `soul_id` (`FindOrAdd` 0x1412decd0 then
     increment): observed +1, and for pre-existing `-3` -> `-2`. Unique
     category still increments.
   * Recent list append helper `0x144e31de0`: appends `soul_id`, keeps at most
     5 entries (when list is `[1,2,3,4,5]` appending id yields `[2,3,4,5,id]`).
   * Spawn list `this+0x108`: appends `soul_id` only when gate
     `0x144e36370(soul+0x1d8)` returns `false`. The gate returns `true` when
     `|f32 - 1.0| <= eps`, dwords at `+4/+8/+0xc` are 0, dword at `+0x10 <= 0`
     and dword at `+0x30 == 0`; a nonzero `+4` forces `false` -> append.
   * Broadcast `SOUL_GET` (`0x14793d270`) through 0x142302eb0 with a payload
     pointer to the soul object; state update `0x144e32490`; progress hook
     `0x144e06500`. Key-item grant loop present (calls 0x144e2e240 when lists
     at soul+0x190/+0x198 non-empty; not exercised, stubbed).

Soul / progress offsets used: soul `+0x30` enabled, `+0x3c` category,
`+0xf0` required coin, `+0x1d8` recent gate block; progress `+0x238` coins.

## 2. Eligibility predicate — `0x144e2f600(this, obj, level, phase)` (confirmed)

Returns `1` iff all gates pass (14 vectors):

* `obj[+0x30]` enabled != 0.
* Category handling: for `obj[+0x3c] != 1` (non-unique), acquired map lookup
  at `this+0x78`: a value `> 0` rejects. Unique (`==1`) ignores ownership.
* `level >= obj[+0x108]` (min level).
* If `obj[+0x110]/[+0x118]` (stage list ptr/count) non-empty, `level` must be
  a member.
* `phase >= obj[+0x120]` (min phase).
* `RequiredSoulIDs` at `obj+0x128/+0x130`: every id must have acquired map
  count `>= 1` in `this+0x78`.
* `required_flag` at `obj+0x138`: must satisfy `FinalFlagSatisfied`
  (0x144e0bdb0, stubbed bool).
* If `HasFinalLevelFlag(progress)` (0x144e0c540, stubbed) is true, then
  `obj+0x198` must be 0 (nonzero rejects).
* Explicit gap: field `obj+0x124` (challenge gate) branch exists in the body
  and calls 0x144dcdac0 / 0x14115d520, which were stubbed and are not
  vector-covered. All other branches above are vector-covered.

## 3. DrawSearchAssignments — `0x144e2c080(this, out, param3, seed_pair)` (confirmed)

Entry: reads `progress = GetProgress(this)`, `level = [progress+0x19c]`,
`phase = [progress+0x274]`; checks DemoBuild (`[this+0x3c0]`/`[this+0x3c1]`
against 0x144480680; mismatch calls 0x144e29da0); `GetLevelData(progress,
level)` (0x144e0aec0) returns the per-level struct (`+0x58` limit,
`+0x5c` weight cap, `+0x60/+0x68` level byte list ptr/count).

RNG (confirmed from disassembly and emulation): only `[seed_pair+4]` evolves;
`[seed_pair]` is never written by Draw.

```
new   = (old * 0x0bb38435 + 0x3619636b) mod 2^32
frac  = float((new >> 9) | 0x3f800000) - 1.0f     # in [0,1)
index = trunc(frac * n)
```

LCG sites recorded in JSON: draw 0x144e2c47a/481, 0x144e2c6a9/6b9,
0x144e2c9a8/9af, 0x144e2ca38/a49; pick 0x144e2fee6/ff03, 0x144e2ff4b/ff59.

Pass 1 (AppearOn objects; runs for any `param3`):

* Candidate gate uses eligibility / mode. Mode byte `obj+0x100`: with
  `param3 == 0`, modes 1 and 2 are accepted, modes 0 and 3 rejected; with
  `param3 != 0`, modes 0 and 2 accepted, modes 1 and 3 rejected.
* Build distinct nonzero bytes from `AppearOn` list (`ptr obj+0x148`,
  `count obj+0x150`) preserving first-occurrence order (e.g. `[9,4,9,0]` ->
  `[9,4]`; `[0,0]` -> empty -> skip).
* If one distinct byte remains, pick index 0 without consuming RNG; if >=2
  consume one LCG index over the count; append record.
* Pass 1 runs even when `param3 == 0`, and then Draw returns (no pass 2).

Pass 2 (only when `param3 != 0`):

* Level bytes = level-data list filtered to nonzero and not already assigned
  by pass 1 and deduplicated preserving first occurrence.
* Forward Fisher-Yates on that list: `for i in 0..n-2: j = i + rng(n-i);
  swap(i,j)`.
* `limit = clamp(min(limit_field, n), lower 0)`, `cap =
  clamp(weight_cap_field, 0, 100)`.
* Candidate lists over spot-map `this+0x320` (stubbed iteration order equals
  input vector order):
  * A: category 0, appear-on flag `obj+0x140 == 0` and no AppearOn list,
    `weight (int32 at obj+0xf4) > 0`, mode 0 or 2, passes eligibility.
  * B: category 1, same weight/mode/appear criteria, passes eligibility.
* For each `i < limit` while A or B nonempty:
  * `roll = rng(100)`.
  * If `roll < cap`: choose from A if A nonempty, else B.
  * Else: choose from B if B nonempty, else A.
  * A pick calls grouped uniform pick 0x144e2f820: group entries by nonzero
    `group_key` (`u64 obj+0xf8`); key 0 always creates its own group; a group's
    weight is the maximum member weight (int32); roll `rng(sum(group weights))`
    over groups in first-seen order, then roll `rng(member_count)` uniformly
    over that group's members (the second LCG step is consumed even for a
    one-member group); returns the chosen index in A.
  * B pick is weighted: roll `rng(sum(max(0, weight)))` and walk B in order.
  * Append output record `{u32 byte at offset 0; u64 spot_id at offset 4}`
    packed 12 bytes total (`raw_hex` length 24 hex chars); stop early if on
    both lists empty.
* Output `out` is a `TArray` with ptr at +0 and count at +8; result record
  stride is 12 bytes.

Vector highlights (all matched by independent Python model):

| vector | scenario | output `(byte, id)` | final state |
|---|---|---|---|
| draw_01 | param3=0 mode matrix | (3,0x11),(4,0x13) | 0x956d2a43 |
| draw_02 | param3=1 filter/shuffle/A priority | (2,0x21),(3,0x23),(6,0x25),(1,0x24) | 0x0c8fced5 |
| draw_03 | B weighted only, cap 0 | (4,0x31),(8,0x32) | 0x1a62fff4 |
| draw_04 | B then A fallback | (13,0x43),(11,0x41),(12,0x42) | 0xc0c97251 |
| draw_05 | clamps + eligibility/weight filter | (23,0x51) | 0xefba202a |
| draw_06 | A empty, roll < cap takes B | (5,0x61),(4,0x62) | 0x9c2545bd |
| draw_07 | shared group_key grouped pick | (1,0x72),(3,0x73) | 0x734b3f29 |

## 4. BuildSearchAssignments — `0x144e2a3f0(this, out, param3, unused)` (confirmed wrapper + stubs)

Full 170-instruction disassembly in the JSON (`build_search_disassembly_144e2a3f0`).

1. `0x144e2a418`: `call qword ptr [rip+0x1ac8a0a]` (bytes `ff150a8aac01`)
   resolves to IAT slot `0x1468f2e28` = `api-ms-win-crt-utility-l1-1-0.dll!rand`
   (verified via pefile import table). `eax` is written to BOTH `[rsp+0x90]`
   and `[rsp+0x94]` (identical dwords), then `r9 = &rsp+0x90` is passed to
   `DrawSearchAssignments(this, out, param3, seed_pair)` at `0x144e2a43e`.
   Because Draw evolves only `[seed+4]`, it starts from the copied `rand()`
   value; `[seed]` remains the original value.
2. Saves previous assignment `this+0x190`; if non-null calls 0x141402360
   (AddRef), calls `0x144e291f0(this, 0, 0x40, 0)` to construct the new
   assignment object, stores it at `this+0x190` (optional 0x14141a2a0 init
   guarded by global byte at `0x1489189c0`, which is zero-initialized `.data`
   BSS beyond raw section size), then resets container `this+0x140`.
3. Loop 1 over returned record array (stride 12): calls
   `0x144e27e50(this+0x140, 0, &{record_ptr, record_ptr+4}, 0)` once per record.
4. Loop 2 over same records: if `[this+0x3c0] != 0` and `[this+0x3c1] !=
   DemoBuild()` (0x144480680), calls `0x144e29da0(this)` per record. Then map
   lookup `0x144c67fe0(this+0x320, record.id)`; when found and `[ptr] != 0`,
   appends `[ptr]` to a TArray of qwords.
5. Calls `0x144e30f80(this, this+0x190, &mapped_values, 0)` (finalize), then if
   previous assignment exists `0x144e33a40(this, prev)` (reapply), frees the
   mapped array (0x1411c4430), releases prev (0x1414d0a20), and returns `out`.

Build vectors: `build_01` verifies `rand` called once, seed pair
`[0x13572468, 0x13572468]`, Draw records `(5,0x81),(7,0x82),(8,0x83)`,
prev AddRef/Reapply/Release lifecycle and finalize values
`[0xabcd0081, 0xabcd0082, 0xabcd0083]`; `build_02` covers no-prev path,
DemoBuild mismatch (`[this+0x3c1] != 0` -> RefreshSources called once in Draw
and once per loop record = 4 total), and map values null/zero/missing filtering
(finalize count 1).

**CRT `rand()` seeding chain (confirmed statically):** `BuildSearchAssignments`
calls `rand()` without seeding it itself. The import table resolves
`api-ms-win-crt-utility-l1-1-0.dll!rand` at IAT `0x1468f2e28` (251 call-xref
sites in `.text`, including `0x144e2a418`) and `srand` at IAT `0x1468f2e40`.
`srand` has two call-xref sites; the game-code one is `0x144468878`, inside an
initialization path that tests the UTF-16 config string `FixedSeed`
(`0x147553c98`) and, on the non-fixed branch, calls `KERNEL32!QueryPerformanceCounter`
twice (`0x1468f1b40`), takes the low dword of each result, calls
`srand(low32(qpc1))` at `0x144468878`, then writes the low dword of the second
QPC to a global via `0x1411a40c0` (`mov dword ptr [rip+...], ecx; ret`). The
FixedSeed branch at `0x144468869` passes `r15d` to `srand()`; where `r15d`
comes from and whether this build's config sets `FixedSeed` were not resolved.
Consequence for the port: native process runs reseed CRT `rand()` from a
platform timer during init, so `BuildSearchAssignments` output is
non-deterministic per process unless `FixedSeed` is configured.

**Stubbed wrapper callees:** the wrapper symbols (0x144e291f0, 0x144e27e50,
0x144c67fe0, 0x144e30f80, 0x144e33a40, 0x144c6a610) were stubbed; their
internal semantics are owned by agent-18 (p41) and are only cross-checked at
argument/call edges here.

## 5. T_SRS_G_NoGradient — RESOLVED (not missing)

* The “missing” entry in the search-mode JSON is an extractor snapshot-index
  artifact: `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient`
  exists in cooked IoStore package `ac42cb88106d1c54` (`.uasset` 1490 B +
  `.ubulk` 3584 B) and in the texture inventory.
* Decoded texture: 99-byte PNG, sha256
  `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`,
  512x1 RGBA8, sBIT `[8,8,8,8]`, filter type 1, all 512 pixels exactly
  `(255,255,255,255)` (opaque white); `PF_B8G8R8A8`, sRGB, 10 mips,
  `UTexture2D`.
* `MI_PP_SRSOutline` and `MI_PP_SRSOutline_Search` each have 16 texture
  parameter slots; every slot binds to this texture (including the explicit
  `T_SRS_G_NoGradient` slot and the outline/rim gradient slots).
* Zero ASCII/UTF-16 occurrences of the object name in the shipping exe; the
  reference is resolved through cooked package imports, so absence from exe
  strings is expected.
* Semantics (high-confidence hypothesis, not material-graph proof): as an
  all-white 1D texture it acts as the neutral “no gradient” lookup, returning
  1.0 across U so gradient modulation is identity while alpha stays 1.0.
  Exact shader arithmetic was not decompiled in this slice. Port action: use
  the original 99-byte PNG directly; do not mark it missing or substitute a
  procedural placeholder.

## 6. Reproduction

```
python tools/rev/p06_agent13_emu.py --check
python tools/rev/p06_agent13_emu.py --emit
python tools/rev/p06_agent13_nogradient_check.py --check
python tools/rev/p06_agent13_nogradient_check.py --emit
python -m unittest tests.rev.test_p06_agent13_soul_award_draw -v
```

All commands were run against the original shipping exe on 2026-12-30; the
emulator checks 17 + 14 + 7 + 2 vectors, the unittest suite passes 16/16, and
the NoGradient check reports `RESOLVED: not missing`.
