# p06 agent-11 — SearchModeSubsystem soul/interact-point glue & SoulSubsystem assignment glue

Scope: non-overlapping p06 helper slice covering the SearchModeSubsystem outer
glue around soul acquisition / interact-point display refresh and the
SoulSubsystem search-start / assignment-export / assignment-clear glue.
Explicitly **out of scope** (owned by peers): U01 `Start`/`ResumeFromSave`/
`ForceEndSearch` (agent-27/34), U17/U16 (agent-34/47), `AcquireSoul` /
`BuildSearchAssignments` / draw RNG (agent-13), U02 residual assignment
finalize/entry-create/prev-apply/per-key update (agent-18), U08 targeting
(agent-12).

Source of truth: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- size 151,393,064 bytes
- sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- image base `0x140000000`

Artifacts (all new files on branch `agent-11/help-p06`):

| File | Purpose |
| --- | --- |
| `tools/rev/p06_agent11_probe.py` | Raw-PE + Capstone probe: function extents/instruction counts/entry SHA256, 77 instruction byte anchors, 45 direct call/jmp edges, 4 RIP-relative targets, 6 checks. Emits `analysis/rev/p06_agent11_bytefacts.json`. |
| `tools/rev/p06_agent11_emu.py` | Unicorn x86-64 harness executing the real exe bodies with per-vector boundary fixtures. 66 vectors / 11 groups, all pass. Emits `analysis/rev/p06_agent11_vectors.json`. |
| `analysis/rev/p06_agent11_bytefacts.json` | Probe output (28 functions, 77 anchors, 45 edges, 4 rip targets, 6/6 checks). |
| `analysis/rev/p06_agent11_vectors.json` | Emulator output (66/66 vectors pass; deterministic). |
| `tests/rev/test_p06_agent11_glue.py` | 17 regression tests (artifact schema/counts/checks, key vectors, deterministic emulator reproduction). |
| `docs/rev/p06_agent11_notes.md` | This dossier. |
| `reports/helpers/p06-agent-11.md` | Helper report. |

Reproduce:

```powershell
python tools\rev\p06_agent11_probe.py --emit analysis\rev\p06_agent11_bytefacts.json --check
python tools\rev\p06_agent11_emu.py --emit analysis\rev\p06_agent11_vectors.json --check
python tests\rev\test_p06_agent11_glue.py -v
```

## 1. Function table (probe-verified extents/hashes)

All 28 entries are in `p06_agent11_bytefacts.json`. Wrappers are native table
thunks (verify arg marshalling only); the impl/helper bodies are the semantics.

| Name | VA | Insns | Extent end |
| --- | --- | --- | --- |
| `searchmode_HandleSoulAcquired_impl` | `0x144e1a700` | 45 | `0x144e1a7ac` |
| `searchmode_HandleSoulAcquired_wrapper` | `0x144d22950` | 34 | `0x144d229d5` |
| `searchmode_RefreshSoulInteractPoints_impl` | `0x144e1cf00` | 116 | `0x144e1d0e7` |
| `searchmode_RefreshSoulInteractPoints_wrapper` | `0x144d26590` | 7 | (no pdata) |
| `searchmode_RefreshKeyItemDisplays_impl` | `0x144e1b940` | 570 | `0x144e1c1af` |
| `searchmode_RefreshKeyItemDisplays_wrapper` | `0x144d26570` | 7 | (no pdata) |
| `searchmode_HandleInteractPointRewardRejected_impl` | `0x144e1a480` | 135 | `0x144e1a692` |
| `searchmode_HandleInteractPointRewardRejected_wrapper` | `0x144d22580` | 34 | `0x144d22605` |
| `soul_HandleSearchStarted_impl` | `0x144e2e4e0` | 169 | `0x144e2e796` |
| `soul_HandleSearchStarted_wrapper` | `0x144d22860` | 35 | `0x144d228e7` |
| `soul_GetSearchAssignments_impl` | `0x144e2de00` | 182 | `0x144e2e06d` |
| `soul_GetSearchAssignments_wrapper` | `0x144d20bb0` | 35 | `0x144d20c2a` |
| `soul_ClearSearchAssignments_thunk` | `0x144e2a9b0` | 1 (`jmp 0x144e2a9c0`) | — |
| `soul_ClearSearchAssignments_body` | `0x144e2a9c0` | 470 | `0x144e2b057` |
| `soul_ClearSearchAssignments_wrapper` | `0x144d1d5d0` | 7 | (no pdata) |
| `soul_MakeInteractPointData_wrapper` | `0x144d244b0` | 109 | `0x144d24673` |
| `soul_HasKeyItem_wrapper` | `0x144d22d70` | 38 | `0x144d22e04` |
| `helper_get_soul_subsystem` | `0x144e1a3c0` | 49 | `0x144e1a45f` |
| `helper_get_progress_144e1a2a0` | `0x144e1a2a0` | 49 | `0x144e1a33f` |
| `helper_SoulAvailableGate` | `0x144e2a800` | 33 | `0x144e2a85e` |
| `helper_EraseAssignedSoul` | `0x144e343c0` | 65 | `0x144e344ad` |
| `helper_LookupSoulData` | `0x144e2d440` | 27 | `0x144e2d4ab` |
| `helper_MakeInteractPointData` | `0x144e2ee00` | 247 | `0x144e2f189` |
| `helper_HasKeyItem` | `0x144e2e7e0` | 17 | (no pdata) |
| `helper_GetOwnedKeyItemObjects` | `0x144e2d4b0` | 182 | `0x144e2d727` |
| `helper_FindWeakEntry` | `0x144e19ad0` | 31 | `0x144e19b3b` |
| `helper_RewardRejectedCallback` | `0x144e1cc10` | 179 | `0x144e1cef5` |
| `helper_DemoBuild_stub` | `0x144480680` | 2 | (no pdata) |

