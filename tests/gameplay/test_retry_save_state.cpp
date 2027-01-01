// fix12 helper agent-6: recovered retry-save state machine tests.
//
// Evidence: original Shipping exe functions
//   RetryFromLastBattleOnRetry      0x144e0f840
//   RetryFromPreviousSearchOnRetry  0x144e0f870 (fallback 0x144e0fcd0)
//   RetryFromSearchOnRetry          0x144e0fd00
//   ResetProgressForNewGame         0x144e106f0 (challenge tail 0x144e0e970)
//   GetRetryOpenLevelOptions        0x144e65a70 (rec_scoring vector)
// and decoded scripts with RetryFrom*OnRetry commands in
// analysis/gameplay/story_bundle.json.
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/state_machine.h"
#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/retry_save_state.h"
#include "gameplay/story_script_runner.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace story = dg::story;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

namespace {

std::shared_ptr<const story::ScriptLibrary> bundle_library() {
    static std::shared_ptr<const story::ScriptLibrary> library = [] {
        dg::save::Result<story::ScriptLibrary> loaded =
            story::ScriptLibrary::load_from_file(DG_STORY_BUNDLE_PATH);
        if (!loaded.ok()) {
            return std::shared_ptr<const story::ScriptLibrary>{};
        }
        return std::make_shared<const story::ScriptLibrary>(loaded.take());
    }();
    return library;
}

RetrySnapshot snapshot(bool flag, std::int32_t c290, std::int32_t c28c) {
    RetrySnapshot s;
    s.present = true;
    s.class_valid = true;
    s.search_flag_280 = flag;
    s.count_290 = c290;
    s.count_28c = c28c;
    return s;
}

void run_sync(StoryScriptRunner& runner, std::string_view script_id) {
    ScriptRequest request;
    request.script_id = std::string(script_id);
    int completed = 0;
    int aborted = 0;
    runner.run_script(request, [&completed] { ++completed; },
                      [&aborted] { ++aborted; });
}

void step_machine(dg::core::StateMachine& machine, int count = 1) {
    for (int i = 0; i < count; ++i) {
        machine.step(1.0 / 60.0);
    }
}

}  // namespace

