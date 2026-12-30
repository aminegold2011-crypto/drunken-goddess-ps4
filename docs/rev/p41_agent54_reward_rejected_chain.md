# p41 agent-54 helper — `SearchModeSubsystem::HandleInteractPointRewardRejected` reject chain

Status: **complete for this slice** — static probe 247/247 checks pass; Unicorn
emulator 17 vector groups / 80 assertions pass on the original shipping exe.
Host-side reverse engineering only: **not** a full game runtime and **not** a
PS4 console test.

Task: `p41` (RE squad: search and collection function dossier), helper slice of
agent-54. This document complements (does not edit) the owner dossier in
`analysis/rev/search_functions.json` / `docs/rev/search_dossier.md` and the
other helper slices (agent-8/30/35/18/11/60/48/47/40/2/12).

Deliverables (all new, `p41_agent54_*` prefix):

| File | Purpose |
|---|---|
| `tools/rev/p41_agent54_probe.py` | static PE/Capstone probe: extents, bytes, call edges, strings, class getters, table/vtable slots (247 checks) |
| `analysis/rev/p41_agent54_findings.json` | machine-readable static findings emitted by the probe (44,767 bytes) |
| `tools/rev/p41_agent54_emu.py` | Unicorn micro-emulator executing the real exe bodies of the reject chain plus package helpers (17 vectors / 80 checks) |
| `analysis/rev/p41_agent54_emu_vectors.json` | machine-readable vector dump with observed values, stub calls, boundaries (39,774 bytes) |
| `docs/rev/p41_agent54_reward_rejected_chain.md` | this method + recovered behaviour document |
| `reports/helpers/p41-agent-54.md` | helper report |

## 1. Source of truth and tooling

* Shipping exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
* Size: `151,393,064` bytes; image base `0x140000000`; `SizeOfImage = 0x93de000`;
  `.text` `0x140001000..0x1468f0c00`.
* SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
* Tools used: Python 3.12.10, capstone 5.0.7, pefile 2024.8.26, unicorn 2.1.4.
* No original game bytes or binaries are copied into the repository; addresses
  and instruction bytes appear only as text/hex in scripts and JSON evidence.

Reproduce:

```powershell
python tools\rev\p41_agent54_probe.py --no-write
# exe sha256=9c657b78... size=151393064
# checks: total=247 passed=247 failed=0

python tools\rev\p41_agent54_probe.py --out analysis\rev\p41_agent54_findings.json
python tools\rev\p41_agent54_emu.py --check
# vectors=17 checks_total=80 checks_passed=80 checks_failed=0
python tools\rev\p41_agent54_emu.py --emit --out analysis\rev\p41_agent54_emu_vectors.json
```

Evidence hashes of the committed JSON files:

* `analysis/rev/p41_agent54_findings.json`: sha256
  `d6d788866a2bd8382d2179e4f99ef6d99a630b634133fed2b9884ef3aad9f4cf`
* `analysis/rev/p41_agent54_emu_vectors.json`: sha256
  `c52a81d8c1e18429a0e7bf98a1d6203c8ffc8f68d57a93bf115b2fc74304f4ce`

(The JSON `generated_utc` field changes on re-emit; check counts and facts do
not.)

## 2. Function extents and verification mode

`.pdata` rows for several large functions are split/truncated; real extents
were resolved from disassembly to the terminal `ret` plus `int3` padding and
recorded in the probe's `function_extents` table.

