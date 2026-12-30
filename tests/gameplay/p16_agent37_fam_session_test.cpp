// p16 agent-37: recovered-Fam session follow-up adapter tests.
//
// Exercises src/gameplay/p16_agent37_fam_session.{h,cpp} directly, checks
// equivalence with the legacy bar:: helpers it replaces, and covers the live
// default-session call sites in main_game_session.cpp (Cheer gauge/Femme's
// Blessing, PlayDrinkToBoard/CustomDeck reroll spend).
#include <cstddef>
#include <limits>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "gameplay/bar_rules.h"
#include "gameplay/fam_skill_runtime.h"
#include "gameplay/main_game_session.h"
#include "gameplay/p16_agent37_fam_session.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace fam = dg::gameplay::fam;
namespace bar = dg::gameplay::bar;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;
namespace fam_a37 = dg::gameplay::session::p16_agent37;

namespace {

bool is_enabled_rule(int rule_id) {
    return rule_id == 1 || rule_id == 2 || rule_id == 3 || rule_id == 4 ||
           rule_id == 6 || rule_id == 7 || rule_id == 8 || rule_id == 9 ||
           rule_id == 11 || rule_id == 12 || rule_id == 13 || rule_id == 14 ||
           rule_id == 15 || rule_id == 17 || rule_id == 18 || rule_id == 19;
}

}  // namespace

DG_TEST(p16_agent37_rule_predicates) {
    for (int rule_id = 0; rule_id <= 20; ++rule_id) {
        DG_CHECK_EQ(fam_a37::fam_session_rule_enabled(rule_id),
                    is_enabled_rule(rule_id));
        DG_CHECK_EQ(fam_a37::fam_session_rule_doubles_gauge_progress(rule_id),
                    rule_id == 1);
        // Recovered MultiplyGlassAlcohol EventMagnitude: 0001 -> 2, 0002 -> 3.
        DG_CHECK_EQ(fam_a37::fam_session_rule_gauge_multiplier(rule_id),
                    rule_id == 1 ? 2 : (rule_id == 2 ? 3 : 1));
        DG_CHECK_EQ(fam_a37::fam_session_rule_forces_next_turn(rule_id),
                    rule_id == 2);
        DG_CHECK_EQ(fam_a37::fam_session_rule_is_femme_blessing(rule_id),
                    rule_id == 17);
    }
    // Disabled shipped items (5, 10, 16) can never be active.
    for (int rule_id : {5, 10, 16}) {
        DG_CHECK(!fam_a37::fam_session_rule_enabled(rule_id));
    }
    DG_CHECK(!fam_a37::fam_session_rule_enabled(999));
    DG_CHECK(!fam_a37::fam_session_rule_enabled(-1));
    DG_CHECK(!fam_a37::fam_session_rule_doubles_gauge_progress(5));
    DG_CHECK_EQ(fam_a37::fam_session_rule_gauge_multiplier(5), 1);
    DG_CHECK_EQ(fam_a37::fam_session_rule_gauge_multiplier(10), 1);
    DG_CHECK_EQ(fam_a37::fam_session_rule_gauge_multiplier(16), 1);
    DG_CHECK_EQ(fam_a37::fam_session_rule_gauge_multiplier(999), 1);
    DG_CHECK_EQ(fam_a37::fam_session_rule_gauge_multiplier(-1), 1);
    DG_CHECK(!fam_a37::fam_session_rule_forces_next_turn(5));
    DG_CHECK(!fam_a37::fam_session_rule_is_femme_blessing(16));
}