DG_TEST(fix12_agent6_retry_command_branches_exact_bytes) {
    DG_CHECK_EQ(std::string(retry_reset_branch_name(RetryResetBranch::Blocked)),
                std::string("Blocked"));
    DG_CHECK_EQ(std::string(retry_reset_branch_name(RetryResetBranch::Challenge)),
                std::string("Challenge"));
    DG_CHECK_EQ(
        std::string(retry_reset_branch_name(RetryResetBranch::PendingToken1b0)),
        std::string("PendingToken1b0"));
    DG_CHECK_EQ(
        std::string(retry_reset_branch_name(RetryResetBranch::ConsumedContinue)),
        std::string("ConsumedContinue"));
    DG_CHECK_EQ(
        std::string(retry_reset_branch_name(RetryResetBranch::RestoredLastBattle)),
        std::string("RestoredLastBattle"));
    DG_CHECK_EQ(
        std::string(retry_reset_branch_name(RetryResetBranch::ClearedToNewGame)),
        std::string("ClearedToNewGame"));

    {
        // 0x144e0f840 RetryFromLastBattleOnRetry:
        //   byte[+1b4]=1, qword[+1c8]=0, dword[+1b0]=0, byte[+1b6]=0,
        //   byte[+1b8]=0; +1b5/+1b7/+1c0/+1d4 untouched.
        RetrySaveState s;
        s.dword_1b0 = 0x55;
        s.byte_1b5 = true;
        s.byte_1b6 = true;
        s.byte_1b7 = true;
        s.byte_1b8 = true;
        s.byte_1d4 = true;
        s.previous_search = snapshot(true, 11, 4);
        s.pending_copy = snapshot(true, 3, 2);
        s.retry_from_last_battle_on_retry();
        DG_CHECK(s.engaged);
        DG_CHECK(s.byte_1b4);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(!s.pending_copy.present);
        DG_CHECK_EQ(s.dword_1b0, 0U);
        DG_CHECK(s.byte_1b5);
        DG_CHECK(s.byte_1b7);
        DG_CHECK(s.byte_1d4);
        DG_CHECK(s.previous_search.present);
        DG_CHECK_EQ(s.previous_search.count_290, 11);
    }
    {
        // 0x144e0fd00 RetryFromSearchOnRetry:
        //   byte[+1b8]=0; copy -> +1c8; byte[+1b6]=byte[copy+0x280];
        //   byte[+1b4]=0; dword[+1b0]=0; +1b5/+1b7/+1c0/+1d4 untouched.
        RetrySaveState s;
        s.dword_1b0 = 0x66;
        s.byte_1b4 = true;
        s.byte_1b5 = true;
        s.byte_1b7 = true;
        s.byte_1b8 = true;
        s.byte_1d4 = true;
        s.previous_search = snapshot(true, 9, 8);
        s.retry_from_search_on_retry(true);
        DG_CHECK(s.engaged);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(s.pending_copy.present);
        DG_CHECK(s.pending_copy.class_valid);
        DG_CHECK(s.pending_copy.search_flag_280);
        DG_CHECK_EQ(s.pending_copy.count_290, 0);
        DG_CHECK_EQ(s.pending_copy.count_28c, 0);
        DG_CHECK(s.byte_1b6);
        DG_CHECK(!s.byte_1b4);
        DG_CHECK_EQ(s.dword_1b0, 0U);
        DG_CHECK(s.byte_1b5);
        DG_CHECK(s.byte_1b7);
        DG_CHECK(s.byte_1d4);
        DG_CHECK(s.previous_search.present);
        DG_CHECK_EQ(s.previous_search.count_290, 9);
    }
    {
        // Search copy byte[+0x280] == 0 -> byte[+1b6]=0 (0x144e0fdcf..dd6).
        RetrySaveState s;
        s.retry_from_search_on_retry(false);
        DG_CHECK(s.engaged);
        DG_CHECK(s.pending_copy.present);
        DG_CHECK(!s.pending_copy.search_flag_280);
        DG_CHECK(!s.byte_1b6);
    }
    {
        // 0x144e0f870 RetryFromPreviousSearchOnRetry success:
        //   deep copy snapshot -> +1c8; if dword[copy+0x290] > 0 then
        //   dword[copy+0x28c]=dword[copy+0x290]; +1b6=1, +1b8=1, +1b4=0,
        //   +1b0=0; +41c=1; +41a 0->1 broadcast; +26c=+1d0; +1b5/+1b7/+1d4
        //   and +1c0 untouched.
        RetrySaveState s;
        s.byte_1b5 = true;
        s.byte_1b7 = true;
        s.byte_1d4 = true;
        s.flag_41a = false;
        s.dword_1d0 = 0x1234;
        s.previous_search = snapshot(true, 7, 3);
        s.retry_from_previous_search_on_retry();
        DG_CHECK(s.engaged);
        DG_CHECK(s.pending_copy.present);
        DG_CHECK(s.pending_copy.class_valid);
        DG_CHECK(s.pending_copy.search_flag_280);
        DG_CHECK_EQ(s.pending_copy.count_290, 7);
        DG_CHECK_EQ(s.pending_copy.count_28c, 7);
        DG_CHECK(s.byte_1b6);
        DG_CHECK(s.byte_1b8);
        DG_CHECK(!s.byte_1b4);
        DG_CHECK_EQ(s.dword_1b0, 0U);
        DG_CHECK(s.flag_41c);
        DG_CHECK(s.flag_41a);
        DG_CHECK_EQ(s.dword_26c, 0x1234);
        DG_CHECK(s.byte_1b5);
        DG_CHECK(s.byte_1b7);
        DG_CHECK(s.byte_1d4);
        DG_CHECK(s.previous_search.present);
        DG_CHECK_EQ(s.previous_search.count_290, 7);
        DG_CHECK_EQ(s.previous_search.count_28c, 3);
    }
    {
        // count_290 <= 0 (signed) leaves copy+0x28c unchanged.
        RetrySaveState zero;
        zero.previous_search = snapshot(true, 0, 5);
        zero.retry_from_previous_search_on_retry();
        DG_CHECK(zero.pending_copy.present);
        DG_CHECK_EQ(zero.pending_copy.count_28c, 5);
        RetrySaveState neg;
        neg.previous_search = snapshot(true, -4, 6);
        neg.retry_from_previous_search_on_retry();
        DG_CHECK(neg.pending_copy.present);
        DG_CHECK_EQ(neg.pending_copy.count_28c, 6);
    }
    {
        // 0x144e0f8d7: snapshot usable but byte[+0x280]==0 -> 0x144e0fcd0
        // fallback: +1b4=1, +1b6=0, +1b8=0, +1c8=0, +1b0=0.
        RetrySaveState s;
        s.byte_1b6 = true;
        s.byte_1b8 = true;
        s.dword_1b0 = 0x44;
        s.pending_copy = snapshot(true, 1, 1);
        s.previous_search = snapshot(false, 0, 0);
        s.retry_from_previous_search_on_retry();
        DG_CHECK(s.engaged);
        DG_CHECK(s.byte_1b4);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(!s.pending_copy.present);
        DG_CHECK_EQ(s.dword_1b0, 0U);
        DG_CHECK(s.previous_search.present);
    }
    {
        // 0x144e0f886 null snapshot -> 0x144e0fcd0 fallback.
        RetrySaveState s;
        s.previous_search = RetrySnapshot{};
        s.retry_from_previous_search_on_retry();
        DG_CHECK(s.engaged);
        DG_CHECK(s.byte_1b4);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(!s.pending_copy.present);
    }
    {
        // 0x144e0f8c0 class check failure (`test eax,0x10200000; jne`) ->
        // fallback even when +0x280 flag is set.
        RetrySaveState s;
        s.previous_search = snapshot(true, 4, 4);
        s.previous_search.class_valid = false;
        s.retry_from_previous_search_on_retry();
        DG_CHECK(s.byte_1b4);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(!s.pending_copy.present);
    }
}

