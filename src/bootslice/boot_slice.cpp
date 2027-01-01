// Real-data boot-to-title runtime slice (task r12).
//
// Implementation notes:
//   * All repository paths in results/golden/summary are repo-relative POSIX
//     paths; absolute host paths, wall-clock time and temp dirs never appear
//     in golden entries or summary.json.
//   * ConvertedBootAssetSource reads and validates the committed converted
//     JSON records (blueprint_probe, widget layouts, title event scripts) and
//     hashes the exact bytes with SHA-256. No original game binaries are read.
//   * ConvertedBootMediaPlayer verifies the T_PRERENDER_OP_{EN,JP,SC} records
//     in analysis/video/video_inventory.json against data/config/boot_config.json
//     and plays a deterministic timer; MP4 payloads are original media and are
//     not committed (payload_present=false).
//   * run_boot_slice drives the unmodified g06 BootFlow state machine at a
//     fixed 60 Hz tick, builds real UI ScreenRuntime snapshots from the
//     extracted widget layouts for Notice/Logo/LanguageSelect/Title, and
//     persists through the r28 PersistenceBootSaveStore.
#include "bootslice/boot_slice.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <locale>
#include <map>
#include <memory>
#include <set>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "assets/sha256.h"
#include "dg/persistence/boot_adapter.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/error.hpp"
#include "loc_ui/loc_ui_boot.h"
#include "loc_ui/loc_ui_runtime.h"
#include "platform/file.h"
#include "platform/paths.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_model.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::bootslice {
namespace {

namespace boot = dg::gameplay::boot;
using dg::ui::JsonValue;
using dg::ui::WidgetNode;

constexpr const char* kBootConfigRel = "data/config/boot_config.json";
constexpr const char* kBlueprintProbeRel = "analysis/gameplay/blueprint_probe.json";
constexpr const char* kTitleScriptsRel = "analysis/gameplay/extracted/event_scripts/title.json";
constexpr const char* kVideoInventoryRel = "analysis/video/video_inventory.json";
constexpr const char* kPreparedManifestRel =
    "analysis/video/prepared_movies_manifest.json";
constexpr const char* kPreparedManifestSchema = "dgps4.prepared-movies.v1";
constexpr const char* kPreparedManifestPolicy = "uniform720";
constexpr const char* kBootConfigSchema = "dg.config.boot_config/1";
constexpr const char* kWidgetLayoutSchema = "dgps4.ui_widget_layout/1";
constexpr const char* kGoldenSchema = "boot-slice-golden-v1";
constexpr const char* kSummarySchema = "dg.boot_slice.summary/1";
constexpr const char* kLanguageButtonTemplate = "WB_Setting_ChoiceButtonLang";
constexpr const char* kLanguageButtonParent =
    "Root/Content/LanguageSizeBox/LanguageButtonBox";

bool starts_with(std::string_view text, std::string_view prefix) {
    return text.size() >= prefix.size() &&
           text.compare(0, prefix.size(), prefix) == 0;
}

bool ends_with(std::string_view text, std::string_view suffix) {
    return text.size() >= suffix.size() &&
           text.compare(text.size() - suffix.size(), suffix.size(), suffix) == 0;
}

std::string join_strings(const std::vector<std::string>& values, const char* sep) {
    std::string out;
    for (std::size_t i = 0; i < values.size(); ++i) {
        if (i != 0) out += sep;
        out += values[i];
    }
    return out;
}

void set_error(std::string* error, const std::string& message) {
    if (error != nullptr) *error = message;
}

std::string resolve_abs(const std::string& input, const std::string& cwd) {
    std::string normalized = dg::platform::normalizePath(input);
    if (normalized.empty()) return normalized;
    if (dg::platform::pathIsAbsolute(normalized)) return normalized;
    return dg::platform::pathJoin(cwd, normalized);
}

std::string current_cwd() {
    return dg::platform::normalizePath(dg::platform::currentWorkingDirectory());
}

std::string resolve_repo_root(const std::string& repo_root) {
    const std::string input = repo_root.empty() ? std::string(".") : repo_root;
    std::string resolved = resolve_abs(input, current_cwd());
    if (resolved.empty()) resolved = ".";
    return resolved;
}

bool is_lower_hex_sha256(std::string_view hex) {
    if (hex.size() != 64) return false;
    for (const char ch : hex) {
        if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) return false;
    }
    return true;
}

std::string sha256_of(std::string_view text) {
    return dg::assets::detail::sha256_hex(text);
}

std::string format_fixed(double value, int precision) {
    if (!std::isfinite(value)) return "0";
    const double threshold = 0.5 * std::pow(10.0, -precision);
    if (std::fabs(value) < threshold) value = 0.0;
    std::ostringstream out;
    out.imbue(std::locale::classic());
    out.setf(std::ios::fixed);
    out.precision(precision);
    out << value;
    return out.str();
}

// Single-line golden representation: control separators are escaped so every
// golden entry stays on one key=value line.
std::string one_line(std::string_view text) {
    std::string out;
    out.reserve(text.size());
    for (const char ch : text) {
        switch (ch) {
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default: out.push_back(ch); break;
        }
    }
    return out;
}

bool read_file_text(const std::string& path, std::string* out, std::string* error) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        set_error(error, "cannot open file: " + path);
        return false;
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    if (in.bad()) {
        set_error(error, "I/O error reading file: " + path);
        return false;
    }
    *out = buffer.str();
    return true;
}

bool ensure_parent_dir(const std::string& file_path, std::string* error) {
    const std::string normalized = dg::platform::normalizePath(file_path);
    if (normalized.empty()) {
        set_error(error, "empty output path");
        return false;
    }
    const std::string dir = dg::platform::pathDirname(normalized);
    if (dir.empty() || dir == "." || dir == "/") return true;
    if (dg::platform::pathDirname(dir) == dir) return true;  // drive root
    std::string dir_error;
    if (!dg::platform::createDirectories(dir, &dir_error)) {
        set_error(error, "cannot create directory " + dir + ": " +
                             (dir_error.empty() ? "unknown error" : dir_error));
        return false;
    }
    return true;
}

bool write_file_text(const std::string& path, const std::string& content,
                     std::string* error) {
    if (!ensure_parent_dir(path, error)) return false;
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        set_error(error, "cannot open file for writing: " + path);
        return false;
    }
    out.write(content.data(), static_cast<std::streamsize>(content.size()));
    out.flush();
    if (!out) {
        set_error(error, "failed writing file: " + path);
        return false;
    }
    return true;
}

// ---------------------------------------------------------------------------
// JSON field helpers
// ---------------------------------------------------------------------------

bool get_string_field(const JsonValue& obj, const char* key, std::string* out,
                      std::string* why) {
    const JsonValue* v = obj.find(key);
    if (v == nullptr || !v->is_string()) {
        set_error(why, std::string("missing or non-string field '") + key + "'");
        return false;
    }
    *out = v->string_value;
    return true;
}

bool get_nonempty_string_field(const JsonValue& obj, const char* key,
                               std::string* out, std::string* why) {
    if (!get_string_field(obj, key, out, why)) return false;
    if (out->empty()) {
        set_error(why, std::string("field '") + key + "' must not be empty");
        return false;
    }
    return true;
}

bool get_number_field(const JsonValue& obj, const char* key, double* out,
                      std::string* why) {
    const JsonValue* v = obj.find(key);
    if (v == nullptr || !v->is_number() || !std::isfinite(v->number_value)) {
        set_error(why, std::string("missing or non-numeric field '") + key + "'");
        return false;
    }
    *out = v->number_value;
    return true;
}

bool get_int_field(const JsonValue& obj, const char* key, int* out,
                   std::string* why) {
    double number = 0.0;
    if (!get_number_field(obj, key, &number, why)) return false;
    if (number < 0.0 || number > 1.0e9 || std::floor(number) != number) {
        set_error(why, std::string("field '") + key +
                           "' must be a non-negative integer");
        return false;
    }
    *out = static_cast<int>(number);
    return true;
}

// ---------------------------------------------------------------------------
// Converted asset mapping table
// ---------------------------------------------------------------------------

std::string layout_source(const char* folder, const char* asset_file) {
    return std::string("analysis/ui/layouts/widgets/Bacchus/Art/UI/") + folder +
           "/" + asset_file + ".json";
}

}  // namespace

std::vector<ConvertedAssetMappingRow> converted_boot_asset_mappings() {
    return {
        {"Boot.umap", "map", kBlueprintProbeRel},
        {"BP_GameMode_Boot", "blueprint", kBlueprintProbeRel},
        {"BP_PlayerController_Boot", "blueprint", kBlueprintProbeRel},
        {"WB_Boot", "widget_layout", layout_source("Boot", "WB_Boot")},
        {"WB_LanguageSelect", "widget_layout", layout_source("Boot", "WB_LanguageSelect")},
        {"WB_Title", "widget_layout", layout_source("Title", "WB_Title")},
        {"WB_Title_Logo", "widget_layout", layout_source("Logo", "WB_Title_Logo")},
        {"WB_Setting", "widget_layout", layout_source("Setting", "WB_Setting")},
        {"CS_Title_NewGame", "event_script", kTitleScriptsRel},
        {"CS_Title_Continue", "event_script", kTitleScriptsRel},
        {"CS_Title_Settings", "event_script", kTitleScriptsRel},
        {"CS_Title_Exit", "event_script", kTitleScriptsRel},
    };
}

namespace {

std::string asset_role_for_kind(const std::string& kind) {
    if (kind == "map" || kind == "blueprint") return "blueprint_probe";
    if (kind == "widget_layout") return "widget_layout";
    if (kind == "event_script") return "event_script";
    return "unknown";
}

const char* boot_state_name(boot::BootPhase phase) {
    switch (phase) {
    case boot::BootPhase::Checks: return "boot_checks";
    case boot::BootPhase::Splash: return "splash";
    case boot::BootPhase::Loading: return "loading";
    case boot::BootPhase::Notice: return "boot_notice";
    case boot::BootPhase::Logo: return "boot_logo";
    case boot::BootPhase::LanguageSelect: return "language_select";
    case boot::BootPhase::Title: return "title";
    case boot::BootPhase::Error: return "error";
    case boot::BootPhase::None: break;
    }
    return "none";
}

// The logo variant actually played is fixed when the Logo phase enters; later
// LanguageSelect confirmation updates ctx.logo_variant for a future replay,
// so report the variant belonging to the played logo URI instead.
std::string played_logo_variant(const boot::BootConfig& config,
                                const std::string& logo_uri) {
    if (logo_uri.empty()) return std::string();
    if (logo_uri == config.logo_movie_en) return "EN";
    if (logo_uri == config.logo_movie_jp) return "JP";
    if (logo_uri == config.logo_movie_sc) return "SC";
    return std::string();
}

bool events_ref_targets(const JsonValue& node, const JsonValue& objects,
                        int depth, std::string* bad_ref, int* checked) {
    if (depth > 64) {
        *bad_ref = "<depth exceeded>";
        return false;
    }
    switch (node.type) {
    case dg::ui::JsonType::Object: {
        const JsonValue* ref = node.find("$ref");
        if (ref != nullptr && ref->is_string() &&
            starts_with(ref->string_value, "#/objects/")) {
            const std::string key = ref->string_value.substr(10);
            ++(*checked);
            if (key.empty() || objects.find(key) == nullptr) {
                *bad_ref = ref->string_value;
                return false;
            }
        }
        for (const auto& kv : node.object_items) {
            if (!events_ref_targets(kv.second, objects, depth + 1, bad_ref, checked)) {
                return false;
            }
        }
        return true;
    }
    case dg::ui::JsonType::Array:
        for (const auto& item : node.array_items) {
            if (!events_ref_targets(item, objects, depth + 1, bad_ref, checked)) {
                return false;
            }
        }
        return true;
    default:
        return true;
    }
}

}  // namespace

// ===========================================================================
// Boot config loader
// ===========================================================================

