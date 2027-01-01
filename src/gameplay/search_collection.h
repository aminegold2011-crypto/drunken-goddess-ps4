// Drunken Goddess Reflux PS4 port - recovered search-mode and collection rules
// (p06 U01-U21; originally scaffolded as task g03).
//
// This module implements the recovered search/collection rules over the
// extracted DataAssets:
//   * catalog of the extracted search-relevant DataAssets (souls, interact
//     points, map actors, key items, tips, game levels, search rules, drinks);
//   * search-mode state model and completion tracking;
//   * SearchControls evaluation from the IMC_Search mapping table and
//     DT_TargetPreset_Interact targeting filters;
//   * interact-object availability, contextual action text and script dispatch;
//   * soul eligibility (0x144e2f600) / native draw (0x144e2c080,
//     0x144e2a3f0) / acquisition (0x144e293e0) / rejection;
//   * recovered event-script flows (search entry, stool, fam talk, bar
//     drink and talk-case selection, paintings, rabbits, fam room, door to bar,
//     tips, key items, key-soul acquisition);
//   * level progression (advance condition 0x144e2e820, key item loss/return,
//     win counts).
//
// Evidence conventions:
//   * Confirmed  - recovered native rule/predicate (exe address and vectors in
//                  docs/gameplay/search_rules_recovered.md) or typed field
//                  values from analysis/gameplay/extracted/data/*.json.
//   * High       - direct projection of verified fields/commands with a simple
//                  derived mapping (for example fixed-spot soul -> mirror spot).
//   * Medium     - reference semantics bounded by a documented caveat/blocker
//                  (unresolved_mechanics()) and replaceable via RuleHooks.
//   * Low/Blocked- ambiguous mechanics isolated behind hooks or reported only.
//
// Every emitted SearchEvent carries a rule_id documented in evidence_table();
// tests enforce that invariant for every trace. Default data tables in
// search_collection_data.inc are generated deterministically from the extracted
// JSON by tools/gameplay/gen_search_collection_data.py.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::gameplay::search {

struct RuleHooks;

// ---------------------------------------------------------------------------
// Confidence, evidence and unresolved mechanics
// ---------------------------------------------------------------------------

enum class Confidence : std::uint8_t { Confirmed = 0, High, Medium, Low, Blocked };
const char* confidence_name(Confidence value);

struct EvidenceRef {
  std::string_view rule_id;
  std::string_view source;
  std::string_view locator;
  Confidence confidence = Confidence::Medium;
  std::string_view note;
};

const std::vector<EvidenceRef>& evidence_table();
const EvidenceRef* find_evidence(std::string_view rule_id);

struct UnresolvedMechanic {
  std::string_view id;        // "U01"...
  std::string_view title;
  std::string_view unknown;   // exact missing formula/semantic
  std::string_view handling;  // how this module isolates it
  std::string_view follow_up; // exact next investigation
  std::vector<std::string_view> rule_ids;
};

// unresolved_mechanics() now lists only the slots that still carry an open
// residual blocker. The full 21-slot U01-U21 ledger (evidence + residual +
// status) stays available through resolved_mechanics() with stable ids.
const std::vector<UnresolvedMechanic>& unresolved_mechanics();
const UnresolvedMechanic* find_unresolved(std::string_view id);

struct ResolvedMechanic {
  std::string_view id;        // "U01"..."U21"
  std::string_view title;
  std::string_view status;    // "resolved" | "resolved_with_residual"
  std::string_view evidence;  // recovered exe addresses / cooked data
  std::string_view residual;  // remaining caveat/blocker or "None; ..."
  std::vector<std::string_view> rule_ids;
};
const std::vector<ResolvedMechanic>& resolved_mechanics();
const ResolvedMechanic* find_resolved(std::string_view id);

// ---------------------------------------------------------------------------
// Catalog types (generated from extracted DataAssets + b10 tables)
// ---------------------------------------------------------------------------

enum class SoulCategory : std::uint8_t { Unknown = 0, Common, Special, Unique };
const char* soul_category_name(SoulCategory value);

enum class InteractActorClass : std::uint8_t { Unknown = 0, Reward, Rabbit, ApproachMessage };
const char* interact_actor_class_name(InteractActorClass value);

struct DrinkDef {
  int drink_id = 0;
  std::string_view name_key;
  int alcohol = 0;
  bool is_special = false;
  bool draw_only_by_transform = false;
  bool alcohol_follows_bartender = false;
  // Native data asset +0x30 bIsEnabled (C02 0x144dcdac0 filter). Data assets
  // in the shipped catalog are enabled unless explicitly disabled.
  bool enabled = true;
};

struct WeightedSkillCandidate {
  int skill_id = 0;
  int weight = 0;
};

struct SpecialDrinkRateBoost {
  int drink_id = 0;
  double multiplier = 1.0;
};

struct SoulConditionDef {
  bool present = false;
  int min_game_level = 0;
  std::vector<int> allowed_game_levels;
  int required_level_win_count = 0;
  std::vector<std::string_view> required_soul_ids;
  int required_unlocked_special_drink_count = 0;
  std::string_view required_tip_id;
  // Native eligibility 0x144e2f600 fields (p06 U04).
  int min_phase = 0;             // soul+0x120
  bool required_flag = false;    // soul+0x138 (FinalFlagSatisfied lookup)
  bool final_level_gate = false; // soul+0x198 (blocks when HasFinalLevelFlag)
};

struct SoulAcquireEffectDef {
  bool present = false;
  std::vector<std::string_view> grant_key_items;
  std::vector<int> unlock_drinks;
  std::vector<int> rank_up_skill_items;
  int rank_up_to = 0;
};

struct SoulPassiveEffectDef {
  bool present = false;
  int alcohol_max_bonus = 0;
  int hand_limit_bonus = 0;
  int free_change_count_bonus = 0;
};

struct SoulNextRoundEffectDef {
  bool present = false;
  int required_alcohol_offset = 0;
  int alcohol_max_bonus = 0;
  bool has_coin_gained_multiplier = false;
  double coin_gained_multiplier = 0.0;
  int free_change_count_bonus = 0;
  int draw_skill_item_count = 0;
  std::vector<WeightedSkillCandidate> draw_skill_item_candidates;
  std::vector<SpecialDrinkRateBoost> special_drink_rate_boosts;
};

struct SoulDef {
  std::string_view asset_name;
  std::string_view soul_id;
  SoulCategory category = SoulCategory::Unknown;
  // Native byte soul+0x30 (p06 U04). Catalog entries default enabled.
  bool enabled = true;
  // Native gate 0x144e36370(soul+0x1d8): true suppresses appending the soul to
  // the pending-next-round spawn list (soul+0x108). Default struct values make
  // the gate true; set false to model a soul that appends.
  bool suppress_pending_next_round = true;
  std::string_view name_key;
  std::string_view description_main_key;
  std::string_view description_sub_key;
  std::string_view accept_description_key;
  bool has_required_coin = false;
  int required_coin = 0;
  bool guaranteed = false; // bGuaranteedWhenAvailable
  int draw_weight = 0;     // 0 when absent (common/unfixed specials/Ice)
  std::string_view draw_series_id;
  std::string_view appear_on; // "", "Win", "Lose"
  std::vector<std::string_view> fixed_spots; // spot short names
  SoulConditionDef appear_condition;
  SoulAcquireEffectDef acquire_effect;
  std::string_view acquire_script; // short script name or ""
  SoulPassiveEffectDef passive_effect;
  SoulNextRoundEffectDef next_round_effect;
  std::string_view accept_text_key;
  std::string_view reject_text_key;
};

struct TipDef {
  std::string_view id;
  std::string_view text_key;
  std::string_view text_table; // "" when TextTable is None
  bool override_list_text = false;
};

struct KeyItemDef {
  std::string_view asset_name;
  std::string_view key_item_id;
  std::string_view name_key;
  std::string_view description_key;
  std::string_view display_spot; // short spot name
  bool has_icon = false;
  std::vector<int> unlock_drinks_on_first_grant;
  // Skill item id from GrantOnFamDefeatedBy; 0 when absent.
  int grant_on_fam_defeated_by_skill = 0;
};

struct InteractPointDef {
  std::string_view asset_name;
  std::string_view spot_id;    // EBCS_SearchModeInteractPointID::X
  std::string_view spot_short; // X
  std::string_view script;     // script short name
  bool enabled = true;         // !bIsEnabled
  std::string_view appear_on;  // "", "Win", "Lose"
  std::string_view hidden_painting_material;
  std::vector<std::string_view> hidden_painting_source_materials;
};

struct InteractSpotDef {
  std::string_view spot_short;
  std::string_view actor_name;
  std::string_view asset_name; // DA name or ""
  std::string_view script;     // resolved script short name or ""
  InteractActorClass actor_class = InteractActorClass::Unknown;
  bool is_rabbit = false;
  bool has_data_asset = false;
  bool default_enabled = true;
  std::string_view appear_on; // "", "Win", "Lose" (DA or actor flag)
  bool can_interact_when_lose = false;
  bool inside_fam_room = false;
  bool only_from_front = false;
  double front_yaw_offset = 0.0;
  bool show_hint_outline_without_aura = false;
  std::string_view required_key_item;
  std::string_view focusing_text;
  std::string_view action_text;
  std::string_view action_text_while_fam_in_room;
};

