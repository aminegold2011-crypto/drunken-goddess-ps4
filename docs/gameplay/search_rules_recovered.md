# Recovered search/collection rules (p06)

**Task:** `p06` — Recover exact search/collection rules and missing-event behavior
**Owner:** agent-1 (branch `agent-1/p06`)
**Machine-readable companion:** `analysis/gameplay/search_rules_recovered.json`
**Deterministic oracle + vectors:** `tools/gameplay/p06_search_rules_oracle.py`, `analysis/gameplay/p06_search_rules_vectors.json`
**Raw-PE probe:** `tools/rev/p06_search_rules_probe.py`, `analysis/rev/p06_search_rules_probe.json`
**Tests:** `tests/gameplay/test_p06_search_rules.py`

## 1. Summary

This dossier replaces the unresolved defaults/hooks for `U01`–`U21` recorded in
`reports/tasks/g03.md` with behavior recovered from the original shipping
Windows executable, its cooked data, and emulation of the original x86-64
bodies. Every item has recovered rules with exe addresses, pseudocode, data
chain, and deterministic vectors; residual unknowns are recorded as explicit
caveats with next probes.

Results at a glance:

| Result | Detail |
| --- | --- |
| Recovered | U01, U02, U03, U04, U06, U08, U09, U10, U13, U14, U15, U16, U17, U20 |
| Recovered with explicit caveats | U05, U07, U11, U12, U18, U19, U21 |
| Resolved blocker | C01/U07 IMC_Search modifiers recovered (agent-52: probe 174/174, host emulation 25,052/0). Residual caveat: runtime LookSettings sensitivity TArray population is unknown; CDO arrays are empty => 1.0f fallback and invert false |
| Missing packages | `CS_EVENT_060_00` **absent and unreachable as shipped**; `T_SRS_G_NoGradient` **present and resolved** |
| Console status | Host-side verification only; PS4/Orbis hardware execution is console-PENDING and not claimed |

Source of truth: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, size
151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000` (kept in `C:\dgps4-cache\original`, never committed). Tool
versions used by owner/helpers: Python 3.12.10, pefile 2024.8.26, capstone
5.0.7, unicorn 2.1.4, pytest 8.x.

## 2. How to reproduce

```powershell
# From repo root, with the original exe available for the raw-PE probes:
python tools/gameplay/p06_search_rules_oracle.py --check
python tools/gameplay/p06_search_rules_oracle.py --emit
python tools/rev/p06_search_rules_probe.py --check --expect-json analysis/rev/p06_search_rules_probe.json
python tools/rev/p16_agent52_input_modifier_probe.py --expect-json analysis/rev/p16_agent52_input_modifier_probe.json --check
python -m pytest tests/gameplay/test_p06_search_rules.py tests/rev/test_p16_agent52_input_modifier_probe.py -q
```

Observed verification (owner baseline + agent-52 closure):

- `p06_search_rules_oracle.py --check`: `evidence: PASS pins=14 facts_groups=14`,
  `vectors: 311 total`, `CHECK OK` (`118,624` bytes, SHA-256
  `bdecaa6420c4246b3f6e1e15183ec2ef7aa2405e1d28ef74513294cbae7c1a88`).
- `p06_search_rules_probe.py --check --expect-json ...`: generated JSON matches
  `analysis/rev/p06_search_rules_probe.json` (`40,359` bytes), `checks 138/138
  passed; failed=0` (includes U11 `HasEscapeSpecialSoul 0x144d91a70` anchors
  added by fix06 helper agent-29).
- `p16_agent52_input_modifier_probe.py --expect-json ... --check`: `174/174`
  checks pass (24 window hashes, 30 model vectors, 2 labelled
  `configured_test_only`), JSON
  `analysis/rev/p16_agent52_input_modifier_probe.json` (`86,929` bytes, SHA-256
  `b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775`).
- Vector distribution: U01 7, U02 32, U03 2, U04 21, U05 5, U06 4, U07 30, U08
  24, U09 21, U10 26, U11 5, U12 5, U13 23, U14 7, U15 10, U16 10, U17 35,
  U18 16, U19 6, U20 9, U21 13.

Conventions: VAs are absolute; field offsets are `+0xNN` from the named object.
Decoded EventScript JSON uses 0-based `export_index`; property `package_index`
references are 1-based Unreal package indices and are converted with
`package_index - 1` (this conversion is enforced by the owner oracle).

## 3. Missing assets and missing-event behavior

### 3.1 `CS_EVENT_060_00` — absent, unreachable branch

`CS_Serach_ConfirmFinishSearch` root export 50 has an `IF` export 43 testing
`FamInRoom` (shows `ShowBlackBelt` `SYS_BAR_FAMROOM_STOOL`) and then a `Switch`
export 49 with five cases. Case 0 (export 20) has conditions
`DemoBuild && HasKey(KEY_GOLD)` and a `RunScript` target
`CS_EVENT_060_00`.

Evidence that the package does not exist in the shipping build:

- `analysis/gameplay/event_scripts_decoded.json`: 126 assets / 6,547 exports /
  0 errors; 153 `RunScript` refs / 49 distinct targets; `CS_EVENT_060_00` is
  the **only** missing target (sole reference site
  `CS_Serach_ConfirmFinishSearch` export 44, the `CBS_Command_RunScript`
  inside case 0). `CS_EVENT_060_01` is present.
- Exe token scan: 0 ASCII and 0 UTF-16 occurrences of `CS_EVENT_060_00`.
- `analysis/iostore/packages.jsonl` and
  `analysis/extraction/manifest.part-001.jsonl`: absent.
- `DemoBuild` predicate at `0x144480680` is `32 c0 c3 cc` (`xor al, al; ret;
  int3`), always returning false; condition thunk `0x144d90f80` is a relative
  `jmp` (`e9 fb f6 6e ff`).

Consequence: case 0 is dead in the original shipping build. Do not fabricate
`CS_EVENT_060_00` script contents and do not substitute `CS_EVENT_060_01`
(which is legitimately referenced by `CS_EVENT_070_00` export 43, ref 44).
`CS_Search_GetKey_Gold` contains the live DemoBuild media branch: DemoBuild
plays `T_PRERENDER_CRIME`, otherwise `T_PRERENDER_PUNISHMENT`.

### 3.2 `T_SRS_G_NoGradient` — present (stale `missing_packages` false positive)

`analysis/gameplay/search_mode.json` listed `T_SRS_G_NoGradient` as missing.
That entry is a corpus-index false positive:

- Texture asset `/Game/_Fab/StylizedRenderingSystem/Textures/Gradients/T_SRS_G_NoGradient`
  is extracted in `analysis/textures/texture_inventory.json` (`/textures/1122`):
  512 x 1, mip_count 10, converted PNG 99 bytes, SHA-256
  `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`
  (opaque white RGBA 512x1).
- iostore package `ac42cb88106d1c54`; `.uasset` 1,490 bytes and `.ubulk`
  3,584 bytes present in the extraction manifest.
- Bound in `MI_PP_SRSOutline` and `MI_PP_SRSOutline_Search`. The Search
  material has 14 `TextureParameterValues`, all pointing at this asset:
  `SB`, `H`, `R`, `S`, `RB`, `HB`, `RS`, `RSB`, `MR`, `MRB`, `MS`, `MSB`,
  `MH`, `MHB` Gradient. (Agent-13 reported 16 total references across both
  materials; the 14 count is specifically `MI_PP_SRSOutline_Search`.)

The real asset must be sampled; no fallback texture is required for the
shipping data. Renderer/PS4 GNM sampling remains console-PENDING.

## 4. Recovered rules U01–U21

### U01 — Search resume from save and session entry state

**Status:** recovered. **Vectors:** 7 (`can_resume_from_save`,
`search_resumed`).

Addresses:

- `0x144d909e0` — `CanResumeSearch` wrapper: weak-resolve path
  `0x144d56780` -> holder `+0x1e8` -> `0x144d56dc0` -> `CanResumeFromSave`
  (any null => false).
- `0x144e181a0` — `CanResumeFromSave(save)`.
- `0x144d92880` — `SearchResumed` reads `byte[sm+0x1f0] != 0`.
- `0x144d23d10` — `IsResumedFromSave` thunk.
- `0x144e1e040` — `ResumeFromSave(progress, save)`.
- `0x144e200f0` — `Start(sm, bIsWon, param3)`.
- `0x144e1a020` — `ForceEndSearch(sm)`.
- `0x144e200e0` — `SkipNextSearchCostReduction` sets `byte[sm+0x159] = 1`.

Pseudocode:

```text
CanResumeFromSave(save):
  return save != null
      && s32[save+0x28] >= 7          # save schema version
      && byte[save+0x280] != 0        # bInProgress

SearchResumed(sm):
  return byte[sm+0x1f0] != 0

ResumeFromSave(progress, save):
  guard first virtual [vt+0x2e8]() == 0
  copy save fields -> sm (bWin +0x281, alcohol +0x284/+0x288,
      remaining/max search +0x28c/+0x290, arrays +0x298/+0x2a0 and
      +0x2b8/+0x2c0, flags +0x2c8/+0x2c9)
  word[sm+0x1f0] = 0x0101
  level = save-derived (restored/incremented only when +0x26c == 0)
  Start(sm, save+0x281, 0)
  restore sm+0x211 / sm+0x212
  rollback if second virtual [vt+0x2e8]() == 0
  clear save+0x1b7 / save+0x41c
  return 1
```

`Start` details from agent-27 interim facts: `sm+0x70 = bIsWon` (Param2),
`param3` stored at `sm+0xc8`; `sm+0x1f1` gates resume; FText `SEARCH_COUNT`
(`0x14793cec8`) shown when `world+0x228` resolves via `0x144de9ec0`, and
`TOILET_SEARCH` (`0x14793cee8`) only when `Param2 == 0` and `sm+0x1f1 == 0`.
On success broadcasts `+0x90`/`+0x80` on changed counts.

`ForceEndSearch`: if `s32[sm+0x78] <= 0` no-op; otherwise sets it to 0,
broadcasts `sm+0x80` then `sm+0xa0 {old, 0}` (not `+0x90`), and tail-calls
`0x144e06500(progress)` when progress is non-null.
`SkipNextSearchCostReduction` sets `byte[sm+0x159] = 1`.

Persistence counterpart (agent-48/58/60): `WriteToSave 0x144e20ec0` early-outs
when `byte[sm+0x1f1] != 0`, writes `save+0x280 = 1`, `+0x281 = sm+0x70`,
`+0x28c = sm+0x78`, `+0x290 = sm+0x74`, rabbit/soul assignment arrays,
flags, and alcohol; save schema version 7 minimum, current writer emits `0x13`
(19). Agent-48's descriptor decode (`BCS_SaveGame` `0x1478e05b0`, size `0x2d0`;
`BCS_SearchSaveState` `0x1478dd960`, size `0x50`, `SearchState @save+0x280`)
fixes the saved field layout: `bInProgress +0x280`, `bWin +0x281`,
`PlayerAlcohol +0x284`, `FamAlcohol +0x288`, `RemainingSearchCount +0x28c`,
`MaxSearchCount +0x290`, `SoulAssignments +0x298` (stride `0x10`),
`RabbitSpotName +0x2a8`, `bRabbitFound +0x2b0`, `RabbitAssignments +0x2b8`
(stride `0x14`), `bFamRoomDocumentsRead +0x2c8`, `bBarDrinkUsed +0x2c9`.
Caveat C12: `Start` wrapper and rollback-virtual details are from
agent-27 interim `#p06` facts (branch not pushed at bundle time).