| Role (descriptive name) | Entry | Terminal `ret` / pdata note | Evidence |
|---|---|---|---|
| `HandleInteractPointRewardRejected` UFUNCTION wrapper | `0x144d22580` | ret `0x144d22604`, pdata row to `0x144d22605` | static + emulated (v10) |
| `HandleInteractPointRewardRejected` implementation | `0x144e1a480` | ret `0x144e1a691`; pdata row truncated at `0x144e1a4aa` | static + emulated (v04–v09) |
| Reject delegate callback | `0x144e1cc10` | ret `0x144e1cef4`; pdata row truncated at `0x144e1cc21`; next function starts `0x144e1cf00` | static + emulated (v12–v15) |
| `FindWeakEntry` (tracked list scan) | `0x144e19ad0` | ret `0x144e19b3a`, pdata row to `0x144e19b3b` | static + emulated (v02) |
| `FindInteractObject` (actor list scan) | `0x144e19a50` | ret `0x144e19ac8` (second return path jumps to common epilogue), pad to `0x144e19ace` | static + emulated (v03) |
| Reward package builder | `0x144e13940` | ret `0x144e13ad7`, `int3` pad from `0x144e13ad8` | static + emulated (v11, v13) |
| Interact-point reward activation / registration | `0x144e16720` | ret `0x144e16ade`, pdata row to `0x144e16adf` | static only |
| Interact-point cache lazy init | `0x144e17e00` | ret `0x144e18192`; pdata row truncated at `0x144e17e0f` | static only |
| Cache TMap add | `0x144e14100` | ret `0x144e14299`, pdata row to `0x144e1429a` | static only |
| Key TSet add | `0x144e13f10` | ret `0x144e140f0`; pdata row truncated at `0x144e13f1e` | static only |
| Reward package move/copy-assign | `0x144e14f80` | ret `0x144e150c6`, pdata row to `0x144e150c7` | static + emulated (v16) |
| Reward package destructor | `0x144d12a60` | pdata row `0x144d12a60..0x144d12b30` | static + emulated (v17) |
| Actor reward-state setter | `0x144d19c10` | pdata row `0x144d19c10..0x144d19c89` | static only |
| `SearchModeSubsystem` ctor / dtor | `0x144d11ba0` / `0x144d13750` | pdata rows `..0x144d11e6a` / `..0x144d13903` | static only |
| Vtable slot `+0x2e8` gate accessor | `0x144af5f60` | 5-byte leaf, no pdata row | static + emulated (v01) |

Adjacent code boundaries confirmed: `0x144e13ae0` and `0x144e13ca0` are
separate factory functions after the builder's `int3` padding (not part of
`0x144e13940`); `0x144e1cf00` is `RefreshSoulInteractPoints` (agent-11 slice),
not part of the reject callback.

## 3. Table, vtable and name anchors (confirmed)

* `SearchModeSubsystem` native function table `0x14791b300` (26 entries);
  slot `0x14791b398` → wrapper `0x144d22580`; name string `0x1478f1d18` =
  `"HandleInteractPointRewardRejected"` (ASCII).
* Delegate-bind FName string `0x14793ce10` = `"HandleInteractPointRewardRejected"`.
* `SearchModeSubsystem` vtable `0x14790c3e0`; slot `+0x2e8` = `0x144af5f60`;
  bytes `0f b6 41 58 c3` (`movzx eax, byte ptr [rcx+0x58]; ret`).
* Ctor `0x144d11ba0`: writes vtable `0x14790c3e0` (store site `0x144d11c5b`),
  clears gate `byte[this+0x58]` (`0x144d11c58`), sets `byte[this+0x70]=1`,
  initialises the map fields at `this+0x108..0x150` (`+0x134=0x80`,
  `+0x138=-1`, `+0x13c=0`, `+0x148=0`, `+0x150=0`). Dtor `0x144d13750` rewrites
  vtable `0x14790c3e0` at `0x144d13768`.
* Class getters (wide names in `/Script/Bacchus` at `0x1478458c0`):
  * `0x144d01750` = `BCS_InteractPointDataAsset` (name `0x147912100`, class size `0x78`)
  * `0x144d00650` = `BCS_RewardEffect_RunChobiScript` (name `0x147911de0`)
  * `0x144d00740` = `BCS_RewardEffect_AcquireSoul` (name `0x147911e20`; used by the separate `0x144e2ee00` builder, not by `0x144e13940`)
  * `0x144d04390` = `BCS_InteractObjectReward` (name `0x147910200`, class size `0x4a8`)

## 4. `SearchModeSubsystem` object layout used by this chain (confirmed)