DG_TEST(fix12_agent6_reset_progress_branches_exact_bytes) {
    {
        // 0x144e1072c/0x144e10739: +0x418 or +0x419 nonzero -> return 0.
        for (int which = 0; which < 2; ++which) {
            RetrySaveState s;
            s.flag_418 = which == 0;
            s.flag_419 = which == 1;
            s.dword_1b0 = 0x12;
            s.byte_1b4 = true;
            s.byte_1b5 = true;
            s.byte_1b6 = true;
            s.byte_1b7 = true;
            s.byte_1b8 = true;
            s.byte_1d4 = true;
            s.flag_41c = true;
            s.previous_search = snapshot(true, 5, 5);
            s.pending_copy = snapshot(true, 6, 6);
            const RetryResetResult r = s.reset_progress_for_new_game();
            DG_CHECK(!r.returned_true);
            DG_CHECK(r.branch == RetryResetBranch::Blocked);
            DG_CHECK(!r.restored_previous_search_save);
            DG_CHECK(!r.dispatched_retry_restore);
            DG_CHECK(!r.pending_token_callback);
            DG_CHECK_EQ(s.dword_1b0, 0x12U);
            DG_CHECK(s.byte_1b4);
            DG_CHECK(s.byte_1b5);
            DG_CHECK(s.byte_1b6);
            DG_CHECK(s.byte_1b7);
            DG_CHECK(s.byte_1b8);
            DG_CHECK(s.byte_1d4);
            DG_CHECK(s.flag_41c);
            DG_CHECK(s.previous_search.present);
            DG_CHECK(s.pending_copy.present);
        }
    }
    {
        // 0x144e10746..0x144e1077f pending token branch: word[+1b6]=0,
        // +1b8=0, +1c8=0, +1b0=0, call 0x144e0e090(this, old token); return 1.
        // It wins over the +1b6 search branch.
        RetrySaveState s;
        s.dword_1b0 = 0xABCD;
        s.byte_1b4 = true;
        s.byte_1b5 = true;
        s.byte_1b6 = true;
        s.byte_1b7 = true;
        s.byte_1b8 = true;
        s.byte_1d4 = true;
        s.flag_41c = true;
        s.previous_search = snapshot(true, 2, 2);
        s.pending_copy = snapshot(true, 3, 3);
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::PendingToken1b0);
        DG_CHECK(r.pending_token_callback);
        DG_CHECK_EQ(r.pending_token, 0xABCDU);
        DG_CHECK(!r.dispatched_retry_restore);
        DG_CHECK(!r.restored_previous_search_save);
        DG_CHECK_EQ(s.dword_1b0, 0U);
        DG_CHECK(s.byte_1b4);
        DG_CHECK(s.byte_1b5);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b7);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(s.byte_1d4);
        DG_CHECK(s.flag_41c);
        DG_CHECK(s.previous_search.present);
        DG_CHECK(!s.pending_copy.present);
    }
    {
        // 0x144e10788..0x144e1082f ConsumedContinue with bl=+1b8=1:
        //   word[+1b6]=0x0100 (1b6=0, 1b7=1), +1d4=0, +1b5=0, +1b8=0,
        //   call 0x144e05f80(this, +1c8, bl), +26c=+1d0, +1c8=0; +1c0 intact.
        RetrySaveState s;
        s.byte_1b5 = true;
        s.byte_1b6 = true;
        s.byte_1b8 = true;
        s.byte_1d4 = true;
        s.flag_41c = true;
        s.dword_1d0 = 0x77;
        s.previous_search = snapshot(true, 8, 8);
        s.pending_copy = snapshot(true, 9, 9);
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::ConsumedContinue);
        DG_CHECK(r.dispatched_retry_restore);
        DG_CHECK(r.shifted_26c_from_1d0);
        DG_CHECK(!r.restored_previous_search_save);
        DG_CHECK(!r.set_41c);
        DG_CHECK_EQ(s.dword_26c, 0x77);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(s.byte_1b7);
        DG_CHECK(!s.byte_1d4);
        DG_CHECK(!s.byte_1b5);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(!s.pending_copy.present);
        DG_CHECK(s.previous_search.present);
        DG_CHECK(s.flag_41c);
    }
    {
        // ConsumedContinue with bl=+1b8=0 (RetryFromSearchOnRetry) does not
        // shift +26c from +1d0.
        RetrySaveState s;
        s.byte_1b6 = true;
        s.dword_1d0 = 0x99;
        s.dword_26c = 0x11;
        s.pending_copy = snapshot(true, 0, 0);
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::ConsumedContinue);
        DG_CHECK(r.dispatched_retry_restore);
        DG_CHECK(!r.shifted_26c_from_1d0);
        DG_CHECK_EQ(s.dword_26c, 0x11);
        DG_CHECK(s.byte_1b7);
    }
    {
        // 0x144e107de: class check failure on the pending copy skips
        // ConsumedContinue; with +1b4==0 it falls through to ClearedToNewGame.
        RetrySaveState s;
        s.byte_1b6 = true;
        s.byte_1b8 = true;
        s.byte_1b7 = true;
        s.byte_1d4 = true;
        s.pending_copy = snapshot(true, 0, 0);
        s.pending_copy.class_valid = false;
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::ClearedToNewGame);
        DG_CHECK(!r.dispatched_retry_restore);
    }
    {
        // 0x144e10844..0x144e10c9f RestoredLastBattle with usable +1c0:
        //   +1d4=0, +1b7=0, word[+1b4]=0x0100 (1b4=0, 1b5=1), save restore,
        //   +26c=+1d0, +41c=1; return 1.
        RetrySaveState s;
        s.byte_1b4 = true;
        s.byte_1b5 = true;
        s.byte_1b7 = true;
        s.byte_1b8 = true;
        s.byte_1d4 = true;
        s.flag_41c = false;
        s.dword_1d0 = 0x31;
        s.dword_26c = 0x10;
        s.previous_search = snapshot(false, 0, 0);
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::RestoredLastBattle);
        DG_CHECK(r.restored_previous_search_save);
        DG_CHECK(r.set_41c);
        DG_CHECK(r.shifted_26c_from_1d0);
        DG_CHECK_EQ(s.dword_26c, 0x31);
        DG_CHECK(!s.byte_1b4);
        DG_CHECK(s.byte_1b5);
        DG_CHECK(!s.byte_1b7);
        DG_CHECK(!s.byte_1d4);
        DG_CHECK(s.byte_1b8);
        DG_CHECK(s.flag_41c);
    }
    {
        // RestoredLastBattle with null +1c0: no save restore, +41c=1 still.
        RetrySaveState s;
        s.byte_1b4 = true;
        s.byte_1d4 = true;
        s.dword_1d0 = 0x32;
        s.dword_26c = 0x20;
        s.previous_search = RetrySnapshot{};
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::RestoredLastBattle);
        DG_CHECK(!r.restored_previous_search_save);
        DG_CHECK(!r.shifted_26c_from_1d0);
        DG_CHECK_EQ(s.dword_26c, 0x20);
        DG_CHECK(r.set_41c);
        DG_CHECK(s.flag_41c);
        DG_CHECK(s.byte_1b5);
        DG_CHECK(!s.byte_1d4);
    }
    {
        // RestoredLastBattle with class-invalid +1c0: no save restore.
        RetrySaveState s;
        s.byte_1b4 = true;
        s.previous_search = snapshot(true, 2, 2);
        s.previous_search.class_valid = false;
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.branch == RetryResetBranch::RestoredLastBattle);
        DG_CHECK(!r.restored_previous_search_save);
        DG_CHECK(r.set_41c);
    }
    {
        // 0x144e10ca9 ClearedToNewGame (byte[+1b4]==0):
        //   +1c8=0, +1c0=0, word[+1b5]=0 (1b5=0, 1b6=0); +1d4/+1b7 cleared
        //   earlier at 0x144e10844; +41c and +1b8 left untouched; return 1.
        RetrySaveState s;
        s.byte_1b6 = true;
        s.byte_1b7 = true;
        s.byte_1b8 = true;
        s.byte_1b5 = true;
        s.byte_1d4 = true;
        s.flag_41c = true;
        s.previous_search = snapshot(true, 3, 3);
        // Class-invalid pending copy fails the 0x144e107de check, so
        // ConsumedContinue is skipped and the rebuild path is reached.
        s.pending_copy = snapshot(true, 4, 4);
        s.pending_copy.class_valid = false;
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::ClearedToNewGame);
        DG_CHECK(r.cleared_search_state);
        DG_CHECK(!r.set_41c);
        DG_CHECK(!r.dispatched_retry_restore);
        DG_CHECK(!s.pending_copy.present);
        DG_CHECK(!s.previous_search.present);
        DG_CHECK(!s.byte_1b5);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b7);
        DG_CHECK(!s.byte_1d4);
        DG_CHECK(s.byte_1b8);
        DG_CHECK(s.flag_41c);
    }
    {
        // 0x144e0e970 challenge tail (byte[+3f0]==1, !demo): +0x418 is NOT
        // checked; 0x144e08ae0 clears +41c and qword[+1b0]/+1b8/+1c8/+1c0/
        // +1d4 and sets +1d0=1; tail sets +1d4=1 and +41a (broadcast) and
        // clears +41c.
        RetrySaveState s;
        s.challenge_flag_3f0 = 1;
        s.demo_build = false;
        s.flag_418 = true;
        s.flag_419 = false;
        s.dword_1b0 = 0xDEAD;
        s.byte_1b4 = true;
        s.byte_1b5 = true;
        s.byte_1b6 = true;
        s.byte_1b7 = true;
        s.byte_1b8 = true;
        s.byte_1d4 = true;
        s.flag_41c = true;
        s.flag_41a = false;
        s.dword_1d0 = 0;
        s.previous_search = snapshot(true, 1, 1);
        s.pending_copy = snapshot(true, 2, 2);
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::Challenge);
        DG_CHECK(r.cleared_search_state);
        DG_CHECK(r.broadcast_41a);
        DG_CHECK(!r.set_41c);
        DG_CHECK(!r.pending_token_callback);
        DG_CHECK_EQ(s.dword_1b0, 0U);
        DG_CHECK(!s.byte_1b4);
        DG_CHECK(!s.byte_1b5);
        DG_CHECK(!s.byte_1b6);
        DG_CHECK(!s.byte_1b7);
        DG_CHECK(!s.byte_1b8);
        DG_CHECK(s.byte_1d4);
        DG_CHECK_EQ(s.dword_1d0, 1);
        DG_CHECK(!s.flag_41c);
        DG_CHECK(s.flag_41a);
        DG_CHECK(!s.previous_search.present);
        DG_CHECK(!s.pending_copy.present);
    }
    {
        // Challenge tail rechecks +0x419 (0x144e0e99f) and returns 0,
        // leaving the state untouched even when +0x418 is clear.
        RetrySaveState s;
        s.challenge_flag_3f0 = 1;
        s.flag_418 = false;
        s.flag_419 = true;
        s.byte_1b4 = true;
        s.byte_1d4 = true;
        s.flag_41c = true;
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(!r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::Challenge);
        DG_CHECK(!r.cleared_search_state);
        DG_CHECK(s.byte_1b4);
        DG_CHECK(s.byte_1d4);
        DG_CHECK(s.flag_41c);
    }
    {
        // Demo build with +0x3f0==1 does NOT take ChallengeCheck: it uses the
        // normal path (and +0x418 blocks it).
        RetrySaveState demo;
        demo.challenge_flag_3f0 = 1;
        demo.demo_build = true;
        demo.byte_1b4 = true;
        const RetryResetResult r = demo.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::RestoredLastBattle);
        DG_CHECK(demo.byte_1b5);

        RetrySaveState demo_blocked;
        demo_blocked.challenge_flag_3f0 = 1;
        demo_blocked.demo_build = true;
        demo_blocked.flag_418 = true;
        const RetryResetResult blocked =
            demo_blocked.reset_progress_for_new_game();
        DG_CHECK(!blocked.returned_true);
        DG_CHECK(blocked.branch == RetryResetBranch::Blocked);
    }
    {
        // ChallengeCheck requires exactly 1: byte[+0x3f0]==2 -> normal path.
        RetrySaveState s;
        s.challenge_flag_3f0 = 2;
        const RetryResetResult r = s.reset_progress_for_new_game();
        DG_CHECK(r.returned_true);
        DG_CHECK(r.branch == RetryResetBranch::ClearedToNewGame);
    }
}