bool load_boot_config_from_repo(const std::string& repo_root,
                                boot::BootConfig* out, std::string* error) {
    if (out == nullptr) {
        set_error(error, "load_boot_config_from_repo: output config is null");
        return false;
    }
    const std::string root = resolve_repo_root(repo_root);
    const std::string path = dg::platform::pathJoin(root, kBootConfigRel);
    JsonValue doc;
    std::string parse_error;
    if (!dg::ui::load_json_file(path, &doc, &parse_error)) {
        set_error(error, std::string("load ") + kBootConfigRel + ": " + parse_error);
        return false;
    }
    if (!doc.is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": root is not an object");
        return false;
    }

    std::string why;
    const std::string schema = doc.get_string("schema");
    if (schema != kBootConfigSchema) {
        set_error(error, std::string(kBootConfigRel) + ": unsupported schema '" +
                             schema + "' (expected '" + kBootConfigSchema + "')");
        return false;
    }
    if (doc.get_string("dataset") != "boot_config") {
        set_error(error, std::string(kBootConfigRel) + ": dataset must be 'boot_config'");
        return false;
    }

    boot::BootConfig cfg;  // starts from game defaults, including the 15-language table

    // maps
    const JsonValue* maps = doc.find("maps");
    if (maps == nullptr || !maps->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": missing maps object");
        return false;
    }
    if (!get_nonempty_string_field(*maps, "boot_map", &cfg.boot_map, &why) ||
        !get_nonempty_string_field(*maps, "title_map", &cfg.title_map, &why) ||
        !get_nonempty_string_field(*maps, "main_game_map", &cfg.main_game_map, &why)) {
        set_error(error, std::string(kBootConfigRel) + ": maps: " + why);
        return false;
    }

    // required_assets
    const JsonValue* required = doc.find("required_assets");
    if (required == nullptr || !required->is_array() || required->array_items.empty()) {
        set_error(error, std::string(kBootConfigRel) + ": required_assets must be a non-empty array");
        return false;
    }
    cfg.required_assets.clear();
    for (const JsonValue& item : required->array_items) {
        if (!item.is_string() || item.string_value.empty()) {
            set_error(error, std::string(kBootConfigRel) +
                                 ": required_assets entries must be non-empty strings");
            return false;
        }
        cfg.required_assets.push_back(item.string_value);
    }

    // default_language
    if (!get_nonempty_string_field(doc, "default_language", &cfg.default_language, &why)) {
        set_error(error, std::string(kBootConfigRel) + ": " + why);
        return false;
    }

    // languages (must match dg::gameplay::boot::supported_languages exactly)
    const JsonValue* languages = doc.find("languages");
    if (languages == nullptr || !languages->is_array()) {
        set_error(error, std::string(kBootConfigRel) + ": languages must be an array");
        return false;
    }
    const auto& expected_langs = boot::supported_languages();
    if (languages->array_items.size() != expected_langs.size()) {
        set_error(error, std::string(kBootConfigRel) + ": languages has " +
                             std::to_string(languages->array_items.size()) +
                             " entries (expected " + std::to_string(expected_langs.size()) + ")");
        return false;
    }
    bool default_found = false;
    for (std::size_t i = 0; i < expected_langs.size(); ++i) {
        const JsonValue& lang = languages->array_items[i];
        if (!lang.is_object()) {
            set_error(error, std::string(kBootConfigRel) + ": languages[" +
                                 std::to_string(i) + "] is not an object");
            return false;
        }
        const std::string code = lang.get_string("code");
        const std::string display_key = lang.get_string("display_key");
        if (code != expected_langs[i].code || display_key != expected_langs[i].display_key) {
            set_error(error, std::string(kBootConfigRel) + ": languages[" +
                                 std::to_string(i) + "] (" + code + "," + display_key +
                                 ") does not match dg::gameplay::boot::supported_languages() (" +
                                 std::string(expected_langs[i].code) + "," +
                                 std::string(expected_langs[i].display_key) + ")");
            return false;
        }
        if (code == cfg.default_language) default_found = true;
    }
    if (!default_found) {
        set_error(error, std::string(kBootConfigRel) + ": default_language '" +
                             cfg.default_language + "' is not in languages");
        return false;
    }

    // logo_movies
    const JsonValue* logo_movies = doc.find("logo_movies");
    if (logo_movies == nullptr || !logo_movies->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": missing logo_movies object");
        return false;
    }
    if (!get_nonempty_string_field(*logo_movies, "EN", &cfg.logo_movie_en, &why) ||
        !get_nonempty_string_field(*logo_movies, "JP", &cfg.logo_movie_jp, &why) ||
        !get_nonempty_string_field(*logo_movies, "SC", &cfg.logo_movie_sc, &why)) {
        set_error(error, std::string(kBootConfigRel) + ": logo_movies: " + why);
        return false;
    }

    // notice_text
    const JsonValue* notice_text = doc.find("notice_text");
    if (notice_text == nullptr || !notice_text->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": missing notice_text object");
        return false;
    }
    if (!get_nonempty_string_field(*notice_text, "heading_key", &cfg.notice_heading_key, &why) ||
        !get_nonempty_string_field(*notice_text, "body_key", &cfg.notice_body_key, &why) ||
        !get_nonempty_string_field(*notice_text, "table", &cfg.notice_text_table, &why)) {
        set_error(error, std::string(kBootConfigRel) + ": notice_text: " + why);
        return false;
    }
    if (cfg.notice_text_table != "DA_LocalizeTextData_UI") {
        set_error(error, std::string(kBootConfigRel) +
                             ": notice_text.table must be DA_LocalizeTextData_UI (got '" +
                             cfg.notice_text_table + "')");
        return false;
    }

    // switches
    auto read_bool = [&](const char* key, bool* target) -> bool {
        const JsonValue* v = doc.find(key);
        if (v == nullptr || !v->is_bool()) {
            set_error(error, std::string(kBootConfigRel) + ": missing or non-bool field '" +
                                 key + "'");
            return false;
        }
        *target = v->bool_value;
        return true;
    };
    if (!read_bool("notice_auto_advance", &cfg.notice_auto_advance) ||
        !read_bool("show_splash", &cfg.show_splash) ||
        !read_bool("splash_skippable", &cfg.splash_skippable)) {
        return false;
    }

    // timing_seconds
    const JsonValue* timing = doc.find("timing_seconds");
    if (timing == nullptr || !timing->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": missing timing_seconds object");
        return false;
    }
    struct TimingField {
        const char* key;
        double* target;
    };
    const TimingField timing_fields[] = {
        {"splash_seconds", &cfg.timing.splash_seconds},
        {"min_loading_seconds", &cfg.timing.min_loading_seconds},
        {"load_timeout_seconds", &cfg.timing.load_timeout_seconds},
        {"fade_in_seconds", &cfg.timing.fade_in_seconds},
        {"hold_seconds", &cfg.timing.hold_seconds},
        {"min_input_seconds", &cfg.timing.min_input_seconds},
        {"timeout_seconds", &cfg.timing.timeout_seconds},
        {"logo_fallback_duration_seconds", &cfg.timing.logo_fallback_duration_seconds},
    };
    for (const TimingField& field : timing_fields) {
        if (!get_number_field(*timing, field.key, field.target, &why)) {
            set_error(error, std::string(kBootConfigRel) + ": timing_seconds: " + why);
            return false;
        }
        if (*field.target < 0.0) {
            set_error(error, std::string(kBootConfigRel) + ": timing_seconds." +
                                 field.key + " must be non-negative");
            return false;
        }
    }

    // notice_timeline (WB_Boot Start_INST evidence)
    const JsonValue* timeline = doc.find("notice_timeline");
    if (timeline == nullptr || !timeline->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": missing notice_timeline object");
        return false;
    }
    boot::BootNoticeTimelineEvidence tl;
    if (!get_number_field(*timeline, "fam_clip_seconds", &tl.fam_clip_seconds, &why) ||
        !get_int_field(*timeline, "ticks_per_second", &tl.ticks_per_second, &why) ||
        !get_int_field(*timeline, "fade_in_end_ticks", &tl.fade_in_end_ticks, &why) ||
        !get_int_field(*timeline, "hold_end_ticks", &tl.hold_end_ticks, &why) ||
        !get_int_field(*timeline, "playback_range_end_exclusive_ticks",
                       &tl.playback_range_end_exclusive_ticks, &why) ||
        !get_number_field(*timeline, "fade_in_seconds", &tl.fade_in_seconds, &why) ||
        !get_number_field(*timeline, "hold_seconds", &tl.hold_seconds, &why) ||
        !get_number_field(*timeline, "fade_out_seconds", &tl.fade_out_seconds, &why) ||
        !get_number_field(*timeline, "total_seconds", &tl.total_seconds, &why)) {
        set_error(error, std::string(kBootConfigRel) + ": notice_timeline: " + why);
        return false;
    }
    if (tl.ticks_per_second <= 0 || tl.fam_clip_seconds <= 0.0 ||
        tl.fade_in_end_ticks <= 0 || tl.hold_end_ticks <= tl.fade_in_end_ticks ||
        tl.playback_range_end_exclusive_ticks <= tl.hold_end_ticks ||
        tl.fade_in_seconds < 0.0 || tl.hold_seconds < 0.0 ||
        tl.fade_out_seconds < 0.0 || tl.total_seconds <= 0.0) {
        set_error(error, std::string(kBootConfigRel) + ": notice_timeline values are inconsistent");
        return false;
    }
    const double timeline_sum = tl.fade_in_seconds + tl.hold_seconds + tl.fade_out_seconds;
    if (std::fabs(timeline_sum - tl.total_seconds) > 1.0e-6) {
        set_error(error, std::string(kBootConfigRel) +
                             ": notice_timeline fade_in+hold+fade_out != total_seconds");
        return false;
    }
    cfg.confirmed_notice_timeline = tl;

    // logo_media (localized movie metadata cross-checked against logo_movies)
    const JsonValue* logo_media = doc.find("logo_media");
    if (logo_media == nullptr || !logo_media->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": missing logo_media object");
        return false;
    }
    double movie_duration = 0.0;
    if (!get_number_field(*logo_media, "movie_duration_seconds", &movie_duration, &why)) {
        set_error(error, std::string(kBootConfigRel) + ": logo_media: " + why);
        return false;
    }
    if (std::fabs(movie_duration - cfg.timing.logo_fallback_duration_seconds) > 1.0e-6) {
        set_error(error, std::string(kBootConfigRel) +
                             ": logo_media.movie_duration_seconds disagrees with "
                             "timing_seconds.logo_fallback_duration_seconds");
        return false;
    }
    const JsonValue* media_movies = logo_media->find("movies");
    if (media_movies == nullptr || !media_movies->is_object()) {
        set_error(error, std::string(kBootConfigRel) + ": logo_media.movies must be an object");
        return false;
    }
    struct VariantMovie {
        const char* variant;
        const std::string* uri;
    };
    const VariantMovie variant_movies[] = {
        {"EN", &cfg.logo_movie_en},
        {"JP", &cfg.logo_movie_jp},
        {"SC", &cfg.logo_movie_sc},
    };
    for (const VariantMovie& vm : variant_movies) {
        const JsonValue* movie = media_movies->find(vm.variant);
        if (movie == nullptr || !movie->is_object()) {
            set_error(error, std::string(kBootConfigRel) + ": logo_media.movies." +
                                 vm.variant + " is missing");
            return false;
        }
        double bytes = 0.0;
        std::string sha, rel;
        if (!get_number_field(*movie, "bytes", &bytes, &why) ||
            bytes <= 0.0 || std::floor(bytes) != bytes ||
            !get_nonempty_string_field(*movie, "sha256", &sha, &why) ||
            !is_lower_hex_sha256(sha) ||
            !get_nonempty_string_field(*movie, "relative_path", &rel, &why)) {
            set_error(error, std::string(kBootConfigRel) + ": logo_media.movies." +
                                 vm.variant + " invalid (" +
                                 (why.empty() ? "invalid bytes/sha256/relative_path" : why) + ")");
            return false;
        }
        if ("Movie/" + rel != *vm.uri) {
            set_error(error, std::string(kBootConfigRel) + ": logo_media.movies." +
                                 vm.variant + ".relative_path '" + rel +
                                 "' does not match logo_movies." + vm.variant + " ('" +
                                 *vm.uri + "')");
            return false;
        }
    }

    std::string validation_error;
    if (!boot::validate_boot_config(cfg, &validation_error)) {
        set_error(error, std::string(kBootConfigRel) + ": " + validation_error);
        return false;
    }
    *out = std::move(cfg);
    if (error != nullptr) error->clear();
    return true;
}

// ===========================================================================
// ConvertedBootAssetSource
// ===========================================================================

struct ConvertedBootAssetSource::Impl {
    struct EntryState {
        bool loaded = false;
        int widget_count = 0;
        int text_count = 0;
        int export_count = 0;
        int command_count = 0;
        std::uint64_t bytes = 0;
        std::string sha256;
        std::string detail;
    };

    std::string repo_root;
    ConvertedAssetSourceOptions options;
    std::vector<ConvertedAssetMappingRow> mappings;
    std::map<std::string, EntryState> entries;
    int poll_calls = 0;

    bool probe_attempted = false;
    bool probe_ok = false;
    std::string probe_error;
    JsonValue probe_doc;

    Impl(std::string root, ConvertedAssetSourceOptions opts)
        : repo_root(std::move(root)), options(std::move(opts)),
          mappings(converted_boot_asset_mappings()) {}

