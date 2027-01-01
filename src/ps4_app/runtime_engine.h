// Real-flow runtime engine for the PS4 port (task p28).
//
// RuntimeEngine composes the recovered wave-5 runtime modules into one
// host- and PS4-buildable orchestration layer:
//   * boot      : dg::bootslice::run_boot_slice (real BootFlow + converted
//                 datasets, in-memory save store by default);
//   * UI flow   : dg::ui::WidgetCatalog + dg::ui::flow::UiFlowRuntime over the
//                 extracted widget layouts and committed p18 flow bindings;
//   * overlay   : dg::ui::real::RealScreenRenderer + FontAtlasRuntime +
//                 DgTextureLibrary behind the RenderSink seam (software sink
//                 for standalone host runs, or an external RenderSink such as
//                 dg::ui::D04RenderSink supplied by the PS4 entry);
//   * gameplay  : dg::gameplay::search_runtime::SearchRuntime and the
//                 recovered dg::gameplay::session::MainGameSession full-round
//                 scenario;
//   * story     : dg::story::ScriptLibrary/ScriptVm + RuntimeState,
//                 ConditionEvaluator, EventRouter and RuntimeAdapter;
//   * persistence: dg::persistence::PersistenceService (profile save/load);
//   * assets    : dg::assets::AssetRegistry mount of the converted bundles;
//   * audio     : dg::audio::CueManifest + CueController;
//   * input     : dg::input::InputManager per-frame update;
//   * video     : dg::runtime::VideoService manifest + per-frame update.
//
// The engine does not own the PS4 platform objects (VideoOut/GNM device,
// AudioOut, Pad, /app0 mounts): the p91 entry/ports construct those and pass
// an overlay callback (config.overlay_callback) that may call
// renderOverlay(RenderSink&) from inside its GNM frame. Every state transition
// is reported to RuntimeStateTelemetry so the entry's AppTelemetry captures
// boot -> title -> menu -> bar -> search -> result -> pause -> settings ->
// save_load with STATE / STATE_SUMMARY records.
//
// The host build does not have the converted .dgpack bundles on disk in the
// source tree: initialize() attempts every real open, records missing bundles
// in RuntimeEngineStatus::notes and continues running the recovered logic.
// No fallback drawing is performed when real font pages/textures are absent;
// renderOverlay() reports an explicit error instead.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "ps4_app/runtime_state_telemetry.h"

namespace dg::core {
class Telemetry;
}

namespace dg::runtime {
class VideoService;
}

namespace dg::ui {
class RenderSink;
}

namespace dg::ps4app {

// Observable result of initialize()/start() and the real flows driven so far.
struct RuntimeEngineStatus {
  bool initialized = false;
  bool running = false;
  bool shutdown = false;

  // Boot slice.
  bool boot_slice_ok = false;
  bool boot_reached_title = false;
  std::string boot_phase;
  std::string boot_language;
  std::string boot_error;
  int boot_ticks = 0;
  std::string boot_logo_uri;

  // UI flow (WidgetCatalog + p18 flow bindings).
  bool ui_loaded = false;
  std::size_t ui_screen_count = 0;
  std::size_t ui_scenario_count = 0;
  std::size_t ui_rule_count = 0;
  std::string ui_scenario;
  int ui_stack_depth = 0;
  std::string ui_top_asset;
  std::uint64_t ui_dispatches = 0;
  std::uint64_t ui_timer_events = 0;

  // Real-asset overlay renderer.
  bool font_atlas_loaded = false;
  bool texture_library_open = false;
  bool overlay_real_assets = false;
  std::uint64_t overlay_callback_frames = 0;
  std::uint64_t overlay_rendered_frames = 0;
  std::uint64_t overlay_draw_calls = 0;

  // Story / event runtime.
  bool story_loaded = false;
  std::size_t story_script_count = 0;
  std::uint64_t story_scripts_run = 0;
  std::uint64_t story_scripts_finished = 0;
  // Total VM OutputEvents dispatched through the EventRouter (lifecycle and
  // control events included), kept for continuity with earlier builds.
  std::uint64_t story_events_routed = 0;
  // EventRouter classified routed/unrouted totals (fix05). Unrouted events
  // are presentation/dialogue/wait commands with no production handler yet.
  std::uint64_t story_router_routed_events = 0;
  std::uint64_t story_router_unrouted_events = 0;
  bool story_waiting_external = false;
  std::string story_wait_reason;
  std::uint64_t story_movie_wait_resumes = 0;
  std::string story_last_script;
  std::string story_last_error;