struct LevelRoundDef {
  int internal_level = 0;
  int fam_table_level = 0;
  int fam_alcohol_max = 0;
  int reroll_cost_base_override = 0;
};

struct AdvanceConditionDef {
  bool enabled = true;
  bool require_script_approval = false;
  std::vector<std::string_view> required_key_items;
  int required_level_win_count = 0;
};

struct KeyItemsReturnedDef {
  int level_win_count = 0;
  std::vector<std::string_view> key_items;
};

struct GameLevelDef {
  std::string_view asset_name;
  int level_index = 0;
  bool has_reroll_cost_base = false;
  int reroll_cost_base = 0;
  std::vector<LevelRoundDef> rounds;
  AdvanceConditionDef advance;
  std::vector<std::string_view> key_items_lost_on_level_start;
  std::vector<KeyItemsReturnedDef> key_items_returned_on_win;
  std::string_view search_bgm;
};

struct SearchRuleDef {
  int initial_alcohol_max = 0;
  std::vector<int> initial_unlocked_drinks;
  int max_search_available_count = 0;
  int search_available_count_denominator = 0;
  std::vector<std::string_view> escape_special_soul_ids;
  int self_destruct_trick = 0;
  int self_destruct_use_count = 0;
  int check_skill_item = 0;
};

// Recovered U07 modifier kinds from the shipping exe (IMC_Search exports).
enum class InputModifierKind : std::uint8_t {
  DeadZone = 0,
  Scalar = 1,
  SwizzleAxis = 2,
  Negate = 3,
  LookSettings = 4,
};

// Serialized + CDO-default parameters of one InputModifier instance.
// The six-field defaults match the shipping-exe constructors:
//   DeadZone     0x1444bfe90: Lower=0.2f +0x28, Upper=1.0f +0x2c, Type=1 +0x30
//   Scalar       0x1444bffe0: X=Y=Z=1.0 double +0x28/+0x30/+0x38
//   SwizzleAxis  0x1444c0130: Order=0 (YXZ) +0x28
//   Negate       0x1444bff10: bX=bY=bZ=true +0x28/+0x29/+0x2a
//   LookSettings 0x144d0ea10: Device=0 (Mouse) +0x28
struct InputModifierDef {
  InputModifierKind kind = InputModifierKind::DeadZone;
  float dead_zone_lower = 0.2f;
  float dead_zone_upper = 1.0f;
  std::uint8_t dead_zone_type = 1;  // 0 Axial, 1 Radial, 2 UnscaledRadial
  double scalar_x = 1.0;
  double scalar_y = 1.0;
  double scalar_z = 1.0;
  std::uint8_t swizzle_order = 0;   // 0 YXZ, 1 ZYX, 2 XZY, 3 YZX, 4 ZXY, else identity
  bool negate_x = true;
  bool negate_y = true;
  bool negate_z = true;
  std::uint8_t look_device = 0;     // 0 Mouse, 1 Gamepad
};

struct InputMappingDef {
  std::string_view action;
  std::string_view key;
  std::vector<std::string_view> modifiers;
  std::vector<std::string_view> triggers;
  bool inherit_settings = true; // EPlayerMappableKeySettingBehaviors::InheritSettingsFromAction
  // Recovered per-modifier parameters in serialized order (parallel to
  // modifiers; empty on hand-built mappings falls back to CDO defaults).
  std::vector<InputModifierDef> modifier_defs;
};

struct TargetingPresetDef {
  std::string_view package;
  std::string_view trace_type;
  std::string_view trace_channel;
  std::string_view collision_profile;
  double trace_radius = 0.0;
  double trace_length = 0.0;
  double source_offset[3] = {0.0, 0.0, 0.0};
  bool complex_trace = true;
  bool ignore_source_actor = true;
  double occluded_source_offset[3] = {0.0, 0.0, 0.0};
  std::vector<std::string_view> actor_class_filters;
  std::vector<std::string_view> task_order;
  bool sort_by_distance = true;
  bool has_interact_side_filter = true;
};

struct PlayerSearchDefaults {
  double max_walk_speed = 0.0; // BP CharacterMovement CDO base = 105
  double move_speed = 0.0;     // Data_PlayerSearch MoveSpeed = 280.0f (0x438c0000, U13)
  double camera_rotation_speed_rate = 0.0; // Data_PlayerSearch = 1.5f (0x3fc00000, U13)
  double capsule_half_height = 0.0;
  double camera_relative_z = 0.0;
  double spotlight_outer_cone_angle = 0.0;
  double spotlight_attenuation_radius = 0.0;
  double spotlight_intensity = 0.0;
  bool is_won_cdo = true; // BP_Player_Search CDO "Is Won"
  bool data_move_speed_known = false;              // recovered: true (U13)
  bool data_camera_rotation_speed_rate_known = false; // recovered: true (U13)
  std::string_view ui_class;
  std::string_view data_asset;
};

struct Catalog {
  SearchRuleDef main;
  std::vector<DrinkDef> drinks;
  std::vector<GameLevelDef> levels;
  std::vector<InteractPointDef> interact_points;
  std::vector<InteractSpotDef> spots; // Reward + Rabbit actors
  std::vector<std::string_view> approach_messages;
  std::vector<KeyItemDef> key_items;
  std::vector<TipDef> tips;
  std::vector<SoulDef> souls;
  std::vector<InputMappingDef> input_mappings;
  TargetingPresetDef targeting;
  PlayerSearchDefaults player;
  std::vector<std::string_view> search_event_scripts;
  std::vector<std::string_view> limitations;

  const GameLevelDef* find_level(int level_index) const;
  const InteractPointDef* find_interact_point(std::string_view spot_short_or_spot_id) const;
  const InteractSpotDef* find_spot(std::string_view spot_short) const;
  const KeyItemDef* find_key_item(std::string_view key_item_id) const;
  const KeyItemDef* find_key_item_by_asset(std::string_view asset_name) const;
  const TipDef* find_tip(std::string_view id) const;
  const SoulDef* find_soul(std::string_view soul_id) const;
  const SoulDef* find_soul_by_asset(std::string_view asset_name) const;
  const DrinkDef* find_drink(int drink_id) const;
};

const Catalog& default_catalog();

// ---------------------------------------------------------------------------
// Search state model
// ---------------------------------------------------------------------------

enum class SearchResult : std::uint8_t { None = 0, Win = 1, Lose = 2 };
const char* search_result_name(SearchResult value);

struct SearchState {
  // Search-mode session / entry predicates.
  bool search_active = false;    // currently inside search mode
  bool suspended_search = false; // search session suspended (CanResumeSearch reference)
  bool search_resumed = false;   // SearchResumed() predicate used by StartFromLose
  SearchResult last_result = SearchResult::None;
  bool is_won = true; // BP_Player_Search CDO "Is Won" defaults true
  bool lose_search = false; // LoseSearch()
  bool trip_death = false;  // TripDeath()
  bool demo_build = false;  // DemoBuild()

  // Room / conversation context.
  bool fam_in_room = false;           // FamInRoom() progress+0x25c (SetFamInRoom, U06)
  bool player_in_fam_room = false;    // SetPlayerInFamRoom writes sm+0x210 (U06)
  bool fam_room_morning_talk = false; // FamRoomMorningTalk()
  bool bar_drink_used = false;        // BarDrinkUsed()
  int bar_drink_count = 0;

  // Challenge / level context.
  bool challenge_mode = false;
  int challenge_bgm_level = 1; // 1..5, set by SetChallengeBGMLevel
  bool challenge_can_advance5 = false;
  bool challenge_can_advance10 = false;
  int challenge_rounds_advanced = 0;
  int game_level = 1; // 1..5 (DA_GameLevel_01..05)
  int current_round_index = 0;
  int cleared_round_index = 0; // ClearedRound progress+0x270 (p06 U15/U20)
  int fam_table_level = 0; // copied from current round; free-form for Challenge mode
  int level_win_count = 0;
  int remain_life = 0;
  int search_phase = 0;         // phase input for eligibility 0x144e2f600
  bool final_flag_satisfied = false; // FinalFlagSatisfied query
  bool final_level_flag = false;     // HasFinalLevelFlag(progress)
  bool skip_next_search_cost_reduction = false; // sm+0x159

  // Inventory / collection.
  int coins = 0;
  int total_rabbit_coins = 0;
  int search_available_count = 0; // current search count (sm+0x78, may go negative)
  std::vector<int> unlocked_drinks;
  std::vector<std::string_view> owned_key_items;
  std::vector<std::string_view> ever_acquired_key_items;
  std::vector<std::string_view> owned_souls; // derived view: acquired count > 0
  std::vector<std::string_view> ever_acquired_souls;
  // Native sparse acquired-count map soul+0x78 (int32 counts, may be negative).
  std::vector<std::pair<std::string_view, int>> acquired_soul_counts;
  // Native pending-next-round spawn list (+0x108) and recent list (+0x118, cap 5).
  std::vector<std::string_view> pending_next_round_soul_ids;
  std::vector<std::string_view> recent_acquired_soul_ids;
  // Native transient KeyItemsReturnedThisWin (+0xe8), excluded from save-owned keys.
  std::vector<std::string_view> key_items_returned_this_win;
  std::vector<std::string_view> acquired_tips;
  std::vector<std::string_view> seen_paintings;
  std::vector<std::string_view> enabled_spots_override;
  std::vector<std::string_view> disabled_spots_override;
  std::vector<std::string_view> visited_rabbits;
  std::vector<int> script_approved_levels;
  std::vector<int> endings_achieved;
  std::vector<std::pair<int, int>> skill_ranks; // (skill_id, rank)

