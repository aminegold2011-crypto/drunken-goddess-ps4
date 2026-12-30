# p06 (agent-58) - Search/collection state profile persistence

Reverse-engineered persistence slice for task `p06` (owner agent-1), helper
delivery by agent-58. Everything below is recovered from the shipping Windows
UE 5.8 executable and its cooked class descriptors, with **no** use of the iOS
port, clean-room assumptions, or injected placeholders.

## Provenance

| Item | Value |
| --- | --- |
| Executable | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Size | 151,393,064 bytes |
| SHA-256 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| Image base | `0x140000000` |
| PE sections used | `.text` VA `0x1000` vsize `0x68efbac` raw `0x600`; `.rdata` VA `0x68f1000` raw `0x68f0200`; `.data` VA `0x862c000` vsize `0x5478e8` raw `0x1cb600` (raw `0x862b000`); `.pdata` VA `0x8b74000` vsize `0x53fa0c` raw `0x87f6600` |

The `.data` virtual tail after file offset `0x1cb600` (raw 0x1cb600 from VA
`0x862c000`) has no image bytes (BSS). One legacy rabbit-restore instruction
loads a process-wide FName from `0x148b00408` inside that tail; its runtime
value is not present in the file.

Reproduce the static probe from the repository root (requires `pefile`):

```powershell
python tools\rev\p06_agent58_probe.py
```

Current result: `functions_checked=15 instruction_checks=232 failed=0 errors=0 ok=True`.
The probe verifies `.pdata` function bounds, expected instruction bytes and
notes, descriptor-backed layouts, enum name/lookup anchors, call xrefs, literal
strings (UTF-16 `Resume` at `0x14793cfe0`, empty-string fallback `0x146922a20`),
and writes `analysis/rev/p06_agent58_persistence.json`
(schema `dgps4.p06_agent58.persistence_probe/1`).

## Deliverables

| File | Purpose |
| --- | --- |
| `tools/rev/p06_agent58_probe.py` | Static evidence probe against the shipping executable (read-only, deterministic) |
| `tools/rev/p06_agent58_model.py` | Pure-Python executable model of the recovered logic (37 exports) |
| `tests/rev/test_p06_agent58_persistence.py` | 35 unittest/pytest tests pinning layouts, gates, edge cases, resume rollback and probe artifact |
| `analysis/rev/p06_agent58_persistence.json` | Committed probe output (addresses, layouts, instructions, xrefs, literals, unresolved items) |
| `docs/rev/p06_agent58_persistence.md` | This document |
| `reports/helpers/p06-agent-58.md` | Helper report |

## Recovered layouts

### `BCS_SearchSaveState` (descriptor array `0x1478dd960`, 14 entries, size `0x50`)

| Offset | Field | Type | Notes |
| --- | --- | --- | --- |
| `0x00` | `bInProgress` | bool | Descriptor offset field reads 1; disassembly writes `byte [rdx] = 1` @`0x144e20f01`. Read as gate at save+`0x280` (`0x144e181c0`, `0x144e1e07a`, `0x144e2b96c`) |
| `0x01` | `bWin` | bool | `0x144e20f08`; snapshot copies `sm+0x70` |
| `0x04` | `PlayerAlcohol` | int32 | descriptor offset 4 |
| `0x08` | `FamAlcohol` | int32 | descriptor offset 8 |
| `0x0c` | `RemainingSearchCount` | int32 | snapshot copies `sm+0x78` |
| `0x10` | `MaxSearchCount` | int32 | snapshot copies `sm+0x74` |
| `0x18` | `SoulAssignments` | TArray stride `0x10` | element `{FName SpotName @0, FName SoulID @8}`; count at +`0x20`, capacity +`0x24` |
| `0x28` | `RabbitSpotName` | FName | legacy single-spot field |
| `0x30` | `bRabbitFound` | bool | `0x144e20fb4` |
| `0x38` | `RabbitAssignments` | TArray stride `0x14` | element `{FName SpotName @0, FName MemoID @8, bool bFound @0x10}`; count at +`0x40` |
| `0x48` | `bFamRoomDocumentsRead` | bool | `0x144e210f2` store, `0x144e210e8` load `sm+0x211` |
| `0x49` | `bBarDrinkUsed` | bool | `0x144e210fd` store, `0x144e210f6` load `sm+0x212` |

