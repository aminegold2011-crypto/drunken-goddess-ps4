// Drunken Goddess Reflux PS4 port - search-mode / collection runtime adapter
// (task r18).
//
// Bridges the dependency-free g03 search/collection rules
// (gameplay/search_collection.h, target dg_search_collection) with the r04/r28
// persistence payloads (dg/save/gameplay.hpp ProfileSave + embedded SearchState)
// and exposes a narrow command/query surface for the r15 gameplay session
// controller.
//
// Responsibilities:
//   * deterministic soul/rabbit assignment generation and validation for
//     BCS_SearchSavedSoulAssignment / BCS_SearchSavedRabbitAssignment. Soul
//     placement is the recovered native DrawSearchAssignments pipeline
//     (p06 U02/U03, 0x144e2c080 / 0x144e2a3f0) through the B02 bridge
//     (gameplay/search_native_placement.h) with the recovered
//     EBCS_SearchModeInteractPointID map and cooked BCS_GameLevelDataAsset
//     draw defaults (p16 agent-2/agent-39: 3 / 80 / {8,7,3,9}); rabbit
//     memo layout uses the explicit host builder below (p06 U05 covers only
//     reward/memo gating);
//   * import_profile()/export_profile()/export_into() mapping every ProfileSave
//     field g03 tracks. Soul acquired counts, pending-next-round souls and
//     recent acquired souls are authoritative on SearchState (p06 D06/D10);
//     pass-through fields are preserved and adapter-owned save-only fields stay
//     in sync with g03 flow wrappers;
//   * flow wrappers around g03 that append emitted SearchEvents to a
//     replay-friendly log and forward them to an optional observer hook;
//     persist() (or export_into() inside r28 update_profile) invokes the
//     optional persist callback at save checkpoints.
//
// Non-goals: this module is not the session controller (r15 owns the session
// state machine and script/UI dispatch) and performs no file I/O (r04
// ProfileStore / r28 PersistenceService are reached through persist callbacks
// or export_into()).
//
// Evidence anchors (full mapping in reports/tasks/r18.md):
//   * g03: reports/tasks/g03.md, src/gameplay/search_collection.h,
//     docs/gameplay/search_mode.md;
//   * r04/b08/b20 save schema: src/save/include/dg/save/gameplay.hpp,
//     docs/gameplay/save_schema.md, docs/architecture/save_schema_evidence.md,
//     analysis/gameplay/b20_token_evidence.json;
//   * r28 persistence: src/persistence/include/dg/persistence/service.hpp.
//
// Native-vs-r04 discrepancies carried explicitly (p06 D10 / r18 report):
//   * native BCS_SearchSaveState has 12 direct UPROPERTYs and does not contain
//     LockDrink / bResetGlassLocation (r04 keeps both as opaque profile fields);
//   * native soul assignment field is SpotName (r04 JSON key "spotID");
//   * native rabbit assignment bool is bFound (discovered=true); r04 stores the
//     inverse flag bFaceDown. Adapter mapping is face_down = !bFound:
//     freshly generated assignments have face_down=true (bFound=false) and a
//     resolved rabbit sets face_down=false (bFound=true);
//   * native player/fam alcohol are int32; r04 ProfileSave stores doubles. The
//     double values are preserved in the save payload while native counter
//     formulas truncate to int32;
//   * native owned soul keys derive from the acquired-count map (>0) only; no
//     recent-list fallback and no separate OwnedSouls/EverAcquiredSouls save
//     token. Pending-next-round and recent-acquired soul lists are persisted
//     on SearchState (p06 D06);
//   * native OwnedKeyItemIDs are written as owned keys minus the transient
//     KeyItemsReturnedThisWin list (+0xe8), which is per-win and not persisted;
//   * native player/fam alcohol and counter fields are int32; native
//     ReduceSearchCount has no lower clamp (0 -> -1), while r04 ProfileSave
//     sanitization clamps negative counters to 0 when loading JSON.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <vector>

#include "dg/save/gameplay.hpp"
#include "gameplay/search_collection.h"
#include "gameplay/search_native_placement.h"

