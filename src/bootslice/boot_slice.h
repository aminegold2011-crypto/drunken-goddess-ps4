// Real-data boot-to-title runtime slice (task r12).
//
// Self-contained host module that drives the real g06 BootFlow state machine
// with converted datasets committed under the repository:
//   * data/config/boot_config.json -> BootConfig;
//   * data/localization/* + analysis/gameplay/extracted/text + font/atlas
//     manifests -> dg::loc_ui::LocUiRuntime + dg::ui::WidgetCatalog;
//   * analysis/gameplay extraction JSON (blueprint_probe, title event scripts)
//     and analysis/ui/layouts widget layouts -> ConvertedBootAssetSource;
//   * analysis/video/video_inventory.json logo metadata ->
//     ConvertedBootMediaPlayer (deterministic timer; MP4 payload not committed);
//   * dg::persistence::PersistenceBootSaveStore over a real save directory
//     (or MemoryBootSaveStore for deterministic tests).
//
// The narrow entry adapter for the future r11 host shell is
// run_boot_slice(BootSliceOptions): it has no globals, no shell side effects
// and returns a deterministic trace/golden/UI/asset snapshot. Set
// options.write_outputs=false to run completely in memory.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "gameplay/boot_sequence.h"

namespace dg::bootslice {

inline constexpr double kBootSliceFixedDt = 1.0 / 60.0;
inline constexpr int kBootSliceDefaultMaxTicks = 12000;

// ---------------------------------------------------------------------------
// Converted boot config loader (data/config/boot_config.json)
// ---------------------------------------------------------------------------

// Parses and validates the committed converted boot config. Returns false and
// fills `error` on missing/malformed fields, unsupported dataset schema, or a
// language table mismatch against dg::gameplay::boot::supported_languages().
bool load_boot_config_from_repo(const std::string& repo_root,
                                dg::gameplay::boot::BootConfig* out,
                                std::string* error = nullptr);

// ---------------------------------------------------------------------------
// Converted boot asset descriptions and source
// ---------------------------------------------------------------------------

struct BootSliceAssetFileInfo {
    std::string role;    // e.g. "blueprint_probe", "widget_layout", "event_script"
    std::string path;    // repository-relative POSIX path
    bool present = false;
    bool loaded = false;
    std::uint64_t bytes = 0;
    std::string sha256;  // lowercase hex, empty when not loaded
    std::string detail;
};

struct BootSliceAssetInfo {
    std::string asset_id;
    std::string kind;            // "map", "blueprint", "widget_layout", "event_script"
    std::string primary_source;  // repository-relative POSIX path
    bool present = false;
    bool loaded = false;
    int widget_count = 0;
    int text_count = 0;
    int export_count = 0;
    int command_count = 0;
    std::string detail;
    std::vector<BootSliceAssetFileInfo> files;
};

struct ConvertedAssetSourceOptions {
    // Deterministic fault injection used by tests/CLI.
    std::string missing_asset;
    std::string failing_asset;
    std::string failing_message;
};

// BootAssetSource backed by the committed converted JSON datasets. Preflight
// checks mapped file presence; begin_load() reads bytes, verifies SHA-256 and
// parses/validates the relevant converted record. Loads are synchronous and
// deterministic (poll() just counts calls; BootFlow enforces min_loading).
class ConvertedBootAssetSource final : public dg::gameplay::boot::BootAssetSource {
public:
    explicit ConvertedBootAssetSource(
        std::string repo_root,
        ConvertedAssetSourceOptions options = {});
    ~ConvertedBootAssetSource() override;

    ConvertedBootAssetSource(const ConvertedBootAssetSource&) = delete;
    ConvertedBootAssetSource& operator=(const ConvertedBootAssetSource&) = delete;

    bool has_asset(std::string_view asset_id) const override;
    bool begin_load(std::string_view asset_id, std::string* error) override;
    void poll(double dt) override;
    bool is_loaded(std::string_view asset_id) const override;

    // Snapshot in canonical required-asset order (12 rows).
    std::vector<BootSliceAssetInfo> asset_infos() const;
    const std::string& repo_root() const;
    int poll_calls() const;

