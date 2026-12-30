# p41 — Search & collection function dossier (agent-60 helper slice)

Independent reverse-engineering dossier for board task **p41**, combining raw
shipping-executable evidence with deterministic Unicorn execution vectors.

- **Target:** `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
- **SHA-256:** `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
- **Size:** 151,393,064 bytes · **Image base:** `0x140000000` · **SizeOfImage:** 155,049,984 · **`.pdata` records:** 458,625
- **Tools:** Python 3.12.10, capstone 5.0.7, unicorn 2.1.4, pefile 2024.8.26
- **Artifacts:**
  - `tools/rev/p41_agent60_probe.py` — static checks (`--check`) + Unicorn vector emitter (`--emit`)
  - `analysis/rev/p41_agent60_vectors.json` — 18/18 static checks, 95/95 vectors, 518/518 assertions
  - `analysis/rev/p41_agent60_findings.json` — machine-readable findings, persistence field map, peer corrections
  - `tests/rev/test_p41_agent60_probe.py` — pytest guard (committed JSON + re-execution when exe is present)
- **Confidence labels used below:** **CONFIRMED** = observed in exe bytes and/or executed in Unicorn against original x86 bodies with explicit stub boundaries; **HYPOTHESIS** = plausible field-name interpretation only; **BLOCKER** = missing data or unexercised branch.

> No iOS-port sources or artifacts were consulted or referenced. All facts come from
> the shipping Windows UE 5.8 exe, the repo's decoded asset JSON, and observed
> emulation of the original instruction bytes.

---

## 1. Method

1. **Raw PE mapping.** The exe is read directly (no dump, no loader). Sections are
   mapped into Unicorn at the image base; `.text` instructions execute unchanged.
2. **Function body extraction.** This image splits many large functions across
   adjacent `RUNTIME_FUNCTION` records (each chunk end equals the next chunk
   begin). `PEImage.body_bounds()` merges contiguous records, so e.g.
   `save_WriteToSaveData` (`0x144e35e90`) resolves to its full 677-byte body
   rather than the 23-byte first chunk. Tiny leaf helpers (`<= 8 bytes`) carry no
   `.pdata` record and are bounded by their first `C3` (`leaf_to_ret`).
3. **Static checks (18).** Entry-32 and full-body SHA-256 hashes for 28 registered
   functions, raw-byte pins for `DemoBuild` and `0x144e29b80`, thunk target check,
   descriptor/name/string pins, ASCII/UTF-16 token counts, and asset crosschecks.
4. **Unicorn vectors.** Each vector resets scratch memory (`0x20000000`), the stub
   page (`0x30000000`), stack (`0x70000000`), patches the two IAT memcpy/memmove
   thunks to synthetic trampolines (`0x1468f24a8` → memcpy, `0x1468f2448` →
   memmove), places synthetic objects per the recovered layout, and records every
   boundary call (arguments, delegate, payload) plus all assertions. Any vector
   failure emits `pass:false` with an `error` string instead of hiding the failure.

Vector group counts: **u09 = 15, u10 = 28, u15 = 34, u20 = 12, persist = 6**
(total **95**, **518 assertions**, all passing).

---

## 2. Stool branch / `CS_EVENT_060_00` (U01/U02 search asset evidence)

**CONFIRMED**

- Decoded `CS_Serach_ConfirmFinishSearch` is present. It shows a black-belt text
  node `@text:DA_LocalizeTextData_UI:SYS_BAR_FAMROOM_STOOL` and a `Switch` with
  five cases:

  | Case | Conditions | RunScript target |
  |---|---|---|
  | 0 | `DemoBuild`, `HasKey` (KEY_GOLD) | `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` |
  | 1 | `HasKey` (KEY_SILVER), `GameLevel` | `.../EVENT_040/CS_EVENT_040_00` |
  | 2 | `HasKey` (KEY_GOLD), `GameLevel=2` | `.../EVENT_070/CS_EVENT_070_00` |
  | 3 | `GameLevel`, `HasKey`, `HasKey` | `.../EVENT_120/CS_EVENT_120_00` |
  | 4 | (none) | `.../Search/CS_Search_FamTalk_Normal` |

- `event_scripts_decoded.json` holds **126** assets: **0** `CS_EVENT_060_00`,
  **1** `CS_EVENT_060_01`.
