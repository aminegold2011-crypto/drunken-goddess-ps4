// Drunken Goddess Reflux PS4 port - recovered retry-save state machine
// (fix12 helper agent-6).
//
// Host-side model of the original retry/save bytes on the main-game subsystem
// (BCS_MainGameSubsystem area) and the three decoded EventScript retry
// commands:
//
//   * RetryFromLastBattleOnRetry      0x144e0f840
//   * RetryFromPreviousSearchOnRetry  0x144e0f870 (fallback 0x144e0fcd0)
//   * RetryFromSearchOnRetry          0x144e0fd00
//   * ResetProgressForNewGame         0x144e106f0 (challenge tail-jump 0x144e0e970)
//   * GetRetryOpenLevelOptions        0x144e65a70 (rec_scoring vector)
//
// Raw subsystem byte layout modelled (offsets from the subsystem `this`):
//   +0x1b0 dword  pending retry token (consumed by 0x144e0e090 in reset)
//   +0x1b4 byte   last-battle retry pending (reset turns it into +0x1b5)
//   +0x1b5 byte   retry blocked / empty level options
//   +0x1b6 byte   search-retry pending (reset turns it into +0x1b7)
//   +0x1b7 byte   Continue? flag (GetRetryOpenLevelOptions)
//   +0x1b8 byte   previous-search marker (passed in bl to 0x144e05f80)
//   +0x1c0 ptr    previous-search snapshot
//   +0x1c8 ptr    pending retry snapshot copy
//   +0x1d4 byte   block flag (challenge reset / previous-search restore)
//   +0x3f0 byte   challenge flag (ChallengeCheck requires exactly 1)
//   +0x418/+0x419 guard bytes (normal reset returns 0 when set)
//   +0x41a/+0x41c host bookkeeping bytes (event-broadcast latch / retry flag)
//
// Object snapshots (+0x1c0/+0x1c8) are typed host records carrying the search
// state values the original reads: byte[+0x280] (search snapshot flag) and
// dwords +0x28c/+0x290 (copied when +0x290 > 0 at 0x144e0f954..0x144e0f95e).
// The save-data field copies performed by 0x144e0f98f..0x144e0fc60
// (RetryFromPreviousSearchOnRetry) and 0x144e108b4..0x144e10c11
// (ResetProgressForNewGame last-battle restore) touch save fields outside this
// state machine; they are represented by the restore flags on
// RetryResetResult/RetrySaveState and the save-level callbacks that cannot run
// outside the exe (0x144e0e090, 0x144e05f80, 0x144e0d290, 0x144e06510,
// 0x144e04b30/0x144e04bc0/0x144e09d30) are recorded as branch tags or host
// bookkeeping, never claimed as executed.
#pragma once

#include <cstdint>

namespace dg::gameplay::session {

struct RetrySnapshot {
    // Host pointer nullability (+0x1c0 / +0x1c8 non-null).
    bool present = false;
    // Object class-check outcome used by 0x144e0f8c0 / 0x144e107d9
    // (`test eax, 0x10200000; jne ...`). Host snapshots are typed so this is
    // true unless a test models a foreign object.
    bool class_valid = true;
    // byte[+0x280]: search-state flag. RetryFromPreviousSearch requires it
    // non-zero (0x144e0f8d7 jne success); RetryFromSearch copies it into
    // +0x1b6 (0x144e0fdcf..0x144e0fdd6).
    bool search_flag_280 = false;
    // dword[+0x290] > 0 -> dword[+0x28c] = dword[+0x290] on the
    // RetryFromPreviousSearch copy (0x144e0f954..0x144e0f95e).
    std::int32_t count_290 = 0;
    std::int32_t count_28c = 0;

