#include "search_collection.h"
#include <cstdio>
#include <climits>
using namespace dg::gameplay::search;
static NativeChallengeData make_data(int required_wins) {
  NativeChallengeData d; d.max_level = 2; d.has_cur_level = false;
  NativeChallengeRecord r; r.enabled = true; r.required_wins = required_wins;
  r.has_skip_options = true; r.skip_options.push_back({2, 0});
  d.records[2] = r; return d;
}
int main(){
  NativeChallengeData d = make_data(10);
  struct V { const char* name; int win; int rounds; int req; int coins; } vs[] = {
    {"normal_win0_r2_req10", 0, 2, 10, 0},
    {"overflow_sum_win2147483646_r2_req10", INT_MAX-1, 2, 10, 0},
    {"overflow_sum_win2147483640_r2_req10", 2147483640, 2, 10, 0},
    {"normal_win8_r2_req10", 8, 2, 10, 0},
  };
  for (auto &v : vs) {
    NativeChallengeData dd = make_data(v.req);
    NativeChallengePlayer p; p.level=2; p.win_count=v.win; p.coins=v.coins;
    bool cpp = native_can_advance_challenge(p, &dd, v.rounds);
    // native exe semantics (0x144e08212..0x144e0823f): 32-bit wrap win+1, signed check, 64-bit sum
    unsigned int w1 = (unsigned int)v.win + 1u; int w1s; memcpy(&w1s,&w1,4);
    bool nat = true;
    if (w1s < 1) nat = false;
    if (v.rounds <= 0) nat = false;
    if (v.coins < 0) nat = false;
    if (v.req <= 0) nat = false;
    long long sum = (long long)w1s + (long long)v.rounds;
    if (sum > (long long)v.req) nat = false;
    printf("%s cpp=%d native=%d %s\n", v.name, cpp?1:0, nat?1:0, (cpp==nat)?"MATCH":"MISMATCH");
  }
  return 0;
}
