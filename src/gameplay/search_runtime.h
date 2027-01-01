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
//     BCS_SearchSavedSoulAssignment / BCS_SearchSavedRabbitAssignment. The
//     native BuildSearchAssignments body is not decompiled (b20/U-evidence), so
//     generation is an explicitly documented host policy;
//   * import_profile()/export_profile()/export_into() mapping every ProfileSave
//     field g03 tracks, preserving pass-through fields and keeping adapter-owned
//     save-only fields in sync with g03 flow wrappers;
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
// Native-vs-r04 discrepancies carried explicitly (see r18 report "Unknowns"):
//   * native BCS_SearchSaveState has 12 direct UPROPERTYs and does not contain
//     LockDrink / bResetGlassLocation (r04 keeps both as opaque profile fields);
//   * native soul assignment field is SpotName (r04 JSON key "spotID");
//   * native rabbit assignment bool is bFound (r04 field is bFaceDown);
//   * native player/fam alcohol are int32 (r04 stores doubles);
//   * b20 has no OwnedSouls / EverAcquiredSouls save token.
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

namespace dg::gameplay::search_runtime {

// ---------------------------------------------------------------------------
// Deterministic assignment policy and validation (host policy; native body
// BuildSearchAssignments is not decompiled)
// ---------------------------------------------------------------------------

struct AssignmentPolicy {
  // Seeds for the SplitMix64 host RNG (g03 DeterministicRng). The original
  // game RNG algorithm is unknown, so these seeds define replayable host
  // assignments only.
  std::uint64_t soul_seed = 0x5245475231380001ULL;
  std::uint64_t rabbit_seed = 0x5242425431380001ULL;
  // Number of non-fixed weighted souls placed on plain reward spots.
  // < 0 means all eligible plain reward spots (7 in the default catalog).
  int max_non_fixed_souls = -1;
  // Number of rabbit spots receiving a memo assignment.
  // < 0 means all rabbit spots (8 in the default catalog).
  int max_rabbit_assignments = -1;
  // When true, every catalog soul with fixed_spots entries is assigned to its
  // fixed spot (5 entries in the default catalog: 2 on WallMirror, 3 on
  // ToiletMirror). Multiple fixed-spot souls may share a fixed spot.
  bool include_fixed_souls = true;
};

// Plain soul placement spots (host policy): reward actors that are enabled,
// outside the Fam room, have no serialized interaction script and are not
// fixed-spot targets. Default catalog result (catalog order):
//   Gramophone, GramophoneBox, PaintingRight, PaintingLeft, Armor,
//   CounterShelf, FamWallet (7).
std::vector<std::string> plain_soul_placement_spots(const search::Catalog& catalog);

// Deterministic host builder: fixed-spot souls at their fixed spots (catalog
// order) followed by one weighted non-fixed unique soul per plain placement
// spot (spots in catalog order, souls drawn without replacement after a
// deterministic Fisher-Yates shuffle of draw_weight > 0 non-fixed souls).
std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy = {});

// Deterministic host builder: one assignment per rabbit spot in catalog order
// with a Memo* tip chosen without replacement after a deterministic shuffle;
// freshly generated rabbits start face_down = true (host policy: face down =
// not yet discovered).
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
  // Seed used by the adapter-owned DeterministicRng for draw_souls(). Reset to
  // this seed on every import_profile() so a loaded save replays
  // deterministically.
  std::uint64_t draw_seed = 0x4452415731380001ULL;
  // Host policy cap for recentAcquiredSoulIDs history maintained by
  // acquire_soul()/collect_soul_at_spot() (most recent first, unique).
  int recent_soul_history_limit = 16;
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
  int remaining_search_count = 0;
  int max_search_count = 0;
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

  // Regenerates both assignment lists from options().assignments.
  void regenerate_assignments();

  // Adapter-owned save fields that UI/session layers may update directly.
  void set_alcohol(double player_alcohol, double fam_alcohol);
  void set_search_counts(int remaining, int max_count);
  void set_lock_drink(std::string value);
  void set_reset_glass_location(bool value);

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
  std::string lock_drink_;
  bool reset_glass_location_ = false;
  std::string rabbit_spot_name_;
  bool rabbit_found_ = false;
  bool fam_room_documents_read_ = false;
  std::map<std::string, int> acquired_soul_counts_;
  std::vector<std::string> recent_acquired_soul_ids_;
  std::map<std::string, int> each_round_win_counts_;
  bool has_acquired_rabbit_memo_ = false;

  // Sanitized copy of the last imported profile; source of pass-through fields
  // and lastSavedTime for export_profile(). Not modified by wrappers.
  dg::save::ProfileSave base_profile_;
};

}  // namespace dg::gameplay::search_runtime
