# p41 agent-30 helper — direct Unicorn emulation of SoulSubsystem / SearchModeSubsystem bodies

Status: **complete for the scope below** (128/128 vectors, 444/444 assertions, 9/9 static checks pass).
Task: board `p41` (RE squad: search and collection function dossier), HELPER slice of agent-30.
Complements (does not replace or edit) the owner dossier in `analysis/rev/search_functions.json`
/ `docs/rev/search_dossier.md`, agent-8's slot-84 class emulation, agent-50's raw bytefacts,
agent-41's base dossier/probe, and agent-60's persistence work.

Artifacts delivered by this slice (all new files, prefixed `p41_agent30_`):

| File | Purpose |
|---|---|
| `tools/rev/p41_agent30_emu.py` | standalone Unicorn harness + 17 vector groups + static checks + `--check` / `--emit` CLI (205,633 bytes) |
| `analysis/rev/p41_agent30_emu_vectors.json` | machine-readable vector/fact dump emitted by `--emit` (265,766 bytes, sha256 `dcd51af3b8473ec397685eb0d0696f5f5a7176ee0512074749e3fb36679435ed`) |
| `docs/rev/p41_agent30_emulation.md` | this method + findings document |
| `reports/helpers/p41-agent-30.md` | helper report |

## 1. Source of truth and tooling

* Shipping exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
* Size `151393064` bytes, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base `0x140000000` (enforced as a static check, including `.text` range `0x140001000..0x1468f0000`).
* Toolchain observed: Python 3.12.10, unicorn 2.1.4, pefile 2024.8.26, capstone 5.0.7. No game bytes are copied into the repo; only addresses, offsets, constants, hashes and vector records.

Reproduce:

```powershell
python tools/rev/p41_agent30_emu.py --check
python tools/rev/p41_agent30_emu.py --emit   # writes analysis/rev/p41_agent30_emu_vectors.json
```

`--check` maps the PE, runs all 17 vector groups and the static checks, prints per-function status and `RESULT: PASS`. `--emit` writes the JSON with full `static_facts`, per-vector inputs/stub calls/assertions and the sorted stub-boundary list. `--exe` overrides the original path.

## 2. Method

* The PE is mapped read-only from the raw file into Unicorn at its preferred base (`0x140000000`): headers + each section (raw data, zero-filled tail, BSS below the mapped data end; e.g. the weak-pointer global `0x1489189c0` reads zero, so the weak-ptr refresh branch in `OnUpdateAlcohol` is not taken).
* Every vector re-prepares a synthetic address space: scratch heap `0x20000000..0x21000000`, stack `0x70000000..0x70200000`, synthetic trampoline/sentinel page `0x30000000..0x30010000`, sentinel return address `0x3000ff00`.
* The function under test is entered at its **implementation VA** (not the UFunction wrapper); the body executes the unmodified bytes mapped from the shipping exe. Engine boundaries (object resolvers, TMap/TArray helpers, allocators, delegates, `_finite`/`memmove` IAT slots) are replaced by explicit stubs that log their arguments into the vector record. Assertions inspect return registers, synthetic object memory, and logged stub calls (`label_of` resolves synthetic pointers to readable names).
* **IAT caveat:** on disk the PE import slots hold RVAs to import-name strings, not code pointers. Any called slot is patched with a synthetic trampoline before the run: `_finite` at `0x1468f2910` (real IEEE finite check), `memmove` at `0x1468f2448` (real byte copy, reached via the `0x1467d653b` jump thunk), `memcpy` at `0x1468f24a8` (not exercised by these bodies). `__security_check_cookie` (`0x1467ca450`) is stubbed as a no-op because the expected cookie is a constant inside the mapped image; it is still asserted as called on `AcquireSoul` exits.
* Pure helper callees that are inside the recovered scope are **not** stubbed and run real: `helper_soul_FindSoulByID` (`0x144e2d440`), `FindKeyItemByID` (`0x144e2cfd0`), `GetEffectiveRate` (`0x144e0ab30`), `HasMaxLevelFlag` (`0x144e0c540`), `ByteMapFind` (`0x144e2cf60`), `0x144e0a880`, `0x144e0a7a0`, the `DemoBuild` stub bytes at `0x144480680`, and `0x144e34710` (real gate/entry-key helper inside `TryAdvanceGameLevelOnRoundStart`). Integration vectors also run the real `0x144e2e820` gate inside `TryAdvanceGameLevelOnRoundStart` and the real `0x144e2b060` gather helper inside `ReturnKeyItemOnCurrentWin`.
* Wrapper/impl pairings in `FUNCS` match agent-41's `search_functions.json` `wrapper_map` 18/18 (exact decimal `wrapper_va` and `impl_va`; e.g. `soul_GetEffectiveRequiredCoin` wrapper `5449577648=0x144d1f4b0` → impl `5450684896=0x144e2d9e0`; `searchmode_OnUpdateAlcohol` wrapper `5449603584=0x144d25a00` → impl `0x144e1b430`; `searchmode_ReduceSearchCount` wrapper `5449606384=0x144d264f0` → impl `0x144e1b8d0`). Wrappers in the `0x144d…` region are real forwarding functions (prologue bytes `48895c2408…`); this harness emulates impls only.

