// Real UE 5.8 config INI reader/writer and typed mapping for the original
// game's GameUserSettings.ini (observed at
// %LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini).
//
// The document model is line based and lossless: comments, blank lines,
// key order, section order and per-line endings are preserved verbatim unless
// a key is explicitly modified.  Typed BCS fields come from the recovered
// BCS_GameUserSettings class (probe32 defaults) and the observed
// [/Script/Bacchus.BCS_GameUserSettings] section.  Inherited UGameUserSettings
// keys, ScalabilityGroups and other sections stay in the document and are
// reported as unknown_keys by the typed reader instead of being dropped or
// guessed.
#pragma once

#include <cstddef>
#include <string>
#include <string_view>
#include <vector>

#include "dg/save/bcs_save.hpp"
#include "dg/save/error.hpp"

namespace dg {
namespace save {

constexpr const char* kBcsGameUserSettingsIniSection =
    "/Script/Bacchus.BCS_GameUserSettings";
constexpr const char* kBcsScalabilityGroupsIniSection = "ScalabilityGroups";

struct IniLine {
    enum class Kind {
        Blank,
        Comment,
        Section,
        KeyValue,
    };

    Kind kind = Kind::Blank;
    std::string raw;               // exact line text without EOL
    std::string eol;               // exact line terminator ("", "\n", "\r\n", "\r")
    std::string name;              // section name (Section) or key (KeyValue)
    std::string value;             // raw value after '=' (KeyValue)
    bool dirty = false;            // regenerate raw from name/value when true
};

class IniDocument {
public:
    // Detected newline style used for newly inserted lines (default "\r\n").
    std::string newline = "\r\n";
    std::vector<IniLine> lines;

    // Strict parser: every non-blank, non-comment line must be either a
    // well-formed "[section]" header or "key=value".  Malformed input returns
    // ErrorCode::ParseError with the 1-based line number.
    static Result<IniDocument> parse(std::string_view bytes);

    // Serializes lines verbatim (regenerating "key=value" for modified keys).
    std::string serialize() const;

    bool has_section(std::string_view section) const;
    size_t section_count() const;

    // First KeyValue with the exact key inside the named section.
    const IniLine* find(std::string_view section, std::string_view key) const;
    std::string get(std::string_view section, std::string_view key,
                    const std::string& default_value = {}) const;

    // Updates the first matching key in the named section.  Returns false when
    // the section or key does not exist (or value contains a newline).
    bool set(std::string_view section, std::string_view key, std::string_view value);

    // Adds "key=value" after the last KeyValue of an existing section.  When
    // add_section is true and the section is absent, a new section (with a
    // separating blank line) is appended.  Returns false on invalid input.
    bool add_key(std::string_view section, std::string_view key, std::string_view value,
                 bool add_section = false);

