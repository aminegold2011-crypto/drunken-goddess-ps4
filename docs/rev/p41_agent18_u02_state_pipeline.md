# p41 helper (agent-18) — U02 residual assignment / interact-point state pipeline

Static and Unicorn micro-emulation evidence for the search-assignment key/ref state
pipeline and the interact-point reward bridge in the original Windows shipping exe.
Helper-only artifact for task **p41** (RE squad: search and collection function
dossier). No owner or peer files were edited; all new files are prefixed
`p41_agent18_`.

## Source of truth and toolchain

| Item | Value |
|---|---|
| Executable | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Size | `151,393,064` bytes |
| SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| Image base | `0x140000000` |
| Python | 3.12.10 (Windows) |
| Libraries | `pefile` 2024.8.26, `capstone` 5.0.7, `unicorn` 2.1.4 |

## Artifacts

* `tools/rev/p41_agent18_probe.py` (56,062 B) — deterministic static check + Unicorn
  micro-emulation probe; regenerates both JSON files below.
* `analysis/rev/p41_agent18_probe.json` — full probe output (`p41_agent18_probe.v1`):
  exe identity, per-function decode facts, 40 byte assertions, call edges, constants,
  5 emulation tests with per-case observations.
* `analysis/rev/p41_agent18_findings.json` — condensed curated findings for dossier
  integration (7,242 B).
* This document.

Reproduce from the repository root:

```powershell
pip install pefile capstone unicorn
python tools/rev/p41_agent18_probe.py --mode all --out analysis/rev/p41_agent18_probe.json
```

Observed result:

```
wrote .../analysis/rev/p41_agent18_probe.json
wrote .../analysis/rev/p41_agent18_findings.json
check: ok=True byte_assertions=40/40 functions=17 float_arith=['SoulSubsystem_ComputeRequiredCoin']
emulation: ok=True tests=5/5
```

## Function map (confirmed, static + execution)

Ranges end at the first padding byte after the terminal `ret`/`jmp`; `.pdata` rows
for these functions cover only leading fragments (`pdata_primary` is recorded per
function in the probe JSON), which is why ranges were verified by linear decode
(`linear_decode_complete=true` for all 17).

| VA | Name | Size | Role |
|---|---|---|---|
| `0x144e30f80` | `SoulSubsystem_ResyncAssignmentKeys` | 2,623 B / 701 insn | Build 0x20-byte keys for a lease, drop old refs, add new refs |
| `0x144e33a40` | `SoulSubsystem_ReleaseAssignmentKeys` | 1,417 B / 406 insn | Sweep + release all key refs held by an old lease assignment |
| `0x144e309d0` | `SoulSubsystem_AddKeyRef` | 1,447 B / 360 insn | Add one lease ref; create map entry + sequential ID + broadcast |
| `0x144e336b0` | `SoulSubsystem_RemoveKeyRef` | 903 B / 247 insn | Remove one lease ref; touch +0x1f0 counter; remove entry on last ref |
| `0x144e319c0` | `SoulSubsystem_SweepExpiredRefs` | 1,056 B / 308 insn | Drop expired weak refs from entry +0x50 TSet; release live ones |
| `0x144e2cf00` | `SoulSubsystem_LookupKeyEntry` | 88 B / 28 insn | Hash + lookup; returns `entry+0x20` (ID field pointer) or 0 |
| `0x144e28180` | `SoulSubsystem_LookupKeyEntryRaw` | 153 B / 44 insn | Stride-0xa8 hash-table lookup, returns index or -1 |
| `0x144e27640` | `SoulSubsystem_MapAddKeyEntry` | 521 B / 153 insn | Stride-0xa8 map add |
| `0x144e27a50` | `TSet_AddWeakRef` | 545 B / 172 insn | Stride-0x28 TSet add (8-byte weak key, 0x18 payload, next at +0x20) |
| `0x144e33fd0` | `TSet_RemoveWeakRef` | 330 B / 107 insn | Stride-0x28 TSet remove by 8-byte weak key |
| `0x144e34120` | `SoulSubsystem_MapTakeKeyEntry` | 659 B / 190 insn | Take stride-0xa8 entry out of map + remove hash entry |
| `0x144e2f480` | `SoulSubsystem_SettleKeyEntry` | 369 B / 101 insn | Post-broadcast settle: validate entry/ID, attach event at +0x28, clear +0x48 |
| `0x144e291f0` | `MakeSoulIconLeaseObject` | 232 B / 56 insn | UObject construction thunk for `BCS_SoulIconLease` |
| `0x144e2a3f0` | `BuildSearchAssignments` | 689 B / 170 insn | Draw + build new lease (`0x144e291f0`), resync (`0x144e30f80`), release old (`0x144e33a40`) |
| `0x144e2ee00` | `MakeInteractPointRewardData` | 905 B / 247 insn | Build reward descriptor + `BCS_RewardEffect_AcquireSoul` + RequiredCoin |
| `0x144e15480` | `SearchMode_ActivateInteractPoints` | 2,138 B / 546 insn | Apply stride-0xc8 interact-point records to search actors |
| `0x144e2d9e0` | `SoulSubsystem_ComputeRequiredCoin` | 152 B / 43 insn | RequiredCoin integer formula (the only float arithmetic in this slice) |