## 3. Vector coverage

17 groups, 128 vectors, 444 assertions, all passing; 18 registered functions carry direct vectors and 5 helpers execute real inside their callers.

| Function (FUNCS key) | Wrapper | Impl | Vectors | Assertions |
|---|---|---|---|---|
| `soul_GetEffectiveRequiredCoin` | `0x144d1f4b0` | `0x144e2d9e0` | 10 | 19 |
| `soul_CanAcquireSoul` | `0x144d1cad0` | `0x144e2a6d0` | 11 | 19 |
| `soul_AcquireSoul` (early-outs) | `0x144d1ad20` | `0x144e293e0` | 5 | 9 |
| `soul_GrantKeyItem` | `0x144d22000` | `0x144e2e240` | 12 | 86 |
| `soul_RemoveKeyItem` | `0x144d26e70` | `0x144e342a0` | 7 | 34 |
| `soul_ReturnKeyItemOnCurrentWin` | `0x144d27660` | `0x144e35a30` | 6 | 31 |
| `soul_TryAdvanceGameLevelOnRoundStart` | `0x144d2aa70` | `0x144e35b20` | 8 | 44 |
| `soul_GetSpecialDrinkRateMultiplier` | `0x144d218a0` | `0x144e2e120` | 6 | 6 |
| `soul_IsSoulAcquired` | `0x144d24110` | `0x144e2ea20` | 5 | 15 |
| `soul_HasKeyItem` | `0x144d22d70` | `0x144e2e7e0` | 5 | 5 |
| `soul_HasEverAcquiredKeyItem` | `0x144d22c90` | `0x144e2e7a0` | 5 | 5 |
| `soul_IsFinalLevelCleared` | `0x144d239d0` | `0x144e2e9b0` | 6 | 16 |
| `soul_GetAssignedSoul` | `0x144d1e430` | `0x144e2d9b0` | 6 | 14 |
| `soul_GetRecentAcquiredSouls` | `0x144d20760` | `0x144e2dcd0` | 4 | 21 |
| `searchmode_OnUpdateAlcohol` | `0x144d25a00` | `0x144e1b430` → `0x144e20da0` | 9 | 39 |
| `searchmode_ReduceSearchCount` | `0x144d264f0` | `0x144e1b8d0` | 4 | 21 |
| `helper_soul_GatherReturnKeys` | — | `0x144e2b060` | 5 | 24 |
| `helper_soul_CanAdvanceLevelGate` | — | `0x144e2e820` | 14 | 36 |