- `data_assets.json` raw count for `CS_EVENT_060_00`: **0**.
- `search_mode.json` `asset_reference_check`: 27 event scripts, 19 referenced,
  1 missing script; `missing_packages` contains exactly
  `/Game/Bacchus/EventScript/Event/EVENT_060/CS_EVENT_060_00` (referenced by
  `script:CS_Serach_ConfirmFinishSearch`) and
  `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient`
  (referenced by `asset:MI_PP_SRSOutline_Search`).
- Shipping exe token scan: `CS_EVENT_060_00`, `CS_EVENT_060_01`,
  `CS_Serach_ConfirmFinishSearch`, `SYS_BAR_FAMROOM_STOOL`, `T_SRS_G_NoGradient`
  each occur **0** times as ASCII and **0** as UTF-16. `DemoBuild` occurs 1 ASCII
  / 4 UTF-16; `ChallengeSkipOptions` 1 ASCII / 0 UTF-16; `KEY_GOLD`, `KEY_SILVER`,
  `KEY_GODDESS_FRAGMENT` each 0 ASCII / 1 UTF-16.

**Interpretation (BLOCKER B01):** The `DemoBuild + gold-key` stool case references
a cooked package that is absent both from decoded data and from the executable
string tables. In addition the `DemoBuild` predicate is a hard-coded `false`
stub (below), so this branch cannot be taken in the shipping build regardless.
Original behavior for `CS_EVENT_060_00` cannot be recovered from the shipping
artifacts; do not fabricate its contents. Next probe: check whether any
non-decoded container (patch pak / optional package) supplies it.

---

## 3. Demo build predicate

**CONFIRMED**

- `0x144480680`: bytes `32 C0 C3 CC CC CC CC CC CC CC` → `xor al, al; ret`
  (3-byte body; padding `CC`). Entry-32 SHA-256
  `05f2a80f50509af600a2175b11ee1995e7fae809dd1c34dfcd47abe9246e7847`,
  body SHA-256 `01cb47d078b4841b…`.
- `0x144d90f80`: `E9 FB F6 6E FF` → `jmp 0x144480680`.
- ASCII name `DemoBuild` at `0x1478a14da`.

**Peer correction (agent-41 and any report citing `33 C0 C3`):** the observed
bytes are `32 C0 C3 CC` (`xor al,al`), not `33 C0 C3`. Both return false in
`al`, but the exact instructions differ; downstream hash/patch assumptions
should use `32 C0 C3`.

---

## 4. U09 — search counter (`BCS_SearchModeSubsystem` fields)

### 4.1 `OnUpdateAlcohol` — `0x144e20da0` (wrapper `0x144d25a00`, thunk `0x144e1b430` → body) — CONFIRMED

1. If `byte[sm+0x1f2] != 0` or `byte[sm+0x213] != 0` → return.
2. If `0x141505fd0(sm+0x68)` is false → return.
3. `obj = 0x141504aa0(sm+0x68)`; `rdi = [obj+0x340]`; null → return.
4. `cfg = 0x144e03a70()`; null → return.
5. `raw = floor([rdi+0x124] / [cfg+0x208]) + 1` (signed `idiv` truncation), then
   `new = max(min(raw, [cfg+0x204]), 1)`.
6. Store `new` into both `dword[sm+0x74]` and `dword[sm+0x78]`.
7. If old `[sm+0x74] != new`, broadcast `{old, new}` on delegate `sm+0x90`;
   if old `[sm+0x78] != new`, broadcast `{old, new}` on `sm+0x80`.

Vector `u09_onupdate_clamp` observes `[sm+0x74] 2→3`, `[sm+0x78] 9→3`, and both
broadcasts; `u09_onupdate_floor_trunc_and_max` confirms integer truncation
(`99/1000 + 1 = 1`), `u09_onupdate_clamp_low_one` confirms clamping to 1 when
the cap is 0. Early-out vectors cover flags `+0x1f2`, `+0x213`, guard false,
null holder, null config.

*Note (BLOCKER B04):* disassembly also contains a branch on BSS byte
`0x1489189c0` that would call `0x14141a2a0` over weak pointers; the byte is 0 in
the mapped image, so the vectors exercise the shipping non-weak path.

### 4.2 `ReduceSearchCount` — `0x144e1b8d0` (wrapper `0x144d264f0`) — CONFIRMED

- If `byte[sm+0x159] != 0`: clear it to 0 and return.
- Else `old = [sm+0x78]`, `new = old - 1` (no lower clamp: 0 → -1), write
  `[sm+0x78] = new`, broadcast `{old, new}` on `sm+0x80`.
- `obj = 0x144e1a2a0(sm)`; if nonnull tail-jump `0x144e06500(obj)`.