    const ConvertedAssetMappingRow* find_mapping(std::string_view asset_id) const {
        for (const auto& row : mappings) {
            if (row.asset_id == asset_id) return &row;
        }
        return nullptr;
    }

    std::string full_path(const std::string& rel) const {
        return dg::platform::pathJoin(repo_root, rel);
    }

    bool is_forced_missing(const std::string& asset_id) const {
        return !options.missing_asset.empty() && options.missing_asset == asset_id;
    }

    bool ensure_probe() {
        if (probe_attempted) return probe_ok;
        probe_attempted = true;
        JsonValue doc;
        std::string err;
        if (!dg::ui::load_json_file(full_path(kBlueprintProbeRel), &doc, &err)) {
            probe_error = std::string("load ") + kBlueprintProbeRel + ": " + err;
            return false;
        }
        if (!doc.is_object()) {
            probe_error = std::string(kBlueprintProbeRel) + ": root is not an object";
            return false;
        }
        const JsonValue* probe_entries = doc.find("entries");
        if (probe_entries == nullptr || !probe_entries->is_array()) {
            probe_error = std::string(kBlueprintProbeRel) + ": missing entries array";
            return false;
        }
        probe_doc = std::move(doc);
        probe_ok = true;
        return true;
    }
};

ConvertedBootAssetSource::ConvertedBootAssetSource(
    std::string repo_root, ConvertedAssetSourceOptions options)
    : impl_(std::make_unique<Impl>(resolve_repo_root(repo_root), std::move(options))) {}

ConvertedBootAssetSource::~ConvertedBootAssetSource() = default;

const std::string& ConvertedBootAssetSource::repo_root() const {
    return impl_->repo_root;
}

int ConvertedBootAssetSource::poll_calls() const {
    return impl_->poll_calls;
}

bool ConvertedBootAssetSource::has_asset(std::string_view asset_id) const {
    const ConvertedAssetMappingRow* row = impl_->find_mapping(asset_id);
    if (row == nullptr) return false;
    if (impl_->is_forced_missing(row->asset_id)) return false;
    return dg::platform::fileExists(impl_->full_path(row->source));
}

bool ConvertedBootAssetSource::begin_load(std::string_view asset_id, std::string* error) {
    if (error != nullptr) error->clear();
    Impl& d = *impl_;
    const ConvertedAssetMappingRow* row = d.find_mapping(asset_id);
    if (row == nullptr) {
        set_error(error, "unknown converted boot asset: " + std::string(asset_id));
        return false;
    }
    // Drop any previous state so a failed retry never reports stale success.
    d.entries.erase(row->asset_id);
    if (d.is_forced_missing(row->asset_id)) {
        set_error(error, "missing converted boot asset: " + row->asset_id);
        return false;
    }
    if (!d.options.failing_asset.empty() && d.options.failing_asset == row->asset_id) {
        set_error(error, d.options.failing_message.empty()
                             ? ("injected load failure for " + row->asset_id)
                             : d.options.failing_message);
        return false;
    }

    const std::string path = d.full_path(row->source);
    if (!dg::platform::fileExists(path)) {
        set_error(error, "converted source not found: " + row->source);
        return false;
    }
    const dg::platform::FileReadResult read = dg::platform::readFile(path);
    if (!read.ok()) {
        set_error(error, "read " + row->source + ": " +
                             (read.error.empty() ? std::string("I/O error") : read.error));
        return false;
    }
    JsonValue doc;
    std::string parse_error;
    if (!dg::ui::parse_json(read.bytes, &doc, &parse_error)) {
        set_error(error, "parse " + row->source + ": " + parse_error);
        return false;
    }
    if (!doc.is_object()) {
        set_error(error, "parse " + row->source + ": root is not an object");
        return false;
    }

    Impl::EntryState state;
    state.bytes = read.bytes.size();
    state.sha256 = sha256_of(read.bytes);
    std::string why;
    std::ostringstream detail;

    if (row->kind == "map" || row->kind == "blueprint") {
        if (!d.ensure_probe()) {
            set_error(error, d.probe_error);
            return false;
        }
        const JsonValue* probe_entries = d.probe_doc.find("entries");
        const JsonValue* match = nullptr;
        for (const JsonValue& entry : probe_entries->array_items) {
            if (!entry.is_object()) continue;
            const std::string asset = entry.get_string("asset");
            if (row->asset_id == "Boot.umap") {
                if (asset == "Bacchus/Maps/Boot.umap") {
                    match = &entry;
                    break;
                }
            } else {
                const std::string suffix = row->asset_id + ".uasset";
                if (ends_with(asset, suffix) &&
                    (asset.size() == suffix.size() ||
                     asset[asset.size() - suffix.size() - 1] == '/')) {
                    match = &entry;
                    break;
                }
            }
        }
        if (match == nullptr) {
            set_error(error, std::string(kBlueprintProbeRel) + ": no entry for " + row->asset_id);
            return false;
        }
        std::string generated_class, probe_kind, parent;
        int export_count = 0;
        if (!get_nonempty_string_field(*match, "generated_class", &generated_class, &why) ||
            !get_nonempty_string_field(*match, "kind", &probe_kind, &why) ||
            !get_nonempty_string_field(*match, "parent", &parent, &why) ||
            !get_int_field(*match, "export_count", &export_count, &why) ||
            export_count <= 0) {
            set_error(error, std::string(kBlueprintProbeRel) + ": invalid record for " +
                                 row->asset_id + " (" + (why.empty() ? "export_count must be positive" : why) + ")");
            return false;
        }
        state.export_count = export_count;
        state.widget_count = 0;
        state.text_count = 0;
        state.command_count = 0;
        detail << "generated_class=" << generated_class << " probe_kind=" << probe_kind
               << " parent=" << parent << " exports=" << export_count;
        // Optional function/expression evidence (present on all current records).
        const JsonValue* fn = match->find("function_count");
        const JsonValue* expr = match->find("script_expressions");
        if (fn != nullptr && fn->is_number()) {
            detail << " functions=" << static_cast<long long>(fn->number_value);
        }
        if (expr != nullptr && expr->is_number()) {
            detail << " expressions=" << static_cast<long long>(expr->number_value);
        }
    } else if (row->kind == "widget_layout") {
        const std::string schema = doc.get_string("schema");
        if (schema != kWidgetLayoutSchema) {
            set_error(error, row->source + ": unsupported schema '" + schema + "'");
            return false;
        }
        const std::string asset_name = doc.get_string("asset_name");
        if (asset_name != row->asset_id) {
            set_error(error, row->source + ": asset_name '" + asset_name + "' != " +
                                 row->asset_id);
            return false;
        }
        const JsonValue* counts = doc.find("counts");
        if (counts == nullptr || !counts->is_object()) {
            set_error(error, row->source + ": missing counts object");
            return false;
        }
        int widgets = 0, texts = 0, exports = 0, issues = 0;
        if (!get_int_field(*counts, "widgets", &widgets, &why) || widgets <= 0 ||
            !get_int_field(*counts, "texts", &texts, &why) ||
            !get_int_field(*counts, "exports", &exports, &why) || exports <= 0) {
            set_error(error, row->source + ": counts invalid (" + why + ")");
            return false;
        }
        if (counts->has("issues")) {
            if (!get_int_field(*counts, "issues", &issues, &why) || issues != 0) {
                set_error(error, row->source + ": layout has unresolved issues (" +
                                     std::to_string(issues) + ")");
                return false;
            }
        }
        const JsonValue* widgets_arr = doc.find("widgets");
        const JsonValue* texts_arr = doc.find("texts");
        if (widgets_arr == nullptr || !widgets_arr->is_array() ||
            static_cast<int>(widgets_arr->array_items.size()) != widgets) {
            set_error(error, row->source + ": widgets array does not match counts.widgets");
            return false;
        }
        if (texts_arr == nullptr || !texts_arr->is_array() ||
            static_cast<int>(texts_arr->array_items.size()) != texts) {
            set_error(error, row->source + ": texts array does not match counts.texts");
            return false;
        }
        state.widget_count = widgets;
        state.text_count = texts;
        state.export_count = exports;
        state.command_count = 0;
        detail << "schema=" << kWidgetLayoutSchema << " widgets=" << widgets
               << " texts=" << texts << " exports=" << exports
               << " root=" << doc.get_string("root_widget");
    } else if (row->kind == "event_script") {
        const std::string category = doc.get_string("category");
        if (category != "title") {
            set_error(error, std::string(kTitleScriptsRel) + ": category '" + category +
                                 "' is not 'title'");
            return false;
        }
        const JsonValue* assets = doc.find("assets");
        if (assets == nullptr || !assets->is_array()) {
            set_error(error, std::string(kTitleScriptsRel) + ": missing assets array");
            return false;
        }
        const JsonValue* match = nullptr;
        for (const JsonValue& asset : assets->array_items) {
            if (asset.is_object() && asset.get_string("name") == row->asset_id) {
                match = &asset;
                break;
            }
        }
        if (match == nullptr) {
            set_error(error, std::string(kTitleScriptsRel) + ": no asset record named " +
                                 row->asset_id);
            return false;
        }
        const std::string asset_path = match->get_string("asset");
        if (!ends_with(asset_path, "/" + row->asset_id)) {
            set_error(error, std::string(kTitleScriptsRel) + ": asset path '" + asset_path +
                                 "' does not end with /" + row->asset_id);
            return false;
        }
        if (match->get_string("className") != "CBS_ScriptAsset") {
            set_error(error, std::string(kTitleScriptsRel) + ": " + row->asset_id +
                                 " className is not CBS_ScriptAsset");
            return false;
        }
        int export_index = 0;
        if (!get_int_field(*match, "exportIndex", &export_index, &why)) {
            set_error(error, std::string(kTitleScriptsRel) + ": " + row->asset_id + ": " + why);
            return false;
        }
        const JsonValue* properties = match->find("properties");
        const JsonValue* objects = match->find("objects");
        if (properties == nullptr || !properties->is_object()) {
            set_error(error, std::string(kTitleScriptsRel) + ": " + row->asset_id +
                                 " missing properties object");
            return false;
        }
        if (objects == nullptr || !objects->is_object() || objects->object_items.empty()) {
            set_error(error, std::string(kTitleScriptsRel) + ": " + row->asset_id +
                                 " missing objects map");
            return false;
        }
        const JsonValue* commands = properties->find("Commands");
        if (commands == nullptr || !commands->is_array() || commands->array_items.empty()) {
            set_error(error, std::string(kTitleScriptsRel) + ": " + row->asset_id +
                                 " Commands must be a non-empty array");
            return false;
        }
        int refs_checked = 0;
        std::string bad_ref;
        if (!events_ref_targets(*match, *objects, 0, &bad_ref, &refs_checked)) {
            set_error(error, std::string(kTitleScriptsRel) + ": " + row->asset_id +
                                 " unresolved $ref '" + bad_ref + "'");
            return false;
        }
        state.widget_count = 0;
        state.text_count = 0;
        state.export_count = static_cast<int>(objects->object_items.size());
        state.command_count = static_cast<int>(commands->array_items.size());
        detail << "class=CBS_ScriptAsset export_index=" << export_index
               << " objects=" << state.export_count << " commands=" << state.command_count
               << " refs=" << refs_checked;
    } else {
        set_error(error, "unsupported converted asset kind '" + row->kind + "'");
        return false;
    }

    state.loaded = true;
    state.detail = detail.str();
    d.entries[row->asset_id] = state;
    return true;
}

void ConvertedBootAssetSource::poll(double dt) {
    (void)dt;
    ++impl_->poll_calls;
}

bool ConvertedBootAssetSource::is_loaded(std::string_view asset_id) const {
    const auto it = impl_->entries.find(std::string(asset_id));
    return it != impl_->entries.end() && it->second.loaded;
}

std::vector<BootSliceAssetInfo> ConvertedBootAssetSource::asset_infos() const {
    const Impl& d = *impl_;
    std::vector<BootSliceAssetInfo> out;
    out.reserve(d.mappings.size());
    for (const ConvertedAssetMappingRow& row : d.mappings) {
        BootSliceAssetInfo info;
        info.asset_id = row.asset_id;
        info.kind = row.kind;
        info.primary_source = row.source;
        const bool forced_missing = d.is_forced_missing(row.asset_id);
        info.present = !forced_missing && dg::platform::fileExists(d.full_path(row.source));
        const auto it = d.entries.find(row.asset_id);
        if (it != d.entries.end()) {
            const Impl::EntryState& st = it->second;
            info.loaded = st.loaded;
            info.widget_count = st.widget_count;
            info.text_count = st.text_count;
            info.export_count = st.export_count;
            info.command_count = st.command_count;
            info.detail = st.detail;
        } else {
            info.detail = info.present ? "present; not loaded" : "missing";
        }
        BootSliceAssetFileInfo file;
        file.role = asset_role_for_kind(row.kind);
        file.path = row.source;
        file.present = info.present;
        file.loaded = info.loaded;
        if (it != d.entries.end()) {
            file.bytes = it->second.bytes;
            file.sha256 = it->second.sha256;
            file.detail = it->second.detail;
        } else {
            file.detail = info.detail;
        }
        info.files.push_back(std::move(file));
        out.push_back(std::move(info));
    }
    return out;
}