Registered with static facts only (no direct vectors) or executed real inside callers:
`soul_ReadFromSaveData` (`0x144d26460`→`0x144e31ec0`) and `soul_WriteToSaveData` (`0x144d2ad20`→`0x144e35e90`) are **not emulated** here (persistence is agent-60's slice; disassembly was reviewed, see §6). `helper_soul_FindSoulByID`, `helper_soul_FindKeyItemByID`, `helper_soul_GetEffectiveRate`, `helper_soul_HasMaxLevelFlag`, `helper_soul_ByteMapFind` run real inside caller vectors.

Static checks (all PASS): exe identity (size/sha256/base); every impl inside `.text`; default multiplier f32 at `0x146926338` = `1.0` (`0000803f`); max-required double at `0x14695a190` = `2147483647.0` (`0000c0ffffffdf41`); `DemoBuild` stub at `0x144480680` bytes `32c0c3cc` (`xor al,al; ret; int3`); UTF-16LE literals `KEY_SILVER` `0x14793d2a0`, `KEY_GOLD` `0x14793cd58`, `KEY_GODDESS_FRAGMENT` `0x147939960`; `OnUpdateAlcohol` impl entry is `E9 rel32` jumping to `0x144e20da0`; `AcquireSoul` registered; save wrappers match the `search_functions.json` map.

## 4. Recovered behavior (confirmed by executed vectors)

Conventions: `this` = subsystem object (`rcx`), `p` = progress object returned by `0x144e2dc40(this)`, `L` = level data returned by `0x144e0aec0(p, level)`. Offsets below are hex byte offsets; all observations below are from the shipping bytes.

### 4.1 SoulSubsystem

**`GetEffectiveRequiredCoin` `0x144e2d9e0`** — `rdx` = soul def. `rdx==0` → 0 before touching the progress resolver. Otherwise `p=0x144e2dc40(this)`; `p==0` → multiplier `1.0f` (`0x146926338`). Rate selection goes through the real helper `0x144e0ab30` (final-level/challenge-rate selection): level `p+0x19c` equal to total level count `[[p+0x2d0]+0x120]`, or challenge byte `p+0x254 != 0`, picks the data asset's float at `[p+0x2d0]+0x80`; otherwise the default rate struct (`0x144de61c0` → `+0x40` float). The multiplier must pass `_finite` and a sign test; non-finite or negative values fall back to `1.0f`. Base coin `i32` at `soul+0xf0` is multiplied in double, floored (`roundpd` imm=1), clamped to `[0, 2147483647.0]` and converted with `cvttsd2si`. Vectors: null soul, null progress, 1.5× final-level rate (100→150), 2.0× challenge flag (70→140), non-final fallback, negative-rate fallback, NaN fallback, floor 41×2.6=106, negative base→0, saturation at INT_MAX.

**`CanAcquireSoul` `0x144e2a6d0`** — `rdx` = soul key. 1) `FindSoulByID` (map `this+0x320`, TMap find `0x144c67fe0`): miss → false. 2) `soul+0x30` acquirable byte == 0 → false. 3) if `soul+0x3c == 0`, look up the search count for the key in the map at `this+0x78` (`0x1418274d0`); count > 0 blocks → false. 4) `p` NULL → false. 5) effective required coin via `GetEffectiveRequiredCoin` (second soul lookup; a NULL second lookup yields required 0) compared against `[p+0x238]` signed (`coins >= required`). Vectors include equality success, short-by-1, search-count block bypassed by `soul+0x3c==1`, final-level rate 1.5 (required 150) with 149/150 coins, second-lookup-NULL with coins 7 and −1.

**`AcquireSoul` `0x144e293e0`** — early-out paths emulated, full award body not covered: soul not found → false; `soul+0x30==0` → false; `soul+0x3c==0` and search count 2 → false before progress lookup; `p` NULL → false; `soul+0x3c==1` skips count gate and coins 9 < required 10 → false. Every exit still executes the cookie-check epilogue call to `0x1467ca450`.

