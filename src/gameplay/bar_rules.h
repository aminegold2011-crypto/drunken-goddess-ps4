// Drunken Goddess Reflux PS4 port - clean-room bar, drink and skill-item rules (task g01).
//
// This module turns the evidence delivered by b05 (main-game state machine),
// b09 (bar/drink/skill-item rule research), b02 (typed asset representatives)
// and e08 (typed gameplay JSON extraction) into executable, host-testable rules.
//
// Evidence conventions used throughout:
//   * "Confirmed data"  - typed field values present in analysis/gameplay/extracted/data/*.json
//                         (e08, cross-checked against b02/b09).
//   * "Confirmed text"  - localized descriptions in analysis/gameplay/extracted/text/*.json.
//   * "Medium/High"     - rule semantics derived from data + localized text (or b09 candidate
//                         scalar decodes); the exact native/Blueprint arithmetic is not fully
//                         traced yet.
//   * "Low/Blocked"     - ambiguous mechanics isolated behind RuleHooks and listed in
//                         unresolved_mechanics(); no game formula is invented for them.
//
// Every rule emits BarEvent records carrying the rule_id that is documented in
// evidence_table(), and every ambiguous step has a documented hook + U-id.
// The default data tables in bar_rules_data.inc are generated deterministically
// from the extracted JSON by tools/gameplay/gen_bar_rules_data.py.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::gameplay::bar {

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
  std::string_view handling;  // how this module isolates it (hook / reference policy)
  std::string_view follow_up; // exact next investigation
  std::vector<std::string_view> rule_ids;
};

const std::vector<UnresolvedMechanic>& unresolved_mechanics();
const UnresolvedMechanic* find_unresolved(std::string_view id);

// ---------------------------------------------------------------------------
// Data structures (typed values generated from the e08 extracted manifests)
// ---------------------------------------------------------------------------

enum class DrinkStrength : std::uint8_t { Unknown = 0, Weak = 1, Strong = 2 };
const char* drink_strength_name(DrinkStrength value);

enum class RankAlcoholMode : std::uint8_t { Absolute = 0, OffsetFromAlcoholMax = 1 };
enum class SkillKind : std::uint8_t { Active = 0, BuffDebuff = 1, Legacy = 2 };
const char* skill_kind_name(SkillKind value);

enum class CutInCategory : std::uint8_t { None = 0, Rule = 1, Bottle = 2, Card = 3 };
const char* cut_in_category_name(CutInCategory value);

enum class TransformSource : std::uint8_t { SpecificDrink = 0, AlcoholType = 1 };
enum class AlcoholType : std::uint8_t { Unknown = 0, Weak = 1, Strong = 2 };

// Skill effect classes referenced by DA_SkillItemV2_* rank data (e08 objects).
enum class EffectClass : std::uint8_t {
  Unknown = 0,
  CheckGlassAlcohol,          // BP_SkillEffect_SelectGlass_CheckGlassAlcohol_C
  SelectGlassTwice,           // BP_SkillEffect_SelectGlassTwice_C
  ReduceAlcoholResultRandom,  // BP_SkillEffect_ReduceAlcoholResultRandom_C
  AddAlcoholToPlayer,         // BP_SkillEffect_AddAlcoholToPlayer_C
  AddAlcoholMax,              // BP_SkillEffect_AddAlcoholMax_C
  MultiplyAlcohol,            // BP_SkillEffect_SelectGlass_MultiplyAlcohol_C
  SelectGlassTwiceFam,        // BP_SkillEffect_SelectGlassTwice_Fam_C
  RemoveGlass,                // BP_SkillEffect_RemoveGlass_C
  AddDrawCard,                // BP_SkillEffect_AddDrawCard_C
  AddDrawCardByAlcohol,       // BP_SkillEffect_AddDrawCardByAlcoh_C
  ChangeDrinkCoinFlip,        // BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip_C
  GiveDeltaAlcohol,           // BP_SkillEffect_GiveDeltaAlcohol_C
  ClearCards,                 // BP_SkillEffect_ClearCards_C
  ChangeOtherCardRandom,      // BP_SkillEffect_ChangeOtherCardRandom_C
  OffsetAlcoholResult,        // BP_SkillEffect_OffsetAlcoholResult_C
};
const char* effect_class_name(EffectClass value);

