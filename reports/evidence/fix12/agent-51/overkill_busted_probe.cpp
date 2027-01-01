// agent-51 independent probe on final fix12 tree af2ddd78.
// Original exe evidence (verified via peer a38, sha256 9c657b78...):
//   IsFamOverkill 0x144df26b0 loads player status [player+0xb0]->[+0x340],
//   0x144df273c: cmp byte ptr [rdx+0x120], 0 ; je not-busted ; mov dl,1
//   0x144df2763: test dl,dl ; jne return false
//   CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill at 0x144ded350 and
//   only then adds rule+0xf0 * excess at 0x144ded359..0x144ded39f.
// Therefore when the player is busted (BustBoth), IsFamOverkill is false and
// no +5*excess overkill bonus may be applied.
#include <cstdio>
#include <string>

#include "session_test_helpers.h"

using namespace dg::gameplay::session;

int main() {
    using namespace dg::test::session_helpers;
    int failures = 0;

    // Scenario 1: organic BustBoth via drinks.
    // player 8/14 + 40 -> 17/14 (busted), fam 8/6 + 40 -> 17/6 (excess 11>=10).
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
        std::printf("S1 bustboth: player=%d/%d fam=%d/%d outcome=%s busted=%d excess=%d score=%d delta=%d coin=%d\n",
                    ctx.player_intoxication, ctx.player_alcohol_max,
                    ctx.fam_intoxication, ctx.fam_alcohol_max,
                    ctx.last_bust_outcome.c_str(), (int)ctx.last_player_busted,
                    ctx.overkill_excess, ctx.battle_alcohol_score,
                    ctx.last_coin_delta, rig.progress->coin());
        for (const SessionTraceEntry& e : ctx.trace) {
            if (e.action == "overkill" || e.action == "busted_select" ||
                e.action == "victory_coin" || e.action == "add_coin") {
                std::printf("S1 trace t=%d %s|%s|%s\n", (int)e.tick,
                            e.action.c_str(), e.state.c_str(), e.detail.c_str());
            }
        }
        // Original: BustBoth -> player status byte_0x120=1 -> IsFamOverkill false
        // -> excess bonus 0; base = 2*(17+17) = 68; coins = 68; coin 5->73.
        if (ctx.overkill_excess != 0) {
            std::printf("FAIL S1 overkill_excess=%d expected 0 (original IsFamOverkill false when player busted)\n",
                        ctx.overkill_excess);
            ++failures;
        }
        if (ctx.last_bust_outcome != "BustBoth") {
            std::printf("FAIL S1 outcome=%s expected BustBoth\n", ctx.last_bust_outcome.c_str());
            ++failures;
        }
        if (ctx.last_coin_delta != 68) {
            std::printf("FAIL S1 coin_delta=%d expected 68 (2*(17+17), no overkill bonus)\n",
                        ctx.last_coin_delta);
            ++failures;
        }
        if (rig.progress->coin() != 73) {
            std::printf("FAIL S1 coin=%d expected 73\n", rig.progress->coin());
            ++failures;
        }
    }

    // Scenario 2: BustBartender control (player not busted, fam excess >= 10):
    // overkill must remain true and bonus paid.
    {
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 2;
        rig.ctx().fam_intoxication = 118;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        std::printf("S2 bustbartender: player=%d/%d fam=%d/%d outcome=%s busted=%d excess=%d score=%d delta=%d coin=%d\n",
                    ctx.player_intoxication, ctx.player_alcohol_max,
                    ctx.fam_intoxication, ctx.fam_alcohol_max,
                    ctx.last_bust_outcome.c_str(), (int)ctx.last_player_busted,
                    ctx.overkill_excess, ctx.battle_alcohol_score,
                    ctx.last_coin_delta, rig.progress->coin());
        if (ctx.overkill_excess == 0) {
            std::printf("FAIL S2 control overkill_excess=0 expected non-zero\n");
            ++failures;
        }
    }
    std::printf("RESULT failures=%d\n", failures);
    return failures == 0 ? 0 : 1;
}
