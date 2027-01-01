// Drunken Goddess Reflux PS4 port - clean-room boot/startup sequence.
//
// This module implements the startup state machine evidenced by task b15
// (docs/gameplay/boot_sequence.md + analysis/gameplay/boot_sequence.json on
// branch agent-44/b15) on top of the d08 StateMachine:
//
//   boot_checks -> loading -> [language_select] -> [boot_notice -> splash
//       -> boot_logo] -> title
//   any failure -> error -> retry (boot_checks) or cancel/quit
//
// Fresh launch order follows the observed original shipping build (p49/a34
// captures): first visible frame Language Select, then Legal Notice (waits
// for user Confirm/Cancel; never auto-advances by default), then the Alliance
// Arts splash (dark lead-in followed by the white logo card) and the localized
// logo movie, then Title.  A returning profile with the boot-flow flag already
// set goes straight from loading to Title; the explicit replay switch runs
// notice -> splash -> logo without the language picker.
//
// Permanent entry conditions (HasPlayedBootFlow / NeedsFirstLanguageSelect)
// come from the save service supplied through BootSaveStore.  Notice keys,
// localized logo variants and the confirmed WB_Boot Start_INST timeline come
// from b18 evidence (analysis/gameplay/boot_b18_evidence.json); r05 resolves
// the localized notice strings, d09 supplies SaveStore, d11 supplies a
// BootMediaPlayer adapter and r01 drives the resulting StateMachine.
//
// BootTiming values other than the confirmed T_PRERENDER_OP_* movie duration
// remain synthetic defaults for deterministic host runs (b18 u2/u5).
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/event.h"
#include "core/state_machine.h"

