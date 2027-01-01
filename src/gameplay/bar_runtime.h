// Drunken Goddess Reflux PS4 port - bar / drink / skill-item runtime adapter (task r16).
//
// This module is the host-testable integration layer between:
//   * the x05 compiled gameplay JSON datasets in data/gameplay/*.json, and
//   * the g01 rule/evidence module in gameplay/bar_rules.h.
//
// It does not duplicate game rules.  It loads and cross-validates the eight x05
// datasets that describe the bar loop (bar_rules, config, drinks, skill_items,
// fam_rules, decks, scoring, search_mode), reconstructs the g01 RulesCatalog
// from those files and delegates every rule decision to g01.
//
// Three fields consumed by g01 are not present in the x05 datasets because
// they come from b09/e08 data that x05 intentionally did not republish:
//   * SkillEffectRef::param / param2 / has_param (b09 decoded scalar payload),
//   * SkillItemDef::referenced_skill_items (legacy/V2 b09 link list),
//   * FamRuleDef::localization_missing (presence of keys in the FamRule text table).
// Those three values are bridged from g01's generated default_catalog() by
// matching stable identifiers (skill id + kind + rank + effect index + effect
// class, skill id + kind, Fam rule id).  The loader fails closed if an x05 effect
// reference has no matching default bridge entry, rather than inventing a value.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/bar_rules.h"

namespace dg::gameplay::bar_runtime {

namespace bar = ::dg::gameplay::bar;

// Validated character record from scoring.characters (and cross-checked against
// config.characters).  Exposed so the session bootstrap can source character
// limits from the same validated dataset instead of hard-coding them.
struct BarCharacterInfo {
  std::string kind; // "fam" or "player"
  std::string id;
  std::string asset;
  int alcohol_max = 0;
  bool has_level_up = false;
  int level_up_threshold = 0;
  int level_up_threshold_min = 0;
  int level_up_threshold_max = 0;
  std::vector<std::string> ability_sets;
  std::string input_config;
};

// Owns the x05-derived rules catalog and all strings referenced by
// std::string_view fields inside it.  Move-only: moving the bundle transfers
// the stable heap-backed string pool, so catalog views remain valid.
struct BarDataBundle {
  struct StringPool {
    std::deque<std::string> storage;
    std::string_view intern(std::string value);
  };

  bar::RulesCatalog catalog;
  std::vector<BarCharacterInfo> characters;

  BarDataBundle();
  ~BarDataBundle();
  BarDataBundle(BarDataBundle&&) noexcept;
  BarDataBundle& operator=(BarDataBundle&&) noexcept;
  BarDataBundle(const BarDataBundle&) = delete;
  BarDataBundle& operator=(const BarDataBundle&) = delete;

  // Interns a string into this bundle's stable pool and returns a view.
  std::string_view intern(std::string value);

  // Compares catalog with g01 default_catalog(); optional differences list
  // receives one human-readable path/value line per mismatch.
  bool catalog_matches_default(std::vector<std::string>* differences = nullptr) const;