Descriptor entries 6/10 are the inner `ArrayProperty` duplicates for
`SoulAssignments`/`RabbitAssignments`.

### `BCS_SaveGame` (descriptor array `0x1478e05b0`, 66 entries, size `0x2d0`)

| Offset | Field | Type |
| --- | --- | --- |
| `0x28` | `SaveDataVersion` | int32 |
| `0x1e8` | `LastSavedTime` | int64 |
| `0x1f0` | `AcquiredSoulCounts` | TMap<FName,int32> (size `0x50`, element stride `0x14`) |
| `0x240` | `OwnedKeyItemIDs` | TArray<FName> |
| `0x250` | `EverAcquiredKeyItemIDs` | TArray<FName> |
| `0x260` | `PendingNextRoundSoulIDs` | TArray<FName> |
| `0x270` | `RecentAcquiredSoulIDs` | TArray<FName> |
| `0x280` | `SearchState` | `BCS_SearchSaveState` |

### Runtime fields touched by this slice

`BCS_SearchModeSubsystem` (`this`):

| Offset | Meaning |
| --- | --- |
| `0x70` | `bWin` (bool) |
| `0x74` | `MaxSearchCount` (int32) |
| `0x78` | `RemainingSearchCount` (int32) |
| `0xc8` | runtime flag, must be 0 for snapshots and rabbit restore |
| `0x1f0` | in-search flag (byte) |
| `0x1f1` | snapshot-blocked byte: if non-zero, `SnapshotStateToSave` returns without modifying the save; set to 0 before snapshot |
| `0x1f2` | resume-in-progress flag |
| `0x1f3` | current rabbit spot slot (enum index byte) |
| `0x1fc` | `bRabbitFound` |
| `0x200` / `0x208` | rabbit runtime assignment array pointer / count; stride `0x20`: `{byte slot @0, FName MemoID @4, FName Extra @0xc, bool bFound @0x1c}` |
| `0x211` | `bFamRoomDocumentsRead` |
| `0x212` | `bBarDrinkUsed` |
| `0x213` | alcohol override flag |
| `0x218` / `0x21c` | override player / family alcohol int32 |

`BCS_SoulSubsystem` (`soul`):

| Offset | Meaning |
| --- | --- |
| `0x78` | `AcquiredSoulCounts` sparse map (size `0x50`) |
| `0xc8` / `0xd8` / `0xe8` / `0xf8` / `0x108` / `0x118` | `OwnedKeyItemIDs` / `EverAcquiredKeyItemIDs` / `KeyItemsReturnedThisWin` / `KeyItemsSpitThisWin` / `PendingNextRoundSoulIDs` / `RecentAcquiredSoulIDs` TArrays; counts at +`8` from each pointer |
| `0x128` | qword cleared on read |
| `0x130` | pointer cleared on read |
| `0x140` | search assignment sparse container (element stride `0x14`: byte slot @0, qword SoulID @4, count `+0x148`) |
| `0x148` / `0x174` | sparse count / max sanity pair used by `GetSearchAssignments` |
| `0x150` / `0x160` / `0x168` | sparse container bitset/pointer/bound |
| `0x190` | soul lookup cache pointer replaced by `ApplySavedAssignments` |
| `0x318` / `0x31a` | flags; `+0x318` cleared by read tail |
| `0x320` | soul lookup map (used by `FilterSavedAssignments` callback `0x144e2a6b0` -> `0x144e2d440`) |
| `0x3c0` / `0x3c1` | cache stale byte / version byte |

Save-owner object (the object whose `+0x3d8` holds the current `BCS_SaveGame*`):
`+0x1b7` and `+0x41c` bytes cleared on successful resume; `+0x26c` round
counter touched during resume.

## Recovered logic (confirmed from disassembly)

### `SnapshotStateToSave` `0x144e20ec0..0x144e21238`

1. Early return when `byte[sm+0x1f1] != 0` (`0x144e20ee4..eeb`); the save
   `SearchState` is left untouched.
