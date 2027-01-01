// agent-33 p93: host driver for the 5 pre-fix parity mismatch cases (u10_can_advance[12..16]).
// Mirrors the exact fixture inputs (p16_agent6_search_parity.build_fixtures u10.can_advance[12..16]).
#include "gameplay/search_collection.h"
#include <cstdio>

using namespace dg::gameplay::search;

static NativeChallengeData make_data(int required_wins, bool two_opts) {
  NativeChallengeData d;
  d.max_level = 5;
  d.has_cur_level = false;
  d.cur_level = 0;
  NativeChallengeRecord rec;
  rec.enabled = true;
  rec.required_wins = required_wins;
  rec.has_skip_options = true;
  rec.skip_options.push_back(NativeSkipOption{5, 400});
  if (two_opts) rec.skip_options.push_back(NativeSkipOption{10, 800});
  d.records[5] = rec;
  return d;
}

int main() {
  struct Case { const char* id; int win; int req; bool two; int rounds; };
  const Case cases[] = {
      {"ca_win_intmax", 2147483647, 10, true, 5},
      {"ca_win_intmax_reqmax", 2147483647, 2147483647, false, 5},
      {"ca_win_intmax_minus1", 2147483646, 10, true, 5},
      {"ca_win_intmax_minus1_reqmax", 2147483646, 2147483647, false, 5},
      {"ca_win_intmax_minus5", 2147483642, 10, true, 5},
  };
  for (const auto& c : cases) {
    NativeChallengeData d = make_data(c.req, c.two);
    NativeChallengePlayer p;
    p.level = 5;
    p.win_count = c.win;
    p.coins = 1000;
    const bool r = native_can_advance_challenge(p, &d, c.rounds);
    std::printf("%s result=%s\n", c.id, r ? "true" : "false");
  }
  return 0;
}
