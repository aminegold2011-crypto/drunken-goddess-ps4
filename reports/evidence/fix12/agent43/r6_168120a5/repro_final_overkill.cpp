#include "gameplay/scoring.h"
#include <cstdio>
using namespace dg::gameplay::scoring;

int main() {
    // e4803e4d (source 168120a5) final tree: player_busted is threaded through
    // evaluate_overkill / evaluate_victory_coin_reward; original IsFamOverkill
    // 0x144df26b0 requires playerStatus.byte[+0x120] == 0.
    for (bool busted : {false, true}) {
        OverkillEvaluation ov = evaluate_overkill(16, 6, ScoringHooks{}, busted);
        std::printf("evaluate_overkill(16,6,busted=%d): overkill=%d excess=%d margin=%d\n",
                    busted ? 1 : 0, ov.overkill, ov.excess, ov.reference_margin);
        for (int excess : {0, 10}) {
            VictoryCoinInput in;
            in.alcohol_score = 31;   // Player 15 + Fam 16 (both busted draw)
            in.overkill_excess = excess;
            in.difficulty = Difficulty::Normal;
            in.player_busted = busted;
            VictoryCoinReward r = evaluate_victory_coin_reward(in);
            std::printf("  reward(alcohol_score=31, overkill_excess=%d, busted=%d): base=%d coins=%d resolved=%d\n",
                        excess, busted ? 1 : 0, r.coins_before_multipliers, r.coins, r.resolved ? 1 : 0);
        }
    }
    return 0;
}