namespace dg::gameplay::boot {

// Navigation events use the gameplay-reserved event range (1000+). Confirm,
// cancel and quit reuse the d08 core menu events so d07/r01 have one mapping.
namespace boot_events {
inline constexpr dg::core::EventType kNavigateUp = 1100;
inline constexpr dg::core::EventType kNavigateDown = 1101;
inline constexpr dg::core::EventType kNavigateLeft = 1102;
inline constexpr dg::core::EventType kNavigateRight = 1103;
inline constexpr dg::core::EventType kConfirm = dg::core::event_type::kMenuConfirm;
inline constexpr dg::core::EventType kCancel = dg::core::event_type::kMenuCancel;
inline constexpr dg::core::EventType kQuit = dg::core::event_type::kAppQuit;
} // namespace boot_events

namespace states {
inline constexpr std::string_view kBootChecks = "boot_checks";
inline constexpr std::string_view kSplash = "splash";
inline constexpr std::string_view kLoading = "loading";
inline constexpr std::string_view kNotice = "boot_notice";
inline constexpr std::string_view kLogo = "boot_logo";
inline constexpr std::string_view kLanguageSelect = "language_select";
inline constexpr std::string_view kTitle = "title";
inline constexpr std::string_view kError = "error";
} // namespace states

// ---------------------------------------------------------------------------
// Languages, localized logo variant and switches (b15 evidence)
// ---------------------------------------------------------------------------

struct BootLanguage {
    std::string_view code;        // canonical culture tag, e.g. "zh-Hans"
    std::string_view display_key; // LOCTABLE key, e.g. "SYS_05BTN_LNG_020"
};

// Exactly 15 supported languages from DefaultGame.ini lines 533-547 as
// recorded by b15.  Display keys are in b15's confirmed 000..140 sequence;
// assigning key 000 to en, 010 to ja, ... follows the listed language order
// and is an inference documented in docs/gameplay/boot_state_machine.md.
const std::array<BootLanguage, 15>& supported_languages();
std::vector<BootLanguage> default_languages();
// Case-insensitive lookup; returns nullptr when the culture is unsupported.
const BootLanguage* find_language(std::string_view code);
// Returns the index in supported_languages() (0..14) or -1.
int language_index(std::string_view code);

enum class LogoVariant : std::uint8_t { EN = 0, JP = 1, SC = 2 };
const char* logo_variant_name(LogoVariant variant);
// Confirmed by b18 WB_Title_Logo.Update Image: case-insensitive exact switch
// en->EN, ja->JP, zh-Hans->SC, default->EN.  zh-Hant/zh/jp are not aliases.
LogoVariant logo_variant_for_language(std::string_view language_code);

struct BootSwitches {
    bool skip_splash = false;     // -NOSPLASH / -NoSplash / --skip-splash
    bool replay_boot_flow = false; // --replay-boot-flow / -ReplayBootFlow
    bool offline = true;          // default offline; -NoEOS maps to offline
};

// Parses b15-evidenced switches (-NoEOS, -NOSPLASH) plus the debug replay
// switch recommended by b15's checklist.  Unknown arguments are ignored so
// Windows-only UE flags (-nullrhi, ...) never break a PS4 clean-room launch.
BootSwitches parse_boot_switches(const std::vector<std::string>& args);

// ---------------------------------------------------------------------------
// Configuration and timing
// ---------------------------------------------------------------------------

// Confirmed WB_Boot Start_INST animation timeline (b18).  This records the
// original widget evidence; BootTiming below remains the deterministic
// clean-room scheduling policy because the BCS_BootNoticeWidget CDO float
// defaults (HoldTime/FadeInEndTime/MinInputTime/TimeoutSeconds) are unresolved.
struct BootNoticeTimelineEvidence {
    double fam_clip_seconds = 1.0;
    int ticks_per_second = 60000;
    int fade_in_end_ticks = 30000;
    int hold_end_ticks = 300000;
    int playback_range_end_exclusive_ticks = 330001;
    double fade_in_seconds = 0.5;
    double hold_seconds = 4.5;
    double fade_out_seconds = 0.5;
    double total_seconds = 5.5;
};

struct BootTiming {
    // Scheduling defaults (seconds).  splash_lead_in_seconds is the dark gap
    // between dismissing the Legal Notice and the white splash card;
    // splash_seconds is the white-card display time.  Notice fade_in/hold/
    // timeout follow the confirmed WB_Boot Start_INST timeline (0.5/4.5/0.5
    // = 5.5 s total); logo_fallback_duration_seconds is the confirmed
    // T_PRERENDER_OP_* container duration (40.541667 s, b18).  Splash values
    // are bounded by the observed p49/a34 captures: lead-in 4.0-4.8 s after
    // ENTER and white card ~9.4-12.5 s (poll quantization); deterministic
    // defaults pick 4.0 s lead-in + 11.5 s white card.
    double splash_lead_in_seconds = 4.0;
    double splash_seconds = 11.5;
    double min_loading_seconds = 0.05;
    double load_timeout_seconds = 10.0;
    double fade_in_seconds = 0.5;
    double hold_seconds = 4.5;
    double min_input_seconds = 0.50;
    double timeout_seconds = 5.5;
    double logo_fallback_duration_seconds = 40.541667;
};

std::vector<std::string> default_required_assets();

struct BootConfig {
    // Confirmed b15 map values (DefaultEngine.ini:2, DefaultGame.ini:526-527).
    std::string boot_map = "/Game/Bacchus/Maps/Boot.Boot";
    std::string title_map = "/Game/Bacchus/Maps/Boot.Boot";
    std::string main_game_map =
        "/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame";

    // Fallback when neither a saved language nor the system language matches.
    // The default "en" is an inferred policy (b15 GetDefaultCulture unresolved).
    std::string default_language = "en";

    // Logical asset identifiers consumed by BootAssetSource; these mirror the
    // b15 asset names and localized logo MP4 paths (not raw Windows paths).
    std::vector<std::string> required_assets = default_required_assets();
    std::string logo_movie_en = "Movie/Logo/T_PRERENDER_OP_EN.mp4";
    std::string logo_movie_jp = "Movie/Logo/T_PRERENDER_OP_JP.mp4";
    std::string logo_movie_sc = "Movie/Logo/T_PRERENDER_OP_SC.mp4";
    // Confirmed b18 bindings of WB_Boot TextBlock_Heading/TextBlock_Body to
    // DA_LocalizeTextData_UI (SYS_STARTUP_000/010 are unrelated system lines).
    std::string notice_text_table = "DA_LocalizeTextData_UI";
    std::string notice_heading_key = "SYS_ATTENTION_010";
    std::string notice_body_key = "SYS_ATTENTION_020";

