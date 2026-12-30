#include "gameplay/bar_runtime.h"

#include <algorithm>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::gameplay::bar_runtime {

namespace bar = ::dg::gameplay::bar;

BarRuntime::BarRuntime(const BarDataBundle& data, bar::RuleHooks hooks)
    : data_(data), hooks_(std::move(hooks)) {}

void BarRuntime::clear_event_log() {
  state_.event_log.clear();
}

std::uint64_t BarRuntime::event_hash() const {
  return bar::hash_event_log(state_.event_log);
}

void BarRuntime::log_events(const std::vector<bar::BarEvent>& events) {
  state_.event_log.insert(state_.event_log.end(), events.begin(), events.end());
}

bar::BottleOptionsResult BarRuntime::build_bottle_options() {
  bar::BottleOptionsResult result =
      bar::build_bottle_options(catalog(), state_.ctx, state_.active_fam_rule_id);
  log_events(result.events);
  return result;
}

bar::DeckBuildResult BarRuntime::build_turn_glasses(bar::RandomSource& rng) {
  bar::DeckBuildResult result = bar::build_turn_glasses(
      catalog(), state_.ctx, state_.active_fam_rule_id, rng, hooks_);
  log_events(result.events);
  return result;
}

bar::FamRuleSelection BarRuntime::select_fam_rule(bar::RandomSource& rng) {
  bar::FamRuleSelection result =
      bar::select_fam_rule(catalog(), state_.ctx, rng, hooks_);
  log_events(result.events);
  return result;
}

bar::FamActivationResult BarRuntime::activate_fam_rule(int rule_id) {
  bar::FamActivationResult result = bar::apply_fam_rule_activation(
      catalog(), rule_id, state_.ctx.fam_intoxication, hooks_);
  log_events(result.events);
  state_.active_fam_rule_id = rule_id;
  state_.ctx.fam_intoxication = result.fam_intoxication_after;
  return result;
}

bar::FamGaugeResult BarRuntime::advance_fam_rule_gauge(int glasses_drunk_by_fam) {
  bar::FamGaugeResult result = bar::advance_fam_rule_gauge(
      catalog(), state_.fam_gauge_progress, glasses_drunk_by_fam,
      state_.active_fam_rule_id, hooks_);
  log_events(result.events);
  state_.fam_gauge_progress = result.progress_after;
  return result;
}

bar::FamRuleBehavior BarRuntime::describe_fam_rule(int rule_id) const {
  return bar::describe_fam_rule(catalog(), rule_id);
}

int BarRuntime::adjust_coin_amount(int base_amount) const {
  return bar::adjust_coin_amount(catalog(), base_amount,
                                 state_.active_fam_rule_id);
}

bar::GlassResolution BarRuntime::resolve_glass(
    const bar::GlassResolutionInput& input) {
  bar::GlassResolutionInput effective = input;
  effective.active_fam_rule_id = state_.active_fam_rule_id;
  effective.buff_card_ids.clear();
  for (const bar::BuffCardState& card : state_.buff_cards) {
    effective.buff_card_ids.push_back(card.skill_id);
  }
  bar::GlassResolution result =
      bar::resolve_glass_intoxication(catalog(), effective, state_.ctx, hooks_);
  log_events(result.events);
  return result;
}

bar::DrinkApplication BarRuntime::apply_intoxication(bar::Actor actor,
                                                     int delta) {
  bar::IntoxicationState current;
  current.player_intoxication = state_.ctx.player_intoxication;
  current.player_alcohol_max = state_.ctx.player_alcohol_max;
  current.fam_intoxication = state_.ctx.fam_intoxication;
  current.fam_alcohol_max = state_.ctx.fam_alcohol_max;
  bar::DrinkApplication result = bar::apply_intoxication_delta(
      catalog(), current, actor, delta, state_.active_fam_rule_id, hooks_);
  log_events(result.events);
  state_.ctx.player_intoxication = result.state.player_intoxication;
  state_.ctx.player_alcohol_max = result.state.player_alcohol_max;
  state_.ctx.fam_intoxication = result.state.fam_intoxication;
  state_.ctx.fam_alcohol_max = result.state.fam_alcohol_max;
  return result;
}

