// Generic settings model: audio, display, input, language categories.
// Field names/defaults are provisional until original-game settings clues
// (tasks b08/b07/b13) are confirmed; see docs/architecture/persistence.md.
#pragma once

#include <map>
#include <string>

#include "dg/save/codec.hpp"
#include "dg/save/error.hpp"
#include "dg/save/json.hpp"

namespace dg {
namespace save {

constexpr int kSettingsSchemaVersion = 1;

struct AudioSettings {
    double master_volume = 1.0;  // [0, 1]
    double bgm_volume = 0.8;     // [0, 1]
    double se_volume = 0.8;      // [0, 1]
    double voice_volume = 0.9;   // [0, 1]
    bool muted = false;
};

struct DisplaySettings {
    int width = 1920;            // [640, 7680]
    int height = 1080;           // [360, 4320]
    bool fullscreen = true;
    bool vsync = true;
    double brightness = 1.0;     // [0.5, 2.0]
    double ui_scale = 1.0;       // [0.5, 2.0]
};

struct InputSettings {
    double mouse_sensitivity = 1.0;    // [0.1, 5.0]
    double gamepad_sensitivity = 1.0;  // [0.1, 5.0]
    bool invert_y = false;
    bool vibration = true;
    std::string layout = "default";    // printable ASCII, 1..64 chars
    std::map<std::string, std::string> remaps;  // action -> binding, open set
};

struct LanguageSettings {
    std::string language = "en";  // lowercase tag: a-z start, [a-z0-9-], 2..16 chars
    bool subtitles = true;
    double text_speed = 1.0;      // [0.5, 2.0]
};

struct Settings {
    AudioSettings audio;
    DisplaySettings display;
    InputSettings input;
    LanguageSettings language;
};

bool operator==(const AudioSettings& a, const AudioSettings& b);
bool operator==(const DisplaySettings& a, const DisplaySettings& b);
bool operator==(const InputSettings& a, const InputSettings& b);
bool operator==(const LanguageSettings& a, const LanguageSettings& b);
bool operator==(const Settings& a, const Settings& b);
bool operator!=(const Settings& a, const Settings& b);

Settings default_settings();

// Clamps numeric ranges, replaces non-finite numbers, normalizes the language
// tag to lowercase and drops invalid layout/remap entries. Never fails.
void sanitize_settings(Settings& settings);

// Shape/type validation for the current settings payload schema. Unknown keys
// are ignored for forward compatibility; missing keys are allowed (defaults).
bool validate_settings_payload(const Json& payload, std::string& error);

// Sanitizes, then converts to the current settings JSON object.
Json settings_to_json(const Settings& settings);

// Strict on JSON types (wrong type is an error), tolerant on missing fields
// (defaults) and unknown fields (ignored); range values are clamped by
// sanitize_settings.
Result<Settings> settings_from_json(const Json& payload);

// SaveCodec configured for kind "settings", current schema version 1.
SaveCodec make_settings_codec();

}  // namespace save
}  // namespace dg
