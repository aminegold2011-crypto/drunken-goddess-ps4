// fix12 helper agent-40 (round 4) independent runtime probe:
// drives the shipped port session (Rig) through BustBoth (player + Fam both
// bust) and BustBartender control, and prints the trace rows used by
// CalcVictoryCoinReward.
//
// Original exe (sha256 9c657b78...):
//   IsFamOverkill 0x144df26b0 -> 0x144df273c cmp byte ptr [rdx+0x120],0 ->
//   dl=1 -> 0x144df2763 test dl,dl; jne return false
//   CalcVictoryCoinReward 0x144ded2b0 -> call IsFamOverkill @0x144ded350 ->
//   je skip bonus (base = (fam+player)*mult default 2; bonus = rate(5)*excess)
//
// BustBoth A: player 10/14 + drink 40 -> 19/14; Fam 12/6 + drink 40 -> 21/6
//   excess 15 >= margin 10, player busted => original overkill=false,
//   coins = 2*(19+21) = 80. Pre-fix port paid 80 + 5*15 = 155.
// Control B (BustBartender): player 0/14 + drink 10 -> 1/14; Fam 8/6 + drink
//   40 -> 17/6 excess 11, player safe => overkill=true,
//   coins = 2*(1+17) + 5*11 = 36 + 55 = 91 (unchanged by the fix).
#include <cstdio>
#include <string>

#include "session_test_helpers.h"

using namespace dg::gameplay::session;

namespace {

int run_case(const char* label, int player_int, int fam_int, int player_drink,
             int fam_drink, int expect_overkill, int expect_base) {
    using namespace dg::test::session_helpers;
    Rig rig;
    rig.progress->set_coin(5);
    rig.ctx().active_fam_rule_id = 0;
    rig.ctx().has_miser_soul = false;
    rig.ctx().player_intoxication = player_int;
    rig.ctx().fam_intoxication = fam_int;
    rig.ctx().player_drink_id = player_drink;
    rig.ctx().fam_drink_id = fam_drink;
    rig.enter(StateIndex::Cheer);
    const SessionContext& ctx = rig.ctx();
    std::printf("[%s] outcome=%s player=%d/%d fam=%d/%d excess=%d score=%d "
                "coin_delta=%d coin=%d\n",
                label, ctx.last_bust_outcome.c_str(), ctx.player_intoxication,
                ctx.player_alcohol_max, ctx.fam_intoxication,
                ctx.fam_alcohol_max, ctx.overkill_excess,
                ctx.battle_alcohol_score, ctx.last_coin_delta,
                rig.progress->coin());
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == "overkill" || e.action == "busted_select" ||
            e.action == "victory_coin" || e.action == "add_coin") {
            std::printf("  trace t=%d %s|%s|%s\n", (int)e.tick,
                        e.action.c_str(), e.state.c_str(), e.detail.c_str());
        }
    }
    const bool overkill_ok = (ctx.overkill_excess != 0) == (expect_overkill != 0);
    const bool base_ok = ctx.last_coin_delta == expect_base;
    std::printf("  RESULT overkill_expected=%d base_expected=%d overkill_ok=%d base_ok=%d\n",
                expect_overkill, expect_base, overkill_ok ? 1 : 0, base_ok ? 1 : 0);
    return (overkill_ok && base_ok) ? 0 : 1;
}

}  // namespace

int main() {
    int fails = 0;
    // A: BustBoth - player busted suppresses overkill bonus (original 80).
    fails += run_case("BustBoth-A", 10, 12, 40, 40, 0, 80);
    // B: BustBartender control - player safe keeps overkill bonus (original 91).
    fails += run_case("BustBartender-B", 0, 8, 10, 40, 1, 91);
    std::printf("a40_bustboth_probe: %s (fails=%d)\n", fails == 0 ? "MATCH_ORIGINAL" : "MISMATCH_ORIGINAL", fails);
    return fails == 0 ? 0 : 1;
}
