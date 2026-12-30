// Drunken Goddess Reflux PS4 port - clean-room bar, drink and skill-item rules (task g01).
//
// Implementation notes:
//   * Data tables are generated from the extracted JSON evidence by
//     tools/gameplay/gen_bar_rules_data.py (see bar_rules_data.inc header for
//     per-source SHA-256 hashes).
//   * Every ambiguous or untraced formula is isolated behind RuleHooks and/or
//     listed in unresolved_mechanics() (U01..U24). Reference behaviour is
//     always documented next to the code that implements it.
//   * BarEvent::rule_id values are all keys in evidence_table(); unit tests
//     enforce that invariant on every trace produced by the rules.

#include "gameplay/bar_rules.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>

namespace dg::gameplay::bar {
namespace {

#include "bar_rules_data.inc"

// ---------------------------------------------------------------------------
// Small internal helpers
// ---------------------------------------------------------------------------

bool contains_id(const std::vector<int>& values, int needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

std::vector<int> unique_sorted_ids(const std::vector<int>& values) {
  std::vector<int> out = values;
  std::sort(out.begin(), out.end());
  out.erase(std::unique(out.begin(), out.end()), out.end());
  return out;
}

// Reference weighted pick over positive weights. The roll is a uniform integer
// in [0, 1,000,000) scaled by the total weight; this is a host-side policy, not
// a claim about the original game's RNG (see RNG-POLICY in evidence_table()).
std::size_t weighted_pick(const std::vector<double>& weights, RandomSource& rng) {
  double total = 0.0;
  for (double w : weights) {
    if (w > 0.0) {
      total += w;
    }
  }
  if (!(total > 0.0)) {
    return weights.size();
  }
  constexpr std::uint32_t kScale = 1000000u;
  const double roll =
      static_cast<double>(rng.uniform(kScale)) / static_cast<double>(kScale) * total;
  double acc = 0.0;
  std::size_t last_positive = weights.size();
  for (std::size_t i = 0; i < weights.size(); ++i) {
    if (!(weights[i] > 0.0)) {
      continue;
    }
    last_positive = i;
    acc += weights[i];
    if (roll < acc) {
      return i;
    }
  }
  return last_positive;
}

std::size_t weighted_pick_options(const std::vector<BottleOption>& options, RandomSource& rng) {
  std::vector<double> weights;
  weights.reserve(options.size());
  for (const BottleOption& option : options) {
    weights.push_back(static_cast<double>(option.weight > 0 ? option.weight : 0));
  }
  return weighted_pick(weights, rng);
}

// Event helper taking the confidence from the evidence table so emitted traces
// stay consistent with the documented evidence.
BarEvent event_for(EventType type, std::string_view rule_id, int a = 0, int b = 0, int c = 0) {
  Confidence confidence = Confidence::Medium;
  if (const EvidenceRef* ref = find_evidence(rule_id); ref != nullptr) {
    confidence = ref->confidence;
  }
  return make_event(type, rule_id, a, b, c, confidence);
}

const SkillEffectRef* find_effect(const SkillRankDef& rank, EffectClass effect) {
  for (const SkillEffectRef& ref : rank.effects) {
    if (ref.effect == effect) {
      return &ref;
    }
  }
  return nullptr;
}

bool has_effect(const SkillRankDef& rank, EffectClass effect) {
  return find_effect(rank, effect) != nullptr;
}

int base_abv_reference(const DrinkDef& drink, const RuleContext& ctx) {
  return drink.alcohol_follows_bartender ? ctx.fam_intoxication : drink.alcohol;
}

// Reference sampling policy (U14): weighted pick with replacement over the
// candidate pool, `count` draws in order.
std::vector<int> reference_sample(const std::vector<BottleOption>& candidates, int count,
                                  RandomSource& rng) {
  std::vector<int> picks;
  if (count <= 0 || candidates.empty()) {
    return picks;
  }
  picks.reserve(static_cast<std::size_t>(count));
  for (int i = 0; i < count; ++i) {
    const std::size_t index = weighted_pick_options(candidates, rng);
    if (index >= candidates.size()) {
      break;
    }
    picks.push_back(candidates[index].drink_id);
  }
  return picks;
}

std::uint64_t fnv1a_feed(std::uint64_t hash, std::uint8_t byte) {
  hash ^= static_cast<std::uint64_t>(byte);
  hash *= 1099511628211ULL;
  return hash;
}

void fnv1a_feed_u32(std::uint64_t& hash, std::uint32_t value) {
  for (int i = 0; i < 4; ++i) {
    hash = fnv1a_feed(hash, static_cast<std::uint8_t>((value >> (i * 8)) & 0xffu));
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Enum names
// ---------------------------------------------------------------------------

const char* confidence_name(Confidence value) {
  switch (value) {
    case Confidence::Confirmed:
      return "Confirmed";
    case Confidence::High:
      return "High";
    case Confidence::Medium:
      return "Medium";
    case Confidence::Low:
      return "Low";
    case Confidence::Blocked:
      return "Blocked";
  }
  return "Unknown";
}

const char* drink_strength_name(DrinkStrength value) {
  switch (value) {
    case DrinkStrength::Unknown:
      return "Unknown";
    case DrinkStrength::Weak:
      return "Weak";
    case DrinkStrength::Strong:
      return "Strong";
  }
  return "Unknown";
}

const char* skill_kind_name(SkillKind value) {
  switch (value) {
    case SkillKind::Active:
      return "Active";
    case SkillKind::BuffDebuff:
      return "BuffDebuff";
    case SkillKind::Legacy:
      return "Legacy";
  }
  return "Unknown";
}

const char* cut_in_category_name(CutInCategory value) {
  switch (value) {
    case CutInCategory::None:
      return "None";
    case CutInCategory::Rule:
      return "Rule";
    case CutInCategory::Bottle:
      return "Bottle";
    case CutInCategory::Card:
      return "Card";
  }
  return "Unknown";
}

const char* effect_class_name(EffectClass value) {
  switch (value) {
    case EffectClass::Unknown:
      return "Unknown";
    case EffectClass::CheckGlassAlcohol:
      return "CheckGlassAlcohol";
    case EffectClass::SelectGlassTwice:
      return "SelectGlassTwice";
    case EffectClass::ReduceAlcoholResultRandom:
      return "ReduceAlcoholResultRandom";
    case EffectClass::AddAlcoholToPlayer:
      return "AddAlcoholToPlayer";
    case EffectClass::AddAlcoholMax:
      return "AddAlcoholMax";
    case EffectClass::MultiplyAlcohol:
      return "MultiplyAlcohol";
    case EffectClass::SelectGlassTwiceFam:
      return "SelectGlassTwiceFam";
    case EffectClass::RemoveGlass:
      return "RemoveGlass";
    case EffectClass::AddDrawCard:
      return "AddDrawCard";
    case EffectClass::AddDrawCardByAlcohol:
      return "AddDrawCardByAlcohol";
    case EffectClass::ChangeDrinkCoinFlip:
      return "ChangeDrinkCoinFlip";
    case EffectClass::GiveDeltaAlcohol:
      return "GiveDeltaAlcohol";
    case EffectClass::ClearCards:
      return "ClearCards";
    case EffectClass::ChangeOtherCardRandom:
      return "ChangeOtherCardRandom";
    case EffectClass::OffsetAlcoholResult:
      return "OffsetAlcoholResult";
  }
  return "Unknown";
}

const char* actor_name(Actor value) {
  switch (value) {
    case Actor::Player:
      return "Player";
    case Actor::Fam:
      return "Fam";
  }
  return "Unknown";
}

const char* bust_outcome_name(BustOutcome value) {
  switch (value) {
    case BustOutcome::Safe:
      return "Safe";
    case BustOutcome::Busted:
      return "Busted";
    case BustOutcome::LastCallReset:
      return "LastCallReset";
    case BustOutcome::OverkillBusted:
      return "OverkillBusted";
  }
  return "Unknown";
}

const char* card_block_reason_name(CardBlockReason value) {
  switch (value) {
    case CardBlockReason::None:
      return "None";
    case CardBlockReason::UnknownSkill:
      return "UnknownSkill";
    case CardBlockReason::NotSelectable:
      return "NotSelectable";
    case CardBlockReason::IntoxicationTooLow:
      return "IntoxicationTooLow";
    case CardBlockReason::SealedByProhibition:
      return "SealedByProhibition";
    case CardBlockReason::LockedByLimitRule:
      return "LockedByLimitRule";
    case CardBlockReason::NeedsCoinsTrickTax:
      return "NeedsCoinsTrickTax";
  }
  return "Unknown";
}

const char* skill_use_error_name(SkillUseError value) {
  switch (value) {
    case SkillUseError::None:
      return "None";
    case SkillUseError::UnknownSkill:
      return "UnknownSkill";
    case SkillUseError::UnsupportedSkillKind:
      return "UnsupportedSkillKind";
    case SkillUseError::InvalidRank:
      return "InvalidRank";
    case SkillUseError::TargetMustBeUnopenedGlass:
      return "TargetMustBeUnopenedGlass";
  }
  return "Unknown";
}

const char* event_type_name(EventType value) {
  switch (value) {
    case EventType::Unknown:
      return "Unknown";
    case EventType::BottleOptionsBuilt:
      return "BottleOptionsBuilt";
    case EventType::BottleAddedByRule:
      return "BottleAddedByRule";
    case EventType::BottleExcludedByRule:
      return "BottleExcludedByRule";
    case EventType::BottleWeightModified:
      return "BottleWeightModified";
    case EventType::DeckPatternSelected:
      return "DeckPatternSelected";
    case EventType::GlassDraw:
      return "GlassDraw";
    case EventType::DrinkTransformed:
      return "DrinkTransformed";
    case EventType::FamRuleSelected:
      return "FamRuleSelected";
    case EventType::FamRuleActivated:
      return "FamRuleActivated";
    case EventType::FamIntoxicationHalved:
      return "FamIntoxicationHalved";
    case EventType::FamGaugeProgressed:
      return "FamGaugeProgressed";
    case EventType::FamRuleTriggered:
      return "FamRuleTriggered";
    case EventType::GlassAbvComputed:
      return "GlassAbvComputed";
    case EventType::BuffsIgnored:
      return "BuffsIgnored";
    case EventType::FamDecreeReversed:
      return "FamDecreeReversed";
    case EventType::IntoxicationDeltaComputed:
      return "IntoxicationDeltaComputed";
    case EventType::IntoxicationChanged:
      return "IntoxicationChanged";
    case EventType::BustEvaluated:
      return "BustEvaluated";
    case EventType::FemmeBlessingApplied:
      return "FemmeBlessingApplied";
    case EventType::CardUsed:
      return "CardUsed";
    case EventType::SkillEffectRolled:
      return "SkillEffectRolled";
    case EventType::BuffCardAdded:
      return "BuffCardAdded";
    case EventType::BuffCardTicked:
      return "BuffCardTicked";
    case EventType::BuffCardExpired:
      return "BuffCardExpired";
    case EventType::KeyItemGranted:
      return "KeyItemGranted";
    case EventType::DrinkUnlocked:
      return "DrinkUnlocked";
  }
  return "Unknown";
}

// ---------------------------------------------------------------------------
// Catalog lookups
// ---------------------------------------------------------------------------

const DrinkDef* RulesCatalog::find_drink(int drink_id) const {
  for (const DrinkDef& drink : drinks) {
    if (drink.drink_id == drink_id) {
      return &drink;
    }
  }
  return nullptr;
}

const SkillItemDef* RulesCatalog::find_skill(int skill_id) const {
  // Non-legacy first: legacy DA_SkillItem_0006..0008 share ids 6..8.
  for (const SkillItemDef& skill : skill_items) {
    if (skill.skill_id == skill_id && skill.kind != SkillKind::Legacy) {
      return &skill;
    }
  }
  return nullptr;
}

const SkillItemDef* RulesCatalog::find_legacy_skill(int legacy_id) const {
  for (const SkillItemDef& skill : skill_items) {
    if (skill.skill_id == legacy_id && skill.kind == SkillKind::Legacy) {
      return &skill;
    }
  }
  return nullptr;
}

const FamRuleDef* RulesCatalog::find_fam_rule(int rule_id) const {
  for (const FamRuleDef& rule : fam_rules) {
    if (rule.rule_id == rule_id) {
      return &rule;
    }
  }
  return nullptr;
}

const DeckTemplateDef* RulesCatalog::find_deck_template(int template_index) const {
  for (const DeckTemplateDef& deck : deck_templates) {
    if (deck.template_index == template_index) {
      return &deck;
    }
  }
  return nullptr;
}

const LevelRowDef* RulesCatalog::find_level(int level) const {
  for (const LevelRowDef& row : level_table) {
    if (row.level == level) {
      return &row;
    }
  }
  return nullptr;
}

const LevelRowDef* RulesCatalog::find_level_for_xp(int total_xp, bool hard_mode) const {
  const LevelRowDef* best = nullptr;
  for (const LevelRowDef& row : level_table) {
    const int threshold = hard_mode ? row.xp_to_this_level_hard : row.xp_to_this_level;
    if (threshold <= total_xp && (best == nullptr || row.level > best->level)) {
      best = &row;
    }
  }
  return best;
}

const KeyItemDef* RulesCatalog::find_key_item(std::string_view key_item_id) const {
  for (const KeyItemDef& item : key_items) {
    if (item.key_item_id == key_item_id) {
      return &item;
    }
  }
  return nullptr;
}

const RulesCatalog& default_catalog() {
  static const RulesCatalog catalog = [] {
    RulesCatalog c;
    populate_generated_catalog(c);
    return c;
  }();
  return catalog;
}

// ---------------------------------------------------------------------------
// Deterministic host RNG (SplitMix64; host policy only, see RNG-POLICY)
// ---------------------------------------------------------------------------

DeterministicRng::DeterministicRng(std::uint64_t seed) : state_(seed) {}

std::uint64_t DeterministicRng::next_u64() {
  state_ += 0x9e3779b97f4a7c15ULL;
  std::uint64_t z = state_;
  z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
  z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
  return z ^ (z >> 31);
}

std::uint32_t DeterministicRng::uniform(std::uint32_t bound) {
  if (bound == 0) {
    return 0;
  }
  return static_cast<std::uint32_t>(next_u64() % static_cast<std::uint64_t>(bound));
}

// ---------------------------------------------------------------------------
// Evidence table and unresolved mechanics
// ---------------------------------------------------------------------------

const std::vector<EvidenceRef>& evidence_table() {
  static const std::vector<EvidenceRef> table = {
      {"DATA-DRINKS",
       "analysis/gameplay/extracted/data/drinks.json (e08; sha256 78c42ba460970092...)",
       "assets[12]: DA_Drink_0010..0120 properties",
       Confidence::Confirmed,
       "Typed fields only: DrinkID, Alcohol, TP (absent on 0080 -> 0), bDrawOnlyByTransform, "
       "bIgnorePerGlassAlcoholEffects, bIsSpecial, bAlcoholFollowsBartender, AdditionalSkills, "
       "AdditionalSpecialSkill, DrinkName key."},
      {"DATA-SKILLS",
       "analysis/gameplay/extracted/data/skill_items.json (e08; sha256 c5107e1aa0ab4209...)",
       "assets[21]: active 0001-0010, buff/debuff 0101-0204, legacy DA_SkillItem_0006..0008",
       Confidence::Confirmed,
       "Typed fields: SkillItemID, SkillDataMap rank keys/effects/descriptions, RandomDrawRate, "
       "HandCountDrawDecay (0.7 on 0002/0003), RequiredAlcohol, RankRequiredAlcohol(+Mode), "
       "bRequiresUnopenedGlass, bForceMoveToSelectGlass, bCanSelect, bAutoRemove, "
       "AutoRemoveRemainTurn=2, bIsEnabled=false on legacy 0006..0008."},
      {"DATA-FAM",
       "analysis/gameplay/extracted/data/fam_skills.json (e08; sha256 7d750338bc6abc16...)",
       "assets[19]: DA_FamSkillItem_0001..0019",
       Confidence::Confirmed,
       "Typed fields: SkillItemID, bIsEnabled (0005/0010/0016 false), CutInCategory (absent on "
       "0005/0010/0018), RequiredUnlockedSpecialDrinkCount, RequiredFamAlcoholPercent (0006=50), "
       "RequiredUnlockedDrinks (0006={0120}), ability class names and EventMagnitude 2.0/3.0 "
       "on 0001/0002. 0010 has no abilities."},
      {"DATA-MAIN",
       "analysis/gameplay/extracted/data/main_game_rule.json (e08; sha256 caa7ec3e0222765e...)",
       "DA_MainGameRule properties",
       Confidence::Confirmed,
       "InitialAlcoholMax 14; InitialUnlockedDrinks {0010,0020}; DrinkTransformRules 0010->0030 "
       "rate 30 and 0010->0040 rate 100 both bRequireTargetUnlocked; DrinkDeckPatterns 4 entries "
       "(1S/2W w45, 2S/1W w45, 0S/3W w5, 3S/0W w5); HardModifiers {0006 ignores alcohol "
       "condition, 0006 combo weight x2.0, FamAlcoholMaxMultiplier 1.5}; FamSkillItemDataAssets "
       "18 ids excluding 0010; CheckSkillItem 0001; SelfDestructTrick 0003 x3; "
       "MaxSearchAvailableCount 4; SearchAvailableCountDenominator 5."},
      {"DATA-KEYS",
       "analysis/gameplay/extracted/data/key_items.json (e08; sha256 21b4458288c3a0c1...)",
       "assets[3]: KEY_GODDESS_FRAGMENT, KEY_GOLD, KEY_SILVER",
       Confidence::Confirmed,
       "KEY_GODDESS_FRAGMENT unlocks DA_Drink_0120 on first grant and has "
       "GrantOnFamDefeatedBy=DA_SkillItemV2_0009; KEY_GOLD/KEY_SILVER have neither field."},
      {"DATA-DECKS",
       "analysis/gameplay/extracted/data/deck_templates.json (e08; sha256 7d34d7c095f54eed...)",
       "assets[4]: DA_DeckTemplate00..03",
       Confidence::Confirmed,
       "00 Rate 60 3S/3W; 01 Rate 40 4S/2W; 02 no Rate 5S/1W; 03 no Rate 6S/0W."},
      {"DATA-LEVELS",
       "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json (e08; sha256 "
       "f8f6cfe566181998...)",
       "rows 1..20",
       Confidence::Confirmed,
       "20 rows: XPToThisLevel, XPToThisLevelHard, AlcoholMax 15..34, TrickCount, HandLimit, "
       "LP, SoulCapacity, SoulVariety. Row 1 AlcoholMax 15 differs from InitialAlcoholMax 14."},
      {"LOC-DRINKS",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Drink.json",
       "SYS_02BOT_* entries",
       Confidence::Confirmed,
       "Localized drink names/descriptions only; numeric ABV comes from DATA-DRINKS."},
      {"LOC-TRICK",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
       "SYS_00TRK_00_01..04 (Lv labels), SYS_00TRK_01..10 rank texts",
       Confidence::Confirmed,
       "Localized rank effect semantics for skill 0001..0010; used to cross-check b09 scalar "
       "decodes (Check 30/60/90, Double-Fist 10/25/50, Cool Off -8/-3..-10/-1, Demon's Blessing "
       "x2..x5, Bell 50/70/90/100, Breakthrough RemoveGlass + Check, Doping liver cards, Heaven "
       "or Hell coin speed, Pukey Kiss shift/forced checks, Resetting Shot reroll + Check)."},
      {"LOC-BUFF",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
       "SYS_00TRK_101_* (Demon's Liver Lv.1..MAX) and SYS_00TRK_201_* (Bad Buzz Lv.1..MAX)",
       Confidence::Confirmed,
       "Localized buff text: each Demon's Liver reduces intoxication gain by 1..4, Bad Buzz "
       "increases it by 1..4, both disappear after two turns."},
      {"LOC-FAMRULE",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
       "SYS_01RUL_01_00..19_01 (38 entries; 0010 keys SYS_01RUL_10_00/01 absent)",
       Confidence::Confirmed,
       "Localized rule names/effects used for Fam rule behaviour flags, including 0001 x2 "
       "coins/ABV/gauge, 0002 x3/next turn, 0003 Water, 0004 Hellspirytus, 0005 special x2 "
       "(disabled), 0006 halve Femme + Astaquila, 0007 chaos trick, 0008 ABV>=5, 0009 +20 "
       "requirement, 0011 Water/Hellspirytus only, 0012 limit, 0013 Demon's Decree, 0014 Last "
       "Call (Overkill exceeding Max by +10, else reset to Max-6), 0015 hangover, 0016 blind "
       "shuffle (disabled), 0017 Femme's Blessing (max -10 unless player drink stronger), 0018 "
       "Prohibition, 0019 Trick Tax."},
      {"LOC-HELP",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Help.json",
       "HELP_000..060 (14 entries)",
       Confidence::Confirmed,
       "HELP_000 3 glasses per turn; HELP_010 liquor combination/coins; HELP_020 required "
       "intoxication for cards; HELP_040 Femme changes rules every 3 glasses she drinks; "
       "HELP_050 One Drink One Chat gives both +1 starting intoxication next showdown; "
       "HELP_060 intoxication is XP and raises LEVEL."},
      {"PARAM-B09",
       "analysis/gameplay/skill_items.json (b09 raw extract; sha256 3310defb806711a4...)",
       "skill_items_v2[].effect_exports[] candidate_values.int32_at_0 + raw_hex int32@4",
       Confidence::Medium,
       "Rank effect scalar payloads are unversioned-save candidate decodes, cross-checked "
       "against LOC-TRICK rank texts. param=int32@0; param2=int32@4 is consumed only for "
       "BP_SkillEffect_AddDrawCard_C (Check count) and 0010 bonus check count (1)."},
      {"RNG-POLICY",
       "clean-room host implementation (src/gameplay/bar_rules.cpp DeterministicRng)",
       "SplitMix64 + modulo uniform + 1e-6 weighted roll",
       Confidence::Low,
       "Deterministic host policy for tests/replays; NOT claimed to match the original game's "
       "random number generator, its seed, or roll ordering."},
      {"FAM-BEHAVIOR",
       "LOC-FAMRULE + DATA-FAM",
       "describe_fam_rule() id->flag table",
       Confidence::High,
       "Rule 0005/0010/0016 are typed disabled; 0010 is additionally marked blocked (disabled, "
       "missing localization keys, no ability). Other flags derive from localized rule text and "
       "typed ability names/magnitudes."},
      {"FAM-ELIGIBILITY",
       "DATA-FAM + DATA-MAIN + LOC-FAMRULE",
       "fam_rule_eligible(): enabled, special-drink count, required drink unlocks, alcohol percent",
       Confidence::High,
       "Typed preconditions; RequiredFamAlcoholPercent semantics isolated in U02; hard mode "
       "ignores the alcohol condition for 0006 per DATA-MAIN HardModifiers."},
      {"FAM-SELECT",
       "DATA-MAIN HardModifiers + LOC-FAMRULE",
       "select_fam_rule(): weighted pick among eligible rules in catalog order",
       Confidence::High,
       "Reference weight 1.0; hard mode combo pick uses FamSkillComboWeightMultipliers (0006 "
       "x2.0) when ctx.combo_pick; U09 hook can override."},
      {"FAM-ACTIVATE",
       "LOC-FAMRULE SYS_01RUL_06_01 + DATA-FAM 0006",
       "apply_fam_rule_activation(): 0006 halves current Fam intoxication",
       Confidence::Medium,
       "Halving rounding isolated in U04; activation emits FamRuleActivated with coin/ABV "
       "multipliers from typed EventMagnitude."},
      {"FAM-GAUGE",
       "DATA-FAM MultiplyGlassAlcohol + 0x144dd4630/0x144df7260/0x144df2fa0 + LOC-HELP HELP_040",
       "advance_fam_rule_gauge(): threshold 3 glasses, gauge step scaled by MultiplyGlassAlcohol magnitude (0001 x2, 0002 x3), 0002 next turn",
       Confidence::High,
       "Native handler 0x144dd4630 installs +0x638 = round(2*mag+0.5)>>1 (min 1) and weak ptr +0x63c; "
       "0x144df2fa0 multiplies non-null drinks by +0x638. Threshold 3 is GetFamRuleGaugeMax fallback."},
      {"FAM-COINS",
       "LOC-FAMRULE SYS_01RUL_01_00/02_00 + DATA-FAM magnitudes",
       "adjust_coin_amount(): 0001 x2, 0002 x3, others x1",
       Confidence::High,
       "Applies to earned and spent amounts (localized 'Coins earned and spent are doubled/"
       "tripled'); multiplier read from typed MultiplyCostCoin EventMagnitude."},
      {"BOTTLE-OPTIONS",
       "DATA-DRINKS + DATA-MAIN + LOC-FAMRULE + LOC-DRINKS",
       "build_bottle_options(): unlocked non-draw-only bottles plus active rule additions/filters",
       Confidence::High,
       "Base pool = ctx.unlocked_drinks excluding bDrawOnlyByTransform drinks (0030/0040/0120); "
       "active rule adds 0030/0040/0120 (0003/0004/0006), restricts to {0030,0040} (0011), "
       "filters ABV>=5 (0008) or doubles special weights (0005, disabled)."},
      {"DECK-PATTERN",
       "DATA-MAIN DrinkDeckPatterns + LOC-HELP HELP_000",
       "build_turn_glasses(): weighted pattern pick, 3 glasses",
       Confidence::High,
       "Patterns and weights are typed data; strong/weak composition requires U01 classification."},
      {"DECK-DRAW",
       "DATA-MAIN + clean-room sampling policy",
       "build_turn_glasses(): GlassDraw slots",
       Confidence::Medium,
       "Reference policy: weighted picks with replacement, strong glasses in leading slots then "
       "weak; slot order and replacement behaviour isolated in U14."},
      {"DECK-TEMPLATE",
       "DATA-DECKS + DATA-MAIN DrinkDeckPatterns",
       "DA_DeckTemplate00..03 lookup vs main-rule patterns",
       Confidence::Medium,
       "Typed deck templates are exposed via catalog.deck_templates; their runtime link to "
       "DrinkDeckPatterns is unobserved (U18)."},
      {"TRANSFORM",
       "DATA-MAIN DrinkTransformRules + DATA-DRINKS bDrawOnlyByTransform",
       "reference_resolve_transform(): catalog order, roll<Rate, first win, no chaining",
       Confidence::Medium,
       "Typed rules: 0010->0030 rate 30, 0010->0040 rate 100, both require target unlocked. "
       "Unlocked-target source and roll order isolated in U03."},
      {"GLASS-ABV",
       "DATA-DRINKS + DATA-FAM + LOC-TRICK + LOC-FAMRULE + LOC-BUFF",
       "resolve_glass_intoxication(): base * glass multiplier * Fam ABV multiplier + buff offset",
       Confidence::Medium,
       "Astaquila 0120 base ABV follows Fam intoxication (U10); Demon's Blessing x2..x5; Fam "
       "0001 x2 / 0002 x3; buffs +/-1..4 held by player; Water 0030 ignores per-glass alcohol "
       "effects (buffs ignored); 0013 Demon's Decree reverses Fam glass ABV."},
      {"GLASS-DELTA",
       "LOC-TRICK 0002 + LOC-BUFF + clean-room pipeline policy",
       "resolve_glass_intoxication(): halve_result and resolve_alcohol_delta hook",
       Confidence::Medium,
       "Double-Fist halving uses U04 rounding; full breakdown exposed to U05 override hook."},
      {"BUFF-CARDS",
       "DATA-SKILLS 0101-0204 + LOC-BUFF",
       "buff_alcohol_offset(), make_buff_card(), tick_buff_cards()",
       Confidence::High,
       "Offset from typed OffsetAlcoholResult param (-1..-4 Demon's Liver, +1..+4 Bad Buzz); "
       "AutoRemoveRemainTurn=2; tick timing relative to turns isolated in U17."},
      {"BUST",
       "LOC-FAMRULE 0014 + LOC-HELP + clean-room boundary policy",
       "apply_intoxication_delta(): clamp, bust, Last Call reset/Overkill",
       Confidence::Medium,
       "Reference: new>max busts; Fam under 0014 resets to max-6 on non-Overkill, Overkill only "
       "when new-max >= 10; Last Call/Overkill boundary and floor clamp isolated in U06/U13/U21."},
      {"FEMME-BLESSING",
       "LOC-FAMRULE SYS_01RUL_17_01 + DATA-FAM 0017",
       "evaluate_femme_blessing(): -10 max unless player ABV > Fam ABV",
       Confidence::Medium,
       "Trigger comparison (<=) isolated in U11; clamp to 0 and repeated triggers isolated in "
       "U20."},
      {"SKILL-REQUIREMENT",
       "DATA-SKILLS + LOC-HELP HELP_020 + LOC-FAMRULE 0009",
       "evaluate_card_requirement(): per-rank thresholds, Brain Fog +20, OffsetFromAlcoholMax",
       Confidence::High,
       "Thresholds from RankRequiredAlcohol/RequiredAlcohol; 0009 mode OffsetFromAlcoholMax = "
       "alcohol_max + {-4,-3,-2,-1}; active Fam rule 0009 adds +20 to active skills."},
      {"SKILL-BLOCKERS",
       "LOC-FAMRULE 0012/0018/0019 + clean-room HandBlockState",
       "apply_hand_blockers(): prohibition, limit, trick tax",
       Confidence::Medium,
       "Which cards are sealed/limited and coin amount for Trick Tax are tracked by the caller "
       "and isolated in U19."},
      {"SKILL-RANK-PARAM",
       "LOC-TRICK SYS_00TRK_01..10 + PARAM-B09",
       "rank_parameters(): per-skill rank scalar mapping",
       Confidence::Medium,
       "Scalar params are b09 candidate decodes validated against localized rank text; zero "
       "payload defaults for 0004 Lv.1 (x2) and 0008 Lv.1 (100%) isolated in U22; 0009 raw "
       "ClearCards mismatch in U15."},
      {"SKILL-USE",
       "DATA-SKILLS + LOC-TRICK + LOC-BUFF + PARAM-B09",
       "resolve_skill_use(): validation, CardUsed, SkillEffectRolled chance rolls",
       Confidence::Medium,
       "Reference use resolution for active skills 0001..0010; roll thresholds are percent "
       "uniform [0,100) from RNG-POLICY; Doping count uses ctx.glasses_drunk (U08); state "
       "changes beyond the outcome are caller-applied."},
      {"SKILL-DRAW",
       "DATA-SKILLS RandomDrawRate/HandCountDrawDecay + clean-room draw policy",
       "skill_draw_weight(), draw_random_skill()",
       Confidence::High,
       "Reference weight = RandomDrawRate * 0.7^copies_in_hand for 0002/0003; draw pool = "
       "enabled selectable active skills with positive weight; U08 hook overrides."},
      {"KEY-ITEM",
       "DATA-KEYS + LOC-HELP",
       "key_item_for_fam_defeat_skill(), grant_key_item()",
       Confidence::High,
       "GoddessFragment is granted when Fam is defeated by skill 0009 and unlocks 0120 on "
       "first grant; Gold/Silver have no typed unlock or defeat skill."},
      {"LEVEL",
       "DATA-LEVELS + LOC-HELP HELP_060",
       "level_for_xp(): highest row whose XPToThisLevel(Hard) <= total_xp",
       Confidence::High,
       "Assumes XPToThisLevel columns are cumulative total XP; exact XP sources and hard-mode "
       "column selection isolated in U23."},
      {"LOOP-TRANSITIONS",
       "analysis/gameplay/state_machine.json (b05) + reports/tasks/b05.md",
       "T01..T27 main_game transitions annotated with g01 rule entry points",
       Confidence::Medium,
       "State names/triggers copied verbatim from b05; mapping to rules is this task's "
       "annotation. Mixed confirmed/hypothesized transitions are Confidence::Medium, purely "
       "hypothesized ones Confidence::Low."},
  };
  return table;
}

const EvidenceRef* find_evidence(std::string_view rule_id) {
  for (const EvidenceRef& ref : evidence_table()) {
    if (ref.rule_id == rule_id) {
      return &ref;
    }
  }
  return nullptr;
}

const std::vector<UnresolvedMechanic>& unresolved_mechanics() {
  static const std::vector<UnresolvedMechanic> table = {
      {"U01", "Strong/weak drink classification",
       "Neither drinks.json nor main_game_rule.json carries a strong/weak type field per drink "
       "(bDrawOnlyByTransform, TP, Alcohol and bIsSpecial are present, but no Weak/Strong enum).",
       "Deck building requires RuleHooks::classify_drink; with no hook it returns "
       "DeckBuildResult{ok=false, unresolved_id=\"U01\"} instead of guessing a mapping.",
       "Locate the native/Blueprint function that reads bStrongDrink/bAlcoholType or the drink "
       "data asset class defaults (e.g. grep the cooked DA_Drink_* exports for Weak/Strong "
       "enum tokens) and supply a verified id map via RuleHooks::classify_drink.",
       {"DECK-PATTERN", "DECK-DRAW"}},
      {"U02", "RequiredFamAlcoholPercent semantics",
       "Rule 0006 has RequiredFamAlcoholPercent=50 (typed), but whether it means Fam "
       "intoxication >= 50% of Fam alcohol max, or another denominator/rounding, is not traced.",
       "Reference predicate: fam_alcohol_max > 0 && fam_intoxication * 100 >= "
       "required_percent * fam_alcohol_max; replaceable via "
       "RuleHooks::fam_alcohol_percent_condition.",
       "Disassemble the GA_FamSkillEffect_Astakila_C ability / native Fam rule gate that reads "
       "RequiredFamAlcoholPercent and check integer vs float comparison.",
       {"FAM-ELIGIBILITY"}},
      {"U03", "Drink transform decision, order and unlocked-target semantics",
       "TransformRuleDef is typed (0010->0030 rate30, 0010->0040 rate100, both "
       "bRequireTargetUnlocked) but the RNG roll protocol, whether transforms can chain, and "
       "how target drinks 0030/0040 become 'unlocked' (initial unlocked set is only {0010,0020} "
       "and key items only unlock 0120) are not traced.",
       "Reference resolver rolls uniform(100) per matching rule in catalog order, triggers on "
       "roll < rate, first triggered rule wins, no chaining, requires target in "
       "unlocked_drinks; RuleHooks::resolve_transform replaces the whole resolver.",
       "Trace the native/Blueprint glass draw transform step (search GA_MainGameState_* / "
       "BCS_MainGameSubsystem for DrinkTransformRules/bRequireTargetUnlocked) and where "
       "UnlockedDrinks is mutated for 0030/0040.",
       {"TRANSFORM", "BOTTLE-OPTIONS"}},
      {"U04", "Integer division rounding for halving",
       "C++ integer division truncates toward zero; the original formula for halving Double-Fist "
       "gain and 0006 Fam intoxication (floor/round/ceil, negatives) is unknown.",
       "Default reference uses integer division (numerator / denominator). Override through "
       "RuleHooks::divide_round.",
       "Inspect BP_SkillEffect_ReduceAlcoholResultRandom_C and the 0006 halving implementation "
       "for int32 / int64 division or FMath::FloorToInt/RoundToInt.",
       {"GLASS-DELTA", "FAM-ACTIVATE", "SKILL-USE"}},
      {"U05", "Per-glass intoxication delta pipeline order",
       "The exact ordering of base ABV, glass multiplier, Fam rule ABV multiplier, buff offsets, "
       "Water bIgnorePerGlassAlcoholEffects, 0013 sign reversal and halving is inferred from "
       "field/text names, not traced.",
       "Reference pipeline computes base*glass_multiplier*fam_multiplier, adds player buff "
       "offsets (unless ignored), applies 0013 reversal, emits breakdown, then halves; the full "
       "GlassDeltaInput is passed to RuleHooks::resolve_alcohol_delta for replacement.",
       "Disassemble the drink-intake function in BCS_MainGameSubsystem/GA_MainGameState_Reduce"
       "Alcohol and compare intermediate order with this pipeline.",
       {"GLASS-ABV", "GLASS-DELTA", "BUFF-CARDS"}},
      {"U06", "Bust / Last Call boundary policy",
       "apply_intoxication_delta reference threshold is new > alcohol_max, but the exact trigger "
       "point, Last Call reset clamp, and interaction with 0017 max reduction are not fully "
       "traced.",
       "Reference decision is computed then passed to RuleHooks::evaluate_bust, which returns "
       "the policy result to apply.",
       "Trace GA_MainGameState_Cheer / BustPlayer / BustBartender conditions (IsBustedPlayer, "
       "IsBustedBartender) and the native 0014 OverkillOnlyFinish check.",
       {"BUST"}},
      {"U07", "Effective per-rank alcohol thresholds",
       "Thresholds use typed RankRequiredAlcohol / RequiredAlcohol, mode OffsetFromAlcoholMax "
       "(alcohol_max + [-4,-3,-2,-1]) and Brain Fog +20 for active skills; rounding/clamping "
       "and whether Brain Fog also affects non-active cards are unverified.",
       "Reference thresholds are built from typed data, +20 applied to active skills when rule "
       "0009 is active, then passed to RuleHooks::effective_rank_thresholds for replacement.",
       "Disassemble the card requirement check that reads RankRequiredAlcoholMode / "
       "RankRequiredAlcohol and the brain-fog ability GA_FamSkillEffect_BrainFog_C.",
       {"SKILL-REQUIREMENT"}},
      {"U08", "Random card draw weight decay and Doping count scope",
       "HandCountDrawDecay=0.7 on 0002/0003 is typed, but the exact formula (per copy, per hand "
       "size, rounding), pool weighting, and Doping's 'for each glass you have drunk' scope "
       "(total turn glasses vs round glasses) are not traced.",
       "Reference weight = RandomDrawRate * 0.7^copies_in_hand (hand_size passed but unused); "
       "Doping count = ctx.glasses_drunk supplied by caller; both replaceable via "
       "RuleHooks::draw_weight and caller context.",
       "Disassemble the draw-phase card weight function and BP_SkillEffect_AddDrawCardByAlcoh_C "
       "to confirm exponent/base and which glass counter Doping reads.",
       {"SKILL-DRAW", "SKILL-USE"}},
      {"U09", "Fam rule selection weight (hard-mode combo multiplier)",
       "HardModifiers.FamSkillComboWeightMultipliers gives 0006 x2.0 when a combo pick happens, "
       "but it is unknown whether this multiplies, replaces, or is normalized only in combo "
       "offers, and whether weights are uniform per rule otherwise.",
       "Reference weight = 1.0, or 2.0 for 0006 when ctx.hard_mode && ctx.combo_pick; "
       "RuleHooks::fam_rule_weight receives that reference and returns the final weight.",
       "Trace the Fam rule suggestion/pick code (SuggestChangeRules / FamSkill selection) for "
       "FamSkillComboWeightMultipliers usage.",
       {"FAM-SELECT"}},
      {"U10", "Base ABV resolution (Astaquila follows bartender)",
       "Typed bAlcoholFollowsBartender on DA_Drink_0120 and text say Astaquila's ABV equals "
       "Femme's (now halved) intoxication, but whether the snapshot is taken before/after "
       "activation halving and before/after multipliers is unverified.",
       "Reference base ABV = ctx.fam_intoxication for 0120, otherwise drink.alcohol; "
       "RuleHooks::resolve_base_abv receives that reference and returns the base ABV to use.",
       "Inspect GA_FamSkillEffect_Astakila_C and the glass resolution path for when "
       "bAlcoholFollowsBartender samples Fam intoxication.",
       {"GLASS-ABV", "FAM-ACTIVATE"}},
      {"U11", "Femme's Blessing trigger predicate",
       "Rule 0017 text says 'Unless you drink alcohol stronger than Femme's, your Max "
       "Intoxication decreases by 10'; comparison uses final glass ABV (including multipliers "
       "and buffs) but exact tie/zero handling is inferred.",
       "Reference predicate: player_glass_abv <= fam_glass_abv; replaceable via "
       "RuleHooks::femme_blessing_triggers.",
       "Disassemble BCS_FamSkillAbility_PlayerMaxDownUnlessStronger to confirm <= vs < and "
       "which ABV values are compared.",
       {"FEMME-BLESSING"}},
      {"U12", "Fam rule gauge policy",
       "Resolved in p87: HELP_040 says Femme changes rules every 3 glasses she drinks; native "
       "0x144dd4630 MultiplyGlassAlcohol installs gauge multiplier (+0x638) from the shipped "
       "magnitude (0001 -> 2, 0002 -> 3) and 0x144df2fa0 scales the non-null Fam drinks count "
       "by it; 0x144deb110/0x144df71f0 clamp at GetFamRuleGaugeMax (fallback 3) and carry the "
       "remainder. Rule 0002's next-turn trigger remains caller policy.",
       "Reference adds gauge_multiplier(rule) * glasses to progress, triggers at >= 3 with "
       "remainder carry (progress -= 3); result is passed to RuleHooks::fam_rule_trigger.",
       "Per-glass vs per-turn call cadence remains caller policy; trace GA_MainGameState_* "
       "gauge updates if a full round trace becomes available.",
       {"FAM-GAUGE"}},
      {"U13", "Intoxication floor clamp",
       "Whether intoxication is clamped at 0 immediately after each delta (Water -3, Cool Off "
       "-8, Demon's Decree) or only after bust checks is not traced.",
       "Reference clamps new intoxication to >= 0 before bust evaluation; replaceable via "
       "RuleHooks::clamp_intoxication.",
       "Disassemble the intoxication add function in BCS_MainGameSubsystem for Clamp/Min calls.",
       {"BUST", "GLASS-DELTA"}},
      {"U14", "Glass sampling from the filtered option pool",
       "The pattern counts (StrongDrinkCount/WeakDrinkCount) are typed, but sampling with vs "
       "without replacement, weighting by BottleOption weight, and slot ordering in the "
       "3-glass deck are unverified.",
       "Reference samples each strength bucket with replacement using option weights, strong "
       "slots first then weak; RuleHooks::sample_drinks receives the reference picks and "
       "returns replacements.",
       "Trace the glass draw/board shuffle code (GA_MainGameState_PlayDrinkToBoard / "
       "ShuffleDrinksOnBoard) to observe selection order and replacement.",
       {"DECK-DRAW", "TRANSFORM"}},
      {"U15", "Pukey Kiss 0009 ClearCards payload mismatch",
       "b09 raw payload decodes ClearCards param as 1/1/2/3 for Lv.1..MAX, while localized "
       "text says empty hand / 1 Check / 2 Checks / 3 Checks after next draw (i.e. 0/1/2/3 "
       "forced Check cards).",
       "SkillRankParameters.forced_check_cards follows the localized text 0/1/2/3 and "
       "rank_parameters() reports unresolved_id=\"U15\" for skill 0009; raw effects remain "
       "available in SkillRankParameters.effects.",
       "Inspect BP_SkillEffect_ClearCards_C (whether param counts cards cleared including one "
       "spawned Check, or checks granted) and the Pukey Kiss forced check logic.",
       {"SKILL-RANK-PARAM", "SKILL-USE"}},
      {"U16", "Unused main-rule features: Search mode 4/5, SelfDestruct trick 3 x3, 0005/0016",
       "MaxSearchAvailableCount=4 / SearchAvailableCountDenominator=5 and SelfDestructTrick=0003 "
       "with SelfDestructUseCount=3 are typed in main_game_rule.json, but their runtime "
       "semantics (search sub-loop, card effects of 0003) are outside the modeled bar/drink/"
       "card rules. Fam rules 0005 (Inferno Seven) and 0016 (Blind Shuffle) are typed disabled.",
       "Exposed as typed MainRuleDef scalars and catalog entries; no invented runtime is "
       "implemented. Disabled rules are rejected by fam_rule_eligible.",
       "Trace BCS_SearchModeSubsystem and GA_MainGameState_SearchMode; confirm 0005/0016 "
       "enablement in a later patch/asset.",
       {"DATA-MAIN", "FAM-ELIGIBILITY"}},
      {"U17", "Buff card tick timing",
       "Buff/debuff cards are typed bAutoRemove=true, AutoRemoveRemainTurn=2, localized 'disappears "
       "after two turns', but whether the tick happens at turn end before/after the next draw "
       "or when the Fam rule changes is not traced.",
       "tick_buff_cards decrements remaining_turns by 1 and expires cards reaching 0; caller "
       "chooses which loop boundary invokes it (b05 T11 annotation).",
       "Trace the hand cleanup at State.DrawCard/SelectedGlassBoth Turn.End in "
       "GA_MainGameState_* and compare AutoRemoveRemainTurn handling.",
       {"BUFF-CARDS", "LOOP-TRANSITIONS"}},
      {"U18", "Deck templates vs drink deck patterns",
       "deck_templates.json has 4 templates (00 Rate60 3S/3W, 01 Rate40 4S/2W, 02 5S/1W, 03 "
       "6S/0W) while main_game_rule.json DrinkDeckPatterns has 4 different patterns (weights "
       "45/45/5/5 summing to 100). Their runtime link is not present in the typed data.",
       "Both tables are exposed in catalog; build_turn_glasses uses DrinkDeckPatterns (main "
       "rule). Deck templates are lookup-only for now.",
       "Find references to DA_DeckTemplate00..03 in Blueprint/native code (CustomDeck state) to "
       "confirm when templates are selected instead of the weighted patterns.",
       {"DECK-TEMPLATE", "DECK-PATTERN"}},
      {"U19", "Hand blocker card targeting (0012 Limit, 0018 Prohibition, 0019 Trick Tax)",
       "Localized text says random cards are unusable (0018), one random trick type is usable "
       "(0012), and cards require coins (0019), but which card ids/types are picked, the coin "
       "cost, and whether buff cards count are not in typed data.",
       "apply_hand_blockers() consumes caller-supplied HandBlockState flags and applies "
       "SealedByProhibition > LockedByLimitRule > NeedsCoinsTrickTax precedence.",
       "Trace the card lock flags in the hand widget/player state (SealRandomTricks/"
       "LockRandomTrickType/TrickTax) and Trick Tax coin cost.",
       {"SKILL-BLOCKERS"}},
      {"U20", "Femme's Blessing repeated triggers and max clamp",
       "Rule 0017 decreases player max intoxication by 10, but whether the trigger can occur "
       "more than once per turn, whether it can fire on Fam's glass too, and whether the new "
       "max is clamped at 0 or minimum 1 are untraced.",
       "Reference applies -10 per evaluation, clamps at 0, and only when the rule is active and "
       "the U11 predicate holds; caller decides evaluation frequency.",
       "Disassemble BCS_FamSkillAbility_PlayerMaxDownUnlessStronger for call count and clamp.",
       {"FEMME-BLESSING"}},
      {"U21", "Hard-mode FamAlcoholMaxMultiplier and Last Call Overkill boundary",
       "HardModifiers.FamAlcoholMaxMultiplier=1.5 is typed, but where it applies (fam max start "
       "of round, max display, rounding) is unobserved; Last Call text 'exceeding Max "
       "Intoxication by +10' is ambiguous between new >= max+10 and new > max+10.",
       "Reference Last Call Overkill uses new - max >= 10 and reset = max - 6 (clamped >=0); "
       "FamAlcoholMaxMultiplier is exposed in catalog.main_rule.hard_modifiers for the battle "
       "setup caller because apply_intoxication_delta has no RuleContext/hard_mode input.",
       "Trace where BCS_MainGameRuleDataAsset HardModifiers.FamAlcoholMaxMultiplier is read "
       "(round init) and inspect BCS_FamSkillAbility_OverkillOnlyFinish comparison.",
       {"BUST", "DATA-MAIN"}},
      {"U22", "Zero-valued payload defaults for Demon's Blessing 0004 Lv.1 and Heaven or Hell 0008 Lv.1",
       "b09 candidate int32@0 is 0 for 0004 Lv.1 and 0008 Lv.1 while localization says x2 and a "
       "100% spin speed; zero could mean 'unset/default' or a literal value in the unversioned "
       "payload.",
       "Reference treats 0004 param<=0 as multiplier 2 and 0008 param<=0 as 100% speed, and "
       "rank_parameters() reports unresolved_id=\"U22\" when that default is used.",
       "Compare the cooked effect subobject exports for 0004/0008 Lv.1 against the other ranks "
       "to see whether the scalar defaults live in the blueprint CDO.",
       {"SKILL-RANK-PARAM"}},
      {"U23", "Level XP threshold accumulation and hard-mode selection",
       "DT_PlayerLevelStatus has XPToThisLevel and XPToThisLevelHard per row (1..20) and HELP_060 "
       "says intoxication is XP, but whether these are cumulative thresholds, per-level deltas, "
       "and which column hard mode uses is inferred.",
       "find_level_for_xp picks the highest row with XPToThisLevel(Hard) <= total_xp, assuming "
       "cumulative thresholds; callers pass total_xp and hard_mode explicitly.",
       "Trace the level-up check in BCS_PlayerProgressSubsystem/MainGame HUD and compare with "
       "row values (e.g. Lv2=30, Lv3=33 normal vs 33/38 hard).",
       {"LEVEL"}},
      {"U24", "Fam rule hand-rewrite effects not modeled beyond flags",
       "Rules 0007 Chaos Trick (replaces all hand tricks randomly), 0015 Hangover (one card -> "
       "Bad Buzz), 0016 Blind Shuffle (disabled, face-down shuffle) depend on card-pool "
       "contents/hand manipulation not covered by the typed per-card data; 0007 excludes Demon's "
       "Liver and Bad Buzz per localization.",
       "describe_fam_rule exposes chaos_trick/hangover/blind_shuffle flags and a caller can "
       "implement hand rewrites using draw_random_skill; no invented random hand rewrite is "
       "performed by this module.",
       "Trace GA_FamSkillEffect_Hangover_C and BCS_FamSkillAbility_ChangeAllTricksRandom/Card "
       "pool code to confirm selection weights and exclusions.",
       {"FAM-BEHAVIOR", "SKILL-DRAW"}},
  };
  return table;
}

const UnresolvedMechanic* find_unresolved(std::string_view id) {
  for (const UnresolvedMechanic& item : unresolved_mechanics()) {
    if (item.id == id) {
      return &item;
    }
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Events
// ---------------------------------------------------------------------------

BarEvent make_event(EventType type, std::string_view rule_id, int a, int b, int c,
                    Confidence confidence) {
  BarEvent event;
  event.type = type;
  event.rule_id = rule_id;
  event.confidence = confidence;
  event.a = a;
  event.b = b;
  event.c = c;
  return event;
}

std::string describe_event(const BarEvent& event) {
  std::string out = event_type_name(event.type);
  out += " rule=";
  out.append(event.rule_id.data(), event.rule_id.size());
  out += " conf=";
  out += confidence_name(event.confidence);
  out += " a=";
  out += std::to_string(event.a);
  out += " b=";
  out += std::to_string(event.b);
  out += " c=";
  out += std::to_string(event.c);
  return out;
}

std::string describe_events(const std::vector<BarEvent>& events) {
  std::string out;
  for (std::size_t i = 0; i < events.size(); ++i) {
    if (i != 0) {
      out += '\n';
    }
    out += describe_event(events[i]);
  }
  return out;
}

std::uint64_t hash_event_log(const std::vector<BarEvent>& events) {
  std::uint64_t hash = 14695981039346656037ULL;
  for (const BarEvent& event : events) {
    const std::uint16_t type = static_cast<std::uint16_t>(event.type);
    hash = fnv1a_feed(hash, static_cast<std::uint8_t>(type & 0xffu));
    hash = fnv1a_feed(hash, static_cast<std::uint8_t>((type >> 8) & 0xffu));
    for (char ch : event.rule_id) {
      hash = fnv1a_feed(hash, static_cast<std::uint8_t>(ch));
    }
    hash = fnv1a_feed(hash, 0);
    fnv1a_feed_u32(hash, static_cast<std::uint32_t>(event.a));
    fnv1a_feed_u32(hash, static_cast<std::uint32_t>(event.b));
    fnv1a_feed_u32(hash, static_cast<std::uint32_t>(event.c));
  }
  return hash;
}

// ---------------------------------------------------------------------------
// Fam rules
// ---------------------------------------------------------------------------

FamRuleBehavior describe_fam_rule(const RulesCatalog& catalog, int rule_id) {
  FamRuleBehavior out;
  const FamRuleDef* def = catalog.find_fam_rule(rule_id);
  if (def == nullptr) {
    return out;
  }
  out.valid = true;
  out.rule_id = rule_id;

  for (const FamAbilityRef& ability : def->abilities) {
    if (!ability.has_magnitude) {
      continue;
    }
    const int magnitude = static_cast<int>(std::llround(ability.magnitude));
    if (ability.class_name == "BCS_FamSkillAbility_MultiplyGlassAlcohol" && magnitude > 0) {
      out.abv_multiplier = magnitude;
    } else if (ability.class_name == "BCS_FamSkillAbility_MultiplyCostCoin" && magnitude > 0) {
      out.coin_multiplier = magnitude;
    }
  }

  // Rule 0010 is typed disabled, has no abilities, and its localization keys
  // SYS_01RUL_10_00/01 are absent from DA_LocalizeTextData_FamRule.
  if (!def->enabled && def->localization_missing && def->abilities.empty()) {
    out.blocked = true;
  }

  switch (rule_id) {
    case 1:
      out.doubles_gauge_progress = true;
      break;
    case 2:
      out.triggers_next_turn = true;
      break;
    case 3:
      out.add_bottle_drinks = {30};
      break;
    case 4:
      out.add_bottle_drinks = {40};
      break;
    case 5:
      out.special_weight_doubled = true;
      break;
    case 6:
      out.add_bottle_drinks = {120};
      out.halve_fam_intoxication = true;
      break;
    case 7:
      out.chaos_trick = true;
      break;
    case 8:
      out.bottle_abv_min_5 = true;
      break;
    case 9:
      out.card_requirement_bonus = 20;
      break;
    case 11:
      out.restrict_bottles_to = {30, 40};
      break;
    case 12:
      out.limit_trick_type = true;
      break;
    case 13:
      out.fam_drink_reduces_alcohol = true;
      break;
    case 14:
      out.last_call = true;
      break;
    case 15:
      out.hangover = true;
      break;
    case 16:
      out.blind_shuffle = true;
      break;
    case 17:
      out.femme_blessing = true;
      break;
    case 18:
      out.prohibition = true;
      break;
    case 19:
      out.trick_tax = true;
      break;
    default:
      break;
  }
  return out;
}

bool fam_rule_eligible(const RulesCatalog& catalog, const FamRuleDef& rule,
                       const RuleContext& ctx, const RuleHooks& hooks, std::string* reason) {
  auto fail = [&](const std::string& why) {
    if (reason != nullptr) {
      *reason = why;
    }
    return false;
  };
  if (catalog.find_fam_rule(rule.rule_id) == nullptr) {
    return fail("rule not in catalog");
  }
  if (!rule.enabled) {
    return fail("disabled");
  }
  if (rule.required_unlocked_special_drink_count > 0) {
    int special_count = 0;
    for (int drink_id : unique_sorted_ids(ctx.unlocked_drinks)) {
      const DrinkDef* drink = catalog.find_drink(drink_id);
      if (drink != nullptr && drink->is_special) {
        ++special_count;
      }
    }
    if (special_count < rule.required_unlocked_special_drink_count) {
      return fail("requires " + std::to_string(rule.required_unlocked_special_drink_count) +
                  " unlocked special drink(s), have " + std::to_string(special_count));
    }
  }
  for (int drink_id : rule.required_unlocked_drinks) {
    if (!contains_id(ctx.unlocked_drinks, drink_id)) {
      return fail("requires unlocked drink " + std::to_string(drink_id));
    }
  }
  if (rule.has_required_fam_alcohol_percent) {
    bool ignored_by_hard_mode = false;
    if (ctx.hard_mode) {
      ignored_by_hard_mode = contains_id(
          catalog.main_rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition,
          rule.rule_id);
    }
    if (!ignored_by_hard_mode) {
      const bool reference =
          ctx.fam_alcohol_max > 0 &&
          ctx.fam_intoxication * 100 >= rule.required_fam_alcohol_percent * ctx.fam_alcohol_max;
      const bool satisfied = hooks.fam_alcohol_percent_condition
                                 ? hooks.fam_alcohol_percent_condition(
                                       rule, ctx.fam_intoxication, ctx.fam_alcohol_max, reference)
                                 : reference;
      if (!satisfied) {
        return fail("fam alcohol percent condition not met");
      }
    }
  }
  if (reason != nullptr) {
    *reason = "eligible";
  }
  return true;
}

std::vector<int> eligible_fam_rules(const RulesCatalog& catalog, const RuleContext& ctx,
                                    const RuleHooks& hooks) {
  std::vector<int> out;
  for (const FamRuleDef& rule : catalog.fam_rules) {
    if (fam_rule_eligible(catalog, rule, ctx, hooks, nullptr)) {
      out.push_back(rule.rule_id);
    }
  }
  return out;
}

FamRuleSelection select_fam_rule(const RulesCatalog& catalog, const RuleContext& ctx,
                                 RandomSource& rng, const RuleHooks& hooks) {
  FamRuleSelection result;
  std::vector<int> ids;
  std::vector<double> weights;

  for (const FamRuleDef& rule : catalog.fam_rules) {
    if (!fam_rule_eligible(catalog, rule, ctx, hooks, nullptr)) {
      continue;
    }
    double reference = 1.0;
    if (ctx.hard_mode && ctx.combo_pick) {
      for (const FamComboWeightDef& combo :
           catalog.main_rule.hard_modifiers.fam_skill_combo_weight_multipliers) {
        if (combo.rule_id == rule.rule_id) {
          reference = combo.multiplier;
          break;
        }
      }
    }
    const double weight =
        hooks.fam_rule_weight ? hooks.fam_rule_weight(rule, ctx, reference) : reference;
    result.weights.emplace_back(rule.rule_id, weight);
    ids.push_back(rule.rule_id);
    weights.push_back(weight);
  }

  if (ids.empty()) {
    result.error = "no eligible Fam rules";
    return result;
  }
  const std::size_t index = weighted_pick(weights, rng);
  if (index >= ids.size()) {
    result.error = "no eligible Fam rule with positive weight";
    return result;
  }
  result.ok = true;
  result.rule_id = ids[index];
  result.events.push_back(event_for(EventType::FamRuleSelected, "FAM-SELECT", result.rule_id));
  return result;
}

FamGaugeResult advance_fam_rule_gauge(const RulesCatalog& catalog, int progress_before,
                                      int glasses_drunk_by_fam, int active_fam_rule_id,
                                      const RuleHooks& hooks) {
  constexpr int kFamGaugeThreshold = 3;
  FamGaugeResult result;
  const int clamped_before = std::max(0, progress_before);
  const int glasses = std::max(0, glasses_drunk_by_fam);
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  // 0x144dd4630 MultiplyGlassAlcohol handler installs the gauge multiplier
  // (+0x638) from the shipped EventMagnitude (0001 -> 2, 0002 -> 3); the
  // drink-gauge handler 0x144df2fa0 scales the non-null drinks count by it.
  const int step_multiplier =
      behavior.valid && behavior.abv_multiplier > 0 ? behavior.abv_multiplier : 1;
  const int raw = clamped_before + glasses * step_multiplier;

  FamGaugeOutput reference;
  reference.trigger_due = raw >= kFamGaugeThreshold;
  reference.progress_after = reference.trigger_due ? raw - kFamGaugeThreshold : raw;

  FamGaugeOutput applied = reference;
  if (hooks.fam_rule_trigger) {
    applied = hooks.fam_rule_trigger(clamped_before, glasses, active_fam_rule_id, reference);
  }
  result.progress_after = applied.progress_after;
  result.trigger_due = applied.trigger_due;
  result.forced_next_turn = behavior.valid && behavior.triggers_next_turn;

  if (glasses > 0 || applied.trigger_due) {
    result.events.push_back(event_for(EventType::FamGaugeProgressed, "FAM-GAUGE",
                                      applied.progress_after, glasses,
                                      applied.trigger_due ? 1 : 0));
    if (applied.trigger_due) {
      result.events.push_back(event_for(EventType::FamRuleTriggered, "FAM-GAUGE",
                                        applied.progress_after, kFamGaugeThreshold, 0));
    }
  }
  return result;
}

int adjust_coin_amount(const RulesCatalog& catalog, int base_amount, int active_fam_rule_id) {
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (!behavior.valid || behavior.blocked) {
    return base_amount;
  }
  return base_amount * behavior.coin_multiplier;
}

FamActivationResult apply_fam_rule_activation(const RulesCatalog& catalog, int rule_id,
                                              int fam_intoxication, const RuleHooks& hooks) {
  FamActivationResult result;
  result.fam_intoxication_after = fam_intoxication;
  const FamRuleBehavior behavior = describe_fam_rule(catalog, rule_id);
  if (!behavior.valid || behavior.blocked) {
    return result;
  }
  result.events.push_back(event_for(EventType::FamRuleActivated, "FAM-ACTIVATE", rule_id,
                                    behavior.coin_multiplier, behavior.abv_multiplier));
  if (behavior.halve_fam_intoxication) {
    const int before = fam_intoxication;
    const int after = hooks.divide_round ? hooks.divide_round(before, 2) : before / 2;
    result.fam_intoxication_after = after;
    result.events.push_back(
        event_for(EventType::FamIntoxicationHalved, "FAM-ACTIVATE", rule_id, before, after));
  }
  return result;
}

// ---------------------------------------------------------------------------
// Bottle options, deck building and drink transforms
// ---------------------------------------------------------------------------

BottleOptionsResult build_bottle_options(const RulesCatalog& catalog, const RuleContext& ctx,
                                         int active_fam_rule_id) {
  BottleOptionsResult result;
  std::vector<BottleOption> options;
  std::vector<BarEvent> changes;

  auto has_option = [](const std::vector<BottleOption>& list, int drink_id) {
    for (const BottleOption& option : list) {
      if (option.drink_id == drink_id) {
        return true;
      }
    }
    return false;
  };

  for (int drink_id : unique_sorted_ids(ctx.unlocked_drinks)) {
    const DrinkDef* drink = catalog.find_drink(drink_id);
    if (drink == nullptr || drink->draw_only_by_transform) {
      continue;
    }
    options.push_back(BottleOption{drink_id, 1});
  }

  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (behavior.valid && !behavior.blocked) {
    if (!behavior.restrict_bottles_to.empty()) {
      std::vector<BottleOption> kept;
      for (const BottleOption& option : options) {
        if (contains_id(behavior.restrict_bottles_to, option.drink_id)) {
          kept.push_back(option);
        } else {
          changes.push_back(event_for(EventType::BottleExcludedByRule, "BOTTLE-OPTIONS",
                                      option.drink_id, active_fam_rule_id));
        }
      }
      for (int drink_id : behavior.restrict_bottles_to) {
        if (catalog.find_drink(drink_id) == nullptr) {
          continue;
        }
        if (!has_option(kept, drink_id)) {
          kept.push_back(BottleOption{drink_id, 1});
          changes.push_back(event_for(EventType::BottleAddedByRule, "BOTTLE-OPTIONS", drink_id,
                                      active_fam_rule_id));
        }
      }
      options = kept;
    } else {
      for (int drink_id : behavior.add_bottle_drinks) {
        if (catalog.find_drink(drink_id) == nullptr || has_option(options, drink_id)) {
          continue;
        }
        options.push_back(BottleOption{drink_id, 1});
        changes.push_back(event_for(EventType::BottleAddedByRule, "BOTTLE-OPTIONS", drink_id,
                                    active_fam_rule_id));
      }
      if (behavior.special_weight_doubled) {
        for (BottleOption& option : options) {
          const DrinkDef* drink = catalog.find_drink(option.drink_id);
          if (drink != nullptr && drink->is_special) {
            option.weight *= 2;
            changes.push_back(event_for(EventType::BottleWeightModified, "BOTTLE-OPTIONS",
                                        option.drink_id, option.weight));
          }
        }
      }
      if (behavior.bottle_abv_min_5) {
        std::vector<BottleOption> kept;
        for (const BottleOption& option : options) {
          const DrinkDef* drink = catalog.find_drink(option.drink_id);
          const int abv = drink != nullptr ? base_abv_reference(*drink, ctx) : 0;
          if (drink != nullptr && abv >= 5) {
            kept.push_back(option);
          } else {
            changes.push_back(event_for(EventType::BottleExcludedByRule, "BOTTLE-OPTIONS",
                                        option.drink_id, active_fam_rule_id));
          }
        }
        options = kept;
      }
    }
  }

  std::sort(options.begin(), options.end(), [](const BottleOption& lhs, const BottleOption& rhs) {
    return lhs.drink_id < rhs.drink_id;
  });
  result.options = options;
  result.events.push_back(
      event_for(EventType::BottleOptionsBuilt, "BOTTLE-OPTIONS",
                static_cast<int>(options.size()), active_fam_rule_id, 0));
  result.events.insert(result.events.end(), changes.begin(), changes.end());
  return result;
}

int reference_resolve_transform(const RulesCatalog& catalog, int drink_id,
                                const std::vector<int>& unlocked_drinks,
                                const RuleHooks& hooks, RandomSource& rng) {
  if (catalog.find_drink(drink_id) == nullptr) {
    return drink_id;
  }
  for (const TransformRuleDef& rule : catalog.main_rule.drink_transform_rules) {
    bool matches = false;
    if (rule.source_type == TransformSource::SpecificDrink) {
      matches = rule.source_drink_id == drink_id;
    } else {
      if (hooks.classify_drink && rule.source_alcohol_type != AlcoholType::Unknown) {
        const DrinkStrength strength = hooks.classify_drink(drink_id);
        matches = (strength == DrinkStrength::Weak && rule.source_alcohol_type == AlcoholType::Weak) ||
                  (strength == DrinkStrength::Strong &&
                   rule.source_alcohol_type == AlcoholType::Strong);
      }
    }
    if (!matches) {
      continue;
    }
    if (rule.require_target_unlocked && !contains_id(unlocked_drinks, rule.target_drink_id)) {
      continue;
    }
    if (rule.rate <= 0 || catalog.find_drink(rule.target_drink_id) == nullptr) {
      continue;
    }
    const int roll = static_cast<int>(rng.uniform(100));
    if (roll < rule.rate) {
      return rule.target_drink_id;
    }
  }
  return drink_id;
}

DeckBuildResult build_turn_glasses(const RulesCatalog& catalog, const RuleContext& ctx,
                                   int active_fam_rule_id, RandomSource& rng,
                                   const RuleHooks& hooks) {
  DeckBuildResult result;
  if (!hooks.classify_drink) {
    result.ok = false;
    result.unresolved_id = "U01";
    result.error =
        "strong/weak drink classification requires RuleHooks::classify_drink (U01); "
        "no mapping is invented";
    return result;
  }

  const BottleOptionsResult bottles = build_bottle_options(catalog, ctx, active_fam_rule_id);
  result.events = bottles.events;
  if (bottles.options.empty()) {
    result.error = "no bottle options available";
    return result;
  }

  const std::vector<DeckPatternDef>& patterns = catalog.main_rule.drink_deck_patterns;
  if (patterns.empty()) {
    result.error = "no drink deck patterns in catalog";
    return result;
  }
  std::vector<double> pattern_weights;
  double total_weight = 0.0;
  for (const DeckPatternDef& pattern : patterns) {
    const double weight = pattern.weight > 0 ? static_cast<double>(pattern.weight) : 0.0;
    pattern_weights.push_back(weight);
    total_weight += weight;
  }
  const std::size_t pattern_index = weighted_pick(pattern_weights, rng);
  if (pattern_index >= patterns.size()) {
    result.error = "no drink deck pattern with positive weight";
    return result;
  }
  const DeckPatternDef& pattern = patterns[pattern_index];
  result.pattern_index = static_cast<int>(pattern_index);
  result.events.push_back(event_for(EventType::DeckPatternSelected, "DECK-PATTERN",
                                    static_cast<int>(pattern_index), pattern.weight,
                                    static_cast<int>(total_weight)));

  std::vector<BottleOption> strong_pool;
  std::vector<BottleOption> weak_pool;
  for (const BottleOption& option : bottles.options) {
    const DrinkStrength strength = hooks.classify_drink(option.drink_id);
    if (strength == DrinkStrength::Strong) {
      strong_pool.push_back(option);
    } else if (strength == DrinkStrength::Weak) {
      weak_pool.push_back(option);
    } else {
      result.ok = false;
      result.unresolved_id = "U01";
      result.error = "drink " + std::to_string(option.drink_id) +
                     " has unknown strength from classify_drink (U01)";
      return result;
    }
  }
  if (pattern.strong_count > 0 && strong_pool.empty()) {
    result.error = "deck pattern requires strong drinks but the option pool has none";
    return result;
  }
  if (pattern.weak_count > 0 && weak_pool.empty()) {
    result.error = "deck pattern requires weak drinks but the option pool has none";
    return result;
  }

  auto append_samples = [&](const std::vector<BottleOption>& pool, int count, DrinkStrength strength,
                            bool& ok) -> bool {
    ok = true;
    if (count <= 0) {
      return true;
    }
    const int strength_code = static_cast<int>(strength);
    std::vector<int> reference = reference_sample(pool, count, rng);
    std::vector<int> picks = reference;
    if (hooks.sample_drinks) {
      picks = hooks.sample_drinks(pool, count, strength_code, rng, reference);
    }
    if (static_cast<int>(picks.size()) != count) {
      result.error = "RuleHooks::sample_drinks returned wrong count (U14)";
      ok = false;
      return false;
    }
    for (int drink_id : picks) {
      bool in_pool = false;
      for (const BottleOption& option : pool) {
        if (option.drink_id == drink_id) {
          in_pool = true;
          break;
        }
      }
      if (!in_pool || catalog.find_drink(drink_id) == nullptr) {
        result.error = "RuleHooks::sample_drinks returned drink outside the filtered pool (U14)";
        ok = false;
        return false;
      }
      BuiltGlass glass;
      glass.slot = static_cast<int>(result.glasses.size());
      glass.base_drink_id = drink_id;
      glass.final_drink_id = drink_id;
      glass.transformed = false;
      glass.strength = strength;
      result.glasses.push_back(glass);
    }
    return true;
  };

  bool ok = true;
  if (!append_samples(strong_pool, pattern.strong_count, DrinkStrength::Strong, ok) || !ok) {
    return result;
  }
  if (!append_samples(weak_pool, pattern.weak_count, DrinkStrength::Weak, ok) || !ok) {
    return result;
  }

  for (const BuiltGlass& glass : result.glasses) {
    result.events.push_back(event_for(EventType::GlassDraw, "DECK-DRAW", glass.slot,
                                      glass.base_drink_id, static_cast<int>(glass.strength)));
  }

  for (BuiltGlass& glass : result.glasses) {
    const int final_drink =
        hooks.resolve_transform
            ? hooks.resolve_transform(glass.base_drink_id, ctx.unlocked_drinks, catalog, hooks, rng)
            : reference_resolve_transform(catalog, glass.base_drink_id, ctx.unlocked_drinks, hooks,
                                          rng);
    if (final_drink == glass.base_drink_id) {
      continue;
    }
    if (final_drink <= 0 || catalog.find_drink(final_drink) == nullptr) {
      result.ok = false;
      result.error = "transform resolver returned unknown drink id " +
                     std::to_string(final_drink) + " (U03)";
      return result;
    }
    glass.final_drink_id = final_drink;
    glass.transformed = true;
    result.events.push_back(event_for(EventType::DrinkTransformed, "TRANSFORM", glass.slot,
                                      glass.base_drink_id, final_drink));
  }
  result.ok = true;
  return result;
}

// ---------------------------------------------------------------------------
// Glass intake / intoxication / bust evaluation
// ---------------------------------------------------------------------------

GlassResolution resolve_glass_intoxication(const RulesCatalog& catalog,
                                           const GlassResolutionInput& input,
                                           const RuleContext& ctx, const RuleHooks& hooks) {
  GlassResolution out;
  const DrinkDef* drink = catalog.find_drink(input.drink_id);
  if (drink == nullptr) {
    return out;
  }
  const FamRuleBehavior behavior = describe_fam_rule(catalog, input.active_fam_rule_id);
  const bool behavior_active = behavior.valid && !behavior.blocked;

  const int base_reference = base_abv_reference(*drink, ctx);
  const int base = hooks.resolve_base_abv
                       ? hooks.resolve_base_abv(*drink, input.actor, ctx, base_reference)
                       : base_reference;
  out.base_abv = base;

  const int glass_multiplier = std::max(1, input.glass_multiplier);
  const int fam_multiplier = behavior_active ? behavior.abv_multiplier : 1;
  const int multiplied = base * glass_multiplier * fam_multiplier;
  out.abv_after_multipliers = multiplied;

  int signed_abv = multiplied;
  if (input.actor == Actor::Fam && behavior_active && behavior.fam_drink_reduces_alcohol) {
    signed_abv = -signed_abv;
    out.fam_decree_reversed = true;
  }

  int buff_offset = 0;
  if (drink->ignore_per_glass_alcohol_effects) {
    out.buffs_ignored = true;
  } else if (input.actor == Actor::Player) {
    for (int buff_card_id : input.buff_card_ids) {
      buff_offset += buff_alcohol_offset(catalog, buff_card_id);
    }
  }
  out.buff_offset = buff_offset;

  const int final_abv = signed_abv + buff_offset;
  out.events.push_back(event_for(EventType::GlassAbvComputed, "GLASS-ABV", input.drink_id,
                                 final_abv, base));
  if (out.buffs_ignored) {
    out.events.push_back(event_for(EventType::BuffsIgnored, "GLASS-ABV", input.drink_id));
  }
  if (out.fam_decree_reversed) {
    out.events.push_back(
        event_for(EventType::FamDecreeReversed, "GLASS-ABV", input.drink_id, signed_abv));
  }

  int reference_delta = final_abv;
  if (input.halve_result) {
    reference_delta = hooks.divide_round
                          ? hooks.divide_round(reference_delta, 2)
                          : reference_delta / 2;
  }

  GlassDeltaInput delta_input;
  delta_input.drink = drink;
  delta_input.actor = input.actor;
  delta_input.base_abv = base;
  delta_input.abv_after_multipliers = out.abv_after_multipliers;
  delta_input.glass_multiplier = glass_multiplier;
  delta_input.active_fam_rule_id = input.active_fam_rule_id;
  delta_input.fam_intoxication = ctx.fam_intoxication;
  delta_input.buff_card_ids = input.buff_card_ids;
  delta_input.halve_result = input.halve_result;

  int delta = reference_delta;
  if (hooks.resolve_alcohol_delta) {
    delta = hooks.resolve_alcohol_delta(delta_input, reference_delta);
    out.delta_overridden = delta != reference_delta;
  }
  out.delta = delta;
  out.events.push_back(event_for(EventType::IntoxicationDeltaComputed, "GLASS-DELTA",
                                 static_cast<int>(input.actor), delta, final_abv));
  return out;
}

DrinkApplication apply_intoxication_delta(const RulesCatalog& catalog,
                                          const IntoxicationState& state, Actor actor, int delta,
                                          int active_fam_rule_id, const RuleHooks& hooks) {
  DrinkApplication app;
  app.state = state;
  const int current =
      actor == Actor::Player ? state.player_intoxication : state.fam_intoxication;
  const int alcohol_max =
      actor == Actor::Player ? state.player_alcohol_max : state.fam_alcohol_max;
  const int raw_new = current + delta;
  const int clamped = hooks.clamp_intoxication
                          ? hooks.clamp_intoxication(raw_new)
                          : (raw_new < 0 ? 0 : raw_new);
  app.new_intoxication = clamped;
  app.events.push_back(event_for(EventType::IntoxicationChanged, "BUST",
                                 static_cast<int>(actor), delta, clamped));

  const bool is_fam = actor == Actor::Fam;
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  const bool last_call = behavior.valid && !behavior.blocked && behavior.last_call && is_fam;

  BustPolicyResult reference;
  reference.outcome = BustOutcome::Safe;
  reference.adjusted_intoxication = clamped;
  if (clamped > alcohol_max) {
    if (last_call) {
      // Last Call: only an Overkill (exceeding Max by +10) finishes Fam;
      // otherwise reset to Max - 6 (clamped at 0). Boundary policy U06/U21.
      if (clamped - alcohol_max >= 10) {
        reference.outcome = BustOutcome::OverkillBusted;
        reference.adjusted_intoxication = clamped;
      } else {
        const int reset = alcohol_max - 6;
        reference.outcome = BustOutcome::LastCallReset;
        reference.adjusted_intoxication = reset < 0 ? 0 : reset;
      }
    } else {
      reference.outcome = BustOutcome::Busted;
      reference.adjusted_intoxication = clamped;
    }
  }

  BustPolicyResult applied = reference;
  if (hooks.evaluate_bust) {
    applied = hooks.evaluate_bust(clamped, alcohol_max, is_fam, active_fam_rule_id, reference);
  }
  app.outcome = applied.outcome;
  app.adjusted_intoxication = applied.adjusted_intoxication;
  if (actor == Actor::Player) {
    app.state.player_intoxication = applied.adjusted_intoxication;
  } else {
    app.state.fam_intoxication = applied.adjusted_intoxication;
  }
  app.events.push_back(event_for(EventType::BustEvaluated, "BUST", static_cast<int>(actor),
                                 static_cast<int>(applied.outcome),
                                 applied.adjusted_intoxication));
  return app;
}

FemmeBlessingResult evaluate_femme_blessing(const RulesCatalog& catalog, int active_fam_rule_id,
                                            int player_glass_abv, int fam_glass_abv,
                                            int player_alcohol_max, const RuleHooks& hooks) {
  FemmeBlessingResult result;
  result.player_alcohol_max_after = player_alcohol_max;
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (!behavior.valid || behavior.blocked || !behavior.femme_blessing) {
    return result;
  }
  // "Unless you drink alcohol stronger than Femme's, your Max Intoxication
  // decreases by 10": reference predicate player_abv <= fam_abv (U11).
  const bool reference = player_glass_abv <= fam_glass_abv;
  const bool triggered = hooks.femme_blessing_triggers
                             ? hooks.femme_blessing_triggers(player_glass_abv, fam_glass_abv,
                                                             reference)
                             : reference;
  result.triggered = triggered;
  if (!triggered) {
    return result;
  }
  const int new_max = std::max(0, player_alcohol_max - 10); // clamp policy U20
  result.player_alcohol_max_after = new_max;
  result.events.push_back(event_for(EventType::FemmeBlessingApplied, "FEMME-BLESSING", 1,
                                    new_max, player_alcohol_max));
  return result;
}

// ---------------------------------------------------------------------------
// Skill items: rank/requirement, rank parameters, use resolution, buffs, draw
// ---------------------------------------------------------------------------

CardRequirement evaluate_card_requirement(const RulesCatalog& catalog, int skill_id,
                                          int intoxication, int alcohol_max,
                                          int active_fam_rule_id, const RuleHooks& hooks) {
  CardRequirement req;
  req.skill_id = skill_id;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr) {
    req.valid = false;
    req.block_reason = CardBlockReason::UnknownSkill;
    return req;
  }
  req.valid = true;

  std::vector<int> thresholds;
  const int rank_count = static_cast<int>(skill->ranks.size());
  thresholds.reserve(static_cast<std::size_t>(rank_count));
  for (int rank = 0; rank < rank_count; ++rank) {
    int threshold = 0;
    if (!skill->rank_required_alcohol.empty()) {
      const int index =
          std::min(rank, static_cast<int>(skill->rank_required_alcohol.size()) - 1);
      const int base = skill->rank_required_alcohol[static_cast<std::size_t>(index)];
      threshold = skill->rank_mode == RankAlcoholMode::OffsetFromAlcoholMax ? alcohol_max + base
                                                                             : base;
    } else if (skill->has_required_alcohol) {
      threshold = skill->required_alcohol;
    }
    thresholds.push_back(threshold);
  }

  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (behavior.valid && !behavior.blocked && behavior.card_requirement_bonus != 0 &&
      skill->kind == SkillKind::Active) {
    for (int& threshold : thresholds) {
      threshold += behavior.card_requirement_bonus;
    }
  }
  if (hooks.effective_rank_thresholds) {
    thresholds = hooks.effective_rank_thresholds(*skill, alcohol_max, active_fam_rule_id,
                                                 thresholds);
  }

  req.thresholds = thresholds;
  req.required_alcohol = thresholds.empty() ? 0 : thresholds.front();
  int active_rank = -1;
  for (int rank = 0; rank < rank_count && rank < static_cast<int>(thresholds.size()); ++rank) {
    if (thresholds[static_cast<std::size_t>(rank)] <= intoxication) {
      active_rank = rank;
    }
  }
  req.active_rank = active_rank;

  if (!skill->enabled || !skill->can_select) {
    req.can_use = false;
    req.block_reason = CardBlockReason::NotSelectable;
  } else if (active_rank < 0) {
    req.can_use = false;
    req.block_reason = CardBlockReason::IntoxicationTooLow;
  } else {
    req.can_use = true;
    req.block_reason = CardBlockReason::None;
  }
  return req;
}

void apply_hand_blockers(CardRequirement& requirement, const HandBlockState& blockers) {
  if (!requirement.valid || !requirement.can_use) {
    return;
  }
  if (blockers.sealed_by_prohibition) {
    requirement.can_use = false;
    requirement.block_reason = CardBlockReason::SealedByProhibition;
    return;
  }
  if (blockers.excluded_by_limit_rule) {
    requirement.can_use = false;
    requirement.block_reason = CardBlockReason::LockedByLimitRule;
    return;
  }
  if (blockers.trick_tax_requires_coin && !blockers.has_enough_coins) {
    requirement.can_use = false;
    requirement.block_reason = CardBlockReason::NeedsCoinsTrickTax;
  }
}

SkillRankParameters rank_parameters(const RulesCatalog& catalog, int skill_id, int rank,
                                    std::string_view* unresolved_id) {
  if (unresolved_id != nullptr) {
    *unresolved_id = std::string_view();
  }
  SkillRankParameters params;
  params.skill_id = skill_id;
  params.rank = rank;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr || rank < 0 || rank >= static_cast<int>(skill->ranks.size())) {
    return params;
  }
  const SkillRankDef& rank_def = skill->ranks[static_cast<std::size_t>(rank)];
  params.effects = rank_def.effects;

  switch (skill_id) {
    case 1: {
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::CheckGlassAlcohol)) {
        params.extra_check_chance = effect->param;
      }
      break;
    }
    case 2: {
      if (const SkillEffectRef* effect =
              find_effect(rank_def, EffectClass::ReduceAlcoholResultRandom)) {
        params.halve_gain_chance = effect->param;
      }
      break;
    }
    case 3: {
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddAlcoholToPlayer)) {
        params.intoxication_delta = effect->param;
      }
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddAlcoholMax)) {
        params.alcohol_max_delta = effect->param;
      }
      break;
    }
    case 4: {
      int param = 0;
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::MultiplyAlcohol)) {
        param = effect->param;
      }
      if (param <= 0) {
        // Lv.1 payload scalar 0 interpreted as default x2 per localized text (U22).
        params.glass_abv_multiplier = 2;
        if (unresolved_id != nullptr) {
          *unresolved_id = "U22";
        }
      } else {
        params.glass_abv_multiplier = param;
      }
      break;
    }
    case 5: {
      params.fam_drinks_glasses = 2;
      if (const SkillEffectRef* effect =
              find_effect(rank_def, EffectClass::SelectGlassTwiceFam)) {
        params.success_chance = effect->param;
      }
      params.fail_chance = 100 - params.success_chance;
      break;
    }
    case 6: {
      params.smashes_glass = has_effect(rank_def, EffectClass::RemoveGlass);
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddDrawCard)) {
        params.draw_check_chance = effect->param;
        params.draw_check_count = effect->param2;
      }
      break;
    }
    case 7: {
      if (const SkillEffectRef* effect =
              find_effect(rank_def, EffectClass::AddDrawCardByAlcohol)) {
        int tier = -effect->param;
        if (tier < 1) {
          tier = 1;
        }
        if (tier > 4) {
          tier = 4;
        }
        params.liver_tier = tier;
        params.liver_card_id = 100 + tier;
      }
      break;
    }
    case 8: {
      int param = 0;
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::ChangeDrinkCoinFlip)) {
        param = effect->param;
      }
      if (param <= 0) {
        // Lv.1 payload scalar 0 interpreted as default 100% spin speed (U22).
        params.coin_spin_speed_percent = 100;
        if (unresolved_id != nullptr) {
          *unresolved_id = "U22";
        }
      } else {
        params.coin_spin_speed_percent = param;
      }
      break;
    }
    case 9: {
      params.shifts_gain_to_fam = has_effect(rank_def, EffectClass::GiveDeltaAlcohol);
      // Localized text: empty hand / 1 / 2 / 3 Checks after next draw.
      // Raw ClearCards payload is 1/1/2/3 -> mismatch documented as U15.
      params.forced_check_cards = rank;
      if (unresolved_id != nullptr) {
        *unresolved_id = "U15";
      }
      break;
    }
    case 10: {
      params.rerolls_hand_cards = has_effect(rank_def, EffectClass::ChangeOtherCardRandom);
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddDrawCard)) {
        params.bonus_check_chance = effect->param;
      }
      break;
    }
    default:
      break;
  }
  return params;
}