Probe checks (all pass): `exe_size`, `exe_sha256`, `anchor_instructions` (77/77),
`direct_edges` (45/45), `rip_targets` (4/4), `demobuild_stub_bytes`
(first 8 bytes `32c0c3cccccccccc` = `xor al, al; ret; int3...`).

## 2. Recovered semantics (confirmed by exe disassembly + emulation)

### 2.1 Shared data layouts

SearchModeSubsystem `this`:
- `+0xd0` interact-entry array pointer, `+0xd8` i32 count. Entry stride `0x14`:
  `+0x00` qword weak handle (passed to `0x141504aa0`), `+0x08` qword id,
  `+0x10` byte "assigned" flag.
- `+0xe0` rejected-interact-point weak array pointer, `+0xe8` count; entry
  stride `0x0c`, `+0x00` qword weak handle (only first 8 bytes read).
- `+0xf0` rejected-object weak/dedup array (TArray `{ptr u64, count i32, cap i32}`
  over 8-byte elements), `+0x100` qword delegate/listener handle.

SoulSubsystem `soul`:
- `+0x78` acquired-count map (looked up via `0x1418274d0(&soul+0x78, id)`).
- `+0xc8` owned key-item id array pointer (qword ids), `+0xd0` i32 count.
- `+0x140` search-assignment TMap (entry stride `0x14`: key byte `+0`, value
  qword `+4`, hash-chain next i32 `+0xc`; count `+8`, free count `+0x34`,
  hash table/inline `+0x40`/`+0x38`, hash size `+0x48`).
- `+0x190` qword pointer gating the U02 replay pipeline (null in our partial
  vectors; non-null pipeline deferred to agent-18), `+0x198` TSet stride `0xa8`,
  `+0x1f0` TSet stride `0x38`.
- `+0x320` soul-data lookup map (find helper `0x144c67fe0`), `+0x3c0` byte
  gating lazy rebuild, `+0x3c1` byte compared against `DemoBuild()`.

Interact object: `+0x34` qword soul id, `+0x2a8` byte slot/key, `+0x5d` byte
active flag (bit0), `+0x378` display TArray `{ptr +0, count i32 +8, cap i32 +0xc}`.

### 2.2 `HasKeyItem` helper — `0x144e2e7e0(rcx=soul, rdx=keyItemId)`

```
if rdx == 0: return false
ptr = [soul+0xc8]; end = ptr + movsxd([soul+0xd0])*8
if ptr == end: return false
scan qwords ptr..end: equal -> true
return false
```

Confirmed: null id short-circuits before touching the array; negative count is
not guarded (emulated vector `HK_6_negative_count_still_matches`: with count=-1
the signed end pointer lies below ptr and the scan walks forward, finding an id
stored after the nominal pointer). Confidence: **confirmed** (17 insns).

### 2.3 `LookupSoulData` — `0x144e2d440(rcx=soul, rdx=id)`

```
if byte[soul+0x3c0] != 0 and byte[soul+0x3c1] == DemoBuild() (0): skip rebuild
else: call 0x144e29da0(soul)   # lazy build/refresh of +0x320 map
slot = 0x144c67fe0(&soul+0x320, id)
return slot ? [slot] : 0
```

`DemoBuild` is the shipping stub `0x144480680` = `32 c0 c3 cc` (`xor al,al;ret`),
so with `+0x3c0 != 0` the rebuild is skipped iff `byte[soul+0x3c1] == 0`.
Rebuild body `0x144e29da0` and map find internals were not emulated (boundary
fixtures). Confidence: control flow **confirmed**, rebuild semantics static-only.

### 2.4 `SoulAvailableGate` — `0x144e2a800(rcx=soul, rdx=id)`

Returns `al`:

```
src = LookupSoulData(soul, id)            # 0x144e2d440
if src == 0: return false
if byte[src+0x30] == 0: return false      # enabled flag
if byte[src+0x3c] == 1: return true       # repeatable flag
p = 0x1418274d0(&soul+0x78, id)           # acquired-count map lookup
if p == 0: return true
n = *p (i32); if n < 0: n = 0             # cmovs clamp
return n <= 0
```

So gate is:

```
available(soul, id) =
    src != null
 && src.enabled (+0x30) != 0
 && ( src.repeatable (+0x3c) == 1
      || max(acquiredCount(id), 0) <= 0 )
```