DG_TEST(fix12_agent6_default_policy_reads_state_when_engaged) {
    const SessionPolicies policies = default_session_policies();
    DG_CHECK(policies.retry_open_level_options != nullptr);

    // New SessionContext owns a fresh state machine (not engaged).
    SessionContext ctx;
    DG_CHECK(ctx.retry_state != nullptr);
    DG_CHECK(!ctx.retry_state->engaged);
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));

    // While not engaged, the legacy SessionContext mirrors remain the direct
    // policy inputs (existing adapters/tests).
    ctx.retry_continue_flag_1b7 = true;
    DG_CHECK(ctx.retry_state->byte_1b7 == false);
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=Continue?"));
    ctx.retry_continue_flag_1b7 = false;
    ctx.retry_block_flag_1d4 = true;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx), std::string(""));
    ctx.retry_block_flag_1d4 = false;

    // Once a RetryFrom*OnRetry command engages the state machine, the policy
    // reads the recovered subsystem bytes (+1b7/+1d4/+1b5/+3f0), not the
    // mirrors.
    ctx.retry_continue_flag_1b7 = true;
    ctx.retry_block_flag_1d4 = true;
    ctx.retry_block_flag_1b5 = true;
    ctx.retry_state->retry_from_last_battle_on_retry();
    DG_CHECK(ctx.retry_state->engaged);
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));
    // Reset Progress: +1b4 -> +1b5=1, +1b7=0, +1d4=0 -> empty options.
    RetryResetResult r = ctx.retry_state->reset_progress_for_new_game();
    DG_CHECK(r.branch == RetryResetBranch::RestoredLastBattle);
    DG_CHECK_EQ(policies.retry_open_level_options(ctx), std::string(""));
    // A second reset with no pending flag clears to a new game (+1b5/+1b6
    // cleared) -> From=NewGame?.
    r = ctx.retry_state->reset_progress_for_new_game();
    DG_CHECK(r.branch == RetryResetBranch::ClearedToNewGame);
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));

    // RetryFromSearch + reset -> ConsumedContinue (+1b7=1) -> Continue?.
    ctx.retry_state->retry_from_search_on_retry(true);
    r = ctx.retry_state->reset_progress_for_new_game();
    DG_CHECK(r.branch == RetryResetBranch::ConsumedContinue);
    DG_CHECK(ctx.retry_state->byte_1b7);
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=Continue?"));

    // Challenge flag in state (0x3f0==1) overrides Continue? when the context
    // mirror is zero; challenge_choice_only also forces it.
    ctx.retry_state->challenge_flag_3f0 = 1;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx), std::string(""));
    ctx.retry_state->challenge_flag_3f0 = 0;
    ctx.challenge_choice_only = true;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx), std::string(""));
    ctx.challenge_choice_only = false;

    // GI / subsystem presence gates still short-circuit.
    ctx.retry_state->challenge_flag_3f0 = 1;
    ctx.retry_has_game_instance = false;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));
    ctx.retry_has_game_instance = true;
    ctx.retry_subsystem_present = false;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=NewGame?"));
    ctx.retry_subsystem_present = true;
    ctx.retry_state->challenge_flag_3f0 = 0;
    DG_CHECK_EQ(policies.retry_open_level_options(ctx),
                std::string("From=Continue?"));
}

