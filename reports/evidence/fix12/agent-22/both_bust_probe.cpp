#include <cstdio>
#include <string>
#include <vector>

#include "gameplay/scoring.h"
#include "gameplay/scoring_recovered.h"
#include "gameplay/main_game_session.h"
#include "session_test_helpers.h"

namespace scoring = dg::gameplay::scoring;
namespace rec = dg::gameplay::scoring::recovered;
using dg::gameplay::data::JsonValue;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

static JsonValue make_fam(long long alcohol, long long alcohol_max) {
  JsonValue::Object o;
  o["alcohol"] = JsonValue::make_number(static_cast<double>(alcohol));
  o["alcohol_max"] = JsonValue::make_number(static_cast<double>(alcohol_max));
  return JsonValue::make_object(std::move(o));
}
static JsonValue make_status(double byte_0x120) {
  JsonValue::Object o;
  o["byte_0x120"] = JsonValue::make_number(byte_0x120);
  return JsonValue::make_object(std::move(o));
}

int main() {
  std::printf("=== Direct scoring calls on af2ddd78 build ===\n");
  const scoring::OverkillEvaluation ok = scoring::evaluate_overkill(118, 6);
  std::printf("port evaluate_overkill(118,6): overkill=%d excess=%d margin=%d resolved=%d\n",
              ok.overkill ? 1 : 0, ok.excess, ok.reference_margin, ok.resolved ? 1 : 0);
  scoring::VictoryCoinInput vin;
  vin.alcohol_score = 133;  // player 15 + fam 118
  vin.overkill_excess = 112;
  vin.fam_rule_coin_multiplier = 2;  // family rule 1 (MultiplyCostCoin x2)
  vin.has_miser_soul = false;
  const scoring::VictoryCoinReward vr = scoring::evaluate_victory_coin_reward(vin);
  std::printf("port evaluate_victory_coin_reward(alcohol=133, excess=112, mult=2): base=%d coins=%d resolved=%d\n",
              vr.coins_before_multipliers, vr.coins, vr.resolved ? 1 : 0);

  std::printf("\n=== Recovered oracle (port's own rec:: implementation; matches original exe) ===\n");
  const rec::Rule rule;
  const JsonValue fam = make_fam(133, 21);
  JsonValue::Object po;
  po["alcohol"] = JsonValue::make_number(0.0);
  const JsonValue player = JsonValue::make_object(std::move(po));
  const JsonValue level_null;
  const JsonValue st0 = make_status(0.0);
  const JsonValue st1 = make_status(1.0);
  std::printf("rec::is_fam_overkill(133/21, status.byte_0x120=0): %d\n",
              rec::is_fam_overkill(&fam, &st0, &rule) ? 1 : 0);
  std::printf("rec::is_fam_overkill(133/21, status.byte_0x120=1 busted): %d\n",
              rec::is_fam_overkill(&fam, &st1, &rule) ? 1 : 0);
  const rec::VictoryCoinReward r0 = rec::calc_victory_coin_reward(
      &fam, &player, &level_null, &rule, 2.0, 1.0, &st0);
  const rec::VictoryCoinReward r1 = rec::calc_victory_coin_reward(
      &fam, &player, &level_null, &rule, 2.0, 1.0, &st1);
  std::printf("oracle calc_victory_coin_reward(status=0): pre=%lld reward=%lld\n",
              static_cast<long long>(r0.pre_multiplier_reward), static_cast<long long>(r0.reward));
  std::printf("oracle calc_victory_coin_reward(status=1 busted): pre=%lld reward=%lld\n",
              static_cast<long long>(r1.pre_multiplier_reward), static_cast<long long>(r1.reward));

  std::printf("\n=== Session both-bust Cheer probe (player 15/14, Fam 118/6, rule 1, no miser) ===\n");
  Rig rig;
  rig.progress->set_coin(5);
  rig.ctx().active_fam_rule_id = 1;
  rig.ctx().has_miser_soul = false;
  rig.ctx().player_intoxication = 13;
  rig.ctx().player_alcohol_max = 14;
  rig.ctx().fam_intoxication = 100;
  rig.ctx().fam_alcohol_max = 6;
  rig.ctx().player_drink_id = 10;
  rig.ctx().fam_drink_id = 40;
  rig.enter(StateIndex::Cheer);
  const SessionContext& ctx = rig.ctx();
  std::printf("state=%s last_bust=%s last_player_busted=%d last_fam_busted=%d overkill_excess=%d battle_alcohol=%d coin=%d\n",
              top_name(rig).c_str(), ctx.last_bust_outcome.c_str(),
              ctx.last_player_busted ? 1 : 0, ctx.last_fam_busted ? 1 : 0,
              ctx.overkill_excess, ctx.battle_alcohol_score, rig.progress->coin());
  for (const SessionTraceEntry& e : ctx.trace) {
    if (e.action == "drink" || e.action == "overkill" || e.action == "busted_select" ||
        e.action == "victory_coin" || e.action == "add_coin" || e.action == "script_command" ||
        e.action == "transition") {
      std::printf("trace [%s] %s: %s\n", e.state.c_str(), e.action.c_str(), e.detail.c_str());
    }
  }
  return 0;
}