### U02 — Soul draw RNG, pass 1, pass 2, and weighted selection

**Status:** recovered. **Vectors:** 32 (`lcg_next`, `mode_accepts`,
`pass1_select_byte`, `fisher_yates_forward`, `pick_grouped`,
`pick_weighted`, `slot_choice`, `draw_record_hex`, `acquire_soul` plus
acquire-side cases).

Addresses:

- `0x144e2a3f0` — `BuildSearchAssignments(this, out, param3)`.
- `0x144e2c080` — `DrawSearchAssignments(this, out, param3, seed_pair)`.
- `0x144e2c9a8` — LCG step inside `DrawSearchAssignments`:
  `imul ebx, [rdi+4], 0x0bb38435; add ebx, 0x3619636b`; at `0x144e2c9bd`
  `or eax, 0x3f800000` builds the `[1,2)` float before subtracting 1.
- `0x144468878` — process seeding in `0x1444679b0`; `srand` IAT
  `0x1468f2e40`, `rand` IAT `0x1468f2e28`. Default branch seeds
  `srand(low32(QPC1))` and stores `low32(QPC2)` via `0x1411a40c0` to global
  `0x14880857c` (float stream state). Fixed branch (wide flags
  `Deterministic` at `0x147553c50`,
  `UseFixedTimeStep` at `0x147553c70`, `FixedSeed` at `0x147553c98`, parsed by
  `0x1412d38c0`) sets `byte[0x1488140b8] = 1` and passes `r15d`, which is
  must-zero on every path: `srand(0)` and global store `0`.
- `0x144e2f820` — category-A grouped uniform pick.

Pseudocode:

```text
BuildSearchAssignments(this, out, param3):
  r = rand()                          # CRT rand, IAT 0x1468f2e28
  seed_pair = { r, r }                # both dwords identical
  DrawSearchAssignments(this, out, param3, &seed_pair)

rng(n):                               # only seed_pair[1] evolves
  new  = (old * 0x0bb38435 + 0x3619636b) mod 2^32
  frac = float32((new >> 9) | 0x3f800000) - 1.0f    # [0,1)
  idx  = trunc(frac * n)
  return new, idx

mode_accepts(mode, param3):
  param3 == 0 : mode in {1, 2}
  param3 != 0 : mode in {0, 2}

# Pass 1 (always, any param3):
for soul with AppearOn array (+0x148/+0x150) passing mode/eligibility:
  bytes = distinct nonzero AppearOn bytes in first-occurrence order
  if len(bytes) == 0: skip
  if len(bytes) == 1: pick bytes[0] without RNG
  else: rng(len(bytes)) -> bytes[idx]
  append 12-byte record { byte slot +0, pad 3, u64 spot_id +4 }
if param3 == 0: return

# Pass 2 (param3 != 0):
items = level bytes (+0x60/+0x68), nonzero, not assigned in pass 1, dedupe
forward Fisher-Yates: for i in 0..n-2: j = i + rng(n - i); swap(i, j)
limit = max(0, min(level+0x58, n))
cap   = clamp(level+0x5c, 0, 100)
for i in 0..limit-1 while A or B nonempty:
  roll = rng(100)
  roll < cap ? (A if A nonempty else B) : (B if B nonempty else A)
```

Candidate lists:

- **A** (category 0): appear-on flag `obj+0x140 == 0` and no `AppearOn` list,
  weight `obj+0xf4 > 0`, mode 0 or 2, eligible (`0x144e2f600`). Selection
  groups by nonzero `u64 group_key obj+0xf8`; key 0 is its own group; group
  weight = `max(member weight)`; two LCG steps: `rng(sum group weights)` over
  groups in first-seen order, then `rng(member_count)` uniform over members
  (second step consumed even for a one-member group).
- **B** (category 1): same weight/mode/appear/eligibility gates; weighted
  pick `rng(sum(max(0, weight)))` then linear walk.

Output record: 12 bytes (`<B3xQ`): byte slot, zero pad, `u64 spot_id`.
`BuildSearchAssignments` then resolves spot IDs through map `+0x320`,
finalizes the assignment state through `0x144e30f80`, and reapplies the
previous assignment through `0x144e33a40` (ref-counted 0x20-byte keys only, no
float math; agent-18).

Caller-chain provenance for `param3` (static probe
`tools/rev/p16_agent28_search_provenance_probe.py`, 81/81 checks): the only
call to `BuildSearchAssignments 0x144e2a3f0` is from `0x144e2e4e0` at
`0x144e2e762`; it forwards its own `dl` argument (`0x144e2e4e3` saves,
`0x144e2e6d8` reloads, `0x144e2e756` sets `r8b`). `0x144e2e4e0` is called by
`0x144e175b0` at `0x144e176cf` (forwarding its `dl` saved at `0x144e175ca`)
and by Blueprint thunk `0x144d22860` at `0x144d228d2` (`setne dl` from the
popped bool arg at `0x144d228cf`). `0x144e175b0` is entered by `ByWin
0x144e16190` with `mov dl,1` (`0x144e164ac`, call `0x144e164b1`) and by
`ByLose 0x144e15ce0` with `xor edx,edx` (`0x144e15fcb`, call `0x144e15fd0`).
When the resumed flag `byte[sm+0x1f0] != 0` (guard `0x144e17695`),
`0x144e175b0` instead calls `0x144e357c0` at `0x144e176c1` (restore from
save) and never rebuilds assignments. `Start 0x144e200f0` is called by
`ResumeFromSave 0x144e1e040` with `r8d=0` (`0x144e1e2e8`, call
`0x144e1e302`) and by Blueprint thunk `0x144d2a550` with `r8b = (popped bool
arg2 != 0)` (`0x144d2a606`, call `0x144d2a60a`). Thus for every fresh
Win/Lose result build, `param3 = bIsWon`: Win -> 1 (pass 1+2 normal pool),
Lose -> 0 (pass 1 only / Lose pool). The host adapter's
`last_result == Lose ? 0 : 1` matches this for fresh results; the host state
has no resumed flag, so the resumed restore path (`0x144e357c0`) is not
modeled by `param3`.

Process seeding (function `0x1444679b0`, same static probe): flags
`Deterministic` (`0x147553c50`), `UseFixedTimeStep` (`0x147553c70`) and
`FixedSeed` (`0x147553c98`) are parsed by `0x1412d38c0` at
`0x144468760/0x14446877b/0x14446883e`. Fixed branch `0x144468869` is entered
when `Deterministic` parses true (`0x144468821`), cached byte `0x1488140b9`
is nonzero (`0x144468826/0x14446882d`), or `FixedSeed` parses true
(`0x144468843/0x144468845`); it writes `byte[0x1488140b8] = 1`, then calls
`srand(r15d)` at `0x144468878` and `0x1411a40c0(r15d)` at `0x144468880`.
Must-zero CFG dataflow over the reachable body of `0x1444679b0`
(0x1444679b0..0x14446b000, 2,684 instructions) proves `r15d == 0` at
`0x144468760/0x144468821/0x144468869/0x144468870/0x144468873/0x144468878`,
so fixed mode is `srand(0)` and dword `[0x14880857c] = 0`. Default branch
reads `QueryPerformanceCounter` twice (IAT `0x1468f1b40` at `0x144468851`
and `0x14446885e`): `low32(QPC1) -> ebx -> srand`, `low32(QPC2) -> edi ->
0x1411a40c0`, then jumps to `0x144468876` skipping the fixed branch.
`-UseFixedTimeStep` alone only affects a copied config byte, not the fixed
branch. Caveat C09: loose `Config\` contains no INI setting
`FixedSeed`/`Deterministic`; whether packaged/cooked config or launch
arguments enable the fixed branch remains unverified.

### U03 — Omitted Soul `AppearOn` default and fixed-spot wiring

**Status:** recovered. **Vectors:** 2 (`pass1_select_byte` cases).

- `0x144e16190` — `ByWin` helper; `0x144e15ce0` — `ByLose` helper
  (agent-41).
- `0x144e15480` — `ActivateInteractPoints` / fixed-slot mapping.
- Omitted `AppearOn` serializes no appear restriction; those souls enter the
  ordinary pass-2 draw pool (appear-on flag `obj+0x140 == 0`, no `AppearOn`
  list). Default behavior is therefore Win/normal, not Lose.
- Explicit `AppearOn = EBCS_SoulSearchResult::Lose` is present on exactly
  three souls: `SOULS_UNIQUE_ICE01`, `SOULS_UNIQUE_ICE02`,
  `SOULS_UNIQUE_ICE03`. They route through pass-1 AppearOn selection on a Lose
  result.
- `FixedSpotCandidates`: `SOULS_SPECIAL_GOLD01` and
  `SOULS_SPECIAL_SILVER01` -> `WallMirror`; `SOULS_UNIQUE_ICE01/02/03` ->
  `ToiletMirror`.
- Five souls are guaranteed when available: `SOULS_SPECIAL_GOLD01`,
  `SOULS_SPECIAL_SILVER01`, and `SOULS_UNIQUE_ICE01/02/03`; no Common soul is
  guaranteed.
- Cooked data: 54 soul assets, categories Special 2 / Unique 41, 38 assets
  with `DrawWeight`; 51 omit `AppearOn`. `BookPile` is an interact point with
  `AppearOn = Win`.

Fixed-spot enum-to-slot mapping uses the `EBCS_SearchModeInteractPointID`
singleton `0x144d10460` / global `0x148afdaf0` (agent-58).

### U04 — `RequiredSoulIDs`, special-drink multiplier, eligibility and acquire

**Status:** recovered (C02/B01 closed by agent-46; real-body Unicorn vectors).
**Vectors:** 21 (`required_coin`, `soul_eligibility`) plus the agent-46 C02
suite (89 eligibility + 10 dedup) and agent-29 strict exe conformance 73/73.

Addresses:

- `0x144e2f600` — eligibility predicate `(this, soul, level, phase)`.
- `0x144e2a6d0` — `CanAcquireSoul`.
- `0x144e2d9e0` — `GetEffectiveRequiredCoin`.
- `0x144e293e0` — `AcquireSoul`.
- `0x144e2e120` — `GetSpecialDrinkRateMultiplier` (sparse map keyed by drink;
  default `1.0f`; map counts `+0x2d0/+0x2fc`, buckets `+0x310/+0x300/+0x308`,
  entries `+0x2c8`).
- `0x144e0ab30` — `GetEffectiveRate(progress)`; effective rate struct at
  `+0x40` (final-level/challenge rate selection else default `0x144de61c0+0x40`).
- `0x144e0c540` — `HasFinalLevelFlag`.
- `0x144e0bdb0` — keyed save flag lookup (used by `TipAcquired` and
  `RabbitMemoAcquired`; save `+0x180/+0x188`).
- `0x144e36370` — spawn-list suppress gate on `soul+0x1d8`.

Eligibility pseudocode (confirmed by 14 emulated vectors and the agent-46
real-body C02 suite):

```text
eligible(this, soul, level, phase):
  if !byte[soul+0x30]: return false
  if byte[soul+0x3c] != 1:                 # not Unique
      if max(0, acquiredCount[this+0x78][id]) > 0: return false
  if progress != null and IsChallengeMode(progress):   # 0x144e0c540
      if GrantKeyItems.Num() (soul+0x198) != 0: return false
      # challenge shortcut skips level/stage/phase/+0x124/RequiredTipID
  else:
      if level < s32[soul+0x108]: return false
      if allowedLevels(soul+0x110/0x118) nonempty and level not in list: return false
      if phase < s32[soul+0x120]: return false
      if s32[soul+0x124] > 0:              # RequiredUnlockedSpecialDrinkCount
          if progress == null: return false
          if CountUniqueSpecialDrinks(progress) < s32[soul+0x124]: return false
      if soul+0x138 != 0 and (progress == null or !FlagSatisfied(progress, soul+0x138)):
          return false
  for id in RequiredSoulIDs(soul+0x128/0x130):   # both paths
      if acquiredCount[id] < 1: return false
  return true