DG_TEST(fix12_agent6_story_runner_applies_retry_commands) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }

    // 1) RetryFromLastBattleOnRetry decoded script CS_EVENT_END06_00
    // (export 17). Also checks after_retry mirror set true.
    {
        auto state = std::make_shared<RetrySaveState>();
        StoryScriptRunner::Options options;
        options.retry_state = state;
        StoryScriptRunner runner(library, options);
        DG_CHECK(!runner.condition_state().battle.after_retry);
        run_sync(runner, "CS_EVENT_END06_00");
        const ScriptExecution* exec =
            runner.last_execution("CS_EVENT_END06_00");
        DG_CHECK(exec != nullptr);
        if (exec != nullptr) {
            DG_CHECK(exec->found);
            DG_CHECK(exec->finished);
            DG_CHECK(!exec->faulted);
            DG_CHECK_EQ(exec->event_count("retry_from_last_battle_on_retry"),
                        1);
        }
        DG_CHECK(state->engaged);
        DG_CHECK(state->byte_1b4);
        DG_CHECK(!state->byte_1b6);
        DG_CHECK(!state->byte_1b8);
        DG_CHECK(!state->pending_copy.present);
        DG_CHECK(runner.condition_state().battle.after_retry);
    }

    // 2) RetryFromSearchOnRetry script CS_EVENT_100_00 (export 11) with the
    // host snapshot byte[copy+0x280] true: byte[+1b6]=true and pending copy
    // holds the flag; reset then produces ConsumedContinue / Continue?.
    {
        auto state = std::make_shared<RetrySaveState>();
        StoryScriptRunner::Options options;
        options.retry_state = state;
        options.retry_search_snapshot_flag_280 = true;
        StoryScriptRunner runner(library, options);
        run_sync(runner, "CS_EVENT_100_00");
        const ScriptExecution* exec =
            runner.last_execution("CS_EVENT_100_00");
        DG_CHECK(exec != nullptr);
        if (exec != nullptr) {
            DG_CHECK(exec->found);
            DG_CHECK_EQ(exec->event_count("retry_from_search_on_retry"), 1);
        }
        DG_CHECK(state->engaged);
        DG_CHECK(state->byte_1b6);
        DG_CHECK(state->byte_1b8 == false);
        DG_CHECK(!state->byte_1b4);
        DG_CHECK(state->pending_copy.present);
        DG_CHECK(state->pending_copy.search_flag_280);
        DG_CHECK(runner.condition_state().battle.after_retry);
        const RetryResetResult r = state->reset_progress_for_new_game();
        DG_CHECK(r.branch == RetryResetBranch::ConsumedContinue);
        DG_CHECK(state->byte_1b7);
        DG_CHECK(!state->byte_1b8);
        DG_CHECK(!r.shifted_26c_from_1d0);
    }

    // 3) RetryFromSearchOnRetry with host byte[copy+0x280]==false.
    {
        auto state = std::make_shared<RetrySaveState>();
        StoryScriptRunner::Options options;
        options.retry_state = state;
        options.retry_search_snapshot_flag_280 = false;
        StoryScriptRunner runner(library, options);
        run_sync(runner, "CS_EVENT_100_00");
        DG_CHECK(state->engaged);
        DG_CHECK(!state->byte_1b6);
        DG_CHECK(state->pending_copy.present);
        DG_CHECK(!state->pending_copy.search_flag_280);
        const RetryResetResult r = state->reset_progress_for_new_game();
        DG_CHECK(r.branch == RetryResetBranch::ClearedToNewGame);
        DG_CHECK(!state->byte_1b7);
    }

    // 4) RetryFromPreviousSearchOnRetry script CS_EVENT_END09_00 (export 26).
    // Usable seeded previous-search snapshot -> pending copy + ConsumedContinue
    // with bl=1 (+26c <- +1d0).
    {
        auto state = std::make_shared<RetrySaveState>();
        state->previous_search = snapshot(true, 4, 1);
        state->dword_1d0 = 0x5A5A;
        StoryScriptRunner::Options options;
        options.retry_state = state;
        StoryScriptRunner runner(library, options);
        run_sync(runner, "CS_EVENT_END09_00");
        const ScriptExecution* exec =
            runner.last_execution("CS_EVENT_END09_00");
        DG_CHECK(exec != nullptr);
        if (exec != nullptr) {
            DG_CHECK(exec->found);
            DG_CHECK_EQ(exec->event_count("retry_from_previous_search_on_retry"),
                        1);
        }
        DG_CHECK(state->engaged);
        DG_CHECK(state->byte_1b6);
        DG_CHECK(state->byte_1b8);
        DG_CHECK(!state->byte_1b4);
        DG_CHECK(state->flag_41c);
        DG_CHECK(state->pending_copy.present);
        DG_CHECK_EQ(state->pending_copy.count_28c, 4);
        DG_CHECK_EQ(state->dword_26c, 0x5A5A);
        DG_CHECK(runner.condition_state().battle.after_retry);
        const RetryResetResult r = state->reset_progress_for_new_game();
        DG_CHECK(r.branch == RetryResetBranch::ConsumedContinue);
        DG_CHECK(r.shifted_26c_from_1d0);
        DG_CHECK(state->byte_1b7);
    }

    // 5) No seeded previous search -> CS_EVENT_END09_00 falls back to
    // last-battle (+1b4=1) and reset restores the last battle (no save copy).
    {
        auto state = std::make_shared<RetrySaveState>();
        StoryScriptRunner::Options options;
        options.retry_state = state;
        StoryScriptRunner runner(library, options);
        run_sync(runner, "CS_EVENT_END09_00");
        DG_CHECK(state->engaged);
        DG_CHECK(state->byte_1b4);
        DG_CHECK(!state->byte_1b6);
        DG_CHECK(!state->byte_1b8);
        const RetryResetResult r = state->reset_progress_for_new_game();
        DG_CHECK(r.branch == RetryResetBranch::RestoredLastBattle);
        DG_CHECK(!r.restored_previous_search_save);
        DG_CHECK(r.set_41c);
    }

    // 6) set_retry_state binds a state after construction; the pre-bound
    // state is untouched. apply_retry_events_to_conditions=false suppresses
    // the after_retry mirror while state is still updated.
    {
        auto initial = std::make_shared<RetrySaveState>();
        auto bound = std::make_shared<RetrySaveState>();
        StoryScriptRunner::Options options;
        options.retry_state = initial;
        options.apply_retry_events_to_conditions = false;
        StoryScriptRunner runner(library, options);
        run_sync(runner, "CS_EVENT_END06_00");
        DG_CHECK(initial->engaged);
        DG_CHECK(!runner.condition_state().battle.after_retry);

        runner.set_retry_state(bound);
        runner.condition_state().battle.after_retry = true;
        run_sync(runner, "CS_EVENT_100_00");
        DG_CHECK(bound->engaged);
        DG_CHECK(bound->byte_1b6 == false);
        DG_CHECK(runner.condition_state().battle.after_retry);
    }

    // 7) CS_Battle_Start's ApplyBattleStartBonus clears the after_retry
    // mirror (matches RuntimeState EventRouter behavior).
    {
        auto state = std::make_shared<RetrySaveState>();
        StoryScriptRunner::Options options;
        options.retry_state = state;
        StoryScriptRunner runner(library, options);
        run_sync(runner, "CS_EVENT_END06_00");
        DG_CHECK(runner.condition_state().battle.after_retry);
        run_sync(runner, "CS_Battle_Start");
        const ScriptExecution* start_exec =
            runner.last_execution("CS_Battle_Start");
        DG_CHECK(start_exec != nullptr);
        if (start_exec != nullptr) {
            DG_CHECK(start_exec->found);
            DG_CHECK(start_exec->event_count("apply_battle_start_bonus") >= 1);
        }
        DG_CHECK(!runner.condition_state().battle.after_retry);
        // The retry command effect on the retry-save state persists until
        // ResetProgressForNewGame consumes it.
        DG_CHECK(state->engaged);
        DG_CHECK(state->byte_1b4);
    }
}