Confirmed by 8 emulator vectors (null source, disabled, repeatable bypass,
absent count, zero, negative clamped, count 1 and 2 false).

### 2.5 `EraseAssignedSoul` — `0x144e343c0(rcx=soul, edx=slotByte, r8=id u64)`

Operates on map `M = soul+0x140`:

```
if [M+8] (count) == [M+0x34] (free count): return    # map empty/all free
slotp = 0x144e2cf60(M, slotByte)                     # bucket lookup -> entry or 0
if !slotp: return
if qword[slotp] != id: return                        # value mismatch
hash = (hashSize-1) & slotByte; tbl = [M+0x40] ? [M+0x40] : M+0x38
idx = tbl[hash]; if idx == -1: return
# walk chain from idx: find entry with key byte == slotByte
entry = [M] + idx*0x14
while byte[entry] != slotByte: idx = [entry+0xc]; if -1 return; entry = ...
# unlink: chainPrevPtr = &tbl[[entry+0x10]] or prior entry next; find predecessor whose next == idx
*prev_next = [entry+0xc]
call 0x141210590(M, slotByte, 1)                     # TMap remove callback/hash unlink
```

Confirmed by 5 emulator vectors (match unlinks bucket + calls `0x141210590`;
id mismatch, missing key, count==free count, empty map all no-op). Note the
emulated `0x141210590` is a boundary fixture that records args; the chain splice
itself executes in real exe code. Confidence: **confirmed** for lookup/match/
precondition/splice; the exact callback semantics of `0x141210590` are external.

### 2.6 `HandleSoulAcquired` — `0x144e1a700(rcx=this, rdx=acquiredSoulObj)`

```
if rdx == 0: goto tail
soul = get_soul_subsystem(this)           # 0x144e1a3c0
if soul == 0: goto tail
count = movsxd([this+0xd8]); ptr = [this+0xd0]
for entry = ptr; entry != ptr + count*0x14; entry += 0x14:
    if byte[entry+0x10] == 0: continue            # flag must be nonzero
    if qword[entry+8] != qword[rdx+0x34]: continue  # id must match acquired obj
    obj = 0x141504aa0(entry)                        # weak resolve
    if obj == 0: continue
    # FIRST match only (no continue after erase)
    EraseAssignedSoul(soul, byte[obj+0x2a8], qword[entry+8])   # 0x144e343c0
    break
tail:
    jmp RefreshSoulInteractPoints(this)    # 0x144e1cf00 tail-call
```

Confirmed by 8 vectors including `HSA_8_tail_refresh_end_to_end`, which enters
the real `HandleSoulAcquired`, executes the real `EraseAssignedSoul` body and
tail-jumps into the real `RefreshSoulInteractPoints` body in one emulation run.

### 2.7 `RefreshSoulInteractPoints` — `0x144e1cf00(rcx=this)`

```
if [this+0xd8] == 0: return
soul = get_soul_subsystem(this)          # 0x144e1a3c0
if soul == 0: return
for each entry stride 0x14:
    obj = 0x141504aa0(entry)             # weak resolve handle at entry+0
    if obj == 0: continue
    if byte[entry+0x10] != 0: continue   # flagged entries skipped
    if (byte[obj+0x5d] & 1) == 0: continue  # inactive skipped
    id = qword[entry+8]
    disp = obj+0x378                     # TArray {ptr, count, cap}
    if !SoulAvailableGate(soul, id):     # 0x144e2a800
        if disp.count != 0:
            disp.count = 0
            if disp.cap < 0:
                # free helper: Reserve(elem_size=8, slack=4, count=0, &disp, 0, &disp.cap)
                call 0x1411400d0(ecx=8, edx=4, r8d=0, r9=&disp, [rsp+20]=0, [rsp+28]=&disp.cap)
        continue
    # gate true:
    if disp.count == 1:
        elem = qword[disp.ptr]           # first element pointer
        keep = elem != 0
             && 0x144d00740(0) yields class descriptor D with
                D.interface_list (+0x10) contains D+0x30 at index [D+0x38] (checked as
                0x144d00740(0) == class default object; compare element interface list)
             && (dword[elem+8] & 0x18000) == 0
             && byte[elem+0x38] == 0
             && qword[elem+0x60] == id
        if keep: continue
    # create/replace path:
    src = LookupSoulData(soul, id)       # 0x144e2d440
    if src == 0: continue
    MakeInteractPointData(soul, out=&tmp, src)   # 0x144e2ee00 (real body; in the
                                                 # harness 0x144e2ee00 is a fixture
                                                 # stub returning a struct whose
                                                 # +0x88 TArray is non-empty)
    # move tmp's +0x88 TArray into disp:
    if old disp.ptr != 0: 0x1411c4430(old disp.ptr)   # free old buffer
    disp.ptr = tmp+0x88.ptr; tmp+0x88.ptr = 0
    disp.count = tmp+0x88.count; disp.cap = tmp+0x88.cap
    tmp+0x88.count = 0; tmp+0x88.cap = 0
    destructor(tmp)                      # 0x144d12a60 (real body runs)
```