  bool has_tip(std::string_view id) const;
  bool owns_key_item(std::string_view key_item_id) const;
  bool ever_had_key_item(std::string_view key_item_id) const;
  int acquired_soul_count(std::string_view soul_id) const;
  void set_acquired_soul_count(std::string_view soul_id, int count);
  bool owns_soul(std::string_view soul_id) const;
  bool ever_had_soul(std::string_view soul_id) const;
  bool owns_drink(int drink_id) const;
  bool has_ending(int ending_id) const;
  int skill_rank(int skill_id) const;
  int count_unlocked_special_drinks(const Catalog& catalog) const;
};

SearchState make_initial_state(const Catalog& catalog);

// ---------------------------------------------------------------------------
// Events, trace hashing and RNG boundary
// ---------------------------------------------------------------------------

enum class EventType : std::uint16_t {
  Unknown = 0,
  // session
  SearchModeStarted,
  SearchModeResumed,
  SearchModeSuspended,
  StartMainGameRequested,
  // targeting / interaction
  TargetAcquired,
  TargetCleared,
  InteractDenied,
  InteractResolved,
  InteractBlueprintUnhandled,
  // messages / tutorials / scripts
  UiMessageShown,
  TutorialShown,
  EventScriptTriggered,
  EventScriptMissing,
  // soul discovery / acquisition
  SoulIneligible,
  SoulPoolBuilt,
  SoulOffered,
  SoulDrawn,
  SoulAcquired,
  SoulAcquireDenied,
  SoulRejected,
  // inventory / collection
  KeyItemGranted,
  KeyItemLost,
  KeyItemReturned,
  DrinkUnlocked,
  SkillRanked,
  TipAcquired,
  PaintingSeen,
  RabbitFound,
  RabbitRewardSkipped,
  RabbitMemoShown,
  CoinAdded,
  CoinSpent,
  AchievementUnlocked,
  ItemGetShown,
  TipsListShown,
  // flows
  StoolBranchChosen,
  FamTalkBgmSelected,
  FamTalkChoiceMade,
  ChallengeMoodChanged,
  ChallengeRoundsAdvanced,
  BarDrinkConsumed,
  BarTalkCaseSelected,
  FamRoomDoorLocked,
  FamRoomDoorPrompted,
  FamRoomDoorChoice,
  FamRoomExitResolved,
  FamRoomExitIgnored,
  FamRoomDocumentsChoice,
  DoorToBarResolved,
  KeyAcquireFlowSelected,
  PaintingFlowResolved,
  // progression
  LevelAdvanced,
  LevelWinRecorded,
  LevelAdvanceBlocked,
};

const char* event_type_name(EventType value);

struct SearchEvent {
  EventType type = EventType::Unknown;
  std::string_view rule_id;
  Confidence confidence = Confidence::Confirmed;
  int a = 0;
  int b = 0;
  int c = 0;
};

SearchEvent make_event(EventType type, std::string_view rule_id, int a = 0, int b = 0, int c = 0,
                       Confidence confidence = Confidence::Confirmed);
std::string describe_event(const SearchEvent& event);
std::string describe_events(const std::vector<SearchEvent>& events);
// FNV-1a 64-bit digest over (type, rule_id bytes, a, b, c).
std::uint64_t hash_event_log(const std::vector<SearchEvent>& events);

// Native draw RNG (p06 U02, DrawSearchAssignments 0x144e2c080 at 0x144e2c9a8):
//   new  = (old * 0x0BB38435 + 0x3619636B) mod 2^32
//   frac = float32((new >> 9) | 0x3F800000) - 1.0f
//   idx  = trunc(frac * n)
// Only seed_pair+4 evolves; bound <= 0 returns 0 without advancing.
class NativeLcg32 {
 public:
  explicit NativeLcg32(std::uint32_t seed = 0) : state_(seed) {}
  std::uint32_t index(std::uint32_t bound);
  std::uint32_t state() const { return state_; }
  void set_state(std::uint32_t state) { state_ = state; }

 private:
  std::uint32_t state_ = 0;
};

class RandomSource {
 public:
  virtual ~RandomSource() = default;
  virtual std::uint32_t uniform(std::uint32_t bound) = 0; // [0, bound), bound > 0
};

// Host wrapper over the recovered native LCG. uniform(bound) == index(bound).
// next_u64() retains the legacy SplitMix64 stream only for host-only tests
// that explicitly request it; no recovered rule consumes next_u64().
class DeterministicRng final : public RandomSource {
 public:
  explicit DeterministicRng(std::uint64_t seed);
  std::uint32_t uniform(std::uint32_t bound) override;
  std::uint32_t state() const { return lcg_.state(); }
  void set_state(std::uint32_t state) { lcg_.set_state(state); }
  std::uint64_t next_u64(); // SplitMix64 host-only test policy (not native)

 private:
  NativeLcg32 lcg_;
  std::uint64_t split_state_;
};

// ---------------------------------------------------------------------------
// Native recovered-rule entry points (p06; independent of catalog string ids)
// ---------------------------------------------------------------------------

// Native drink element consumed by 0x144dcdac0 (progress UnlockedDrinks
// TArray element pointer -> BCS_DrinkDataAsset fields).
struct NativeDrinkElement {
  bool present = true;                 // false models a null element pointer
  int drink_id = 0;                    // +0x34 DrinkID (TSet key is low 32 bits)
  bool enabled = true;                 // +0x30 bIsEnabled
  bool is_special = true;              // +0x48 bIsSpecial
  bool draw_only_by_transform = false; // +0x49 bDrawOnlyByTransform
};
// 0x144dcdac0: distinct valid special-drink count; null/disabled/non-special/
// transform-only elements are skipped and keys collide on the low 32 bits.
int native_count_unique_special_drinks(const std::vector<NativeDrinkElement>& drinks);

// Eligibility predicate 0x144e2f600 (p06 U04 / C02/B01 closed).
// Field names recovered from reflected descriptors (agent-2 C1-C4):
//   +0x108 MinGameLevel, +0x110/+0x118 AllowedGameLevels,
//   +0x120 RequiredLevelWinCount (compared to the phase/win-count arg r9d),
//   +0x124 RequiredUnlockedSpecialDrinkCount,
//   +0x128/+0x130 RequiredSoulIDs, +0x138 RequiredTipID (FName),
//   +0x198 AcquireEffect.GrantKeyItems.Num().
struct NativeEligibilityObject {
  bool enabled = true;      // soul+0x30
  int category = 0;         // soul+0x3c: only exact byte 1 (Unique) bypasses owned
  int min_level = 0;        // soul+0x108 MinGameLevel
  std::vector<int> stage_list; // soul+0x110/+0x118 AllowedGameLevels
  int min_phase = 0;        // soul+0x120 RequiredLevelWinCount (p06 name)
  std::vector<std::uint64_t> required_soul_ids; // soul+0x128/+0x130
  bool required_flag = false; // legacy p06 bool alias for RequiredTipID != 0
  std::uint64_t required_tip_id = 0; // soul+0x138 RequiredTipID (FName)
  bool final_gate = false;    // legacy p06 bool alias for grant_key_items_num != 0
  int grant_key_items_num = 0; // soul+0x198 AcquireEffect.GrantKeyItems.Num()
  bool challenge_gate = false; // legacy p06 bool alias for special drinks req == 1
  int required_unlocked_special_drink_count = 0; // soul+0x124
};

struct NativeEligibilityInput {
  int level = 0;           // r8d game level (progress+0x19c)
  int phase = 0;           // r9d CurrentLevelWinCount (progress+0x274)
  bool final_level_flag = false; // legacy p06 alias: challenge mode active
  bool flag_satisfied = false;   // HasTipOrMemo(progress, RequiredTipID) result
  int acquired_value = 0;  // raw int32 from acquired-count map (missing == 0 here)
  std::map<std::uint64_t, int> required_soul_counts;
  // C02 recovered inputs.
  bool progress_present = true;      // player progress getter 0x144e2dc40 non-null
  bool is_challenge_mode = false;    // IsChallengeMode(progress) 0x144e0c540
  std::vector<NativeDrinkElement> unlocked_drinks; // progress+0x2e0/+0x2e8
};

struct NativeEligibilityOutcome {
  bool eligible = false;
  bool challenge_gate_blocked = false; // retained for p06 test compat; now always false
  bool challenge_shortcut = false;     // IsChallengeMode shortcut taken
  int unique_special_drink_count = 0;  // computed only when the +0x124 gate runs
  const char* deny = "";               // first failing predicate, "" if eligible
};
NativeEligibilityOutcome native_soul_eligibility(const NativeEligibilityObject& object,
                                                 const NativeEligibilityInput& input);