DG_TEST(fix12_agent6_gameover_retry_applies_reset_progress_state) {
    {
        // Not engaged: no retry_reset_state trace, legacy behavior intact.
        Rig rig;
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(!trace_has(ctx, "retry_reset_state", "GameOver"));
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
    }
    {
        // Engaged RetryFromLastBattle -> RestoredLastBattle -> +1b5=1 -> "".
        Rig rig;
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(
            ctx, "retry_reset_state", "GameOver",
            "ResetProgressForNewGame 0x144e106f0 branch=RestoredLastBattle "
            "returned=true continue_1b7=false block_1d4=false block_1b5=true"));
        DG_CHECK(ctx.retry_state->flag_41c);
        DG_CHECK(ctx.retry_block_flag_1b5);
        DG_CHECK(!ctx.retry_continue_flag_1b7);
        DG_CHECK(!ctx.retry_block_flag_1d4);
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK(rig.navigation->requests()[0].options.empty());
        }
    }
    {
        // Engaged RetryFromSearch(true) -> ConsumedContinue -> +1b7=1 ->
        // From=Continue?.
        Rig rig;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(
            ctx, "retry_reset_state", "GameOver",
            "branch=ConsumedContinue returned=true continue_1b7=true "
            "block_1d4=false block_1b5=false"));
        DG_CHECK(ctx.retry_continue_flag_1b7);
        DG_CHECK(!ctx.retry_block_flag_1d4);
        DG_CHECK(!ctx.retry_block_flag_1b5);
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK_EQ(rig.navigation->requests()[0].options,
                        std::string("From=Continue?"));
        }
    }
    {
        // Challenge flag (+0x3f0==1 from the context mirror) -> Challenge
        // tail sets +1d4=1, clears +41c and +1b7; options stay empty.
        Rig rig;
        rig.ctx().retry_challenge_flag_3f0 = 1;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(
            ctx, "retry_reset_state", "GameOver",
            "branch=Challenge returned=true continue_1b7=false "
            "block_1d4=true block_1b5=false"));
        DG_CHECK(ctx.retry_block_flag_1d4);
        DG_CHECK(!ctx.retry_continue_flag_1b7);
        DG_CHECK(!ctx.retry_state->flag_41c);
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK(rig.navigation->requests()[0].options.empty());
        }
    }
    {
        // Blocked (+0x418) -> returned=false, state untouched, mirrors
        // projected from unchanged bytes (all false -> From=NewGame?).
        Rig rig;
        rig.ctx().retry_state->flag_418 = true;
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(
            ctx, "retry_reset_state", "GameOver",
            "branch=Blocked returned=false continue_1b7=false "
            "block_1d4=false block_1b5=false"));
        DG_CHECK(ctx.retry_state->byte_1b4);
        DG_CHECK(!ctx.retry_continue_flag_1b7);
        DG_CHECK(!ctx.retry_block_flag_1d4);
        DG_CHECK(!ctx.retry_block_flag_1b5);
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK_EQ(rig.navigation->requests()[0].options,
                        std::string("From=NewGame?"));
        }
    }
}