**`GrantKeyItem` `0x144e2e240`** — highest-complexity body (12 vectors, 86 assertions). Final-level gate `0x144e0c540` runs real (uses `DemoBuild` `0x144480680`): true when data asset has >1 levels and current level == level count; gate true → return 0 before key lookup. Then `FindKeyItemByID` (`0x144e2cfd0`, real body over TMap `this+0x370`) resolves the key definition; miss → 0. New key is appended to the current array (`this+0xc8`, count `+0xd0`, cap `+0xd4`) and ever array (`this+0xd8`, count `+0xe0`, cap `+0xe4`) through real `0x14113f360` grow calls with `ecx=0x408` (8-byte elements); growing a full array preserves the old element (`grant_12`: `[old, key]`). Meta unlock path: game instance `0x142f057b0` and metadata `0x144de9ec0` must be non-NULL; key name compared with `0x14130a6e0` against the three UTF-16LE literals in order `KEY_SILVER`, `KEY_GOLD`, `KEY_GODDESS_FRAGMENT` (short-circuit on first match); match calls metadata unlock `0x144dd9de0(meta,key,1)` (`KEY_SILVER` matches first compare, `KEY_GODDESS_FRAGMENT` third, other keys compare all three with no unlock). Keydef condition entries (`+0x68` ptr, `+0x70` count, stride `0x28`) go through resolver `0x144e0c900`, progress unlock `0x144e136c0` and post-grant callback `0x1412bc710`, then delegate broadcast `0x142302eb0`. Duplicate semantics: already in current **and** ever → no appends, no broadcast/keydef loop, return 1; in current only → append ever and run loops; in ever only (inconsistent state) → append current, then branch directly to broadcast skipping the second progress unlock/keydef loop.

**`RemoveKeyItem` `0x144e342a0`** — removes all entries equal to `rdx` from the current array (`this+0xc8`, count `+0xd0`) by in-place run-length compaction plus `memmove`; updates count; if removed>0 broadcasts via `0x142302eb0` and returns true, else returns false without memmove/broadcast. Empty array → 0. There is **no** null-key early guard: `rdx==0` removes NULL pointers from the array (`removekey_07`).

**`ReturnKeyItemOnCurrentWin` `0x144e35a30`** — `rdx==0` → false immediately, no stubs. Otherwise gathers candidate keys via `0x144e2b060` (real body in `returnkey_06`, stubbed in the others) into an out TArray `{ptr+0, count+8, cap+0x10}`. Key not in gathered list → free out array (`0x1411c4430`), false. Gather empty (`count==0`/ptr NULL) → no free, false. Key in list and absent from current array → free out, `GrantKeyItem(this,key)`, callback `0x1412bc710(this+0xe8)`, true. Key already in current array → skip grant/callback, true.

**`TryAdvanceGameLevelOnRoundStart` `0x144e35b20`** — if byte `this+0x319 != 0` → false and clear `this+0x31a`, no calls. `p=0x144e2dc40(this)`; NULL → false. `old=[p+0x19c]`; `max=0x144e0b640(p)`; `old >= max` → false before gate. Gate `0x144e2e820(this,p,0)` false → false (clears `+0x31a`). Call setter `0x144e12940(p, old+1)`; if `[p+0x19c]` unchanged → false with no level-data resolve. Then `L=0x144e0aec0(p,[p+0x19c])`; NULL → true, clears `+0x31a`. If `L` exists, iterate entries at `L+0x70` count `L+0x78` stride `0x28`, calling real `0x144e34710(this,&local,entry)` per entry (same reflected-object resolver/class chain, key `[R+0x2c]` or 0). Each non-zero key present in the current array is removed by the real compaction + `memmove` thunk `0x1467d653b`; count `+0xd0` is updated; if anything was removed, broadcast `0x142302eb0(this+0x58, &local)` (seen 2 broadcasts for K1 and K2). Returns true and clears `+0x31a`. `advance_08` integrates the real gate: `0x144e0b640` called twice (gate + caller), level resolver called for levels 1 then 2, key removed from `[K1,K1]`.

**`GetSpecialDrinkRateMultiplier` `0x144e2e120`** — pure in-object sparse map lookup, `rdx` = key. Counts at `this+0x2d0` and `this+0x2fc` equal (empty) → `1.0f`. Bucket count at `this+0x310`, inline bucket dwords at `this+0x300`, external bucket pointer at `this+0x308` (used when non-NULL), entries pointer `this+0x2c8`; bucket index = `key & (bucket_count-1)`; chain via entry next indices. Hit returns the stored float (including explicit `0.0`); index −1 or chain miss returns `1.0f` (`0x146926338`).