void ConvertedBootAssetSource::set_forced_missing(std::string asset_id) {
    impl_->options.missing_asset = std::move(asset_id);
}

void ConvertedBootAssetSource::set_forced_load_failure(std::string asset_id,
                                                       std::string message) {
    impl_->options.failing_asset = std::move(asset_id);
    impl_->options.failing_message = std::move(message);
}

void ConvertedBootAssetSource::clear_forced_faults() {
    impl_->options.missing_asset.clear();
    impl_->options.failing_asset.clear();
    impl_->options.failing_message.clear();
}

// ===========================================================================
// ConvertedBootMediaPlayer
// ===========================================================================

bool verify_prepared_logo(const JsonValue& manifest, int index,
                          const std::string& name, const std::string& inventory_sha,
                          double inventory_data_size, double inventory_duration,
                          ConvertedLogoMediaInfo* info, std::string* error) {
    auto fail = [&](const std::string& message) {
        set_error(error, "prepared manifest " + name + ": " + message);
        return false;
    };
    const JsonValue* videos = manifest.find("videos");
    if (videos == nullptr || !videos->is_array()) {
        return fail("missing videos array");
    }
    const JsonValue* rec = nullptr;
    for (const JsonValue& candidate : videos->array_items) {
        if (!candidate.is_object()) continue;
        int candidate_index = -1;
        std::string why;
        if (get_int_field(candidate, "index", &candidate_index, &why) &&
            candidate_index == index) {
            rec = &candidate;
            break;
        }
    }
    if (rec == nullptr) {
        return fail("missing prepared movie index " + std::to_string(index));
    }
    const std::string expected_filename = name + ".mp4";
    char buf[64];
    std::snprintf(buf, sizeof(buf), "movies/movie_%02d.mp4", index);
    const std::string expected_output = buf;
    std::snprintf(buf, sizeof(buf), "/app0/movies/movie_%02d.mp4", index);
    const std::string expected_app0 = buf;

    std::string why;
    std::string filename, category, action, output_relpath, app0_path;
    if (!get_nonempty_string_field(*rec, "filename", &filename, &why) ||
        filename != expected_filename) {
        return fail("filename mismatch (expected " + expected_filename + ")");
    }
    if (!get_nonempty_string_field(*rec, "category", &category, &why) ||
        category != "Logo") {
        return fail("category is not Logo");
    }
    std::string source_relpath;
    if (get_string_field(*rec, "source_relpath", &source_relpath, &why)) {
        const std::string suffix = "/Logo/" + expected_filename;
        if (source_relpath.size() < suffix.size() ||
            source_relpath.compare(source_relpath.size() - suffix.size(),
                                   suffix.size(), suffix) != 0) {
            return fail("source_relpath mismatch");
        }
    }
    const JsonValue* input = rec->find("input");
    if (input == nullptr || !input->is_object()) {
        return fail("missing input metadata");
    }
    double input_bytes = 0.0;
    std::string input_sha;
    if (!get_number_field(*input, "bytes", &input_bytes, &why) ||
        input_bytes != inventory_data_size) {
        return fail("input.bytes disagrees with video_inventory.json");
    }
    if (!get_nonempty_string_field(*input, "sha256", &input_sha, &why) ||
        input_sha != inventory_sha) {
        return fail("input.sha256 disagrees with video_inventory.json");
    }
    if (!get_nonempty_string_field(*rec, "action", &action, &why) ||
        action != "transcode") {
        return fail("action is not transcode");
    }
    if (!get_nonempty_string_field(*rec, "output_relpath", &output_relpath, &why) ||
        output_relpath != expected_output) {
        return fail("output_relpath mismatch (expected " + expected_output + ")");
    }
    if (!get_nonempty_string_field(*rec, "app0_path", &app0_path, &why) ||
        app0_path != expected_app0) {
        return fail("app0_path mismatch (expected " + expected_app0 + ")");
    }
    const JsonValue* output = rec->find("output");
    if (output == nullptr || !output->is_object()) {
        return fail("missing output metadata");
    }
    double out_bytes = 0.0, out_duration = 0.0, audio_duration = 0.0;
    double audio_rate = 0.0;
    int out_width = 0, out_height = 0, out_level = 0, out_frames = 0;
    int audio_channels = 0;
    std::string out_sha, out_vcodec, out_profile, out_pix, out_fps, out_acodec,
        out_aprofile;
    const JsonValue* faststart = output->find("faststart");
    const JsonValue* has_ctts = output->find("has_ctts");
    if (!get_number_field(*output, "bytes", &out_bytes, &why) ||
        out_bytes <= 0.0 || std::floor(out_bytes) != out_bytes) {
        return fail("invalid output.bytes");
    }
    if (!get_nonempty_string_field(*output, "sha256", &out_sha, &why) ||
        !is_lower_hex_sha256(out_sha)) {
        return fail("invalid output.sha256");
    }
    if (!get_int_field(*output, "width", &out_width, &why) || out_width != 1280 ||
        !get_int_field(*output, "height", &out_height, &why) || out_height != 720) {
        return fail("output is not 1280x720");
    }
    if (!get_nonempty_string_field(*output, "video_codec", &out_vcodec, &why) ||
        out_vcodec != "h264") {
        return fail("output.video_codec is not h264");
    }
    if (!get_nonempty_string_field(*output, "profile", &out_profile, &why) ||
        out_profile != "High") {
        return fail("output.profile is not High");
    }
    if (!get_int_field(*output, "level", &out_level, &why) || out_level != 40) {
        return fail("output.level is not 40 (High@L4.0)");
    }
    if (!get_nonempty_string_field(*output, "pix_fmt", &out_pix, &why) ||
        out_pix != "yuv420p") {
        return fail("output.pix_fmt is not yuv420p");
    }
    if (!get_nonempty_string_field(*output, "fps", &out_fps, &why) ||
        out_fps != "24/1") {
        return fail("output.fps is not 24/1");
    }
    if (!get_int_field(*output, "nb_frames", &out_frames, &why) ||
        out_frames != 973) {
        return fail("output.nb_frames is not 973");
    }
    if (!get_number_field(*output, "duration", &out_duration, &why) ||
        std::fabs(out_duration - inventory_duration) > 1.0e-6) {
        return fail("output.duration disagrees with video_inventory.json");
    }
    if (!get_nonempty_string_field(*output, "audio_codec", &out_acodec, &why) ||
        out_acodec != "aac") {
        return fail("output.audio_codec is not aac");
    }
    if (!get_nonempty_string_field(*output, "audio_profile", &out_aprofile, &why) ||
        out_aprofile != "LC") {
        return fail("output.audio_profile is not LC");
    }
    if (!get_number_field(*output, "audio_sample_rate", &audio_rate, &why) ||
        audio_rate != 48000.0) {
        return fail("output.audio_sample_rate is not 48000");
    }
    if (!get_int_field(*output, "audio_channels", &audio_channels, &why) ||
        audio_channels != 2) {
        return fail("output.audio_channels is not 2");
    }
    if (!get_number_field(*output, "audio_duration", &audio_duration, &why) ||
        std::fabs(audio_duration - inventory_duration) > 1.0e-6) {
        return fail("output.audio_duration disagrees with video_inventory.json");
    }
    if (faststart == nullptr || !faststart->is_bool() || !faststart->bool_value) {
        return fail("output.faststart is not true");
    }
    if (has_ctts == nullptr || !has_ctts->is_bool() || has_ctts->bool_value) {
        return fail("output.has_ctts is not false");
    }
    const JsonValue* verify = rec->find("verify");
    if (verify == nullptr || !verify->is_object()) {
        return fail("missing verify metadata");
    }
    const char* verify_keys[] = {"probe", "faststart", "decode", "frames",
                                 "fps", "duration", "audio", "no_ctts"};
    for (const char* key : verify_keys) {
        const JsonValue* flag = verify->find(key);
        if (flag == nullptr || !flag->is_bool() || !flag->bool_value) {
            return fail(std::string("verify.") + key + " is not true");
        }
    }
    info->prepared_verified = true;
    info->prepared_app0_path = app0_path;
    info->prepared_bytes = static_cast<std::uint64_t>(out_bytes);
    info->prepared_sha256 = out_sha;
    info->prepared_width = out_width;
    info->prepared_height = out_height;
    return true;
}

struct ConvertedBootMediaPlayer::Impl {
    std::string repo_root;
    std::vector<ConvertedLogoMediaInfo> logos;
    bool metadata_ok = false;
    std::string metadata_error;

    bool fail = false;
    std::string failure_message = "logo media playback failed";
    int play_calls = 0;
    int stop_calls = 0;
    boot::BootMediaStatus status = boot::BootMediaStatus::Stopped;
    std::string current_uri;
    double duration = 0.0;
    double elapsed = 0.0;

    explicit Impl(std::string root) : repo_root(std::move(root)) { load_metadata(); }

    void record_metadata_error(const std::string& message) {
        metadata_ok = false;
        if (metadata_error.empty()) metadata_error = message;
    }