2. Sets `bInProgress = 1`, copies `bWin` from `sm+0x70`,
   `RemainingSearchCount` from `sm+0x78`, `MaxSearchCount` from `sm+0x74`.
3. `RabbitSpotName`: if `byte[sm+0x1f3] != 0` and the UEnum table
   (`0x144d10460`) is non-null, resolves the slot to a name; the zero-slot
   guard exists on this path. An empty lookup string goes through
   `fname_to_string`/string-to-FName and becomes the zero FName (`NAME_None`)
   via the empty-string fallback at `0x146922a20`. `bRabbitFound` is copied
   from `byte[sm+0x1fc]`.
4. `RabbitAssignments`: rebuilt by iterating the runtime array at `sm+0x200`
   /count `sm+0x208` (stride `0x20`) and writing saved elements (stride
   `0x14`). The runtime `slot` byte is resolved through the enum table with
   **no** slot-nonzero guard on this loop (only a null-enum guard); the result
   is written as `SpotName`, `MemoID` is copied from runtime +4, and `bFound`
   from runtime +`0x1c`.
5. Copies `bFamRoomDocumentsRead` from `byte[sm+0x211]` and `bBarDrinkUsed`
   from `byte[sm+0x212]`.
6. Alcohol: when `byte[sm+0x213] != 0`, copies the two override ints from
   `sm+0x218`/`sm+0x21c`. Otherwise it queries the world alcohol subsystem
   (`0x142f07690` world + `0x144d49b10`) and reads player alcohol through
   `[alcohol+0xb0] -> [+0x340] -> [+0x124]` and family alcohol through
   `[alcohol+0xb8] -> [+0x340] -> [+0x124]` **independently**. If either chain
   is absent, that field is not written and the previously stored int32 is
   retained.
7. `SoulAssignments` is replaced only when the soul subsystem getter
   `0x144e1a3c0` (note: snapshot uses `0x144e1a3c0`, save profile uses
   `0x144e0b870`) returns non-null, via `GetSearchAssignments` (`0x144e2de00`)
   then `ConvertSearchAssignments` (`0x144e2cc20`). When non-null, the saved
   array is replaced even if empty.

### `BCS_SoulSubsystem::WriteToSaveData` `0x144e35e90..`

Null save pointer -> return (`0x144e35e93`). Otherwise, in order:

1. Deep-copies soul `+0x78` sparse map to `save+0x1f0` (`0x14117f2d0`).
2. Copies soul `+0xc8` owned key items to `save+0x240`, then removes every
   owned element whose FName equals any element of
   `KeyItemsReturnedThisWin` (`soul+0xe8`/`+0xf0`). The binary compacts runs
   with `memmove` (`0x1467d653b`, `0x144e36047`); preserved entries keep their
   order and duplicates. `KeyItemsSpitThisWin` is not consulted here.
3. Copies `EverAcquiredKeyItemIDs` (`+0xd8` -> save `+0x250`).
4. Copies `PendingNextRoundSoulIDs` (`+0x108` -> save `+0x260`).
5. Copies `RecentAcquiredSoulIDs` (`+0x118` -> save `+0x270`).

### `BCS_SoulSubsystem::ReadFromSaveData` `0x144e31ec0..`

1. Unconditionally clears runtime collection state: acquired counts map,
   owned/ever-acquired, returned/spit, pending, recent arrays, `+0x128`
   qword, `+0x130` pointer, `+0x31a` byte.
2. When `save` is non-null:
   - iterates the sparse acquired map at save `+0x1f0`, skipping key-zero
     entries and entries with value `<= 0`, inserting positive values
     (`0x1417f9eb0`);
   - appends every non-zero `OwnedKeyItemIDs`, `EverAcquiredKeyItemIDs`
     (non-zero elements are expected; appends all present) and
     `PendingNextRoundSoulIDs` element;
   - appends every non-zero `RecentAcquiredSoulIDs` element and keeps only the
     **last 5**: when count exceeds 5 it computes the excess, `memmove`s the
     trailing 5 elements to the front (`0x1467d653b`) and subtracts the excess
     from the array count (`0x144e32400`).