**`IsSoulAcquired` `0x144e2ea20`** — lookup `this+0x78` count map through `0x1418274d0`; miss → false; stored count clamped with `cmovs` (negative → 0) and returned as `count > 0`.

**`HasKeyItem` `0x144e2e7e0` / `HasEverAcquiredKeyItem` `0x144e2e7a0`** — `rdx==0` → false without scanning; otherwise linear scan of pointer arrays: current `{ptr +0xc8, count +0xd0}`, ever `{ptr +0xd8, count +0xe0}`; returns true on pointer match (first/last/miss all covered).

**`IsFinalLevelCleared` `0x144e2e9b0`** — `p` NULL → false; `max=0x144e0b640(p)` (resolved twice); `max <= 0` or `level < max` → false; `level >= max` → returns gate `0x144e2e820(this,p,0)` result.

**`GetAssignedSoul` `0x144e2d9b0`** — byte-key sparse map at `this+0x140`: equal counts (`[map+0x30]` vs `[map+0x34]`) → early NULL; bucket index from the byte key; inline bucket table is two dwords at `map+0x38..0x3f`, external bucket pointer at `map+0x40`; entries chain tested with key bytes `0x2a`/`0x2b`; hit yields a soul key (`0x77770000` in the vector) passed to real `FindSoulByID` (map `this+0x320`); miss/NULL value → 0. Vectors cover early equal-count, bucket −1, inline chain hit, external bucket array, chain miss, and map hit with NULL soul value.

**`GetRecentAcquiredSouls` `0x144e2dcd0`** — reads the recent-key array `{ptr +0x118, count +0x120}` and maps each key through `FindSoulByID` (`this+0x320`) into an out TArray: `count==0` → `{0,0,0}` without reserve/lookups; misses and NULL soul values are skipped; hits are appended preserving order, growing through `0x14113f360` with `ecx=0x808` (16-byte output elements) when capacity is exhausted; reserve `0x1411400d0` sets capacity 1 in `recent_03` so two grows occur for 3 elements; `[this+0x3c0]==0` triggers lazy cache init `0x144e29da0` once before lookups (`recent_04`).

### 4.2 Shared helpers

**`GatherReturnKeys` `0x144e2b060`** — `p=0x144e2dc40(this)`; NULL → empty out `{0,0,0}` with no level resolve. Level from `0x144e0a880(p)` (real body returns `[p+0x270]`), `L=0x144e0aec0(p, level)`; NULL → empty out. Group index = `([p+0x270] < [p+0x26c] ? 1 : 0) + [p+0x274]` (`gather_03`: `2<5` gives +1 plus `+0x274=1` → group 2; `gather_04`: equality gives +0 plus `+0x274=2` → group 2). Groups live at `L+0x80` (count `L+0x88`) with stride `0x18`: `+0` group index dword, `+8` entry block, `+0x10` entry count. Only the selected group is scanned. Per entry (stride `0x28`): skip if qword `[entry+8]==0`; call resolver `0x1414ae5b0(entry)`; if NULL and `[entry+8]!=0`, call weak resolve `0x1414d5a90(entry+8,0,0)` and retry the resolver; verify the reflected class via `0x144d053b0(0)` and the `[R+0x10]` metadata (`S+0x38` count, `S+0x30` array → `== C+0x30`); key = `[R+0x2c]`; key 0, class-check failure, or unresolved entry are skipped; duplicate keys already in out are not appended (`K1` duplicate in `gather_03`); out grows with `0x14113f360` (`ecx=0x408`). `gather_03` observes 8 resolver calls, 1 weak call, 4 class calls (2 accepted keys K1,K2 in output order); `gather_05` empty group → empty out.

