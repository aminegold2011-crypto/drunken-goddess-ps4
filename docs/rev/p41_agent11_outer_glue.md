# p41 / agent-11 — SearchMode/Soul outer glue (real-body vectors and raw-PE bytefacts)

Scope: the outer `SearchModeSubsystem` / `BCS_SoulSubsystem` glue around search
assignments, soul acquisition, interact-point display refresh and search-start
key-item grants. Everything below is derived from the original Windows UE 5.8
shipping binary only; no iOS-port material is used. Raw binary bytes and game
assets are never committed.

Source of truth:

- `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- Size: `151,393,064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000`

Deliverables:

| File | Purpose |
| --- | --- |
| `tools/rev/p41_agent11_probe.py` | Self-contained raw-PE (`pefile` + `capstone`) probe: function extents, sha256, 95 instruction anchors, 58 direct edges, 2 RIP-relative targets, 6 checks |
| `analysis/rev/p41_agent11_bytefacts.json` | Probe output (`all_checks_passed=true`, 20 functions) |
| `tools/rev/p41_agent11_emu.py` | Unicorn 2.1.4 real-body x86-64 emulator with per-vector boundary fixtures (58 vectors in 9 groups) |
| `analysis/rev/p41_agent11_vectors.json` | Emulator output (`all_passed=true`, 58/58 passed, 0 failed) |
| `tests/rev/test_p41_agent11_outer_glue.py` | 20 regression tests: artifact schema/counts/hashes, reproducibility, anchor/edge/vector spot checks, and probe/emu re-run comparisons |

## Function table

Extents are the true function extents from `.pdata` where available (end VA),
otherwise the decoded end of a terminal-jump function. `impl` = real body,
`wrapper` = UE Blueprint/reflection thunk, `helper` = internal leaf/helper.

| Function | VA | Kind | Insns | Decoded end | Entry sha256 (32 B) |
| --- | --- | --- | ---: | --- | --- |
| `SearchModeSubsystem::HandleSoulAcquired` | `0x144e1a700` | impl | 45 | `0x144e1a7ac` | `590983b5dae9679f…` |
| `HandleSoulAcquired` wrapper | `0x144d22950` | wrapper | 34 | `0x144d229d5` | `29b298bdec850770…` |
| `SearchModeSubsystem::RefreshSoulInteractPoints` | `0x144e1cf00` | impl | 116 | `0x144e1d0e7` | `061c57218b57ac9c…` |
| `RefreshSoulInteractPoints` wrapper | `0x144d26590` | wrapper | 7 | `0x144d265aa` | `917dd3de390e19fe…` |
| `BCS_SoulSubsystem::HandleSearchStarted` | `0x144e2e4e0` | impl | 169 | `0x144e2e796` | `65fe672dafc717ac…` |
| `HandleSearchStarted` wrapper | `0x144d22860` | wrapper | 35 | `0x144d228e7` | `201d44fafe75264f…` |
| `BCS_SoulSubsystem::GetSearchAssignments` | `0x144e2de00` | impl | 182 | `0x144e2e06d` | `5db115aca707c2b3…` |
| `GetSearchAssignments` wrapper | `0x144d20bb0` | wrapper | 35 | `0x144d20c2a` | `003c4ee02747a9c6…` |
| `ClearSearchAssignments` thunk | `0x144e2a9b0` | thunk | 1 | `0x144e2a9b5` | `fa2ab488436b9ec4…` |
| `BCS_SoulSubsystem::ClearSearchAssignments` | `0x144e2a9c0` | impl | 470 | `0x144e2b057` | `2cffc3eecb34c631…` |
| `ClearSearchAssignments` wrapper | `0x144d1d5d0` | wrapper | 7 | `0x144d1d5ea` | `dec09e38d48785e3…` |
| `BCS_SoulSubsystem::FindSoulByID` / `LookupSoulData` | `0x144e2d440` | impl | 27 | `0x144e2d4ab` | `b84f28f7b078e614…` |
| `FindSoulByID` wrapper | `0x144d1e090` | wrapper | 38 | `0x144d1e125` | `f56ca6c4acd8b931…` |
| `RebuildSoulDataMaps` | `0x144e29da0` | helper | 411 | `0x144e2a3eb` | `123c428188cdf90e…` |
| `get_soul_subsystem` | `0x144e1a3c0` | helper | 49 | `0x144e1a45f` | `c495f4af68ff70a8…` |
| `get_progress_subsystem` | `0x144e1a2a0` | helper | 49 | `0x144e1a37f` | `46a630813f3572b5…` |
| `SoulAvailableGate` | `0x144e2a800` | helper | 33 | `0x144e2a85e` | `2072ef19069a0578…` |
| `EraseAssignedSoul` | `0x144e343c0` | helper | 65 | `0x144e344ad` | `741bb320a8a98a77…` |
| `MakeInteractPointData` | `0x144e2ee00` | impl | 247 | `0x144e2f189` | `e75b142572b4ba9e…` |
| `DemoBuild` | `0x144480680` | helper | 2 | `0x144480683` | `05f2a80f50509af6…` |

`DemoBuild` is `32 c0 c3 cc cc cc cc cc cc` (`xor al, al; ret; int3*7`): it
returns `false` in this shipping build (first 8 bytes checked by the probe).

## Confirmed real-body semantics

### `SoulAvailableGate` — `0x144e2a800(rcx=soul, rdx=id) -> al`

1. `src = LookupSoulData(soul, id)` (`0x144e2d440`). Null -> return `false`.
2. `byte[src+0x30] == 0` (disabled) -> `false`, even if repeatable.
3. `byte[src+0x3c] == 1` (repeatable/ignore-count) -> `true` without consulting
   the count map.
4. `cell = 0x1418274d0(&soul+0x78, id)`; if miss (null) -> `true`.
5. Load the 32-bit count; signed clamp to `>= 0` via `cmovs`; return
   `count <= 0` (so `0` -> true, `-5` -> true, `1`/`2` -> false).

Confirmed by `GATE_1..GATE_8` (8 vectors).

### `EraseAssignedSoul` — `0x144e343c0(rcx=soul, edx=slot, r8d=id)`

1. Map base is `soul+0x140` (elements pointer at `+0`, bucket table after it;
   element stride `0x14`: key byte at `+0`, value qword at `+4`, next int32 at
   `+0xc`; bucket table int32 entries). `count == freecount` (`+0x30`/`+0x34`)
   makes the lookup return null.
2. `entry = 0x144e2cf60(map, slot)`; null -> return. Compare
   `qword[entry+4] == id`; mismatch -> return.
3. Walk bucket chain for `slot`, unlink the matching entry by writing the next
   index, then call `0x141210590(map, entry, 1)` (TSet remove/notify). The
   emulator records that call as a boundary and the real body performs the
   unlink itself.

Confirmed by `ERASE_1..ERASE_5` (match unlinks bucket; id mismatch, missing
key, count==free, empty map are all no-ops).

### `HandleSoulAcquired` — `0x144e1a700(rcx=this, rdx=acquiredObj)`

- `rdx == 0` skips the body and tail-jumps `RefreshSoulInteractPoints(this)`.
- Calls `get_soul_subsystem(this)` (`0x144e1a3c0`); null skips the loop and
  still tail-jumps refresh.
- Iterates this's interact/assignment entries (count `[this+0xd8]`, array
  `[this+0xd0]`, stride `0x14`):
  - skip if `byte[entry+0x10] == 0`;
  - skip if `qword[entry+8] != qword[obj+0x34]`;
  - resolve weak handle at `entry+0` via `0x141504aa0`; null skips;
  - on the first match call `EraseAssignedSoul(soul, byte[obj+0x2a8], id)`
    once, then break (single match);
- Always tail-refreshes via `RefreshSoulInteractPoints` (`jmp 0x144e1cf00`).

Confirmed by `HSA_1..HSA_8`. `HSA_8` runs real `HandleSoulAcquired` ->
real `EraseAssignedSoul` -> tail jump into real `RefreshSoulInteractPoints` ->
real gate in one emulation pass: entry0 is erased from the assignment map and
entry1's display array is cleared because the gate returns false.

### `RefreshSoulInteractPoints` — `0x144e1cf00(rcx=this)`

- If `[this+0xd8] == 0` or `get_soul_subsystem(this)` is null -> return.
- Iterates entries stride `0x14`:
  - skip if `byte[entry+0x10] != 0`, weak resolves null, or
    `(byte[obj+0x5d] & 1) == 0`;
  - `id = qword[entry+8]`; display TArray is at `obj+0x378`.
  - Gate false (`0x144e2a800`): if display count != 0, set count=0; when
    `cap < 0`, call `0x1411400d0(elem=8, slack=4, count=0, r9=&display, 0,
    &display.cap)` (free helper); pointer otherwise stays.
  - Gate true:
    - if display count == 1, validate the existing element via class default
      `0x144d00740`, interface check and stored id at element `+0x60 == id`;
      valid -> keep array unchanged (no second lookup, no
      `MakeInteractPointData`);
    - otherwise replace path: second `LookupSoulData(soul, id)`; if source is
      null keep the existing array (no `MakeInteractPointData`, no free);
      else call `MakeInteractPointData(soul, out, source)` (247-insn body,
      fixture boundary in vectors), free old display pointer via
      `0x1411c4430`, move generated TArray `{ptr,count,cap}` from result
      `+0x88` into `obj+0x378`, run destructor `0x144d12a60`.

Confirmed by `RSIP_1..RSIP_10`; `MakeInteractPointData 0x144e2ee00` is
deliberately a boundary fixture (call contract and generated array move are
verified; its internal 247-instruction body is not yet vectorised).

### `GetSearchAssignments` — `0x144e2de00(rcx=this, rdx=outTArray)`

- Does **not** resolve or refresh IDs through `soul+0x320`. Copies live entries
  of the assignment map at `soul+0x140` directly:
  - `available = [soul+0x148] - [soul+0x174]` (allocated minus free count);
  - zeroes output array `{ptr,count,cap}`; if `available <= 0` returns out ptr;
  - calls Reserve `0x1411400d0(elem_size=0xc, slack=4, count=available,
    r9=out, 0, &out.cap)`;
  - iterates allocation bits of `TBitArray` (`map+0x10`: inline buffer or
    external pointer at `map+0x20`, numbits `map+0x28`) using real
    `0x141149f80`; for each live element, copies key byte from entry `+0`,
    zeroes padding via `0x144e275a0`, and copies qword value from entry `+4`
    into output element `+4` (12-byte element);
  - returns out ptr in `rax`. No calls to `LookupSoulData` or rebuild.

Confirmed by `GSA_1..GSA_5` (empty map, all-free slots, one live entry,
two live entries in index order, external bitset buffer).

### `HandleSearchStarted` — `0x144e2e4e0(rcx=this, rdx=outTArray, r8b=isStart)`

- Common: clears `+0xe8` count and (`cap == -1`) frees `+0xf8` ptr via
  `0x1411400d0`; finally calls `BuildSearchAssignments(this, out, param2)`
  (`0x144e2a3f0`) and frees a non-null out pointer via `0x1411c4430`.
- `param2 == 0`: clears `+0x118` count, zeroes qword `+0x128`, frees `+0x130`
  ptr via `0x1411c4430`; no progress/asset/grant path.
- `param2 != 0`: progress getter `0x144e2dc40` (null -> skip level scan);
  game-level data getter `0x144e0a880`; scans stage entries stride `0x18`
  (level dword `+0`, subentry array ptr `+8`, count `+0x10`) and subentries
  stride `0x28`:
  - stage level must equal current progress level;
  - subentry handle qword at `+8` non-zero;
  - resolve weak via `0x1414ae5b0`; if null call retry `0x1414d5a90` then
    resolve again;
  - check DemoBuild / class descriptor `0x144d053b0` / interface list;
  - key-item id at `obj+0x2c`; scan owned ids at `this+0xc8`/`+0xd0`; if
    missing call `GrantKeyItem(this, id)` (`0x144e2e240`, which appends so
    duplicate subentry IDs grant once);
  - then `BuildSearchAssignments`.

Confirmed by `HSS_1..HSS_9`.

### `ClearSearchAssignments` — body `0x144e2a9c0(rcx=this)` (reset pass)

Wrapper `0x144d1d5d0` jumps to thunk `0x144e2a9b0` (`e9 0b 00 00 00`), which
jumps to the real body `0x144e2a9c0`. Reset path when `[this+0x190] == 0`:

- map base `this+0x140`; if `hash_size` (`+0x48`) `<= 1`, call
  `0x144c6a610(map)`; else `0x144c6a610` is skipped;
- clears `map+8` (allocated count?); if cap `map+0xc != 0` calls Reserve
  `0x1411400d0(0x14, 4, 0, map, 0, map+0xc)`;
- writes count/free/first-free (`+0x28`, `+0x30`, `-1`), clears numbits
  `+0x34`; if maxbits (`+0x44`) `< 0` or `> 0x80`, clamps to `0x80` and calls
  bit-array repair `0x141151160(map+0x10, 0)`;
- `hash_size` becomes `1`; in the non-empty-cap case calls `0x144e32f80(map)`;
- returns directly at `0x144e2b042` in the reset vectors without executing the
  `+0x198/+0x1f0` replay pipeline (`[this+0x190] != 0`, out of scope here).

Confirmed by `CLR_1..CLR_4` (reset variants). The non-zero `+0x190` replay
pipeline is intentionally **not** covered (owned by agent-18 elsewhere).

### `FindSoulByID` / `LookupSoulData` — `0x144e2d440(rcx=soul, rdx=id) -> rax`

Exact 27-instruction body (`0x144e2d440..0x144e2d4ab`):

1. If `byte[soul+0x3c0] == 0` or `byte[soul+0x3c1] != DemoBuild()`
   (`0x144480680` returns false here), call rebuild `0x144e29da0(soul)`.
2. `cell = 0x144c67fe0(&soul+0x320, id)`; if null return `0`; else return
   `qword[cell]` (a present cell with value 0 still returns 0 without rebuild).

Confirmed by `LOOKUP_1..LOOKUP_6`. `RebuildSoulDataMaps 0x144e29da0`:

- sets `+0x3c0 = 1`; calls DemoBuild and stores `+0x3c1`;
- resets source map at `+0x320` (hash_size/cap/maxbits repair: `0x144c6a820`
  when `hash_size <= 1`; Reserve elem `0x18`, slack 8 when cap nonzero;
  bit-array repair/clamp to `0x80` + `0x144aff590`; sets hash_size=1) and
  second map at `+0x370` (elem `0x18`, same mechanics);
- enumerates class `0x144d063e0` (soul definitions) and `0x144d053b0` (key-item
  definitions) via `0x141304350` / `0x1412e52a0` / `0x1412e66a0` /
  `0x1413ed1a0`; validates cast via `0x142205a50`, interface checks, enabled
  byte `+0x30`, id qword `+0x34` nonzero; adds `(id, object)` through
  `0x144e27c80` into map1/map2 (GC add `0x14141a2a0` only if global
  `0x1489189c0` is nonzero; mapped image has 0);
- cleanup calls `0x144aff590`, `0x144e28e90`, `0x14146b420`, frees temp array
  through `0x1411c4430`, final `0x144aff590`; returns.

`REBUILD_1..REBUILD_3` execute the real 411-instruction body with boundary
fixtures for the enumerator, cast, class getters, map reset helpers and
`0x144e27c80` (records `(map, key, object)` without mutating map storage).
Outcomes: enabled soul id `0x1111` -> map `+0x320`; enabled key id `0x3333` ->
map `+0x370`; disabled/zero-id/wrong-interface/null casts rejected; map1
repair calls Reserve elem `0x18` and clamps maxbits; map2 reset path selected
when `hash_size<=1`; GC add not called because global is zero.

## Wrapper static edges (not emulated)

All UFUNCTION wrappers are Blueprint/reflection thunks; the probe verifies the
wrapper -> impl edges and arguments statically. Wrappers are not executed by
the emulator because their reflection-helper bodies depend on full UObject
metadata.

| Wrapper | Target / edge | Static facts |
| --- | --- | --- |
| `0x144d22950` HSA | `call 0x144e1a700` @`0x144d229c0` | Reflection helper `0x14149e3e0`; extracts object param from weak-ptr descriptor `[rdx+0x18]`/`[rdx+0x20]`, bumps GC refcount `[rdx+0x20]`; args `rcx=this`, `rdx=extracted object`. |
| `0x144d26590` RSIP | `jmp 0x144e1cf00` @`0x144d265a5` (`e956690f00`) | Bumps `[rdx+0x20]` weak-ptr GC refcount; tail-jumps impl. |
| `0x144d22860` HSS | `call 0x144e2e4e0` @`0x144d228d2` | Reflection helper `0x14149d6d0`; bool param stored `[rsp+0x38]`, weak-ptr GC refcount bump on `[rbx+0x20]`, `cmp dword [rsp+0x38],0; setne dl`; args `rcx=this`, `dl=bool` only (impl builds its own local out TArray). |
| `0x144d20bb0` GSA | `call 0x144e2de00` @`0x144d20bd5` | Bumps refcount; temp TArray `lea rdx,[rsp+0x20]`; after call moves returned `{ptr,count,cap}` to caller `rdi` output (frees old ptr via `0x1411c4430` when different) and frees temp ptr. |
| `0x144d1d5d0` CSA | `jmp 0x144e2a9b0` @`0x144d1d5e5` | Bumps refcount; target is 5-byte thunk `jmp 0x144e2a9c0` (`e90b000000`). |
| `0x144d1e090` FindSoulByID | `call 0x144e2d440` @`0x144d1e108` | Wrapper has 38 insns, extent `0x144d1e125`; matches dossier `wrapper_map`; **not** `0x144d1a3d0`. |

## Vector summary (58/58 pass)

| Group | Vectors | What is executed |
| --- | ---: | --- |
| `helper_SoulAvailableGate` | 8 | Complete 33-insn gate body; `LookupSoulData` and count-map lookup are fixtures |
| `helper_EraseAssignedSoul` | 5 | Complete 65-insn erase body including real bucket unlink; `0x141210590` remove fixture |
| `searchmode_HandleSoulAcquired` | 8 | Complete 45-insn body; tail-refresh real jump; `HSA_8` runs HSA -> erase -> RSIP -> gate end-to-end |
| `searchmode_RefreshSoulInteractPoints` | 10 | Complete 116-insn body; `MakeInteractPointData` fixture |
| `soul_GetSearchAssignments` | 5 | Complete 182-insn body including TSet bit iteration and external bitset pointer |
| `soul_HandleSearchStarted` | 9 | Complete 169-insn body including level scan, weak retry, grant and output free |
| `soul_ClearSearchAssignments` | 4 | Reset pass (`this+0x190==0`) executing real body from `0x144e2a9c0`; replay pipeline excluded |
| `soul_FindSoulByID` | 6 | Complete 27-insn body; rebuild fixture and DemoBuild real stub |
| `helper_RebuildSoulData` | 3 | Complete 411-insn rebuild body; enumeration/class/map-add boundaries hooked |

Boundary hook inventory (intercepted only at call boundary with explicit
fixtures/recording, never presented as reimplementation):

`0x144e1a3c0` (get soul), `0x144e1a2a0` (progress), `0x144e2d440`
(LookupSoulData in gate/RSIP), `0x1418274d0` (count map), `0x141210590` (TSet
remove), `0x141504aa0` (weak resolve), `0x144d00740` (class default), `0x144e2ee00`
(MakeInteractPointData), `0x1411400d0` (Reserve/free), `0x144e2dc40` (progress
getter), `0x144e0a880` (game-level data), `0x1414ae5b0`/`0x1414d5a90` (weak
resolve/retry), `0x144d053b0` (key class), `0x144e2e240` (GrantKeyItem),
`0x144e2a3f0` (BuildSearchAssignments), `0x1411c4430` (free), `0x144c6a610` /
`0x144c6a820` (map reset), `0x141151160` (bit-array), `0x144aff590` (set
repair), `0x144e32f80` (post-clear), `0x144c67fe0` (map find), `0x144e29da0`
(rebuild in lookup), `0x142205a50` (cast), `0x144d063e0`/`0x144d053b0` (class
CDO), `0x144e27c80` (map add record), `0x141304350`/`0x1412e52a0`/
`0x1412e66a0`/`0x1413ed1a0` (enum iterators), `0x1411e4930`/`0x141188830`
(temp cleanup), `0x14146b420` (cleanup), `0x14141a2a0` (GC add; not reached as
global `0x1489189c0` is 0).

## Confirmed vs static-only vs blockers

- **Confirmed by real-body execution (58 vectors):** gate, erase, HSA, RSIP
  (except `MakeInteractPointData` internals), GSA, HSS, CSA reset pass,
  LookupSoulData, rebuild body (with documented boundary fixtures).
- **Static-only (probe edges/anchors, not emulated):** six UFUNCTION wrappers
  (reflection metadata dependencies); their target edges and argument mapping
  are verified in `analysis/rev/p41_agent11_bytefacts.json`.
- **Out of scope / blockers to full end-to-end:** `ClearSearchAssignments`
  `[this+0x190] != 0` replay pipeline (`+0x198`/`+0x1f0`); the 247-instruction
  `MakeInteractPointData 0x144e2ee00` body; `RefreshKeyItemDisplays
  0x144e1b940`; `HasKeyItem 0x144e2e7e0` (agent-30); `FindWeakEntry
  0x144e19ad0`; `HandleInteractPointRewardRejected 0x144e1a480` / callback
  `0x144e1cc10` (agent-54); U02 pipeline (`0x144e30f80`, `0x144e309d0`,
  `0x144e336b0`, `0x144e33a40`; agent-18). No claim is made for those here.

## Targeted dossier reconciliation (p41 `search_functions.json`, agent-41 branch)

Concrete discrepancies observed while reconciling this slice against
`agent-41/help-p41` (`analysis/rev/search_functions.json`,
`search_dossier.md`); this is not a full dossier audit.

1. `soul_GetSearchAssignments_impl` (`0x144e2de00`): summary says it resolves
   or refreshes IDs through `+0x320`. Actual body copies live slots from the
   `+0x140` assignment map into the out TArray and calls only
   `0x1411400d0`, `0x14113f360`, `0x144e275a0`, `0x141149f80`, `0x141173e50`.
   It never calls `LookupSoulData` or `0x144e29da0`.
2. `soul_HandleSearchStarted_impl`: dossier says strides 3/5; actual byte
   strides are `0x18` (stage entries) and `0x28` (subentries), verified by
   anchors and `HSS_3..HSS_8`.
3. `soul_ClearSearchAssignments_impl`: dossier `va` is the thunk `0x144e2a9b0`
   (`entry_sha256_32` `fa2ab488…`); the real body is `0x144e2a9c0`
   (`2cffc3ee…`). Summary describes cleanup `0x144e319c0` unconditionally, but
   for reset pass (`[this+0x190] == 0`) only `0x144c6a610`/Reserve/bit-array and
   optional `0x144e32f80` run; the replay/tail path is separate.
4. `searchmode_HandleSoulAcquired_impl`: summary omits the first-match break,
   `byte[entry+0x10]` flag check, `qword[obj+0x34]` id precheck, slot label
   `byte[obj+0x2a8]`, and that the tail always refreshes
   `RefreshSoulInteractPoints`.
5. `soul_144e2a800` gate summary omits the exact formula: source null/disabled
   `+0x30==0` false; repeatable `+0x3c==1` true; missing count cell true;
   `max(count,0)` via `cmovs`; return `count <= 0`.
6. `soul_FindSoulByID_impl` summary is sparse: `LookupSoulData 0x144e2d440`
   exact 27-insn body is flag `+0x3c0` / cached DemoBuild byte `+0x3c1` check,
   rebuild `0x144e29da0`, then `0x144c67fe0(&soul+0x320,id)` and deref value.
7. `soul_build_helper_144e29da0` summary is sparse: add map reset/repair paths
   (hash_size/cap/maxbits clamp 0x80, Reserve elem 0x18 slack 8, `0x144aff590`),
   class getters `0x144d063e0`/`0x144d053b0`, validation gates, and map add
   `0x144e27c80` targets `+0x320`/`+0x370`.
8. `soul_MakeInteractPointData_impl 0x144e2ee00`: summary is sparse; 247-insn
   body remains a fixture boundary in RSIP vectors and requires its own vectors
   if full display-data layout fidelity is needed.

## Reproduce

From `repo/` on branch `agent-11/help-p41` (Python 3.12.10, capstone 5.0.7,
pefile 2024.8.26, unicorn 2.1.4):

```powershell
python tools\rev\p41_agent11_probe.py --emit analysis\rev\p41_agent11_bytefacts.json --check
# p41 agent-11 probe: all_checks_passed=True checks=6 passed=6 failed=0

python tools\rev\p41_agent11_emu.py --emit analysis\rev\p41_agent11_vectors.json --check
# p41 agent-11 emu: all_passed=True vectors=58 passed=58 failed=0

python tests\rev\test_p41_agent11_outer_glue.py -v
# Ran 20 tests ... OK
```

Deterministic outputs (two runs each, identical SHA-256):

- `analysis/rev/p41_agent11_bytefacts.json`:
  `afbb4c5698397e98e88ac7bf4f412e9e6f1e6b141d7b53b6918caffe0306e652`
- `analysis/rev/p41_agent11_vectors.json`:
  `649c08d6f59742093fbb30d64cba1e4717662f48a2ca2e2c624b70e757318a49`
- `tools/rev/p41_agent11_probe.py`:
  `7fc292e1e3a8e5231ce32a252bfb65e078594c9c9fc380b28e2f23f5a48c47b5`
- `tools/rev/p41_agent11_emu.py`:
  `adde8c847b1eaca9bff2ba117d40f846403d380413a28bb360632b70817c4bbd`
- `tests/rev/test_p41_agent11_outer_glue.py`:
  `3ca405a80fbdb770f8922969ba40d8d2178b656836cb775cc6d7aacc971bdd15`
