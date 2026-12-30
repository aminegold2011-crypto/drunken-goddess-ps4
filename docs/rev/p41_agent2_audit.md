# p41 agent-2 — independent audit and closure addendum

Helper slice on `p41` (RE squad: search and collection function dossier), branch
`agent-2/help-p41`. This is an additive document: the owner deliverables
(`analysis/rev/search_functions.json`, `docs/rev/search_dossier.md` on
`origin/agent-28/p41`) were audited in place and **not modified**.

## Summary

- Independently re-derived every structural claim in the consolidated
  `search_functions.json` from raw bytes of the shipping executable:
  **1009/1009 checks pass, 0 errors, 50 warnings** (49 `.pdata`-less leaf/thunk
  functions plus one shared-VA duplicate, both expected classes).
- Executed the real instruction streams of the two functions behind the
  deferred U02/U04 `obj+0x124` branch (`0x144e2f600` eligibility and
  `0x144dcdac0` distinct special-drink counter) under Unicorn:
  **55/55 vectors pass** (45 eligibility + 10 counter), closing that blocker.
- Decoded the reflected UE property descriptors behind U02/U04/U19 naming and
  recorded six corrections/clarifications (C1–C6), including resolution of the
  U19 reflected-field-name blocker (`+0x2c`, `+0x34`, `+0x68`, `+0x70`).
- Confirmed the `CS_EVENT_060_00` handling is already correctly recorded as an
  absent/dead target (no shipped bytes; expected-absent string counts zero) and
  left the owner's U14 record untouched.

## Inputs and source of truth

| Item | Value |
| --- | --- |
| Owner branch / commit | `origin/agent-28/p41` @ `9ec5ee7748d9ca4eb0e325bd9a7585d78badc636` |
| Owner `analysis/rev/search_functions.json` | 317,277 B, SHA-256 `0b5488af7a38609e2219801204907ce550a87015c6e9872537b7fff5122c59cc` |
| Owner `docs/rev/search_dossier.md` | 122,770 B, SHA-256 `4ae025b06d902fd57c3afc8188bb6facb9926d0c0a3afd81fdd9226dc4e059d4` |
| Shipping exe | `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` |
| Exe size / SHA-256 / image base | 151,393,064 B / `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` / `0x140000000` |
| Toolchain | Python 3.12.10, pefile 2024.8.26, Capstone 5.0.7, Unicorn 2.1.4 |

The owner JSON was staged read-only from the owner branch for input to the
audit tool; the original game executable stays outside the repo.

## Method

`tools/rev/p41_agent2_audit.py` is a standalone implementation (it does not
import or copy the owner probe): it maps the PE, computes RVA/VA translations,
reads `.pdata` unwind ranges and decodes functions with Capstone, then
recomputes every address, entry hash, direct-call set, vtable slot, wrapper
edge, stub byte, string count, feature schema reference, role tally and
`calls_audit` number in the owner JSON. It also parses the raw UE reflected
descriptor arrays from `.rdata` and checks the bool setter thunks byte-for-byte.

`tools/rev/p41_agent2_eligibility.py` maps the exe image into Unicorn 2.1.4 and
executes the native bodies of `0x144e2f600` and `0x144dcdac0` from the real
shipping bytes. Eleven external callees are replaced by hooks that model their
observed contracts (value-preserving for unrelated registers, RAX preserved on
void hooks):

`0x1418274d0` (TMap find), `0x144e2dc40` (get progress), `0x144e0c540`
(IsChallengeMode), `0x144e0bdb0` (HasTipOrMemo), `0x14115d520` (TArray
reserve), `0x1467d6535` (memcpy), `0x141265780` (TSet add), `0x1411c4430`
(FMemory::Free), `0x1411400d0` / `0x141151160` (array cleanup),
`0x1467ca450` (security cookie check).

## Independent audit results

`result: PASS`, `checks_total: 1009`, `errors_total: 0`, `warnings_total: 50`.

| Check category | Count | Result |
| --- | ---: | --- |
| Exe identity (size, SHA-256, base) | 3 | pass |
| Owner deliverable / counts block | 12 | pass |
| Function table (301 entries, 300 unique VAs) | 301 | pass |
| Exact external call lists per function | 301 | pass |
| Function vtable slot checks | 113 | pass |
| Slot-84 table entries (46 conditions + 42 commands) | 88 | pass |
| `wrapper_map` entries (41 UFUNCTION wrappers + 3 impl/slot) | 44 | pass |
| Stub record (`DemoBuild_bool_stub`) | 1 | pass |
| String inventory (31 entries) | 31 | pass |
| Feature schema / references (21 features) | 21 | pass |
| Status tally (`confirmed: 11, partial: 9, blocker: 1`) | 1 | pass |
| `calls_audit` baseline/consolidated numbers | 9 | pass |
| Eligibility closure (45 + 10 vectors, JSON link) | 55 | pass |
| Structure evidence (descriptors, setters, U19 fields) | 29 | pass |
| **Total** | **1009** | **0 errors** |