**`CanAdvanceLevelGate` `0x144e2e820`** — `rdx` progress NULL → 0 (no max/level call). `max=0x144e0b640(p)`, `level=min(max,[p+0x19c])`, `L=0x144e0aec0(p,level)`; NULL or `[L+0x90]==0` → 0. Branch on approval byte `[L+0x91]`: 0 → require signed `[p+0x274]+delta(r8d) >= [L+0xa8]` (equal passes; below → 0 before entries); nonzero → require `[this+0x31a]!=0` (else 0, threshold ignored). Then iterate `L+0x98` entries, count `L+0xa0`, stride `0x28`: skip `[entry+8]==0`; `DemoBuild(entry+8)` (`0x144480680`) nonzero → 0; resolve via `0x1414ae5b0(entry)`, weak retry `0x1414d5a90(entry+8,0,0)` when NULL and active; class check via `0x144d053b0(0)`; `key=[R+0x2c]`; key 0 or class-check failure → 0; every active entry's key must be present in the current key array (`this+0xc8`/`+0xd0`), else 0. No entries (or all inactive) → 1. Vectors 01–14 cover all branches plus the min-clamp (`max=1`, level=3 → resolver called with 1).

### 4.3 SearchModeSubsystem

**`OnUpdateAlcohol` impl `0x144e1b430`** (`E9` jmp → `0x144e20da0`) — guards: `[this+0x1f2]!=0` or `[this+0x213]!=0` → immediate return (no calls). `0x141505fd0(this+0x68)` must be true (else return); owner = `0x141504aa0(this+0x68)`; cfg = `[owner+0x340]`; cfg NULL → return (weak global `0x1489189c0` is BSS zero, so the refresh call `0x14141a2a0` is skipped). `G=0x144e03a70()`; NULL → return. `new = ([cfg+0x124] idiv [G+0x208]) + 1`; then `min(new, [G+0x204])` and `max(1, ...)` — lower clamp 1 wins even when stat max is 0 (`100/30+1=4` for max 10; `200/10+1=21` clamped to 5; `0/10+1=1` with max 0 → 1; `-100/30` truncates to −3, +1=−2 → clamped to 1). Writes `[this+0x74]` and `[this+0x78]`. Broadcasts `0x142302eb0(this+0x90, {old74,new})` if `old74 != new`, then `0x142302eb0(this+0x80, {old78,new})` if `old78 != new` (two broadcasts when both change; only `+0x80` when `+0x74` already equals the new value).

**`ReduceSearchCount` `0x144e1b8d0`** — if byte `[this+0x159]!=0`: clear it and return (no decrement, no broadcast, no getter/handler calls). Else `old=[this+0x78]`, `new=old-1` (no lower clamp: 0 → −1), write, broadcast `0x142302eb0(this+0x80,{old,new})`, then `ptr=0x144e1a2a0(this)`; NULL → return 0; otherwise tail-jumps to `0x144e06500(ptr)` and propagates its return value (observed `0x42`).

## 5. Object layout observed in the executed bodies

Only offsets actually touched by the emulated instructions/vectors (synthetic layouts are built to match):

* SoulSubsystem `this`: `+0x58` delegate; `+0x74/+0x78` alcohol counters; `+0x80`, `+0x90` delegates; `+0xc8/+0xd0/+0xd4` current key TArray (ptr/count/cap); `+0xd8/+0xe0/+0xe4` ever key TArray; `+0xe8` return-key callback delegate holder; `+0x118/+0x120` recent soul-key array; `+0x140…` byte→soul-key sparse map; `+0x159` skip-next-reduce flag; `+0x1f2`, `+0x213` update guards; `+0x2c8/+0x2d0/+0x2fc/+0x300/+0x308/+0x310` special-drink rate sparse map; `+0x319` block-advance flag; `+0x31a` approval/advance flag consumed by the gate; `+0x320…` soul-def TMap (`0x144c67fe0`); `+0x370…` keydef TMap; `+0x3c0/+0x3c1` lazy cache-init flags.
* SearchModeSubsystem `this`: `+0x68` component, `+0x74/+0x78` counters, `+0x80/+0x90` delegates, `+0x159` skip flag, `+0x1f2/+0x213` guards.
* Progress `p`: `+0x19c` current level; `+0x238` coins; `+0x254` challenge-rate flag; `+0x26c`, `+0x270`, `+0x274` win/counter indices; `+0x2d0` data asset pointer. Data asset: `+0x80` float rate; `+0x120` level count.
* Level data `L`: `+0x70` ptr / `+0x78` count advance-key entries; `+0x80` ptr / `+0x88` count win-group array (stride `0x18`: index dword `+0`, entry block `+8`, entry count `+0x10`); `+0x90` exists byte; `+0x91` approval byte; `+0x98` ptr / `+0xa0` count gate entries; `+0xa8` counter threshold.
* Reflected entry: stride `0x28`, active qword at `+8`. Resolved object `R`: `[R+0x10]→S`, `S+0x38` count, `S+0x30` array, class object `C` with `C+0x30` id and `C+0x38` count (=1), `[R+0x2c]` key pointer.
* Soul def: `+0x30` acquirable, `+0x3c` "bypass search count" byte, `+0xf0` required coin `i32`.
* Owner: `[owner+0x340]` cfg, `[cfg+0x124]` i32; alcohol stat `G`: `+0x204` max, `+0x208` divisor.