SkillUseOutcome resolve_skill_use(const RulesCatalog& catalog, int skill_id,
                                  const SkillUseContext& ctx, RandomSource& rng,
                                  const RuleHooks& hooks) {
  (void)hooks; // reserved for future hookable per-skill use policies
  SkillUseOutcome out;
  out.skill_id = skill_id;
  out.rank = ctx.rank;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr) {
    out.error = SkillUseError::UnknownSkill;
    return out;
  }
  if (skill->kind != SkillKind::Active) {
    out.error = SkillUseError::UnsupportedSkillKind;
    return out;
  }
  if (ctx.rank < 0 || ctx.rank >= static_cast<int>(skill->ranks.size())) {
    out.error = SkillUseError::InvalidRank;
    return out;
  }
  if (skill->requires_unopened_glass && !ctx.glass_is_unopened) {
    out.error = SkillUseError::TargetMustBeUnopenedGlass;
    return out;
  }

  const SkillRankParameters params = rank_parameters(catalog, skill_id, ctx.rank, nullptr);
  out.ok = true;
  out.error = SkillUseError::None;
  out.proceeds_to_glass_selection = skill->force_move_to_select_glass;
  out.events.push_back(event_for(EventType::CardUsed, "SKILL-USE", skill_id, ctx.rank, 0));

  auto roll_percent = [&](int chance, bool always_roll) -> bool {
    if (!always_roll && chance <= 0) {
      return false;
    }
    const int roll = static_cast<int>(rng.uniform(100));
    const bool success = roll < chance;
    out.events.push_back(event_for(EventType::SkillEffectRolled, "SKILL-USE", skill_id, roll,
                                   success ? 1 : 0));
    return success;
  };

  switch (skill_id) {
    case 1:
      out.checks_selected_glass = true;
      out.extra_glass_check_chance = params.extra_check_chance;
      out.extra_glass_check_proc = roll_percent(params.extra_check_chance, false);
      break;
    case 2:
      out.glasses_to_drink = 2;
      out.halve_gain_chance = params.halve_gain_chance;
      out.halve_gain_proc = roll_percent(params.halve_gain_chance, false);
      break;
    case 3:
      out.intoxication_delta = params.intoxication_delta;
      out.alcohol_max_delta = params.alcohol_max_delta;
      break;
    case 4:
      out.glass_abv_multiplier = params.glass_abv_multiplier;
      break;
    case 5:
      out.fam_glasses_to_drink = params.fam_drinks_glasses;
      out.fam_confusion_success_chance = params.success_chance;
      out.fam_confusion_proc = roll_percent(params.success_chance, true);
      break;
    case 6:
      out.smashes_glass = params.smashes_glass;
      out.draw_check_chance = params.draw_check_chance;
      out.draw_check_count = params.draw_check_count;
      out.draw_check_proc = roll_percent(params.draw_check_chance, false);
      break;
    case 7:
      if (ctx.glasses_drunk > 0 && params.liver_card_id != 0) {
        const BuffCardState state = make_buff_card(catalog, params.liver_card_id);
        for (int i = 0; i < ctx.glasses_drunk; ++i) {
          out.buff_cards_to_add.push_back(params.liver_card_id);
          out.events.push_back(event_for(EventType::BuffCardAdded, "BUFF-CARDS",
                                         params.liver_card_id, state.remaining_turns, 0));
        }
      }
      break;
    case 8:
      out.coin_flip_transform = true;
      out.coin_spin_speed_percent = params.coin_spin_speed_percent;
      break;
    case 9:
      out.shifts_gain_to_fam = params.shifts_gain_to_fam;
      out.forced_check_cards_after_next_draw = params.forced_check_cards;
      break;
    case 10:
      out.rerolls_hand_cards = params.rerolls_hand_cards;
      out.bonus_check_chance = params.bonus_check_chance;
      out.bonus_check_proc = roll_percent(params.bonus_check_chance, false);
      break;
    default:
      break;
  }
  return out;
}