Vectors: `u09_reduce_normal`, `u09_reduce_tail_call`, `u09_reduce_flag_skip`,
`u09_reduce_from_zero`.

### 4.3 `ClearSearchCount` — `0x144e1a020` — CONFIRMED

- `old = [sm+0x78]`; if `old <= 0` return.
- Set `[sm+0x78] = 0`; broadcast `{old, 0}` on `sm+0x80` and `{old, 0}` on
  `sm+0xa0`.
- `obj = 0x144e1a2a0(sm)`; if nonnull tail-jump `0x144e06500(obj)`.

Vectors: `u09_clear_positive`, `u09_clear_zero`, `u09_clear_tail_call`.

---

## 5. U10 — challenge skip cost, gating and advance command

### 5.1 `BCS_GameLevelDataAsset` constructor — `0x144de6870` — CONFIRMED

- UObject ctor sets vtable `0x1479036f0`; UTF-16 class name at `0x1479039b0`.
- Reflected descriptor `ChallengeSkipOptions` at `0x1478efd50`: ASCII name pointer
  `0x1478f0ae0`, qword metadata `0x400001` → property offset `0x40`, flag 1.
  This matches the `TArray` read at `+0x40`.
- Scalar defaults: `+0x28=1`, `+0x50=10`, `+0x54=2`, `+0x58=3`, `+0x5c=0x50`,
  `+0x14c=0x46`; flags `+0x90=0`, `+0x91=0`; threshold `+0xa8=0`.
- `TArray` at `+0x40` (count `+0x48`) is grown twice and receives the two
  8-byte pairs `{key=5, cost=400}` (`0x0000019000000005`) and
  `{key=10, cost=800}` (`0x000003200000000A`).
- `TArray<uint8>` at `+0x60` (count `+0x68`) resized to 4 and filled with
  `08 07 03 09`.
- Array-field constructors called at `+0xd8`, `+0x100`, `+0x128`.

Vector: `u10_leveldata_asset_ctor` (grow ×2, resize/resize memcpy, final arrays).

**Peer note (agent-23):** 400/800 are *not* present in the cooked
`game_levels.json` (`ChallengeSkipOptions` raw count = 0); they are hard-coded by
this constructor. The reflected descriptor shows where serialized data would map.

### 5.2 `GetSkipCost` — `0x144e0a690` — CONFIRMED

- `level = 0x144e0aec0(progress, [progress+0x19c])`.
- `0x144e0aec0(progress, level)`: requires `data = [progress+0x2d0]` nonnull and
  `0 <= level-1 < [data+0x120]`; resolves softref entry at
  `data+0x118 + (level-1)*0x28` with `0x1414ae5b0`, weak-ptr retry
  `0x1414d5a90(entry+8,0,0)` when result is null, and validates class via
  `0x144d0c0f0` (class token comparison). Vectors confirm level 0 / out-of-range
  return null.
- Scan `dword` keys at `[level+0x40]`, stride 8, count `[level+0x48]`; return
  the paired `dword(+4)` on key hit, else `-1` (`0xffffffff`).
- `0x144e0b640` (GetMaxLevel, leaf, no `.pdata`): returns `max([data+0x120], 1)`
  when `data` nonnull, else 1.

Vectors: `u10_skipcost_key5` (rax `0x190` = 400), `u10_skipcost_key10` (rax
`0x320` = 800), `u10_skipcost_miss`, `u10_skipcost_null_level_data`,
`u10_skipcost_level_oob`.

### 5.3 `CanAdvanceChallenge` — `0x144e08170` — CONFIRMED

Returns true iff all gates pass:

1. `DemoBuild` predicate false.
2. `[progress+0x2d0] != 0` and `[data+0x120] > 1` and
   `[progress+0x19c] == [data+0x120]` (on the final level).
3. Level data resolves (`0x144e0aec0` called twice, once per gate block); option
   pair with key `== optionKey` exists and its cost `>= 0`.
4. `byte[level+0x90] != 0`.
5. `[progress+0x274] + 1 >= 1` (win count sanity), `optionKey > 0`.
6. Coins `[progress+0x238] >= cost`.
7. Win threshold `dword[level+0xa8] > 0` and
   `(winCount + 1 + optionKey) <= threshold`.

Wrappers: `0x144d90be0` (key 5) and `0x144d90b70` (key 10) do
`obj = 0x144d56780()`, `progress = 0x144d56d30(obj)`, return
`0x144e08170(progress, 5|10)` or 0 if null.