CountUniqueSpecialDrinks(progress):        # 0x144dcdac0 over UnlockedDrinks +0x2e0/+0x2e8
  skip null / +0x30==0 / +0x48==0 / +0x49!=0 entries;
  insert low32(DrinkID at +0x34) into a set; return set size
```

Required coin and acquisition:

```text
requiredCoin(soul, progress):
  m = float32[GetEffectiveRate(progress)+0x40]
  if !finite(m) or m < 0: m = 1.0f          # 0x146926338
  base = max(0, s32[soul+0xf0])
  return clamp(floor(double(base) * double(m)), 0, 2147483647)  # 0x14695a190

AcquireSoul(soul_id):
  s = FindSoulByID; if !s or !byte[s+0x30]: return
  if s+0x3c != 1 and max(0, acquired[s_id]) > 0: return
  req = requiredCoin(...)
  if s32[progress+0x238] < req: return       # equality succeeds
  if req > 0: SetCoin(progress, coins - req)
  acquired[s_id] += 1                         # unique repeats increment; -3 -> -2
  recent = (recent + [s_id]) keep last 5
  if !gate_0x144e36370(s+0x1d8): spawnList(this+0x108).append(s_id)
  broadcast SOUL_GET (0x14793d270)
  key-item grant loop over soul+0x190/+0x198
```

Gate `0x144e36370(soul+0x1d8)` returns true (suppress append) when the float
at `+0x1d8` is within epsilon of `1.0f`, dwords `+4/+8/+0xc` are zero,
dword `+0x10 <= 0`, and dword `+0x30 == 0`; a nonzero `+0x4` forces false
(append). Owner oracle vectors use values far from the epsilon boundary.

C02/B01 is closed by agent-46: `0x144e2f600` eligibility, `0x144dcdac0`
distinct-special-drink counter, the `0x144e0c540` challenge shortcut and
`0x144e2a418` FixedSeed source are implemented in `search_collection.{h,cpp}`
and verified by `analysis/gameplay/p16_agent46_c02_c09_vectors.json`.
The semantic label of `0x144e0bdb0` is a keyed save-flag lookup shared by
`TipAcquired`/`RabbitMemoAcquired`.

### U05 — Rabbit reward/memo gating and `RabbitHasMemo` source

**Status:** recovered with caveat C04. **Vectors:** 5 (`rabbit_script_run`,
`rabbit_has_memo`).

Addresses:

- `0x144d92640` — `RabbitHasMemo` condition: weak wrapper `0x141504aa0` ->
  `0x144cfc020` -> `0x144e1a340`.
- `0x144e1a340` — scans `sm+0x200` (`+0x208` count) entries stride `0x20`:
  match rabbit key at `entry+0x14`, `byte[entry+0x1c] == 0`, return
  `qword[entry+4]`.
- `0x144d92700` — `RabbitMemoAcquired` -> `0x144e0bdb0(subA, qword[0x148b00408])`.
- `0x144d73100` — `MarkRabbitMemoAcquired` -> `0x144e0d9c0`.
- `0x144d74860` — `ShowRabbitMemo` command.
- `0x144d23cf0` — `IsRabbitFoundInSearch` reads `byte[rcx+0x1fc] != 0`.
- `0x144d1e240` — `GetActiveRabbitSpot` reads `byte[rcx+0x1f3]`.

Script `CS_Search_Rabbit` behavior:

```text
AddCoin(Amount = 50)                     # unconditional
if !ChallengeMode && RabbitHasMemo:      # ChallengeMode condition has bNegate=true
    ShowBlackBelt; Wait; PlaySE(Memo_Open); ShowRabbitMemo
```

`BP_InteractObject_Rabbit` contains only `HideCoinPanel` / `ShowCoinPanel`;
it adds no coin or memo logic. Caveat C04: there is no once-per-rabbit guard
in the script or BP; whether a rabbit can be re-interacted/rewarded repeatedly
depends on interact-point consumption/reward flow (agent-35/48 pending).
Persisted rabbit assignment entries are `{FName SpotName, qword MemoID, byte
bFound}`; runtime entries are 0x20 bytes at `sm+0x200` (agent-58).

### U06 — `SetFamInRoom` / `SetPlayerInFamRoom` argument semantics

**Status:** recovered. **Vectors:** 4 (`propertyless_bool_default`,
`set_fam_in_room`, `set_player_in_fam_room`).

- `0x144d73c80` - `BCS_ChobiCommand_SetFamInRoom`: flag = `byte[cmd+0x98]`.
  Calls `0x144e12aa0(progress, flag)`: `cmp byte[rcx+0x25c], dl; je ret` at
  `0x144e12aaa`, so an unchanged value is a complete no-op (no write, no
  `+0x41a` dirty mark, no broadcast). On change it writes `progress+0x25c`;
  only when `byte[progress+0x41a] == 0` does it set `+0x41a = 1` and broadcast
  `0x142302eb0(progress+0xb0, &{1})`. Getter `0x144e0c520`.
- `0x144d74720` — `BCS_ChobiCommand_SetPlayerInFamRoom`: flag =
  `byte[cmd+0x98]`, calls `0x144e200d0(sm, flag)`, writes `byte[sm+0x210]`.
- Both are property-driven; constructor default is `false/0` for propertyless
  commands. This supersedes the g03 hardcoded enter/exit guess.

Cooked script occurrences:

| Command | Total | Propertyless (default false) | Explicit true |
| --- | --- | --- | --- |
| `SetFamInRoom` | 5 | `CS_Battle_Start` #3, `CS_EVENT_090_01` #17, `CS_Search_FamRoomDoor` #9 | `CS_EVENT_080_00` #5, `CS_EVENT_110_01` #19 |
| `SetPlayerInFamRoom` | 3 | `CS_EVENT_END07_01` #35, `CS_Search_FamRoomExit` #4 | `CS_EVENT_090_00` #32 |

### U07 — IMC_Search input modifier chains and ModifyRawValue semantics

**Status:** recovered with explicit caveat C01 (runtime sensitivity TArray
population unknown). **Vectors:** 30 (`input_modifier_chain`,
`input_action_sum`; 28 modifier chains + 2 action sums; 2 configured-test-only
vectors are explicitly labelled and are NOT recovered defaults).

Recovered from the original shipping exe by agent-52 (static PE probe
`tools/rev/p16_agent52_input_modifier_probe.py`, 174/174 checks; host-side
Unicorn emulation of the recovered bodies 25,052 checks / 0 mismatches,
temporary harness not committed) plus cooked
`analysis/input/cooked_input_assets.json`.

Addresses (all pinned in the probe by byte-window or byte-anchor hashes):

- `0x1444bfe90` — `UInputModifierDeadZone` CDO ctor: Lower f32[+0x28] = 0.2,
  Upper f32[+0x2c] = 1.0, Type byte[+0x30] = 1 (Radial; 0 Axial, 1 Radial,
  2 UnscaledRadial).
- `0x1444bffe0` — `UInputModifierScalar` CDO ctor: X/Y/Z doubles
  [+0x28]/[+0x30]/[+0x38] = 1.0 (constants at `0x14862d288`, `0x14862d298`).
- `0x1444bff10` — `UInputModifierNegate` CDO ctor: bX/bY/bZ bytes
  [+0x28]/[+0x29]/[+0x2a] = true.
- `0x1444c0130` — `UInputModifierSwizzleAxis` CDO ctor: Order byte[+0x28] = 0
  (YXZ).
- `0x144d0ea10` — `BCS_InputModifier_LookSettings` CDO ctor: Device byte[+0x28]
  = 0 (Mouse; 1 Gamepad); registration thunk `0x144cfdf60`, class name
  `BCS_InputModifier_LookSettings` (UTF-16 at `0x14790d608`, module
  `/Script/Bacchus`).
- `0x1444cf350` — DeadZone `ModifyRawValue`: tag 0 copies 32 bytes unchanged;
  dz_type 0 Axial remaps each float32 component
  `inv_range = 1/(upper-lower)`, `m = max(|c|-lower, 0)`,
  `s = min(m*inv_range, 1)`, sign restored, tag=3; dz_type 1 Radial /
  2 UnscaledRadial normalize direction (`norm2 == 1` keeps, else
  `inv = 1/sqrt(norm2)` when `norm2 >= 1e-8`, else zero vector) and scale by
  length remap: Radial `max((len-lower)/(upper-lower), 0)` clamped 1,
  UnscaledRadial `0 if len < lower else min(upper, len)` sign-restored —
  tag=3 (3D for tag 3, 2D z=0 for tag 2); tag 1 radial scales x only with y,z
  preserved (UnscaledRadial x=0 if |x|<lower else min(upper,|x|)); dz_type>2
  passthrough with tag=3 (after the tag-0 copy). Host emulation 24,480/24,480.
- `0x1444cfa60` — Negate `ModifyRawValue`:
  `out.xyz = in.xyz * (bXYZ ? -1.0 : +1.0)` in doubles (+1.0 at
  `0x146926398`, -1.0 at `0x14693f1e8`); out.tag = 3 always; never masks.
- `0x1444cfd40` — Scalar `ModifyRawValue`: tag 0 copies 32 bytes unchanged;
  otherwise per-axis double scale (X,Y,Z); out.tag = 3.
- `0x1444d0830` — SwizzleAxis `ModifyRawValue`: Order 0 YXZ(y,x,z), 1
  ZYX(z,y,x), 2 XZY(x,z,y), 3 YZX(y,z,x), 4 ZXY(z,x,y), >=5 identity; tag
  copied; tag 0/1 masks y=z=0; tag 2 masks z=0.
- `0x144dc2b30` — LookSettings `ModifyRawValue`: null settings => 32-byte copy
  unchanged with NO tag masking; non-null reads Device[+0x28], sensitivity via
  `0x144db78a0`, invert via `0x144db80a0`; `x' = x * double(sens)`,
  `y' = y * double(f32(f32(factor) * f32(sens)))` with
  `factor = -1.0f @0x14693de90` if invert else `+1.0f @0x146926338`, `z' = z`;
  out.tag = input tag then mask y/z per tag (0/1: y=z=0; 2: z=0).
- `0x144db7280` — LookSettings GetSettings helper (0x4f bytes).
- `0x144db78a0` — LookSettings sensitivity: singleton accessor `0x144cec630`
  gives settings at `[+0x118]`; index = `[settings + (gamepad ? 0x1d8 : 0x1d4)]`
  clamped to [1,10]; tail-jump `0x144db3e00` selects gamepad TArray `+0xe8`
  else mouse `+0xd8`, returns `element[idx-1]` when in range else fallback
  float +1.0 at `0x146926338`.