3. Tail runs unconditionally (even for a null save): resets the search
   assignment sparse container at `soul+0x140` via `0x144e2a9c0`, clears flag
   `+0x318`, and calls tail helpers `0x144e365b0` (`soul+0x2b0`) /
   `0x144e32490` plus value-changed broadcasts on `+0x58`/`+0x68`.

### `GetSearchAssignments` `0x144e2de00` / `ConvertSearchAssignments` `0x144e2cc20`

- `GetSearchAssignments`: guards `count(+0x148) - max(+0x174) < 0` (raises on
  malformed container); copies each `+0x140` element to output stride `0x0c`:
  `{byte slot @0, qword SoulID @4}`.
- `ConvertSearchAssignments`: skips when enum table is null, slot byte is 0,
  or `SoulID` qword is 0. Output stride `0x10`: `SpotName` = enum lookup of the
  slot converted to FName (empty result -> zero FName), `SoulID` copied.

### `FilterSavedAssignments` `0x144e2b930` / `ApplySavedAssignments` `0x144e357c0`

`FilterSavedAssignments(state, enum, soul_lookup)`:

- Returns empty if `state.bInProgress == 0` (checked once before the loop).
- Returns empty if enum table is null.
- For each saved element (stride `0x10`):
  1. `SpotName` -> string (`0x1413126a0`) -> enum index (`0x1414168a0`);
     skip if index `+1 <= 1` (i.e. -1 or 0) or UEnum validity test
     (`0x141419a70`) fails.
  2. Skip duplicate slots: the slot is inserted into the dedup set
     (`0x144e13f10`) only **after** an element is accepted, so the first
     accepted element per slot wins even if earlier elements for the slot were
     rejected.
  3. Skip zero `SoulID`.
  4. Call fixed callback `0x144e2a6b0` -> `0x144e2d440`, which requires the
     soul entry to exist in the lookup map at `soul+0x320` (tested through
     `SoulFindByID`); skip if false.
  5. Emit `{byte slot, qword SoulID}` with output stride `0x0c`.

`ApplySavedAssignments` calls Filter, replaces the lookup cache pointer at
`soul+0x190` with a fresh allocation (`0x144e291f0`), resets the sparse
container at `soul+0x140` (`0x144c6a610`), inserts each filtered pair
(`0x144e27e50`), and for each pair conditionally refreshes lookup-cache state
(`+0x3c0`/`+0x3c1`, `0x144e29da0`), looks the SoulID up in `soul+0x320`
(`0x144c67fe0`), appends a looked-up qword (or 0), then calls downstream
callbacks `0x144e30f80` / `0x144e33a40` and frees the old cache. The model
keeps only the resulting assignment list.

`RestoreSearchOwner` `0x144e175b0`: when `byte[owner+0x1f0] != 0` and the
save-owner's save `[owner+0x3d8]` is non-null, calls `ApplySavedAssignments`
with `save+0x280`; otherwise calls `0x144e2e4e0` (non-saved branch, not
modeled). Tail calls `SaveProfile` helper `0x144e06500` under additional
`byte[owner+0x1f0]` / `byte[owner+0xc8]` checks.

### `RestoreRabbitAssignments` `0x144e16ae0` (legacy + saved branches)

Caller-side sequence before the branch:

- Clears runtime rabbit array: count `sm+0x208 = 0`, `sm+0x1f3 = 0`,
  `sm+0x1fc = 0`, and qword `sm+0x1f4 = 0` (`0x144e16ba0..b7`).
- Gets auxiliary object via `0x144e03a70`; requires non-null, `byte[sm+0xc8]
  == 0`, `float[aux+0x20c] > 0.0` (`comiss`/`jae`), `byte[sm+0x1f0] != 0`
  (else jumps to the unmodeled non-saved path `0x144e16e63`), and a non-null
  save at `[saveOwner+0x3d8]`.

Branch selection (`0x144e16c1b..c3c`):

- Version at `save+0x28` `< 0x0e` -> legacy single-entry path.
- Version `>= 0x0e`, saved `RabbitAssignments` count (`save+0x2c0`) `== 0`,
  and saved legacy `RabbitSpotName` qword (`save+0x2a8`) non-zero -> legacy
  path.
