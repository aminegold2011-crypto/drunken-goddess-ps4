# p41 agent-48 — profile persistence layout, SearchState read/write path, U05 rabbit memo natives and U03 asset mapping

Helper slice for task `p41` (RE squad: search/collection function dossier), paired with
`p06` (search rules). Branch `agent-48/help-p41`.

Source of truth: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(size `151,393,064` B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`). All RVA/VAs below are absolute VAs in that image.
Deterministic reproducer and vectors:
`tools/rev/p41_agent48_save_layout.py` → `analysis/rev/p41_agent48_save_layout.json`.

Confidence labels used below: **[C]** confirmed from shipping-exe bytes decoded by the
reproducer (with the entry anchor recorded), **[P]** peer-verified evidence cited from
another helper/owner report, **[H]** hypothesis / not fully named, **[B]** blocker.

---

## 1. [C] `BCS_SaveGame` UPROPERTY layout

Property descriptor array at `0x1478e05b0`: **66 entries = 46 real fields + 20 metadata
entries**. Metadata entries have `FPropertyFlags == 0` (keys, `UnderlyingType`, struct
metadata, array inner placeholders) and are filtered out. Descriptor format:
`+0x00` name `const char*`, `+0x10` flags `u64`, `+0x18` type byte, `+0x30` `u16=1`,
`+0x32` `u16` offset (non-bool), `+0x34` `u32` owning-struct size for bools (`0x2d0`),
`+0x38` bool setter thunk. Bool offsets are **not** in `+0x32` (it is `1`); they are
decoded from the setter thunk (`c6 81 disp32 01 c3` / `c6 41 disp8 01 c3`), all 12
SaveGame bools and 5 SearchSaveState bools verified this way.

Class size: `0x2d0`. Metadata indices: 8, 9, 11, 13, 15, 16, 18, 19, 21, 23, 31, 49, 54,
55, 57, 59, 61, 63.

| off | name | type | off | name | type |
|---|---|---|---|---|---|
| `0x28` | SaveDataVersion | int32 | `0x178` | bHasSeenFamRuleSuggest | bool |
| `0x2c` | ClearRoundIndex | int32 | `0x179` | bHasSeenDrinkDeckHelp | bool |
| `0x30` | GameLevel | int32 | `0x17a` | bHasSeenFirstPlayHelp | bool |
| `0x34` | LevelWinCount | int32 | `0x17b` | bHasSeenLevelHelp | bool |
| `0x38` | ChallengeMaxStartedInternalLevel | int32 | `0x17c` | bHasSeenFamTrickHelp | bool |
| `0x3c` | ChallengeBattleRound | int32 | `0x17d` | bHasAcquiredRabbitMemo | bool (legacy) |
| `0x40` | bChallengeBattleUsesLevel4 | bool | `0x180` | AcquiredTipIDs | TArray\<FName\> |
| `0x44` | ChallengeBGMGameLevel | int32 | `0x190` | ReadTipIDs | TArray\<FName\> |
| `0x48` | EachRoundWinCounts | TMap | `0x1a0` | SeenPaintingIDs | TArray\<FName\> |
| `0x98` | UnlockedDrinkIDs | TArray\<int32\> | `0x1b0` | bHasPressedChallengeButton | bool |
| `0xa8` | CurrentSkillItemIDs | TArray\<int32\> | `0x1b1` | bFamInRoom | bool |
| `0xb8` | SkillItemRanks | TMap | `0x1b2` | bFamRoomMorningTalkPending | bool |
| `0x108` | SeenSkillRanks | TMap | `0x1b4` | OneNightCount | int32 |
| `0x158` | AchievedEndingIDs | TArray | `0x1b8` | bHasWonAgainstFam | bool |
| `0x168` | EndingIDsReachedThisRun | TArray | `0x1bc` | AlcoholMax | int32 |
| `0x1c0` | PersistentAlcoholMaxBonus | int32 | `0x240` | OwnedKeyItemIDs | TArray\<FName\> |
| `0x1c4` | Coins | int32 | `0x250` | EverAcquiredKeyItemIDs | TArray\<FName\> |
| `0x1c8` | LP | int32 | `0x260` | PendingNextRoundSoulIDs | TArray\<FName\> |
| `0x1cc` | InitialActiveTrickCount | int32 | `0x270` | RecentAcquiredSoulIDs | TArray\<FName\> |
| `0x1d0` | PlayerLevel | int32 | `0x280` | SearchState | BCS_SearchSaveState struct (size `0x50`) |
| `0x1d4` | TotalXP | int32 | `0x1d8` | Difficulty | enum |
| `0x1dc` | RunAlcoholConsumed | int32 | `0x1e0` | bBarDrinkBonusPending | bool |
| `0x1e8` | LastSavedTime | FDateTime | `0x1f0` | AcquiredSoulCounts | TMap\<FName,int32\> |

Full machine-readable table incl. descriptor VAs, flags, setter thunks and metadata
entries is in `analysis/rev/p41_agent48_save_layout.json` → `layout`.

### [C] `BCS_SearchSaveState` (descriptor array `0x1478dd960`, 14 entries = 12 fields + 2 struct metadata, size `0x50`)

| rel | save abs | name | type | bool setter |
|---|---|---|---|---|
| `0x00` | `0x280` | bInProgress | bool | `0x144479ea0` |
| `0x01` | `0x281` | bWin | bool | `0x144b6d5d0` |
| `0x04` | `0x284` | PlayerAlcohol | int32 | |
| `0x08` | `0x288` | FamAlcohol | int32 | |
| `0x0c` | `0x28c` | RemainingSearchCount | int32 | |
| `0x10` | `0x290` | MaxSearchCount | int32 | |
| `0x18` | `0x298` | SoulAssignments | TArray\<BCS_SearchSavedSoulAssignment\> (ptr `0x298`, count `0x2a0`, max `0x2a4`, stride `0x10`) | |
| `0x28` | `0x2a8` | RabbitSpotName | FName (qword) | |
| `0x30` | `0x2b0` | bRabbitFound | bool | `0x144afe130` |
| `0x38` | `0x2b8` | RabbitAssignments | TArray\<BCS_SearchSavedRabbitAssignment\> (ptr `0x2b8`, count `0x2c0`, max `0x2c4`, stride `0x14`) | |
| `0x48` | `0x2c8` | bFamRoomDocumentsRead | bool | `0x144cebea0` |
| `0x49` | `0x2c9` | bBarDrinkUsed | bool | `0x144cecb10` |

Metadata indices 6 and 10 are the inner struct descriptors
`BCS_SearchSavedSoulAssignment` (`0x1478dc3a0`, 2 fields: `SpotName @0x0`, `SoulID @0x8`,
stride `0x10`) and `BCS_SearchSavedRabbitAssignment` (`0x1478db520`, 3 fields:
`SpotName @0x0`, `MemoID @0x8`, `bFound @0x10`, stride `0x14`).

---

## 2. [C] Function catalog (anchors + `.pdata` extents)

All 30 anchors and sizes are re-checked by the script (`--check` fails on any drift).

| name | VA | size | notes |
|---|---|---|---|
| BCS_SoulSubsystem::ReadFromSaveData | `0x144e31ec0` | 1474 | loads save+0x1f0/240/250/260/270 into soul+0x78/c8/d8/108/118; caps recent to last 5 |
| BCS_SoulSubsystem::WriteToSaveData | `0x144e35e90` | 677 | writes soul transient → save; null save returns |
| BCS_SearchModeSubsystem::CanResumeFromSave | `0x144e181a0` | 55 | `save && i32[save+0x28]>=7 && byte[save+0x280]!=0` |
| BCS_SearchModeSubsystem::ResumeFromSave | `0x144e1e040` | 1103 | restores SearchMode transient from `save+0x280` (see §4) |
| BCS_SearchModeSubsystem::ReduceSearchCount | `0x144e1b8d0` | 101 | skip-flag + decrement + broadcast (see §4) |
| BCS_SearchModeSubsystem::ForceEndSearch | `0x144e1a020` | 95 | zero count + broadcasts on `+0x80` and `+0xa0` |
| ResolveProgressSave | `0x144e1a2a0` | 159 | subsystem resolver; progress object holds save at `+0x3d8` |
| **SearchMode::SnapshotStateToSave** | `0x144e20ec0` | 888 | **write path**: SearchMode transient → `BCS_SearchSaveState` (see §3) |
| **PlayerProgress::SaveProfile** | `0x144e06510` | 1294 | fills save fields, snapshot → `save+0x280`, version=19, soul write |
| SearchSaveState::CopyAssign | `0x144e04cb0` | 324 | deep-copies 0x50 struct (arrays stride 0x10/0x14) |
| SearchSaveState::MoveAssign | `0x144e04bc0` | 235 | moves struct, zeroes source arrays |
| PlayerProgress::ApplyLoadedProfileCandidate | `0x144e0f912` | 1003 | **[H]** copies `+0x280` via 0x144e04cb0; sets `+0x1d0/+0x1d4/+0x1d8/+0x1b4` from progress `+0x24c/+0x250/+0x254/+0x260`; caller chain not named |
| PlayerProgress::CopyFromSourceCandidate | `0x144e0608a` | 597 | **[H]** copies bytes `+0x1b1/+0x1b2/+0x1e0` and `+0x280` struct from an rdi-shaped source into save |
| BCS_SaveGame::GetSaveData | `0x144e09c70` | 191 | `[progress+0x3e0]` override, else `[progress+0x3d8]` unless `byte[progress+0x3f0]!=0` |
| Progress::HasTipOrMemoImpl | `0x144e0bdb0` | leaf (not in `.pdata` starts; decoded to `0x144e0be4a`) | tip/memo predicate (§5) |
| Progress::HasAcquiredRabbitMemoThunk | `0x144e0bda0` | thunk | `mov rdx,[0x148b00408]` ("Memo000"); `jmp 0x144e0bdb0` |
| Progress::MarkRabbitMemoAcquiredImpl | `0x144e0d9c0` | 289 | append Memo000 + notify |
| Progress::MarkTipAcquiredImpl | `0x144e0dc30` | 292 | alias canonicalization + append + notify |
| Progress::NotifyTipAcquiredOnce | `0x144e0d290` | 47 | `byte[progress+0x41a]` 0→1, broadcast `0x142302eb0(progress+0xb0,{1})` |
| Progress::HasReadTipCandidate | `0x144e0dd60` | 405 | **[H]** calls 0x144e09c70, 0x144e0bdb0 then scans `save+0x190` ReadTipIDs |
| Progress::ReadSaveSearchFlagsCandidate | `0x144e0fd00` | 248 | **[H]** reads `byte[save+0x280]` |
| Progress::BigSyncCandidate / SyncFromSourceCandidate / ScanRabbitRecordsCandidate | `0x144e10780` / `0x144e05f80` / `0x144e16ae0` | 3514 / 863 / 2758 | **[H]** writer/scan candidates touching save fields / `+0x2a8..+0x2c0`; not fully named |
| Condition::RabbitMemoAcquired::Evaluate | `0x144d92700` | 60 | progress=weak(world+0x1f8); `0x144e0bdb0(progress, Memo000)` |
| Condition::RabbitHasMemo::Evaluate | `0x144d92640` | 143 | separate live record scan (§5) |
| Command::MarkRabbitMemoAcquired | `0x144d73100` | 42 | ctx→progress→`0x144e0d9c0`; returns false |
| Command::MarkTipAcquired | `0x144d73160` | 55 | ctx→progress; key=`[cmd+0x98]`; `0x144e0dc30`; returns false |
| Condition::DemoBuild wrapper/stub | `0x144d90f80` → `0x144480680` | 5 / 4 | `e9 fb f6 6e ff` → `32 c0 c3 cc` (`xor al,al; ret` = false) |

Wrapper→impl bindings (UFUNCTION thunks, peer table
`origin/agent-28/p41:analysis/rev/native_function_tables.json`): ReadFromSaveData
`0x144d26460→0x144e31ec0`, WriteToSaveData `0x144d2ad20→0x144e35e90`,
CanResume `0x144d1cd00→0x144e181a0`, Resume `0x144d27630→0x144e1e040`, Reduce
`0x144d264f0→0x144e1b8d0`, Start `0x144d2a550`, ForceEndSearch `0x144d1e130`,
HasAcquiredRabbitMemo `0x144d22aa0→0x144e0bda0`, MarkRabbitMemoAcquired
`0x144d24920→0x144e0d9c0`, HasAcquiredTip `0x144d22ad0→0x144e0bdb0`,
MarkTipAcquired `0x144d24a00→0x144e0dc30`. The wrapper bodies for the memo commands
were also inspected: they return `AL=0` (Execute handled semantics).

---

## 3. [C] Save write path: `SnapshotStateToSave` → `CopyAssign` → `WriteToSaveData`

`SaveProfile 0x144e06510(progress, bool)` fills the save game fields from the progress
subsystem (e.g. `save+0x1bc ← clamp(i32[progress+0x23c]+i32[progress+0x240])`,
`+0x1c0 ← +0x240`, `+0x1c4 ← +0x238`, `+0x1c8 ← +0x244`, `+0x2c ← +0x270`,
`+0x30 ← +0x19c`, `+0x98` unlocked drinks, `+0x1d0/+0x1d4/+0x1d8/+0x1b4`, ...), then:

1. builds a local `BCS_SearchSaveState` with `SnapshotStateToSave` (`0x144e20ec0`,
   called at `0x144e06810`),
2. copies it into `save+0x280` with `CopyAssign` (`0x144e04cb0`, called at `0x144e061c6`),
3. sets `save+0x28 = 0x13` (SaveDataVersion = 19) at `0x144e06799`,
4. resolves the soul subsystem (`0x144e0b870`) and calls `WriteToSaveData`
   (`0x144e35e90`) at `0x144e067b4`.

### `SnapshotStateToSave(sm=rcx, out=rdx)` — `0x144e20ec0`

```
if byte[sm+0x1f1] != 0: return                  # resume-in-progress guard
out.bInProgress = true                           # byte [out+0x00] = 1
out.bWin        = byte[sm+0x70]                  # [out+0x01]
out.RemainingSearchCount = i32[sm+0x78]          # [out+0x0c] CurrentCanSearchCount
out.MaxSearchCount       = i32[sm+0x74]          # [out+0x10]
table = 0x144d10460()                            # name/spot table (FName lookup 0x141415bd0)
idx = byte[sm+0x1f3]
out.RabbitSpotName = idx ? table[idx] : None     # [out+0x28]; empty lookup -> NAME_None (0x146922a20 = "")
out.bRabbitFound   = byte[sm+0x1fc]              # [out+0x30]
out.RabbitAssignments = []
for rec in sm+0x200 (count sm+0x208, stride 0x20):
    e = append 0x14-byte element
    e.SpotName = table[byte[rec+0x00]]           # FName
    e.MemoID   = qword[rec+0x04]                 # FName
    e.bFound   = byte[rec+0x1c]
out.bFamRoomDocumentsRead = byte[sm+0x211]       # [out+0x48]
out.bBarDrinkUsed         = byte[sm+0x212]       # [out+0x49]
mgr = world ? MainGameSubsystem(world) : null    # 0x142f07690 -> 0x144d49b10
if byte[sm+0x213] != 0:
    out.PlayerAlcohol = i32[sm+0x218]            # [out+0x04]
    out.FamAlcohol    = i32[sm+0x21c]            # [out+0x08]
elif mgr:
    status = [mgr+0xb0](Player)+0x340;  if status: out.PlayerAlcohol = i32[status+0x124]
    status = [mgr+0xb8](Bartender)+0x340; if status: out.FamAlcohol = i32[status+0x124]
soul = 0x144e1a3c0(sm)
if soul:
    tmp = GetSearchAssignments(soul)             # 0x144e2de00
    out.SoulAssignments = 0x144e2cc20(tmp)       # move-assign TArray (stride 0x10)
```

`0x144e04cb0` deep-copies the 0x50-byte struct: scalars `0x00/0x01/0x04/0x08/0x0c/0x10`,
array `0x18` (allocation `count*0x10`, memcpy), qword `0x28`, byte `0x30`, array `0x38`
(allocation `count*0x14`), bytes `0x48/0x49`. `0x144e04bc0` is the move-assign (steals
both arrays and zeros the source).

### `WriteToSaveData(soul=rcx, save=rdx)` — `0x144e35e90`

```
if save == null: return
save+0x1f0 (AcquiredSoulCounts TMap)   <- copy of soul+0x78
save+0x240 (OwnedKeyItemIDs)           <- copy of soul+0xc8, filtered: keep key iff key NOT in transient soul+0xe8
save+0x250 (EverAcquiredKeyItemIDs)    <- copy of soul+0xd8
save+0x260 (PendingNextRoundSoulIDs)   <- copy of soul+0x108
save+0x270 (RecentAcquiredSoulIDs)     <- copy of soul+0x118
```

Corroboration: agent-60 (p41 helper, Unicorn vectors) independently reports the same
field maps plus map element stride `0x14` and sparse-map merge helper `0x1417f9eb0`.

### `ReadFromSaveData(soul=rcx, save=rdx)` — `0x144e31ec0`

Resets transient soul state (`+0x78/+0x80/+0x84/+0x88/+0xa8/+0xac/+0xc0/+0xc8/+0xd0/
+0xd4/+0xd8/+0xe0/+0xe4/+0xe8/+0xf8/+0x108/+0x118/+0x128/+0x130`, `byte+0x31a=0`),
then:

```
soul+0x78  <- save+0x1f0 (AcquiredSoulCounts)
soul+0xc8  <- save+0x240 (OwnedKeyItemIDs)
soul+0xd8  <- save+0x250 (EverAcquiredKeyItemIDs)
soul+0x108 <- save+0x260 (PendingNextRoundSoulIDs)
soul+0x118 <- save+0x270 (RecentAcquiredSoulIDs); if count>5 keep LAST 5 (0x28 bytes), count=5
call 0x144e2a9c0(soul)        # ClearSearchAssignments
call 0x144e365b0(soul+0x2b0)
byte[soul+0x318] = 0
call 0x144e32490(soul, 0)
weak-ptr housekeeping at soul+0x58 / +0x68
```

---

## 4. [C] Resume / count mutations

### `CanResumeFromSave(rcx)` — `0x144e181a0` (55 B)

```
p = 0x144e1a2a0(this); save = [p+0x3d8]
return save && i32[save+0x28] >= 7 && byte[save+0x280] != 0
```

### `ResumeFromSave(sm=this)` — `0x144e1e040` (1103 B)

Per decoded body (matches agent-27 interim facts in `#p06`, 10:35Z):
- guard `save && i32[save+0x28]>=7 && byte[save+0x280]!=0`; first virtual
  `[vt+0x2e8]` must return 0;
- copies the whole `BCS_SearchSaveState` (`0x280..0x2c9`: bytes `0x280/0x281`, ints
  `0x284/0x288/0x28c/0x290`, soul array ptr `0x298` count `0x2a0` stride `0x10`, qword
  `0x2a8`, byte `0x2b0`, rabbit array ptr `0x2b8` count `0x2c0` stride `0x14`, bytes
  `0x2c8/0x2c9`);
- writes `sm+0x74 (MaxSearchCount) ← save+0x290`, `sm+0x78 (RemainingSearchCount) ←
  save+0x28c`, sets `word[sm+0x1f0]=0x0101`, `byte[sm+0x1f2]=1`, increments
  `CurrentRound`, updates player/bartender status, calls
  `Start(sm, save+0x281 /*bWin*/, 0)` (`0x144e200f0`), clears `byte[sm+0x1f1]`;
- second virtual `[vt+0x2e8]`: if it returns 0 → rollback (`sm+0x74/+0x78` restored,
  `word[sm+0x1f0]=0`, `byte[sm+0x1f2]=0`, return 0);
- success: `byte[sm+0x211] ← save+0x2c8`, `byte[sm+0x212] ← save+0x2c9`, broadcasts on
  changed counts, clears `byte[progress+0x41c]`, `byte[progress+0x1b7]`, return 1.

`Start 0x144e200f0` itself does not touch `save+0x280..0x2c9` (only transient
SearchMode state; peer agent-27/agent-30).

### `ReduceSearchCount(rcx)` — `0x144e1b8d0` (101 B)

```
if byte[this+0x159] != 0: byte[this+0x159] = 0; return
old = i32[this+0x78]; new = old - 1; i32[this+0x78] = new    # signed, NO lower clamp
if old != new: broadcast 0x142302eb0(this+0x80, {old, new})
p = 0x144e1a2a0(this); if p: tail-jmp 0x144e06500(p)
```

### `ForceEndSearch(rcx)` — `0x144e1a020` (95 B)

```
if i32[this+0x78] <= 0: return
old = i32[this+0x78]; i32[this+0x78] = 0
broadcast 0x142302eb0(this+0x80, {old, 0})
broadcast 0x142302eb0(this+0xa0, {old, 0})    # no +0x90 broadcast here
p = 0x144e1a2a0(this); if p: tail-jmp 0x144e06500(p)
```

---

## 5. [C] U05 — rabbit memo profile flag (`Memo000`), alias handling and reward gating

### FName globals (decoded from init functions; literals in UTF-16LE)

| global | init | literal | text |
|---|---|---|---|
| `0x148b00408` | `0x1411062d0` | `0x14792c3b8` | `Memo000` (exactly 1 UTF-16LE occurrence in exe; 0 ASCII) |
| `0x148b00400` | `0x1411064f0` | `0x14792c340` | `RabbitMemo` (7 UTF-16LE, 3 ASCII occurrences elsewhere) |

Both init functions are `lea rdx,[literal]; lea rcx,[global]; jmp 0x141304720` (FName
ctor).

### `HasTipOrMemoImpl(progress=rcx, key=rdx)` — `0x144e0bdb0`

```
save = [progress+0x3e0] ?: (byte[progress+0x3f0]==0 ? [progress+0x3d8] : null)
if save == null or key == 0: return false
if key in save.AcquiredTipIDs (save+0x180, count +0x188, qword elems): return true
if key != global[0x148b00400] ("RabbitMemo") and key != global[0x148b00408] ("Memo000"): return false
if byte[save+0x17d] != 0: return true                  # legacy bHasAcquiredRabbitMemo
if "RabbitMemo" in AcquiredTipIDs: return true
if "Memo000" in AcquiredTipIDs: return true
return false
```

`HasAcquiredRabbitMemo` (`0x144e0bda0` thunk → `Set rdx=Memo000`; `jmp 0x144e0bdb0`)
therefore returns true iff `AcquiredTipIDs` contains `Memo000`, **or** the legacy bool
`bHasAcquiredRabbitMemo` is set, **or** the list contains the alias `RabbitMemo`.
The `RabbitMemoAcquired` condition (`0x144d92700`) calls the same impl with `Memo000`
using `progress = weak(world+0x1f8)`.

### `MarkTipAcquiredImpl(progress=rcx, key=rdx)` — `0x144e0dc30` and `MarkRabbitMemoAcquiredImpl` — `0x144e0d9c0`

```
MarkTipAcquired:
  if key == 0: return false
  if key == "RabbitMemo": key = "Memo000"        # alias canonicalization (tail-call self)
  save = 0x144e09c70(progress) (or resolved default save)
  if save == null: return false
  if 0x144e0bdb0(progress, key): return false     # already acquired (incl. legacy bool/alias)
  append key to save+0x180 (grow 0x14113f360 if count==cap); count++
  call 0x144e0d290(progress)                      # notify once
  return true
MarkRabbitMemoAcquired:
  key = "Memo000"; if key=="RabbitMemo" (dead, compiled generic path) tail-call;
  if 0x144e0bdb0(progress, key): return false; append Memo000; notify; return true
NotifyTipAcquiredOnce (0x144e0d290):
  if byte[progress+0x41a]==0: byte[progress+0x41a]=1; broadcast 0x142302eb0(progress+0xb0, {byte 1})
```

Command wrappers `0x144d73160` (MarkTipAcquired, key from `[cmd+0x98]`) and
`0x144d73100` (MarkRabbitMemoAcquired) return false as UFunction Execute semantics
(agent-50/agent-35 same conclusion).

### Rabbit interaction — reward vs memo popup

- `RabbitHasMemo` condition (`0x144d92640`) is **not** the profile flag. It resolves the
  SearchMode subsystem via world `+0x1e8`, calls `0x144e1a340`, and scans live records
  `[sm+0x200]` / count `[sm+0x208]` stride `0x20`: record matches when weakptr
  `rec+0x14` resolves to the rabbit and `byte[rec+0x1c]==0` (not yet found); it returns
  `qword[rec+4]` (MemoID). Independently confirmed by agent-50 raw-PE byte facts.
- EventScript `CS_Search_Rabbit` (`/Game/Bacchus/EventScript/Search/CS_Search_Rabbit`,
  peer agent-2 report `reports/helpers/p06-agent-2.md` and
  `docs/gameplay/search_mode.md` §8.8): every completed execution plays
  `TROPHY_32`/`SE TrickCardVanish`/vanish, waits, shows coin panel, `AddCoin(50)`,
  hides panel — **no once-per-rabbit gate**; `AddCoin(50)` is added on each execution.
  Only the memo popup is gated: `IF NOT ChallengeMode AND RabbitHasMemo` → black belt
  `SYS_BAR_DISCOVERYUSAGI`, wait 2.0, `SE Memo_Open`, `ShowRabbitMemo`.
- `BP_InteractObject_Rabbit` has no ubergraph (only Show/HideCoinPanel helpers;
  agent-2) — the Script is the whole behavior.

Implication for the port: piggybacking the reward on the first-time profile memo flag
would be wrong; the +50 coin repeats every search, while only the black-belt/memo
presentation checks live per-rabbit `RabbitHasMemo` and ChallengeMode.

---

## 6. [C]/[B] U03 — asset-side enum/fixed-spot mapping

From `analysis/gameplay/extracted/data/interact_points.json` and `souls.json` (both
loaded and asserted by the script):

- **14** `BCS_InteractPointDataAsset` assets, `SpotID` enum names:
  `BackRoomDoor, BarPainting, BookPile, DoorToBar, DoorToToilet, FamRoomDocuments,
  FamRoomDoorInside, FamRoomMemo, FamRoomPainting, KeyItemSpot00, KeyItemSpot01,
  SpecialPoint00, Stool, ToiletPainting`. Explicit `AppearOn` exists only on
  `DA_InteractPoint_BookPile` = `EBCS_SoulSearchResult::Win`. `DA_InteractPoint_DoorToToilet`,
  `FamRoomDocuments`, `FamRoomMemo` carry `bIsEnabled=false`; `DA_InteractPoint_Stool`
  runs `CS_Serach_ConfirmFinishSearch`.
- **54** `BCS_SoulDataAsset` assets. `Category` enum string on 43 (`Special`, `Unique`;
  common souls omit it and are identified by prefix per `search_mode.md`).
- `AppearOn` on exactly 3: `DA_Soul_Unique_Ice01/02/03` = `EBCS_SoulSearchResult::Lose`.
- `bGuaranteedWhenAvailable=true` on 5: `Gold01`, `Silver01`, `Ice01`, `Ice02`, `Ice03`.
- `FixedSpotCandidates`: `Gold01`, `Silver01` → `EBCS_SearchModeInteractPointID::WallMirror`;
  `Ice01-03` → `ToiletMirror`.
- `AcquireScript`: only `Gold01` → `/Game/Bacchus/EventScript/Search/CS_Search_GetKey_Gold`,
  `Silver01` → `/Game/Bacchus/EventScript/Search/CS_Search_GetKey_Silver`.
- **[B] Numeric enum values**: cooked JSON stores `EBCS_SearchModeInteractPointID`,
  `EBCS_SoulCategory`, `EBCS_SoulSearchResult` as enum **names only**; numeric backing
  values were not found in `analysis/gameplay/*.json` and are not guessed here. This
  also applies to the SearchMode spot table (agent-27/30: `0x144d10460` table indexed by
  byte for `WallMirror`/`ToiletMirror` etc.) — name-level mapping verified, numeric
  mapping needs enum metadata or a runtime capture.
- Note: `interact_points.json` (14 DA assets) and the SearchMode spot table are
  distinct lists; spot names like `WallMirror`/`ToiletMirror`/`PaintingLeft`/
  `PaintingRight` appear only via `FixedSpotCandidates`/search-mode tables, not as DA
  assets.

---

## 7. [C]/[P] `CS_EVENT_060_00` behavior

- **[C]** `DemoBuild` condition wrapper `0x144d90f80` = `e9 fb f6 6e ff` → target
  `0x144480680` = `32 c0 c3 cc` (`xor al,al; ret`) → always **false**.
- **[C]** `CS_EVENT_060_00` and `CS_EVENT_060_01` occur **0** times in the exe as ASCII
  or UTF-16LE.
- **[P]** Peer evidence (agent-8 `docs/rev/p41_agent8_emulation.md`, agent-40 p59 report,
  agent-60, agent-2): both tokens are absent from the 126 decoded EventScript assets,
  `data_assets.json` and IoStore. The only reference to `CS_EVENT_060_00` is the case-0
  branch of `CS_Serach_ConfirmFinishSearch` gated by `DemoBuild AND HasKey(KEY_GOLD)`.
  Since `DemoBuild` is a false stub, that branch is unreachable dead code as shipped.
  There is no exe/data fallback for `CS_EVENT_060_00`. The reachable stool branch is:
  `IF FamInRoom → ShowBlackBelt SYS_BAR_FAMROOM_STOOL`, else `PlaySE(SitDown)` + choice
  switch. `CS_EVENT_060_01` exists in cooked assets and is referenced only by
  `CS_EVENT_070_00` export 43 (peer agent-40).
- Port guidance: do not invent a script body for the missing target; implement the
  reachable stool/finish-search branch and treat case 0 as dead under the shipped
  DemoBuild=false condition.

---

## 8. Verification and reproducibility

```
python tools/rev/p41_agent48_save_layout.py --write
python tools/rev/p41_agent48_save_layout.py --check
```

- `--write` output: exe size/sha256 verified; layout
  `BCS_SaveGame=66(46 fields)`, `BCS_SearchSaveState=14(12 fields)`,
  `BCS_SearchSavedSoulAssignment=2(2)`, `BCS_SearchSavedRabbitAssignment=3(3)`;
  functions=30; vectors=53; assertions=225; failed=0; 13 groups
  (`can_resume, cs_event_060, force_end, layout, reduce, resume, save_flow, snapshot,
  soul_read, soul_write, tips, u03_assets, u05_rabbit`).
- `--check` re-decodes the exe and compares the regenerated JSON byte-for-byte with
  `analysis/rev/p41_agent48_save_layout.json`, then validates all vectors. When the exe
  is absent (CI), it validates the committed JSON structure and vectors and prints an
  offline PASS note.

### Limits / blockers / open items

- **[B] Numeric enum values** for U03 enums not located in repo JSON (see §6).
- **[B] No GVAS/cooked save sample** available on this VM; descriptor offsets are
  cross-checked only against shipping-exe descriptors and native field accesses, not
  against an actual serialized save file.
- **[H]** Candidate functions `0x144e0f912`, `0x144e0608a`, `0x144e0dd60`,
  `0x144e0fd00`, `0x144e10780`, `0x144e05f80`, `0x144e16ae0` are anchored but only
  partially characterized; their names are hypotheses. The fully decoded write chain
  (`0x144e06510` → `0x144e20ec0` → `0x144e04cb0` → `0x144e35e90`) and the read/resume/
  count functions are the ones backed by full-body decode + vectors.
- `HasTipOrMemoImpl 0x144e0bdb0` and thunk `0x144e0bda0` have no `.pdata` chunk; their
  anchors are verified at the exact VA and the function end `0x144e0be4a` came from
  linear disassembly (recorded as size null in JSON; agent-50 reports the same body).
- Map iteration internals for `AcquiredSoulCounts` (TMap) are modeled at map level;
  element stride `0x14` and merge helper `0x1417f9eb0` are confirmed by agent-60's
  Unicorn vectors, not re-emulated here.