Static scan result: **only** `0x144e2d9e0` contains scalar float/SIMD arithmetic
(8 instructions); all 16 other functions have zero scalar float ops. This directly
refutes any reading of the key/ref state pipeline as weighted/merged per-soul
float data.

## U02 assignment state pipeline (confirmed)

### `BuildSearchAssignments` (`0x144e2a3f0`)

Call order in the shipping exe:

1. `0x144e2c080(this, seed, flag)` — draw step (owned by agent-13's slice; the
   seeded `rand()` value is passed in via the stack slot at `[rsp+0x90]`).
2. Frees old `this+0x190` array (`0x141402360`), builds a fresh 0x40-entry array
   via `0x144e291f0(this, ...)` and stores it at `this+0x190`.
3. `0x144e32f80`, `0x144e27e50`, `0x144e29da0` (enumerate live source instances),
   `0x144c67fe0` — seeds/maps data used by the draw.
4. Calls `0x144e30f80(this, new_assignment, out_array, flag)` — key build + resync
   for the new assignment object.
5. Calls `0x144e33a40(this, old_assignment, out_array, flag)` — release refs held
   by the previous assignment.

### `0x144e30f80` — key build + resync for one lease (flag 0/1)

`r8`/`r9d` carry the output array and flag. Guarded by `this+0x240` byte and
assignment pointer checks. Sequence:

1. `call 0x144e319c0` — sweep expired refs.
2. Allocate a local 0x20-byte-key TSet (0x40 slots).
3. Iterate the soul array from the assignment/out array (`stride 0x14` records, see
   below) and build one 0x20-byte key per soul:
   * `flag != 1`: prefix = 16 bytes at `soul+0xa8` (`movups xmm0,[rax+0xa8]`),
     buffer ptr = `[soul+0xb8]`, count = `[soul+0xc0]`.
   * `flag == 1`: prefix = 16 bytes at `soul+0xd0` (`movups xmm0,[rax+0xd0]`),
     buffer ptr = `[soul+0xe0]`, count = `[soul+0xe8]`.
   * Buffer bytes are deep-copied via `0x1414bc9e0` TSet-add path; key layout is
     `{u8 prefix[16]; u8* buffer @+0x10; u32 count @+0x18; u32 capacity @+0x1c}`.
4. For every matching entry in `this+0x198`, release the lease's existing refs
   via `0x144e336b0`.
5. Increment the per-lease counter map entry (`this+0x1f0`, stride 0x38, field
   `+0x28`) once per lease reapply.
6. For each key in the local TSet, call `0x144e309d0(this, key, assignment)`.

No floats are read, computed, or written anywhere in this function.

### `0x144e33a40` — release refs held by an old assignment

1. `call 0x144e319c0` — sweep.
2. Scans entries in `this+0x198` (stride 0xa8). For each entry, scans the
   `entry+0x50` TSet (stride 0x28 elements) for a weak ref matching the old
   lease (`0x144c88440` key copy, `0x141502df0` weak conversion). On match:
   * copies the 0x20-byte key,
   * increments the `this+0x1f0` counter map entry at `+0x28` (via `0x144ddd610`
     and `0x14113f360` helpers),
   * calls `0x144e336b0(this, key, old_lease)` to drop the ref.
3. The outer map is `this+0x198` (+0x18 field), **not** `this+0x370`; nothing is
   merged into output arrays and no floats participate. This resolves the
   previous "re-applies/merges previous assignment state ... hash of u64 ID"
   dossier guess.

