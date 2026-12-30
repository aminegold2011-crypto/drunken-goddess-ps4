# p06 helper (agent-27) — U01/U09 search-mode subsystem state machine evidence

Static PE decode and Unicorn execution evidence for the `BCS_SearchModeSubsystem`
U01 slice (resume/start/force-end/query state machine) and the remaining U09
slice (alcohol-status thresholds and search-count recomputation) of task p06.

## Source and reproducibility

- Binary: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  (the original Windows UE 5.8 shipping build; never committed to git)
- Size: `151393064` bytes
- SHA-256: `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- Image base: `0x140000000`, entry point: `0x1467cb628`, `.text` VA `0x140001000`
- Tool versions recorded in the JSON: Python `3.12.10`, capstone `5.0.7`,
  pefile `2024.8.26`, unicorn `2.1.4`
- Probe: `tools/rev/p06_agent27_probe.py`
  - `python tools/rev/p06_agent27_probe.py --check` →
    `STATIC: 99/99` (exit 0)
  - `python tools/rev/p06_agent27_probe.py --emit --out analysis/rev/p06_agent27_u01_u09.json`
    → `STATIC: 99/99`, `VECTORS: 85/85`, `ASSERTIONS: 555/555`,
    `STUB_BOUNDARIES: 32`, output 268423 bytes, SHA-256
    `9c1a01e586fa09f58621de461dd37874f569574b6e80178344178f936d7becc0`
- Derived evidence only: `analysis/rev/p06_agent27_u01_u09.json`
  (schema `p06_agent27_u01_u09_v1`). No original EXE/asset bytes are committed.
- Tests: `tests/rev/test_p06_agent27_u01_u09.py` (19 tests; JSON-only models plus
  optional live `--check`). See the report for exact command outputs.

## Method and coverage

Two independent layers are combined:

1. **Static decode** (`pyelftools`-free PE mapping with `pefile`/`capstone`):
   function entry verification in `.text`, first 32-byte hex + SHA-256 per body,
   wrapper jump checks, exact bytes of tiny bodies, string literals
   (`SEARCH_COUNT`, `TOILET_SEARCH`, `OnUpdateAlcohol`), 39 key instruction-byte
   anchors at the exact branch/store/arithmetic sites relied on below (for
   example `Start` guard `0x144e200fa` = `80 b9 f1 01 00 00 00`,
   `ResumeFromSave` flags store `0x144e1e22b` = `66 c7 87 f0 01 00 00 01 01`,
   `OnUpdateAlcohol` `idiv` `0x144e20e45` = `f7 b9 08 02 00 00`), float
   constants (`1.0f`, `0.6f`, `0.2f`), and reflection property descriptors
   parsed from the class registration records (offset = parsed `f30 >> 16`,
   bool bitfield metadata skipped).
2. **Unicorn execution** of the shipping x86-64 bodies with synthetic objects
   and logged stubs for external engine services. There are **85 vectors** in 9
   groups and **555 assertions** (all passing):

| Group | Vectors | Assertions |
|---|---:|---:|
| `U01_canresume` | 7 | 15 |
| `U01_start` | 12 | 108 |
| `U01_resume` | 12 | 176 |
| `U01_forceend` | 5 | 22 |
| `U01_simple` | 8 | 13 |
| `U01_setkey` | 4 | 24 |
| `U01_chobi_queries` | 12 | 40 |
| `U09_onupdate` | 14 | 69 |
| `U09_status` | 11 | 88 |
| **Total** | **85** | **555** |

The probe records every stubbed call (name, VA, register arguments, return) and
its 32 distinct stub boundaries; this is the exact execution boundary of the
evidence (see Limits).

## Confirmed reflection offsets

Parsed from class registration records in the shipping EXE. Counts in
parentheses are `offset_bearing_property_records / raw_property_slots_scanned`;
the raw slot arrays also contain map/array wrapper metadata records (`q30==1`,
no byte offset) and type codes outside the offset-bearing set, and properties
not listed here are unrelated to this slice (or bool bitfields without a direct
byte offset).

| Class (registration VA / func) | Property offsets used in this slice |
|---|---|
| `BCS_SearchModeSubsystem` (`0x1478faf90` / `0x144d061c0`, 15/20) | `MainGamePlayer` `0x68`, `MaxSearchCount` `0x74`, `CurrentCanSearchCount` `0x78`, `OnSearchCountChanged` `0x80`, `OnMaxSearchCountChanged` `0x90`, `OnSearchExhausted` `0xa0`; `bIsWon` at index 2 has BoolProperty bitfield metadata (`f18=0x4c`), no direct byte offset was recovered by the parser |
| `BCS_MainGameSubsystem` (`0x1478e77d0` / `0x144d01be0`, 50/62) | `Player` (weak) `0xb0`, `Bartender` (weak) `0xb8`, `Board` `0x2a8`, `MainGameRule` `0x2d0` |
| `BCS_MainGameRuleDataAsset` (`0x1478e7960` / `0x144d040b0`, 38/60) | `MaxSearchAvailableCount` `0x204`, `SearchAvailableCountDenominator` `0x208` |
| `BCS_DrinkerStatusComponent` (`0x1478a5250` / `0x144ce8a90`, 24/31) | `OnUpdatedAlcohol` delegate `0xd0`, `AlcoholCurrent` `0x124`, `AlcoholPrevious` `0x128`, `AlcoholMax` `0x12c`, `AlcoholCurrentPercent` `0x130`, `AlcoholState` `0x1a0` |
| `BCS_Drinker` (`0x1478aa500` / `0x144ce7a90`, 4/4) | `DrinkerStatus` (weak) `0x340` |
| `BCS_PlayerProgressSubsystem` (`0x1478f6f40` / `0x144cfba40`, 63/74) | `CurrentRound` `0x26c`, `CurrentLevelWinCount` `0x274`, `SaveData` `0x3d8` |

Relevant additional offsets established by decoded instructions:
`progress+0x1b7`, `progress+0x41c` (cleared by Resume), `sm+0xc8`, `sm+0x70`,
`sm+0x68` (weak player), `sm+0x159`/`0x15a`/`0x1f0`/`0x1f1`/`0x1f2`/`0x210`/
`0x211`/`0x212`/`0x213`, `world+0x228`, `world+0x18d`, `save+0x28..0x2c9`
(version at `save+0x28`, `bInProgress` at `save+0x280`, `save+0x281` passed as
Start Param2).

## Function map (body / UFunction wrapper VAs)

| Function | Body VA | Wrapper VA | Evidence |
|---|---:|---:|---|
| `CanResumeFromSave` | `0x144e181a0` | `0x144d1cd00` | static + 7 vectors |
| `ResumeFromSave` | `0x144e1e040` | `0x144d27630` | static + 12 vectors (176 assertions) |
| `Start` | `0x144e200f0` | `0x144d2a550` | static + 12 vectors (108 assertions) |
| `ForceEndSearch` | `0x144e1a020` | `0x144d1e130` | static + 5 vectors |
| `SkipNextSearchCostReduction` | `0x144e200e0` | `0x144d2a470` | bytes `c6815901000001c3` (mov byte `[rcx+0x159]`,1; ret) |
| `IsCanSearch` | `0x144d23670` | — | reflected getter thunk |
| `IsSkipping` | `0x144d240f0` | — | reflected getter thunk |
| `SetKeyItemDisplaysForceHidden` | `0x144e20080` | `0x144d28ab0` | static + 4 vectors |
| `SetPlayerInFamRoom` | `0x144e200d0` | — | bytes `889110020000c3` (mov `[rcx+0x210]`,dl; ret) |
| `SearchResumed` | `0x144d92880` | — | ChobiContext query |
| `LoseSearch` | `0x144d92470` | — | ChobiContext query |
| `CanResumeSearch` | `0x144d909e0` | — | ChobiContext query |
| `OnUpdateAlcohol` | `0x144e20da0` | — | thunk `0x144e1b430` (`jmp 0x144e20da0`) |
| `UpdateAlcoholStatus` | `0x144dab010` | — | called from Resume/Start/caller sites |
| `ResolveGameRuleAsset` | `0x144e03a70` | — | stubbed boundary in OnUpdateAlcohol |
| `ProgressSubsystem` accessor | `0x144e1a2a0` | — | stubbed boundary; resolves progress subsystem |
| Round getter | `0x144e0a7a0` | — | `mov eax,[rcx+0x270]; ret` |

Wrappers for `CanResumeFromSave`/`ResumeFromSave`/`Start`/`ForceEndSearch`/
`SkipNextSearchCostReduction`/`SetKeyItemDisplaysForceHidden` were checked as
in-text forwarding wrappers; wrapper-forward vectors confirm the UFunction
result byte copy / frame code behavior for CanResume, Resume, ForceEnd and Skip.

## Recovered state machine (confirmed)

### `CanResumeFromSave` (`0x144e181a0`)

```
p = ProgressSubsystem(sm)              ; 0x144e1a2a0
if !p: return false
save = [p+0x3d8]
if !save: return false
if s32[save+0x28] < 7: return false    ; save version, cmp 7 / jl
if byte[save+0x280] == 0: return false ; mid-search marker
return true
```

Only these four conditions are read. `save_version == 8` also returns true
(vector `canresume_version_8_true`); no vtable/flag check occurs in this body.

### `ResumeFromSave` (`0x144e1e040`)

1. **Guard** (all return `0` before allocation/mutation):
   progress non-null; `save = [p+0x3d8]` non-null; `s32[save+0x28] >= 7`;
   `byte[save+0x280] != 0`; first virtual `[sm->vt + 0x2e8]` returns `al == 0`.
2. **Snapshot and local copies**: snapshots `save+0x280,+0x281,+0x284,+0x288,
   +0x28c,+0x290`; copies the two TArrays via `0x14115d520(elem_size, count)` +
   `0x1467d6535` memcpy: array 1 `save+0x298` / count `+0x2a0`, element size
   `0x10` (copied bytes = count*0x10); array 2 `save+0x2b8` / count `+0x2c0`,
   element size `0x14` (count*0x14); plus scalar bytes/words `save+0x2a8`
   (qword), `save+0x2b0`, `save+0x2c8`, `save+0x2c9` (stack layout).
3. **World/manager gate**: calls `0x142f07690(sm)` twice and
   `0x144d49b10(world)`. Null world/manager frees any local copies and returns
   `0` with no `sm` mutations (vector `resume_world_null_after_copies_cleanup`:
   alloc/memcpy/free = 2/2/2, `sm+0x74`/`0x78`/`0x1f0`/`0x1f2` untouched,
   one virtual call only).
4. **Begin resume**:
   - `word[sm+0x1f0] = 0x0101` (`f1f0=1`, `f1f1=1`), `byte[sm+0x1f2]=1`.
   - `round = 0x144e0a7a0(p) + (save+0x281 == 0 ? 1 : 0)`;
     `s32[p+0x26c] = round` **unconditionally**, regardless of the previous
     value of `[p+0x26c]` or `[p+0x270]`.
   - Bartender level (if `manager+0xb8` weak resolves and `+0x340 != 0`):
     `edx = [p+0x274]` (`CurrentLevelWinCount`); if `save+0x281 != 0` then
     `edx = max(edx, 1)`, else `edx = max(edx, 0)` then `edx += 1`; call
     `0x144df1330(manager, edx)` then `0x144daafa0(bartCfg, result)`.
   - Pre-Start status updates (r8=0): if player cfg (`manager+0xb0 -> +0x340`)
     resolves, `0x144dab010(playerCfg, save+0x284, 0)`; if bartender cfg
     resolves, `0x144dab010(bartCfg, save+0x288, 0)`.
   - `s32[sm+0x74] = save+0x290` (old value saved in a register), then
     `s32[sm+0x78] = save+0x28c` (old value saved as well). Note the field
     mapping order: runtime count/max offsets 0x74/0x78 come from save offsets
     0x290/0x28c respectively.
   - Call `Start(sm, dl=byte[save+0x281], r8b=0)`.
   - **After Start returns**, `0x144e1e30d` writes `byte[sm+0x1f1] = 0`
     (Start itself never writes 0x1f1). Then call second virtual `[vt+0x2e8]`.
5. **Second virtual result**:
   - If it returns `0`: restore `sm+0x74`/`sm+0x78` to the pre-override values,
     clear `sm+0x1f2` and `sm+0x1f0`, free the two local arrays, return `0`.
     `sm+0x1f1` remains 0; `[p+0x26c]` round write and the pre-Start status
     updates are **not** reverted; no broadcasts/board/post status calls
     (vector `resume_vtable_second_busy_rollback`: 2 vtable calls, 4 alloc/free
     calls across 2 arrays, 2 pre-Start status calls only).
   - If it returns non-zero: `sm+0x211 = save+0x2c8`,
     `sm+0x212 = save+0x2c9`; broadcast `sm+0x90` with `(old74, new74)` only
     if changed, then `sm+0x80` with `(old78, new78)` only if changed; call
     `0x144e1d560([manager+0x2a8], playerCfg, bartCfg)`; call
     `0x144dab010(playerCfg, save+0x284, 0)` and
     `0x144dab010(bartCfg, save+0x288, 0)` again when each cfg is non-null;
     set `sm+0x1f2=0`, `[p+0x41c]=0`, `[p+0x1b7]=0`; free local arrays in
     reverse order (array 2 then array 1); return `1`.
   - The second virtual call observes `f1f0=1, f1f1=0, f1f2=1` (vector
     `vtable_call2_state = [1,1]` for f1/f2; `final_f1_1=0`). On final success
     `f1f0=1,f1f1=0,f1f2=0`; on rollback `f1f0=0,f1f1=0,f1f2=0`.

### `Start` (`0x144e200f0`)

Arguments: `rcx=sm`, `dl=Param2`, `r8b=Param3`.

1. If `byte[sm+0x1f1] == 0`: clear `byte[sm+0x1f0] = 0`, then if
   `Param3 != 0` jump to 0x144e203ec. If `byte[sm+0x1f1] != 0`, jump directly
   to 0x144e203ec **without clearing 0x1f0**.
2. Path 0x144e203ec: write `byte[sm+0xc8] = Param3`. If `Param3 != 0`, write
   `s32[sm+0x78] = 1` and return via terminal `[vt+0x2f0]` (no progress, world,
   text, status or OnUpdateAlcohol calls). If `Param3 == 0`, continue at
   0x144e2013a with 0x1f0/0x1f1 unchanged from before.
3. Fresh path (0x144e20120): call progress accessor `0x144e1a2a0(sm)`. If null,
   jump to 0x144e203ec with `Param3=0` (sets `c8=0`, continues at 0x2013a
   without touching `[p+0x41c]`). If non-null, write
   `byte[p+0x41c] = 0`, `byte[sm+0xc8] = 0`, fall through to 0x2013a.
4. 0x144e2013a: write `byte[sm+0x70] = Param2`. If `byte[sm+0x1f1] != 0`,
   skip the text block; otherwise (0x1f1==0) resolve world via `0x142f07690`
   twice, `[world+0x228]` and text manager `0x144de9ec0`. If all non-null:
   display FText `SEARCH_COUNT` (`0x14793cec8`) via `0x144dd9de0(textmgr,
   text, 1)`, and additionally FText `TOILET_SEARCH` (`0x14793cee8`) when
   `Param2 == 0`.
5. Resolve manager `0x144d49b10(world)` (third world call). Null manager →
   terminal `[vt+0x2f0]`. Otherwise pack weak `manager+0xb0` into `sm+0x68`
   via `0x141502df0`. If `byte[sm+0x70]==0 && byte[sm+0x1f0]==0` and the weak
   resolves to a player cfg (`+0x340 != 0`), call
   `0x144dab010(playerCfg, 0, 0)`.
6. Always (manager non-null): call `OnUpdateAlcohol(sm)` (`0x144e20da0`).
   Resolve weak `sm+0x68` → cfg `+0x340`; null/invalid → terminal. Otherwise
   iterate backward over delegate array `cfg+0xd0` (`count = cfg+0xd8`, stride
   0x10): remove entry if `resolve(entry) == sm` OR `entry+8 == 0` OR
   `weak_keep(entry, 1) == false`. Removal moves the current tail element into
   the removed slot (`memmove(dst=entry, src=base + (count-1)*0x10, len=0x10)`
   when tail exists), decrements count, and calls `0x14113fd70(0x10, 4,
   cfg+0xd0, new_count, cfg+0xdc)`; it is a swap-with-tail removal, **not** a
   stable shift (vector `start_cleanup_remove_loop`: final array is
   `[orig entry0, orig entry4]`, 3 memmoves of len 0x10, new counts 4→3→2).
   After cleanup, build FName `OnUpdateAlcohol` (`0x14793ce00`) via
   `0x141304350` and broadcast delegate `cfg+0xd0` via
   `0x144c9b3c0(cfg+0xd0, sm, fname)`. Finally tail-jump terminal `[vt+0x2f0]`.

Terminal `[vt+0x2f0]` returns the stub sentinel in all probe vectors
(`terminal_rax = 0x2222`).

### `ForceEndSearch` (`0x144e1a020`)

```
eax = s32[sm+0x78]
if eax <= 0: return eax
[sm+0x78] = 0
broadcast delegate sm+0x80 with pair(eax, 0)
broadcast delegate sm+0xa0 with pair(eax, 0)
p = ProgressSubsystem(sm)              ; 0x144e1a2a0
if p: jmp 0x144e06500(p)               ; tail call, returns its result
return eax
```

Vectors confirm: count 0 or -3 → no writes, no broadcasts, no tail;
count 3 with progress null → two broadcasts `(3,0)` then progress getter once,
no tail; count 5 with progress → two broadcasts `(5,0)` then tail call to
`0x144e06500(p)` propagating sentinel `0x7777`.

### `SkipNextSearchCostReduction` (`0x144e200e0`)

Body is exactly `c6 81 59 01 00 00 01 c3`:
`mov byte [rcx+0x159], 1; ret`. Vector checks `byte159_after = 1`. Wrapper
`0x144d2a470` is `jmp` (`e9 56 5c 0f 00`) and a wrapper-forward vector checks
its UFunction frame/return copy.

### Simple predicates and ChobiContext queries

- `SetPlayerInFamRoom` (`0x144e200d0`): `byte[sm+0x210] = dl; ret`.
- `IsCanSearch` (`0x144d23670`): UFunction thunk updates frame code at
  `[rdx+0x20]` (`r9 = (old != 0) + old`) and writes result byte
  `byte[r8] = (s32[rcx+0x78] > 0)`; vectors count 5 → 1, count 0 → 0.
- `IsSkipping` (`0x144d240f0`): same frame-code handling; writes
  `byte[r8] = byte[rcx+0x159]` (1/0 vectors).
- `SearchResumed` (`0x144d92880`): `ctx = 0x144d56780()`; if null false;
  `sm = weak_resolve(ctx + 0x1e8)` (via `0x144d56dc0` → `0x141504aa0`); if null
  false; return `byte[sm+0x1f0] != 0`.
- `LoseSearch` (`0x144d92470`): same context/weak chain; return
  `byte[sm+0xc8] == 0 && byte[sm+0x70] == 0`.
- `CanResumeSearch` (`0x144d909e0`): same context/weak chain; if null false;
  return `al` from direct call to `CanResumeFromSave` body `0x144e181a0(sm)`.
- `SetKeyItemDisplaysForceHidden` (`0x144e20080`): first calls prep
  `0x144e181e0(sm)` (probe observes it sees the old `byte[sm+0x15a]`), writes
  `byte[sm+0x15a] = dl`, resolves world `0x142f07690(sm)`, and calls
  `0x144e1b940(sm)` only if world is non-null and `(byte[world+0x18d] & 8) == 0`.
  Vectors cover world null, bit 8 set (no refresh), bit 8 clear (refresh), and
  dl=0 clearing flag (bit 8 set prevents refresh).

## U09 alcohol rules (confirmed)

### `OnUpdateAlcohol` (`0x144e20da0`)

- Guards: `byte[sm+0x1f2] != 0` → return; `byte[sm+0x213] != 0` → return;
  weak-valid `sm+0x68` (`0x141505fd0`) false → return; resolve weak
  (`0x141504aa0`) and load `status = [resolved+0x340]`; null → return; call
  resolver `0x144e03a70`; null asset → return. All five guard vectors confirm no
  writes and no broadcasts.
- Formula (for non-null asset, using `DA_MainGameRule` fields
  `MaxSearchAvailableCount` at `+0x204` and
  `SearchAvailableCountDenominator` at `+0x208`):

```
q   = trunc_idiv(s32[status+0x124], s32[asset+0x208]) + 1
cap = min(q, s32[asset+0x204])
new = max(cap, 1)                     ; floor 1, even if asset max is 0
[sm+0x74] = new
[sm+0x78] = new
if old74 != new: broadcast sm+0x90 with pair(old74, new)
if old78 != new: broadcast sm+0x80 with pair(old78, new)
```

- The two stored fields (`MaxSearchCount` +0x74, `CurrentCanSearchCount` +0x78)
  are both set to `new`. Broadcast order is always +0x90 (if changed) then +0x80
  (if changed). Vector matrix: 0→1, 19→4, 20→4 (clamped), 14→3, max=0→1,
  -12→1, 24/10→5, unchanged old74=2/old78=2 (+0x74 unchanged and +0x80
  unchanged => zero broadcasts), and single-change old74=4/old78=9 => only
  +0x80 broadcast.
- `status+0x124` is `AlcoholCurrent`, `asset+0x208=5`, `asset+0x204=4` in the
  published cooked `DA_MainGameRule` (`analysis/gameplay/extracted/data/main_game_rule.json`).

### `UpdateAlcoholStatus` (`0x144dab010`)

Arguments `rcx=component`, `edx=newCurrent`, `r8b=preservePreviousFlag`.

```
oldCurrent = s32[rcx+0x124]
s32[rcx+0x128] = oldCurrent                 ; previous starts as old current
current = max(0, edx)                       ; cmovg (negative -> 0)
s32[rcx+0x124] = current
if r8b == 0: s32[rcx+0x128] = current       ; else previous stays old current
max = s32[rcx+0x12c]
if max > 0:
    ratio = min(f32(current)/f32(max), 1.0f)
    s32[rcx+0x130] = ratio
    state = 2 if ratio > 0.6f else (1 if ratio > 0.2f else 0)