DG_TEST(p16_agent37_gauge_unit_vectors) {
    // Default threshold 3 (0x144df1660), +1 glass for rule 0.
    fam_a37::FamGaugeStepResult g = fam_a37::advance_fam_session_gauge(0, 1, 0);
    DG_CHECK_EQ(g.progress_after, 1);
    DG_CHECK(!g.trigger_due);
    DG_CHECK(!g.forced_next_turn);
    DG_CHECK_EQ(g.step_multiplier, 1);
    DG_CHECK_EQ(g.gauge_field_after, 1);
    DG_CHECK_EQ(g.overflow_after, 0);

    g = fam_a37::advance_fam_session_gauge(1, 1, 0);
    DG_CHECK_EQ(g.progress_after, 2);
    DG_CHECK(!g.trigger_due);
    DG_CHECK_EQ(g.gauge_field_after, 2);
    DG_CHECK_EQ(g.overflow_after, 0);

    g = fam_a37::advance_fam_session_gauge(2, 1, 0);
    DG_CHECK_EQ(g.progress_after, 0);
    DG_CHECK(g.trigger_due);
    DG_CHECK(!g.forced_next_turn);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 0);

    // Rule 0001 doubles progress: 0 + 2 = 2; 1 + 2 = 3 (carry 0); 2 + 2 = 4
    // (carry 1).
    g = fam_a37::advance_fam_session_gauge(0, 1, 1);
    DG_CHECK_EQ(g.progress_after, 2);
    DG_CHECK(!g.trigger_due);
    DG_CHECK_EQ(g.step_multiplier, 2);
    DG_CHECK_EQ(g.gauge_field_after, 2);
    DG_CHECK_EQ(g.overflow_after, 0);

    g = fam_a37::advance_fam_session_gauge(1, 1, 1);
    DG_CHECK_EQ(g.progress_after, 0);
    DG_CHECK(g.trigger_due);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 0);

    g = fam_a37::advance_fam_session_gauge(2, 1, 1);
    DG_CHECK_EQ(g.progress_after, 1);
    DG_CHECK(g.trigger_due);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 1);

    // Rule 0002 ships MultiplyGlassAlcohol 3.0 -> gauge step x3 (0x144dd4630
    // installs +0x638=3; 0x144df2fa0 scales non-null drinks by it) and forces
    // the next turn. 1 + 3 = 4 -> trigger, carry 1; 2 + 3 = 5 -> carry 2;
    // 0 + 3 = 3 -> trigger, carry 0.
    g = fam_a37::advance_fam_session_gauge(0, 1, 2);
    DG_CHECK_EQ(g.progress_after, 0);
    DG_CHECK(g.trigger_due);
    DG_CHECK(g.forced_next_turn);
    DG_CHECK_EQ(g.step_multiplier, 3);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 0);
    g = fam_a37::advance_fam_session_gauge(1, 1, 2);
    DG_CHECK_EQ(g.progress_after, 1);
    DG_CHECK(g.trigger_due);
    DG_CHECK(g.forced_next_turn);
    DG_CHECK_EQ(g.step_multiplier, 3);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 1);
    g = fam_a37::advance_fam_session_gauge(2, 1, 2);
    DG_CHECK_EQ(g.progress_after, 2);
    DG_CHECK(g.trigger_due);
    DG_CHECK(g.forced_next_turn);
    DG_CHECK_EQ(g.step_multiplier, 3);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 2);

    // Zero/negative glasses and negative persisted progress clamp.
    g = fam_a37::advance_fam_session_gauge(2, 0, 0);
    DG_CHECK_EQ(g.progress_after, 2);
    DG_CHECK(!g.trigger_due);
    g = fam_a37::advance_fam_session_gauge(2, -3, 2);
    DG_CHECK_EQ(g.progress_after, 2);
    DG_CHECK(!g.trigger_due);
    DG_CHECK(g.forced_next_turn);
    g = fam_a37::advance_fam_session_gauge(-5, 1, 0);
    DG_CHECK_EQ(g.progress_after, 1);
    DG_CHECK(!g.trigger_due);

    // Out-of-range persisted values split into gauge+overflow so the result
    // still matches the legacy carry formula: 3+1=4->carry1, 4+0->carry1.
    g = fam_a37::advance_fam_session_gauge(3, 1, 0);
    DG_CHECK_EQ(g.progress_after, 1);
    DG_CHECK(g.trigger_due);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 1);
    g = fam_a37::advance_fam_session_gauge(4, 0, 0);
    DG_CHECK_EQ(g.progress_after, 1);
    DG_CHECK(g.trigger_due);
    DG_CHECK_EQ(g.gauge_field_after, 3);
    DG_CHECK_EQ(g.overflow_after, 1);
}

