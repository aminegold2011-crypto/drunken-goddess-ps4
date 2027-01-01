# Search-mode / collection runtime adapter (r18)

`src/gameplay/search_runtime.{h,cpp}` (`dg_search_runtime` / alias
`dg::gameplay::search_runtime`) is the integration layer between the
dependency-free g03 rules (`dg_search_collection`, see
[`search_mode.md`](search_mode.md)) and the r04/r28 save payloads
(`dg::save::ProfileSave` with embedded `SearchState`). It is **not** the session
controller (r15 owns input/UI/script dispatch) and performs no file I/O.

## Responsibilities

- Assignment generation and validation for
  `BCS_SearchSavedSoulAssignment` / `BCS_SearchSavedRabbitAssignment` lists:
  soul placement runs the recovered native `DrawSearchAssignments` pipeline
  through the `search_native_placement` bridge; rabbit assignment generation has
  no recovered native builder (p06 U05 covers reward/memo gating only) and uses
  an explicitly labelled host fallback builder.
- `import_profile` / `export_profile` / `export_into` mapping between
  `ProfileSave` and the g03 `SearchState` + adapter-owned save fields.
- Thin flow wrappers around every g03 command used by a session, appending
  emitted `SearchEvent`s to a replay log (FNV hash via `event_log_hash()`).
- Synchronous `on_event` observer and an explicit `persist()` checkpoint hook.

## Soul assignment placement (recovered native DrawSearchAssignments; B02 closed)

`build_soul_assignments(catalog, state[, policy])` builds a recovered
`search_placement::CatalogDrawContext` via `make_recovered_draw_context` and
calls `search_placement::place_catalog_souls`, which runs the recovered native
`DrawSearchAssignments` body (`0x144e2c080`, p06 U02/U03) over the cooked
catalog. Mapping cooked `BCS_GameLevelDataAsset` fields (+0x58 `SoulDropCount`,
+0x5c `UniqueSoulDrawRate`, +0x60/+0x68 `SoulSpotCandidates`) and the
`EBCS_SearchModeInteractPointID` enum table onto catalog spot/soul ids is
provided by `gameplay/search_native_placement.{h,cpp}` with the recovered exe
enum map and cooked level CDO defaults (`3 / 80 / {8,7,3,9}` for all five
shipped levels; p16 agent-2 / agent-39 evidence; B02 resolved).

`make_recovered_draw_context` maps `SearchState` -> native context:

| Context field | Source |
| --- | --- |
| `level` | `state.game_level` (clamped 1..5) |
| `phase` | `state.level_win_count` (native `progress+0x274 CurrentLevelWinCount`) |
| `final_level_flag` / `is_challenge_mode` | same-named `SearchState` flags |
| `progress_present` | `true` (runtime state always carries progress context) |
| `flag_satisfied` | `state.final_flag_satisfied` |
| `unlocked_drinks` | catalog `DrinkDef` elements for ids in `state.unlocked_drinks` (catalog `enabled`/`is_special`/`draw_only_by_transform`; unknown ids skipped) |
| `acquired_soul_counts` | `state.acquired_soul_count(soul_id)` for catalog souls with count != 0 |
| `seed_state` | low 32 bits of `policy.soul_seed` (`AssignmentPolicy.soul_seed`, default `0x5245475231380001` -> `0x31380001`) |
| `param3_byte` | `0` when `state.last_result == SearchResult::Lose`, else `1` (recovered mode matrix p06 U02: `0` = Lose pool/pass 1 only, nonzero = Win/normal pass 1+2; idle `None` uses the normal pool). Provenance: fresh-result builds pass native `bIsWon` via `ByWin/ByLose` -> `0x144e175b0` -> `0x144e2e4e0` -> `0x144e2a3f0` -> `0x144e2c080`; the resumed-save branch (`sm+0x1f0 != 0`) calls `0x144e357c0` and skips rebuild (agent-28 probe) |
| `spot_by_enum` | recovered exe `EBCS_SearchModeInteractPointID` table (29 mapped actor bytes; unmapped bytes omitted, never invented) |
| `level_data` | cooked `BCS_GameLevelDataAsset` CDO defaults `3 / 80 / {8,7,3,9}` |

Resulting recovered placement behavior:

- Guaranteed fixed-spot souls without explicit `AppearOn` (`SOULS_SPECIAL_GOLD01`
  when level 2 + phase >= 3; `SOULS_SPECIAL_SILVER01` when level 1 + phase >= 3)
  are emitted at their fixed spot `WallMirror` only when the recovered
  eligibility predicate `0x144e2f600` accepts them; they consume no draw RNG and
  are independent of the Win/Lose mode byte.