// Null-object entry (native `test rdx, rdx; je false` at 0x144e2f630).
NativeEligibilityOutcome native_soul_eligibility(const NativeEligibilityObject* object,
                                                 const NativeEligibilityInput& input);

// AcquireSoul 0x144e293e0 (p06 U04). The 52-byte gate at soul+0x1d8 suppresses
// the pending-next-round append when it evaluates true.
struct NativeAcquireGate {
  float f0 = 1.0f;
  int d4 = 0;
  int d8 = 0;
  int d12 = 0;
  int d16 = 0;
  int d48 = 0;
  bool suppresses_pending() const;
};

struct NativeAcquireInput {
  bool soul_present = true;
  bool soul_enabled = true;
  int category = 0;
  int acquired_count_before = 0;
  int required_coin_field = 0;
  double multiplier = 1.0;
  int coins_before = 0;
  std::uint64_t soul_id = 0;
  std::vector<std::uint64_t> recent_before;
  NativeAcquireGate gate;
};

struct NativeAcquireOutput {
  bool ok = false;
  int coins_after = 0;
  int required_coin = 0;
  int map_count_after = 0;
  std::vector<std::uint64_t> recent_ids_after;
  std::vector<std::uint64_t> spawn_ids_after;
  int broadcast_calls = 0;
  bool set_coin_called = false;
  int set_coin_old = 0;
  int set_coin_arg = 0;
  int set_coin_new = 0;
};
constexpr int kNativeRecentSoulCap = 5;
constexpr int kNativeIntMax = 2147483647;
int native_required_coin(int required_coin_field, double multiplier);
NativeAcquireOutput native_acquire_soul(const NativeAcquireInput& input);

// DrawSearchAssignments 0x144e2c080 / BuildSearchAssignments 0x144e2a3f0 (p06 U02).
struct NativeDrawLevelData {
  std::vector<std::uint8_t> bytes; // level+0x60/+0x68
  int limit = 0;                   // level+0x58
  int weight_cap = 0;              // level+0x5c
};

struct NativeDrawSpot {
  std::uint64_t id = 0;
  int category = 0;       // 0 -> pool A, else pool B
  int weight = 0;
  std::uint64_t group_key = 0; // pool A grouping (0 == own group)
  int mode = 0;           // horizon/AppearOn mode
  bool enabled = true;
  int min_level = 0;
  int min_phase = 0;
  bool final_gate = false;    // legacy alias: grant_key_items_num != 0
  std::uint64_t required_tip_id = 0; // soul+0x138 RequiredTipID
  bool required_flag = false; // legacy alias: RequiredTipID != 0
  int grant_key_items_num = 0; // soul+0x198 AcquireEffect.GrantKeyItems.Num()
  bool challenge_gate = false; // legacy alias: required special drinks == 1
  int required_unlocked_special_drink_count = 0; // soul+0x124
  std::vector<int> stage_list;
  std::vector<std::uint8_t> appear_on;
  int appearon_flag = 0; // obj+0x140: nonzero excludes spot from pass 2
  int acquired_count = 0;
  std::vector<std::uint64_t> required_soul_ids;
};

struct NativeDrawInput {
  std::uint32_t seed_state = 0;
  std::uint8_t param3_byte = 0;
  int level = 0;
  int phase = 0;
  bool final_level_flag = false;
  bool flag_satisfied = false;
  // C02 recovered eligibility context for spot predicates.
  bool progress_present = true;
  bool is_challenge_mode = false;
  std::vector<NativeDrinkElement> unlocked_drinks;
  NativeDrawLevelData level_data;
  std::vector<NativeDrawSpot> spots;
  std::map<std::uint64_t, int> acquired_soul_counts;
  // C09: when valid, models the single CRT rand() result consumed by
  // BuildSearchAssignments at 0x144e2a418; exposed via NativeBuildOutput.
  bool crt_rand_value_valid = false;
  std::uint32_t crt_rand_value = 0;
};

struct NativeDrawRecord {
  std::uint32_t byte = 0;
  std::uint64_t id = 0;
  bool operator==(const NativeDrawRecord& other) const {
    return byte == other.byte && id == other.id;
  }
};

struct NativeDrawOutput {
  std::vector<NativeDrawRecord> records;
  std::uint32_t final_state = 0;
};
NativeDrawOutput native_draw_search_assignments(const NativeDrawInput& input);

struct NativeBuildOutput {
  std::vector<NativeDrawRecord> records;
  std::vector<std::uint64_t> mapped_values;
  std::uint32_t final_state = 0;
  bool seed_pair_equal = true; // song+seed_pair both dwords set from rand()
  int rand_calls = 1;
  bool seed_pair_from_crt_rand = false; // input.crt_rand_value_valid was set
  std::uint32_t seed_pair_dword0 = 0;
  std::uint32_t seed_pair_dword1 = 0;
};
NativeBuildOutput native_build_search_assignments(
    const NativeDrawInput& input, const std::map<std::uint64_t, std::uint64_t>& slot_values);

// C09 / p06 U02: seed initialization 0x1444679b0 (fixed branch iff
// -Deterministic or -FixedSeed; -UseFixedTimeStep alone only affects the
// copied config byte [rbp+0x1a0]; fixed branch r15d is must-zero on every
// path -> srand(0) and state 0; default branch uses two QPC low dwords),
// GuardedRun 0x14132d4e0 (skips its QPC srand reseed iff global
// 0x1488140b8 != 0), float stream 0x1411a4070
// (state 0x14880857c, lower 23 bits as mantissa, v - truncf(v)), and the
// Windows UCRT srand/rand LCG whose vectors were captured from ucrtbase.dll.
struct NativeSeedInitInput {
  bool deterministic = false;       // -Deterministic
  bool use_fixed_time_step = false; // -UseFixedTimeStep
  bool fixed_seed = false;          // -FixedSeed
  std::uint32_t qpc1_low32 = 0;     // first QueryPerformanceCounter low dword
  std::uint32_t qpc2_low32 = 0;     // second QueryPerformanceCounter low dword
};
struct NativeSeedInitOutput {
  bool fixed_branch = false;           // Deterministic || FixedSeed
  bool fixed_time_step_config = false; // copied [rbp+0x1a0] = Deterministic || UseFixedTimeStep
  std::uint8_t fixed_flag_byte = 0;    // global 0x1488140b8 (1 fixed, 0 default)
  std::uint32_t crt_srand_seed = 0;    // srand arg at 0x144468878
  std::uint32_t float_stream_seed = 0; // 0x1411a40c0 arg -> 0x14880857c
};
NativeSeedInitOutput native_seed_init(const NativeSeedInitInput& input);

struct NativeGuardedRunSeedOutcome {
  bool qpc_srand_called = false;
  std::uint32_t crt_srand_seed = 0;
};
NativeGuardedRunSeedOutcome native_guarded_run_seed(std::uint8_t fixed_flag_byte,
                                                    std::uint32_t prior_srand_seed,
                                                    std::uint32_t qpc_low32);

class NativeFloatStream {
 public:
  explicit NativeFloatStream(std::uint32_t seed = 0);
  std::uint32_t next_state();
  float next_float();
  std::uint32_t state() const { return state_; }
  void set_state(std::uint32_t seed) { state_ = seed; }

 private:
  std::uint32_t state_ = 0;
};
float native_float_stream_fraction(std::uint32_t state);

class NativeCrtRand {
 public:
  explicit NativeCrtRand(std::uint32_t seed = 1);
  void seed(std::uint32_t seed) { state_ = seed; }
  std::uint32_t next();

 private:
  std::uint32_t state_ = 1;
};

// Native search counter / alcohol rules (p06 U09).
struct NativeAlcoholRule {
  int alcohol_current = 0; // drinker status +0x124
  int denominator = 5;     // rule +0x208 (SearchAvailableCountDenominator)
  int max_search_count = 4; // rule +0x204 (MaxSearchAvailableCount)
};

struct NativeCounterOutcome {
  bool skipped = false;
  bool changed = false;
  bool max_changed = false;
  bool current_changed = false;
  bool exhausted_changed = false;
  int old_max = 0;
  int new_max = 0;
  int old_current = 0;
  int new_current = 0;
};
// OnUpdateAlcohol 0x144e20da0. Guards: sm+0x1f2, sm+0x213 and drinker ready.
NativeCounterOutcome native_on_update_alcohol(const NativeAlcoholRule& rule,
                                              int& max_search_count, int& current_search_count,
                                              bool flag_1f2 = false, bool flag_213 = false,
                                              bool drinker_ready = true);
// ReduceSearchCount 0x144e1b8d0 (no lower clamp; sm+0x159 skip-once flag).
NativeCounterOutcome native_reduce_search_count(int& current_search_count,
                                                bool& skip_next_cost_reduction);
// ForceEndSearch / ClearSearchCount 0x144e1a020.
NativeCounterOutcome native_clear_search_count(int& current_search_count);
// CanResumeFromSave 0x144e181a0.
bool native_can_resume_from_save(bool save_present, int save_version, bool in_progress);
// ApproveLevelAdvance 0x144e29b80: sets soul+0x31a approval flag.
void approve_level_advance(SearchState& state, int level);

