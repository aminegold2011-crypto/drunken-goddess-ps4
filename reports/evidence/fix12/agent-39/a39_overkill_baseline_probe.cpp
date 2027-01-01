// fix12 helper agent-39 independent baseline probe (owner head af2ddd78).
// Demonstrates the confirmed IsFamOverkill player-busted (+0x120) mismatch:
//   original IsFamOverkill 0x144df26b0 returns false when live player
//   DrinkerStatus byte[+0x120] != 0; CalcVictoryCoinReward 0x144ded2b0 then
//   skips the +5*excess overkill bonus. The owner tree hardcodes byte_0x120=0
//   in evaluate_overkill/evaluate_victory_coin_reward and evaluates Cheer
//   overkill before computing player_busted.
// Uses only the owner-head (af2ddd78) public APIs so it builds unmodified
// against the fresh baseline Release libs.
#include <cstdio>
#include <string>

#include "session_test_helpers.h"
#include "gameplay/scoring.h"
#include "gameplay/scoring_recovered.h"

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
    //    overkill bonus; base = 2*(17+17) = 68 coins, reward = 68.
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
        std::printf("BustBoth: player=%d/%d fam=%d/%d outcome=%s excess=%d "
                    "score=%d last_coin_delta=%d coin=%d player_busted=%d\n",
                    ctx.player_intoxication, ctx.player_alcohol_max,
                    ctx.fam_intoxication, ctx.fam_alcohol_max,
                    ctx.last_bust_outcome.c_str(), ctx.overkill_excess,
                    ctx.battle_alcohol_score, ctx.last_coin_delta,
                    rig.progress->coin(), (int)ctx.last_player_busted);
        for (const SessionTraceEntry& e : ctx.trace) {
            if (e.action == "overkill" || e.action == "busted_select" ||
                e.action == "victory_coin" || e.action == "add_coin") {
                std::printf("TRACE t=%d %s|%s|%s\n", (int)e.tick,
                            e.action.c_str(), e.state.c_str(),
                            e.detail.c_str());
            }
        }
        check(ctx.last_bust_outcome == "BustBoth", "outcome==BustBoth");
        check(ctx.last_player_busted, "player_busted=true");
        // Baseline OWNER behaviour (bug): excess 11 awarded as overkill, 123 coins.
        check(ctx.overkill_excess == 11,
              "BASELINE BUG: overkill_excess==11 (original 0)");
        check(ctx.last_coin_delta == 123,
              "BASELINE BUG: last_coin_delta==123 (original 68, +55 over-award)");
        check(trace_has(ctx, "victory_coin", "BustBoth",
                        "base=123 coins=123 resolved=true"),
              "BASELINE BUG: victory_coin base=123 coins=123 (original 68/68)");
    }

    // 2) Control BustBartender (player safe): original pays overkill bonus.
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
        std::printf("BustBartender: player=%d/%d fam=%d/%d outcome=%s excess=%d "
                    "score=%d last_coin_delta=%d coin=%d player_busted=%d\n",
                    ctx.player_intoxication, ctx.player_alcohol_max,
                    ctx.fam_intoxication, ctx.fam_alcohol_max,
                    ctx.last_bust_outcome.c_str(), ctx.overkill_excess,
                    ctx.battle_alcohol_score, ctx.last_coin_delta,
                    rig.progress->coin(), (int)ctx.last_player_busted);
        check(ctx.last_bust_outcome == "BustBartender", "control outcome==BustBartender");
        check(!ctx.last_player_busted, "control player_busted=false");
        check(ctx.overkill_excess == 11, "control overkill_excess==11");
        check(ctx.last_coin_delta == 91, "control coins==91 (2*18 + 5*11)");
    }

    // 3) Scoring wrapper hardcodes byte_0x120=0 -> cannot suppress overkill
    //    for a busted player.
    const scoring::OverkillEvaluation ok_eval =
        scoring::evaluate_overkill(20, 10, scoring::ScoringHooks{});
    std::printf("evaluate_overkill(20,10): excess=%d margin=%d overkill=%d resolved=%d\n",
                ok_eval.excess, ok_eval.reference_margin,
                (int)ok_eval.overkill, (int)ok_eval.resolved);
    check(ok_eval.overkill,
          "BASELINE BUG: evaluate_overkill(20,10) ignores player busted (true)");

    scoring::VictoryCoinInput vin;
    vin.alcohol_score = 21;
    vin.game_level_index = 2;
    vin.player_level = 5;
    vin.overkill_excess = 10;
    vin.difficulty = scoring::Difficulty::Hard;
    const scoring::VictoryCoinReward vrin =
        scoring::evaluate_victory_coin_reward(vin, scoring::ScoringHooks{});
    std::printf("evaluate_victory_coin_reward(score=21,excess=10): pre_mult=%d coins=%d\n",
                vrin.coins_before_multipliers, vrin.coins);
    check(vrin.coins == 2 * 21 + 5 * 10,
          "BASELINE BUG: wrapper always pays +5*excess (92)");

    // 4) Recovered exe model itself honors player status byte[+0x120].
    rec::Rule rule;
    JsonValue::Object fam_o;
    fam_o["alcohol"] = JsonValue::make_number(17.0);
    fam_o["alcohol_max"] = JsonValue::make_number(6.0);
    JsonValue::Object pl_o;
    pl_o["alcohol"] = JsonValue::make_number(17.0);
    JsonValue fam = JsonValue::make_object(std::move(fam_o));
    JsonValue pl = JsonValue::make_object(std::move(pl_o));
    JsonValue lvl;
    JsonValue::Object st0;
    st0["byte_0x120"] = JsonValue::make_number(0.0);
    JsonValue::Object st1;
    st1["byte_0x120"] = JsonValue::make_number(1.0);
    JsonValue status0 = JsonValue::make_object(std::move(st0));
    JsonValue status1 = JsonValue::make_object(std::move(st1));
    rec::VictoryCoinReward r0 =
        rec::calc_victory_coin_reward(&fam, &pl, &lvl, &rule, 1.0, 1.0, &status0);
    rec::VictoryCoinReward r1 =
        rec::calc_victory_coin_reward(&fam, &pl, &lvl, &rule, 1.0, 1.0, &status1);
    std::printf("rec calc(17,17) byte0x120=0: overkill=%d base=%lld reward=%lld\n",
                (int)r0.overkill, (long long)r0.base, (long long)r0.reward);
    std::printf("rec calc(17,17) byte0x120=1: overkill=%d base=%lld reward=%lld\n",
                (int)r1.overkill, (long long)r1.base, (long long)r1.reward);
    check(r0.overkill && r0.reward == 68 + 5 * 11,
          "rec model byte0x120=0: overkill true, reward 123");
    check(!r1.overkill && r1.reward == 68,
          "rec model byte0x120=1: overkill false, reward 68 (original BustBoth)");

    std::printf("a39_overkill_baseline_probe: %d/%d PASS, %d FAIL\n", g_pass,
                g_pass + g_fail, g_fail);
    return g_fail == 0 ? 0 : 1;
}
