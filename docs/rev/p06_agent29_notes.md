# p06 Agent 29 — Full-body Unicorn vectors + raw-PE byte facts

Scope: three shipping-exe functions left as follow-up gaps in p06 agent-11
notes §5. All addresses are VAs in
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size 151393064, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

| Function | VA | Extent | Insns |
|---|---|---|---|
| `BCS_SoulSubsystem::MakeInteractPointData` (impl) | `0x144e2ee00` | `0x144e2f189` | 247 |
| `BCS_SearchModeSubsystem::RefreshKeyItemDisplays` (impl) | `0x144e1b940` | `0x144e1c1af` | 570 |
| `BCS_SearchModeSubsystem::HandleInteractPointRewardRejected` (impl) | `0x144e1a480` | `0x144e1a692` | 135 |

Deliverables (all new, `p06_agent29_*`):

* `tools/rev/p06_agent29_probe.py` -> `analysis/rev/p06_agent29_bytefacts.json`
  (raw PE facts, no emulator assumptions; `--check` re-probes and requires an
  exact byte match with the committed baseline, plus 30 explicit invariants).
* `tools/rev/p06_agent29_emu.py` -> `analysis/rev/p06_agent29_vectors.json`
  (Unicorn 2.1.4 full-body vectors; 29 vectors, 613 checks).
* `tests/rev/test_p06_agent29.py` (6 pytest tests covering both artifacts).

Non-overlap: agent-54 covers the reject-chain callback `0x144e1cc10`,
`0x144e22580` wrapper and RewardEffect package move/activation; agent-34 covers
the soul asset scalar/coin helpers. This slice covers exactly the three bodies
above and only the callee behavior needed to drive them.

## Raw-PE facts (`analysis/rev/p06_agent29_bytefacts.json`)

PE map: base `0x140000000`, SizeOfImage `0x93de000`, 8 sections, `.pdata`
directory contains 458625 runtime-function entries.

Split/unwind extents (pdata contiguous chained fragments, `UNW_FLAG_CHAININFO`
= 4):

* MakeInteractPointData: 1 fragment `[0x144e2ee00, 0x144e2f189)`.
* RefreshKeyItemDisplays: 3 fragments `[0x144e1b940, 0x144e1b978)`,
  `[0x144e1b978, 0x144e1c188)`, `[0x144e1c188, 0x144e1c1af)`.
* HandleInteractPointRewardRejected: 3 fragments
  `[0x144e1a480, 0x144e1a4aa)`, `[0x144e1a4aa, 0x144e1a68b)`,
  `[0x144e1a68b, 0x144e1a692)`.

Static call/reference counts (exact lists with sites are in the JSON):

| Function | direct calls | indirect calls | RIP refs |
|---|---|---|---|
| MakeInteractPointData | 18 | 17 | 4 |
| RefreshKeyItemDisplays | 27 | 2 | 3 |
| HandleInteractPointRewardRejected | 16 | 1 | 7 |

RIP-relative targets:

* MakeInteractPointData: `0x144e2ee17 -> 0x1487eee00` (security cookie),
  `0x144e2f0a1 -> 0x14697ba80` (`.rdata` UTF-16 literal, prefix
  `NewObject with empty name can't be used to create default subobjects...`),
  `0x144e2f10e` and `0x144e2f14a -> 0x1489189c0` (GC byte).
* RefreshKeyItemDisplays: `0x144e1b952 -> 0x1487eee00` (cookie),
  `0x144e1b9c0 -> 0x148b00ef8` (global class pointer), `0x144e1c050 ->
  0x1489189c0` (GC byte).
* HandleInteractPointRewardRejected: `0x144e1a4a3`, `0x144e1a4d1`,
  `0x144e1a5d3`, `0x144e1a5ef -> 0x1489189c0` (GC byte);
  `0x144e1a5b6 -> 0x146922b70` (initial delegate vtable);
  `0x144e1a5c9 -> 0x14756c100` (final delegate vtable);
  `0x144e1a613 -> 0x144e1cc10` (delegate callback).

GC global byte `0x1489189c0`:

* `.data` rva `0x29189c0`, beyond `.data` raw data (`in_raw=false`), so the
  image-initial value is zero (zero-fill).
* Only writer found: `0x14141ce66` in function `0x14141c990..0x14141cf4b`:
  `mov byte ptr [rip + 0x74fbb54], al` (`88 05 54 bb 4f 07`), target
  `0x1489189c0`.
* Value comes from `0x14141ce5b` in the same function:
  `movzx eax, byte ptr [rip + 0x74fba6b]` (`0f b6 05 6b ba 4f 07`), target
  `0x1489188cd`, also `.data` `in_raw=false` (zero-fill). So with untouched
  image bytes this GC addref check is off; vectors set `0x1489189c0=1` to
  execute the GC branch and restore 0 afterwards.

## MakeInteractPointData `0x144e2ee00`

Signature: `rcx=soul`, `rdx=out`, `r8=src`; returns `rax=out`. Stack cookie at
`0x1487eee00` is verified by the real `0x1467ca450` in every vector.

Pseudocode-recovered body:

1. Save `soul` at `[rsp+0x28]`; `rdi=out`, `rbx=src`, `rsi=0`.
2. Call `0x1411e5940` on `out + 0x10*i` for i=0..7 (8 calls). This is an
   external engine helper (fixture `init_obj` in vectors; it seeds each
   16-byte slot so the copy loop's old-pointer release is observable). The
   target itself only writes a qword pointer and a dword id per 16-byte slot.
3. `word[out+0x80] = 0x0100`; zero `qword[out+0x88]`, `qword[out+0x90]`
   (TArray ptr/count/cap), `qword[out+0x98]`, `qword[out+0xa0]`, `qword[out+0xa8]`,
   `dword[out+0xb0]`. Bytes `out+0x82..0x87` are never touched.
4. If `src == 0`: jump to epilogue and return `out`. (Vector MIPD_1.)
5. Copy 8 slots (each slot is qword ptr at `out+0x10*k`, dword id at
   `out+0x10*k+8`; source slot is qword ptr + dword id at a 0x10 stride):

   | out slot | source ptr / id | notes |
   |---|---|---|
   | `+0x00` / `+0x08` | `src+0x40` / `src+0x48` | |
   | `+0x10` / `+0x18` | `src+0x50` / `src+0x58` | |
   | `+0x20` / `+0x28` | `src+0x60` / `src+0x68` | |
   | `+0x30` / `+0x38` | `src+0x80` / `src+0x88` | |
   | `+0x40` / `+0x48` | `src+0x90` / `src+0x98` | |
   | `+0x50` / `+0x58` | `src+0x40` / `src+0x48` | duplicate of slot 0 |
   | `+0x60` / `+0x68` | `src+0x50` / `src+0x58` if `0x141205d30(src+0x70) != 0`, else `src+0x70` / `src+0x78` | selector at `0x144e2f004` |
   | `+0x70` / `+0x78` | `src+0x60` / `src+0x68` | |

   Per slot: compare current old ptr vs new ptr. If equal (`je` at
   `0x144e2eec2` etc.) skip completely (no refcount). Else store new ptr; if
   new non-null call virtual AddRef `[new_vtable+8]` with `rcx=new`; if old
   non-null call virtual Release `[old_vtable+0x10]` with `rcx=old`,
   `rdx=&[rsp+0x20]`. Ids are copied as 32-bit dwords regardless.
6. `word[out+0x80] = 0x0100` again (`0x144e2f08d`).
7. `dword[out+0xa8] = 0x144e2d9e0(soul, src)` (fixture returns coin; vector
   values 350, 0, 42, 999999, 1, 777).
8. `qword[out+0xac] = qword[src+0x34]` (unaligned SoulID; bytes `+0xac..+0xb3`,
   so `out+0xb0` ends as the high dword of SoulID; vector checks this).
9. `0x1414ec840(soul, 0x14697ba80)`; `0x144d00740(0) -> cdo`;
   `0x1414e9aa0(rcx=&[rsp+0x30], rdx=cdo)` initializes a stack factory/arg
   struct (fixture writes cdo at `+0`, id at `+8`, zeros rest); then
   `[rsp+0x38] = soul`; `0x1414fdda0(rcx=&[rsp+0x30]) -> rsi` (new reward
   object, fixture).
10. Factory cleanup branch: if `qword[rsp+0x70]` (`struct+0x40`) != 0, the
    target loads `rdx=qword[rsp+0x98]` (`struct+0x68`), selects
    `rcx=&[rsp+0x80]` (`struct+0x50`) unless `rdx != 0` in which case
    `rcx=rdx`, then calls `[qword[rcx]+0x10]` with `rcx` (virtual release).
    Vector MIPD_7 sets `struct+0x40=1`, `struct+0x50=fake vtable`,
    `struct+0x68=0` and observes one release call with `rcx=struct+0x50`.
11. `qword[rsi+0x60] = qword[src+0x34]` (reward object SoulID).
12. If GC byte `0x1489189c0 != 0`: `0x14141a2a0(rsi)`.
13. Append: `eax=count[out+0x90]`, `r8=&cap[out+0x94]`; if `count==cap` call
    `0x14113f360(ecx=0x808, rdx=&out+0x88, r8=&out+0x94)` (fixture honours
    grow capacity, returns old count). Then `count=old+1`,
    `qword[out+0x88.ptr + old*8] = rsi`.
14. If GC byte != 0 (reloaded at `0x144e2f14a`): `0x14141a2a0(rsi)`.
15. Return `rax=out`; real cookie check.

Vectors MIPD_1..MIPD_7 cover: `src==0`; selector true/false; all source pointers
equal old slots (zero AddRef/Release); GC off/on (2 addrefs of `new_obj`);
factory cleanup release + GC; unaligned SoulID overlap; grow call args
`0x808`, `out+0x88`, `out+0x94`; bytes `+0x82..+0x87` and `+0xb4..+0xff`
left unchanged from an `0xaa` fill.

## HandleInteractPointRewardRejected `0x144e1a480`

Signature: `rcx=this`, `rdx=obj` (rejected object); no stack cookie; no return
value used. Extent split into 3 unwind fragments.

1. `test rdx,rdx; je ret` at `0x144e1a480..0x144e1a483`: null object returns
   before any pushes/calls (vector HIPR_0, 3 insns, 0 hook calls).
2. `rax = 0x144e19ad0(this, obj)` runs REAL code: scans `this+0xe0` array
   (`count=dword[this+0xe8]`, stride `0xc`) calling `0x141504aa0(entry)`; if
   resolved pointer equals `obj`, returns that entry pointer, else 0.
   If 0 -> early return at `0x144e1a49d` (vector HIPR_0b: both entries map to
   null, 2 weak-getter fixture calls, no GC/append/delegate).
3. GC addref around weak-handle init:
   `al=byte[0x1489189c0]`; if nonzero call `0x14141a2a0(rbx=obj)` and reload
   the byte; if still nonzero call `0x14141a2a0(obj)` again. Two separate
   guarded calls at `0x144e1a4cc` and `0x144e1a4ec`.
4. `[rsp+0x70]=obj`, `[rsp+0x68]=0`;
   `0x141502df0(rcx=&[rsp+0x68], rdx=&[rsp+0x70])` weak-handle init (fixture
   maps object pointer to handle; vector map obj->`0x2000000bb`,
   this->`0x3000000cc`).
5. Dedupe scan of `this+0xf0` TArray (`count=dword[this+0xf8]`,
   `cap=dword[this+0xfc]`, 8-byte qwords): for each element call
   `0x144b0b300(elem, &weak)` (fixture compares handles). On a match the
   target computes index (`(elem-ptr)>>3`) and skips append (`!= -1` at
   `0x144e1a536`). Otherwise if `count==cap` call
   `0x14113f360(ecx=0x408, rdx=&this+0xf0, r8=&this+0xfc)`; `count++`; store
   qword handle at `[ptr + old*8]`.
6. Delegate lazily bound only when `qword[this+0x100] == 0`:
   * `0x142f07690(this)` (outer getter fixture; if 0 skip delegate).
   * `0x142fb0e70(outer) -> dispatcher` (`rbp`).
   * `0x141166460(ecx=0x28, rdx=&[rsp+0x20]) -> rsi` allocate 0x28-byte
     callable block (fixture; if 0 skips block init and jumps to bind call).
   * if nonzero:
     - write vtable1 `0x146922b70` at `[rsi]` (`0x144e1a5b6`);
     - `rax=0x141168230(); [rsi+0x10]=rax` (id fixture);
     - write vtable2 `0x14756c100` at `[rsi]` (`0x144e1a5c9`);
     - if GC byte != 0: `0x14141a2a0(this)` (reload at `0x144e1a5e4`
       restores `rbx=&this+0x100`);
     - `[rsi+0x18]=0`; `[rsp+0x68]=this`;
     - if GC byte != 0: `0x14141a2a0(this)` again;
     - `0x141502df0(rcx=rsi+0x18, rdx=&[rsp+0x68])` stores weak handle of
       `this` at `[rsi+0x18]`;
     - `[rsi+0x20]=0x144e1cc10` callback.
   * `0x1444d9be0(rcx=dispatcher, rdx=&[rsp+0x70], r8=&[rsp+0x20])` returns
     pointer to handle; `rax=[rax]; [this+0x100]=rax`.
     `rdx` points at the weak handle of the rejected `obj` (from step 4);
     `r8` points at the temp delegate struct `{ptr at +0x20, dword count at
     +0x28}`.
7. Delegate-temp cleanup:
   * `rcx=qword[rsp+0x20]`; if `dword[rsp+0x28] != 0` and `rcx != 0`: call
     virtual `[qword[rcx]+0]` with `rcx=temp, rdx=0`; then
     `0x141179050(rcx=&[rsp+0x20], edx=0, r8d=0, r9d=0x10)`; `count=0`.
   * If `dword[rsp+0x28] == 0`, jumps directly over the vtable call and
     `0x141179050` to `0x144e1a66d`.
   * At `0x144e1a66d`: if `qword[rsp+0x20] != 0`, call `0x1411c4430(ptr)`
     (so a count==0 non-null ptr is still freed without `vt0`/release —
     vector HIPR_8).
   * Epilogue restores regs and returns.

Vectors HIPR_0/0b/1/2/3/3b/4/5/6/7/8 cover: null object; rejected not found;
GC off/on append; duplicate skip (scan 2 elements) and non-duplicate append
with spare capacity; full delegate binding (4 GC addrefs = obj×2 + this×2,
vtable2/id/callback/weak-this handle, bind args); existing delegate skip;
temp cleanup with count=1 (vt0 + `0x141179050` + free); alloc-null path
(skips block init, GC(this) calls and second weak init, still binds and stores
handle); temp count=0 free-only path.

## RefreshKeyItemDisplays `0x144e1b940`

Signature: `rcx=this`; no return value. Real stack cookie at `0x1487eee00`
verified through `0x1467ca450` at `0x144e1c19d`; 3 unwind fragments.

1. `rax=0x144e1a3c0(this) -> soul`; saved at `[rbp-0x68]`; if null jump to
   epilogue `0x144e1c196` (skips TSet destructor because set uninitialized).
   Vector RKID_1: 29 insns, 0 hook calls.
2. Demo gate into `byte[rsp+0x30]`:
   * call `0x144480680()` (DemoBuild fixture). If 0 -> gate byte = 0.
   * if nonzero: scan `soul+0xd8` qword class array (`count=dword[soul+0xe0]`)
     against global class pointer `qword[0x148b00ef8]`. If absent -> gate 0.
   * if present: call `0x144e2e7e0(soul, class)`. Target stores
     `byte[rsp+0x30]=1` at `0x144e1b9df`, then `test al,al; je 0x144e1b9ed`
     keeps 1 only when the call returned 0; nonzero falls through
     `0x144e1b9e8: mov byte[rsp+0x30],0`. **Gate is inverted relative to the
     function name**: `DemoBuild && classPresent && predicate(soul,class)==0`.
     Vectors RKID_3/4/4b isolate each term (present+0 -> gate true;
     absent -> false; present+1 -> false).
3. Local TSet at `rbp-0x50` (real container code):
   * `0x14113f800(ecx=0xc, edx=4, r8d=1, r9=&set, [rsp+0x20]=&set+8,
     [rsp+0x28]=&set+0xc)` initializes element array (count at set+8, cap at
     set+0xc).
   * `0x141144e90(&[rbp-0x40], 1)` initializes the bit array.
   * Pre-insert fixed keys: key `0x10` (`mov word [entry],0x10;
     mov dword [entry+4],-1` at `0x144e1bac6..0x144e1bacb`, then
     `0x144e20640` at `0x144e1baf1`), key `0x11` (`0x141278800` lookup at
     `0x144e1bd67`, same writes at `0x144e1bd76`, then `0x144e20640` +
     `0x144e1d4d0`). Entry layout is 0xc bytes: byte key at +0, byte flag at
     +1 (0 initially), dword hash-chain/next at +4 (-1 default).
4. Owned key items:
   `0x144e2d4b0(soul, &[rsp+0x58])` yields TArray `{ptr,count,cap}`. For each
   nonnull item with `byte[item+0x60] != 0`:
   * `key = byte[item+0x60]` (byte key; 0 skipped).
   * Find key in TSet; if absent insert entry `{byte key, flag 0, next -1}`
     via `0x141278800` / `0x144e20640` / `0x144e1d4d0`.
   * If `byte[entry+1] == 0`: call
     `0x144e2e7e0(soul, qword[item+0x2c])`; result boolean (0/1) written to
     `byte[entry+1]` (if prior flag was nonzero, skip the lookup and keep 1;
     this is the per-key dedupe observed in RKID_5). Fixed keys 0x10/0x11 take
     part through the same path (RKID_10).
   * After loop free item-array ptr with `0x1411c4430` if nonnull.
5. Display refresh: iterate all TSet entries (real `0x141278800` /
   `0x141149f80` / bit-array iteration). For each entry, `key = byte[entry]`,
   and for each display object `rbx = qword[this+0xb0 + 8*i]` (`count =
   dword[this+0xb8]`):
   * if GC byte `0x1489189c0 != 0` and display nonnull: `0x14141a2a0(display)`
     at `0x144e1c064` (once per entry per nonnull display, before key match —
     vector RKID_9 observes 4 calls for 2 fixed keys × 2 displays).
   * null display or `byte[display+0x2a8] != key` -> next display.
   * match:
     - `rax = 0x144e1a2a0(this)` (interact object getter fixture);
     - forced branch if `byte[this+0x15a] != 0` OR `byte[rsp+0x30] != 0` OR
       (`rax != 0` && `0x144e0c540(rax) != 0`) OR `byte[entry+1] == 0`
       (owned flag false);
     - forced: call `[display_vtable+0x348](rcx=display, dl=1)` at
       `0x144e1c119`, then falls into `0x144e1c11f: xor dl,dl` -> final `dl=0`;
     - non-forced (owned + no force): call
       `[display_vtable+0x348](rcx=display, dl=0)` at `0x144e1c0cb`; scan
       `this+0xe0` weak entries (`count=dword[this+0xe8]`, stride 0xc) via
       `0x141504aa0(entry)`; if resolved pointer == display set `dl=1` else 0;
     - compare `(byte[display+0x5d] & 1) != dl`: if different call
       `0x144d19c10(display)` at `0x144e1c12e` (state-changed callback).
6. Cleanup: `qword[rbp-0x10]` (hash-bucket allocation pointer at set+0x40 if
   spilled out of inline storage) freed via `0x1411c4430` when nonnull
   (`0x144e1c188`); `0x144d12910(&rbp-0x50)` runs the REAL TSet destructor
   (observed to call `0x1411400d0 -> 0x1411790a0(new_count=0, elem=0xc)` to
   release element storage and expand/free hash table via `0x1411790a0` with
   elem size 4 at set+0x40). Then cookie check and return.

Vectors RKID_1..10 (11 with RKID_4b) cover all of the above: soul null;
DemoBuild off; gate true/absent/predicate-true; dedupe + callbacks + TSet
bucket growth/frees; force-show via interact object; `this+0x15a` short-circuit
(skips `0x144e0c540`); rejected weak entry setting final `dl=1` -> callback;
GC per-entry display addrefs (4 calls); fixed keys 0x10/0x11 participating in
owned lookups and displays.

## Fixtures vs real code (honesty boundary)

Real exe code executed by vectors:

* All instruction bytes of the three target functions (through their real
  prologues/epilogues, including real `__security_check_cookie` `0x1467ca450`
  for MIPD and RKID).
* `0x144e19ad0` (rejected-entry scan) is real.
* RefreshKeyItemDisplays TSet/TSparseArray/TBitArray bodies: `0x14113f800`,
  `0x141144e90`, `0x144e20640`, `0x144e1d4d0`, `0x141278800`, `0x141149f80`,
  `0x1411400d0`, `0x144d12910`, `0x141144990`, `0x141151160`, `0x1411522e0`
  (with only malloc/realloc/free/memcpy leaf calls intercepted at
  `0x1411cfb60`, `0x1411790a0`, `0x1411c4430`, `0x1467d6535/b`).

Hooked fixtures (engine/callee behavior replaced, arguments recorded):

* MIPD: `0x1411e5940` (slot init), `0x141205d30` (field predicate),
  `0x144e2d9e0` (coin), `0x1414ec840` (ensure/log helper),
  `0x144d00740` (CDO getter), `0x1414e9aa0` (factory struct init),
  `0x1414fdda0` (new reward object), `0x14113f360` (TArray grow),
  `0x14141a2a0` (GC addref), virtual slots `+8`/`+0x10` on fake vtables.
* HIPR: `0x141504aa0` (weak resolver), `0x141502df0` (weak-handle init),
  `0x144b0b300` (weak equality), `0x142f07690` (outer getter),
  `0x142fb0e70` (dispatcher), `0x141166460` (0x28 allocate),
  `0x141168230` (id getter), `0x1444d9be0` (bind), `0x141179050` (temp
  release), `0x1411c4430` (free), `0x14113f360` (TArray grow), `0x14141a2a0`
  (GC addref), virtual slot 0 on delegate temp.
* RKID: `0x144e1a3c0` (soul getter), `0x144480680` (DemoBuild),
  `0x144e2e7e0` (has-key predicate), `0x144e2d4b0` (owned key-item array),
  `0x144e1a2a0` (interact object), `0x144e0c540` (force-show predicate),
  `0x144d19c10` (state callback), `0x141504aa0` (weak resolver),
  `0x14141a2a0` (GC addref), `0x1411c4430`/`0x1411790a0`/`0x1411cfb60`/
  `0x1467d6535`/`0x1467d653b` (leaf allocator/memcpy), virtual `+0x348` toggle.

Not done / unresolved:

* No live-process breakpoint trace was captured; everything is static PE
  evidence plus host Unicorn emulation. PS4/Orbis hardware or runtime is
  PENDING (no console evidence).
* The semantics of fixture-backed engine helpers (`0x1411e5940`,
  `0x1414e9aa0`, `0x1414fdda0`, `0x141502df0`, `0x141504aa0`, `0x1444d9be0`,
  class/field names) are not renamed; only their call signatures, arguments,
  return usage, and read/write offsets are established by the target code and
  vectors.
* `0x1489189c0` GC byte initial state in the real loaded process depends on
  `0x14141c990` copying from `0x1489188cd`; whether either is set by config
  or runtime initialization before these calls was not dynamically traced.

## Reproduce

```powershell
python tools/rev/p06_agent29_probe.py --out analysis/rev/p06_agent29_bytefacts.json
python tools/rev/p06_agent29_probe.py --check
python tools/rev/p06_agent29_emu.py --out analysis/rev/p06_agent29_vectors.json
python tools/rev/p06_agent29_emu.py --check
python -m pytest tests/rev/test_p06_agent29.py -v
```