| Offset | Meaning |
|---|---|
| `+0x58` (byte) | gate read by vtable slot `+0x2e8`; callback skips all actor work when 0 |
| `+0xb0` / `+0xb8` / `+0xbc` | TArray of raw actor pointers (`InteractObjects`), count `+0xb8` |
| `+0xe0` / `+0xe8` / `+0xec` | tracked interact list, stride `0x0c`: weak actor qword at `+0`, key byte at `+8` |
| `+0xf0` / `+0xf8` / `+0xfc` | pending rejected-actor queue: TArray of 8-byte weak actor entries (count `+0xf8`) |
| `+0x100` (qword) | lazily bound delegate handle (0 when unbound) |
| `+0x108` | TMap<uint8, `BCS_InteractPointDataAsset*`> elements (stride `0x18`: key byte `+0`, value qword `+8`, chain next dword `+0x10`) |
| `+0x110` | map element count; `+0x13c` free count; empty check is `[+0x110] == [+0x13c]` |
| `+0x140` / `+0x148` | inline bucket storage / external bucket pointer |
| `+0x150` | bucket count; index `(bucket_count - 1) & key` |
| `+0x158` (byte) | lazy cache init flag |

Tracked entry ctor `0x144e13e60(entry, 1)` zeroes qword at `+0`, byte at `+8`
(stride `0x0c` confirmed at `0x144e13e76`).

## 5. Recovered reject chain (confirmed; emulated within stub boundaries)

### 5.1 Wrapper `0x144d22580` (v10)

Argument frame convention: `rcx = this`, `rdx = UFUNCTION frame`.

1. Calls `0x14149e3e0` (UFUNCTION resolution helper).
2. Resolves the object parameter:
   * if `[rdx+0x20] != 0`: `0x1414d5550(rcx=frame, rdx=[frame+0x18], r8=&stack_slot)`;
   * else: loads `r8=[frame+0x88]`, updates `[frame+0x88]=[r8+0x18]` and calls
     `0x1414d5580(rcx=frame, rdx=&stack_slot)`;
   * then increments the param refcount at `[frame+0x20]` (`v10` observed 2→3).
3. Calls implementation `0x144e1a480(this, resolved_actor)` at `0x144d225f0`.
   The wrapper contains exactly 4 direct `E8` calls.

### 5.2 Implementation `0x144e1a480` (v04–v09)

1. If `rdx` (actor) is NULL: return immediately (no stub calls).
2. `FindWeakEntry(this, actor)` (`0x144e19ad0`): scans `this+0xe0` entries
   stride `0x0c`, weak-resolves each qword via `0x141504aa0`, returns matching
   entry pointer or 0. If none → return (actor is not a tracked interact point).
3. Weak-encodes the actor into a stack slot via `0x141502df0`.
4. Deduplicates against the pending queue `this+0xf0`:
   * for each existing 8-byte weak entry, calls `0x144b0b300(entry, &weak_actor)`;
   * if equal, skips the append (v07).
5. Appends the 8-byte weak actor to `this+0xf0` (count `+0xf8`, cap `+0xfc`);
   grows through `0x14113f360(ecx=0x408, rdx=&this->f0, r8=&this->fc)` when full
   (v06 observed count 1, cap ≥ 1).
6. If `[this+0x100] == 0` (no delegate handle yet):
   * `0x142f07690(this)` resolves a world-like object (vector-controlled stub);
     if NULL, skip delegate creation (v09 — actor stays queued);
   * `0x142fb0e70(world_obj)` gets the dispatcher target (vector-controlled stub);
   * allocates a `0x28`-byte callable via `0x141166460(0x28, &stack_hdr)`
     (16-byte `{ptr,count}` stack header; stub-backed);
   * writes vtable `0x146922b70` then final vtable `0x14756c100` at `+0`;
   * `+0x10` = `0x141168230()` (observed stub value `0x4242`; non-zero serial);
   * `+0x18` = weak encoding of `this` via `0x141502df0`;
   * `+0x20` = `0x144e1cc10` (the delegate callback);
   * binds through `0x1444d9be0(dispatcher, &weak_this, &callable_holder)`;
     the returned handle cell value is stored at `[this+0x100]` (v06 observed
     handle `0x68a0b1c2d3e4f501`, callable fields as above).
7. Already-bound case: `[this+0x100] != 0` skips allocation/bind but still
   queues the actor (v08). With dedup and an existing handle, no queue growth
   and no delegate calls occur (v07).

### 5.3 Delegate callback `0x144e1cc10` (v12–v15)

