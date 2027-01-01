// agent-18 round-4 independent probe (not a copy of agent-21/agent-16 probes):
// Original shipping exe evidence re-derived by
// reports/evidence/fix12/agent18/r4/verify_overkill_exe_anchors.py:
//   IsFamOverkill 0x144df26b0:
//     0x144df2724 mov rcx,[rdi+0xb0] (player actor)
//     0x144df2730 mov rdx,[rcx+0x340] (player DrinkerStatus)
//     0x144df273c cmp byte ptr [rdx+0x120], 0
//     0x144df2743 je 0x144df2749 ; mov dl,1 ; ... ; 0x144df2749 xor dl,dl
//     0x144df275f cmp esi,eax (excess vs margin max(1, rule+0xec)=10)
//     0x144df2763 test dl,dl ; jne 0x144df2779 (return false)
//     0x144df2767 mov al,1   => true iff excess >= margin AND player NOT busted
//   CalcVictoryCoinReward 0x144ded2b0:
//     0x144ded343..0x144ded349 base = levelMult(2)*(playerAlc+famAlc)
//     0x144ded350 call IsFamOverkill ; test al,al ; je 0x144ded3a1 (skip bonus)
//     0x144ded367 call GetExcessAlcohol ; 0x144ded378 mov ecx,[rcx+0xf0]
//     (default 5) ; 0x144ded393 imul rcx,rax ; 0x144ded397 add rcx,rbp
//
// Defined(HAVE_BUSTED_API) when compiled against a tree that carries the
// player_busted parameter (e.g. agent-21 9480e9de / agent-16 1dda000e).
#include <cstdio>
#include <string>

#include "session_test_helpers.h"
#include "gameplay/scoring.h"
#include "gameplay/scoring_recovered.h"
#include "dg/event_runtime/condition_providers.hpp"

using namespace dg::gameplay::session;
namespace scoring = dg::gameplay::scoring;
namespace rec = dg::gameplay::scoring::recovered;
using dg::gameplay::data::JsonValue;

namespace {
int g_pass = 0;
int g_fail = 0;
void check(bool ok, const char* what) {
    if (ok) { ++g_pass; std::printf("PASS %s\n", what); }
    else    { ++g_fail; std::printf("FAIL %s\n", what); }
}
}  // namespace

