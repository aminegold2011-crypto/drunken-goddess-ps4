// fix12 helper agent-9 (P93-12 host integration): saved-progress -> session
// bridge for F2 (BustBartender/T26 MarkFamWon polarity) and F7
// (Achievements/ending dedupe) across Continue / save-load.
//
// Recovered original save fields (BCS_SaveGame, GameData.sav):
//   * bHasWonAgainstFam (BoolProperty, required/persisted; save byte +0x1b8):
//     MarkFamWon 0x144e0d530 reads/writes this byte via [subsystem+0x3d8] and
//     returns TRUE only when the byte changes 0->1. ResetProgressForNewGame /
//     StartNewGameWithDifficulty reset 0x144e106f0 clears it only on the
//     ClearedToNewGame path, by discarding the old save (DeleteOldSave
//     0x144e11540 drops [subsystem+0x3d8] at 0x144e115d7) and rebuilding a
//     fresh save with +0x1b8=0; the retry-restore early returns preserve it,
//     and the Challenge tail 0x144e0ea8a writes save+0x1b8=1. The earlier
//     "clears at 0x144e1075a" note was a subobject misattribution: 0x144e1075a
//     writes [subsystem+0x1b8], not [save+0x1b8] (fix12 helper a49 audit).
//     Continue (PrepareNormalContinueFromTitle) does NOT clear it. Therefore
//     Continue from a save with bHasWonAgainstFam=true must seed session
//     fam_won=true so the next T26 selects CS_Battle_Win (MarkFamWon=false)
//     instead of CS_EVENT_010_00 (MarkFamWon=true).
//   * AchievedEndingIDs (ArrayProperty int32; save array +0x168): the native
//     BCS_PlayerProgressSubsystem array mirrors the saved array and
//     AchieveEnding 0x144e051a0 only appends when the id is absent.
//
// This header is dependency-light (dg_save typed models + session progress)
// and header-only so both the host RuntimeEngine and standalone host tests can
// use it without adding a new library target.
#pragma once

#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

#include "dg/save/bcs_save.hpp"
#include "dg/save/gameplay.hpp"
#include "gameplay/main_game_session.h"

namespace dg::gameplay::session {

struct SavedProgressBridge {
    // BCS_SaveGame.bHasWonAgainstFam ([save+0x1b8]).
    bool has_won_against_fam = false;
    // BCS_SaveGame.AchievedEndingIDs ([save+0x168]) as ints, order-preserving
    // first-seen dedupe (mirrors AchieveEnding 0x144e051a0).
    std::vector<int> achieved_ending_ids;
    // Diagnostics for the ProfileSave string-token mirror.
    std::size_t ending_token_count = 0;
    int skipped_ending_tokens = 0;
    int duplicate_ending_ids = 0;
};

// Strict base-10 int32 token parser (optional leading '-'); rejects empty,
// whitespace, non-digit and out-of-range tokens.
inline bool parse_saved_ending_token(const std::string& token, int* out) {
    if (token.empty() || out == nullptr) {
        return false;
    }
    std::size_t i = 0;
    bool negative = false;
    if (token[0] == '-') {
        negative = true;
        i = 1;
        if (i == token.size()) {
            return false;
        }
    }
    long long value = 0;
    for (; i < token.size(); ++i) {
        const char ch = token[i];
        if (ch < '0' || ch > '9') {
            return false;
        }
        value = value * 10 + static_cast<long long>(ch - '0');
        if (value > static_cast<long long>(std::numeric_limits<std::int32_t>::max()) + 1) {
            return false;
        }
    }
    if (negative) {
        value = -value;
    }
    if (value < static_cast<long long>(std::numeric_limits<std::int32_t>::min()) ||
        value > static_cast<long long>(std::numeric_limits<std::int32_t>::max())) {
        return false;
    }
    *out = static_cast<int>(value);
    return true;
}

inline void append_unique_ending(std::vector<int>* ids, int id, int* duplicates) {
    for (const int existing : *ids) {
        if (existing == id) {
            if (duplicates != nullptr) {
                ++*duplicates;
            }
            return;
        }
    }
    ids->push_back(id);
}

// Maps the recovered typed BCS_SaveGame (GVAS GameData.sav) F2/F7 fields.
inline SavedProgressBridge saved_progress_from_bcs_save(const dg::save::BcsSaveGame& save) {
    SavedProgressBridge out;
    out.has_won_against_fam = save.has_won_against_fam;
    out.ending_token_count = save.achieved_ending_ids.size();
    for (const std::int32_t id : save.achieved_ending_ids) {
        append_unique_ending(&out.achieved_ending_ids, static_cast<int>(id),
                             &out.duplicate_ending_ids);
    }
    return out;
}

// Maps the host ProfileSave mirror (r18/persistence profile.sav; the same
// fields playthrough.cpp maps into BCS_SaveGame.AchievedEndingIDs /
// bHasWonAgainstFam when writing GameData.sav).
inline SavedProgressBridge saved_progress_from_profile_save(
    const dg::save::ProfileSave& profile) {
    SavedProgressBridge out;
    out.has_won_against_fam = profile.has_won_against_fam;
    out.ending_token_count = profile.achieved_ending_ids.size();
    for (const std::string& token : profile.achieved_ending_ids) {
        int id = 0;
        if (!parse_saved_ending_token(token, &id)) {
            ++out.skipped_ending_tokens;
            continue;
        }
        append_unique_ending(&out.achieved_ending_ids, id, &out.duplicate_ending_ids);
    }
    return out;
}

// Seeds a session MemoryProgressService from a loaded save (call before
// entering/continuing the round; prepare_normal_continue_from_title() leaves
// the restored fields untouched). New Game and Retry's ClearedToNewGame
// rebuild recreate the save (fam_won -> false); Retry's retry-restore
// branches (0x144e106f0 early returns) preserve fam_won and the progress
// baseline, and the Challenge tail sets save+0x1b8=1 (0x144e0ea8a).
inline void restore_saved_progress(MemoryProgressService& progress,
                                   const SavedProgressBridge& saved) {
    progress.restore_saved_progress(saved.has_won_against_fam, saved.achieved_ending_ids);
}

} // namespace dg::gameplay::session
