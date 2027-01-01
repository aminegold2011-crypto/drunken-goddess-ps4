#include "dg/persistence/slot.hpp"

#include <algorithm>
#include <cstdint>
#include <string>

#include "dg/persistence/paths.hpp"

namespace dg {
namespace persistence {

namespace {

constexpr size_t kMaxSlotTimestampLength = 64;

bool is_control(unsigned char c) { return c < 0x20 || c == 0x7F; }

// Strips ASCII control characters and truncates to max_bytes without cutting
// a UTF-8 code point in half.
void sanitize_text(std::string& value, size_t max_bytes) {
    std::string clean;
    clean.reserve(std::min(value.size(), max_bytes));
    for (unsigned char c : value) {
        if (!is_control(c)) clean.push_back(static_cast<char>(c));
    }
    if (clean.size() > max_bytes) {
        size_t cut = max_bytes;
        // Back off continuation bytes (10xxxxxx) so we end on a lead byte.
        while (cut > 0 && (static_cast<unsigned char>(clean[cut]) & 0xC0) == 0x80) {
            --cut;
        }
        clean.resize(cut);
    }
    value = std::move(clean);
}

bool valid_text(const std::string& value, size_t max_bytes) {
    if (value.size() > max_bytes) return false;
    for (unsigned char c : value) {
        if (is_control(c)) return false;
    }
    return true;
}

int clamp_int(int value, int lo, int hi) {
    return value < lo ? lo : (value > hi ? hi : value);
}

bool read_optional_string(const dg::save::Json::Object& obj, const char* key,
                          std::string& out, size_t max_len, const std::string& path,
                          std::string& error) {
    const auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_string()) {
        error = path + "." + key + " must be a string";
        return false;
    }
    if (!valid_text(it->second.as_string(), max_len)) {
        error = path + "." + key + " must be <= " + std::to_string(max_len) +
                " bytes without control characters";
        return false;
    }
    out = it->second.as_string();
    return true;
}

bool read_optional_int(const dg::save::Json::Object& obj, const char* key, int& out,
                       int lo, int hi, const std::string& path, std::string& error) {
    const auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_integer()) {
        error = path + "." + key + " must be an integer";
        return false;
    }
    const int64_t value = it->second.as_int();
    if (value < static_cast<int64_t>(lo) || value > static_cast<int64_t>(hi)) {
        error = path + "." + key + " must be in [" + std::to_string(lo) + ", " +
                std::to_string(hi) + "]";
        return false;
    }
    out = static_cast<int>(value);
    return true;
}

}  // namespace

bool operator==(const SaveSlot& a, const SaveSlot& b) {
    return a.slot == b.slot && a.saved_at == b.saved_at && a.label == b.label &&
           a.play_time_seconds == b.play_time_seconds && a.profile == b.profile &&
           a.challenge == b.challenge;
}

bool operator!=(const SaveSlot& a, const SaveSlot& b) { return !(a == b); }

bool operator==(const SaveSlotSummary& a, const SaveSlotSummary& b) {
    return a.slot == b.slot && a.saved_at == b.saved_at && a.label == b.label &&
           a.play_time_seconds == b.play_time_seconds &&
           a.clear_round_index == b.clear_round_index && a.player_level == b.player_level &&
           a.coins == b.coins;
}

SaveSlot default_save_slot(int slot) {
    SaveSlot s;
    s.slot = clamp_int(slot, 0, kMaxSaveSlots - 1);
    s.profile = dg::save::default_profile_save();
    s.challenge = dg::save::default_challenge_save();
    return s;
}

SaveSlotSummary summarize_save_slot(const SaveSlot& slot) {
    SaveSlot s = slot;
    sanitize_save_slot(s);
    SaveSlotSummary summary;
    summary.slot = s.slot;
    summary.saved_at = s.saved_at;
    summary.label = s.label;
    summary.play_time_seconds = s.play_time_seconds;
    summary.clear_round_index = s.profile.clear_round_index;
    summary.player_level = s.profile.player_level;
    summary.coins = s.profile.coins;
    return summary;
}

void sanitize_save_slot(SaveSlot& slot) {
    slot.slot = clamp_int(slot.slot, 0, kMaxSaveSlots - 1);
    sanitize_text(slot.saved_at, kMaxSlotTimestampLength);
    sanitize_text(slot.label, kMaxSlotLabelLength);
    slot.play_time_seconds = clamp_int(slot.play_time_seconds, 0, kMaxPlayTimeSeconds);
    dg::save::sanitize_profile_save(slot.profile);
    dg::save::sanitize_challenge_save(slot.challenge);
}