// U13 search character speed (Data_PlayerSearch values 280.0f / 1.5f).
// QuantizeSearchSpeed 0x144db7d20: clamp to [min, min+steps*I], round-half-even
// grid step /2, cap steps. Defaults min=50, max=130, interval=10.
int native_quantize_search_speed(double q, int min_value = 50, int max_value = 130,
                                 int interval = 10);
struct NativeSearchSpeedOutcome {
  float value = 0.0f;
  std::uint32_t bits = 0;
};
// 0x144dc229d form: MaxWalkSpeed = 1.0f * base * (float32(pct) * 0.01f), all f32.
NativeSearchSpeedOutcome native_search_speed(double base, int pct);

// U17/U16 condition comparisons (0x14448d300 compare helper and ctor defaults).
// Op 0..5 = ==, !=, <, <=, >, >=; invalid op returns false.
bool native_compare_op(int op, int a, int b);
// Propertyless condition defaults: Op=0 (Equal), Value=1.
bool native_cond_default_compare(int current, int op = 0, int value = 1);
bool native_cond_game_level(int current_level, int op = 0, int value = 1);
bool native_cond_remain_life(int current, int op = 0, int value = 1);
bool native_cond_result_index(int current_index, int op = 0, int value = 1);
bool native_cond_challenge_bgm_level(int current, int op = 0, int value = 1);

// U06 argument semantics for SetFamInRoom / SetPlayerInFamRoom.
bool native_propertyless_bool_default(); // ctor default false
struct NativeBoolWriteOutcome {
  bool value = false;
  bool mark_dirty = false;
  bool broadcast = false;
};
// 0x144e12aa0: early-returns when prev == new (no write, mark or broadcast);
// on change writes progress+0x25c, marks +0x41a=1 and broadcasts +0xb0 (if clean).
NativeBoolWriteOutcome native_set_fam_in_room(bool prev, bool new_value);
struct NativePlayerInFamRoomOutcome {
  bool value = false;
};
// 0x144e200d0: writes byte[sm+0x210] directly.
NativePlayerInFamRoomOutcome native_set_player_in_fam_room(bool new_value);

// U10 challenge skip/advance (BCS_GameLevelDataAsset ctor 0x144de6870).
struct NativeSkipOption {
  int rounds = 0;
  int cost = 0;
};
struct NativeChallengeRecord {
  bool enabled = false;
  int required_wins = 0;
  bool has_skip_options = false; // false -> ctor-injected (5,400),(10,800)
  std::vector<NativeSkipOption> skip_options;
};
struct NativeChallengeData {
  int max_level = 0;
  bool has_cur_level = false;
  int cur_level = 0;
  std::map<int, NativeChallengeRecord> records;
};
struct NativeChallengePlayer {
  int level = 0;
  int win_count = 0;
  int coins = 0;
  // 0x144e12a30 SetLevelWinCount state: progress+0x26c current round,
  // byte+0x1a0 record flag and byte+0x41a dirty/broadcast latch (0x144e0d290).
  int current_round = 0;
  bool level_win_record_1a0 = false;
  bool dirty_41a = false;
};
struct NativeSetWinCountOutcome {
  bool changed = false;      // false -> early return at 0x144e12a41
  int win_count = 0;         // clamped value written (or existing when unchanged)
  int current_round = 0;
  bool level_win_record_1a0 = false; // post-call byte[player+0x1a0]
  bool marked_dirty_41a = false;     // set +0x41a and broadcast +0xb0
};
// 0x144e0a690 GetSkipCost: pair scan, -1 when missing.
int native_get_skip_cost(const NativeChallengeRecord& record, int rounds);
// Lookup uses cur_level when present, else max_level.
int native_challenge_lookup_cost(const NativeChallengeData* data, int rounds);
// 0x144e08170 CanAdvanceChallenge gates.
bool native_can_advance_challenge(const NativeChallengePlayer& player,
                                  const NativeChallengeData* data, int rounds);
struct NativeAdvanceRoundsOutcome {
  bool ok = false;
  // "" on success, else the first failed native gate:
  // no_data / max_level_le_1 / not_max_level / record_missing / disabled /
  // cost_mismatch / win_plus_one_nonpositive / nonpositive_rounds /
  // negative_cost / insufficient_coins / required_wins_nonpositive /
  // exceeds_required_wins.
  std::string_view reason;
  int coins = 0;
  int win_count = 0;
  int level = 0;
  int coins_before = 0;
  bool broadcast_40_coins = false; // +0x40 {old,new} broadcast, only if changed
  int cleared_1dc = 0;
  int cleared_1e0 = 0;
  int touched_41a = 0;
  bool set_win_count_changed = false;
  bool level_win_record_1a0 = false;
  bool broadcast_b0_41a = false; // +0xb0 byte broadcast from SetLevelWinCount/0x144e0d290
};
// 0x144e12a30 SetLevelWinCount: clamp negative to 0, early return (no writes,
// no +0x1a0 update, no +0x41a/+0xb0) when unchanged, else write +0x274,
// byte+0x1a0 = (current_round % 10 == 0) (signed magic 0x66666667), and if
// byte+0x41a == 0 set it to 1 and broadcast +0xb0 byte 1.
NativeSetWinCountOutcome native_set_level_win_count(NativeChallengePlayer& player,
                                                    int new_win_count);
// 0x144e13590 AdvanceChallengeRounds: inlines all CanAdvanceChallenge gates
// (data, max_level>1, level==max_level, record, enabled, GetSkipCost(N)==cost_arg,
// win+1>=1, N>0, cost>=0, coins>=cost, required_wins>0, (win+1)+N<=required_wins)
// before mutating; on success deducts cost, broadcasts +0x40 {old,new} only
// when coins changed, calls SetLevelWinCount(win+N), clears +0x1dc/+0x1e0 and
// calls 0x144e0d290 (+0x41a=1, broadcast +0xb0 if latch was clear). Rejects
// leave player untouched and set reason.
NativeAdvanceRoundsOutcome native_advance_challenge_rounds(NativeChallengePlayer& player,
                                                            const NativeChallengeData* data,
                                                            int rounds, int cost_arg);
// Map the generated DA_GameLevel_* catalog / SearchState onto the native view.
NativeChallengeData make_native_challenge_data(const Catalog& catalog);
NativeChallengePlayer make_native_challenge_player(const SearchState& state);

// U05 RabbitHasMemo native scan 0x144e1a340 (wrapper 0x144d92640): entries
// sm+0x200 / count sm+0x208, stride 0x20. A query key of 0 never matches
// (0x144e1a375 test rdi, je next); otherwise entry+0x14 must equal the key and
// byte[entry+0x1c]==0, yielding qword[entry+0x04] (the wrapper turns a zero
// result into false).
struct NativeRabbitMemoEntry {
  int rabbit = 0;            // entry+0x14 resolved key
  bool flag_1c = false;      // byte[entry+0x1c] != 0 rejects the entry
  std::uint64_t value_4 = 0; // qword[entry+0x04] returned on match
};
std::optional<std::uint64_t> native_rabbit_has_memo(
    const std::vector<NativeRabbitMemoEntry>& entries, int rabbit_key);

// U11 SoulEnduresRecall 0x144d92950: HasKeyItem 0x144e2e7e0 (current key
// array +0xc8/+0xd0) with FName KEY_GODDESS_FRAGMENT (0x147939960).
bool native_soul_endures_recall(const std::vector<std::string_view>& current_keys);

// U11 HasEscapeSpecialSoul 0x144d91a70: subsystem array +0x238/+0x240 stride
// 0x28; empty array returns false (0x144d91b34). Every entry must resolve
// (0x1414ae5b0), match class descriptor 0x144d063e0, carry a nonzero
// qword[obj+0x34] key, and satisfy IsSoulAcquired 0x144e2ea20 (acquired map
// find at +0x78; count > 0, negative counts treated as 0). All entries AND.
struct NativeEscapeSpecialSoulEntry {
  bool resolved = true;          // soft object resolved
  bool class_ok = true;          // class 0x144d063e0 matched
  std::uint64_t soul_key_34 = 0; // qword[obj+0x34]; 0 -> false
};
bool native_has_escape_special_soul(
    const std::vector<NativeEscapeSpecialSoulEntry>& entries,
    const std::map<std::uint64_t, int>& acquired_counts);

// U19 NotifyFamDefeatedBySkillItem: wrapper 0x144d24ba0 -> 0x144e2f190.
// item_id 0 returns false immediately (0x144e2f1a9-0x144e2f1b6); lazily
// refreshes +0x370 via 0x144e29da0 when byte[this+0x3c0]==0 or stale vs
// DemoBuild 0x144480680; scans TSet this+0x370 (element stride 0x18), skips
// null object, qword[obj+0x80]==0 or unresolved weak object at obj+0x78
// (0x144df29e0), matches dword[obj+0x34]==item_id, collects element[0] keys,
// then calls GrantKeyItem 0x144e2e240 for every matched key in order
// (no short-circuit; OR accumulate).
struct NativeFamDefeatGrantEntry {
  std::string_view key;      // element[0] key item id
  bool obj_null = false;     // element object pointer null
  bool soft_flag_80 = true;  // qword[obj+0x80] != 0
  bool resolved = true;      // weak object resolved via 0x144df29e0
  int resolved_item_id = 0;  // dword[obj+0x34] SkillItemID
};
struct NativeFamDefeatGrantOutcome {
  bool result = false;
  std::vector<std::string_view> matched;
  std::vector<std::string_view> calls;
};
NativeFamDefeatGrantOutcome native_notify_fam_defeated_by_skill_item(
    int item_id, const std::vector<NativeFamDefeatGrantEntry>& entries,
    const std::function<bool(std::string_view)>& grant_fn);

