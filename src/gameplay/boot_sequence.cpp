// Drunken Goddess Reflux PS4 port - clean-room boot/startup sequence state machine.
#include "gameplay/boot_sequence.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <iomanip>
#include <sstream>
#include <utility>

namespace dg::gameplay::boot {

namespace {

constexpr double kTimeEpsilon = 1e-9;

std::string ascii_lower(std::string_view text) {
    std::string out;
    out.reserve(text.size());
    for (const unsigned char ch : text) {
        out.push_back(static_cast<char>(std::tolower(ch)));
    }
    return out;
}

bool iequals(std::string_view a, std::string_view b) {
    if (a.size() != b.size()) {
        return false;
    }
    for (std::size_t i = 0; i < a.size(); ++i) {
        const unsigned char ca = static_cast<unsigned char>(a[i]);
        const unsigned char cb = static_cast<unsigned char>(b[i]);
        if (std::tolower(ca) != std::tolower(cb)) {
            return false;
        }
    }
    return true;
}

bool finite_non_negative(double value) {
    return std::isfinite(value) && value >= 0.0;
}

const BootLanguage* find_language_in(const std::vector<BootLanguage>& languages,
                                     std::string_view code) {
    for (const BootLanguage& language : languages) {
        if (iequals(language.code, code)) {
            return &language;
        }
    }
    return nullptr;
}

int language_index_in(const std::vector<BootLanguage>& languages, std::string_view code) {
    for (std::size_t i = 0; i < languages.size(); ++i) {
        if (iequals(languages[i].code, code)) {
            return static_cast<int>(i);
        }
    }
    return -1;
}

void set_error(std::string* out, const std::string& message) {
    if (out != nullptr) {
        *out = message;
    }
}

double positive_dt(double dt) {
    return (std::isfinite(dt) && dt > 0.0) ? dt : 0.0;
}

} // namespace

// ---------------------------------------------------------------------------
// Language table
// ---------------------------------------------------------------------------

const std::array<BootLanguage, 15>& supported_languages() {
    static const std::array<BootLanguage, 15> kLanguages = {{
        {"en", "SYS_05BTN_LNG_000"},
        {"ja", "SYS_05BTN_LNG_010"},
        {"zh-Hans", "SYS_05BTN_LNG_020"},
        {"zh-Hant", "SYS_05BTN_LNG_030"},
        {"ko", "SYS_05BTN_LNG_040"},
        {"ru", "SYS_05BTN_LNG_050"},
        {"fr", "SYS_05BTN_LNG_060"},
        {"de", "SYS_05BTN_LNG_070"},
        {"es-ES", "SYS_05BTN_LNG_080"},
        {"es-419", "SYS_05BTN_LNG_090"},
        {"it", "SYS_05BTN_LNG_100"},
        {"pt-BR", "SYS_05BTN_LNG_110"},
        {"pl", "SYS_05BTN_LNG_120"},
        {"tr", "SYS_05BTN_LNG_130"},
        {"th", "SYS_05BTN_LNG_140"},
    }};
    return kLanguages;
}

std::vector<BootLanguage> default_languages() {
    const auto& table = supported_languages();
    return std::vector<BootLanguage>(table.begin(), table.end());
}

const BootLanguage* find_language(std::string_view code) {
    static const std::vector<BootLanguage> kDefault = default_languages();
    return find_language_in(kDefault, code);
}

int language_index(std::string_view code) {
    const auto& table = supported_languages();
    for (std::size_t i = 0; i < table.size(); ++i) {
        if (iequals(table[i].code, code)) {
            return static_cast<int>(i);
        }
    }
    return -1;
}

const char* logo_variant_name(LogoVariant variant) {
    switch (variant) {
    case LogoVariant::EN:
        return "EN";
    case LogoVariant::JP:
        return "JP";
    case LogoVariant::SC:
        return "SC";
    }
    return "EN";
}

LogoVariant logo_variant_for_language(std::string_view language_code) {
    // b18 WB_Title_Logo.Update Image uses KismetStringLibrary:NotEqual_StriStri,
    // an exact case-insensitive switch on "en", "ja" and "zh-Hans"; every
    // other culture (including zh-Hant, zh, jp) falls through to EN.
    if (iequals(language_code, "ja")) {
        return LogoVariant::JP;
    }
    if (iequals(language_code, "zh-Hans")) {
        return LogoVariant::SC;
    }
    return LogoVariant::EN;
}

BootSwitches parse_boot_switches(const std::vector<std::string>& args) {
    BootSwitches switches;
    for (const std::string& arg : args) {
        if (arg.empty() || arg[0] != '-') {
            continue;
        }
        std::size_t start = 0;
        while (start < arg.size() && arg[start] == '-') {
            ++start;
        }
        const std::string option = ascii_lower(std::string_view(arg).substr(start));
        if (option == "nosplash" || option == "no-splash" || option == "skip-splash") {
            switches.skip_splash = true;
        } else if (option == "replay-boot-flow" || option == "replaybootflow") {
            switches.replay_boot_flow = true;
        } else if (option == "noeos" || option == "no-eos") {
            // b15: Windows UE launch switch; the clean-room runtime is offline
            // by default, so this only makes the intent explicit.
            switches.offline = true;
        }
    }
    return switches;
}

// ---------------------------------------------------------------------------
// Configuration validation
// ---------------------------------------------------------------------------

std::vector<std::string> default_required_assets() {
    return {
        "Boot.umap",
        "BP_GameMode_Boot",
        "BP_PlayerController_Boot",
        "WB_Boot",
        "WB_LanguageSelect",
        "WB_Title",
        "WB_Title_Logo",
        "WB_Setting",
        "CS_Title_NewGame",
        "CS_Title_Continue",
        "CS_Title_Settings",
        "CS_Title_Exit",
    };
}

bool validate_boot_config(const BootConfig& config, std::string* error) {
    if (config.boot_map.empty() || config.title_map.empty() || config.main_game_map.empty()) {
        set_error(error, "boot_map, title_map and main_game_map must be non-empty");
        return false;
    }
    if (config.required_assets.empty()) {
        set_error(error, "required_assets must not be empty");
        return false;
    }
    for (std::size_t i = 0; i < config.required_assets.size(); ++i) {
        const std::string& asset = config.required_assets[i];
        if (asset.empty()) {
            set_error(error, "required_assets contains an empty asset id");
            return false;
        }
        for (std::size_t j = i + 1; j < config.required_assets.size(); ++j) {
            if (config.required_assets[j] == asset) {
                set_error(error, "duplicate required asset: " + asset);
                return false;
            }
        }
    }
    if (config.languages.size() != 15) {
        set_error(error, "languages must contain exactly 15 entries (b15 SupportedLanguages)");
        return false;
    }
    for (std::size_t i = 0; i < config.languages.size(); ++i) {
        if (config.languages[i].code.empty() || config.languages[i].display_key.empty()) {
            set_error(error, "language code and display_key must be non-empty");
            return false;
        }
        for (std::size_t j = i + 1; j < config.languages.size(); ++j) {
            if (iequals(config.languages[i].code, config.languages[j].code)) {
                set_error(error, "duplicate language code: " +
                                     std::string(config.languages[i].code));
                return false;
            }
            if (config.languages[i].display_key == config.languages[j].display_key) {
                set_error(error, "duplicate language display key: " +
                                     std::string(config.languages[i].display_key));
                return false;
            }
        }
    }
    if (config.default_language.empty() ||
        find_language_in(config.languages, config.default_language) == nullptr) {
        set_error(error, "default_language must name a supported language");
        return false;
    }
    if (config.notice_movie.empty() || config.logo_movie_en.empty() ||
        config.logo_movie_jp.empty() || config.logo_movie_sc.empty() ||
        config.notice_text_table.empty() || config.notice_heading_key.empty() ||
        config.notice_body_key.empty()) {
        set_error(error, "notice/logo movie ids and notice text table/keys must be non-empty");
        return false;
    }
    const BootTiming& t = config.timing;
    if (!finite_non_negative(t.splash_seconds) || !finite_non_negative(t.min_loading_seconds) ||
        !std::isfinite(t.load_timeout_seconds) || t.load_timeout_seconds <= 0.0 ||
        t.load_timeout_seconds < t.min_loading_seconds - kTimeEpsilon) {
        set_error(error, "invalid loading/splash timing values");
        return false;
    }
    if (!finite_non_negative(t.fade_in_seconds) || !finite_non_negative(t.hold_seconds) ||
        !finite_non_negative(t.min_input_seconds) || !finite_non_negative(t.timeout_seconds) ||
        t.fade_in_seconds > t.hold_seconds + kTimeEpsilon ||
        t.hold_seconds > t.timeout_seconds + kTimeEpsilon ||
        t.min_input_seconds > t.timeout_seconds + kTimeEpsilon) {
        set_error(error, "invalid notice timing values");
        return false;
    }
    if (!std::isfinite(t.logo_fallback_duration_seconds) ||
        t.logo_fallback_duration_seconds <= 0.0) {
        set_error(error, "logo_fallback_duration_seconds must be positive");
        return false;
    }
    return true;
}

// ---------------------------------------------------------------------------
// Errors and names
// ---------------------------------------------------------------------------

const char* boot_error_code_name(BootErrorCode code) {
    switch (code) {
    case BootErrorCode::None:
        return "None";
    case BootErrorCode::MissingDependency:
        return "MissingDependency";
    case BootErrorCode::InvalidConfig:
        return "InvalidConfig";
    case BootErrorCode::AssetMissing:
        return "AssetMissing";
    case BootErrorCode::AssetLoadFailed:
        return "AssetLoadFailed";
    case BootErrorCode::AssetLoadTimeout:
        return "AssetLoadTimeout";
    case BootErrorCode::SaveReadFailed:
        return "SaveReadFailed";
    case BootErrorCode::SaveWriteFailed:
        return "SaveWriteFailed";
    case BootErrorCode::LanguageApplyFailed:
        return "LanguageApplyFailed";
    case BootErrorCode::MediaPlaybackFailed:
        return "MediaPlaybackFailed";
    }
    return "Unknown";
}

const char* title_action_name(TitleAction action) {
    switch (action) {
    case TitleAction::NewGame:
        return "NewGame";
    case TitleAction::Continue:
        return "Continue";
    case TitleAction::Settings:
        return "Settings";
    case TitleAction::Exit:
        return "Exit";
    }
    return "NewGame";
}

const std::array<TitleAction, 4>& title_menu_items() {
    static const std::array<TitleAction, 4> kItems = {
        TitleAction::NewGame,
        TitleAction::Continue,
        TitleAction::Settings,
        TitleAction::Exit,
    };
    return kItems;
}

const char* phase_name(BootPhase phase) {
    switch (phase) {
    case BootPhase::None:
        return "None";
    case BootPhase::Checks:
        return "Checks";
    case BootPhase::Splash:
        return "Splash";
    case BootPhase::Loading:
        return "Loading";
    case BootPhase::Notice:
        return "Notice";
    case BootPhase::Logo:
        return "Logo";
    case BootPhase::LanguageSelect:
        return "LanguageSelect";
    case BootPhase::Title:
        return "Title";
    case BootPhase::Error:
        return "Error";
    }
    return "None";
}

// ---------------------------------------------------------------------------
// Deterministic adapters
// ---------------------------------------------------------------------------

MemoryBootAssetSource::MemoryBootAssetSource(const std::vector<std::string>& asset_ids) {
    for (const std::string& asset_id : asset_ids) {
        add_asset(asset_id);
    }
}

void MemoryBootAssetSource::add_asset(std::string asset_id) {
    entries_.try_emplace(std::move(asset_id));
}

void MemoryBootAssetSource::remove_asset(std::string_view asset_id) {
    const auto it = entries_.find(asset_id);
    if (it != entries_.end()) {
        entries_.erase(it);
    }
}

void MemoryBootAssetSource::set_pending_polls(std::string_view asset_id, int polls) {
    Entry& entry = entries_[std::string(asset_id)];
    entry.pending_polls = std::max(0, polls);
}

void MemoryBootAssetSource::set_begin_load_failure(std::string_view asset_id, std::string error) {
    Entry& entry = entries_[std::string(asset_id)];
    entry.fail_begin = true;
    entry.failure = std::move(error);
}

bool MemoryBootAssetSource::has_asset(std::string_view asset_id) const {
    return entries_.find(asset_id) != entries_.end();
}

bool MemoryBootAssetSource::begin_load(std::string_view asset_id, std::string* error) {
    const auto it = entries_.find(asset_id);
    if (it == entries_.end()) {
        set_error(error, "asset not found: " + std::string(asset_id));
        return false;
    }
    Entry& entry = it->second;
    ++entry.begin_calls;
    if (entry.fail_begin) {
        set_error(error, entry.failure.empty() ? ("failed to begin load: " + std::string(asset_id))
                                               : entry.failure);
        return false;
    }
    if (entry.started) {
        return true;
    }
    entry.started = true;
    if (entry.pending_polls <= 0) {
        entry.pending_polls = 0;
        entry.loaded = true;
    }
    return true;
}

void MemoryBootAssetSource::poll(double dt) {
    (void)dt;
    ++poll_calls_;
    for (auto& item : entries_) {
        Entry& entry = item.second;
        if (!entry.started || entry.loaded) {
            continue;
        }
        if (entry.pending_polls > 0) {
            --entry.pending_polls;
        }
        if (entry.pending_polls == 0) {
            entry.loaded = true;
        }
    }
}

bool MemoryBootAssetSource::is_loaded(std::string_view asset_id) const {
    const auto it = entries_.find(asset_id);
    return it != entries_.end() && it->second.loaded;
}

int MemoryBootAssetSource::begin_load_calls(std::string_view asset_id) const {
    const auto it = entries_.find(asset_id);
    return it == entries_.end() ? 0 : it->second.begin_calls;
}

MemoryBootSaveStore::MemoryBootSaveStore(BootSystemData stored_data)
    : load_status_(BootSaveStatus::Ok), stored_(std::move(stored_data)) {}

void MemoryBootSaveStore::set_status(BootSaveStatus status, std::string error) {
    load_status_ = status;
    load_error_ = std::move(error);
}

void MemoryBootSaveStore::set_data(const BootSystemData& data) {
    stored_ = data;
    load_status_ = BootSaveStatus::Ok;
    load_error_.clear();
}

void MemoryBootSaveStore::set_fail_saves(bool fail, std::string error) {
    fail_saves_ = fail;
    save_error_ = error.empty() ? "save write failed" : std::move(error);
}

BootSaveLoadResult MemoryBootSaveStore::load() {
    ++load_calls_;
    BootSaveLoadResult result;
    result.status = load_status_;
    result.error = load_error_;
    if (load_status_ == BootSaveStatus::Ok) {
        result.data = stored_;
    }
    return result;
}

bool MemoryBootSaveStore::save(const BootSystemData& data, std::string* error) {
    ++save_calls_;
    if (fail_saves_) {
        set_error(error, save_error_);
        return false;
    }
    stored_ = data;
    load_status_ = BootSaveStatus::Ok;
    load_error_.clear();
    return true;
}

SyntheticBootMediaPlayer::SyntheticBootMediaPlayer(double duration_override_seconds)
    : duration_override_(duration_override_seconds > 0.0 ? duration_override_seconds : 0.0) {}

void SyntheticBootMediaPlayer::set_failure(bool fail, std::string error) {
    fail_always_ = fail;
    if (!error.empty()) {
        failure_ = std::move(error);
    } else if (failure_.empty()) {
        failure_ = "synthetic media failure";
    }
}

void SyntheticBootMediaPlayer::set_duration_override(double seconds) {
    duration_override_ = seconds > 0.0 ? seconds : 0.0;
}

void SyntheticBootMediaPlayer::fail_next_play(std::string error) {
    fail_next_ = true;
    if (!error.empty()) {
        failure_ = std::move(error);
    } else if (failure_.empty()) {
        failure_ = "synthetic media failure";
    }
}

bool SyntheticBootMediaPlayer::play(std::string_view uri, double fallback_duration_seconds,
                                    std::string* error) {
    ++play_calls_;
    if (fail_always_ || fail_next_) {
        fail_next_ = false;
        status_ = BootMediaStatus::Failed;
        set_error(error, failure_.empty() ? "synthetic media failure" : failure_);
        return false;
    }
    uri_ = std::string(uri);
    elapsed_ = 0.0;
    duration_ = duration_override_ > 0.0
                    ? duration_override_
                    : (std::isfinite(fallback_duration_seconds) && fallback_duration_seconds > 0.0
                           ? fallback_duration_seconds
                           : 0.0);
    status_ = duration_ > 0.0 ? BootMediaStatus::Playing : BootMediaStatus::Finished;
    return true;
}

BootMediaStatus SyntheticBootMediaPlayer::update(double dt, std::string* error) {
    if (fail_always_) {
        status_ = BootMediaStatus::Failed;
        set_error(error, failure_.empty() ? "synthetic media failure" : failure_);
        return status_;
    }
    if (status_ == BootMediaStatus::Playing) {
        elapsed_ += positive_dt(dt);
        if (elapsed_ + kTimeEpsilon >= duration_) {
            elapsed_ = duration_;
            status_ = BootMediaStatus::Finished;
        }
    }
    return status_;
}

void SyntheticBootMediaPlayer::stop() {
    ++stop_calls_;
    status_ = BootMediaStatus::Stopped;
    elapsed_ = 0.0;
}

// ---------------------------------------------------------------------------
// Context helpers
// ---------------------------------------------------------------------------

void BootContext::record(std::string_view action, std::string_view state, std::uint64_t tick,
                         std::string detail) {
    BootTraceEntry entry;
    entry.tick = tick;
    entry.sequence = ++trace_sequence;
    entry.action = std::string(action);
    entry.state = std::string(state);
    entry.detail = std::move(detail);
    trace.push_back(std::move(entry));
}

std::string BootFlow::format_trace(const std::vector<BootTraceEntry>& trace) {
    std::string out;
    for (const BootTraceEntry& entry : trace) {
        if (!out.empty()) {
            out.push_back('\n');
        }
        out += std::to_string(entry.sequence);
        out.push_back('|');
        out += std::to_string(entry.tick);
        out.push_back('|');
        out += entry.action;
        out.push_back('|');
        out += entry.state;
        if (!entry.detail.empty()) {
            out.push_back('|');
            out += entry.detail;
        }
    }
    return out;
}

std::string BootFlow::hash_trace(const std::vector<BootTraceEntry>& trace) {
    const std::string text = format_trace(trace);
    std::uint64_t hash = 14695981039346656037ULL;
    for (const unsigned char ch : text) {
        hash ^= static_cast<std::uint64_t>(ch);
        hash *= 1099511628211ULL;
    }
    std::ostringstream oss;
    oss << std::hex << std::setw(16) << std::setfill('0') << hash;
    return oss.str();
}

namespace {

std::unique_ptr<dg::core::State> make_checks_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_splash_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_loading_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_notice_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_logo_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_language_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_title_state(std::shared_ptr<BootContext> ctx);
std::unique_ptr<dg::core::State> make_error_state(std::shared_ptr<BootContext> ctx);

void enter_phase(BootContext& ctx, BootPhase phase, std::string_view state,
                 dg::core::StateMachine& sm) {
    ctx.phase = phase;
    ctx.phase_elapsed = 0.0;
    ctx.record("enter", state, sm.tick_index());
    if (ctx.callbacks.on_phase_entered) {
        ctx.callbacks.on_phase_entered(ctx);
    }
}

std::string error_detail(const BootError& error) {
    std::string out = boot_error_code_name(error.code);
    if (!error.detail.empty()) {
        out += ": ";
        out += error.detail;
    }
    return out;
}

class BootStateBase : public dg::core::State {
public:
    explicit BootStateBase(std::shared_ptr<BootContext> ctx) : ctx_(std::move(ctx)) {}

