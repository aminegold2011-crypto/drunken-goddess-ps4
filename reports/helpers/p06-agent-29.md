# p06 — Agent 29 helper: full-body Unicorn vectors + raw-PE byte facts

## Summary

HELPER slice for p06 agent-1 on branch `agent-29/help-p06` (base origin/main
`6ed57ab`). Delivered only new `p06_agent29_*` files covering the three
unclaimed p06 follow-ups from agent-11 notes §5:

1. `BCS_SoulSubsystem::MakeInteractPointData` `0x144e2ee00` (7 vectors)
2. `BCS_SearchModeSubsystem::HandleInteractPointRewardRejected` `0x144e1a480`
   (11 vectors)
3. `BCS_SearchModeSubsystem::RefreshKeyItemDisplays` `0x144e1b940`
   (11 vectors)

All vectors execute the complete target function bodies in Unicorn 2.1.4
against the shipping exe (sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151393064), including the real `__security_check_cookie` `0x1467ca450` for
MIPD and RKID and the real UE TSet/TSparseArray/TBitArray code for RKID.
Final result: **29/29 vectors PASS, 613/613 checks PASS; probe 30/30 checks
PASS; pytest 6/6 PASS**. No PS4/console or live-process claims are made.

## Findings

### Raw-PE facts (`tools/rev/p06_agent29_probe.py`, `analysis/rev/p06_agent29_bytefacts.json`)

* PE base `0x140000000`, SizeOfImage `0x93de000`, 8 sections, 458625 `.pdata`
  runtime-function entries.
* Extents from `.pdata` including contiguous `UNW_FLAG_CHAININFO` fragments:
  * MakeInteractPointData: 1 fragment, `[0x144e2ee00, 0x144e2f189)`,
    247 instructions, 18 direct calls, 17 indirect calls, 4 RIP refs.
  * RefreshKeyItemDisplays: 3 fragments `[0x144e1b940,0x144e1b978)`,
    `[0x144e1b978,0x144e1c188)`, `[0x144e1c188,0x144e1c1af)`,
    570 instructions, 27 direct calls, 2 indirect calls, 3 RIP refs.
  * HandleInteractPointRewardRejected: 3 fragments
    `[0x144e1a480,0x144e1a4aa)`, `[0x144e1a4aa,0x144e1a68b)`,
    `[0x144e1a68b,0x144e1a692)`, 135 instructions, 16 direct calls,
    1 indirect call, 7 RIP refs.
* RIP-relative constants/globals verified from raw bytes:
  * `0x144e2f0a1 -> 0x14697ba80` (`.rdata`, UTF-16 string starting
    `NewObject with empty name can't be used to create default subobjects...`).
  * `0x144e1b9c0 -> 0x148b00ef8` (global class pointer, `.data` virtual-only
    zero-fill slot).
  * `0x144e1a5b6 -> 0x146922b70` (initial delegate vtable),
    `0x144e1a5c9 -> 0x14756c100` (final delegate vtable),
    `0x144e1a613 -> 0x144e1cc10` (delegate callback).
  * Security cookie `0x1487eee00` referenced at `0x144e2ee17` and
    `0x144e1b952`.
* GC global byte `0x1489189c0` is `.data` rva `0x29189c0`, beyond raw data
  (`in_raw=false`) -> zero-fill initial 0. Only writer found:
  `0x14141ce66` inside `0x14141c990..0x14141cf4b`,
  `mov byte ptr [rip+0x74fbb54], al` (`88 05 54 bb 4f 07`), copying
  `byte[0x1489188cd]` read at `0x14141ce5b` (`0f b6 05 6b ba 4f 07`), also
  zero-fill. Vectors set `0x1489189c0=1` where the GC branch is exercised and
  restore 0.

### MakeInteractPointData `0x144e2ee00`

* `rcx=soul`, `rdx=out`, `r8=src`, return `rax=out`. Prologue runs 8×
  `0x1411e5940(out+0x10*i)`, writes `word[out+0x80]=0x0100`, zeros
  `out+0x88..+0xb3`, leaves `out+0x82..0x87` untouched.
* `src==0` returns out immediately after init/cookie (MIPD_1).
* 16-byte slots (qword ptr + dword id, dword copied with `mov eax`):
  `out+0x00 <- src+0x40`, `+0x10 <- src+0x50`, `+0x20 <- src+0x60`,
  `+0x30 <- src+0x80`, `+0x40 <- src+0x90`, `+0x50 <- src+0x40` (duplicate of
  slot 0), `+0x60 <- src+0x50 if 0x141205d30(src+0x70)!=0 else src+0x70`,
  `+0x70 <- src+0x60`. Pointer equality old==new short-circuits (no refcount);
  otherwise new gets virtual `[vt+8]` with `rcx=new` and old gets virtual
  `[vt+0x10]` with `rcx=old, rdx=&[rsp+0x20]`. Unconditionally the id dword is
  written.