Vectors: `u10_canadvance5_true`, `u10_canadvance10_true`, plus fail vectors for
coins, win threshold, flag `+0x90`, non-final level, missing key, negative cost,
single level, and wrapper true/false/null-progress.

### 5.4 `AdvanceChallengeRounds` — `0x144e13590(progress, round, cost)` — CONFIRMED

Gates: `DemoBuild` false; final-level gate (same as above); `byte[level+0x90] != 0`;
option pair for `round` exists with table cost `== cost`; `win+1 >= 1`;
`round > 0`; `cost >= 0`; `coins >= cost`; threshold `> 0`;
`(win + 1 + round) <= threshold`.

On success:

- `coins -= cost`; if changed broadcast `{oldCoins, newCoins}` on `progress+0x40`.
- `SetLevelWinCount(progress, win + round)` (`0x144e12a30`): clamps result `>= 0`,
  writes `[progress+0x274]`, sets `[progress+0x1a0] = ([progress+0x26c] % 10 == 0)`.
  If untouched `byte[progress+0x41a] == 0`, sets it to 1 and broadcasts byte `1`
  on `progress+0xb0`.
- Zero `dword[progress+0x1dc]` and `byte[progress+0x1e0]`.
- `TouchProgress` (`0x144e0d290`) idempotently sets `+0x41a=1` and broadcasts
  `progress+0xb0` byte 1.
- Returns 1. On failure returns 0 with no writes.

Vectors: `u10_advance_round5_success` (coins 1000→600, win 2→7, `+0x1a0=1`
when CurrentRound=20, broadcasts 2), `u10_advance_round10_success` (round 10 /
cost 800 / coins 1000→200 / win 0→10, `+0x1a0=0` for CurrentRound=21), plus fail
vectors cost mismatch, coins, win limit, non-final level, flag `+0x90`.

### 5.5 Challenge manager ctor / command — `0x144d72540` / `0x144d72570` — CONFIRMED

- Ctor: `0x144d56330(this)`; vtable `0x14785f288`; `dword[this+0x98] = 5`.
- Command: `obj = 0x144d56740()` (not `0x144d56780`); null → 0;
  `progress = 0x144d56d30(obj)`; null → 0;
  `cost = GetSkipCost(progress, [this+0x98])`;
  `AdvanceChallengeRounds(progress, [this+0x98], cost)`; always returns 0.

Vectors: `u10_challenge_manager_ctor`, `u10_advance_command_combined`.

---

## 6. U15 — level advance gate and approval

### 6.1 `LevelAdvanceGate` — `0x144e2e820(soul, progress, add)` — CONFIRMED

1. Null progress → false. `level = min([progress+0x19c], GetMaxLevel(progress))`.
2. `levelData = 0x144e0aec0(progress, level)`; null or `byte[level+0x90] == 0`
   → false.
3. If `byte[level+0x91] != 0`: require `byte[soul+0x31a] != 0` (script approval);
   **skip the win-count check**. Otherwise require
   `[progress+0x274] + add >= dword[level+0xa8]`.
4. For each required-key entry at `level+0x98`, count `+0xa0`, stride `0x28`:
   skip if `qword[entry+8] == 0`; `DemoBuild` false; resolve via `0x1414ae5b0(entry)`
   with weak retry `0x1414d5a90(entry+8,0,0)` if null; null → false; validate
   class via `0x144d053b0`; `id = dword[R+0x2c]`; `id == 0` → false; require `id`
   present in `soul+0xc8` (count `soul+0xd0`); missing → false.
5. All pass → true.

Related helpers:

- `IsFinalLevelCleared` `0x144e2e9b0(soul)`: progress = `0x144e2dc40()`; null or
  `max <= 0` or `[progress+0x19c] < max` → 0; else `gate(soul, progress, 0)`.
- `CanAdvanceWithRoundDelta` `0x144e35e40(soul)`: progress = `0x144e2dc40()`;
  null → 0; `add = ([progress+0x270] < [progress+0x26c]) ? 1 : 0`; tail-call
  `gate(soul, progress, add)`.
- `GetClearedRound` `0x144e0a7a0`: returns `dword[progress+0x270]` (leaf).

Vectors: 21 gate/is-final/round-delta/cleared-round vectors (see JSON).

### 6.2 `ApproveLevelAdvance` — `0x144d72660` — CONFIRMED

- `gi = (*(*this + 0x170))(this)`; null → false.
- `rdi = [gi+0x228]`; null → false.
- Self-class check against `C = 0x144cff6e0(0)` (called twice), also requires BSS
  byte `0x1489189c0 == 0`.