// ---------------------------------------------------------------------------
// Script references / UI message tokens
// ---------------------------------------------------------------------------

enum class ScriptRef : std::uint8_t {
  Unknown = 0,
  CS_Search_Continue,
  CS_Search_StartFromLose,
  CS_Search_StartFromWin,
  CS_Search_InteractSoul,
  CS_Search_AcquireSoul,
  CS_Search_Rabbit,
  CS_Serach_ConfirmFinishSearch,
  CS_Search_Tips,
  CS_Search_FamRoomDoor,
  CS_Search_FamRoomExit,
  CS_Search_FamRoomMemo,
  CS_Search_FamRoomDocuments,
  CS_Search_DoorToBar,
  CS_Search_DoorToToilet,
  CS_Search_BarDrink,
  CS_Search_BarDrinkTalk,
  CS_Search_BarDrink_CheersVoice,
  CS_Search_BarDrink_DrinkVoice,
  CS_Search_FamTalk_Normal,
  CS_Search_Painting_Bar,
  CS_Search_Painting_FamRoom,
  CS_Search_Painting_Toilet,
  CS_Search_GetKey_Gold,
  CS_Search_GetKey_Silver,
  CS_Search_KeyItem_Gold,
  CS_Search_KeyItem_Silver,
  CS_Search_KeyItem_GoddessFragment,
  CS_EVENT_030_00,
  CS_EVENT_040_00,
  CS_EVENT_050_00,
  CS_EVENT_060_00,
  CS_EVENT_060_01,
  CS_EVENT_070_00,
  CS_EVENT_090_00,
  CS_EVENT_090_01,
  CS_EVENT_120_00,
  CS_EVENT_200_00,
  CS_EVENT_END05_00,
  CS_EVENT_END07_00,
  CS_EVENT_END07_01,
};

const char* script_ref_name(ScriptRef value);
ScriptRef script_ref_from_name(std::string_view name);

enum class UiMessage : std::uint8_t {
  None = 0,
  ToiletDoorLocked,
  FamRoomDoorLocked,
  FamRoomStoolBlocked,
  RabbitMemoDiscovery,
};
const char* ui_message_name(UiMessage value);
const char* ui_message_token(UiMessage value);

// ---------------------------------------------------------------------------
// SearchControls: IMC_Search evaluation and DT_TargetPreset_Interact filtering
// ---------------------------------------------------------------------------

struct Vec2 {
  double x = 0.0;
  double y = 0.0;
};

// FInputActionValue-compatible value: three doubles + ValueType tag
// (0 Boolean, 1 Axis1D, 2 Axis2D, 3 Axis3D; struct stride 0x20).
struct InputActionValue {
  double x = 0.0;
  double y = 0.0;
  double z = 0.0;
  std::uint8_t tag = 0;
};

// BCS_InputModifier_LookSettings state (0x144dc2b30 ModifyRawValue) lives on
// BCS_GameUserSettings (ctor 0x144d0e3f0):
//   * one-based sensitivity indices at +0x1d4 (mouse) / +0x1d8 (gamepad),
//     initialized to 5/5;
//   * invert bytes at +0x1e8 (mouse) / +0x1e9 (gamepad), initialized false;
//   * TArray<float> sensitivity tables at +0xd8 (mouse) / +0xe8 (gamepad).
// 0x144db78a0 clamps the selected one-based index to [1,10] and calls
// 0x144db3e00, which returns values[index-1] when present and 1.0f (float
// constant at 0x146926338) when the slot is absent. The ctor does not populate
// +0xd8/+0xe8, so both CDO arrays are empty and the default index 5 yields
// 1.0f for both devices. Runtime population of these arrays (config/UI) was
// not recovered and is not assumed here; tests may inject explicit tables.
// available=false models a null settings object (ModifyRawValue copies the
// 32-byte input unchanged without tag masking).
constexpr int kLookSensitivityCount = 10;

struct LookSettingsState {
  bool available = true;
  std::vector<float> mouse_sensitivity_values;    // +0xd8 TArray<float> (empty at CDO)
  std::vector<float> gamepad_sensitivity_values;  // +0xe8 TArray<float> (empty at CDO)
  int mouse_sensitivity_index = 5;                // +0x1d4
  int gamepad_sensitivity_index = 5;              // +0x1d8
  bool mouse_invert = false;                      // +0x1e8
  bool gamepad_invert = false;                    // +0x1e9
};

// Recovered 0x144db78a0 -> 0x144db3e00 lookup: clamp the selected one-based
// index to [1,10], return values[index-1] when present, else 1.0f.
float look_sensitivity_value(const LookSettingsState& settings, bool gamepad);

// Recovered ModifyRawValue semantics (U07): apply one modifier / a mapping's
// serialized modifier chain to an FInputActionValue.
InputActionValue apply_input_modifier(const InputModifierDef& modifier,
                                      const InputActionValue& input,
                                      const LookSettingsState& look_settings = LookSettingsState{});
InputActionValue apply_input_modifiers(const InputMappingDef& mapping, InputActionValue raw,
                                       const LookSettingsState& look_settings = LookSettingsState{});

struct InputSnapshot {
  bool move_w = false;
  bool move_s = false;
  bool move_a = false;
  bool move_d = false;
  bool move_up = false;
  bool move_down = false;
  bool move_left = false;
  bool move_right = false;
  double left_stick_x = 0.0;
  double left_stick_y = 0.0;
  double mouse_x = 0.0;
  double mouse_y = 0.0;
  double right_stick_x = 0.0;
  double right_stick_y = 0.0;
  bool interact_e = false;
  bool interact_space = false;
  bool interact_enter = false;
  bool interact_gamepad_south = false;
};

struct ControlContext {
  bool search_active = false;
  bool ui_modal_open = false;
};

struct ControlsFrame {
  bool controls_active = false;
  double move_x = 0.0;
  double move_y = 0.0;
  double look_x = 0.0;
  double look_y = 0.0;
  bool interact_held = false;
  bool interact_pressed = false; // edge vs previous_interact_held
};

// Applies the recovered IMC_Search modifier chain (U07) in serialized order to
// an Axis2D (tag 2) raw value: exact DeadZone/Scalar/SwizzleAxis/Negate/
// LookSettings math with per-mapping parameters and tag masking.
Vec2 apply_mapping_modifiers(const InputMappingDef& mapping, Vec2 raw);
ControlsFrame evaluate_controls(const Catalog& catalog, const InputSnapshot& input,
                                const ControlContext& context, bool previous_interact_held);

struct TargetCandidate {
  std::string_view spot;        // spot short name
  std::string_view actor_class; // BP_InteractObjectReward_C / BP_InteractObject_Rabbit_C / other
  double distance = 0.0;
  bool trace_hit = true;
  bool occluded = false;
  bool side_ok = true;
  bool front_ok = true;
};

struct TargetSelection {
  bool found = false;
  std::string_view spot;
  int candidate_index = -1;
  int considered = 0;
  int filtered_out = 0;
  std::vector<std::string_view> filtered_spots; // passing candidates sorted by distance
};

// Applies DT_TargetPreset_Interact filters: actor class, trace hit, occlusion,
// interact side, front-only spots, then nearest-distance sort (stable tie-break).
TargetSelection select_target(const Catalog& catalog,
                              const std::vector<TargetCandidate>& candidates,
                              const RuleHooks& hooks);

// ---------------------------------------------------------------------------
// Rule hooks: ambiguous/Blueprint mechanics replaceable by callers/reference
// ---------------------------------------------------------------------------

struct SoulPoolEntry {
  std::string_view soul_id;
  double weight = 0.0;
};

struct ChallengeAdvancePolicy {
  int rounds = 0;
  int coin_cost = 0;
};

struct RuleHooks {
  // U02: soul draw weight. Receives the reference weight and returns the weight to use.
  std::function<double(const SoulDef& soul, const SearchState& state, double reference)>
      soul_draw_weight;

  // U02: weighted sampling without replacement. Receives the pool, count, rng and
  // the reference picks; returns the picks to use.
  std::function<std::vector<std::string_view>(const std::vector<SoulPoolEntry>& pool, int count,
                                              RandomSource& rng,
                                              const std::vector<std::string_view>& reference)>
      sample_souls;

  // U03/U04: extra availability predicate layered after the serialized
  // AppearCondition checks (before affordability). Receives the reference answer.
  std::function<bool(const SoulDef& soul, const SearchState& state, bool reference)>
      soul_eligible;

  // U04: whether a RequiredSoulIDs entry counts as satisfied. Reference = owned.
  std::function<bool(std::string_view soul_id, bool owned, bool ever_acquired, bool reference)>
      required_soul_satisfied;

