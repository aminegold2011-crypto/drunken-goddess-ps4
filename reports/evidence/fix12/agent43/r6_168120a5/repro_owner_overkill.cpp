#include "gameplay/scoring.h"
#include <cstdio>
using namespace dg::gameplay::scoring;

int main() {
    // 1. evaluate_overkill (used by CheerState on owner tree 91579662) hardcodes
    //    playerStatus.byte_0x120 = 0, so a Fam overflow >= margin is reported
    //    even when the player has busted (byte_0x120 = 1 in the original
    //    drink_apply at 0x144daa3a2).
    OverkillEvaluation ov = evaluate_overkill(16, 6);
    std::printf("evaluate_overkill(16,6): overkill=%d excess=%d margin=%d\n",
                ov.overkill, ov.excess, ov.reference_margin);

    // 2. evaluate_victory_coin_reward with the overkill_excess that CheerState
    //    would compute (10) adds the +5*excess overkill term on top of the base;
    //    original CalcVictoryCoinReward 0x144ded2b0 calls IsFamOverkill which
    //    returns false when playerStatus.byte_0x120 != 0 (busted player).
    for (int excess : {0, 10}) {
        VictoryCoinInput in;
        in.alcohol_score = 31;   // Player 15 + Fam 16 (both busted draw)
        in.overkill_excess = excess;
        in.difficulty = Difficulty::Normal;
        VictoryCoinReward r = evaluate_victory_coin_reward(in);
        std::printf("evaluate_victory_coin_reward(alcohol_score=31, overkill_excess=%d): base=%d coins=%d resolved=%d\n",
                    excess, r.coins_before_multipliers, r.coins, r.resolved ? 1 : 0);
    }
    return 0;
}