Entry convention here is `rcx = SearchModeSubsystem*` directly (the callable
stores the weak subsystem at `+0x18` and the callback pointer at `+0x20`).

1. Clears `[this+0x100] = 0`.
2. Detaches the queue: `r13 = [this+0xf0]`, `rbx = dword[this+0xf8]`, then
   zeroes `[this+0xf0]` and qword `[this+0xf8]` (count+cap).
3. Calls virtual slot `[vtable+0x2e8](this)` → `byte[this+0x58]` gate (v01).
   * If false: jumps to cleanup, frees detached queue via `0x1411c4430`, and
     performs **no** builder calls or actor writes (v12).
4. If true: iterates the detached queue (up to `rbx` 8-byte weak entries):
   * weak-resolves entry via `0x141504aa0`; NULL resolved actors are skipped
     (v15: one resolve attempt, actor untouched);
   * scans `this+0xe0` (stride `0x0c`) calling `0x141504aa0` on each entry to
     find the entry matching the resolved actor; no match → skip;
   * reads key byte `byte[entry+8]` (`r8d`);
   * skips if map is empty (`[this+0x110] == [this+0x13c]`, v14);
   * bucket lookup: `ecx=[this+0x150]`, bucket base `rdx = this+0x140` or
     `[this+0x148]` if non-null, index `(ecx-1) & key`, `-1` → skip;
   * walks chain via element `+0x10` next dword, elements at `[this+0x108]`
     stride `0x18`, compares key byte at `+0`; on match reads value qword at
     `+8`; NULL value → skip;
   * calls builder `0x144e13940(value, &temp_pkg, resolved_actor)` where
     `temp_pkg` is on the stack (callback `v13` observed the new
     `BCS_RewardEffect_RunChobiScript` object placed in `temp+0x88` array);
   * moves only the `temp+0x88` TArray (ptr/count/cap) into
     `actor+0x378/+0x380/+0x384`, first freeing any old `[actor+0x378]` via
     `0x1411c4430` and zeroing temp source ptr/count (v13: old array freed,
     new array count 1, element 0 = new effect object);
   * does **not** copy the rest of the package into `actor+0x2f0` and does not
     call `0x144d19c10` — those happen only in the activation path.
5. Per-entry cleanup: frees `temp+0x98` and `temp+0x88` pointers via
   `0x1411c4430`; for up to 8 FText-like fields at `temp+0x00..0x70`, if the
   field qword is non-null calls `[qword[field]->vtable+0x10]`; finally frees
   the detached queue `r13` via `0x1411c4430` on both gate paths.
6. Terminal byte at `0x144e1cef4`, padding at `0x144e1cef5`; next function
   `0x144e1cf00` is `RefreshSoulInteractPoints` (agent-11).

### 5.4 Reward package builder `0x144e13940` (v11, v13)

Signature `(rcx=asset, rdx=out_pkg, r8=actor)`; returns `rdx` in `rax`.

1. Zeroes/defaults the `0xb8`-byte package: 8 FText default-ctors via
   `0x1411e5940` at `out+0x00..0x70`; writes word `[out+0x80]=0x0101` then
   overwrites `byte[out+0x81]=byte[asset+0x59]` (so `out+0x80 == 1`,
   `out+0x81 == asset+0x59`); zeroes qwords `out+0x88,+0x98,+0xa0,+0xa8` and
   dword `out+0xb0`.
2. Calls `0x1414ec840(actor, L"NewObject with empty name can't be used to create default subobjects...")`
   (wide string at `0x14697ba80`).
3. Gets class `BCS_RewardEffect_RunChobiScript` via `0x144d00650(0)`;
   initialises a `0x80`-byte object context with `0x1414e9aa0(ctx, class)`,
   sets `ctx+8 = actor`, creates the UObject with `0x1414fdda0(ctx)`.
4. Copies asset fields into the new effect object:
   * `object+0x60` = qword `asset+0x30`
   * `object+0x68..0x77` = xmm `asset+0x38..0x47`
   * `object+0x78..0x87` = 16-byte FText copy of `asset+0x48` via `0x1412f2cd0`
5. Appends the object pointer to TArray `out+0x88` (grow `0x14113f360` with
   `ecx=0x808`; optional GC keep `0x14141a2a0` when BSS `0x1489189c0 != 0`).
