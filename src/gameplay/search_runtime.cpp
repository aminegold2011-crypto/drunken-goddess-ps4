// Search-mode / collection runtime adapter (task r18).
// See gameplay/search_runtime.h for scope, evidence anchors and policies.
#include "gameplay/search_runtime.h"

#include <algorithm>
#include <cmath>
#include <utility>

namespace dg::gameplay::search_runtime {

namespace {

constexpr int kMaxCounter = dg::save::kMaxGameplayCounter;

int clamp_int(int value, int lo, int hi) {
  if (value < lo) return lo;
  if (value > hi) return hi;
  return value;
}

double clamp_double(double value, double lo, double hi) {
  if (!std::isfinite(value)) return lo;
  if (value < lo) return lo;
  if (value > hi) return hi;
  return value;
}

// Canonical decimal token parser: digits only, value <= kMaxGameplayCounter.
bool parse_uint_token(const std::string& token, int& out) {
  if (token.empty()) return false;
  long long value = 0;
  for (const char c : token) {
    if (c < '0' || c > '9') return false;
    value = value * 10 + (c - '0');
    if (value > static_cast<long long>(kMaxCounter)) return false;
  }
  out = static_cast<int>(value);
  return true;
}

// AchievedEndingIDs is an int32 array (BCS_SaveGame +0x168): the original
// AchieveEnding 0x144e051a0 dedup-appends the raw int32 EndingID without a
// non-negative range check, and the fix12 saved-progress bridge
// (parse_saved_ending_token) accepts the full int32 range. Parse ending
// tokens with the same int32 contract so negative / >kMaxCounter ids survive
// SearchRuntime import/export/dedupe instead of being dropped on reload.
bool parse_int32_token(const std::string& token, int& out) {
  if (token.empty()) return false;
  std::size_t i = 0;
  bool negative = false;
  if (token[0] == '-') {
    negative = true;
    i = 1;
    if (i == token.size()) return false;
  }
  long long value = 0;
  for (; i < token.size(); ++i) {
    const char c = token[i];
    if (c < '0' || c > '9') return false;
    value = value * 10 + (c - '0');
    if (value > 2147483648LL) return false;
  }
  if (negative) value = -value;
  if (value < -2147483648LL || value > 2147483647LL) return false;
  out = static_cast<int>(value);
  return true;
}

bool contains_view(const std::vector<std::string_view>& values, std::string_view needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

bool contains_string(const std::vector<std::string>& values, const std::string& needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

bool valid_id_token_runtime(const std::string& value) {
  if (value.empty() || value.size() > dg::save::kMaxIdLength) return false;
  for (const unsigned char c : value) {
    if (c < 0x20 || c == 0x7F) return false;
  }
  return true;
}

void add_unique_view(std::vector<std::string_view>& values, std::string_view value) {
  if (!contains_view(values, value)) values.push_back(value);
}

bool is_memo_tip(std::string_view id) {
  return id.size() >= 4 && id.compare(0, 4, "Memo") == 0;
}

bool soul_fixed_at(const search::SoulDef& soul, std::string_view spot_short) {
  return std::find(soul.fixed_spots.begin(), soul.fixed_spots.end(), spot_short) !=
         soul.fixed_spots.end();
}

void shuffle_views(std::vector<std::string_view>& values, search::DeterministicRng& rng) {
  for (std::size_t i = values.size(); i > 1; --i) {
    const std::uint32_t j = rng.uniform(static_cast<std::uint32_t>(i));
    std::swap(values[i - 1], values[static_cast<std::size_t>(j)]);
  }
}

bool event_has_type(const std::vector<search::SearchEvent>& events,
                    search::EventType type) {
  for (const auto& event : events) {
    if (event.type == type) return true;
  }
  return false;
}

bool has_morning_exit_event(const std::vector<search::SearchEvent>& events) {
  for (const auto& event : events) {
    if (event.type == search::EventType::FamRoomExitResolved && event.a == 1 &&
        event.b == 1 && event.c == 1) {
      return true;
    }
  }
  return false;
}

}  // namespace

// ---------------------------------------------------------------------------
// Assignment builders and validators
// ---------------------------------------------------------------------------

search_placement::CatalogDrawContext make_recovered_draw_context(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy) {
  search_placement::CatalogDrawContext ctx;
  ctx.level = state.game_level;
  ctx.phase = state.level_win_count;  // progress+0x274 CurrentLevelWinCount
  ctx.final_level_flag = state.final_level_flag;
  ctx.is_challenge_mode = state.challenge_mode;
  ctx.progress_present = true;
  ctx.flag_satisfied = state.final_flag_satisfied;
  for (const auto& drink : catalog.drinks) {
    if (!state.owns_drink(drink.drink_id)) continue;
    search::NativeDrinkElement element;
    element.present = true;
    element.drink_id = drink.drink_id;
    element.enabled = drink.enabled;
    element.is_special = drink.is_special;
    element.draw_only_by_transform = drink.draw_only_by_transform;
    ctx.unlocked_drinks.push_back(element);
  }
  for (const auto& soul : catalog.souls) {
    const int count = state.acquired_soul_count(soul.soul_id);
    if (count != 0) ctx.acquired_soul_counts[std::string(soul.soul_id)] = count;
  }
  ctx.seed_state = static_cast<std::uint32_t>(policy.soul_seed);
  // Recovered DrawSearchAssignments mode matrix (p06 U02): byte 0 selects the
  // Lose pool (AppearOn=Lose pass 1 only), nonzero selects the Win/normal
  // pass 1+2 pool. Idle/None state uses the normal pool. Native provenance
  // (agent-28 probe 81/81): fresh-result builds pass bIsWon as param3 through
  // ByWin 0x144e16190 (dl=1) / ByLose 0x144e15ce0 (dl=0) -> 0x144e175b0 ->
  // 0x144e2e4e0 -> BuildSearchAssignments 0x144e2a3f0 -> DrawSearchAssignments
  // 0x144e2c080; resumed search (sm+0x1f0 != 0) restores via 0x144e357c0 and
  // does not rebuild (host state has no resumed flag).
  ctx.param3_byte = state.last_result == search::SearchResult::Lose ? 0 : 1;
  search_placement::apply_recovered_catalog_defaults(ctx, state.game_level);
  return ctx;
}

std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog,
    const search_placement::CatalogDrawContext& ctx) {
  const search_placement::PlacementResult placed =
      search_placement::place_catalog_souls(catalog, ctx);
  std::vector<dg::save::SoulAssignment> out;
  out.reserve(placed.assignments.size());
  for (const auto& assignment : placed.assignments) {
    if (out.size() >= dg::save::kMaxAssignments) break;
    dg::save::SoulAssignment entry;
    entry.spot_id = assignment.spot_short;
    entry.soul_id = assignment.soul_id;
    out.push_back(std::move(entry));
  }
  return out;
}

std::vector<dg::save::SoulAssignment> build_soul_assignments(
    const search::Catalog& catalog, const search::SearchState& state,
    const AssignmentPolicy& policy) {
  return build_soul_assignments(catalog,
                                make_recovered_draw_context(catalog, state, policy));
}

std::vector<dg::save::RabbitAssignment> build_rabbit_assignments(
    const search::Catalog& catalog, const AssignmentPolicy& policy) {
  std::vector<std::string_view> memos;
  for (const auto& tip : catalog.tips) {
    if (is_memo_tip(tip.id)) memos.push_back(tip.id);
  }
  search::DeterministicRng rng(policy.rabbit_seed);
  shuffle_views(memos, rng);

  std::vector<const search::InteractSpotDef*> rabbit_spots;
  for (const auto& spot : catalog.spots) {
    if (spot.is_rabbit) rabbit_spots.push_back(&spot);
  }

  std::size_t limit = std::min(rabbit_spots.size(), memos.size());
  if (policy.max_rabbit_assignments >= 0 &&
      static_cast<std::size_t>(policy.max_rabbit_assignments) < limit) {
    limit = static_cast<std::size_t>(policy.max_rabbit_assignments);
  }

  std::vector<dg::save::RabbitAssignment> out;
  for (std::size_t i = 0; i < limit; ++i) {
    dg::save::RabbitAssignment assignment;
    assignment.spot_name = std::string(rabbit_spots[i]->spot_short);
    assignment.memo_id = std::string(memos[i]);
    assignment.face_down = true;  // freshly generated rabbits start undiscovered
    out.push_back(std::move(assignment));
  }
  return out;
}

std::vector<std::string> validate_soul_assignments(
    const search::Catalog& catalog,
    const std::vector<dg::save::SoulAssignment>& assignments) {
  std::vector<std::string> errors;
  if (assignments.size() > dg::save::kMaxAssignments) {
    errors.push_back("soul assignment count exceeds cap");
  }
  std::set<std::string> seen_souls;
  std::set<std::string> seen_non_fixed_spots;
  for (std::size_t i = 0; i < assignments.size(); ++i) {
    const auto& assignment = assignments[i];
    const auto* spot = catalog.find_spot(assignment.spot_id);
    if (spot == nullptr) {
      errors.push_back("assignment[" + std::to_string(i) + "]: unknown spot " +
                       assignment.spot_id);
      continue;
    }
    if (spot->is_rabbit || spot->actor_class != search::InteractActorClass::Reward) {
      errors.push_back("assignment[" + std::to_string(i) + "]: spot is not a reward spot " +
                       assignment.spot_id);
      continue;
    }
    const auto* soul = catalog.find_soul(assignment.soul_id);
    if (soul == nullptr) {
      errors.push_back("assignment[" + std::to_string(i) + "]: unknown soul " +
                       assignment.soul_id);
      continue;
    }
    if (!seen_souls.insert(assignment.soul_id).second) {
      errors.push_back("assignment[" + std::to_string(i) + "]: duplicate soul " +
                       assignment.soul_id);
    }
    if (!soul->fixed_spots.empty()) {
      if (!soul_fixed_at(*soul, spot->spot_short)) {
        errors.push_back("assignment[" + std::to_string(i) + "]: fixed-spot soul " +
                         assignment.soul_id + " not allowed at " + assignment.spot_id);
      }
    } else {
      if (!seen_non_fixed_spots.insert(assignment.spot_id).second) {
        errors.push_back("assignment[" + std::to_string(i) + "]: duplicate non-fixed spot " +
                         assignment.spot_id);
      }
    }
  }
  return errors;
}

std::vector<std::string> validate_rabbit_assignments(
    const search::Catalog& catalog,
    const std::vector<dg::save::RabbitAssignment>& assignments) {
  std::vector<std::string> errors;
  if (assignments.size() > dg::save::kMaxAssignments) {
    errors.push_back("rabbit assignment count exceeds cap");
  }
  std::set<std::string> seen_spots;
  std::set<std::string> seen_memos;
  for (std::size_t i = 0; i < assignments.size(); ++i) {
    const auto& assignment = assignments[i];
    const auto* spot = catalog.find_spot(assignment.spot_name);
    if (spot == nullptr || !spot->is_rabbit) {
      errors.push_back("rabbit[" + std::to_string(i) + "]: unknown rabbit spot " +
                       assignment.spot_name);
    } else if (!seen_spots.insert(assignment.spot_name).second) {
      errors.push_back("rabbit[" + std::to_string(i) + "]: duplicate rabbit spot " +
                       assignment.spot_name);
    }
    const auto* tip = catalog.find_tip(assignment.memo_id);
    if (tip == nullptr || !is_memo_tip(tip->id)) {
      errors.push_back("rabbit[" + std::to_string(i) + "]: invalid memo id " +
                       assignment.memo_id);
    } else if (!seen_memos.insert(assignment.memo_id).second) {
      errors.push_back("rabbit[" + std::to_string(i) + "]: duplicate memo id " +
                       assignment.memo_id);
    }
  }
  return errors;
}

// ---------------------------------------------------------------------------
// SearchRuntime: construction, configuration, queries
// ---------------------------------------------------------------------------

SearchRuntime::SearchRuntime(const search::Catalog& catalog, RuntimeOptions options,
                             RuntimeHooks hooks)
    : catalog_(&catalog),
      options_(std::move(options)),
      runtime_hooks_(std::move(hooks)),
      draw_rng_(options_.draw_seed) {
  options_.recent_soul_history_limit =
      clamp_int(options_.recent_soul_history_limit, 0, search::kNativeRecentSoulCap);
  // Fresh runtime equals importing a default (all-zero) ProfileSave: seeds
  // gameLevel 1, initial drinks and deterministic assignments.
  import_profile(dg::save::default_profile_save());
}

std::string_view SearchRuntime::intern(const std::string& value) {
  // std::set references/pointers are stable across inserts and never erased.
  const auto it = string_pool_.insert(value).first;
  return std::string_view(*it);
}

void SearchRuntime::set_rule_hooks(search::RuleHooks hooks) {
  rule_hooks_ = std::move(hooks);
}

void SearchRuntime::set_runtime_hooks(RuntimeHooks hooks) {
  runtime_hooks_ = std::move(hooks);
}

void SearchRuntime::set_persist_callback(RuntimeHooks::PersistProfileFn callback) {
  runtime_hooks_.persist_profile = std::move(callback);
}

bool SearchRuntime::has_persist_callback() const {
  return static_cast<bool>(runtime_hooks_.persist_profile);
}

void SearchRuntime::reset_draw_rng(std::uint64_t seed) {
  draw_rng_ = search::DeterministicRng(seed);
}

void SearchRuntime::regenerate_assignments() {
  soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
  rabbit_assignments_ = build_rabbit_assignments(*catalog_, options_.assignments);
}

void SearchRuntime::set_alcohol(double player_alcohol, double fam_alcohol) {
  player_alcohol_ = clamp_double(player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
}

void SearchRuntime::set_search_counts(int remaining, int max_count) {
  // Native sm+0x74/sm+0x78 are plain int32s; ReduceSearchCount has no lower
  // clamp (0 -> -1) and OnUpdateAlcohol owns max/current reconciliation. Keep
  // only the defensive kMaxCounter guard; do not clamp remaining to >= 0 or
  // clamp it down to max.
  max_search_count_ = clamp_int(max_count, 0, kMaxCounter);
  remaining_search_count_ = clamp_int(remaining, -kMaxCounter, kMaxCounter);
  state_.search_available_count = remaining_search_count_;
}

void SearchRuntime::set_skip_next_search_cost_reduction(bool value) {
  state_.skip_next_search_cost_reduction = value;  // native sm+0x159
}

void SearchRuntime::set_lock_drink(std::string value) {
  dg::save::ProfileSave tmp;
  tmp.search.lock_drink = std::move(value);
  dg::save::sanitize_profile_save(tmp);
  lock_drink_ = std::move(tmp.search.lock_drink);
}

void SearchRuntime::set_reset_glass_location(bool value) {
  reset_glass_location_ = value;
}

void SearchRuntime::reset_saved_fam_won_for_new_game() {
  // fix12 helper agent-9: mirror the original New Game reset
  // (StartNewGameWithDifficulty 0x144e13350 -> 0x144e106f0 clear +0x1b8 at
  // 0x144e1075a) on the pass-through save mirror; AchievedEndingIDs persist.
  base_profile_.has_won_against_fam = false;
}

void SearchRuntime::apply_round_progress_to_saved_profile(
    bool has_won_against_fam, const std::vector<int>& achieved_ending_ids) {
  // fix12 helper agent-17 (round 3 write-back): the session MemoryProgressService
  // result was previously discarded at the end of launch_gameplay, so the
  // saved profile never reflected the round (MarkFamWon 0x144e0d530 sets
  // +0x1b8=1; ResetProgressForNewGame 0x144e106f0 clears +0x1b8 at 0x144e1075a
  // on New Game/Retry; AchieveEnding 0x144e051a0 dedup-appends the id to
  // +0x168). The session was seeded from the saved byte, so the final session
  // fam_won is authoritative in both directions.
  base_profile_.has_won_against_fam = has_won_against_fam;
  for (const int id : achieved_ending_ids) {
    // state_.endings_achieved is the authoritative exported list (export_into
    // rebuilds achieved_ending_ids from it as sorted unique decimal tokens).
    if (std::find(state_.endings_achieved.begin(), state_.endings_achieved.end(),
                  id) == state_.endings_achieved.end()) {
      state_.endings_achieved.push_back(id);
    }
    const std::string token = std::to_string(id);
    bool present = false;
    for (const std::string& existing : base_profile_.achieved_ending_ids) {
      if (existing == token) {
        present = true;
        break;
      }
      int parsed = 0;
      if (parse_int32_token(existing, parsed) && parsed == id) {
        present = true;
        break;
      }
    }
    if (!present) {
      base_profile_.achieved_ending_ids.push_back(token);
    }
  }
}

search::NativeCounterOutcome SearchRuntime::update_alcohol_search_count(
    bool drinker_ready, bool flag_1f2, bool flag_213) {
  search::NativeAlcoholRule rule;
  // Native drinkerStatus+0x124 is int32; r04 keeps alcohol as a double. C++
  // truncation toward zero matches the signed idiv input assumption.
  rule.alcohol_current = static_cast<int>(player_alcohol_);
  rule.denominator = catalog_->main.search_available_count_denominator;
  rule.max_search_count = catalog_->main.max_search_available_count;
  auto out = search::native_on_update_alcohol(rule, max_search_count_,
                                              remaining_search_count_, flag_1f2,
                                              flag_213, drinker_ready);
  state_.search_available_count = remaining_search_count_;
  return out;
}

search::NativeCounterOutcome SearchRuntime::reduce_search_count() {
  auto out = search::native_reduce_search_count(
      remaining_search_count_, state_.skip_next_search_cost_reduction);
  state_.search_available_count = remaining_search_count_;
  return out;
}

search::NativeCounterOutcome SearchRuntime::clear_search_count() {
  auto out = search::native_clear_search_count(remaining_search_count_);
  state_.search_available_count = remaining_search_count_;
  return out;
}

bool SearchRuntime::can_resume_from_save(int native_save_version) const {
  // The runtime instance was created from / imported a save, so save_present is
  // true here; callers validating a raw save before import use
  // search::native_can_resume_from_save directly.
  return search::native_can_resume_from_save(
      true, native_save_version, state_.search_active || state_.suspended_search);
}

std::vector<std::string> SearchRuntime::assigned_souls_at(std::string_view spot_short) const {
  std::vector<std::string> out;
  for (const auto& assignment : soul_assignments_) {
    if (assignment.spot_id == spot_short) out.push_back(assignment.soul_id);
  }
  return out;
}

const dg::save::RabbitAssignment* SearchRuntime::rabbit_assignment_for_spot(
    std::string_view spot_short) const {
  for (const auto& assignment : rabbit_assignments_) {
    if (assignment.spot_name == spot_short) return &assignment;
  }
  return nullptr;
}

search::InteractAvailability SearchRuntime::evaluate_spot(std::string_view spot_short) const {
  return search::evaluate_spot_availability(*catalog_, state_, spot_short);
}

search::SoulAvailability SearchRuntime::evaluate_soul(std::string_view soul_id) const {
  const auto* soul = catalog_->find_soul(soul_id);
  if (soul == nullptr) {
    search::SoulAvailability out;
    out.reasons.push_back("unknown_soul");
    return out;
  }
  return search::evaluate_soul_availability(*catalog_, state_, *soul, rule_hooks_);
}

search::CompletionStatus SearchRuntime::completion() const {
  return search::compute_completion(*catalog_, state_);
}

ProgressSnapshot SearchRuntime::progress() const {
  ProgressSnapshot out;
  out.completion = completion();
  out.game_level = state_.game_level;
  out.current_round_index = state_.current_round_index;
  out.level_win_count = state_.level_win_count;
  long long wins = 0;
  for (const auto& kv : each_round_win_counts_) {
    if (kv.second > 0) wins += kv.second;
  }
  out.wins_total = static_cast<int>(
      std::min<long long>(wins, static_cast<long long>(kMaxCounter)));
  long long acquisitions = 0;
  for (const auto& entry : state_.acquired_soul_counts) {
    if (entry.second > 0) acquisitions += entry.second;
  }
  out.soul_acquisitions_total = static_cast<int>(
      std::min<long long>(acquisitions, static_cast<long long>(kMaxCounter)));
  out.endings_achieved = static_cast<int>(state_.endings_achieved.size());
  out.soul_assignments = static_cast<int>(soul_assignments_.size());
  out.rabbit_assignments = static_cast<int>(rabbit_assignments_.size());
  out.remaining_search_count = remaining_search_count_;
  out.max_search_count = max_search_count_;
  out.skip_next_search_cost_reduction = state_.skip_next_search_cost_reduction;
  out.coins = state_.coins;
  out.search_in_progress = state_.search_active || state_.suspended_search;
  out.rabbit_found = rabbit_found_;
  out.fam_room_documents_read = fam_room_documents_read_;
  return out;
}

search::LevelAdvanceCheck SearchRuntime::check_level_advance() const {
  return search::check_level_advance(*catalog_, state_, rule_hooks_);
}

int SearchRuntime::select_bar_talk_case() const {
  return search::select_bar_talk_case(*catalog_, state_);
}

std::vector<search::FamTalkChoiceOption> SearchRuntime::fam_talk_choices() const {
  return search::build_fam_talk_choices(state_);
}

std::uint64_t SearchRuntime::event_log_hash() const {
  return search::hash_event_log(event_log_);
}

std::string SearchRuntime::describe_event_log() const {
  return search::describe_events(event_log_);
}

// ---------------------------------------------------------------------------
// Persistence mapping
// ---------------------------------------------------------------------------

ImportReport SearchRuntime::import_profile(const dg::save::ProfileSave& profile) {
  ImportReport report;
  dg::save::ProfileSave sanitized = profile;
  dg::save::sanitize_profile_save(sanitized);
  base_profile_ = sanitized;

  state_ = search::make_initial_state(*catalog_);
  draw_rng_ = search::DeterministicRng(options_.draw_seed);
  event_log_.clear();

  // ---- level + round (clearRoundIndex mirrors the cleared round) ----
  int max_level = 1;
  for (const auto& level : catalog_->levels) {
    if (level.level_index > max_level) max_level = level.level_index;
  }
  int level = sanitized.game_level;
  if (level <= 0) {
    level = 1;
    report.game_level_clamped = true;
    report.warnings.push_back("gameLevel <= 0 seeded to 1");
  } else if (level > max_level) {
    level = max_level;
    report.game_level_clamped = true;
    report.warnings.push_back("gameLevel above catalog max clamped to " +
                              std::to_string(max_level));
  } else if (catalog_->find_level(level) == nullptr) {
    while (level > 1 && catalog_->find_level(level) == nullptr) --level;
    report.game_level_clamped = true;
    report.warnings.push_back("gameLevel missing from catalog; clamped to " +
                              std::to_string(level));
  }
  state_.game_level = level;

  const auto* level_def = catalog_->find_level(level);
  int max_round = 0;
  if (level_def != nullptr && !level_def->rounds.empty()) {
    max_round = static_cast<int>(level_def->rounds.size()) - 1;
  }
  int round = clamp_int(sanitized.clear_round_index, 0, kMaxCounter);
  if (round > max_round) {
    round = max_round;
    report.round_index_clamped = true;
    report.warnings.push_back("clearRoundIndex exceeds level rounds; clamped to " +
                              std::to_string(max_round));
  }
  state_.current_round_index = round;
  state_.fam_table_level = 0;
  if (level_def != nullptr && !level_def->rounds.empty()) {
    search::sync_round_from_level(*catalog_, state_, round);
  }

  // ---- unlocked drinks: initial catalog drinks union persisted ids ----
  std::vector<int> drinks = catalog_->main.initial_unlocked_drinks;
  for (const auto& token : sanitized.unlocked_drink_ids) {
    int id = 0;
    if (!parse_uint_token(token, id)) {
      ++report.invalid_drink_tokens;
      continue;
    }
    drinks.push_back(id);
  }
  std::sort(drinks.begin(), drinks.end());
  drinks.erase(std::unique(drinks.begin(), drinks.end()), drinks.end());
  state_.unlocked_drinks = std::move(drinks);
  if (report.invalid_drink_tokens > 0) {
    report.warnings.push_back(std::to_string(report.invalid_drink_tokens) +
                              " invalid unlockedDrinkIDs token(s) dropped");
  }

  // ---- skill item ranks (map key -> (skill_id, rank) pairs) ----
  state_.skill_ranks.clear();
  for (const auto& kv : sanitized.skill_item_ranks) {
    int skill_id = 0;
    if (!parse_uint_token(kv.first, skill_id)) {
      ++report.invalid_skill_rank_keys;
      continue;
    }
    const int rank = clamp_int(kv.second, 0, kMaxCounter);
    if (rank <= 0) continue;
    bool replaced = false;
    for (auto& entry : state_.skill_ranks) {
      if (entry.first == skill_id) {
        entry.second = rank;
        replaced = true;
        break;
      }
    }
    if (!replaced) state_.skill_ranks.emplace_back(skill_id, rank);
  }
  std::sort(state_.skill_ranks.begin(), state_.skill_ranks.end(),
            [](const std::pair<int, int>& lhs, const std::pair<int, int>& rhs) {
              return lhs.first < rhs.first;
            });
  if (report.invalid_skill_rank_keys > 0) {
    report.warnings.push_back(std::to_string(report.invalid_skill_rank_keys) +
                              " non-numeric skillItemRanks key(s) dropped");
  }

  // ---- string collections (interned into stable storage) ----
  state_.acquired_tips.clear();
  for (const auto& token : sanitized.acquired_tip_ids) {
    add_unique_view(state_.acquired_tips, intern(token));
  }
  state_.seen_paintings.clear();
  for (const auto& token : sanitized.seen_painting_ids) {
    add_unique_view(state_.seen_paintings, intern(token));
  }
  state_.owned_key_items.clear();
  for (const auto& token : sanitized.owned_key_item_ids) {
    add_unique_view(state_.owned_key_items, intern(token));
  }
  state_.ever_acquired_key_items.clear();
  for (const auto& token : sanitized.ever_acquired_key_item_ids) {
    add_unique_view(state_.ever_acquired_key_items, intern(token));
  }
  for (const auto owned : state_.owned_key_items) {
    if (!contains_view(state_.ever_acquired_key_items, owned)) {
      state_.ever_acquired_key_items.push_back(owned);
      ++report.owned_key_items_merged_into_ever;
    }
  }

  // ---- endings (decimal int32 ids, matching AchieveEnding +0x168) ----
  state_.endings_achieved.clear();
  for (const auto& token : sanitized.achieved_ending_ids) {
    int id = 0;
    if (!parse_int32_token(token, id)) {
      ++report.invalid_ending_tokens;
      continue;
    }
    state_.endings_achieved.push_back(id);
  }
  std::sort(state_.endings_achieved.begin(), state_.endings_achieved.end());
  state_.endings_achieved.erase(
      std::unique(state_.endings_achieved.begin(), state_.endings_achieved.end()),
      state_.endings_achieved.end());
  if (report.invalid_ending_tokens > 0) {
    report.warnings.push_back(std::to_string(report.invalid_ending_tokens) +
                              " invalid achievedEndingIDs token(s) dropped");
  }

  // ---- scalar mirrored fields ----
  state_.coins = clamp_int(sanitized.coins, 0, kMaxCounter);
  state_.level_win_count = clamp_int(sanitized.level_win_count, 0, kMaxCounter);
  state_.fam_in_room = sanitized.fam_in_room;
  state_.fam_room_morning_talk = sanitized.fam_room_morning_talk_pending;

  // ---- derived g03 session predicate fields ----
  // Save stores only bInProgress + bWin (no "None"); adapter mapping: when not
  // in progress and win == false, last_result = None (never played / idle)
  // rather than Lose (r18 report Unknowns; no native None-state encoding).
  const auto& ps = sanitized.search;
  state_.search_active = ps.in_progress;
  state_.suspended_search = false;
  state_.search_resumed = false;
  state_.is_won = ps.win;
  if (ps.in_progress) {
    state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::Lose;
  } else {
    state_.last_result = ps.win ? search::SearchResult::Win : search::SearchResult::None;
  }
  state_.lose_search = state_.last_result == search::SearchResult::Lose;
  state_.bar_drink_used = ps.bar_drink_used;

  // ---- adapter-owned fields ----
  player_alcohol_ = clamp_double(ps.player_alcohol, 0.0, static_cast<double>(kMaxCounter));
  fam_alcohol_ = clamp_double(ps.fam_alcohol, 0.0, static_cast<double>(kMaxCounter));
  int seed_max = catalog_->main.max_search_available_count;
  if (seed_max < 0) seed_max = 0;
  seed_max = clamp_int(seed_max, 0, kMaxCounter);
  // Raw profile values decide "fresh" so an in-memory negative remaining count
  // (native signed int32) is not mistaken for a sanitized 0/default save.
  const bool fresh_counts = (profile.search.max_search_count == 0 &&
                             profile.search.remaining_search_count == 0);
  max_search_count_ = clamp_int(ps.max_search_count, 0, kMaxCounter);
  if (max_search_count_ == 0) max_search_count_ = seed_max;
  // Native sm+0x78 is a signed int32 (can be negative after ReduceSearchCount
  // or larger than max if written externally); keep the raw value within the
  // defensive counter bound. Read from the argument (not sanitized, which
  // clamps < 0) so an in-memory caller can carry the recovered signed value.
  remaining_search_count_ =
      clamp_int(profile.search.remaining_search_count, -kMaxCounter, kMaxCounter);
  if (fresh_counts) remaining_search_count_ = max_search_count_;
  state_.search_available_count = remaining_search_count_;
  state_.skip_next_search_cost_reduction = false;  // transient native sm+0x159
  lock_drink_ = ps.lock_drink;
  reset_glass_location_ = ps.reset_glass_location;
  fam_room_documents_read_ = ps.fam_room_documents_read;

  rabbit_spot_name_.clear();
  if (!ps.rabbit_spot_name.empty()) {
    const auto* spot = catalog_->find_spot(ps.rabbit_spot_name);
    if (spot != nullptr && spot->is_rabbit) {
      rabbit_spot_name_ = std::string(spot->spot_short);
    } else {
      ++report.invalid_rabbit_spot_name;
      report.warnings.push_back("rabbitSpotName is not a known rabbit spot; cleared");
    }
  }
  rabbit_found_ = ps.rabbit_found;

  // ---- adapter-owned acquisition maps / lists ----
  each_round_win_counts_ = sanitized.each_round_win_counts;
  has_acquired_rabbit_memo_ = sanitized.has_acquired_rabbit_memo;

  // ---- authoritative soul state on SearchState (p06 D06/D10) ----
  // Native AcquiredSoulCounts is a sparse id -> int32 map; owned souls derive
  // from count > 0 only. The recent list never confers ownership. Read the
  // raw argument lists so native duplicate ids survive in-memory (r04's JSON
  // sanitizer still normalizes persisted JSON lists) and enforce the native
  // recent cap of 5, dropping the oldest entries (front of the old->new list).
  state_.acquired_soul_counts.clear();
  state_.owned_souls.clear();
  state_.ever_acquired_souls.clear();
  {
    std::size_t kept = 0;
    for (const auto& kv : profile.acquired_soul_counts) {
      if (kept >= dg::save::kMaxIdEntries) break;
      if (!valid_id_token_runtime(kv.first)) continue;
      const int count = clamp_int(kv.second, -kMaxCounter, kMaxCounter);
      state_.set_acquired_soul_count(intern(kv.first), count);
      ++kept;
    }
  }
  // owned_souls/ever_acquired_souls are catalog-derived views of count > 0.
  // The sparse acquired_soul_counts map above keeps unknown/zero/negative ids
  // verbatim for round-tripping, but only catalog souls enter the views.
  state_.owned_souls.clear();
  state_.ever_acquired_souls.clear();
  for (const auto& soul : catalog_->souls) {
    if (state_.acquired_soul_count(soul.soul_id) <= 0) continue;
    state_.owned_souls.push_back(soul.soul_id);
    state_.ever_acquired_souls.push_back(soul.soul_id);
  }
  state_.pending_next_round_soul_ids.clear();
  for (const auto& token : profile.pending_next_round_soul_ids) {
    if (state_.pending_next_round_soul_ids.size() >= dg::save::kMaxIdEntries) break;
    if (!valid_id_token_runtime(token)) continue;
    state_.pending_next_round_soul_ids.push_back(intern(token));
  }
  state_.recent_acquired_soul_ids.clear();
  {
    std::vector<std::string> recent_valid;
    for (const auto& token : profile.recent_acquired_soul_ids) {
      if (!valid_id_token_runtime(token)) continue;
      recent_valid.push_back(token);
      if (recent_valid.size() > dg::save::kMaxIdEntries) {
        recent_valid.erase(recent_valid.begin());
      }
    }
    if (recent_valid.size() > static_cast<std::size_t>(search::kNativeRecentSoulCap)) {
      const std::size_t drop =
          recent_valid.size() - static_cast<std::size_t>(search::kNativeRecentSoulCap);
      report.recent_soul_ids_truncated = static_cast<int>(drop);
      recent_valid.erase(recent_valid.begin(), recent_valid.begin() + drop);
      report.warnings.push_back("recentAcquiredSoulIDs truncated to native cap 5");
    }
    for (const auto& token : recent_valid) {
      state_.recent_acquired_soul_ids.push_back(intern(token));
    }
  }

  // ---- assignments: keep when valid, regenerate via recovered native placement ----
  // Soul regeneration needs the populated SearchState context (level, win
  // count, acquired counts, unlocked drinks, result pool), so it runs after
  // the state fields above are authoritative.
  soul_assignments_.clear();
  if (ps.soul_assignments.empty()) {
    soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
    report.soul_assignments_regenerated = true;
  } else {
    const auto errors = validate_soul_assignments(*catalog_, ps.soul_assignments);
    if (errors.empty()) {
      soul_assignments_ = ps.soul_assignments;
    } else {
      report.dropped_soul_assignments = static_cast<int>(ps.soul_assignments.size());
      soul_assignments_ = build_soul_assignments(*catalog_, state_, options_.assignments);
      report.soul_assignments_regenerated = true;
      report.warnings.push_back("soulAssignments invalid (" + errors.front() +
                                "); regenerated");
    }
  }

  rabbit_assignments_.clear();
  if (ps.rabbit_assignments.empty()) {
    rabbit_assignments_ = build_rabbit_assignments(*catalog_, options_.assignments);
    report.rabbit_assignments_regenerated = true;
  } else {
    const auto errors = validate_rabbit_assignments(*catalog_, ps.rabbit_assignments);
    if (errors.empty()) {
      rabbit_assignments_ = ps.rabbit_assignments;
    } else {
      report.dropped_rabbit_assignments = static_cast<int>(ps.rabbit_assignments.size());
      rabbit_assignments_ = build_rabbit_assignments(*catalog_, options_.assignments);
      report.rabbit_assignments_regenerated = true;
      report.warnings.push_back("rabbitAssignments invalid (" + errors.front() +
                                "); regenerated");
    }
  }

  // ---- visited rabbits rebuilt from face_down=false + rabbitSpotName ----
  // Native bFound == true (discovered) maps to r04 face_down == false.
  state_.visited_rabbits.clear();
  for (const auto& assignment : rabbit_assignments_) {
    if (assignment.face_down) continue;
    const auto* spot = catalog_->find_spot(assignment.spot_name);
    if (spot != nullptr && spot->is_rabbit) {
      add_unique_view(state_.visited_rabbits, spot->spot_short);
    }
  }
  if (rabbit_found_ && !rabbit_spot_name_.empty()) {
    const auto* spot = catalog_->find_spot(rabbit_spot_name_);
    if (spot != nullptr && spot->is_rabbit) {
      add_unique_view(state_.visited_rabbits, spot->spot_short);
    }
  }

  last_import_report_ = report;
  return report;
}

void SearchRuntime::export_into(dg::save::ProfileSave& out) const {
  out.clear_round_index = clamp_int(state_.current_round_index, 0, kMaxCounter);

  out.unlocked_drink_ids.clear();
  {
    std::vector<int> drinks;
    for (const int id : state_.unlocked_drinks) {
      if (id >= 0) drinks.push_back(id);
    }
    std::sort(drinks.begin(), drinks.end());
    drinks.erase(std::unique(drinks.begin(), drinks.end()), drinks.end());
    for (const int id : drinks) out.unlocked_drink_ids.push_back(std::to_string(id));
  }

  out.achieved_ending_ids.clear();
  {
    std::vector<int> endings = state_.endings_achieved;
    std::sort(endings.begin(), endings.end());
    endings.erase(std::unique(endings.begin(), endings.end()), endings.end());
    for (const int id : endings) out.achieved_ending_ids.push_back(std::to_string(id));
  }

  out.acquired_tip_ids.clear();
  for (const auto tip : state_.acquired_tips) {
    const std::string token(tip);
    if (!contains_string(out.acquired_tip_ids, token)) out.acquired_tip_ids.push_back(token);
  }

  out.seen_painting_ids.clear();
  for (const auto painting : state_.seen_paintings) {
    const std::string token(painting);
    if (!contains_string(out.seen_painting_ids, token)) {
      out.seen_painting_ids.push_back(token);
    }
  }

  // Native Save writes OwnedKeyItemIDs as owned keys minus the transient
  // KeyItemsReturnedThisWin list (+0xe8, per-win, not persisted).
  out.owned_key_item_ids.clear();
  for (const auto key : state_.owned_key_items) {
    const std::string token(key);
    if (std::find(state_.key_items_returned_this_win.begin(),
                  state_.key_items_returned_this_win.end(),
                  key) != state_.key_items_returned_this_win.end()) {
      continue;
    }
    if (!contains_string(out.owned_key_item_ids, token)) {
      out.owned_key_item_ids.push_back(token);
    }
  }
  out.ever_acquired_key_item_ids.clear();
  for (const auto key : state_.ever_acquired_key_items) {
    const std::string token(key);
    if (!contains_string(out.ever_acquired_key_item_ids, token)) {
      out.ever_acquired_key_item_ids.push_back(token);
    }
  }

  // Soul acquisition state is authoritative on SearchState (p06 D06/D10).
  out.pending_next_round_soul_ids.clear();
  for (const auto id : state_.pending_next_round_soul_ids) {
    out.pending_next_round_soul_ids.emplace_back(id);
  }
  out.recent_acquired_soul_ids.clear();
  for (const auto id : state_.recent_acquired_soul_ids) {
    out.recent_acquired_soul_ids.emplace_back(id);
  }
  out.acquired_soul_counts.clear();
  for (const auto& entry : state_.acquired_soul_counts) {
    const std::string key(entry.first);
    if (!valid_id_token_runtime(key)) continue;
    out.acquired_soul_counts[key] = clamp_int(entry.second, -kMaxCounter, kMaxCounter);
  }
  out.each_round_win_counts = each_round_win_counts_;

  auto& s = out.search;
  s.in_progress = state_.search_active || state_.suspended_search;
  s.win = state_.is_won;
  s.player_alcohol = player_alcohol_;
  s.fam_alcohol = fam_alcohol_;
  s.remaining_search_count = remaining_search_count_;
  s.max_search_count = max_search_count_;
  s.lock_drink = lock_drink_;
  s.reset_glass_location = reset_glass_location_;
  s.soul_assignments = soul_assignments_;
  s.rabbit_spot_name = rabbit_spot_name_;
  s.rabbit_found = rabbit_found_;
  s.rabbit_assignments = rabbit_assignments_;
  s.fam_room_documents_read = fam_room_documents_read_;
  s.bar_drink_used = state_.bar_drink_used;

  out.has_acquired_rabbit_memo = has_acquired_rabbit_memo_;
  out.coins = clamp_int(state_.coins, 0, kMaxCounter);
  out.game_level = state_.game_level;
  out.level_win_count = clamp_int(state_.level_win_count, 0, kMaxCounter);

  out.skill_item_ranks.clear();
  for (const auto& entry : state_.skill_ranks) {
    if (entry.second <= 0) continue;
    out.skill_item_ranks[std::to_string(entry.first)] =
        clamp_int(entry.second, 0, kMaxCounter);
  }

  out.fam_room_morning_talk_pending = state_.fam_room_morning_talk;
  out.fam_in_room = state_.fam_in_room;

  // Pass-through fields (deliberately NOT touched here):
  //   last_saved_time, current_skill_item_ids, ending_ids_reached_this_run,
  //   read_tip_ids, has_seen_fam_rule_suggest,
  //   has_seen_drink_deck_help, has_seen_first_play_help, has_seen_level_help,
  //   has_seen_fam_trick_help, has_pressed_challenge_button, one_night_count,
  //   player_level, total_xp, run_alcohol_consumed, seen_skill_ranks,
  //   has_won_against_fam, bar_drink_bonus_pending.
}

dg::save::ProfileSave SearchRuntime::export_profile() const {
  dg::save::ProfileSave out = base_profile_;
  export_into(out);
  return out;
}

bool SearchRuntime::persist() {
  if (!runtime_hooks_.persist_profile) return false;
  return runtime_hooks_.persist_profile(export_profile());
}

// ---------------------------------------------------------------------------
// Event recording + adapter state sync helpers
// ---------------------------------------------------------------------------

void SearchRuntime::record(const std::vector<search::SearchEvent>& events) {
  for (const auto& event : events) {
    event_log_.push_back(event);
    if (runtime_hooks_.on_event) runtime_hooks_.on_event(event);
  }
}

void SearchRuntime::note_soul_acquired(const std::string& soul_id) {
  // The host acquire path (search::acquire_soul) already increments the
  // authoritative SearchState acquired_soul_counts map (>0) and appends the
  // id old->new to recent_acquired_soul_ids (duplicates kept, native cap 5).
  // Do NOT double-count or reorder. The runtime option can only reduce the
  // native cap [0, 5] (0 clears recent history after an acquisition).
  const int limit = options_.recent_soul_history_limit;
  auto& recent = state_.recent_acquired_soul_ids;
  if (static_cast<int>(recent.size()) > limit) {
    recent.erase(recent.begin(),
                 recent.begin() +
                     (static_cast<int>(recent.size()) - limit));
  }
  (void)soul_id;
}

void SearchRuntime::note_rabbit_found(const std::string& canonical_spot, bool memo_shown) {
  rabbit_spot_name_ = canonical_spot;
  rabbit_found_ = true;
  for (auto& assignment : rabbit_assignments_) {
    if (assignment.spot_name == canonical_spot) {
      // Native bFound == true (discovered) maps to r04 face_down == false.
      assignment.face_down = false;
      break;
    }
  }
  if (memo_shown) has_acquired_rabbit_memo_ = true;
}

// ---------------------------------------------------------------------------
// Session flows
// ---------------------------------------------------------------------------

search::ContinueSearchResult SearchRuntime::continue_search() {
  auto result = search::continue_search(*catalog_, state_, rule_hooks_);
  record(result.events);
  return result;
}

search::StartSearchOutcome SearchRuntime::start_search_from_lose() {
  auto result = search::start_search_from_lose(*catalog_, state_);
  record(result.events);
  return result;
}

search::StartSearchOutcome SearchRuntime::start_search_from_win() {
  auto result = search::start_search_from_win(*catalog_, state_);
  record(result.events);
  return result;
}

void SearchRuntime::suspend_search() {
  search::suspend_search(state_);
}

// ---------------------------------------------------------------------------
// Interaction / soul / bar / painting / rabbit / fam-room wrappers
// ---------------------------------------------------------------------------

search::InteractionOutcome SearchRuntime::execute_interaction(std::string_view spot_short) {
  auto out = search::execute_interaction(*catalog_, state_, spot_short, rule_hooks_);
  record(out.events);
  if (!out.ok) return out;

  if (out.flow == search::InteractionFlow::Rabbit) {
    const auto* spot = catalog_->find_spot(spot_short);
    if (spot != nullptr && spot->is_rabbit) {
      note_rabbit_found(std::string(spot->spot_short),
                        event_has_type(out.events, search::EventType::RabbitMemoShown));
    }
  } else if (out.flow == search::InteractionFlow::FamRoomDocuments) {
    // Parameterless dispatch chooses choice 1 (Read) in g03.
    fam_room_documents_read_ = true;
  } else if (out.flow == search::InteractionFlow::FamRoomExit) {
    // Parameterless dispatch chooses choice 1; consume pending morning talk.
    if (has_morning_exit_event(out.events)) state_.fam_room_morning_talk = false;
  }
  return out;
}

search::SoulSpotOffers SearchRuntime::souls_available_at_spot(std::string_view spot_short) {
  auto out = search::souls_available_at_spot(*catalog_, state_, spot_short, rule_hooks_);
  record(out.events);
  return out;
}

search::SoulPoolResult SearchRuntime::build_soul_draw_pool() {
  // Legacy host-level pool helper (not the native DrawSearchAssignments spot
  // draw); retained for explicit diagnostic queries only.
  auto out = search::build_soul_draw_pool(*catalog_, state_, rule_hooks_);
  record(out.events);
  return out;
}

search::SoulDrawResult SearchRuntime::draw_souls(int count) {
  // Legacy host diagnostic weighted sampler; no SearchRuntime flow calls this.
  // Recovered soul placement is build_soul_assignments().
  auto out = search::draw_souls(*catalog_, state_, count, draw_rng_, rule_hooks_);
  record(out.events);
  return out;
}

search::AcquireSoulResult SearchRuntime::acquire_soul(std::string_view soul_id) {
  auto result = search::acquire_soul(*catalog_, state_, soul_id, rule_hooks_);
  record(result.events);
  if (result.ok) {
    const auto* soul = catalog_->find_soul(soul_id);
    if (soul != nullptr) note_soul_acquired(std::string(soul->soul_id));
  }
  return result;
}

search::AcquireSoulResult SearchRuntime::collect_soul_at_spot(std::string_view spot_short,
                                                              std::string_view soul_id) {
  auto result = search::collect_soul_at_spot(*catalog_, state_, spot_short, soul_id,
                                             rule_hooks_);
  record(result.events);
  if (result.ok) {
    const auto* soul = catalog_->find_soul(soul_id);
    if (soul != nullptr) note_soul_acquired(std::string(soul->soul_id));
  }
  return result;
}

std::vector<search::SearchEvent> SearchRuntime::reject_soul(std::string_view soul_id) {
  auto events = search::reject_soul(*catalog_, state_, soul_id);
  record(events);
  return events;
}

search::KeyGrantResult SearchRuntime::grant_key_item(std::string_view key_item_id) {
  auto result = search::grant_key_item(*catalog_, state_, key_item_id);
  record(result.events);
  return result;
}

search::KeyAcquireFlowResult SearchRuntime::key_acquire_flow(std::string_view soul_id) {
  auto result = search::key_acquire_flow(*catalog_, state_, soul_id);
  record(result.events);
  return result;
}

search::StoolOutcome SearchRuntime::resolve_stool_flow() {
  auto out = search::resolve_stool_flow(*catalog_, state_);
  record(out.events);
  return out;
}

search::FamTalkChoiceResult SearchRuntime::execute_fam_talk_choice(
    search::FamTalkChoice choice) {
  auto out = search::execute_fam_talk_choice(*catalog_, state_, choice, rule_hooks_);
  record(out.events);
  return out;
}

bool SearchRuntime::apply_challenge_mood(int level) {
  return search::apply_challenge_mood(*catalog_, state_, level);
}

search::BarDrinkResult SearchRuntime::perform_bar_drink() {
  auto result = search::perform_bar_drink(*catalog_, state_);
  record(result.events);
  return result;
}

search::PaintingResult SearchRuntime::resolve_painting(std::string_view spot_short) {
  auto result = search::resolve_painting(*catalog_, state_, spot_short);
  record(result.events);
  return result;
}

search::RabbitResult SearchRuntime::resolve_rabbit(std::string_view spot_short) {
  auto result = search::resolve_rabbit(*catalog_, state_, spot_short, rule_hooks_);
  record(result.events);
  if (result.ok) {
    const auto* spot = catalog_->find_spot(spot_short);
    if (spot != nullptr && spot->is_rabbit) {
      note_rabbit_found(std::string(spot->spot_short), result.memo_shown);
    }
  }
  return result;
}

search::FamRoomDoorResult SearchRuntime::interact_back_room_door() {
  auto result = search::interact_back_room_door(*catalog_, state_);
  record(result.events);
  return result;
}

search::FamRoomDoorResult SearchRuntime::choose_fam_room_door(int choice) {
  auto result = search::choose_fam_room_door(*catalog_, state_, choice);
  record(result.events);
  return result;
}

search::FamRoomExitResult SearchRuntime::choose_fam_room_exit(int choice) {
  auto result = search::choose_fam_room_exit(*catalog_, state_, choice);
  record(result.events);
  if (result.ran_morning_event) {
    state_.fam_room_morning_talk = false;  // pending morning talk consumed
  }
  return result;
}

search::TutorialResult SearchRuntime::resolve_fam_room_memo() {
  auto result = search::resolve_fam_room_memo(*catalog_, state_);
  record(result.events);
  return result;
}

std::vector<search::SearchEvent> SearchRuntime::resolve_fam_room_documents(int choice) {
  auto events = search::resolve_fam_room_documents(*catalog_, state_, choice);
  record(events);
  if (choice == 1) fam_room_documents_read_ = true;
  return events;
}

std::vector<search::SearchEvent> SearchRuntime::resolve_door_to_toilet() {
  auto events = search::resolve_door_to_toilet(*catalog_, state_);
  record(events);
  return events;
}

std::vector<search::SearchEvent> SearchRuntime::resolve_tips_spot() {
  auto events = search::resolve_tips_spot(*catalog_, state_);
  record(events);
  return events;
}

search::ItemGetResult SearchRuntime::resolve_key_spot(std::string_view key_item_id) {
  auto result = search::resolve_key_spot(*catalog_, state_, key_item_id);
  record(result.events);
  return result;
}

search::DoorToBarResult SearchRuntime::resolve_door_to_bar() {
  auto result = search::resolve_door_to_bar(*catalog_, state_);
  record(result.events);
  return result;
}

// ---------------------------------------------------------------------------
// Level progression wrappers
// ---------------------------------------------------------------------------

search::LevelAdvanceResult SearchRuntime::advance_level() {
  auto result = search::advance_level(*catalog_, state_, rule_hooks_);
  record(result.events);
  return result;
}

search::LevelWinResult SearchRuntime::record_level_win() {
  const int round_key = std::max(0, state_.current_round_index);
  auto result = search::record_level_win(*catalog_, state_);
  record(result.events);
  if (catalog_->find_level(result.level) != nullptr) {
    // Adapter mapping: g03 increments level_win_count only for known levels;
    // mirror the win into r04 eachRoundWinCounts keyed by decimal round index.
    int& count = each_round_win_counts_[std::to_string(round_key)];
    if (count < kMaxCounter) ++count;
  }
  return result;
}

bool SearchRuntime::sync_round_from_level(int round_index) {
  return search::sync_round_from_level(*catalog_, state_, round_index);
}

}  // namespace dg::gameplay::search_runtime