- Native pass 1 emits `AppearOn=Lose` souls (`ICE01..03`, all fixed to
  `ToiletMirror`) when `param3 == 0` (Lose).
- Native pass 2 emits `SoulDropCount` (3) weighted Unique souls over the
  cooked level candidate bytes `{8,7,3,9}` -> real spots `PaintingLeft`,
  `PaintingRight`, `Gramophone`, `Armor` (recovered 32-bit `NativeLcg32` state
  initialized from `seed_state`; no host spot policy).
- Presentation order is recovered: guaranteed fixed assignments in catalog
  order first, then native draw records in native record order; only resolved
  assignments are returned, unmapped native records are dropped and never
  guessed. `validate_soul_assignments` accepts the recovered output (default
  state yields 3 drawn Unique assignments; `WallMirror`/`ToiletMirror` are
  empty; level 1 phase 3 Win yields `SILVER01` + 3 draws; level 2 phase 3 Win
  yields `GOLD01` + 3 draws; Lose yields `ICE01..03` at `ToiletMirror`).

`AssignmentPolicy` seeds and fallbacks:

| Item | Value |
| --- | --- |
| `soul_seed` | `0x5245475231380001` (native `DrawSearchAssignments` LCG state, low 32 bits) |
| `rabbit_seed` | `0x5242425431380001` (host fallback rabbit builder only) |
| `draw_seed` | `0x4452415731380001` (legacy host `draw_souls()` diagnostic only; reset on import; no runtime flow calls `draw_souls()`) |
| Rabbits (explicit host builder) | 8 rabbit spots in catalog order, `Memo*` tips shuffled with `NativeLcg32` without replacement, fresh `face_down = true` (= native `bFound = false`); native rabbit assignment/layout generation is not recovered (p06 U05 recovers reward/memo gating + `RabbitHasMemo` lookup 0x144d92640 -> 0x144e1a340, not the placement generator) |

These fixed seeds give replayable layout sequences. Native
`BuildSearchAssignments` (`0x144e2a3f0`) seeds its LCG pair from one CRT
`rand()` result. C09 process seeding is recovered in `native_seed_init`
(`0x1444679b0`): default mode is `srand(low32(QPC1))` with float-stream state
`low32(QPC2)`, and the deterministic/FixedSeed branch is statically proven
`srand(0)` / state `0` (`r15d` must-zero). Exact process-wide CRT `rand()`
call order and whether packaged config enables the fixed branch remain
residual, so the runtime passes `soul_seed` directly as the native LCG state
and does not claim to reproduce original process seeding.

`validate_soul_assignments` enforces: known reward spot (not rabbit), known
soul, unique soul id, fixed-spot souls only at a listed fixed spot, unique
non-fixed spots, count <= `kMaxAssignments`. `validate_rabbit_assignments`
enforces: known rabbit spot, unique spot, known `Memo*` tip, unique memo,
count <= `kMaxAssignments`.

On import, assignment handling runs after state, acquired soul counts and
unlocked drinks are populated, so regeneration uses the authoritative recovered
placement context (level, phase, owned drinks, acquired counts, Win/Lose mode).
An empty or invalid soul/rabbit assignment list is regenerated and reported via
`ImportReport`; valid persisted lists are preserved untouched (including
`face_down` / visited flags). `regenerate_assignments()` likewise consumes the
current state.

## Save-field mapping

`import_profile` first runs `dg::save::sanitize_profile_save`, snapshots the
sanitized profile as the pass-through base, then resets g03 state from
`make_initial_state` (level seeded to 1, initial drinks `{10, 20}`).

