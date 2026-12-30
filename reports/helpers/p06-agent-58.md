# p06 - Profile persistence of search/collection state (helper agent-58)

## Summary

Helper delivery for task `p06` on branch `agent-58/help-p06` (base `6ed57ab`),
covering the search/collection **profile-persistence** slice only:
`BCS_SearchModeSubsystem::SnapshotStateToSave`, `BCS_SoulSubsystem::WriteToSaveData`
/ `ReadFromSaveData`, `BCS_SearchSaveState`/`BCS_SaveGame` layouts,
`SaveDataVersion=19` (`0x13`) snapshot gating, `GetSearchAssignments` /
`ConvertSearchAssignments`, `FilterSavedAssignments` / `ApplySavedAssignments`,
`RestoreSearchOwner`, the legacy + saved `RestoreRabbitAssignments` branches,
`CanResumeFromSave`, and the gated `ResumeFromSave` application/rollback.

All conclusions come from read-only Capstone/pefile analysis of the original
shipping executable
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`). No iOS-port artifact, raw game file, binary dump, or secret was
read for the delivery or committed; only source, tests, and a small derived
JSON evidence file are committed.

Stable result: static probe `15` functions / `232` instruction checks, `0`
failures, `ok=True`; model tests `35 passed, 8 subtests passed`
(`unittest`: `Ran 35 tests ... OK`). No hard blockers remain in this slice;
unresolved adjacent items are listed below as explicit next probes.

## Findings

All addresses are VAs in the shipping exe and are pinned by instruction-byte
checks in `tools/rev/p06_agent58_probe.py` (see
`analysis/rev/p06_agent58_persistence.json` for the full dump).

### Layouts (descriptor-backed, confirmed)

- `BCS_SearchSaveState` descriptor array `0x1478dd960` (14 entries, 12 fields
  + 2 array-inner duplicates), size `0x50`:
  `bInProgress@0x00` (descriptor offset field reads 1; disassembly writes
  `byte [rdx]=1` at `0x144e20f01`), `bWin@0x01`, `PlayerAlcohol@0x04`,
  `FamAlcohol@0x08`, `RemainingSearchCount@0x0c`, `MaxSearchCount@0x10`,
  `SoulAssignments@0x18` (TArray stride `0x10`: `{FName SpotName@0, FName
  SoulID@8}`, count `+0x20`), `RabbitSpotName@0x28`, `bRabbitFound@0x30`,
  `RabbitAssignments@0x38` (TArray stride `0x14`: `{FName SpotName@0, FName
  MemoID@8, bool bFound@0x10}`, count `+0x40`), `bFamRoomDocumentsRead@0x48`,
  `bBarDrinkUsed@0x49`.
- `BCS_SaveGame` descriptor array `0x1478e05b0` (66 entries), size `0x2d0`:
  `SaveDataVersion@0x28`, `LastSavedTime@0x1e8`, `AcquiredSoulCounts@0x1f0`
  (TMap size `0x50`, element stride `0x14`), `OwnedKeyItemIDs@0x240`,
  `EverAcquiredKeyItemIDs@0x250`, `PendingNextRoundSoulIDs@0x260`,
  `RecentAcquiredSoulIDs@0x270`, `SearchState@0x280`.
- Runtime anchors: SearchMode `bWin@0x70`, `Max@0x74`, `Remaining@0x78`,
  `flag+0xc8`; resume `flag_1f0@0x1f0`, snapshot-block byte `@0x1f1`, resume
  in-progress `@0x1f2`, rabbit slot `@0x1f3`, `bRabbitFound@0x1fc`, runtime
  rabbit array `@0x200`/count `@0x208` (stride `0x20`: slot@0, MemoID@4,
  Extra@0xc, bFound@0x1c), docs-read `@0x211`, bar-drink `@0x212`, alcohol
  override flag `@0x213`, override ints `@0x218`/`@0x21c`.
- Soul runtime: acquired map `+0x78`; owned `+0xc8`; ever-acquired `+0xd8`;
  returned-this-win `+0xe8`/count `+0xf0`; spit-this-win `+0xf8`/count
  `+0x100`; pending `+0x108`; recent `+0x118`; search assignments sparse
  container `+0x140` (stride `0x14`, count `+0x148`, max `+0x174`); lookup
  cache pointer `+0x190`; flags `+0x318`/`+0x31a`; lookup map `+0x320`; cache
  stale/version `+0x3c0`/`+0x3c1`.
- Save-owner: save pointer at `+0x3d8`; round counter `+0x26c`; bytes `+0x41c`
  and `+0x1b7` cleared on successful resume.
- Enum `EBCS_SearchModeInteractPointID` UTF-16 at `0x1478d7e38`; getter
  `0x144d10460` (singleton `0x148afdaf0`, constructor `0x1414cbdd0`, class
  thunk `0x144d05340`); lookup `0x141415bd0`; string->index `0x1414168a0`;
  validity `0x141419a70`.
- Literals: UTF-16 `Resume` at `0x14793cfe0`; empty-string FName fallback
  `0x146922a20`; legacy global FName load `[0x148b00408]` at `0x144e16d05`
  (BSS tail of `.data`, no image bytes).

### Recovered behavior (confirmed)

- `SnapshotStateToSave` `0x144e20ec0`: early return if `byte[sm+0x1f1]!=0`;
  sets `bInProgress=1`; copies `bWin`/Remaining/Max; scalar `RabbitSpotName`
  guards `slot!=0` then enum lookup (empty -> zero FName) and `bRabbitFound`;
  rebuilds `RabbitAssignments` from runtime stride `0x20` to saved stride
  `0x14` with enum lookup and **no** slot-nonzero guard (only null-enum guard);
  copies docs-read/bar-drink flags from `sm+0x211`/`0x212`; alcohol either from
  override `+0x218`/`+0x21c` or independently from player chain
  `[alcohol+0xb0]->[+0x340]->[+0x124]` and fam chain
  `[alcohol+0xb8]->[+0x340]->[+0x124]`, absent sides leave prior saved int;
  replaces `SoulAssignments` only when soul getter `0x144e1a3c0` is non-null
  via `GetSearchAssignments`+`ConvertSearchAssignments`.
- `WriteToSaveData` `0x144e35e90`: null save -> return; deep-copies soul map
  `+0x78` -> save `+0x1f0`; copies owned `+0xc8` -> `+0x240` then compacts out
  every element matching any `KeyItemsReturnedThisWin` FName (stable
  run-compaction via memmove at `0x144e36047`, preserves kept order and
  duplicates; spit list not used); copies ever-acquired `+0xd8` -> `+0x250`,
  pending `+0x108` -> `+0x260`, recent `+0x118` -> `+0x270`.
- `ReadFromSaveData` `0x144e31ec0`: unconditionally clears runtime collected
  state (maps/arrays, `+0x128` qword, `+0x130` pointer, `+0x31a`); with save:
  sparse map skips key==0 and value<=0; appends non-zero owned/ever/pending;
  appends non-zero recent then trims to last 5 (`0x144e323e4`..`0x144e32400`);
  tail runs even for null save and resets search container `+0x140`
  (`0x144e2a9c0`) and flag `+0x318` plus unmodeled helpers/broadcasts.
- `GetSearchAssignments` `0x144e2de00`: sanity guard
  `count(+0x148)-max(+0x174)<0` raises; copies `+0x140` elements to stride
  `0x0c` `{byte slot, qword SoulID}`. `ConvertSearchAssignments` `0x144e2cc20`:
  skip null enum, slot 0, zero SoulID; output stride `0x10` with SpotName enum
  lookup converted to FName (empty -> zero FName).
- `FilterSavedAssignments` `0x144e2b930`: empty if `bInProgress==0` or null
  enum; per saved element: SpotName->string->enum index must have `index+1>1`
  and pass UEnum validity; dedup slot set (`0x144e13f10`) inserts only **after**
  acceptance (first accepted wins; rejected earlier duplicates don't block);
  skip zero SoulID; require lookup callback `0x144e2a6b0`->`0x144e2d440`
  (soul present in `soul+0x320`) true; emit `{slot,SoulID}` stride `0x0c`.
- `ApplySavedAssignments` `0x144e357c0`: filter, replace `soul+0x190` cache
  pointer, reset `soul+0x140`, insert each pair, refresh cache state, lookup
  SoulID in `soul+0x320`, append looked-up qword (or 0), call downstream
  callbacks `0x144e30f80`/`0x144e33a40`, free old cache.
- `RestoreSearchOwner` `0x144e175b0`: applies saved assignments only when
  `byte[owner+0x1f0]!=0` and save `[owner+0x3d8]` non-null (else calls
  non-saved `0x144e2e4e0`); tail calls `0x144e06500` under
  `+0x1f0`/`+0xc8` checks.
- `RestoreRabbitAssignments` `0x144e16ae0`: caller clears runtime array/count
  and `+0x1f3`/`+0x1fc`/`+0x1f4`, requires `byte[sm+0xc8]==0`, aux object
  from `0x144e03a70` non-null with `float[aux+0x20c]>0`, `byte[sm+0x1f0]!=0`,
  and save non-null. Legacy branch when version `<0x0e` or (version `>=0x0e`,
  RabbitAssignments count 0, RabbitSpotName non-zero); legacy entry MemoID is
  global FName `[0x148b00408]`, SpotName saved `+0x2a8`, bFound saved `+0x2b0`.
  Saved branch copies saved stride-`0x14` array. Loop resolves SpotName via
  enum (skip invalid/0), appends runtime stride-`0x20` entry with
  `extra=FName("Resume")`; found entries stay; unfound + zero MemoID stays
  (`0x144e16e02` jumps to loop tail); unfound + nonzero MemoID calls predicate
  `0x144e0bdb0`, keeps when false, rolls back the appended element when true
  (`dec [arr+8]` at `0x144e16e14` + memmove). This corrects the earlier probe
  note that mislabeled the zero-MemoID branch as rollback.
- `SaveProfile` `0x144e06510`: writes `SaveDataVersion=0x13` at
  `0x144e06799`; calls `WriteToSaveData` when soul getter `0x144e0b870`
  non-null; snapshot gate requires resolved sm non-null, virtual `+0x2e8`
  returns non-zero, `byte[sm+0xc8]==0`, `byte[owner+0x41c]==0`; then calls
  `SnapshotStateToSave(sm, save+0x280)`.
- `CanResumeFromSave` `0x144e181a0`: save owner non-null, `[owner+0x3d8]`
  non-null, version `>=7`, `SearchState.bInProgress!=0`.
- `ResumeFromSave` `0x144e1e040`: same save/version/bInProgress gates; pre
  virtual `+0x2e8(sm)` must be 0; world `0x142f07690` and alcohol
  `0x144d49b10` non-null; sets `word[sm+0x1f0]=0x101` (flag on, snapshot block
  cleared) and `byte[sm+0x1f2]=1`; updates round counter and alcohol; copies
  saved Max/Remaining then calls `Start(sm, saved bWin, 0)`; clears
  `+0x1f1=0`; post virtual `+0x2e8` must be non-zero else rollback restores
  pre-call Max/Remaining, sets `+0x1f2=0`, `+0x1f0=0`, returns false; on
  success copies saved docs-read/bar-drink flags to `+0x211`/`+0x212`, clears
  `+0x1f2=0`, clears save-owner `+0x41c`/`+0x1b7`, returns true.
- Call xrefs verified by scanning `.text` rel32 calls: Snapshot <- `0x144e06810`,
  `0x144e0fdc3`; Write <- `0x144d2ad90`, `0x144e067b4`, `0x144e13929`; Read <-
  `0x144d264d0`, `0x144e11abb`; Get <- `0x144d20bd5`, `0x144e1b545`,
  `0x144e211c5`; Convert <- `0x144e211d2`; SaveProfile <- `0x144e094d3`,
  `0x144e0de47`, `0x144e0e063`; CanResume <- `0x144d1cd1e`, `0x144d909fe`;
  Resume <- `0x144d2764e`, `0x144d7365b`; Filter <- `0x144e357f9`; Apply <-
  `0x144e176c1`; RestoreSearchOwner <- `0x144e15fd0`, `0x144e164b1`;
  RestoreRabbitAssignments <- `0x144e15fc2`, `0x144e164a3`.

### Unresolved / out of modeled scope (honest gaps)

1. Aux object from `0x144e03a70` (r12 in `comiss [r12+0x20c]` at
   `0x144e16be6`) identity/role and why float `+0x20c > 0` gates rabbit
   restore; only gate condition modeled.
2. Non-saved restore path `0x144e16e63` when `sm+0x1f0==0` not modeled.
3. Tail/cache helpers `0x144e2a9c0`, `0x144e365b0`, `0x144e32490`,
   `0x144e30f80`, `0x144e33a40` call-site verified only; not modeled.
4. High-level names of wrappers `0x144e15ce0`/`0x144e16190` and getter
   `0x144e03a70` not recovered.
5. `ResumeFromSave` side effects beyond search gates (round counter `+0x26c`,
   alcohol container writes, `0x144e1d560`, broadcasts) call-site verified
   but not modeled.
6. Predicate `0x144e0bdb0` gameplay meaning only partially analyzed (appears
   to test MemoID against save `+0x180` array or special globals under
   `byte[save+0x17d]`); exposed as caller callback.
7. Runtime value of legacy global FName `0x148b00408` absent from image (BSS);
   modeled as labelled sentinel `LEGACY_GLOBAL_MEMO_FNAME`.
8. Real UEnum index-0 name/value list of `EBCS_SearchModeInteractPointID` not
   dumped; tests use synthetic enum names only.
9. Host-model simplifications documented in
   `docs/rev/p06_agent58_persistence.md`: FNames as resolved strings (`None`
   for zero), native `void` functions returning host-convenience bool, Python
   dict order for sparse map iteration, resume notifications reduced to
   `ResumeOutcome` flags, apply cache side effects dropped.

## Changes

Only frozen new-file names (`p06_agent58_*` / `p06-agent-58`) were added; no
existing files were modified.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `tools/rev/p06_agent58_probe.py` | 50,286 | `b3905349c2e43fb112a13322534fa02fcab94e04fdf26571f684c6f067269369` |
| `tools/rev/p06_agent58_model.py` | 41,454 | `08e8df9dbb931fc82176f4f920bddb81acd34bafe7c392e9ec25402e848845f0` |
| `tests/rev/test_p06_agent58_persistence.py` | 44,632 | `b5ef30b3402f08cc365df3cddcc3485e1e96127787bfbd66ff1660bca4bc42e6` |
| `analysis/rev/p06_agent58_persistence.json` | 82,897 | `c30078223cac7ef3223bec8715ce4fd946ed0bdbd2a451caf23de4ca025db658` |
| `docs/rev/p06_agent58_persistence.md` | 23,865 | `8293e0d7b97e205f9fc5b52355e7beca88885cac93a00a295b0c43f7fbc09a51` |
| `reports/helpers/p06-agent-58.md` | this file | - |

- Probe: static verification of 15 functions (`.pdata` chunk/merged bounds +
  pinned instruction bytes), descriptor layouts, enum anchors/literals, call
  xrefs, and PE sections; writes artifact schema
  `dgps4.p06_agent58.persistence_probe/1`. During final review four targeted
  checks were added (`0x144e210f6` load of `bBarDrinkUsed`, `0x144e1e390` load
  of saved `bBarDrinkUsed`, `0x144e16e10`/`0x144e16e12` predicate branch) and
  misleading notes at `0x144e210f2`/`0x144e210fd`/`0x144e16dfd`/`0x144e16e02`
  were corrected (previous count 228, now 232).
- Model: 37 exports; constants/layouts, dataclasses, `EnumTable`, and the
  recovered functions listed in the Summary. Explicit docstring per function
  with address/gate/caveat notes.
- Tests: 35 tests in 10 classes (layouts/constants, snapshot, write, read,
  get/convert, filter/apply, rabbit restore legacy/v0x0e+, save-profile gates,
  resume gate order/rollback/success, committed artifact assertions). Synthetic
  enum names/IDs only; artifact test reads only the committed JSON (asserts
  `ok=True`, 15 functions, >=228 instruction checks, expected SHA-256/size).

## Verification

Run from `C:\dgps4-a58\repo`:

```powershell
python tools\rev\p06_agent58_probe.py
# wrote C:\dgps4-a58\repo\analysis\rev\p06_agent58_persistence.json
# functions_checked=15 instruction_checks=232 failed=0 errors=0 ok=True