DG_TEST(p16_agent37_gauge_hook_reference_and_override) {
    int calls = 0;
    int seen_before = -1;
    int seen_glasses = -1;
    int seen_rule = -1;
    int seen_ref_progress = -1;
    bool seen_ref_trigger = false;
    const fam_a37::FamGaugeHook hook =
        [&](int progress_before, int glasses, int rule_id,
            const fam_a37::FamGaugeReference& reference) {
            ++calls;
            seen_before = progress_before;
            seen_glasses = glasses;
            seen_rule = rule_id;
            seen_ref_progress = reference.progress_after;
            seen_ref_trigger = reference.trigger_due;
            return fam_a37::FamGaugeReference{9, false};
        };

    fam_a37::FamGaugeStepResult g =
        fam_a37::advance_fam_session_gauge(2, 1, 1, hook);
    DG_CHECK_EQ(calls, 1);
    DG_CHECK_EQ(seen_before, 2);
    DG_CHECK_EQ(seen_glasses, 1);  // raw glasses, not doubled
    DG_CHECK_EQ(seen_rule, 1);
    DG_CHECK_EQ(seen_ref_progress, 1);  // raw 4 -> carry 1, trigger due
    DG_CHECK(seen_ref_trigger);
    DG_CHECK_EQ(g.progress_after, 9);
    DG_CHECK(!g.trigger_due);
    DG_CHECK(!g.forced_next_turn);
    DG_CHECK_EQ(g.step_multiplier, 2);

    calls = 0;
    const fam_a37::FamGaugeHook hook2 =
        [&](int, int, int, const fam_a37::FamGaugeReference&) {
            ++calls;
            return fam_a37::FamGaugeReference{7, true};
        };
    g = fam_a37::advance_fam_session_gauge(0, 1, 2, hook2);
    DG_CHECK_EQ(calls, 1);
    DG_CHECK_EQ(g.progress_after, 7);
    DG_CHECK(g.trigger_due);
    DG_CHECK(g.forced_next_turn);  // rule policy still applied
}

DG_TEST(p16_agent37_spend_cost_vectors) {
    DG_CHECK_EQ(fam_a37::fam_session_rule_coin_multiplier(0), 1);
    DG_CHECK_EQ(fam_a37::fam_session_rule_coin_multiplier(1), 2);
    DG_CHECK_EQ(fam_a37::fam_session_rule_coin_multiplier(2), 3);
    for (int rule_id : {3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16,
                        17, 18, 19, 20, 999}) {
        DG_CHECK_EQ(fam_a37::fam_session_rule_coin_multiplier(rule_id), 1);
    }

    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 0), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 1), 20);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 2), 30);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 3), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 5), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 10), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 16), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 17), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(10, 999), 10);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(20, 1), 40);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(20, 2), 60);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(25, 1), 50);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(0, 1), 0);
    // CostScaler clamps negative values to 0 and overflow to INT32_MAX.
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(-5, 1), 0);
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(std::numeric_limits<int>::max(), 0),
                std::numeric_limits<int>::max());
    DG_CHECK_EQ(fam_a37::fam_session_spend_cost(std::numeric_limits<int>::max(), 2),
                std::numeric_limits<int>::max());
}