    void on_exit(dg::core::StateMachine& sm) override {
        ctx_->record("exit", name(), sm.tick_index());
    }

protected:
    bool handle_global_event(dg::core::StateMachine& sm, const dg::core::Event& event) {
        if (event.type == boot_events::kQuit) {
            ctx_->record("quit", name(), sm.tick_index(), "app_quit");
            sm.request_clear();
            sm.request_quit();
            return true;
        }
        return false;
    }

    void fail(dg::core::StateMachine& sm, BootErrorCode code, std::string detail) {
        ctx_->error.code = code;
        ctx_->error.detail = std::move(detail);
        sm.request_replace(make_error_state(ctx_));
    }

    std::shared_ptr<BootContext> ctx_;
};

// ---------------------------------------------------------------------------
// boot_checks
// ---------------------------------------------------------------------------

class ChecksState final : public BootStateBase {
public:
    explicit ChecksState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kBootChecks; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::Checks, name(), sm);

        ctx.error = BootError{};
        ctx.title_reached = false;
        ctx.has_title_action = false;
        ctx.assets_loaded = 0;
        ctx.assets_total = 0;
        ctx.save_recovered = false;
        ctx.online_available = false;
        ctx.logo_uri.clear();

        if (!ctx.assets || !ctx.save_store) {
            fail(sm, BootErrorCode::MissingDependency,
                 !ctx.assets ? "BootAssetSource is not bound" : "BootSaveStore is not bound");
            return;
        }
        std::string validation_error;
        if (!validate_boot_config(ctx.config, &validation_error)) {
            fail(sm, BootErrorCode::InvalidConfig, validation_error);
            return;
        }