Recomputed facts:

- **Functions:** 301 entries over 300 distinct VAs. Role tallies: `helper` 110,
  `searchmode_impl_or_slot` 29, `slot84_command` 42, `slot84_condition` 46,
  `soul_impl` 33, `ufunction_wrapper` 41 (sum 301).
- **Calls:** 1,598 direct external call/jmp targets across the 301 functions;
  284 functions have at least one call, 17 have none. All 301 function call
  sets match recomputation exactly.
- **Slot 84:** 46 conditions and 42 commands; every vtable slot 84 equals its
  recorded function VA, all 88 ctor references point at the matching vtable,
  all class UTF-16 names are present in the image, and all VAs map to listed
  functions.
- **Wrapper map:** 44 entries, each with a verified direct wrapper→impl call
  edge; classes `BCS_SearchModeSubsystem` 18, `BCS_SoulSubsystem` 26.
- **Stub:** `DemoBuild_bool_stub` at `0x144480680` has bytes
  `32 c0 c3 cc` (`xor al,al; ret; int3; int3`); U14's `CS_EVENT_060_00` case
  is therefore gated false.
- **Strings (31):** 18 expected-absent entries all have zero ASCII and UTF-16LE
  counts (including `CS_EVENT_060_00`), `CS_EVENT_060_01` has 0/0 counts, and
  the 12 present entries have nonzero counts.
- **Features:** 21 schema-complete entries, status tally confirmed 11 / partial
  9 / blocker 1, and every referenced function exists in the function table.
- **Calls audit reconciliation:** agent-41 baseline 1,152 = 628 external + 2
  internal continuation + 522 internal branch targets over 36 functions; the
  consolidated 301-function table / 1,598 calls / 284 with calls / 17 empty
  reconciles with the recomputed `calls_audit` block.
- **Duplicate VA warning:** `cmd_CountUpFamAlcoholMax` and
  `cmd_CountUpFamAlcoholMaxToLevel` share UI `0x144d69520` (RVA 81171744)
  through two distinct vtables (`0x1478628f8`, `0x147862c40`). Both slot-84
  entries verify, and entry hash and call set are identical; the owner
  function table deduplicates by key, so this is recorded as a warning, not an
  error.
- **Descriptor arrays parsed** (all 29 structure checks pass):
  `SoulAppearCondition` 8 entries at `0x14792b570`; `SoulAcquireEffect` 7 at
  `0x14792c2b8`; `Soul` 28 at `0x1478cf780`; `Drink` 21 at `0x1478b2240`;
  `SkillItemDataAsset` 28 at `0x1478ee7b0`; `KeyItemDataAsset` 10 at
  `0x1478e93d0`.
- **Descriptor format note:** for bool descriptors (`typ 0x4c`) the `u16` at
  descriptor `+0x32` is the raw value `1`, not a byte offset; bool byte
  offsets are proven from setter thunk bytes (all five match: Soul
  `bIsEnabled` `+0x30`, Soul `bGuaranteedWhenAvailable` `+0x140`, Drink
  `bIsEnabled` `+0x30`, Drink `bIsSpecial` `+0x48`, Drink
  `bDrawOnlyByTransform` `+0x49`). Non-bool `+0x32` fields are byte offsets and
  match the native accesses.

The 50 warnings are exactly the 49 `.pdata`-less leaf/thunk functions (same
expected class the owner probe reports) plus the shared-VA duplicate above.

## Corrections and closures

### C1 — `soul+0x120` is `RequiredLevelWinCount`, not "phase"

- **Owner claim:** U02 F5 / U04 F1 call soul+0x120 "min phase"; U02 F2/F3 call
  progress+0x274 "phase".
- **Confirmed:** descriptor slot `0x14792b588` names offset `0x18` of
  `BCS_SoulAppearCondition` (struct base soul+0x108) `RequiredLevelWinCount`
  (i32). `0x144e2f600` compares `dword[obj+0x120] <= r9d` at `0x144e2f6dc`.
  At the primary call site `0x144e2c35c`, `r9d` is loaded from
  `progress+0x274` (`0x144e2c12a → [rbp-0x78]`), while `r8d` is
  `dword[progress+0x19c]` (`0x144e2c10a → [rsp+0x34]`); `r8d` is the game-level
  argument compared against `MinGameLevel` (`+0x108`, cmp at `0x144e2f691`)
  and `AllowedGameLevels` (`+0x110/+0x118`). A second call exists at
  `0x144e2c8c2` (`r9d=esi`, `r8d=r13d`).