int main() {
    using namespace dg::test::session_helpers;

    // (1) Organic BustBoth: player 8/14 + drink 40 -> 17/14 (busted);
    //     Fam 8/6 + drink 40 -> 17/6 (busted, excess 11 >= margin 10).
    //     Original: player busted => IsFamOverkill false => no +5*excess;
    //     base = 2*(17+17) = 68. Start coin 7 -> 75.
    {
        Rig rig;
        rig.progress->set_coin(7);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        std::printf("BUSTBOTH outcome=%s player=%d/%d fam=%d/%d excess=%d "
                    "score=%d delta=%d coin=%d player_busted=%d\n",
                    ctx.last_bust_outcome.c_str(), ctx.player_intoxication,
                    ctx.player_alcohol_max, ctx.fam_intoxication,
                    ctx.fam_alcohol_max, ctx.overkill_excess,
                    ctx.battle_alcohol_score, ctx.last_coin_delta,
                    rig.progress->coin(), (int)ctx.last_player_busted);
        for (const SessionTraceEntry& e : ctx.trace) {
            if (e.action == "overkill" || e.action == "busted_select" ||
                e.action == "victory_coin" || e.action == "add_coin") {
                std::printf("TRACE t=%d %s|%s|%s\n", (int)e.tick,
                            e.action.c_str(), e.state.c_str(), e.detail.c_str());
            }
        }
        check(ctx.last_bust_outcome == "BustBoth", "BustBoth outcome");
        check(ctx.last_player_busted, "BustBoth last_player_busted");
        check(ctx.overkill_excess == 0, "BustBoth overkill_excess==0 (original: no overkill for busted player)");
        check(ctx.battle_alcohol_score == 34, "BustBoth battle_alcohol_score==34");
        check(trace_has(ctx, "victory_coin", "BustBoth", "base=68 coins=68 resolved=true"),
              "BustBoth victory_coin base=68 coins=68 (no +5*11 overkill bonus)");
        check(ctx.last_coin_delta == 68, "BustBoth last_coin_delta==68");
        check(rig.progress->coin() == 75, "BustBoth progress coin 7->75");
    }

    // (2) Control BustBartender: player 0/14 + drink 10 -> 1/14 (safe);
    //     Fam 8/6 + drink 40 -> 17/6 (busted, excess 11). Original: player
    //     not busted => IsFamOverkill true => 2*(1+17) + 5*11 = 91.
    //     Start coin 7 -> 98.
    {
        Rig rig;
        rig.progress->set_coin(7);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        std::printf("BUSTBARTENDER outcome=%s player=%d/%d fam=%d/%d excess=%d "
                    "score=%d delta=%d coin=%d player_busted=%d\n",
                    ctx.last_bust_outcome.c_str(), ctx.player_intoxication,
                    ctx.player_alcohol_max, ctx.fam_intoxication,
                    ctx.fam_alcohol_max, ctx.overkill_excess,
                    ctx.battle_alcohol_score, ctx.last_coin_delta,
                    rig.progress->coin(), (int)ctx.last_player_busted);
        check(ctx.last_bust_outcome == "BustBartender", "BustBartender outcome");
        check(!ctx.last_player_busted, "BustBartender player not busted");
        check(ctx.overkill_excess == 11, "BustBartender overkill_excess==11");
        check(trace_has(ctx, "victory_coin", "BustBartender", "base=91 coins=91 resolved=true"),
              "BustBartender victory_coin base=91 coins=91 (2*18 + 5*11)");
        check(ctx.last_coin_delta == 91, "BustBartender last_coin_delta==91");
        check(rig.progress->coin() == 98, "BustBartender progress coin 7->98");
    }

    // (3) Recovered exe model itself (calc_victory_coin_reward, already
    //     parameterised by playerStatus.byte_0x120): score 30 = fam 22/10 +
    //     player 8; fam excess 12 >= margin 10. byte_0x120=0 -> 2*30 + 5*12 =
    //     120; byte_0x120=1 -> 2*30 = 60.
    {
        rec::Rule rule;
        JsonValue::Object fam_o;
        fam_o["alcohol"] = JsonValue::make_number(22.0);
        fam_o["alcohol_max"] = JsonValue::make_number(10.0);
        JsonValue::Object pl_o;
        pl_o["alcohol"] = JsonValue::make_number(8.0);
        JsonValue fam = JsonValue::make_object(std::move(fam_o));
        JsonValue pl = JsonValue::make_object(std::move(pl_o));
        JsonValue lvl;
        JsonValue::Object st0, st1;
        st0["byte_0x120"] = JsonValue::make_number(0.0);
        st1["byte_0x120"] = JsonValue::make_number(1.0);
        JsonValue status0 = JsonValue::make_object(std::move(st0));
        JsonValue status1 = JsonValue::make_object(std::move(st1));
        rec::VictoryCoinReward r0 = rec::calc_victory_coin_reward(
            &fam, &pl, &lvl, &rule, 1.0, 1.0, &status0);
        rec::VictoryCoinReward r1 = rec::calc_victory_coin_reward(
            &fam, &pl, &lvl, &rule, 1.0, 1.0, &status1);
        std::printf("RECMODEL score=30 excess=12 b0x120=0: overkill=%d reward=%lld base=%lld\n",
                    (int)r0.overkill, (long long)r0.reward, (long long)r0.base);
        std::printf("RECMODEL score=30 excess=12 b0x120=1: overkill=%d reward=%lld base=%lld\n",
                    (int)r1.overkill, (long long)r1.reward, (long long)r1.base);
        check(r0.overkill && r0.reward == 120, "recovered model b0x120=0 overkill=true reward=120");
        check(!r1.overkill && r1.reward == 60, "recovered model b0x120=1 overkill=false reward=60");
    }

    // (4) Scoring facade API.
#ifdef HAVE_BUSTED_API
    {
        const scoring::OverkillEvaluation safe =
            scoring::evaluate_overkill(22, 10, scoring::ScoringHooks{}, false);
        const scoring::OverkillEvaluation busted =
            scoring::evaluate_overkill(22, 10, scoring::ScoringHooks{}, true);
        std::printf("evaluate_overkill(22,10) safe=%d busted=%d excess=%d margin=%d\n",
                    (int)safe.overkill, (int)busted.overkill, busted.excess,
                    busted.reference_margin);
        check(safe.overkill, "evaluate_overkill(22,10, safe) -> true");
        check(!busted.overkill, "evaluate_overkill(22,10, busted) -> false");
    }
    {
        scoring::VictoryCoinInput in;
        in.alcohol_score = 30;
        in.game_level_index = 0;
        in.overkill_excess = 12;
        in.player_busted = false;
        const scoring::VictoryCoinReward safe = scoring::evaluate_victory_coin_reward(in);
        in.player_busted = true;
        const scoring::VictoryCoinReward busted = scoring::evaluate_victory_coin_reward(in);
        std::printf("facade victory_coin(30,excess 12) safe=%d busted=%d\n",
                    safe.coins, busted.coins);
        check(safe.coins == 120, "facade victory_coin safe == 120");
        check(busted.coins == 60, "facade victory_coin busted == 60");
    }
    {
        dg::event_runtime::RuntimeState st;
        const bool b_busted = dg::event_runtime::apply_fam_overkill(
            st, 22, 10, scoring::ScoringHooks{}, true);
        check(!b_busted && !st.battle.fam_overkill,
              "bridge apply_fam_overkill(22,10,busted) -> false");
        const bool b_safe = dg::event_runtime::apply_fam_overkill(
            st, 22, 10, scoring::ScoringHooks{}, false);
        check(b_safe && st.battle.fam_overkill,
              "bridge apply_fam_overkill(22,10,safe) -> true");
    }
#else
    {
        // Baseline API has no player_busted input at all: evaluate_overkill is
        // called with 3 args and always uses playerStatus.byte_0x120 == 0.
        const scoring::OverkillEvaluation ev =
            scoring::evaluate_overkill(22, 10, scoring::ScoringHooks{});
        std::printf("BASELINE evaluate_overkill(22,10) overkill=%d excess=%d margin=%d (no player_busted parameter exists)\n",
                    (int)ev.overkill, ev.excess, ev.reference_margin);
        // A busted player must get false per original 0x144df273c/0x144df2763.
        check(false, "API can express player_busted and suppress overkill (missing on baseline)");
        dg::event_runtime::RuntimeState st;
        const bool bridge = dg::event_runtime::apply_fam_overkill(
            st, 22, 10, scoring::ScoringHooks{});
        check(!bridge && !st.battle.fam_overkill,
              "bridge apply_fam_overkill with busted player -> false (missing on baseline)");
    }
#endif

    std::printf("a18_overkill_busted_probe: %d passed, %d failed (total %d)\n",
                g_pass, g_fail, g_pass + g_fail);
    return g_fail == 0 ? 0 : 1;
}
