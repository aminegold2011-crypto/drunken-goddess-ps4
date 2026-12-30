#include "runtime/runtime_app.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "core/app_telemetry.h"
#include "core/log.h"
#include "core/selftest.h"
#include "core/state_machine.h"
#include "core/version.h"
#include "dg/persistence/boot_adapter.hpp"
#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/replay/shell_adapter.hpp"
#include "gameplay/bar_rules.h"
#include "gameplay/boot_sequence.h"
#include "input/input_manager.hpp"
#include "input/raw_input.hpp"
#include "input/scripted_backend.hpp"
#include "loc_ui/loc_ui_boot.h"
#include "loc_ui/loc_ui_runtime.h"
#include "render/renderer.h"
#include "runtime/app_assets.h"
#include "runtime/app_audio.h"
#include "runtime/app_options.h"
#include "runtime/app_scene.h"
#include "runtime/app_window.h"
#include "runtime/input_script.h"
#include "runtime/parity_trace.h"
#include "runtime/sha256.h"
#include "runtime/video_service.h"

namespace dg::app {
namespace {

std::string pad_number(std::uint64_t value, int width) {
  std::string text = std::to_string(value);
  if (static_cast<int>(text.size()) < width) {
    text.insert(0, static_cast<std::size_t>(width) - text.size(), '0');
  }
  return text;
}

std::string format_double(double value, int precision) {
  std::ostringstream os;
  os << std::fixed << std::setprecision(precision) << value;
  return os.str();
}

std::string join_names(const std::vector<std::string>& names) {
  if (names.empty()) {
    return "-";
  }
  std::string out;
  for (std::size_t i = 0; i < names.size(); ++i) {
    if (i != 0) {
      out.push_back(',');
    }
    out += names[i];
  }
  return out;
}

std::string token_value(const std::string& value, const char* fallback = "-") {
  if (value.empty()) {
    return fallback;
  }
  std::string out;
  out.reserve(value.size());
  for (char c : value) {
    const unsigned char uc = static_cast<unsigned char>(c);
    if (uc <= 0x20 || uc == 0x7f || c == '=') {
      out.push_back('_');
    } else {
      out.push_back(c);
    }
  }
  return out;
}

std::string single_line(std::string text, std::size_t max_len = 0) {
  for (char& c : text) {
    if (c == '\r' || c == '\n' || c == '\t') {
      c = ' ';
    }
  }
  if (max_len > 0 && text.size() > max_len) {
    text.resize(max_len);
  }
  if (text.empty()) {
    return "-";
  }
  return text;
}

std::string first_line(const std::string& text) {
  const std::size_t end = text.find('\n');
  std::string line = end == std::string::npos ? text : text.substr(0, end);
  if (!line.empty() && line.back() == '\r') {
    line.pop_back();
  }
  return line;
}

bool is_app_state(const std::string& name) {
  return name == "gameplay" || name == "pause" || name == "settings";
}

struct CardSpec {
  dg::render::Color accent{150, 150, 170, 255};
  std::string title;
  std::string line1;
  std::string line2;
  float progress = -1.0f;
};

float clamped_progress(double elapsed, double total) {
  if (!(total > 0.0)) {
    return -1.0f;
  }
  const double ratio = elapsed / total;
  if (!(ratio > 0.0)) {
    return 0.0f;
  }
  if (ratio >= 1.0) {
    return 1.0f;
  }
  return static_cast<float>(ratio);
}

CardSpec card_for_state(const std::string& top_name,
                        const dg::gameplay::boot::BootContext* ctx) {
  CardSpec card;
  const std::string lang = ctx != nullptr && !ctx->active_language_code.empty()
                               ? ctx->active_language_code
                               : "-";
  if (top_name == "gameplay") {
    card.accent = dg::render::Color(110, 230, 140, 255);
    return card;
  }
  if (top_name == "pause") {
    card.accent = dg::render::Color(255, 200, 90, 255);
    return card;
  }
  if (top_name == "settings") {
    card.accent = dg::render::Color(150, 200, 255, 255);
    return card;
  }
  if (top_name.empty()) {
    card.accent = dg::render::Color(90, 90, 100, 255);
    card.title = "STOPPED";
    card.line1 = "STACK EMPTY";
    card.line2 = "-";
    return card;
  }
  if (ctx == nullptr) {
    card.accent = dg::render::Color(150, 150, 170, 255);
    card.title = top_name;
    card.line1 = "HOST RUNTIME";
    card.line2 = "NO BOOT CONTEXT";
    return card;
  }
  if (top_name == "title") {
    card.accent = dg::render::Color(255, 200, 90, 255);
    card.title = "DRUNKEN GODDESS REFLUX";
    std::string action = dg::gameplay::boot::title_action_name(
        ctx->title_selected_action);
    std::string line = "> " + action;
    if (!ctx->title_continue_enabled) {
      line += "  CONTINUE UNAVAILABLE";
    }
    card.line1 = line;
    card.line2 = "LANG " + lang;
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kBootChecks)) {
    card.accent = dg::render::Color(150, 150, 170, 255);
    card.title = "BOOT CHECKS";
    card.line1 = "CHECKING SYSTEM";
    card.line2 = "LANG " + lang;
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kSplash)) {
    card.accent = dg::render::Color(150, 150, 170, 255);
    card.title = "SPLASH";
    card.line1 = "STARTUP";
    card.line2 = "LANG " + lang;
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kLoading)) {
    card.accent = dg::render::Color(110, 200, 160, 255);
    card.title = "LOADING";
    card.line1 = "ASSETS " + std::to_string(ctx->assets_loaded) + "/" +
                 std::to_string(ctx->assets_total);
    card.line2 = "LANG " + lang;
    if (ctx->assets_total > 0) {
      card.progress = static_cast<float>(ctx->assets_loaded) /
                      static_cast<float>(ctx->assets_total);
    }
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kNotice)) {
    card.accent = dg::render::Color(90, 200, 255, 255);
    card.title = "NOTICE";
    const std::string notice_line = first_line(ctx->notice_text);
    card.line1 = notice_line.empty() ? "BOOT NOTICE" : notice_line;
    card.line2 = "LANG " + lang;
    card.progress = clamped_progress(ctx->phase_elapsed,
                                     ctx->config.timing.hold_seconds);
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kLogo)) {
    card.accent = dg::render::Color(200, 120, 255, 255);
    card.title = "BOOT LOGO";
    card.line1 = std::string("VARIANT ") +
                 dg::gameplay::boot::logo_variant_name(ctx->logo_variant);
    card.line2 = "LANG " + lang;
    card.progress = clamped_progress(ctx->phase_elapsed,
                                     ctx->config.timing.logo_fallback_duration_seconds);
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kLanguageSelect)) {
    card.accent = dg::render::Color(255, 170, 90, 255);
    card.title = "SELECT LANGUAGE";
    std::string code = "-";
    if (ctx->selected_language_index >= 0 &&
        static_cast<std::size_t>(ctx->selected_language_index) <
            ctx->config.languages.size()) {
      code = std::string(ctx->config.languages[static_cast<std::size_t>(
          ctx->selected_language_index)]
                             .code);
    }
    card.line1 = "> " + code;
    card.line2 = "ENTER CONFIRM";
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kError)) {
    card.accent = dg::render::Color(255, 90, 90, 255);
    card.title = "BOOT ERROR";
    card.line1 = dg::gameplay::boot::boot_error_code_name(ctx->error.code);
    card.line2 = single_line(ctx->error.detail, 72);
    return card;
  }
  card.accent = dg::render::Color(150, 150, 170, 255);
  card.title = top_name;
  card.line1 = "HOST RUNTIME";
  card.line2 = "LANG " + lang;
  return card;
}