else:
    s32[rcx+0x130] = 0.0f; state = 0
byte[rcx+0x1a0] = state
owner = weak_resolve(rcx+0x1c8)             ; 0x141504aa0
broadcast delegate rcx+0xd0 with 8-byte payload owner
```

Thresholds are exact IEEE-754 single constants: `0.6f` at `0x146A129CC`,
`0.2f` at `0x1469698A0`, clamp `1.0f` at `0x146926338`. Comparisons are strict
`>` (`comiss`/`jbe`): 20/100=0.2 → state 0; 21/100 → state 1; 60/100=0.6 →
state 1; 61/100 → state 2; 150/100 clamps to 1.0 → state 2. `max<=0` forces
percent 0 and state 0. With `r8b=1`, previous becomes the pre-call current
(not the old previous field); with `r8b=0`, previous becomes the clamped new
current. The single delegate broadcast at +0xd0 carries the resolved owner
pointer as payload (recorded as `old_dword=owner, new_dword=0` by the generic
pair logger) and occurs on every call, including when values are unchanged.

## Corrections / clarifications vs. the owner U01/U09 bundle

1. **CurrentRound is not conditional on a zero old round.** `ResumeFromSave`
   always writes `[p+0x26c] = getter_0x144e0a7a0(p) + (save+0x281 == 0)`,
   where the getter returns `s32[p+0x270]` (`ClearedRound`), not the old
   `CurrentRound`.
   With `round_value=12` (probe `[p+0x270]=12`) and `save+0x281=1`, final
   `[p+0x26c]=12`; with `save+0x281=0`, final `[p+0x26c]=13`. Probe vectors
   initialize `[p+0x26c]=3` before the call, demonstrating the old value is
   overwritten rather than gating the increment.
2. **`+0x1b7` and `+0x41c` are progress-subsystem bytes, not save bytes.**
   `ResumeFromSave` clears `byte[progress+0x41c]` and `byte[progress+0x1b7]` at
   `0x144e1e46e`/`0x144e1e476`; `Start` clears `byte[progress+0x41c]` at
   `0x144e2012e`. No save offset 0x1b7 or 0x41c is written by these bodies.
3. **`Start` never clears `sm+0x1f1`.** `Start` only reads `byte[sm+0x1f1]`.
   `ResumeFromSave` writes `byte[sm+0x1f1]=0` at `0x144e1e30d` after `Start`
   returns and before the second `[vt+0x2e8]` call.
4. **`Start` clears `sm+0x1f0` only when `sm+0x1f1==0`**, and does so *before*
   checking `Param3`; with `f1f1!=0` it leaves `0x1f0` unchanged even when
   `Param3!=0`, then at `0x144e203ec` stores `c8=Param3`. `Param3!=0` sets
   `count=1` and returns early; `f1f1!=0` with `Param3==0` does **not** return
   early — it continues at `0x144e2013a` (skips progress reset and text block,
   then proceeds to manager/OnUpdateAlcohol/cleanup).
5. **Delegate cleanup removal is swap-with-tail, not a stable shift.** The
   decoded loop copies the current tail element into the removed slot and
   decrements count (`start_cleanup_remove_loop` final array
   `[entry0, original entry4]`); it is not order-preserving compaction.
6. **OnUpdateAlcohol broadcasts only changed fields in fixed order** (+0x90
   max/old74 first, +0x80 current/old78 second), and floors at 1 even when
   `asset+0x204 == 0`; formula is `max(1, min((alc/denom)+1, max))`.
7. **UpdateAlcoholStatus rule (absent from owner U09 bundle)**: for
   `r8b!=0`, previous becomes the old current (`[rcx+0x124]` before
   overwrite), not the previous field's old value; for `r8b==0` it becomes the
   new clamped current. Thresholds are strict `>` at 0.2f/0.6f, and the
   delegate at `+0xd0` is broadcast on every call after weak owner resolve.
8. **`ForceEndSearch` broadcasts `(old,0)` on both +0x80 and +0xa0** before
   calling the progress accessor and tail-jumping `0x144e06500` if progress is
   non-null. Count `<=0` (including negative) returns untouched.

## Limits and stub boundaries

- **32 stub boundaries** (full list in JSON `summary.stub_boundaries`):
  `array_alloc_local_0x14115d520`, `array_shrink_0x14113fd70`,
  `bartender_level_resolve_0x144df1330`, `bartender_level_set_0x144daafa0`,
  `board_resume_helper_0x144e1d560`, `chobi_context_getter_0x144d56780`,
  `delegate_broadcast_0x144c9b3c0`, `delegate_broadcast_pair_0x142302eb0`,
  `display_text_0x144dd9de0`, `fname_from_string_0x141304350`,
  `force_end_progress_reset_0x144e06500`, `free_local_0x1411c4430`,
  `ftext_literal_0x141304720`, `game_rule_asset_0x144e03a70`,
  `key_displays_refresh_0x144e1b940`, `maingame_subsystem_0x144d49b10`,
  `memcpy_0x1467d6535`, `memmove_0x1467d653b`, `on_update_alcohol_0x144e20da0`,
  `progress_accessor_0x144e1a2a0`, `progress_round_getter_0x144e0a7a0`,
  `setkey_prep_0x144e181e0`, `start_body_0x144e200f0`,
  `update_alcohol_status_0x144dab010`, `vtable+0x2e8`, `vtable+0x2f0`,
  `weak_keep_0x141504b00`, `weak_pack_0x141502df0`,
  `weak_resolve_0x141504aa0`, `weak_valid_0x141505fd0`,
  `world_accessor_0x142f07690`, and query wrappers/stubs for Chobi query
  boundaries (see JSON per-vector `stub_boundaries` for exact membership).
  Each stub logs arguments/return and simulates only the minimal return/state
  needed for the shipping body under test; the real side effects of engine
  services (actual TArray allocation/reallocation, UMG text rendering, game-rule
  resolver internals, bartender level helper, board helper, delegate subscriber
  execution, weak-pointer GC, key-display refresh body, progress accessor
  internals, and the `vtable+0x2e8/0x2f0` virtual implementations) are **not**
  executed here.
- Unmodeled internal paths: `0x144e1a2a0` progress accessor internals were
  stubbed; `0x14113fd70` capacity helper was stubbed (probe only observes its
  arguments and Start's own count decrement). `OnUpdateAlcohol` has optional GC
  keepalive calls behind global flags in the shipping code; the probe's default
  mapped globals leave those branches untaken and its 14 vectors do not exercise
  them. `UpdateAlcoholStatus` delegate subscriber side effects and `0x144e03a70`
  resolver internals are out of scope.
- `SearchModeSubsystem` reflection parsed 15 of 20 raw descriptor slots as
  offset-bearing records; `MainGameSubsystem` 50/62; `MainGameRuleDataAsset`
  38/60; `DrinkerStatusComponent` 24/31; `PlayerProgressSubsystem` 63/74. The
  skipped slots are metadata/other type codes not used by this slice. `bIsWon` has bool-bitfield
  metadata and no direct byte offset was decoded; the probe uses the observed
  `sm+0x70` byte written from Start Param2 and read by `LoseSearch`, and labels
  it `bIsWon70` in vector names (name attribution from prior owner analysis;
  offset behavior is confirmed by the start/lose-search vectors).
- Out of scope and owned elsewhere: `WriteToSave`/`ReadFromSaveData` persistence
  (agent-58/60), `ReduceSearchCount` (agent-30/60), `RefreshKeyItemDisplays`
  body `0x144e1b940` (agent-29), outer interact-point call sites (agent-11),
  asset-side checks (agent-34).
- No PS4/console or real-game runtime execution was performed; all dynamic
  evidence is host-side Unicorn emulation of the shipping Windows x86-64 bytes.
  Values derived from cooked data (e.g. `DA_MainGameRule` max 4 / denominator 5 /
  initial alcohol max 14) are cited from existing extracted JSON, not re-parsed
  in this probe.

## Reproduction commands

```powershell
cd C:\dgps4-a27\repo
python tools\rev\p06_agent27_probe.py --check
python tools\rev\p06_agent27_probe.py --emit --out analysis\rev\p06_agent27_u01_u09.json
python -m unittest tests.rev.test_p06_agent27_u01_u09 -v
```