    bool usable() const { return present && class_valid; }
};

enum class RetryResetBranch {
    Blocked,             // byte[+0x418] or byte[+0x419] != 0 -> return 0
    Challenge,           // 0x144e0e970 tail jump (byte[+0x3f0]==1, !demo)
    PendingToken1b0,     // dword[+0x1b0] != 0 -> 0x144e0e090(this, old)
    ConsumedContinue,    // +0x1b6/+0x1c8 -> +0x1b7=1, call 0x144e05f80
    RestoredLastBattle,  // +0x1b4 -> +0x1b5=1, optional +0x1c0 save restore
    ClearedToNewGame,    // +0x1b4==0 -> clears +0x1c0/+0x1c8, hard reset
};

const char* retry_reset_branch_name(RetryResetBranch branch);

struct RetryResetResult {
    bool returned_true = true;  // original AL return value
    RetryResetBranch branch = RetryResetBranch::ClearedToNewGame;
    // Original side effects tracked for host tests:
    bool restored_previous_search_save = false;  // 0x144e108b4..0x144e10c11 save copy from +0x1c0
    bool dispatched_retry_restore = false;       // call 0x144e05f80(this, +0x1c8, bl)
    bool shifted_26c_from_1d0 = false;           // dword[+0x26c]=dword[+0x1d0]
    bool set_41c = false;                        // byte[+0x41c]=1
    bool pending_token_callback = false;         // call 0x144e0e090(this, old token)
    std::uint32_t pending_token = 0;             // old dword[+0x1b0] passed in edx
    bool cleared_search_state = false;           // challenge / new-game rebuild clears retry snapshots
    bool broadcast_41a = false;                  // byte[+0x41a] 0 -> 1 + event broadcast (0x142302eb0)
};

struct RetrySaveState {
    // --- Raw subsystem bytes -------------------------------------------------
    std::uint32_t dword_1b0 = 0;
    bool byte_1b4 = false;
    bool byte_1b5 = false;
    bool byte_1b6 = false;
    bool byte_1b7 = false;
    bool byte_1b8 = false;
    bool byte_1d4 = false;
    int challenge_flag_3f0 = 0;  // byte [+0x3f0]
    bool flag_418 = false;
    bool flag_419 = false;
    bool demo_build = false;  // ShippingDemoFlag 0x144480680 (false in Shipping)

    RetrySnapshot previous_search;  // +0x1c0
    RetrySnapshot pending_copy;     // +0x1c8

    // Host bookkeeping for dword[+0x1d0] / dword[+0x26c]: the original copies
    // +0x1d0 -> +0x26c on RetryFromPreviousSearch success (0x144e0fca6..b1)
    // and in the reset ConsumedContinue (if bl) / RestoredLastBattle paths
    // (0x144e1081c, 0x144e10c11). 0x144e08ae0 sets dword[+0x1d0]=1.
    std::int32_t dword_1d0 = 0;
    std::int32_t dword_26c = 0;

    // Host bookkeeping bytes +0x41c/+0x41a written by retry helpers.
    bool flag_41c = false;
    bool flag_41a = false;

    // True after any RetryFrom*OnRetry command was applied. The default
    // SessionPolicies.retry_open_level_options uses the state flags while
    // engaged and keeps the legacy SessionContext mirror path otherwise.
    bool engaged = false;

    // --- Recovered commands --------------------------------------------------
    void retry_from_last_battle_on_retry();
    void retry_from_previous_search_on_retry();
    // snapshot_search_flag_280 is byte[copy+0x280] written by the search
    // snapshot helper 0x144e20ec0 (host input; see StoryScriptRunner::Options).
    void retry_from_search_on_retry(bool snapshot_search_flag_280);

    // 0x144e0fcd0 fallback tail shared by RetryFromPreviousSearch failures and
    // RetryFromLastBattle (the latter sets engaged itself).
    static void retry_from_last_battle_fallback(RetrySaveState& state);

    // --- Recovered ResetProgressForNewGame 0x144e106f0 ----------------------
    RetryResetResult reset_progress_for_new_game();
};

}  // namespace dg::gameplay::session