namespace dg::gameplay::search_runtime {

// ---------------------------------------------------------------------------
// Recovered native soul placement (p06 U02/U03; B02 resolved by agent-2/39)
// and explicit host builder for rabbit memo assignments
// ---------------------------------------------------------------------------

struct AssignmentPolicy {
  // Native DrawSearchAssignments seed_pair[1] LCG state (only the low 32 bits
  // are used; NativeLcg32). Native BuildSearchAssignments 0x144e2a3f0 seeds
  // the pair from one CRT rand() result. C09 FixedSeed branch source is
  // statically resolved (r15d must-zero -> srand(0) and global state 0 at
  // 0x144468878/0x144468880); default path seeds CRT/state from two QPC low
  // dwords. Exact process-wide CRT call order remains residual, so this
  // explicit deterministic seed drives replayable host placement.
  std::uint64_t soul_seed = 0x5245475231380001ULL;
  // Rabbit memo generation is outside p06 U05 (reward/memo gating only);
  // this seed drives the explicit host builder below.
  std::uint64_t rabbit_seed = 0x5242425431380001ULL;
  // Number of rabbit spots receiving a memo assignment.
  // < 0 means all rabbit spots (8 in the default catalog).
  int max_rabbit_assignments = -1;
};

// Builds the recovered CatalogDrawContext from catalog + SearchState:
//   level = state.game_level; phase = state.level_win_count (native
//   progress+0x274 CurrentLevelWinCount); acquired counts from
//   state.acquired_soul_counts; unlocked drink elements from
//   state.unlocked_drinks x catalog drinks; final_level_flag/is_challenge_mode
//   from state; progress_present = true; flag_satisfied =
//   state.final_flag_satisfied; seed_state = low32(policy.soul_seed);
//   param3_byte = 0 when state.last_result == Lose else 1 (recovered mode
//   matrix: 0 accepts AppearOn=Lose pass 1 only, nonzero accepts Win pass
//   1+2; fresh-result native provenance is bIsWon via ByWin/ByLose ->
//   0x144e175b0 -> 0x144e2e4e0 -> 0x144e2a3f0 -> 0x144e2c080, resumed save
//   restores via 0x144e357c0 instead; idle/None uses the normal pool);
//   spot_by_enum + level_data from
//   apply_recovered_catalog_defaults() (agent-39 enum table + cooked level
//   CDO defaults 3 / 80 / {8,7,3,9}).
search_placement::CatalogDrawContext make_recovered_draw_context(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy = {});

// Recovered native soul assignment builder (B02 resolved): runs
// place_catalog_souls(catalog, ctx) (eligibility-gated guaranteed Gold01/
// Silver01 on WallMirror, recovered NativeLcg32 pass 1 Lose Ice01..03 on
// ToiletMirror, pass 2 Win weighted draw over cooked level candidate bytes)
// and converts resolved PlacementAssignment records to r04 SoulAssignment
// entries in native presentation order (guaranteed fixed first, then draw
// records). Unmapped native records are dropped with no invented spot names.
std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog,
    const search_placement::CatalogDrawContext& ctx);

// Convenience overload: builds the context from state + recovered catalog
// defaults via make_recovered_draw_context() and calls the builder above.
std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy = {});

// Explicit host builder for rabbit assignments (p06 U05 covers only
// reward/memo gating; native rabbit layout generation remains open): one assignment per
// rabbit spot in catalog order with a Memo* tip chosen without replacement
// after a NativeLcg32 Fisher-Yates shuffle. Freshly generated rabbits have
// face_down = true, the r04 inverse representation of native bFound = false.
std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy = {});

// Returns human-readable error strings; empty vector = valid.
// Soul assignment rules: spot exists and is not a rabbit; soul exists; no
// duplicate soul id; fixed-spot souls only at a listed fixed spot; non-fixed
// souls use distinct spots; count <= dg::save::kMaxAssignments.
std::vector<std::string> validate_soul_assignments(
    const search::Catalog& catalog,
    const std::vector<dg::save::SoulAssignment>& assignments);