### `0x144e309d0` — add one lease ref for a key

1. Guards (including `this+0x240` byte) and lookup via `0x144e2cf00(this, key)`
   which returns `entry+0x20` (ID field pointer) or 0.
2. **Key absent**: `0x144e27640` map add; sequential ID `id = ++*(this+0x1e8)`
   written to `entry+0x20`; lease weak ref inserted into `entry+0x50` TSet via
   `0x144e27a50`; allocate 0x50-byte event object (`0x141166460`, vtable
   `0x14793d2b8`) holding the weak subsystem pair at `+0x18..+0x27`, 0x20-byte
   key copy at `+0x28..+0x47`, and ID at `+0x48`; broadcast via
   `0x144d53e10(world+0x238, event, ...)`; re-lookup to verify the entry; store
   event/delegate handle at `entry+0x28/+0x30`; call `0x144e2f480` (settle).
3. **Key present**: scan `entry+0x50` TSet for the lease weak key; return if
   already present, otherwise insert one weak ref.

### `0x144e336b0` — remove one lease ref for a key

1. Lookup via `0x144e2cf00`; if missing, return silently (counter untouched).
2. Scan `entry+0x50` TSet for the lease weak key (hash + chain walk).
3. Resolve the counter map entry for the lease from `this+0x1f0` (`0x144ddd610`)
   and increment its int at `+0x28` on every matched removal.
4. Resolve the delegate/event object (`0x142ecfbb0`, class check `0x144c31740`).
5. Compare live ref count: `eax = [entry+0x58] - [entry+0x84]`; if `eax == 1`
   (last live ref) call `0x144e34120(this+0x198, entry, ...)` to take the whole
   entry out of the map and broadcast `0x144489b50(this+0x30, ...)`; otherwise
   call `0x144e33fd0(entry+0x50, lease_weakkey)` to remove one TSet element and
   broadcast `0x144489b50(this+0x30, ...)`.

### Data layout (confirmed offsets)

| Offset | Meaning |
|---|---|
| `this+0x198` | UE TSet/Map, stride-0xa8 entries: key 0x20 B at entry+0x00; sequential qword ID at entry+0x20; event/delegate at entry+0x28; 0x20-byte sub-struct at entry+0x30; lease weak-ref TSet at entry+0x50 (ptr, count entry+0x58, free entry+0x84, bucket ptr at +0x70 in TSet terms); hash chain next at entry+0xa0 |
| `this+0x1e8` | qword next sequential entry ID (pre-incremented on new key) |
| `this+0x1f0` | lease counter map, stride 0x38; key = 8-byte weak pair at +0/+0x04; int counter at +0x28 |
| `this+0x240` | byte guard on resync/add |
| `this+0x190` | current lease assignment pointer (set by `BuildSearchAssignments`) |
| entry+0x50 | TSet, elements stride 0x28: weak pair at +0x00/+0x04, 0x18-byte payload at +0x08..+0x1f, next int +0x20 |

Note on pointer dip: `0x144e2cf00` returns `entry+0x20`; therefore offsets
relative to that pointer (`+0x30`, `+0x38`, `+0x64`) correspond to `entry+0x50`
(TSet), `entry+0x58` (count), `entry+0x84` (free) in entry coordinates.

## Interact-point reward bridge (confirmed)

### `0x144e2ee00` — `MakeInteractPointRewardData`

Copies 16-byte ref-counted descriptor pairs from the soul object (`soul+0x40/+0x48`,
`+0x50/+0x58`, `+0x60/+0x68`, `+0x80/+0x88`, `+0x90/+0x98`) into the output
descriptor (`out+0x00..0x78`), duplicates `soul+0x40/+0x48` into `out+0x50`,
selects `soul+0x50` vs `soul+0x70` based on `0x141205d30(soul+0x70)` into
`out+0x60`, writes `0x0100` at `out+0x80`, builds a TArray at `out+0x88` holding
a newly constructed `BCS_RewardEffect_AcquireSoul` (class registration call
`0x144d00740`) with `qword soul+0x34` at `+0x60`, then stores
`RequiredCoin = 0x144e2d9e0(this, soul)` at `out+0xa8` and `qword soul+0x34`
(SoulID copy) at `out+0xac`.

### `0x144e2d9e0` — `ComputeRequiredCoin`