        const BootSaveLoadResult loaded = ctx.save_store->load();
        if (loaded.status == BootSaveStatus::Ok) {
            ctx.system_data = loaded.data;
            ctx.record("load_system_data", name(), sm.tick_index(), "ok");
        } else if (loaded.status == BootSaveStatus::NotFound) {
            ctx.system_data = BootSystemData{};
            ctx.record("load_system_data", name(), sm.tick_index(), "not_found_defaults");
        } else {
            // Corrupt or unreadable system data is recovered with clean defaults;
            // the next successful save overwrites the damaged slot.
            ctx.system_data = BootSystemData{};
            ctx.save_recovered = true;
            ctx.record("load_system_data", name(), sm.tick_index(),
                       std::string("recovered_") +
                           (loaded.status == BootSaveStatus::Corrupt ? "corrupt" : "io_error") +
                           (loaded.error.empty() ? "" : ":" + loaded.error));
        }
        if (ctx.callbacks.on_system_data_loaded) {
            ctx.callbacks.on_system_data_loaded(ctx.system_data);
        }

        const BootConfig& config = ctx.config;
        int saved_index = -1;
        bool needs_language = true;
        if (ctx.system_data.has_saved_language) {
            saved_index = language_index_in(config.languages, ctx.system_data.language_code);
            if (saved_index >= 0) {
                needs_language = false;
                ctx.active_language_code = std::string(
                    config.languages[static_cast<std::size_t>(saved_index)].code);
                ctx.selected_language_index = saved_index;
            } else {
                // A saved culture outside SupportedLanguages is normalized to
                // "not saved" so the picker appears (b15 u5 policy inferred).
                ctx.system_data.has_saved_language = false;
                ctx.system_data.language_code.clear();
            }
        }
        if (needs_language) {
            int initial = language_index_in(config.languages, ctx.system_language_code);
            if (initial < 0) {
                initial = language_index_in(config.languages, config.default_language);
            }
            if (initial < 0) {
                initial = 0;
            }
            ctx.selected_language_index = initial;
            ctx.active_language_code =
                std::string(config.languages[static_cast<std::size_t>(initial)].code);
        }
        ctx.needs_language_select = needs_language;
        ctx.should_play_boot_flow =
            ctx.switches.replay_boot_flow || !ctx.system_data.has_played_boot_flow;
        ctx.logo_variant = logo_variant_for_language(ctx.active_language_code);
        ctx.title_continue_enabled = ctx.system_data.has_game_save;
        ctx.title_selected_action = TitleAction::NewGame;
        ctx.assets_total = config.required_assets.size();
        ctx.assets_loaded = 0;