// Rabbit assignment rules: spot exists and is a rabbit spot; memo exists in
// catalog.tips and starts with "Memo"; unique spots and unique memo ids;
// count <= dg::save::kMaxAssignments.
std::vector<std::string> validate_rabbit_assignments(
    const search::Catalog& catalog,
    const std::vector<dg::save::RabbitAssignment>& assignments);

// ---------------------------------------------------------------------------
// Options, hooks, import report, progress snapshot
// ---------------------------------------------------------------------------

struct RuntimeOptions {
  AssignmentPolicy assignments;
  // Low 32 bits seed the adapter-owned DeterministicRng (NativeLcg32) used by
  // the legacy host diagnostic draw_souls(); reset on every
  // import_profile(). No SearchRuntime flow calls draw_souls(); recovered soul
  // placement uses assignments.soul_seed through build_soul_assignments().
  std::uint64_t draw_seed = 0x4452415731380001ULL;
  // Cap for recentAcquiredSoulIDs. Native AcquireSoul appends the soul id
  // (duplicates kept, oldest dropped) capped at 5 (p06 D06,
  // kNativeRecentSoulCap). The host option defaults to 5 and only reduces the
  // native cap ([0, 5]); 0 clears recent history after an acquisition.
  int recent_soul_history_limit = 5;
};

// Narrow r15 hook contract (all fields optional):
//   * persist_profile: called only by persist() with export_profile(); return
//     true on success. Command/query wrappers never save implicitly so r15
//     controls checkpoints and cannot re-enter persistence from an event
//     callback. r15 typically wraps r28 PersistenceService::save_profile() or
//     update_profile([&](ProfileSave& s){ runtime.export_into(s); return
//     true; });
//   * on_event: observer invoked synchronously for every SearchEvent appended
//     to event_log() after each command wrapper (telemetry, replay, UI cue
//     routing). It must not call back into the runtime.
// r15 owns the session state machine and input/script/UI dispatch; it calls
// the SearchRuntime flow wrappers for search-mode behaviour, queries
// evaluate_spot()/evaluate_soul()/check_level_advance()/progress() for UI,
// and reads event_log()/event_log_hash() for replay verification.
struct RuntimeHooks {
  using PersistProfileFn = std::function<bool(const dg::save::ProfileSave&)>;
  using EventObserverFn = std::function<void(const search::SearchEvent&)>;
  PersistProfileFn persist_profile;
  EventObserverFn on_event;
};

struct ImportReport {
  bool ok = true;
  bool game_level_clamped = false;
  bool round_index_clamped = false;
  int invalid_drink_tokens = 0;
  int invalid_ending_tokens = 0;
  int invalid_skill_rank_keys = 0;
  int invalid_rabbit_spot_name = 0;
  int dropped_soul_assignments = 0;
  int dropped_rabbit_assignments = 0;
  int recent_soul_ids_truncated = 0;  // entries dropped above native cap 5
  bool soul_assignments_regenerated = false;
  bool rabbit_assignments_regenerated = false;
  int owned_key_items_merged_into_ever = 0;
  std::vector<std::string> warnings;
};

struct ProgressSnapshot {
  search::CompletionStatus completion;
  int game_level = 1;
  int current_round_index = 0;
  int level_win_count = 0;
  int wins_total = 0;               // sum of eachRoundWinCounts values
  int soul_acquisitions_total = 0;  // sum of acquiredSoulCounts values
  int endings_achieved = 0;         // distinct achievedEndingIDs entries
  int soul_assignments = 0;
  int rabbit_assignments = 0;
  int remaining_search_count = 0;  // native sm+0x78; may be negative after reduce
  int max_search_count = 0;        // native sm+0x74
  bool skip_next_search_cost_reduction = false;  // native sm+0x159
  int coins = 0;
  bool search_in_progress = false;
  bool rabbit_found = false;
  bool fam_room_documents_read = false;
};

// ---------------------------------------------------------------------------
// SearchRuntime
// ---------------------------------------------------------------------------

