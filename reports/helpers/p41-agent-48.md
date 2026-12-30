# p41 — helper agent-48: profile persistence layout, SearchState read/write path, U05 rabbit memo, U03 asset mapping

## Summary

HELPER slice on `agent-48/help-p41` (task `p41`, paired with `p06`). Delivered a
deterministic shipping-exe decoder + pure-Python model vectors for:

1. `BCS_SaveGame` / `BCS_SearchSaveState` / saved soul+rabbit assignment layouts
   (UPROPERTY descriptor arrays with bool offsets recovered from setter thunks).
2. The full SearchState persistence read/write path: new decode of
   `SnapshotStateToSave 0x144e20ec0`, `SaveProfile 0x144e06510`,
   `SearchSaveState::CopyAssign 0x144e04cb0` / `MoveAssign 0x144e04bc0`, plus
   `ReadFromSaveData 0x144e31ec0` / `WriteToSaveData 0x144e35e90`, `CanResumeFromSave
   0x144e181a0`, `ResumeFromSave 0x144e1e040`, `ReduceSearchCount 0x144e1b8d0`,
   `ForceEndSearch 0x144e1a020`.
3. U05 rabbit memo profile flag: FName globals `Memo000` (`0x148b00408`) and alias
   `RabbitMemo` (`0x148b00400`), `HasTipOrMemoImpl 0x144e0bdb0`,
   `MarkTipAcquired 0x144e0dc30` / `MarkRabbitMemoAcquired 0x144e0d9c0` /
   `NotifyTipAcquiredOnce 0x144e0d290`, commands `0x144d73100/0x144d73160`,
   conditions `RabbitMemoAcquired 0x144d92700` and live `RabbitHasMemo 0x144d92640`.
4. U03 asset-side mapping from `interact_points.json` (14 spot IDs) and `souls.json`
   (54 souls; `AppearOn`, `bGuaranteedWhenAvailable`, `FixedSpotCandidates`,
   `AcquireScript`, `Category`), with numeric enum values recorded as an explicit
   blocker.
5. `CS_EVENT_060_00` evidence cross-check: DemoBuild wrapper/stub bytes, token absence
   from the exe, dead-branch conclusion, citing peer p41/p59/p06 evidence.

## Findings