struct SkillEffectRef {
  EffectClass effect = EffectClass::Unknown;
  std::string_view class_name;
  // Candidate scalar decodes from the b09 unversioned-effect payload:
  //   param  = int32 at payload offset 0 (candidate_values.int32_at_0)
  //   param2 = int32 at payload offset 4 decoded from raw_hex (only consumed for
  //            BP_SkillEffect_AddDrawCard_C where it matches localized Check counts)
  int param = 0;
  int param2 = 0;
  bool has_param = false;
};

struct SkillRankDef {
  int rank = 0; // 0..3 correspond to Lv.1..Lv.MAX (Trick keys SYS_00TRK_00_01..04)
  std::string_view description_key;
  std::vector<SkillEffectRef> effects;
};

struct WeightedSkillDef {
  int skill_id = 0;
  int weight = 0;
};

struct DrinkDef {
  int drink_id = 0;
  int alcohol = 0; // base ABV; negative for Water (DA_Drink_0030 -> -3)
  int tp = 0;      // TP absent in extracted DA_Drink_0080 properties -> 0
  bool draw_only_by_transform = false;
  bool ignore_per_glass_alcohol_effects = false;
  bool is_special = false;
  bool alcohol_follows_bartender = false;
  std::vector<WeightedSkillDef> additional_skills;
  int additional_special_skill = 0; // 0 = none
  std::string_view name_key;
};

struct SkillItemDef {
  int skill_id = 0;
  SkillKind kind = SkillKind::Active;
  bool is_special = false;
  bool enabled = true;
  int random_draw_rate = 0; // 0 when the RandomDrawRate property is absent
  bool has_hand_count_decay = false;
  double hand_count_decay = 0.0;
  bool has_required_alcohol = false;
  int required_alcohol = 0;
  std::vector<int> rank_required_alcohol;
  RankAlcoholMode rank_mode = RankAlcoholMode::Absolute;
  bool requires_unopened_glass = false;
  bool force_move_to_select_glass = false;
  bool can_select = true; // bCanSelect (default true; false on buff/debuff cards)
  bool auto_remove = false;
  int auto_remove_remain_turn = 0;
  std::string_view name_key;
  std::vector<SkillRankDef> ranks;
  std::vector<int> referenced_skill_items;
};

struct FamAbilityRef {
  std::string_view class_name; // BCS_FamSkillAbility_* or GA_FamSkillEffect_*_C
  bool is_native = false;      // true: /Script/Bacchus native class
  bool has_magnitude = false;  // EventMagnitude present in typed subobject
  double magnitude = 0.0;
};

struct FamRuleDef {
  int rule_id = 0;
  bool enabled = true;
  CutInCategory cut_in_category = CutInCategory::None;
  int required_unlocked_special_drink_count = 0;
  bool has_required_fam_alcohol_percent = false;
  int required_fam_alcohol_percent = 0;
  std::vector<int> required_unlocked_drinks;
  bool localization_missing = false; // keys absent from DA_LocalizeTextData_FamRule
  std::string_view name_key;
  std::string_view description_key;
  std::vector<FamAbilityRef> abilities;
};

struct TransformRuleDef {
  TransformSource source_type = TransformSource::SpecificDrink;
  int source_drink_id = 0;
  AlcoholType source_alcohol_type = AlcoholType::Unknown;
  int target_drink_id = 0;
  int rate = 0; // percent
  bool require_target_unlocked = false;
};

struct DeckPatternDef {
  int strong_count = 0;
  int weak_count = 0;
  int weight = 0;
};

struct DeckTemplateDef {
  int template_index = 0; // DA_DeckTemplate00..03
  int rate = 0;           // absent in 02/03 -> 0
  int strong_count = 0;
  int weak_count = 0;
};

struct LevelRowDef {
  int level = 0;
  int xp_to_this_level = 0;
  int xp_to_this_level_hard = 0;
  int alcohol_max = 0;
  int trick_count = 0;
  int hand_limit = 0;
  int lp = 0;
  int soul_capacity = 0;
  int soul_variety = 0;
};

struct KeyItemDef {
  std::string_view key_item_id;
  std::string_view name_key;
  std::vector<int> unlock_drinks_on_first_grant;
  // Skill item id referenced by GrantOnFamDefeatedBy; 0 when absent.
  // Field-name reading: the key item is granted when the Fam is defeated by this skill.
  int granted_on_fam_defeated_by_skill = 0;
};