    // 15-language table copied from DefaultGame.ini SupportedLanguages.
    std::vector<BootLanguage> languages = default_languages();

    // The original shipping build shows the white Alliance Arts splash card
    // after the Legal Notice (observed p49/a34; the launch flag -nosplash did
    // not suppress it).  Explicit --skip-splash still bypasses it.
    bool show_splash = true;
    bool splash_skippable = true;
    // The original Legal Notice waits for ENTER/user Confirm; it does not
    // auto-advance (p49/a34; notice timing is the confirmed 0.5/4.5/0.5 s
    // Start_INST timeline, used only when auto-advance is explicitly enabled).
    bool notice_auto_advance = false;

    BootTiming timing;
    BootNoticeTimelineEvidence confirmed_notice_timeline;

    static BootConfig game_defaults() { return BootConfig{}; }
};

// Validates maps, asset list, 15 unique languages, fallback language, timings.
bool validate_boot_config(const BootConfig& config, std::string* error = nullptr);

// ---------------------------------------------------------------------------
// Error model
// ---------------------------------------------------------------------------

enum class BootErrorCode : std::uint8_t {
    None = 0,
    MissingDependency,
    InvalidConfig,
    AssetMissing,
    AssetLoadFailed,
    AssetLoadTimeout,
    SaveReadFailed,
    SaveWriteFailed,
    LanguageApplyFailed,
    MediaPlaybackFailed,
};

const char* boot_error_code_name(BootErrorCode code);

struct BootError {
    BootErrorCode code = BootErrorCode::None;
    std::string detail;

    bool ok() const { return code == BootErrorCode::None; }
};

// ---------------------------------------------------------------------------
// Dependency interfaces (adapters for d03/d09/d11/r01)
// ---------------------------------------------------------------------------

class BootAssetSource {
public:
    virtual ~BootAssetSource() = default;
    // Preflight: is the logical asset present in the mounted data set?
    virtual bool has_asset(std::string_view asset_id) const = 0;
    // Start loading; false is a hard load failure reported to the error state.
    virtual bool begin_load(std::string_view asset_id, std::string* error) = 0;
    // Advance asynchronous loading; deterministic synthetic sources can ignore.
    virtual void poll(double dt) = 0;
    virtual bool is_loaded(std::string_view asset_id) const = 0;
};

enum class BootSaveStatus : std::uint8_t { Ok, NotFound, Corrupt, IoError };

// Boot-relevant prefix of BCS_SystemSaveGame; exact original keys are
// unresolved (b15 u4), so d09/r01 adapts its system slot to this shape.
struct BootSystemData {
    bool has_played_boot_flow = false; // HasPlayedBootFlow
    bool has_saved_language = false;   // inverse of NeedsFirstLanguageSelect
    std::string language_code;         // canonical culture tag
    bool has_game_save = false;        // enables Title Continue (inferred)
};

struct BootSaveLoadResult {
    BootSaveStatus status = BootSaveStatus::NotFound;
    BootSystemData data;
    std::string error;
};

class BootSaveStore {
public:
    virtual ~BootSaveStore() = default;
    virtual BootSaveLoadResult load() = 0;
    virtual bool save(const BootSystemData& data, std::string* error) = 0;
};

enum class BootMediaStatus : std::uint8_t { Stopped, Playing, Finished, Failed };

class BootMediaPlayer {
public:
    virtual ~BootMediaPlayer() = default;
    virtual bool play(std::string_view uri, double fallback_duration_seconds,
                      std::string* error) = 0;
    virtual BootMediaStatus update(double dt, std::string* error) = 0;
    virtual void stop() = 0;
};

// Deterministic in-memory adapters used for host tests, synthetic r01 runs and
// as BootFlow defaults.  They are not game-data loaders or save-file codecs.
class MemoryBootAssetSource final : public BootAssetSource {
public:
    MemoryBootAssetSource() = default;
    explicit MemoryBootAssetSource(const std::vector<std::string>& asset_ids);

