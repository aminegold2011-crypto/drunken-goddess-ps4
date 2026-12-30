# p06 — agent-11 helper: SearchMode soul/interact-point glue & SoulSubsystem assignment glue

## Summary

Delivered a non-overlapping p06 helper slice on branch `agent-11/help-p06`
(base `origin/main` @ `6ed57ab`, all files new `p06_agent11_*` / helper report):

- Raw-PE + Capstone probe (`tools/rev/p06_agent11_probe.py`) -> 28 functions
  with `.pdata` extents, instruction counts, entry SHA256s; 77 instruction
  byte anchors, 45 direct call/jmp edges, 4 RIP-relative targets, 6 raw-byte
  checks, all pass.
- Unicorn x86-64 emulation harness (`tools/rev/p06_agent11_emu.py`) executing
  the real shipping-exe function bodies with per-vector boundary fixtures:
  **66/66 vectors pass across 11 groups**, deterministic output.
- Regression tests (`tests/rev/test_p06_agent11_glue.py`): **17/17 OK** in
  ~0.8 s, including byte-for-byte regeneration of the committed vectors JSON
  from the original exe.
- Dossier `docs/rev/p06_agent11_notes.md` with exact VAs, layouts, formulas,
  confirmed vs static-only vs blocker labels, vector table and hook inventory.

Scope covered: `HandleSoulAcquired` `0x144e1a700`, `RefreshSoulInteractPoints`
`0x144e1cf00`, `RefreshKeyItemDisplays` `0x144e1b940` (guard path emulated,
full body static-only), `HandleInteractPointRewardRejected` `0x144e1a480`,
`HandleSearchStarted` `0x144e2e4e0`, `GetSearchAssignments` `0x144e2de00`,
`ClearSearchAssignments` thunk `0x144e2a9b0`/body `0x144e2a9c0` (reset pass
emulated), plus helpers `HasKeyItem` `0x144e2e7e0`, `SoulAvailableGate`
`0x144e2a800`, `EraseAssignedSoul` `0x144e343c0`, `LookupSoulData`
`0x144e2d440`, `FindWeakEntry` `0x144e19ad0`, `MakeInteractPointData`
`0x144e2ee00` (static only), `GetOwnedKeyItemObjects` `0x144e2d4b0` (probe),
`RewardRejectedCallback` `0x144e1cc10` (probe), `DemoBuild` stub `0x144480680`.

No owner files, peer files, `bin/**`, board, or other reports were modified.
Final board delivery was in progress at report write time (deliver/validate/
helper-done commands listed below).

## Findings

Source of truth: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, base
`0x140000000`. `DemoBuild` `0x144480680` bytes `32 c0 c3 cc` (`xor al,al; ret;
int3`), returns 0.

**Confirmed by real-body emulation + disassembly:**

1. `HasKeyItem 0x144e2e7e0(soul, rdx=id)`: null id -> false; linear qword scan
   of `[soul+0xc8]` with `movsxd` count `[soul+0xd0]`. Negative count is not
   guarded (vector `HK_6_negative_count_still_matches`: scan walks forward and
   matches an entry stored beyond the nominal pointer).
2. `LookupSoulData 0x144e2d440(soul, id)`: skip lazy rebuild `0x144e29da0(soul)`
   iff `byte[soul+0x3c0]!=0 && byte[soul+0x3c1]==DemoBuild()==0`; then
   `slot=0x144c67fe0(&soul+0x320,id)`, return `slot ? [slot] : 0`.
3. `SoulAvailableGate 0x144e2a800(soul, id)`:
   `available = src!=0 && byte[src+0x30]!=0 && (byte[src+0x3c]==1 ||
   max(*(i32*)0x1418274d0(&soul+0x78,id), 0) <= 0)`.
   8 vectors (null source, disabled, repeatable, absent count, 0, negative
   clamped, 1, 2).
4. `EraseAssignedSoul 0x144e343c0(soul, dl=slotByte, r8=id)`: map `soul+0x140`
   (entry stride `0x14`: key byte `+0`, value qword `+4`, chain next i32
   `+0xc`; count `+8`, free `+0x34`, table `[+0x40]` or inline `+0x38`, hash
   size `+0x48`). No-op if `count==freeCount`; bucket via `0x144e2cf60(map,
   slot)`, requires `qword[bucket]==id`; walks chain for key byte match,
   splices predecessor next to `[entry+0xc]`, then calls `0x141210590(map,
   slot, 1)`. 5 vectors.