dg::render::Color clear_color_for(const dg::render::Color& accent) {
  return dg::render::Color(
      static_cast<std::uint8_t>(6 + accent.r / 12),
      static_cast<std::uint8_t>(8 + accent.g / 12),
      static_cast<std::uint8_t>(12 + accent.b / 12), 255);
}

std::string normalize_newlines(const std::string& text) {
  std::string out;
  out.reserve(text.size());
  for (std::size_t i = 0; i < text.size(); ++i) {
    char c = text[i];
    if (c == '\r') {
      if (i + 1 < text.size() && text[i + 1] == '\n') {
        continue;
      }
      c = '\n';
    }
    out.push_back(c);
  }
  while (!out.empty() && (out.back() == '\n' || out.back() == ' ')) {
    if (out.back() == '\n') {
      out.pop_back();
    } else {
      // Preserve trailing spaces inside values; only trim trailing newlines.
      break;
    }
  }
  return out;
}

std::vector<std::string> split_lines(const std::string& normalized) {
  std::vector<std::string> lines;
  std::size_t start = 0;
  while (start <= normalized.size()) {
    if (start == normalized.size()) {
      break;
    }
    const std::size_t end = normalized.find('\n', start);
    if (end == std::string::npos) {
      lines.push_back(normalized.substr(start));
      break;
    }
    lines.push_back(normalized.substr(start, end - start));
    start = end + 1;
  }
  return lines;
}

bool write_text_file(const std::string& path, const std::string& text,
                     std::string* error) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    if (error != nullptr) {
      *error = "cannot open '" + path + "' for writing";
    }
    return false;
  }
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  out.flush();
  if (!out.good()) {
    if (error != nullptr) {
      *error = "failed writing '" + path + "'";
    }
    return false;
  }
  return true;
}

bool read_text_file(const std::string& path, std::string& out,
                    std::string* error) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    if (error != nullptr) {
      *error = "cannot open '" + path + "' for reading";
    }
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (in.bad()) {
    if (error != nullptr) {
      *error = "failed reading '" + path + "'";
    }
    return false;
  }
  out = buffer.str();
  return true;
}

std::string default_boot_language_for(const std::string& requested,
                                      bool loc_loaded,
                                      const dg::loc_ui::LocUiRuntime& loc) {
  if (loc_loaded) {
    const std::string ui =
        requested.empty() ? loc.resolve_language_id("en")
                          : loc.resolve_language_id(requested);
    if (!ui.empty()) {
      const std::string code = dg::loc_ui::boot_language_code_for(loc, ui);
      if (!code.empty()) {
        return code;
      }
    }
  }
  if (!requested.empty()) {
    const dg::gameplay::boot::BootLanguage* found =
        dg::gameplay::boot::find_language(requested);
    if (found != nullptr) {
      return std::string(found->code);
    }
  }
  const dg::gameplay::boot::BootLanguage* en =
      dg::gameplay::boot::find_language("en");
  return en != nullptr ? std::string(en->code) : std::string("en");
}

}  // namespace

std::string compare_golden_manifests(const std::string& expected,
                                     const std::string& actual) {
  const std::vector<std::string> expected_lines =
      split_lines(normalize_newlines(expected));
  const std::vector<std::string> actual_lines =
      split_lines(normalize_newlines(actual));
  std::vector<std::string> diffs;
  const std::string expected_header =
      expected_lines.empty() ? std::string() : expected_lines[0];
  const std::string actual_header =
      actual_lines.empty() ? std::string() : actual_lines[0];
  if (expected_header != actual_header) {
    diffs.push_back("header expected='" + expected_header + "' actual='" +
                    actual_header + "'");
  }
  auto parse_lines = [&](const std::vector<std::string>& lines,
                         std::map<std::string, std::string>& map,
                         std::vector<std::string>& order) {
    for (std::size_t i = 1; i < lines.size(); ++i) {
      const std::size_t eq = lines[i].find('=');
      if (eq == std::string::npos) {
        diffs.push_back("malformed line '" + single_line(lines[i], 48) + "'");
        continue;
      }
      const std::string key = lines[i].substr(0, eq);
      const std::string value = lines[i].substr(eq + 1);
      if (map.count(key) != 0) {
        diffs.push_back("duplicate key '" + key + "'");
        continue;
      }
      map.emplace(key, value);
      order.push_back(key);
    }
  };
  std::map<std::string, std::string> expected_map;
  std::map<std::string, std::string> actual_map;
  std::vector<std::string> expected_order;
  std::vector<std::string> actual_order;
  parse_lines(expected_lines, expected_map, expected_order);
  parse_lines(actual_lines, actual_map, actual_order);
  for (const std::string& key : expected_order) {
    const auto it = actual_map.find(key);
    if (it == actual_map.end()) {
      diffs.push_back("missing key '" + key + "'");
    } else if (it->second != expected_map[key]) {
      diffs.push_back("key '" + key + "' expected=" + expected_map[key] +
                      " actual=" + it->second);
    }
  }
  for (const std::string& key : actual_order) {
    if (expected_map.count(key) == 0) {
      diffs.push_back("unexpected key '" + key + "'=" + actual_map[key]);
    }
  }
  if (diffs.empty()) {
    return std::string();
  }
  std::ostringstream os;
  const std::size_t limit = 12;
  for (std::size_t i = 0; i < diffs.size() && i < limit; ++i) {
    if (i != 0) {
      os << "; ";
    }
    os << diffs[i];
  }
  if (diffs.size() > limit) {
    os << "; ... (" << (diffs.size() - limit) << " more)";
  }
  return os.str();
}