* Writes `word[out+0x80]=0x0100` again; `dword[out+0xa8] =
  0x144e2d9e0(soul,src)` (coin); `qword[out+0xac] = qword[src+0x34]` SoulID
  unaligned, so `out+0xb0` becomes high dword of SoulID (confirmed).
* `0x1414ec840(soul, 0x14697ba80)`, `0x144d00740(0)->cdo`,
  `0x1414e9aa0(&[rsp+0x30], cdo)` factory struct init, `[rsp+0x38]=soul`,
  `0x1414fdda0(&[rsp+0x30])->rsi` new reward object. If factory
  `qword[struct+0x40]!=0`, virtual release `[vtable+0x10]` is invoked on
  `struct+0x50` (or pointer at `struct+0x68` if nonzero); vector MIPD_7
  observes one release with `rcx=struct+0x50`.
* `[rsi+0x60]=qword[src+0x34]`; GC byte check → `0x14141a2a0(rsi)`; append to
  TArray at `out+0x88` (grow `0x14113f360(ecx=0x808, rdx=out+0x88,
  r8=out+0x94)` when count==cap); GC byte check again → `0x14141a2a0(rsi)`;
  return out.
* Vectors MIPD_1..7: src null; selector true/false; all source pointers equal
  old (zero addref/release); GC off/on (2 addrefs new_obj); factory release +
  GC; unaligned SoulID overlap; bytes `+0x82..0x87` and `+0xb4..+0xff` remain
  `0xaa`.

### HandleInteractPointRewardRejected `0x144e1a480`

* `rcx=this`, `rdx=obj`, no cookie. `rdx==0` returns before pushes/calls
  (HIPR_0, 3 insns).
* `0x144e19ad0(this,obj)` runs REAL code: scans `this+0xe0` (count
  `dword[this+0xe8]`, stride 0xc) calling `0x141504aa0(entry)`; returns entry
  pointer only if resolved pointer == obj; 0 -> early return at `0x144e1a49d`
  (HIPR_0b: 2 resolver calls, no GC/append/delegate).
* Two separate guarded GC calls on obj: load `byte[0x1489189c0]`, if nonzero
  `0x14141a2a0(obj)`, reload byte, if nonzero `0x14141a2a0(obj)` again.
* Weak init `0x141502df0(&[rsp+0x68], &[rsp+0x70])` with `[rsp+0x68]=0`,
  `[rsp+0x70]=obj`; fixture handle obj=`0x2000000bb`, this=`0x3000000cc`.
* Dedupe scan of `this+0xf0` TArray (count `+0xf8`, cap `+0xfc`, qwords) via
  `0x144b0b300(elem,&weak)`; on match skip append. Otherwise grow if
  count==cap with `0x14113f360(ecx=0x408, rdx=&this+0xf0, r8=&this+0xfc)`,
  count++, store handle at `[ptr+old*8]`. Vectors HIPR_3/3b cover duplicate
  and spare-capacity append.
* Lazy delegate only if `qword[this+0x100]==0` and outer getter
  `0x142f07690(this)` nonzero: dispatcher `0x142fb0e70(outer)`, allocate 0x28
  via `0x141166460(0x28,&[rsp+0x20])`; block gets vtable1 `0x146922b70`,
  id from `0x141168230()` at `+0x10`, vtable2 `0x14756c100`, `+0x18` weak
  handle of `this` via `0x141502df0`, `+0x20` callback `0x144e1cc10`; GC
  addrefs on `this` twice (guarded, with a reload restoring `rbx=&this+0x100`)
  when GC byte is nonzero. `0x1444d9be0(rcx=dispatcher, rdx=&weak(obj),
  r8=&temp)` returns handle pointer; `[this+0x100]=*rax`. HIPR_4/5/7 cover
  full binding, existing delegate skip, and alloc-null path (still binds and
  stores handle, only 2 obj GC calls).
* Temp cleanup: if `dword[rsp+0x28]!=0` and temp ptr nonnull, call virtual
  `[ptr_vt+0]` (rcx=temp, rdx=0), `0x141179050(&temp,0,0,0x10)`, count=0; then
  if ptr nonnull `0x1411c4430(ptr)`. If count==0, jumps over vt0/`0x141179050`
  but still frees a nonnull ptr (HIPR_8). HIPR_6 covers count=1 full cleanup.