// Non-copyable/non-movable: g03 SearchState stores string_views into the
// adapter-owned intern pool; clone by export_profile() + import_profile().
class SearchRuntime {
 public:
  explicit SearchRuntime(const search::Catalog& catalog = search::default_catalog(),
                         RuntimeOptions options = {}, RuntimeHooks hooks = {});
  ~SearchRuntime() = default;
  SearchRuntime(const SearchRuntime&) = delete;
  SearchRuntime& operator=(const SearchRuntime&) = delete;
  SearchRuntime(SearchRuntime&&) = delete;
  SearchRuntime& operator=(SearchRuntime&&) = delete;

  // ---- queries -----------------------------------------------------------
  const search::Catalog& catalog() const { return *catalog_; }
  const search::SearchState& state() const { return state_; }
  const search::RuleHooks& rule_hooks() const { return rule_hooks_; }
  const RuntimeHooks& runtime_hooks() const { return runtime_hooks_; }
  const RuntimeOptions& options() const { return options_; }
  const ImportReport& last_import_report() const { return last_import_report_; }

  const std::vector<dg::save::SoulAssignment>& soul_assignments() const {
    return soul_assignments_;
  }
  const std::vector<dg::save::RabbitAssignment>& rabbit_assignments() const {
    return rabbit_assignments_;
  }
  // Assigned soul ids at a spot (catalog assignment order).
  std::vector<std::string> assigned_souls_at(std::string_view spot_short) const;
  const dg::save::RabbitAssignment* rabbit_assignment_for_spot(
      std::string_view spot_short) const;

  search::InteractAvailability evaluate_spot(std::string_view spot_short) const;
  search::SoulAvailability evaluate_soul(std::string_view soul_id) const;
  search::CompletionStatus completion() const;
  ProgressSnapshot progress() const;
  search::LevelAdvanceCheck check_level_advance() const;
  int select_bar_talk_case() const;
  std::vector<search::FamTalkChoiceOption> fam_talk_choices() const;

  const std::vector<search::SearchEvent>& event_log() const { return event_log_; }
  std::size_t event_count() const { return event_log_.size(); }
  std::uint64_t event_log_hash() const;
  std::string describe_event_log() const;

  // ---- configuration -----------------------------------------------------
  void set_rule_hooks(search::RuleHooks hooks);
  void set_runtime_hooks(RuntimeHooks hooks);
  void set_persist_callback(RuntimeHooks::PersistProfileFn callback);
  bool has_persist_callback() const;
  void reset_draw_rng(std::uint64_t seed);

  // Regenerates both assignment lists: soul assignments use recovered native
  // placement from the current state + options().assignments; rabbit
  // assignments use the explicit host builder.
  void regenerate_assignments();

  // Adapter-owned save fields that UI/session layers may update directly.
  void set_alcohol(double player_alcohol, double fam_alcohol);
  void set_search_counts(int remaining, int max_count);
  void set_skip_next_search_cost_reduction(bool value);
  void set_lock_drink(std::string value);
  void set_reset_glass_location(bool value);
  // fix12 helper agent-9: New Game reset of the save-persisted
  // bHasWonAgainstFam flag (BCS_SaveGame [save+0x1b8]). Original
  // StartNewGameWithDifficulty 0x144e13350 calls reset 0x144e106f0, which
  // clears +0x1b8 at 0x144e1075a (same reset as WB_GameOver Retry); it does
  // not clear AchievedEndingIDs (+0x168). Continue never calls it.
  void reset_saved_fam_won_for_new_game();
  // fix12 helper agent-17 (round 3 write-back): apply the persisted fields
  // produced by a completed session round back into base_profile_ (the save
  // mirror written by export_profile()/persist()). Original MarkFamWon
  // 0x144e0d530 sets BCS_SaveGame.bHasWonAgainstFam [save+0x1b8] to 1 when
  // newly won, ResetProgressForNewGame 0x144e106f0 clears the same byte at
  // 0x144e1075a (New Game / WB_GameOver Retry), and AchieveEnding
  // 0x144e051a0 dedup-appends the EndingID to AchievedEndingIDs [save+0x168];
  // all three live in BCS_SaveGame and are persisted by SaveGame. The session
  // core is seeded from the saved byte before the round, so its final
  // fam_won is authoritative: true after a first win that was not reset,
  // false after a Retry/New Game reset. Existing ending tokens are compared
  // by parsed int32 id (a canonical decimal token is appended when absent).
  // Does not reset the search state_ or any other imported profile field.
  void apply_round_progress_to_saved_profile(
      bool has_won_against_fam, const std::vector<int>& achieved_ending_ids);

