// Runtime save-slot model, DGRS schema and read-only slot inspection (r28).
//
// Slots are clean-room, self-contained save games stored as DGRS files:
//   <root>/save/slots/slot_<n>.sav      (DGRS payload schema kind "slot", v1)
// Payload (JSON, deterministic key order, schemaVersion injected by DGRS):
//   {
//     "schemaVersion": 1,
//     "slot": <0..15>,
//     "savedAt": "<timestamp string, <=64 chars, optional>",
//     "label": "<display label, <=128 bytes, optional>",
//     "playTimeSeconds": <0..1e9>,
//     "profile": { ...ProfileSave fields (r04)... },
//     "challenge": { ...ChallengeSave fields (r04)... }
//   }
// The slot index inside the payload must match the file name (enforced by
// PersistenceService::load_slot). Original game slot layout is unresolved
// (b08/b15 u4); this schema is NOT compatible with the original UE saves.
#pragma once

#include <cstddef>
#include <string>

#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/json.hpp"

namespace dg {
namespace persistence {

constexpr int kSlotSchemaVersion = 1;
constexpr size_t kMaxSlotLabelLength = 128;
constexpr int kMaxPlayTimeSeconds = 1000000000;

struct SaveSlot {
    int slot = 0;
    std::string saved_at;
    std::string label;
    int play_time_seconds = 0;
    dg::save::ProfileSave profile;
    dg::save::ChallengeSave challenge;
};

bool operator==(const SaveSlot& a, const SaveSlot& b);
bool operator!=(const SaveSlot& a, const SaveSlot& b);

// Lightweight list-view summary derived from a slot.
struct SaveSlotSummary {
    int slot = 0;
    std::string saved_at;
    std::string label;
    int play_time_seconds = 0;
    int clear_round_index = 0;
    int player_level = 0;
    int coins = 0;
};

bool operator==(const SaveSlotSummary& a, const SaveSlotSummary& b);

SaveSlot default_save_slot(int slot = 0);
SaveSlotSummary summarize_save_slot(const SaveSlot& slot);

// Clamps slot to 0..15, play_time_seconds to 0..kMaxPlayTimeSeconds, strips
// control characters/truncates saved_at (64) and label (128), and sanitizes
// the embedded profile/challenge saves. Never fails.
void sanitize_save_slot(SaveSlot& slot);

// Shape/type validation for the current slot payload schema. Rejects
// out-of-range integers and non-printable/oversized text; unknown keys are
// ignored and missing optional sections default.
bool validate_save_slot_payload(const dg::save::Json& payload, std::string& error);

dg::save::Json save_slot_to_json(const SaveSlot& slot);
dg::save::Result<SaveSlot> save_slot_from_json(const dg::save::Json& payload);

// DGRS codec: kind "slot", current payload schema version 1.
dg::save::DgrsCodec make_save_slot_codec();

enum class SlotState {
    Empty,              // no primary or backup file
    Valid,              // primary (or backup when primary is missing) decodes
    Corrupt,            // bytes present but invalid / wrong slot / bad schema
    UnsupportedVersion, // payload schemaVersion newer than kSlotSchemaVersion
    IoError,            // present but unreadable / oversized
};

const char* slot_state_name(SlotState state);

// Read-only slot inspection result (list_slots never writes or quarantines).
struct SlotInfo {
    int slot = 0;
    SlotState state = SlotState::Empty;
    SaveSlotSummary summary;
    std::string detail;
};

}  // namespace persistence
}  // namespace dg