| `ProfileSave` field | Import (save -> runtime) | Export (runtime -> save) |
| --- | --- | --- |
| `gameLevel` | clamped 1..5; out-of-range/missing reported | `state.game_level` |
| `clearRoundIndex` | clamped to current level round count - 1 | `state.current_round_index` |
| `levelWinCount` | `state.level_win_count` | `state.level_win_count` |
| `coins` | clamped 0..1e9 | clamped 0..1e9 |
| `unlockedDrinkIDs` | union of catalog `{10, 20}` and persisted numeric ids; non-numeric tokens dropped+reported | sorted unique decimal ids from `state.unlocked_drinks` |
| `skillItemRanks` | numeric key -> `(skill_id, rank)` pairs (rank 0 skipped); non-numeric keys dropped+reported | pairs with rank > 0, keyed by decimal skill id |
| `achievedEndingIDs` | numeric ids, sorted unique; non-numeric dropped+reported | sorted unique decimal ids |
| `acquiredTipIDs` / `seenPaintingIDs` | interned unique views in g03 state | deduplicated ordered strings from g03 |
| `ownedKeyItemIDs` / `everAcquiredKeyItemIDs` | interned unique views; owned keys merged into ever (+report count) | deduplicated ordered strings from g03 |
| `acquiredSoulCounts` / `recentAcquiredSoulIDs` / `pendingNextRoundSoulIDs` | authoritative on `SearchState` (`acquired_soul_counts`, `recent_acquired_soul_ids` old->new with duplicates kept, `pending_next_round_soul_ids`); owned/ever soul views derive from `count > 0` only (recent list never confers ownership); recent list capped at native 5 (excess dropped from the old end + reported via `recent_soul_ids_truncated`) | written from `SearchState`; `acquired_soul_counts` keeps sparse unknown/zero/negative ids verbatim (defensive `kMaxCounter` bound) |
| `eachRoundWinCounts` | kept as adapter map | `record_level_win()` increments decimal `current_round_index` key for known levels |
| `hasAcquiredRabbitMemo` | adapter flag | set when `resolve_rabbit` shows a memo; else preserved from import |
| `famRoomMorningTalkPending` | `state.fam_room_morning_talk` | `state.fam_room_morning_talk` (cleared when morning exit event runs) |
| `famInRoom` | `state.fam_in_room` | `state.fam_in_room` |
| `search.inProgress` | `search_active` (`suspended_search=false`) | `search_active || suspended_search` |
| `search.win` | `is_won`; `last_result` = Win if win; else Lose when `inProgress`; else `None` (adapter mapping; save schema has no None state) | `state.is_won` |
| `search.playerAlcohol` / `famAlcohol` | finite clamped doubles 0..1e9 | adapter values |
| `search.remainingSearchCount` / `maxSearchCount` | fresh decided on raw profile values (both 0 -> seed max from catalog, default 4); max 0 -> 4; remaining kept as raw signed int32 (native `sm+0x78` may be negative after reduce), defensive `kMaxCounter` bound only | adapter values (`remaining_search_count_`, `max_search_count_`) |
| `search.lockDrink` | copied (sanitized) | adapter value |
| `search.resetGlassLocation` | copied | adapter value |
| `search.soulAssignments` | validated or regenerated via recovered native placement from authoritative state | adapter list |
| `search.rabbitSpotName` | validated rabbit spot else cleared+reported | last resolved rabbit spot |
| `search.rabbitFound` | adapter flag; `rabbit_found && rabbitSpotName` also marks visited | set on any `resolve_rabbit` success |
| `search.rabbitAssignments` | validated or regenerated; `face_down=false` marks visited (inverse of native `bFound=true`) | adapter list; `face_down=false` on resolved rabbit (native `bFound=true`) |
| `search.famRoomDocumentsRead` | adapter flag | set on choice 1 (read) |
| `search.barDrinkUsed` | `state.bar_drink_used` | `state.bar_drink_used` |
| Pass-through (`lastSavedTime`, `currentSkillItemIDs`, `endingIDsReachedThisRun`, `readTipIDs`, help flags, `hasPressedChallengeButton`, `oneNightCount`, `playerLevel`, `totalXP`, `runAlcoholConsumed`, `seenSkillRanks`, `hasWonAgainstFam`, `barDrinkBonusPending`) | preserved in `base_profile_` | `export_profile()` retains; `export_into(out)` leaves `out`'s values untouched |

Native-owned key export writes `ownedKeyItemIDs` as owned keys minus the
transient `KeyItemsReturnedThisWin` list (native `+0xe8`, per-win, not
persisted). The recovered counter helpers `update_alcohol_search_count`
(`OnUpdateAlcohol` 0x144e20da0), `reduce_search_count` (0x144e1b8d0; consumes
the transient `skipNextSearchCostReduction` `sm+0x159` and allows 0 -> -1),
`clear_search_count` (0x144e1a020) and `can_resume_from_save` (0x144e181a0)
wrap the native entry points in `search_collection.cpp`.

## r15 hook contract (narrow)

```cpp
struct RuntimeHooks {
  using PersistProfileFn = std::function<bool(const dg::save::ProfileSave&)>;
  using EventObserverFn = std::function<void(const search::SearchEvent&)>;
  PersistProfileFn persist_profile;
  EventObserverFn on_event;
};
```