struct FamComboWeightDef {
  int rule_id = 0;
  double multiplier = 1.0;
};

struct HardModifiersDef {
  std::vector<int> fam_skills_ignoring_fam_alcohol_condition;
  std::vector<FamComboWeightDef> fam_skill_combo_weight_multipliers;
  double fam_alcohol_max_multiplier = 1.0;
};

struct MainRuleDef {
  int initial_alcohol_max = 0; // 14 (DA_MainGameRule; distinct from DT_PlayerLevelStatus row 1 = 15)
  std::vector<int> initial_unlocked_drinks;
  std::vector<TransformRuleDef> drink_transform_rules;
  std::vector<DeckPatternDef> drink_deck_patterns;
  HardModifiersDef hard_modifiers;
  std::vector<int> fam_rule_data_assets; // 18 ids (DA_FamSkillItem_0010 excluded)
  int check_skill_item = 0;              // 1 (DA_SkillItemV2_0001)
  int self_destruct_trick = 0;           // 3 (DA_SkillItemV2_0003)
  int self_destruct_use_count = 0;       // 3
  int max_search_available_count = 0;    // 4
  int search_available_count_denominator = 0; // 5
};

struct RulesCatalog {
  MainRuleDef main_rule;
  std::vector<DrinkDef> drinks;
  std::vector<SkillItemDef> skill_items;
  std::vector<FamRuleDef> fam_rules;
  std::vector<DeckTemplateDef> deck_templates;
  std::vector<LevelRowDef> level_table;
  std::vector<KeyItemDef> key_items;

  const DrinkDef* find_drink(int drink_id) const;
  // Legacy DA_SkillItem_0006..0008 share ids 6..8 with active skills; find_skill
  // returns the non-legacy item first and find_legacy_skill returns the legacy one.
  const SkillItemDef* find_skill(int skill_id) const;
  const SkillItemDef* find_legacy_skill(int legacy_id) const;
  const FamRuleDef* find_fam_rule(int rule_id) const;
  const DeckTemplateDef* find_deck_template(int template_index) const;
  const LevelRowDef* find_level(int level) const;
  const LevelRowDef* find_level_for_xp(int total_xp, bool hard_mode) const;
  const KeyItemDef* find_key_item(std::string_view key_item_id) const;
};

const RulesCatalog& default_catalog();

// ---------------------------------------------------------------------------
// Rule context, events and random source interface
// ---------------------------------------------------------------------------

struct RuleContext {
  bool hard_mode = false;
  int player_intoxication = 0;
  int player_alcohol_max = 0;
  int fam_intoxication = 0;
  int fam_alcohol_max = 0;
  std::vector<int> unlocked_drinks;
  // True when this pick is a "combo" pick (two rules offered together); only the
  // hard-mode FamSkillComboWeightMultipliers path uses it (U09).
  bool combo_pick = false;
};

enum class EventType : std::uint16_t {
  Unknown = 0,
  // bottles / deck
  BottleOptionsBuilt,        // a = option count
  BottleAddedByRule,         // a = drink id, b = fam rule id
  BottleExcludedByRule,      // a = drink id, b = fam rule id
  BottleWeightModified,      // a = drink id, b = weight
  DeckPatternSelected,       // a = pattern index, b = pattern weight, c = total weight
  GlassDraw,                 // a = slot, b = base drink id, c = strength (1 weak / 2 strong)
  DrinkTransformed,          // a = slot, b = source drink id, c = target drink id
  // fam rules
  FamRuleSelected,           // a = rule id
  FamRuleActivated,          // a = rule id, b = coin multiplier, c = abv multiplier
  FamIntoxicationHalved,     // a = fam rule id, b = old intoxication, c = new intoxication
  FamGaugeProgressed,        // a = progress after, b = glasses, c = trigger due (0/1)
  FamRuleTriggered,          // a = progress after, b = threshold
  // glass / intoxication resolution
  GlassAbvComputed,          // a = drink id, b = final abv, c = base abv
  BuffsIgnored,              // a = drink id
  FamDecreeReversed,         // a = drink id, b = abv reversed
  IntoxicationDeltaComputed, // a = actor (1 player / 2 fam), b = delta, c = abv
  IntoxicationChanged,       // a = actor, b = raw delta, c = new intoxication
  BustEvaluated,             // a = actor, b = BustOutcome, c = final intoxication
  FemmeBlessingApplied,      // a = actor (1), b = new max, c = old max
  // skills / cards
  CardUsed,                  // a = skill id, b = rank, c = target (0 when none)
  SkillEffectRolled,         // a = skill id, b = roll (0..99), c = success (0/1)
  BuffCardAdded,             // a = skill id, b = remaining turns
  BuffCardTicked,            // a = skill id, b = remaining turns
  BuffCardExpired,           // a = skill id
  // progression
  KeyItemGranted,            // a = key item index, b = first grant (0/1)
  DrinkUnlocked,             // a = drink id, b = key item index
};