- `0x144db80a0` — LookSettings invert getter: device 1 => byte[+0x1e9], else
  byte[+0x1e8].
- `0x144d0e3f0` — `BCS_GameUserSettings` ctor: `+0x1d4 = 5` (mouse index),
  `+0x1d8 = 5` (gamepad index), `+0x1e8/+0x1e9 = 0` (invert false both),
  `+0x1fc = 1.0f`; it does NOT populate the sensitivity TArrays `+0xd8`
  (mouse) / `+0xe8` (gamepad). Base ctor `0x142870310` zeroes TArray headers
  `+0xd8/+0xe0` (and relies on zero-init for `+0xe8/+0xf0`). CDO result: both
  arrays empty => lookup index clamps to element 4 but Num==0 => fallback
  1.0f and invert false for both devices.
- `0x1444c128b` — UInputAction ValueType byte[+0x40] read: IA_Move and IA_Look
  raw tag = 2 (Axis2D), IA_Interact tag = 0 (Boolean).
- Constants: double +1.0 `0x146926398`, double -1.0 `0x14693f1e8`, float +1.0
  `0x146926338`, float -1.0 `0x14693de90`.

`FInputActionValue` layout (32 bytes): doubles x@0, y@8, z@0x10; tag
byte@0x18 (0 Boolean, 1 Axis1D, 2 Axis2D, 3 Axis3D). Tag masking: tag 0/1 =>
y=z=0; tag 2 => z=0. Applied by SwizzleAxis (tag preserved) and by non-null
LookSettings; Scalar/DeadZone tag 0 copy unchanged; Negate never masks and
forces tag 3.

Cooked `IMC_Search` (`/Game/Bacchus/Gameplay/Input/IMC_Search`,
InputMappingContext, 15 exports, 15 mappings; raw dump sha256
`f82946fecf35ab51642897cd6570f75ed747219c63a0fa25f69e457ad7d28ff0`,
normalized exports digest
`827e06decc4c0be432c49632f916515d31ea7ba35e1791992fd46cf03d031ac3`,
mappings digest
`0cee87bed71e64ec21786e768fa48602cebbba4b7ed61ffcbbfbd23268ade50c`):

| Key | Action | Modifier chain (serialized order) |
| --- | --- | --- |
| `W` | IA_Move | `SwizzleAxis_0` |
| `S` | IA_Move | `SwizzleAxis_1`, `Negate_4` |
| `A` | IA_Move | `Negate_1` |
| `D` | IA_Move | (none) |
| `Up` | IA_Move | `SwizzleAxis_2` |
| `Down` | IA_Move | `SwizzleAxis_3`, `Negate_2` |
| `Right` | IA_Move | (none) |
| `Left` | IA_Move | `Negate_3` |
| `Gamepad_Left2D` | IA_Move | `DeadZone_0`, `Scalar_0` |
| `E` | IA_Interact | (none) |
| `Mouse2D` | IA_Look | `LookSettings_0` (propertyless => Device Mouse) |
| `Gamepad_Right2D` | IA_Look | `Negate_0`, `DeadZone_1`, `LookSettings_1` (Device Gamepad) |
| `Gamepad_FaceButton_Bottom` | IA_Interact | (none) |
| `SpaceBar` | IA_Interact | (none) |
| `Enter` | IA_Interact | (none) |

Only two modifier exports carry serialized properties: `Negate_0` writes
`bX=false` and `bZ=false` (so Gamepad_Right2D flips Y only), and
`LookSettings_1` writes `Device=Gamepad`. The other 12 modifier exports are
propertyless, so their CDO defaults above apply. All mappings are
`InheritSettingsFromAction`.

Recovered Blueprint bindings (`BP_Player_Search`):

- `IA_Look`: yaw = `CameraRotationSpeedRate * X`, pitch =
  `-Y * CameraRotationSpeedRate`.
- `IA_Move`: forward = `Y`, right = `X` via `AddMovementInput`.
- `IA_Interact`: sends `Bacchus.Input.Interact`.
- `SetupCommon` adds `IMC_Search` at priority 1 and
  `GA_SearchMode_Player_SearchInteractObject`.

Example bit-exact vectors (doubles as lowercase hex):

- `W`: raw `(1, 0, 0, tag2)` -> `SwizzleAxis(YXZ)` -> `(0, 1, 0, tag2)`.
- `S`: raw `(1, 0, 0.25, tag2)` -> `SwizzleAxis(YXZ)` masks z=0 and gives
  `(0, 1, 0)` -> `Negate(all)` -> `(-0.0, -1.0, -0.0, tag3)`
  (`0000000000000080`, `000000000000f0bf`, `0000000000000080`).
- Left stick: raw `(0.5, -0.25, 0, tag2)` -> `DeadZone(0.2..1.0 Radial)` ->
  `(0.4013932247544035, -0.20069661237720174, 0)` -> `Scalar(1,1,1)` ->
  tag3, bits `35fe49356db0d93f`, `35fe49356db0c9bf`, `0000000000000000`.
- Right stick: raw `(0.25, 0.5, 0, tag2)` -> `Negate_0(Y only)` flips Y =>
  `(0.25, -0.5)` -> DeadZone radial ->
  `(0.20069661237720174, -0.4013932247544035, 0)` tag3,
  LookSettings(Gamepad, empty arrays => 1.0f, no invert) leaves x/y, bits
  `35fe49356db0c93f`, `35fe49356db0d9bf`, `0000000000000000`.
- Mouse: raw `(3, -4, 0.5, tag2)` -> `LookSettings(Mouse, empty arrays)` ->
  `(3, -4, 0, tag2)` (tag preserved, z masked).
- Null LookSettings instance: 32-byte copy, tag/z unchanged.
- IA sums: `W + D + left stick` -> `(1.4013932247544034, 0.7993033876227983)`
  bits `8d7f524d1b6cf63f`, `7380adb2e493e93f`; `mouse + right stick` ->
  `(3.2006966123772016, -4.401393224754403)` bits
  `e39f54d3069b0940`, `e39f54d3069b11c0`.

Caveat C01 (runtime TArray population): the code that populates
`BCS_GameUserSettings` sensitivity TArrays `+0xd8` (mouse) / `+0xe8` (gamepad)
after construction was NOT recovered; the ctor leaves them empty, so the CDO
path resolves to 1.0f fallback with invert false for both devices. The two
configured vectors (`look_mouse_configured_testonly`,
`imc_rightstick_configured_testonly`) use the explicitly test-only fixture
`[0.5,1.0,...,5.0]` to exercise index clamp/invert math; they are NOT a
recovered default table. Earlier notes that referenced `0x144db1f30` or a
10-float LookSettings table were wrong: `0x144db1f30` is an unrelated
keybinding class and that table was removed from the port code/tests/docs.

### U08 — Interact targeting preset, filters, and focus selection

**Status:** recovered with caveat C10. **Vectors:** 24 (`front_has_target`,
`actor_class_filter`, `interact_side_filter`, `occluded_filter`,
`sort_by_distance`).

`DT_TargetPreset_Interact` task order:
`Trace -> ActorClass -> InteractSide -> Occluded -> SortByDistance`.

Addresses and behavior:

- Trace `0x144c78390` (slot 85 `0x144c77b30`, legacy `0x144c79480`, hit
  conversion `0x144c7c910`): direction from task `+0x158` else actor forward;
  Sphere radius 5, length 100, offset `(0,0,80)`; NoCollision fallback
  channel; ignore flags `+0x170 & 4` (inferred).
- `TargetingFilterTask_ActorClass` `0x144c7d870`:
  ```text
  if cls in Ignored: return REMOVE
  if cls in Required: return KEEP
  return Required nonempty ? REMOVE : KEEP
  ```
  Required set = `{BP_InteractObjectReward, BP_InteractObject_Rabbit}`.
- `BCS_TargetingFilterTask_InteractSide` `0x144dcd460`:
  `subsystem+0x210 != object+0x2e8` => REMOVE; otherwise REMOVE iff front
  check fails.
- Front helper `0x144dc94a0`:
  ```text
  if task.disabled (+0x2e0): return true
  if |dx| <= 1e-4 and |dy| <= 1e-4: return true
  fwd = 2D forward with yaw offset +0x2e4
  if |fwd|^2 < 1e-8: return false
  return normalize(fwd) dot (dx, dy) > 0
  ```
- `BCS_TargetingFilterTask_Occluded` `0x144dcd600`: ctor word `+0x28 = 0x0103`;
  SourceOffset `(0, 0, 80)`; if candidate+0xad bit 2 set skip; run trace; miss
  => KEEP; non-Shape hit or ignore-shape off => FILTERED; Shape hit with
  ignore-shape on retries with the actor added to the ignore list up to 32
  traces; exhaustion => KEEP.
- `TargetingFilterTask_SortByDistance` `0x144c77be0` (GetScore
  `0x144c7a990`): `score = squared distance`; `mx = max(score)` (0 -> 0 via
  `0x14297a570`); `norm = score / mx`; `weighted = existing +0x100 +
  float(double(norm * factor))`; sort ascending; result[0] focused.

K2 consumer (`GA_SearchMode_Player_SearchInteractObject`):
`PerformTargetingRequest -> GetTargetingResultsActors -> Array_Get(0) ->
cast BCS_InteractObject -> StartFocus`. `OnTargetReady`: nonempty picks `[0]`
and starts focus; empty calls `EndFocus`, clears focus, and retriggers
targeting; cast failure keeps the previous target. The ability binds
`Bacchus.Event.InteractReward.Granted -> ReduceSearchCount` and
`Bacchus.Input.Interact -> Interacted`.

Cooked data: 14 `DA_InteractPoint_*` assets; 30 interact actors
(21 `BP_InteractObjectReward_C`, 8 `BP_InteractObject_Rabbit_C`, 1
`BP_ApproachMessage_C`).

Caveat C10: ignore flag bits `+0x170 & 4` are inferred; full
collision-channel fallback matrix is not emulated.

### U09 — Search availability counter

**Status:** recovered. **Vectors:** 21 (`on_update_alcohol`,
`reduce_search_count`, `is_can_search`, `force_end_search`,
`save_search_count_clamp`).

Addresses:

- `0x144e1b430` — `OnUpdateAlcohol` wrapper (`E9 jmp`) to body `0x144e20da0`.
- `0x144e1b8d0` — `ReduceSearchCount`.
- `0x144e1a020` — `ForceEndSearch` / `ClearSearchCount`.
- `0x144d23670` — `IsCanSearch`.
- `0x144e200e0` — `SkipNextSearchCostReduction`.
- `0x144e06500` — post-mutation tail helper.

```text
OnUpdateAlcohol:
  if byte[sm+0x1f2] or byte[sm+0x213]: return
  new = clamp( (s32[drinkerStatus+0x124] idiv s32[rule+0x208]) + 1,
               1, s32[rule+0x204] )
  write sm+0x74 (max) = new; sm+0x78 (current) = new
  if changed: broadcast +0x90 {old,new}, +0x80 {old,new}

ReduceSearchCount:
  if byte[sm+0x159] != 0: byte[sm+0x159] = 0; return
  old = s32[sm+0x78]; new = old - 1       # no lower clamp, 0 -> -1
  broadcast +0x80 {old,new}
  if progress: tail 0x144e06500(progress)

ForceEndSearch:
  if s32[sm+0x78] <= 0: return
  old = s32[sm+0x78]; sm+0x78 = 0
  broadcast +0x80 then +0xa0 {old, 0}     # no +0x90
  if progress: tail 0x144e06500(progress)

IsCanSearch(out): *out = s32[sm+0x78] > 0
```