Notes:
- The gate checks the early `count==1` validation branch against the real
  `0x144d00740` (returns class default object) with a fixture descriptor. The
  exact UObject interface-list validation is emulated at the fixture level:
  `elem[+0x10]` points to a descriptor struct with element-array `+0x30` /
  count `+0x38` and the class interface pointer `class+0x30` must be present at
  index `[descriptor+0x38]`. Confirmed keep vs replace vectors (7,8,9,10).
- When gate is false and `disp.cap` is negative, `0x1411400d0` is called; the
  harness records args and asserts cap passed but does not mutate cap
  (`RSIP_5` expects cap remains -1; model per the exe's inline arg setup, not
  the allocator body).
- 10 emulator vectors cover zero count, soul null, flagged/null/inactive skip,
  gate-false with cap>=0 and cap<0, gate-true empty create, count==1 valid keep,
  count==1 stale id replace, count==2 replace-without-validation, and second
  source lookup null abort.

### 2.8 `GetSearchAssignments` — `0x144e2de00(rcx=soul, rdx=out TArray)`

```
out = {0,0,0}
available = [soul+0x148] - [soul+0x174]    # alloc count - free count (i32)
if available > 0:
    Reserve(ecx=0xc, edx=4, r8d=available, r9=out, [rsp+20]=0, [rsp+28]=&out+0xc)
    # 0x1411400d0
iterate live bitset entries of map at soul+0x140 (real 0x141149f80 bit iterator):
    for each live slot index in ascending bit order:
        elem = &out[count] ; if count == out.cap: 0x14113f360(ecx=0xc|flags, rdx=&out, r8=&out.cap)
        0x144e275a0(elem)                 # zero 12-byte element
        elem.key = byte[entry]            # slot key byte
        elem.value(+4) = qword[entry+4]   # value payload
        count++
bitset iteration handles inline bitset word at map+0x10/+0x14 and external
buffer at map+0x20 (map+0x10 TBitArray layout: numbits +0x18, max +0x1c).
return out pointer in rax
```

Confirmed by 5 vectors (empty map zeroes stale output; alloc==free available=0
skips Reserve; one live entry; two live entries in slot order with Reserve
count=2; external bitset buffer). Entry struct is 12 bytes: key byte at +0,
zero padding +1..+3, value qword at +4. Boundary fixtures: `0x1411400d0`
(Reserve; records args), `0x14113f360` (grow), `0x144e275a0` element init (real
body? harness records/hooks), `0x141149f80` real bit iterator body executes.
Confidence: **confirmed** for iteration/copy/available formula/reserve args.

### 2.9 `HandleSearchStarted` — `0x144e2e4e0(rcx=soul, dl=flag)`

```
param2 = dl (saved as edi)
# reset TArray at soul+0x118 (count=0, if cap != 0 Reserve(elem 8, slack 4, count 0))
# set qword[soul+0x128] = 0
# reset TArray at soul+0x130: free ptr via 0x1411c4430 if nonnull, zero ptr/count/cap
if param2 != 0:
    progress = 0x144e2dc40()            # navigate/GetPlayerProgress fixture
    if progress != 0:
        level = 0x144e0a880(progress)   # current level data asset fixture
        if level != 0:
            curLevel = dword[progress+0x274]
            stages = [level+0x80], count = movsxd([level+0x88]), stride 0x18
            for stage in stages:
                if dword[stage+0] != curLevel: continue
                subs = [stage+0x10], count = movsxd([stage+8]), stride 0x28
                rbx = subs + 8  (entry+8 handle)
                for sub in subs (stride 0x28):
                    if qword[sub+8] == 0: continue
                    obj = 0x1414ae5b0(sub+0)   # weak resolve
                    if obj == 0:
                        if qword[sub+8] == 0: continue
                        retry 0x1414d5a90(sub+8, 0, 0)   # UC weak-ptr accessor
                        obj = 0x1414ae5b0(sub+0)
                    if obj == 0: continue
                    if DemoBuild() != 0: ... (stub returns 0; path not taken)
                    cdo = 0x144d053b0(0)              # class default object
                    # verify obj's interface list (+0x10) contains cdo+0x30
                    # at index [cdo+0x38] (same check shape as RSIP)
                    id = qword[obj+0x2c]              # key item id
                    if id != 0 and id not in soul+0xc8 owned array:
                        GrantKeyItem(soul, id)        # 0x144e2e240
# clear search assignment containers:
reset TArray soul+0xe8 (count=0; if cap <0 free via Reserve(elem 8, slack 4, 0))
reset TArray soul+0xf8 (count=0; if cap <0 free via Reserve(elem 8, slack 4, 0))
BuildSearchAssignments(soul, &out, param2)    # 0x144e2a3f0 (fixture)
if out.ptr != 0: 0x1411c4430(out.ptr)         # free build output
```

Confirmed by 9 vectors: param2=0 skips progress/asset/grant; progress null
skips level scan; stage level mismatch ignored; zero subentry handle skipped;
weak-resolve-null triggers one retry via `0x1414d5a90`; missing key item granted
exactly once; already-owned key item not granted (class check still runs);
duplicate id across two subentries granted once (with fixture modeling grant
appending id to owned array); non-null BuildSearchAssignments output ptr freed.
Confidence: **confirmed**; note demo-build branch is unreachable in shipping
(`DemoBuild()` stub = 0) — vectors took the `DemoBuild()==0` path.