const char* event_type_name(EventType value);

struct BarEvent {
  EventType type = EventType::Unknown;
  std::string_view rule_id; // key into evidence_table()
  Confidence confidence = Confidence::Confirmed;
  int a = 0;
  int b = 0;
  int c = 0;
};

BarEvent make_event(EventType type, std::string_view rule_id, int a = 0, int b = 0, int c = 0,
                    Confidence confidence = Confidence::Confirmed);
std::string describe_event(const BarEvent& event);
std::string describe_events(const std::vector<BarEvent>& events);
// FNV-1a 64-bit digest over (type, rule_id, a, b, c) for deterministic trace checks.
std::uint64_t hash_event_log(const std::vector<BarEvent>& events);

// RNG boundary (game RNG algorithm unknown -> RNG-POLICY in evidence_table).
class RandomSource {
 public:
  virtual ~RandomSource() = default;
  // Uniform integer in [0, bound); bound must be > 0.
  virtual std::uint32_t uniform(std::uint32_t bound) = 0;
};

// Deterministic host RNG (SplitMix64) for tests/replays. Its stream is NOT
// claimed to match the original game's random number generator.
class DeterministicRng final : public RandomSource {
 public:
  explicit DeterministicRng(std::uint64_t seed);
  std::uint32_t uniform(std::uint32_t bound) override;
  std::uint64_t next_u64();

 private:
  std::uint64_t state_;
};

// ---------------------------------------------------------------------------
// Rule hooks: every ambiguous/blocked formula is replaceable here (see U-ids)
// ---------------------------------------------------------------------------

struct BottleOption {
  int drink_id = 0;
  int weight = 1;
};

enum class Actor : std::uint8_t { Player = 1, Fam = 2 };
const char* actor_name(Actor value);

struct GlassDeltaInput {
  const DrinkDef* drink = nullptr;
  Actor actor = Actor::Player;
  int base_abv = 0;
  int abv_after_multipliers = 0;
  int glass_multiplier = 1;
  int active_fam_rule_id = 0;
  int fam_intoxication = 0;
  std::vector<int> buff_card_ids;
  bool halve_result = false;
};

enum class BustOutcome : std::uint8_t {
  Safe = 0,
  Busted = 1,
  LastCallReset = 2,
  OverkillBusted = 3,
};
const char* bust_outcome_name(BustOutcome value);

struct BustPolicyResult {
  BustOutcome outcome = BustOutcome::Safe;
  int adjusted_intoxication = 0;
};

struct FamGaugeOutput {
  int progress_after = 0;
  bool trigger_due = false;
};

struct RuleHooks {
  // U01: strong/weak drink classification. Empty hook => DrinkStrength::Unknown.
  std::function<DrinkStrength(int drink_id)> classify_drink;

  // U02: RequiredFamAlcoholPercent semantics (rule 0006 = 50). Receives the
  // reference answer (hypothesis: fam_intoxication >= required% of fam_max).
  std::function<bool(const FamRuleDef& rule, int fam_intoxication, int fam_alcohol_max,
                     bool reference)>
      fam_alcohol_percent_condition;

  // U03: transform decision. When set, it replaces the reference resolver and
  // must return the final drink id (same id = no transform).
  std::function<int(int drink_id, const std::vector<int>& unlocked_drinks,
                    const RulesCatalog& catalog, const RuleHooks& hooks, RandomSource& rng)>
      resolve_transform;

  // U04: integer division rounding for halving. Default: numerator / denominator.
  std::function<int(int numerator, int denominator)> divide_round;