    void add_asset(std::string asset_id);
    void remove_asset(std::string_view asset_id);
    // Number of poll() calls after begin_load() before the asset is loaded.
    void set_pending_polls(std::string_view asset_id, int polls);
    void set_begin_load_failure(std::string_view asset_id, std::string error);

    bool has_asset(std::string_view asset_id) const override;
    bool begin_load(std::string_view asset_id, std::string* error) override;
    void poll(double dt) override;
    bool is_loaded(std::string_view asset_id) const override;

    int begin_load_calls(std::string_view asset_id) const;
    int poll_calls() const { return poll_calls_; }

private:
    struct Entry {
        bool started = false;
        bool loaded = false;
        int pending_polls = 0;
        int begin_calls = 0;
        bool fail_begin = false;
        std::string failure;
    };
    std::map<std::string, Entry, std::less<>> entries_;
    int poll_calls_ = 0;
};

class MemoryBootSaveStore final : public BootSaveStore {
public:
    MemoryBootSaveStore() = default;
    explicit MemoryBootSaveStore(BootSystemData stored_data);

    void set_status(BootSaveStatus status, std::string error = {});
    void set_data(const BootSystemData& data);
    void set_fail_saves(bool fail, std::string error = "save write failed");

    const BootSystemData& stored_data() const { return stored_; }
    int load_calls() const { return load_calls_; }
    int save_calls() const { return save_calls_; }

    BootSaveLoadResult load() override;
    bool save(const BootSystemData& data, std::string* error) override;

private:
    BootSaveStatus load_status_ = BootSaveStatus::NotFound;
    BootSystemData stored_;
    std::string load_error_;
    bool fail_saves_ = false;
    std::string save_error_ = "save write failed";
    int load_calls_ = 0;
    int save_calls_ = 0;
};

// Deterministic timer-backed media player used when no d11 adapter is bound.
class SyntheticBootMediaPlayer final : public BootMediaPlayer {
public:
    explicit SyntheticBootMediaPlayer(double duration_override_seconds = 0.0);

    void set_failure(bool fail, std::string error = "synthetic media failure");
    void set_duration_override(double seconds);
    void fail_next_play(std::string error = "synthetic media failure");

    bool play(std::string_view uri, double fallback_duration_seconds,
              std::string* error) override;
    BootMediaStatus update(double dt, std::string* error) override;
    void stop() override;

    BootMediaStatus status() const { return status_; }
    double elapsed_seconds() const { return elapsed_; }
    double duration_seconds() const { return duration_; }
    int play_calls() const { return play_calls_; }
    int stop_calls() const { return stop_calls_; }
    const std::string& current_uri() const { return uri_; }

private:
    bool fail_always_ = false;
    bool fail_next_ = false;
    std::string failure_;
    double duration_override_ = 0.0;
    double duration_ = 0.0;
    double elapsed_ = 0.0;
    BootMediaStatus status_ = BootMediaStatus::Stopped;
    std::string uri_;
    int play_calls_ = 0;
    int stop_calls_ = 0;
};

// ---------------------------------------------------------------------------
// Title menu and callbacks
// ---------------------------------------------------------------------------

enum class TitleAction : std::uint8_t { NewGame = 0, Continue = 1, Settings = 2, Exit = 3 };
const char* title_action_name(TitleAction action);
const std::array<TitleAction, 4>& title_menu_items();

struct BootCallbacks {
    // Return false to reject the selected culture -> error state.
    std::function<bool(std::string_view language_code)> apply_language;
    // Called after successful system save; optional d09/settings hook.
    std::function<void(const BootSystemData&)> on_system_data_saved;
    // Called after load/normalization/recovery; optional d09 apply hook.
    std::function<void(const BootSystemData&)> on_system_data_loaded;
    // Optional online init (offline mode never calls it). false is non-fatal.
    std::function<bool()> initialize_online;
    // Optional UI notification when a state is entered.
    std::function<void(struct BootContext&)> on_phase_entered;
    // Title handoff: r01 can request a deferred replace/push on the machine.
    std::function<void(dg::core::StateMachine&, TitleAction)> on_title_action;
    std::function<void(const BootError&)> on_error;
};

enum class BootPhase : std::uint8_t {
    None = 0,
    Checks,
    Splash,
    Loading,
    Notice,
    Logo,
    LanguageSelect,
    Title,
    Error,
};
const char* phase_name(BootPhase phase);

// ---------------------------------------------------------------------------
// Context and trace
// ---------------------------------------------------------------------------

struct BootTraceEntry {
    std::uint64_t tick = 0;
    std::uint64_t sequence = 0;
    std::string action;
    std::string state;
    std::string detail;
};

struct BootOptions {
    BootSwitches switches;
    // Optional system language seed (e.g. PS4 UI language); empty -> fallback.
    std::string system_language_code;
    // Optional pre-resolved notice text supplied by r05/localization; when
    // empty NoticeState traces the confirmed table/heading/body keys.
    std::string notice_text;
};

struct BootContext {
    BootConfig config;
    BootSwitches switches;
    std::string system_language_code;
    std::string notice_text;