    // Fault injection/restoration for retry tests.
    void set_forced_missing(std::string asset_id);
    void set_forced_load_failure(std::string asset_id, std::string message = {});
    void clear_forced_faults();

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

// Canonical asset-id order/source mapping used by the module (12 rows).
struct ConvertedAssetMappingRow {
    std::string asset_id;
    std::string kind;
    std::string source;
};
std::vector<ConvertedAssetMappingRow> converted_boot_asset_mappings();

// ---------------------------------------------------------------------------
// Converted logo media player (metadata-verified deterministic timer)
// ---------------------------------------------------------------------------

struct ConvertedLogoMediaInfo {
    std::string name;           // e.g. T_PRERENDER_OP_EN
    std::string variant;        // EN, JP, SC
    std::string relative_path;  // inventory path, e.g. Logo/T_PRERENDER_OP_EN.mp4
    std::string uri;            // BootConfig-style URI, Movie/Logo/T_PRERENDER_OP_EN.mp4
    std::uint64_t data_size = 0;
    std::string sha256;
    double duration_seconds = 0.0;
    int width = 0;
    int height = 0;
    std::string video_codec;
    std::string audio_codec;
    bool metadata_verified = false;
    bool payload_present = false;
    std::string detail;
};

// Optional real decoded-video backend for the localized boot logo (fix05).
// ConvertedBootMediaPlayer alone only verifies the metadata records and times
// the logo from the inventory duration because the original MP4 payloads are
// not committed to the repository. When a backend is injected (the runtime
// passes a VideoService-backed one), play()/update()/stop() delegate to it:
// the shipped MP4 payload is really opened, decoded and uploaded, and the
// elapsed time / Finished transition derive from decoded playback.
class BootLogoVideoBackend {
public:
    virtual ~BootLogoVideoBackend() = default;
    // Starts real playback for logo `variant` ("EN"/"JP"/"SC") and inventory
    // `uri` ("Movie/Logo/T_PRERENDER_OP_EN.mp4"). Returns false + *error when
    // the payload is missing or cannot be decoded (never fakes success).
    virtual bool start(const std::string& variant, const std::string& uri,
                       double fallback_duration_seconds, std::string* error) = 0;
    // Advances playback by dt. Writes the current decoded elapsed position and
    // clip duration and returns Playing / Finished / Failed.
    virtual dg::gameplay::boot::BootMediaStatus update(
        double dt, double* elapsed_seconds, double* duration_seconds,
        std::string* error) = 0;
    virtual void stop() = 0;
};

// Verifies the T_PRERENDER_OP_{EN,JP,SC} records in
// analysis/video/video_inventory.json. Without a video backend it plays them
// as a deterministic metadata timer (actual MP4 payloads are original media
// and are not committed); with an injected BootLogoVideoBackend the real MP4
// is decoded/played through that backend. play() fails if the requested URI
// has no verified metadata record.
class ConvertedBootMediaPlayer final : public dg::gameplay::boot::BootMediaPlayer {
public:
    explicit ConvertedBootMediaPlayer(
        std::string repo_root,
        std::shared_ptr<BootLogoVideoBackend> video_backend = nullptr);
    ~ConvertedBootMediaPlayer() override;

    ConvertedBootMediaPlayer(const ConvertedBootMediaPlayer&) = delete;
    ConvertedBootMediaPlayer& operator=(const ConvertedBootMediaPlayer&) = delete;

    bool play(std::string_view uri, double fallback_duration_seconds,
              std::string* error) override;
    dg::gameplay::boot::BootMediaStatus update(double dt, std::string* error) override;
    void stop() override;

    bool metadata_ok() const;
    const std::string& metadata_error() const;
    const std::vector<ConvertedLogoMediaInfo>& logos() const;

    void set_failure(bool fail, std::string message = {});
    int play_calls() const;
    int stop_calls() const;
    dg::gameplay::boot::BootMediaStatus status() const;
    const std::string& current_uri() const;
    double duration_seconds() const;
    double elapsed_seconds() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

// ---------------------------------------------------------------------------
// Slice options, result and golden helpers
// ---------------------------------------------------------------------------

struct BootSliceOptions {
    std::string repo_root = ".";
    std::string output_dir = "boot_slice_output";
    // Empty -> <output_dir>/save when persistence saving is enabled.
    std::string save_dir;
    // Remove output_dir before the run (default save_dir lives inside it).
    bool fresh = false;
    // When false the run is fully in memory (no output/trace files).
    bool write_outputs = true;
    bool replay_boot_flow = false;
    bool skip_splash = false;
    bool use_persistence_save = true;  // false -> MemoryBootSaveStore
    // Optional system/console language seed (BootOptions.system_language_code).
    std::string system_language;
    // Empty -> confirm the initial highlight; otherwise navigate to this boot
    // language code at LanguageSelect and confirm it.
    std::string select_language;
    // Deterministic fault injection.
    std::string missing_asset;
    std::string failing_asset;
    bool media_failure = false;
    // Optional real decode backend for the boot logo (fix05). Empty keeps the
    // metadata-timer player used by the headless host slice without payloads.
    std::shared_ptr<BootLogoVideoBackend> logo_backend;
    // Optional live boot-logo skip probe (fix05 boot OP skip parity). Polled
    // once per tick while BootFlow is in LogoState; returning true queues the
    // recovered logo-skip input (kConfirm) so LogoState::handle_event runs its
    // real skip path: min-input gate, media->stop(), logo_skips++ and
    // complete_and_route("skipped"). Both the original WB_Boot SkipButton
    // (BCS_SkipButton::RequestSkip -> OnLogoMovieFinished(bSkipped=true)) and
    // the port's LogoState skip branch consume Confirm/Cancel. Empty keeps the
    // deterministic headless replay unchanged.
    std::function<bool()> logo_skip_requested;
    int max_ticks = kBootSliceDefaultMaxTicks;
};

struct BootSliceLanguageInfo {
    int order = 0;
    std::string boot_code;
    std::string ui_language_id;
    std::string key;
    std::string label;
    bool found = false;
};

struct BootSliceUiText {
    std::string path;
    std::string key;
    std::string text;
};

struct BootSliceUiScreen {
    std::string phase;
    std::string asset;
    std::string language;  // selected LocUiRuntime UI id
    int node_count = 0;
    int drawn_count = 0;
    int focusable_count = 0;
    int text_count = 0;
    int appended_language_buttons = 0;
    std::vector<BootSliceUiText> texts;
    std::vector<std::string> language_labels;
};

struct BootSliceResult {
    bool ok = false;
    bool reached_title = false;