DG_TEST(fix12_agent6_end_to_end_runner_state_shared_with_session) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    StoryScriptRunner::Options runner_options;
    runner_options.retry_search_snapshot_flag_280 = true;
    auto runner = std::make_shared<StoryScriptRunner>(library, runner_options);
    SessionDependencies deps;
    deps.scripts = runner;
    deps.progress = std::make_shared<MemoryProgressService>();
    deps.presentation = std::make_shared<MemoryPresentationService>();
    deps.navigation = std::make_shared<MemoryMapNavigationService>();
    MainGameSession session(std::move(deps));
    auto ctx = session.context();
    DG_CHECK(ctx != nullptr);
    if (ctx == nullptr) {
        return;
    }
    // run_full_round_scenario performs this binding for the scenario runner;
    // here bind the same shared state manually.
    runner->set_retry_state(ctx->retry_state);
    run_sync(*runner, "CS_EVENT_100_00");
    DG_CHECK(ctx->retry_state->engaged);
    DG_CHECK(ctx->retry_state->byte_1b6);
    DG_CHECK(runner->condition_state().battle.after_retry);

    dg::core::StateMachine machine;
    session.enter_state(machine, StateIndex::GameOver);
    step_machine(machine);
    (void)machine.events().push(session_events::kGameOverRetry);
    step_machine(machine);

    DG_CHECK(trace_has(*ctx, "retry_reset_state", "GameOver",
                       "branch=ConsumedContinue returned=true "
                       "continue_1b7=true"));
    DG_CHECK(ctx->retry_continue_flag_1b7);
    DG_CHECK_EQ(ctx->trace.size() > 0, true);
    auto* nav = dynamic_cast<MemoryMapNavigationService*>(
        ctx->navigation.get());
    DG_CHECK(nav != nullptr);
    if (nav != nullptr) {
        DG_CHECK_EQ(nav->requests().size(), static_cast<std::size_t>(1));
        if (!nav->requests().empty()) {
            DG_CHECK_EQ(nav->requests()[0].options,
                        std::string("From=Continue?"));
        }
    }
}