  // Movie command routing (fix05 helper agent-39): EventRouter movie/wait
  // events -> MoviePresentationService -> the single VideoService.
  bool movie_routing_enabled = false;
  std::uint64_t movie_commands_handled = 0;
  std::uint64_t movie_play_commands = 0;
  std::uint64_t movie_preloads_ok = 0;
  std::uint64_t movie_plays_started = 0;
  std::uint64_t movie_play_failures = 0;
  std::uint64_t movie_stops = 0;
  std::uint64_t movie_pauses = 0;
  std::uint64_t movie_waits_armed = 0;
  std::uint64_t movie_waits_resolved = 0;
  bool movie_wait_pending = false;
  bool movie_fullscreen_active = false;
  std::string movie_last_key;
  std::string movie_last_error;

  // Gameplay / search runtime.
  bool gameplay_round_ran = false;
  std::uint64_t gameplay_round_ticks = 0;
  std::size_t gameplay_visited_states = 0;
  std::string gameplay_trace_hash;
  bool search_started = false;
  bool search_active = false;
  std::uint64_t search_events = 0;
  std::string search_last_result;

  // Persistence.
  bool persistence_ready = false;
  bool persistence_disk = false;
  bool has_game_save = false;
  std::uint64_t persistence_saves = 0;
  std::uint64_t persistence_loads = 0;
  std::string save_root;

  // Assets / audio / video / input / render.
  bool assets_mounted = false;
  std::uint64_t asset_entries = 0;
  bool audio_manifest_loaded = false;
  std::size_t audio_cue_count = 0;
  bool video_manifest_loaded = false;
  std::size_t video_movie_count = 0;
  bool input_ready = false;

  // Frame counters.
  std::uint64_t frames = 0;
  double elapsed_seconds = 0.0;
  std::string last_error;
  // Explicit diagnostics for optional bundles that were absent (for example
  // the *.dgpack texture bundles on a host source checkout).
  std::vector<std::string> notes;
};

struct RuntimeEngineConfig {
  // Repository root containing data/, analysis/, tests/ etc.
  std::string repo_root = ".";
  // Explicit save root; empty resolves the platform default via
  // dg::persistence::resolve_persistence_paths.
  std::string save_root;
  std::string cache_root;
  // Converted asset bundle root (ui.dgpack/textures.dgpack/manifest.json).
  // Empty uses the platform default (./assets on host, /app0/assets on PS4).
  std::string asset_root;
  // Empty -> <repo_root>/analysis/video/prepared_movies_manifest.json.
  std::string movies_manifest_path;
  // Shared single VideoService owned by the caller (fix05, P01-D): on the PS4
  // entry this is Ps4RuntimePorts::videoService(), the one service wired to
  // the PS4 decode backend, the unified presenter uploader and the audio-out
  // clock. When set, RuntimeEngine does not construct a second VideoService:
  // it reuses the shared catalog for status and drives the localized boot
  // logo through it. The owner keeps ticking the service (the ports
  // presentation tick); RuntimeEngine::tick() does not double-update it.
  dg::runtime::VideoService* shared_video_service = nullptr;
  // Optional preload override for shared-service boot-logo playback (e.g.
  // Ps4VideoPresentation::preload so the presenter texture is configured);
  // empty -> shared_video_service->preload(key, error).
  std::function<bool(std::string_view, std::string*)> shared_video_preload;
  // Optional per-tick display callback for shared-service boot-logo playback
  // (e.g. Ps4VideoPresentation::tick with a boot-safe overlay, without
  // RuntimeEngine::tick re-entry). When set, every boot-logo tick calls this
  // instead of shared_video_service->update(dt), so decoded frames are
  // presented while the synchronous boot slice runs. Returns false + *error
  // on failure.
  std::function<bool(double, std::string*)> shared_video_tick;

  // Logical viewport used for UI flow layout/render; PS4 ports may override
  // this to the 1920x1080 design surface.
  std::uint32_t viewport_width = 1280;
  std::uint32_t viewport_height = 720;
  std::string language = "en";
  // Empty -> same as `language`.
  std::string system_language;

  // Boot slice options.
  bool skip_splash = true;
  bool replay_boot_flow = false;
  bool write_boot_outputs = false;
  std::string boot_output_dir = "boot_slice_output";

