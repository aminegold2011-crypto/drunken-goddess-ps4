// fix12 helper agent-21 independent probe/regression:
// Original IsFamOverkill 0x144df26b0 tests the live player DrinkerStatus
// byte[+0x120] (0x144df273c cmp byte ptr [rdx+0x120],0 -> dl=1 ->
// 0x144df2763 test dl,dl; jne 0x144df2779 return false). When the player is
// busted (BustBoth/BustPlayer), CalcVictoryCoinReward 0x144ded2b0 calls
// IsFamOverkill at 0x144ded350 and skips the +OverkillCoinPerAlcohol(+0xf0,
// default 5)*excess branch at 0x144ded359..0x144ded39f.
//
// This probe drives the shipped port session, the scoring wrapper and the
// event-runtime bridge through the player-busted scenarios and reports
// PASS/FAIL for each original-vs-port expectation.
#include <cstdio>
#include <string>

#include "session_test_helpers.h"
#include "gameplay/scoring.h"
#include "gameplay/scoring_recovered.h"
#include "dg/event_runtime/condition_providers.hpp"

using namespace dg::gameplay::session;
namespace scoring = dg::gameplay::scoring;
namespace rec = dg::gameplay::scoring::recovered;
using dg::gameplay::data::JsonValue;

namespace {
int g_pass = 0;
int g_fail = 0;
void check(bool ok, const char* what) {
    if (ok) {
        ++g_pass;
        std::printf("PASS %s\n", what);
    } else {
        ++g_fail;
        std::printf("FAIL %s\n", what);
    }
}
}  // namespace

