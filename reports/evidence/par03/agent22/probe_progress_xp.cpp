// Before/after probe for MemoryProgressService::add_battle_xp vs the recovered
// original BCS_PlayerProgressSubsystem::AddBattleXP 0x144e05570 semantics.
// Uses only the pre-existing public ProgressService / MemoryProgressService API.
#include <cstdio>
#include <limits>

#include "gameplay/main_game_session.h"

using dg::gameplay::session::MemoryProgressService;
using dg::gameplay::session::ProgressSnapshot;

int main() {
    // case 1: amount 0 early-out. Stored level 5 must not be recomputed/lowered,
    // RunAlcoholConsumed must still be zeroed.
    {
        ProgressSnapshot s;
        s.total_xp = 10;
        s.player_level = 5;
        s.lp = 2;
        s.run_alcohol_consumed = 8;
        MemoryProgressService p(s);
        const int ret = p.add_battle_xp(0);
        std::printf("case_zero: ret=%d total=%d level=%d run=%d lp=%d\n", ret,
                    p.total_xp(), p.player_level(), p.get_run_alcohol_consumed(), p.get_lp());
    }
    // case 2: negative amount clamps to 0 (no XP subtraction / level downgrade),
    // RunAlcoholConsumed zeroed.
    {
        ProgressSnapshot s;
        s.total_xp = 30;
        s.player_level = 2;
        s.run_alcohol_consumed = 5;
        MemoryProgressService p(s);
        const int ret = p.add_battle_xp(-50);
        std::printf("case_negative: ret=%d total=%d level=%d run=%d\n", ret, p.total_xp(),
                    p.player_level(), p.get_run_alcohol_consumed());
    }
    // case 3: total_xp + amount saturates at INT_MAX (no signed overflow).
    {
        ProgressSnapshot s;
        s.total_xp = std::numeric_limits<int>::max() - 10;
        s.player_level = 20;
        s.lp = 3;
        s.run_alcohol_consumed = 2;
        MemoryProgressService p(s);
        const int ret = p.add_battle_xp(100);
        std::printf("case_intmax: ret=%d total=%d level=%d run=%d\n", ret, p.total_xp(),
                    p.player_level(), p.get_run_alcohol_consumed());
    }
    // case 4: level 2 -> 3 (62 + 1 XP): ApplyLevelRow(row 3, LP=1) -> lp=1.
    {
        ProgressSnapshot s;
        s.total_xp = 62;
        s.player_level = 2;
        s.lp = 0;
        s.run_alcohol_consumed = 0;
        MemoryProgressService p(s);
#ifdef DG_FIXED_PROBE
        // Mirror the original level-2 state where MaxLP was set by row 2 (LP=0).
        p.set_max_lp(0);
#endif
        const int ret = p.add_battle_xp(1);
        std::printf("case_levelup: ret=%d total=%d level=%d lp=%d\n", ret, p.total_xp(),
                    p.player_level(), p.get_lp());
    }
    return 0;
}