    void load_metadata() {
        JsonValue inv;
        JsonValue cfg;
        std::string err;
        if (!dg::ui::load_json_file(dg::platform::pathJoin(repo_root, kVideoInventoryRel),
                                    &inv, &err)) {
            record_metadata_error(std::string("load ") + kVideoInventoryRel + ": " + err);
            return;
        }
        if (!dg::ui::load_json_file(dg::platform::pathJoin(repo_root, kBootConfigRel),
                                    &cfg, &err)) {
            record_metadata_error(std::string("load ") + kBootConfigRel + ": " + err);
            return;
        }
        if (!inv.is_object()) {
            record_metadata_error(std::string(kVideoInventoryRel) + ": root is not an object");
            return;
        }
        const JsonValue* movies = inv.find("movies");
        if (movies == nullptr || !movies->is_array()) {
            record_metadata_error(std::string(kVideoInventoryRel) + ": missing movies array");
            return;
        }
        if (!cfg.is_object()) {
            record_metadata_error(std::string(kBootConfigRel) + ": root is not an object");
            return;
        }
        const JsonValue* logo_media = cfg.find("logo_media");
        if (logo_media == nullptr || !logo_media->is_object()) {
            record_metadata_error(std::string(kBootConfigRel) + ": missing logo_media object");
            return;
        }
        std::string why;
        double cfg_duration = 0.0;
        if (!get_number_field(*logo_media, "movie_duration_seconds", &cfg_duration, &why) ||
            cfg_duration <= 0.0) {
            record_metadata_error(std::string(kBootConfigRel) +
                                  ": logo_media.movie_duration_seconds invalid");
            return;
        }
        const JsonValue* cfg_movies = logo_media->find("movies");
        if (cfg_movies == nullptr || !cfg_movies->is_object()) {
            record_metadata_error(std::string(kBootConfigRel) + ": missing logo_media.movies");
            return;
        }
        const JsonValue* cfg_logo_movies = cfg.find("logo_movies");
        if (cfg_logo_movies == nullptr || !cfg_logo_movies->is_object()) {
            record_metadata_error(std::string(kBootConfigRel) + ": missing logo_movies");
            return;
        }

        JsonValue prepared;
        bool prepared_loaded = false;
        {
            std::string prep_err;
            if (!dg::ui::load_json_file(
                    dg::platform::pathJoin(repo_root, kPreparedManifestRel),
                    &prepared, &prep_err)) {
                record_metadata_error(std::string("load ") + kPreparedManifestRel +
                                      ": " + prep_err);
            } else if (!prepared.is_object()) {
                record_metadata_error(std::string(kPreparedManifestRel) +
                                      ": root is not an object");
            } else if (prepared.get_string("schema") != kPreparedManifestSchema) {
                record_metadata_error(std::string(kPreparedManifestRel) +
                                      ": unsupported schema");
            } else if (prepared.get_string("policy") != kPreparedManifestPolicy) {
                record_metadata_error(std::string(kPreparedManifestRel) +
                                      ": policy is not " +
                                      kPreparedManifestPolicy);
            } else {
                std::string prep_why;
                const JsonValue* prep_summary = prepared.find("summary");
                int prep_escalated = -1;
                int prep_outputs = -1;
                const JsonValue* prep_videos = prepared.find("videos");
                if (prep_videos == nullptr || !prep_videos->is_array()) {
                    record_metadata_error(std::string(kPreparedManifestRel) +
                                          ": missing videos array");
                } else if (prep_summary == nullptr || !prep_summary->is_object() ||
                           !get_int_field(*prep_summary, "escalated",
                                          &prep_escalated, &prep_why) ||
                           prep_escalated != 0 ||
                           !get_int_field(*prep_summary, "outputs", &prep_outputs,
                                          &prep_why) ||
                           prep_outputs != 85) {
                    record_metadata_error(std::string(kPreparedManifestRel) +
                                          ": summary is not 85 outputs / 0 escalated");
                } else {
                    prepared_loaded = true;
                }
            }
        }

        struct VariantSpec {
            std::string variant;
            std::string name;
            int index;
        };
        const VariantSpec variants[] = {
            {"EN", "T_PRERENDER_OP_EN", 68},
            {"JP", "T_PRERENDER_OP_JP", 69},
            {"SC", "T_PRERENDER_OP_SC", 70},
        };

        bool all_ok = true;
        for (const VariantSpec& spec : variants) {
            ConvertedLogoMediaInfo info;
            info.name = spec.name;
            info.variant = spec.variant;
            std::string local_error;

            const JsonValue* movie = nullptr;
            for (const JsonValue& candidate : movies->array_items) {
                if (candidate.is_object() && candidate.get_string("name") == spec.name) {
                    movie = &candidate;
                    break;
                }
            }
            if (movie == nullptr) {
                local_error = std::string("missing video inventory record for ") + spec.name;
            } else {
                const std::string expected_rel =
                    std::string("Logo/") + spec.name + ".mp4";
                std::string category, relative_path, compression, sha, video_codec,
                    audio_codec;
                double data_size = 0.0;
                double container_duration = 0.0;
                bool encrypted = true;
                const JsonValue* encrypted_v = movie->find("encrypted");
                const bool encrypted_bool =
                    encrypted_v != nullptr && encrypted_v->is_bool();
                if (encrypted_bool) encrypted = encrypted_v->bool_value;

                std::string local_why;
                const JsonValue* container = movie->find("container");
                const JsonValue* video = movie->find("video");
                const JsonValue* audio = movie->find("audio");

                if (!get_nonempty_string_field(*movie, "category", &category, &local_why) ||
                    category != "Logo") {
                    local_error = spec.name + ": category is not Logo";
                } else if (!get_nonempty_string_field(*movie, "relative_path", &relative_path,
                                                      &local_why) ||
                           relative_path != expected_rel) {
                    local_error = spec.name + ": relative_path mismatch (expected " + expected_rel + ")";
                } else if (!get_nonempty_string_field(*movie, "compression", &compression,
                                                      &local_why) ||
                           compression != "none") {
                    local_error = spec.name + ": compression is not none";
                } else if (!encrypted_bool || encrypted) {
                    local_error = spec.name + ": encrypted flag is not false";
                } else if (!get_number_field(*movie, "data_size", &data_size, &local_why) ||
                           data_size <= 0.0 || std::floor(data_size) != data_size) {
                    local_error = spec.name + ": invalid data_size";
                } else if (!get_nonempty_string_field(*movie, "sha256", &sha, &local_why) ||
                           !is_lower_hex_sha256(sha)) {
                    local_error = spec.name + ": invalid sha256";
                } else if (container == nullptr || !container->is_object() ||
                           !get_number_field(*container, "duration_seconds",
                                             &container_duration, &local_why) ||
                           container_duration <= 0.0) {
                    local_error = spec.name + ": invalid container.duration_seconds";
                } else if (video == nullptr || !video->is_object() ||
                           !get_nonempty_string_field(*video, "codec_name",
                                                      &video_codec, &local_why)) {
                    local_error = spec.name + ": missing video.codec_name";
                } else if (audio == nullptr || !audio->is_object() ||
                           !get_nonempty_string_field(*audio, "codec_name",
                                                      &audio_codec, &local_why)) {
                    local_error = spec.name + ": missing audio.codec_name";
                } else {
                    int width = 0, height = 0;
                    double dummy = 0.0;
                    if (!get_int_field(*video, "width", &width, &local_why) || width <= 0 ||
                        !get_int_field(*video, "height", &height, &local_why) || height <= 0) {
                        local_error = spec.name + ": invalid video dimensions";
                    } else {
                        // Cross-check against data/config/boot_config.json.
                        const std::string cfg_uri =
                            cfg_logo_movies->get_string(spec.variant);
                        const JsonValue* cfg_movie = cfg_movies->find(spec.variant);
                        double cfg_bytes = 0.0;
                        std::string cfg_sha, cfg_rel;
                        if (cfg_uri != "Movie/" + relative_path) {
                            local_error = spec.name + ": boot_config logo_movies." +
                                          spec.variant + " mismatch";
                        } else if (cfg_movie == nullptr || !cfg_movie->is_object() ||
                                   !get_number_field(*cfg_movie, "bytes", &cfg_bytes, &local_why) ||
                                   cfg_bytes != data_size) {
                            local_error = spec.name + ": boot_config bytes mismatch";
                        } else if (!get_nonempty_string_field(*cfg_movie, "sha256", &cfg_sha,
                                                              &local_why) ||
                                   cfg_sha != sha) {
                            local_error = spec.name + ": boot_config sha256 mismatch";
                        } else if (!get_nonempty_string_field(*cfg_movie, "relative_path",
                                                              &cfg_rel, &local_why) ||
                                   cfg_rel != relative_path) {
                            local_error = spec.name + ": boot_config relative_path mismatch";
                        } else if (std::fabs(cfg_duration - container_duration) > 1.0e-6) {
                            local_error = spec.name + ": boot_config duration mismatch";
                        } else {
                            (void)dummy;
                            std::string prepared_error;
                            if (!prepared_loaded) {
                                local_error = spec.name +
                                    ": prepared movies manifest unavailable";
                            } else if (!verify_prepared_logo(
                                           prepared, spec.index, spec.name, sha,
                                           data_size, container_duration, &info,
                                           &prepared_error)) {
                                local_error = prepared_error;
                            } else {
                                info.relative_path = relative_path;
                                info.uri = "Movie/" + relative_path;
                                info.data_size = static_cast<std::uint64_t>(data_size);
                                info.sha256 = sha;
                                info.duration_seconds = container_duration;
                                info.width = width;
                                info.height = height;
                                info.video_codec = video_codec;
                                info.audio_codec = audio_codec;
                                info.metadata_verified = true;
                                info.payload_present = false;
                                info.detail =
                                    "metadata verified from video_inventory.json + "
                                    "boot_config.json + prepared_movies_manifest.json; "
                                    "MP4 payload is original media and not committed";
                            }
                        }
                    }
                }
            }
            if (!info.metadata_verified) {
                if (local_error.empty()) local_error = spec.name + ": metadata verification failed";
                info.detail = "metadata verification failed: " + local_error;
                all_ok = false;
                record_metadata_error(local_error);
            }
            logos.push_back(std::move(info));
        }
        metadata_ok = all_ok && logos.size() == 3;
        if (metadata_ok && metadata_error.empty()) metadata_error.clear();
    }
};

ConvertedBootMediaPlayer::ConvertedBootMediaPlayer(std::string repo_root)
    : impl_(std::make_unique<Impl>(resolve_repo_root(repo_root))) {}

ConvertedBootMediaPlayer::~ConvertedBootMediaPlayer() = default;

bool ConvertedBootMediaPlayer::metadata_ok() const { return impl_->metadata_ok; }

const std::string& ConvertedBootMediaPlayer::metadata_error() const {
    return impl_->metadata_error;
}

const std::vector<ConvertedLogoMediaInfo>& ConvertedBootMediaPlayer::logos() const {
    return impl_->logos;
}

void ConvertedBootMediaPlayer::set_failure(bool fail, std::string message) {
    impl_->fail = fail;
    if (!message.empty()) {
        impl_->failure_message = std::move(message);
    } else if (fail) {
        impl_->failure_message = "logo media playback failed";
    }
}

int ConvertedBootMediaPlayer::play_calls() const { return impl_->play_calls; }
int ConvertedBootMediaPlayer::stop_calls() const { return impl_->stop_calls; }
boot::BootMediaStatus ConvertedBootMediaPlayer::status() const { return impl_->status; }
const std::string& ConvertedBootMediaPlayer::current_uri() const {
    return impl_->current_uri;
}
double ConvertedBootMediaPlayer::duration_seconds() const { return impl_->duration; }
double ConvertedBootMediaPlayer::elapsed_seconds() const { return impl_->elapsed; }

bool ConvertedBootMediaPlayer::play(std::string_view uri,
                                    double fallback_duration_seconds,
                                    std::string* error) {
    Impl& d = *impl_;
    ++d.play_calls;
    if (error != nullptr) error->clear();
    if (d.fail) {
        d.status = boot::BootMediaStatus::Failed;
        d.current_uri = std::string(uri);
        d.elapsed = 0.0;
        set_error(error, d.failure_message);
        return false;
    }
    if (!d.metadata_ok) {
        d.status = boot::BootMediaStatus::Failed;
        d.current_uri = std::string(uri);
        d.elapsed = 0.0;
        set_error(error, d.metadata_error.empty()
                             ? std::string("logo media metadata is not verified")
                             : d.metadata_error);
        return false;
    }
    const ConvertedLogoMediaInfo* found = nullptr;
    for (const ConvertedLogoMediaInfo& info : d.logos) {
        if (info.metadata_verified && info.uri == uri) {
            found = &info;
            break;
        }
    }
    if (found == nullptr) {
        d.status = boot::BootMediaStatus::Failed;
        d.current_uri = std::string(uri);
        d.elapsed = 0.0;
        set_error(error, "no verified logo media metadata for " + std::string(uri));
        return false;
    }
    d.current_uri = std::string(uri);
    double duration = found->duration_seconds;
    if (!(duration > 0.0)) duration = fallback_duration_seconds;
    if (!(duration > 0.0)) duration = 1.0;
    d.duration = duration;
    d.elapsed = 0.0;
    d.status = boot::BootMediaStatus::Playing;
    return true;
}

boot::BootMediaStatus ConvertedBootMediaPlayer::update(double dt, std::string* error) {
    Impl& d = *impl_;
    if (error != nullptr) error->clear();
    if (d.status != boot::BootMediaStatus::Playing) return d.status;
    if (d.fail) {
        d.status = boot::BootMediaStatus::Failed;
        set_error(error, d.failure_message);
        return d.status;
    }
    if (dt > 0.0) d.elapsed += dt;
    if (d.elapsed + 1.0e-9 >= d.duration) {
        d.elapsed = d.duration;
        d.status = boot::BootMediaStatus::Finished;
    }
    return d.status;
}

void ConvertedBootMediaPlayer::stop() {
    Impl& d = *impl_;
    ++d.stop_calls;
    d.status = boot::BootMediaStatus::Stopped;
    d.elapsed = 0.0;
}

// ===========================================================================
// UI snapshot helpers
// ===========================================================================

namespace {

BootSliceUiScreen capture_screen(const std::string& phase, const std::string& asset,
                                 dg::ui::ScreenRuntime& screen,
                                 const dg::loc_ui::LocUiRuntime& runtime,
                                 int appended_language_buttons,
                                 const std::vector<std::string>& language_labels) {
    BootSliceUiScreen out;
    out.phase = phase;
    out.asset = asset;
    out.language = runtime.selected_language();
    out.appended_language_buttons = appended_language_buttons;
    out.language_labels = language_labels;
    out.node_count = screen.node_count();
    for (int i = 0; i < out.node_count; ++i) {
        if (screen.is_drawn(i)) ++out.drawn_count;
        if (screen.can_focus(i)) ++out.focusable_count;
        const WidgetNode& node = screen.model().nodes[static_cast<std::size_t>(i)];
        const std::string& text = screen.node_text(i);
        if (node.text.present || !text.empty()) {
            BootSliceUiText row;
            row.path = node.path;
            row.key = node.text.key;
            row.text = text;
            if (!text.empty()) ++out.text_count;
            out.texts.push_back(std::move(row));
        }
    }
    return out;
}

void upsert_screen(std::vector<BootSliceUiScreen>& screens, BootSliceUiScreen snap) {
    for (BootSliceUiScreen& existing : screens) {
        if (existing.phase == snap.phase) {
            existing = std::move(snap);
            return;
        }
    }
    screens.push_back(std::move(snap));
}

std::string first_text_under(const dg::ui::ScreenRuntime& screen,
                             const std::string& path_prefix) {
    const dg::ui::ScreenModel& model = screen.model();
    for (int i = 0; i < screen.node_count(); ++i) {
        const WidgetNode& node = model.nodes[static_cast<std::size_t>(i)];
        if (node.path == path_prefix) {
            const std::string& text = screen.node_text(i);
            if (!text.empty()) return text;
        } else if (starts_with(node.path, path_prefix) &&
                   node.path.size() > path_prefix.size() &&
                   node.path[path_prefix.size()] == '/') {
            const std::string& text = screen.node_text(i);
            if (!text.empty()) return text;
        }
    }
    return std::string();
}

std::string hash_ui_texts(const std::vector<BootSliceUiText>& texts) {
    std::string payload;
    for (const BootSliceUiText& row : texts) {
        payload += row.path;
        payload.push_back('|');
        payload += row.key;
        payload.push_back('|');
        payload += row.text;
        payload.push_back('\n');
    }
    return sha256_of(payload);
}

std::string hash_language_labels(const std::vector<std::string>& labels) {
    std::string payload;
    for (const std::string& label : labels) {
        payload += label;
        payload.push_back('\n');
    }
    return sha256_of(payload);
}

// ---------------------------------------------------------------------------
// Deterministic summary.json writer
// ---------------------------------------------------------------------------

std::string json_quote(std::string_view text) {
    std::string out = "\"";
    for (const unsigned char ch : text) {
        switch (ch) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\b': out += "\\b"; break;
        case '\f': out += "\\f"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (ch < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(ch));
                out += buf;
            } else {
                out.push_back(static_cast<char>(ch));
            }
            break;
        }
    }
    out.push_back('"');
    return out;
}