  // Optional observer binding and deterministic clock for state telemetry.
  dg::core::Telemetry* telemetry = nullptr;
  RuntimeStateTelemetry::Clock state_clock;

  // Subsystem toggles (all real modules are on by default).
  bool enable_boot_slice = true;
  bool enable_ui = true;
  bool enable_story = true;
  bool enable_gameplay = true;
  bool enable_persistence = true;
  bool enable_assets = true;
  bool enable_audio = true;
  bool enable_input = true;
  bool enable_video = true;
  bool enable_overlay_render = true;

  // When true, absent converted bundles (dgpack assets, movie files, fonts)
  // are recorded in status().notes and the remaining recovered flow still
  // runs. Set false on a packaged PS4 build to fail initialize() instead.
  bool allow_missing_assets = true;

  // Invoked once per tick with the delta time and the active flow state.
  // When supplied by the PS4 entry/ports this draws the GNM overlay (and can
  // call engine.renderOverlay(sink) to draw the recovered UI screen). When
  // empty, the engine installs its own callback that renders through
  // RealScreenRenderer into a host SoftwareQuadSink once the real font pages
  // and texture bundles are present.
  std::function<void(double, RuntimeFlowState)> overlay_callback;
};

class RuntimeEngine {
 public:
  explicit RuntimeEngine(RuntimeEngineConfig config = {});
  ~RuntimeEngine();

  RuntimeEngine(const RuntimeEngine&) = delete;
  RuntimeEngine& operator=(const RuntimeEngine&) = delete;

  // Prepares every enabled subsystem from the repo/bundle roots. Idempotent
  // failure: returns false with `error` and leaves initialized() false.
  bool initialize(std::string* error = nullptr);

  // Runs the recovered boot slice and enters Boot, then Title when the boot
  // flow reaches the title screen. Requires initialize().
  bool start(std::string* error = nullptr);

  // Advances the composed runtime by delta_seconds: UI animations/timers,
  // input manager idle/timed update, video service update, audio cue event
  // drain, then invokes the overlay callback once.
  bool tick(double delta_seconds);

  // Reverse-order teardown. Finishes state telemetry if not already finished.
  // Safe to call multiple times.
  void shutdown();

  // Real flow transitions (each drives the recovered module for that state).
  bool runBootToTitle(std::string* error = nullptr);
  bool beginNewGame(std::string* error = nullptr);
  bool launchGameplay(std::string* error = nullptr);
  bool openSearch(std::string* error = nullptr);
  bool completeSearch(bool win, std::string* error = nullptr);
  bool pauseGame(std::string* error = nullptr);
  bool openSettings(std::string* error = nullptr);
  bool openSaveLoad(std::string* error = nullptr);
  // Drives New Game -> Bar -> Search -> Result -> Pause -> Settings ->
  // SaveLoad over the recovered modules; useful for host bring-up tests and
  // the real-flow telemetry coverage check.
  bool runFullFlow(std::string* error = nullptr);

  // Runs one recovered EventScript through ScriptVm/RuntimeAdapter.
  bool runStoryScript(std::string_view script_or_alias,
                      std::string* error = nullptr);

  // Draws the active recovered UI screen through a real RenderSink (for
  // example dg::ui::D04RenderSink on the PS4 GNM path). Returns false with an
  // explicit error when the real font atlas/texture bundles are unavailable.
  bool renderOverlay(dg::ui::RenderSink& sink, std::string* error = nullptr);

  // Explicit state transition helper (for input/entry-driven transitions).
  bool enter(RuntimeFlowState state, std::string_view trigger = {},
             std::string_view detail = {});

  void attachTelemetry(dg::core::Telemetry* telemetry);
  void finishStateTelemetry();

  RuntimeStateTelemetry& stateTelemetry();
  const RuntimeStateTelemetry& stateTelemetry() const;

  RuntimeFlowState currentState() const;
  bool initialized() const;
  bool running() const;
  RuntimeEngineConfig& config();
  const RuntimeEngineConfig& config() const;
  const RuntimeEngineStatus& status() const;
  // The active VideoService (the shared injected instance when configured,
  // otherwise the engine-owned one). Null when video is disabled/uninitialized.
  dg::runtime::VideoService* videoService() const;

 private:
  struct Impl;
  RuntimeEngineConfig config_;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::ps4app
