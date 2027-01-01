// Agent-17 P02-C C++ differential probe against the candidate port runtime.
// Built out-of-tree in work/par02_agent17; links libdg_scoring.a + libdg_gameplay_data.a.
#include <cmath>
#include <cstdio>
#include <limits>

#include "gameplay/scoring_recovered.h"
#include "gameplay/scoring_vector_runner.h"

using namespace dg::gameplay::scoring::recovered;

int main() {
  Rule rinf;
  rinf.values[0x84] = std::numeric_limits<double>::infinity();
  std::printf("cpp_f32_finite_inf=%.1f\n",
              f32_finite_nonneg_or_one(std::numeric_limits<double>::infinity()));
  std::printf("cpp_floor_clamp_nan=%d\n",
              floor_clamp_i32(std::numeric_limits<double>::quiet_NaN()));
  std::printf("cpp_effective_inf_37=%lld\n", effective_total_xp(37, 1, &rinf));
  std::printf("cpp_effective_inf_0=%lld\n", effective_total_xp(0, 1, &rinf));
  Rule r15;
  r15.values[0x84] = 1.5;
  std::printf("cpp_effective_0x101_37=%lld\n", effective_total_xp(37, 0x101, &r15));
  const auto& rows = default_level_rows();
  std::printf("cpp_calc_0x101_xp30=%lld\n", calc_level_for_xp(30, 0x101, &rows, nullptr));
  const auto tab = get_cumulative_xp_table(&rows, 0x101, nullptr);
  std::printf("cpp_cum_0x101_n=%zu_second=%lld\n", tab.size(),
              tab.size() > 1 ? tab[1] : -1);
  PlayerState st;
  st.total_xp = 30;
  st.coin = 50;
  const auto pv = get_difficulty_preview(st, 0x101, &rows, nullptr);
  std::printf("cpp_preview_0x101_lvl_alc_hand=%lld,%lld,%lld\n", pv[0], pv[4], pv[7]);
  PlayerState st2;
  st2.alcohol_max = 10;
  st2.broadcast_flag = 0;
  apply_level_row(st2, rows[5], nullptr);
  std::printf("cpp_apply_row6_flag=%lld_events=%zu\n", st2.broadcast_flag,
              st2.events.size());
  PlayerState st3;
  st3.alcohol_max = 15;
  st3.coin = 300;
  add_battle_xp(st3, 150, &rows, nullptr);
  std::printf("cpp_add150_total=%lld_level=%lld_lp=%lld_flag=%lld_events=",
              st3.total_xp, st3.level, st3.lp, st3.broadcast_flag);
  for (const auto& ev : st3.events) {
    std::printf("[%s]", json_to_string(ev).c_str());
  }
  std::printf("\n");
  return 0;
}