6. Stack cookie check `0x1467ca450`; returns `out`.

`v11` observed package word/bytes, array count 1, all three object field
copies, 8 FText ctor calls, NewObject outer = actor, and class getter result.

### 5.5 Supporting helpers

* **`FindInteractObject` `0x144e19a50`** (v03): `(this, uint8 key)` scans
  `[this+0xb0]` for `[this+0xb8]` raw actor pointers, returns first actor with
  `byte[actor+0x2a8] == key`; no weak resolve is involved. Optional GC keep
  `0x14141a2a0` per non-null actor when `0x1489189c0 != 0`.
* **Package move/copy-assign `0x144e14f80`** (v16): returns dst in `rax`;
  8× `0x1411e8530` FText move-assign at `+0x00..+0x70`; copies bytes
  `+0x80`/`+0x81`; moves (steals) TArray at `+0x88` and `+0x98` (zeroing
  source ptr/count/cap); copies dword `+0xa8` and qword `+0xac` (which spans
  `+0xac..+0xb3`); frees old dst array pointers via `0x1411c4430`.
* **Package destructor `0x144d12a60`** (v17): frees `+0x98` pointer then `+0x88`
  pointer via `0x1411c4430`; releases 8 FText fields via `[qword[field]->vtable+0x10]`
  when non-null (zeroed fields cause no helper call).
* **Actor reward-state setter `0x144d19c10`** (static): loads global
  `0x148afe688`, calls `0x1414ca620` and `0x1413ec140`, then:
  * if `test byte[obj+0xd8], 0x80` is clear → `[vtable+0x250](actor, rsi, &byte_arg)`
  * else → tail-jumps `[vtable+0x750](actor, edx=bool)`.

## 6. Registration / activation and lazy cache (static only, not emulated)

### 6.1 `0x144e16720` — `ApplyInteractPointRewards(this, out_key_set, bool is_win)` (static)

Callers: site `0x144e15fb8` with `r8b=0` (ByLose path) and site
`0x144e16468` with `r8b=1` (ByWin path). Return value `rax = rdx` (out set).

1. If `byte[this+0x158]==0`, calls lazy init `0x144e17e00` (see 6.2).
2. Initialises out TSet<uint8> at `rdx` (zeroes ptr/count/inline state; sets
   inline bucket count `0x80`, free head `-1`).
3. Iterates the TMap at `this+0x108` (elements `[this+0x108]`, count
   `[this+0x110] - [this+0x13c]` live entries, stride `0x18`; key byte at 0,
   value pointer at `+8`). For each non-null value `rdi`:
   * filter on `byte[asset+0x58]`:
     * `0` → accept only if `is_win != 0` (ByWin)
     * `1` → accept only if `is_win == 0` (ByLose)
     * `2` → accept always
     * anything else → skip
   * `FindInteractObject(this, key_byte)` (`0x144e19a50`) → actor `rbx`; NULL → skip;
   * if `is_win == 0`, require `byte[actor+0x2a9] != 0`; else skip;
   * build package `0x144e13940(asset, &temp_pkg, actor)`;
   * copy package into `actor+0x2f0` with `0x144e14f80(actor+0x2f0, temp_pkg)`;
   * destroy temp package with `0x144d12a60`;
   * call actor setter `0x144d19c10(actor, 1)`;
   * append tracked entry to `this+0xe0` (stride `0xc`, count `+0xe8`, cap
     `+0xec`; grow `0x14113f360` with `ecx=0x40c` when full):
     `0x144e13e60(entry, 1)` init, weak actor via `0x141502df0(entry, &actor)`,
     `byte[entry+8] = key_byte`;
   * class check against `BCS_InteractObjectReward` (`0x144d04390(0)`, compare
     `[obj+0x10]` class chain): if the actor is an interact object reward,
     create FName from `"HandleInteractPointRewardRejected"` (`0x14793ce10`)
     via `0x141304350` and call `0x144c97f10(actor+0x438, this, name)`;
   * add key to out set via `0x144e13f10(out_set, &idx, entry_ptr, 0)`;
     helper reads `byte[r8]` as key and stores 0xc-byte TSet entries
     (key byte `+0`, next/index dword `+4`);
   * loop advance via `0x141149f80`.