double skill_draw_weight(const RulesCatalog& catalog, int skill_id, int copies_in_hand,
                         int hand_size, const RuleHooks& hooks) {
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr || skill->kind != SkillKind::Active || !skill->enabled ||
      !skill->can_select) {
    return 0.0;
  }
  const int copies = std::max(0, copies_in_hand);
  double reference = static_cast<double>(skill->random_draw_rate);
  if (skill->has_hand_count_decay && skill->hand_count_decay > 0.0) {
    reference *= std::pow(skill->hand_count_decay, static_cast<double>(copies));
  }
  double weight =
      hooks.draw_weight ? hooks.draw_weight(*skill, copies, hand_size, reference) : reference;
  if (!(weight > 0.0)) {
    return 0.0;
  }
  return weight;
}

std::optional<int> draw_random_skill(const RulesCatalog& catalog, const std::vector<int>& hand,
                                     RandomSource& rng, const RuleHooks& hooks) {
  std::vector<int> ids;
  std::vector<double> weights;
  for (const SkillItemDef& skill : catalog.skill_items) {
    if (skill.kind != SkillKind::Active) {
      continue;
    }
    const int copies =
        static_cast<int>(std::count(hand.begin(), hand.end(), skill.skill_id));
    const double weight = skill_draw_weight(catalog, skill.skill_id, copies,
                                            static_cast<int>(hand.size()), hooks);
    if (weight > 0.0) {
      ids.push_back(skill.skill_id);
      weights.push_back(weight);
    }
  }
  if (ids.empty()) {
    return std::nullopt;
  }
  const std::size_t index = weighted_pick(weights, rng);
  if (index >= ids.size()) {
    return std::nullopt;
  }
  return ids[index];
}