  // U05: whether a rabbit rewards coins (script-literal reference = true).
  std::function<bool(const InteractSpotDef& spot, const SearchState& state, bool reference)>
      rabbit_reward_allowed;

  // U05: RabbitHasMemo() recovered at 0x144d92640 -> 0x144e1a340 (runtime
  // entries sm+0x200); host hook supplies the entry lookup result, default
  // false when no runtime entry is modeled.
  std::function<bool(const InteractSpotDef& spot, const SearchState& state, bool reference)>
      rabbit_has_memo;

  // U01: CanResumeSearch() host projection = state.suspended_search ||
  // state.search_active; the native save predicate is native_can_resume_from_save.
  std::function<bool(const SearchState& state, bool reference)> can_resume_search;

  // U10: AdvanceChallengeRounds policy override. rounds_requested is 0 for
  // "next round", 5/10 for the advance branches; the default policy uses the
  // recovered ctor skip table (5 -> 400, 10 -> 800) and native mutation.
  std::function<ChallengeAdvancePolicy(const SearchState& state, int rounds_requested,
                                       const ChallengeAdvancePolicy& reference)>
      challenge_advance;

  // U15: Level 3 bRequireScriptApproval gate. Reference = level is listed in
  // state.script_approved_levels.
  std::function<bool(const SearchState& state, int level, bool reference)>
      level_script_approved;

  // U08: front-only facing test. Reference = candidate.front_ok.
  std::function<bool(const TargetCandidate& candidate, const InteractSpotDef& spot,
                     bool reference)>
      front_facing_ok;

  // U04 (p06 D02/D05): effective soul cost rate (native 0x144e0ab30+0x40).
  // Reference = 1.0; non-finite/negative values fall back to 1.0.
  std::function<double(const SearchState& state, double reference)> soul_cost_multiplier;
};

// ---------------------------------------------------------------------------
// Session flows
// ---------------------------------------------------------------------------

struct ContinueSearchResult {
  bool resumed = false;
  bool start_main_game = false;
  std::vector<SearchEvent> events;
};
ContinueSearchResult continue_search(const Catalog& catalog, SearchState& state,
                                     const RuleHooks& hooks);

struct StartSearchOutcome {
  bool ok = false;
  bool resumed = false;
  bool light_swap = false;
  bool puke_sequence = false;
  bool level_up_banner = false;
  bool fog_lose = false;
  bool fade_in = false;
  SearchResult result = SearchResult::None;
  std::vector<SearchEvent> events;
};
StartSearchOutcome start_search_from_lose(const Catalog& catalog, SearchState& state);
StartSearchOutcome start_search_from_win(const Catalog& catalog, SearchState& state);
void suspend_search(SearchState& state);

// ---------------------------------------------------------------------------
// Interact availability, interaction dispatch and UI text resolution
// ---------------------------------------------------------------------------

enum class InteractDenyReason : std::uint8_t {
  None = 0,
  UnknownSpot,
  SearchInactive,
  DataAssetDisabled,
  AppearOnMismatch,
  LoseNotAllowed,
  InsideFamRoomRequired,
  MissingRequiredKeyItem,
};
const char* interact_deny_reason_name(InteractDenyReason value);

struct InteractAvailability {
  bool available = false;
  InteractDenyReason reason = InteractDenyReason::None;
  bool da_enabled = true;
  bool appear_ok = true;
  bool lose_ok = true;
  bool room_ok = true;
  bool key_ok = true;
  std::string_view script;
  std::string_view action_text; // contextual (FamInRoom override when present)
  std::string_view focusing_text;
};

InteractAvailability evaluate_spot_availability(const Catalog& catalog, const SearchState& state,
                                                std::string_view spot_short);

// ---------------------------------------------------------------------------
// Souls: availability, fixed-spot offers, draw pool, acquire/reject, effects
// ---------------------------------------------------------------------------

struct SoulAvailability {
  bool eligible = false;
  bool affordable = true;
  bool available = false;
  bool already_owned = false;
  std::vector<std::string_view> reasons;
};
SoulAvailability evaluate_soul_availability(const Catalog& catalog, const SearchState& state,
                                            const SoulDef& soul, const RuleHooks& hooks);

struct SoulSpotOffers {
  bool ok = false;
  std::string_view spot;
  std::vector<std::string_view> soul_ids; // available fixed-spot souls, catalog order
  std::vector<SearchEvent> events;
  std::string error;
};
SoulSpotOffers souls_available_at_spot(const Catalog& catalog, const SearchState& state,
                                       std::string_view spot_short, const RuleHooks& hooks);

struct SoulPoolResult {
  std::vector<SoulPoolEntry> entries;
  std::vector<SearchEvent> events;
};
SoulPoolResult build_soul_draw_pool(const Catalog& catalog, const SearchState& state,
                                    const RuleHooks& hooks);

struct SoulDrawResult {
  std::vector<std::string_view> picked; // soul ids
  std::vector<SearchEvent> events;
};
SoulDrawResult draw_souls(const Catalog& catalog, const SearchState& state, int count,
                          RandomSource& rng, const RuleHooks& hooks);

enum class AcquireError : std::uint8_t {
  None = 0,
  UnknownSoul,
  AlreadyOwned,
  NotAvailable,
  InsufficientCoins,
  SpotNotAllowed,
};
const char* acquire_error_name(AcquireError value);

struct AcquireSoulResult {
  bool ok = false;
  AcquireError error = AcquireError::None;
  int coin_spent = 0;
  std::vector<int> unlocked_drinks;
  std::vector<std::string_view> key_items_granted;
  bool first_key_grant = false;
  std::string_view acquire_script;
  std::vector<SearchEvent> events;
};
AcquireSoulResult acquire_soul(const Catalog& catalog, SearchState& state,
                               std::string_view soul_id, const RuleHooks& hooks);

AcquireSoulResult collect_soul_at_spot(const Catalog& catalog, SearchState& state,
                                       std::string_view spot_short, std::string_view soul_id,
                                       const RuleHooks& hooks);

std::vector<SearchEvent> reject_soul(const Catalog& catalog, SearchState& state,
                                     std::string_view soul_id);

struct KeyGrantResult {
  bool granted = false;
  bool first_grant = false;
  std::vector<std::string_view> key_items;
  std::vector<SearchEvent> events;
};
KeyGrantResult grant_key_item(const Catalog& catalog, SearchState& state,
                              std::string_view key_item_id);

// U11 state projections of the recovered predicates.
bool soul_endures_recall(const SearchState& state);
bool has_escape_special_soul(const Catalog& catalog, const SearchState& state);

// U19 catalog projection: catalog key items with grant_on_fam_defeated_by_skill
// == item_id are scanned like the native TSet and granted via grant_key_item.
NativeFamDefeatGrantOutcome notify_fam_defeated_by_skill_item(
    const Catalog& catalog, SearchState& state, int item_id);

struct PassiveTotals {
  int alcohol_max_bonus = 0;
  int hand_limit_bonus = 0;
  int free_change_count_bonus = 0;
};
PassiveTotals sum_passive_bonuses(const Catalog& catalog, const SearchState& state);

struct NextRoundTotals {
  int required_alcohol_offset = 0;
  int alcohol_max_bonus = 0;
  double coin_gained_multiplier = 1.0;
  int free_change_count_bonus = 0;
  int draw_skill_item_count = 0;
  std::vector<WeightedSkillCandidate> draw_skill_item_candidates;
  std::vector<SpecialDrinkRateBoost> special_drink_rate_boosts;
};
NextRoundTotals sum_next_round_effects(const Catalog& catalog, const SearchState& state);

struct KeyAcquireFlowResult {
  bool valid = false;
  std::string_view soul_id;
  ScriptRef script = ScriptRef::Unknown;
  std::string_view prerender;
  std::string_view prerender_se;
  bool demo_branch = false;
  bool used_demo_branch = false;
  std::string_view key_texture;
  double image_x = 0.0;
  double image_y = 0.0;
  double image_height = 0.0;
  double image_angle = 0.0;
  ScriptRef follow_event_script = ScriptRef::Unknown;
  std::string_view key_item_id;
  std::vector<SearchEvent> events;
  std::string error;
};
KeyAcquireFlowResult key_acquire_flow(const Catalog& catalog, const SearchState& state,
                                      std::string_view soul_id);

// ---------------------------------------------------------------------------
// Stool / fam talk / bar drink / paintings / rabbits / rooms / door to bar
// ---------------------------------------------------------------------------

enum class StoolBranch : std::uint8_t {
  FamInRoomBlocked = 0,
  Event060DemoGoldMissing = 1,
  Event040SilverLevel1 = 2,
  Event070GoldLevel2 = 3,
  Event120Level3BothKeys = 4,
  FamTalkNormal = 5,
};
const char* stool_branch_name(StoolBranch value);

struct StoolOutcome {
  StoolBranch branch = StoolBranch::FamTalkNormal;
  std::string_view event_script; // empty for blocked / fam talk
  ScriptRef script_ref = ScriptRef::Unknown;
  bool missing_asset = false;
  bool fam_room_blocked = false;
  UiMessage blocking_message = UiMessage::None;
  std::vector<SearchEvent> events;
};
StoolOutcome resolve_stool_flow(const Catalog& catalog, const SearchState& state);