        if (ctx.switches.offline) {
            ctx.record("online_init", name(), sm.tick_index(), "skipped_offline");
        } else if (ctx.callbacks.initialize_online) {
            const bool online_ok = ctx.callbacks.initialize_online();
            ctx.online_available = online_ok;
            ctx.record("online_init", name(), sm.tick_index(),
                       online_ok ? "ok" : "non_fatal_failure");
        } else {
            ctx.record("online_init", name(), sm.tick_index(), "skipped_no_callback");
        }

        ctx.record("gate", name(), sm.tick_index(),
                   std::string("boot_flow=") +
                       (ctx.should_play_boot_flow ? "play" : "skip") +
                       " language_select=" + (ctx.needs_language_select ? "show" : "skip") +
                       " splash=" +
                       ((config.show_splash && !ctx.switches.skip_splash) ? "show" : "skip"));

        if (config.show_splash && !ctx.switches.skip_splash) {
            sm.request_replace(make_splash_state(ctx_));
        } else {
            sm.request_replace(make_loading_state(ctx_));
        }
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        return dg::core::EventResult::PassThrough;
    }
};

// ---------------------------------------------------------------------------
// optional splash
// ---------------------------------------------------------------------------

class SplashState final : public BootStateBase {
public:
    explicit SplashState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kSplash; }

    void on_enter(dg::core::StateMachine& sm) override {
        enter_phase(*ctx_, BootPhase::Splash, name(), sm);
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        if (event.type == boot_events::kConfirm || event.type == boot_events::kCancel) {
            if (ctx_->config.splash_skippable) {
                ctx_->record("skip", name(), sm.tick_index(), "input");
                sm.request_replace(make_loading_state(ctx_));
            } else {
                ++ctx_->ignored_inputs;
                ctx_->record("ignored", name(), sm.tick_index(), "splash_not_skippable");
            }
            return dg::core::EventResult::Consumed;
        }
        return dg::core::EventResult::PassThrough;
    }

    void update(dg::core::StateMachine& sm, const dg::core::TickContext& tick) override {
        ctx_->phase_elapsed += positive_dt(tick.dt);
        if (ctx_->phase_elapsed + kTimeEpsilon >= ctx_->config.timing.splash_seconds) {
            ctx_->record("advance", name(), sm.tick_index(), "splash_timeout");
            sm.request_replace(make_loading_state(ctx_));
        }
    }
};