RuntimeRunResult run_runtime_session(const AppOptions& options) {
  RuntimeRunResult res;
  res.ticks_requested = options.ticks;
  res.backend = app_backend_name(options.backend);
  res.strict_assets = options.strict_assets;
  res.windowed_requested = options.windowed;

  auto fail = [&](const std::string& message) {
    res.ok = false;
    res.exit_code = 1;
    res.error = message;
    if (res.backend == "software" && res.framebuffer_sha256.empty()) {
      res.framebuffer_sha256 = "-";
    }
    return res;
  };

  if (options.ticks == 0 || options.ticks > 100000000ull) {
    return fail("ticks must be in 1..100000000");
  }
  if (!(options.fixed_dt > 0.0) || options.fixed_dt > 1.0 ||
      !std::isfinite(options.fixed_dt)) {
    return fail("fixed_dt must be finite and in (0, 1]");
  }
  if (options.skip_boot_flow && !options.save_dir.empty()) {
    return fail("--skip-boot-flow cannot be combined with --save-dir");
  }
  if (!options.framebuffer_path.empty() &&
      options.backend != AppBackend::Software) {
    return fail("--framebuffer requires --backend software");
  }

  // 1. Localization runtime (optional; memory bindings fall back when the
  // data root is absent).
  const std::string data_root = options.data_root.empty()
                                    ? resolve_default_data_root()
                                    : options.data_root;
  dg::loc_ui::LocUiRuntime loc;
  bool loc_loaded = false;
  if (!data_root.empty()) {
    std::string loc_error;
    if (!loc.load_repo(data_root, &loc_error)) {
      return fail("failed to load localization runtime: " + loc_error);
    }
    loc_loaded = true;
  }
  res.localization_loaded = loc_loaded;

  // 2. BootFlow configuration.
  dg::gameplay::boot::BootConfig boot_cfg =
      dg::gameplay::boot::BootConfig::game_defaults();
  dg::gameplay::boot::BootOptions boot_opts;
  boot_opts.switches.skip_splash = options.skip_splash;
  boot_opts.switches.replay_boot_flow = options.replay_boot_flow;
  boot_opts.system_language_code = options.system_language;
  dg::gameplay::boot::BootCallbacks callbacks;
  if (loc_loaded) {
    const dg::loc_ui::BootRuntimeBinding binding =
        dg::loc_ui::configure_boot_runtime(loc, &boot_opts, &boot_cfg);
    if (!binding.ok) {
      return fail(binding.error);
    }
    res.initial_ui_language = binding.initial_ui_language;
    res.initial_boot_language = binding.initial_boot_code;
    callbacks = dg::loc_ui::make_boot_callbacks(loc);
  }

  // 3. AssetRegistry seam.
  AppAssets app_assets;
  if (!options.assets_dir.empty()) {
    std::string asset_error;
    if (!mount_app_assets(app_assets, options.assets_dir,
                          options.manifest_name, &asset_error)) {
      return fail(asset_error);
    }
    app_assets.boot_source = std::make_shared<RegistryBootAssetSource>(
        app_assets.registry, options.strict_assets);
    res.assets_mounted = true;
  }
  if (!options.asset_probe.empty()) {
    std::string probe_error;
    if (!probe_app_asset(app_assets, options.asset_probe, app_assets.probe,
                         &probe_error)) {
      return fail(probe_error);
    }
    res.asset_probe_ok = true;
    res.asset_probe_size = app_assets.probe.size;
    res.asset_probe_sha256 = app_assets.probe.sha256;
  }
  // 4. r21 VideoService manifest validation (optional).
  if (!options.video_manifest.empty()) {
    dg::runtime::VideoService video;
    if (!options.video_root.empty()) {
      dg::runtime::VideoPathConfig path_cfg;
      path_cfg.app0Root = options.video_root;
      video.setPathConfig(path_cfg);
    }
    dg::runtime::ManifestValidationReport report;
    std::string video_error;
    const bool video_ok =
        video.loadManifest(options.video_manifest, &report, &video_error);
    res.video_manifest_checked = true;
    res.video_manifest_ok = video_ok;
    res.video_manifest_videos = report.videosChecked;
    res.video_manifest_sha256 = report.manifestSha256;
    if (!video_ok) {
      std::string detail = video_error;
      if (detail.empty() && !report.errors.empty()) {
        detail = report.errors.front();
      }
      return fail("video manifest validation failed: " +
                  (detail.empty() ? std::string("unknown error") : detail));
    }
  }

  // 5. Persistence seam (disk or in-memory boot save store).
  std::unique_ptr<dg::persistence::PersistenceService> persistence_service;
  std::shared_ptr<dg::persistence::PersistenceBootSaveStore> disk_store;
  std::shared_ptr<dg::gameplay::boot::MemoryBootSaveStore> memory_store;
  std::shared_ptr<dg::gameplay::boot::BootSaveStore> save_store;
  if (!options.save_dir.empty()) {
    dg::persistence::PersistencePathOptions path_options;
    path_options.root_override = options.save_dir;
    path_options.cache_override = options.cache_dir;
    const dg::persistence::PersistencePaths paths =
        dg::persistence::resolve_persistence_paths(path_options);
    dg::persistence::PersistenceOptions persistence_options;
    persistence_options.languages =
        dg::persistence::language_defaults_from_boot_config(boot_cfg);
    persistence_service =
        std::make_unique<dg::persistence::PersistenceService>(paths,
                                                             persistence_options);
    // First-launch helper: creates <root>/config/settings.sav defaults,
    // migrates legacy d09 settings if present, and syncs system/settings
    // language. BootFlow's save adapter then owns system.sav boot state.
    const dg::persistence::BootstrapResult bootstrapped =
        persistence_service->bootstrap();
    if (!bootstrapped.ok) {
      return fail("persistence bootstrap failed: " + bootstrapped.detail);
    }
    disk_store = std::make_shared<dg::persistence::PersistenceBootSaveStore>(
        paths, persistence_options);
    save_store = disk_store;
    res.persistence_disk = true;
  } else {
    memory_store =
        std::make_shared<dg::gameplay::boot::MemoryBootSaveStore>();
    if (options.skip_boot_flow) {
      dg::gameplay::boot::BootSystemData seeded;
      seeded.has_played_boot_flow = true;
      seeded.has_saved_language = true;
      seeded.language_code =
          default_boot_language_for(options.system_language, loc_loaded, loc);
      seeded.has_game_save = false;
      memory_store->set_data(seeded);
    }
    save_store = memory_store;
  }

  // 6. Input script.
  std::vector<dg::input::RawInputFrame> frames;
  std::string script_sha256 = "-";
  if (!options.script_path.empty()) {
    InputScriptResult script = load_input_script_file(options.script_path);
    if (!script.ok) {
      return fail("input script error: " + script.error);
    }
    frames = std::move(script.frames);
    std::string script_bytes;
    std::string script_read_error;
    if (!read_text_file(options.script_path, script_bytes, &script_read_error)) {
      return fail("input script hash error: " + script_read_error);
    }
    script_sha256 = dg::runtime::sha256Hex(script_bytes);
  }
  dg::input::ScriptedInputBackend input_backend(std::move(frames));
  const std::size_t script_frames = input_backend.frame_count();

  // 7. Renderer + scene + optional window.
  dg::render::Renderer renderer;
  dg::render::RendererConfig renderer_cfg;
  renderer_cfg.backend = options.backend == AppBackend::Software
                             ? dg::render::BackendKind::Software
                             : dg::render::BackendKind::Null;
  renderer_cfg.width = options.width;
  renderer_cfg.height = options.height;
  renderer_cfg.title = options.window_title;
  {
    std::string renderer_error;
    if (!renderer.initialize(renderer_cfg, &renderer_error)) {
      return fail("renderer initialization failed: " + renderer_error);
    }
  }
  AppScene scene(renderer, options.width, options.height);
  if (!scene.ready()) {
    renderer.shutdown();
    return fail("scene initialization failed: " + scene.lastError());
  }
  AppWindow window;
  AppAudio audio;
  auto teardown = [&]() {
    window.close();
    scene.shutdown();
    audio.shutdown();
    renderer.shutdown();
  };
  if (options.windowed) {
    std::string window_error;
    if (!window.open(options.window_title, static_cast<int>(options.width),
                     static_cast<int>(options.height), &window_error)) {
      teardown();
      return fail("window creation failed: " + window_error);
    }
    res.windowed_active = true;
  }

  // 8. App shared state + title handoff callback.
  auto shared = std::make_shared<AppSharedState>();
  shared->scene = &scene;
  callbacks.on_title_action =
      [shared](dg::core::StateMachine& sm,
               dg::gameplay::boot::TitleAction action) {
        shared->last_title_action = dg::gameplay::boot::title_action_name(action);
        ++shared->title_actions;
        switch (action) {
          case dg::gameplay::boot::TitleAction::NewGame:
          case dg::gameplay::boot::TitleAction::Continue:
            sm.request_replace(make_gameplay_state(shared));
            break;
          case dg::gameplay::boot::TitleAction::Settings:
            sm.request_push(make_settings_overlay_state(shared));
            break;
          case dg::gameplay::boot::TitleAction::Exit:
            sm.request_quit(true);
            break;
        }
      };

  // 9. State machine + BootFlow.
  dg::core::StateMachineConfig sm_cfg;
  sm_cfg.render_backend = &renderer;
  dg::core::StateMachine sm(sm_cfg);
  dg::gameplay::boot::BootDependencies deps;
  if (app_assets.boot_source != nullptr) {
    deps.assets = app_assets.boot_source;
  }
  deps.save_store = save_store;
  deps.callbacks = callbacks;
  dg::gameplay::boot::BootFlow boot(boot_cfg, boot_opts, std::move(deps));
  boot.install(sm);

  // Optional parity JSONL trace emitter (dg-parity-trace-v1). Attached before
  // the first tick so every applied transition is observed. Probe RNG draws
  // are pre-roll schema/plumbing records at tick 0 and are NOT gameplay RNG.
  std::unique_ptr<ParityTraceEmitter> parity;
  if (!options.jsonl_trace_path.empty()) {
    ParityTraceHeader header;
    header.scenario = options.scenario;
    header.seed = options.seed;
    header.fixed_dt = options.fixed_dt;
    header.ticks_requested = options.ticks;
    header.width = options.width;
    header.height = options.height;
    header.backend = app_backend_name(options.backend);
    header.input_script_sha256 = script_sha256;
    header.input_script_frames = static_cast<std::uint64_t>(script_frames);
    parity = std::make_unique<ParityTraceEmitter>(header);
    sm.set_observer(parity.get());
    if (options.rng_probe > 0) {
      dg::gameplay::bar::DeterministicRng probe_rng(options.seed);
      for (std::uint64_t draw = 1; draw <= options.rng_probe; ++draw) {
        parity->record_rng_draw(0, "parity_probe", draw, probe_rng.next_u64());
      }
    }
  }

  dg::input::InputManager input;

  // Deterministic trace header (no absolute paths, timestamps or host data).
  std::ostringstream trace;
  trace << "dg_runtime_trace_v1\n";
  trace << "config ticks=" << options.ticks
        << " dt=" << format_double(options.fixed_dt, 9)
        << " backend=" << app_backend_name(options.backend)
        << " width=" << options.width << " height=" << options.height
        << " windowed=" << (options.windowed ? 1 : 0)
        << " script_frames=" << script_frames
        << " data=" << (loc_loaded ? "localization" : "memory")
        << " assets=" << (app_assets.mounted() ? "mounted" : "none")
        << " save=" << (res.persistence_disk ? "disk" : "memory")
        << " boot_flow=1"
        << " skip_boot_flow=" << (options.skip_boot_flow ? 1 : 0)
        << " system_language="
        << token_value(options.system_language)
        << " strict_assets=" << (options.strict_assets ? 1 : 0)
        << " video_manifest="
        << (options.video_manifest.empty()
                ? "none"
                : (res.video_manifest_ok ? "ok" : "failed"))
        << " framebuffer="
        << (options.framebuffer_path.empty() ? "off" : "requested")
        << "\n";

  std::uint64_t prev_title_actions = 0;
  std::uint64_t last_score = 0;
  std::size_t boot_trace_cursor = 0;
  std::string failure;
  bool failed = false;
  for (std::uint64_t t = 0; t < options.ticks; ++t) {
    if (res.windowed_active) {
      if (!window.poll()) {
        sm.request_quit(true);
        break;
      }
      const AppWindowState& wstate = window.state();
      if (wstate.width > 0 && wstate.height > 0 &&
          (static_cast<std::uint32_t>(wstate.width) != scene.width() ||
           static_cast<std::uint32_t>(wstate.height) != scene.height())) {
        std::string resize_error;
        if (!scene.resize(static_cast<std::uint32_t>(wstate.width),
                          static_cast<std::uint32_t>(wstate.height),
                          &resize_error)) {
          failure = "window resize failed: " + resize_error;
          failed = true;
          break;
        }
      }
    }

    dg::input::RawInputFrame raw;
    input_backend.poll(raw);
    input.update(raw);
    const std::uint64_t tick = t + 1;
    if (parity) {
      parity->record_input(tick, raw, input.state());
    }

    std::uint64_t pushes = 0;
    if (input.action_just_pressed(dg::input::LogicalAction::Confirm)) {
      audio.playUiConfirm();
      if (parity) {
        parity->record_audio_cue(tick, "ui_confirm", "ui");
      }
      sm.events().push(dg::gameplay::boot::boot_events::kConfirm);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Cancel)) {
      audio.playUiCancel();
      if (parity) {
        parity->record_audio_cue(tick, "ui_cancel", "ui");
      }
      sm.events().push(dg::gameplay::boot::boot_events::kCancel);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Up)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateUp);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Down)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateDown);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Left)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateLeft);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Right)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateRight);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Menu)) {
      sm.events().push(dg::core::event_type::kMenuPause);
      ++pushes;
    }

    const dg::core::TickReport report = sm.step(options.fixed_dt);
    if (parity) {
      if (shared->score != last_score) {
        const std::int64_t delta =
            shared->score >= last_score
                ? static_cast<std::int64_t>(shared->score - last_score)
                : -static_cast<std::int64_t>(last_score - shared->score);
        parity->record_score(tick, shared->score, delta);
        last_score = shared->score;
      }
      boot_trace_cursor = parity->record_boot_entries(
          boot.context()->trace, boot_trace_cursor, boot.context()->save_writes);
    }
    const AudioTickResult audio_tick = audio.renderTick(options.fixed_dt);

    const std::string top = std::string(sm.top_name());
    const CardSpec card = card_for_state(top, boot.context().get());
    if (!scene.beginFrame(clear_color_for(card.accent))) {
      failure = "beginFrame failed: " + scene.lastError();
      failed = true;
      break;
    }
    sm.render(1.0);
    if (!is_app_state(top)) {
      scene.drawStateCard(top.empty() ? "stopped" : top, card.title, card.line1,
                          card.line2, card.accent, card.progress);
    }
    if (!scene.endFrame()) {
      failure = "endFrame failed: " + scene.lastError();
      failed = true;
      break;
    }
    const SceneFrameStats frame_stats = scene.lastFrameStats();
    const std::string action_this_tick =
        shared->title_actions > prev_title_actions ? shared->last_title_action
                                                   : "-";
    prev_title_actions = shared->title_actions;

    trace << "tick=" << pad_number(report.tick, 6)
          << " state=" << (top.empty() ? "-" : top)
          << " stack=" << join_names(sm.stack_names())
          << " phase=" << dg::gameplay::boot::phase_name(boot.context()->phase)
          << " input=" << describe_raw_frame(raw)
          << " pushes=" << pushes
          << " events=" << report.events_dispatched
          << " transitions=" << report.transitions_applied
          << " score=" << shared->score
          << " action=" << action_this_tick
          << " audio_frames=" << audio_tick.frames
          << " audio_nz=" << (audio_tick.nonzero ? 1 : 0)
          << " audio_blocks=" << audio.blocksRendered()
          << " draws=" << frame_stats.draw_calls
          << " tris=" << frame_stats.triangles
          << " rects=" << frame_stats.rect_draws
          << " textq=" << frame_stats.text_quads
          << "\n";
    ++res.ticks_run;
    if (sm.quit_requested()) {
      break;
    }
  }
  if (failed) {
    teardown();
    return fail(failure);
  }

  // Final framebuffer capture / optional screenshot while the renderer is alive.
  if (options.backend == AppBackend::Software) {
    std::vector<std::uint8_t> rgba;
    std::string capture_error;
    if (!renderer.captureFrame(rgba, &capture_error)) {
      teardown();
      return fail("framebuffer capture failed: " + capture_error);
    }
    res.framebuffer_sha256 =
        rgba.empty() ? dg::runtime::sha256Hex("")
                     : dg::runtime::sha256Hex(rgba.data(), rgba.size());
    res.framebuffer_width = renderer.width();
    res.framebuffer_height = renderer.height();
    if (!options.framebuffer_path.empty()) {
      std::string save_error;
      if (!renderer.saveScreenshot(options.framebuffer_path,
                                   dg::render::ImageFormat::Auto,
                                   &save_error)) {
        teardown();
        return fail("failed to write framebuffer: " + save_error);
      }
      res.framebuffer_saved = true;
    }
  }

  const dg::render::RenderStats render_stats = renderer.stats();
  const AppWindowState window_state = window.state();
  res.render_frames = render_stats.frame_index;
  res.render_draw_calls = render_stats.draw_calls;
  res.render_triangles = render_stats.triangles;
  res.scene_frames = scene.framesRendered();
  res.width = renderer.width();
  res.height = renderer.height();
  res.window_events = window_state.events_polled;
  res.window_resizes = window_state.resizes;
  teardown();

  // Final simulation state + module counters.
  res.final_state =
      sm.empty() ? std::string("-") : std::string(sm.top_name());
  res.final_stack = join_names(sm.stack_names());
  res.quit_requested = sm.quit_requested();

  const auto& boot_ctx = boot.context();
  res.boot_phase = dg::gameplay::boot::phase_name(boot_ctx->phase);
  res.boot_title_reached = boot_ctx->title_reached;
  res.boot_flow_persisted = boot_ctx->boot_flow_persisted;
  res.boot_save_writes = boot_ctx->save_writes;
  res.boot_trace_entries = boot_ctx->trace.size();
  res.boot_trace_hash = boot.trace_hash();
  res.boot_error_code = dg::gameplay::boot::boot_error_code_name(boot_ctx->error.code);
  res.boot_error_detail = boot_ctx->error.detail;
  res.boot_active_language = boot_ctx->active_language_code;

  res.score = shared->score;
  res.confirms = shared->confirms;
  res.cancels = shared->cancels;
  res.gameplay_ticks = shared->gameplay_ticks;
  res.pause_opens = shared->pause_opens;
  res.settings_opens = shared->settings_opens;
  res.title_actions = shared->title_actions;
  res.last_title_action = shared->last_title_action;
  res.entered_gameplay = shared->entered_gameplay;
  res.opened_pause = shared->opened_pause;
  res.opened_settings = shared->opened_settings;
  res.last_ui_event = shared->last_ui_event;

  res.audio_blocks = audio.blocksRendered();
  res.audio_nonzero_blocks = audio.nonzeroBlocks();
  res.audio_frames = audio.totalFrames();
  res.audio_one_shots = audio.oneShotsTriggered();
  res.audio_peak = static_cast<double>(audio.peakAmplitude());
  res.audio_voices_started = audio.voicesStarted();
  res.audio_voices_finished = audio.voicesFinished();

  if (disk_store != nullptr) {
    res.save_store_loads = static_cast<std::uint64_t>(disk_store->load_calls());
    res.save_store_saves = static_cast<std::uint64_t>(disk_store->save_calls());
    res.last_save_detail = disk_store->last_save_detail();
  } else if (memory_store != nullptr) {
    res.save_store_loads = static_cast<std::uint64_t>(memory_store->load_calls());
    res.save_store_saves = static_cast<std::uint64_t>(memory_store->save_calls());
  }

  // BootFlow trace entries (canonical format from g06).
  if (!boot_ctx->trace.empty()) {
    const std::string boot_text =
        dg::gameplay::boot::BootFlow::format_trace(boot_ctx->trace);
    std::size_t start = 0;
    while (start < boot_text.size()) {
      const std::size_t end = boot_text.find('\n', start);
      const std::string line =
          end == std::string::npos ? boot_text.substr(start)
                                   : boot_text.substr(start, end - start);
      trace << "boot " << line << "\n";
      if (end == std::string::npos) {
        break;
      }
      start = end + 1;
    }
  }

  // AssetRegistry counters are final here (BootFlow has completed its loads).
  res.assets_trace = app_assets_trace_line(app_assets);
  trace << res.assets_trace << "\n";

  // Summary trace lines.
  trace << "summary ticks_run=" << res.ticks_run
        << " ticks_requested=" << options.ticks
        << " quit=" << (res.quit_requested ? 1 : 0)
        << " final_state=" << res.final_state
        << " final_stack=" << res.final_stack
        << " score=" << res.score
        << " confirms=" << res.confirms
        << " cancels=" << res.cancels
        << " gameplay_ticks=" << res.gameplay_ticks
        << " pause_opens=" << res.pause_opens
        << " settings_opens=" << res.settings_opens
        << " title_actions=" << res.title_actions
        << " last_title_action=" << res.last_title_action
        << " entered_gameplay=" << (res.entered_gameplay ? 1 : 0)
        << " opened_pause=" << (res.opened_pause ? 1 : 0)
        << " opened_settings=" << (res.opened_settings ? 1 : 0)
        << " last_ui_event=" << token_value(res.last_ui_event)
        << " boot_phase=" << res.boot_phase
        << " boot_title_reached=" << (res.boot_title_reached ? 1 : 0)
        << " boot_flow_persisted=" << (res.boot_flow_persisted ? 1 : 0)
        << " boot_save_writes=" << res.boot_save_writes
        << " boot_active_language=" << token_value(res.boot_active_language)
        << " boot_trace_hash=" << res.boot_trace_hash
        << " boot_trace_entries=" << res.boot_trace_entries
        << " boot_error=" << res.boot_error_code
        << " boot_error_detail=" << single_line(res.boot_error_detail)
        << "\n";
  trace << "summary_audio blocks=" << res.audio_blocks
        << " nonzero_blocks=" << res.audio_nonzero_blocks
        << " frames=" << res.audio_frames
        << " one_shots=" << res.audio_one_shots
        << " voices_started=" << res.audio_voices_started
        << " voices_finished=" << res.audio_voices_finished
        << " peak=" << format_double(res.audio_peak, 4) << "\n";
  trace << "summary_render backend=" << res.backend
        << " width=" << res.width << " height=" << res.height
        << " frames=" << res.render_frames
        << " draw_calls=" << res.render_draw_calls
        << " triangles=" << res.render_triangles
        << " scene_frames=" << res.scene_frames
        << " framebuffer_sha256=" << res.framebuffer_sha256
        << " framebuffer_width=" << res.framebuffer_width
        << " framebuffer_height=" << res.framebuffer_height
        << " windowed=" << (res.windowed_requested ? 1 : 0)
        << " window_active=" << (res.windowed_active ? 1 : 0)
        << " window_events=" << res.window_events
        << " window_resizes=" << res.window_resizes << "\n";
  trace << "summary_save kind=" << (res.persistence_disk ? "disk" : "memory")
        << " loads=" << res.save_store_loads
        << " saves=" << res.save_store_saves
        << " last_detail=" << single_line(res.last_save_detail) << "\n";
  trace << "summary_video checked=" << (res.video_manifest_checked ? 1 : 0)
        << " ok=" << (res.video_manifest_ok ? 1 : 0)
        << " videos=" << res.video_manifest_videos
        << " sha256="
        << (res.video_manifest_sha256.empty() ? "-" : res.video_manifest_sha256)
        << "\n";

  res.trace_text = trace.str();
  res.trace_sha256 = dg::runtime::sha256Hex(res.trace_text);

  if (parity) {
    ParityTraceSummary summary;
    summary.ticks_run = res.ticks_run;
    summary.ticks_requested = options.ticks;
    summary.quit_requested = res.quit_requested;
    summary.final_state = res.final_state;
    summary.final_stack = res.final_stack;
    summary.score = res.score;
    summary.confirms = res.confirms;
    summary.cancels = res.cancels;
    summary.gameplay_ticks = res.gameplay_ticks;
    summary.pause_opens = res.pause_opens;
    summary.settings_opens = res.settings_opens;
    summary.title_actions = res.title_actions;
    summary.last_title_action = res.last_title_action;
    summary.entered_gameplay = res.entered_gameplay;
    summary.opened_pause = res.opened_pause;
    summary.opened_settings = res.opened_settings;
    summary.last_ui_event = res.last_ui_event;
    summary.boot_phase = res.boot_phase;
    summary.boot_title_reached = res.boot_title_reached;
    summary.boot_flow_persisted = res.boot_flow_persisted;
    summary.boot_save_writes = res.boot_save_writes;
    summary.boot_trace_entries = res.boot_trace_entries;
    summary.boot_trace_hash = res.boot_trace_hash;
    summary.boot_error_code = res.boot_error_code;
    summary.boot_error_detail = res.boot_error_detail;
    summary.boot_active_language = res.boot_active_language;
    summary.audio_blocks = res.audio_blocks;
    summary.audio_nonzero_blocks = res.audio_nonzero_blocks;
    summary.audio_frames = res.audio_frames;
    summary.audio_one_shots = res.audio_one_shots;
    summary.audio_voices_started = res.audio_voices_started;
    summary.audio_voices_finished = res.audio_voices_finished;
    summary.audio_peak = res.audio_peak;
    summary.backend = res.backend;
    summary.width = res.width;
    summary.height = res.height;
    summary.render_frames = res.render_frames;
    summary.render_draw_calls = res.render_draw_calls;
    summary.render_triangles = res.render_triangles;
    summary.scene_frames = res.scene_frames;
    summary.framebuffer_sha256 = res.framebuffer_sha256;
    summary.framebuffer_width = res.framebuffer_width;
    summary.framebuffer_height = res.framebuffer_height;
    summary.persistence_disk = res.persistence_disk;
    summary.save_store_loads = res.save_store_loads;
    summary.save_store_saves = res.save_store_saves;
    summary.last_save_detail = res.last_save_detail;
    summary.video_manifest_checked = res.video_manifest_checked;
    summary.video_manifest_ok = res.video_manifest_ok;
    summary.video_manifest_videos = res.video_manifest_videos;
    summary.video_manifest_sha256 = res.video_manifest_sha256;
    summary.rng_draws = options.rng_probe;
    summary.trace_text_sha256 = res.trace_sha256;
    res.jsonl_trace_text = parity->finish(summary);
    res.jsonl_trace_sha256 = dg::runtime::sha256Hex(res.jsonl_trace_text);
    res.jsonl_records = parity->record_count();
  }

  std::ostringstream golden;
  golden << "dg_runtime_golden_v1\n";
  golden << "trace_sha256=" << res.trace_sha256 << "\n";
  golden << "ticks_run=" << res.ticks_run << "\n";
  golden << "final_state=" << res.final_state << "\n";
  golden << "final_stack=" << res.final_stack << "\n";
  golden << "quit=" << (res.quit_requested ? 1 : 0) << "\n";
  golden << "boot_trace_hash=" << res.boot_trace_hash << "\n";
  golden << "boot_error=" << res.boot_error_code << "\n";
  golden << "boot_title_reached=" << (res.boot_title_reached ? 1 : 0) << "\n";
  golden << "boot_flow_persisted=" << (res.boot_flow_persisted ? 1 : 0) << "\n";
  golden << "boot_save_writes=" << res.boot_save_writes << "\n";
  golden << "boot_active_language="
         << (res.boot_active_language.empty() ? "-" : res.boot_active_language)
         << "\n";
  golden << "score=" << res.score << "\n";
  golden << "confirms=" << res.confirms << "\n";
  golden << "cancels=" << res.cancels << "\n";
  golden << "pause_opens=" << res.pause_opens << "\n";
  golden << "settings_opens=" << res.settings_opens << "\n";
  golden << "title_actions=" << res.title_actions << "\n";
  golden << "entered_gameplay=" << (res.entered_gameplay ? 1 : 0) << "\n";
  golden << "opened_pause=" << (res.opened_pause ? 1 : 0) << "\n";
  golden << "opened_settings=" << (res.opened_settings ? 1 : 0) << "\n";
  golden << "audio_blocks=" << res.audio_blocks << "\n";
  golden << "audio_nonzero_blocks=" << res.audio_nonzero_blocks << "\n";
  golden << "audio_frames=" << res.audio_frames << "\n";
  golden << "audio_one_shots=" << res.audio_one_shots << "\n";
  golden << "audio_peak=" << format_double(res.audio_peak, 4) << "\n";
  golden << "render_frames=" << res.render_frames << "\n";
  golden << "render_draw_calls=" << res.render_draw_calls << "\n";
  golden << "render_triangles=" << res.render_triangles << "\n";
  golden << "framebuffer_sha256=" << res.framebuffer_sha256 << "\n";
  res.golden_text = golden.str();
  res.ok = true;
  res.exit_code = 0;

  if (!options.trace_path.empty()) {
    std::string write_error;
    if (!write_text_file(options.trace_path, res.trace_text, &write_error)) {
      res.ok = false;
      res.exit_code = 1;
      res.error = "failed to write trace: " + write_error;
      return res;
    }
    res.trace_written = true;
  }
  if (!options.golden_path.empty()) {
    std::string write_error;
    if (!write_text_file(options.golden_path, res.golden_text, &write_error)) {
      res.ok = false;
      res.exit_code = 1;
      res.error = "failed to write golden: " + write_error;
      return res;
    }
    res.golden_written = true;
  }
  if (!options.jsonl_trace_path.empty()) {
    std::string write_error;
    if (!write_text_file(options.jsonl_trace_path, res.jsonl_trace_text,
                         &write_error)) {
      res.ok = false;
      res.exit_code = 1;
      res.error = "failed to write JSONL trace: " + write_error;
      return res;
    }
    res.jsonl_trace_written = true;
  }
  if (!options.verify_golden_path.empty()) {
    std::string expected;
    std::string read_error;
    if (!read_text_file(options.verify_golden_path, expected, &read_error)) {
      res.ok = false;
      res.exit_code = 1;
      res.error = "failed to read golden: " + read_error;
      return res;
    }
    const std::string mismatch =
        compare_golden_manifests(expected, res.golden_text);
    if (mismatch.empty()) {
      res.golden_verified = true;
    } else {
      res.golden_mismatch = true;
      res.golden_mismatch_detail = mismatch;
      res.exit_code = 3;
    }
  }
  return res;
}