DG_TEST(p16_agent37_femme_blessing_vectors) {
    // Rule 0017, probe 0x144dd55f0: trigger iff player_abv <= fam_abv.
    fam_a37::FemmeBlessingOutcome o =
        fam_a37::evaluate_fam_session_femme_blessing(17, 1, 1, 14);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 4);
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 1, 9, 14);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 4);
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 9, 1, 14);
    DG_CHECK(!o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 14);
    // Tie inclusive and zero/zero inclusive per the disassembly.
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 0, 0, 14);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 4);
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 5, 5, 14);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 4);
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 1, 1, 15);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 5);
    // Max-down clamps at 0 (5, 3 and 10 all -> 0).
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 1, 1, 5);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 0);
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 1, 1, 3);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 0);
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 1, 1, 10);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 0);

    // Only rule 0017 has the blessing behavior.
    for (int rule_id : {0, 1, 2, 5, 6, 10, 16, 18, 19, 999}) {
        o = fam_a37::evaluate_fam_session_femme_blessing(rule_id, 0, 9, 14);
        DG_CHECK(!o.triggered);
        DG_CHECK_EQ(o.player_alcohol_max_after, 14);
    }

    // Hook override sees the reference boolean and can force on/off.
    bool seen_reference = true;
    int seen_player = -1;
    int seen_fam = -1;
    const std::function<bool(int, int, bool)> force_off =
        [&](int player_abv, int fam_abv, bool reference) {
            seen_player = player_abv;
            seen_fam = fam_abv;
            seen_reference = reference;
            return false;
        };
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 1, 9, 14, force_off);
    DG_CHECK(!o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 14);
    DG_CHECK_EQ(seen_player, 1);
    DG_CHECK_EQ(seen_fam, 9);
    DG_CHECK(seen_reference);

    const std::function<bool(int, int, bool)> force_on =
        [&](int, int, bool reference) {
            seen_reference = reference;
            return true;
        };
    o = fam_a37::evaluate_fam_session_femme_blessing(17, 9, 1, 14, force_on);
    DG_CHECK(o.triggered);
    DG_CHECK_EQ(o.player_alcohol_max_after, 4);
    DG_CHECK(!seen_reference);

    // Max-down native formula 0x144deb260.
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(14, 0, 10), 4);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(14, 5, 10), 0);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(5, 0, 10), 0);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(14, 0, 3), 11);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(14, 0, 0), 14);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(14, 0, -1), 14);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(14, 2147483640, 10), 0);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(2147483647, 0, 0), 2147483647);
    DG_CHECK_EQ(fam_a37::fam_femme_max_down(2147483647, -10, 1), 2147483647);
}

DG_TEST(p16_agent37_equivalence_with_legacy_bar_helpers) {
    const bar::RulesCatalog& catalog = bar::default_catalog();
    const bar::RuleHooks hooks;
    int gauge_cases = 0;
    int cost_cases = 0;
    int blessing_cases = 0;
    for (int rule_id = 0; rule_id <= 19; ++rule_id) {
        for (int before = 0; before <= 2; ++before) {
            for (int glasses = 0; glasses <= 3; ++glasses) {
                const fam_a37::FamGaugeStepResult a =
                    fam_a37::advance_fam_session_gauge(before, glasses, rule_id);
                const bar::FamGaugeResult l =
                    bar::advance_fam_rule_gauge(catalog, before, glasses, rule_id, hooks);
                DG_CHECK_EQ(a.progress_after, l.progress_after);
                DG_CHECK_EQ(a.trigger_due, l.trigger_due);
                DG_CHECK_EQ(a.forced_next_turn, l.forced_next_turn);
                ++gauge_cases;
            }
        }
        for (int base : {0, 10, 25, 100}) {
            const int a = fam_a37::fam_session_spend_cost(base, rule_id);
            const int l = bar::adjust_coin_amount(catalog, base, rule_id);
            DG_CHECK_EQ(a, l);
            ++cost_cases;
        }
        for (int player_abv : {0, 1, 9}) {
            for (int fam_abv : {0, 1, 9}) {
                for (int max : {3, 14}) {
                    const fam_a37::FemmeBlessingOutcome a =
                        fam_a37::evaluate_fam_session_femme_blessing(
                            rule_id, player_abv, fam_abv, max);
                    const bar::FemmeBlessingResult l = bar::evaluate_femme_blessing(
                        catalog, rule_id, player_abv, fam_abv, max, hooks);
                    DG_CHECK_EQ(a.triggered, l.triggered);
                    DG_CHECK_EQ(a.player_alcohol_max_after,
                                l.player_alcohol_max_after);
                    ++blessing_cases;
                }
            }
        }
    }
    DG_CHECK_EQ(gauge_cases, 240);
    DG_CHECK_EQ(cost_cases, 80);
    DG_CHECK_EQ(blessing_cases, 360);
}