// ---------------------------------------------------------------------------
// loading
// ---------------------------------------------------------------------------

class LoadingState final : public BootStateBase {
public:
    explicit LoadingState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kLoading; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::Loading, name(), sm);
        ctx.assets_loaded = 0;
        ctx.assets_total = ctx.config.required_assets.size();

        // Preflight the entire logical asset set before starting any loads so a
        // missing asset yields one deterministic AssetMissing error.
        for (const std::string& asset_id : ctx.config.required_assets) {
            if (!ctx.assets->has_asset(asset_id)) {
                fail(sm, BootErrorCode::AssetMissing, "missing asset: " + asset_id);
                return;
            }
        }
        for (const std::string& asset_id : ctx.config.required_assets) {
            std::string error;
            if (!ctx.assets->begin_load(asset_id, &error)) {
                fail(sm, BootErrorCode::AssetLoadFailed,
                     "asset " + asset_id + ": " +
                         (error.empty() ? "begin_load returned false" : error));
                return;
            }
        }
        std::size_t loaded = 0;
        for (const std::string& asset_id : ctx.config.required_assets) {
            if (ctx.assets->is_loaded(asset_id)) {
                ++loaded;
            }
        }
        ctx.assets_loaded = loaded;
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        return dg::core::EventResult::PassThrough;
    }

    void update(dg::core::StateMachine& sm, const dg::core::TickContext& tick) override {
        BootContext& ctx = *ctx_;
        const double dt = positive_dt(tick.dt);
        ctx.phase_elapsed += dt;
        ctx.assets->poll(dt);

        std::size_t loaded = 0;
        bool all_loaded = true;
        for (const std::string& asset_id : ctx.config.required_assets) {
            if (ctx.assets->is_loaded(asset_id)) {
                ++loaded;
            } else {
                all_loaded = false;
            }
        }
        ctx.assets_loaded = loaded;

        if (all_loaded &&
            ctx.phase_elapsed + kTimeEpsilon >= ctx.config.timing.min_loading_seconds) {
            ctx.record("advance", name(), sm.tick_index(),
                       "assets_loaded=" + std::to_string(loaded) + "/" +
                           std::to_string(ctx.assets_total));
            if (ctx.should_play_boot_flow) {
                sm.request_replace(make_notice_state(ctx_));
            } else if (ctx.needs_language_select) {
                sm.request_replace(make_language_state(ctx_));
            } else {
                sm.request_replace(make_title_state(ctx_));
            }
            return;
        }
        if (ctx.phase_elapsed + kTimeEpsilon >= ctx.config.timing.load_timeout_seconds) {
            fail(sm, BootErrorCode::AssetLoadTimeout,
                 "loaded " + std::to_string(loaded) + "/" +
                     std::to_string(ctx.assets_total) + " after " +
                     std::to_string(ctx.phase_elapsed) + "s");
        }
    }
};

// ---------------------------------------------------------------------------
// boot notice
// ---------------------------------------------------------------------------