- `persist_profile` is called **only** by `SearchRuntime::persist()` with
  `export_profile()`. Command/query wrappers never save implicitly, so r15 owns
  checkpoints and cannot re-enter persistence from an event callback. r15
  typically wires it to `PersistenceService::save_profile()` or
  `update_profile([&](ProfileSave& s){ runtime.export_into(s); return true; })`.
- `on_event` is invoked synchronously for each event appended to `event_log()`
  after a command wrapper. It must not call back into the runtime.
- `set_persist_callback()` replaces only the persist hook; `set_runtime_hooks()`
  replaces both; `set_rule_hooks()` forwards g03 `RuleHooks`
  (`level_script_approved`, `rabbit_has_memo`, `soul_draw_weight`, `can_resume_search`, ...).
- r15 calls the flow wrappers (`continue_search`, `start_search_from_lose/win`,
  `execute_interaction`, `resolve_*`, `advance_level`, `record_level_win`, ...)
  and queries (`evaluate_spot`, `evaluate_soul`, `completion`, `progress`,
  `check_level_advance`, `fam_talk_choices`, `assigned_souls_at`).

`SearchRuntime` is non-copyable/non-movable because g03 `SearchState` holds
`string_view`s into adapter-owned stable storage; clone via
`export_profile()` + `import_profile()`.

## Events and verification

Every g03 flow wrapper appends events to `event_log()`; `event_log_hash()`
equals `search::hash_event_log(event_log())` and
`describe_event_log()` formats the trace. `tests/gameplay/test_search_runtime.cpp`
(`dg_search_runtime_tests`, CTest `gameplay.search_runtime`) has 13 deterministic
host tests covering the recovered assignment builders/validators, default
seeding, rich import/export + JSON roundtrip, clamping/regeneration, setters and
soul history, recovered counter/alcohol/resume wrappers, session and soul flows,
interaction/rabbit/fam-room/bar flows, level progression, hooks/event log, and
an r28 `PersistenceService` roundtrip/`update_profile` test (guarded by
`DG_R18_HAVE_PERSISTENCE`). The additive parity suite
`tests/gameplay/test_p16_agent28_search_runtime_rebind.cpp`
(`dg_search_p16_agent28_rebind_tests`, CTest
`gameplay.search_p16_agent28_rebind`) has 5 tests covering runtime vs direct
recovered placement parity (pinned outputs, Win/Lose pools, seed low32),
context field mapping and recovered enum/CDO defaults, Gold/Silver eligibility
gates, authoritative-state regeneration of invalid saved assignments, and
dropping unmapped native records without invention.

## Known discrepancies and unknowns

- Native `BCS_SearchSaveState` has 12 direct UPROPERTYs; `LockDrink` /
  `bResetGlassLocation` are r04 opaque additions not present natively.
- Native soul assignment field is `SpotName` (r04 JSON key `spotID`); native
  rabbit bool is `bFound` (discovered); r04 stores the inverse `bFaceDown`, so
  the adapter maps `face_down = !bFound` (fresh `true`, resolved `false`).
- Native player/fam alcohol are int32 (r04 stores doubles); payload doubles are
  preserved while the native counter formulas truncate to int32.
- b20 has no `OwnedSouls` / `EverAcquiredSouls` save token; ownership derives
  from `acquiredSoulCounts > 0` only (the recent list never confers ownership).
- Native owned-key export strips `KeyItemsReturnedThisWin` (`+0xe8`).
- Native `sm+0x78` is a signed int32 with no lower clamp (0 -> -1); r04 JSON
  sanitization clamps negative counters to 0 on load.
- `skipNextSearchCostReduction` (`sm+0x159`) is transient and cleared on import.
- Native `BuildSearchAssignments`/`DrawSearchAssignments` bodies are recovered
  and vector-verified in `search_collection.cpp`; soul assignment placement is
  rebound to the recovered native pipeline via `search_native_placement`
  (B02 closed by agent-2/agent-39). `draw_souls()` and `build_soul_draw_pool()`
  remain legacy host-only diagnostics (explicitly labelled in the header/source);
  no runtime assignment flow calls them. Rabbit assignment generation is an
  explicitly labelled host fallback because p06 U05 recovered only reward/memo
  gating, not native rabbit layout generation; the runtime passes `soul_seed`
  directly as the native LCG state (process-wide CRT `rand()` call order
  residual, C09).