bool validate_save_slot_payload(const dg::save::Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "slot payload must be a JSON object";
        return false;
    }
    const auto& obj = payload.as_object();
    const std::string path = "slot";
    std::string text;
    int number = 0;
    if (!read_optional_string(obj, "savedAt", text, kMaxSlotTimestampLength, path, error) ||
        !read_optional_string(obj, "label", text, kMaxSlotLabelLength, path, error) ||
        !read_optional_int(obj, "slot", number, 0, kMaxSaveSlots - 1, path, error) ||
        !read_optional_int(obj, "playTimeSeconds", number, 0, kMaxPlayTimeSeconds, path,
                           error)) {
        return false;
    }
    const auto profile = obj.find("profile");
    if (profile != obj.end()) {
        std::string profile_error;
        if (!dg::save::validate_profile_payload(profile->second, profile_error)) {
            error = "slot.profile: " + profile_error;
            return false;
        }
    }
    const auto challenge = obj.find("challenge");
    if (challenge != obj.end()) {
        std::string challenge_error;
        if (!dg::save::validate_challenge_payload(challenge->second, challenge_error)) {
            error = "slot.challenge: " + challenge_error;
            return false;
        }
    }
    return true;
}

dg::save::Json save_slot_to_json(const SaveSlot& slot) {
    SaveSlot s = slot;
    sanitize_save_slot(s);

    dg::save::Json root = dg::save::Json::object();
    root.set("slot", s.slot);
    root.set("savedAt", s.saved_at);
    root.set("label", s.label);
    root.set("playTimeSeconds", s.play_time_seconds);
    root.set("profile", dg::save::profile_to_json(s.profile));
    root.set("challenge", dg::save::challenge_to_json(s.challenge));
    return root;
}

dg::save::Result<SaveSlot> save_slot_from_json(const dg::save::Json& payload) {
    if (!payload.is_object()) {
        return dg::save::Result<SaveSlot>::failure(
            dg::save::ErrorCode::ValidationFailed, "slot payload must be a JSON object");
    }
    const auto& obj = payload.as_object();
    const std::string path = "slot";
    SaveSlot s = default_save_slot(0);
    std::string error;
    if (!read_optional_int(obj, "slot", s.slot, 0, kMaxSaveSlots - 1, path, error)) {
        // Shape-valid out-of-range integer values are clamped like r04
        // from_json helpers only when the field is an integer; wrong types
        // are rejected by read_optional_int above.
        const auto it = obj.find("slot");
        if (it != obj.end() && it->second.is_integer()) {
            const int64_t value = it->second.as_int();
            s.slot = value < 0 ? 0
                               : (value >= kMaxSaveSlots ? kMaxSaveSlots - 1
                                                         : static_cast<int>(value));
            error.clear();
        } else {
            return dg::save::Result<SaveSlot>::failure(
                dg::save::ErrorCode::ValidationFailed, error);
        }
    }
    if (!read_optional_string(obj, "savedAt", s.saved_at, kMaxSlotTimestampLength, path,
                              error) ||
        !read_optional_string(obj, "label", s.label, kMaxSlotLabelLength, path, error)) {
        return dg::save::Result<SaveSlot>::failure(dg::save::ErrorCode::ValidationFailed,
                                                   error);
    }
    if (!read_optional_int(obj, "playTimeSeconds", s.play_time_seconds, 0,
                           kMaxPlayTimeSeconds, path, error)) {
        const auto it = obj.find("playTimeSeconds");
        if (it != obj.end() && it->second.is_integer()) {
            const int64_t value = it->second.as_int();
            s.play_time_seconds =
                value < 0 ? 0
                          : (value > kMaxPlayTimeSeconds ? kMaxPlayTimeSeconds
                                                         : static_cast<int>(value));
        } else {
            return dg::save::Result<SaveSlot>::failure(
                dg::save::ErrorCode::ValidationFailed, error);
        }
    }
    const auto profile = obj.find("profile");
    if (profile != obj.end()) {
        auto parsed = dg::save::profile_from_json(profile->second);
        if (!parsed.ok()) {
            return dg::save::Result<SaveSlot>::failure(parsed.error().code,
                                                       "slot.profile: " + parsed.error().message);
        }
        s.profile = parsed.take();
    }
    const auto challenge = obj.find("challenge");
    if (challenge != obj.end()) {
        auto parsed = dg::save::challenge_from_json(challenge->second);
        if (!parsed.ok()) {
            return dg::save::Result<SaveSlot>::failure(
                parsed.error().code, "slot.challenge: " + parsed.error().message);
        }
        s.challenge = parsed.take();
    }
    sanitize_save_slot(s);
    return dg::save::Result<SaveSlot>::success(std::move(s));
}

dg::save::DgrsCodec make_save_slot_codec() {
    return dg::save::DgrsCodec("slot", kSlotSchemaVersion, &validate_save_slot_payload);
}

const char* slot_state_name(SlotState state) {
    switch (state) {
        case SlotState::Empty: return "Empty";
        case SlotState::Valid: return "Valid";
        case SlotState::Corrupt: return "Corrupt";
        case SlotState::UnsupportedVersion: return "UnsupportedVersion";
        case SlotState::IoError: return "IoError";
    }
    return "Unknown";
}

}  // namespace persistence
}  // namespace dg