class NoticeState final : public BootStateBase {
public:
    explicit NoticeState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kNotice; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::Notice, name(), sm);
        ctx.record("notice_text", name(), sm.tick_index(),
                   ctx.notice_text.empty()
                       ? ("table=" + ctx.config.notice_text_table + " heading=" +
                          ctx.config.notice_heading_key + " body=" +
                          ctx.config.notice_body_key)
                       : ("text=" + ctx.notice_text));
        ctx.record("auto_advance", name(), sm.tick_index(),
                   ctx.config.notice_auto_advance ? "on" : "off");
        // WB_Boot.RequestStart opens the confirmed Fam standby clip for the
        // notice widget.  Media failure is non-fatal here: no error-handling
        // branch for the notice clip is evidenced in the original, and the
        // Start_INST timeline still drives the transition to the logo.
        if (ctx.media) {
            std::string error;
            if (ctx.media->play(
                    ctx.config.notice_movie,
                    ctx.config.confirmed_notice_timeline.fam_clip_seconds, &error)) {
                media_play_started_ = true;
                ctx.record("play_notice_media", name(), sm.tick_index(),
                           "uri=" + ctx.config.notice_movie);
            } else {
                media_terminal_ = true;
                ctx.record("notice_media_failed", name(), sm.tick_index(),
                           "uri=" + ctx.config.notice_movie + " error=" +
                               (error.empty() ? std::string("play returned false") : error));
            }
        }
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        if (event.type == boot_events::kConfirm || event.type == boot_events::kCancel) {
            if (ctx_->phase_elapsed + kTimeEpsilon < ctx_->config.timing.min_input_seconds) {
                ++ctx_->ignored_inputs;
                ctx_->record("ignored", name(), sm.tick_index(), "before_min_input");
            } else {
                ++ctx_->notice_skips;
                ctx_->record("skip", name(), sm.tick_index(), "input");
                stop_media_if_active();
                sm.request_replace(make_logo_state(ctx_));
            }
            return dg::core::EventResult::Consumed;
        }
        return dg::core::EventResult::PassThrough;
    }

    void update(dg::core::StateMachine& sm, const dg::core::TickContext& tick) override {
        BootContext& ctx = *ctx_;
        const double dt = positive_dt(tick.dt);
        ctx.phase_elapsed += dt;
        if (media_play_started_ && !media_terminal_ && ctx.media) {
            std::string error;
            const BootMediaStatus status = ctx.media->update(dt, &error);
            if (status == BootMediaStatus::Finished) {
                media_terminal_ = true;
                ctx.record("notice_media_finished", name(), sm.tick_index(),
                           "elapsed=" + std::to_string(ctx.phase_elapsed));
            } else if (status == BootMediaStatus::Failed) {
                media_terminal_ = true;
                ctx.record("notice_media_failed", name(), sm.tick_index(),
                           error.empty() ? "media player reported failure" : error);
            } else if (status == BootMediaStatus::Stopped) {
                media_terminal_ = true;
                ctx.record("notice_media_failed", name(), sm.tick_index(),
                           "media player stopped before notice clip completed");
            }
        }
        const BootTiming& timing = ctx.config.timing;
        const bool auto_advance = ctx.config.notice_auto_advance;
        const double gate = auto_advance
                                ? ctx.config.confirmed_notice_timeline.total_seconds
                                : timing.timeout_seconds;
        if (ctx.phase_elapsed + kTimeEpsilon >= gate) {
            ctx.record("advance", name(), sm.tick_index(),
                       auto_advance ? "hold_time" : "timeout");
            stop_media_if_active();
            sm.request_replace(make_logo_state(ctx_));
        }
    }

private:
    void stop_media_if_active() {
        if (ctx_->media && media_play_started_ && !media_terminal_) {
            ctx_->media->stop();
        }
        media_play_started_ = false;
        media_terminal_ = true;
    }

    bool media_play_started_ = false;
    bool media_terminal_ = false;
};

// ---------------------------------------------------------------------------
// localized logo movie
// ---------------------------------------------------------------------------

std::string logo_uri_for(const BootConfig& config, LogoVariant variant) {
    switch (variant) {
    case LogoVariant::JP:
        return config.logo_movie_jp;
    case LogoVariant::SC:
        return config.logo_movie_sc;
    case LogoVariant::EN:
        return config.logo_movie_en;
    }
    return config.logo_movie_en;
}

class LogoState final : public BootStateBase {
public:
    explicit LogoState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kLogo; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::Logo, name(), sm);
        if (!ctx.media) {
            fail(sm, BootErrorCode::MissingDependency, "BootMediaPlayer is not bound");
            return;
        }
        ctx.logo_variant = logo_variant_for_language(ctx.active_language_code);
        ctx.logo_uri = logo_uri_for(ctx.config, ctx.logo_variant);
        std::string error;
        if (!ctx.media->play(ctx.logo_uri, ctx.config.timing.logo_fallback_duration_seconds,
                             &error)) {
            fail(sm, BootErrorCode::MediaPlaybackFailed,
                 "logo " + ctx.logo_uri + ": " +
                     (error.empty() ? "play returned false" : error));
            return;
        }
        ctx.record("play_media", name(), sm.tick_index(),
                   "uri=" + ctx.logo_uri + " variant=" + logo_variant_name(ctx.logo_variant));
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        if (event.type == boot_events::kConfirm || event.type == boot_events::kCancel) {
            if (ctx_->phase_elapsed + kTimeEpsilon < ctx_->config.timing.min_input_seconds) {
                ++ctx_->ignored_inputs;
                ctx_->record("ignored", name(), sm.tick_index(), "before_min_input");
            } else {
                ++ctx_->logo_skips;
                ctx_->record("skip", name(), sm.tick_index(), "input");
                if (ctx_->media) {
                    ctx_->media->stop();
                }
                complete_and_route(sm, "skipped");
            }
            return dg::core::EventResult::Consumed;
        }
        return dg::core::EventResult::PassThrough;
    }

    void update(dg::core::StateMachine& sm, const dg::core::TickContext& tick) override {
        BootContext& ctx = *ctx_;
        const double dt = positive_dt(tick.dt);
        ctx.phase_elapsed += dt;
        std::string error;
        const BootMediaStatus status = ctx.media->update(dt, &error);
        if (status == BootMediaStatus::Failed) {
            fail(sm, BootErrorCode::MediaPlaybackFailed,
                 error.empty() ? "media player reported failure" : error);
            return;
        }
        if (status == BootMediaStatus::Stopped) {
            fail(sm, BootErrorCode::MediaPlaybackFailed,
                 "media player stopped before logo completed");
            return;
        }
        if (status == BootMediaStatus::Finished) {
            ctx.record("logo_finished", name(), sm.tick_index(),
                       "elapsed=" + std::to_string(ctx.phase_elapsed));
            complete_and_route(sm, "media_finished");
        }
    }

