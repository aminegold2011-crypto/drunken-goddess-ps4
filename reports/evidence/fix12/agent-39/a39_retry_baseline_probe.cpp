// fix12 helper agent-39 independent baseline probe (owner head af2ddd78).
// Demonstrates that handle_wb_gameover_navigation unconditionally calls
// ctx.progress->reset_progress_for_new_game() before applying the recovered
// RetrySaveState branch, while original ResetProgressForNewGame 0x144e106f0
// early-returns for Blocked / PendingToken1b0 / ConsumedContinue /
// RestoredLastBattle / rejected Challenge before the new-game rebuild.
#include <cstdio>
#include <string>

#include "session_test_helpers.h"

using namespace dg::gameplay::session;

namespace {
int g_fail = 0;
void report(const char* name, bool fam_won, int alcohol, int resets, int lp,
            const SessionContext& ctx) {
    std::printf("%s: fam_won=%d run_alcohol_consumed=%d reset_count=%d lp=%d\n",
                name, (int)fam_won, alcohol, resets, lp);
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == "retry_reset_state" ||
            e.action == "reset_progress_for_new_game" ||
            e.action == "gameover_retry") {
            std::printf("  TRACE %s|%s|%s\n", e.action.c_str(),
                        e.state.c_str(), e.detail.c_str());
        }
    }
}
void seed(dg::test::session_helpers::Rig& rig) {
    rig.progress->set_lp(5);
    rig.progress->set_total_xp_and_level(0, 1);
    rig.progress->set_run_alcohol_consumed(4);
    (void)rig.progress->mark_fam_won();
}
}  // namespace

int main() {
    using namespace dg::test::session_helpers;

    // 1) RestoredLastBattle (+0x1b4=1) via Ending_01 (shared WB_GameOver path).
    {
        Rig rig;
        seed(rig);
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        rig.step();
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        report("RestoredLastBattle", rig.progress->fam_won(),
               rig.progress->get_run_alcohol_consumed(),
               rig.progress->reset_count(), rig.progress->get_lp(), ctx);
        if (!rig.progress->fam_won() || rig.progress->reset_count() != 0 ||
            rig.progress->get_run_alcohol_consumed() != 4 ||
            rig.progress->get_lp() != 5) {
            std::printf("FAIL RestoredLastBattle: baseline reset progress "
                        "(original early-return preserves fam_won/alcohol/lp)\n");
            ++g_fail;
        } else {
            std::printf("PASS RestoredLastBattle preserved\n");
        }
    }

    // 2) ConsumedContinue (+0x1b6=1) via GameOver.
    {
        Rig rig;
        seed(rig);
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        report("ConsumedContinue", rig.progress->fam_won(),
               rig.progress->get_run_alcohol_consumed(),
               rig.progress->reset_count(), rig.progress->get_lp(), ctx);
        if (!rig.progress->fam_won() || rig.progress->reset_count() != 0 ||
            rig.progress->get_run_alcohol_consumed() != 4 ||
            rig.progress->get_lp() != 5) {
            std::printf("FAIL ConsumedContinue: baseline reset progress\n");
            ++g_fail;
        } else {
            std::printf("PASS ConsumedContinue preserved\n");
        }
    }

    // 3) Blocked (+0x418) -> returned=false, no progress change.
    {
        Rig rig;
        seed(rig);
        rig.ctx().retry_state->flag_418 = true;
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.enter(StateIndex::GameOver);
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        report("Blocked", rig.progress->fam_won(),
               rig.progress->get_run_alcohol_consumed(),
               rig.progress->reset_count(), rig.progress->get_lp(), ctx);
        if (!rig.progress->fam_won() || rig.progress->reset_count() != 0 ||
            rig.progress->get_lp() != 5) {
            std::printf("FAIL Blocked: baseline reset progress\n");
            ++g_fail;
        } else {
            std::printf("PASS Blocked preserved\n");
        }
    }

    // 4) Challenge + guard +0x419 -> returned=false, no rebuild.
    {
        Rig rig;
        seed(rig);
        rig.ctx().retry_challenge_flag_3f0 = 1;
        rig.ctx().retry_state->flag_419 = true;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        report("ChallengeRejected", rig.progress->fam_won(),
               rig.progress->get_run_alcohol_consumed(),
               rig.progress->reset_count(), rig.progress->get_lp(), ctx);
        if (!rig.progress->fam_won() || rig.progress->reset_count() != 0 ||
            rig.progress->get_lp() != 5) {
            std::printf("FAIL ChallengeRejected: baseline reset progress\n");
            ++g_fail;
        } else {
            std::printf("PASS ChallengeRejected preserved\n");
        }
    }

    // 5) Control ClearedToNewGame -> rebuild expected (reset).
    {
        Rig rig;
        seed(rig);
        rig.ctx().retry_state->retry_from_search_on_retry(false);
        rig.enter(StateIndex::GameOver);
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        report("ClearedToNewGame", rig.progress->fam_won(),
               rig.progress->get_run_alcohol_consumed(),
               rig.progress->reset_count(), rig.progress->get_lp(), ctx);
        if (rig.progress->fam_won() || rig.progress->reset_count() != 1 ||
            rig.progress->get_run_alcohol_consumed() != 0) {
            std::printf("FAIL ClearedToNewGame: expected rebuild/reset\n");
            ++g_fail;
        } else {
            std::printf("PASS ClearedToNewGame rebuilt (reset_count=1)\n");
        }
    }
    std::printf("a39_retry_baseline_probe: %d baseline-bug FAIL expectations\n",
                g_fail);
    return g_fail == 0 ? 0 : 1;
}