Signed `idiv` semantics (truncate toward zero) matter for negative alcohol.
Cooked `DA_MainGameRule`: `SearchAvailableCountDenominator = 5`,
`MaxSearchAvailableCount = 4`, `InitialAlcoholMax = 14`. Offsets (agent-27
descriptors): `SearchModeSubsystem` `MaxSearchCount +0x74`,
`CurrentCanSearchCount +0x78`, `OnSearchCountChanged +0x80`,
`OnMaxSearchCountChanged +0x90`, `OnSearchExhausted +0xa0`;
`DrinkerStatusComponent` `AlcoholCurrent +0x124`; rule asset `+0x204/+0x208`.
Save-side clamp of `sm+0x27c + sm+0x278` is `[0, 5]`.

### U10 — Challenge skip/advance rounds, coin costs, and gates

**Status:** recovered. **Vectors:** 26 (`can_advance_challenge`,
`advance_challenge_rounds`; 14 advance vectors cover success, cost mismatch,
every inline gate reject with zero mutation, the missing-skip `-1` equality
pass-through, the 32-bit `win+1` wrap at `INT_MAX`, and the `win=93` boundary).

Addresses:

- `0x144de6870` — `BCS_GameLevelDataAsset` ctor; hard-codes skip pairs
  `(5, 400)` and `(10, 800)` at `+0x40` (record `+0x48` count). Cooked
  `game_levels.json` has zero `ChallengeSkipOptions` entries.
- `0x144e0a690` — `GetSkipCost(rec, N)` scans 8-byte pairs `[rec+0x40]` count
  `[rec+0x48]`, returns paired cost or `-1`.
- `0x144e08170` — `CanAdvanceChallenge(progress, N)`.
- `0x144e13590` - `AdvanceChallengeRounds(progress, N, costArg)`: inlines the
  gate sequence and jumps to `0x144e136a7` (`xor al, al; ret`) on any failure;
  success returns `al = 1` at `0x144e136a3`.
- `0x144e12a30` - `SetLevelWinCount`: clamps negative to 0, early-returns when
  unchanged, writes `progress+0x274`, recomputes
  `record+0x1a0 = (CurrentRound % 10 == 0)`, and marks/broadcasts `+0x41a`/
  `+0xb0` only when `byte[progress+0x41a] == 0`.
- `0x144e0d290` - dirty-mark/broadcast helper called after the mutation: sets
  `byte[progress+0x41a] = 1` and broadcasts `+0xb0` `{1}` only if it was 0.
- `0x144d72540` wrapper / `0x144d72570` body — `AdvanceChallengeRounds`
  script command; default `Count = 5` at `cmd+0x98`; calls `GetSkipCost` then
  `AdvanceChallengeRounds`; always returns false (command event result).
- `0x144d90be0` — `ChallengeCanAdvance5` condition (passes N=5).
- `0x144d90b70` — `ChallengeCanAdvance10` condition (passes N=10).
- `0x144d90c50` — `ChallengeMode` condition.

```text
CanAdvanceChallenge(progress, N):
  if DemoBuild(): return false
  if data == null: return false
  if cfg+0x120 <= 1 or currentLevel != cfg+0x120: return false
  rec = final-level record; if rec == null: return false
  cost = GetSkipCost(rec, N); if cost < 0: return false
  if !byte[rec+0x90] (enabled): return false
  win = s32[progress+0x274]
  if win + 1 < 1: return false
  if N <= 0: return false
  if coins[progress+0x238] < cost: return false
  threshold = s32[rec+0xa8]
  if threshold <= 0: return false
  return (win + 1 + N) <= threshold

AdvanceChallengeRounds(progress, N, costArg):
  if DemoBuild(): return false              # 0x144480680 = xor al,al; ret (dead)
  if data == null: return false
  if cfg+0x120 <= 1 or currentLevel != cfg+0x120: return false
  rec = record for currentLevel; if rec == null: return false
  if !byte[rec+0x90] (enabled): return false
  if GetSkipCost(rec, N) != costArg: return false   # -1 when N missing
  win = s32[progress+0x274]
  if s32(win + 1) < 1: return false         # 32-bit inc; INT_MAX wraps
  if N <= 0: return false
  if costArg < 0: return false
  if coins[progress+0x238] < costArg: return false
  if s32[rec+0xa8] <= 0: return false
  if int64(win + 1) + int64(N) > int64(rec+0xa8): return false
  coins -= costArg                          # broadcast +0x40 {old,new} if changed
  SetLevelWinCount(progress, win + N)       # clamp 0; rec+0x1a0 = (CurrentRound % 10 == 0)
  clear progress+0x1dc dword, progress+0x1e0 byte
  if byte[progress+0x41a] == 0: progress+0x41a = 1; broadcast progress+0xb0 {1}
  return true
```

Gates are checked in the order above; any failure returns false without
touching the player. `ChallengeCanAdvance5/10` remain separate script
conditions, but `AdvanceChallengeRounds` does not rely on them: it re-evaluates
the same conditions inline. `ChallengeMode` requires `[subA+0x2d0] != 0`,
`cfg+0x120 > 1`, and `currentLevel == cfg+0x120`.

Script occurrences: `CS_Search_FamTalk_Normal` exports 0 and 2 are propertyless
(`Count = 5`), exports 1 and 3 are explicit `Count = 10` -> 400 / 800 coins.
Cooked `DA_GameLevel_05` has `RequiredLevelWinCount = 99`.

### U11 — `SelfDestructTrick`, `EscapeSpecialSouls`, `CheckSkillItem`, recall/escape

**Status:** recovered with caveat C05. **Vectors:** 5
(`soul_endures_recall`, `has_escape_special_soul`).

Addresses:

- `0x144d92950` — `SoulEnduresRecall`: builds FName
  `KEY_GODDESS_FRAGMENT` (`0x147939960`), calls `HasKeyItem 0x144e2e7e0`
  (current keys `soul+0xc8/+0xd0`; ever variant `0x144e2e7a0` uses
  `+0xd8/+0xe0`).
- `0x144d91a70` — `HasEscapeSpecialSoul`: count at `+0x240` == 0 returns
  false; loop 1 scans every entry (list `+0x238`/+0x240, stride `0x28`) and
  requires resolution (`0x1414ae5b0`, retry `0x1414d5a90`), class descriptor
  `0x144d063e0` and nonzero `qword[obj+0x34]`; loop 2 requires every entry's
  `obj+0x34` key to satisfy `IsSoulAcquired 0x144e2ea20` (map at `+0x78`;
  missing/negative/zero -> false, true iff count > 0). All entries AND; true
  only when every key is acquired.
- Strings `SelfDestructTrick` and `EscapeSpecialSouls` exist once each in the
  exe ASCII token scan.

Cooked `DA_MainGameRule`:

| Field | Value |
| --- | --- |
| `SelfDestructUseCount` | 3 |
| `SelfDestructTrick` | `DA_SkillItemV2_0003` |
| `EscapeSpecialSouls` | `[DA_Soul_Unique_Ice01, Ice02, Ice03]` |
| `CheckSkillItem` | `DA_SkillItemV2_0001` |

Caveat C05: exact effect combination/consumption math for these fields in
battle/drink logic is not decoded; agent-44/54 slices were pending. The
predicate bodies and data bindings above are recovered.

### U12 — Search Blueprint K2 flow

**Status:** recovered with caveat C14. **Vectors:** 5
(`bp_reward_interaction`).

Source: agent-2 K2 extraction (11 cooked packages, 74 functions, 1,228 K2
expressions; verify tool 169/0), committed on branch `agent-2/help-p06` as
`analysis/gameplay/p06_agent2_search_bp_summary.json`, listing
`docs/gameplay/p06_agent2_search_bp_k2_listing.md`, and
`tools/gameplay/verify_search_bp_k2.py`.

`BP_InteractObjectReward.ExecuteUbergraph` (239 statements):

```text
Interacted @1003:
  require CanInteract() && CanAcceptInteractInput()
  CanInteract() = IsCanSearch() && !bIsEventScene
  if bIsSkipRewardChoiceUI:
      On Confierm Reward
  else:
      GetAssignedSoul -> GetSoulIconFlipbook -> UpdateSoulTransform(150, 15)
      -> ShowSoulWithFade -> RunScript("CS_Search_InteractSoul")
      show choice widget: texts SYS_05BTN_DRK_SOUL_010 / SYS_05BTN_DRK_SOUL_000
      UseMoneyRight = (RequiredCoin > 0); left = OnReject, right = OnAccept

On Confierm Reward @2857:
  for each RewardEffects[i]:
      RewardEffects[i].OnEndedDelegate += OnEndedDelegate_Event
      RewardEffects[i].Activate()
  # zero effects => nothing bound, no grant/reject

OnEndedDelegate_Event @3440:
  if InteractPointData.bIsSpendSearchCost:
      SetCanInteract(false)
      BroadcastRewardAcquired        # Bacchus.Event.InteractReward.Granted
      ClearHintOutline
  else:
      SetCanInteract(true)
      BroadcastRewardRejected

OnAccept: remove choice widget; On Confierm Reward
OnReject: remove widgets; SetCanInteract(true); BroadcastRewardRejected;
          HideSoulWithFade; ApplyHintOutline; activate aura; coin panel End
ShowDialogueForSearch: create WB_CommonDialogue_ForSearch_C
```

`BP_Player_Search`: `ReceiveBeginPlay` binds phases; Start Search Phase picks
`GA_SearchMode_Player_StartFromWin` if `bIsWon` else `StartFromLose`; loads
`WB_SearchMode_C`; `SetupCommon` adds `IMC_Search` priority 1 and
`GA_SearchMode_Player_SearchInteractObject`. `StartFromLose` calls
`SetCurrentAlcohol(FTrunc(AlcoholCurrent * 0.1), false)` (literal 0.1).
`StartFromWin` transforms to save spawn, activates by win, sets alcohol 0,
calls `AdvanceClearedRoundIndex`, `AsyncSaveData`, and runs
`CS_Search_StartFromWin`. `BP_SendEventVolume` fires the one-shot event
`Bacchus.Event.Script.Event010.00`. `BP_LookPlayerCamera` uses
`GetFamTableGameLevel()->SearchFamTexture` with default
`T_FAM_STAND1_I_TYPEA`.

`GA_SearchMode_Player_SearchInteractObject` binds
`Bacchus.Event.InteractReward.Granted -> ReduceSearchCount` and
`Bacchus.Input.Interact -> Interacted`; `OnReject` restarts the interact label.
`OnTargetReady`: nonempty targets `[0]` focus/start; empty does `EndFocus`,
clears, and retargets; cast failure keeps the previous target.

Caveat C14: raw K2 dump is temp-only/large and not committed; the summary and
listing live on the helper branch, which was not merged to `main` at owner
delivery time.

### U13 — `Data_PlayerSearch` values and search movement speed