### 2.10 `HandleInteractPointRewardRejected` — `0x144e1a480(rcx=this, rdx=rejectedObj)`

```
if rdx == 0: return
match = 0x144e19ad0(this, rdx)        # FindWeakEntry over this+0xe0 array (stride 0xc)
if match == 0: return
weak = 0x141502df0(rejectedObj)       # weak-ptr copy (fixture; 8-byte payload)
found = false
for i in 0..[this+0xf8):
    if 0x144b0b300(&arr[i], &weak): found = true; break   # comparator fixture
if !found:
    if [this+0xf8] == [this+0xfc]:
        old = 0x14113f360(ecx=0x408, rdx=&this+0xf0, r8=&this+0xfc)  # grow elem 8
        # old count returned; append at index old
    arr[count] = weak; count++
if qword[this+0x100] == 0:
    owner = 0x142f07690(this)
    if owner != 0:
        world = 0x142fb0e70(owner)
        if world != 0:
            obj = 0x141166460(ecx=0x28, rdx=&sp20)    # alloc 0x28 bytes
            *obj = 0x146922b70 (vtable A) / actual final vtable 0x14756c100 (see below)
            qword[obj+0x10] = 0x141168230()
            weakcopy this -> obj+0x18 (0x141502df0)
            qword[obj+0x20] = 0x144e1cc10 (callback)
            handle = 0x1444d9be0(rcx=world, rdx=&weakThis, r8=&sp20) -> *rax
            this+0x100 = handle
            # release/free temporaries (0x141179050 / 0x1411c4430) only if stack temps non-null
```

Observed details (confirmed by 7 vectors, 2 guard + 3 real-scan + 3 full paths):
- `0x144e19ad0` (FindWeakEntry) executes entirely in real exe code for the
  empty/mismatch/match cases: `this+0xe0` array, stride `0xc`, weak resolve
  `0x141504aa0`, returns pointer to matching entry or 0.
- Rejected array at `this+0xf0` has 8-byte elements, count `+0xf8`, cap `+0xfc`.
  Grow call uses `ecx=0x408` (low byte 8 = elem size), `rdx=&this+0xf0`,
  `r8=&this+0xfc`, returns old count; fixture allocates 4 slots minimum.
- Dedup loop skips grow when `this+0xf8 != this+0xfc`; comparator
  `0x144b0b300(a,b)` fixture returns 1 iff qword payloads equal.
- Delegate creation only when `this+0x100 == 0` and both owner and world getters
  return nonnull. On the `HIPR_4` full path the object allocated is 0x28 bytes:
  +0x00 vtable final value `0x14756c100` (RIP target anchor verified at
  `0x144e1a5d5` -> `0x14756c100`; a second vtable `0x146922b70` also written at
  an earlier offset per static decode), +0x10 `0x141168230()`, +0x18 weak copy
  of `this`, +0x20 callback `0x144e1cc10`; bind returns a cell whose value
  (`0xabcdef01` fixture) is stored to `this+0x100`.
- `this+0x100` nonnull skips owner/alloc/bind entirely; owner null skips
  world/alloc/bind and leaves `this+0x100` 0.
- GC addref `0x14141a2a0` was **not** reached in emulation because the mapped
  image zero-fills `0x1489189c0` (file byte `0xb6` lies beyond raw `.data`
  bytes); static decode confirms the branch exists when that global is nonzero.
  In the real running game the global is nonzero (static raw-byte check:
  `0x1489189c0 = 0xb6`), so live code likely takes the GC branch. This is the
  one flagged static-vs-image discrepancy.

Confidence: guards, FindWeakEntry scan, array append/grow args, dedup branch,
owner/world gating, delegate field layout, bind store: **confirmed** (real body
emulation with boundary fixtures); weak-pointer encoding and GC-addref branch:
static-only/hypothesis.

### 2.11 `RefreshKeyItemDisplays` — `0x144e1b940(rcx=this)` (570 insns)

Emulated guard path only (`RKID_1`): `get_soul_subsystem(this)` returns null ->
function falls to stack-cookie epilogue; real `__security_check_cookie`
`0x1467ca450` executes in exe against image cookie slot `0x1487eee00` and passes
(`rol rcx,0x10; test cx,0xffff; ret` — value is XOR of rsp with `[0x1487eee00]`,
so the epilogue path runs real security check). 29 instructions executed.

Static decode of the full body (not emulated; status **static-only**); call
sites observed in the 570-insn body:
1. `0x144e1b963: call 0x144e1a3c0` -> `soul = get_soul_subsystem(this)`; null ->
   cookie-check return (`0x1467ca450` at `0x144e1c19d`).
2. `0x144e1b9a0: call 0x144480680` -> `DemoBuild()` (returns 0 in shipping)
   gates the owned-object array scan.
3. `0x144e1b9da` and `0x144e1bee5: call 0x144e2e7e0` -> `HasKeyItem(soul, id)`
   used per key-item id.
