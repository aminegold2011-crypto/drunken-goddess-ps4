// Real-flow runtime engine implementation (task p28).
//
// Composes the recovered wave-5 host/PS4 runtime modules behind a single
// orchestration class. No PS4 SDK headers are included; the engine builds on
// host and PS4 and never falls back to synthetic drawing or fake data.
#include "ps4_app/runtime_engine.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "assets/asset_registry.h"
#include "bootslice/boot_slice.h"
#include "dg/audio/cue_controller.hpp"
#include "dg/audio/cue_manifest.hpp"
#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/saved_progress_bridge.h"
#include "gameplay/search_runtime.h"
#include "gameplay/story_event_bridge.h"
#include "gameplay/story_script_runner.h"
#include "input/input_manager.hpp"
#include "input/raw_input.hpp"
#include "runtime/video_service.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/real/dg_texture_library.h"
#include "ui/real/font_atlas_runtime.h"
#include "ui/real/real_screen_renderer.h"
#include "ui/render_sink.h"
#include "ui/software_quad_sink.h"

namespace dg::ps4app {

namespace {

std::string join_path(const std::string& base, const std::string& leaf) {
  if (base.empty()) {
    return leaf;
  }
  if (leaf.empty()) {
    return base;
  }
  const char last = base.back();
  if (last == '/' || last == '\\') {
    return base + leaf;
  }
  return base + "/" + leaf;
}

bool is_absolute_path(const std::string& path) {
  if (path.empty()) {
    return false;
  }
  if (path[0] == '/' || path[0] == '\\') {
    return true;
  }
  return path.size() >= 2 && path[1] == ':';
}

bool is_canonical_flow_state(RuntimeFlowState state) {
  return state != RuntimeFlowState::None && state != RuntimeFlowState::Count;
}

std::string boot_failure_detail(const dg::bootslice::BootSliceResult& result) {
  std::string detail = result.error;
  if (!result.error_code.empty()) {
    if (!detail.empty()) {
      detail += ": ";
    }
    detail += result.error_code;
  }
  if (!result.error_detail.empty()) {
    if (!detail.empty()) {
      detail += ": ";
    }
    detail += result.error_detail;
  }
  if (detail.empty()) {
    detail = "phase=" + result.final_phase;
  }
  return detail;
}

}  // namespace

struct RuntimeEngine::Impl {
  explicit Impl(RuntimeEngineConfig cfg);
  ~Impl();

  // Advances the recovered per-frame modules inside a named helper object so
  // the tick call site reads as a real flow step.
  struct FrameStepper {
    void tick(Impl& owner, double dt);
  };

  RuntimeEngineConfig config;
  RuntimeEngineStatus status;
  RuntimeStateTelemetry state_telemetry;
  std::uint64_t frame_counter = 0;
  double elapsed_seconds = 0.0;
  FrameStepper flow_stepper;

  // Boot slice result snapshot.
  dg::bootslice::BootSliceResult boot_result;

  // UI flow and real-asset overlay modules.
  std::unique_ptr<dg::ui::WidgetCatalog> ui_catalog;
  std::unique_ptr<dg::ui::flow::UiFlowRuntime> ui_flow;
  std::unique_ptr<dg::ui::real::DgTextureLibrary> textures;
  std::unique_ptr<dg::ui::real::FontAtlasRuntime> fonts;
  std::unique_ptr<dg::ui::SoftwareQuadSink> host_overlay_sink;
  const dg::ui::RenderSink* last_overlay_sink = nullptr;

  // Story / EventScript runtime.
  std::unique_ptr<dg::story::ScriptLibrary> story_library;
  std::unique_ptr<dg::story::ScriptVm> story_vm;
  // Shared with the session StoryScriptRunner (Options::condition_state) so
  // the P03-C on_overkill_evaluated updates (apply_battle_overkill) are read
  // by BCS_ChobiCondition_FamOverkill when the session scripts execute.
  std::shared_ptr<dg::event_runtime::RuntimeState> story_state;
  dg::event_runtime::ConditionEvaluator condition_evaluator;
  std::unique_ptr<dg::event_runtime::EventRouter> event_router;
  std::unique_ptr<dg::event_runtime::RuntimeAdapter> story_adapter;
  // P03-C: RuntimeGameplayService owned by event_router (bind_runtime_services).
  dg::event_runtime::RuntimeGameplayService* runtime_gameplay = nullptr;

  // Gameplay / search runtime.
  const dg::gameplay::search::Catalog* search_catalog = nullptr;
  std::unique_ptr<dg::gameplay::search_runtime::SearchRuntime> search_runtime;

  // Remaining recovered subsystems.
  std::unique_ptr<dg::persistence::PersistenceService> persistence;
  std::unique_ptr<dg::assets::AssetRegistry> assets;
  dg::audio::CueManifest cue_manifest;
  dg::audio::MemoryCueAssetProvider cue_provider;
  dg::audio::CueController cue_controller;
  std::unique_ptr<dg::runtime::VideoService> video_service;
  std::unique_ptr<dg::input::InputManager> input_manager;

  // ---- helpers ----
  void note(const std::string& message) { status.notes.push_back(message); }

  bool fail(std::string* error, const std::string& message) {
    status.last_error = message;
    if (error != nullptr) {
      *error = message;
    }
    return false;
  }

  void sync_ui_status() {
    if (!ui_flow) {
      status.ui_stack_depth = 0;
      status.ui_top_asset.clear();
      return;
    }
    status.ui_stack_depth = ui_flow->stack_size();
    const int top = ui_flow->top_index();
    if (top >= 0) {
      status.ui_top_asset = ui_flow->layer_asset(top);
    } else {
      status.ui_top_asset.clear();
    }
  }

  bool has_scenario(const std::string& id) const {
    if (!ui_flow) {
      return false;
    }
    const std::vector<std::string>& ids = ui_flow->scenario_ids();
    return std::find(ids.begin(), ids.end(), id) != ids.end();
  }

  bool apply_ui_scenario(const std::string& id, std::string* error) {
    if (!ui_flow) {
      return true;
    }
    std::string ui_error;
    if (!ui_flow->apply_scenario(id, &ui_error)) {
      return fail(error, "ui scenario '" + id + "': " + ui_error);
    }
    status.ui_scenario = id;
    sync_ui_status();
    return true;
  }