 private:
  std::unique_ptr<StringPool> pool_;
};

// Loads and validates the eight x05 JSON files from data_dir:
//   bar_rules.json, config.json, drinks.json, skill_items.json,
//   fam_rules.json, decks.json, scoring.json, search_mode.json
//
// Checks envelope/schema/generator/source digests, exact key sets, field types,
// canonical ordering, declared counts (recomputed from the payload), referential
// integrity across files, canonical cross-file equality rules and the g01 bridge.
// On success replaces `out` with the freshly constructed bundle and clears
// *error.  On failure returns false, fills *error with a dataset/path message
// and leaves `out` untouched (strong guarantee).
bool load_bar_data(const std::string& data_dir, BarDataBundle& out, std::string* error = nullptr);

// Field-by-field catalog comparison.  When differences is non-null, one line is
// appended per mismatch (path: actual vs expected).  Returns true iff equal.
bool catalogs_equal(const bar::RulesCatalog& lhs, const bar::RulesCatalog& rhs,
                    std::vector<std::string>* differences = nullptr);

// ---------------------------------------------------------------------------
// Runtime adapter + narrow r15 session hook contract
// ---------------------------------------------------------------------------
//
// r16 contract (v1) for the r15 session controller:
//
//   1. Load data once with load_bar_data(<gameplay data dir>, bundle).  Treat a
//      false return as a fatal data error and surface *error.
//   2. Construct BarRuntime(bundle, hooks).  r15 MUST provide
//      hooks.classify_drink (strong/weak classification, U01) before calling
//      build_turn_glasses(); without it g01 returns ok=false with
//      unresolved_id="U01" (the adapter returns that unchanged).  Hooks U02..U14
//      are optional and passed through to g01 untouched.
//   3. r15 owns scene flow, input, save/load and progression.  BarRuntime owns
//      the bar rule state (BarRuntimeState): RuleContext, active Fam rule,
//      Family gauge progress, buff cards, first-grant key items and the event
//      log.  r15 writes its current session values into state().ctx (hard_mode,
//      player/fam intoxication and max, unlocked drinks, combo_pick) before
//      calls and reads back the updated fields after calls.
//   4. Randomness is caller-owned: r15 passes its RandomSource to the random
//      methods (select_fam_rule, build_turn_glasses, resolve_skill_use,
//      draw_random_skill).  BarRuntime never owns or seeds an RNG.
//   5. select_fam_rule() is a pure selection query and does not mutate the
//      active rule; after r15 accepts selection.rule_id it calls
//      activate_fam_rule(selection.rule_id) to set active_fam_rule_id, apply
//      activation effects and update ctx.fam_intoxication.
//   6. Every method appends the g01-emitted events to state().event_log and also
//      returns the unchanged g01 result struct (including its own .events for
//      direct inspection).  state().event_log is the canonical session trace;
//      do not append result.events to it a second time.  Use event_hash() for
//      deterministic replay assertions.
//   7. grant_key_item(key_item_id) is the only inventory-tracking convenience:
//      it derives first_grant from state().obtained_key_items, delegates to g01
//      grant_key_item(), records first grants and updates unlocked_drinks.
//      Restore obtained_key_items on load so post-load grants are not "first".
//   8. add_buff_card() appends a g01 make_buff_card() card when the skill is a
//      BuffDebuff card; r15 calls it for each resolve_skill_use()
//      buff_cards_to_add entry.  tick_buff_cards() replaces state().buff_cards
//      with the g01 tick result.
//   9. No formula is implemented here: U01..U24 remain exactly as documented by
//      g01 evidence_table()/unresolved_mechanics().  Where g01 returns an
//      unresolved_id or a hook-dependent reference result, BarRuntime returns it
//      unchanged.
// ---------------------------------------------------------------------------

struct BarRuntimeState {
  bar::RuleContext ctx;
  int active_fam_rule_id = 0;
  int fam_gauge_progress = 0;
  std::vector<bar::BuffCardState> buff_cards;
  // Key item ids whose first grant has already been applied in this session.
  std::vector<std::string> obtained_key_items;
  // Canonical event trace across all BarRuntime calls since construction/clear.
  std::vector<bar::BarEvent> event_log;
};

struct GlassApplication {
  bar::GlassResolution resolution;
  bar::DrinkApplication application;
};

class BarRuntime {
 public:
  // `data` must outlive this BarRuntime.
  explicit BarRuntime(const BarDataBundle& data, bar::RuleHooks hooks = {});

  const BarDataBundle& data() const { return data_; }
  const bar::RulesCatalog& catalog() const { return data_.catalog; }
  const bar::RuleHooks& hooks() const { return hooks_; }

  BarRuntimeState& state() { return state_; }
  const BarRuntimeState& state() const { return state_; }

  void clear_event_log();
  std::uint64_t event_hash() const;

  // --- bottles / deck / transforms ---
  bar::BottleOptionsResult build_bottle_options();
  bar::DeckBuildResult build_turn_glasses(bar::RandomSource& rng);

  // --- Fam rules ---
  bar::FamRuleSelection select_fam_rule(bar::RandomSource& rng);
  bar::FamActivationResult activate_fam_rule(int rule_id);
  bar::FamGaugeResult advance_fam_rule_gauge(int glasses_drunk_by_fam);
  bar::FamRuleBehavior describe_fam_rule(int rule_id) const;
  int adjust_coin_amount(int base_amount) const;

  // --- glass intake / intoxication / busts ---
  bar::GlassResolution resolve_glass(const bar::GlassResolutionInput& input);
  bar::DrinkApplication apply_intoxication(bar::Actor actor, int delta);
  GlassApplication apply_glass(const bar::GlassResolutionInput& input);
  bar::FemmeBlessingResult evaluate_femme_blessing(int player_glass_abv, int fam_glass_abv);

  // --- skill items / hand / buff cards ---
  bar::CardRequirement evaluate_card_requirement(int skill_id) const;
  bar::SkillRankParameters rank_parameters(int skill_id, int rank,
                                           std::string_view* unresolved_id = nullptr) const;
  bar::SkillUseOutcome resolve_skill_use(int skill_id, const bar::SkillUseContext& use_ctx,
                                         bar::RandomSource& rng);
  double skill_draw_weight(int skill_id, int copies_in_hand, int hand_size) const;
  std::optional<int> draw_random_skill(const std::vector<int>& hand, bar::RandomSource& rng) const;
  int buff_alcohol_offset(int skill_id) const;
  bool is_buff_card(int skill_id) const;
  bar::BuffCardState add_buff_card(int skill_id);
  bar::BuffTickResult tick_buff_cards();

  // --- progression / key items ---
  const bar::LevelRowDef* level_for_xp(int total_xp) const;
  const bar::KeyItemDef* key_item_for_fam_defeat_skill(int defeating_skill_id) const;
  bar::KeyGrantResult grant_key_item(std::string_view key_item_id);

 private:
  void log_events(const std::vector<bar::BarEvent>& events);

  const BarDataBundle& data_;
  bar::RuleHooks hooks_;
  BarRuntimeState state_;
};

} // namespace dg::gameplay::bar_runtime