- `soul = 0x142f072e0(rdi+0x100, C)`; if nonnull calls `0x144e29b80(soul)`.
- `0x144e29b80` raw bytes `C6 81 1A 03 00 00 01 C3` → `mov byte [rcx+0x31a], 1; ret`.
- Function always returns `al = 0` regardless of success.

Vectors: `u15_approve_level_advance` (byte 0→1, map args, class resolver ×2),
`u15_approve_null_gi_field`.

### 6.3 `TryAdvanceGameLevelOnRoundStart` — `0x144e35b20(soul)` — CONFIRMED

1. If `byte[soul+0x319] != 0`: `byte[soul+0x31a] = 0`; return false.
2. `progress = 0x144e2dc40()`; null → clear `+0x31a`; false.
3. `cur = [progress+0x19c]`; `cur >= GetMaxLevel` → clear `+0x31a`; false.
4. `gate(soul, progress, 0)` false → clear `+0x31a`; false.
5. `0x144e12940(progress, cur+1)` (set level); if `[progress+0x19c]` unchanged →
   clear `+0x31a`; false.
6. `newData = 0x144e0aec0(progress, [progress+0x19c])`; if nonnull, iterate strip
   entries at `newData+0x70`, count `+0x78`, stride `0x28`:
   `id = ExtractKeyId(soul, &out, entry)`; if `id != 0` and `[soul+0xd0] != 0`,
   remove every qword `== id` from owned-key array `soul+0xc8` (run compaction
   plus `memmove` via IAT thunk `0x1467d653b`), write count to `soul+0xd0`; if
   removed > 0 broadcast on `soul+0x58`.
7. On success `al = 1`; both paths clear `byte[soul+0x31a] = 0`.

Vectors: `u15_tryadvance_success_key_removal` (`[5,7,9,7,11]` strip id 7 →
`[5,9,11]`, count 3, one broadcast), `u15_tryadvance_success_no_strip`, and
failure vectors for guard `+0x319`, max level, gate false, no level change, null
progress.

### 6.4 `ExtractKeyId` — `0x144e34710(soul, out, entry)` — CONFIRMED

- `qword[entry+8] == 0` → `*out = 0`, return `rax = out`.
- `DemoBuild` false; `R = 0x1414ae5b0(entry)`; if null and `[entry+8] != 0`,
  `0x1414d5a90(entry+8,0,0)` then retry resolve.
- Null → `*out = 0`. Else class validate `0x144d053b0(0)` against class token
  `S = [R+0x10]` (`[C+0x38] <= [S+0x38]` and table entry equals `C+0x30`).
- Valid → qword `*out = [R+0x2c]`. Returns `rax = out` on every path.

Vectors: `u15_extract_keyid_valid`, `_flag_zero`, `_class_fail`, `_weak_retry`.

---

## 7. U20 — key item return on current win

### 7.1 `GatherReturnKeys` — `0x144e2b060(soul, out)` — CONFIRMED

- Zero the out header `{0,0}`; `progress = 0x144e2dc40()`; null → return out.
- `level = 0x144e0a880(progress)` (current-level resolve); null → return out.
- `target = [progress+0x274] + ([progress+0x270] < [progress+0x26c] ? 1 : 0)`
  (ClearedRound < CurrentRound adds 1).
- Iterate groups at `level+0x80`, count `+0x88`, stride `0x18`; skip if
  `dword[group] != target`. For entries pointer `[group+8]`, count `+0x10`,
  stride `0x28`: skip `qword[entry+8] == 0`; `DemoBuild` false; resolve with weak
  retry; class validate `0x144d053b0`; `id = dword[R+0x2c]`; if `id != 0` and not
  already in out, grow out (`0x14113f360(0x408, out, &out.cap)`), append `id`.
- Always returns `rax = out`.

Vectors: `u20_gather_group_match_dedup`, `_cleared_lt_round_adds_one`,
`_target_changes_without_add`, `_weak_retry`, `_class_check_fail`, `_empty_groups`,
`_null_progress`, `_null_level_data`.

### 7.2 `ReturnKeyItemOnCurrentWin` — `0x144e35a30(soul, itemId)` (wrapper `0x144d27660`) — CONFIRMED