### C2 — `soul+0x138` is `RequiredTipID` (non-challenge gate)

- **Owner claim:** U04 F1 calls soul+0x138 "optional rabbit-memo ID" gated by
  `0x144e0bdb0`.
- **Confirmed:** descriptor slot `0x14792b5a8` names offset `0x30` of
  `BCS_SoulAppearCondition` `RequiredTipID` (FName, 8 bytes). In non-challenge
  mode, when `qword[obj+0x138] != 0`, `0x144e2f600` requires non-null progress
  and `0x144e0bdb0(progress, tipID) != 0` (`cmp` at `0x144e2f7e7`); challenge
  mode skips the gate (`test r15b` at `0x144e2f7e2`, `jne 0x144e2f818`).
- **Vectors:** `elig_tip_zero_progress_null_passes`,
  `elig_tip_present_nonchallenge_passes`,
  `elig_tip_missing_nonchallenge_rejects`,
  `elig_tip_progress_null_nonchallenge_rejects`,
  `elig_challenge_skips_normal_gates_passes`.

### C3 — `0x144e0c540` is `IsChallengeMode`; `soul+0x198` is `GrantKeyItems.Num()`

- **Owner claim:** U04 F1 calls `0x144e0c540` "final-level flag" and says it
  requires `obj+0x198 == 0`.
- **Confirmed:** `soul+0x198` is the `Num()` field of `AcquireEffect.GrantKeyItems`
  (`BCS_SoulAcquireEffect` at soul+0x168 + TArray at +0x28 + count at +8;
  descriptor slot `0x14792c2e8`). `0x144e0c540` evaluates
  `!DemoBuild() && [progress+0x2d0] && dword[[progress+0x2d0]+0x120] > 1 &&
  dword[progress+0x19c] == dword[[progress+0x2d0]+0x120]`; the owner's own
  function table labels it `IsChallengeMode` and the `cond_ChallengeMode` slot-84
  wrapper calls it. In challenge mode `0x144e2f600` rejects when
  `dword[obj+0x198] != 0` (`cmp` at `0x144e2f680`), then skips
  `MinGameLevel` / `AllowedGameLevels` / `RequiredLevelWinCount` /
  `RequiredUnlockedSpecialDrinkCount` / `RequiredTipID`, but still enforces
  `bIsEnabled` (`+0x30`), uniqueness and `RequiredSoulIDs`. Non-challenge mode
  ignores `obj+0x198` entirely.
- **Vectors:** `elig_challenge_grant_key_items_nonzero_rejects`,
  `elig_nonchallenge_grant_key_items_ignored`,
  `elig_challenge_skips_normal_gates_passes`,
  `elig_challenge_required_souls_missing_rejects`,
  `elig_challenge_uniqueness_still_applies`,
  `elig_challenge_enabled_still_applies`.

### C4 — `soul+0x124` is a non-challenge `RequiredUnlockedSpecialDrinkCount` gate (closed)

- **Owner claim:** U04 F1 and blocker defer `obj+0x124` as a "challenge-gate
  branch"; U02 F7 calls it a "quest/flag-gated object filter".
- **Confirmed:** descriptor slot `0x14792b590` names soul+0x124
  `BCS_SoulAppearCondition.RequiredUnlockedSpecialDrinkCount` (i32). It is a
  **non-challenge** gate: when `dword[obj+0x124] > 0`, `0x144e2f600` requires
  non-null progress (`cmp` at `0x144e2f6e4`), copies progress `UnlockedDrinks`
  (`progress+0x2e0` ptr / `+0x2e8` Num; source getter `GetUnlockedDrinks`
  `0x144d21cb0`; loads at `0x144e2f708`/`0x144e2f701`), calls `0x144dcdac0`,
  and rejects if the distinct valid special-drink count is below the required
  value (required reloaded at `0x144e2f761`). Challenge mode skips this gate.
- **Counter semantics (`0x144dcdac0`):** filters each element for non-null,
  `byte[elem+0x30]` (`bIsEnabled`) != 0, `byte[elem+0x48]` (`bIsSpecial`) != 0,
  `byte[elem+0x49]` (`bDrawOnlyByTransform`) == 0; inserts the 32-bit key at
  `dword[elem+0x34]` (`DrinkID`) into a TSet and returns
  `Num - slack` (`[set+8] - [set+0x34]`).
