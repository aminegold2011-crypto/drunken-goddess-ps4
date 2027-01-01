// par04 agent-45 P04-D: independent boundary/edge harness for the p87 agent-43
// recovered Fam/level runtime state module. Expected values are derived from
// the recovered native semantics documented in p87_agent43_fam_level_state.h
// and the original cooked game_levels.json values (raw fam_alcohol_max /
// reroll overrides / table levels), not from the module's own code paths.
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "gameplay/p87_agent43_fam_level_state.h"

using namespace dg::gameplay::fam;
using namespace dg::gameplay::fam::p87_agent43;

static int g_checks = 0;
static int g_failures = 0;
static const char* g_group = "";

static void expect_i(const char* what, long long got, long long want) {
  ++g_checks;
  if (got != want) {
    ++g_failures;
    std::printf("FAIL [%s] %s: got=%lld want=%lld\n", g_group, what, got, want);
  }
}

static void expect_b(const char* what, bool got, bool want) {
  expect_i(what, got ? 1 : 0, want ? 1 : 0);
}

static void expect_s(const char* what, const std::string& got, const std::string& want) {
  ++g_checks;
  if (got != want) {
    ++g_failures;
    std::printf("FAIL [%s] %s: got=%s want=%s\n", g_group, what, got.c_str(), want.c_str());
  }
}

static void set_round0(const LevelRuntimeState& s) {
  (void)s;
}