**Status:** recovered. **Vectors:** 23 (`quantize_search_speed`,
`search_speed`, including raw and quantized combinations).

- `Data_PlayerSearch` (`BCS_SearchModeCharacterDataAsset`, 502 bytes):
  `InstancedPropertyBag` with `MoveSpeed = 280.0f` (`0x438c0000`),
  `CameraRotationSpeedRate = 1.5f` (`0x3fc00000`); reflection slots
  `+0x680/+0x688`.
- Native ctor `0x144dc2450` defaults MaxWalkSpeed 150 / camera rate 1.0;
  `0x144dc2150` BeginPlay writes `CharacterMovement(+0x330)->MaxWalkSpeed
  (+0x288)`, snapshots `actor+0x698`, writes `+0x688`.
- Recalc `0x144dc20c0`, OnSettingsChanged `0x144dc2400`, EndPlay
  `0x144dc23a0`.
- Quantizer `0x144db7d20`; user setting `SearchMoveSpeedPercent` at `+0x1e4`
  default 100; dev settings min 50 / max 130 / interval 10 / default 100.

```text
final Speed = 1.0f * base(+0x680) * (float32(Quantize(percent)) * 0.01f)

Quantize(q, min=50, max=130, I=10):
  I = max(1, I)
  steps = max(1, (max - min) idiv I); upper = min + steps*I
  c = clamp(q, min, upper)
  x = 2.0 * (c - min) / I + 0.5
  n = round(x)                 # round-half-even
  step = min(n >> 1, steps)
  return min + step * I
```

With defaults: `-100 -> 50`, `50 -> 50`, `54 -> 50`, `55 -> 60`, `60 -> 60`,
`105 -> 110`, `125 -> 130`, `130 -> 130`, `999 -> 130`.
`BP CharacterMovement` CDO base `MaxWalkSpeed = 105`;
`BP_Player_Search` camera RelativeLocation Z = 65.
Examples: base 280 at 50/60/90/100/130% -> 140.0, 167.999985
(`0x4327ffff`), 196.0, 224.0, 252.0, 280.0, etc. (exact bits in vectors).

### U14 — `ConfirmFinishSearch`, stool branch, and missing-event behavior

**Status:** recovered; missing asset resolved/absent as documented. **Vectors:**
7 (`confirm_finish_search`).

`CS_Serach_ConfirmFinishSearch` (root export 50):

```text
IF export 43: condition FamInRoom
  THEN ShowBlackBelt text SYS_BAR_FAMROOM_STOOL   # no switch runs

Switch export 49 (cases are 1-based package_index -> 0-based exports):
  export 20 case 0: DemoBuild && HasKey(KEY_GOLD)            -> CS_EVENT_060_00
  export 21 case 1: HasKey(KEY_SILVER) && GameLevel default   -> CS_EVENT_040_00
  export 22 case 2: HasKey(KEY_GOLD) && GameLevel Value=2     -> CS_EVENT_070_00
  export 23 case 3: GameLevel=3 && KEY_SILVER && KEY_GOLD     -> CS_EVENT_120_00
  export 24 default:                                          -> CS_Search_FamTalk_Normal
```

Case 0 is unreachable because `DemoBuild 0x144480680` bytes are `32 c0 c3 cc`
(false); `CS_EVENT_060_00` is absent from all shipped data (Section 3.1).
`T_SRS_G_NoGradient` is present and valid (Section 3.2); do not add a
fallback. `CS_Search_FamTalk_Normal` is the live default for all normal
confirm-finish states.

### U15 — Level advance gate, script approval, and key stripping

**Status:** recovered. **Vectors:** 10 (`round_start_add`,
`advance_condition_met`, `try_advance_game_level`).

Addresses:

- `0x144d72660` — `ApproveLevelAdvance` command wrapper; calls `0x144e29b80`,
  bytes `c6 81 1a 03 00 00 01 c3` (`mov byte [rcx+0x31a], 1; ret`), and always
  returns false (command event result).
- `0x144e2e820` — advance-condition gate.
- `0x144e35b20` — `TryAdvanceGameLevelOnRoundStart`.
- `0x144e0a7a0` — `ClearedRound` (`progress+0x270`);
  `0x144e0a880` — `CurrentRound` (`progress+0x26c`).
- `0x144e2b060` — `GatherReturnKeys` (U20).

```text
add = (ClearedRound < CurrentRound) ? 1 : 0

AreAdvanceConditionsMet(progress, rec, soul, add):
  if !byte[rec+0x90] (enabled): return false
  if byte[rec+0x91] (bRequireScriptApproval):
      if byte[soul+0x31a] == 0: return false      # skips win-count check
  else:
      if win_count + add < s32[rec+0xa8]: return false
  for entry in rec RequiredKeyItems (+0x98/+0xa0, stride 0x28):
      if entry == null or qword[entry+8] == 0: continue
      if DemoBuild(): return false
      obj = resolve_softref(entry, class 0x144d053b0)
      if obj+0x2c not in ownedKeys(soul+0xc8): return false
  return true

TryAdvanceGameLevelOnRoundStart:
  if byte[progress+0x319] != 0: fail
  if currentLevel >= maxLevel (rec+0x19c): fail
  if !AreAdvanceConditionsMet(..., add): fail
  SetGameLevel(currentLevel + 1); verify level
  remove owned keys listed in new level KeyItemsLostOnLevelStart (+0x70/+0x78)
      via RemoveKeyItem (broadcast soul+0x58)
  clear byte[soul+0x31a] = 0 on both success and failure
```

Cooked level data:

| Level | Advance condition | Lost on level start | Return on win |
| --- | --- | --- | --- |
| L1 | enabled, requires Silver | — | — |
| L2 | enabled, requires Gold | — | — |
| L3 | enabled, `bRequireScriptApproval=true`, win count 3, requires GoddessFragment | Silver, Gold | at 3 wins: Silver, Gold |
| L4 | enabled, win count 3 | — | — |
| L5 | enabled, win count 99 (terminal) | — | — |

### U16 — Base FText placeholders

**Status:** recovered. **Vectors:** 10 (`cond_default_compare`).

The 10 vectors exercise the propertyless condition default compare (`Op=0`,
`Value=1`) for `GameLevel`/`RemainLife`/other default-condition kinds. The
Base FText finding itself is validated by the oracle evidence facts and pin.

Across 126 scripts / 6,547 exports there is exactly one Base-history FText:
`CS_Search_BarDrink` export 31 (`BCS_ChobiCommand_SetGlassLabel`), property
`Text`, key `c4ca4238a0b923820dcc509a6f75849b` (MD5 of `"1"`), source string
`"1"`. The literal value is `"1"`, intentionally serialized; preserve it
verbatim and do not emit `@text:Base:<hash>` placeholders.

### U17 — `ResultIndex` condition and propertyless defaults

**Status:** recovered (C03 resolved). **Vectors:** 35 (`compare_op`,
`cond_game_level`, `cond_result_index`).

Addresses:

- `0x14448d300` — compare helper: ops `0..5` = `==, !=, <, <=, >, >=`;
  invalid op returns false.
- `0x14448f6f0` — `CBS_Condition_ResultIndex` constructor: `c6 43 38 00`
  writes `Op` (`byte[obj+0x38]`) = 0 (Equal) and `c7 43 3c 01 00 00 00` writes
  `Value` (`dword[obj+0x3c]`) = 1. (`0x144479600` is only the UClass
  registration thunk, not the constructor.)
- `0x14448f730` — `CBS_Condition_ResultIndex` execute: compares the current
  1-based result/choice index against `Value` using the compare helper.
- `0x144d91930` (`GameLevel`), `0x144d92740` (`RemainLife`),
  `0x144d90a20` (`ChallengeBGMLevel`) — constructors set `Op = 0` (Equal),
  `Value = 1`.
- `0x14448e340` If, `0x14448e150` Case, `0x14448f070` Switch,
  `0x14448e620` slot 85, `0x14448f030` slot 87, `0x14448f650` Bool.
- `0x14448f6a0` Random: `(rand() & 0x7fff) * 3.05185e-5f` (constant
  `0x146952cb4`).

```text
compare(op, a, b):
  0: a == b   1: a != b   2: a < b
  3: a <= b   4: a > b    5: a >= b   else false

GameLevel / RemainLife / ChallengeBGMLevel:
  if Op property absent: Op = 0
  if Value property absent: Value = 1
  return compare(Op, currentValue, Value)

ResultIndex:
  return compare(Op, currentResultIndex, Value)   # current is 1-based
```

`ResultIndex` is `CBS_Condition_ResultIndex` with `Value` IntProperty:
70 total occurrences, 19 propertyless. Explicit `Value = 2/3` are proven from
serialized assets; omitted `Value = 1` and `Op = 0` are confirmed by the real
constructor `0x14448f6f0` (`c6433800` / `c7433c01000000`), covered by the
`U17_result_index_default_current1` and `U17_result_index_default_current2`
vectors. `0x144479600` is the UClass registration thunk. C03 is resolved.

Propertyless occurrence counts (total / propertyless):

| Condition/command | Total | Propertyless |
| --- | --- | --- |
| `GameLevel` | 31 | 2 |
| `RemainLife` | 6 | 2 |
| `ChallengeMode` | 23 | 13 |
| `FamInRoom` | 7 | 6 |
| `BarDrinkUsed` | 15 | 15 |
| `DemoBuild` | 13 | 5 |
| `ChallengeCanAdvance5` | 2 | 2 |
| `ChallengeCanAdvance10` | 2 | 2 |
| `AdvanceChallengeRounds` | 4 | 2 |
| `SetFamInRoom` | 5 | 3 |
| `SetPlayerInFamRoom` | 3 | 2 |
| `ApproveLevelAdvance` | 1 | 1 |
| `ResultIndex` | 70 | 19 |
| `ChallengeBGMLevel` | 3 | 0 |

### U18 — Reward effect flow, vtable slots, and grant/reject decision

**Status:** recovered with caveat C06. **Vectors:** 16 (`native_reward_slot`,
`reward_effect_decision`).

- Grant/reject decision (`BP_InteractObjectReward` + native reward effects):
  ```text
  0 RewardEffects                         -> bind 0; no Granted; no Rejected
  >=1 effects, not all ended              -> pending
  all ended && bIsSpendSearchCost         -> Granted + cleanup (SetCanInteract(false))
  all ended && !bIsSpendSearchCost        -> Rejected; CanInteract stays true
  ```
- `Bacchus.Event.InteractReward.Granted` is consumed by
  `GA_SearchMode_Player_SearchInteractObject -> ReduceSearchCount` (U09).
- Native reward effect vtable slot mapping recovered:

| Effect class | Slot | Address |
| --- | --- | --- |
| `AcquireSoul` | 84 | `0x144dcd070` (tail-jmp `CanAcquireSoul 0x144e2a6d0`) |
| `AcquireSoul` | 85 | `0x144dcbe00` |
| `AddCoin` | 85 | `0x144dcc790` (clamped add) |
| `AddCoin` | 87 | `0x144d18f60` |
| `EventScript` | 85 | `0x144dcc8b0` (binds OnEnd) |
| `InteractObjectReward` | 112 | `0x144dc8e60` |
| `InteractObjectReward` | 159 | `0x144dc9e30` |
| `Rabbit` | 111 | `0x144dcaf30` (binds `HandleSmokeFinished`) |
| `Rabbit` | 112 | `0x144dcaf80` |
| `Rabbit` | 159 | `0x144dcbab0` |