    std::shared_ptr<BootAssetSource> assets;
    std::shared_ptr<BootSaveStore> save_store;
    std::shared_ptr<BootMediaPlayer> media;
    BootCallbacks callbacks;

    // Runtime state visible to UI/r01.
    BootPhase phase = BootPhase::None;
    BootSystemData system_data;
    bool should_play_boot_flow = false;
    bool needs_language_select = false;
    bool notice_completed = false;
    bool splash_completed = false;
    bool logo_completed = false;
    bool save_recovered = false;
    bool online_available = false;
    bool title_reached = false;
    bool boot_flow_persisted = false;
    std::string active_language_code;
    int selected_language_index = 0;
    LogoVariant logo_variant = LogoVariant::EN;
    std::string logo_uri;
    TitleAction title_selected_action = TitleAction::NewGame;
    bool title_continue_enabled = false;
    bool has_title_action = false;
    TitleAction last_title_action = TitleAction::NewGame;
    BootError error;

    std::size_t assets_loaded = 0;
    std::size_t assets_total = 0;
    double phase_elapsed = 0.0;

    std::uint64_t notice_skips = 0;
    std::uint64_t splash_skips = 0;
    std::uint64_t logo_skips = 0;
    std::uint64_t ignored_inputs = 0;
    std::uint64_t error_retries = 0;
    std::uint64_t save_writes = 0;
    std::uint64_t trace_sequence = 0;

    std::vector<BootTraceEntry> trace;

    void record(std::string_view action, std::string_view state, std::uint64_t tick,
                std::string detail = {});
};

// ---------------------------------------------------------------------------
// Integration entry points
// ---------------------------------------------------------------------------

struct BootDependencies {
    std::shared_ptr<BootAssetSource> assets;
    std::shared_ptr<BootSaveStore> save_store;
    std::shared_ptr<BootMediaPlayer> media;
    BootCallbacks callbacks;
};

// Queues the initial boot_checks state on a StateMachine (deferred push, so it
// enters on the next transition point exactly like d08's placeholder boot).
void install_boot_flow(dg::core::StateMachine& machine,
                       std::shared_ptr<BootContext> context);

class BootFlow {
public:
    explicit BootFlow(BootConfig config = BootConfig::game_defaults(),
                      BootOptions options = {}, BootDependencies dependencies = {});

    BootFlow(const BootFlow&) = delete;
    BootFlow& operator=(const BootFlow&) = delete;

    // Idempotent: queues boot_checks once.  r01 then drives machine/GameLoop.
    void install(dg::core::StateMachine& machine);
    bool installed() const { return installed_; }

    const std::shared_ptr<BootContext>& context() const { return context_; }
    std::string trace_hash() const { return hash_trace(context_->trace); }

    static std::string format_trace(const std::vector<BootTraceEntry>& trace);
    static std::string hash_trace(const std::vector<BootTraceEntry>& trace);

private:
    std::shared_ptr<BootContext> context_;
    bool installed_ = false;
};

} // namespace dg::gameplay::boot