int buff_alcohol_offset(const RulesCatalog& catalog, int skill_id) {
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr || skill->kind != SkillKind::BuffDebuff || skill->ranks.empty()) {
    return 0;
  }
  if (const SkillEffectRef* effect =
          find_effect(skill->ranks.front(), EffectClass::OffsetAlcoholResult)) {
    return effect->param;
  }
  return 0;
}

bool is_buff_card(const RulesCatalog& catalog, int skill_id) {
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  return skill != nullptr && skill->kind == SkillKind::BuffDebuff;
}

BuffCardState make_buff_card(const RulesCatalog& catalog, int skill_id) {
  BuffCardState state;
  state.skill_id = skill_id;
  state.remaining_turns = 0;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill != nullptr && skill->kind == SkillKind::BuffDebuff &&
      skill->auto_remove_remain_turn > 0) {
    state.remaining_turns = skill->auto_remove_remain_turn;
  }
  return state;
}

BuffTickResult tick_buff_cards(const RulesCatalog& catalog,
                               const std::vector<BuffCardState>& cards) {
  (void)catalog;
  BuffTickResult result;
  for (const BuffCardState& card : cards) {
    const int next = card.remaining_turns > 0 ? card.remaining_turns - 1 : 0;
    result.events.push_back(
        event_for(EventType::BuffCardTicked, "BUFF-CARDS", card.skill_id, next, 0));
    if (next <= 0) {
      result.events.push_back(
          event_for(EventType::BuffCardExpired, "BUFF-CARDS", card.skill_id, 0, 0));
    } else {
      result.cards.push_back(BuffCardState{card.skill_id, next});
    }
  }
  return result;
}