- Otherwise use saved `RabbitAssignments` array at `save+0x2b8` (stride
  `0x14`).

Legacy path (`0x144e16cb2..`): if saved `RabbitSpotName` is zero there are no
temp entries; otherwise one temp entry is synthesized with
`SpotName = save+0x2a8`, `MemoID = qword [0x148b00408]` (opaque process-wide
FName in the uninitialized `.data` tail; no image bytes), and
`bFound = byte[save+0x2b0]`.

Common loop (`0x144e16d50..e3d`) over temp entries stride `0x14`:

1. Resolve `SpotName` to enum index (`FName->string 0x1413126a0` ->
   `0x1414168a0`), skip if enum validity fails or index is 0.
2. Append runtime entry stride `0x20`: `slot byte`, `MemoID`, `Extra` =
   FName built (`0x141304720`) from UTF-16 `Resume` at `0x14793cfe0`, and
   `bFound`.
3. If `bFound != 0`, keep.
4. If `bFound == 0` and `MemoID == 0`, keep (branch at `0x144e16e02` jumps to
   the loop tail).
5. If `bFound == 0` and `MemoID != 0`, call predicate `0x144e0bdb0(saveOwner,
   MemoID)`. If it returns false, keep. If it returns true, roll back the
   just-appended element: decrement count (`0x144e16e14`) and compact the
   element (`0x14113fd70`).

The model exposes predicate `0x144e0bdb0` as a caller-supplied callback and
notes (partial analysis in artifact, not part of the probe) that it returns
true when `MemoID` is found in the save `+0x180` array or matches special
globals gated by `byte[save+0x17d]`; gameplay meaning is not recovered.

### `SaveProfile` `0x144e06510` (persistence ordering)

- At `0x144e06799` writes `SaveDataVersion = 0x13` (19) to save `+0x28`.
- Calls soul getter `0x144e0b870`; if non-null calls `WriteToSaveData`.
- Calls virtual `+0x170` (`0x144db9a00`) to resolve the search-mode subsystem.
- Snapshot gate: snapshot only when the resolved subsystem is non-null,
  virtual `+0x2e8(sm)` returns non-zero (`0x144e067e7..eb`), `byte[sm+0xc8]
  == 0` (`0x144e067ed`), and `byte[owner+0x41c] == 0` (`0x144e067f6`). Then
  calls `SnapshotStateToSave(sm, save+0x280)`.

### `CanResumeFromSave` `0x144e181a0` / `ResumeFromSave` `0x144e1e040`

`CanResumeFromSave`: save owner getter `0x144e1a2a0` non-null, save at
`[owner+0x3d8]` non-null, `dword[save+0x28] >= 7`, and
`byte[save+0x280]` (`SearchState.bInProgress`) non-zero.

`ResumeFromSave` gated search-state application:

1. Same save/version>=7/`bInProgress` gate (`0x144e1e052..81`).
2. Pre-gate: virtual `+0x2e8(sm)` must return 0 (`0x144e1e08d..95`); non-zero
   returns false before mutation.
3. World getter `0x142f07690` must be non-null and alcohol getter
   `0x144d49b10(world)` must be non-null (`0x144e1e213`).
4. Deep-copies the saved SearchState onto the stack; writes
   `word[sm+0x1f0] = 0x101` (so `flag_1f0=1`, `snapshot_blocked(+0x1f1)=0`)
   and `byte[sm+0x1f2] = 1`.
5. Writes save-owner round counter `+0x26c` from `0x144e0a7a0(saveOwner)`
   (+1 when saved `bWin == 0`), updates alcohol containers from saved
   `+4`/`+8`, copies saved `MaxSearchCount`/`RemainingSearchCount` to
   `sm+0x74`/`sm+0x78`, calls `Start` `0x144e200f0(sm, saved bWin, 0)`, then
   writes `byte[sm+0x1f1] = 0`.