Native lookup tables decoded 9/9 (BCS_InteractObject 6, Reward 8, Rabbit 4,
SoulSubsystem 43, SearchModeSubsystem 26). Reward descriptor builder
`0x144e2ee00` writes `RequiredCoin` at out`+0xa8` = floor(max(0, soul+0xf0) *
rate) and `SoulID` at out`+0xac`; `0x144e15480` writes actor reward fields.
Rabbit uses `CS_Search_Rabbit` (`AddCoin(50)` unconditional, U05) and
`BP_InteractObject_Rabbit` coin panel toggles; no separate grant path.
The g03 "no-DataAsset reward actor -> BlueprintOnly/unhandled" fallback was
not found; all reward actors use the shared `BP_InteractObjectReward` flow.

Caveat C06: native effect bodies are only partly mapped (10 slot->address
entries; `unmapped` reported otherwise); deeper effect execution vectors in
helper slices pending (agent-35/50/54).

### U19 — `GrantOnFamDefeatedBy` key-item hook

**Status:** recovered with caveat C08. **Vectors:** 6 (`grant_key_item`,
`notify_fam_defeated_by_skill_item`).

Addresses:

- `0x144d24ba0` — `NotifyFamDefeatedBySkillItem` wrapper -> `0x144e2f190`.
- `0x144e2f190` — scans TSet `this+0x370`:
  ```text
  if item == null or dword[item+0x34] == 0: return false
  if stale flags +0x3c0/+0x3c1: refresh 0x144e29da0
  matches = []
  for obj in TSet this+0x370:
      if obj == null or qword[obj+0x80] == 0: continue
      resolved = resolve_softptr(obj+0x78, 0x144df29e0)
      if dword[resolved+0x34] == dword[item+0x34]:
          matches.append(key)
  result = false
  for key in matches:                    # no short-circuit
      result |= GrantKeyItem(key)
  return result
  ```
- `0x144e2e240` — `GrantKeyItem`: challenge gate `0x144e0c540` false;
  `FindKeyItemDef`; special-key notifications for `KEY_SILVER`
  (`0x14793d2a0`), `KEY_GOLD` (`0x14793cd58`), `KEY_GODDESS_FRAGMENT`
  (`0x147939960`) via `0x14130a6e0` + `0x144dd9de0`; dedupe-append current
  `+0xc8` (`+0xd0` count) and ever `+0xd8` (`+0xe0`); callbacks at `def+0x68`
  stride `0x28` via `0x144e0c900` / `0x144e136c0` / `0x1412bc710`; broadcast
  `soul+0x58` when newly in current or ever (not both before); returns true
  even for duplicate.

Cooked data chain: `key_items.json` has 3 assets (`KEY_GODDESS_FRAGMENT`,
`KEY_GOLD`, `KEY_SILVER`); only `KEY_GODDESS_FRAGMENT` has
`GrantOnFamDefeatedBy = DA_SkillItemV2_0009` and
`UnlockDrinksOnFirstGrant = [DA_Drink_0120]`. `skill_items.json`:
`DA_SkillItemV2_0009` has `SkillItemID = 9`, `bIsSpecial = true`,
`ItemName = SYS_00TRK_09_00`.

Caveat C08: reflection-name binding `+0x34 -> SkillItemID` and
`+0x2c -> KeyItemID` is a high-confidence inference from the cooked chain;
the oracle validates `SkillItemID 9` and `bIsSpecial`.

### U20 — Win-count key-item return, group selection, removal, level-start loss

**Status:** recovered. **Vectors:** 9 (`return_key_item_on_current_win`,
`key_items_return_on_win`, `return_key_group_index`).

Addresses:

- `0x144e35a30` — `ReturnKeyItemOnCurrentWin`.
- `0x144e2b060` — `GatherReturnKeys`: target = `win_count +
  (ClearedRound < CurrentRound ? 1 : 0)`; iterates level groups at
  `level+0x80`; dedupes via `0x14113f360`; soft-ref key
  `ExtractKeyId 0x144e34710` resolves weak ref + class `0x144d053b0`, returns
  `[R+0x2c]`.
- `0x144d73440` wrapper -> `0x144e342a0` — `RemoveKeyItem`: in-place
  compaction + memmove (`0x1467d653b`); broadcasts `soul+0x58` only if
  removed > 0; no null-key guard (null filters NULL entries).

```text
ReturnKeyItemOnCurrentWin(key):
  list = GatherReturnKeys()
  if key not in list: return 0
  if key in currentOwned(soul+0xc8): return 1
  if GrantKeyItem(key):
      append key to queued soul+0xe8
      return 1
  return 0

KeyItemsReturnOnWin: true iff any list ID is in current +0xc8 OR queued +0xe8
groupIndex = (ClearedRound < CurrentRound ? 1 : 0) + win_count
```

Cooked `DA_GameLevel_03`: `KeyItemsLostOnLevelStart = [Silver, Gold]`;
`KeyItemsReturnedOnWin = [{LevelWinCount: 3, KeyItems: [Silver, Gold]}]`.
`TryAdvanceGameLevelOnRoundStart` strips Silver+Gold on entry to L3; return
occurs when the win count reaches 3. Persistence `WriteToSaveData` filters
saved current keys (`save+0x240`) against transient `soul+0xe8`
(agent-58/60); `KeyItemsSpitThisWin` (`+0xf8`) is also transient.

### U21 — `BarDrinkTalk` switch, dialogue lines, and localization breadth

**Status:** recovered with caveat C07. **Vectors:** 13 (`bar_talk_select`).

`CS_Search_BarDrinkTalk` root export 1248, switch export 890; cases
(1-based `package_index - 1`): `[858, 859, 862, 863, 864, 865, 866, 867, 868,
869, 860, 861]`.

| Case | Export | Conditions | Candidates | Dialogue refs |
| --- | --- | --- | --- | --- |
| 0 | 858 | ChallengeMode; FamTableLevel Op>=4 Value=4; TipAcquired LustSoul | 13 | 26 |
| 1 | 859 | ChallengeMode; FamTableLevel Op>=4 Value=4; TipAcquired LustSoul (negated) | 12 | 24 |
| 2 | 862 | ChallengeMode | 27 | 54 |
| 3 | 863 | GameLevel default (Value=1) | 26 | 52 |
| 4 | 864 | GameLevel Value=2 | 19 | 38 |
| 5 | 865 | GameLevel=3; TipAcquired Memo010; EverAcquiredKey KEY_SILVER | 15 | 30 |
| 6 | 866 | GameLevel=3; TipAcquired Memo010 (negated); EverAcquiredKey KEY_SILVER | 14 | 28 |
| 7 | 867 | GameLevel=3; TipAcquired Memo010; EverAcquiredKey KEY_SILVER (negated) | 14 | 28 |
| 8 | 868 | GameLevel=3; Memo010 (negated); KEY_SILVER (negated) | 13 | 26 |
| 9 | 869 | GameLevel=4; TipAcquired LustSoul | 13 | 26 |
| 10 | 860 | GameLevel=4; TipAcquired LustSoul (negated) | 12 | 24 |
| 11 | 861 | default (PlaySearchFamAnim, Wait, FadeIn) | 0 | 0 |

Totals: 178 `CBS_Command_Weight` objects, 356 dialogue refs, 200 unique
dialogue `StringTableEntry` keys. All 200 keys exactly equal the 200 entries
in `DA_LocalizeTextData_BarTalk.json` across 15 languages (`ja`, `en`,
`zh-hans`, `zh-hant`, `ko`, `fr`, `de`, `pl`, `ru`, `pt-br`, `es`, `es-419`,
`it`, `tr`, `th`), with 0 empty cells. The script `Random` handler is
`0x14448f6a0` (`(rand() & 0x7fff) * 3.05185e-5f`).

Caveat C07: the hidden Weight RNG distribution over the 178 candidates was not
executed; the oracle selects an explicit candidate index and verifies case
selection order/counts/localization exactness.

## 5. Corrections to the prior baseline

| ID | Prior claim | Recovered correction |
| --- | --- | --- |
| K01 | g03 U01 `suspended_search \|\| search_active` | Save gates `save != null && s32[save+0x28] >= 7 && byte[save+0x280] != 0`; ResumeFromSave restores mapped state and sets `sm+0x1f0 = 0x0101`. |
| K02 | `search_runtime.md`: native draw RNG not decompiled; SplitMix64 | CRT `rand()` once seeds LCG `new = old*0x0bb38435 + 0x3619636b mod 2^32`; float index `trunc(((new>>9)\|0x3f800000)-1.0f * n)`; process `srand(QPC1 low32)` unless FixedSeed. |
| K03 | Omitted `AppearOn` assumed Win; fixed spots exact names only | Confirmed: 51 omit, enter pass-2; only ICE01–03 set Lose; Gold01/Silver01 -> WallMirror; Ice01–03 -> ToiletMirror; 5 guaranteed. |
| K04 | `required_soul_satisfied` = owned soul + unlocked drink count | Full eligibility gates + RequiredSoulIDs all `>=1` + keyed flag + final-level gate; coin cost uses effective special-drink rate float and INT_MAX clamp. |
| K05 | Once-per-rabbit guard assumed | `CS_Search_Rabbit` pays +50 unconditionally; no guard in script/BP; memo popup `!ChallengeMode && RabbitHasMemo`. |
| K06 | Hardcoded enter/exit mapping | Both commands read serialized `bInRoom` at `cmd+0x98` (ctor default false). |
| K07 | U09 only constants | OnUpdateAlcohol formula; ReduceSearchCount no lower clamp; ForceEndSearch broadcasts +0x80/+0xa0. |
| K08 | U10 inferred 5/10 rounds, 400/800 coins | Costs hard-coded in level-asset ctor `+0x40`; full CanAdvanceChallenge gates; AdvanceChallengeRounds `0x144e13590` inlines the same gates before mutating (no mutation on reject); command default Count=5, returns false. |
| K09 | U13 only defaults | MoveSpeed 280.0f, camera rate 1.5f; base * quantized(percent 50..130 step 10) * 0.01f. |
| K10 | Both `CS_EVENT_060_00` and `T_SRS_G_NoGradient` missing | 060_00 absent + unreachable (DemoBuild false); NoGradient present 512x1 PNG, iostore + materials bound. |
| K11 | Base FText placeholders unresolved | Sole Base FText is literal `"1"` (key `c4ca4238...`) in `CS_Search_BarDrink` export 31. |
| K12 | Default first-result semantics for propertyless switches | Op=0/Value=1 defaults proven for GameLevel/RemainLife/ChallengeBGMLevel and confirmed for ResultIndex by ctor `0x14448f6f0`; compares 1-based index to Value. |
| K13 | No-DataAsset rewards -> BlueprintOnly/unhandled | Shared `BP_InteractObjectReward` flow gated by RewardEffects + bIsSpendSearchCost; native reward slots mapped; rabbit uses `CS_Search_Rabbit`. |
| K14 | U19 data only, no consumer | `NotifyFamDefeatedBySkillItem 0x144e2f190` scans TSet +0x370, matches resolved `+0x34`, calls GrantKeyItem per match OR-accumulated. |
| K15 | U20 key loss/return timing only | Group index formula, +0xe8 queue, in-place removal, L3 strip Silver+Gold on entry, return at 3 wins. |
| K16 | U21 lines unexported | 178 weights / 356 refs / 200 unique keys; 200/200 localized across 15 languages, 0 empty; exact 12-case switch. |
| K17 | DemoBuild bytes `33 C0 C3` | Raw bytes `32 C0 C3 CC` (xor al,al; ret; int3). |
| K18 | Skip costs read from cooked game_levels.json | Cooked JSON has 0 entries; ctor `0x144de6870` injects `(5,400),(10,800)`. |