python -m pytest tests\rev\test_p06_agent58_persistence.py -q
# ...................................                              [100%]
# 35 passed, 8 subtests passed in 0.07s

python -m unittest tests.rev.test_p06_agent58_persistence -q
# Ran 35 tests in 0.003s
# OK

python -m py_compile tools\rev\p06_agent58_probe.py tools\rev\p06_agent58_model.py tests\rev\test_p06_agent58_persistence.py
# exit 0
```

Model import check: `len(m.__all__)==37`. JSON artifact check:
`summary={functions_checked: 15, instruction_checks: 232,
instruction_checks_failed: 0, errors: [], ok: True}`.

Failures encountered and resolved before delivery:

- Two initial test expectations were wrong and were fixed after re-reading
  disassembly: (a) enum lookup byte-truncates slots (`0x102` -> slot `2`);
  (b) snapshot rabbit-assignment loop has no slot-0 guard while the scalar
  `RabbitSpotName` path does.
- Four probe instruction notes were corrected as listed in Changes (zero
  failures after correction).
- Earlier `pytest` was unavailable until `pip install pytest` (9.2.0); same for
  `pefile` 2024.8.26 and `capstone` 5.0.7. No test or probe failures remain.

## Handoff / Next steps

- Owner agent-1 can integrate `tools/rev/p06_agent58_model.py` semantics
  directly for profile save/load and resume gating; the test vectors in
  `tests/rev/test_p06_agent58_persistence.py` are executable expectations
  (all enum/ID values synthetic; replace with real enum dump before runtime
  use).
- Remaining probes for adjacent slices:
  1. Dump the real `EBCS_SearchModeInteractPointID` UEnum values (index 0
     included) from runtime/cooked reflection to replace synthetic enum names.
  2. Identify aux object getter `0x144e03a70` and float `+0x20c` semantics.
  3. Disassemble non-saved restore path `0x144e16e63` and wrappers
     `0x144e15ce0`/`0x144e16190`.
  4. Recover predicate `0x144e0bdb0` gameplay meaning (SaveGame `+0x180`
     array and byte `+0x17d`).
  5. Model read-tail helpers `0x144e365b0`/`0x144e32490`/`0x144e2a9c0` and
     resume side effects (round counter `+0x26c`, alcohol container writes,
     `0x144e1d560`, broadcasts) if downstream parity needs them.
- No console/PS4 runtime verification is claimed for this slice; it is static
  exe evidence plus a host-side deterministic model.
