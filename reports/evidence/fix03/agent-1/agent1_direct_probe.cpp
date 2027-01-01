// agent-1 independent direct C++ API probe for reopened fix03 corrections.
// Built out-of-tree against libdg_scoring.a + libdg_gameplay_data.a from the
// candidate worktree at agent-37/fix03 8a4bf131. Checks the C++ runtime
// directly (not via the vector runner) for:
//   * real _finite gate semantics in f32_finite_nonneg_or_one / effective_total_xp
//   * uint8 difficulty masking
//   * M5 COIN_ZERO payload value == 1
//   * M6 is_special low-byte gate
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>

#include "gameplay/scoring_recovered.h"
#include "gameplay/scoring_vector_runner.h"

using namespace dg::gameplay::scoring::recovered;

static int g_fail = 0;
static int g_checks = 0;

static void check_int(const char* name, long long got, long long want) {
  ++g_checks;
  const bool ok = got == want;
  if (!ok) ++g_fail;
  std::printf("%s %s got=%lld want=%lld\n", ok ? "PASS" : "FAIL", name, got, want);
}

static void check_bits(const char* name, double got, double want) {
  ++g_checks;
  float gf = static_cast<float>(got);
  float wf = static_cast<float>(want);
  unsigned gb = 0, wb = 0;
  std::memcpy(&gb, &gf, 4);
  std::memcpy(&wb, &wf, 4);
  const bool ok = gb == wb;
  if (!ok) ++g_fail;
  std::printf("%s %s got_bits=%08x want_bits=%08x\n", ok ? "PASS" : "FAIL", name, gb, wb);
}

static const char* event_value_str(const PlayerState& st, const char* name, long long* value) {
  for (const auto& ev : st.events) {
    const JsonValue* nm = ev.find("name");
    (void)nm;
  }
  return nullptr;
}

