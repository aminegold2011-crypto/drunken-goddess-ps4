// b08-reconciled settings schema (GameUserSettings), legacy d09 v1 -> v2
// migration and typed DGRS persistence store.
//
// Field names come from task b08's original-build evidence (confirmed exe
// strings / config lines or explicitly marked hypotheses). Types, ranges and
// defaults marked "guessed" in docs/architecture/save_schema_evidence.md are
// clean-room choices because b08 could not decode native UPROPERTY types.
// This format is NOT compatible with the original game's settings files.
#pragma once

#include <array>
#include <map>
#include <string>
#include <vector>

#include "dg/save/codec.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/json.hpp"
#include "dg/save/settings.hpp"
#include "dg/save/store.hpp"

namespace dg {
namespace save {

constexpr int kLegacySettingsSchemaVersion = 1;   // d09 generic Settings
constexpr int kGameUserSettingsSchemaVersion = 2; // b08-reconciled payload

// EBCS_TextSpeedType semantic member names (b08: confirmed enum members,
// numeric values not decoded; stored by semantic name).
constexpr const char* kTextSpeedSlow = "Slow";
constexpr const char* kTextSpeedNormal = "Normal";
constexpr const char* kTextSpeedFast = "Fast";
constexpr const char* kTextSpeedMaximum = "Maximum";

// EBCS_ScreenResolutionType semantic member names (b08: confirmed members,
// numeric values not decoded).
constexpr const char* kResolution480p = "480p";
constexpr const char* kResolution576p = "576p";
constexpr const char* kResolution720p = "720p";
constexpr const char* kResolution900p = "900p";
constexpr const char* kResolution1080p = "1080p";
constexpr const char* kResolution1440p = "1440p";
constexpr const char* kResolution4K = "4K";

constexpr size_t kMaxKeyMappingEntries = 256;
constexpr size_t kMaxKeyFieldLength = 64;

// 15 SupportedLanguages CultureName values from DefaultGame.ini (b08).
const std::array<const char*, 15>& supported_culture_names();
const std::array<const char*, 7>& screen_resolution_names();

// Case-insensitive canonicalization to one of the 15 culture names
// (e.g. "pt-br" -> "pt-BR", "zh-hans" -> "zh-Hans"). Returns "" if unknown.
std::string canonical_culture_name(const std::string& value);
bool is_supported_culture_name(const std::string& value);

// Candidate keyboard support structs. b08 observed BCS_KeyMapping /
// BCS_KeySwap and candidate field tokens FromKey/KeyA/KeyB (owner
// association hypothesized). Reserved on controller-only PS4 play.
struct KeyMapping {
    std::string from_key;
    std::string key_a;
    std::string key_b;
};

struct KeySwap {
    std::string key_a;
    std::string key_b;
};

bool operator==(const KeyMapping& a, const KeyMapping& b);
bool operator==(const KeySwap& a, const KeySwap& b);

struct GameUserSettings {
    // --- BCS_GameUserSettings fields (b08 confirmed names) ---
    std::string text_speed_type = kTextSpeedNormal;
    int sound_volume_master = 100;  // 0..100 (b08 DefaultVolume=100)
    int sound_volume_bgm = 100;     // 0..100
    int sound_volume_se = 100;      // 0..100
    int sound_volume_voice = 100;   // 0..100
    double look_sensitivity_mouse = 1.0;    // guessed range [0.1, 5.0]
    double look_sensitivity_gamepad = 1.0;  // guessed range [0.1, 5.0]
    bool special_screen_effect = true;      // guessed default
    double search_field_of_view = 90.0;     // guessed range [60, 120]
    double search_move_speed_percent = 100.0;  // guessed range [10, 200]
    bool invert_look_y_mouse = false;
    bool invert_look_y_gamepad = false;
    int move_key_preset = 0;  // keyboard/PC reserved; guessed default
    std::string borderless_render_resolution = kResolution1080p;  // PC reserved
    double dialogue_text_speed_scale = 1.0;  // guessed range [0.5, 2.0]
    bool dialogue_ignore_user_text_speed = false;
    bool bacchus_defaults_applied = false;
    bool move_key_preset_initialized = false;
    std::vector<KeyMapping> key_mappings;  // keyboard/PC reserved
    std::vector<KeySwap> key_swaps;        // keyboard/PC reserved
    bool auto_select_layout_keys = false;  // guessed default