    // Setup/run error (empty when ok). For BootFlow error state, error_code is
    // the BootErrorCode name and error_detail is BootContext.error.detail.
    std::string error;
    std::string error_code;
    std::string error_detail;

    std::string final_phase;
    std::vector<std::string> entered_states;
    std::string entered_states_joined;
    int ticks = 0;
    double simulated_seconds = 0.0;

    std::string active_language;
    std::string ui_language;
    std::string logo_variant;
    std::string logo_uri;
    bool logo_played = false;
    bool logo_finished = false;
    double logo_duration_seconds = 0.0;
    // Recovered BootFlow input counters (BootContext::notice_skips,
    // logo_skips and ignored_inputs). Baseline runs without a live skip probe
    // keep all three at zero and leave the boot golden entries unchanged.
    std::uint64_t notice_skips = 0;
    std::uint64_t logo_skips = 0;
    std::uint64_t ignored_inputs = 0;

    bool notice_shown = false;
    std::string notice_heading_key;
    std::string notice_body_key;
    std::string notice_heading;
    std::string notice_body;
    std::string notice_text;

    std::string title_new_game_label;
    std::string title_continue_label;
    std::string title_settings_label;
    std::string title_exit_label;

    std::string save_mode;  // "persistence" or "memory"
    bool save_recovered = false;
    bool has_played_boot_flow = false;
    bool has_saved_language = false;
    std::string saved_language;
    bool has_game_save = false;
    std::uint64_t save_writes = 0;
    bool system_save_present = false;
    std::uint64_t system_save_bytes = 0;
    std::string system_save_sha256;
    bool settings_save_present = false;
    std::uint64_t settings_save_bytes = 0;
    std::string settings_save_sha256;

    std::vector<BootSliceAssetInfo> assets;
    std::vector<ConvertedLogoMediaInfo> media;
    std::vector<BootSliceUiScreen> ui_screens;
    std::vector<BootSliceLanguageInfo> languages;
    std::vector<std::string> warnings;

    std::vector<dg::gameplay::boot::BootTraceEntry> trace;
    std::string trace_text;
    int trace_lines = 0;
    std::string trace_hash;

    std::vector<std::pair<std::string, std::string>> golden_entries;
};

// Narrow entry adapter: runs the real-data boot slice headless and optionally
// writes trace.txt, golden.txt and summary.json under output_dir.
BootSliceResult run_boot_slice(const BootSliceOptions& options);

// Canonical golden entries (portable: no absolute paths or wall-clock data).
std::vector<std::pair<std::string, std::string>> boot_slice_golden_entries(
    const BootSliceResult& result);
std::string format_boot_slice_golden(const BootSliceResult& result);
bool write_boot_slice_golden(const BootSliceResult& result,
                             const std::string& golden_path,
                             std::string* error = nullptr);

struct BootSliceGoldenVerifyResult {
    bool ok = false;
    std::size_t checked = 0;
    std::vector<std::string> mismatches;
    std::string error;
};

BootSliceGoldenVerifyResult verify_boot_slice_golden(
    const BootSliceResult& result, const std::string& golden_path);

// Writes <output_dir>/trace.txt, golden.txt and summary.json.
bool write_boot_slice_outputs(const BootSliceResult& result,
                              const std::string& output_dir,
                              std::string* error = nullptr);

}  // namespace dg::bootslice
