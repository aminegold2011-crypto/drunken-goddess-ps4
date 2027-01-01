// Drunken Goddess Reflux PS4 port - recovered retry-save state machine
// (fix12 helper agent-6). See retry_save_state.h for the exe evidence map.
#include "gameplay/retry_save_state.h"

namespace dg::gameplay::session {

const char* retry_reset_branch_name(RetryResetBranch branch) {
    switch (branch) {
        case RetryResetBranch::Blocked: return "Blocked";
        case RetryResetBranch::Challenge: return "Challenge";
        case RetryResetBranch::PendingToken1b0: return "PendingToken1b0";
        case RetryResetBranch::ConsumedContinue: return "ConsumedContinue";
        case RetryResetBranch::RestoredLastBattle: return "RestoredLastBattle";
        case RetryResetBranch::ClearedToNewGame: return "ClearedToNewGame";
    }
    return "Unknown";
}

void RetrySaveState::retry_from_last_battle_fallback(RetrySaveState& state) {
    // 0x144e0fcd0..0x144e0fcec (also the body of 0x144e0f840):
    //   byte[+0x1b4]=1; byte[+0x1b6]=0; byte[+0x1b8]=0;
    //   qword[+0x1c8]=0; dword[+0x1b0]=0; ret.
    // +0x1c0 (previous_search), +0x1b5, +0x1b7 and +0x1d4 are left untouched.
    state.byte_1b4 = true;
    state.byte_1b6 = false;
    state.byte_1b8 = false;
    state.pending_copy = RetrySnapshot{};
    state.dword_1b0 = 0;
}

void RetrySaveState::retry_from_last_battle_on_retry() {
    engaged = true;
    // 0x144e0f840..0x144e0f864:
    //   byte[+0x1b4]=1; qword[+0x1c8]=0; dword[+0x1b0]=0;
    //   byte[+0x1b6]=0; byte[+0x1b8]=0; ret.
    retry_from_last_battle_fallback(*this);
}

void RetrySaveState::retry_from_previous_search_on_retry() {
    engaged = true;
    // 0x144e0f87a: rax = qword[this+0x1c0]; null -> 0x144e0fcd0 fallback.
    // 0x144e0f8c0: class check `test eax,0x10200000; jne 0x144e0fcd0`.
    // 0x144e0f8d7: byte[snapshot+0x280] == 0 -> inline fallback at 0x144e0f8e0.
    if (!previous_search.usable() || !previous_search.search_flag_280) {
        retry_from_last_battle_fallback(*this);
        return;
    }
    // 0x144e0f912..0x144e0f94d: deep copy snapshot into [+0x1c8].
    pending_copy = previous_search;
    pending_copy.present = true;
    pending_copy.class_valid = true;
    // 0x144e0f954..0x144e0f95e: if dword[copy+0x290] > 0 then
    // dword[copy+0x28c] = dword[copy+0x290] (signed jle skips the store).
    if (pending_copy.count_290 > 0) {
        pending_copy.count_28c = pending_copy.count_290;
    }
    // 0x144e0f96b..0x144e0f980.
    byte_1b6 = true;
    byte_1b8 = true;
    byte_1b4 = false;
    dword_1b0 = 0;
    // 0x144e0f98f..0x144e0fc74: copies snapshot save fields into save [+0x3d8]
    // and calls 0x144e11a60; host-level effect recorded by pending_copy.
    // 0x144e0fc79: byte[+0x41c]=1. 0x144e0fc80..0x144e0fca1: if byte[+0x41a]==0
    // then byte[+0x41a]=1 and broadcast event 0x142302eb0.
    flag_41c = true;
    if (!flag_41a) {
        flag_41a = true;
    }
    // 0x144e0fca6..0x144e0fcb1: dword[+0x26c] = dword[+0x1d0].
    dword_26c = dword_1d0;
    // 0x144e0fccb tail jmp 0x144e06510(this, 0) is a save/subsystem refresh
    // callback outside this state machine (documented host branch tag, not
    // executed).
}

void RetrySaveState::retry_from_search_on_retry(bool snapshot_search_flag_280) {
    engaged = true;
    // 0x144e0fd14: byte[+0x1b8]=0.
    byte_1b8 = false;
    // 0x144e0fd0a..0x144e0fd66: copy = deep copy save[+0x3d8] (0x1414efa90) or
    // new default save (0x144e04b30) when [+3d8] is null; qword[+0x1c8]=copy.
    // 0x144e0fd70 call 0x144e13730(this, copy) fills the save copy from `this`,
    // then the vtable search subsystem snapshot (0x144e20ec0) writes the
    // search-state block at copy+0x280 when present/valid/byte[obj+0xc8]==0.
    // The resulting byte[copy+0x280] is supplied by the host caller.
    pending_copy = RetrySnapshot{};
    pending_copy.present = true;
    pending_copy.class_valid = true;
    pending_copy.search_flag_280 = snapshot_search_flag_280;
    // 0x144e0fdcf..0x144e0fdd6: byte[+0x1b6] = byte[copy+0x280].
    byte_1b6 = snapshot_search_flag_280;
    // 0x144e0fddc: byte[+0x1b4]=0. 0x144e0fde3: dword[+0x1b0]=0.
    // +0x1b5, +0x1b7, +0x1c0 and +0x1d4 are untouched.
    byte_1b4 = false;
    dword_1b0 = 0;
}

RetryResetResult RetrySaveState::reset_progress_for_new_game() {
    RetryResetResult result;
    // 0x144e10708 call 0x144480680 (ShippingDemoFlag); if (!demo &&
    // byte[+0x3f0]==1) tail-jump 0x144e0e970 (0x144e1071d..0x144e10727).
    if (!demo_build && (challenge_flag_3f0 & 0xFF) == 1) {
        result.branch = RetryResetBranch::Challenge;
        // 0x144e0e985..0x144e0e9a5 rechecks demo and +0x3f0, then
        // `cmp byte[+0x419], al (0); jne 0x144e0eb34` returns 0. byte[+0x418]
        // is NOT checked on this path (the 0x144e1072c guard is bypassed).
        if (flag_419) {
            result.returned_true = false;
            return result;
        }
        // 0x144e0e9f2 call 0x144e08ae0: clears byte[+0x41c], qword[+0x1b0]
        // (dword 1b0 + bytes 1b4..1b7), byte[+0x1b8], qword[+0x1c8],
        // qword[+0x1c0], byte[+0x1d4]; sets dword[+0x1d0]=1.
        dword_1b0 = 0;
        byte_1b4 = false;
        byte_1b5 = false;
        byte_1b6 = false;
        byte_1b7 = false;
        byte_1b8 = false;
        previous_search = RetrySnapshot{};
        pending_copy = RetrySnapshot{};
        byte_1d4 = false;
        dword_1d0 = 1;
        flag_41c = false;
        // Save/default rebuild (0x144e04b30, 0x144e04bc0, 0x144e09d30) is the
        // save subsystem outside this model; host assumes a valid save object.
        result.cleared_search_state = true;
        // 0x144e0eaf5/0x144e0eafc: byte[+0x1d4]=1, byte[+0x232]=0.
        byte_1d4 = true;
        // 0x144e0eaee..0x144e0eb1b: if byte[+0x41a]==0 set it and broadcast
        // (0x144e08ae0 leaves +0x41a==0 before this check).
        if (!flag_41a) {
            result.broadcast_41a = true;
        }
        flag_41a = true;
        result.set_41c = false;
        result.returned_true = true;  // al=1 at 0x144e0eb20
        return result;
    }
    // 0x144e1072c/0x144e10739: guard bytes return 0 (Blocked).
    if (flag_418 || flag_419) {
        result.branch = RetryResetBranch::Blocked;
        result.returned_true = false;
        return result;
    }
    // 0x144e10746..0x144e1077f: pending retry token.
    if (dword_1b0 != 0) {
        const std::uint32_t old_token = dword_1b0;
        // 0x144e10750 word[+0x1b6]=0 (1b6/1b7), byte[+0x1b8]=0,
        // qword[+0x1c8]=0, dword[+0x1b0]=0.
        byte_1b6 = false;
        byte_1b7 = false;
        byte_1b8 = false;
        pending_copy = RetrySnapshot{};
        dword_1b0 = 0;
        // 0x144e1076e call 0x144e0e090(this, old_token): separate level/state
        // callback, recorded as a host branch tag, not executed.
        result.branch = RetryResetBranch::PendingToken1b0;
        result.pending_token_callback = true;
        result.pending_token = old_token;
        result.returned_true = true;
        return result;
    }
    // 0x144e10788..0x144e1082f: search pending on a usable copy.
    if (byte_1b6 && pending_copy.usable()) {
        const bool bl = byte_1b8;
        // 0x144e107f5 word[+0x1b6]=0x0100 (1b6=0, 1b7=1); +0x1d4=0; +0x1b5=0;
        // +0x1b8=0.
        byte_1b6 = false;
        byte_1b7 = true;
        byte_1d4 = false;
        byte_1b5 = false;
        byte_1b8 = false;
        result.branch = RetryResetBranch::ConsumedContinue;
        result.dispatched_retry_restore = true;  // call 0x144e05f80(this, +0x1c8, bl)
        if (bl) {
            // 0x144e10818..0x144e10822: dword[+0x26c]=dword[+0x1d0].
            dword_26c = dword_1d0;
            result.shifted_26c_from_1d0 = true;
        }
        // 0x144e10828 qword[+0x1c8]=0; +0x1c0 is left untouched.
        pending_copy = RetrySnapshot{};
        result.returned_true = true;  // al=1 at 0x144e1082f
        return result;
    }
    // 0x144e10844..0x144e1084b: +0x1d4=0, +0x1b7=0.
    byte_1d4 = false;
    byte_1b7 = false;
    // 0x144e10852..0x144e10ca4: last-battle retry pending.
    if (byte_1b4) {
        // 0x144e10866 word[+0x1b4]=0x0100 (1b4=0, 1b5=1).
        byte_1b4 = false;
        byte_1b5 = true;
        result.branch = RetryResetBranch::RestoredLastBattle;
        if (previous_search.usable()) {
            // 0x144e108b4..0x144e10c17: restore previous-search save fields
            // into save[+0x3d8], restore dword[+0x1d0], then
            // dword[+0x26c]=dword[+0x1d0] (0x144e10c11..17).
            result.restored_previous_search_save = true;
            dword_26c = dword_1d0;
            result.shifted_26c_from_1d0 = true;
            // 0x144e10c1d..0x144e10c74 clears save+0x280 search state.
        }
        // 0x144e10c95..0x144e10c9f: byte[+0x41c]=1; call 0x144e0d290 (host
        // branch tag); return true.
        flag_41c = true;
        result.set_41c = true;
        result.returned_true = true;
        return result;
    }
    // 0x144e10ca9..0x144e11528: no pending retry -> new-game rebuild.
    pending_copy = RetrySnapshot{};
    previous_search = RetrySnapshot{};
    // 0x144e10d17 word[+0x1b5]=0 (clears 1b5/1b6).
    byte_1b5 = false;
    byte_1b6 = false;
    result.branch = RetryResetBranch::ClearedToNewGame;
    result.cleared_search_state = true;
    result.returned_true = true;  // save rebuild assumes non-null save
    return result;
}

}  // namespace dg::gameplay::session