  // U05: per-glass delta override. Receives the reference pipeline breakdown and
  // must return the final intoxication delta.
  std::function<int(const GlassDeltaInput& input, int reference_delta)> resolve_alcohol_delta;

  // U06: bust / Last Call boundary policy. Receives the reference decision and
  // must return the decision to apply.
  std::function<BustPolicyResult(int new_intoxication, int alcohol_max, bool is_fam,
                                 int active_fam_rule_id, const BustPolicyResult& reference)>
      evaluate_bust;

  // U07: effective per-rank alcohol thresholds (Brain Fog, offset mode). Receives
  // the reference thresholds and must return the thresholds to use.
  std::function<std::vector<int>(const SkillItemDef& skill, int alcohol_max,
                                 int active_fam_rule_id, const std::vector<int>& reference)>
      effective_rank_thresholds;

  // U08: random card draw weight. Receives the reference weight and must return
  // the weight to use (<= 0 removes the card from the random pool).
  std::function<double(const SkillItemDef& skill, int copies_in_hand, int hand_size,
                       double reference)>
      draw_weight;

  // U09: Fam rule selection weight. Receives the reference weight (1.0, or the
  // hard-mode combo multiplier for 0006) and must return the weight to use.
  std::function<double(const FamRuleDef& rule, const RuleContext& ctx, double reference)>
      fam_rule_weight;

  // U10: base ABV resolution for a glass (Astaquila 0120 bAlcoholFollowsBartender
  // makes the reference base ABV equal ctx.fam_intoxication). Receives the
  // reference base ABV and returns the base ABV to use before multipliers.
  std::function<int(const DrinkDef& drink, Actor actor, const RuleContext& ctx, int reference)>
      resolve_base_abv;

  // U11: Femme's Blessing trigger predicate. Receives the reference answer
  // (player_glass_abv <= fam_glass_abv) and returns the predicate result.
  std::function<bool(int player_glass_abv, int fam_glass_abv, bool reference)>
      femme_blessing_triggers;

  // U12: Fam rule gauge policy. Receives the reference result and returns the
  // gauge result to apply.
  std::function<FamGaugeOutput(int progress_before, int glasses_drunk,
                               int active_fam_rule_id, const FamGaugeOutput& reference)>
      fam_rule_trigger;

  // U13: intoxication floor clamp. Default: value < 0 ? 0 : value.
  std::function<int(int value)> clamp_intoxication;

  // U14: glass sampling from the filtered option pool. Receives the reference
  // picks (drink ids, `count` entries) and returns the picks to use.
  std::function<std::vector<int>(const std::vector<BottleOption>& candidates, int count,
                                 int strength, RandomSource& rng,
                                 const std::vector<int>& reference)>
      sample_drinks;
};

// ---------------------------------------------------------------------------
// Fam rules
// ---------------------------------------------------------------------------

struct FamRuleBehavior {
  bool valid = false;
  int rule_id = 0;
  bool blocked = false;                 // 0010: disabled + missing localization + no ability
  int coin_multiplier = 1;              // 0001 -> 2, 0002 -> 3 (earned and spent)
  int abv_multiplier = 1;               // 0001 -> 2, 0002 -> 3 (every drink + gauge step)
  bool doubles_gauge_progress = false;  // 0001
  bool triggers_next_turn = false;      // 0002
  std::vector<int> add_bottle_drinks;   // 0003 {30}, 0004 {40}, 0006 {120}
  bool special_weight_doubled = false;  // 0005
  bool halve_fam_intoxication = false;  // 0006
  bool bottle_abv_min_5 = false;        // 0008
  int card_requirement_bonus = 0;       // 0009 -> 20
  std::vector<int> restrict_bottles_to; // 0011 -> {30, 40}
  bool chaos_trick = false;             // 0007
  bool limit_trick_type = false;        // 0012
  bool fam_drink_reduces_alcohol = false; // 0013
  bool last_call = false;               // 0014
  bool hangover = false;                // 0015
  bool blind_shuffle = false;           // 0016
  bool femme_blessing = false;          // 0017
  bool prohibition = false;             // 0018
  bool trick_tax = false;               // 0019
};

FamRuleBehavior describe_fam_rule(const RulesCatalog& catalog, int rule_id);

bool fam_rule_eligible(const RulesCatalog& catalog, const FamRuleDef& rule,
                       const RuleContext& ctx, const RuleHooks& hooks,
                       std::string* reason = nullptr);