6. Post-gate: virtual `+0x2e8(sm)` must now be non-zero. If it returns 0,
   rollback: restore pre-call `sm+0x74`/`sm+0x78`, set `sm+0x1f2 = 0`,
   `sm+0x1f0 = 0` (`sm+0x1f1` stays 0), return false.
7. Success: copy saved `bFamRoomDocumentsRead`/`bBarDrinkUsed` (`saved+0x48`
   /`+0x49`) into `sm+0x211`/`sm+0x212` (each loaded separately from stack
   copy bytes `[rbp+0x2f]`/`[rbp+0x30]`), clear `sm+0x1f2 = 0`, run
   notifications/alcohol calls (`0x144e1d560`, broadcasts on `sm+0x80`/
   `+0x90`), clear save-owner bytes `+0x41c` and `+0x1b7`, return true.

### Enum and literal anchors

- Enum name UTF-16 `EBCS_SearchModeInteractPointID` at `0x1478d7e38`; getter
  `0x144d10460` lazily builds/caches the UEnum at singleton `0x148afdaf0` via
  static enum constructor `0x1414cbdd0` and enum class thunk `0x144d05340`.
- Lookup helper `0x141415bd0` scans `enum+0x48` values with count `enum+0x50`
  and matches the byte slot; string-to-index is `0x1414168a0`; validity test
  is `0x141419a70`.
- String `Resume` UTF-16LE at `0x14793cfe0`, converted with `0x141304720`
  (empty wide strings yield the zero FName, as at `0x146922a20`).
- Probe-verified direct call xrefs: `SnapshotStateToSave` <- `0x144e06810`,
  `0x144e0fdc3`; `WriteToSaveData` <- `0x144d2ad90`, `0x144e067b4`,
  `0x144e13929`; `ReadFromSaveData` <- `0x144d264d0`, `0x144e11abb`;
  `GetSearchAssignments` <- `0x144d20bd5`, `0x144e1b545`, `0x144e211c5`;
  `ConvertSearchAssignments` <- `0x144e211d2`; `SaveProfile` <-
  `0x144e094d3`, `0x144e0de47`, `0x144e0e063`; `CanResumeFromSave` <-
  `0x144d1cd1e`, `0x144d909fe`; `ResumeFromSave` <- `0x144d2764e`,
  `0x144d7365b`; `FilterSavedAssignments` <- `0x144e357f9`;
  `ApplySavedAssignments` <- `0x144e176c1`; `RestoreSearchOwner` <-
  `0x144e15fd0`, `0x144e164b1`; `RestoreRabbitAssignments` <- `0x144e15fc2`,
  `0x144e164a3`.

## Host model and documented simplifications

`tools/rev/p06_agent58_model.py` is a pure-Python executable summary of the
above (no binary reads, no game files). 37 public exports cover constants,
layouts, dataclasses (`SearchSaveState`, `SaveGame`, runtime state), enum
helper (`EnumTable`), and the recovered functions:

- `snapshot_state_to_save`, `write_to_save_data`, `read_from_save_data`
- `get_search_assignments`, `convert_search_assignments`
- `filter_saved_assignments`, `apply_saved_assignments`
- `owner_restore_should_use_saved_assignments`, `rabbit_restore_uses_legacy_path`,
  `restore_rabbit_assignments_from_save`
- `save_profile_should_snapshot`, `save_profile`
- `can_resume_from_save`, `try_resume_search_state`

Simplifications, kept explicit so downstream code does not mistake them for
binary identity:

1. **FNames are modeled as resolved strings (`Optional[str]`)**, with `None`
   representing the zero/`NAME_None` handle. Interned 8-byte handles are not
   reproduced; equality and enum lookup operate on names. The legacy global
   FName at `0x148b00408` is an unmaterialized sentinel
   `LEGACY_GLOBAL_MEMO_FNAME`.
2. **Native `void` functions return `bool`** in Python (`snapshot_state_to_save`
   returns `False` on the `sm+0x1f1` guard; `write_to_save_data` returns
   `False` for null save; `read_from_save_data` always returns `True`) purely
   as host convenience. This is not a binary return value.