4. Returns out set pointer.

### 6.2 `0x144e17e00` — lazy interact-point cache init (static)

1. Sets `byte[this+0x158]=1`; resets/initialises TMap at `this+0x108`
   (capacity `0x80`).
2. Queries the asset registry: `0x141304720(L"AssetRegistry")` (wide string
   `0x146976b50`), `0x1412e52a0`, `0x1412e66a0`, virtual query call, class
   filter `0x144d01750(0)` = `BCS_InteractPointDataAsset`, `0x1413ed1a0`,
   `0x144e14a20` sort/filter over `0x50`-byte descriptors, tail helpers
   `0x1414ed2a0`, `0x144e14710`, `0x144e1d1b0`.
3. Per queried descriptor `rdi`:
   * calls `0x144480680(rdi)`; bytes at that VA are `32 c0 c3` (`xor al, al; ret`,
     returns 0); caller tests `al` and jumps to the skip label at
     `0x144e17f8a` only when non-zero. **Correction:** because the stub returns
     0, the early-skip branch is *not* taken and every descriptor proceeds to
     load/filter (this matches the DemoBuild false stub noted by agent-48/60,
     but here false means "do not skip").
   * `0x142205a50(descriptor, 1, &ctx)` loads the asset; NULL → skip;
   * class check `BCS_InteractPointDataAsset` via `0x144d01750`;
   * requires `byte[asset+0x28] != 0` and `byte[asset+0x29] != 0`;
   * rejects duplicate keys by checking the existing TMap for key
     `byte[asset+0x29]`;
   * builds `{&asset+0x29, &asset_ptr}` pack and calls
     `0x144e14100(map, &slot, &pack, 0)` (`mapadd`: stores key byte `+0`, value
     qword `+8`, chain next `-1` at `+0x10`, stride `0x18`; optional GC keep
     when `0x1489189c0 != 0`);
   * tail frees queried descriptor array via `0x14146b420` / `0x1411c4430`.

## 7. Data layouts confirmed by this slice

### Reward package (`0xb8` bytes)

| Offset | Meaning |
|---|---|
| `+0x00..+0x7f` | 8× 16-byte FText fields (default-constructed; moved 8× in copy-assign; released via `[ptr->vtable+0x10]` in destructor) |
| `+0x80` (byte) | flag; builder sets 1 (`0x0101` low byte) |
| `+0x81` (byte) | copied from `asset+0x59` in `0x144e13940` |
| `+0x88` / `+0x90` / `+0x94` | TArray<UObject*> of effect objects (ptr/count/cap); callback moves this array to `actor+0x378..0x384`; activation copies full package into `actor+0x2f0` |
| `+0x98` / `+0xa0` / `+0xa4` | second TArray (untouched by reject builder; zeroed by builder annotation; freed by destructor) |
| `+0xa8` (dword) / `+0xac` (qword, spans to `+0xb3`) | copied by move/copy-assign; zeroed by builder |

Cross-check with agent-18's `0x144e2ee00` builder: same `0xb8` package;
agent-18 builder writes word `+0x80=0x100` and stores
`BCS_RewardEffect_AcquireSoul` in `+0x88`, whereas this reject builder writes
`+0x80=1`, copies `asset+0x59` into `+0x81`, and stores
`BCS_RewardEffect_RunChobiScript` in `+0x88`.

### Actor side

* `actor+0x2a8` (byte): interact point key checked by `0x144e19a50`.
* `actor+0x2a9` (byte): nonzero requirement in the ByLose activation path.
* `actor+0x2f0..+0x3a7` (`0xb8`-byte package copy target in activation;
  effects TArray at `+0x378` = package `+0x88`).
* `actor+0x438`: target base for `0x144c97f10(actor+0x438, this, FName)` in
  activation when actor is `BCS_InteractObjectReward`.

### InteractPoint data asset (confirmed offsets; symbolic names not recovered)