private:
    void complete_and_route(dg::core::StateMachine& sm, const char* reason) {
        BootContext& ctx = *ctx_;
        ctx.record("complete_flow", name(), sm.tick_index(), reason);

        BootSystemData updated = ctx.system_data;
        updated.has_played_boot_flow = true;
        std::string error;
        if (!ctx.save_store->save(updated, &error)) {
            fail(sm, BootErrorCode::SaveWriteFailed,
                 "boot flow flag: " + (error.empty() ? "save returned false" : error));
            return;
        }
        ctx.system_data = updated;
        ++ctx.save_writes;
        ctx.boot_flow_persisted = true;
        ctx.record("save", name(), sm.tick_index(), "has_played_boot_flow=1");
        if (ctx.callbacks.on_system_data_saved) {
            ctx.callbacks.on_system_data_saved(ctx.system_data);
        }

        if (ctx.needs_language_select) {
            sm.request_replace(make_language_state(ctx_));
        } else {
            sm.request_replace(make_title_state(ctx_));
        }
    }
};

// ---------------------------------------------------------------------------
// first-run language selection
// ---------------------------------------------------------------------------

class LanguageSelectState final : public BootStateBase {
public:
    explicit LanguageSelectState(std::shared_ptr<BootContext> ctx)
        : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kLanguageSelect; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::LanguageSelect, name(), sm);
        const int count = static_cast<int>(ctx.config.languages.size());
        if (count <= 0) {
            fail(sm, BootErrorCode::InvalidConfig, "language table is empty");
            return;
        }
        if (ctx.selected_language_index < 0 || ctx.selected_language_index >= count) {
            ctx.selected_language_index = 0;
        }
        ctx.record("highlight", name(), sm.tick_index(),
                   std::string(ctx.config.languages[static_cast<std::size_t>(
                                   ctx.selected_language_index)]
                                   .code));
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        BootContext& ctx = *ctx_;
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        switch (event.type) {
        case boot_events::kNavigateUp:
        case boot_events::kNavigateLeft:
            move_selection(sm, -1);
            return dg::core::EventResult::Consumed;
        case boot_events::kNavigateDown:
        case boot_events::kNavigateRight:
            move_selection(sm, 1);
            return dg::core::EventResult::Consumed;
        case boot_events::kConfirm:
            confirm_selection(sm);
            return dg::core::EventResult::Consumed;
        case boot_events::kCancel:
            ++ctx.ignored_inputs;
            ctx.record("ignored", name(), sm.tick_index(), "language_select_cancel");
            return dg::core::EventResult::Consumed;
        default:
            return dg::core::EventResult::PassThrough;
        }
    }

private:
    void move_selection(dg::core::StateMachine& sm, int delta) {
        BootContext& ctx = *ctx_;
        const int count = static_cast<int>(ctx.config.languages.size());
        int index = ctx.selected_language_index;
        index = (index + delta + count) % count;
        ctx.selected_language_index = index;
        ctx.record("navigate", name(), sm.tick_index(),
                   std::string(ctx.config.languages[static_cast<std::size_t>(index)].code));
    }

    void confirm_selection(dg::core::StateMachine& sm) {
        BootContext& ctx = *ctx_;
        const std::size_t index = static_cast<std::size_t>(ctx.selected_language_index);
        if (index >= ctx.config.languages.size()) {
            fail(sm, BootErrorCode::InvalidConfig, "selected language index out of range");
            return;
        }
        const std::string code(ctx.config.languages[index].code);
        if (ctx.callbacks.apply_language && !ctx.callbacks.apply_language(code)) {
            fail(sm, BootErrorCode::LanguageApplyFailed, "apply_language rejected " + code);
            return;
        }

        BootSystemData updated = ctx.system_data;
        updated.has_saved_language = true;
        updated.language_code = code;
        std::string error;
        if (!ctx.save_store->save(updated, &error)) {
            fail(sm, BootErrorCode::SaveWriteFailed,
                 "language " + code + ": " + (error.empty() ? "save returned false" : error));
            return;
        }
        ctx.system_data = updated;
        ++ctx.save_writes;
        ctx.needs_language_select = false;
        ctx.active_language_code = code;
        ctx.logo_variant = logo_variant_for_language(code);
        ctx.record("language_selected", name(), sm.tick_index(), code);
        ctx.record("save", name(), sm.tick_index(), "language=" + code);
        if (ctx.callbacks.on_system_data_saved) {
            ctx.callbacks.on_system_data_saved(ctx.system_data);
        }
        sm.request_replace(make_title_state(ctx_));
    }
};

// ---------------------------------------------------------------------------
// title menu
// ---------------------------------------------------------------------------

