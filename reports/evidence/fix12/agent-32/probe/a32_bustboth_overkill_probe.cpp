// agent-32 independent fix12 helper probe: drives the shipped session Cheer
// state into BustBoth (simultaneous player + Fam bust) and BustBartender
// (Fam-only bust) and prints the overkill / victory_coin / add_coin trace.
//
// Original exe semantics (independently disassembled by agent-32,
// IsFamOverkill 0x144df26b0: cmp byte ptr [rdx+0x120],0 -> dl=1 ->
// test dl,dl; jne return false; CalcVictoryCoinReward 0x144ded2b0 calls
// IsFamOverkill at 0x144ded350 and only adds OverkillCoinPerAlcohol(excess)
// when it returns true):
//   BustBoth (player busted)  -> no overkill bonus, base = 2*(17+17) = 68 coins
//   BustBartender (player safe) -> overkill true, 2*(1+17) + 5*11 = 91 coins
//
// Compiled twice by agent-32: against baseline af2ddd78 (expect BustBoth 123)
// and against the patched preview tree (expect BustBoth 68).
#include <cstdio>
#include <string>

#include "gameplay/session_test_helpers.h"

using namespace dg::test::session_helpers;

static void dump(const char* tag, const Rig& rig) {
    const SessionContext& ctx = rig.ctx();
    std::printf("[%s] player=%d/%d fam=%d/%d outcome=%s excess=%d score=%d "
                "last_coin_delta=%d progress_coin=%d player_busted=%d\n",
                tag, ctx.player_intoxication, ctx.player_alcohol_max,
                ctx.fam_intoxication, ctx.fam_alcohol_max,
                ctx.last_bust_outcome.c_str(), ctx.overkill_excess,
                ctx.battle_alcohol_score, ctx.last_coin_delta,
                rig.progress->coin(), (int)ctx.last_player_busted);
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == "overkill" || e.action == "busted_select" ||
            e.action == "victory_coin" || e.action == "add_coin" ||
            e.action == "reset_progress_for_new_game") {
            std::printf("[%s] TRACE t=%d %s|%s|%s\n", tag, (int)e.tick,
                        e.action.c_str(), e.state.c_str(), e.detail.c_str());
        }
    }
}

int main() {
    // 1) BustBoth: player 8/14 + drink 40 -> 17/14; Fam 8/6 + drink 40 -> 17/6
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
        dump("BustBoth", rig);
    }
    // 2) BustBartender: player 0/14 + drink 10 -> 1/14; Fam 8/6 + drink 40 -> 17/6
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
        dump("BustBartender", rig);
    }
    // 3) Safe round: player 0/14 + drink 10 -> 1/14; Fam 8/6 + drink 10 -> ? safe
    {
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        dump("Safe", rig);
    }
    return 0;
}