enum class FamTalkChoice : std::uint8_t {
  None = 0,
  ChallengeFemme,
  ChallengeNextRound,
  ChallengeAdvance5,
  ChallengeAdvance10,
  ContinueExploring,
  OneDrinkOneChat,
  ChangeMood,
};
const char* fam_talk_choice_name(FamTalkChoice value);

struct FamTalkChoiceOption {
  FamTalkChoice choice = FamTalkChoice::None;
  std::string_view label_token;
  bool has_help = false;
  std::string_view help_kind;
};

std::string_view select_fam_talk_bgm(const SearchState& state);
std::vector<FamTalkChoiceOption> build_fam_talk_choices(const SearchState& state);

enum class FlowAction : std::uint8_t {
  None = 0,
  StartMainGame,
  ContinueExploring,
  RunBarDrink,
  ChangeMoodPrompt,
  AdvanceRounds,
};
const char* flow_action_name(FlowAction value);

struct FamTalkChoiceResult {
  bool ok = false;
  FlowAction action = FlowAction::None;
  int rounds_advanced = 0;
  int coins_spent = 0;
  std::vector<SearchEvent> events;
  std::string error;
};
FamTalkChoiceResult execute_fam_talk_choice(const Catalog& catalog, SearchState& state,
                                            FamTalkChoice choice, const RuleHooks& hooks);
bool apply_challenge_mood(const Catalog& catalog, SearchState& state, int level);

struct BarDrinkResult {
  int glass_drink_id = 10;
  bool already_used_before = false;
  int bar_drink_count = 0;
  std::string_view glass_label; // U16: literal "1" (sole Base FText source_string)
  std::vector<SearchEvent> events;
};
BarDrinkResult perform_bar_drink(const Catalog& catalog, SearchState& state);

struct BarTalkCase {
  int case_index = 0; // 1..12
  std::string_view condition_summary;
  std::string_view dialogue_prefix;
  int line_count = 0;
  bool requires_lust_tip = false;
};
const BarTalkCase& bar_talk_case_info(int case_index); // valid 1..12; 0 returns empty entry
int select_bar_talk_case(const Catalog& catalog, const SearchState& state);

struct BarDrinkVoiceInfo {
  int cheers_case = 3; // 1..3
  int drink_voice_case = 3; // 1..3
  double drink_log_delay_seconds = 1.98;
  std::vector<std::string_view> cheers_keys;
  std::vector<std::string_view> drink_keys;
};
BarDrinkVoiceInfo bar_drink_voice_info(const SearchState& state);

struct PaintingResult {
  bool ok = false;
  std::string_view spot;
  std::string_view comic_movie;
  std::string_view movie;
  int line_count = 0;
  std::string_view tip_id;
  bool tip_added = false;
  bool newly_seen = false;
  std::string_view tutorial_key; // "FEMMEART_0x" or ""
  bool tutorial_shown = false;
  bool event_end07 = false;
  std::string_view end07_script;
  bool bgm_started = false;
  bool bgm_stopped = false;
  std::string_view bgm;
  std::string_view post_bgm;
  std::vector<SearchEvent> events;
  std::string error;
};
PaintingResult resolve_painting(const Catalog& catalog, SearchState& state,
                                std::string_view spot_short);

struct RabbitResult {
  bool ok = false;
  int rabbit_spot_index = -1; // index in Catalog::spots
  int coin_awarded = 0;
  int coins_after = 0;
  bool reward_skipped = false;
  bool memo_shown = false;
  std::vector<SearchEvent> events;
  std::string error;
};
RabbitResult resolve_rabbit(const Catalog& catalog, SearchState& state,
                            std::string_view spot_short, const RuleHooks& hooks);

struct FamRoomDoorResult {
  bool ok = false;
  bool locked = false;
  bool prompted = false;
  bool entered_room = false;
  bool ran_event = false;
  std::string_view event_script;
  std::vector<SearchEvent> events;
  std::string error;
};
FamRoomDoorResult interact_back_room_door(const Catalog& catalog, const SearchState& state);
FamRoomDoorResult choose_fam_room_door(const Catalog& catalog, SearchState& state, int choice);

struct FamRoomExitResult {
  bool ok = false;
  bool exited = false;
  bool ran_morning_event = false;
  std::string_view event_script;
  std::vector<SearchEvent> events;
  std::string error;
};
FamRoomExitResult choose_fam_room_exit(const Catalog& catalog, SearchState& state, int choice);

struct TutorialResult {
  bool ok = false;
  std::string_view title_key;
  std::string_view text_key;
  std::vector<SearchEvent> events;
  std::string error;
};
TutorialResult resolve_fam_room_memo(const Catalog& catalog, SearchState& state);

std::vector<SearchEvent> resolve_fam_room_documents(const Catalog& catalog, SearchState& state,
                                                    int choice);
std::vector<SearchEvent> resolve_door_to_toilet(const Catalog& catalog, SearchState& state);
std::vector<SearchEvent> resolve_tips_spot(const Catalog& catalog, SearchState& state);

struct ItemGetResult {
  bool ok = false;
  std::string_view key_item_id;
  std::string_view image_texture;
  std::string_view title_key;
  std::string_view description_key;
  std::vector<SearchEvent> events;
  std::string error;
};
ItemGetResult resolve_key_spot(const Catalog& catalog, const SearchState& state,
                               std::string_view key_item_id);

struct DoorToBarResult {
  bool ok = false;
  int remain_life_case = 0; // 0: ==0, 1: propertyless default ==1, 2: >=2 (U17)
  bool end05_script = false;
  std::string_view end05_script_name;
  double camera_offset_x = 90.0;
  double camera_offset_y = -60.0;
  double camera_offset_z = 10.0;
  std::string_view prerender;
  std::string_view bgm;
  bool start_main_game = true;
  std::vector<std::string_view> fam_anim_tags;
  std::vector<std::string_view> dialogue_keys;
  std::vector<SearchEvent> events;
  std::string error;
};
DoorToBarResult resolve_door_to_bar(const Catalog& catalog, SearchState& state);

// Generic interaction dispatch: availability check + flow for the spot's script.
enum class InteractionFlow : std::uint8_t {
  None = 0,
  Stool,
  Painting,
  Rabbit,
  FamRoomDoor,
  FamRoomExit,
  FamRoomMemo,
  FamRoomDocuments,
  DoorToBar,
  DoorToToilet,
  Tips,
  KeySpot,
  BlueprintOnly,
};
const char* interaction_flow_name(InteractionFlow value);

struct InteractionOutcome {
  bool ok = false;
  InteractDenyReason deny = InteractDenyReason::None;
  std::string_view spot;
  std::string_view script;
  InteractionFlow flow = InteractionFlow::None;
  std::vector<SearchEvent> events;
  std::string error;
};
InteractionOutcome execute_interaction(const Catalog& catalog, SearchState& state,
                                       std::string_view spot_short, const RuleHooks& hooks);

// ---------------------------------------------------------------------------
// Level progression and completion tracking
// ---------------------------------------------------------------------------

enum class LevelAdvanceDeny : std::uint8_t {
  None = 0,
  UnknownLevel,
  MaxLevel,
  ConditionDisabled,
  MissingKeyItem,
  InsufficientLevelWins,
  ScriptApprovalRequired,
};
const char* level_advance_deny_name(LevelAdvanceDeny value);

struct LevelAdvanceCheck {
  bool can_advance = false;
  LevelAdvanceDeny reason = LevelAdvanceDeny::MaxLevel;
  std::vector<std::string_view> missing_key_items;
  int next_level = 0;
};
LevelAdvanceCheck check_level_advance(const Catalog& catalog, const SearchState& state,
                                      const RuleHooks& hooks);

struct LevelAdvanceResult {
  bool ok = false;
  LevelAdvanceDeny deny = LevelAdvanceDeny::None;
  int from_level = 0;
  int to_level = 0;
  std::vector<std::string_view> lost_key_items;
  std::vector<SearchEvent> events;
};
LevelAdvanceResult advance_level(const Catalog& catalog, SearchState& state,
                                 const RuleHooks& hooks);

struct LevelWinResult {
  int level = 0;
  int level_win_count = 0;
  std::vector<std::string_view> returned_key_items;
  std::vector<SearchEvent> events;
};
LevelWinResult record_level_win(const Catalog& catalog, SearchState& state);

// Updates current_round_index and fam_table_level from a level round entry.
bool sync_round_from_level(const Catalog& catalog, SearchState& state, int round_index);

struct CompletionStatus {
  int tips_acquired = 0;
  int tips_total = 0;
  int paintings_seen = 0;
  int paintings_total = 3;
  int souls_owned = 0;
  int souls_total = 0;
  int common_owned = 0;
  int special_owned = 0;
  int unique_owned = 0;
  int key_items_owned = 0;
  int key_items_ever = 0;
  int key_items_total = 0;
  int drinks_unlocked = 0;
  int special_drinks_unlocked = 0;
  int rabbits_visited = 0;
  int rabbits_total = 0;
};
CompletionStatus compute_completion(const Catalog& catalog, const SearchState& state);

}  // namespace dg::gameplay::search