    // --- inferred display indices (b08 hypothesized names) ---
    int frame_rate_index = 0;   // guessed bounds [0, 64]
    int window_mode_index = 0;  // guessed bounds [0, 64]
    int quality_index = 0;      // b08 hypothesized [0, 3]

    // --- selected engine UGameUserSettings base fields (PC compatibility /
    // benchmark cache; not exposed as user settings on PS4) ---
    int resolution_size_x = 1920;
    int resolution_size_y = 1080;
    int last_user_confirmed_resolution_size_x = 1920;
    int last_user_confirmed_resolution_size_y = 1080;
    int preferred_fullscreen_mode = 0;  // guessed UE enum: 0 fullscreen, 1 borderless, 2 windowed
    double frame_rate_limit = 0.0;      // UE convention: 0 = unlimited
    bool use_vsync = true;              // guessed default
    int audio_quality_level = 0;
    bool use_dynamic_resolution = false;
    double last_cpu_benchmark_result = 0.0;  // guessed default
    double last_gpu_benchmark_result = 0.0;  // guessed default

    // --- language mirror (b08 ps4_storage_plan; storage location hypothesized) ---
    std::string language = "en";  // one of the 15 canonical culture names
};

bool operator==(const GameUserSettings& a, const GameUserSettings& b);
bool operator!=(const GameUserSettings& a, const GameUserSettings& b);

GameUserSettings default_game_user_settings();

// Clamps numeric ranges, replaces non-finite values, canonicalizes enums and
// the culture name, filters/truncates key mapping arrays. Never fails.
void sanitize_game_user_settings(GameUserSettings& settings);

// Shape/type validation for a v2 GameUserSettings payload. Missing keys are
// allowed (defaults); unknown keys are ignored; key arrays are capped at 256.
bool validate_game_user_settings_payload(const Json& payload, std::string& error);

Json game_user_settings_to_json(const GameUserSettings& settings);
Result<GameUserSettings> game_user_settings_from_json(const Json& payload);

// Deterministic legacy d09 settings v1 -> v2 conversion. Unmapped legacy
// fields (muted, brightness, ui_scale, vibration, layout, remaps, subtitles)
// are dropped; volumes scale [0,1] -> 0..100; text_speed maps to a text speed
// type by guessed thresholds.
GameUserSettings game_user_settings_from_legacy_v1(const Settings& legacy);

// DgrsCodec migration hook payload v1 (d09 settings layout) -> v2
// (GameUserSettings layout). Replaces payload with the v2 JSON object.
bool migrate_legacy_settings_payload(Json& payload, std::string& error);

// kind "settings", current payload schema version 2, validator + v1->v2
// migration registered.
DgrsCodec make_game_user_settings_codec();

struct GameUserSettingsLoadOutcome {
    GameUserSettings settings;
    LoadStatus status = LoadStatus::IoFailure;
    ErrorCode error = ErrorCode::Ok;
    std::string detail;
    bool used_defaults = true;
};

// Typed DGRS settings store. In addition to normal DGRS load/recovery it
// auto-imports a legacy d09 FNV JSON settings envelope found at the path:
// migrates v1 -> v2, rotates the legacy bytes to "<path>.bak" (when backups
// are enabled) and rewrites the primary as a DGRS file.
class GameUserSettingsStore {
public:
    explicit GameUserSettingsStore(std::string path, StoreOptions options = {});

    GameUserSettingsLoadOutcome load() const;
    Result<void> save(const GameUserSettings& settings) const;

    const DgrsStore& store() const { return store_; }
    const std::string& path() const { return store_.primary_path(); }

private:
    DgrsStore store_;
    StoreOptions options_;
};

}  // namespace save
}  // namespace dg