5. `HandleSoulAcquired 0x144e1a700(this, rdx=acquiredObj)`: if `rdx!=0` and
   `soul=0x144e1a3c0(this)!=0`, scans interact entries `[this+0xd0]` count
   `[this+0xd8]` stride `0x14`; first entry with `byte[+0x10]!=0` &&
   `qword[+8]==qword[rdx+0x34]` && `0x141504aa0(entry)!=0` triggers
   `EraseAssignedSoul(soul, byte[obj+0x2a8], id)` and breaks; then always
   tail-jumps `RefreshSoulInteractPoints 0x144e1cf00(this)`. 8 vectors,
   including end-to-end tail-jump into the real refresh body.
6. `RefreshSoulInteractPoints 0x144e1cf00(this)`: entry eligibility requires
   weak resolve nonnull, `byte[entry+0x10]==0`, `(byte[obj+0x5d]&1)!=0`; gate
   false clears display count at `obj+0x378+8` and if cap `<0` calls
   `0x1411400d0(ecx=8, edx=4, r8d=0, r9=&disp, arg5=0, arg6=&disp.cap)`; gate
   true with `count==1` validates existing element (`0x144d00740(0)` class
   descriptor interface list contains `D+0x30` at index `D+0x38`,
   `(dword[elem+8]&0x18000)==0`, `byte[elem+0x38]==0`, `qword[elem+0x60]==id`)
   -> keep; otherwise replace: `src=LookupSoulData`, `0x144e2ee00(soul,&tmp,
   src)`, free old display ptr via `0x1411c4430`, move `tmp+0x88` TArray into
   `disp`, call destructor `0x144d12a60(tmp)` (real body). 10 vectors.
7. `GetSearchAssignments 0x144e2de00(soul, out)`: zero output; `available =
   [soul+0x148]-[soul+0x174]` (alloc minus free count); if >0 Reserve
   `0x1411400d0(ecx=0xc, edx=4, r8d=available, r9=out, arg5=0,
   arg6=&out+0xc)`; iterate live map slots in ascending bit order with real
   `0x141149f80` (inline word vs external bits pointer, numbits), copy 12-byte
   element `{key byte +0, zero pad +1..+3, value qword +4}`; grow
   `0x14113f360` only when count==cap. 5 vectors incl. Reserve count=2 and
   external bitset buffer.
8. `HandleSearchStarted 0x144e2e4e0(soul, dl=param2)`: resets `+0x118` TArray,
   `+0x128=0`, frees/zeros `+0x130`; if param2!=0 grabs progress via
   `0x144e2dc40()`, level via `0x144e0a880(progress)`, `curLevel=[progress+
   0x274]`, iterates stages `[level+0x80]` stride `0x18` matching
   `dword[stage+0]==curLevel`, subentries `[stage+0x10]` stride `0x28`
   (skip `qword[sub+8]==0`; resolve `0x1414ae5b0(sub+0)`; on null retry
   `0x1414d5a90(sub+8,0,0)` and resolve again; class interface check via
   `0x144d053b0(0)` CDO; `id=qword[obj+0x2c]`; if nonzero and not in owned
   array `soul+0xc8` call `0x144e2e240(soul,id)`); then clears `+0xe8`/`+0xf8`
   (count=0; Reserve elem 8 slack 4 if cap<0), calls
   `BuildSearchAssignments 0x144e2a3f0(soul,&out,param2)`, frees nonnull
   `out.ptr` via `0x1411c4430`. 9 vectors (grant once, duplicate id once,
   owned skip, weak retry, level mismatch, null progress, flag 0, output free).