  // ---- recovered native search counter / alcohol rules (p06 U09/P08) -----
  // OnUpdateAlcohol 0x144e20da0: uses catalog.main.max_search_available_count
  // (native +0x204, default 4) and search_available_count_denominator
  // (native +0x208, default 5) with player_alcohol truncated to int32
  // (s32[drinkerStatus+0x124]). Guards flag_1f2 (sm+0x1f2), flag_213
  // (sm+0x213) and drinker_ready; writes max (sm+0x74) and current (sm+0x78)
  // and broadcasts +0x90/+0x80 only on change. Returns the native outcome.
  search::NativeCounterOutcome update_alcohol_search_count(bool drinker_ready = true,
                                                           bool flag_1f2 = false,
                                                           bool flag_213 = false);

  // ReduceSearchCount 0x144e1b8d0: consumes skip_next_search_cost_reduction
  // (sm+0x159) and returns without decrementing when set; otherwise decrements
  // with no lower clamp (0 -> -1) and broadcasts +0x80.
  search::NativeCounterOutcome reduce_search_count();

  // ForceEndSearch / ClearSearchCount 0x144e1a020: no-op when current <= 0;
  // otherwise sets current to 0 and broadcasts +0x80 then +0xa0.
  search::NativeCounterOutcome clear_search_count();

  // CanResumeFromSave 0x144e181a0: save != null && saveVersion >= 7 &&
  // inProgress != 0. The runtime instance supplies the imported in-progress
  // predicate (search_active || suspended_search) and a present save; callers
  // validating a raw file before import can call
  // search::native_can_resume_from_save(save_present, save_version, in_progress)
  // directly.
  bool can_resume_from_save(int native_save_version) const;

  // ---- persistence mapping ----------------------------------------------
  // Resets state and adapter-owned fields from profile. Validates and
  // canonicalizes ids; empty or invalid assignment lists are regenerated with
  // options().assignments. Pass-through fields are preserved in the base
  // profile snapshot returned by export_profile().
  ImportReport import_profile(const dg::save::ProfileSave& profile);

  // Snapshot: base_profile snapshot with every adapter-owned and g03-mirrored
  // field applied (lastSavedTime and pass-through fields come from import).
  dg::save::ProfileSave export_profile() const;

  // Read-modify-write helper: overwrites only fields owned/mutated by this
  // adapter (search block, assignment lists, g03-mirrored fields, soul
  // acquisition counters/recent list, per-round win counts, rabbit memo flag).
  // All other ProfileSave fields in `out` (including lastSavedTime, playerLevel,
  // totalXP, help flags, currentSkillItemIDs, readTipIDs, pending soul queue,
  // seenSkillRanks, endingIDsReachedThisRun, oneNightCount, runAlcoholConsumed,
  // bHasWonAgainstFam, bBarDrinkBonusPending) are left untouched.
  void export_into(dg::save::ProfileSave& out) const;

  // Calls runtime_hooks().persist_profile(export_profile()). Returns false when
  // no callback is installed.
  bool persist();

  // ---- session flows (g03 wrappers) --------------------------------------
  search::ContinueSearchResult continue_search();
  search::StartSearchOutcome start_search_from_lose();
  search::StartSearchOutcome start_search_from_win();
  void suspend_search();

