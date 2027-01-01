#include "gameplay/scoring_recovered.h"
#include <cstdio>
using namespace dg::gameplay::scoring::recovered;
int main() {
    Rule r;
    printf("Rule() values[0x88]=%.9g values[0xF4]=%lld i32(0x88)=%lld xp_multiplier=%.9g initial_alcohol=%lld game_levels=%lld\n",
           r.values.at(0x88), r.i32(0xF4), r.i32(0x88), r.xp_multiplier(), r.initial_alcohol_max(), r.game_level_count());
    printf("float_modifiers FamAlcoholMaxMultiplier=%.9g XPMultiplier=%.9g\n",
           r.float_modifiers.at("FamAlcoholMaxMultiplier"), r.float_modifiers.at("XPMultiplier"));
    return 0;
}