std::string json_bool(bool value) { return value ? "true" : "false"; }

std::string build_summary_json(const BootSliceResult& r) {
    std::ostringstream o;
    o << "{\n";
    o << "  \"schema\": " << json_quote(kSummarySchema) << ",\n";
    o << "  \"ok\": " << json_bool(r.ok) << ",\n";
    o << "  \"reached_title\": " << json_bool(r.reached_title) << ",\n";
    o << "  \"error\": " << json_quote(r.error) << ",\n";
    o << "  \"error_code\": " << json_quote(r.error_code) << ",\n";
    o << "  \"error_detail\": " << json_quote(r.error_detail) << ",\n";
    o << "  \"final_phase\": " << json_quote(r.final_phase) << ",\n";
    o << "  \"entered_states\": [";
    for (std::size_t i = 0; i < r.entered_states.size(); ++i) {
        if (i != 0) o << ", ";
        o << json_quote(r.entered_states[i]);
    }
    o << "],\n";
    o << "  \"ticks\": " << r.ticks << ",\n";
    o << "  \"simulated_seconds\": " << format_fixed(r.simulated_seconds, 6) << ",\n";
    o << "  \"active_language\": " << json_quote(r.active_language) << ",\n";
    o << "  \"ui_language\": " << json_quote(r.ui_language) << ",\n";

    o << "  \"logo\": {"
      << "\"variant\": " << json_quote(r.logo_variant)
      << ", \"uri\": " << json_quote(r.logo_uri)
      << ", \"played\": " << json_bool(r.logo_played)
      << ", \"finished\": " << json_bool(r.logo_finished)
      << ", \"duration_seconds\": " << format_fixed(r.logo_duration_seconds, 6) << "},\n";

    o << "  \"notice\": {"
      << "\"shown\": " << json_bool(r.notice_shown)
      << ", \"heading_key\": " << json_quote(r.notice_heading_key)
      << ", \"body_key\": " << json_quote(r.notice_body_key)
      << ", \"heading\": " << json_quote(r.notice_heading)
      << ", \"body\": " << json_quote(r.notice_body)
      << ", \"text\": " << json_quote(r.notice_text) << "},\n";

    o << "  \"title\": {"
      << "\"new_game_label\": " << json_quote(r.title_new_game_label)
      << ", \"continue_label\": " << json_quote(r.title_continue_label)
      << ", \"settings_label\": " << json_quote(r.title_settings_label)
      << ", \"exit_label\": " << json_quote(r.title_exit_label) << "},\n";

    o << "  \"save\": {"
      << "\"mode\": " << json_quote(r.save_mode)
      << ", \"recovered\": " << json_bool(r.save_recovered)
      << ", \"has_played_boot_flow\": " << json_bool(r.has_played_boot_flow)
      << ", \"has_saved_language\": " << json_bool(r.has_saved_language)
      << ", \"saved_language\": " << json_quote(r.saved_language)
      << ", \"has_game_save\": " << json_bool(r.has_game_save)
      << ", \"writes\": " << r.save_writes
      << ", \"system_present\": " << json_bool(r.system_save_present)
      << ", \"system_bytes\": " << r.system_save_bytes
      << ", \"system_sha256\": " << json_quote(r.system_save_sha256)
      << ", \"settings_present\": " << json_bool(r.settings_save_present)
      << ", \"settings_bytes\": " << r.settings_save_bytes
      << ", \"settings_sha256\": " << json_quote(r.settings_save_sha256) << "},\n";

    o << "  \"trace\": {"
      << "\"lines\": " << r.trace_lines
      << ", \"entries\": " << r.trace.size()
      << ", \"hash\": " << json_quote(r.trace_hash) << "},\n";

    o << "  \"assets\": [";
    for (std::size_t i = 0; i < r.assets.size(); ++i) {
        const BootSliceAssetInfo& a = r.assets[i];
        o << (i == 0 ? "\n" : ",\n");
        const std::uint64_t bytes = a.files.empty() ? 0 : a.files[0].bytes;
        const std::string sha = a.files.empty() ? std::string() : a.files[0].sha256;
        const std::string role = a.files.empty() ? std::string() : a.files[0].role;
        o << "    {\"asset_id\": " << json_quote(a.asset_id)
          << ", \"kind\": " << json_quote(a.kind)
          << ", \"primary_source\": " << json_quote(a.primary_source)
          << ", \"role\": " << json_quote(role)
          << ", \"present\": " << json_bool(a.present)
          << ", \"loaded\": " << json_bool(a.loaded)
          << ", \"widget_count\": " << a.widget_count
          << ", \"text_count\": " << a.text_count
          << ", \"export_count\": " << a.export_count
          << ", \"command_count\": " << a.command_count
          << ", \"bytes\": " << bytes
          << ", \"sha256\": " << json_quote(sha)
          << ", \"detail\": " << json_quote(a.detail) << "}";
    }
    o << (r.assets.empty() ? "],\n" : "\n  ],\n");

    o << "  \"media\": [";
    for (std::size_t i = 0; i < r.media.size(); ++i) {
        const ConvertedLogoMediaInfo& m = r.media[i];
        o << (i == 0 ? "\n" : ",\n");
        o << "    {\"name\": " << json_quote(m.name)
          << ", \"variant\": " << json_quote(m.variant)
          << ", \"relative_path\": " << json_quote(m.relative_path)
          << ", \"uri\": " << json_quote(m.uri)
          << ", \"data_size\": " << m.data_size
          << ", \"sha256\": " << json_quote(m.sha256)
          << ", \"duration_seconds\": " << format_fixed(m.duration_seconds, 6)
          << ", \"width\": " << m.width
          << ", \"height\": " << m.height
          << ", \"video_codec\": " << json_quote(m.video_codec)
          << ", \"audio_codec\": " << json_quote(m.audio_codec)
          << ", \"metadata_verified\": " << json_bool(m.metadata_verified)
          << ", \"payload_present\": " << json_bool(m.payload_present)
          << ", \"detail\": " << json_quote(m.detail) << "}";
    }
    o << (r.media.empty() ? "],\n" : "\n  ],\n");

    o << "  \"ui_screens\": [";
    for (std::size_t i = 0; i < r.ui_screens.size(); ++i) {
        const BootSliceUiScreen& s = r.ui_screens[i];
        o << (i == 0 ? "\n" : ",\n");
        o << "    {\"phase\": " << json_quote(s.phase)
          << ", \"asset\": " << json_quote(s.asset)
          << ", \"language\": " << json_quote(s.language)
          << ", \"node_count\": " << s.node_count
          << ", \"drawn_count\": " << s.drawn_count
          << ", \"focusable_count\": " << s.focusable_count
          << ", \"text_count\": " << s.text_count
          << ", \"appended_language_buttons\": " << s.appended_language_buttons
          << ", \"texts\": [";
        for (std::size_t j = 0; j < s.texts.size(); ++j) {
            if (j != 0) o << ", ";
            o << "{\"path\": " << json_quote(s.texts[j].path)
              << ", \"key\": " << json_quote(s.texts[j].key)
              << ", \"text\": " << json_quote(s.texts[j].text) << "}";
        }
        o << "], \"language_labels\": [";
        for (std::size_t j = 0; j < s.language_labels.size(); ++j) {
            if (j != 0) o << ", ";
            o << json_quote(s.language_labels[j]);
        }
        o << "]}";
    }
    o << (r.ui_screens.empty() ? "],\n" : "\n  ],\n");

    o << "  \"languages\": [";
    for (std::size_t i = 0; i < r.languages.size(); ++i) {
        const BootSliceLanguageInfo& l = r.languages[i];
        o << (i == 0 ? "\n" : ",\n");
        o << "    {\"order\": " << l.order
          << ", \"boot_code\": " << json_quote(l.boot_code)
          << ", \"ui_language_id\": " << json_quote(l.ui_language_id)
          << ", \"key\": " << json_quote(l.key)
          << ", \"label\": " << json_quote(l.label)
          << ", \"found\": " << json_bool(l.found) << "}";
    }
    o << (r.languages.empty() ? "],\n" : "\n  ],\n");

    o << "  \"warnings\": [";
    for (std::size_t i = 0; i < r.warnings.size(); ++i) {
        if (i != 0) o << ", ";
        o << json_quote(r.warnings[i]);
    }
    o << "],\n";
    o << "  \"golden_format\": " << json_quote(kGoldenSchema) << ",\n";
    o << "  \"golden_entry_count\": " << r.golden_entries.size() << "\n";
    o << "}\n";
    return o.str();
}

}  // namespace

// ===========================================================================
// Golden entries / format / verify / outputs
// ===========================================================================