DG_TEST(fix12d_a33_ending_retry_applies_retry_save_state_like_gameover) {
    // fix12d integration (agent-33): WB_GameOver On Retry lives on the widget
    // (UMG 3956) and is reached both from GameOverState and from
    // Ending_01/Ending_02 (WB_Ending_Kari creates WB_GameOver directly). The
    // fix12 agent-6 recovered ResetProgressForNewGame 0x144e106f0 retry-state
    // transition must therefore run identically in all three states.
    {
        // Ending_01, retry_state not engaged: no retry_reset_state row,
        // legacy From=NewGame? options, row detail matches GameOverState.
        Rig rig;
        rig.enter(StateIndex::Ending_01);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(!trace_has(ctx, "retry_reset_state", "Ending_01"));
        DG_CHECK(trace_has(ctx, "gameover_retry", "Ending_01",
                           "fade_out_delay=0.600000 fade_out_choice=0.500000 "
                           "K@3956 FadeOut K@4276 WB_Choise.FadeOut K@4312 Delay"));
        DG_CHECK(trace_has(ctx, "transition", "Ending_01",
                           "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
    }
    for (const StateIndex ending : {StateIndex::Ending_01, StateIndex::Ending_02}) {
        const std::string state_name =
            ending == StateIndex::Ending_01 ? "Ending_01" : "Ending_02";
        {
            // RetryFromLastBattle -> RestoredLastBattle -> +1b5=1 -> "".
            Rig rig;
            rig.ctx().retry_state->retry_from_last_battle_on_retry();
            rig.enter(ending);
            rig.push(session_events::kGameOverRetry);
            rig.step();
            const SessionContext& ctx = rig.ctx();
            DG_CHECK(trace_has(
                ctx, "retry_reset_state", state_name,
                "ResetProgressForNewGame 0x144e106f0 branch=RestoredLastBattle "
                "returned=true continue_1b7=false block_1d4=false block_1b5=true"));
            DG_CHECK(ctx.retry_state->flag_41c);
            DG_CHECK(ctx.retry_block_flag_1b5);
            DG_CHECK(!ctx.retry_continue_flag_1b7);
            DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
            if (!rig.navigation->requests().empty()) {
                DG_CHECK(rig.navigation->requests()[0].options.empty());
            }
        }
        {
            // RetryFromSearch(true) -> ConsumedContinue -> +1b7=1 ->
            // From=Continue?.
            Rig rig;
            rig.ctx().retry_state->retry_from_search_on_retry(true);
            rig.enter(ending);
            rig.push(session_events::kGameOverRetry);
            rig.step();
            const SessionContext& ctx = rig.ctx();
            DG_CHECK(trace_has(
                ctx, "retry_reset_state", state_name,
                "branch=ConsumedContinue returned=true continue_1b7=true "
                "block_1d4=false block_1b5=false"));
            DG_CHECK(ctx.retry_continue_flag_1b7);
            DG_CHECK(!ctx.retry_block_flag_1d4);
            DG_CHECK(!ctx.retry_block_flag_1b5);
            DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
            if (!rig.navigation->requests().empty()) {
                DG_CHECK_EQ(rig.navigation->requests()[0].options,
                            std::string("From=Continue?"));
            }
        }
    }
    {
        // Challenge flag (+0x3f0==1 from the context mirror) -> Challenge
        // tail sets +1d4=1, clears +41c and +1b7; options stay empty.
        Rig rig;
        rig.ctx().retry_challenge_flag_3f0 = 1;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::Ending_01);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(
            ctx, "retry_reset_state", "Ending_01",
            "branch=Challenge returned=true continue_1b7=false "
            "block_1d4=true block_1b5=false"));
        DG_CHECK(ctx.retry_block_flag_1d4);
        DG_CHECK(!ctx.retry_continue_flag_1b7);
        DG_CHECK(!ctx.retry_state->flag_41c);
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK(rig.navigation->requests()[0].options.empty());
        }
    }
    {
        // On Title never runs the retry reset transition even when engaged.
        Rig rig;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::Ending_01);
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(!trace_has(ctx, "retry_reset_state", "Ending_01"));
        DG_CHECK(ctx.retry_state->byte_1b6);
        DG_CHECK(!ctx.retry_state->byte_1b7);
        DG_CHECK(trace_has(ctx, "transition", "Ending_01",
                           "to=Boot G11 options=From=Menu?"));
    }
    {
        // Rows recorded by Ending_01 and GameOverState for the same engaged
        // retry state are identical (same widget handler).
        Rig ending;
        ending.ctx().retry_state->retry_from_search_on_retry(true);
        ending.enter(StateIndex::Ending_01);
        ending.push(session_events::kGameOverRetry);
        ending.step();
        Rig gameover;
        gameover.ctx().retry_state->retry_from_search_on_retry(true);
        gameover.enter(StateIndex::GameOver);
        gameover.push(session_events::kGameOverRetry);
        gameover.step();
        // GameOverState also records an async_save_data row on entry
        // (run_completion "K[32] AsyncSaveData"), so compare the Retry rows
        // by taking the LAST matching row (the navigation handler's output).
        auto find_row = [](const SessionContext& ctx, std::string_view action,
                           std::string_view state) -> int {
            int found = -1;
            for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
                if (ctx.trace[i].action == action && ctx.trace[i].state == state) {
                    found = static_cast<int>(i);
                }
            }
            return found;
        };
        for (const char* action : {"gameover_retry", "reset_progress_for_new_game",
                                   "retry_reset_state", "async_save_data",
                                   "set_b_start_new_game", "transition"}) {
            const int e = find_row(ending.ctx(), action, "Ending_01");
            const int g = find_row(gameover.ctx(), action, "GameOver");
            DG_CHECK(e >= 0);
            DG_CHECK(g >= 0);
            if (e >= 0 && g >= 0) {
                DG_CHECK_EQ(ending.ctx().trace[e].detail,
                            gameover.ctx().trace[g].detail);
            }
        }
    }
}
