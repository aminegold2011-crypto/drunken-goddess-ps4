// agent-23 round-6 behavioral probe: original IsFamOverkill player-busted gate.
// Scenario: BustBoth both-busted (player 15/14, Fam 118/6 -> alcohol_score=133,
// excess=112, margin=10). Original IsFamOverkill 0x144df26b0 requires
// playerStatus.byte[+0x120]==0 (0x144df273c); the bust path sets it to 1
// (0x144daa3a2), CalcVictoryCoinReward 0x144ded2b0 calls it at 0x144ded350 and
// skips the +5*excess term when false (je 0x144ded3a1).
#include <cstdio>
#include "gameplay/scoring.h"

using namespace dg::gameplay::scoring;

int main() {
  const int player_intox = 15, player_max = 14;
  const int fam_intox = 118, fam_max = 6;
  const int alcohol_score = player_intox + fam_intox;  // 133
  const int excess = fam_intox - fam_max;              // 112
  for (int busted = 0; busted <= 1; ++busted) {
    const bool player_busted = busted == 1;
    const ScoringHooks hooks;
    const OverkillEvaluation ok = evaluate_overkill(fam_intox, fam_max, hooks, player_busted);
    VictoryCoinInput in;
    in.alcohol_score = alcohol_score;
    in.overkill_excess = ok.overkill ? ok.excess : 0;
    in.player_busted = player_busted;
    const VictoryCoinReward rew = evaluate_victory_coin_reward(in, hooks);
    std::printf("player_busted=%d overkill=%d excess=%d resolved=%d base=%d coins=%d\n",
                busted, ok.overkill ? 1 : 0, ok.excess, rew.resolved ? 1 : 0,
                rew.coins_before_multipliers, rew.coins);
  }
  return 0;
}