4. `0x144e1bdc9: call 0x144e2d4b0` -> gathers owned key-item objects into an
   array; builds a TSet keyed by each key item's type byte/field and per-type
   presence flags, iterated with the real `0x141149f80` bit iterator
   (`0x144e1bd12`, `0x144e1c141`); growth/hash helpers `0x14113f800`,
   `0x141144e90`, `0x141278800`; other helpers `0x144e20640`, `0x144e1d4d0`,
   `0x1411790a0`.
5. Interact objects at `this+0xb0` (ptr) / `+0xb8` (count): each object weak
   handle is resolved via `0x141504aa0` (`0x144e1c0f3`), matched on slot byte
   `+0x2a8`, and toggled active through vtable `+0x348`
   (`0x144e1c0cb`, `0x144e1c119`), helper `0x144e0c540` (`0x144e1c0b2`),
   `0x144d19c10` (`0x144e1c12e`), `0x144e1a2a0` (`0x144e1c094`), and
   `0x14141a2a0` (`0x144e1c064`), with `this+0x15a` as a controlling field.
6. Cleanup calls `0x1411c4430` and `0x144d12910` before the cookie epilogue.
7. Full field-by-field pseudocode of this 570-insn body is intentionally left
   as static notes; the only runtime-verified fact is the null-soul guard and
   security-cookie epilogue. Next probe: hook `0x144e2d4b0`,
   `0x144e0c540`/`0x144d19c10` and the object vtable `+0x348` with a fixture
   TSet and a small `+0xb0` array.

### 2.12 `MakeInteractPointData` — `0x144e2ee00(rcx=soul, rdx=out, r8=src)`

Static decode (247 insns; used by RSIP replace path where it is a boundary
fixture returning the generated display TArray at out+0x88):
- Prologue computes stack cookie `[0x1487eee00] ^ rsp` stored `[rsp+0xb0]`.
- Calls `0x1411e5940` on `out+0x00, +0x10, +0x20, +0x30, +0x40, +0x50, +0x60,
  +0x70` (8 blocks of 0x10 bytes — likely FText/FString/weak/struct
  initialization).
- Sets `word[out+0x80] = 0x100`; zeroes TArray at `out+0x88` (`ptr=0, count=0,
  cap=0`), plus `+0x98/+0xa0/+0xa8 = 0`, `+0xb0 dword = 0`.
- If `src != 0`: copies/retains fields from `src`: qword `src+0x40` ->
  `out+0x00`, dword `src+0x48` -> `out+8`, qword `src+0x50` -> `out+0x10`,
  qword `src+0x60` -> `out+0x20`, ... with virtual addref/release (`vtable+8`
  addref, `vtable+0x10` release) on assigned/overwritten pointers.
- `out+0x88` is the resulting display TArray consumed by `RefreshSoulInteractPoints`.
- Full copy list of the remaining fields (`src+0x40`.. etc.) and the
  UObject virtual calls are **static-only**; no emulation vectors for this body.

### 2.13 `ClearSearchAssignments` — thunk `0x144e2a9b0` -> body `0x144e2a9c0`

Emulated reset pass with `this+0x190 == 0` (4 vectors); replay pipeline static.

Confirmed in emulation:
- Map is at `this+0x140`; count at `+8`, free count `+0x34`, hash size `+0x48`.
- `count = 0`, `freeCount = 0`, `firstFreeIndex (+0x30) = -1`.
- If `hashSize > 1`: skips `0x144c6a610`, sets `hashSize = 1` and calls
  `0x144e32f80(map)` after reset; if `hashSize <= 1`: calls `0x144c6a610(map)`.
- If `cap (+0xc) != 0`: calls Reserve `0x1411400d0(ecx=0x14, edx=4, r8d=0,
  r9=map, [rsp+20]=0, [rsp+28]=map+0xc)`.
- Bitset at `map+0x10`: `numbits (+0x28) = 0`; `maxbits (+0x2c)` outside
  `[0, 0x80]` (including negative) is clamped to `0x80` and triggers
  `0x141151160(map+0x10, 0)`; otherwise maxbits unchanged.
- If `[this+0x190] == 0`: returns directly (no tail-jump); `count/free/firstfree`
  cleared before return.

Static-only remainder (when `[this+0x190] != 0`; deferred to agent-18):
- releases `[this+0x190]` via `0x141402360`, zeros it, calls `0x144e319c0`,
  collects TSet `this+0x198` stride `0xa8` via `0x144c88440`, iterates TSet
  `this+0x1f0` stride `0x38` incrementing dword `+0x28` on matching
  `(r14d, esi)` pair, calls `0x144e336b0` per collected entry, frees temps
  (`0x1411dc6f0`/`0x1411c4430`), then tail-jumps `0x1414d0a20`.
- 4 emulator vectors cover default reset, hash>1 + cap!=0 + valid maxbits,
  maxbits>0x80 clamp, maxbits negative clamp.

## 3. Emulator harness design and boundary inventory

- `Emu` maps the whole PE image at its link base (headers + sections at raw
  offsets; zero-fill beyond raw data). A dedicated stack region holds arguments
  and a return sentinel; a fake return address is pushed and execution stops
  when RIP reaches the sentinel.