DG_TEST(p16_agent37_session_gauge_live) {
    // Rule 0001 doubles the gauge step: 1 + 2 = 3 -> trigger, carry 0.
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().fam_rule_gauge = 1;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.fam_rule_gauge, 0);
        DG_CHECK(ctx.fam_rule_gauge_trigger_due);
        DG_CHECK(!ctx.forced_next_turn);
        DG_CHECK(trace_has(ctx, "fam_rule_gauge", "Cheer",
                           "progress=0 trigger_due=true forced_next_turn=false"));
    }
    // Rule 0002 multiplies the gauge step by 3 and forces the next turn:
    // 2 + 3 = 5 -> trigger, carry 2.
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 2;
        rig.ctx().fam_rule_gauge = 2;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.fam_rule_gauge, 2);
        DG_CHECK(ctx.fam_rule_gauge_trigger_due);
        DG_CHECK(ctx.forced_next_turn);
        DG_CHECK(trace_has(ctx, "fam_rule_gauge", "Cheer",
                           "progress=2 trigger_due=true forced_next_turn=true"));
    }
    // RuleHooks::fam_rule_trigger still receives the recovered reference and
    // controls the applied progress/trigger; forced_next_turn stays rule policy.
    {
        int hook_calls = 0;
        int seen_before = -1;
        int seen_reference_progress = -1;
        bool seen_reference_trigger = false;
        SessionDependencies deps;
        deps.rule_hooks.fam_rule_trigger =
            [&](int before, int, int, const bar::FamGaugeOutput& reference) {
                ++hook_calls;
                seen_before = before;
                seen_reference_progress = reference.progress_after;
                seen_reference_trigger = reference.trigger_due;
                bar::FamGaugeOutput out;
                out.progress_after = 5;
                out.trigger_due = false;
                return out;
            };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().fam_rule_gauge = 2;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(hook_calls, 1);
        DG_CHECK_EQ(seen_before, 2);
        DG_CHECK_EQ(seen_reference_progress, 0);
        DG_CHECK(seen_reference_trigger);
        DG_CHECK_EQ(ctx.fam_rule_gauge, 5);
        DG_CHECK(!ctx.fam_rule_gauge_trigger_due);
        DG_CHECK(!ctx.forced_next_turn);
        DG_CHECK(trace_has(ctx, "fam_rule_gauge", "Cheer",
                           "progress=5 trigger_due=false forced_next_turn=false"));
    }
}

DG_TEST(p16_agent37_session_reroll_cost_live) {
    // Rule 0001: MultiplyCostCoin 2.0 -> 10 becomes 20.
    {
        Rig rig;
        rig.session.install(rig.machine);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK(trace_has(rig.ctx(), "variable", "PlayDrinkToBoard", "RerollCost=10"));
        rig.ctx().active_fam_rule_id = 1;
        rig.progress->set_coin(25);
        rig.push(session_events::kReroll);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.progress->coin(), 5);
        DG_CHECK_EQ(ctx.reroll_count, 1);
        DG_CHECK_EQ(ctx.last_coin_delta, -20);
        DG_CHECK(trace_has(ctx, "reroll", "PlayDrinkToBoard",
                           "cost=20 coin=25->5 count=1"));
    }
    // Rule 0002: MultiplyCostCoin 3.0 -> 10 becomes 30 and rejects at 25.
    {
        Rig rig;
        rig.session.install(rig.machine);
        rig.step();
        rig.ctx().active_fam_rule_id = 2;
        rig.progress->set_coin(25);
        rig.push(session_events::kReroll);
        rig.step();
        SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.progress->coin(), 25);
        DG_CHECK_EQ(ctx.reroll_count, 0);
        DG_CHECK_EQ(ctx.last_coin_delta, 0);
        DG_CHECK(trace_has(ctx, "reroll_rejected", "PlayDrinkToBoard",
                           "cost=30 coin=25"));

        rig.progress->set_coin(40);
        rig.push(session_events::kReroll);
        rig.step();
        DG_CHECK_EQ(rig.ctx().progress->coin(), 10);
        DG_CHECK_EQ(rig.ctx().reroll_count, 1);
        DG_CHECK_EQ(rig.ctx().last_coin_delta, -30);
        DG_CHECK(trace_has(rig.ctx(), "reroll", "PlayDrinkToBoard",
                           "cost=30 coin=40->10 count=1"));
    }
    // CustomDeck uses the same recovered spend path and CDO base cost 10.
    // The state replaces itself with 1stCheers in the same tick, so drive its
    // raw handler directly (same pattern as test_main_game_session_results).
    {
        Rig rig;
        auto custom = make_state(StateIndex::CustomDeck, rig.ctx_ptr());
        custom->on_enter(rig.machine);
        rig.ctx().active_fam_rule_id = 1;
        rig.progress->set_coin(45);
        dg::core::Event reroll;
        reroll.type = session_events::kReroll;
        DG_CHECK(custom->handle_event(rig.machine, reroll) ==
                 dg::core::EventResult::Consumed);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.progress->coin(), 25);
        DG_CHECK_EQ(ctx.reroll_count, 1);
        DG_CHECK_EQ(ctx.last_coin_delta, -20);
        DG_CHECK(trace_has(ctx, "variable", "CustomDeck", "RerollCost=10"));
        DG_CHECK(trace_has(ctx, "reroll", "CustomDeck",
                           "cost=20 coin=45->25 count=1"));
    }
}