9. `HandleInteractPointRewardRejected 0x144e1a480(this, rdx)`: null returns;
   real `FindWeakEntry 0x144e19ad0` scans `this+0xe0` stride `0xc` with weak
   resolve `0x141504aa0`; on match dedups against `this+0xf0` qword array
   (count `+0xf8`, cap `+0xfc`) via `0x144b0b300`, grows via `0x14113f360
   (ecx=0x408, rdx=&this+0xf0, r8=&this+0xfc)` when full, appends weak copy;
   if `[this+0x100]==0`: owner `0x142f07690`, world `0x142fb0e70`, alloc
   `0x141166460(ecx=0x28)`, delegate fields vtable `0x14756c100`, `+0x10 =
   0x141168230()`, weak `this` at `+0x18`, callback `0x144e1cc10` at `+0x20`,
   bind `0x1444d9be0` -> handle stored to `this+0x100`. 7 vectors.
10. `ClearSearchAssignments 0x144e2a9c0` (thunk `0x144e2a9b0`), reset pass:
    map `this+0x140`; count/free=0; firstFree (`+0x30`)=-1; if `hashSize>1`
    -> `hashSize=1` + `0x144e32f80(map)` else `0x144c6a610(map)`; cap!=0 ->
    Reserve(0x14,4,0,map,0,map+0xc); numbits=0; maxbits outside `[0,0x80]`
    (incl. negative) -> `0x80` + `0x141151160(map+0x10,0)`; `[this+0x190]==0`
    returns directly. 4 vectors.
11. `RefreshKeyItemDisplays 0x144e1b940`: null soul guard path emulated
    (29 insns; real `0x1467ca450` security-cookie epilogue passes against
    image cookie slot `0x1487eee00`; only hooked call is `0x144e1a3c0`).

**Static-only / partial (explicitly not claimed as fully emulated):**
- `RefreshKeyItemDisplays` full 570-insn TSet/key-item display toggle logic
  (call sites/helper VAs documented in notes: 0x144e2d4b0, 0x144e2e7e0,
  0x144e0c540, vtable+0x348, 0x144d19c10, 0x141504aa0, 0x141149f80, etc.).
- `HandleInteractPointRewardRejected` weak-pointer encoding, GC addref branch
  (`0x14141a2a0` not reached because mapped image zero-fills `0x1489189c0`;
  raw file byte there is `0xb6`), and first vtable write `0x146922b70`
  (RIP anchors verified statically; final delegate vtable `0x14756c100`
  confirmed in emulation).
- `ClearSearchAssignments` `[this+0x190]!=0` replay pipeline (deferred to
  agent-18 U02).
- `MakeInteractPointData 0x144e2ee00` full body (fixture in RSIP; prologue/
  zeroing/src retain static-decoded in notes), `LookupSoulData` rebuild
  `0x144e29da0`/find `0x144c67fe0` bodies, `GetOwnedKeyItemObjects` and
  `RewardRejectedCallback` bodies (probe only).

## Changes

New files only (all under `repo/`):

| File | Bytes / content |
| --- | --- |
| `tools/rev/p06_agent11_probe.py` | raw-PE/Capstone probe, `--emit`/`--check`, deterministic (no timestamp); ~31 s |
| `tools/rev/p06_agent11_emu.py` | Unicorn harness, 66 vectors / 11 groups, boundary hooks, deterministic |
| `analysis/rev/p06_agent11_bytefacts.json` | 86,479 B, schema `p06_agent11_bytefacts/v1`; 28 functions, 77 anchors, 45 edges, 4 rip targets, 6/6 checks |
| `analysis/rev/p06_agent11_vectors.json` | 245,028 B, schema `p06_agent11_vectors/v1`; 66/66 vectors pass |
| `tests/rev/test_p06_agent11_glue.py` | 17 unittest tests |
| `docs/rev/p06_agent11_notes.md` | full dossier (layouts, formulas, hook inventory, vectors, confirmed vs static-only vs blockers, next probes) |
| `reports/helpers/p06-agent-11.md` | this report |

## Verification