- `itemId == 0` → return 0, no gather/free/grant.
- `GatherReturnKeys(soul, &tmp)`; scan for `itemId`.
  - Not found: free `tmp` if nonnull (`0x1411c4430`); return 0.
  - Found: free `tmp`; if already owned in `soul+0xc8`/count `+0xd0` return 1
    without granting; else `GrantKeyItem(soul, itemId)` (`0x144e2e240`), append
    `itemId` to `soul+0xe8` (`0x1412bc710`), return 1.

Vectors: `u20_return_id_zero`, `_not_in_gather_list`, `_grant_new_key`,
`_already_owned`.

---

## 8. Soul persistence — `ReadFromSaveData` / `WriteToSaveData`

### 8.1 `ReadFromSaveData` — `0x144e31ec0(soul, save)` (wrapper `0x144d26460`) — CONFIRMED

**Reset phase:**

- If `dword[soul+0xc0] <= 1`: `dil = 0`, call map reset `0x141218d70(soul+0x78)`;
  else `dil = 1`.
- `dword[soul+0x80] = 0`; if cap `[soul+0x84] != 0`, reserve
  `0x1411400d0(0x14, 4, 0, soul+0x78, 0, &soul+0x84)`.
- `[soul+0xa8] = -1`; `[soul+0xac] = 0`.
- FString block (`soul+0x88`, len `+0xa0`, cap `+0xa4`): len = 0; if cap `< 0` or
  `> 0x80`, set cap `0x80` and call `0x141151160(soul+0x88, 0)`.
- If `dil`: `[soul+0xc0] = 1`; call `0x14120dff0(soul+0x78)`.
- Zero counts for arrays `+0xc8/+0xd0/+0xd4`, `+0xd8/+0xe0/+0xe4`,
  `+0x108/+0x110/+0x114`, `+0x118/+0x120/+0x124`; reserve when caps nonzero.
- Zero `+0xe8/+0xf0` and `+0xf8/+0x100`; reserve if signed caps `+0xf4/+0x104 < 0`.
- `[soul+0x128] = 0`; if `[soul+0x130] != 0`, free (`0x1411c4430`) then zero
  `+0x130/+0x138`.

**Load phase (when `save != null`):**

- Sparse map at `save+0x1f0`: elements pointer at `+0`, inline bitset at
  `+0x10` (= `save+0x200`), bitset pointer at `+0x20` (= `save+0x210`), element
  count at `+0x28` (= `save+0x218`); element stride `0x14` = `{qword key, dword
  value @ +8}`. For each non-deleted entry with `key != 0 && value > 0`, merge via
  `0x1417f9eb0(soul+0x78, elem, elem+8)`; advance iterator via `0x141149f80`.
- Append nonzero qwords from `save+0x240`/count `+0x248` to `soul+0xc8`.
- Append from `save+0x250`/count `+0x258` to `soul+0xd8`.
- Append from `save+0x260`/count `+0x268` to `soul+0x108`.
- Append from `save+0x270`/count `+0x278` to `soul+0x118`; after each append, if
  count > 5: `memmove` (`0x1467d653b`) 0x28 bytes at offset `(count-5)*8`, set
  count 5, shrink `0x14113fd70(8, 4, soul+0x118, 5, &soul+0x124)` — a rolling
  recent-5 window.

**Tail (both paths):** `0x144e2a9c0(soul)`; `0x144e365b0(soul+0x2b0)`;
`byte[soul+0x318] = 0`; `0x144e32490(soul, 0)`; broadcast `&save_local` on
`soul+0x58` and on `soul+0x68`.

Vectors: `persist_readfrom_null_save_reset`, `persist_readfrom_c0_gt1_path`,
`persist_readfrom_save_merge_and_copies` (map callback once, owned keys
`[101,102]`, `+0xd8=[201]`, `+0x108=[301,302]`, recent window
`[403,404,405,406,407]`, two memmoves + shrink calls, payload = save pointer).

*BLOCKER B03:* sparse-map iteration is terminated by stubbing `0x141149f80` to
advance index `+0x14 = 1` on a synthetic one-element map. Element stride,
callback args, and all post-iteration copies are original-code behavior.

### 8.2 `WriteToSaveData` — `0x144e35e90(soul, save)` (wrapper `0x144d2ad20`) — CONFIRMED

- `save == null` → return immediately.
- If `save+0x1f0 != soul+0x78`: map policy copy
  `0x14117f2d0(save+0x228, save+0x238, soul+0xb0, [soul+0xc0])`;
  `n = [soul+0x80]`; `0x1414734d0(save+0x1f0, n)`;
  `0x14113f800(0x14, 4, n, save+0x1f0, [save+0x1f8]=n, [save+0x1fc]=cap)`;
  `[save+0x220] = [soul+0xa8]`; `[save+0x224] = [soul+0xac]`;
  `0x14117e9b0(save+0x200, soul+0x88)`; if `n != 0` copy `n*0x14` bytes from
  `[soul+0x78]` to `[save+0x1f0]`.