int main() {
    using namespace dg::test::session_helpers;

    // 1) Organic BustBoth: player 8/14 + drink 40 -> 17/14; Fam 8/6 + drink 40
    //    -> 17/6 (excess 11 >= margin 10). Original: player busted => no
    //    overkill bonus; base = 2*(17+17) = 68 coins.
    {
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        std::printf("bustboth: player=%d/%d fam=%d/%d outcome=%s excess=%d "
                    "score=%d coins=%d coin=%d\n",
                    ctx.player_intoxication, ctx.player_alcohol_max,
                    ctx.fam_intoxication, ctx.fam_alcohol_max,
                    ctx.last_bust_outcome.c_str(), ctx.overkill_excess,
                    ctx.battle_alcohol_score, ctx.last_coin_delta,
                    rig.progress->coin());
        for (const SessionTraceEntry& e : ctx.trace) {
            if (e.action == "overkill" || e.action == "busted_select" ||
                e.action == "victory_coin" || e.action == "add_coin") {
                std::printf("TRACE t=%d %s|%s|%s\n", (int)e.tick,
                            e.action.c_str(), e.state.c_str(),
                            e.detail.c_str());
            }
        }
        check(ctx.last_bust_outcome == "BustBoth", "BustBoth outcome");
        check(ctx.last_player_busted, "BustBoth player_busted");
        check(ctx.overkill_excess == 0, "BustBoth overkill_excess==0");
        check(ctx.battle_alcohol_score == 34, "BustBoth alcohol_score==34");
        check(trace_has(ctx, "overkill", "Cheer",
                        "player=17/14 fam=17/6 excess=11 margin=10 "
                        "overkill=false alcohol_score=34"),
              "BustBoth trace overkill=false");
        check(trace_has(ctx, "victory_coin", "BustBoth",
                        "base=68 coins=68 resolved=true"),
              "BustBoth victory_coin base=68 coins=68");
        check(ctx.last_coin_delta == 68, "BustBoth last_coin_delta==68");
        check(rig.progress->coin() == 73, "BustBoth progress coin 5->73");
    }

    // 2) Control BustBartender: player 0/14 + drink 10 -> 1/14 (safe);
    //    Fam 8/6 + drink 40 -> 17/6 (excess 11 >= margin 10). Original:
    //    player not busted => overkill true; 2*(1+17) + 5*11 = 91 coins.
    {
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        std::printf("bustbartender: player=%d/%d fam=%d/%d outcome=%s excess=%d "
                    "score=%d coins=%d coin=%d\n",
                    ctx.player_intoxication, ctx.player_alcohol_max,
                    ctx.fam_intoxication, ctx.fam_alcohol_max,
                    ctx.last_bust_outcome.c_str(), ctx.overkill_excess,
                    ctx.battle_alcohol_score, ctx.last_coin_delta,
                    rig.progress->coin());
        for (const SessionTraceEntry& e : ctx.trace) {
            if (e.action == "overkill" || e.action == "victory_coin" ||
                e.action == "add_coin") {
                std::printf("TRACE t=%d %s|%s|%s\n", (int)e.tick,
                            e.action.c_str(), e.state.c_str(),
                            e.detail.c_str());
            }
        }
        check(ctx.last_bust_outcome == "BustBartender",
              "BustBartender outcome");
        check(!ctx.last_player_busted, "BustBartender player not busted");
        check(ctx.overkill_excess == 11, "BustBartender overkill_excess==11");
        check(trace_has(ctx, "overkill", "Cheer",
                        "player=1/14 fam=17/6 excess=11 margin=10 "
                        "overkill=true alcohol_score=18"),
              "BustBartender trace overkill=true");
        check(trace_has(ctx, "victory_coin", "BustBartender",
                        "base=91 coins=91 resolved=true"),
              "BustBartender victory_coin base=91 coins=91");
        check(ctx.last_coin_delta == 91, "BustBartender last_coin_delta==91");
        check(rig.progress->coin() == 96, "BustBartender progress coin 5->96");
    }

    // 3) Direct scoring wrappers, including boundary vector B45 shape:
    //    Fam 20/10 (excess 10 == margin 10).
    const scoring::OverkillEvaluation b45_safe =
        scoring::evaluate_overkill(20, 10, scoring::ScoringHooks{}, false);
    const scoring::OverkillEvaluation b45_busted =
        scoring::evaluate_overkill(20, 10, scoring::ScoringHooks{}, true);
    std::printf("evaluate_overkill(20,10) safe: excess=%d margin=%d overkill=%d\n",
                b45_safe.excess, b45_safe.reference_margin,
                (int)b45_safe.overkill);
    std::printf("evaluate_overkill(20,10) busted: excess=%d margin=%d overkill=%d\n",
                b45_busted.excess, b45_busted.reference_margin,
                (int)b45_busted.overkill);
    check(b45_safe.overkill, "evaluate_overkill(20,10) safe -> true");
    check(b45_busted.excess == 10 && !b45_busted.overkill,
          "evaluate_overkill(20,10) busted -> false (B45)");

    scoring::VictoryCoinInput vin;
    vin.alcohol_score = 42;
    vin.game_level_index = 2;
    vin.player_level = 5;
    vin.overkill_excess = 12;
    vin.difficulty = scoring::Difficulty::Hard;
    vin.player_busted = false;
    const scoring::VictoryCoinReward safe_reward =
        scoring::evaluate_victory_coin_reward(vin);
    vin.player_busted = true;
    const scoring::VictoryCoinReward busted_reward =
        scoring::evaluate_victory_coin_reward(vin);
    std::printf("victory_coin(42, excess 12): safe=%d busted=%d\n",
                safe_reward.coins, busted_reward.coins);
    check(safe_reward.coins == 144, "victory_coin safe = 144");
    check(busted_reward.coins == 84, "victory_coin busted = 84 (no +5*12)");

    // 4) Recovered exe model cross-check: same inputs, player status
    //    byte[+0x120] 0 vs 1 (calc_victory_coin_reward 0x144ded2b0 model).
    rec::Rule rule;
    JsonValue::Object fam_o;
    fam_o["alcohol"] = JsonValue::make_number(21.0);
    fam_o["alcohol_max"] = JsonValue::make_number(11.0);
    JsonValue::Object pl_o;
    pl_o["alcohol"] = JsonValue::make_number(1.0);
    JsonValue fam = JsonValue::make_object(std::move(fam_o));
    JsonValue pl = JsonValue::make_object(std::move(pl_o));
    JsonValue lvl;
    JsonValue::Object st0;
    st0["byte_0x120"] = JsonValue::make_number(0.0);
    JsonValue::Object st1;
    st1["byte_0x120"] = JsonValue::make_number(1.0);
    JsonValue status0 = JsonValue::make_object(std::move(st0));
    JsonValue status1 = JsonValue::make_object(std::move(st1));
    rec::VictoryCoinReward r0 = rec::calc_victory_coin_reward(
        &fam, &pl, &lvl, &rule, 1.0, 1.0, &status0);
    rec::VictoryCoinReward r1 = rec::calc_victory_coin_reward(
        &fam, &pl, &lvl, &rule, 1.0, 1.0, &status1);
    std::printf("rec calc score=21 excess=10 byte0x120=0: overkill=%d "
                "reward=%lld base=%lld\n",
                (int)r0.overkill, (long long)r0.reward,
                (long long)r0.base);
    std::printf("rec calc score=21 excess=10 byte0x120=1: overkill=%d "
                "reward=%lld base=%lld\n",
                (int)r1.overkill, (long long)r1.reward,
                (long long)r1.base);
    check(r0.overkill && r0.reward == 94, "rec model byte0x120=0 overkill/reward=94");
    check(!r1.overkill && r1.reward == 44, "rec model byte0x120=1 no overkill/reward=44");

    // 5) Event-runtime bridge: Battle.FamOverkill condition updated from the
    //    live player-busted flag.
    dg::event_runtime::RuntimeState state;
    const bool bridge_busted = dg::event_runtime::apply_fam_overkill(
        state, 118, 6, scoring::ScoringHooks{}, true);
    check(!bridge_busted && !state.battle.fam_overkill,
          "bridge apply_fam_overkill(player_busted=true) -> false");
    const bool bridge_safe = dg::event_runtime::apply_fam_overkill(
        state, 118, 6, scoring::ScoringHooks{}, false);
    check(bridge_safe && state.battle.fam_overkill,
          "bridge apply_fam_overkill(player_busted=false) -> true");

    std::printf("overkill_player_busted_probe: %d/%d PASS, %d FAIL\n", g_pass,
                g_pass + g_fail, g_fail);
    return g_fail == 0 ? 0 : 1;
}