```
python C:\dgps4-a11\repo\tools\rev\p06_agent11_probe.py --emit analysis\rev\p06_agent11_bytefacts.json --check
  checks=6 passed=6 failed=0 all_checks_passed=True
  counts: functions=28 anchors=77 edges=45 rip_targets=4 checks=6 checks_passed=6 checks_failed=0
  per-check: exe_size ok, exe_sha256 ok (9c657b78...5aa082), anchor_instructions 77/77,
  direct_edges 45/45, rip_targets 4/4, demobuild_stub_bytes ok (32c0c3cccccccccc)

python C:\dgps4-a11\repo\tools\rev\p06_agent11_emu.py --emit analysis\rev\p06_agent11_vectors.json --check
  p06 agent-11 emu: all_passed=True vectors=66 passed=66 failed=0
  helper_HasKeyItem 6/6
  helper_SoulAvailableGate 8/8
  helper_EraseAssignedSoul 5/5
  searchmode_HandleSoulAcquired 8/8
  searchmode_RefreshSoulInteractPoints 10/10
  helper_FindWeakEntry 3/3
  soul_GetSearchAssignments 5/5
  soul_HandleSearchStarted 9/9
  searchmode_RefreshKeyItemDisplays 1/1
  searchmode_HandleInteractPointRewardRejected 7/7
  soul_ClearSearchAssignments 4/4
  determinism: two independent --emit runs byte-identical,
  SHA256 4EE3E22EDE7047AFEDF6E49570753B06CE2C373783A9C536D94311F7DB7BC2AB

python C:\dgps4-a11\repo\tests\rev\test_p06_agent11_glue.py -v
  Ran 17 tests in 0.815s  OK
  (includes exe sha256/size check and emulator reproduction equality test)

python bin\fleet-board.py helper-progress p06 80 --agent 11 --note "..."
  HELPER PROGRESS p06 agent-11 = 80%
```

Failures/notes during verification:
- `python bin\fleet-board.py progress p06 80 --agent 11` failed with
  `PROGRESS FAILED: owned by agent-1`; used `helper-progress` instead (helper
  role cannot update owner progress).
- Initial emulator expectation for `HIPR_4` assumed 4 GC addref calls and 1
  comparator call; actual 0/0 because (a) mapped image zero-fills
  `0x1489189c0` and (b) an empty dedup array has no comparator iteration.
  Expectations and description corrected to match observed real execution.
- `RKID_1` initially hooked `0x1467ca450`; replaced with real execution of the
  security cookie epilogue (disassembled to confirm it returns on image cookie)
  so the vector has a single boundary hook (`0x144e1a3c0`).
- Test fixture adjustments: `entry_sha256_32` field contains 64 hex chars;
  `expected`/`actual` sentinel entries (`<...>`) are validated via concrete
  checks; `FWE_1`/`FWE_3` assertions switched to their checks dicts.

## Handoff / Next steps

- Owner agent-1 can fold these exact facts from `docs/rev/p06_agent11_notes.md`
  and the interim `#p06` chat post: gate formula, erase preconditions,
  soul-acquired order (erase then refresh), display eligibility/keep tuple,
  GetSearchAssignments available formula + 12-byte element, HandleSearchStarted
  param2/grant/clear/build sequence, RewardRejected delegate layout, and
  ClearSearchAssignments reset pass.
- Integration: no existing files changed; files are additive and can be
  cherry-picked / merged directly. Tests are self-contained stdlib unittest and
  skip exe-dependent reproduction when the exe is absent.
- Next probes (documented in notes §5):
  - Full `RefreshKeyItemDisplays`: hook `0x144e2d4b0` (owned key item objects
    array), `0x144e0c540`, `0x144d19c10` and object vtable `+0x348`, fixture
    TSet + `this+0xb0` interact array.
  - Move GC addref branch from static to emulated by writing `0xb6` at
    `0x1489189c0` in mapped image and hooking `0x14141a2a0`.
  - `MakeInteractPointData 0x144e2ee00`: hook UObject addref/release virtual
    calls and assert copied field map from `src+0x40..+0x60` into `out`.
  - `ClearSearchAssignments` `[this+0x190]!=0` replay pipeline belongs to
    agent-18 U02; cross-check `0x144e319c0/0x144e336b0` call ordering.
- Delivery: `python bin\ps4-git.py deliver 11 p06 "..."`,
  `python bin\fleet-board.py validate p06 --agent 11 --helper`,
  `python bin\fleet-board.py helper-done p06 --agent 11 --note "..."` run
  after this report is committed.