## 6. Blockers, caveats, and next probes

| ID | Item | Status | Next probe / owner |
| --- | --- | --- | --- |
| B01 | `CS_EVENT_060_00` | Absent; dead branch (DemoBuild false). Do not fabricate. | Optional patch-container search only. |
| B02 | `T_SRS_G_NoGradient` | Resolved present (512x1 PNG, package `ac42cb88106d1c54`). | Renderer sampling (console-PENDING). |
| C01 | U07 IMC modifiers | **Resolved with caveat by agent-52** | IMC_Search chains + all modifier ModifyRawValue bodies/CDO defaults recovered (probe 174/174, host emulation 25,052/0, 30 vectors); runtime population of LookSettings sensitivity TArrays `+0xd8`/`+0xe8` remains unknown (CDO empty => 1.0f fallback, invert false). |
| C02 | U04 eligibility `obj+0x124` challenge branch | Resolved by agent-46 (C02/B01) | `native_soul_eligibility` + `native_count_unique_special_drinks`; agent-29 strict 73/73. |
| C03 | U17 `ResultIndex` ctor `0x14448f6f0` (not `0x144479600`, UClass thunk) | Default Op=0/Value=1 inferred | **Resolved by agent-52:** real ctor writes `byte[+0x38]=0` (Op) and `dword[+0x3c]=1` (Value); full 55-byte function pinned in raw-PE probe; covered by U17 default vectors. |
| C04 | U05/U18 rabbit repeatability | No once-per-rabbit guard found | Agent-35/48: trace interact consumption/reward cleanup on repeat interaction. |
| C05 | U11 effect combination math | Data/predicate recovered; numeric effect math pending | Agent-44/54: battle/drink effect consumption vectors. |
| C06 | U18 native effect bodies | 10 slots mapped; rest unmapped | Agent-35/50/54 effect execution vectors. |
| C07 | U21 Weight hidden RNG | Explicit candidate index only | Emulate `CBS_Command_Weight` selection over 178 candidates. |
| C08 | U19 reflection-name binding `+0x34/+0x2c` | High-confidence inference | Verify reflected property definitions in cooked class schemas. |
| C09 | U02 FixedSeed branch | Fixed branch source statically resolved (agent-28: `r15d` must-zero -> `srand(0)`, global `[0x14880857c]=0`); process-wide CRT `rand()` call order residual | Loose `Config\` has no FixedSeed/DemoBuild flag; packaged/cooked config + launch args unverified; callers pass observed `crt_rand_value`. |
| C10 | U08 trace ignore bits `+0x170 & 4` | Inferred | Emulate trace task with flag bits and collision channel matrix. |
| C11 | Save/persistence field maps | Recovered by agent-58/60 interim | Integrate into port save/load schema. |
| C12 | U01 Start wrapper/rollback virtual | Agent-27 interim facts | Push/verify agent-27 emulation vectors. |
| C14 | U12 K2 raw dump | Summary/listing on helper branch only (temp raw) | Integrate helper summary into main if needed. |
| PS4 | Console runtime | Not claimed | PS4/Orbis integration is console-PENDING; no hardware evidence claimed here. |

## 7. Pinned evidence and verification

The owner oracle independently recomputes hashes and decoded facts from these
committed artifacts (14/14 pins, 14 fact groups):

| Path | Size | SHA-256 |
| --- | --- | --- |
| `analysis/gameplay/event_scripts_decoded.json` | 3,447,156 | `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` |
| `analysis/gameplay/search_mode.json` | 1,358,834 | `c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6` |
| `analysis/gameplay/extracted/data/souls.json` | 56,694 | `2def7b5edf0fa03bafd4a7f20f8527a10cc2db496df7e483d0405d596d79ab25` |
| `analysis/gameplay/extracted/data/skill_items.json` | 68,653 | `c5107e1aa0ab4209206c42e9517da2bd078b87597988dbb89df54f6c33e1f215` |
| `analysis/gameplay/extracted/data/key_items.json` | 1,640 | `21b4458288c3a0c121668b9f67ad187f0d654e011d92ae7d6fba69e8d8cbc39e` |
| `analysis/gameplay/extracted/data/game_levels.json` | 31,339 | `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705` |
| `analysis/gameplay/extracted/text/DA_LocalizeTextData_BarTalk.json` | 257,369 | `73c19b6b63e549d44ec86c9e7e4f4c8c97c6899fe0832f0c9d8399afb6c0e721` |
| `analysis/gameplay/extracted/data/main_game_rule.json` | 4,912 | `caa7ec3e0222765ec5c56dcf00e5b4e8469c6908a6a65a7bf1e22ebc19c655c7` |
| `analysis/gameplay/extracted/data/interact_points.json` | 5,355 | `d1f0a786cf6e1544d2669a8c9f8c3f49213f31b84e29c916a1b584c92e12bf55` |
| `analysis/textures/texture_inventory.json` | 2,333,902 | `d376d1bb8f38792b5fec6933f4f89c56e4b161cb8de81312df60a3087d746f1f` |
| `analysis/iostore/packages.jsonl` | 2,347,718 | `1e40feb537a887c91263763f2f5f4f7043ff527c775c52416dba523513299b18` |
| `analysis/extraction/manifest.part-001.jsonl` | 4,193,793 | `9803edada90463a2082f7dd680e6366155a44605335a093be009adf2ed51f2d1` |
| `analysis/input/cooked_input_assets.json` | 85,085 | `183b0a5ae17540b43fe4d90639bb1552c5554a99182eb37507048017a91abe2e` |
| `analysis/rev/p16_agent52_input_modifier_probe.json` | 86,929 | `b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775` |

Raw-PE probe (`tools/rev/p06_search_rules_probe.py`): 138/138 checks
pass; JSON `analysis/rev/p06_search_rules_probe.json` (40,359 bytes, SHA-256
`c05dd225a7080e89512bb66ba6141f9edcf41a641072f10fbe3cf81ade303dd1`).
U11 escape-soul anchors verify the `0x144d91a70` empty-count false branch,
loop-1 key nonzero guard, rel32 calls to resolve `0x1414ae5b0` / class
`0x144d063e0`, loop-2 `IsSoulAcquired 0x144e2ea20` call, success/fail returns
and the full 497-byte function digest
`a5225931f96ebbd10459cd77a9a995b2d64f5975ecff9cf669e0c479d8eb26ca`.

U07 input-modifier probe (`tools/rev/p16_agent52_input_modifier_probe.py`,
agent-52): 174/174 checks pass (by_kind: bytes 91, constant 6,
cooked_asset 7, exe 1, model_component_sum 2, model_vector 28, rel32 13,
string 2, window_hash 24; 24 windows, 30 model vectors); JSON
`analysis/rev/p16_agent52_input_modifier_probe.json` (86,929 bytes, SHA-256
`b2c3d5e00f7c7a63210d62373a61109925e949f77225ad90f3c465d9f009e775`).
Host-side Unicorn emulation of the recovered modifier bodies (temporary
harness, not committed) ran 25,052 checks / 0 failures (Negate 128,
Scalar 64, SwizzleAxis 128, DeadZone 24,480, LookSettings 252 incl. null).

Static provenance probe (`tools/rev/p16_agent28_search_provenance_probe.py`):
81/81 checks pass against the original exe (byte anchors, rel32 calls, IAT
imports, UTF-16 flag strings, CFG must-zero); JSON
`analysis/rev/p16_agent28_search_provenance_probe.json` (24,249 bytes,
SHA-256 `600c5e0d13f55acf142a2ab020c7e1ec4621d629b69309fab53e25a09ef38f47`).
It records the `param3 = bIsWon` caller chain and the C09 FixedSeed
`srand(0)`/global-0 proof.

Deterministic oracle: `analysis/gameplay/p06_search_rules_vectors.json`
(118,624 bytes, SHA-256
`bdecaa6420c4246b3f6e1e15183ec2ef7aa2405e1d28ef74513294cbae7c1a88`, 311
vectors, including 30 U07 input-modifier vectors). `--check` regenerates and
compares byte-for-byte.

## 8. Helper inputs

Independent helper deliveries used (all on origin; not iOS-port derived):

- `agent-2/help-p06`: K2 Blueprint summary/listing/verifier (169/0).
- `agent-8/help-p41`: reward vtable slots/conditions (235/235 slot84, 129/129 vectors).
- `agent-11/help-p06`: glue Unicorn probe 66/66 vectors, 17 tests.
- `agent-12/help-p06`: 36 checks, 25 tests.
- `agent-13/help-p06`: draw RNG + eligibility + acquire vectors (17/14/7/2), 16 tests, NoGradient resolution.
- `agent-18/help-p41`: reward descriptor/state pipeline, 40/40 assertions + 5 Unicorn tests.
- `agent-23/help-p06`: 262 checks, 29 functions, 62 vectors, 14 tests.
- `agent-30/help-p41`: 17 groups, 128/128 vectors, 444 assertions, 9 static checks.
- `agent-41/help-p41`: search function dossier/function map, U03–U08/U19–U21 bytefacts.
- `agent-45/help-p06`: decoded script evidence, 22 self-checks / 24 byte checks / 20 pattern facts / 12 tests.
- `agent-47/help-p06`: probe 77/77, oracle 40 vectors, 34 tests.
- `agent-48/help-p41`: save layout + SnapshotStateToSave `0x144e20ec0` / SaveProfile `0x144e06510` / U05 memo profile flags and U03 spot/soul tables; 53 vectors / 225 assertions, `--check` PASS.
- `agent-50/help-p41`: 46/46 condition vectors, 189/189 command vectors, 9 native tables, 68 functions.
- `agent-55/help-p06`: independent verification, 8 tests.
- `agent-60/help-p41`: U09/U10/U15/U20/persistence probe: 18/18 static checks, 95/95 vectors, 518/518 assertions, 28 function hashes.
- `agent-52/help-p16`: U07/C01 IMC_Search input-modifier recovery: static probe 174/174 checks, 24 exe byte windows, 30 deterministic vectors (2 labelled configured-test-only), host Unicorn emulation 25,052/0, port runtime + data generator + tests, cleanroom audit update.
- Interim `#p06` facts: agent-27 (U01 Start/resume wrappers, descriptors) and agent-58 (save field layout, version 19).

## 9. PS4 console status

Everything in this task was verified on the host Windows shipping executable
and committed cooked/repo data. No PS4 hardware, Orbis SDK, or GNM renderer
execution was performed, and no console PASS is claimed. The recovered rules
are directly usable by host runtime and PS4 port code; the NoGradient texture
must be sampled from the real converted asset, `CS_EVENT_060_00` must remain
unreachable, and U07 modifier semantics are recovered from the original exe
and cooked IMC_Search (runtime sensitivity-TArray population remains an explicit
caveat with CDO 1.0f fallback; console-PENDING).