namespace {

int run_self_test_action(std::ostream& out) {
  int passed = 0;
  int failed = 0;
  auto reporter = [&](std::string_view name, bool ok,
                      std::string_view detail) {
    if (ok) {
      ++passed;
      out << "[PASS] " << name << "\n";
    } else {
      ++failed;
      out << "[FAIL] " << name;
      if (!detail.empty()) {
        out << ": " << detail;
      }
      out << "\n";
    }
  };
  const dg::core::SelfTestResult core_result =
      dg::core::run_self_tests(reporter);
  (void)core_result;
  const dg::core::SelfTestResult app_result =
      run_runtime_app_self_tests(reporter);
  (void)app_result;
  out << "self-test: passed=" << passed << " failed=" << failed << "\n";
  return (failed == 0 && passed > 0) ? 0 : 5;
}

int run_replay_golden_action(const AppOptions& options, std::ostream& out,
                             std::ostream& err) {
  std::string manifest_path = options.replay_golden_manifest;
  if (manifest_path.empty()) {
    const std::string data_root = resolve_default_data_root();
    if (!data_root.empty()) {
      std::error_code ec;
      const std::filesystem::path candidate =
          std::filesystem::path(data_root) / "tests" / "replay" / "golden" /
          "manifest.json";
      if (std::filesystem::is_regular_file(candidate, ec)) {
        manifest_path = candidate.generic_string();
      }
    }
  }
  if (manifest_path.empty()) {
    err << "dg_runtime: error: cannot locate tests/replay/golden/manifest.json "
           "(use --replay-golden-manifest or --data-root)\n";
    return 4;
  }
  dg::replay::ShellReplayAdapter adapter(manifest_path);
  const dg::replay::GoldenVerifySummary summary =
      adapter.verifyGolden(options.replay_golden_entry);
  for (const dg::replay::GoldenEntryResult& entry : summary.results) {
    out << "replay-golden: entry=" << entry.id
        << " passed=" << (entry.passed ? 1 : 0)
        << " expected=" << entry.expected_hash
        << " actual=" << entry.actual_hash << "\n";
    for (const std::string& failure : entry.failures) {
      out << "  failure: " << failure << "\n";
    }
  }
  out << "replay-golden: total=" << summary.total_entries
      << " checked=" << summary.checked << " passed=" << summary.passed
      << " failed=" << summary.failed
      << " ok=" << (summary.ok ? 1 : 0) << "\n";
  if (!summary.ok) {
    if (!summary.error.empty()) {
      err << "dg_runtime: replay golden verification failed: "
          << summary.error << "\n";
    } else {
      err << "dg_runtime: replay golden verification failed: " << summary.failed
          << " of " << summary.checked << " entries failed\n";
    }
    return 4;
  }
  return 0;
}

int run_runtime_app_impl(const std::vector<std::string>& args,
                         const std::string& program_name, std::ostream& out,
                         std::ostream& err) {
  const AppParseResult parsed = parse_app_options(args);
  if (!parsed.ok) {
    err << "error: " << parsed.error << "\n"
        << "run '" << program_name << " --help' for usage.\n";
    return 2;
  }
  const AppOptions& options = parsed.options;
  if (options.action == AppAction::ShowHelp) {
    out << app_usage_text(program_name);
    return 0;
  }
  if (options.action == AppAction::ShowVersion) {
    out << dg::core::build_summary() << "\n";
    return 0;
  }

  std::ofstream log_stream;
  const std::shared_ptr<dg::core::Logger> previous_logger =
      dg::core::default_logger();
  dg::core::LogLevel level = dg::core::LogLevel::Info;
  if (const auto parsed_level = dg::core::parse_log_level(options.log_level)) {
    level = *parsed_level;
  }
  std::shared_ptr<dg::core::Logger> logger =
      std::make_shared<dg::core::Logger>(level);
  if (!options.log_file.empty()) {
    log_stream.open(options.log_file, std::ios::app | std::ios::binary);
    if (!log_stream) {
      err << "error: cannot open log file '" << options.log_file << "'\n";
      return 1;
    }
    logger->add_sink(dg::core::make_stream_sink(log_stream));
  }
  if (options.verbose) {
    logger->add_sink(dg::core::make_stderr_sink());
  }
  dg::core::set_default_logger(logger);
  struct LoggerRestore {
    std::shared_ptr<dg::core::Logger> previous;
    ~LoggerRestore() { dg::core::set_default_logger(previous); }
  } logger_restore{previous_logger};

  if (options.action == AppAction::SelfTest) {
    return run_self_test_action(out);
  }
  if (options.action == AppAction::VerifyReplayGolden) {
    return run_replay_golden_action(options, out, err);
  }

  dg::core::AppTelemetry telemetry;
  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = options.telemetry_enabled;
  telemetry_options.log_file_path = options.telemetry_file;
  telemetry_options.echo_to_stderr = options.verbose;
  telemetry_options.install_fatal_handler = true;
  telemetry_options.attach_logger = true;
  std::string telemetry_error;
  if (!telemetry.initialize(telemetry_options, logger, &telemetry_error)) {
    logger->log(dg::core::LogLevel::Warn, "runtime",
                "telemetry initialization failed: " + telemetry_error);
  }
  telemetry.milestone(dg::core::StartupMilestone::ProcessStart);
  telemetry.milestone(dg::core::StartupMilestone::PlatformReady);

  const RuntimeRunResult result = run_runtime_session(options);

  if (result.boot_title_reached) {
    telemetry.milestone(dg::core::StartupMilestone::TitleReady);
  }
  if (result.entered_gameplay) {
    telemetry.milestone(dg::core::StartupMilestone::InteractiveReady);
  }
  telemetry.milestone(dg::core::StartupMilestone::StartupComplete);
  telemetry.flush();
  telemetry.shutdown();

  if (result.exit_code == 1) {
    err << "dg_runtime: error: " << result.error << "\n";
    return 1;
  }
  std::string golden_state = "none";
  if (result.golden_mismatch) {
    golden_state = "mismatch";
  } else if (result.golden_verified) {
    golden_state = "verified";
  } else if (result.golden_written) {
    golden_state = "written";
  }
  out << "dg_runtime: ticks_run=" << result.ticks_run
      << " final_state=" << result.final_state
      << " final_stack=" << result.final_stack
      << " score=" << result.score
      << " boot_error=" << result.boot_error_code
      << " boot_trace_hash=" << result.boot_trace_hash
      << " audio_blocks=" << result.audio_blocks
      << " audio_nonzero_blocks=" << result.audio_nonzero_blocks
      << " framebuffer_sha256=" << result.framebuffer_sha256
      << " trace_sha256=" << result.trace_sha256
      << " golden=" << golden_state << "\n";
  if (result.exit_code == 3) {
    err << "dg_runtime: golden mismatch: " << result.golden_mismatch_detail
        << "\n";
    return 3;
  }
  return result.exit_code;
}

std::string base_name(const std::string& path) {
  const std::size_t slash = path.find_last_of("/\\");
  return slash == std::string::npos ? path : path.substr(slash + 1);
}

}  // namespace

int run_runtime_app(int argc, const char* const* argv, std::ostream& out,
                    std::ostream& err) {
  std::vector<std::string> args;
  if (argc > 1 && argv != nullptr) {
    for (int i = 1; i < argc; ++i) {
      args.emplace_back(argv[i] == nullptr ? "" : argv[i]);
    }
  }
  std::string program_name = "dg_runtime";
  if (argc > 0 && argv != nullptr && argv[0] != nullptr && argv[0][0] != '\0') {
    program_name = base_name(argv[0]);
  }
  return run_runtime_app_impl(args, program_name, out, err);
}

int run_runtime_app(const std::vector<std::string>& args, std::ostream& out,
                    std::ostream& err) {
  return run_runtime_app_impl(args, "dg_runtime", out, err);
}

}  // namespace dg::app