std::vector<int> eligible_fam_rules(const RulesCatalog& catalog, const RuleContext& ctx,
                                    const RuleHooks& hooks);

struct FamRuleSelection {
  bool ok = false;
  int rule_id = 0;
  std::vector<std::pair<int, double>> weights; // eligible rules in catalog order
  std::vector<BarEvent> events;
  std::string error;
};

FamRuleSelection select_fam_rule(const RulesCatalog& catalog, const RuleContext& ctx,
                                 RandomSource& rng, const RuleHooks& hooks);

struct FamGaugeResult {
  int progress_after = 0;
  bool trigger_due = false;
  bool forced_next_turn = false; // 0002 Triple: "Femme's Deception will trigger next turn."
  std::vector<BarEvent> events;
};

FamGaugeResult advance_fam_rule_gauge(const RulesCatalog& catalog, int progress_before,
                                      int glasses_drunk_by_fam, int active_fam_rule_id,
                                      const RuleHooks& hooks);

// 0001 Double -> x2, 0002 Triple -> x3; other rules x1. Applies to earned and spent coins.
int adjust_coin_amount(const RulesCatalog& catalog, int base_amount, int active_fam_rule_id);

struct FamActivationResult {
  int fam_intoxication_after = 0;
  std::vector<BarEvent> events;
};

// Applies the activation-time effect of a Fam rule (currently 0006 halving of
// Fam intoxication; U04) and emits FamRuleActivated.
FamActivationResult apply_fam_rule_activation(const RulesCatalog& catalog, int rule_id,
                                              int fam_intoxication, const RuleHooks& hooks);

// ---------------------------------------------------------------------------
// Bottle options, deck building and drink transforms
// ---------------------------------------------------------------------------

struct BottleOptionsResult {
  std::vector<BottleOption> options; // sorted by drink_id
  std::vector<BarEvent> events;
};

BottleOptionsResult build_bottle_options(const RulesCatalog& catalog, const RuleContext& ctx,
                                         int active_fam_rule_id);

// Reference transform resolver (U03): rules in catalog order, roll_percent < rate,
// first triggered rule wins, no chaining.
int reference_resolve_transform(const RulesCatalog& catalog, int drink_id,
                                const std::vector<int>& unlocked_drinks,
                                const RuleHooks& hooks, RandomSource& rng);

struct BuiltGlass {
  int slot = 0;
  int base_drink_id = 0;
  int final_drink_id = 0;
  bool transformed = false;
  DrinkStrength strength = DrinkStrength::Unknown;
};

struct DeckBuildResult {
  bool ok = false;
  std::string_view unresolved_id; // "U01" when strong/weak classification is missing
  int pattern_index = -1;
  std::vector<BuiltGlass> glasses;
  std::vector<BarEvent> events;
  std::string error;
};

DeckBuildResult build_turn_glasses(const RulesCatalog& catalog, const RuleContext& ctx,
                                   int active_fam_rule_id, RandomSource& rng,
                                   const RuleHooks& hooks);

// ---------------------------------------------------------------------------
// Glass intake / intoxication / bust evaluation
// ---------------------------------------------------------------------------

struct GlassResolutionInput {
  int drink_id = 0;
  Actor actor = Actor::Player;
  int glass_multiplier = 1;       // Demon's Blessing 2..5 (rank parameter)
  std::vector<int> buff_card_ids; // Demon's Liver / Bad Buzz cards held by the player
  bool halve_result = false;      // Double-Fist roll succeeded
  int active_fam_rule_id = 0;
};

struct GlassResolution {
  int base_abv = 0;
  int abv_after_multipliers = 0;
  int buff_offset = 0;
  int delta = 0;
  bool buffs_ignored = false;
  bool fam_decree_reversed = false;
  bool delta_overridden = false;
  std::vector<BarEvent> events;
};

GlassResolution resolve_glass_intoxication(const RulesCatalog& catalog,
                                           const GlassResolutionInput& input,
                                           const RuleContext& ctx, const RuleHooks& hooks);

struct IntoxicationState {
  int player_intoxication = 0;
  int player_alcohol_max = 0;
  int fam_intoxication = 0;
  int fam_alcohol_max = 0;
};

