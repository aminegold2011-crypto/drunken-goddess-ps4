// Host boot/title/menu state-flow harness (task p75).
//
// Drives a deterministic, fixed-step (60 Hz) host flow over the converted
// original data already committed to the repository:
//   * data/config/boot_config.json (states, timers, 15 languages, 12 required
//     assets, localized logo URIs, notice keys) via
//     dg::bootslice::load_boot_config_from_repo;
//   * analysis/gameplay extraction records via ConvertedBootAssetSource and
//     analysis/video/video_inventory.json via ConvertedBootMediaPlayer;
//   * real extracted widget layouts (WB_LanguageSelect + WB_Setting_
//     ChoiceButtonLang, WB_Boot, WB_Title_Logo, WB_Title) through the r06
//     dg::ui::ScreenRuntime / WidgetCatalog;
//   * real localization/notice text through dg::loc_ui::LocUiRuntime;
//   * r23 SettingsUiController / PauseMenuController screens, r28
//     persistence (PersistenceService / PersistenceBootSaveStore) and the
//     r07 InputManager driven by scripted raw keyboard frames.
//
// The state machine follows the Boot.umap order evidenced by p48/p02:
//   boot_checks -> [language_select] -> [splash?] -> [boot_notice -> boot_logo]
//       -> title -> [settings | gameplay boundary -> pause -> settings]
//   any failure -> error -> retry (boot_checks) or quit
// where notice/logo only run when ShouldPlayBootFlow is true
// (--replay-boot-flow or !HasPlayedBootFlow).
//
// Trace output is canonical `dg-parity-trace-v1` JSONL (sorted keys, compact,
// ASCII, LF, header first, summary last) as defined by task p14
// (tools/parity/schema.py). Screen snapshots are structural JSON captures of
// the real ScreenRuntime nodes (no fonts/pixels are rendered; screenshot
// records are intentionally not emitted).
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace dg::boot_harness {

// Harness phases (raw state labels in the trace and script wait states).
enum class Phase {
    None = 0,
    BootChecks,
    LanguageSelect,
    Splash,
    BootNotice,
    BootLogo,
    Title,
    Gameplay,
    Settings,
    Pause,
    Error,
};

inline constexpr int kTickRate = 60;
inline constexpr double kFixedDt = 1.0 / 60.0;
inline constexpr int kDefaultMaxTicks = 20000;
inline constexpr const char* kTraceSchema = "dg-parity-trace-v1";
inline constexpr const char* kScenarioSchema = "dgps4.boot_harness_scenarios/1";
inline constexpr const char* kSnapshotSchema = "dgps4.boot_harness_snapshot/1";
inline constexpr const char* kGoldenSchema = "dgps4.boot_harness_golden/1";
inline constexpr const char* kScenariosRelativePath =
    "data/config/boot_harness_scenarios.json";
// SHA-256 of the original shipping Windows executable (p14/p48 evidence).
inline constexpr const char* kOriginalExeSha256 =
    "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082";

// ---------------------------------------------------------------------------
// Scripted scenario model (data/config/boot_harness_scenarios.json)
// ---------------------------------------------------------------------------

struct ScriptStep {
    // Harness phase to wait for: boot_checks, language_select, splash,
    // boot_notice, boot_logo, title, gameplay, settings, pause, error.
    std::string wait_state;
    // Keys pressed in order (hold_frames down, then gap_frames idle).
    // Empty keys make the step a labelled no-op marker.
    std::vector<std::string> keys;
    // Optional focus path condition (ScreenRuntime node path).
    std::string wait_focus;
    // Free-form note recorded as a script_note event when the step starts.
    std::string note;
    // Minimum ticks already spent in wait_state before the step starts.
    int min_ticks = 0;
    // Maximum ticks to wait for the condition before a script timeout.
    int timeout_ticks = 4000;
    // Hold duration per key in 60 Hz frames (>= 1).
    int hold_frames = 2;
    // Idle frames inserted after each released key.
    int gap_frames = 1;
};

struct ScenarioSeed {
    bool has_played_boot_flow = false;
    bool has_saved_language = false;
    std::string language_code;
    bool has_game_save = false;
};

struct ScenarioOptions {
    bool skip_splash = false;
    bool replay_boot_flow = false;
    // true -> seeded MemoryBootSaveStore; false -> real PersistenceBootSaveStore
    // (the seed is written through PersistenceService before the run).
    bool memory_save = true;
    std::string system_language;
    // Analysis switch mirroring the BCS_UserSettingsSubsystem NoLanguageSelect
    // guard (p48): suppresses first-run language selection.
    bool no_language_select = false;
};

struct Scenario {
    std::string name;
    std::string description;
    ScenarioSeed seed;
    ScenarioOptions options;
    std::vector<ScriptStep> steps;
};

// Parses the scenario JSON document (schema dgps4.boot_harness_scenarios/1).
bool parse_scenarios_json(const std::string& json_text,
                          std::vector<Scenario>* out,
                          std::string* error = nullptr);
// Loads <repo_root>/data/config/boot_harness_scenarios.json.
bool load_scenarios_from_repo(const std::string& repo_root,
                              std::vector<Scenario>* out,
                              std::string* error = nullptr);
const Scenario* find_scenario(const std::vector<Scenario>& scenarios,
                              const std::string& name);

// ---------------------------------------------------------------------------
// Options / result
// ---------------------------------------------------------------------------

struct BootHarnessOptions {
    std::string repo_root = ".";
    std::string output_dir = "boot_harness_output";
    bool fresh = false;
    bool write_outputs = true;
    // Scenario name selected from scenarios_file / inline scenarios.
    std::string scenario = "first_run";
    // Empty -> <repo_root>/data/config/boot_harness_scenarios.json.
    std::string scenarios_file;
    // When non-empty, used instead of the scenarios file (tests).
    std::vector<Scenario> scenarios;
    // Persistence root for settings/system saves. Empty ->
    // <output_dir>/save when write_outputs, else a temp fallback.
    std::string save_dir;
    // Force the real PersistenceBootSaveStore even when the scenario selects
    // the seeded memory store.
    bool use_persistence_boot_save = false;
    // CLI/host overrides applied on top of the selected scenario options.
    bool skip_splash = false;
    bool replay_boot_flow = false;
    std::string system_language;
    // Fault injection.
    bool fail_save = false;        // MemoryBootSaveStore save() fails
    std::string missing_asset;     // forced missing converted asset id
    std::string failing_asset;     // forced converted asset load failure
    int max_ticks = kDefaultMaxTicks;
    bool emit_snapshots = true;
};

struct ScreenSnapshotInfo {
    std::string id;
    std::string label;
    std::string phase;
    std::string screen;
    int tick = 0;
    std::string focus;
    int nodes = 0;
    int drawn = 0;
    int focusable = 0;
    std::string sha256;
    std::string path;  // relative POSIX path under output_dir, e.g. screens/01_language_select.json
};

struct ScreenSnapshotFile {
    ScreenSnapshotInfo info;
    std::string json_text;
};

struct BootHarnessResult {
    // ok is true when the run finished normally (summary result ok or quit).
    bool ok = false;
    // Summary result: ok, quit, error or timeout.
    std::string result = "error";
    std::string error;
    std::string scenario;
    std::string description;
    std::string final_state;   // harness phase name (see phase_name)
    std::string final_screen;  // canonical p14 screen id
    int ticks = 0;             // fixed ticks executed
    int last_tick = 0;         // tick of the final record/summary (0-based)

    std::vector<std::string> state_sequence;    // harness phases entered in order
    std::vector<std::string> script_notes;
    std::map<std::string, int> counters;

    std::string active_language;
    std::string notice_heading;
    std::string notice_body;
    std::string notice_language;
    // Confirmed WB_Boot notice-phase Fam clip (T_FAM_STANDBY_A_TYPEC_07) and
    // the Start_INST timeline auto-advance gate (5.5 s = 330 ticks @ 60 Hz).
    std::string notice_media_asset;
    std::string notice_media_uri;
    int notice_media_duration_ticks = 0;
    int notice_media_play_tick = -1;
    int notice_media_finish_tick = -1;
    std::string notice_media_finish_reason;
    int notice_auto_gate_ticks = 0;
    std::string logo_asset;
    std::string logo_variant;
    std::string logo_uri;
    int logo_play_tick = -1;
    int logo_finish_tick = -1;
    std::string logo_finish_reason;
    bool title_continue_enabled = false;
    int title_actions = 0;
    std::string settings_final_language;
    std::string pause_final_action;
    std::string save_mode;  // "memory" or "persistence"

    bool system_save_present = false;
    std::uint64_t system_save_bytes = 0;
    std::string system_save_sha256;
    bool settings_save_present = false;
    std::uint64_t settings_save_bytes = 0;
    std::string settings_save_sha256;

    std::string trace_text;
    int trace_records = 0;
    int trace_lines = 0;
    std::string trace_sha256;

    std::vector<ScreenSnapshotInfo> snapshots;
    std::vector<ScreenSnapshotFile> snapshot_files;

    std::string golden_text;
    std::vector<std::string> warnings;
    std::vector<std::string> script_errors;

    std::string trace_path;
    std::string golden_path;
    std::string summary_path;
    std::string screens_dir;
};

// Runs the harness. Deterministic: no wall-clock, no host paths in the trace.
BootHarnessResult run_boot_harness(const BootHarnessOptions& options);

// Canonical portable golden entries (key=value lines) for a result.
std::string format_harness_golden(const BootHarnessResult& result);

struct GoldenVerifyResult {
    bool ok = false;
    std::size_t checked = 0;
    std::vector<std::string> mismatches;
    std::string error;
};

GoldenVerifyResult verify_harness_golden(const BootHarnessResult& result,
                                         const std::string& golden_path);

// Writes trace.jsonl, screens/*.json (when present in result.snapshot_files),
// golden.txt and summary.json under output_dir.
bool write_harness_outputs(const BootHarnessResult& result,
                           const std::string& output_dir,
                           std::string* error = nullptr);

// Harness phase names (also used as state raw labels / script wait states).
const char* phase_name(Phase phase);
// Parses a phase name (e.g. "title"); returns Phase::None for unknown names.
Phase phase_from_name(const std::string& name);

}  // namespace dg::boot_harness
