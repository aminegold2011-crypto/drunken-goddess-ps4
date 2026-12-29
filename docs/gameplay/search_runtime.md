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

## Deterministic assignment policy (host policy)

The native `BuildSearchAssignments` body is not decompiled (b20), so the
adapter uses a clearly labelled host policy built on g03 `DeterministicRng`
(SplitMix64):

| Item | Value |
| --- | --- |
| `soul_seed` | `0x5245475231380001` |
| `rabbit_seed` | `0x5242425431380001` |
| `draw_seed` | `0x4452415731380001` (reset on every `import_profile`) |
| Fixed-spot souls | all catalog souls with `fixed_spots`, at their fixed spot, catalog order (default: `GOLD01`+`SILVER01` on `WallMirror`; `ICE01..03` on `ToiletMirror`) |
| Plain placement spots | default catalog order: `Gramophone`, `GramophoneBox`, `PaintingRight`, `PaintingLeft`, `Armor`, `CounterShelf`, `FamWallet` (reward actors, enabled, outside the Fam room, no serialized interaction script, not fixed-spot targets) |
| Non-fixed souls | `draw_weight > 0` non-fixed souls, deterministic Fisher-Yates shuffle, one unique soul per plain spot in spot order (7 by default) |
| Rabbits | 8 rabbit spots in catalog order, `Memo*` tips shuffled deterministically without replacement, fresh `face_down = true` |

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
| `acquiredSoulCounts` / `recentAcquiredSoulIDs` | kept as maps/list; owned/ever souls derived as `count > 0 || in recent list` | adapter maps/list updated on successful acquire/collect (`recent` newest-first, unique, capped by `RuntimeOptions::recent_soul_history_limit` = 16) |
| `eachRoundWinCounts` | kept as adapter map | `record_level_win()` increments decimal `current_round_index` key for known levels |
| `hasAcquiredRabbitMemo` | adapter flag | set when `resolve_rabbit` shows a memo; else preserved from import |
| `famRoomMorningTalkPending` | `state.fam_room_morning_talk` | `state.fam_room_morning_talk` (cleared when morning exit event runs) |
| `famInRoom` | `state.fam_in_room` | `state.fam_in_room` |
| `search.inProgress` | `search_active` (`suspended_search=false`) | `search_active || suspended_search` |
| `search.win` | `is_won`; `last_result` = Win if win; else Lose when `inProgress`; else `None` (host policy) | `state.is_won` |
| `search.playerAlcohol` / `famAlcohol` | finite clamped doubles 0..1e9 | adapter values |
| `search.remainingSearchCount` / `maxSearchCount` | both 0 -> seed max 4; max 0 -> 4; remaining clamped to max | adapter values |
| `search.lockDrink` | copied (sanitized) | adapter value |
| `search.resetGlassLocation` | copied | adapter value |
| `search.soulAssignments` | validated or regenerated | adapter list |
| `search.rabbitSpotName` | validated rabbit spot else cleared+reported | last resolved rabbit spot |
| `search.rabbitFound` | adapter flag; `rabbit_found && rabbitSpotName` also marks visited | set on any `resolve_rabbit` success |
| `search.rabbitAssignments` | validated or regenerated; `face_down=false` marks visited (host policy) | adapter list; `face_down=false` on resolved rabbit |
| `search.famRoomDocumentsRead` | adapter flag | set on choice 1 (read) |
| `search.barDrinkUsed` | `state.bar_drink_used` | `state.bar_drink_used` |
| Pass-through (`lastSavedTime`, `currentSkillItemIDs`, `endingIDsReachedThisRun`, `readTipIDs`, `pendingNextRoundSoulIDs`, help flags, `hasPressedChallengeButton`, `oneNightCount`, `playerLevel`, `totalXP`, `runAlcoholConsumed`, `seenSkillRanks`, `hasWonAgainstFam`, `barDrinkBonusPending`) | preserved in `base_profile_` | `export_profile()` retains; `export_into(out)` leaves `out`'s values untouched |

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
(`dg_search_runtime_tests`, CTest `gameplay.search_runtime`) has 11 deterministic
host tests covering the assignment policy/validators, default seeding, rich
import/export + JSON roundtrip, clamping/regeneration, setters and soul history,
session and soul flows, interaction/rabbit/fam-room/bar flows, level
progression, hooks/event log, and an r28 `PersistenceService`
roundtrip/`update_profile` test (guarded by `DG_R18_HAVE_PERSISTENCE`).

## Known discrepancies and unknowns

- Native `BCS_SearchSaveState` has 12 direct UPROPERTYs; `LockDrink` /
  `bResetGlassLocation` are r04 opaque additions not present natively.
- Native soul assignment field is `SpotName` (r04 JSON key `spotID`); native
  rabbit bool is `bFound` (r04 field is `bFaceDown`).
- Native player/fam alcohol are int32 (r04 stores doubles).
- b20 has no `OwnedSouls` / `EverAcquiredSouls` save token; ownership is derived
  from `acquiredSoulCounts` and `recentAcquiredSoulIDs`.
- Native `BuildSearchAssignments` RNG/behavior is not decompiled; the
  SplitMix64 seeded policy above is a host policy and will not match original
  saves.
- `clearRoundIndex` clamp policy, `face_down == false` visited semantics,
  `rabbit_has_memo` default `false`, search-count seeding (`{0,0} -> {4,4}`),
  and `not in progress && win == false -> last_result = None` are host policies.
- g03 U01-U21 unresolved mechanics remain as documented in `g03.md` and
  `search_mode.md`; this adapter forwards `RuleHooks` without changing defaults.