std::vector<std::pair<std::string, std::string>> boot_slice_golden_entries(
    const BootSliceResult& r) {
    std::vector<std::pair<std::string, std::string>> out;
    auto add = [&out](const std::string& key, const std::string& value) {
        out.emplace_back(key, value);
    };
    auto b = [](bool value) { return std::string(value ? "true" : "false"); };

    add("schema", kGoldenSchema);
    add("ok", b(r.ok));
    add("reached_title", b(r.reached_title));
    add("error_code", one_line(r.error_code));
    add("error_detail", one_line(r.error_detail));
    add("error", one_line(r.error));
    add("final_phase", one_line(r.final_phase));
    add("entered_states", one_line(join_strings(r.entered_states, ",")));
    add("ticks", std::to_string(r.ticks));
    add("simulated_seconds", format_fixed(r.simulated_seconds, 6));
    add("active_language", one_line(r.active_language));
    add("ui_language", one_line(r.ui_language));

    add("logo.variant", one_line(r.logo_variant));
    add("logo.uri", one_line(r.logo_uri));
    add("logo.played", b(r.logo_played));
    add("logo.finished", b(r.logo_finished));
    add("logo.duration_seconds", format_fixed(r.logo_duration_seconds, 6));

    add("notice.shown", b(r.notice_shown));
    add("notice.heading_key", one_line(r.notice_heading_key));
    add("notice.body_key", one_line(r.notice_body_key));
    add("notice.heading", one_line(r.notice_heading));
    add("notice.body_sha256", sha256_of(r.notice_body));
    add("notice.text_sha256", sha256_of(r.notice_text));

    add("title.new_game_label", one_line(r.title_new_game_label));
    add("title.continue_label", one_line(r.title_continue_label));
    add("title.settings_label", one_line(r.title_settings_label));
    add("title.exit_label", one_line(r.title_exit_label));

    add("save.mode", one_line(r.save_mode));
    add("save.recovered", b(r.save_recovered));
    add("save.has_played_boot_flow", b(r.has_played_boot_flow));
    add("save.has_saved_language", b(r.has_saved_language));
    add("save.saved_language", one_line(r.saved_language));
    add("save.has_game_save", b(r.has_game_save));
    add("save.writes", std::to_string(r.save_writes));
    add("save.system_present", b(r.system_save_present));
    add("save.system_bytes", std::to_string(r.system_save_bytes));
    add("save.system_sha256", one_line(r.system_save_sha256));
    add("save.settings_present", b(r.settings_save_present));
    add("save.settings_bytes", std::to_string(r.settings_save_bytes));
    add("save.settings_sha256", one_line(r.settings_save_sha256));

    add("trace.hash", one_line(r.trace_hash));
    add("trace.lines", std::to_string(r.trace_lines));
    add("trace.entries", std::to_string(r.trace.size()));

    add("assets.count", std::to_string(r.assets.size()));
    int assets_loaded = 0;
    for (const BootSliceAssetInfo& a : r.assets) {
        if (a.loaded) ++assets_loaded;
    }
    add("assets.loaded", std::to_string(assets_loaded));
    for (const BootSliceAssetInfo& a : r.assets) {
        const std::string p = "asset." + a.asset_id;
        add(p + ".kind", one_line(a.kind));
        add(p + ".source", one_line(a.primary_source));
        add(p + ".present", b(a.present));
        add(p + ".loaded", b(a.loaded));
        add(p + ".widgets", std::to_string(a.widget_count));
        add(p + ".texts", std::to_string(a.text_count));
        add(p + ".exports", std::to_string(a.export_count));
        add(p + ".commands", std::to_string(a.command_count));
        add(p + ".bytes", std::to_string(a.files.empty() ? 0 : a.files[0].bytes));
        add(p + ".sha256", one_line(a.files.empty() ? std::string() : a.files[0].sha256));
    }

    add("media.count", std::to_string(r.media.size()));
    for (const ConvertedLogoMediaInfo& m : r.media) {
        const std::string p = "media." + (m.variant.empty() ? m.name : m.variant);
        add(p + ".name", one_line(m.name));
        add(p + ".variant", one_line(m.variant));
        add(p + ".relative_path", one_line(m.relative_path));
        add(p + ".uri", one_line(m.uri));
        add(p + ".data_size", std::to_string(m.data_size));
        add(p + ".sha256", one_line(m.sha256));
        add(p + ".duration_seconds", format_fixed(m.duration_seconds, 6));
        add(p + ".width", std::to_string(m.width));
        add(p + ".height", std::to_string(m.height));
        add(p + ".video_codec", one_line(m.video_codec));
        add(p + ".audio_codec", one_line(m.audio_codec));
        add(p + ".metadata_verified", b(m.metadata_verified));
        add(p + ".payload_present", b(m.payload_present));
    }

    add("ui.count", std::to_string(r.ui_screens.size()));
    for (const BootSliceUiScreen& s : r.ui_screens) {
        const std::string p = "ui." + s.phase;
        add(p + ".asset", one_line(s.asset));
        add(p + ".language", one_line(s.language));
        add(p + ".nodes", std::to_string(s.node_count));
        add(p + ".drawn", std::to_string(s.drawn_count));
        add(p + ".focusable", std::to_string(s.focusable_count));
        add(p + ".text_count", std::to_string(s.text_count));
        add(p + ".appended_language_buttons", std::to_string(s.appended_language_buttons));
        add(p + ".texts_sha256", hash_ui_texts(s.texts));
        add(p + ".language_labels_sha256", hash_language_labels(s.language_labels));
    }

    add("languages.count", std::to_string(r.languages.size()));
    for (const BootSliceLanguageInfo& l : r.languages) {
        const std::string p = "language." + std::to_string(l.order);
        add(p + ".boot_code", one_line(l.boot_code));
        add(p + ".ui_language_id", one_line(l.ui_language_id));
        add(p + ".key", one_line(l.key));
        add(p + ".label", one_line(l.label));
        add(p + ".found", b(l.found));
    }
    add("warnings.count", std::to_string(r.warnings.size()));
    return out;
}

std::string format_boot_slice_golden(const BootSliceResult& result) {
    const auto entries = boot_slice_golden_entries(result);
    std::string out;
    out += "# ";
    out += kGoldenSchema;
    out += "\n";
    out += "# Deterministic golden for the real-data boot-to-title runtime slice (task r12).\n";
    out += "# Format: key=value, '#' comments ignored, UTF-8, LF line endings.\n";
    for (const auto& entry : entries) {
        out += entry.first;
        out.push_back('=');
        out += entry.second;
        out.push_back('\n');
    }
    return out;
}

bool write_boot_slice_golden(const BootSliceResult& result,
                             const std::string& golden_path, std::string* error) {
    if (error != nullptr) error->clear();
    if (dg::platform::normalizePath(golden_path).empty()) {
        set_error(error, "golden_path is empty");
        return false;
    }
    return write_file_text(golden_path, format_boot_slice_golden(result), error);
}

BootSliceGoldenVerifyResult verify_boot_slice_golden(
    const BootSliceResult& result, const std::string& golden_path) {
    BootSliceGoldenVerifyResult out;
    std::string text;
    std::string read_error;
    if (!read_file_text(golden_path, &text, &read_error)) {
        out.error = read_error;
        return out;
    }

    std::map<std::string, std::string> expected;
    std::istringstream in(text);
    std::string line;
    std::size_t line_number = 0;
    while (std::getline(in, line)) {
        ++line_number;
        if (!line.empty() && line.back() == '\r') line.pop_back();
        if (line.empty() || line[0] == '#') continue;
        const std::size_t eq = line.find('=');
        if (eq == std::string::npos || eq == 0) {
            out.error = "malformed golden line " + std::to_string(line_number);
            return out;
        }
        const std::string key = line.substr(0, eq);
        const std::string value = line.substr(eq + 1);
        if (!expected.emplace(key, value).second) {
            out.error = "duplicate golden key '" + key + "' on line " +
                        std::to_string(line_number);
            return out;
        }
    }

    const auto actual_entries = boot_slice_golden_entries(result);
    std::map<std::string, std::string> actual;
    for (const auto& entry : actual_entries) {
        if (!actual.emplace(entry.first, entry.second).second) {
            out.error = "duplicate actual golden key '" + entry.first + "'";
            return out;
        }
    }

    for (const auto& kv : actual) {
        const auto it = expected.find(kv.first);
        if (it == expected.end()) {
            out.mismatches.push_back("missing: " + kv.first);
            continue;
        }
        ++out.checked;
        if (it->second != kv.second) {
            out.mismatches.push_back("mismatch: " + kv.first + " expected=\"" +
                                     it->second + "\" actual=\"" + kv.second + "\"");
        }
    }
    for (const auto& kv : expected) {
        if (actual.find(kv.first) == actual.end()) {
            out.mismatches.push_back("unknown: " + kv.first);
        }
    }
    out.ok = out.error.empty() && out.mismatches.empty();
    return out;
}

bool write_boot_slice_outputs(const BootSliceResult& result,
                              const std::string& output_dir, std::string* error) {
    if (error != nullptr) error->clear();
    const std::string dir = dg::platform::normalizePath(output_dir);
    if (dir.empty()) {
        set_error(error, "output_dir is empty");
        return false;
    }
    std::string dir_error;
    if (!dg::platform::createDirectories(dir, &dir_error)) {
        set_error(error, "cannot create output_dir: " +
                             (dir_error.empty() ? std::string("unknown error") : dir_error));
        return false;
    }
    const std::string trace_text =
        result.trace_text.empty() ? std::string() : result.trace_text + "\n";
    std::string write_error;
    if (!write_file_text(dg::platform::pathJoin(dir, "trace.txt"), trace_text,
                         &write_error)) {
        set_error(error, write_error);
        return false;
    }
    if (!write_file_text(dg::platform::pathJoin(dir, "golden.txt"),
                         format_boot_slice_golden(result), &write_error)) {
        set_error(error, write_error);
        return false;
    }
    if (!write_file_text(dg::platform::pathJoin(dir, "summary.json"),
                         build_summary_json(result), &write_error)) {
        set_error(error, write_error);
        return false;
    }
    return true;
}

// ===========================================================================
// run_boot_slice: narrow entry adapter
// ===========================================================================

namespace {

bool is_safe_fresh_target(const std::string& dir, const std::string& cwd,
                          const std::string& repo_root) {
    if (dir.empty()) return false;
    if (dir == cwd || dir == repo_root) return false;
    if (dir == "/" || dir == "//" || dir == ".") return false;
    const std::string parent = dg::platform::pathDirname(dir);
    if (parent == dir) return false;  // root or drive root
    return true;
}

}  // namespace