- Copy-assign `save+0x240 ← soul+0xc8` (`0x14122a2e0`); filter `save+0x240`
  in place, removing any qword present in `soul+0xe8[0..+0xf0)` (run compaction +
  memmove `0x1467d653b`); write filtered count to `[save+0x248]`.
- Copy `soul+0xd8` → `save+0x250`: `cnt = [soul+0xe0]`; if `cnt == 0` and
  `[save+0x25c] == 0` leave cap 0, else resize
  `0x14115d520(8, 4, cnt, [save+0x25c], &save+0x250, cnt, &save+0x25c)`; if
  `cnt != 0` memcpy `cnt*8` bytes.
- Copy-assign `save+0x260 ← soul+0x108` and `save+0x270 ← soul+0x118`.

Vectors: `persist_writeto_null_save` (no calls),
`persist_writeto_map_filter_copies` (map policy/resize/memcpy, `save+0x220/0x224`,
`save+0x240` `[10,20,30]` filtered against `soul+0xe8=[20]` → `[10,30]` via one
memmove; `save+0x250` resize+memcpy → `[77,88]`; copy-assign `save+0x260`
`[901,902]` and `save+0x270` `[801,802]`),
`persist_writeto_empty_containers` (reshape still called count 0; no memcpy/
resize/memmove; 3 copy-assigns; `save+0x1f8=0`, `save+0x25c=0`).

### 8.3 Recovered field map

**Soul (`BCS_SoulSubsystem`; `TArray` = `{ptr@+0, count@+8, cap@+0xc}`):**

| Offset | Meaning (CONFIRMED from code/vectors unless noted) |
|---|---|
| `+0x58` | delegate: owned-key change & save-loaded (`&save_local` payload) |
| `+0x68` | delegate: save-loaded (`&save_local` payload) |
| `+0x78` | sparse map base (count `+0x80`, cap `+0x84`); merge `0x1417f9eb0` |
| `+0x88` | FString-like buffer (len `+0xa0`, cap `+0xa4`, capped 0x80) |
| `+0xa8` | dword saved to `save+0x220` (reset to -1) |
| `+0xac` | dword saved to `save+0x224` (reset to 0) |
| `+0xb0` | qword passed to map policy copy |
| `+0xc0` | dword save-reset mode (`<=1` → reset A, `>1` → reset B then 1) |
| `+0xc8` | owned key-item IDs TArray (count `+0xd0`, cap `+0xd4`) |
| `+0xd8` | TArray saved to `save+0x250` (count `+0xe0`, cap `+0xe4`) |
| `+0xe8` | TArray of recently returned/granted key IDs (count `+0xf0`); excluded from `save+0x240` |
| `+0xf8` | TArray (count `+0x100`, cap `+0x104`) |
| `+0x108` | TArray saved to `save+0x260` (count `+0x110`, cap `+0x114`) |
| `+0x118` | TArray recent-5 window saved to `save+0x270` (count `+0x120`, cap `+0x124`) |
| `+0x128` | qword zeroed on reset |
| `+0x130` | qword pointer freed on reset, then `+0x130/+0x138` zeroed |
| `+0x2b0` | passed to tail helper `0x144e365b0` |
| `+0x318` | byte zeroed in ReadFrom tail |
| `+0x319` | byte guard in `TryAdvanceGameLevelOnRoundStart` |
| `+0x31a` | approval byte set by `ApproveLevelAdvance` / `0x144e29b80`, cleared by ReadFrom and TryAdvance paths |

**Save object:**

| Offset | Meaning |
|---|---|
| `+0x1f0` | map base during Read/Write (elements ptr `+0`, inline bitset `+0x10`→`save+0x200`, bitset ptr `+0x20`→`save+0x210`, count `+0x28`→`save+0x218`; stride `0x14`) |
| `+0x1f8` / `+0x1fc` | saved map count / cap |
| `+0x200` | FString copy from `soul+0x88` |
| `+0x220` / `+0x224` | dwords from `soul+0xa8` / `soul+0xac` |
| `+0x228/+0x238` | map policy copy args |
| `+0x240/+0x248` | owned-key qword array after exclusion filter |
| `+0x250/+0x258` (cap `+0x25c`) | array from `soul+0xd8` |
| `+0x260/+0x268` | array from `soul+0x108` |
| `+0x270/+0x278` | array from `soul+0x118` |