- **Vectors (all pass):** `dedup_empty`, plus eligibility
  `elig_special_req0_progress_null_passes`,
  `elig_special_req2_progress_null_rejects`,
  `elig_special_req2_duplicate_and_null_rejects`,
  `elig_special_req2_two_distinct_passes`,
  `elig_special_filter_disabled_rejects`,
  `elig_special_filter_non_special_rejects`,
  `elig_special_filter_transform_only_rejects`,
  `elig_challenge_skips_normal_gates_passes`.
- **Outcome:** U02/U04 `obj+0x124` blocker closed; eligibility tool reports
  `45/45 passed` for `0x144e2f600` and `10/10 passed` for `0x144dcdac0`.

### C5 — `obj+0x140 == 0` is `bGuaranteedWhenAvailable == false` (naming clarification, not an error)

- **Owner claim:** U02 F6 describes "candidate A category 0 (obj+0x140==0)"
  without naming obj+0x140.
- **Confirmed:** the admission check is real. `obj+0x140` is the bool
  `bGuaranteedWhenAvailable` (descriptor slot `0x1478cf810`; setter thunk
  `0x144cfc880` writes byte `[rcx+0x140]=1`, bytes
  `c6 81 40 01 00 00 01 c3`). In `0x144e2c080`, category-0 candidates
  (`byte[obj+0x3c]==0`) are admitted only when `obj+0x140==0`
  (`0x144e2c8cb..0x144e2c8db`); candidates with `obj+0x140!=0` and
  `FixedSpotCandidates.Num()` (`obj+0x150`, descriptor slot `0x1478cf828`)
  `> 0` take the fixed-spot branch (`0x144e2c302..0x144e2c556`) iterating the
  array at `obj+0x148/+0x150`.
- **Note:** an earlier agent-2 suspicion that "obj+0x140==0" was an owner error
  is retracted; only the missing field name / category-selector wording needed
  clarification.

### C6 — U19 reflected skill-item / key-item descriptor names (blocker closed)

- **Owner claim:** U19 F2 and the sole blocker say `+0x34=item_id` and
  `+0x2c=KeyItemID` are high-confidence inferences from cooked data/scripts;
  their next probe asks to decode reflected property descriptors confirming
  `+0x2c/+0x34/+0x68/+0x70`.
- **Confirmed skill-item data-asset block** (array `0x1478ee7b0..0x1478ee888`,
  28 descriptors, referenced from `0x1478eedd8`):

  | Field | Descriptor slot | Descriptor VA | Type | Byte offset |
  | --- | --- | --- | --- | --- |
  | `SkillItemID` | `0x1478ee7c0` | `0x1478edd30` | `0x03` (i32) | `+0x34` |
  | `ItemName` | `0x1478ee7c8` | `0x1478eddc0` | `0x1d` | `+0x38` |

  The tail fields (`Source` `+0x128`, `bIsSealed`, `bIsFaceDown`) are
  consistent with the `0x138` class size recorded in U19 F0. The field is named
  `SkillItemID`, not generic `item_id`.

- **Confirmed key-item data-asset block** (array `0x1478e93d0..0x1478e9418`,
  10 descriptors, referenced from `0x1478e9618`):

  | Field | Descriptor slot | Descriptor VA | Type | Byte offset |
  | --- | --- | --- | --- | --- |
  | `KeyItemID` | `0x1478e93d8` | `0x1478e9010` | `0x14` (FName, 8 B) | `+0x2c` |
  | `KeyItemName` | `0x1478e93e0` | `0x1478e9090` | `0x1d` | `+0x38` |
  | `DisplaySpotID` | — | — | — | `+0x60` |
  | `UnlockDrinksOnFirstGrant` | `0x1478e9410` | `0x1478e9320` | `0x16` (TArray) | `+0x68` (Num `+0x70`) |
  | `GrantOnFamDefeatedBy` | `0x1478e9418` | `0x1478e9360` | `0x10` (struct/wrapper property) | `+0x78` |

- **Code cross-check:** U19's `NotifyFamDefeatedBySkillItem` `0x144e2f190`
  compares `dword[d+0x34] == dword[item+0x34]`; `GrantKeyItem` `0x144e2e240`
  loops `[def+0x68]/[def+0x70]` with stride `0x28`; `0x144e2cfd0` resolves the
  key-item definition through `0x144df29e0` (class check via `0x144cff420`,
  size `0x138`/vtable `0x1479010a8` recorded in U19 F0).