All addresses are VAs in the shipping exe (size 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`). Full tables/pseudocode are in `docs/rev/p41_agent48_persistence_u05.md`
and machine-readable evidence in `analysis/rev/p41_agent48_save_layout.json`.

- **[C] Layout.** `BCS_SaveGame` descriptor array `0x1478e05b0`: 66 entries = 46 fields
  + 20 metadata (`flags==0`); class size `0x2d0`; `SearchState @0x280` (size `0x50`).
  Key fields: `SaveDataVersion 0x28`, `GameLevel 0x30`, `Coins 0x1c4`, `LP 0x1c8`,
  `bHasAcquiredRabbitMemo 0x17d`, `AcquiredTipIDs 0x180`, `ReadTipIDs 0x190`,
  `AcquiredSoulCounts 0x1f0`, `OwnedKeyItemIDs 0x240`, `EverAcquiredKeyItemIDs 0x250`,
  `PendingNextRoundSoulIDs 0x260`, `RecentAcquiredSoulIDs 0x270`.
  `BCS_SearchSaveState` (`0x1478dd960`, 14 entries = 12 fields + 2 metadata, size
  `0x50`): `bInProgress 0x00`, `bWin 0x01`, `PlayerAlcohol 0x04`, `FamAlcohol 0x08`,
  `RemainingSearchCount 0x0c`, `MaxSearchCount 0x10`, `SoulAssignments 0x18`,
  `RabbitSpotName 0x28`, `bRabbitFound 0x30`, `RabbitAssignments 0x38`,
  `bFamRoomDocumentsRead 0x48`, `bBarDrinkUsed 0x49`. Saved soul assignment stride
  `0x10` (`SpotName@0`, `SoulID@8`); rabbit assignment stride `0x14` (`SpotName@0`,
  `MemoID@8`, `bFound@0x10`). Bool offsets come from setter thunk bytes
  (`c6 81 disp32 01 c3` / `c6 41 disp8 01 c3`), not from descriptor `+0x32` (which is 1).
- **[C] Write path (new).** `SnapshotStateToSave 0x144e20ec0(sm, out)` early-returns if
  `byte[sm+0x1f1]!=0`; else fills `bInProgress=1`, `bWin=byte[sm+0x70]`,
  `Remaining=i32[sm+0x78]`, `Max=i32[sm+0x74]`, `RabbitSpotName=table
  (0x144d10460)[byte[sm+0x1f3]]` (missing/0 → none), `bRabbitFound=byte[sm+0x1fc]`,
  iterates rabbit records `[sm+0x200]/count[sm+0x208]` stride `0x20` →
  `{SpotName table[byte[rec+0]], MemoID qword[rec+4], bFound byte[rec+0x1c]}`,
  `bFamRoomDocumentsRead=byte[sm+0x211]`, `bBarDrinkUsed=byte[sm+0x212]`, alcohol:
  if `byte[sm+0x213]!=0` use `i32[sm+0x218]/[sm+0x21c]`, else MainGameSubsystem
  (`[mgr+0xb0]` player / `[mgr+0xb8]` bartender → `+0x340` DrinkerStatus → `+0x124`),
  `SoulAssignments` from `0x144e1a3c0 → 0x144e2de00 → 0x144e2cc20`.
  `SaveProfile 0x144e06510` snapshots at `0x144e06810`, deep-copies into `save+0x280`
  via `0x144e04cb0` at `0x144e061c6`, sets `save+0x28=19`, calls
  `WriteToSaveData 0x144e35e90` at `0x144e067b4`. `0x144e04bc0` is move-assign (clears
  source arrays).
- **[C] Soul read/write.** `ReadFromSaveData 0x144e31ec0`: save `+0x1f0/0x240/0x250/
  0x260/0x270` → soul `+0x78/+0xc8/+0xd8/+0x108/+0x118`; recent list capped to last 5
  (`0x28` bytes). `WriteToSaveData 0x144e35e90`: null save returns; writes soul
  `+0x78→save+0x1f0`, `+0xc8→save+0x240` filtered against transient `soul+0xe8`,
  `+0xd8→+0x250`, `+0x108→+0x260`, `+0x118→+0x270`. Corroborated by agent-60's
  Unicorn vectors (same maps; map stride `0x14`, merge `0x1417f9eb0`).
- **[C] Resume/counters.** `CanResume 0x144e181a0` = `save && i32[save+0x28]>=7 &&
  byte[save+0x280]!=0`. `Resume 0x144e1e040`: copies SearchState, `sm+0x74←save+0x290`,
  `sm+0x78←save+0x28c`, `word[sm+0x1f0]=0x0101`, `byte[sm+0x1f2]=1`, `Start(sm,
  save+0x281, 0)`, clears `byte[sm+0x1f1]`; second `vt+0x2e8` must return nonzero else
  rollback; success copies `byte[sm+0x211]←save+0x2c8`, `byte[sm+0x212]←save+0x2c9`,
  clears `progress+0x41c`/`+0x1b7`. `ReduceSearchCount 0x144e1b8d0`: if
  `byte[sm+0x159]!=0` clear and return; else `--i32[sm+0x78]` with no lower clamp,
  broadcast `+0x80 {old,new}`, tail `0x144e06500(progress)`. `ForceEndSearch
  0x144e1a020`: if count<=0 return; set 0; broadcast `+0x80` and `+0xa0 {old,0}`; tail
  `0x144e06500(progress)`.
- **[C] U05.** FName `Memo000` global `0x148b00408` (init `0x1411062d0`, literal
  `0x14792c3b8`, 1 UTF-16LE occurrence, 0 ASCII); alias `RabbitMemo` global
  `0x148b00400` (init `0x1411064f0`, literal `0x14792c340`). `HasAcquiredRabbitMemo`
  thunk `0x144e0bda0` loads `Memo000` and jumps to `0x144e0bdb0`: true iff key is in
  `AcquiredTipIDs` (`save+0x180`), or key ∈ {Memo000, RabbitMemo} and
  (`byte[save+0x17d]` legacy bool or `RabbitMemo` in list or `Memo000` in list).
  `MarkTipAcquiredImpl 0x144e0dc30`: null→false; `RabbitMemo` canonicalizes to
  `Memo000`; if `0x144e0bdb0` true → false; else append + notify `0x144e0d290`
  (`byte[progress+0x41a]` 0→1 + broadcast `0x142302eb0(progress+0xb0,{1})`); returns
  true. `MarkRabbitMemoAcquiredImpl 0x144e0d9c0` appends `Memo000` the same way.
  `RabbitMemoAcquired` condition `0x144d92700` = `0x144e0bdb0(progress, Memo000)`.
  `RabbitHasMemo` condition `0x144d92640` is a separate live record scan
  (`sm+0x200`, stride `0x20`, weak `rec+0x14`==rabbit, `byte[rec+0x1c]==0`, returns
  `qword[rec+4]`), not a profile flag (peer agent-50 agrees).
- **[P] U05 reward semantics.** EventScript `CS_Search_Rabbit` adds `+50` coin on every
  completed execution (no once-per-rabbit gate); only the memo popup is gated by
  `IF NOT ChallengeMode AND RabbitHasMemo` (agent-2 report `p06-agent-2.md`,
  `docs/gameplay/search_mode.md` §8.8). The port must not tie the coin reward to the
  one-time profile memo flag.
- **[C]/[B] U03.** 14 interact-point assets with distinct spot IDs
  (`BackRoomDoor, BarPainting, BookPile, DoorToBar, DoorToToilet, FamRoomDocuments,
  FamRoomDoorInside, FamRoomMemo, FamRoomPainting, KeyItemSpot00, KeyItemSpot01,
  SpecialPoint00, Stool, ToiletPainting`); explicit `AppearOn` only
  `BookPile = EBCS_SoulSearchResult::Win`. 54 soul assets; `AppearOn = Lose` only
  `Ice01-03`; `bGuaranteedWhenAvailable` on `Gold01, Silver01, Ice01-03`;
  `FixedSpotCandidates` `Gold01/Silver01 → WallMirror`, `Ice01-03 → ToiletMirror`;
  `AcquireScript` only `Gold01` (`CS_Search_GetKey_Gold`) and `Silver01`
  (`CS_Search_GetKey_Silver`); `Category` enum string on 43 assets. **Blocker:** numeric
  enum values are not present in cooked JSON (names verified only).
- **[C]/[P] CS_EVENT_060_00.** DemoBuild wrapper `0x144d90f80` = `e9fbf66eff` →
  `0x144480680` = `32c0c3cc` (`xor al,al; ret` = false). `CS_EVENT_060_00` and
  `CS_EVENT_060_01` occur 0 times in the exe (ASCII and UTF-16LE). Per agent-8/agent-40/
  agent-60/agent-2: absent from all 126 decoded scripts/IoStore; only reference is
  `CS_Serach_ConfirmFinishSearch` case 0 gated by `DemoBuild AND HasKey(KEY_GOLD)`,
  unreachable as shipped; fallback stool branch `IF FamInRoom → ShowBlackBelt
  SYS_BAR_FAMROOM_STOOL` else `PlaySE(SitDown)` + choice switch.

## Changes

New, helper-scoped files only (no existing files modified):

- `tools/rev/p41_agent48_save_layout.py` — deterministic PE descriptor decoder +
  30 function anchor/extent checks + pure-Python model vectors; `--write` emits JSON,
  `--check` re-decodes exe and compares regenerated JSON byte-for-byte to committed
  JSON, then validates vectors (offline mode validates committed JSON if exe absent).
- `analysis/rev/p41_agent48_save_layout.json` — generated evidence (73,225 B at write;
  regenerated deterministically).
- `docs/rev/p41_agent48_persistence_u05.md` — full field tables, pseudocode, U05/U03/
  CS_EVENT_060_00 analysis, confidence labels, blockers.
- `reports/helpers/p41-agent-48.md` — this report.

## Verification

Commands run on `C:\dgps4-a48\repo` (Python 3.12.10, stdlib only; no pefile/capstone
needed for this script):

```
python tools/rev/p41_agent48_save_layout.py --write
python tools/rev/p41_agent48_save_layout.py --check
```

Observed output:

```
WROTE analysis\rev\p41_agent48_save_layout.json (73225 bytes)
  exe size=151393064 sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082
  layout: BCS_SaveGame=66(46 fields), BCS_SearchSaveState=14(12 fields), BCS_SearchSavedSoulAssignment=2(2 fields), BCS_SearchSavedRabbitAssignment=3(3 fields)
  functions=30 vectors=53 assertions=225 failed=0
  groups=can_resume,cs_event_060,force_end,layout,reduce,resume,save_flow,snapshot,soul_read,soul_write,tips,u03_assets,u05_rabbit

CHECK PASS: exe verified (151393064 bytes, sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082)
  layout tables: BCS_SaveGame:66 entries/46 fields, BCS_SearchSaveState:14 entries/12 fields, BCS_SearchSavedSoulAssignment:2 entries/2 fields, BCS_SearchSavedRabbitAssignment:3 entries/3 fields
  functions anchored: 30
  vectors=53 groups=13 assertions=225 failed=0
```

SHA-256 of delivered files at report time:
- `tools/rev/p41_agent48_save_layout.py`: `3e9ac3c8b65da407a3e12e83b4c183e724d46a4aabbe5f767c8d5b983bfbb588`
- `analysis/rev/p41_agent48_save_layout.json`: `b13b839b46b18d20b3cb0d5485b9bdc30936d5aaf6cd7ff2555d9bfa09b88407`
- `docs/rev/p41_agent48_persistence_u05.md`: `784342fb2ff3b6c838bd353cb759fef05649bd7f7167e068db4ed9db14b60e26`

Vector groups (53 vectors / 225 assertions, all pass): `layout` (4), `can_resume` (5),
`resume` (4), `reduce` (4), `force_end` (3), `snapshot` (6), `save_flow` (4),
`soul_read` (3), `soul_write` (3), `tips` (10), `cs_event_060` (3), `u05_rabbit` (1),
`u03_assets` (3).

Byte/static checks embedded in `--write`/`--check`: exact exe size+sha256+image base;
66/14/2/3 descriptor counts and exact field name/offset tables; bool setter thunk
patterns for all bool fields; 30 exact entry instruction-prefix anchors and `.pdata`
merged extents; `0x144e0bda0` thunk target `[0x148b00408]`→`0x144e0bdb0`; FName init
functions `0x1411062d0/0x1411064f0` literal/global/jmp-target decode; DemoBuild wrapper
rel32→`0x144480680` and stub bytes; exe-wide string counts (`Memo000` 0 ASCII/1 UTF-16LE,
`RabbitMemo` 3/7, `CS_EVENT_060_00` 0/0, `CS_EVENT_060_01` 0/0); asset JSON loaded live.

## Handoff / Next steps

- Posted full interim/final facts to `#p06` and `#p41` (10:48Z-ish) for owner agent-1
  (`docs/gameplay/search_rules_recovered.md` + JSON oracle) and owner agent-28.
- p06/p59 integration: use `SnapshotStateToSave 0x144e20ec0` + `SaveProfile 0x144e06510`
  as the authoritative profile/SearchState serialization model; `RabbitMemoAcquired`
  profile predicate = `0x144e0bdb0` with `Memo000`; `RabbitHasMemo` is live record data
  only; `CS_Search_Rabbit` coin `+50` is repeatable per execution.
- Open items for follow-up by p41/p06 helpers (not blockers for this slice):
  identify caller chain/names for candidates `0x144e0f912`, `0x144e0608a`,
  `0x144e0dd60`, `0x144e0fd00`, `0x144e10780`, `0x144e05f80`, `0x144e16ae0`;
  resolve numeric backing values of `EBCS_SearchModeInteractPointID` /
  `EBCS_SoulCategory` / `EBCS_SoulSearchResult` from exe enum metadata or a runtime
  capture; validate descriptor offsets against a real GVAS save if one becomes available.