## 6. Explicit stub boundaries

The emitted JSON carries the full 58-entry `stub_boundaries` list per vector. Main engine boundaries replaced (all log arguments; none are claimed as recovered logic):

* Resolvers/getters: `0x144e2dc40` progress, `0x144e0b640` max level, `0x144e0aec0` level data, `0x144e0a880`/`0x144e0a7a0` (real bodies executed), `0x144de61c0` default rate struct, `0x1414ae5b0`/`0x1414d5a90` reflected-entry resolve/weak, `0x144d053b0` class lookup, `0x144e0c900` keydef condition resolver, `0x142f057b0` game instance, `0x144de9ec0` metadata, `0x141505fd0`/`0x141504aa0` component valid/owner, `0x144e03a70` alcohol stat, `0x144e1a2a0` search getter.
* Mutators/delegates: `0x14113f360` TArray grow, `0x1411400d0` TArray reserve, `0x1411c4430` free, `0x1412bc710` post-grant callback, `0x142302eb0` delegate broadcast, `0x144dd9de0` metadata unlock, `0x144e136c0` progress unlock, `0x144e06500` post-decrement handler, `0x144e12940` level setter, `0x144e29da0` lazy cache init. In integration vectors the real `0x144e2e820` gate and `0x144e2b060` gather helper run instead of stubs, and `0x144e2e240`/`0x144e2b060` are stubbed only when isolating the caller.
* Maps/arrays inside the engine: `0x144c67fe0` TMap find, `0x1418274d0` count-map find, `0x14130a6e0` key-name compare (stub still compares against the three real literal addresses), `0x1467ca450` cookie check no-op.
* IAT/imports: `_finite` (`0x1468f2910`), `memmove` (`0x1468f2448`), `memcpy` (`0x1468f24a8`).

## 7. Cross-checks and limitations

* Wrapper/impl VAs agree 18/18 with agent-41 `search_functions.json` (`wrapper_map`), and the static literal/constant addresses (`KEY_*`, `1.0f`, INT_MAX double, `DemoBuild` bytes, `_finite`/`memmove` slots) are re-read from the exe and asserted on every run.
* Agent-8's slot-84 emulation sits above these bodies; its class-call observations are complementary. Agent-5/p01's Ghidra C dumps (`p01_soul_effective_required_coin.c`, `p01_impl_search_update_alcohol_body.c`, `p01_search_reduce_count.c`, etc.) match the control flow exercised here; this harness provides executable evidence for the offsets/edge cases rather than a second manual reading.
* **Not covered in this helper:** full successful award path of `AcquireSoul` `0x144e293e0` (only early-outs), `ReadFromSaveData` `0x144e31ec0` / `WriteToSaveData` `0x144e35e90` (static wrapper/impl facts only; save layout belongs to agent-60's persistence slice), UFunction wrapper bodies in `0x144d…`, and the other `soul_*` / `searchmode_*` methods listed in `search_functions.json` (e.g. `BuildSearchAssignments`, `ResetRunState`, `GetSearchAssignments`, `Start`, `ResumeFromSave`, interact-point helpers) which are outside this slice. Stub behavior for engine resolvers is synthetic by design: vectors validate the subsystem body logic given those objects, not the shipped resolvers themselves.
* Vector inputs are synthetic address-space objects (no original game data objects are loaded), so numeric values are test fixtures chosen to exercise each branch; addresses and offsets are real.