- External helper calls are intercepted at function entry by address hooks.
  Hook ABI shim: pop return address from `[rsp]`, set `RAX` (hook return value),
  `RSP += 8`, `RIP = return address`. Hooks record their invocation args into
  the vector's `hook_calls` and `hook_call_counts`.
- On the three static-only functions, hooks intercept selected callees at the
  boundary; the function body itself executes unmodified.
- Determinism: outputs contain no timestamps; two consecutive runs produce
  byte-identical `p06_agent11_vectors.json` (SHA256
  `4EE3E22EDE7047AFEDF6E49570753B06CE2C373783A9C536D94311F7DB7BC2AB`).

Hook inventory used across vectors (address -> role):

| VA | Role | Used in groups |
| --- | --- | --- |
| `0x144e1a3c0` | `get_soul_subsystem` fixture (soul pointer or 0) | HSA, RSIP, RKID |
| `0x141504aa0` | weak-ptr resolve fixture (entry/weak handle -> object) | HSA, RSIP, FWE, HIPR |
| `0x141210590` | TMap remove callback fixture (records args; chain splice real) | HSA, ERASE |
| `0x144e1cf00` | tail-call boundary for `RefreshSoulInteractPoints` (HSA-only vectors) | HSA |
| `0x144e2d440` | `LookupSoulData` fixture (soul data record) | RSIP, GATE, HSA_8 |
| `0x1418274d0` | acquired-count map lookup fixture | GATE, RSIP, HSA_8 |
| `0x144e2ee00` | `MakeInteractPointData` fixture returning generated TArray at +0x88 | RSIP |
| `0x144d00740` | class descriptor fixture for count==1 validation | RSIP |
| `0x1411c4430` | free helper fixture (records ptr) | RSIP, HSS, HIPR(stub) |
| `0x1411400d0` | TArray Reserve/clear fixture (records args, does not mutate cap) | RSIP_5, GSA, HSS, CLR |
| `0x14113f360` | TArray grow fixture (elem size low byte of ecx) | GSA, HIPR |
| `0x144d12a60` | destructor: real body executes on zeroed struct | RSIP |
| `0x141149f80` | TBitArray bit iterator: real body executes | GSA |
| `0x144e275a0` | 12-byte element init | GSA |
| `0x144e2dc40` | progress getter fixture | HSS |
| `0x144e0a880` | level data asset getter fixture | HSS |
| `0x1414ae5b0` | weak-ptr/interface resolve fixture | HSS |
| `0x1414d5a90` | UC weak-ptr retry accessor fixture | HSS |
| `0x144d053b0` | class default object getter fixture | HSS |
| `0x144e2e240` | `GrantKeyItem` fixture (can append id to owned array) | HSS |
| `0x144e2a3f0` | `BuildSearchAssignments` fixture | HSS |
| `0x144e2cf60` | bucket lookup: real body executes inside ERASE | ERASE |
| `0x144e19ad0` | FindWeakEntry: real body executes inside HIPR | HIPR |
| `0x144c6a610` | TSet hash cleanup fixture | CLR |
| `0x141151160` | bit-array repair fixture | CLR |
| `0x144e32f80` | TSet post-clear rebuild fixture | CLR |
| `0x14141a2a0` | GC addref no-op fixture (not reached in emulation) | HIPR |
| `0x141502df0` | weak-ptr copy fixture (copies qword payload) | HIPR |
| `0x144b0b300` | weak comparator fixture (qword equality) | HIPR |
| `0x142f07690` / `0x142fb0e70` | owner / world getter fixtures | HIPR |
| `0x141166460` | alloc 0x28 fixture | HIPR |
| `0x141168230` | delegate runtime helper fixture | HIPR |
| `0x1444d9be0` | delegate bind fixture returning cell with handle | HIPR |
| `0x141179050` | release fixture | HIPR (not reached) |

Note: `0x1467ca450` (`__security_check_cookie`) is **not** hooked; it executes
in exe for `RKID_1`.

## 4. Vector groups (66 total, all pass)

| Group | Vectors | Coverage |
| --- | --- | --- |
| `helper_HasKeyItem` | 6 | found 2nd slot, absent, null id, empty list, null id w/ entry, negative count |
| `helper_SoulAvailableGate` | 8 | null source, disabled, repeatable, absent/0/negative/1/2 count |
| `helper_EraseAssignedSoul` | 5 | match unlink, id mismatch, missing key, count==free, empty map |
| `searchmode_HandleSoulAcquired` | 8 | null obj, match erase, flag 0, id mismatch, weak null, soul null, 3-entry single match, tail-refresh end-to-end |
| `searchmode_RefreshSoulInteractPoints` | 10 | zero count, soul null, skip variants, gate false (cap>=0 / cap<0), gate true empty create, valid keep, stale id replace, count=2 replace, null source abort |
| `helper_FindWeakEntry` | 3 | match 2nd entry, no match, empty array |
| `soul_GetSearchAssignments` | 5 | empty map, all free, one live, two live slot order + Reserve(count=2), external bitset |
| `soul_HandleSearchStarted` | 9 | flag 0 clears+builds, progress null, level mismatch, handle zero, weak retry, key grant, owned skip, duplicate id once, build output freed |
| `searchmode_RefreshKeyItemDisplays` | 1 | soul null -> real cookie epilogue return |
| `searchmode_HandleInteractPointRewardRejected` | 7 | null rejected, not in +0xe0, weak mismatch, append+delegate, existing match skip, spare capacity append, owner null skip delegate |
| `soul_ClearSearchAssignments` | 4 | default reset, hash>1+cap+maxbits valid, maxbits>0x80 clamp, maxbits negative clamp |