BootSliceResult run_boot_slice(const BootSliceOptions& options) {
    BootSliceResult result;
    const std::string cwd = current_cwd();
    const std::string repo_root =
        resolve_repo_root(options.repo_root.empty() ? std::string(".") : options.repo_root);
    const bool want_persistence = options.write_outputs && options.use_persistence_save;
    const std::string save_mode = want_persistence ? "persistence" : "memory";
    result.save_mode = save_mode;

    std::string output_dir;
    std::string save_dir;
    if (options.write_outputs) {
        const std::string out_opt =
            options.output_dir.empty() ? std::string("boot_slice_output") : options.output_dir;
        output_dir = resolve_abs(out_opt, cwd);
        if (want_persistence) {
            save_dir = options.save_dir.empty() ? dg::platform::pathJoin(output_dir, "save")
                                                : resolve_abs(options.save_dir, cwd);
        }
    }

    auto finalize = [&]() {
        result.ok = result.reached_title && result.error.empty();
        result.entered_states_joined = join_strings(result.entered_states, ",");
        result.trace_text = boot::BootFlow::format_trace(result.trace);
        if (result.trace.empty()) {
            result.trace_lines = 0;
        } else {
            result.trace_lines =
                1 + static_cast<int>(std::count(result.trace_text.begin(),
                                                result.trace_text.end(), '\n'));
        }
        result.trace_hash = boot::BootFlow::hash_trace(result.trace);
        result.golden_entries = boot_slice_golden_entries(result);
        if (options.write_outputs && !output_dir.empty()) {
            std::string write_error;
            if (!write_boot_slice_outputs(result, output_dir, &write_error)) {
                if (result.error.empty()) result.error = "write outputs: " + write_error;
                result.ok = false;
                result.golden_entries = boot_slice_golden_entries(result);
            }
        }
    };

    // fresh: remove output_dir (default save_dir lives inside it) and an
    // explicit save_dir outside output_dir so the run really starts clean.
    if (options.write_outputs && options.fresh) {
        if (!is_safe_fresh_target(output_dir, cwd, repo_root)) {
            result.error = "refusing to remove unsafe output_dir for fresh run";
            finalize();
            return result;
        }
        std::error_code ec;
        std::filesystem::remove_all(std::filesystem::path(output_dir), ec);
        if (ec) {
            result.error = "fresh: cannot remove output_dir: " + ec.message();
            finalize();
            return result;
        }
        if (want_persistence && !save_dir.empty() && save_dir != output_dir &&
            !starts_with(save_dir, output_dir + "/")) {
            if (!starts_with(output_dir, save_dir + "/") &&
                is_safe_fresh_target(save_dir, cwd, repo_root)) {
                std::error_code save_ec;
                std::filesystem::remove_all(std::filesystem::path(save_dir), save_ec);
                if (save_ec) {
                    result.error =
                        "fresh: cannot remove save_dir: " + save_ec.message();
                    finalize();
                    return result;
                }
            }
        }
    }

    auto execute = [&]() {
        if (options.max_ticks <= 0) {
            result.error = "max_ticks must be positive";
            return;
        }
        if (!options.select_language.empty() &&
            boot::language_index(options.select_language) < 0) {
            result.error = "unsupported select_language: " + options.select_language;
            return;
        }

        boot::BootConfig config;
        std::string err;
        if (!load_boot_config_from_repo(repo_root, &config, &err)) {
            result.error = "boot config: " + err;
            return;
        }

        dg::loc_ui::LocUiRuntime runtime;
        if (!runtime.load_repo(repo_root, &err)) {
            result.error = "localization runtime: " + err;
            return;
        }
        dg::ui::WidgetCatalog catalog;
        if (!catalog.load_repo(repo_root, &err)) {
            result.error = "widget catalog: " + err;
            return;
        }
        for (const std::string& warning : catalog.warnings()) {
            result.warnings.push_back("catalog: " + warning);
        }

        // Converted asset source + media metadata.
        ConvertedAssetSourceOptions source_options;
        source_options.missing_asset = options.missing_asset;
        source_options.failing_asset = options.failing_asset;
        auto source = std::make_shared<ConvertedBootAssetSource>(repo_root, source_options);
        auto media = std::make_shared<ConvertedBootMediaPlayer>(repo_root);
        if (!media->metadata_ok()) {
            result.warnings.push_back("media: " + media->metadata_error());
        }
        if (options.media_failure) {
            media->set_failure(true, "injected media playback failure");
        }
        result.assets = source->asset_infos();
        result.media = media->logos();

        // Boot options + localization bridge (seeds initial language + notice text).
        boot::BootOptions boot_options;
        boot_options.switches.skip_splash = options.skip_splash;
        boot_options.switches.replay_boot_flow = options.replay_boot_flow;
        boot_options.switches.offline = true;
        boot_options.system_language_code = options.system_language;
        const dg::loc_ui::BootRuntimeBinding binding =
            dg::loc_ui::configure_boot_runtime(runtime, &boot_options, &config);
        if (!binding.ok) {
            result.error = "boot runtime binding: " + binding.error;
            return;
        }

        // Real save directory (persistence) or deterministic memory store.
        std::shared_ptr<boot::BootSaveStore> save_store;
        std::shared_ptr<dg::persistence::PersistenceBootSaveStore> persistence_store;
        std::shared_ptr<boot::MemoryBootSaveStore> memory_store;
        dg::persistence::PersistencePaths paths;
        dg::persistence::PersistenceOptions popts;
        if (want_persistence) {
            paths = dg::persistence::persistence_paths_for_root(save_dir);
            popts.languages = dg::persistence::language_defaults_from_boot_config(config);
            // Single-writer headless slice: no cross-process lock artifacts.
            popts.enable_write_lock = false;
            dg::persistence::PersistenceService service(paths, popts);
            const dg::save::Result<void> dirs = service.ensure_directories();
            if (!dirs.ok()) {
                result.error = "prepare save directories: " + dirs.error().message;
                return;
            }
            persistence_store =
                std::make_shared<dg::persistence::PersistenceBootSaveStore>(paths, popts);
            save_store = persistence_store;
        } else {
            memory_store = std::make_shared<boot::MemoryBootSaveStore>();
            save_store = memory_store;
        }

        // Callbacks + UI snapshots from the extracted widget layouts.
        boot::BootCallbacks callbacks = dg::loc_ui::make_boot_callbacks(runtime);
        dg::ui::ScreenRuntime screen;
        std::string ui_error;
        auto note_ui_error = [&](const std::string& where, const std::string& message) {
            if (ui_error.empty()) {
                ui_error = where + ": " + (message.empty() ? "unknown UI error" : message);
            }
        };
        std::vector<std::string> entered_states;
        callbacks.on_phase_entered = [&](boot::BootContext& c) {
            const std::string phase = boot_state_name(c.phase);
            if (phase != "none") entered_states.push_back(phase);

            // Mirror BootFlow's active language into the localization runtime.
            // ChecksState resolves a saved/system language without calling
            // apply_language, so the first UI phase after Checks must sync it.
            if (!c.active_language_code.empty() &&
                runtime.resolve_language_id(c.active_language_code) !=
                    runtime.selected_language()) {
                dg::loc_ui::apply_boot_language(runtime, c.active_language_code);
            }

            dg::ui::InstantiateOptions inst;
            inst.language = runtime.selected_language();
            std::string load_error;
            if (c.phase == boot::BootPhase::Notice) {
                result.notice_shown = true;
                result.notice_heading_key = config.notice_heading_key;
                result.notice_body_key = config.notice_body_key;
                if (!screen.load_extracted(catalog, "WB_Boot", inst, &load_error)) {
                    note_ui_error("notice/WB_Boot", load_error);
                    return;
                }
                const int h_idx = screen.find_node("Root/Attention/TextBlock_Heading");
                const int b_idx = screen.find_node("Root/Attention/TextBlock_Body");
                std::string heading = h_idx >= 0 ? screen.node_text(h_idx) : std::string();
                std::string body = b_idx >= 0 ? screen.node_text(b_idx) : std::string();
                if (heading.empty()) {
                    heading = dg::loc_ui::resolve_boot_notice(
                                  runtime, config.notice_heading_key,
                                  runtime.selected_language()).text;
                }
                if (body.empty()) {
                    body = dg::loc_ui::resolve_boot_notice(
                               runtime, config.notice_body_key, runtime.selected_language()).text;
                }
                result.notice_heading = heading;
                result.notice_body = body;
                result.notice_text = heading;
                if (!body.empty()) {
                    if (!heading.empty()) result.notice_text += "\n\n";
                    result.notice_text += body;
                }
                if (result.notice_text.empty()) result.notice_text = c.notice_text;
                upsert_screen(result.ui_screens,
                              capture_screen("notice", "WB_Boot", screen, runtime, 0, {}));
            } else if (c.phase == boot::BootPhase::Logo) {
                if (!screen.load_extracted(catalog, "WB_Title_Logo", inst, &load_error)) {
                    note_ui_error("logo/WB_Title_Logo", load_error);
                    return;
                }
                upsert_screen(result.ui_screens,
                              capture_screen("logo", "WB_Title_Logo", screen, runtime, 0, {}));
            } else if (c.phase == boot::BootPhase::LanguageSelect) {
                if (!screen.load_extracted(catalog, "WB_LanguageSelect", inst, &load_error)) {
                    note_ui_error("language_select/WB_LanguageSelect", load_error);
                    return;
                }
                const std::vector<dg::loc_ui::BootLanguageBinding> bindings =
                    dg::loc_ui::boot_language_bindings(runtime);
                std::vector<std::string> labels;
                int appended = 0;
                for (std::size_t i = 0; i < bindings.size(); ++i) {
                    const std::string child_name = "Lang_" + std::to_string(i);
                    std::string append_error;
                    const int idx = screen.append_template_child(
                        kLanguageButtonParent, catalog, kLanguageButtonTemplate,
                        child_name, inst, &append_error);
                    if (idx < 0) {
                        note_ui_error("language_select/append",
                                      child_name + ": " + append_error);
                        break;
                    }
                    std::string label = bindings[i].resolved_label;
                    if (label.empty()) label = bindings[i].ui_label;
                    if (label.empty()) label = bindings[i].boot_code;
                    const std::string root_path =
                        screen.model().nodes[static_cast<std::size_t>(idx)].path;
                    // append_template_child rebases the template root
                    // (SizeBox_Root) onto root_path, so the NavText node is
                    // root_path + "/Overlay_Root/NavButton/NavText".
                    const std::string nav_text_path =
                        root_path + "/Overlay_Root/NavButton/NavText";
                    if (!screen.set_text(nav_text_path, label)) {
                        note_ui_error("language_select/set_text",
                                      "missing text node " + nav_text_path);
                        break;
                    }
                    labels.push_back(label);
                    ++appended;
                }
                upsert_screen(
                    result.ui_screens,
                    capture_screen("language_select", "WB_LanguageSelect", screen, runtime,
                                   appended, labels));
            } else if (c.phase == boot::BootPhase::Title) {
                if (!screen.load_extracted(catalog, "WB_Title", inst, &load_error)) {
                    note_ui_error("title/WB_Title", load_error);
                    return;
                }
                result.title_new_game_label =
                    first_text_under(screen, "Root/VerticalBox_0/Button_NewGame");
                result.title_continue_label =
                    first_text_under(screen, "Root/VerticalBox_0/Button_Continue");
                result.title_settings_label =
                    first_text_under(screen, "Root/VerticalBox_0/Button_Setting");
                result.title_exit_label =
                    first_text_under(screen, "Root/VerticalBox_0/Button_Exit");
                upsert_screen(result.ui_screens,
                              capture_screen("title", "WB_Title", screen, runtime, 0, {}));
            }
        };

        boot::BootDependencies deps;
        deps.assets = source;
        deps.save_store = save_store;
        deps.media = media;
        deps.callbacks = callbacks;
        boot::BootFlow flow(config, boot_options, deps);
        dg::core::StateMachine machine;
        flow.install(machine);
        boot::BootContext& ctx = *flow.context();

        const int target_index = options.select_language.empty()
                                     ? -1
                                     : boot::language_index(options.select_language);
        bool confirm_sent = false;
        for (int tick = 0; tick < options.max_ticks; ++tick) {
            // BootFlow::install() queues the initial Checks push, so the stack
            // is still empty before the first step. Only stop on an empty
            // machine when there is no pending transition to apply.
            if (machine.quit_requested()) break;
            if (machine.empty() && !machine.has_pending_transitions()) break;
            if (machine.top_name() == boot::states::kLanguageSelect &&
                ctx.phase == boot::BootPhase::LanguageSelect && !confirm_sent) {
                if (target_index < 0 || ctx.selected_language_index == target_index) {
                    machine.events().push(boot::boot_events::kConfirm);
                    confirm_sent = true;
                } else if (ctx.selected_language_index < target_index) {
                    machine.events().push(boot::boot_events::kNavigateDown);
                } else {
                    machine.events().push(boot::boot_events::kNavigateUp);
                }
            }
            machine.step(kBootSliceFixedDt);
            if (ctx.phase == boot::BootPhase::Title && ctx.title_reached) break;
            if (ctx.phase == boot::BootPhase::Error) break;
        }

        result.ticks = static_cast<int>(machine.tick_index());
        result.simulated_seconds = static_cast<double>(result.ticks) * kBootSliceFixedDt;
        result.reached_title = ctx.title_reached;
        result.final_phase = boot_state_name(ctx.phase);
        result.active_language = ctx.active_language_code;
        result.ui_language = runtime.selected_language();
        result.entered_states = entered_states;
        result.trace = ctx.trace;
        result.save_recovered = ctx.save_recovered;
        result.save_writes = ctx.save_writes;

        // Materialise the default settings store (if the boot flow did not
        // create it through a language mirror write) and reconcile the system
        // and settings language models after BootFlow finishes.
        if (want_persistence) {
            const dg::persistence::BootstrapResult boot =
                persistence_store->service().bootstrap();
            if (!boot.ok && result.error.empty()) {
                result.error = "persistence bootstrap: " + boot.detail;
            }
        }

        if (ctx.error.code != boot::BootErrorCode::None) {
            result.error_code = boot::boot_error_code_name(ctx.error.code);
            result.error_detail = ctx.error.detail;
            result.error = result.error_code;
            if (!result.error_detail.empty()) result.error += ": " + result.error_detail;
        } else if (!ctx.title_reached) {
            result.error = "max ticks exceeded without reaching title";
            result.error_detail = "max_ticks=" + std::to_string(options.max_ticks);
        }

        result.logo_uri = ctx.logo_uri;
        result.logo_variant = played_logo_variant(config, ctx.logo_uri);
        result.logo_played = media->play_calls() > 0;
        result.logo_finished = media->status() == boot::BootMediaStatus::Finished;
        result.logo_duration_seconds = media->duration_seconds();

        if (want_persistence) {
            const boot::BootSaveLoadResult final_load = persistence_store->load();
            result.has_played_boot_flow = final_load.data.has_played_boot_flow;
            result.has_saved_language = final_load.data.has_saved_language;
            result.saved_language = final_load.data.language_code;
            result.has_game_save = final_load.data.has_game_save;

            auto snapshot_file = [&](const std::string& path, bool* present,
                                     std::uint64_t* bytes, std::string* sha,
                                     const char* label) {
                if (!dg::platform::fileExists(path)) return;
                *present = true;
                const dg::platform::FileReadResult read = dg::platform::readFile(path);
                if (read.ok()) {
                    *bytes = read.bytes.size();
                    *sha = sha256_of(read.bytes);
                } else {
                    result.warnings.push_back(std::string(label) + " read: " +
                                              (read.error.empty() ? std::string("I/O error")
                                                                  : read.error));
                }
            };
            snapshot_file(paths.system_path(), &result.system_save_present,
                          &result.system_save_bytes, &result.system_save_sha256,
                          "system save");
            snapshot_file(paths.settings_path(), &result.settings_save_present,
                          &result.settings_save_bytes, &result.settings_save_sha256,
                          "settings save");
        } else {
            const boot::BootSystemData data = memory_store->stored_data();
            result.has_played_boot_flow = data.has_played_boot_flow;
            result.has_saved_language = data.has_saved_language;
            result.saved_language = data.language_code;
            result.has_game_save = data.has_game_save;
        }

        result.assets = source->asset_infos();

        // Language binding snapshot (g06 boot order + localization labels).
        const std::vector<dg::loc_ui::BootLanguageBinding> bindings =
            dg::loc_ui::boot_language_bindings(runtime);
        result.languages.clear();
        result.languages.reserve(bindings.size());
        for (const dg::loc_ui::BootLanguageBinding& binding_row : bindings) {
            BootSliceLanguageInfo info;
            info.order = binding_row.order;
            info.boot_code = binding_row.boot_code;
            info.ui_language_id = binding_row.ui_language_id;
            info.key = binding_row.display_key;
            info.label = binding_row.resolved_label.empty() ? binding_row.ui_label
                                                            : binding_row.resolved_label;
            info.found = binding_row.label_found;
            result.languages.push_back(std::move(info));
        }

        for (const std::string& key : runtime.missing_keys()) {
            result.warnings.push_back("missing_key: " + key);
        }
        if (!ui_error.empty()) {
            if (result.error.empty()) {
                result.error = "ui: " + ui_error;
            } else {
                result.warnings.push_back("ui: " + ui_error);
            }
        }
    };

    execute();
    finalize();
    return result;
}

}  // namespace dg::bootslice