- Challenge-eligible-souls gate (C02/B01, `0x144e2f600` + `0x144dcdac0`) and
  FixedSeed seeding (C09, `0x1444679b0`/`0x14132d4e0`/`0x1411a4070`) are
  implemented by agent-46 in `search_collection.{h,cpp}` (`native_soul_eligibility`,
  `native_count_unique_special_drinks`, `native_seed_init`,
  `native_guarded_run_seed`, `native_float_stream_fraction`, `native_crt_rand`);
  agent-28's static probe independently proves the fixed branch source `r15d`
  is zero on every path (`srand(0)`, state `0`), matching `native_seed_init`.
  Remaining g03 items are tracked in `g03.md` / `search_mode.md` and
  `RuleHooks` defaults are unchanged. Residual C09 limit: exact process-wide
  CRT `rand()` call order and packaged-config FixedSeed activation are not
  captured; callers pass the observed `crt_rand_value`.
- `clearRoundIndex` clamp policy, `rabbit_has_memo` default `false`,
  search-count seeding (`{0,0} -> {4,4}`) and
  `not in progress && win == false -> last_result = None` are adapter
  mappings/policies documented in the r18 handoff (the save schema has no
  `None` state encoding).

## Original capture evidence (p89)

`tools/gameplay/p16_agent20_p89_search_trace.py` pins and extracts the
search-mode windows of the two original-build capture transcriptions delivered
on `origin/agent-34/p89` (curated WARP screenshots + `SendInput` trace):

| Capture | Source golden (p89) | SHA-256 / bytes / records | Search window |
| --- | --- | --- | --- |
| `p02.full_flow` | `tools/parity/goldens/originals/p02/p02.full_flow.jsonl` | `703e81912ecdd89f0ec3b40d59951b27e9955c4edac665a859d1e91dc40cf1a5` / 27,434 / 178 | state 162 (`menu -> search`, raw `explore_w3`, tick 3350537) through `search_bar_choose5` (tick 3532767), 15 records (4 screenshots, 1 key input, 9 mouse events) |
| `p49.late_flow` | `tools/parity/goldens/originals/p49/p49.late_flow.jsonl` | `48f97e1d5fc74409dcec77f585befcf23394ae3d072e70a4501e83822e18b745` / 17,896 / 106 | state 16 (`bar_round -> search`, raw `talk_dialogue_bottom`, tick 433476) through state 22 (`search -> bar_round`, raw `challenge_intro_table`, tick 575528), 8 records (4 screenshots, 2 mouse events) |

The committed fixture `analysis/gameplay/p16_agent20_p89_search_trace.json`
(SHA-256 `bd776dbeab1d4fe978495a2ff87744200ea091db5c6175d47f7b816b339f674f`)
stores the pinned source metadata, normalized windows, pre-entry/exit
follow-through records, and two derived `dg-parity-trace-v1` slices validated
with `tools/parity/schema.py` (`p02_full_flow_search_window` SHA-256
`8e305a5706f5278bb786bab0b7a34ebb23ad383495908bf82271aabd175f85f9`;
`p49_late_flow_search_window` SHA-256
`271249250c49a37b68a383a8fcc65402de1fb900dc327a4dad487e0fa36b5e1a`).
It also cross-checks the visible capture text against pinned cooked
localization tables: `BAR_F_NEXTBATTLE_PHASE000_030` = `Bottoms up.`
(partial `Bottom` on `search_talk_menu`), the three-option normal-mode menu
`SYS_05BTN_CHO_000/_010/_020` = `Challenge Femme` / `Continue Exploring` /
`One Drink, One Chat` (matching `build_fam_talk_choices` order),
`BAR_F_NEXTBATTLE_PHASE000_080` (`Hurry, let's do it. Hearts racing, ...`), and
`BATTLE_D-HIGH_PHASE000_030` = `That's the stuff!`.

These goldens are UI-transition transcriptions: they carry no search-rule
event log, RNG draw, soul assignment or memory state, and the p89 port replay
on that branch reached only boot/title with a null renderer, so this is
original UI-flow and visible-text evidence only, not rule-level or
port-vs-original parity. Rule behavior remains backed by the recovered
p06/p16 exe evidence and host tests. Verify with
`python tools/gameplay/p16_agent20_p89_search_trace.py --check` and
`python -m unittest tests.gameplay.test_p16_agent20_p89_search_trace` (the
optional re-extraction test runs when the p89 originals are present via
`--goldens` / `P16_P89_GOLDENS`).