## 5. Confirmed vs hypothesis vs blockers

Confirmed (real exe body execution + static cross-check):
- All formulas and layouts in 2.2–2.10 and 2.13 reset pass.
- `HandleSoulAcquired` first-match scan, `EraseAssignedSoul` call args, tail-jump.
- `RefreshSoulInteractPoints` eligibility, gate, keep/replace, move TArray, free.
- `GetSearchAssignments` available formula, Reserve args, slot-order copy.
- `HandleSearchStarted` key-item grant scan/dedup and container clears + build call.
- `FindWeakEntry` real-body scan; `HandleInteractPointRewardRejected` append +
  delegate creation structure.
- `HandleInteractPointRewardRejected` guard behavior and `ClearSearchAssignments`
  reset pass.
- `__security_check_cookie` epilogue on `RefreshKeyItemDisplays` null-soul path.

Static-only / partial (must not be claimed as fully emulated):
- `RefreshKeyItemDisplays` beyond the null-soul guard (full 570-insn TSet/key
  item display toggle logic).
- `HandleInteractPointRewardRejected`: weak-pointer encoding/copy semantics and
  GC addref branch (`0x14141a2a0`) — in the emulator the mapped image zeroes
  `0x1489189c0` (beyond raw data) so branch not taken; file byte is `0xb6`.
  Vtable init sequence `0x146922b70` vs `0x14756c100` (final delegate vtable
  confirmed `0x14756c100`).
- `ClearSearchAssignments` `[this+0x190] != 0` replay pipeline (deferred to
  agent-18's U02 work).
- `MakeInteractPointData` `0x144e2ee00` full body (fixture returns struct in
  RSIP vectors; only prologue/zeroing/src retain static-decoded).
- `LookupSoulData` lazy rebuild `0x144e29da0` and map find `0x144c67fe0` bodies.
- `RefreshSoulInteractPoints` UObject interface-list validation details beyond
  the fixture class descriptor model, and `0x144d00740` body.
- `GetOwnedKeyItemObjects` `0x144e2d4b0`, `RewardRejectedCallback` `0x144e1cc10`
  bodies (in probe for static facts only; not emulated).

Blockers / unblock steps:
- None hard. For full `RefreshKeyItemDisplays`, a follow-up harness should hook
  `0x144e2d4b0` (returns owned key item object array), `0x144e0c540`,
  `0x144d19c10`, and model a two-entry TSet + `this+0xb0` interact array.
- For `MakeInteractPointData`, hook the four vtable-based UObject addref/release
  call sites and assert the copied field map; source record layout can reuse
  the `LookupSoulData` fixture (`src` with `+0x40..+0x60` fields).
- For GC branch, map the `.data` zero-fill page with the real byte `0xb6` at
  `0x1489189c0` in the emulator (or write it before `HIPR_4`) and add a hook
  for `0x14141a2a0`; this should move the GC-addref path from static to emulated.

## 6. Integration notes for p06 owner (agent-1)

- `search_rules_recovered`/oracle can take these exact pieces:
  - soul availability gate formula (2.4)
  - erase-assignment precondition (`count != freeCount`, key/id match) (2.5)
  - soul-acquired flow ordering: erase matching slot then refresh displays (2.6)
  - interact display refresh eligibility tuple + keep condition
    (`count==1 && elem != null && interface-list ok && (flags & 0x18000)==0 &&
    byte[elem+0x38]==0 && qword[elem+0x60]==id`) (2.7)
  - `GetSearchAssignments` available = `[soul+0x148] - [soul+0x174]`, 12-byte
    output element `{key byte, pad[3], value qword}`, Reserve(elem 0xc, slack 4,
    count available) (2.8)
  - `HandleSearchStarted` param2 semantics + current-level key-item grant dedup
    + clears + `BuildSearchAssignments(this,out,param2)` (2.9)
- No owner files or peer files were modified.

## 7. Exact commands and results

```text
python tools\rev\p06_agent11_probe.py --emit analysis\rev\p06_agent11_bytefacts.json --check
  -> checks=6 passed=6 failed=0 all_checks_passed=True
     functions=28 anchors=77 edges=45 rip_targets=4

python tools\rev\p06_agent11_emu.py --emit analysis\rev\p06_agent11_vectors.json --check
  -> p06 agent-11 emu: all_passed=True vectors=66 passed=66 failed=0
     (11 groups, see table above)

python tests\rev\test_p06_agent11_glue.py -v
  -> Ran 17 tests in ~0.8s  OK
```