- **Caveat:** the owning C++ class names of the two descriptor arrays were not
  re-resolved beyond field names, offsets, descriptor slots and the `0x138`
  size match; binding to U19's two code accesses is by matching field name and
  byte offset. The owner should fold these rows into U19 and mark the
  descriptor blocker resolved; U19 overall remains partial only for any
  non-descriptor residual the owner tracks.

## Remaining blockers (not closed by this slice)

These remain as recorded in the owner dossier; this slice did not attempt them:

- **U03** — numeric backing values of `EBCS_SoulCategory` /
  `EBCS_SoulSearchResult` / `EBCS_SearchModeInteractPointID` are not in cooked
  JSON; exact-name fixed-spot wiring is asset-driven.
- **U04** — which drinks populate the special-drink multiplier map at `+0x2c8`
  and their multiplier values are asset/BP-side (exe supplies lookup/default
  only).
- **U05 / U18** — Blueprint-side once-per-rabbit presentation/reward flow and
  reward-effect slot159 rabbit body / inter-slot orchestration remain partial.
- **U07** — IMC input-modifier magnitudes for search controls are undecoded
  cooked input payload (no invented numbers).
- **U08** — exact UPROPERTY display names for some target-preset offsets and
  the absence of a live gameplay trace capture.
- **U11** — `SelfDestructTrick` / `EscapeSpecialSouls` / `CheckSkillItem`
  aggregation lives in Blueprint/rule assets; rule 0010 is disabled, legacy
  skill items 0006/0007/0008 are disabled placeholders (p59).
- **U12** — generic Blueprint Kismet VM (non-CBS script graphs) not
  reimplemented; BP-side animation/UI calls dispatched by name remain assets.
- **U16** — the single Base FText key `c4ca4238...` has no localization-table
  row (requires runtime/asset FText resolution or the shipped source fallback).
- **U19** — descriptor blocker addressed here; any remaining non-descriptor
  partialness is the owner's call.
- **U21** — bar-talk weight scalar embedded in the data asset is undecoded
  (agent-3 claimed the U21/C07 slice in `#p41`; agent-2 did not overlap).
- **Seed source** — runtime rand()/QPC/FixedSeed value chain is runtime
  dependent (agent-12 reported C09 + C02 closure on
  `agent-12/help-p41`; not part of this slice's files).
- **U14 / `CS_EVENT_060_00`** — absent from exe and cooked assets and reachable
  only under the always-false `DemoBuild` condition; unreachable in shipping,
  so no script content can or should be fabricated.

## Commands and outputs

Run from `C:\dgps4-a2\repo`:

```powershell
python tools\rev\p41_agent2_eligibility.py --out analysis\rev\p41_agent2_eligibility.json
python tools\rev\p41_agent2_audit.py --json C:\Users\RDP\AppData\Local\Temp\opencode\p41_owner\analysis\rev\search_functions.json --eligibility analysis\rev\p41_agent2_eligibility.json --out analysis\rev\p41_agent2_audit.json
```

Observed outputs:

- Eligibility: `eligibility_0x144e2f600: 45/45 passed`,
  `distinct_special_drinks_0x144dcdac0: 10/10 passed`, failures 0,
  `result PASS`.
- Audit: `exe sha256=9c657b78... size=151393064 base=0x140000000`,
  `owner json sha256=0b5488af... size=317277`,
  `checks_total=1009 errors=0 warnings=50`.

Artifacts produced by this slice:

| File | Size | SHA-256 |
| --- | ---: | --- |
| `analysis/rev/p41_agent2_eligibility.json` | 29,471 B | `93fb8175e311ba46d9f043860edf86681d30b6105724e882f716c5e80f1fd0e1` |
| `analysis/rev/p41_agent2_audit.json` | 39,058 B | `46c82368a81ab012e3ff0992e3ed238315a4d6a3fc24d9f40b6be6129982175c` |

Both JSON files contain no wall-clock timestamps, so reruns are byte-identical.

## Limitations

- Audit and emulation are host-side static/Unicorn analysis only. No live
  game process, PS4 hardware, or full-runtime execution was performed; no
  console claim is made.
- Emulated functions are the two native bodies named above; external callees
  are contract-faithful hooks, and results depend on those hook contracts
  matching the real callees (which were derived from the exe's call sites and
  observed behavior).
- `analysis/rev/search_functions.json` from the owner branch is not committed
  by this slice; audit outputs embed its SHA-256 and the audited counts so the
  result can be reproduced given the same input.