3. **Enum names are synthetic in tests.** The probe verifies the UEnum name,
   getter and lookup instructions but the real `EBCS_SearchModeInteractPointID`
   value/name list was not dumped from runtime or cooked assets; `EnumTable`
   accepts whatever table the caller supplies. `name_for_slot` byte-truncates
   the slot and returns `None` for missing/empty names; `is_valid_index`
   requires `index > 0` and a non-empty name (matching the `+1 <= 1` reject
   and validity test; real enum entry 0's name is undocumented).
4. **Sparse map iteration order** in `read_from_save_data` uses Python dict
   insertion order; the native `TMap` iteration order is not modeled.
5. **Out-of-scope side effects** are not executed: read tail helpers
   `0x144e365b0`/`0x144e32490` and broadcasts, apply cache handling
   (`0x144e291f0`, `0x144e29da0`, `0x144c67fe0`, `0x144e30f80`, `0x144e33a40`,
   old-cache free), `Start` internals (injected `start_fn`), round counter
   `+0x26c`, alcohol container writes, notifications (`0x144e1d560`,
   broadcasts), and the non-saved restore paths.
6. **Resume success notification flags**: `ResumeOutcome` reports whether
   saved max/remaining differed from pre-resume `sm` values; the native
   broadcasts depend on additional state and are call-site verified only.
7. **`ApplySavedAssignments` callback semantics** are reduced to the final
   `soul.search_assignments` list after filtering; the soul lookup cache and
   downstream callbacks are not reproduced.
8. **`SnapshotStateToSave` rabbit-assignment enum lookup** faithfully has no
   slot-nonzero guard (only a null-enum guard), while the scalar
   `RabbitSpotName` path does guard `slot != 0`.

## Unresolved items (not invented)

Recorded in `analysis/rev/p06_agent58_persistence.json`
`unresolved_outside_probe` and analysis notes:

1. Outer rabbit-restore gate `0x144e16bbd..0x144e16bfc`: the auxiliary object
   returned by `0x144e03a70` (r12 in the `comiss` at `0x144e16be6`) and its
   role, plus the meaning of float `[aux+0x20c] > 0.0`, are not recovered; the
   model only encodes the require-nonzero-before-restore gate.
2. Non-saved restore path at `0x144e16e63` (when `sm+0x1f0 == 0`) is not
   modeled.
3. Tail/cache helpers `0x144e2a9c0`, `0x144e365b0`, `0x144e32490`,
   `0x144e30f80`, `0x144e33a40` are call-site verified only, not modeled.
4. High-level names of wrappers `0x144e15ce0` and `0x144e16190` (callers of
   rabbit/owner restore) and auxiliary getter `0x144e03a70` are not recovered.
5. `ResumeFromSave` side effects outside search-state gating (round counter
   `+0x26c`, alcohol container updates, `0x144e1d560`, broadcasts) are
   call-site verified but not modeled.
6. Predicate `0x144e0bdb0` semantics (MemoID filter for unfound rabbit entries)
   are only partially analyzed and exposed as a callback; gameplay meaning not
   recovered.
7. The runtime value of the legacy global MemoID FName at `0x148b00408`
   (uninitialized `.data` tail) is absent from the image.
8. Real `UEnum` index-0 name/content of `EBCS_SearchModeInteractPointID` was
   not dumped; only the enum class name, getter, lookup and validity helpers
   are verified.

## Verification

From `C:\dgps4-a58\repo`:

```powershell
python tools\rev\p06_agent58_probe.py
# wrote C:\dgps4-a58\repo\analysis\rev\p06_agent58_persistence.json
# functions_checked=15 instruction_checks=232 failed=0 errors=0 ok=True

python -m pytest tests\rev\test_p06_agent58_persistence.py -q
# 35 passed, 8 subtests passed

python -m unittest tests.rev.test_p06_agent58_persistence -q
# Ran 35 tests ... OK

python -m py_compile tools\rev\p06_agent58_probe.py tools\rev\p06_agent58_model.py tests\rev\test_p06_agent58_persistence.py
# exit 0
```

No original game files, binary dumps, or iOS-port artifacts are committed. The
probe reads the original executable from `C:\dgps4-cache\original` only and
commits small derived JSON evidence.