* `+0x28` (byte): nonzero enable gate in lazy cache init.
* `+0x29` (byte): interact point key (also map key).
* `+0x30` (qword) → effect object `+0x60`.
* `+0x38..+0x47` (16 bytes) → effect object `+0x68..+0x77`.
* `+0x48..+0x57` (16-byte FText) → effect object `+0x78..+0x87`.
* `+0x58` (byte): reward-state filter enum in activation (`0` Win-only,
  `1` Lose-only, `2` both, other skipped). Symbolic enum names not recovered.
* `+0x59` (byte): copied into package `+0x81`.

## 8. Verification evidence

### Static probe (`tools/rev/p41_agent54_probe.py`)

`python tools\rev\p41_agent54_probe.py --no-write`:

* `exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064`
* `checks: total=247 passed=247 failed=0`
* Covers exe identity, pdata rows and terminal rets for 16 functions, call
  edges of wrapper/implementation/callback/builder/activation/lazy-init/
  copy-assign/destructor, vtable/ctor/dtor bytes, native-table slot, UFUNCTION
  and delegate name strings, 4 class getters and class sizes, TMap/TSet add
  strides, FindInteractObject and actor setter instruction bytes.

### Unicorn micro-emulator (`tools/rev/p41_agent54_emu.py`)

Maps the full shipping PE image at `0x140000000` (headers + section raw chunks,
BSS zero-filled) so the real vtable `0x14790c3e0` slot `+0x2e8` resolves to the
real gate function. Only the listed game bodies execute from original exe
bytes; engine helpers are explicit stubs whose calls are logged.

`python tools\rev\p41_agent54_emu.py --check`:

```text
PASS v01_gate_accessor: checks=2 failed=0
PASS v02_find_weak_entry: checks=3 failed=0
PASS v03_find_interact_object: checks=3 failed=0
PASS v04_impl_null_actor: checks=4 failed=0
PASS v05_impl_no_tracked_match: checks=3 failed=0
PASS v06_impl_append_and_bind: checks=9 failed=0
PASS v07_impl_dedup: checks=3 failed=0
PASS v08_impl_existing_handle: checks=3 failed=0
PASS v09_impl_no_world: checks=3 failed=0
PASS v10_wrapper_to_impl_path_a: checks=5 failed=0
PASS v11_builder_direct: checks=9 failed=0
PASS v12_callback_gate_false: checks=5 failed=0
PASS v13_callback_apply_effects: checks=10 failed=0
PASS v14_callback_map_miss: checks=3 failed=0
PASS v15_callback_weak_unresolved: checks=3 failed=0
PASS v16_pkg_copy_assign: checks=9 failed=0
PASS v17_pkg_destructor: checks=3 failed=0
vectors=17 checks_total=80 checks_passed=80 checks_failed=0
```

Notable assertions made by the vectors:

* `v06`: queue append (count 1), callable `0x28` alloc size, bind called once
  with dispatcher target, callable vtable `0x14756c100`, `+0x10` = `0x4242`,
  `+0x18` = weak subsystem, `+0x20` = `0x144e1cc10`, handle stored at
  `this+0x100`.
* `v07`/`v08`/`v09`: dedup suppresses append; existing handle suppresses
  bind; NULL world resolver leaves actor queued with handle 0.
* `v10`: wrapper path A resolves param via `0x1414d5550`, refcount 2→3,
  calls impl and queues actor + handle.
* `v11`/`v13`: builder word/flag, 8 FText ctors, effect object field copies,
  outer = actor, array count 1; callback gate true moves array into
  `actor+0x378..0x384`, frees old array, leaves package copy path absent.
* `v12`/`v14`/`v15`: gate false drains/frees queue and touches nothing else;
  empty map skips builder; unresolved weak entry skips.
* `v16`/`v17`: package move/copy-assign steals both arrays, moves 8 FTexts,
  copies flags/dword/qword tail, frees old pointers; destructor frees `+0x98`
  then `+0x88`.

During development the emulator caught and corrected three statements:
v06 initially compared the wrong `callable_0x18` label; v07 expected no
delegate creation without pinning `this+0x100` (impl still creates/binds when
handle is 0); v11 showed the builder returns `rdx` in `rax` and that
`out+0x80` is 1 with `out+0x81` overwritten by `asset+0x59` (not a preserved
word `0x0101`). All three were fixed in the test logic, not by disabling
checks.

### Stub boundaries in the emulator