**Progress object fields exercised:** level `+0x19c`, round%10 flag `+0x1a0`,
reset dword `+0x1dc` / byte `+0x1e0`, coins `+0x238`, CurrentRound `+0x26c`,
ClearedRound `+0x270`, win count `+0x274`, progress-data pointer `+0x2d0`,
touched byte `+0x41a`.

**Reflected property descriptors found:** `CurrentGameLevel` `0x1478f35b0`
(offset `0x19c`), `CurrentCoins` `0x1478f37a0` (`0x238`), `CurrentRound`
`0x1478f3af0` (`0x26c`), `ClearedRound` `0x1478f3b28` (`0x270`),
`CurrentLevelWinCount` `0x1478f3b78` (`0x274`), `MainGameRule` `0x1478f3de0`
(`0x2d0`), `OnKeyItemsChanged` `0x1478f6cb0` (`0x58`), `OwnedKeyItemIDs`
`0x1478f6ef8` (`0xc8`), `ChallengeSkipOptions` `0x1478efd50` (`0x40`),
`RerollCostBase` `0x1478efd88` (`0x50`).

*HYPOTHESIS:* semantic labels "owned keys" (`+0xc8`), "excluded/returned key IDs"
(`+0xe8`), and "recent-5 window" (`+0x118`) are inferred from behavior and
adjacent reflected names; offsets and data flow are confirmed, names not
independently verified in metadata.

---

## 9. Peer corrections and gaps addressed

1. **agent-41 / DemoBuild bytes:** observed `32 C0 C3 CC` (`xor al,al; ret`),
   not `33 C0 C3`. Entry-32 SHA-256
   `05f2a80f50509af600a2175b11ee1995e7fae809dd1c34dfcd47abe9246e7847`.
2. **agent-23 / skip costs:** 400/800 are constructor-initialized at level
   `+0x40` by `0x144de6870`; `game_levels.json` has 0 `ChallengeSkipOptions`.
   Also, single `.pdata` record hashes undercount split functions (e.g.
   `WriteToSaveData` 23 vs 677 bytes, `OnUpdateAlcohol` 39 vs 285 bytes).
3. **agent-30 / persistence gap:** complete Read/Write field flow, map merge
   callback `0x1417f9eb0(soul+0x78, elem, elem+8)`, array copies, recent-5
   memmove/shrink, and `save+0x240` filter against `soul+0xe8` are now covered by
   emulated vectors.

---

## 10. Blockers and next probes

| ID | Severity | Item | Next probe |
|---|---|---|---|
| B01 | BLOCKER | `CS_EVENT_060_00` referenced by stool case 0 is missing from decoded assets, `data_assets.json`, and exe tokens; `DemoBuild` is a false stub | Inspect any non-decoded/patch container; otherwise keep original unreachable behavior and do not fabricate script content |
| B02 | minor | `T_SRS_G_NoGradient` referenced by `MI_PP_SRSOutline_Search` also missing from decoded assets | Renderer squad: confirm UE5 cooked-missing material fallback |
| B03 | minor | Sparse-map iterator `0x141149f80` stubbed to terminate after element 0 in `ReadFromSaveData` vector | If multi-entry ordering matters, emulate `0x141149f80` sparse-bitset stepping |
| B04 | minor | Weak-pointer branch in `OnUpdateAlcohol` (BSS `0x1489189c0`) unexercised since byte is 0 in image | Optional vector setting the byte and stubbing `0x14141a2a0` |

---

## 11. Reproduction

From `repo/`:

```powershell
python tools\rev\p41_agent60_probe.py --check --emit --out analysis\rev\p41_agent60_vectors.json
python -m pytest tests\rev\test_p41_agent60_probe.py -q
```

Expected output of the probe:

```text
[check] exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 size=151393064 image_base=0x140000000
[check] static checks: 18/18 pass
[check] assets: event_scripts=126 060_00=0 060_01=1 ref_060_00_present=False stool_has_ref=True
[emit] vectors: 95/95 pass, assertions: 518/518 pass -> analysis\rev\p41_agent60_vectors.json
```

The pytest suite always validates the committed JSON and enforces consistency
between `p41_agent60_findings.json` (function VAs/sizes/body hashes) and the
probe output; when the original exe is present it re-runs the probe and compares
all static facts, vectors, assertion results, and hashes against the committed
evidence.
