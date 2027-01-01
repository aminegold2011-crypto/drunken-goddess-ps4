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
#include "dg/perf/perf_harness.hpp"
#include "dg/replay/recorder.hpp"
#include "dg/replay/replay_codec.hpp"
#include "dg/replay/replay_types.hpp"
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
#include "runtime/bcs_runtime.h"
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

enum class CardStyle {
  Panel,    // translucent dark panel card (title/settings/error/app states)
  Blank,    // internal engine states: cleared to black, no UI drawn
  DarkText, // minimal near-black text screen (language select / legal notice)
  Splash,   // Alliance Arts white card (dark lead-in handled by caller)
};

struct CardSpec {
  CardStyle style = CardStyle::Panel;
  dg::render::Color accent{150, 150, 170, 255};
  dg::render::Color background{6, 8, 12, 255};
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

dg::render::Color clear_color_for(const dg::render::Color& accent) {
  return dg::render::Color(
      static_cast<std::uint8_t>(6 + accent.r / 12),
      static_cast<std::uint8_t>(8 + accent.g / 12),
      static_cast<std::uint8_t>(12 + accent.b / 12), 255);
}

CardSpec card_for_state(const std::string& top_name,
                        const dg::gameplay::boot::BootContext* ctx) {
  CardSpec card;
  const std::string lang = ctx != nullptr && !ctx->active_language_code.empty()
                               ? ctx->active_language_code
                               : "-";
  if (top_name == "gameplay") {
    card.accent = dg::render::Color(110, 230, 140, 255);
    card.background = clear_color_for(card.accent);
    return card;
  }
  if (top_name == "pause") {
    card.accent = dg::render::Color(255, 200, 90, 255);
    card.background = clear_color_for(card.accent);
    return card;
  }
  if (top_name == "settings") {
    card.accent = dg::render::Color(150, 200, 255, 255);
    card.background = clear_color_for(card.accent);
    return card;
  }
  if (top_name.empty()) {
    card.accent = dg::render::Color(90, 90, 100, 255);
    card.background = clear_color_for(card.accent);
    card.title = "STOPPED";
    card.line1 = "STACK EMPTY";
    card.line2 = "-";
    return card;
  }
  if (ctx == nullptr) {
    card.accent = dg::render::Color(150, 150, 170, 255);
    card.background = clear_color_for(card.accent);
    card.title = top_name;
    card.line1 = "HOST RUNTIME";
    card.line2 = "NO BOOT CONTEXT";
    return card;
  }
  if (top_name == "title") {
    card.accent = dg::render::Color(255, 200, 90, 255);
    card.background = clear_color_for(card.accent);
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
  if (top_name == std::string(dg::gameplay::boot::states::kBootChecks) ||
      top_name == std::string(dg::gameplay::boot::states::kLoading)) {
    // Internal engine checks/asset loading are not user-visible screens; the
    // original first visible frame is Language Select (p49/a34).  Keep these
    // frames black and draw no card.
    card.style = CardStyle::Blank;
    card.background = dg::render::Color(0, 0, 0, 255);
    card.accent = dg::render::Color(110, 200, 160, 255);
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kSplash)) {
    // White Alliance Arts card after the dark lead-in (lead-in rendered
    // black by the caller using splash_lead_in_seconds).
    card.style = CardStyle::Splash;
    card.accent = dg::render::Color(0, 150, 214, 255);
    card.background = dg::render::Color(248, 248, 246, 255);
    card.title = "ALLIANCE ARTS";
    card.line1 = "Skip";
    card.line2 = "";
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kNotice)) {
    card.style = CardStyle::DarkText;
    card.accent = dg::render::Color(90, 200, 255, 255);
    card.background = dg::render::Color(2, 4, 8, 255);
    const std::string notice_line = first_line(ctx->notice_text);
    card.title = notice_line.empty() ? "NOTICE" : notice_line;
    card.line1 = "PRESS CONFIRM";
    card.line2 = "LANG " + lang;
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kLogo)) {
    // Synthetic host stand-in for the localized logo movie (real MP4 decode
    // remains a tracked residual; duration/order come from the BootFlow).
    card.accent = dg::render::Color(220, 96, 96, 255);
    card.background = dg::render::Color(14, 26, 20, 255);
    card.title = "DRUNKEN GODDESS REFLUX";
    card.line1 = std::string("BOOT VIDEO ") +
                 dg::gameplay::boot::logo_variant_name(ctx->logo_variant);
    card.line2 = "PRESS CONFIRM TO SKIP";
    card.progress = clamped_progress(ctx->phase_elapsed,
                                     ctx->config.timing.logo_fallback_duration_seconds);
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kLanguageSelect)) {
    card.style = CardStyle::DarkText;
    card.accent = dg::render::Color(240, 170, 96, 255);
    card.background = dg::render::Color(2, 4, 8, 255);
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
    card.line2 = "CONFIRM ENTER";
    return card;
  }
  if (top_name == std::string(dg::gameplay::boot::states::kError)) {
    card.accent = dg::render::Color(255, 90, 90, 255);
    card.background = clear_color_for(card.accent);
    card.title = "BOOT ERROR";
    card.line1 = dg::gameplay::boot::boot_error_code_name(ctx->error.code);
    card.line2 = single_line(ctx->error.detail, 72);
    return card;
  }
  card.accent = dg::render::Color(150, 150, 170, 255);
  card.background = clear_color_for(card.accent);
  card.title = top_name;
  card.line1 = "HOST RUNTIME";
  card.line2 = "LANG " + lang;
  return card;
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