### RefreshKeyItemDisplays `0x144e1b940`

* `rcx=this`, cookie checked through real `0x1467ca450`. Soul from
  `0x144e1a3c0(this)`; null skips everything to cookie epilogue (RKID_1).
* Demo gate byte `[rsp+0x30] = DemoBuild(0x144480680) && classPresent(global
  0x148b00ef8 in soul+0xd8 array, count soul+0xe0) && 0x144e2e7e0(soul,class)==0`
  — **inverted** at `0x144e1b9df..0x144e1b9e6` (store 1 then `je` keeps 1 only
  for al==0; nonzero falls to `0x144e1b9e8` store 0). RKID_3/4/4b isolate every
  term.
* Real TSet at `rbp-0x50` initialized via `0x14113f800`/`0x141144e90`;
  pre-inserts fixed keys `0x10` (`0x144e1bac6`) and `0x11` (`0x144e1bd76`),
  entry = 0xc bytes: byte key +0, byte flag +1 (0), dword next +4 (-1).
* Owned items array from `0x144e2d4b0(soul,&[rsp+0x58])`: for each nonnull item
  with `byte[item+0x60]!=0`, key=byte[item+0x60]; find/insert TSet entry;
  only if `byte[entry+1]==0`, call `0x144e2e7e0(soul,qword[item+0x2c])` and
  store boolean at `byte[entry+1]`. Duplicate key items skip once flag==1;
  fixed keys 0x10/0x11 go through the same path (RKID_5/10). Item array freed
  via `0x1411c4430`.
* Display loop iterates TSet entries, `key=byte[entry]`, over `this+0xb0`
  displays (count `dword[this+0xb8]`): if GC byte nonzero and display nonnull
  `0x14141a2a0(display)` before the key compare (RKID_9: 2 fixed keys × 2
  displays = 4 calls); null or `byte[disp+0x2a8]!=key` skip. On match:
  `rax=0x144e1a2a0(this)`; forced if `byte[this+0x15a]!=0` OR gate byte!=0 OR
  (`rax!=0 && 0x144e0c540(rax)!=0`) OR owned flag `byte[entry+1]==0`
  (RKID_6/7). Forced: `[disp_vt+0x348](dl=1)` at `0x144e1c119`, then
  `0x144e1c11f xor dl,dl` -> final dl=0. Non-forced: `[disp_vt+0x348](dl=0)`
  at `0x144e1c0cb`, scan `this+0xe0` weak entries (count `+0xe8`, stride 0xc)
  via `0x141504aa0`; dl=1 iff resolved == display (RKID_8). If
  `(byte[disp+0x5d]&1) != dl` call `0x144d19c10(disp)` (RKID_5/8).
* Cleanup: free `qword[rbp-0x10]` (hash bucket allocation at set+0x40) via
  `0x1411c4430` if nonnull, then real TSet destructor `0x144d12910(&set)`
  (observed `0x1411400d0 -> 0x1411790a0(new_count=0, elem=0xc)` and hash
  element-size-4 realloc/free paths). RKID_5 grows hash buckets to `0x10`
  entries and frees them.

## Changes

All new files, no edits to existing repo files or other agents' work:

| File | Size | SHA256 |
|---|---|---|
| `tools/rev/p06_agent29_probe.py` | 23985 | `4d63bc7466ff820817db0eef9a2c26a37bd7f10d93676e756fb01b18bc6b021d` |
| `tools/rev/p06_agent29_emu.py` | 70571 | `f0751ba40f1db72c3fbfe2fbe392923857094a8a22d4da5547333e1529bf06f8` |
| `analysis/rev/p06_agent29_bytefacts.json` | 66736 | `53aa5c034e7a6520f26fa8f589e4b21c231435f10ddb5a639550cc790feb7ba1` |
| `analysis/rev/p06_agent29_vectors.json` | 326710 | `a3bb80c39a3aa13e591d2e9a6cd6686a4037afdc0991f8da371a9b8cdd0bad3f` |
| `tests/rev/test_p06_agent29.py` | 10285 | `6dad60d52668dc2edbc36a98682a2dea71528813a4963b8145abfa07d6dc985e` |
| `docs/rev/p06_agent29_notes.md` | 19011 | `f440cd16b35780db8a9df41ac55d32c889d68f234f9a89a41561c92574768ca7` |
| `reports/helpers/p06-agent-29.md` | this report | — |

## Verification

Tools: Python 3.12.10, unicorn 2.1.4, pefile 2024.8.26, capstone 5.0.7,
pytest 9.2.0. Exe sha256 verified on every tool/test run.

