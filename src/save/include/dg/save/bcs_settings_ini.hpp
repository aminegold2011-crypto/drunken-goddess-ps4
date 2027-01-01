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

// Reads BCS_GameUserSettings from [/Script/Bacchus.BCS_GameUserSettings].
// Missing keys keep the recovered class default; malformed values and unknown
// enum members return ErrorCode::ValidationFailed.  Keys outside the 18
// recovered BCS properties (e.g. inherited UGameUserSettings keys) are
// reported through unknown_keys and left untouched in the document.
Result<BcsGameUserSettings> bcs_game_user_settings_from_ini(
    const IniDocument& document, std::vector<std::string>* unknown_keys = nullptr);

// Writes typed values into [/Script/Bacchus.BCS_GameUserSettings].  The 16
// keys observed in the original GameUserSettings.ini are updated/added in
// observed order; DialogueTextSpeedScale and bDialogueIgnoreUserTextSpeed are
// updated only when the file already carries them (they are absent from the
// observed original INI even though they exist on the class).  If the section
// is absent and create_if_missing is true, a new section is appended with the
// 16 observed keys.  Other sections/lines are preserved.
Result<void> apply_bcs_game_user_settings_to_ini(IniDocument& document,
                                                 const BcsGameUserSettings& settings,
                                                 bool create_if_missing = true);

// Parses and re-serializes the document; convenience for byte-exact checks.
Result<std::string> serialize_ini_document(const IniDocument& document);

// Exact bytes of the live original Windows GameUserSettings.ini capture
// (2,232 B, 81 CRLF lines, 4 sections, 72 key=value lines, ";METADATA" first
// line, trailing blank CRLF line, sha256
// 270902abe92eaaf5378a7158f9aa4eb912e399727af6b3deda603d90e2d2ee5d).
// Fresh PS4/runtime writes use this template so a first launch produces the
// original-faithful INI structure (the class defaults alone would emit only
// the BCS section with BorderlessRenderResolution=(0,0)).  Existing documents
// are never routed through this helper: apply_bcs_game_user_settings_to_ini
// keeps its document-local behavior for byte-stable callers (playthrough).
std::string fresh_bcs_game_user_settings_ini_bytes();

// Parses fresh_bcs_game_user_settings_ini_bytes(); serialize() is byte-exact.
Result<IniDocument> default_bcs_game_user_settings_ini();

}  // namespace save
}  // namespace dg