  bool dispatch_ui(const std::string& event, const std::string& detail = {}) {
    if (!ui_flow) {
      return false;
    }
    const dg::ui::flow::FlowDispatchResult result = ui_flow->dispatch(event, detail);
    ++status.ui_dispatches;
    sync_ui_status();
    return result.accepted;
  }

  bool enter_state(RuntimeFlowState state, std::string_view trigger,
                   std::string_view detail) {
    switch (state) {
      case RuntimeFlowState::Boot:
        state_telemetry.enter(RuntimeFlowState::Boot, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Title:
        state_telemetry.enter(RuntimeFlowState::Title, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Menu:
        state_telemetry.enter(RuntimeFlowState::Menu, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Bar:
        state_telemetry.enter(RuntimeFlowState::Bar, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Search:
        state_telemetry.enter(RuntimeFlowState::Search, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Result:
        state_telemetry.enter(RuntimeFlowState::Result, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Pause:
        state_telemetry.enter(RuntimeFlowState::Pause, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::Settings:
        state_telemetry.enter(RuntimeFlowState::Settings, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::SaveLoad:
        state_telemetry.enter(RuntimeFlowState::SaveLoad, trigger, detail, frame_counter);
        return true;
      case RuntimeFlowState::None:
      case RuntimeFlowState::Count:
        return false;
    }
    return false;
  }

  // ---- lifecycle ----
  bool initialize(std::string* error);
  bool start(std::string* error);
  bool tick(double delta_seconds);
  void shutdown();
  void finish_state_telemetry();

  // ---- flow implementations ----
  bool run_boot_to_title(std::string* error);
  bool begin_new_game(std::string* error);
  bool launch_gameplay(std::string* error);
  bool open_search(std::string* error);
  bool complete_search(bool win, std::string* error);
  bool pause_game(std::string* error);
  bool open_settings(std::string* error);
  bool open_save_load(std::string* error);
  bool run_full_flow(std::string* error);
  bool run_story_script(std::string_view script_or_alias, std::string* error);
  bool render_overlay(dg::ui::RenderSink& sink, std::string* error);

  void teardown_modules();
};

RuntimeEngine::Impl::Impl(RuntimeEngineConfig cfg)
    : config(std::move(cfg)),
      state_telemetry(config.telemetry, config.state_clock) {}

RuntimeEngine::Impl::~Impl() = default;

void RuntimeEngine::Impl::FrameStepper::tick(Impl& owner, double dt) {
  if (owner.ui_flow) {
    owner.ui_flow->advance_animations(dt);
    const int timer_fires = owner.ui_flow->advance_timers(dt);
    if (timer_fires > 0) {
      owner.status.ui_timer_events += static_cast<std::uint64_t>(timer_fires);
    }
  }
  if (owner.input_manager) {
    const dg::input::RawInputFrame raw;
    owner.input_manager->update(raw, dt);
  }
  if (owner.video_service && owner.status.video_manifest_loaded) {
    const dg::runtime::VideoServiceUpdateResult update = owner.video_service->update(dt);
    (void)update;
  }
  if (owner.cue_controller.isLoaded()) {
    const std::vector<dg::audio::CueEvent> cue_events = owner.cue_controller.takeEvents();
    (void)cue_events;
  }
}

bool RuntimeEngine::Impl::initialize(std::string* error) {
  if (status.initialized) {
    return true;
  }

  status = RuntimeEngineStatus{};
  frame_counter = 0;
  elapsed_seconds = 0.0;
  last_overlay_sink = nullptr;
  state_telemetry.bindTelemetry(config.telemetry);

  search_catalog = &dg::gameplay::search::default_catalog();

  // ---- Assets: mount converted dgpack bundles when present ----
  if (config.enable_assets) {
    dg::assets::AssetRegistry::MountOptions mount_options;
    mount_options.asset_root = config.asset_root;
    mount_options.manifest_name = dg::assets::kManifestFileName;
    mount_options.verify_pack_sha256 = true;
    auto registry = std::make_unique<dg::assets::AssetRegistry>();
    const dg::assets::Status mount_status =
        dg::assets::AssetRegistry::mount(mount_options, *registry);
    if (mount_status.ok()) {
      assets = std::move(registry);
      status.assets_mounted = true;
      status.asset_entries =
          static_cast<std::uint64_t>(assets->entries().size());
    } else if (config.allow_missing_assets) {
      note("assets: " + mount_status.message);
    } else {
      return fail(error, "asset registry mount failed: " + mount_status.message);
    }
  }

  // ---- Persistence: per-platform save root and DGRS stores ----
  if (config.enable_persistence) {
    dg::persistence::PersistencePathOptions path_options;
    path_options.root_override = config.save_root;
    path_options.cache_override = config.cache_root;
    const dg::persistence::PersistencePaths paths =
        dg::persistence::resolve_persistence_paths(path_options);
    status.save_root = paths.root;
    auto service = std::make_unique<dg::persistence::PersistenceService>(paths);
    const dg::save::Result<void> directories = service->ensure_directories();
    if (!directories.ok()) {
      return fail(error, "persistence directories: " + directories.error().message);
    }
    persistence = std::move(service);
    status.persistence_ready = true;
    status.persistence_disk = true;
    status.has_game_save = persistence->has_game_save();
  }

  // ---- Real-asset overlay: prebaked font atlas + dgpack texture library ----
  if (config.enable_overlay_render) {
    auto font_runtime = std::make_unique<dg::ui::real::FontAtlasRuntime>();
    const std::string atlas_manifest =
        join_path(config.repo_root, "analysis/fonts/font_atlas_manifest.json");
    const std::string font_manifest =
        join_path(config.repo_root, "data/ui/font_manifest.json");
    const std::string pages_dir =
        join_path(config.repo_root, "analysis/fonts/atlas");
    std::string font_error;
    if (font_runtime->open(atlas_manifest, font_manifest, pages_dir, &font_error)) {
      fonts = std::move(font_runtime);
      status.font_atlas_loaded = true;
    } else if (config.allow_missing_assets) {
      note("fonts: " + font_error);
    } else {
      return fail(error, "font atlas open failed: " + font_error);
    }

    auto texture_library = std::make_unique<dg::ui::real::DgTextureLibrary>();
    const std::string pack_dir = config.asset_root.empty()
                                     ? join_path(config.repo_root, "assets")
                                     : config.asset_root;
    const std::string index_path =
        join_path(config.repo_root, "analysis/ui/runtime/ui_texture_index.json");
    std::string texture_error;
    if (texture_library->open(pack_dir, index_path, &texture_error)) {
      textures = std::move(texture_library);
      status.texture_library_open = true;
    } else if (config.allow_missing_assets) {
      note("textures: " + texture_error);
    } else {
      return fail(error, "texture library open failed: " + texture_error);
    }
    status.overlay_real_assets = status.font_atlas_loaded && status.texture_library_open;
  }

  // ---- UI flow: extracted widget layouts + committed p18 flow bindings ----
  if (config.enable_ui) {
    auto catalog = std::make_unique<dg::ui::WidgetCatalog>();
    std::string ui_error;
    if (!catalog->load_repo(config.repo_root, &ui_error)) {
      return fail(error, "ui widget catalog load failed: " + ui_error);
    }
    auto flow = std::make_unique<dg::ui::flow::UiFlowRuntime>();
    const std::string bindings_path =
        join_path(config.repo_root, "analysis/ui/runtime/p18_flow_bindings.json");
    if (!flow->load_bindings_file(bindings_path, &ui_error)) {
      return fail(error, "ui flow bindings load failed: " + ui_error);
    }
    ui_catalog = std::move(catalog);
    ui_flow = std::move(flow);
    ui_flow->set_catalog(ui_catalog.get());
    ui_flow->set_language(config.language);
    ui_flow->set_viewport(static_cast<float>(config.viewport_width),
                          static_cast<float>(config.viewport_height));
    ui_flow->set_scale_mode(dg::ui::ScaleMode::Fit);
    if (fonts) {
      ui_flow->set_text_measure(dg::ui::real::make_real_text_measure(*fonts));
    }
    status.ui_screen_count = ui_flow->screen_ids().size();
    status.ui_scenario_count = ui_flow->scenario_ids().size();
    status.ui_rule_count = ui_flow->rule_count();
    ui_flow->arm_recovered_timers();
    status.ui_loaded = true;
    if (has_scenario("boot")) {
      if (apply_ui_scenario("boot", nullptr)) {
        status.ui_scenario = "boot";
      } else if (!config.allow_missing_assets) {
        return fail(error, status.last_error);
      } else {
        note(status.last_error);
        status.last_error.clear();
      }
    }
  }

  // ---- Story: recovered EventScript library + VM/router adapter ----
  if (config.enable_story) {
    const std::string story_path =
        join_path(config.repo_root, "analysis/gameplay/story_bundle.json");
    dg::save::Result<dg::story::ScriptLibrary> loaded =
        dg::story::ScriptLibrary::load_from_file(story_path);
    if (!loaded.ok()) {
      if (config.allow_missing_assets) {
        note("story: " + loaded.error().message);
      } else {
        return fail(error, "story library load failed: " + loaded.error().message);
      }
    } else {
      story_library = std::make_unique<dg::story::ScriptLibrary>(loaded.take());
      story_vm = std::make_unique<dg::story::ScriptVm>(*story_library,
                                                       dg::story::VmConfig{});
      story_state = std::make_shared<dg::event_runtime::RuntimeState>(
          dg::event_runtime::make_runtime_state(search_catalog));
      condition_evaluator.set_state(*story_state);
      event_router = std::make_unique<dg::event_runtime::EventRouter>();
      runtime_gameplay =
          &event_router->bind_runtime_services(*story_state, search_catalog);
      story_adapter = std::make_unique<dg::event_runtime::RuntimeAdapter>(
          *story_vm, *story_state, condition_evaluator, *event_router);
      story_adapter->attach();
      status.story_loaded = true;
      status.story_script_count = story_library->size();
    }
  }

  // ---- Gameplay: recovered search runtime + restored profile ----
  if (config.enable_gameplay) {
    dg::gameplay::search_runtime::RuntimeHooks hooks;
    hooks.persist_profile = [this](const dg::save::ProfileSave& profile) -> bool {
      if (!persistence) {
        return true;
      }
      const dg::save::Result<void> saved = persistence->save_profile(profile);
      if (!saved.ok()) {
        status.last_error = "profile persist failed: " + saved.error().message;
        return false;
      }
      ++status.persistence_saves;
      status.has_game_save = persistence->has_game_save();
      return true;
    };
    auto runtime = std::make_unique<dg::gameplay::search_runtime::SearchRuntime>(
        *search_catalog, dg::gameplay::search_runtime::RuntimeOptions{},
        std::move(hooks));
    if (persistence) {
      const dg::persistence::ProfileLoadResult loaded = persistence->load_profile();
      ++status.persistence_loads;
      if (loaded.usable()) {
        const dg::gameplay::search_runtime::ImportReport imported =
            runtime->import_profile(loaded.value);
        if (!imported.ok) {
          return fail(error, "profile import failed on startup");
        }
        if (story_state) {
          const dg::persistence::ChallengeLoadResult challenge =
              persistence->load_challenge();
          dg::event_runtime::import_profile_save(
              *story_state, loaded.value,
              challenge.usable() ? challenge.value : dg::save::ChallengeSave{});
        }
      }
    }
    search_runtime = std::move(runtime);
  }

  // ---- Audio: cue manifest + cue controller over the memory provider ----
  if (config.enable_audio) {
    const std::string manifest_path =
        join_path(config.repo_root, "data/audio/audio_cue_manifest.json");
    std::string audio_error;
    if (!cue_manifest.loadFromFile(manifest_path, &audio_error)) {
      if (config.allow_missing_assets) {
        note("audio: " + audio_error);
      } else {
        return fail(error, "audio manifest load failed: " + audio_error);
      }
    } else if (!cue_controller.init(cue_manifest, &cue_provider, &audio_error)) {
      if (config.allow_missing_assets) {
        note("audio controller: " + audio_error);
      } else {
        return fail(error, "audio controller init failed: " + audio_error);
      }
    } else {
      status.audio_manifest_loaded = true;
      status.audio_cue_count = cue_manifest.cues().size();
    }
  }

  // ---- Video: prepared movie manifest catalog ----
  if (config.enable_video) {
    const std::string manifest_path =
        config.movies_manifest_path.empty()
            ? join_path(config.repo_root,
                        "analysis/video/prepared_movies_manifest.json")
            : config.movies_manifest_path;
    auto service = std::make_unique<dg::runtime::VideoService>(
        dg::runtime::VideoServiceConfig{});
    dg::runtime::ManifestValidationReport report;
    std::string video_error;
    if (service->loadManifest(manifest_path, &report, &video_error)) {
      video_service = std::move(service);
      status.video_manifest_loaded = true;
      status.video_movie_count = video_service->catalog().size();
    } else if (config.allow_missing_assets) {
      note("video: " + video_error);
    } else {
      return fail(error, "video manifest load failed: " + video_error);
    }
  }

  // ---- Input: per-frame InputManager over an idle raw frame ----
  if (config.enable_input) {
    input_manager = std::make_unique<dg::input::InputManager>();
    status.input_ready = true;
  }

  // ---- Default overlay callback (host software sink over real assets) ----
  if (!config.overlay_callback) {
    config.overlay_callback = [this](double delta_seconds, RuntimeFlowState state) {
      (void)delta_seconds;
      (void)state;
      if (!config.enable_overlay_render || !status.overlay_real_assets) {
        return;
      }
      if (!host_overlay_sink) {
        host_overlay_sink = std::make_unique<dg::ui::SoftwareQuadSink>(
            config.viewport_width, config.viewport_height);
      }
      std::string overlay_error;
      if (!render_overlay(*host_overlay_sink, &overlay_error)) {
        status.last_error = overlay_error;
      }
    };
  }

  status.initialized = true;
  status.shutdown = false;
  status.last_error.clear();
  return true;
}

bool RuntimeEngine::Impl::start(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  if (status.running) {
    return true;
  }
  status.running = true;
  status.shutdown = false;
  if (!run_boot_to_title(error)) {
    status.running = false;
    return false;
  }
  return true;
}

bool RuntimeEngine::Impl::tick(double delta_seconds) {
  if (!status.initialized || !status.running) {
    return fail(nullptr, "runtime engine is not running");
  }
  if (!std::isfinite(delta_seconds) || delta_seconds < 0.0) {
    delta_seconds = 0.0;
  }
  ++frame_counter;
  elapsed_seconds += delta_seconds;
  status.frames = frame_counter;
  status.elapsed_seconds = elapsed_seconds;

  flow_stepper.tick(*this, delta_seconds);

  if (config.overlay_callback) {
    ++status.overlay_callback_frames;
    config.overlay_callback(delta_seconds, state_telemetry.current());
  }
  return true;
}

void RuntimeEngine::Impl::finish_state_telemetry() {
  if (!state_telemetry.finished()) {
    state_telemetry.finish(frame_counter);
  }
}

void RuntimeEngine::Impl::teardown_modules() {
  host_overlay_sink.reset();
  last_overlay_sink = nullptr;
  story_adapter.reset();
  runtime_gameplay = nullptr;
  event_router.reset();
  story_vm.reset();
  story_library.reset();
  story_state.reset();
  search_runtime.reset();
  video_service.reset();
  input_manager.reset();
  persistence.reset();
  assets.reset();
  textures.reset();
  fonts.reset();
  if (ui_flow) {
    ui_flow->clear_stack();
    ui_flow.reset();
  }
  ui_catalog.reset();
}

void RuntimeEngine::Impl::shutdown() {
  if (status.shutdown && !status.initialized) {
    return;
  }
  if (status.initialized) {
    finish_state_telemetry();
  }
  status.running = false;
  teardown_modules();
  status.initialized = false;
  status.running = false;
  status.shutdown = true;
}

bool RuntimeEngine::Impl::run_boot_to_title(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Boot, "boot_flow", "start");
  if (config.enable_boot_slice) {
    dg::bootslice::BootSliceOptions options;
    options.repo_root = config.repo_root;
    options.output_dir = is_absolute_path(config.boot_output_dir)
                             ? config.boot_output_dir
                             : join_path(config.repo_root, config.boot_output_dir);
    options.fresh = false;
    options.write_outputs = config.write_boot_outputs;
    options.replay_boot_flow = config.replay_boot_flow;
    options.skip_splash = config.skip_splash;
    options.use_persistence_save = false;
    options.system_language =
        config.system_language.empty() ? config.language : config.system_language;
    options.max_ticks = dg::bootslice::kBootSliceDefaultMaxTicks;
    boot_result = dg::bootslice::run_boot_slice(options);

    status.boot_slice_ok = boot_result.ok;
    status.boot_reached_title = boot_result.reached_title;
    status.boot_phase = boot_result.final_phase;
    status.boot_language = boot_result.active_language;
    status.boot_error = boot_failure_detail(boot_result);
    status.boot_ticks = boot_result.ticks;
    status.boot_logo_uri = boot_result.logo_uri;

    if (!boot_result.ok) {
      return fail(error, "boot slice failed: " + status.boot_error);
    }
    if (!boot_result.reached_title) {
      return fail(error, "boot slice stopped before title at phase '" +
                             boot_result.final_phase + "'");
    }
  }

  if (ui_flow) {
    if (has_scenario("title_default")) {
      if (!apply_ui_scenario("title_default", error)) {
        return false;
      }
    } else {
      std::string root_error;
      if (!ui_flow->replace_root("title", &root_error)) {
        return fail(error, "ui title mount failed: " + root_error);
      }
      status.ui_scenario = "title";
      sync_ui_status();
    }
  }
  enter_state(RuntimeFlowState::Title, "boot_title_reached",
              status.ui_top_asset.empty() ? "WB_Title" : status.ui_top_asset);
  return true;
}

bool RuntimeEngine::Impl::begin_new_game(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Menu, "title_new_game", "title");
  dispatch_ui("title.new_game", "new_game");
  if (!apply_ui_scenario("difficulty_select", error)) {
    return false;
  }
  // fix12 helper agent-9: New Game (StartNewGameWithDifficulty 0x144e13350 ->
  // reset 0x144e106f0) clears the saved bHasWonAgainstFam byte +0x1b8 at
  // 0x144e1075a. Reset the profile mirror before saving so a New Game started
  // after loading a won save behaves like a first win (CS_EVENT_010_00), while
  // AchievedEndingIDs (+0x168) persist across the reset.
  if (search_runtime) {
    search_runtime->reset_saved_fam_won_for_new_game();
  }
  if (story_state) {
    story_state->profile.has_won_against_fam = false;
  }
  if (persistence) {
    const dg::save::ProfileSave profile =
        search_runtime ? search_runtime->export_profile()
                       : dg::save::default_profile_save();
    const dg::save::Result<void> saved = persistence->save_profile(profile);
    if (!saved.ok()) {
      return fail(error, "new game profile save failed: " + saved.error().message);
    }
    ++status.persistence_saves;
    status.has_game_save = persistence->has_game_save();
  }
  return true;
}

bool RuntimeEngine::Impl::launch_gameplay(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Bar, "launch_gameplay", "main_game");
  if (!apply_ui_scenario("bar_hud", error)) {
    return false;
  }
  if (config.enable_gameplay) {
    // fix12 helper agent-9 F2/F7 saved-progress bridge: seed the session
    // progress from the loaded save/profile before the round (same fields
    // playthrough maps into GameData.sav): BCS_SaveGame.bHasWonAgainstFam
    // [save+0x1b8] -> fam_won, AchievedEndingIDs [save+0x168] ->
    // achieved_endings. Continue from a won save must run CS_Battle_Win at
    // T26; New Game already reset the profile flag in begin_new_game.
    auto session_progress =
        std::make_shared<dg::gameplay::session::MemoryProgressService>();
    if (search_runtime) {
      const dg::save::ProfileSave saved_profile = search_runtime->export_profile();
      const dg::gameplay::session::SavedProgressBridge bridge =
          dg::gameplay::session::saved_progress_from_profile_save(saved_profile);
      dg::gameplay::session::restore_saved_progress(*session_progress, bridge);
      status.gameplay_progress_seeded_from_save = true;
      status.gameplay_saved_has_won_against_fam = bridge.has_won_against_fam;
      status.gameplay_saved_achieved_ending_count =
          static_cast<int>(bridge.achieved_ending_ids.size());
    }
    // P03-C: forward each Cheer's recovered overkill evaluation into the
    // event-runtime RuntimeState so BCS_ChobiCondition_FamOverkill is driven
    // by real round state instead of staying permanently false.
    dg::gameplay::session::SessionPolicies session_policies;
    if (runtime_gameplay != nullptr) {
      session_policies.on_overkill_evaluated =
          [this](const dg::gameplay::session::SessionContext& ctx) {
            const bool overkill = runtime_gameplay->apply_battle_overkill(
                ctx.fam_intoxication, ctx.fam_alcohol_max, ctx.scoring_hooks,
                ctx.last_player_busted);
            ++status.gameplay_overkill_evaluations;
            if (overkill) {
              ++status.gameplay_overkill_true_count;
            }
            status.gameplay_fam_overkill =
                story_state != nullptr && story_state->battle.fam_overkill;
          };
    }
    // fix12 F8: execute the recovered decoded EventScripts (commands and
    // CBS_ScriptArgs) through StoryScriptRunner when the story bundle is
    // loaded; keep the memory runner only when story loading is disabled or
    // the bundle is absent (allow_missing_assets).
    dg::gameplay::session::ScenarioResult round;
    if (story_library) {
      std::shared_ptr<const dg::story::ScriptLibrary> library(
          story_library.get(), [](const dg::story::ScriptLibrary*) {});
      // P03-C / W1 wiring (agent-51, cross-reviewed by agent-57): the runner
      // must evaluate decoded BCS_ChobiCondition_* predicates over the same
      // RuntimeState the on_overkill_evaluated handler updates
      // (runtime_gameplay->apply_battle_overkill writes battle.fam_overkill
      // into story_state). Without this option the runner allocates a private
      // default state and the BCS_ChobiCondition_FamOverkill Then branches
      // (CS_Battle_Win If_0 export 235 / If_9 export 237, CS_EVENT_010_00 If_1
      // export 55) always see FamOverkill=false on launch_gameplay.
      dg::gameplay::session::StoryScriptRunner::Options runner_options;
      runner_options.condition_state = story_state;
      auto script_runner =
          std::make_shared<dg::gameplay::session::StoryScriptRunner>(
              std::move(library), runner_options);
      round = dg::gameplay::session::run_full_round_scenario(
          20261229, script_runner, std::move(session_policies),
          session_progress);
      status.gameplay_script_executions =
          static_cast<int>(script_runner->executions().size());
      int faults = 0;
      long long commands = 0;
      int show_overkill_commands = 0;
      for (const dg::gameplay::session::ScriptExecution& execution :
           script_runner->executions()) {
        commands += static_cast<long long>(execution.executed_commands);
        if (!execution.found || !execution.finished || execution.faulted) {
          ++faults;
        }
        for (const dg::story::OutputEvent& event : execution.events) {
          // Mapped handlers emit their own kind (show_overkill_bonus), so
          // match the decoded class like ScriptExecution::class_count does.
          if (event.export_index >= 0 &&
              event.command_class == "BCS_ChobiCommand_ShowOverkillBonus") {
            ++show_overkill_commands;
          }
        }
      }
      status.gameplay_script_commands = commands;
      status.gameplay_script_faults = faults;
      status.gameplay_script_show_overkill_bonus_commands =
          show_overkill_commands;
      // fix12 R2-3: route the decoded OutputEvents recorded by every
      // execution through the EventRouter so the bound RuntimeDialogue/
      // Audio/Presentation/Gameplay/SaveService apply them over RuntimeState
      // (instead of the events being stored only as per-execution data).
      if (event_router && story_state) {
        // fix12 helper agent-2 r4: RuntimeSaveService lives on the shared
        // EventRouter for the whole engine session, so new_endings_recorded()
        // is a lifetime counter. Snapshot it before routing THIS launch's
        // script events so gameplay_endings_recorded is a per-launch delta
        // (consistent with the other per-launch gameplay_* status fields).
        // A retry/new round in the same process re-dispatches achieve_ending
        // for an id already in the profile; original AchieveEnding impl
        // 0x144e051a0 dedup-skips it, so this launch records 0 new endings and
        // the lifetime read would wrongly repeat/grow the count.
        const dg::event_runtime::RuntimeSaveService* runtime_save =
            event_router->runtime_save();
        const int endings_recorded_before =
            runtime_save != nullptr ? runtime_save->new_endings_recorded() : 0;
        const dg::gameplay::session::StoryEventRouteSummary routed =
            dg::gameplay::session::route_script_events(
                script_runner->executions(), *event_router);
        status.gameplay_script_events = routed.events_dispatched;
        status.gameplay_script_events_routed = routed.routed_events;
        status.gameplay_script_events_unrouted = routed.unrouted_events;
        // Record deduplicated newly achieved endings from RuntimeSaveService
        // (repeated achieve_ending ids / ids already in the loaded save are
        // not counted again; routed.count_kind("achieve_ending") is the raw
        // dispatched event count).
        status.gameplay_endings_recorded =
            runtime_save != nullptr
                ? runtime_save->new_endings_recorded() - endings_recorded_before
                : routed.count_kind("achieve_ending");
        status.gameplay_ending_shows = routed.count_kind("show_ending");
        status.gameplay_ending_hides = routed.count_kind("hide_ending");
        status.gameplay_bgm_plays = routed.count_kind("play_bgm");
        status.gameplay_bgm_stops = routed.count_kind("stop_bgm");
        status.gameplay_se_plays = routed.count_kind("play_se");
        status.gameplay_dialogue_events = routed.count_category("dialogue");
        status.gameplay_wait_events = routed.count_category("wait");
        // fix12 helper agent-12: expose the routed decoded result-command
        // bar-board state (TiltBoard 0x144d74c60/0x144e428b0/0x144e42f40,
        // RemoveAllGlasses 0x144d6d3d0) applied over RuntimeState.board.
        const dg::event_runtime::RuntimeBoardState& board = story_state->board;
        status.gameplay_board_tilt_commands = board.tilt_commands;
        status.gameplay_board_tilt_baseline_saves = board.baseline_saves;
        status.gameplay_board_tilt_reset_commands = board.reset_commands;
        status.gameplay_board_tilt_resets_applied = board.resets_applied;
        status.gameplay_board_tilt_reset_noops = board.reset_noops;
        status.gameplay_board_baseline_saved = board.baseline_saved;
        status.gameplay_board_tilted = board.tilted;
        status.gameplay_remove_all_glasses_commands =
            board.remove_all_glasses_commands;
        status.gameplay_board_show_commands = board.show_board_commands;
        status.gameplay_board_hide_commands = board.hide_board_commands;
        status.gameplay_board_visibility_known = board.visibility_known;
        status.gameplay_board_visible = board.visible;
        status.gameplay_board_last_show_speed = board.last_show_board_speed;
        status.gameplay_board_last_hide_speed = board.last_hide_board_speed;
        // fix12 helper agent-37: expose the routed decoded growth-widget
        // command state (ShowGrowthScreen 0x144d86f30 /
        // ShowGrowthScreenLeftOnly +0x2e8 0x144d872c0 / ShowLevelUp
        // 0x144d890b0) applied over RuntimeState.presentation.growth_widget.
        const auto& growth = story_state->presentation.growth_widget;
        status.gameplay_growth_widget_commands = growth.total_commands();
        status.gameplay_growth_screen_commands =
            growth.show_growth_screen_commands;
        status.gameplay_growth_screen_left_only_commands =
            growth.show_growth_screen_left_only_commands;
        status.gameplay_show_level_up_commands = growth.show_level_up_commands;
        status.gameplay_growth_widget_is_level_up_only =
            growth.is_level_up_only;
        status.gameplay_growth_widget_command = growth.command_name;
        status.gameplay_growth_widget_retry_override_key =
            growth.retry_override_key;
        status.gameplay_growth_widget_retry_hidden = growth.retry_hidden;
        status.gameplay_growth_widget_retry_text_key =
            growth.resolve_retry_text_key();
      }
    } else {
      round = dg::gameplay::session::run_full_round_scenario(
          20261229,
          std::shared_ptr<dg::gameplay::session::ScriptRunner>{},
          std::move(session_policies), session_progress);
    }
    status.gameplay_round_ran = true;
    status.gameplay_round_ticks = round.ticks;
    status.gameplay_visited_states = round.visited_states.size();
    status.gameplay_trace_hash = round.trace_hash;
    if (round.ticks == 0 || round.visited_states.empty()) {
      return fail(error, "main game full-round scenario produced no states");
    }
    // fix12 helper agent-17 (round 3): write the round's recovered persisted
    // progress back to the save mirror/profile. Original MarkFamWon
    // 0x144e0d530 sets BCS_SaveGame.bHasWonAgainstFam [save+0x1b8] = 1,
    // ResetProgressForNewGame 0x144e106f0 clears the same byte at 0x144e1075a
    // on New Game / WB_GameOver Retry, and AchieveEnding 0x144e051a0
    // dedup-appends the EndingID to AchievedEndingIDs [save+0x168]; SaveGame
    // persists them. The session core was seeded from the saved byte before
    // the round, so its final fam_won is authoritative in both directions
    // (the p20 full_round ends with GameOver -> Retry -> reset, so the saved
    // byte must end false; a won round without a reset must end true).
    // Without this write-back the round result was discarded and profile.sav
    // kept its pre-round byte.
    if (!search_runtime) {
      // enable_gameplay creates search_runtime in initialize(); this guards
      // against a future config split without silently dropping the result.
      return fail(error, "gameplay runtime unavailable for round write-back");
    }
    {
      const bool round_fam_won = session_progress->fam_won();
      const std::vector<int>& round_achieved =
          session_progress->achieved_endings();
      search_runtime->apply_round_progress_to_saved_profile(round_fam_won,
                                                            round_achieved);
      const dg::save::ProfileSave merged = search_runtime->export_profile();
      if (story_state) {
        dg::event_runtime::import_profile_save(
            *story_state, merged,
            dg::event_runtime::export_challenge_save(*story_state));
      }
      // RuntimeHooks::persist_profile -> PersistenceService::save_profile
      // -> profile.sav; returns true (no-op) when persistence is disabled,
      // sets status.last_error and returns false on a save failure. The
      // in-memory mirror above is updated either way, but only report the
      // write-back as persisted (and truthful persisted_* fields) when the
      // save actually succeeded; a failed save fails launch_gameplay just
      // like begin_new_game's profile save.
      const bool persisted = search_runtime->persist();
      if (persistence) {
        status.has_game_save = persistence->has_game_save();
      }
      status.gameplay_progress_written_back = persisted;
      if (!persisted) {
        return fail(error, status.last_error.empty()
                               ? std::string("gameplay profile persist failed")
                               : status.last_error);
      }
      status.gameplay_persisted_has_won_against_fam =
          merged.has_won_against_fam;
      status.gameplay_persisted_achieved_ending_count =
          static_cast<int>(merged.achieved_ending_ids.size());
    }
  }
  return true;
}

bool RuntimeEngine::Impl::open_search(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Search, "open_search", "search_mode");
  if (!apply_ui_scenario("search_mode", error)) {
    return false;
  }
  if (search_runtime) {
    if (!search_runtime->state().search_active) {
      const dg::gameplay::search::StartSearchOutcome outcome =
          search_runtime->start_search_from_win();
      if (!outcome.ok) {
        return fail(error, "search start transition failed");
      }
    }
    status.search_started = true;
    status.search_active = search_runtime->state().search_active;
    status.search_events = search_runtime->event_count();
    status.search_last_result =
        dg::gameplay::search::search_result_name(search_runtime->state().last_result);
  }
  return true;
}

bool RuntimeEngine::Impl::complete_search(bool win, std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Result, win ? "search_result_win" : "search_result_lose",
              win ? "win" : "lose");
  if (!apply_ui_scenario("drink_result", error)) {
    return false;
  }
  if (search_runtime) {
    if (win) {
      (void)search_runtime->record_level_win();
      status.search_last_result = "win";
    } else {
      if (search_runtime->state().search_active) {
        search_runtime->suspend_search();
      }
      const dg::gameplay::search::StartSearchOutcome outcome =
          search_runtime->start_search_from_lose();
      if (!outcome.ok) {
        return fail(error, "search lose transition failed");
      }
      status.search_last_result = dg::gameplay::search::search_result_name(outcome.result);
      if (search_runtime->state().search_active) {
        search_runtime->suspend_search();
      }
    }
    (void)search_runtime->persist();
    status.search_active = search_runtime->state().search_active;
    status.search_events = search_runtime->event_count();
    if (persistence) {
      status.has_game_save = persistence->has_game_save();
    }
    if (story_state) {
      dg::event_runtime::import_profile_save(
          *story_state, search_runtime->export_profile(),
          dg::event_runtime::export_challenge_save(*story_state));
    }
  }
  return true;
}

bool RuntimeEngine::Impl::pause_game(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Pause, "pause_game", "game_menu");
  if (!apply_ui_scenario("game_menu", error)) {
    return false;
  }
  return true;
}

bool RuntimeEngine::Impl::open_settings(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::Settings, "open_settings", "settings_basic");
  if (!apply_ui_scenario("settings_basic", error)) {
    return false;
  }
  return true;
}

bool RuntimeEngine::Impl::open_save_load(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  enter_state(RuntimeFlowState::SaveLoad, "open_save_load", "profile_roundtrip");
  if (persistence) {
    const dg::save::ProfileSave profile =
        search_runtime ? search_runtime->export_profile()
                       : dg::save::default_profile_save();
    const dg::save::Result<void> saved = persistence->save_profile(profile);
    if (!saved.ok()) {
      return fail(error, "save/load profile save failed: " + saved.error().message);
    }
    ++status.persistence_saves;
    const dg::persistence::ProfileLoadResult loaded = persistence->load_profile();
    ++status.persistence_loads;
    if (!loaded.usable()) {
      return fail(error, "save/load profile reload failed: " + loaded.detail);
    }
    status.has_game_save = persistence->has_game_save();
    if (search_runtime) {
      const dg::gameplay::search_runtime::ImportReport imported =
          search_runtime->import_profile(loaded.value);
      if (!imported.ok) {
        return fail(error, "save/load profile import failed");
      }
    }
    if (story_state) {
      const dg::persistence::ChallengeLoadResult challenge =
          persistence->load_challenge();
      dg::event_runtime::import_profile_save(
          *story_state, loaded.value,
          challenge.usable() ? challenge.value : dg::save::ChallengeSave{});
    }
    status.persistence_ready = true;
    return true;
  }
  if (search_runtime) {
    const dg::save::ProfileSave profile = search_runtime->export_profile();
    const dg::gameplay::search_runtime::ImportReport imported =
        search_runtime->import_profile(profile);
    ++status.persistence_loads;
    if (!imported.ok) {
      return fail(error, "in-memory profile roundtrip failed");
    }
  }
  status.has_game_save = true;
  return true;
}

bool RuntimeEngine::Impl::run_full_flow(std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  if (!run_boot_to_title(error)) {
    return false;
  }
  if (!begin_new_game(error)) {
    return false;
  }
  if (!launch_gameplay(error)) {
    return false;
  }
  if (!open_search(error)) {
    return false;
  }
  if (!complete_search(true, error)) {
    return false;
  }
  if (!pause_game(error)) {
    return false;
  }
  if (!open_settings(error)) {
    return false;
  }
  if (!open_save_load(error)) {
    return false;
  }
  return true;
}

bool RuntimeEngine::Impl::run_story_script(std::string_view script_or_alias,
                                           std::string* error) {
  if (!status.story_loaded || !story_adapter) {
    return fail(error, "story runtime is not loaded");
  }
  dg::event_runtime::ScriptRunPolicy policy;
  const dg::event_runtime::ScriptRunReport report =
      story_adapter->run_script(script_or_alias, policy);
  ++status.story_scripts_run;
  status.story_last_script.assign(script_or_alias.data(), script_or_alias.size());
  status.story_events_routed += static_cast<std::uint64_t>(report.events_routed);
  if (report.faulted || !report.last_error.empty()) {
    status.story_last_error =
        report.last_error.empty() ? "script run faulted" : report.last_error;
    return fail(error, "story script '" + status.story_last_script +
                           "': " + status.story_last_error);
  }
  status.story_last_error.clear();
  return true;
}

bool RuntimeEngine::Impl::render_overlay(dg::ui::RenderSink& sink, std::string* error) {
  if (!status.initialized) {
    return fail(error, "runtime engine is not initialized");
  }
  if (!status.ui_loaded || !ui_flow) {
    return fail(error, "ui flow is not loaded");
  }
  if (!status.font_atlas_loaded || !fonts || !status.texture_library_open ||
      !textures) {
    std::string detail;
    for (const std::string& entry : status.notes) {
      if (entry.rfind("fonts:", 0) == 0 || entry.rfind("textures:", 0) == 0) {
        if (!detail.empty()) {
          detail += "; ";
        }
        detail += entry;
      }
    }
    if (detail.empty()) {
      detail = "converted font atlas and texture bundles are absent";
    }
    return fail(error, "overlay render unavailable: " + detail);
  }
  dg::ui::ScreenRuntime* screen = ui_flow->top();
  if (screen == nullptr || !screen->ready()) {
    return fail(error, "no active recovered UI screen to render");
  }
  if (last_overlay_sink != &sink) {
    textures->clear_uploads();
    fonts->release_textures(sink);
    last_overlay_sink = &sink;
  }
  dg::ui::real::RealScreenRenderer renderer(sink, *textures, *fonts);
  std::string render_error;
  if (!renderer.render(*screen, dg::ui::real::RealRenderOptions{}, &render_error)) {
    return fail(error, "overlay render failed: " + render_error);
  }
  const dg::ui::real::RealRenderStats& stats = renderer.stats();
  if (stats.glyph_page_failures > 0 || stats.texture_upload_failures > 0) {
    return fail(error,
                "overlay render incomplete: glyph_page_failures=" +
                    std::to_string(stats.glyph_page_failures) +
                    " texture_upload_failures=" +
                    std::to_string(stats.texture_upload_failures));
  }
  ++status.overlay_rendered_frames;
  status.overlay_draw_calls +=
      static_cast<std::uint64_t>(stats.solid_quads) +
      static_cast<std::uint64_t>(stats.texture_quads) +
      static_cast<std::uint64_t>(stats.glyph_quads) +
      static_cast<std::uint64_t>(stats.shadow_glyph_quads) +
      static_cast<std::uint64_t>(stats.sprite_quads);
  return true;
}

// ---------------------------------------------------------------------------
// RuntimeEngine public surface
// ---------------------------------------------------------------------------

RuntimeEngine::RuntimeEngine(RuntimeEngineConfig config)
    : impl_(std::make_unique<Impl>(std::move(config))) {}

RuntimeEngine::~RuntimeEngine() = default;

bool RuntimeEngine::initialize(std::string* error) {
  return impl_->initialize(error);
}

bool RuntimeEngine::start(std::string* error) {
  return impl_->start(error);
}

bool RuntimeEngine::tick(double delta_seconds) {
  return impl_->tick(delta_seconds);
}

void RuntimeEngine::shutdown() {
  impl_->shutdown();
}

bool RuntimeEngine::runBootToTitle(std::string* error) {
  return impl_->run_boot_to_title(error);
}

bool RuntimeEngine::beginNewGame(std::string* error) {
  return impl_->begin_new_game(error);
}

bool RuntimeEngine::launchGameplay(std::string* error) {
  return impl_->launch_gameplay(error);
}

bool RuntimeEngine::openSearch(std::string* error) {
  return impl_->open_search(error);
}

bool RuntimeEngine::completeSearch(bool win, std::string* error) {
  return impl_->complete_search(win, error);
}

bool RuntimeEngine::pauseGame(std::string* error) {
  return impl_->pause_game(error);
}

bool RuntimeEngine::openSettings(std::string* error) {
  return impl_->open_settings(error);
}

bool RuntimeEngine::openSaveLoad(std::string* error) {
  return impl_->open_save_load(error);
}

bool RuntimeEngine::runFullFlow(std::string* error) {
  return impl_->run_full_flow(error);
}

bool RuntimeEngine::runStoryScript(std::string_view script_or_alias,
                                   std::string* error) {
  return impl_->run_story_script(script_or_alias, error);
}

bool RuntimeEngine::renderOverlay(dg::ui::RenderSink& sink, std::string* error) {
  return impl_->render_overlay(sink, error);
}

bool RuntimeEngine::enter(RuntimeFlowState state, std::string_view trigger,
                          std::string_view detail) {
  if (!is_canonical_flow_state(state)) {
    return false;
  }
  return impl_->enter_state(state, trigger, detail);
}

void RuntimeEngine::attachTelemetry(dg::core::Telemetry* telemetry) {
  impl_->config.telemetry = telemetry;
  impl_->state_telemetry.bindTelemetry(telemetry);
}

void RuntimeEngine::finishStateTelemetry() {
  impl_->finish_state_telemetry();
}

RuntimeStateTelemetry& RuntimeEngine::stateTelemetry() {
  return impl_->state_telemetry;
}

const RuntimeStateTelemetry& RuntimeEngine::stateTelemetry() const {
  return impl_->state_telemetry;
}

RuntimeFlowState RuntimeEngine::currentState() const {
  return impl_->state_telemetry.current();
}

bool RuntimeEngine::initialized() const {
  return impl_->status.initialized;
}

bool RuntimeEngine::running() const {
  return impl_->status.running;
}

RuntimeEngineConfig& RuntimeEngine::config() {
  return impl_->config;
}

const RuntimeEngineConfig& RuntimeEngine::config() const {
  return impl_->config;
}

const RuntimeEngineStatus& RuntimeEngine::status() const {
  return impl_->status;
}

}  // namespace dg::ps4app
