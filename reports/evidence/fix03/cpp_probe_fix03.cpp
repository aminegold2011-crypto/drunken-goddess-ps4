// fix03 C++ crosscheck probe for the recovered scoring runtime (M1-M6).
// Built out-of-tree against libdg_scoring.a + libdg_gameplay_data.a and run
// against the Unicorn-exe differential expectations (fix03_probe_results.json).
#include <cmath>
#include <cstdio>
#include <limits>

#include "gameplay/scoring_recovered.h"
#include "gameplay/scoring_vector_runner.h"

using namespace dg::gameplay::scoring::recovered;

static void print_events(const PlayerState& st) {
  std::printf("[");
  bool first = true;
  for (const auto& ev : st.events) {
    if (!first) std::printf(",");
    first = false;
    std::printf("%s", json_to_string(ev).c_str());
  }
  std::printf("]");
}

int main() {
  const double inf = std::numeric_limits<double>::infinity();
  const double nan = std::numeric_limits<double>::quiet_NaN();

  // ---- M1: effective_total_xp ----
  Rule rinf;
  rinf.values[0x84] = inf;
  Rule rnan;
  rnan.values[0x84] = nan;
  Rule rneginf;
  rneginf.values[0x84] = -inf;
  Rule rnegzero;
  rnegzero.values[0x84] = -0.0;
  Rule r15;
  r15.values[0x84] = 1.5;
  std::printf("M1_inf_37=%lld\n", effective_total_xp(37, 1, &rinf));
  std::printf("M1_inf_0=%lld\n", effective_total_xp(0, 1, &rinf));
  std::printf("M1_inf_neg5=%lld\n", effective_total_xp(-5, 1, &rinf));
  std::printf("M1_nan_37=%lld\n", effective_total_xp(37, 1, &rnan));
  std::printf("M1_neginf_37=%lld\n", effective_total_xp(37, 1, &rneginf));
  std::printf("M1_negzero_37=%lld\n", effective_total_xp(37, 1, &rnegzero));
  std::printf("M1_rule_null_37=%lld\n", effective_total_xp(37, 1, nullptr));
  std::printf("M1_diff0x101_37=%lld\n", effective_total_xp(37, 0x101, &r15));
  std::printf("M1_diff0x201_37=%lld\n", effective_total_xp(37, 0x201, &r15));
  std::printf("M1_diff0x100_37=%lld\n", effective_total_xp(37, 0x100, &r15));
  std::printf("M1_diff0x1ff_37=%lld\n", effective_total_xp(37, 0x1FF, &r15));

  // ---- M4: cumulative / calc_level / preview / difficulty ----
  const auto& rows = default_level_rows();
  std::printf("M4_calc_0x101_xp30=%lld\n", calc_level_for_xp(30, 0x101, &rows, nullptr));
  std::printf("M4_calc_0x100_xp30=%lld\n", calc_level_for_xp(30, 0x100, &rows, nullptr));
  std::printf("M4_calc_0x201_xp33=%lld\n", calc_level_for_xp(33, 0x201, &rows, nullptr));
  std::printf("M4_calc_0x1ff_xp30=%lld\n", calc_level_for_xp(30, 0x1FF, &rows, nullptr));
  const auto tab101 = get_cumulative_xp_table(&rows, 0x101, nullptr);
  const auto tab100 = get_cumulative_xp_table(&rows, 0x100, nullptr);
  std::printf("M4_cum_0x101_second=%lld_n=%zu\n", tab101.size() > 1 ? tab101[1] : -1, tab101.size());
  std::printf("M4_cum_0x100_second=%lld_n=%zu\n", tab100.size() > 1 ? tab100[1] : -1, tab100.size());
  PlayerState stpv;
  stpv.total_xp = 37;
  stpv.level = 1;
  stpv.coin = 50;
  const auto pv = get_difficulty_preview(stpv, 1, &rows, &rinf);
  std::printf("M4_preview_posinf_lvl_maxlvl_eff_coin_alc=%lld,%lld,%lld,%lld,%lld\n",
              pv[0], pv[1], pv[2], pv[3], pv[4]);
  PlayerState std101;
  std101.total_xp = 30;
  std101.coin = 50;
  const auto pv101 = get_difficulty_preview(std101, 0x101, &rows, nullptr);
  std::printf("M4_preview_0x101_lvl_alc_hand=%lld,%lld,%lld\n", pv101[0], pv101[1], pv101[7]);
  PlayerState stdsaved;
  stdsaved.difficulty = 0x101;
  stdsaved.current_game_level = 1;
  std::printf("M4_get_difficulty_saved0x101=%lld\n", get_difficulty(stdsaved, nullptr));

  // ---- M2: calc_cached_alcohol direct ----
  PlayerState sc;
  sc.alcohol_max = 10;
  sc.alcohol_max_base = 5;
  Rule rcap;
  rcap.values[0xF8] = 12;
  Rule rcapneg;
  rcapneg.values[0xF8] = -3;
  std::printf("M2_cached_base=%lld\n", calc_cached_alcohol(sc, nullptr));
  std::printf("M2_cached_progress=%lld\n", calc_cached_alcohol(sc, nullptr, 3, 4));
  std::printf("M2_cached_progress_neg=%lld\n", calc_cached_alcohol(sc, nullptr, -20, -1));
  std::printf("M2_cached_cap=%lld\n", calc_cached_alcohol(sc, &rcap));
  std::printf("M2_cached_cap_neg=%lld\n", calc_cached_alcohol(sc, &rcapneg));
  std::printf("M2_cached_progress_cap=%lld\n", calc_cached_alcohol(sc, &rcap, 3, 4));
  PlayerState so;
  so.alcohol_max = 2000000000;
  so.alcohol_max_base = 2000000000;
  std::printf("M2_cached_overflow=%lld\n", calc_cached_alcohol(so, nullptr));
  Rule ri32max;
  ri32max.values[0xF8] = 2147483647.0;
  std::printf("M2_cached_intmaxcap=%lld\n", calc_cached_alcohol(so, &ri32max));

  // ---- M2: apply_level_row matrix ----
  PlayerState a1;
  a1.alcohol_max = 10;
  a1.broadcast_flag = 0;
  a1.cached_alcohol_flag = 0;
  a1.cached_alcohol = 0;
  a1.alcohol_max_base = 3;
  apply_level_row(a1, rows[5], nullptr);
  std::printf("M2_apply_flag0_f1ec0: flag=%lld f1ec=%lld f1e8=%lld alc=%lld lp=%lld maxlp=%lld trick=%lld hand=%lld events=",
              a1.broadcast_flag, a1.cached_alcohol_flag, a1.cached_alcohol, a1.alcohol_max,
              a1.lp, a1.max_lp, a1.trick_count, a1.hand_limit);
  print_events(a1);
  std::printf("\n");

  PlayerState a2 = a1;
  a2.events.clear();
  a2.alcohol_max = 10;
  a2.broadcast_flag = 1;
  a2.cached_alcohol_flag = 0;
  a2.cached_alcohol = 23;
  a2.alcohol_max_base = 3;
  apply_level_row(a2, rows[5], nullptr);
  std::printf("M2_apply_flag1_f1ec0_same: flag=%lld f1e8=%lld events=", a2.broadcast_flag, a2.cached_alcohol);
  print_events(a2);
  std::printf("\n");

  PlayerState a3;
  a3.alcohol_max = 20;
  a3.broadcast_flag = 0;
  a3.cached_alcohol_flag = 1;
  a3.cached_alcohol = 7;
  apply_level_row(a3, rows[5], nullptr);
  std::printf("M2_apply_flag0_f1ec1_unchanged: flag=%lld f1e8=%lld events=", a3.broadcast_flag, a3.cached_alcohol);
  print_events(a3);
  std::printf("\n");

  PlayerState a4;
  a4.alcohol_max = 10;
  a4.broadcast_flag = 0;
  a4.cached_alcohol_flag = 1;
  a4.cached_alcohol = 7;
  apply_level_row(a4, rows[5], nullptr);
  std::printf("M2_apply_flag0_f1ec1_changed: flag=%lld alc=%lld events=", a4.broadcast_flag, a4.alcohol_max);
  print_events(a4);
  std::printf("\n");

  PlayerLevelRow syn;
  syn.alcohol_max = 150;
  syn.trick_count = 9;
  syn.hand_limit = -2;
  syn.lp = 5;
  syn.soul_capacity = 3;
  syn.soul_variety = 3;
  Rule r99;
  r99.values[0xF8] = 99;
  PlayerState a5;
  a5.alcohol_max = 0;
  a5.broadcast_flag = 1;
  a5.cached_alcohol_flag = 1;
  apply_level_row(a5, syn, &r99);
  std::printf("M2_apply_synthetic_caps: alc=%lld trick=%lld hand=%lld lp=%lld maxlp=%lld soulcap=%lld soulvar=%lld\n",
              a5.alcohol_max, a5.trick_count, a5.hand_limit, a5.lp, a5.max_lp,
              a5.soul_capacity, a5.soul_variety);

  PlayerLevelRow synneg;
  synneg.alcohol_max = -5;
  synneg.trick_count = -2;
  synneg.hand_limit = -3;
  synneg.lp = -1;
  synneg.soul_capacity = -4;
  synneg.soul_variety = -5;
  PlayerState a6;
  a6.alcohol_max = 10;
  a6.broadcast_flag = 0;
  a6.cached_alcohol_flag = 1;
  apply_level_row(a6, synneg, nullptr);
  std::printf("M2_apply_negative_fields: alc=%lld trick=%lld hand=%lld lp=%lld maxlp=%lld soulcap=%lld soulvar=%lld\n",
              a6.alcohol_max, a6.trick_count, a6.hand_limit, a6.lp, a6.max_lp,
              a6.soul_capacity, a6.soul_variety);

  // ---- M3: add_battle_xp event order ----
  PlayerState b1;
  b1.level = 1;
  b1.total_xp = 0;
  b1.coin = 300;
  b1.alcohol_max = 15;
  b1.broadcast_flag = 0;
  b1.cached_alcohol_flag = 0;
  b1.cached_alcohol = 0;
  b1.alcohol_max_base = 0;
  auto br1 = add_battle_xp(b1, 50, &rows, nullptr);
  std::printf("M3_xp50_flag0_f1ec0: total=%lld level=%lld lp=%lld maxlp=%lld alc=%lld f1e8=%lld eff=%lld leveled=%d events=",
              b1.total_xp, b1.level, b1.lp, b1.max_lp, b1.alcohol_max, b1.cached_alcohol,
              br1.effective_xp, br1.leveled_up ? 1 : 0);
  print_events(b1);
  std::printf("\n");

  PlayerState b2;
  b2.level = 1;
  b2.total_xp = 0;
  b2.coin = 300;
  b2.alcohol_max = 15;
  b2.broadcast_flag = 0;
  b2.cached_alcohol_flag = 0;
  b2.cached_alcohol = 0;
  add_battle_xp(b2, 150, &rows, nullptr);
  std::printf("M3_xp150_flag0_f1ec0: total=%lld level=%lld lp=%lld maxlp=%lld alc=%lld events=",
              b2.total_xp, b2.level, b2.lp, b2.max_lp, b2.alcohol_max);
  print_events(b2);
  std::printf("\n");

  PlayerState b3;
  b3.level = 1;
  b3.total_xp = 10;
  b3.coin = 300;
  b3.run_alcohol_consumed = 8;
  b3.broadcast_flag = 0;
  b3.cached_alcohol_flag = 1;
  add_battle_xp(b3, 0, &rows, nullptr);
  std::printf("M3_early_amount0_run8: run=%lld flag=%lld events=", b3.run_alcohol_consumed, b3.broadcast_flag);
  print_events(b3);
  std::printf("\n");

  PlayerState b4;
  b4.level = 1;
  b4.total_xp = 37;
  b4.coin = 300;
  b4.difficulty = 1;
  b4.broadcast_flag = 0;
  b4.cached_alcohol_flag = 1;
  auto br4 = add_battle_xp(b4, 10, &rows, &rinf);
  std::printf("M3_posinf_hard: total=%lld eff=%lld level=%lld events=",
              b4.total_xp, br4.effective_xp, b4.level);
  print_events(b4);
  std::printf("\n");

  PlayerState b5;
  b5.level = 1;
  b5.total_xp = 0;
  b5.coin = 300;
  b5.alcohol_max = 15;
  b5.difficulty = 0x101;
  b5.broadcast_flag = 0;
  b5.cached_alcohol_flag = 1;
  add_battle_xp(b5, 30, &rows, nullptr);
  std::printf("M3_difficulty_0x101_xp30: total=%lld level=%lld events=",
              b5.total_xp, b5.level);
  print_events(b5);
  std::printf("\n");

  PlayerState b6;
  b6.level = 1;
  b6.total_xp = 0;
  b6.coin = 300;
  b6.alcohol_max = 15;
  b6.broadcast_flag = 1;
  b6.cached_alcohol_flag = 0;
  b6.cached_alcohol = 0;
  b6.alcohol_max_base = 5;
  add_battle_xp(b6, 50, &rows, nullptr);
  std::printf("M3_xp50_flag1_f1ec0_base5: f1e8=%lld events=", b6.cached_alcohol);
  print_events(b6);
  std::printf("\n");

  // ---- M5: COIN_ZERO payload value = 1 (0x144e128c6 mov r8d,1) ----
  PlayerState c1;
  c1.coin = 50;
  c1.broadcast_flag = 1;
  add_coin(c1, -50, nullptr);
  std::printf("M5_add_50_to_0_flag1: coin=%lld flag=%lld events=", c1.coin,
              c1.broadcast_flag);
  print_events(c1);
  std::printf("\n");

  PlayerState c2;
  c2.coin = 100;
  c2.broadcast_flag = 0;
  add_coin(c2, -100, nullptr, false);
  std::printf("M5_add_100_to_0_gain_false_flag0: coin=%lld flag=%lld events=",
              c2.coin, c2.broadcast_flag);
  print_events(c2);
  std::printf("\n");

  PlayerState c3;
  c3.coin = 300;
  c3.broadcast_flag = 1;
  set_coin(c3, 0, nullptr);
  std::printf("M5_set_300_to_0_flag1: coin=%lld events=", c3.coin);
  print_events(c3);
  std::printf("\n");

  // ---- M6: is_special low-byte gate (0x144deceb6 cmp byte ptr [rsi+0x48],0) ----
  auto deck_case = [](long long special, const char* label) {
    JsonValue::Array comps;
    JsonValue::Object plain;
    plain["alcohol"] = JsonValue::make_number(10);
    comps.push_back(JsonValue::make_object(plain));
    JsonValue::Object sp;
    sp["alcohol"] = JsonValue::make_number(20);
    sp["is_special"] = JsonValue::make_number(static_cast<double>(special));
    comps.push_back(JsonValue::make_object(sp));
    const DrinkDeckBonus d =
        calc_drink_deck_bonus(JsonValue::make_array(comps));
    std::printf("M6_deck_%s: sum=%lld special=%lld same=%lld bonus=%lld\n",
                label, d.sum_alcohol, d.special_count, d.same_alcohol_count,
                d.bonus);
  };
  deck_case(0, "raw0");
  deck_case(1, "raw1");
  deck_case(256, "raw256_byte0");
  deck_case(257, "raw257_byte1");
  deck_case(512, "raw512_byte0");
  deck_case(-1, "rawneg1_byte255");
  deck_case(65537, "raw65537_byte1");

  return 0;
}