class TitleState final : public BootStateBase {
public:
    explicit TitleState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kTitle; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::Title, name(), sm);
        ctx.title_reached = true;
        ctx.title_continue_enabled = ctx.system_data.has_game_save;
        if (ctx.title_selected_action == TitleAction::Continue && !ctx.title_continue_enabled) {
            ctx.title_selected_action = TitleAction::NewGame;
        }
        ctx.record("title_ready", name(), sm.tick_index(),
                   "language=" + ctx.active_language_code +
                       " continue=" + (ctx.title_continue_enabled ? "enabled" : "disabled"));
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        BootContext& ctx = *ctx_;
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        switch (event.type) {
        case boot_events::kNavigateUp:
            move_selection(sm, -1);
            return dg::core::EventResult::Consumed;
        case boot_events::kNavigateDown:
            move_selection(sm, 1);
            return dg::core::EventResult::Consumed;
        case boot_events::kConfirm: {
            const TitleAction action = ctx.title_selected_action;
            if (action == TitleAction::Exit) {
                ctx.record("title_exit", name(), sm.tick_index(), title_action_name(action));
                sm.request_clear();
                sm.request_quit();
                return dg::core::EventResult::Consumed;
            }
            ctx.has_title_action = true;
            ctx.last_title_action = action;
            ctx.record("title_action", name(), sm.tick_index(), title_action_name(action));
            if (ctx.callbacks.on_title_action) {
                ctx.callbacks.on_title_action(sm, action);
            }
            return dg::core::EventResult::Consumed;
        }
        case boot_events::kCancel:
            ++ctx.ignored_inputs;
            ctx.record("ignored", name(), sm.tick_index(), "title_cancel");
            return dg::core::EventResult::Consumed;
        default:
            return dg::core::EventResult::PassThrough;
        }
    }

private:
    void move_selection(dg::core::StateMachine& sm, int delta) {
        BootContext& ctx = *ctx_;
        const auto& items = title_menu_items();
        const std::size_t count = items.size();
        std::size_t index = 0;
        for (std::size_t i = 0; i < count; ++i) {
            if (items[i] == ctx.title_selected_action) {
                index = i;
                break;
            }
        }
        for (std::size_t step = 0; step < count; ++step) {
            index = (index + (delta < 0 ? count - 1 : 1)) % count;
            const TitleAction candidate = items[index];
            if (candidate == TitleAction::Continue && !ctx.title_continue_enabled) {
                continue;
            }
            ctx.title_selected_action = candidate;
            break;
        }
        ctx.record("navigate_title", name(), sm.tick_index(),
                   title_action_name(ctx.title_selected_action));
    }
};

// ---------------------------------------------------------------------------
// error state
// ---------------------------------------------------------------------------

class ErrorState final : public BootStateBase {
public:
    explicit ErrorState(std::shared_ptr<BootContext> ctx) : BootStateBase(std::move(ctx)) {}

    std::string_view name() const override { return states::kError; }

    void on_enter(dg::core::StateMachine& sm) override {
        BootContext& ctx = *ctx_;
        enter_phase(ctx, BootPhase::Error, name(), sm);
        ctx.record("error", name(), sm.tick_index(), error_detail(ctx.error));
        if (ctx.callbacks.on_error) {
            ctx.callbacks.on_error(ctx.error);
        }
    }

    dg::core::EventResult handle_event(dg::core::StateMachine& sm,
                                       const dg::core::Event& event) override {
        BootContext& ctx = *ctx_;
        if (handle_global_event(sm, event)) {
            return dg::core::EventResult::Consumed;
        }
        if (event.type == boot_events::kConfirm) {
            ++ctx.error_retries;
            ctx.record("retry", name(), sm.tick_index(), boot_error_code_name(ctx.error.code));
            ctx.error = BootError{};
            sm.request_replace(make_checks_state(ctx_));
            return dg::core::EventResult::Consumed;
        }
        if (event.type == boot_events::kCancel) {
            ctx.record("error_cancel", name(), sm.tick_index(),
                       boot_error_code_name(ctx.error.code));
            sm.request_clear();
            sm.request_quit();
            return dg::core::EventResult::Consumed;
        }
        return dg::core::EventResult::PassThrough;
    }
};

// ---------------------------------------------------------------------------
// Factories and install helpers
// ---------------------------------------------------------------------------

std::unique_ptr<dg::core::State> make_checks_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<ChecksState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_splash_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<SplashState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_loading_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<LoadingState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_notice_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<NoticeState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_logo_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<LogoState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_language_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<LanguageSelectState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_title_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<TitleState>(std::move(ctx));
}
std::unique_ptr<dg::core::State> make_error_state(std::shared_ptr<BootContext> ctx) {
    return std::make_unique<ErrorState>(std::move(ctx));
}

} // namespace

// ---------------------------------------------------------------------------
// Integration entry points
// ---------------------------------------------------------------------------

void install_boot_flow(dg::core::StateMachine& machine, std::shared_ptr<BootContext> context) {
    if (!context) {
        return;
    }
    machine.request_push(make_checks_state(std::move(context)));
}

BootFlow::BootFlow(BootConfig config, BootOptions options, BootDependencies dependencies) {
    context_ = std::make_shared<BootContext>();
    context_->config = std::move(config);
    context_->switches = options.switches;
    context_->system_language_code = std::move(options.system_language_code);
    context_->notice_text = std::move(options.notice_text);
    context_->assets = std::move(dependencies.assets);
    context_->save_store = std::move(dependencies.save_store);
    context_->media = std::move(dependencies.media);
    context_->callbacks = std::move(dependencies.callbacks);

    // Deterministic synthetic defaults for r01/host runs when the platform
    // adapters have not been bound yet. Real builds replace these in
    // BootDependencies before install().
    if (!context_->assets) {
        context_->assets =
            std::make_shared<MemoryBootAssetSource>(context_->config.required_assets);
    }
    if (!context_->save_store) {
        context_->save_store = std::make_shared<MemoryBootSaveStore>();
    }
    if (!context_->media) {
        context_->media = std::make_shared<SyntheticBootMediaPlayer>();
    }
}

void BootFlow::install(dg::core::StateMachine& machine) {
    if (installed_) {
        return;
    }
    installed_ = true;
    install_boot_flow(machine, context_);
}

} // namespace dg::gameplay::boot