```powershell
cd C:\dgps4-a29\repo
python tools\rev\p06_agent29_probe.py --out analysis\rev\p06_agent29_bytefacts.json
# MakeInteractPointData            va=0x144e2ee00 end=0x144e2f189 insns=247 direct=18 indirect=17 rip_refs=4
# RefreshKeyItemDisplays           va=0x144e1b940 end=0x144e1c1af insns=570 direct=27 indirect=2 rip_refs=3
# HandleInteractPointRewardRejected va=0x144e1a480 end=0x144e1a692 insns=135 direct=16 indirect=1 rip_refs=7
# exe sha256=9c657b78... size=151393064 sections=8 pdata=458625
# gc_global 0x1489189c0 zero_fill=True writer=0x14141ce66 source=0x1489188cd
# checks=30 passed=30 failed=0

python tools\rev\p06_agent29_probe.py --check
# checks=30 passed=30 failed=0 (also exact-byte comparison against committed JSON)

python tools\rev\p06_agent29_emu.py --out analysis\rev\p06_agent29_vectors.json
# 29 PASS lines; vectors=29 passed=29 failed=0
# MIPD 7 vectors: 257 checks, 1629 insns
# HIPR 11 vectors: 202 checks, 1148 insns (incl. HIPR_8: 30 checks, 154 insns)
# RKID 11 vectors: 154 checks, 12863 insns
# totals: 29 vectors, 613 checks, 15640 insns, 384 hook calls, 148 events

python tools\rev\p06_agent29_emu.py --check --out <temp>
# vectors=29 passed=29 failed=0

python -m pytest tests\rev\test_p06_agent29.py -v
# 6 passed in 2.83s
```

Determinism: emulator run twice with `--quiet` to separate temp files produced
byte-identical 326710-byte output equal to the committed
`analysis/rev/p06_agent29_vectors.json`, sha256
`a3bb80c39a3aa13e591d2e9a6cd6686a4037afdc0991f8da371a9b8cdd0bad3f`. Probe
rebuild to a temp path is byte-identical to `p06_agent29_bytefacts.json`
(verified by pytest test 3 and repeated `--check`).

Failures encountered and resolved during bring-up (all fixed; no open failing
checks):

* Initially mis-identified `0x1411cfb60` as a byte quantizer; raw disassembly
  shows `FMemory::QuantizeSize(rcx=Size, rdx=Align)` returns a byte count
  (`mov rax,rdx; ret` on the null-backend path), so fixture returns `Size`.
* Fixed fixture signatures for `0x1411790a0` (TArray realloc: slot, align,
  new_count, elem_size) and `0x14113f360` (TArray grow: id, array, cap slot).
* Corrected RefreshKeyItemDisplays gate polarity after disassembly of
  `0x144e1b9df..0x144e1b9e6`: it sets 1 then keeps it only when
  `0x144e2e7e0` returns 0 (inverted).
* Corrected TSet hash-buffer location to `set+0x40` (4-byte elements) after
  `0x1411527e2`/`0x1411527f1` disassembly; test checks the realloc/free.
* Fixed JSON serialization of bytes values in Vector checks.
* Fixed expected immediate site `0x144e1a59c` (`mov ecx,0x28`) after probing
  HIPR (initial guess `0x144e1a5a5` was wrong), and corrected static indirect
  call counts (MIPD 17, HIPR 1) and section count (8).
* Added HIPR_8 to cover the count==0/non-null temp pointer edge discovered
  while reading `0x144e1a636..0x144e1a672`; baseline totals updated to 29
  vectors / 613 checks.

## Handoff / Next steps

* Owner agent-1 can fold `analysis/rev/p06_agent29_vectors.json` and
  `analysis/rev/p06_agent29_bytefacts.json` as verified reference vectors for
  search-mode / interact-point runtime behavior; the notes file documents
  every field offset, call argument, and branch condition with VA anchors.
* Remaining dynamic unknowns (explicitly not claimed): no live debugger trace;
  the exact engine semantics/type names of fixture-backed helpers
  (`0x1411e5940`, `0x1414e9aa0`, `0x1414fdda0`, `0x141502df0`, `0x141504aa0`,
  `0x1444d9be0`) and whether `0x1489188cd` is ever set to 1 before these
  functions run at runtime. Next probe: set a read/write watchpoint on
  `0x1489189c0`/`0x1489188cd` in a live Wine/Windows run, and capture a
  runtime trace of `0x144e2ee00`/`0x144e1b940` arguments to validate the fake
  vtable/handle fixtures.
* PS4/Orbis runtime verification remains PENDING; this slice is host Unicorn
  plus raw-PE evidence only.