    // All keys in the named section in file order.
    std::vector<std::string> keys(std::string_view section) const;
};

// Runtime/machine-derived values for the fresh original-layout
// GameUserSettings.ini writer.  Three live original Windows captures
// (boot1/boot2/boot3: 2232/2232/2231 B, 4 sections, 72 key lines, 81 CRLF
// lines, leading ;METADATA, trailing blank) establish the layout, section/key
// order and constant defaults, while ScalabilityGroups, display/resolution,
// FrameRateLimit and benchmark results are derived from the running machine.
// Those values are explicit inputs here; defaults are neutral zeros (never
// captured benchmark/display data).  BorderlessRenderResolution remains a
// BcsGameUserSettings field (class default (0,0)): the caller passes the
// active render resolution in settings.
struct FreshSettingsIniRuntime {
    // [ScalabilityGroups] (12 keys, observed order)
    float sg_resolution_quality = 0.0f;
    int32_t sg_view_distance_quality = 0;
    int32_t sg_anti_aliasing_quality = 0;
    int32_t sg_shadow_quality = 0;
    int32_t sg_global_illumination_quality = 0;
    int32_t sg_reflection_quality = 0;
    int32_t sg_post_process_quality = 0;
    int32_t sg_texture_quality = 0;
    int32_t sg_effects_quality = 0;
    int32_t sg_foliage_quality = 0;
    int32_t sg_shading_quality = 0;
    int32_t sg_landscape_quality = 0;
    // [/Script/Bacchus.BCS_GameUserSettings] inherited UGameUserSettings keys
    bool use_vsync = false;
    bool use_dynamic_resolution = false;
    int32_t resolution_size_x = 0;
    int32_t resolution_size_y = 0;
    int32_t last_user_confirmed_resolution_size_x = 0;
    int32_t last_user_confirmed_resolution_size_y = 0;
    int32_t fullscreen_mode = 0;
    int32_t last_confirmed_fullscreen_mode = 0;
    int32_t preferred_fullscreen_mode = 0;
    std::string display_id;
    int32_t display_index = -1;
    std::string last_user_confirmed_display_id;
    int32_t last_user_confirmed_display_index = -1;
    float frame_rate_limit = 0.0f;
    float dynamic_resolution_frame_target = 0.0f;
    int32_t desired_screen_width = 0;
    int32_t desired_screen_height = 0;
    int32_t last_user_confirmed_desired_screen_width = 0;
    int32_t last_user_confirmed_desired_screen_height = 0;
    float last_recommended_screen_width = -1.0f;
    float last_recommended_screen_height = -1.0f;
    float last_cpu_benchmark_result = 0.0f;
    float last_gpu_benchmark_result = 0.0f;
    // Observed live shape: 2 CPU steps, 7 GPU steps (values are run-derived).
    std::vector<float> last_cpu_benchmark_steps = {0.0f, 0.0f};
    std::vector<float> last_gpu_benchmark_steps = {0.0f, 0.0f, 0.0f,
                                                   0.0f, 0.0f, 0.0f, 0.0f};
    float last_gpu_benchmark_multiplier = 1.0f;
    bool use_hdr_display_output = false;
    bool use_hdr_display_calibration = false;
    int32_t hdr_display_output_nits = 1000;
    float hdr_paper_white_nits = 203.0f;
    float hdr_ui_luminance_nits = 203.0f;
    bool is_hdr_ui_luminance_separate = false;
    // [/Script/Engine.GameUserSettings]
    bool use_desired_screen_height = false;
    // [/Script/Bacchus.BCS_UserSettingsSubsystem]
    std::string last_window_title = "Drunken Goddess Reflux";
};

// Reads BCS_GameUserSettings from [/Script/Bacchus.BCS_GameUserSettings].
// Missing keys keep the recovered class default; malformed values and unknown
// enum members return ErrorCode::ValidationFailed.  Keys outside the 18
// recovered BCS properties (e.g. inherited UGameUserSettings keys) are
// reported through unknown_keys and left untouched in the document.
Result<BcsGameUserSettings> bcs_game_user_settings_from_ini(
    const IniDocument& document, std::vector<std::string>* unknown_keys = nullptr);

// Writes the observed fresh-install document layout into an empty document:
// ;METADATA comment, [ScalabilityGroups] (12 keys),
// [/Script/Bacchus.BCS_GameUserSettings] (16 observed BCS keys + 42 inherited
// UGameUserSettings keys), [/Script/Engine.GameUserSettings] (1 key),
// [/Script/Bacchus.BCS_UserSettingsSubsystem] (LastWindowTitle); all lines
// CRLF with a trailing blank line.  runtime supplies machine/run-derived
// values (neutral FreshSettingsIniRuntime{} defaults when null).  Returns
// ErrorCode::ValidationFailed when the document is not empty, an enum value is
// invalid, or a runtime float is non-finite / a string contains a newline.
Result<void> write_fresh_bcs_game_user_settings_ini(
    IniDocument& document, const BcsGameUserSettings& settings,
    const FreshSettingsIniRuntime* runtime = nullptr);

// Writes typed values into [/Script/Bacchus.BCS_GameUserSettings].
// Empty document + create_if_missing: writes the full fresh original layout
// via write_fresh_bcs_game_user_settings_ini() (runtime supplies the
// machine-derived values).  Non-empty document: the 16 keys observed in the
// original GameUserSettings.ini are updated/added in observed order;
// DialogueTextSpeedScale and bDialogueIgnoreUserTextSpeed are updated only
// when the file already carries them (they are absent from the observed
// original INI even though they exist on the class).  If the section is absent
// and create_if_missing is true, a new section is appended with the 16
// observed keys.  Other sections/lines are preserved.
Result<void> apply_bcs_game_user_settings_to_ini(
    IniDocument& document, const BcsGameUserSettings& settings,
    bool create_if_missing = true,
    const FreshSettingsIniRuntime* runtime = nullptr);

// Parses and re-serializes the document; convenience for byte-exact checks.
Result<std::string> serialize_ini_document(const IniDocument& document);

}  // namespace save
}  // namespace dg
