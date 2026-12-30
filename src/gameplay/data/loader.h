// Versioned loader + validator for the bundled extracted gameplay data.
//
// Bundle schema v1:
//   {
//     "schemaVersion": 1,
//     "tables": {
//       "drinks":         { "category": "drinks", "assetCount": N, "assets": [...] },
//       "skill_items":    { "category": "skill_items", "assetCount": N, "assets": [...] },
//       "fam_skills":     { "category": "fam_skills", "assetCount": N, "assets": [...] },
//       "key_items":      { "category": "key_items", "assetCount": N, "assets": [...] },
//       "deck_templates": { "category": "deck_templates", "assetCount": N, "assets": [...] },
//       "game_levels":    { "category": "game_levels", "assetCount": N, "assets": [...] },
//       "main_game_rule": { "category": "main_game_rule", "assetCount": 1, "assets": [...] },
//       "player_levels":  { "asset": ..., "name": ..., "rowStruct": ...,
//                           "rowCount": N, "rows": { "1": {...}, ... } },
//       "text_tables":    [ { "asset": ..., "name": ..., "languages": [...],
//                             "entryCount": N, "entries": [ { "key": ..., "texts": {...} } ] } ]
//     }
//   }
//
// Every asset record follows the e08 extractor shape: asset/className/name/
// exportIndex/properties plus optional objects. Unknown extra fields at any
// level are tolerated and ignored (version bumps are only required when a
// field that exists changes meaning or type).  Localization missing keys are
// reported as warnings because the original data has a confirmed gap
// (SYS_01RUL_10_00/_01 referenced by DA_FamSkillItem_0010).
#pragma once

#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/model.h"

namespace dg::gameplay::data {

inline constexpr int kGameplaySchemaVersion = 1;

struct ValidationIssue {
    std::string path;
    std::string message;
};

struct LoadReport {
    std::vector<ValidationIssue> errors;
    std::vector<ValidationIssue> warnings;

    bool ok() const { return errors.empty(); }
    void add_error(std::string path, std::string message);
    void add_warning(std::string path, std::string message);
    bool has_error_containing(std::string_view needle) const;
    bool has_warning_containing(std::string_view needle) const;
    std::string format() const;
};

struct LoadOptions {
    bool validate_references = true;
    bool validate_localization = true;
};

// Parses + validates a schema v1 bundle document. On failure returns false;
// *report (when non-null) holds structured errors/warnings.
bool load_gameplay_bundle_from_json(std::string_view json_text,
                                    GameplayBundle& out,
                                    LoadReport* report = nullptr,
                                    const LoadOptions& options = {});

// Convenience file wrapper around load_gameplay_bundle_from_json.
bool load_gameplay_bundle_from_file(const std::string& path,
                                    GameplayBundle& out,
                                    LoadReport* report = nullptr,
                                    const LoadOptions& options = {});

// Semantic validation for an already-typed bundle (also called by the loader).
bool validate_gameplay_bundle(const GameplayBundle& bundle,
                              LoadReport& report,
                              const LoadOptions& options = {});

} // namespace dg::gameplay::data