std::string replay_scenario_for(const AppOptions& options) {
  std::string base;
  if (!options.script_path.empty()) {
    const std::size_t slash = options.script_path.find_last_of("/\\");
    base = slash == std::string::npos ? options.script_path
                                      : options.script_path.substr(slash + 1);
    const std::size_t dot = base.find_last_of('.');
    if (dot != std::string::npos && dot > 0) {
      base.resize(dot);
    }
  }
  if (base.empty()) {
    base = "runtime_session";
  }
  std::string clean;
  clean.reserve(base.size());
  for (char c : base) {
    const bool allowed =
        (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
        (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.' ||
        c == ':' || c == '/';
    clean.push_back(allowed ? c : '_');
  }
  if (clean.size() > 128) {
    clean.resize(128);
  }
  return clean.empty() ? std::string("runtime_session") : clean;
}

// Runtime replay digest: SHA-256 of the deterministic trace with the config
// header line removed. The config line carries run-shape flags (record vs
// replay, script_frames, etc.) that legitimately differ between recording and
// replay; every tick/boot/summary line must match bit for bit.
std::string replay_digest_for_trace(const std::string& trace_text) {
  std::string canonical;
  canonical.reserve(trace_text.size());
  std::size_t start = 0;
  while (start < trace_text.size()) {
    const std::size_t end = trace_text.find('\n', start);
    const std::size_t stop = end == std::string::npos ? trace_text.size() : end + 1;
    const std::string line = trace_text.substr(start, stop - start);
    if (line.compare(0, 7, "config ") != 0) {
      canonical += line;
    }
    if (end == std::string::npos) {
      break;
    }
    start = stop;
  }
  return dg::runtime::sha256Hex(canonical);
}

bool replay_path_is_json(const std::string& path) {
  return path.size() >= 5 && path.compare(path.size() - 5, 5, ".json") == 0;
}

RuntimeRunResult run_runtime_session(const AppOptions& options,
                                     dg::core::Telemetry* telemetry) {
  RuntimeRunResult res;
  res.ticks_requested = options.ticks;
  res.backend = app_backend_name(options.backend);
  res.strict_assets = options.strict_assets;
  res.windowed_requested = options.windowed;

  auto fail = [&](const std::string& message, int exit_code = 1) {
    res.ok = false;
    res.exit_code = exit_code;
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
  if (options.skip_boot_flow &&
      (!options.save_dir.empty() || !options.local_app_data.empty())) {
    return fail("--skip-boot-flow cannot be combined with --save-dir or --local-app-data");
  }
  const bool replay_mode = !options.replay_path.empty();
  const bool record_mode = !options.record_replay_path.empty();
  if (record_mode && replay_mode) {
    return fail("--record-replay and --replay cannot be combined");
  }
  if (replay_mode && !options.script_path.empty()) {
    return fail("--replay supplies recorded input and cannot be combined with --script");
  }
  if (!options.framebuffer_path.empty() &&
      options.backend != AppBackend::Software) {
    return fail("--framebuffer requires --backend software");
  }

  // Optional DGRP v1 replay input. The replay header's fixed_dt and frame
  // count define the replay session; scripted input is replaced by the
  // recorded raw frames.
  dg::replay::ReplayData replay_data;
  double session_dt = options.fixed_dt;
  std::uint64_t effective_ticks = options.ticks;
  if (replay_mode) {
    dg::replay::ReplayLoadResult loaded =
        dg::replay::load_replay_file(options.replay_path);
    if (!loaded.ok) {
      return fail("replay load error: " + loaded.error);
    }
    replay_data = std::move(loaded.data);
    std::string validation;
    if (!dg::replay::validate_replay(replay_data, &validation)) {
      return fail("invalid replay: " + validation);
    }
    if (replay_data.frames.empty()) {
      return fail("replay contains no frames");
    }
    if (replay_data.header.expected_trace_hash.empty()) {
      return fail("replay has no expected trace digest");
    }
    session_dt = replay_data.header.fixed_dt;
    effective_ticks = static_cast<std::uint64_t>(replay_data.frames.size());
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
    // fix01 review (agent-40): BootFlow seeds ctx.notice_text once from the
    // initial BootOptions language in configure_boot_runtime(). When the
    // player picks a different language at LanguageSelect (or a saved
    // system language is resolved by Checks), re-sync the localization
    // runtime and re-resolve the b18 WB_Boot heading/body for the active
    // language before NoticeState records notice_text and renders its card.
    // This mirrors the on_phase_entered bridge used by the boot slice so the
    // trace notice_text row and the rendered Legal Notice match the chosen
    // language (original: WB_Boot text follows the UI language).
    callbacks.on_phase_entered =
        [&loc, &boot_cfg](dg::gameplay::boot::BootContext& c) {
          if (!c.active_language_code.empty() &&
              loc.resolve_language_id(c.active_language_code) !=
                  loc.selected_language()) {
            dg::loc_ui::apply_boot_language(loc, c.active_language_code);
          }
          if (c.phase != dg::gameplay::boot::BootPhase::Notice) {
            return;
          }
          const dg::loc_ui::BootNotice heading = dg::loc_ui::resolve_boot_notice(
              loc, boot_cfg.notice_heading_key, loc.selected_language());
          const dg::loc_ui::BootNotice body = dg::loc_ui::resolve_boot_notice(
              loc, boot_cfg.notice_body_key, loc.selected_language());
          if (!heading.found || !body.found) {
            return;
          }
          c.notice_text = heading.text + "\n\n" + body.text;
        };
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

  // 5. Recovered BCS persistence/settings seam (p12/p73): GVAS SystemData.sav
  // slot + GameUserSettings.ini under the recovered host paths. The legacy
  // r28 PersistenceService layout (save/system.sav, config/settings.sav) is
  // removed. Sessions without a save root / local-app-data keep the in-memory
  // BootSaveStore for deterministic headless runs.
  std::shared_ptr<BcsBootSaveStore> disk_store;
  std::shared_ptr<dg::gameplay::boot::MemoryBootSaveStore> memory_store;
  std::shared_ptr<dg::gameplay::boot::BootSaveStore> save_store;
  BcsSettingsLoadResult settings_load;
  std::string settings_ini_path;
  const bool disk_mode =
      !options.save_dir.empty() || !options.local_app_data.empty();
  if (disk_mode) {
    const dg::save::BcsPaths bcs_paths = bcs_runtime_paths(
        options.local_app_data, options.save_dir, options.config_dir);
    disk_store = std::make_shared<BcsBootSaveStore>(bcs_paths);
    save_store = disk_store;
    res.persistence_disk = true;
    settings_ini_path = bcs_paths.game_user_settings_ini;
    settings_load = load_bcs_settings(settings_ini_path);
  } else {
    if (!options.config_dir.empty()) {
      settings_ini_path =
          (std::filesystem::path(options.config_dir) /
           dg::save::kBcsSettingsFileName)
              .generic_string();
      settings_load = load_bcs_settings(settings_ini_path);
    }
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
  const dg::save::BcsGameUserSettings& settings = settings_load.settings;
  res.bcs_settings_file_found = settings_load.file_found;
  res.bcs_settings_parse_ok = settings_load.parse_ok;
  res.bcs_settings_recovered = settings_load.recovered;
  res.bcs_settings_unknown_keys =
      static_cast<std::uint64_t>(settings_load.unknown_keys.size());
  res.bcs_settings_detail = settings_load.detail;
  res.settings_sound_volume_master = settings.sound_volume_master;
  res.settings_sound_volume_bgm = settings.sound_volume_bgm;
  res.settings_sound_volume_se = settings.sound_volume_se;
  res.settings_sound_volume_voice = settings.sound_volume_voice;
  res.settings_move_key_preset = settings.move_key_preset;
  // Persist clean recovered defaults when the INI is missing or damaged, so
  // the next session reads a valid document (unknown keys/comments in valid
  // files are preserved by load_bcs_settings()/save_bcs_settings()).
  if (!settings_ini_path.empty() &&
      (!settings_load.file_found || settings_load.recovered)) {
    std::string settings_write_error;
    if (!save_bcs_settings(settings_ini_path, settings, &settings_write_error)) {
      return fail("failed to write GameUserSettings.ini: " + settings_write_error);
    }
    res.bcs_settings_written = true;
  }

  // 5b. Recovered audio cue runtime (p13/g05): CueManifest + CueController over
  // real converted WAV assets when supplied (--audio-assets); otherwise cues
  // truthfully report AssetUnavailable and are counted as missing assets.
  AppAudio audio;
  {
    std::string audio_manifest_path = options.audio_manifest;
    if (audio_manifest_path.empty() && !data_root.empty()) {
      audio_manifest_path =
          (std::filesystem::path(data_root) / "data" / "audio" /
           "audio_cue_manifest.json")
              .generic_string();
    }
    bool manifest_required = !options.audio_manifest.empty();
    bool manifest_present = false;
    std::error_code manifest_ec;
    if (!audio_manifest_path.empty()) {
      manifest_present = std::filesystem::is_regular_file(audio_manifest_path, manifest_ec);
    }
    if (manifest_present || manifest_required) {
      if (!audio.loadManifestFile(audio_manifest_path, options.audio_assets)) {
        return fail("audio cue manifest error: " + audio.error());
      }
      res.audio_manifest_loaded = true;
    }
  }
  audio.applyBcsVolumes(settings);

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
  AppScene scene(renderer, options.width, options.height, options.fonts);
  if (!scene.ready()) {
    renderer.shutdown();
    return fail("scene initialization failed: " + scene.lastError());
  }
  AppWindow window;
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

  dg::input::InputManager input(
      replay_mode ? replay_data.header.input_config : dg::input::InputConfig{});

  // DGRP v1 runtime replay wiring. Recording captures the raw input state
  // changes and the derived logical state changes for every tick into the
  // standard replay model; replay feeds the recorded raw frames back through
  // the same timed InputManager / cue runtime / state machine and verifies
  // both the per-frame logical changes and the final trace digest.
  std::unique_ptr<dg::replay::ReplayRecorder> recorder;
  if (record_mode) {
    dg::replay::ReplayHeader replay_header;
    replay_header.scenario = replay_scenario_for(options);
    replay_header.fixed_dt = session_dt;
    replay_header.input_config = dg::input::InputConfig{};
    recorder = std::make_unique<dg::replay::ReplayRecorder>(replay_header);
  }
  dg::input::RawInputFrame replay_raw{};
  dg::input::FrameState replay_last_logical = input.state();
  std::uint64_t recorded_frames = 0;

  // Optional parity JSONL trace emitter (dg-parity-trace-v1). Attached before
  // the first tick so every applied transition is observed. Probe RNG draws
  // are pre-roll schema/plumbing records at tick 0 and are NOT gameplay RNG.
  std::unique_ptr<ParityTraceEmitter> parity;
  if (!options.jsonl_trace_path.empty()) {
    ParityTraceHeader header;
    header.scenario = options.scenario;
    header.seed = options.seed;
    header.fixed_dt = session_dt;
    header.ticks_requested = effective_ticks;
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

  // Deterministic trace header (no absolute paths, timestamps or host data).
  std::ostringstream trace;
  trace << "dg_runtime_trace_v1\n";
  trace << "config ticks=" << options.ticks
        << " dt=" << format_double(session_dt, 9)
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

  // Optional p81 performance harness: only active when --perf is passed and a
  // telemetry sink exists. Never writes to the deterministic trace/golden.
  std::unique_ptr<dg::perf::PerfHarness> perf;
  if (options.perf_enabled && telemetry != nullptr) {
    dg::perf::PerfHarnessConfig perf_config;
    perf_config.workload = "runtime-session";
    perf_config.target = "host";
    perf_config.backend = app_backend_name(options.backend);
    perf_config.width = options.width;
    perf_config.height = options.height;
    perf = std::make_unique<dg::perf::PerfHarness>(*telemetry, perf_config);
    perf->emit_begin();
  }

  std::uint64_t prev_title_actions = 0;
  std::uint64_t last_score = 0;
  std::size_t boot_trace_cursor = 0;
  std::string first_visible_state = "-";
  std::uint64_t first_visible_tick = 0;
  std::uint64_t first_visible_frame = 0;
  std::uint64_t first_visible_draws = 0;
  double first_visible_luma = 0.0;
  std::string first_visible_framebuffer_sha256;
  std::string failure;
  bool failed = false;
  bool replay_verify_failed = false;
  for (std::uint64_t t = 0; t < effective_ticks; ++t) {
    if (perf) {
      perf->frames().begin_frame();
    }
    dg::input::RawInputFrame raw{};
    std::uint64_t pushes = 0;
    const std::uint64_t tick = t + 1;
    {
    dg::perf::FrameProfiler::StageScope input_stage(
        perf ? &perf->frames() : nullptr, dg::perf::FrameStage::Input);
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

    const std::uint64_t frame_ts_ns = static_cast<std::uint64_t>(
        std::llround(static_cast<double>(t) * session_dt * 1e9));
    if (recorder != nullptr) {
      if (!recorder->begin_frame(frame_ts_ns, session_dt, false)) {
        failure = "replay recorder: " + recorder->last_error();
        failed = true;
        break;
      }
    }

    if (replay_mode) {
      const dg::replay::ReplayFrame& replay_frame = replay_data.frames[t];
      if (replay_frame.paused) {
        failure = "replay frame " + std::to_string(t) +
                  " is paused (unsupported by the fixed-step runtime replay)";
        failed = true;
        break;
      }
      std::vector<const dg::replay::InputEvent*> recorded_logical;
      for (const dg::replay::InputEvent& event : replay_frame.events) {
        switch (event.kind) {
          case dg::replay::InputEventKind::RawKeyboard:
            replay_raw.keyboard.bits = event.keyboard_bits;
            break;
          case dg::replay::InputEventKind::RawGamepad:
            replay_raw.gamepad = event.gamepad;
            break;
          case dg::replay::InputEventKind::ActionSet:
            input.set_action_set(event.action_set);
            break;
          case dg::replay::InputEventKind::LogicalAction:
            recorded_logical.push_back(&event);
            break;
          case dg::replay::InputEventKind::CoreEvent:
            failure = "replay frame " + std::to_string(t) +
                      " contains a core event not produced by the runtime";
            failed = true;
            break;
        }
        if (failed) break;
      }
      if (failed) break;
      raw = replay_raw;
      input.update(raw, session_dt);
      const dg::input::FrameState& current = input.state();
      struct ExpectedChange {
        dg::input::LogicalAction action;
        dg::input::ActionState state;
      };
      std::vector<ExpectedChange> expected;
      for (dg::input::LogicalAction action : dg::input::kAllLogicalActions) {
        if (!dg::replay::action_state_equal(
                replay_last_logical.action(action), current.action(action))) {
          expected.push_back(ExpectedChange{action, current.action(action)});
        }
      }
      if (expected.size() != recorded_logical.size()) {
        failure = "replay frame " + std::to_string(t) +
                  " logical input mismatch: replay records " +
                  std::to_string(recorded_logical.size()) +
                  " logical event(s), derived state changed " +
                  std::to_string(expected.size());
        failed = true;
        replay_verify_failed = true;
        break;
      }
      for (std::size_t i = 0; i < expected.size(); ++i) {
        const dg::replay::InputEvent& recorded = *recorded_logical[i];
        if (recorded.logical_action != expected[i].action ||
            recorded.action_set != current.action_set ||
            !dg::replay::action_state_equal(recorded.action_state,
                                            expected[i].state)) {
          failure = "replay frame " + std::to_string(t) +
                    " logical input mismatch at " + std::to_string(i) +
                    " (" +
                    std::string(dg::input::logical_action_name(
                        recorded.logical_action)) +
                    " vs " +
                    std::string(dg::input::logical_action_name(
                        expected[i].action)) +
                    ")";
          failed = true;
          replay_verify_failed = true;
          break;
        }
      }
      if (failed) break;
      replay_last_logical = current;
    } else {
      input_backend.poll(raw);
      const dg::input::FrameState before = input.state();
      input.update(raw, session_dt);
      if (recorder != nullptr) {
        recorder->record_raw_input(raw, frame_ts_ns);
        recorder->record_logical_changes(before, input.state(), frame_ts_ns);
        if (!recorder->last_error().empty()) {
          failure = "replay recorder: " + recorder->last_error();
          failed = true;
          break;
        }
      }
    }
    if (parity) {
      parity->record_input(tick, raw, input.state());
    }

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
    // Navigation repeat uses the recovered seconds-based timed state machine
    // (UINavPCComponent: 0.5 s hold wait, 0.15 s chain interval).
    if (input.action_just_pressed(dg::input::LogicalAction::Up) ||
        input.action_repeated(dg::input::LogicalAction::Up)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateUp);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Down) ||
        input.action_repeated(dg::input::LogicalAction::Down)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateDown);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Left) ||
        input.action_repeated(dg::input::LogicalAction::Left)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateLeft);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Right) ||
        input.action_repeated(dg::input::LogicalAction::Right)) {
      sm.events().push(dg::gameplay::boot::boot_events::kNavigateRight);
      ++pushes;
    }
    if (input.action_just_pressed(dg::input::LogicalAction::Menu)) {
      sm.events().push(dg::core::event_type::kMenuPause);
      ++pushes;
    }
    }

    dg::core::TickReport report;
    {
      dg::perf::FrameProfiler::StageScope update_stage(
          perf ? &perf->frames() : nullptr, dg::perf::FrameStage::Update);
      report = sm.step(session_dt);
    }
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
    AudioTickResult audio_tick;
    {
      dg::perf::FrameProfiler::StageScope audio_stage(
          perf ? &perf->frames() : nullptr, dg::perf::FrameStage::Audio);
      audio_tick = audio.renderTick(session_dt);
    }

    const std::string top = std::string(sm.top_name());
    const dg::gameplay::boot::BootContext* boot_ctx = boot.context().get();
    const CardSpec card = card_for_state(top, boot_ctx);
    bool splash_white = false;
    if (card.style == CardStyle::Splash && boot_ctx != nullptr) {
      splash_white = boot_ctx->phase_elapsed + 1.0e-9 >=
                     boot_ctx->config.timing.splash_lead_in_seconds;
    }
    const bool dark_splash_lead_in =
        card.style == CardStyle::Splash && !splash_white;
    const dg::render::Color clear_color =
        dark_splash_lead_in ? dg::render::Color(0, 0, 0, 255) : card.background;
    const dg::render::RenderStats render_before =
        perf ? renderer.stats() : dg::render::RenderStats{};
    {
      dg::perf::FrameProfiler::StageScope render_stage(
          perf ? &perf->frames() : nullptr, dg::perf::FrameStage::RenderRecord);
      if (!scene.beginFrame(clear_color)) {
        failure = "beginFrame failed: " + scene.lastError();
        failed = true;
        break;
      }
      sm.render(1.0);
      if (!is_app_state(top)) {
        if (card.style == CardStyle::Blank) {
          // Internal boot checks/loading: black frame only, no UI.
        } else if (card.style == CardStyle::Splash) {
          if (splash_white) {
            const bool show_skip =
                boot_ctx != nullptr && boot_ctx->config.splash_skippable;
            scene.drawSplashCard(show_skip);
          }
        } else if (card.style == CardStyle::DarkText) {
          scene.drawTextScreen(top.empty() ? "stopped" : top, card.title,
                               card.line1, card.line2, card.accent);
        } else {
          scene.drawStateCard(top.empty() ? "stopped" : top, card.title,
                              card.line1, card.line2, card.accent,
                              card.progress);
        }
      }
      if (!scene.endFrame()) {
        failure = "endFrame failed: " + scene.lastError();
        failed = true;
        break;
      }
    }
    const SceneFrameStats frame_stats = scene.lastFrameStats();
    const bool visible_content =
        card.style != CardStyle::Blank && !dark_splash_lead_in;
    if (visible_content && first_visible_tick == 0 && frame_stats.rendered) {
      first_visible_tick = report.tick;
      first_visible_frame = t + 1;
      first_visible_state = top.empty() ? "-" : top;
      first_visible_draws = frame_stats.draw_calls;
      if (options.backend == AppBackend::Software) {
        std::vector<std::uint8_t> rgba;
        std::string capture_error;
        if (renderer.captureFrame(rgba, &capture_error) && !rgba.empty()) {
          first_visible_framebuffer_sha256 =
              dg::runtime::sha256Hex(rgba.data(), rgba.size());
          const std::size_t pixels = rgba.size() / 4;
          double sum = 0.0;
          for (std::size_t i = 0; i < pixels; ++i) {
            sum += 0.299 * static_cast<double>(rgba[i * 4 + 0]) +
                   0.587 * static_cast<double>(rgba[i * 4 + 1]) +
                   0.114 * static_cast<double>(rgba[i * 4 + 2]);
          }
          if (pixels > 0) {
            first_visible_luma = sum / static_cast<double>(pixels);
          }
        }
      }
    }
    if (perf) {
      const dg::render::RenderStats render_after = renderer.stats();
      dg::perf::DrawCounters draws;
      draws.draw_calls = render_after.draw_calls - render_before.draw_calls;
      draws.triangles = render_after.triangles - render_before.triangles;
      draws.vertices = render_after.vertices - render_before.vertices;
      perf->frames().set_current_draws(draws);
      perf->end_frame();
    }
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
    if (recorder != nullptr) {
      if (!recorder->end_frame()) {
        failure = "replay recorder: " + recorder->last_error();
        failed = true;
        break;
      }
      ++recorded_frames;
    }
    if (sm.quit_requested()) {
      break;
    }
  }
  if (perf && !failed) {
    perf->memory().set(
        dg::core::MemoryCategory::RenderTargets,
        static_cast<std::uint64_t>(options.width) * options.height * 4);
    perf->emit_summary();
  }
  if (failed) {
    teardown();
    return fail(failure, replay_verify_failed ? 6 : 1);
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
  res.first_visible_state = first_visible_state;
  res.first_visible_tick = first_visible_tick;
  res.first_visible_frame = first_visible_frame;
  res.first_visible_draws = first_visible_draws;
  res.first_visible_luma = first_visible_luma;
  res.first_visible_framebuffer_sha256 = first_visible_framebuffer_sha256;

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
  res.audio_cue_requests = audio.cueRequests();
  res.audio_missing_assets = audio.missingAssets();
  res.audio_bgm_started = audio.bgmStarted();
  res.audio_voice_started = audio.voiceStarted();
  res.audio_last_cue = audio.lastCueName();
  res.audio_last_status = audio.lastCueStatus();
  res.audio_bus_master =
      static_cast<double>(audio.volumePercent("Master")) / 100.0;
  res.audio_bus_bgm =
      static_cast<double>(audio.volumePercent("BGM")) / 100.0;
  res.audio_bus_sfx =
      static_cast<double>(audio.volumePercent("SFX")) / 100.0;
  res.audio_bus_voice =
      static_cast<double>(audio.volumePercent("Voice")) / 100.0;
  res.audio_bus_ui = static_cast<double>(audio.volumePercent("UI")) / 100.0;

  if (disk_store != nullptr) {
    res.save_store_loads = static_cast<std::uint64_t>(disk_store->load_calls());
    res.save_store_saves = static_cast<std::uint64_t>(disk_store->save_calls());
    res.last_save_detail = disk_store->last_save_detail();
    res.bcs_system_present = disk_store->system_file_present();
    res.bcs_system_version = disk_store->loaded_version();
    res.bcs_refused_overwrite_newer = disk_store->refuse_overwrite_newer();
  } else if (memory_store != nullptr) {
    res.save_store_loads = static_cast<std::uint64_t>(memory_store->load_calls());
    res.save_store_saves = static_cast<std::uint64_t>(memory_store->save_calls());
  }
  if (replay_mode) {
    res.ticks_requested = effective_ticks;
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

  // In record mode the trace stores the actually recorded frame count as
  // ticks_requested so a --replay run (whose tick count comes from the replay
  // frames) reproduces the identical trace outside the config line.
  const std::uint64_t summary_ticks_requested =
      replay_mode ? effective_ticks
                  : (record_mode ? recorded_frames : options.ticks);

  // Summary trace lines.
  trace << "summary ticks_run=" << res.ticks_run
        << " ticks_requested=" << summary_ticks_requested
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
        << " peak=" << format_double(res.audio_peak, 4)
        << " manifest=" << (res.audio_manifest_loaded ? "loaded" : "none")
        << " cue_requests=" << res.audio_cue_requests
        << " missing_assets=" << res.audio_missing_assets
        << " bgm_started=" << res.audio_bgm_started
        << " voice_started=" << res.audio_voice_started
        << " last_cue=" << token_value(res.audio_last_cue)
        << " last_status=" << token_value(res.audio_last_status)
        << " bus_master=" << format_double(res.audio_bus_master, 4)
        << " bus_bgm=" << format_double(res.audio_bus_bgm, 4)
        << " bus_sfx=" << format_double(res.audio_bus_sfx, 4)
        << " bus_voice=" << format_double(res.audio_bus_voice, 4)
        << " bus_ui=" << format_double(res.audio_bus_ui, 4) << "\n";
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
        << " window_resizes=" << res.window_resizes
        << " first_visible_state=" << token_value(res.first_visible_state)
        << " first_visible_tick=" << res.first_visible_tick
        << " first_visible_frame=" << res.first_visible_frame
        << " first_visible_draws=" << res.first_visible_draws
        << " first_visible_luma=" << format_double(res.first_visible_luma, 3)
        << " first_visible_sha256="
        << (res.first_visible_framebuffer_sha256.empty()
                ? std::string("-")
                : res.first_visible_framebuffer_sha256)
        << "\n";
  trace << "summary_save kind=" << (res.persistence_disk ? "disk" : "memory")
        << " loads=" << res.save_store_loads
        << " saves=" << res.save_store_saves
        << " system_present=" << (res.bcs_system_present ? 1 : 0)
        << " system_version=" << res.bcs_system_version
        << " refused_newer=" << (res.bcs_refused_overwrite_newer ? 1 : 0)
        << " settings_found=" << (res.bcs_settings_file_found ? 1 : 0)
        << " settings_parse_ok=" << (res.bcs_settings_parse_ok ? 1 : 0)
        << " settings_recovered=" << (res.bcs_settings_recovered ? 1 : 0)
        << " settings_written=" << (res.bcs_settings_written ? 1 : 0)
        << " settings_unknown=" << res.bcs_settings_unknown_keys
        << " last_detail=" << single_line(res.last_save_detail) << "\n";
  trace << "summary_video checked=" << (res.video_manifest_checked ? 1 : 0)
        << " ok=" << (res.video_manifest_ok ? 1 : 0)
        << " videos=" << res.video_manifest_videos
        << " sha256="
        << (res.video_manifest_sha256.empty() ? "-" : res.video_manifest_sha256)
        << "\n";

  res.trace_text = trace.str();
  res.trace_sha256 = dg::runtime::sha256Hex(res.trace_text);

  // Replay digest covers every trace line except config (which carries run
  // shape flags such as script_frames that legitimately differ between a
  // recorded scripted session and its --replay).
  const std::string replay_digest = replay_digest_for_trace(res.trace_text);
  if (record_mode && recorder != nullptr) {
    if (!recorder->set_expected_trace_hash(replay_digest)) {
      return fail("replay recorder: " + recorder->last_error());
    }
    const dg::replay::ReplayFormat format =
        replay_path_is_json(options.record_replay_path)
            ? dg::replay::ReplayFormat::Json
            : dg::replay::ReplayFormat::Binary;
    std::string replay_error;
    if (!dg::replay::save_replay_file(recorder->data(),
                                      options.record_replay_path, format,
                                      &replay_error)) {
      return fail("failed to write replay: " + replay_error);
    }
    res.replay_recorded = true;
    res.replay_written = true;
    res.replay_frames = recorder->data().frames.size();
    res.replay_events = recorder->data().event_count();
    res.replay_format = dg::replay::replay_format_name(format);
    res.replay_path = options.record_replay_path;
    res.replay_scenario = recorder->data().header.scenario;
    res.replay_expected_hash = replay_digest;
    res.replay_actual_hash = replay_digest;
    res.replay_hash_matches = true;
  } else if (replay_mode) {
    res.replay_loaded = true;
    res.replay_frames = replay_data.frames.size();
    res.replay_events = replay_data.event_count();
    res.replay_format = replay_path_is_json(options.replay_path) ? "json"
                                                                 : "binary";
    res.replay_path = options.replay_path;
    res.replay_scenario = replay_data.header.scenario;
    res.replay_expected_hash = replay_data.header.expected_trace_hash;
    res.replay_actual_hash = replay_digest;
    res.replay_hash_matches =
        !res.replay_expected_hash.empty() &&
        (res.replay_expected_hash == res.replay_actual_hash);
  }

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
  if (replay_mode && !res.replay_hash_matches) {
    res.ok = false;
    res.exit_code = 6;
    res.error = "replay trace mismatch: expected=" + res.replay_expected_hash +
                " actual=" + res.replay_actual_hash;
    return res;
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

  const RuntimeRunResult result = run_runtime_session(
      options, telemetry.enabled() ? telemetry.telemetry() : nullptr);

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
  std::string replay_state = "none";
  if (result.replay_recorded && result.replay_written) {
    replay_state = "recorded";
  } else if (result.replay_loaded) {
    replay_state = result.replay_hash_matches ? "verified" : "mismatch";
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
      << " golden=" << golden_state;
  if (replay_state != "none") {
    out << " replay=" << replay_state
         << " replay_format=" << result.replay_format
         << " replay_frames=" << result.replay_frames
         << " replay_events=" << result.replay_events;
  }
  out << "\n";
  if (result.exit_code == 6) {
    err << "dg_runtime: replay verification failed: " << result.error << "\n";
    return 6;
  }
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
