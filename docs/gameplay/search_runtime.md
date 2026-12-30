# Search-mode / collection runtime adapter (r18)

`src/gameplay/search_runtime.{h,cpp}` (`dg_search_runtime` / alias
`dg::gameplay::search_runtime`) is the integration layer between the
dependency-free g03 rules (`dg_search_collection`, see
[`search_mode.md`](search_mode.md)) and the r04/r28 save payloads
(`dg::save::ProfileSave` with embedded `SearchState`). It is **not** the session
controller (r15 owns input/UI/script dispatch) and performs no file I/O.

## Responsibilities

- Deterministic host-policy generation and validation of
  `BCS_SearchSavedSoulAssignment` / `BCS_SearchSavedRabbitAssignment` lists.
- `import_profile` / `export_profile` / `export_into` mapping between
  `ProfileSave` and the g03 `SearchState` + adapter-owned save fields.
- Thin flow wrappers around every g03 command used by a session, appending
  emitted `SearchEvent`s to a replay log (FNV hash via `event_log_hash()`).
- Synchronous `on_event` observer and an explicit `persist()` checkpoint hook.

## Deterministic assignment policy (recovered NativeLcg32; host placement mapping)

The recovered native `NativeLcg32` (32-bit LCG `state = state * 0x0BB38435 +
0x3619636B`, `index(bound)` from the low bits; p06 U02/D01) drives deterministic
Fisher-Yates shuffles for assignment generation; only the low 32 bits of each
seed are used. The native `DrawSearchAssignments`/`BuildSearchAssignments` rule
bodies live in `src/gameplay/search_collection.{h,cpp}`
(`native_draw_search_assignments` / `native_build_search_assignments`, 40/40
shipping-exe vectors in `dg_search_p06_vectors_tests`) and are cross-checked by
`tools/gameplay/p06_agent50_conformance.py`. Mapping cooked `GameLevelDef`
placement fields (+0x58/+0x5c/+0x60/+0x68) onto catalog spot/soul ids remains
blocker B02, so the adapter's catalog-to-spot placement below is an explicitly
labelled host mapping:

| Item | Value |
| --- | --- |
| `soul_seed` | `0x5245475231380001` |
| `rabbit_seed` | `0x5242425431380001` |
| `draw_seed` | `0x4452415731380001` (reset on every `import_profile`) |
| Fixed-spot souls | all catalog souls with `fixed_spots`, at their fixed spot, catalog order (default: `GOLD01`+`SILVER01` on `WallMirror`; `ICE01..03` on `ToiletMirror`) |
| Plain placement spots | default catalog order: `Gramophone`, `GramophoneBox`, `PaintingRight`, `PaintingLeft`, `Armor`, `CounterShelf`, `FamWallet` (reward actors, enabled, outside the Fam room, no serialized interaction script, not fixed-spot targets) |
| Non-fixed souls | `draw_weight > 0` non-fixed souls, `NativeLcg32` Fisher-Yates shuffle, one unique soul per plain spot in spot order (7 by default) |
| Rabbits | 8 rabbit spots in catalog order, `Memo*` tips shuffled with `NativeLcg32` without replacement, fresh `face_down = true` (= native `bFound = false`) |

These fixed seeds give replayable host layout sequences; the original process
seed comes from QPC/CRT `srand` (p06 D01), so replaying original saved layouts
further depends on the FixedSeed source (blocker B03).

`validate_soul_assignments` enforces: known reward spot (not rabbit), known
soul, unique soul id, fixed-spot souls only at a listed fixed spot, unique
non-fixed spots, count <= `kMaxAssignments`. `validate_rabbit_assignments`
enforces: known rabbit spot, unique spot, known `Memo*` tip, unique memo,
count <= `kMaxAssignments`.

On import, an empty or invalid assignment list is regenerated and reported via
`ImportReport`; valid persisted lists are preserved untouched (including
`face_down` / visited flags).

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
| `search.win` | `is_won`; `last_result` = Win if win; else Lose when `inProgress`; else `None` (host policy) | `state.is_won` |
| `search.playerAlcohol` / `famAlcohol` | finite clamped doubles 0..1e9 | adapter values |
| `search.remainingSearchCount` / `maxSearchCount` | fresh decided on raw profile values (both 0 -> seed max from catalog, default 4); max 0 -> 4; remaining kept as raw signed int32 (native `sm+0x78` may be negative after reduce), defensive `kMaxCounter` bound only | adapter values (`remaining_search_count_`, `max_search_count_`) |
| `search.lockDrink` | copied (sanitized) | adapter value |
| `search.resetGlassLocation` | copied | adapter value |
| `search.soulAssignments` | validated or regenerated | adapter list |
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
host tests covering the assignment policy/validators, default seeding, rich
import/export + JSON roundtrip, clamping/regeneration, setters and soul history,
recovered counter/alcohol/resume wrappers, session and soul flows,
interaction/rabbit/fam-room/bar flows, level progression, hooks/event log, and
an r28 `PersistenceService` roundtrip/`update_profile` test (guarded by
`DG_R18_HAVE_PERSISTENCE`).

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
  and vector-verified in `search_collection.cpp`; catalog-to-spot placement
  from cooked `GameLevelDef` fields is blocker B02, so the adapter keeps the
  host mapping above with the recovered `NativeLcg32` RNG. `draw_souls()`
  remains the legacy weighted soul-pool sampler, not the native spot draw.
- Challenge-eligible-souls gate (C02/B01, `0x144e2f600` + `0x144dcdac0`) and
  FixedSeed source (C09/B03, `0x1444679b0`/`0x14132d4e0`/`0x1411a4070`) are
  implemented by agent-46 in `search_collection.{h,cpp}` (`native_soul_eligibility`,
  `native_count_unique_special_drinks`, `native_seed_init`,
  `native_guarded_run_seed`, `native_float_stream_fraction`, `native_crt_rand`);
  remaining g03 items are tracked in `g03.md` / `search_mode.md` and `RuleHooks`
  defaults are unchanged. Residual C09 limit: exact process-wide CRT `rand()`
  call order is not captured; callers pass the observed `crt_rand_value`.
- `clearRoundIndex` clamp policy, `rabbit_has_memo` default `false`,
  search-count seeding (`{0,0} -> {4,4}`) and
  `not in progress && win == false -> last_result = None` are host policies.
