# fix06 — Remove synthetic/memory-service gameplay path and resolve 46 unresolved mechanics (P02-A)

Helper report: agent-49 (owner: agent-28). Branch `agent-49/help-fix06`.

## Summary

Scope taken: the 21 `search_collection` slots `U01`–`U21` exposed by
`unresolved_mechanics()` in `src/gameplay/search_collection.cpp`. Every slot
was re-audited against the original shipping executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`) and the committed recovered dossier/cooked data.

Result:

- **11 slots fully reclassified as `resolved` and removed from
  `unresolved_mechanics()`**: U03, U04, U06, U09, U10, U13, U14, U15, U16,
  U17, U20.
- **10 slots reclassified as `resolved_with_residual`**: U01, U02, U05, U07,
  U08, U11, U12, U18, U19, U21. They stay in `unresolved_mechanics()` with only
  the genuine open residual blocker (exact offset/caveat + next probe), and
  their resolved mechanics/evidence live in the new
  `resolved_mechanics()` ledger.
- **New exe-verified native implementations** (previously missing from the C++
  module, now tested): U05 `native_rabbit_has_memo` (`0x144e1a340`), U10
  `native_set_level_win_count` + extended `native_advance_challenge_rounds`
  side effects (`0x144e12a30` / `0x144e13590` / `0x144e0d290`), U11
  `native_soul_endures_recall` / `native_has_escape_special_soul` + state and
  catalog wrappers (`0x144d92950` / `0x144d91a70`), U19
  `native_notify_fam_defeated_by_skill_item` + catalog wrapper
  (`0x144d24ba0` -> `0x144e2f190`).
- `unresolved_mechanics()` is reduced from 21 entries to the 10 residual slots:
  `U01, U02, U05, U07, U08, U11, U12, U18, U19, U21`.
- **Evidence-backed only**: every slot has an exe address or cooked-data pin.
  No formula was invented; where evidence is partial the residual blocker is
  kept and the next concrete probe is named.

Base branch note: `HEAD` before this work is `d43ffc6a`, a cherry-pick of
agent-52's `abcb06db` (U07/C01 IMC_Search recovery) onto base `a520f1f1`. The
cherry-pick changed the same 22 files and differs from `abcb06db` only in the
three cleanroom audit files, where the base p95/p87 refresh was merged with
agent-52's U07/C01 closure (`analysis/gameplay/p16_agent57_cleanroom_inventory.json`,
`docs/gameplay/p16_agent57_cleanroom_audit.md`, `tools/gameplay/p16_agent57_cleanroom_audit.py`).
If integration already has `abcb06db`, only this helper's own commit is needed.

## Findings

### Per-slot verdict (all 21 search_collection U slots)

| Slot | Verdict | Exe / data evidence | Residual / next probe |
|---|---|---|---|
| U01 | resolved_with_residual | `CanResumeSearch 0x144d909e0` -> `CanResumeFromSave 0x144e181a0` (save present, version >= 7, byte+0x280 in progress); `SearchResumed 0x144d92880` reads `byte[sm+0x1f0]`; `ResumeFromSave 0x144e1e040`; `native_can_resume_from_save` + SearchState flow implement the predicate. | C12: `Start 0x144e200f0` session-init order vs rollback virtual `[vt+0x2e8]` not covered by shipped vectors; trace with mock vtable and compare against `0x144e1e040`. |
| U02 | resolved_with_residual | `DrawSearchAssignments 0x144e2c080`, `BuildSearchAssignments 0x144e2a3f0`; FixedSeed branch `0x144468869` proven -> `srand(0)`, global `[0x14880857c]=0`; `NativeLcg32`, pass-1 AppearOn matrix, forward Fisher-Yates, grouped/weighted pools implemented. | C09: process-wide CRT `rand()` call order and packaged FixedSeed config enablement pending; callers pass observed `crt_rand_value`. |
| U03 | resolved | Omitted AppearOn serializes no restriction (`obj+0x140 == 0`), enters ordinary pass-2 pool; only Ice01..03 set AppearOn=Lose; guaranteed Gold01/Silver01 -> WallMirror, Ice01..03 fixed spots; enum table `0x144d10460` / global `0x148afdaf0`. | None; fixed-spot table covered by placement tests (agent-39/agent-2). |
| U04 | resolved | `SoulEligibility 0x144e2f600`, `AcquireSoul 0x144e293e0`, special-drink counter `0x144dcdac0`, challenge shortcut `0x144e0c540`; `native_soul_eligibility`/`native_acquire_soul` and catalog wrappers cover 89 eligibility + 10 dedup vectors; agent-29 strict conformance 73/73. | None; legacy host aliases `final_level_flag`/`is_challenge_mode` kept for existing callers. |
| U05 | resolved_with_residual | `RabbitHasMemo` wrapper `0x144d92640` -> `0x144d56780` -> class check `0x144cfc020` -> `0x144e1a340`: scans list `[sm+0x200]` / count `[sm+0x208]` stride `0x20`; query key must be non-null (`test rdi,rdi; je next` at `0x144e1a375`), weak key at `entry+0x14` resolved via `0x141504aa0` (runtime call site `0x144d926aa`), `byte[entry+0x1c]==0` (`0x144e1a388`), returns `qword[entry+4]` (`0x144e1a3b5`); wrapper returns true iff `qword[out] != 0` (`0x144d926af`). `RabbitMemoAcquired 0x144d92700` -> `0x144e0bdb0`; `MarkRabbitMemoAcquired 0x144d73100` -> `0x144e0d9c0`. `native_rabbit_has_memo` implemented; `CS_Search_Rabbit` adds +50 unconditionally. | C04: runtime population of `sm+0x200` entries and repeat-interaction reward cleanup pending; trace callers `0x144d926aa`/`0x144d748df` and run `CS_Search_Rabbit` twice on the same rabbit in the original runtime. |
| U06 | resolved | Propertyless bool default is false (`byte[cmd+0x98]`); `SetFamInRoom 0x144e12aa0` compares `progress+0x25c` and returns at `0x144e12aaa` when unchanged (no write, no `+0x41a`/`+0xb0`); `SetPlayerInFamRoom` writes `sm+0x210`; natives and door/exit flows use them. | None for command semantics; door choice-1 physical entry flag vs script `SetPlayerInFamRoom` projection documented. |
| U07 | resolved_with_residual | Agent-52 `abcb06db`: IMC_Search exports carry no serialized modifier parameters; CDO defaults from ctors `0x1444bfe90` (DeadZone Lower=0.2f/Upper=1.0f/Type=1), `0x1444bffe0` (Scalar 1,1,1), `0x1444c0130` (SwizzleAxis Order=0 YXZ), `0x1444bff10` (Negate bX/bY/bZ=true), `0x144d0ea10` (LookSettings Device=0 Mouse); probe 174/174, 30 vectors, `apply_input_modifier`/`apply_input_modifiers` implemented. | C01: runtime path populating LookSettings sensitivity TArrays `+0xd8/+0xe8` pending; CDO-empty lookup returns 1.0f. |
| U08 | resolved_with_residual | `DT_TargetPreset_Interact` order Trace -> ActorClass -> InteractSide -> Occluded -> SortByDistance; trace `0x144c78390` (radius 5, length 100, offset 0,0,80); ActorClass `0x144c7d870`; serialized 5-task order/flags in catalog; `RuleHooks::front_facing_ok` covers front yaw. | C10: ignore flag bits `+0x170 & 4` projection and full collision-channel matrix/world actor transforms pending; emulate trace task with flags and compare ordering. |
| U09 | resolved | `OnUpdateAlcohol 0x144e20da0` = clamp((alcohol idiv denominator)+1, 1, max); `ReduceSearchCount 0x144e1b8d0` decrements with no lower clamp and honors `sm+0x159`; `ForceEndSearch 0x144e1a020` clears count and broadcasts `+0x80/+0xa0`; catalog `MaxSearchAvailableCount=4`, denominator=5; natives implemented. | None; broadcast listeners are event hooks outside this module. |
| U10 | resolved | `BCS_GameLevelDataAsset` ctor `0x144de6870` hard-codes skip pairs `(5,400),(10,800)` at `+0x40`; `GetSkipCost 0x144e0a690`; `CanAdvanceChallenge 0x144e08170` gates; `AdvanceChallengeRounds 0x144e13590` broadcasts `+0x40` `{old,new}` only if coins changed, calls `SetLevelWinCount 0x144e12a30` (clamp negative to 0, early return `0x144e12a99` if unchanged, write `+0x274`, byte `+0x1a0 = (current_round % 10 == 0)` via signed magic `0x66666667`, latch `+0x41a` and broadcast `+0xb0` byte 1 when clear), clears `+0x1dc` dword and `+0x1e0` byte, calls `0x144e0d290` (same `+0x41a` latch/broadcast). Natives extended; 16 advance + 10 can-advance vectors pass. | None; boundary 93+5=98<=99, negative-cost, overflow `win+1`, zero-cost and dirty-latch-before cases covered by vectors/direct tests. |
| U11 | resolved_with_residual | `SoulEnduresRecall 0x144d92950`: builds FName `KEY_GODDESS_FRAGMENT` (`0x147939960`) and calls `HasKeyItem 0x144e2e7e0`, a linear qword scan of the current key array `+0xc8/+0xd0` (false when empty). `HasEscapeSpecialSoul 0x144d91a70`: `[vt+0x170]->+0x228->+0x100->0x144e03a70`; null/false or count `+0x240==0` -> false; entries at `+0x238` stride `0x28`; loop 1 requires every entry to resolve (`0x1414ae5b0`, retry `0x1414d5a90`), match class descriptor `0x144d063e0` (class at `obj+0x10`), and carry `qword[obj+0x34]!=0`; loop 2 requires every entry's key (also `qword[obj+0x34]`, loaded at `0x144d91c27`) to pass `IsSoulAcquired 0x144e2ea20` (map at `+0x78`; missing/negative clamp to 0 via `cmovs`; true iff count > 0). `DA_MainGameRule` SelfDestructUseCount=3, SelfDestructTrick=V2_0003, EscapeSpecialSouls=Ice01..03, CheckSkillItem=V2_0001. Natives + wrappers implemented. | **C05 divergence**: battle/drink effect combination and consumption math for SelfDestructTrick/EscapeSpecialSouls/CheckSkillItem pending; and the p06 oracle `has_escape_special_soul` + its 3 vectors model OR across entries with a bool `field_34` + `soul_ids` list, which does not match the exe all-entries AND loop with one qword key per entry. |
| U12 | resolved_with_residual | Agent-2 K2 extraction covers 11 cooked packages / 74 functions / 1228 expressions (`BP_InteractObjectReward.ExecuteUbergraph`, `BP_Player_Search`, `GA_SearchMode_Player_*`); script-less reward actors dispatch `BlueprintOnly` + `InteractBlueprintUnhandled`; oracle `bp_reward_interaction` models the reward decision (no effects -> no grant/reject; all ended && `bIsSpendSearchCost` -> grant + cleanup; else rejected). | C14: raw K2 dump is temp-only/not committed; commit a compact manifest and wire selected reward functions into host runtime. |
| U13 | resolved | `Data_PlayerSearch` is a 502-byte `BCS_SearchModeCharacterDataAsset` with `MoveSpeed=280.0f` (`0x438c0000`) and `CameraRotationSpeedRate=1.5f` (`0x3fc00000`); native ctor `0x144dc2450` defaults 150/1.0; quantizer `0x144db7d20`; speed form `0x144dc229d`; natives implemented; catalog preserves `max_walk_speed=105`, `camera_relative_z=65`. | None; caller applies user percent `+0x1e4` when calling `native_search_speed`. |
| U14 | resolved | `DemoBuild 0x144480680` bytes `32 c0 c3 cc` return false; stool case 0 targets `CS_EVENT_060_00` which is absent from 126 scripts / 6547 exports and all packaged data; `T_SRS_G_NoGradient` is a 99-byte PNG sha256 `11d671d5d086cae69529b514cf18059b3986ce21e9cc0e1b23d977989b2d424e`; `resolve_stool_flow`/`key_acquire_flow` implement shipped behavior. | None; re-check case 0 only if a pre-release demo build is obtained. |
| U15 | resolved | `LevelAdvanceGate 0x144e2e820` requires approval byte `soul+0x31a` when `level+0x91` is set and skips the win-count threshold; `ApproveLevelAdvance 0x144d72660` -> `0x144e29b80` sets `byte[soul+0x31a]=1`; `TryAdvanceGameLevelOnRoundStart 0x144e35b20` strips lost keys; approve/check/advance implemented. | None for gate semantics; EVENT_120/EVENT_200 ApproveLevelAdvance call ordering trace optional. |
| U16 | resolved | Exactly one Base-history FText across 126 decoded scripts / 6547 exports: `CS_Search_BarDrink` export 31 `SetGlassLabel` key `c4ca4238a0b923820dcc509a6f75849b` (MD5 of "1") with source_string "1"; preserved verbatim as `BarDrinkResult::glass_label = "1"`. | None; preserve literal "1" verbatim. |
| U17 | resolved | C03 closed by agent-52: compare helper `0x14448d300` ops 0..5 (invalid false); condition ctors GameLevel `0x144d91930`, RemainLife `0x144d92740`, ChallengeBGMLevel `0x144d90a20`, ResultIndex `0x14448f6f0` bytes `c6 43 38 00 c7 43 3c 01 00 00 00` (Op=0, Value=1); `0x144479600` is the UClass registration thunk; natives/wrappers implemented. | None; C03 closed. |
| U18 | resolved_with_residual | 9 Reward map actors have no `DA_InteractPoint` script but share `BP_InteractObjectReward` flow (no effects -> no grant/reject; all ended && `bIsSpendSearch` -> grant/broadcast/ReduceSearchCount/cleanup; else rejected broadcast); `execute_interaction` keeps script-less reward actors `BlueprintOnly` + `InteractBlueprintUnhandled`; oracle covers decision. | C06: native reward effect bodies only partly mapped (10 slot->address entries); agent-35/50/54 effect execution vectors and runtime wiring pending. |
| U19 | resolved_with_residual | `NotifyFamDefeatedBySkillItem` wrapper `0x144d24ba0` -> impl `0x144e2f190`: null item or `dword[item+0x34]==0` returns false (`0x144e2f1a9-0x144e2f1b6`); lazily refreshes `TSet this+0x370` via `0x144e29da0` when `byte[this+0x3c0]==0` or `byte[this+0x3c1]!=DemoBuild`; iterates TSet elements stride `0x18` (`key [rbx]`, `obj [rbx+8]`), skips null obj, `qword[obj+0x80]==0` (`0x144e2f37c`), and unresolved weak obj+0x78 (`0x144df29e0`), matches `dword[obj+0x34]==dword[item+0x34]`, collects keys, then calls `GrantKeyItem 0x144e2e240` for every matched key in order with OR accumulator and no short-circuit (`0x144e2f3fc-0x144e2f42c`). Native + catalog wrapper implemented; catalog `KEY_GODDESS_FRAGMENT` has `GrantOnFamDefeatedBy=9`. | C08: reflection-name binding `+0x34` SkillItemID / `+0x2c` KeyItemID is a high-confidence projection; trace `DA_SkillItemV2_0009` through wrapper `0x144d24ba0` in the original battle flow. |
| U20 | resolved | `GatherReturnKeys 0x144e2b060`: target = win_count + (ClearedRound < CurrentRound ? 1 : 0); `ReturnKeyItemOnCurrentWin 0x144e35a30` grants and queues `+0xe8`; `TryAdvanceGameLevelOnRoundStart 0x144e35b20` strips KeyItemsLostOnLevelStart; `record_level_win` implements target formula and broadcasts KeyItemReturned. | None; persistence excludes transient returned keys from saved owned keys. |
| U21 | resolved_with_residual | BarDrinkTalk: 178 `Weight` candidates / 356 `Dialogue` commands / 200 unique `BAR_TALK_*` keys across 15 languages (`analysis/.../DA_LocalizeTextData_BarTalk.json` 257,369 B sha256 `73c19b6b63e549d44ec86c9e7e4f4c8c97c6899fe0832f0c9d8399afb6c0e721`, 0 empty cells); 12 cases with candidate counts `[13,12,27,26,19,15,14,14,13,13,12,0]`; Random handler `0x14448f6a0` = `(rand() & 0x7fff) * 3.05185e-5f`. | C07: hidden `CBS_Command_Weight` weighted selection over 178 candidates not executed; emulate RNG and add vectors. |

### Key confirmed discrepancies / caveats

- **U11 oracle vs exe**: the committed p06 oracle `has_escape_special_soul`
  (and its 3 vectors) uses an OR-complete-entry model with `field_34` bool +
  `soul_ids` list. The exe at `0x144d91a70` is an all-entries AND loop where
  each `+0x238` entry carries a single qword key at `obj+0x34` and loop 1
  validates resolution/class/nonzero key before loop 2 calls `IsSoulAcquired`
  per entry. The 3 U11 `has_escape_special_soul` vectors are therefore **not**
  used to assert the native; only `soul_endures_recall` vectors are reused, and
  the native escape predicate is tested with exe-shaped direct tests. Residual
  C05 records the need to correct oracle + vectors.
- **U10 side effects**: `SetLevelWinCount` (`0x144e12a30`) clamps negative
  input to 0 and early-returns before any `+0x1a0`/`+0x41a` update when the
  value is unchanged. `AdvanceChallengeRounds` (`0x144e13590`) broadcasts
  `+0x40` only when coins actually change, and across `SetLevelWinCount` +
  `0x144e0d290` broadcasts `+0xb0` exactly once iff `+0x41a` was clear before
  the advance. All 16 advance vectors (including 12 reject paths) and 10
  can-advance vectors pass; direct tests cover negative clamp, unchanged
  early-return, round%10 record flag and pre-set dirty latch.
- **U19 lazy init**: the wrapper refreshes `this+0x370` via `0x144e29da0` on
  first use/stale DemoBuild; the native takes the projected entry list directly
  and models the skip/match/OR-grant loop. Vector entries omit `obj_null` /
  `resolved` (default false/true) and match the exe path; the 4 oracle-only
  `grant_key_item` vectors were not asserted against this native because the
  C++ `grant_key_item` and oracle models differ in scope.
- **U05 RabbitHasMemo value semantics**: exe impl always returns the out-slot
  pointer with `qword[out]` = stored value (0 when missing); the bool wrapper
  at `0x144d926af` returns `qword[out] != 0`. `native_rabbit_has_memo` returns
  `optional<uint64_t>` (nullopt when query key 0, no matching entry, or
  `flag_1c` set), and a stored value 0 stays a present optional 0.

## Changes

- `src/gameplay/search_collection.h`
  - Added `ResolvedMechanic { id, title, status, evidence, residual, rule_ids }`,
    `resolved_mechanics()`, `find_resolved()`.
  - Extended `NativeChallengePlayer` with `current_round` (`+0x26c`),
    `level_win_record_1a0` (`+0x1a0`), `dirty_41a` (`+0x41a`); added
    `NativeSetWinCountOutcome` + `native_set_level_win_count`; extended
    `NativeAdvanceRoundsOutcome` with `coins_before`, `broadcast_40_coins`,
    `set_win_count_changed`, `level_win_record_1a0`, `broadcast_b0_41a`.
  - Added U05 `NativeRabbitMemoEntry` + `native_rabbit_has_memo`.
  - Added U11 `NativeEscapeSpecialSoulEntry`, `native_soul_endures_recall`,
    `native_has_escape_special_soul`, and state/catalog wrappers
    `soul_endures_recall(SearchState)`, `has_escape_special_soul(Catalog, SearchState)`.
  - Added U19 `NativeFamDefeatGrantEntry`, `NativeFamDefeatGrantOutcome`,
    `native_notify_fam_defeated_by_skill_item`, and catalog wrapper
    `notify_fam_defeated_by_skill_item(Catalog, SearchState&, int item_id)`.
- `src/gameplay/search_collection.cpp`
  - `unresolved_mechanics()`: 21 -> 10 residual-only entries (`U01, U02, U05,
    U07, U08, U11, U12, U18, U19, U21`) with accurate residual text/offsets and
    next probes.
  - `resolved_mechanics()`: full 21-slot U01–U21 ledger; 11 `resolved`, 10
    `resolved_with_residual`; entries are prefixed `ResolvedMechanic{` so the
    cleanroom audit's `{"Uxx", "` regex does not count them as unresolved.
  - Implemented the new natives and wrappers; rewrote
    `native_advance_challenge_rounds` with recovered side effects. All
    `rule_ids` in both tables resolve in `evidence_table()` (size stays 33).
- `tests/gameplay/test_search_collection.cpp`
  - `unresolved_mechanics_table` now asserts the 10 residual IDs and that each
    has a matching `resolved_with_residual` ledger entry; asserts
    `resolved_mechanics()` has 21 sequential U01–U21 entries, 11 resolved + 10
    with residual, non-empty fields, evidence rule ids, `find_resolved` bounds,
    U10 title preserved, U17 residual keeps `C03`.
- `tests/gameplay/test_p16_agent17_search_catalog.cpp`
  - Converted the U06/U10/U13/U16/U17 checks from `find_unresolved` (status
    "Resolved by p06") to `find_resolved` with status `"resolved"` and
    evidence/residual checks.
  - Added `DG_TEST(p16_agent49_u05_u10_u11_u19_native_recovery)`: reads
    `p06_search_rules_vectors.json` and asserts 2 U05 `rabbit_has_memo`, 16 U10
    `advance_challenge_rounds` (all side-effect fields + unchanged player on
    rejects), 2 U11 `soul_endures_recall`, 2 U19
    `notify_fam_defeated_by_skill_item` vectors; plus direct native/wrapper
    tests for all four recoveries (clamp/early-return/round%10/dirty latch,
    empty/AND/negative/missing/class/key-zero escape cases, state/catalog
    wrappers, skip cases and catalog projection for U19).
- `reports/helpers/fix06-agent-49.md` (this report).

No original game files, raw dumps, vectors, dossier JSON or other agents'
reports were modified. Working tree changes are limited to the 4 source/test
files above plus this report.

## Verification

All commands run from `C:\dgps4-a49\repo`; out-of-repo build dir
`C:\Users\RDP\AppData\Local\Temp\opencode\build49`; toolchain g++ 14.2.0
(MinGW64), CMake + Ninja, Python 3.12.

- Configure: `cmake -S repo\tests\gameplay -B %TEMP%\opencode\build49 -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release` -> success.
- Build: `cmake --build %TEMP%\opencode\build49 -j 8` -> all targets built (no compile errors/warnings surfaced).
- C++ test executables (all exit 0):
  - `dg_search_collection_tests.exe` -> `Summary: 24/24 tests passed, 0 failed checks` (incl. updated `unresolved_mechanics_table`).
  - `dg_search_p16_agent17_tests.exe` -> `Summary: 4/4 tests passed, 0 failed checks` (the 3 existing tests incl. 98-vector loop + new `p16_agent49_u05_u10_u11_u19_native_recovery`).
  - `dg_search_p06_vectors_tests.exe` -> `5/5 tests passed`.
  - `dg_search_p16_agent46_vectors_tests.exe` -> `8/8 tests passed`.
  - `dg_p16_agent51_search_conformance.exe` -> exit 0.
  - `dg_p16_agent29_search_exe_conformance.exe` -> exit 0.
  - Also ran built search-related targets: `dg_search_p16_agent2_placement_tests` 6/6, `dg_p16_agent39_level_data_tests` 8/8, `dg_p16_owner_recovered_placement_integration` 3/3, `dg_p16_agent53_count_drinks_tests` 4/4, `dg_p16_agent53_count_drinks_conformance` exit 0.
- Python test suites (all exit 0 except noted pre-existing failure):
  - `python tests\gameplay\test_p06_search_rules.py` -> `Ran 41 tests ... OK`.
  - `python tests\gameplay\test_p16_agent57_cleanroom_audit.py` -> `Ran 17 tests ... OK (skipped=1)` (skipped test is the pinned-baseline hash check that skips after owner/helper merges; dynamic checks run).
  - `python tests\gameplay\test_p16_agent51_search_conformance.py` -> `Ran 8 tests ... OK`.
  - `python tests\gameplay\test_p16_agent29_search_conformance.py` -> `Ran 11 tests ... OK`.
  - `python tests\gameplay\test_p16_agent53_count_drinks_conformance.py` -> `Ran 8 tests ... OK`.
  - `python tests\gameplay\test_p16_agent52_generated_data_literals.py` -> **pre-existing failure on base `a520f1f1`**, unrelated to this change: 3 assertions expect `files=6` while the audit reports `PASS files=7 raw_literals=14 ... violations=0` (base tree already has 7 `src/gameplay/*_data.inc`, confirmed with `git ls-tree a520f1f1 src/gameplay/`).
- Exe probes (all exit 0, exact exe sha256 `9c657b78...`):
  - `python tools\rev\p06_search_rules_probe.py --check` -> `checks 128/128 passed; failed=0`.
  - `python tools\rev\p16_agent28_search_provenance_probe.py --check` -> `checks 81/81 passed; failed=0`.
  - `python tools\rev\p16_agent52_input_modifier_probe.py --check` -> `checks 174/174 passed; failed=0`.
  - `python tools\gameplay\p06_agent50_conformance.py --check` -> `PASS 10 recovered-host conformance checks`, `PASS 12 host-source anchors`, `PASS 40/40` native vectors, `failures=0`.
- Cleanroom audit: `python tools\gameplay\p16_agent57_cleanroom_audit.py --diff` ->
  `findings baseline=231 current=209; anchors removed/resolved=115; moved=75; new=0`.
  `unresolved_table` findings for `src/gameplay/search_collection.cpp` = 10
  (was 21); the 21-entry `resolved_mechanics()` table produces no new findings
  because each line starts with `ResolvedMechanic{`.
- Disassembly verification: capstone/pefile against the original exe directly
  confirmed `HasKeyItem 0x144e2e7e0` scans only `+0xc8/+0xd0`,
  `IsSoulAcquired 0x144e2ea20` clamps negatives via `cmovs` and tests `>0`, and
  `NotifyFamDefeatedBySkillItem 0x144e2f37c` compares `qword[obj+0x80]` to 0.
  These corrected two wording mistakes in the ledger before commit.

## Handoff / Next steps

- Owner agent-28: merge/cherry-pick this helper commit. `resolved_mechanics()`
  / `find_resolved()` is a new module API; if another helper added a different
  reclassification convention, keep one ledger and preserve the 21 U-ids, the
  11/10 resolved split, and the cleanroom regex constraint (`ResolvedMechanic{`
  prefix).
- Residual blockers to hand to follow-up work (all kept in
  `unresolved_mechanics()` with exact probes):
  - U11/C05 + oracle: correct `tools/gameplay/p06_search_rules_oracle.py`
    `has_escape_special_soul` and its 3 vectors to the exe AND-loop/one-key
    model; then disassemble battle/drink consumers of SelfDestructUseCount,
    EscapeSpecialSouls and CheckSkillItem.
  - U10: none open; if runtime wiring needs the broadcast listeners, hook
    `+0x40` coins and `+0xb0` dirty events to the runtime.
  - U05/C04: trace `sm+0x200` entry population (`0x144e1a340` callers) and
    repeat `CS_Search_Rabbit` interaction.
  - U19/C08: verify cooked class property definitions for SkillItemID/KeyItemID
    and trace `DA_SkillItemV2_0009` -> `0x144d24ba0`; add battle-flow vectors.
  - U01/C12, U02/C09, U07/C01, U08/C10, U12/C14, U18/C06, U21/C07 remain as
    documented in the residual table.
- Pre-existing `test_p16_agent52_generated_data_literals.py` `files=6` vs 7
  mismatch should be fixed by its owner (expected constant outdated after the
  7th `_data.inc` landed); it is not caused by this branch.
- No PS4 console/hardware claim is made here; this is host-side recovery and
  C++/exe verification only.