  // ---- interaction / soul / bar / painting / rabbit / fam room -----------
  search::InteractionOutcome execute_interaction(std::string_view spot_short);
  search::SoulSpotOffers souls_available_at_spot(std::string_view spot_short);
  // Legacy diagnostic helpers (not part of recovered game logic and not
  // called by any SearchRuntime flow; retained for regression/p06 agent-50
  // observation tests). Recovered soul placement is build_soul_assignments().
  search::SoulPoolResult build_soul_draw_pool();
  search::SoulDrawResult draw_souls(int count);
  search::AcquireSoulResult acquire_soul(std::string_view soul_id);
  search::AcquireSoulResult collect_soul_at_spot(std::string_view spot_short,
                                                 std::string_view soul_id);
  std::vector<search::SearchEvent> reject_soul(std::string_view soul_id);
  search::KeyGrantResult grant_key_item(std::string_view key_item_id);
  search::KeyAcquireFlowResult key_acquire_flow(std::string_view soul_id);
  search::StoolOutcome resolve_stool_flow();
  search::FamTalkChoiceResult execute_fam_talk_choice(search::FamTalkChoice choice);
  bool apply_challenge_mood(int level);
  search::BarDrinkResult perform_bar_drink();
  search::PaintingResult resolve_painting(std::string_view spot_short);
  search::RabbitResult resolve_rabbit(std::string_view spot_short);
  search::FamRoomDoorResult interact_back_room_door();
  search::FamRoomDoorResult choose_fam_room_door(int choice);
  search::FamRoomExitResult choose_fam_room_exit(int choice);
  search::TutorialResult resolve_fam_room_memo();
  std::vector<search::SearchEvent> resolve_fam_room_documents(int choice);
  std::vector<search::SearchEvent> resolve_door_to_toilet();
  std::vector<search::SearchEvent> resolve_tips_spot();
  search::ItemGetResult resolve_key_spot(std::string_view key_item_id);
  search::DoorToBarResult resolve_door_to_bar();

  // ---- progression -------------------------------------------------------
  search::LevelAdvanceResult advance_level();
  search::LevelWinResult record_level_win();
  bool sync_round_from_level(int round_index);

 private:
  std::string_view intern(const std::string& value);
  void record(const std::vector<search::SearchEvent>& events);
  void note_soul_acquired(const std::string& soul_id);
  void note_rabbit_found(const std::string& canonical_spot, bool memo_shown);
  void apply_assignment_policy_defaults();

  const search::Catalog* catalog_ = nullptr;
  RuntimeOptions options_;
  RuntimeHooks runtime_hooks_;
  search::RuleHooks rule_hooks_;
  search::SearchState state_;
  search::DeterministicRng draw_rng_;
  ImportReport last_import_report_;

  // Stable backing for imported string ids referenced by state_ string_views.
  std::set<std::string> string_pool_;
  std::vector<search::SearchEvent> event_log_;

  // Adapter-owned save fields (absent from or not fully tracked by g03).
  std::vector<dg::save::SoulAssignment> soul_assignments_;
  std::vector<dg::save::RabbitAssignment> rabbit_assignments_;
  double player_alcohol_ = 0.0;
  double fam_alcohol_ = 0.0;
  int remaining_search_count_ = 0;
  int max_search_count_ = 0;
  // state_.skip_next_search_cost_reduction mirrors native sm+0x159 (transient,
  // not persisted by the native SearchSaveState).
  std::string lock_drink_;
  bool reset_glass_location_ = false;
  std::string rabbit_spot_name_;
  bool rabbit_found_ = false;
  bool fam_room_documents_read_ = false;
  std::map<std::string, int> each_round_win_counts_;
  bool has_acquired_rabbit_memo_ = false;

  // Sanitized copy of the last imported profile; source of pass-through fields
  // and lastSavedTime for export_profile(). Not modified by wrappers (except
  // reset_saved_fam_won_for_new_game(), which mirrors the original New Game
  // reset of BCS_SaveGame.bHasWonAgainstFam at +0x1b8, and
  // apply_round_progress_to_saved_profile() for the post-round write-back).
  dg::save::ProfileSave base_profile_;
};

}  // namespace dg::gameplay::search_runtime