struct DrinkApplication {
  IntoxicationState state;
  int new_intoxication = 0;
  BustOutcome outcome = BustOutcome::Safe;
  int adjusted_intoxication = 0; // differs from new_intoxication on LastCallReset
  std::vector<BarEvent> events;
};

DrinkApplication apply_intoxication_delta(const RulesCatalog& catalog,
                                          const IntoxicationState& state, Actor actor, int delta,
                                          int active_fam_rule_id, const RuleHooks& hooks);

struct FemmeBlessingResult {
  bool triggered = false;
  int player_alcohol_max_after = 0;
  std::vector<BarEvent> events;
};

FemmeBlessingResult evaluate_femme_blessing(const RulesCatalog& catalog, int active_fam_rule_id,
                                            int player_glass_abv, int fam_glass_abv,
                                            int player_alcohol_max, const RuleHooks& hooks);

// ---------------------------------------------------------------------------
// Skill items: rank/requirement, rank parameters, use resolution, buffs, draw
// ---------------------------------------------------------------------------

enum class CardBlockReason : std::uint8_t {
  None = 0,
  UnknownSkill = 1,
  NotSelectable = 2,
  IntoxicationTooLow = 3,
  SealedByProhibition = 4,
  LockedByLimitRule = 5,
  NeedsCoinsTrickTax = 6,
};
const char* card_block_reason_name(CardBlockReason value);

struct CardRequirement {
  bool valid = false;
  int skill_id = 0;
  int active_rank = -1;         // highest rank whose effective threshold <= intoxication
  std::vector<int> thresholds;  // effective thresholds per rank
  int required_alcohol = 0;     // thresholds[0] when thresholds is non-empty
  bool can_use = false;
  CardBlockReason block_reason = CardBlockReason::None;
};

CardRequirement evaluate_card_requirement(const RulesCatalog& catalog, int skill_id,
                                          int intoxication, int alcohol_max,
                                          int active_fam_rule_id, const RuleHooks& hooks);

struct HandBlockState {
  bool sealed_by_prohibition = false; // rule 0018 (which cards are sealed is tracked by caller; U19)
  bool excluded_by_limit_rule = false; // rule 0012 (chosen trick type tracked by caller; U19)
  bool trick_tax_requires_coin = false; // rule 0019
  bool has_enough_coins = false;
};

void apply_hand_blockers(CardRequirement& requirement, const HandBlockState& blockers);

struct SkillRankParameters {
  int skill_id = 0;
  int rank = 0;
  // 0001 Check
  int extra_check_chance = 0; // 0/30/60/90
  // 0002 Double-Fist
  int halve_gain_chance = 0; // 0/10/25/50
  // 0003 Cool Off
  int intoxication_delta = 0; // -8/-8/-8/-10
  int alcohol_max_delta = 0;  // -3/-2/-1/-1
  // 0004 Demon's Blessing
  int glass_abv_multiplier = 1; // 2/3/4/5 (payload 0 on Lv.1 means default x2; U22)
  // 0005 Bell of Confusion
  int fam_drinks_glasses = 2;
  int success_chance = 0; // 50/70/90/100
  int fail_chance = 0;    // 50/30/10/0
  // 0006 Breakthrough
  bool smashes_glass = false;
  int draw_check_chance = 0; // 0/50/100/100
  int draw_check_count = 0;  // 0/1/1/2
  // 0007 Doping
  int liver_tier = 0;    // 1..4
  int liver_card_id = 0; // 101..104
  // 0008 Heaven or Hell
  int coin_spin_speed_percent = 100; // 100/50/25/10 (payload 0 on Lv.1 means 100; U22)
  // 0009 Pukey Kiss
  bool shifts_gain_to_fam = false;
  int forced_check_cards = 0; // 0/1/2/3 (localized text; raw ClearCards payload mismatch -> U15)
  // 0010 Resetting Shot
  bool rerolls_hand_cards = false;
  int bonus_check_chance = 0; // 0/25/50/100
  std::vector<SkillEffectRef> effects;
};

SkillRankParameters rank_parameters(const RulesCatalog& catalog, int skill_id, int rank,
                                    std::string_view* unresolved_id = nullptr);

enum class SkillUseError : std::uint8_t {
  None = 0,
  UnknownSkill = 1,
  UnsupportedSkillKind = 2,
  InvalidRank = 3,
  TargetMustBeUnopenedGlass = 4,
};
const char* skill_use_error_name(SkillUseError value);