```
progress = 0x144e2dc40(this)                 # subsystem/world resolver (stubbed in emu)
rateptr  = progress ? 0x144e0ab30(progress) : 0   # 0x144e0ab30 resolves rate struct
mult     = rateptr ? f32[rateptr+0x40] : 1.0f     # fallback const f32 1.0 @ 0x146926338
if not finite(mult) or mult < 0: mult = 1.0f
base     = max(0, (int32)soul+0xf0)
result   = floor(double(base) * double(mult))     # roundpd imm=1 (floor)
return (int32)clamp(result, 0.0, 2147483647.0)    # max const f64 @ 0x14695a190
```

Emulated with real FP instructions and stubbed progress/finite boundaries:
50→50, -7→0, 7×1.5→10 (floor 10.5), 9×1.5→13 (floor 13.5), 1×0.5→0,
negative multiplier falls back to 1.0 (10→10), INT32_MAX×1.5 clamps to
2147483647. Cross-checks agent-30's `GetEffectiveRequiredCoin` vectors (same
floor/fallback/clamp constants; rate selection logic through `0x144e0ab30`
is documented there in more detail).

### `0x144e15480` — `SearchMode_ActivateInteractPoints`

Resets `actor+0x2f0..0x39f` fields for every actor in `this+0xb0`, then iterates
set bits of the stride-0xc8 record TSet. For each record, matches an actor when
`*(u8*)(actor+0x2a8) == record[0]`, copies eight 16-byte descriptor pairs into
`actor+0x2f0..0x36f`, byte flags into `+0x370/+0x371`, the reward-effect TArray
into `+0x378` (count `+0x380`, max `+0x384`), qwords `+0x388/+0x390` and
`+0x398/+0x39c`, then calls `0x144d19c10(actor)`.

### `0x144d26590` — `RefreshSoulInteractPoints` thunk

5-byte thunk: adjusts weak pointer at `[rdx+0x20]` and jumps to `0x144e1cf00`
(the impl body). The impl iterates search actor records (stride 0x14: weak actor
+0, soul ID +8, flag +0x10), evaluates `0x144e2a800`, resolves the soul via
`0x144e2d440`, calls `0x144e2ee00`, moves the reward-effect TArray from temp+0x88
into `actor+0x378` and sets `actor+0x380` count.

## DrawWeight note

Cooked soul assets expose `DrawWeight` (54 assets; values 10/5/15/20, with
`draw_series_counts`), `RequiredCoin`, `bGuaranteedWhenAvailable`,
`FixedSpotCandidates`, `AppearCondition`. `DrawWeight` is **not** read by any
function in this slice; its consumer must be in the draw-selection path
(`0x144e2c080` and callees, flagged for agent-13/agent-28 follow-up). The state
pipeline here operates purely on keys, weak refs, IDs, and integer counters.

## Corrections to the agent-41 dossier (`analysis/rev/search_functions.json`)

| Entry | Dossier claim | Confirmed correction (evidence) |
|---|---|---|
| `soul_build_helper_144e291f0` (`0x144e291f0`) | "Array constructor/allocator for output array of 0x40 entries (class 0x144cff600)" | UObject construction thunk: calls class getter `0x144cff600` (not a class pointer); UTF-16 class name at `0x147921218` is `BCS_SoulIconLease\0\0\0`; constructs object with outer=`param_1`, size/param3=`0x40`. It is called from `BuildSearchAssignments` (`0x144e2a486`) to make the lease object, not an array. |
| `soul_build_helper_144e30f80` (`0x144e30f80`) | "merges live source objects arrays keyed by soul, copying +0xd0/+0xe8 arrays for mode 1 or +0xb0/+0xc0 for other mode ... interact-point data" | Key-ref resync: builds 0x20-byte keys (`+0xa8/+0xb8/+0xc0` for `flag!=1`; `+0xd0/+0xe0/+0xe8` for `flag==1`), sweeps expired refs (`0x144e319c0`), releases old lease refs, bumps `this+0x1f0` counter, adds refs via `0x144e309d0`. No float weights, no array merge. |
| `soul_build_helper_144e33a40` (`0x144e33a40`) | "Re-applies/merges previous assignment state from map +0x370 into newly built arrays (hash of u64 ID; partially decoded)" | Releases all key refs held by an old lease: scans `this+0x198` stride-0xa8 entries whose `entry+0x50` TSet contains the old lease weak ref; copies keys; increments `this+0x1f0` counter; calls `0x144e336b0`. Map is `+0x198`, not `+0x370`. |
| `soul_GetEffectiveRequiredCoin_impl` (`0x144e2d9e0`) | "round(max(0, entry+0xf0) * special-drink multiplier), clamped to int range" | Correct direction but precise formula is floor via `roundpd imm=1`, multiplier `f32[0x144e0ab30(progress)+0x40]` with fallback `1.0` at `0x146926338` when non-finite/negative or resolver null, clamped to `2147483647.0` (`0x14695a190`). |
| `DemoBuild` slice (static fact) | stub bytes `33 c0 c3` | Bytes at `0x144480680` are `32 c0 c3 cc` (`xor al,al; ret; int3`) — result false. Independently confirmed by agent-8 and agent-30. |