int main() {
  const double inf = std::numeric_limits<double>::infinity();
  const double nan = std::numeric_limits<double>::quiet_NaN();
  const double fltmax = std::numeric_limits<float>::max();
  const double denorm = static_cast<double>(std::numeric_limits<float>::denorm_min());

  // ---- 1. f32 gate ----
  check_bits("gate_posinf", f32_finite_nonneg_or_one(inf), 1.0);
  check_bits("gate_neginf", f32_finite_nonneg_or_one(-inf), 1.0);
  check_bits("gate_nan", f32_finite_nonneg_or_one(nan), 1.0);
  check_bits("gate_negzero", f32_finite_nonneg_or_one(-0.0), -0.0);
  check_bits("gate_poszero", f32_finite_nonneg_or_one(0.0), 0.0);
  check_bits("gate_1p5", f32_finite_nonneg_or_one(1.5), 1.5);
  check_bits("gate_neg2", f32_finite_nonneg_or_one(-2.0), 1.0);
  check_bits("gate_fltmax", f32_finite_nonneg_or_one(fltmax), fltmax);
  check_bits("gate_denorm", f32_finite_nonneg_or_one(denorm), denorm);

  // ---- 2. effective_total_xp _finite + uint8 difficulty ----
  struct MultCase { const char* name; double m; long long want37; };
  const MultCase mcases[] = {
      {"inf", inf, 37}, {"nan", nan, 37}, {"neginf", -inf, 37},
      {"negzero", -0.0, 0}, {"zero", 0.0, 0}, {"1p5", 1.5, 55},
      {"neg2", -2.0, 37}, {"one", 1.0, 37},
  };
  for (const auto& mc : mcases) {
    Rule r;
    r.values[0x84] = mc.m;
    std::string n = std::string("eff37_hard_") + mc.name;
    check_int(n.c_str(), effective_total_xp(37, 1, &r), mc.want37);
    std::string n0 = std::string("eff0_hard_") + mc.name;
    check_int(n0.c_str(), effective_total_xp(0, 1, &r), 0);
    std::string nn = std::string("effneg5_hard_") + mc.name;
    check_int(nn.c_str(), effective_total_xp(-5, 1, &r), 0);
  }
  {
    Rule r15;
    r15.values[0x84] = 1.5;
    check_int("eff37_diff0x101_hard", effective_total_xp(37, 0x101, &r15), 55);
    check_int("eff37_diff0xFFFFFF01_hard", effective_total_xp(37, 0xFFFFFF01LL, &r15), 55);
    check_int("eff37_diff0x201_hard", effective_total_xp(37, 0x201, &r15), 55);
    check_int("eff37_diff0x100_normal", effective_total_xp(37, 0x100, &r15), 37);
    check_int("eff37_diff0x1ff_normal", effective_total_xp(37, 0x1FF, &r15), 37);
    check_int("eff37_rule_null", effective_total_xp(37, 1, nullptr), 37);
    Rule rhuge;
    rhuge.values[0x84] = fltmax;
    check_int("eff37_fltmax_cap", effective_total_xp(37, 1, &rhuge), 2147483647LL);
  }

  // ---- 3. M5 COIN_ZERO payload ----
  {
    PlayerState s;
    s.coin = 100;
    s.broadcast_flag = 0;
    add_coin(s, -100, nullptr, true);
    std::string evs = "[";
    bool first = true;
    for (const auto& ev : s.events) {
      if (!first) evs += ",";
      first = false;
      evs += json_to_string(ev);
    }
    evs += "]";
    std::printf("INFO m5_add_coin coin=%lld flag=%lld events=%s\n", s.coin, s.broadcast_flag, evs.c_str());
    check_int("m5_add_coin_moves_to_zero", s.coin, 0);
    check_int("m5_add_coin_event_count", static_cast<long long>(s.events.size()), 3);
    long long found_value = -1;
    bool found_zero_coin_ev = false;
    for (const auto& ev : s.events) {
      // event format from vector runner: {"name":..., "payload":...}
      std::string txt = json_to_string(ev);
      if (txt.find("COIN_ZERO") != std::string::npos) {
        found_zero_coin_ev = true;
        size_t p = txt.find("\"value\":");
        if (p == std::string::npos) p = txt.find("\"value\" : ");
        if (p != std::string::npos) {
          size_t q = txt.find_first_of("-0123456789", p);
          if (q != std::string::npos) found_value = std::stoll(txt.substr(q));
        }
      }
    }
    ++g_checks;
    if (!(found_zero_coin_ev && found_value == 1)) ++g_fail;
    std::printf("%s m5_coin_zero_event_value got=%lld want=1 found_event=%d\n",
                (found_zero_coin_ev && found_value == 1) ? "PASS" : "FAIL",
                found_value, found_zero_coin_ev ? 1 : 0);
  }
  {
    PlayerState s;
    s.coin = 50;
    s.broadcast_flag = 1;
    add_coin(s, 0, nullptr, true);
    check_int("m5_noop_coin_unchanged", s.coin, 50);
    check_int("m5_noop_no_events", static_cast<long long>(s.events.size()), 0);
  }
  {
    PlayerState s;
    s.coin = 300;
    s.broadcast_flag = 1;
    set_coin(s, 0, nullptr);
    std::string txt;
    for (const auto& ev : s.events) txt += json_to_string(ev) + ";";
    check_int("m5_set_coin_to_zero", s.coin, 0);
    check_int("m5_set_coin_value1", txt.find("\"value\":1") != std::string::npos ? 1 : 0, 1);
  }

  // ---- 4. M6 deck is_special low byte ----
  struct SpecCase { long long raw; long long special; };
  const SpecCase scases[] = {
      {0, 0}, {1, 1}, {255, 1}, {256, 0}, {257, 1}, {512, 0},
      {65536, 0}, {65537, 1}, {-1, 1}, {0x1000000LL, 0}, {0x1000001LL, 1},
  };
  for (const auto& sc : scases) {
    JsonValue::Array comps;
    JsonValue::Object plain;
    plain["alcohol"] = JsonValue::make_number(10);
    comps.push_back(JsonValue::make_object(plain));
    JsonValue::Object sp;
    sp["alcohol"] = JsonValue::make_number(20);
    sp["is_special"] = JsonValue::make_number(static_cast<double>(sc.raw));
    comps.push_back(JsonValue::make_object(sp));
    const DrinkDeckBonus d = calc_drink_deck_bonus(JsonValue::make_array(comps));
    std::string n = "deck_special_raw_" + std::to_string(sc.raw);
    check_int((n + "_count").c_str(), d.special_count, sc.special);
    check_int((n + "_bonus").c_str(), d.bonus, 30 + 5 * sc.special);
  }

  std::printf("SUMMARY checks=%d failed=%d\n", g_checks, g_fail);
  return g_fail == 0 ? 0 : 1;
}