DG_TEST(p16_agent37_session_femme_blessing_live) {
    // Rule 0017, player glass 10 (ABV 1) <= Fam glass 40 (ABV 9): max 14 -> 4.
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 17;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_alcohol_max = 14;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.player_alcohol_max, 4);
        DG_CHECK(trace_has(ctx, "femme_blessing", "Cheer", "player_alcohol_max=4"));
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Player drink=10 delta=1 outcome=Safe intoxication=1/4"));
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Fam drink=40 delta=9 outcome=Safe intoxication=9/14"));
    }
    // Player glass 40 (ABV 9) > Fam glass 10 (ABV 1): no blessing.
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 17;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_alcohol_max = 14;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.player_alcohol_max, 14);
        DG_CHECK(!trace_has(ctx, "femme_blessing"));
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Player drink=40 delta=9 outcome=Safe intoxication=9/14"));
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Fam drink=10 delta=1 outcome=Safe intoxication=1/14"));
    }
    // Equal ABV ties trigger (0x144dd55f0 jg skip => playerAcc <= famAcc).
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 17;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_alcohol_max = 14;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.player_alcohol_max, 4);
        DG_CHECK(trace_has(ctx, "femme_blessing", "Cheer", "player_alcohol_max=4"));
    }
    // RuleHooks::femme_blessing_triggers override still wins.
    {
        SessionDependencies deps;
        deps.rule_hooks.femme_blessing_triggers =
            [](int, int, bool reference) {
                (void)reference;
                return false;
            };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = 17;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_alcohol_max = 14;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.player_alcohol_max, 14);
        DG_CHECK(!trace_has(ctx, "femme_blessing"));
    }
    {
        bool seen_reference = true;
        SessionDependencies deps;
        deps.rule_hooks.femme_blessing_triggers =
            [&](int, int, bool reference) {
                seen_reference = reference;
                return true;
            };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = 17;
        rig.ctx().player_alcohol_max = 20;
        rig.ctx().fam_alcohol_max = 14;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(!seen_reference);  // reference 9 <= 1 is false; hook forces on
        DG_CHECK_EQ(ctx.player_alcohol_max, 10);
        DG_CHECK(trace_has(ctx, "femme_blessing", "Cheer", "player_alcohol_max=10"));
    }
    // Rule 0 never triggers blessing even when player ABV <= Fam ABV.
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_alcohol_max = 14;
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.player_alcohol_max, 14);
        DG_CHECK(!trace_has(ctx, "femme_blessing"));
    }
}

int main() {
    return run_gameplay_test_suite("dg_p16_agent37_fam_session");
}