struct SkillUseContext {
  int rank = 0;
  int glasses_drunk = 0; // total glasses drunk so far (Doping scope is caller-supplied; U08)
  bool glass_is_unopened = false; // Check precondition (bRequiresUnopenedGlass)
};

struct SkillUseOutcome {
  bool ok = false;
  SkillUseError error = SkillUseError::None;
  int skill_id = 0;
  int rank = 0;
  bool proceeds_to_glass_selection = false; // bForceMoveToSelectGlass
  bool checks_selected_glass = false;       // 0001
  int extra_glass_check_chance = 0;
  bool extra_glass_check_proc = false;
  int glasses_to_drink = 0;                 // 0002 -> 2
  int halve_gain_chance = 0;
  bool halve_gain_proc = false;
  int intoxication_delta = 0;               // 0003
  int alcohol_max_delta = 0;                // 0003
  int glass_abv_multiplier = 1;             // 0004
  int fam_glasses_to_drink = 0;             // 0005 -> 2
  int fam_confusion_success_chance = 0;
  bool fam_confusion_proc = false;
  bool smashes_glass = false;               // 0006
  int draw_check_chance = 0;
  int draw_check_count = 0;
  bool draw_check_proc = false;
  std::vector<int> buff_cards_to_add;       // 0007
  bool coin_flip_transform = false;         // 0008
  int coin_spin_speed_percent = 100;        // 0008
  bool shifts_gain_to_fam = false;          // 0009
  int forced_check_cards_after_next_draw = 0; // 0009
  bool rerolls_hand_cards = false;          // 0010
  int bonus_check_chance = 0;               // 0010
  bool bonus_check_proc = false;
  std::vector<BarEvent> events;
};

SkillUseOutcome resolve_skill_use(const RulesCatalog& catalog, int skill_id,
                                  const SkillUseContext& ctx, RandomSource& rng,
                                  const RuleHooks& hooks);

double skill_draw_weight(const RulesCatalog& catalog, int skill_id, int copies_in_hand,
                         int hand_size, const RuleHooks& hooks);
std::optional<int> draw_random_skill(const RulesCatalog& catalog, const std::vector<int>& hand,
                                     RandomSource& rng, const RuleHooks& hooks);

int buff_alcohol_offset(const RulesCatalog& catalog, int skill_id);
bool is_buff_card(const RulesCatalog& catalog, int skill_id);

struct BuffCardState {
  int skill_id = 0;
  int remaining_turns = 0;
};

BuffCardState make_buff_card(const RulesCatalog& catalog, int skill_id);

struct BuffTickResult {
  std::vector<BuffCardState> cards;
  std::vector<BarEvent> events;
};

// End-of-turn tick: remaining_turns -= 1; cards reaching 0 expire (U17 timing).
BuffTickResult tick_buff_cards(const RulesCatalog& catalog,
                               const std::vector<BuffCardState>& cards);

// ---------------------------------------------------------------------------
// Progression, key items and b05 main-game loop mapping
// ---------------------------------------------------------------------------

const LevelRowDef* level_for_xp(const RulesCatalog& catalog, int total_xp, bool hard_mode);

// Returns the key item whose GrantOnFamDefeatedBy references defeating_skill_id.
const KeyItemDef* key_item_for_fam_defeat_skill(const RulesCatalog& catalog,
                                                int defeating_skill_id);

struct KeyGrantResult {
  bool granted = false;
  std::vector<int> unlocked_drinks;
  std::vector<BarEvent> events;
};

KeyGrantResult grant_key_item(const RulesCatalog& catalog, std::string_view key_item_id,
                              bool first_grant, std::vector<int> unlocked_drinks);

struct LoopTransitionRef {
  std::string_view transition_id; // b05 T01..T27
  std::string_view from_state;
  std::string_view to_state;
  Confidence confidence = Confidence::Confirmed; // b05 confirmed / mixed -> Medium / hyp -> Low
  std::string_view b05_confidence;
  std::string_view trigger;
  std::string_view rule_entry; // g01 function(s) or evidence id relevant to this transition
};

// Main-game transitions T01..T27 from analysis/gameplay/state_machine.json (b05),
// annotated with the g01 rules that execute at each phase.
const std::vector<LoopTransitionRef>& bar_loop_transitions();

} // namespace dg::gameplay::bar