GlassApplication BarRuntime::apply_glass(
    const bar::GlassResolutionInput& input) {
  GlassApplication result;
  result.resolution = resolve_glass(input);
  result.application = apply_intoxication(input.actor, result.resolution.delta);
  return result;
}

bar::FemmeBlessingResult BarRuntime::evaluate_femme_blessing(
    int player_glass_abv, int fam_glass_abv) {
  bar::FemmeBlessingResult result = bar::evaluate_femme_blessing(
      catalog(), state_.active_fam_rule_id, player_glass_abv, fam_glass_abv,
      state_.ctx.player_alcohol_max, hooks_);
  log_events(result.events);
  state_.ctx.player_alcohol_max = result.player_alcohol_max_after;
  return result;
}

bar::CardRequirement BarRuntime::evaluate_card_requirement(int skill_id) const {
  return bar::evaluate_card_requirement(
      catalog(), skill_id, state_.ctx.player_intoxication,
      state_.ctx.player_alcohol_max, state_.active_fam_rule_id, hooks_);
}

bar::SkillRankParameters BarRuntime::rank_parameters(
    int skill_id, int rank, std::string_view* unresolved_id) const {
  return bar::rank_parameters(catalog(), skill_id, rank, unresolved_id);
}

bar::SkillUseOutcome BarRuntime::resolve_skill_use(
    int skill_id, const bar::SkillUseContext& use_ctx, bar::RandomSource& rng) {
  bar::SkillUseOutcome result = bar::resolve_skill_use(
      catalog(), skill_id, use_ctx, rng, hooks_);
  log_events(result.events);
  return result;
}

double BarRuntime::skill_draw_weight(int skill_id, int copies_in_hand,
                                     int hand_size) const {
  return bar::skill_draw_weight(catalog(), skill_id, copies_in_hand, hand_size,
                               hooks_);
}

std::optional<int> BarRuntime::draw_random_skill(
    const std::vector<int>& hand, bar::RandomSource& rng) const {
  return bar::draw_random_skill(catalog(), hand, rng, hooks_);
}

int BarRuntime::buff_alcohol_offset(int skill_id) const {
  return bar::buff_alcohol_offset(catalog(), skill_id);
}

bool BarRuntime::is_buff_card(int skill_id) const {
  return bar::is_buff_card(catalog(), skill_id);
}

bar::BuffCardState BarRuntime::add_buff_card(int skill_id) {
  bar::BuffCardState card = bar::make_buff_card(catalog(), skill_id);
  if (bar::is_buff_card(catalog(), skill_id)) {
    state_.buff_cards.push_back(card);
  }
  return card;
}

bar::BuffTickResult BarRuntime::tick_buff_cards() {
  bar::BuffTickResult result =
      bar::tick_buff_cards(catalog(), state_.buff_cards);
  log_events(result.events);
  state_.buff_cards = result.cards;
  return result;
}

const bar::LevelRowDef* BarRuntime::level_for_xp(int total_xp) const {
  return bar::level_for_xp(catalog(), total_xp, state_.ctx.hard_mode);
}

const bar::KeyItemDef* BarRuntime::key_item_for_fam_defeat_skill(
    int defeating_skill_id) const {
  return bar::key_item_for_fam_defeat_skill(catalog(), defeating_skill_id);
}

bar::KeyGrantResult BarRuntime::grant_key_item(std::string_view key_item_id) {
  bool first_grant = true;
  for (const std::string& owned : state_.obtained_key_items) {
    if (std::string_view(owned) == key_item_id) {
      first_grant = false;
      break;
    }
  }
  bar::KeyGrantResult result = bar::grant_key_item(
      catalog(), key_item_id, first_grant, state_.ctx.unlocked_drinks);
  log_events(result.events);
  state_.ctx.unlocked_drinks = result.unlocked_drinks;
  if (result.granted && first_grant) {
    state_.obtained_key_items.emplace_back(key_item_id);
  }
  return result;
}

} // namespace dg::gameplay::bar_runtime