// ---------------------------------------------------------------------------
// Progression, key items and b05 main-game loop mapping
// ---------------------------------------------------------------------------

const LevelRowDef* level_for_xp(const RulesCatalog& catalog, int total_xp, bool hard_mode) {
  return catalog.find_level_for_xp(total_xp, hard_mode);
}

const KeyItemDef* key_item_for_fam_defeat_skill(const RulesCatalog& catalog,
                                                int defeating_skill_id) {
  if (defeating_skill_id == 0) {
    return nullptr;
  }
  for (const KeyItemDef& item : catalog.key_items) {
    if (item.granted_on_fam_defeated_by_skill == defeating_skill_id) {
      return &item;
    }
  }
  return nullptr;
}

KeyGrantResult grant_key_item(const RulesCatalog& catalog, std::string_view key_item_id,
                              bool first_grant, std::vector<int> unlocked_drinks) {
  KeyGrantResult result;
  result.unlocked_drinks = std::move(unlocked_drinks);
  int index = -1;
  const KeyItemDef* item = nullptr;
  for (std::size_t i = 0; i < catalog.key_items.size(); ++i) {
    if (catalog.key_items[i].key_item_id == key_item_id) {
      index = static_cast<int>(i);
      item = &catalog.key_items[i];
      break;
    }
  }
  if (item == nullptr) {
    return result;
  }
  result.granted = true;
  result.events.push_back(
      event_for(EventType::KeyItemGranted, "KEY-ITEM", index, first_grant ? 1 : 0, 0));
  if (first_grant) {
    for (int drink_id : item->unlock_drinks_on_first_grant) {
      if (contains_id(result.unlocked_drinks, drink_id)) {
        continue;
      }
      result.unlocked_drinks.push_back(drink_id);
      result.events.push_back(
          event_for(EventType::DrinkUnlocked, "KEY-ITEM", drink_id, index, 0));
    }
  }
  return result;
}