## Verification summary

Commands (from `repo\`):

```powershell
python tools\rev\p41_agent18_probe.py --mode all --out analysis\rev\p41_agent18_probe.json
```

Observed:

* `check: ok=True byte_assertions=40/40 functions=17 float_arith=['SoulSubsystem_ComputeRequiredCoin']`
* `emulation: ok=True tests=5/5`:
  * `key_build_0x144e30f80`: both flag modes reconstruct the expected prefix, buffer
    bytes, count, capacity=0 (2 keys each mode).
  * `lookup_helper_0x144e2cf00`: index 2 → `0x10031170` (= entries + 2×0xa8 + 0x20);
    index −1 → 0.
  * `add_key_ref_0x144e309d0`: new-key path: ID 41→42 at `this+0x1e8` and `entry+0x20`,
    1 map add, 1 TSet add into `entry+0x50`, event vtable `0x14793d2b8` with weak
    pair `0x1234`/`this` and ID `0x2a` at `+0x48`, 1 broadcast to `world+0x238`,
    delegate bind ID 42; existing-key path: only 1 TSet add, no new ID/event/broadcast.
  * `remove_key_ref_0x144e336b0`: last-ref removes whole entry (`0x144e34120`) +
    broadcast, counter 5→6; multi-ref removes one TSet element (`0x144e33fd0`) +
    broadcast, counter 5→6; missing key no-ops (counter stays 5).
  * `required_coin_0x144e2d9e0`: 7/7 cases pass as listed above.
* `analysis/rev/p41_agent18_probe.json` contains `check.ok=true`,
  `emulation.ok=true`, 17 functions, 40 byte assertions, 5 tests.

Cross-checks against peer artifacts (all fetched read-only):

* agent-30 `reports/helpers/p41-agent-30.md`: `GetEffectiveRequiredCoin` vectors
  agree on floor/fallback 1.0 (`0x146926338`)/clamp `2147483647.0` (`0x14695a190`);
  agent-30 explicitly left `BuildSearchAssignments` and unlisted `soul_*` impls
  as follow-up, which this slice now covers.
* agent-8 report: `DemoBuild` bytes `32 C0 C3 CC`; matches our independent byte read.
* agent-41 `analysis/rev/search_functions.json`: 2 of the 8 functions we inspected
  (`0x144e2d9e0`, `0x144d26590`) carry over; 4 entries need the corrections above.

## Limitations / next probes

* Exact cooked-asset property names for `soul+0xa8/+0xb8/+0xc0` and
  `soul+0xd0/+0xe0/+0xe8` remain unmapped; layout and offsets are confirmed by
  static bytes and emulation. Next probe: scan the soul `.uasset` export/property
  table for a 16-byte string/guid field followed by a byte-array/string field,
  likely `InteractPointTag`/`UnlockKey` style names (hypothesis only).
* `0x144e30f80` key-build emulation starts at `0x144e3101d` after the guard block;
  guards (class flags, `this+0x240`, assignment pointer) are verified statically
  only.
* Function ranges for `0x144e30f80`/`0x144e33a40`/`0x144e309d0`/`0x144e336b0`
  are from terminal disassembly because `.pdata` rows cover only leading
  fragments; the probe records those rows explicitly.
* Direct E8 call-edge scan cannot see vtable/indirect references.
* No PS4 hardware or full game-runtime capture was performed; evidence is static
  PE decoding plus host Unicorn micro-emulation with engine helpers stubbed.
* `DrawWeight` consumer (`0x144e2c080` path) was not decoded here; owner/agent-13
  should confirm the weighted draw formula against the asset property.