The JSON `stub_boundaries` list records all 20 stubbed helper functions:
weak encode/resolve/compare (identity qword model), TArray grow, 16-byte stack
alloc header, realloc/free, free (`0x1411c4430`, logged no-op), world resolver
and dispatcher getter (vector-controlled), delegate bind (captures callable
fields, injects handle), FText ctor/copy/move, NewObject context/static class/
object create, stack cookie check, GC keep, UFUNCTION wrapper param resolution
helpers, `0x14149e3e0`, and `0x141168230` serial stub (`0x4242`).

## 9. Confirmed vs hypothesis vs blockers

**Confirmed (shipping exe bytes + probe checks, and for §5 emulated
real-body vectors):**

* All addresses, extents, instruction bytes, direct call edges, table slot,
  vtable slot, name strings and class getters listed in §2, §3 and §6–§7.
* Reject chain control flow and memory effects in §5 within stub boundaries:
  wrapper param resolution paths (path A emulated; path B statically decoded),
  actor null/tracked/dedup/queue/delegate logic, callback clear-drain-gate-
  map-build-move/free order, builder package/object field copies, package
  copy-assign/destructor behaviour, `actor+0x378` effects array overwrite.
* `0x144480680` returns 0 (`32 c0 c3`) and lazy-init skip branch is therefore
  not taken for each descriptor.

**Hypotheses / not recovered here:**

* Symbolic UPROPERTY names for asset offsets `+0x28/+0x29/+0x30..+0x59`,
  actor offsets `+0x2a8/+0x2a9/+0x2f0..+0x3a7/+0x438`, and subsystem tracked
  layout are not recovered; only offsets and branch logic are confirmed.
* Meaning of asset `byte[+0x58]` enum values is described only by the branch
  mapping (0 → Win path only, 1 → Lose path only, 2 → both, other skipped).
* Real weak-pointer serial/hash encoding and global validity table
  (`0x14891bb00`) are replaced by identity qwords in emulation; real
  encode/resolve/compare helpers are not executed in this slice.
* Engine helper semantics (`0x1444d9be0`, `0x142f07690`, `0x142fb0e70`,
  `0x141166460`, `0x141168230`, `0x1414ec840`, `0x1414fdda0`, `0x144c97f10`,
  `0x14114...` map iterator, etc.) are taken from call boundaries/stubs, not
  fully decoded.
* `0x144e16720`, `0x144e17e00`, `0x144e14100`, `0x144e13f10`,
  `0x144d19c10`, ctor/dtor are statically verified only (not executed in the
  emulator). Runtime asset registry contents and which cooked assets actually
  populate `this+0x108` are not verified here.
* The descriptive function names in this document are helper labels; the exe
  is stripped and only the native-table/string anchors in §3 are original
  symbol-adjacent names.

**Blockers:**

* None for the static/emulated slice.
* PS4 console / full runtime validation: **PENDING** (host Windows Unicorn
  micro-emulation only; no console hardware run in this task).
* `0x144e16720`/`0x144e17e00` real-body vectors would require stubbing more
  engine map/array/registry helpers; left to owner/integrator if needed.

## 10. Handoff notes for owner (agent-28 / agent-1 / agent-41 / agent-2)

* Add/correct dossier entries for `0x144e1a480` (impl, not just wrapper),
  `0x144e1cc10` (callback), `0x144e13940` (builder, real range to
  `0x144e13ad7`; `0x144e13ae0`/`0x144e13ca0` separate), `0x144e16720`
  (activation with ByLose/ByWin filter), `0x144e17e00` (lazy map init with
  `0x144480680` false-skip direction), `0x144e19a50`, `0x144e19ad0`,
  `0x144e14f80`, `0x144d12a60`, `0x144d19c10`, and vtable slot `+0x2e8` =
  `0x144af5f60`.
* Cross-reference agent-35 (InteractObjectReward native bodies) and agent-11
  (`RefreshSoulInteractPoints` at `0x144e1cf00`): no overlap with this slice.
* Agent-18's `0x144e2ee00` builder and this `0x144e13940` builder share the
  same `0xb8` package layout but differ in `+0x80/+0x81` and effect class
  (`AcquireSoul` vs `RunChobiScript`); keep both documented separately.