int main() {
  const int I32MIN = std::numeric_limits<std::int32_t>::min();
  const int I32MAX = std::numeric_limits<std::int32_t>::max();

  // ---- group: level_data bounds ------------------------------------------
  g_group = "level_data";
  {
    LevelRuntimeState s;
    expect_b("default current level nonnull", get_current_game_level(s) != nullptr, true);
    expect_i("default current level index", get_current_game_level(s)->level_index, 1);
    s.manager_present = false;
    expect_b("no manager level1 null", get_level_data(s, 1) == nullptr, true);
    expect_b("no manager current null", get_current_game_level(s) == nullptr, true);
    s.manager_present = true;
    s.manager_level_count = 0;
    expect_b("count0 idx1 null", get_level_data(s, 1) == nullptr, true);
    expect_b("count0 idx0 null", get_level_data(s, 0) == nullptr, true);
    s.manager_level_count = 5;
    expect_b("idx INT_MIN null", get_level_data(s, I32MIN) == nullptr, true);
    expect_b("idx -1 null", get_level_data(s, -1) == nullptr, true);
    expect_b("idx 0 null", get_level_data(s, 0) == nullptr, true);
    expect_b("idx 1 valid", get_level_data(s, 1) != nullptr, true);
    expect_b("idx 5 valid", get_level_data(s, 5) != nullptr, true);
    expect_b("idx 6 null", get_level_data(s, 6) == nullptr, true);
    expect_b("idx INT_MAX null", get_level_data(s, I32MAX) == nullptr, true);
    s.manager_level_count = 3;
    expect_b("count3 idx4 null (cooked exists)", get_level_data(s, 4) == nullptr, true);
    s.manager_level_count = 10;
    expect_b("count10 idx6 null (no cooked)", get_level_data(s, 6) == nullptr, true);
    expect_b("count10 idx5 valid", get_level_data(s, 5) != nullptr, true);
  }

  // ---- group: round clamp / default round -------------------------------
  g_group = "round_clamp";
  {
    const RecoveredGameLevel* l1 = find_recovered_game_level(1);
    const RecoveredGameLevel* l5 = find_recovered_game_level(5);
    expect_b("l1 present", l1 != nullptr, true);
    expect_b("l5 present", l5 != nullptr, true);
    if (l1 && l5) {
      expect_i("l1 round count", static_cast<int>(l1->rounds.size()), 3);
      expect_i("l5 round count", static_cast<int>(l5->rounds.size()), 99);
      // L1 raw FamAlcoholMax = 6,12,18; base 10 (dossier default).
      struct { int req; int want; } l1cases[] = {
          {I32MIN, 18}, {-5, 6}, {-1, 6}, {0, 6}, {1, 6}, {2, 12},
          {3, 18}, {4, 18}, {I32MAX, 18},
      };
      for (const auto& c : l1cases) {
        char name[64];
        std::snprintf(name, sizeof(name), "l1 req=%d alcohol", c.req);
        expect_i(name, get_round_data(*l1, c.req).fam_alcohol_max, c.want);
        std::snprintf(name, sizeof(name), "l1 req=%d cost_base", c.req);
        expect_i(name, get_round_cost_base(*l1, c.req), 10);
      }
      // L5 base 50; last round index99 has override60, raw alcohol 258.
      expect_i("l5 first req0 alcohol", get_round_data(*l5, 0).fam_alcohol_max, 6);
      expect_i("l5 first req-1 alcohol", get_round_data(*l5, -1).fam_alcohol_max, 6);
      expect_i("l5 req99 alcohol", get_round_data(*l5, 99).fam_alcohol_max, 258);
      expect_i("l5 req100 clamp last alcohol", get_round_data(*l5, 100).fam_alcohol_max, 258);
      expect_i("l5 reqINTMIN wrap last alcohol", get_round_data(*l5, I32MIN).fam_alcohol_max, 258);
      expect_i("l5 reqINTMAX clamp last alcohol", get_round_data(*l5, I32MAX).fam_alcohol_max, 258);
      expect_i("l5 req1 base 50", get_round_cost_base(*l5, 1), 50);
      expect_i("l5 req10 base 50", get_round_cost_base(*l5, 10), 50);
      expect_i("l5 req11 override60", get_round_cost_base(*l5, 11), 60);
      expect_i("l5 req99 override60", get_round_cost_base(*l5, 99), 60);
      expect_i("l5 req100 clamp override60", get_round_cost_base(*l5, 100), 60);
    }
    RecoveredGameLevel empty;
    empty.name = "empty";
    empty.level_index = 999;
    empty.reroll_cost_base = 42;
    const RecoveredGameLevelRound& def = get_round_data(empty, 1);
    expect_i("empty default internal", def.internal_level, 0);
    expect_i("empty default table", def.fam_table_level, 0);
    expect_i("empty default alcohol", def.fam_alcohol_max, 10);
    expect_i("empty default override", def.reroll_cost_base_override, 0);
    expect_i("empty req INTMIN costbase", get_round_cost_base(empty, I32MIN), 42);
    expect_i("empty req INTMAX costbase", get_round_cost_base(empty, I32MAX), 42);
    empty.reroll_cost_base = -13;
    expect_i("empty negative base passthrough", get_round_cost_base(empty, 1), -13);
    RecoveredGameLevel one;
    one.level_index = 1;
    one.reroll_cost_base = 77;
    RecoveredGameLevelRound r;
    r.fam_alcohol_max = 5;
    one.rounds.push_back(r);
    expect_i("one round req INTMIN", get_round_data(one, I32MIN).fam_alcohol_max, 5);
    expect_i("one round req INTMAX", get_round_data(one, I32MAX).fam_alcohol_max, 5);
    expect_i("one round override0 base77", get_round_cost_base(one, 1), 77);
    one.rounds[0].reroll_cost_base_override = -5;
    expect_i("override -5 ignored base77", get_round_cost_base(one, 1), 77);
    one.rounds[0].reroll_cost_base_override = 1;
    expect_i("override 1 used", get_round_cost_base(one, 1), 1);
    one.rounds[0].reroll_cost_base_override = I32MAX;
    expect_i("override INTMAX used", get_round_cost_base(one, 1), I32MAX);
  }

  // ---- group: difficulty selection --------------------------------------
  g_group = "difficulty";
  {
    LevelRuntimeState s;
    s.manager_present = false;
    s.hard_flag = true;
    s.game_level_index = 5;
    s.manager_level_count = 5;
    expect_b("no manager hard false", select_active_difficulty(s).hard, false);
    expect_i("no manager default mult 1.0", static_cast<int>(select_active_difficulty(s).modifiers->fam_alcohol_max_multiplier * 100.0f), 100);
    s.manager_present = true;
    expect_b("last of 5 hard true", select_active_difficulty(s).hard, true);
    expect_i("hard mult 1.5", static_cast<int>(select_active_difficulty(s).modifiers->fam_alcohol_max_multiplier * 100.0f), 150);
    s.hard_flag = false;
    s.game_level_index = 4;
    expect_b("level4 count5 not hard", select_active_difficulty(s).hard, false);
    s.hard_flag = false;
    s.manager_level_count = 1;
    s.game_level_index = 1;
    expect_b("count1 index1 not hard", select_active_difficulty(s).hard, false);
    s.hard_flag = true;
    expect_b("hard_flag forces hard", select_active_difficulty(s).hard, true);
    s.hard_flag = false;
    s.manager_level_count = 0;
    s.game_level_index = 0;
    expect_b("count0 index0 not hard", select_active_difficulty(s).hard, false);
  }

  // ---- group: alcohol max -----------------------------------------------
  g_group = "alcohol_max";
  {
    LevelRuntimeState s;
    s.manager_present = false;
    expect_i("no manager fallback12", current_fam_alcohol_max(s), 12);
    s.manager_present = true;
    s.game_level_index = 0;
    expect_i("idx0 fallback12", current_fam_alcohol_max(s), 12);
    s.game_level_index = 6;
    expect_i("idx6 fallback12", current_fam_alcohol_max(s), 12);
    s.game_level_index = I32MIN;
    expect_i("idxINTMIN fallback12", current_fam_alcohol_max(s), 12);
    s.game_level_index = I32MAX;
    expect_i("idxINTMAX fallback12", current_fam_alcohol_max(s), 12);
    s.game_level_index = 1;
    s.round_index = 0;
    expect_i("L1 R1 natural 6", current_fam_alcohol_max(s), 6);
    s.round_index = 1;
    expect_i("L1 R2 natural 12", current_fam_alcohol_max(s), 12);
    s.round_index = 2;
    expect_i("L1 R3 natural 18", current_fam_alcohol_max(s), 18);
    s.round_index = 99;
    expect_i("L1 R100 clamps R3 18", current_fam_alcohol_max(s), 18);
    s.round_index = -1;
    expect_i("L1 round_index -1 -> R1 6", current_fam_alcohol_max(s), 6);
    s.round_index = 0;
    s.hard_flag = true;
    expect_i("L1 R1 hard 6*1.5=9", current_fam_alcohol_max(s), 9);
    s.round_index = 1;
    expect_i("L1 R2 hard 12*1.5=18", current_fam_alcohol_max(s), 18);
    s.round_index = 2;
    expect_i("L1 R3 hard 18*1.5=27", current_fam_alcohol_max(s), 27);
    // L5: level 5 is naturally hard (last of 5). raw R1..R4=6,7,8,9; R99=258.
    s.hard_flag = false;
    s.game_level_index = 5;
    s.round_index = 0;
    expect_i("L5 R1 hard 6*1.5=9", current_fam_alcohol_max(s), 9);
    s.round_index = 1;
    expect_i("L5 R2 hard tie 7*1.5=10.5 -> even 10", current_fam_alcohol_max(s), 10);
    s.round_index = 2;
    expect_i("L5 R3 hard 8*1.5=12", current_fam_alcohol_max(s), 12);
    s.round_index = 3;
    expect_i("L5 R4 hard 9*1.5 native double-RNE =>13", current_fam_alcohol_max(s), 13);
    s.round_index = 98;
    expect_i("L5 R99 hard 258*1.5=387", current_fam_alcohol_max(s), 387);
    s.round_index = -1;
    expect_i("L5 round_index -1 -> R1 9", current_fam_alcohol_max(s), 9);
    s.round_index = I32MAX;
    expect_i("L5 round_index INTMAX wraps -> R99 387", current_fam_alcohol_max(s), 387);
  }

  // ---- group: free reroll int32 wrap ------------------------------------
  g_group = "free_reroll";
  {
    LevelRuntimeState s;
    expect_i("zero", free_reroll_count(s), 0);
    s.free_reroll_base = -5; s.free_reroll_bonus = 2;
    expect_i("neg sum clamped0", free_reroll_count(s), 0);
    s.free_reroll_base = I32MAX; s.free_reroll_bonus = 1;
    expect_i("INTMAX+1 wraps negative ->0", free_reroll_count(s), 0);
    s.free_reroll_base = I32MAX; s.free_reroll_bonus = 0;
    expect_i("INTMAX exact", free_reroll_count(s), I32MAX);
    s.free_reroll_base = I32MIN; s.free_reroll_bonus = I32MIN;
    expect_i("INTMIN+INTMIN wraps 0", free_reroll_count(s), 0);
    s.free_reroll_base = 3; s.free_reroll_bonus = 4;
    expect_i("3+4=7", free_reroll_count(s), 7);
  }

  // ---- group: lookup boundaries -----------------------------------------
  g_group = "lookups";
  {
    expect_i("single null level", get_single_change_cost(nullptr, 1), -1);
    const CookedLevelCosts* l1 = find_cooked_level_costs(1);
    const CookedLevelCosts* l2 = find_cooked_level_costs(2);
    const CookedLevelCosts* l5 = find_cooked_level_costs(5);
    expect_b("costs l1 l2 l5 present", l1 && l2 && l5, true);
    expect_b("costs l0 null", find_cooked_level_costs(0) == nullptr, true);
    expect_b("costs l6 null", find_cooked_level_costs(6) == nullptr, true);
    expect_b("costs INTMIN null", find_cooked_level_costs(I32MIN) == nullptr, true);
    if (l1 && l2 && l5) {
      expect_i("single null table", get_single_change_cost(nullptr, 1), -1);
      expect_i("single item0 null", get_single_change_cost(l1, 0), -1);
      expect_i("single item absent", get_single_change_cost(l1, 2), -1);
      expect_i("single l1 item1=100", get_single_change_cost(l1, 1), 100);
      expect_i("single l1 item5=50", get_single_change_cost(l1, 5), 50);
      expect_i("combo null table", get_combo_change_cost(nullptr, 8, 9), -1);
      expect_i("combo item0", get_combo_change_cost(l2, 0, 9), -1);
      expect_i("combo l2 (8,9)=210", get_combo_change_cost(l2, 8, 9), 210);
      expect_i("combo l2 reversed (9,8)=-1", get_combo_change_cost(l2, 9, 8), -1);
      expect_i("combo l2 (1,19)=210", get_combo_change_cost(l2, 1, 19), 210);
      expect_i("combo l2 (8,0)=-1 partnerless", get_combo_change_cost(l2, 8, 0), -1);
      expect_i("combo l2 random pair (0,0)=-1", get_combo_change_cost(l2, 0, 0), -1);
      expect_i("combo l1 none", get_combo_change_cost(l1, 1, 5), -1);
      expect_i("combo l5 none", get_combo_change_cost(l5, 8, 9), -1);
    }
  }

  // ---- group: table level / resolve -------------------------------------
  g_group = "table_level";
  {
    LevelRuntimeState s;
    s.manager_present = false;
    s.game_level_index = 5;
    s.round_index = 98;
    s.end_round_one_based = 99;
    s.end_round_flag = true;
    expect_i("no manager table returns index5", get_fam_table_level(s), 5);
    expect_i("no manager resolve returns index5", resolve_current_fam_table_level(s), 5);
    s.manager_present = true;
    s.manager_level_count = 5;
    expect_i("last+endflag table4", get_fam_table_level(s), 4);
    expect_i("last+endflag resolve4", resolve_current_fam_table_level(s), 4);
    s.end_round_flag = false;
    expect_i("last round99 noflag table=round table3", get_fam_table_level(s), 3);
    expect_i("last round99 noflag resolve=table3 (end-round guard)", resolve_current_fam_table_level(s), 3);
    s.end_round_one_based = 100;
    s.table_level_threshold = 11;
    expect_i("L5 R99 internal12 > thr11 resolve4", resolve_current_fam_table_level(s), 4);
    s.table_level_threshold = 12;
    expect_i("L5 R99 internal12 > thr12 false -> table3", resolve_current_fam_table_level(s), 3);
    s.table_level_threshold = I32MAX;
    expect_i("L5 R99 thrINTMAX -> table3", resolve_current_fam_table_level(s), 3);
    s.table_level_threshold = -1;
    expect_i("L5 R99 thr-1 -> resolve4", resolve_current_fam_table_level(s), 4);
    // L5 round 9: InternalLevel=2, FamTableLevel=1.
    s.round_index = 8;
    s.end_round_one_based = 99;
    s.table_level_threshold = 1;
    expect_i("L5 R9 internal2 > thr1 resolve4", resolve_current_fam_table_level(s), 4);
    s.table_level_threshold = 2;
    expect_i("L5 R9 internal2 > thr2 false -> table1", resolve_current_fam_table_level(s), 1);
    // L5 round 8: InternalLevel=1 -> never promoted.
    s.round_index = 7;
    s.table_level_threshold = 0;
    expect_i("L5 R8 internal1 -> no promote table1", resolve_current_fam_table_level(s), 1);
    // L5 round 31: InternalLevel=4, FamTableLevel=2.
    s.round_index = 30;
    s.table_level_threshold = 3;
    expect_i("L5 R31 internal4>3 resolve4", resolve_current_fam_table_level(s), 4);
    expect_i("L5 R31 table2", get_fam_table_level(s), 2);
    // Non-last level with end flag never enters final branch.
    s.manager_level_count = 5;
    s.game_level_index = 2;
    s.round_index = 0;
    expect_i("L2 table=2", get_fam_table_level(s), 2);
    expect_i("L2 resolve=2", resolve_current_fam_table_level(s), 2);
    // manager_level_count=1: level1 is "last" but count<=1 guard.
    s.manager_level_count = 1;
    s.game_level_index = 1;
    s.round_index = 0;
    expect_i("count1 table guard returns1", get_fam_table_level(s), 1);
    expect_i("count1 resolve guard returns1", resolve_current_fam_table_level(s), 1);
  }

  // ---- group: reroll cost boundaries ------------------------------------
  g_group = "reroll";
  {
    LevelRuntimeState s;
    s.manager_present = false;
    RerollCostResult r = get_reroll_cost(s, 5);
    expect_i("no manager base10", r.base_cost, 10);
    expect_i("no manager first call cost0", r.cost, 0);
    expect_i("no manager epoch cache set", r.epoch_cache_after, 0);
    expect_i("no manager cached max set5", r.cached_max_after, 5);
    RerollCostResult r2 = get_reroll_cost(s, 7);
    expect_i("no manager second call delta2 base10 cost20", r2.cost, 20);
    expect_i("no manager cached max still5 (D1)", r2.cached_max_after, 5);
    // negative reroll count clamped to 0
    LevelRuntimeState s2;
    s2.reroll_epoch_cache = -1;
    RerollCostResult rn = get_reroll_cost(s2, -7);
    expect_i("negative count clamped0", rn.count, 0);
    expect_i("negative count cost0", rn.cost, 0);
    expect_i("negative count cached_max0", rn.cached_max_after, 0);
    // invalid level index fallback base10
    LevelRuntimeState s3;
    s3.game_level_index = 6;
    RerollCostResult ri = get_reroll_cost(s3, 1);
    expect_i("invalid level base10", ri.base_cost, 10);
    expect_i("invalid level cost0", ri.cost, 0);
    // epoch change resets baseline
    LevelRuntimeState s4;
    s4.game_level_index = 2; // base20, hard false
    s4.epoch = 5;
    s4.reroll_epoch_cache = 4;
    s4.reroll_cached_max = 100;
    RerollCostResult re = get_reroll_cost(s4, 3);
    expect_i("epoch mismatch base20", re.base_cost, 20);
    expect_i("epoch mismatch delta0", re.delta, 0);
    expect_i("epoch mismatch cost0", re.cost, 0);
    expect_i("epoch mismatch cache set3", re.cached_max_after, 3);
    expect_i("epoch cache=5", re.epoch_cache_after, 5);
    // same epoch count>=cached -> delta, cached unchanged
    RerollCostResult re2 = get_reroll_cost(s4, 5);
    expect_i("same epoch delta2", re2.delta, 2);
    expect_i("same epoch cost 2*20=40", re2.cost, 40);
    expect_i("same epoch cached stays3", re2.cached_max_after, 3);
    // free reroll subtracts effective count: base+bonus=1
    s4.free_reroll_base = 1;
    RerollCostResult re3 = get_reroll_cost(s4, 6);
    expect_i("free reroll delta3 eff2 cost40", re3.cost, 40);
    expect_i("free count1", re3.free_count, 1);
    expect_i("effective2", re3.effective_count, 2);
    // count below cached_max -> reset branch (delta0, cached=count)
    RerollCostResult re4 = get_reroll_cost(s4, 2);
    expect_i("count below cached resets cached=2", re4.cached_max_after, 2);
    expect_i("count below cached delta0", re4.delta, 0);
    expect_i("count below cached cost0", re4.cost, 0);
    // negative cached_max + epoch match + count0 -> delta positive wrap
    LevelRuntimeState s5;
    s5.game_level_index = 1; // base10
    s5.epoch = 1; s5.reroll_epoch_cache = 1; s5.reroll_cached_max = -5;
    RerollCostResult rw = get_reroll_cost(s5, 0);
    expect_i("negative cached delta 0-(-5)=5", rw.delta, 5);
    expect_i("negative cached cost 5*10=50", rw.cost, 50);
    expect_i("negative cached unchanged -5", rw.cached_max_after, -5);
    // int32 delta wrap: cached INT_MIN, count INT_MAX -> wrap -1 -> clamp 0
    s5.reroll_cached_max = I32MIN;
    RerollCostResult rwrap = get_reroll_cost(s5, I32MAX);
    expect_i("delta wrap clamps0", rwrap.delta, 0);
    expect_i("delta wrap cost0", rwrap.cost, 0);
    // price scale zero / half
    LevelRuntimeState s6;
    s6.game_level_index = 2; s6.epoch = 0; s6.reroll_epoch_cache = 0; s6.reroll_cached_max = 0;
    s6.price_scale = 0.0f;
    RerollCostResult rz = get_reroll_cost(s6, 3);
    expect_i("price_scale0 cost0", rz.cost, 0);
    LevelRuntimeState s7 = s6;
    s7.price_scale = 0.5f;
    RerollCostResult rh = get_reroll_cost(s7, 3);
    expect_i("price_scale0.5 cost30", rh.cost, 30);
    // hard flag does not change drink reroll multiplier (default 1.0)
    LevelRuntimeState s8;
    s8.game_level_index = 5; s8.hard_flag = false;
    RerollCostResult rhd = get_reroll_cost(s8, 2); // first call cost0
    rhd = get_reroll_cost(s8, 3); // delta1 base50
    expect_i("L5 hard natural base50 cost50", rhd.cost, 50);
    expect_i("L5 reroll multiplier 1.0", static_cast<int>(rhd.reroll_multiplier * 100.0f), 100);
  }

  // ---- group: rule change cost boundaries --------------------------------
  g_group = "rule_change";
  {
    LevelRuntimeState s;
    s.game_level_index = 1;
    s.selected_item_id = 5; // L1 item5 cost50
    s.change_epoch_cache = -1;
    s.change_count = 7;
    RuleChangeCostResult c = get_fam_rule_change_cost(s);
    expect_i("epoch mismatch resets count0", c.change_count_after, 0);
    expect_i("epoch stored", c.change_epoch_after, 0);
    expect_i("L1 item5 lookup50", c.cost, 50);
    expect_b("single lookup used", c.used_single_lookup, true);
    expect_b("base escalation false", c.used_base_escalation, false);
    expect_i("level index used1", c.level_index_used, 1);
    // unknown item -> base escalation (count0+1)*10=10
    s.selected_item_id = 2; // absent L1
    RuleChangeCostResult cb = get_fam_rule_change_cost(s);
    expect_b("missing item base escalation", cb.used_base_escalation, true);
    expect_i("base escalation cost10", cb.cost, 10);
    expect_i("escalation count1", cb.escalation_count, 1);
    expect_i("base cost10", cb.base_cost, 10);
    // change_count INT_MAX -> escalation wraps negative -> clamp0 cost0
    s.change_count = I32MAX;
    RuleChangeCostResult co = get_fam_rule_change_cost(s);
    expect_i("change_count INTMAX escalation wraps0", co.escalation_count, 0);
    expect_i("change_count INTMAX cost0", co.cost, 0);
    // change_count -2 -> escalation -1 -> clamp0 cost0
    s.change_count = -2;
    RuleChangeCostResult cn = get_fam_rule_change_cost(s);
    expect_i("change_count -2 escalation0", cn.escalation_count, 0);
    expect_i("change_count -2 cost0", cn.cost, 0);
    // no manager -> selection level null -> base fallback10, count+1
    LevelRuntimeState sm;
    sm.manager_present = false;
    sm.selected_item_id = 5;
    sm.change_count = 2;
    sm.change_epoch_cache = 0;
    RuleChangeCostResult cm = get_fam_rule_change_cost(sm);
    expect_i("no manager level used0", cm.level_index_used, 0);
    expect_b("no manager base escalation", cm.used_base_escalation, true);
    expect_i("no manager base10 escalation3 cost30", cm.cost, 30);
    // combo branch with cache INT_MIN (negative non -1 -> clamp0 cost0)
    LevelRuntimeState sc;
    sc.game_level_index = 2; // has combos
    sc.selected_is_combo = true;
    sc.selected_item_id = 8;
    sc.selected_partner_id = 9;
    sc.selected_combo_cost = I32MIN;
    sc.change_epoch_cache = 0;
    sc.change_count = 0;
    RuleChangeCostResult cc = get_fam_rule_change_cost(sc);
    expect_b("combo branch", cc.used_combo_branch, true);
    expect_b("combo cache INTMIN no lookup", cc.used_combo_lookup, false);
    expect_i("combo cache INTMIN lookup value", cc.lookup_cost, I32MIN);
    expect_i("combo cache INTMIN cost clamp0", cc.cost, 0);
    // combo branch enabled but selection level no combos -> falls into single lookup
    LevelRuntimeState s1;
    s1.game_level_index = 1; // no combos performs single lookup even if combo flag? Wait branch condition combo_or_partner && level_has_combos false -> else single branch lookup
    s1.selected_is_combo = true;
    s1.selected_item_id = 5;
    s1.selected_partner_id = 9;
    s1.change_epoch_cache = 0;
    s1.change_count = 0;
    RuleChangeCostResult c1 = get_fam_rule_change_cost(s1);
    expect_b("L1 combo flag no combos -> single lookup", c1.used_single_lookup, true);
    expect_i("L1 combo flag single cost50", c1.cost, 50);
    // combo miss on L2 -> base escalation (NOT single lookup) (D3)
    LevelRuntimeState s2;
    s2.game_level_index = 2;
    s2.selected_is_combo = true;
    s2.selected_item_id = 1; // single exists 100, but combo (1,5) absent
    s2.selected_partner_id = 5;
    s2.change_epoch_cache = 0;
    s2.change_count = 1;
    RuleChangeCostResult c2 = get_fam_rule_change_cost(s2);
    expect_b("L2 combo miss uses base", c2.used_base_escalation, true);
    expect_b("L2 combo miss no single lookup", c2.used_single_lookup, false);
    expect_i("L2 combo miss escalation2 base20 cost40", c2.cost, 40);
    // L5 table level resolution: round 31 table2; combo (8,9) on L2=210
    LevelRuntimeState s5;
    s5.game_level_index = 5;
    s5.round_index = 30; // round31 table2 internal4
    s5.table_level_threshold = 10;
    s5.selected_is_combo = true;
    s5.selected_item_id = 8;
    s5.selected_partner_id = 9;
    s5.change_epoch_cache = 0;
    s5.change_count = 0;
    RuleChangeCostResult c5 = get_fam_rule_change_cost(s5);
    expect_i("L5 R31 table2 level used2", c5.level_index_used, 2);
    expect_b("L5 table2 combo lookup", c5.used_combo_lookup, true);
    expect_i("L5 table2 combo cost210", c5.cost, 210);
    // L5 table2 combo miss -> base uses L5 round override60
    s5.selected_partner_id = 5;
    RuleChangeCostResult c5m = get_fam_rule_change_cost(s5);
    expect_b("L5 table2 combo miss base", c5m.used_base_escalation, true);
    expect_i("L5 table2 base uses override60", c5m.cost, 60);
    // pay coin clamping
    LevelRuntimeState sp;
    sp.game_level_index = 1;
    sp.change_epoch_cache = 0;
    sp.change_count = 0;
    sp.selected_item_id = 5; // cost50
    RuleChangePayment p1 = pay_fam_rule_change_cost(sp, 10);
    expect_i("pay cost50 coin10 negative coin allowed -40", p1.coin_after, -40);
    RuleChangePayment p1b = pay_fam_rule_change_cost(sp, I32MIN);
    expect_i("pay cost50 coin INTMIN underflow clamps INTMIN", p1b.coin_after, I32MIN);
    sp.change_count = 0;
    expect_i("pay increments change_count 1", p1.change_count_after, 1);
    LevelRuntimeState sp2 = sp;
    sp2.change_count = I32MAX;
    RuleChangePayment p2 = pay_fam_rule_change_cost(sp2, I32MAX);
    expect_i("pay change_count INTMAX+1 wraps INTMIN", p2.change_count_after, I32MIN);
    expect_i("pay coin INTMAX-50", p2.coin_after, I32MAX - 50);
    // cost0 (missing item on manager missing base?) zero lookup cost pay skips coin
    LevelRuntimeState sz;
    sz.manager_present = false;
    sz.selected_item_id = 5;
    RuleChangeCostResult cz = get_fam_rule_change_cost(sz);
    expect_i("no manager count0+1 base10 cost10", cz.cost, 10);
    // price scale 0 on single lookup -> cost0, pay leaves coin unchanged
    LevelRuntimeState sps;
    sps.game_level_index = 1; sps.selected_item_id = 5; sps.price_scale = 0.0f; sps.change_epoch_cache = 0;
    RuleChangePayment p3 = pay_fam_rule_change_cost(sps, 123);
    expect_i("price_scale0 cost0", p3.cost, 0);
    expect_i("price_scale0 coin unchanged123", p3.coin_after, 123);
    expect_i("price_scale0 count increments1", p3.change_count_after, 1);
  }

  // ---- group: HUD snapshot boundaries -----------------------------------
  g_group = "hud";
  {
    LevelRuntimeState s;
    s.manager_present = false;
    LevelHudSnapshot h = make_hud_snapshot(s, -3);
    expect_i("hud no manager round_count0", h.level_round_count, 0);
    expect_s("hud no manager name empty", h.level_name, "");
    expect_i("hud no manager alcohol12", h.fam_alcohol_max, 12);
    expect_i("hud no manager base10", h.reroll_cost_base, 10);
    expect_i("hud reroll preview 0", h.reroll_cost_preview, 0);
    expect_i("hud round_number1", h.round_number, 1);
    LevelRuntimeState s2;
    s2.game_level_index = 5;
    s2.round_index = 98;
    s2.end_round_one_based = 99;
    s2.end_round_flag = true;
    s2.table_level_threshold = 0;
    LevelHudSnapshot hfresh = make_hud_snapshot(s2, 2);
    expect_i("hud L5 R99 fresh epoch preview baseline 0", hfresh.reroll_cost_preview, 0);
    s2.reroll_epoch_cache = 0; s2.reroll_cached_max = 0;
    LevelHudSnapshot h2 = make_hud_snapshot(s2, 2);
    expect_i("hud L5 R99 round_count99", h2.level_round_count, 99);
    expect_s("hud L5 name", h2.level_name, "DA_GameLevel_05");
    expect_i("hud L5 R99 internal12", h2.internal_level, 12);
    expect_i("hud L5 R99 table4", h2.fam_table_level, 4);
    expect_i("hud L5 R99 resolved4", h2.resolved_fam_table_level, 4);
    expect_i("hud L5 R99 alcohol387", h2.fam_alcohol_max, 387);
    expect_i("hud L5 R99 hard true", h2.hard_modifiers_active ? 1 : 0, 1);
    expect_i("hud L5 R99 base override60", h2.reroll_cost_base, 60);
    expect_i("hud L5 R99 reroll preview 2*60=120", h2.reroll_cost_preview, 120);
    expect_i("hud L5 R99 round_number99", h2.round_number, 99);
    s2.round_index = I32MAX;
    LevelHudSnapshot h3 = make_hud_snapshot(s2, 0);
    expect_i("hud round_index INTMAX wraps round_number INTMIN", h3.round_number, I32MIN);
  }

  std::printf("boundary_summary checks=%d failures=%d\n", g_checks, g_failures);
  if (g_failures == 0) std::printf("P04-D boundary harness PASSED\n");
  return g_failures == 0 ? 0 : 1;
}