const std::vector<LoopTransitionRef>& bar_loop_transitions() {
  static const std::vector<LoopTransitionRef> table = {
      {"T01", "Start", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "Start ability init/run completes (CS_Battle_Start run)",
       "initial state: DATA-MAIN InitialAlcoholMax/InitialUnlockedDrinks; build_turn_glasses()"},
      {"T02", "PlayDrinkToBoard", "ShuffleDrinksOnBoard", Confidence::Confirmed, "confirmed",
       "Drink placement/selection accepted",
       "build_bottle_options() (BOTTLE-OPTIONS); DECK-PATTERN (U01/U14)"},
      {"T03", "ShuffleDrinksOnBoard", "SelectTrickCard", Confidence::Confirmed, "confirmed",
       "Board shuffle animation/events finish",
       "build_turn_glasses() GlassDraw events (DECK-DRAW); U01 classification, U14 sampling"},
      {"T04", "SelectTrickCard", "SelectGlassPlayer", Confidence::Confirmed, "confirmed",
       "Trick card selection phase ends",
       "skill_draw_weight() / draw_random_skill() (SKILL-DRAW); U08"},
      {"T05", "SelectGlassPlayer", "SelectGlassBartender", Confidence::Confirmed, "confirmed",
       "Player glass selection resolved",
       "evaluate_card_requirement() (SKILL-REQUIREMENT) + resolve_skill_use() (SKILL-USE); U07"},
      {"T06", "SelectGlassPlayer", "SelectGlassPlayer", Confidence::Low, "hypothesized",
       "Repeated/alternate player glass selection",
       "resolve_skill_use() 0001 Check / 0002 Double-Fist extra selection (SKILL-USE)"},
      {"T07", "SelectGlassBartender", "SelectedGlassBoth", Confidence::Confirmed, "confirmed",
       "Both player and bartender have selected",
       "resolve_skill_use() 0005 Bell of Confusion / 0001 Check outcomes (SKILL-USE)"},
      {"T08", "SelectGlassBartender", "SelectGlassPlayer", Confidence::Low, "hypothesized",
       "Only one side selected / re-open player selection",
       "resolve_skill_use() forced glass selection (SKILL-USE); U12/U14"},
      {"T09", "SelectedGlassBoth", "DrawCard", Confidence::Confirmed, "confirmed",
       "Bacchus.Event.Turn.End handled after post-selection choreography",
       "resolve_glass_intoxication() + apply_intoxication_delta() (GLASS-ABV, GLASS-DELTA, BUST)"},
      {"T10", "SelectedGlassBoth", "Cheer", Confidence::Medium,
       "confirmed (call) / hypothesized (condition)",
       "Glass return/cheer choreography point (After Cheer / Start Return Glass to Center / "
       "timeline callbacks)",
       "apply_intoxication_delta() BustEvaluated (BUST); evaluate_femme_blessing() "
       "(FEMME-BLESSING); U06/U11"},
      {"T11", "DrawCard", "SuggestChangeRules", Confidence::Confirmed, "confirmed",
       "Card draw/discard finished and skill-item loop drained",
       "advance_fam_rule_gauge() (FAM-GAUGE); tick_buff_cards() (BUFF-CARDS); U12/U17"},
      {"T12", "SuggestChangeRules", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "Fast path: no rule suggestion needed / gauge reset path",
       "gauge not due -> skip select_fam_rule() (FAM-GAUGE)"},
      {"T13", "SuggestChangeRules", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "Fam rule proposal flow completes (cut-in / suggest / idle animation)",
       "select_fam_rule() + apply_fam_rule_activation() (FAM-SELECT, FAM-ACTIVATE); U09/U10"},
      {"T14", "ChoiseSkillItem", "SuggestChangeRules", Confidence::Confirmed, "confirmed",
       "Reward/skill item selection finished (or wait-delay/loop exit)",
       "key_item_for_fam_defeat_skill() / grant_key_item() (KEY-ITEM); U16 rewards"},
      {"T15", "ReduceAlcohol", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "State entry",
       "apply_intoxication_delta() floor clamp (BUST); U13"},
      {"T16", "CustomDeck", "1stCheers", Confidence::Confirmed, "confirmed",
       "State entry / deck setup",
       "build_turn_glasses() / catalog.deck_templates lookup (DECK-TEMPLATE, DECK-PATTERN); U18"},
      {"T17", "1stCheers", "SelectGlassBartender", Confidence::Confirmed, "confirmed",
       "First-cheers glass selection made",
       "resolve_glass_intoxication() first-cheers drink (GLASS-ABV, GLASS-DELTA); U05/U10"},
      {"T18", "CoinFlip", "SelectGlassPlayer", Confidence::Confirmed, "confirmed",
       "Coin flip finished (Bacchus.Event.CoinFlip.Finish sent)",
       "resolve_skill_use() 0008 coin_flip_transform (SKILL-USE); resolve_glass_intoxication()"},
      {"T19", "CoinFlip", "SelectGlassBartender", Confidence::Low, "hypothesized",
       "Dynamic coin-result branch at state start / result",
       "0008 Heaven or Hell Water/Hellspirytus outcome + reference_resolve_transform() (TRANSFORM); "
       "U03"},
      {"T20", "Cheer", "BustPlayer", Confidence::Confirmed, "confirmed",
       "Judge result: only player busted (IsBustedPlayer true, IsBustedBartender false)",
       "apply_intoxication_delta() BustOutcome::Busted for Player (BUST); U06"},
      {"T21", "Cheer", "BustBartender", Confidence::Confirmed, "confirmed",
       "Judge result: only bartender busted (IsBustedBartender true, IsBustedPlayer false)",
       "apply_intoxication_delta() BustOutcome::Busted/OverkillBusted for Fam (BUST); U21 Last Call"},
      {"T22", "Cheer", "BustBoth", Confidence::Confirmed, "confirmed",
       "Judge result: both player and bartender busted",
       "apply_intoxication_delta() on both actors (BUST)"},
      {"T23", "BustPlayer", "GameOver", Confidence::Medium,
       "confirmed (activation) / hypothesized (LP==0 predicate)",
       "Player has no remaining LP on bust",
       "BustOutcome + caller LP predicate (BUST); U06"},
      {"T24", "BustPlayer", "SearchMode (subsystem sub-loop)", Confidence::Medium,
       "confirmed (call) / hypothesized (condition)", "Player bust with LP remaining / search-mode branch",
       "search mode 4/5 / SelfDestruct 3x3 are typed but not modeled (U16)"},
      {"T25", "BustPlayer", "ChoiseSkillItem", Confidence::Medium,
       "confirmed (activation) / hypothesized (entry condition and ordering)",
       "Player bust result flow reaches reward selection (after Turn.End)",
       "key_item_for_fam_defeat_skill() / grant_key_item() (KEY-ITEM); U16 rewards"},
      {"T26", "BustBartender", "ChoiseSkillItem", Confidence::Confirmed, "confirmed",
       "Bartender-bust (win) result flow",
       "OverkillBusted / LastCallReset (BUST); key_item_for_fam_defeat_skill(9) -> "
       "KEY_GODDESS_FRAGMENT (KEY-ITEM)"},
      {"T27", "BustBoth", "Terminal (CS_Battle_Draw)", Confidence::Medium,
       "confirmed (observed terminal behavior) / hypothesized (resume mechanism after draw)",
       "Double bust result",
       "BustOutcome for both actors; draw terminal handling outside g01 (BUST); U06"},
  };
  return table;
}

}  // namespace dg::gameplay::bar

