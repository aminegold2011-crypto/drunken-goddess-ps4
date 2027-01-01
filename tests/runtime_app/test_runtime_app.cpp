// r11 unified host runtime app shell tests (unit + CLI contract).
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <system_error>
#include <vector>

#include "dg/audio/wav_io.hpp"
#include "dg/replay/replay_codec.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/gvas.hpp"
#include "runtime/app_audio.h"
#include "runtime/app_options.h"
#include "runtime/bcs_runtime.h"
#include "runtime/input_script.h"
#include "runtime/runtime_app.h"
#include "runtime/sha256.h"
#include "test_harness.h"

#ifndef DG_RUNTIME_APP_REPO_ROOT
#define DG_RUNTIME_APP_REPO_ROOT "."
#endif
#ifndef DG_RUNTIME_APP_ASSET_FIXTURE_DIR
#define DG_RUNTIME_APP_ASSET_FIXTURE_DIR ""
#endif

namespace {

using namespace dg::app;

std::string repo_root() { return DG_RUNTIME_APP_REPO_ROOT; }

bool file_exists(const std::string& path) {
  std::error_code ec;
  return std::filesystem::is_regular_file(std::filesystem::path(path), ec);
}

std::string read_text(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buf;
  buf << in.rdbuf();
  return buf.str();
}

std::vector<std::uint8_t> read_bytes(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::vector<std::uint8_t> bytes;
  char c = 0;
  while (in.get(c)) {
    bytes.push_back(static_cast<std::uint8_t>(static_cast<unsigned char>(c)));
  }
  return bytes;
}

bool write_text(const std::string& path, const std::string& text) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) {
    return false;
  }
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  return out.good();
}

dg::save::GvasProperty make_gvas_int_prop(const std::string& name,
                                         int32_t value) {
  dg::save::GvasProperty p;
  p.name = dg::save::GvasFString::from_text(name);
  p.type_tree.name = "IntProperty";
  p.value.kind = dg::save::GvasKind::Int;
  p.value.int_value = value;
  return p;
}

dg::save::GvasProperty make_gvas_str_prop(const std::string& name,
                                         const std::string& value) {
  dg::save::GvasProperty p;
  p.name = dg::save::GvasFString::from_text(name);
  p.type_tree.name = "StrProperty";
  p.value.kind = dg::save::GvasKind::Str;
  p.value.string_value = dg::save::GvasFString::from_text(value);
  return p;
}

// Raw GVAS bytes for a BCS_SystemSaveGame.  Used to build forward/newer
// SaveDataVersion fixtures, which the typed writer deliberately refuses to
// serialize (ErrorCode::UnsupportedVersion).
std::string make_system_gvas_bytes(int32_t version, const std::string& culture) {
  dg::save::GvasDocument doc =
      dg::save::make_gvas_document("/Script/Bacchus.BCS_SystemSaveGame");
  doc.properties.push_back(make_gvas_int_prop("SaveDataVersion", version));
  if (!culture.empty()) {
    doc.properties.push_back(make_gvas_str_prop("CultureName", culture));
  }
  dg::save::Result<std::string> bytes = dg::save::serialize_gvas(doc);
  return bytes.ok() ? bytes.value() : std::string();
}

void ensure_parent_dir(const std::string& path) {
  std::error_code ec;
  const std::filesystem::path parent = std::filesystem::path(path).parent_path();
  if (!parent.empty()) {
    std::filesystem::create_directories(parent, ec);
  }
}

std::string fixture_path(const std::string& name) {
  return repo_root() + "/src/save/tests/fixtures/" + name;
}

bool write_tone_wav(const std::string& path, double frequency_hz,
                    float amplitude = 0.5f, std::uint64_t frames = 4800,
                    std::uint32_t sample_rate = 48000) {
  ensure_parent_dir(path);
  const std::uint16_t channels = 2;
  std::vector<float> interleaved(static_cast<std::size_t>(frames) * channels);
  const double two_pi = 6.28318530717958647692;
  for (std::uint64_t i = 0; i < frames; ++i) {
    const float sample = static_cast<float>(
        amplitude * std::sin(two_pi * frequency_hz *
                             static_cast<double>(i) /
                             static_cast<double>(sample_rate)));
    interleaved[static_cast<std::size_t>(i * channels)] = sample;
    interleaved[static_cast<std::size_t>(i * channels + 1)] = sample;
  }
  std::string error;
  return dg::audio::writeWavPcm16FromFloat(path, interleaved.data(), frames,
                                           sample_rate, channels, &error);
}

bool write_flow_script(const std::string& path) {
  return write_text(path,
                    "idle 4\n"
                    "press confirm\n"
                    "press confirm\n"
                    "press confirm\n"
                    "press menu\n"
                    "press down\n"
                    "press confirm\n"
                    "press down\n"
                    "press confirm\n"
                    "press cancel\n"
                    "press confirm\n"
                    "idle 2\n");
}

bool write_boot_script(const std::string& path) {
  std::string script = "idle 52\n";
  for (int i = 0; i < 22; ++i) {
    script += "press confirm\n";
  }
  return write_text(path, script);
}

std::string strip_config_line(const std::string& trace) {
  std::string out;
  std::size_t start = 0;
  while (start < trace.size()) {
    const std::size_t end = trace.find('\n', start);
    const std::size_t stop =
        end == std::string::npos ? trace.size() : end + 1;
    const std::string line = trace.substr(start, stop - start);
    if (line.compare(0, 7, "config ") != 0) {
      out += line;
    }
    if (end == std::string::npos) {
      break;
    }
    start = stop;
  }
  return out;
}

class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    static int counter = 0;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_runtime_app_" + tag + "_" + std::to_string(stamp) + "_" +
             std::to_string(++counter));
    std::error_code ec;
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  std::string str() const { return path_.generic_string(); }
  std::string file(const std::string& name) const {
    return (path_ / name).generic_string();
  }

 private:
  std::filesystem::path path_;
};

struct AppRun {
  int code = -1;
  std::string out;
  std::string err;
};

AppRun run_app(const std::vector<std::string>& args) {
  AppRun run;
  std::ostringstream out;
  std::ostringstream err;
  run.code = run_runtime_app(args, out, err);
  run.out = out.str();
  run.err = err.str();
  return run;
}

std::vector<std::string> base_args() {
  return {"--no-telemetry", "--data-root", repo_root()};
}

AppOptions fast_session_options() {
  AppOptions opt;
  opt.ticks = 30;
  opt.width = 160;
  opt.height = 90;
  opt.data_root = repo_root();
  opt.skip_boot_flow = true;
  opt.skip_splash = true;
  opt.backend = AppBackend::Software;
  return opt;
}

std::size_t count_occurrences(const std::string& text,
                              const std::string& needle) {
  std::size_t count = 0;
  std::size_t pos = 0;
  while ((pos = text.find(needle, pos)) != std::string::npos) {
    ++count;
    pos += needle.size();
  }
  return count;
}

std::string line_starting_with(const std::string& text,
                               const std::string& prefix) {
  std::size_t start = 0;
  while (start <= text.size()) {
    const std::size_t end = text.find('\n', start);
    const std::string line =
        end == std::string::npos ? text.substr(start)
                                 : text.substr(start, end - start);
    if (!line.empty() && line.compare(0, prefix.size(), prefix) == 0) {
      return line;
    }
    if (end == std::string::npos) {
      break;
    }
    start = end + 1;
  }
  return std::string();
}

std::size_t count_lines_starting_with(const std::string& text,
                                      const std::string& prefix) {
  std::size_t count = 0;
  std::size_t start = 0;
  while (start <= text.size()) {
    const std::size_t end = text.find('\n', start);
    const std::string line =
        end == std::string::npos ? text.substr(start)
                                 : text.substr(start, end - start);
    if (!line.empty() && line.compare(0, prefix.size(), prefix) == 0) {
      ++count;
    }
    if (end == std::string::npos) {
      break;
    }
    start = end + 1;
  }
  return count;
}

bool golden_has_key(const std::string& golden, const std::string& key,
                    std::string* value = nullptr) {
  std::istringstream iss(golden);
  std::string line;
  while (std::getline(iss, line)) {
    if (!line.empty() && line.back() == '\r') {
      line.pop_back();
    }
    const std::size_t eq = line.find('=');
    if (eq != std::string::npos && line.substr(0, eq) == key) {
      if (value != nullptr) {
        *value = line.substr(eq + 1);
      }
      return true;
    }
  }
  return false;
}

// ---------------------------------------------------------------------------
// CLI contract
// ---------------------------------------------------------------------------

DG_TEST(options_defaults_and_help_version) {
  const AppParseResult defaults =
      parse_app_options(std::vector<std::string>{});
  DG_CHECK(defaults.ok);
  DG_CHECK(defaults.options.action == AppAction::Run);
  DG_CHECK_EQ(defaults.options.ticks, std::uint64_t{120});
  DG_CHECK_NEAR(defaults.options.fixed_dt, 1.0 / 60.0, 1e-12);
  DG_CHECK_EQ(defaults.options.width, std::uint32_t{320});
  DG_CHECK_EQ(defaults.options.height, std::uint32_t{180});
  DG_CHECK(defaults.options.backend == AppBackend::Software);
  DG_CHECK(defaults.options.telemetry_enabled);
  DG_CHECK(!defaults.options.windowed);
  DG_CHECK_EQ(defaults.options.manifest_name, std::string("manifest.json"));

  DG_CHECK(parse_app_options(std::vector<std::string>{"-h"}).options.action ==
           AppAction::ShowHelp);
  DG_CHECK(parse_app_options(std::vector<std::string>{"--version"})
               .options.action == AppAction::ShowVersion);
  DG_CHECK(parse_app_options(std::vector<std::string>{"--self-test"})
               .options.action == AppAction::SelfTest);

  const AppRun help = run_app({"--help"});
  DG_CHECK_EQ(help.code, 0);
  DG_CHECK(help.out.find("usage: dg_runtime") != std::string::npos);
  DG_CHECK(help.out.find("--fixed-dt") != std::string::npos);
  DG_CHECK(help.out.find("--config-dir") != std::string::npos);
  DG_CHECK(help.out.find("--audio-assets") != std::string::npos);
  DG_CHECK(help.out.find("--record-replay") != std::string::npos);
  DG_CHECK(help.out.find("--replay") != std::string::npos);
  DG_CHECK(help.out.find("exit codes: 0 ok") != std::string::npos);
  DG_CHECK(help.err.empty());

  const AppRun version = run_app({"--version"});
  DG_CHECK_EQ(version.code, 0);
  DG_CHECK(version.out.find("drunken_goddess") != std::string::npos);
  DG_CHECK(version.out.find("c++") != std::string::npos);

  const AppRun unknown = run_app({"--definitely-not-a-flag"});
  DG_CHECK_EQ(unknown.code, 2);
  DG_CHECK(unknown.err.find("unknown option") != std::string::npos);
  DG_CHECK(unknown.err.find("--help") != std::string::npos);

  const AppRun bad_ticks = run_app({"--ticks", "0"});
  DG_CHECK_EQ(bad_ticks.code, 2);
  DG_CHECK(bad_ticks.err.find("invalid --ticks") != std::string::npos);

  const AppRun conflict = run_app({"--help", "--version"});
  DG_CHECK_EQ(conflict.code, 2);
  DG_CHECK(conflict.err.find("conflicting action flags") != std::string::npos);
}

DG_TEST(options_full_parse_contract) {
  const AppParseResult parsed = parse_app_options(std::vector<std::string>{
      "--ticks=45",
      "--fixed-dt",
      "0.02",
      "--script",
      "s.txt",
      "--trace=t.txt",
      "--golden",
      "g.txt",
      "--verify-golden",
      "v.txt",
      "--data-root",
      "data",
      "--assets",
      "assets",
      "--manifest=m.json",
      "--strict-assets",
      "--asset-probe",
      "audio/se/click",
      "--save-dir",
      "saves",
      "--cache-dir",
      "cache",
      "--config-dir",
      "cfg",
      "--local-app-data",
      "lad",
      "--audio-manifest",
      "cues.json",
      "--audio-assets",
      "wavs",
      "--record-replay",
      "rec.dgrp",
      "--video-manifest",
      "video.json",
      "--video-root",
      "vr",
      "--backend",
      "null",
      "--width",
      "640",
      "--height=360",
      "--windowed",
      "--window-title",
      "Hello",
      "--skip-splash",
      "--replay-boot-flow",
      "--jsonl-trace",
      "parity.jsonl",
      "--scenario=parity_full",
      "--seed",
      "1234567890123456789",
      "--rng-probe=7",
      "--system-language",
      "ja",
      "--log-level",
      "warn",
      "--log-file",
      "app.log",
      "--telemetry-file",
      "tel.log",
      "-v",
  });
  DG_CHECK(parsed.ok);
  if (parsed.ok) {
    const AppOptions& o = parsed.options;
    DG_CHECK_EQ(o.ticks, std::uint64_t{45});
    DG_CHECK_NEAR(o.fixed_dt, 0.02, 1e-12);
    DG_CHECK_EQ(o.script_path, std::string("s.txt"));
    DG_CHECK_EQ(o.trace_path, std::string("t.txt"));
    DG_CHECK_EQ(o.golden_path, std::string("g.txt"));
    DG_CHECK_EQ(o.verify_golden_path, std::string("v.txt"));
    DG_CHECK_EQ(o.data_root, std::string("data"));
    DG_CHECK_EQ(o.assets_dir, std::string("assets"));
    DG_CHECK_EQ(o.manifest_name, std::string("m.json"));
    DG_CHECK(o.strict_assets);
    DG_CHECK_EQ(o.asset_probe, std::string("audio/se/click"));
    DG_CHECK_EQ(o.save_dir, std::string("saves"));
    DG_CHECK_EQ(o.cache_dir, std::string("cache"));
    DG_CHECK_EQ(o.config_dir, std::string("cfg"));
    DG_CHECK_EQ(o.local_app_data, std::string("lad"));
    DG_CHECK_EQ(o.audio_manifest, std::string("cues.json"));
    DG_CHECK_EQ(o.audio_assets, std::string("wavs"));
    DG_CHECK_EQ(o.record_replay_path, std::string("rec.dgrp"));
    DG_CHECK(o.replay_path.empty());
    DG_CHECK_EQ(o.video_manifest, std::string("video.json"));
    DG_CHECK_EQ(o.video_root, std::string("vr"));
    DG_CHECK(o.backend == AppBackend::Null);
    DG_CHECK_EQ(o.width, std::uint32_t{640});
    DG_CHECK_EQ(o.height, std::uint32_t{360});
    DG_CHECK(o.windowed);
    DG_CHECK_EQ(o.window_title, std::string("Hello"));
    DG_CHECK(o.skip_splash);
    DG_CHECK(o.replay_boot_flow);
    DG_CHECK_EQ(o.jsonl_trace_path, std::string("parity.jsonl"));
    DG_CHECK_EQ(o.scenario, std::string("parity_full"));
    DG_CHECK_EQ(o.seed, std::uint64_t{1234567890123456789ull});
    DG_CHECK_EQ(o.rng_probe, std::uint64_t{7});
    DG_CHECK_EQ(o.system_language, std::string("ja"));
    DG_CHECK_EQ(o.log_level, std::string("warn"));
    DG_CHECK_EQ(o.log_file, std::string("app.log"));
    DG_CHECK_EQ(o.telemetry_file, std::string("tel.log"));
    DG_CHECK(o.verbose);
  }

  const AppParseResult alias =
      parse_app_options(std::vector<std::string>{"--frames", "42", "-q"});
  DG_CHECK(alias.ok);
  if (alias.ok) {
    DG_CHECK_EQ(alias.options.ticks, std::uint64_t{42});
    DG_CHECK_EQ(alias.options.log_level, std::string("error"));
  }

  const AppParseResult replay = parse_app_options(std::vector<std::string>{
      "--verify-replay-golden=boot_flow",
      "--replay-golden-manifest",
      "custom.json",
  });
  DG_CHECK(replay.ok);
  if (replay.ok) {
    DG_CHECK(replay.options.action == AppAction::VerifyReplayGolden);
    DG_CHECK_EQ(replay.options.replay_golden_entry,
                std::string("boot_flow"));
    DG_CHECK_EQ(replay.options.replay_golden_manifest,
                std::string("custom.json"));
  }
  DG_CHECK(parse_app_options(std::vector<std::string>{"--verify-replay-golden"})
               .options.action == AppAction::VerifyReplayGolden);

  const AppParseResult replay_input = parse_app_options(std::vector<std::string>{
      "--replay=run.json", "--skip-boot-flow"});
  DG_CHECK(replay_input.ok);
  if (replay_input.ok) {
    DG_CHECK_EQ(replay_input.options.replay_path, std::string("run.json"));
    DG_CHECK(replay_input.options.record_replay_path.empty());
  }
}

DG_TEST(options_reject_invalid_combinations) {
  struct BadCase {
    std::vector<std::string> args;
    const char* expect;
  };
  const std::vector<BadCase> cases = {
      {{"--ticks"}, "missing value"},
      {{"--ticks", "-1"}, "invalid --ticks"},
      {{"--ticks", "100000001"}, "invalid --ticks"},
      {{"--fixed-dt", "0"}, "invalid --fixed-dt"},
      {{"--fixed-dt", "nan"}, "invalid --fixed-dt"},
      {{"--fixed-dt", "1.5"}, "invalid --fixed-dt"},
      {{"--scenario", ""}, "--scenario must be"},
      {{"--scenario", "bad scenario"}, "--scenario may only contain"},
      {{"--seed", "not-a-number"}, "invalid --seed"},
      {{"--rng-probe", "100001"}, "invalid --rng-probe"},
      {{"--backend", "vulkan"}, "--backend must be"},
      {{"--width", "0"}, "invalid --width"},
      {{"--width", "20000"}, "invalid --width"},
      {{"--height", "abc"}, "invalid --height"},
      {{"--log-level", "loud"}, "unknown --log-level"},
      {{"--windowed=1"}, "does not take a value"},
      {{"--strict-assets=yes"}, "does not take a value"},
      {{"--skip-boot-flow", "--save-dir", "x"},
       "cannot be combined with --save-dir"},
      {{"--skip-boot-flow", "--local-app-data", "x"},
       "cannot be combined with --save-dir or --local-app-data"},
      {{"--record-replay", "r.dgrp", "--replay", "p.dgrp"},
       "cannot be combined"},
      {{"--replay", "p.dgrp", "--script", "s.txt"},
       "cannot be combined with --script"},
      {{"--record-replay", "   "}, "must not be empty"},
      {{"--replay", "   "}, "must not be empty"},
      {{"--record-replay"}, "missing value"},
      {{"--replay"}, "missing value"},
      {{"--config-dir"}, "missing value"},
      {{"--audio-manifest"}, "missing value"},
      {{"--audio-assets"}, "missing value"},
      {{"--backend", "null", "--framebuffer", "f.ppm"},
       "requires --backend software"},
      {{"--verify-replay-golden", "--trace", "t.txt"},
       "cannot be combined with --trace"},
      {{"--verify-replay-golden", "--jsonl-trace", "t.jsonl"},
       "cannot be combined with --jsonl-trace"},
      {{"--asset-probe", "id"}, "requires --assets"},
      {{"--strict-assets"}, "requires --assets"},
      {{"--cache-dir", "c"}, "requires --save-dir"},
      {{"--video-root", "r"}, "requires --video-manifest"},
      {{"--assets", "a", "--manifest", "   "}, "must not be empty"},
      {{"positional"}, "unexpected positional argument"},
      {{"--"}, "unexpected positional argument"},
  };
  for (const BadCase& c : cases) {
    const AppParseResult parsed = parse_app_options(c.args);
    DG_CHECK(!parsed.ok);
    if (parsed.ok) {
      std::fprintf(stderr, "    expected rejection for %s\n", c.expect);
    } else {
      DG_CHECK(parsed.error.find(c.expect) != std::string::npos);
    }
  }
}

// ---------------------------------------------------------------------------
// Input script DSL
// ---------------------------------------------------------------------------

DG_TEST(input_script_dsl) {
  const InputScriptResult parsed = parse_input_script_text(
      "# comment\n"
      "\n"
      "idle\n"
      "keys none\n"
      "keys Up Right # trailing comment\n"
      "hold confirm 2\n"
      "hold Escape\n"
      "press enter\n");
  DG_CHECK(parsed.ok);
  if (parsed.ok) {
    DG_CHECK_EQ(parsed.frames.size(), std::size_t{8});
    DG_CHECK_EQ(parsed.frames[0].keyboard.bits, std::uint64_t{0});
    DG_CHECK_EQ(parsed.frames[1].keyboard.bits, std::uint64_t{0});
    DG_CHECK_EQ(parsed.frames[2].keyboard.bits,
                dg::input::key_bit(dg::input::Key::Up) |
                    dg::input::key_bit(dg::input::Key::Right));
    DG_CHECK_EQ(parsed.frames[3].keyboard.bits,
                dg::input::key_bit(dg::input::Key::Enter));
    DG_CHECK_EQ(parsed.frames[4].keyboard.bits,
                dg::input::key_bit(dg::input::Key::Enter));
    DG_CHECK_EQ(parsed.frames[5].keyboard.bits,
                dg::input::key_bit(dg::input::Key::Escape));
    DG_CHECK_EQ(parsed.frames[6].keyboard.bits,
                dg::input::key_bit(dg::input::Key::Enter));
    DG_CHECK_EQ(parsed.frames[7].keyboard.bits, std::uint64_t{0});
    DG_CHECK_EQ(describe_raw_frame(parsed.frames[2]), std::string("Up+Right"));
    DG_CHECK_EQ(describe_raw_frame(parsed.frames[1]), std::string("-"));
  }
  DG_CHECK(!parse_input_script_text("press NotAKey\n").ok);
  DG_CHECK(!parse_input_script_text("idle 0\n").ok);
  DG_CHECK(!parse_input_script_text("idle 1 2\n").ok);
  DG_CHECK(!parse_input_script_text("hold Enter 0\n").ok);
  DG_CHECK(!parse_input_script_text("keys\n").ok);
  DG_CHECK(!parse_input_script_text("keys none Up\n").ok);
  DG_CHECK(!parse_input_script_text("press\n").ok);
  DG_CHECK(!parse_input_script_text("bogus\n").ok);
  const InputScriptResult err = parse_input_script_text("idle 1\nbogus\n");
  DG_CHECK(!err.ok);
  DG_CHECK(err.error.find("line 2") != std::string::npos);

  DG_CHECK(script_key_from_name("return").has_value());
  DG_CHECK(*script_key_from_name("ESCAPE") == dg::input::Key::Escape);
  DG_CHECK(*script_key_from_name("z") == dg::input::Key::Z);
  DG_CHECK(!script_key_from_name("nope").has_value());
}

DG_TEST(input_script_pad_dsl) {
  const InputScriptResult parsed = parse_input_script_text(
      "# DS4 controls and mixed keyboard/pad lines\n"
      "idle\n"
      "pad cross dpad_right\n"
      "pad none\n"
      "keys left cross\n"
      "padhold options 2\n"
      "padpress circle\n"
      "press Up\n"
      "press triangle\n"
      "stick left 0.5 -0.25 2\n"
      "stick right -1 1\n"
      "trigger l2 0.25 2\n"
      "trigger r2 1\n"
      "hold l1 2\n");
  DG_CHECK(parsed.ok);
  if (!parsed.ok) {
    std::fprintf(stderr, "    script error: %s\n", parsed.error.c_str());
    return;
  }
  DG_CHECK_EQ(parsed.frames.size(), std::size_t{20});
  const auto cross_mask =
      dg::input::pad_button_mask(dg::input::PadButton::ButtonA);
  const auto dpad_right_mask =
      dg::input::pad_button_mask(dg::input::PadButton::DpadEast);
  DG_CHECK(!parsed.frames[0].gamepad.connected);
  DG_CHECK(parsed.frames[1].gamepad.connected);
  DG_CHECK_EQ(parsed.frames[1].gamepad.buttons,
              cross_mask | dpad_right_mask);
  DG_CHECK(!parsed.frames[2].gamepad.connected);
  DG_CHECK_EQ(parsed.frames[3].keyboard.bits,
              dg::input::key_bit(dg::input::Key::Left));
  DG_CHECK_EQ(parsed.frames[3].gamepad.buttons, cross_mask);
  // padhold options 2 -> frames 4,5 (ButtonEscape).
  const auto options_mask =
      dg::input::pad_button_mask(dg::input::PadButton::ButtonEscape);
  DG_CHECK_EQ(parsed.frames[4].gamepad.buttons, options_mask);
  DG_CHECK_EQ(parsed.frames[5].gamepad.buttons, options_mask);
  // padpress circle -> down frame then neutral.
  DG_CHECK_EQ(parsed.frames[6].gamepad.buttons,
              dg::input::pad_button_mask(dg::input::PadButton::ButtonB));
  DG_CHECK(!parsed.frames[7].gamepad.connected);
  // press Up (keyboard) then press triangle (pad).
  DG_CHECK_EQ(parsed.frames[8].keyboard.bits,
              dg::input::key_bit(dg::input::Key::Up));
  DG_CHECK(!parsed.frames[8].gamepad.connected);
  DG_CHECK_EQ(parsed.frames[10].gamepad.buttons,
              dg::input::pad_button_mask(dg::input::PadButton::ButtonY));
  // stick left 0.5 -0.25 2 -> frames 12,13.
  DG_CHECK(parsed.frames[12].gamepad.connected);
  DG_CHECK_NEAR(parsed.frames[12].gamepad.left_stick.x, 0.5f, 1e-6f);
  DG_CHECK_NEAR(parsed.frames[12].gamepad.left_stick.y, -0.25f, 1e-6f);
  DG_CHECK_NEAR(parsed.frames[13].gamepad.left_stick.x, 0.5f, 1e-6f);
  // stick right -1 1 -> frame 14.
  DG_CHECK_NEAR(parsed.frames[14].gamepad.right_stick.x, -1.0f, 1e-6f);
  DG_CHECK_NEAR(parsed.frames[14].gamepad.right_stick.y, 1.0f, 1e-6f);
  // trigger l2 0.25 2 -> frames 15,16; r2 1 -> frame 17.
  DG_CHECK_NEAR(parsed.frames[15].gamepad.left_trigger, 0.25f, 1e-6f);
  DG_CHECK_NEAR(parsed.frames[16].gamepad.left_trigger, 0.25f, 1e-6f);
  DG_CHECK_NEAR(parsed.frames[17].gamepad.right_trigger, 1.0f, 1e-6f);
  // hold l1 2 -> frames 18,19.
  const auto l1_mask =
      dg::input::pad_button_mask(dg::input::PadButton::LeftBumper);
  DG_CHECK_EQ(parsed.frames[18].gamepad.buttons, l1_mask);
  DG_CHECK_EQ(parsed.frames[19].gamepad.buttons, l1_mask);

  DG_CHECK(*script_pad_control_from_name("CROSS") ==
           ScriptPadControl::Cross);
  DG_CHECK(*script_pad_control_from_name("dpad-up") ==
           ScriptPadControl::DpadUp);
  DG_CHECK(!script_pad_control_from_name("touchpad").has_value());
  DG_CHECK(!script_pad_control_from_name("share").has_value());
  DG_CHECK_EQ(std::string(script_pad_control_name(ScriptPadControl::Options)),
              std::string("options"));

  DG_CHECK(!parse_input_script_text("pad touchpad\n").ok);
  DG_CHECK(!parse_input_script_text("press share\n").ok);
  DG_CHECK(!parse_input_script_text("pad Up\n").ok);
  DG_CHECK(!parse_input_script_text("padhold options 0\n").ok);
  DG_CHECK(!parse_input_script_text("padpress\n").ok);
  DG_CHECK(!parse_input_script_text("stick middle 0 0\n").ok);
  DG_CHECK(!parse_input_script_text("stick left 2 0\n").ok);
  DG_CHECK(!parse_input_script_text("stick left nan 0\n").ok);
  DG_CHECK(!parse_input_script_text("stick left 0 0 0\n").ok);
  DG_CHECK(!parse_input_script_text("trigger l2 1.5\n").ok);
  DG_CHECK(!parse_input_script_text("trigger l2 -0.1\n").ok);
  DG_CHECK(!parse_input_script_text("trigger l3 0.5\n").ok);
  DG_CHECK(!parse_input_script_text("trigger r2 0.5 0\n").ok);
}

// ---------------------------------------------------------------------------
// Deterministic sessions / traces / golden artifacts
// ---------------------------------------------------------------------------

DG_TEST(headless_session_deterministic_and_trace_shape) {
  const TempDir tmp("determinism");
  AppOptions options = fast_session_options();
  options.ticks = 24;
  options.trace_path = tmp.file("trace.txt");
  options.golden_path = tmp.file("golden.txt");
  const RuntimeRunResult first = run_runtime_session(options);
  DG_CHECK(first.ok);
  DG_CHECK_EQ(first.exit_code, 0);
  if (!first.ok) {
    std::fprintf(stderr, "    session error: %s\n", first.error.c_str());
    return;
  }
  DG_CHECK_EQ(first.ticks_run, std::uint64_t{24});
  DG_CHECK_EQ(first.final_state, std::string("title"));
  DG_CHECK_EQ(first.final_stack, std::string("title"));
  DG_CHECK(first.boot_title_reached);
  DG_CHECK_EQ(first.boot_phase, std::string("Title"));
  DG_CHECK_EQ(first.boot_error_code, std::string("None"));
  DG_CHECK_EQ(first.backend, std::string("software"));
  DG_CHECK_EQ(first.scene_frames, std::uint64_t{24});
  DG_CHECK_EQ(first.render_frames, std::uint64_t{24});
  DG_CHECK(first.render_draw_calls > 0);
  DG_CHECK(first.render_triangles > 0);
  DG_CHECK_EQ(first.audio_blocks, std::uint64_t{24});
  DG_CHECK_EQ(first.audio_frames, std::uint64_t{24 * 800});
  DG_CHECK_NEAR(first.audio_peak, 0.0, 1e-9);
  DG_CHECK_EQ(first.framebuffer_sha256.size(), std::size_t{64});
  DG_CHECK_EQ(first.framebuffer_width, std::uint32_t{160});
  DG_CHECK_EQ(first.framebuffer_height, std::uint32_t{90});
  DG_CHECK_EQ(first.trace_sha256, dg::runtime::sha256Hex(first.trace_text));
  DG_CHECK(first.trace_text.compare(0, 20, "dg_runtime_trace_v1\n") == 0);
  DG_CHECK(first.golden_text.compare(0, 21, "dg_runtime_golden_v1\n") == 0);
  DG_CHECK(count_lines_starting_with(first.trace_text, "tick=") == 24);
  DG_CHECK(first.trace_text.find("assets status=none") != std::string::npos);
  DG_CHECK(first.trace_text.find("summary ticks_run=24") != std::string::npos);
  DG_CHECK(first.trace_text.find("boot_phase=Title") != std::string::npos);
  // Trace must not leak absolute host paths.
  DG_CHECK(first.trace_text.find(tmp.str()) == std::string::npos);
  DG_CHECK(first.trace_text.find(repo_root()) == std::string::npos);

  // Golden manifest key/value integrity.
  std::string value;
  DG_CHECK(golden_has_key(first.golden_text, "trace_sha256", &value));
  DG_CHECK_EQ(value, first.trace_sha256);
  DG_CHECK(golden_has_key(first.golden_text, "ticks_run", &value));
  DG_CHECK_EQ(value, std::string("24"));
  DG_CHECK(golden_has_key(first.golden_text, "final_state", &value));
  DG_CHECK_EQ(value, std::string("title"));
  DG_CHECK(golden_has_key(first.golden_text, "framebuffer_sha256", &value));
  DG_CHECK_EQ(value, first.framebuffer_sha256);
  DG_CHECK_EQ(count_occurrences(first.golden_text, "trace_sha256="), std::size_t{1});

  // Files written match in-memory artifacts.
  DG_CHECK(file_exists(options.trace_path));
  DG_CHECK(file_exists(options.golden_path));
  DG_CHECK_EQ(read_text(options.trace_path), first.trace_text);
  DG_CHECK_EQ(read_text(options.golden_path), first.golden_text);

  // Second identical run produces identical artifacts.
  AppOptions second_opts = options;
  second_opts.trace_path.clear();
  second_opts.golden_path.clear();
  const RuntimeRunResult second = run_runtime_session(second_opts);
  DG_CHECK(second.ok);
  DG_CHECK_EQ(second.trace_sha256, first.trace_sha256);
  DG_CHECK_EQ(second.golden_text, first.golden_text);
  DG_CHECK_EQ(second.framebuffer_sha256, first.framebuffer_sha256);
  DG_CHECK_EQ(second.boot_trace_hash, first.boot_trace_hash);

  // boot_trace_hash is stable across processes/runs (g06 FNV-1a 64-bit, 16 hex
  // chars).
  DG_CHECK_EQ(first.boot_trace_hash.size(), std::size_t{16});
  DG_CHECK(first.boot_trace_entries > 0);
}

DG_TEST(golden_emit_verify_and_mismatch_exit_codes) {
  const TempDir tmp("golden");
  const std::string trace_path = tmp.file("run.trace");
  const std::string golden_path = tmp.file("run.golden");
  const std::vector<std::string> args = {
      "--no-telemetry",
      "--data-root",
      repo_root(),
      "--skip-boot-flow",
      "--skip-splash",
      "--ticks",
      "18",
      "--width",
      "128",
      "--height",
      "72",
      "--trace",
      trace_path,
      "--golden",
      golden_path,
  };
  const AppRun emit = run_app(args);
  DG_CHECK_EQ(emit.code, 0);
  DG_CHECK(file_exists(trace_path));
  DG_CHECK(file_exists(golden_path));
  DG_CHECK(emit.out.find("golden=written") != std::string::npos);
  DG_CHECK(emit.out.find("ticks_run=18") != std::string::npos);
  DG_CHECK(emit.out.find("final_state=title") != std::string::npos);

  std::vector<std::string> verify_args = args;
  // Replace --trace/--golden paths with --verify-golden; keep all flags.
  std::vector<std::string> verify;
  for (std::size_t i = 0; i < verify_args.size(); ++i) {
    if (verify_args[i] == "--trace") {
      ++i;
      continue;
    }
    if (verify_args[i] == "--golden") {
      ++i;
      continue;
    }
    verify.push_back(verify_args[i]);
  }
  verify.push_back("--verify-golden");
  verify.push_back(golden_path);
  const AppRun verified = run_app(verify);
  DG_CHECK_EQ(verified.code, 0);
  DG_CHECK(verified.out.find("golden=verified") != std::string::npos);

  // Tampered golden must fail with exit code 3 and identify the key.
  std::string golden = read_text(golden_path);
  const std::size_t score_pos = golden.find("score=");
  DG_CHECK(score_pos != std::string::npos);
  if (score_pos != std::string::npos) {
    const std::size_t line_end = golden.find('\n', score_pos);
    golden.replace(score_pos, line_end - score_pos, "score=999");
    DG_CHECK(write_text(golden_path, golden));
    const AppRun mismatch = run_app(verify);
    DG_CHECK_EQ(mismatch.code, 3);
    DG_CHECK(mismatch.err.find("golden mismatch") != std::string::npos);
    DG_CHECK(mismatch.err.find("score") != std::string::npos);
    DG_CHECK(mismatch.out.find("golden=mismatch") != std::string::npos);
  }

  // Missing golden file is a runtime error (exit 1).
  std::vector<std::string> missing_verify = verify;
  missing_verify.back() = tmp.file("missing.golden");
  const AppRun missing = run_app(missing_verify);
  DG_CHECK_EQ(missing.code, 1);
  DG_CHECK(missing.err.find("failed to read golden") != std::string::npos);
}

DG_TEST(golden_compare_unit) {
  const std::string base = "dg_runtime_golden_v1\ntrace_sha256=aa\nscore=10\n";
  DG_CHECK(compare_golden_manifests(base, base).empty());
  const std::string crlf =
      "dg_runtime_golden_v1\r\ntrace_sha256=aa\r\nscore=10\r\n";
  DG_CHECK(compare_golden_manifests(base, crlf).empty());
  const std::string changed =
      "dg_runtime_golden_v1\ntrace_sha256=aa\nscore=20\n";
  const std::string diff = compare_golden_manifests(base, changed);
  DG_CHECK(diff.find("key 'score' expected=10 actual=20") != std::string::npos);
  const std::string missing =
      "dg_runtime_golden_v1\ntrace_sha256=aa\n";
  DG_CHECK(compare_golden_manifests(base, missing).find("missing key 'score'") !=
           std::string::npos);
  const std::string extra =
      "dg_runtime_golden_v1\ntrace_sha256=aa\nscore=10\nbonus=1\n";
  DG_CHECK(compare_golden_manifests(base, extra).find("unexpected key 'bonus'") !=
           std::string::npos);
  const std::string header = "other_header\ntrace_sha256=aa\nscore=10\n";
  DG_CHECK(compare_golden_manifests(base, header).find("header expected=") !=
           std::string::npos);
}

DG_TEST(script_drives_boot_gameplay_pause_settings) {
  const TempDir tmp("script");
  const std::string script_path = tmp.file("flow.script");
  const std::string script =
      "idle 4\n"
      "press confirm\n"   // tick 5: title -> NewGame -> gameplay
      "press confirm\n"   // tick 7: gameplay confirm -> score 10
      "press confirm\n"   // tick 9: gameplay confirm -> score 20
      "press menu\n"      // tick 11: gameplay -> pause pushed
      "press down\n"      // tick 13: pause selection -> Settings
      "press confirm\n"   // tick 15: pause confirm -> settings overlay
      "press down\n"      // tick 17: settings toggle
      "press confirm\n"   // tick 19: settings close -> pause
      "press cancel\n"    // tick 21: pause resume -> gameplay
      "press confirm\n"   // tick 23: gameplay confirm -> score 30
      "idle 2\n";
  DG_CHECK(write_text(script_path, script));

  AppOptions options = fast_session_options();
  options.ticks = 30;
  options.script_path = script_path;
  options.trace_path = tmp.file("flow.trace");
  const RuntimeRunResult res = run_runtime_session(options);
  DG_CHECK(res.ok);
  if (!res.ok) {
    std::fprintf(stderr, "    session error: %s\n", res.error.c_str());
    return;
  }
  DG_CHECK_EQ(res.exit_code, 0);
  DG_CHECK_EQ(res.ticks_run, std::uint64_t{30});
  DG_CHECK_EQ(res.final_state, std::string("gameplay"));
  DG_CHECK_EQ(res.final_stack, std::string("gameplay"));
  DG_CHECK_EQ(res.score, std::uint64_t{30});
  DG_CHECK_EQ(res.confirms, std::uint64_t{4});  // 3 gameplay + 1 pause select
  DG_CHECK_EQ(res.cancels, std::uint64_t{1});   // pause resume
  DG_CHECK_EQ(res.pause_opens, std::uint64_t{1});
  DG_CHECK_EQ(res.settings_opens, std::uint64_t{1});
  DG_CHECK_EQ(res.title_actions, std::uint64_t{1});
  DG_CHECK_EQ(res.last_title_action, std::string("NewGame"));
  DG_CHECK(res.entered_gameplay);
  DG_CHECK(res.opened_pause);
  DG_CHECK(res.opened_settings);
  DG_CHECK_EQ(res.last_ui_event, std::string("gameplay_confirm"));
  DG_CHECK(res.gameplay_ticks > 0);
  DG_CHECK_EQ(res.audio_blocks, std::uint64_t{30});
  DG_CHECK_EQ(res.audio_frames, std::uint64_t{30 * 800});
  // The recovered cue manifest is loaded, but no converted WAV assets are
  // supplied: 6 confirm + 1 cancel cues truthfully report AssetUnavailable and
  // no audio is synthesized.
  DG_CHECK(res.audio_manifest_loaded);
  DG_CHECK_EQ(res.audio_cue_requests, std::uint64_t{7});
  DG_CHECK_EQ(res.audio_missing_assets, std::uint64_t{7});
  DG_CHECK_EQ(res.audio_one_shots, std::uint64_t{0});
  DG_CHECK_EQ(res.audio_nonzero_blocks, std::uint64_t{0});
  DG_CHECK_NEAR(res.audio_peak, 0.0, 1e-9);
  DG_CHECK_EQ(res.audio_last_cue, std::string("se/ClickButton"));
  DG_CHECK_EQ(res.audio_last_status, std::string("AssetUnavailable"));
  DG_CHECK_EQ(res.render_frames, std::uint64_t{30});
  DG_CHECK(res.scene_frames == 30);
  DG_CHECK(res.framebuffer_sha256.size() == 64);

  // Trace encodes state/action transitions and audio activity per tick.
  DG_CHECK(res.trace_text.find("tick=000005 state=gameplay") != std::string::npos);
  DG_CHECK(res.trace_text.find("action=NewGame") != std::string::npos);
  DG_CHECK(res.trace_text.find("state=pause") != std::string::npos);
  DG_CHECK(res.trace_text.find("state=settings") != std::string::npos);
  DG_CHECK(res.trace_text.find("audio_nz=0") != std::string::npos);
  DG_CHECK(res.trace_text.find("audio_nz=1") == std::string::npos);
  DG_CHECK(count_lines_starting_with(res.trace_text, "tick=") == 30);
  DG_CHECK(res.trace_text.find("summary_audio blocks=30") != std::string::npos);
  DG_CHECK(res.trace_text.find("one_shots=0") != std::string::npos);
  DG_CHECK(res.trace_text.find("cue_requests=7 missing_assets=7") !=
           std::string::npos);
  DG_CHECK(res.trace_text.find("last_status=AssetUnavailable") !=
           std::string::npos);

  std::string value;
  DG_CHECK(golden_has_key(res.golden_text, "score", &value));
  DG_CHECK_EQ(value, std::string("30"));
  DG_CHECK(golden_has_key(res.golden_text, "pause_opens", &value));
  DG_CHECK_EQ(value, std::string("1"));
  DG_CHECK(golden_has_key(res.golden_text, "settings_opens", &value));
  DG_CHECK_EQ(value, std::string("1"));
  DG_CHECK(golden_has_key(res.golden_text, "audio_one_shots", &value));
  DG_CHECK_EQ(value, std::string("0"));
  DG_CHECK(file_exists(options.trace_path));
  DG_CHECK_EQ(read_text(options.trace_path), res.trace_text);

  // A different input script changes the deterministic trace hash.
  const std::string script2_path = tmp.file("flow2.script");
  DG_CHECK(write_text(script2_path, script + "press confirm\nidle 2\n"));
  AppOptions options2 = options;
  options2.script_path = script2_path;
  options2.ticks = 33;
  options2.trace_path.clear();
  const RuntimeRunResult res2 = run_runtime_session(options2);
  DG_CHECK(res2.ok);
  DG_CHECK_EQ(res2.score, std::uint64_t{40});
  DG_CHECK(res2.trace_sha256 != res.trace_sha256);
  DG_CHECK_EQ(res2.framebuffer_sha256 != res.framebuffer_sha256, true);
}

DG_TEST(parity_jsonl_trace_contract_and_rng_probe) {
  const TempDir tmp("parity");
  const std::string script_path = tmp.file("ds4.script");
  const std::string script =
      "idle 3\n"
      "padpress cross\n"     // tick 5: title -> gameplay
      "idle 1\n"
      "stick left 0.5 -0.25 2\n"
      "trigger r2 0.75 2\n"
      "padhold l1 2\n"
      "press cross\n"        // tick 13: gameplay confirm -> score 10
      "padpress options\n"   // tick 15: gameplay -> pause
      "padpress circle\n"    // tick 17: pause cancel -> gameplay
      "padpress cross\n"     // tick 19: gameplay confirm -> score 20
      "idle 20\n";
  DG_CHECK(write_text(script_path, script));

  AppOptions options = fast_session_options();
  options.ticks = 30;
  options.script_path = script_path;
  options.jsonl_trace_path = tmp.file("trace.jsonl");
  options.scenario = "parity_jsonl_contract";
  options.seed = 42;
  options.rng_probe = 3;
  const RuntimeRunResult first = run_runtime_session(options);
  DG_CHECK(first.ok);
  if (!first.ok) {
    std::fprintf(stderr, "    session error: %s\n", first.error.c_str());
    return;
  }
  DG_CHECK(first.jsonl_trace_written);
  DG_CHECK_EQ(read_text(options.jsonl_trace_path), first.jsonl_trace_text);
  DG_CHECK_EQ(first.jsonl_trace_sha256,
              dg::runtime::sha256Hex(first.jsonl_trace_text));
  DG_CHECK_EQ(count_occurrences(first.jsonl_trace_text, "\n"),
              first.jsonl_records);
  DG_CHECK(first.jsonl_records > 40);
  DG_CHECK(first.jsonl_trace_text.rfind(
               "{\"backend\":\"software\",\"fixed_dt\":0.016667,\"height\":90,"
               "\"input_script_frames\":40,",
               0) == 0);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"input_script_sha256\":\"-\"") == std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"scenario\":\"parity_jsonl_contract\"") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"seed\":42") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"source\":\"host\"") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"synthetic\":true") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "{\"draw\":1,\"schema\":\"dg-parity-trace-v1\",\"seq\":1,"
               "\"stream\":\"parity_probe\",\"tick\":0,\"type\":\"rng\","
               "\"value\":\"13679457532755275413\"}") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "{\"draw\":2,\"schema\":\"dg-parity-trace-v1\",\"seq\":2,"
               "\"stream\":\"parity_probe\",\"tick\":0,\"type\":\"rng\","
               "\"value\":\"2949826092126892291\"}") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "{\"draw\":3,\"schema\":\"dg-parity-trace-v1\",\"seq\":3,"
               "\"stream\":\"parity_probe\",\"tick\":0,\"type\":\"rng\","
               "\"value\":\"5139283748462763858\"}") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"pad_buttons\":[\"cross\"],\"repeated\":[]") !=
           std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"left_stick\":[0.5,-0.25]") !=
           std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"triggers\":[0,0.75]") !=
           std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"pad_buttons\":[\"l1\"]") !=
           std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"cue\":\"ui_confirm\"") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"cue\":\"ui_cancel\"") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"type\":\"state_transition\"") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"type\":\"screen\"") !=
           std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"type\":\"score\",\"value\":10}") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"type\":\"score\",\"value\":20}") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find(
               "\"final_state\":\"gameplay\"") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"type\":\"summary\"") !=
           std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"rng_draws\":3") != std::string::npos);
  DG_CHECK(first.jsonl_trace_text.find("\"record_counts\":{\"audio_cue\":") !=
           std::string::npos);

  // Same options produce byte-identical JSONL; a different seed changes the
  // probe draws and therefore the hash.
  AppOptions again = options;
  again.jsonl_trace_path = tmp.file("trace2.jsonl");
  const RuntimeRunResult second = run_runtime_session(again);
  DG_CHECK(second.ok);
  DG_CHECK(second.jsonl_trace_written);
  DG_CHECK_EQ(read_text(again.jsonl_trace_path), first.jsonl_trace_text);
  DG_CHECK_EQ(second.jsonl_trace_text, first.jsonl_trace_text);
  DG_CHECK_EQ(second.jsonl_trace_sha256, first.jsonl_trace_sha256);

  AppOptions reseeded = options;
  reseeded.jsonl_trace_path = tmp.file("trace3.jsonl");
  reseeded.seed = 43;
  const RuntimeRunResult third = run_runtime_session(reseeded);
  DG_CHECK(third.ok);
  DG_CHECK(third.jsonl_trace_written);
  DG_CHECK(third.jsonl_trace_sha256 != first.jsonl_trace_sha256);
  DG_CHECK(third.jsonl_trace_text.find("13679457532755275413") ==
           std::string::npos);

  // Without --jsonl-trace no JSONL document is produced.
  AppOptions disabled = fast_session_options();
  disabled.ticks = 2;
  const RuntimeRunResult none = run_runtime_session(disabled);
  DG_CHECK(none.ok);
  DG_CHECK(none.jsonl_trace_text.empty());
  DG_CHECK_EQ(none.jsonl_records, std::uint64_t{0});
}

DG_TEST(software_vs_null_backend_and_framebuffer) {
  const TempDir tmp("render");
  AppOptions software = fast_session_options();
  software.ticks = 12;
  software.width = 96;
  software.height = 54;
  software.framebuffer_path = tmp.file("final.ppm");
  const RuntimeRunResult sw = run_runtime_session(software);
  DG_CHECK(sw.ok);
  if (!sw.ok) {
    std::fprintf(stderr, "    session error: %s\n", sw.error.c_str());
    return;
  }
  DG_CHECK_EQ(sw.backend, std::string("software"));
  DG_CHECK_EQ(sw.scene_frames, std::uint64_t{12});
  DG_CHECK_EQ(sw.render_frames, std::uint64_t{12});
  DG_CHECK(sw.render_draw_calls > 0);
  DG_CHECK(sw.render_triangles > 0);
  DG_CHECK_EQ(sw.framebuffer_width, std::uint32_t{96});
  DG_CHECK_EQ(sw.framebuffer_height, std::uint32_t{54});
  DG_CHECK_EQ(sw.framebuffer_sha256.size(), std::size_t{64});
  DG_CHECK(sw.framebuffer_sha256.find('-') == std::string::npos);
  DG_CHECK(sw.framebuffer_saved);
  DG_CHECK(file_exists(software.framebuffer_path));
  const std::vector<std::uint8_t> ppm = read_bytes(software.framebuffer_path);
  DG_CHECK(ppm.size() > 16);
  DG_CHECK(ppm.size() >= 3 && ppm[0] == 'P' && ppm[1] == '6' &&
           ppm[2] == '\n');

  // PNG output path is selected by extension.
  AppOptions png_opts = software;
  png_opts.framebuffer_path = tmp.file("final.png");
  const RuntimeRunResult png_run = run_runtime_session(png_opts);
  DG_CHECK(png_run.ok);
  DG_CHECK(png_run.framebuffer_saved);
  DG_CHECK_EQ(png_run.framebuffer_sha256, sw.framebuffer_sha256);
  const std::vector<std::uint8_t> png = read_bytes(png_opts.framebuffer_path);
  const std::uint8_t png_sig[8] = {0x89, 'P', 'N', 'G', 0x0D, 0x0A, 0x1A, 0x0A};
  DG_CHECK(png.size() > 8);
  if (png.size() > 8) {
    DG_CHECK(std::equal(png.begin(), png.begin() + 8, png_sig));
  }

  AppOptions null_opts = software;
  null_opts.backend = AppBackend::Null;
  null_opts.framebuffer_path.clear();
  const RuntimeRunResult nl = run_runtime_session(null_opts);
  DG_CHECK(nl.ok);
  if (nl.ok) {
    DG_CHECK_EQ(nl.backend, std::string("null"));
    DG_CHECK_EQ(nl.scene_frames, std::uint64_t{12});
    DG_CHECK_EQ(nl.render_frames, std::uint64_t{12});
    // Null backend still validates and counts the same draw commands.
    DG_CHECK_EQ(nl.render_draw_calls, sw.render_draw_calls);
    DG_CHECK_EQ(nl.render_triangles, sw.render_triangles);
    DG_CHECK_EQ(nl.framebuffer_sha256, std::string("-"));
    DG_CHECK_EQ(nl.framebuffer_width, std::uint32_t{0});
    DG_CHECK_EQ(nl.framebuffer_height, std::uint32_t{0});
    DG_CHECK(!nl.framebuffer_saved);
    DG_CHECK_EQ(nl.final_state, sw.final_state);
    DG_CHECK_EQ(nl.audio_frames, sw.audio_frames);
    DG_CHECK(nl.trace_text.find("summary_render backend=null ") !=
             std::string::npos);
  }

  // Framebuffer path with the null backend is rejected at runtime too.
  AppOptions bad = null_opts;
  bad.framebuffer_path = tmp.file("bad.ppm");
  const RuntimeRunResult bad_run = run_runtime_session(bad);
  DG_CHECK(!bad_run.ok);
  DG_CHECK_EQ(bad_run.exit_code, 1);
  DG_CHECK(bad_run.error.find("--framebuffer requires --backend software") !=
           std::string::npos);
}

DG_TEST(disk_persistence_boot_roundtrip) {
  const TempDir tmp("persist");
  const std::string save_dir = tmp.file("save_root");
  const std::string script_path = tmp.file("boot_flow.script");
  std::string script = "idle 52\n";
  for (int i = 0; i < 22; ++i) {
    script += "press confirm\n";
  }
  DG_CHECK(write_text(script_path, script));

  AppOptions first_opts;
  first_opts.ticks = 100;
  first_opts.width = 96;
  first_opts.height = 54;
  first_opts.data_root = repo_root();
  first_opts.save_dir = save_dir;
  first_opts.script_path = script_path;
  first_opts.backend = AppBackend::Software;
  const RuntimeRunResult first = run_runtime_session(first_opts);
  DG_CHECK(first.ok);
  if (!first.ok) {
    std::fprintf(stderr, "    first run error: %s\n", first.error.c_str());
    return;
  }
  DG_CHECK(first.persistence_disk);
  DG_CHECK_EQ(first.save_store_loads, std::uint64_t{1});
  DG_CHECK(first.boot_flow_persisted);
  DG_CHECK(first.boot_title_reached);
  DG_CHECK(first.entered_gameplay);
  DG_CHECK_EQ(first.boot_error_code, std::string("None"));
  DG_CHECK(first.save_store_saves >= 2);
  DG_CHECK(first.boot_save_writes == first.save_store_saves);
  DG_CHECK(!first.boot_active_language.empty());
  // Recovered BCS layout: raw GVAS SystemData.sav + GameUserSettings.ini at
  // the save root; the legacy r28 save/system.sav + config/settings.sav layout
  // is no longer written.
  DG_CHECK(file_exists(save_dir + "/SystemData.sav"));
  DG_CHECK(file_exists(save_dir + "/GameUserSettings.ini"));
  DG_CHECK(!file_exists(save_dir + "/save/system.sav"));
  DG_CHECK(!file_exists(save_dir + "/config/settings.sav"));
  DG_CHECK(first.bcs_system_present);
  // Live original writer value for a fresh BCS_SystemSaveGame is
  // SaveDataVersion=1 (literal 1 at 0x144dbf86a, live capture sha 7f28e230).
  DG_CHECK_EQ(first.bcs_system_version, 1);
  DG_CHECK(!first.bcs_refused_overwrite_newer);
  DG_CHECK(!first.bcs_settings_file_found);
  DG_CHECK(!first.bcs_settings_parse_ok);
  DG_CHECK(first.bcs_settings_written);
  DG_CHECK_EQ(first.settings_sound_volume_master, 100);
  DG_CHECK_EQ(first.settings_move_key_preset, std::string("WASD"));
  DG_CHECK_EQ(first.last_save_detail,
              std::string("bcs:SystemData.sav version=1 culture=") +
                  first.boot_active_language);
  const std::string sav_bytes = read_text(save_dir + "/SystemData.sav");
  DG_CHECK(sav_bytes.size() > 100);
  DG_CHECK(sav_bytes.compare(0, 4, "GVAS") == 0);
  const std::string ini_text = read_text(save_dir + "/GameUserSettings.ini");
  DG_CHECK(ini_text.find("[/Script/Bacchus.BCS_GameUserSettings]") !=
           std::string::npos);
  DG_CHECK(ini_text.find("SoundVolumeMaster=100") != std::string::npos);
  DG_CHECK(ini_text.find("MoveKeyPreset=WASD") != std::string::npos);
  DG_CHECK(first.trace_text.find("summary_save kind=disk loads=1 saves=") !=
           std::string::npos);
  DG_CHECK(first.trace_text.find("system_present=1 system_version=1 "
                                 "refused_newer=0 settings_found=0 "
                                 "settings_parse_ok=0 settings_recovered=0 "
                                 "settings_written=1 settings_unknown=0") !=
           std::string::npos);
  DG_CHECK(first.trace_text.find("state=language_select") != std::string::npos);
  DG_CHECK(first.trace_text.find("boot ") != std::string::npos);
  DG_CHECK(first.trace_text.find("language_select") != std::string::npos);

  AppOptions second_opts = first_opts;
  second_opts.ticks = 20;
  second_opts.script_path.clear();
  const RuntimeRunResult second = run_runtime_session(second_opts);
  DG_CHECK(second.ok);
  if (!second.ok) {
    std::fprintf(stderr, "    second run error: %s\n", second.error.c_str());
    return;
  }
  DG_CHECK(second.persistence_disk);
  DG_CHECK_EQ(second.save_store_loads, std::uint64_t{1});
  DG_CHECK_EQ(second.save_store_saves, std::uint64_t{0});
  DG_CHECK(!second.boot_flow_persisted);
  DG_CHECK(second.boot_title_reached);
  DG_CHECK_EQ(second.final_state, std::string("title"));
  DG_CHECK_EQ(second.boot_error_code, std::string("None"));
  DG_CHECK_EQ(second.boot_active_language, first.boot_active_language);
  DG_CHECK_EQ(second.initial_boot_language, first.initial_boot_language);
  DG_CHECK(second.bcs_system_present);
  DG_CHECK_EQ(second.bcs_system_version, 1);
  DG_CHECK(second.bcs_settings_file_found);
  DG_CHECK(second.bcs_settings_parse_ok);
  DG_CHECK(!second.bcs_settings_written);
  DG_CHECK(second.trace_text.find("state=language_select") ==
           std::string::npos);
  DG_CHECK(second.trace_text.find("state=loading") != std::string::npos);
  DG_CHECK(second.trace_text.find("state=title") != std::string::npos);
  DG_CHECK(second.trace_text.find("summary_save kind=disk loads=1 saves=0") !=
           std::string::npos);
  DG_CHECK(second.trace_text.find("system_present=1 system_version=1 "
                                  "refused_newer=0 settings_found=1 "
                                  "settings_parse_ok=1 settings_recovered=0 "
                                  "settings_written=0 settings_unknown=0") !=
           std::string::npos);
  // Subsequent runs are deterministic against the same saved state.
  const RuntimeRunResult third = run_runtime_session(second_opts);
  DG_CHECK(third.ok);
  DG_CHECK_EQ(third.trace_sha256, second.trace_sha256);
}

DG_TEST(asset_registry_mount_probe_strict_and_fallback) {
  const std::string fixture = DG_RUNTIME_APP_ASSET_FIXTURE_DIR;
  if (fixture.empty() || !file_exists(fixture + "/manifest.json")) {
    std::fprintf(stderr,
                 "    asset fixture unavailable (Python3 missing at configure?)\n");
    return;
  }
  // Independent SHA-256 of the deterministic 10,000-byte stream probe.
  std::vector<std::uint8_t> probe(10000);
  for (std::size_t i = 0; i < probe.size(); ++i) {
    probe[i] = static_cast<std::uint8_t>((i * 31 + 7) & 0xFF);
  }
  const std::string expected_sha =
      dg::runtime::sha256Hex(probe.data(), probe.size());

  AppOptions options = fast_session_options();
  options.ticks = 40;
  options.assets_dir = fixture;
  options.manifest_name = "manifest.json";
  options.strict_assets = false;
  options.asset_probe = "testdata/stream/probe";
  const RuntimeRunResult res = run_runtime_session(options);
  DG_CHECK(res.ok);
  if (!res.ok) {
    std::fprintf(stderr, "    asset session error: %s\n", res.error.c_str());
    return;
  }
  DG_CHECK(res.assets_mounted);
  DG_CHECK(!res.strict_assets);
  DG_CHECK(res.asset_probe_ok);
  DG_CHECK_EQ(res.asset_probe_size, std::uint64_t{10000});
  DG_CHECK_EQ(res.asset_probe_sha256, expected_sha);
  DG_CHECK_EQ(res.boot_error_code, std::string("None"));
  DG_CHECK(res.boot_phase != "Error");
  DG_CHECK(res.assets_trace.find("assets status=mounted") != std::string::npos);
  DG_CHECK(res.assets_trace.find("entries=") != std::string::npos);
  DG_CHECK(res.assets_trace.find("packs=") != std::string::npos);
  DG_CHECK(res.assets_trace.find("strict=0") != std::string::npos);
  DG_CHECK(res.assets_trace.find("fallback_loads=0") == std::string::npos);
  DG_CHECK(res.assets_trace.find("probe_size=10000") != std::string::npos);
  DG_CHECK(res.assets_trace.find("probe_sha256=" + expected_sha) !=
           std::string::npos);
  DG_CHECK(res.trace_text.find("assets status=mounted") != std::string::npos);

  // Strict mode: the synthetic boot logical ids are absent from the fixture,
  // so BootFlow stops in the error state with AssetMissing.
  AppOptions strict = options;
  strict.ticks = 12;
  strict.strict_assets = true;
  strict.asset_probe.clear();
  const RuntimeRunResult strict_res = run_runtime_session(strict);
  DG_CHECK(strict_res.ok);
  if (strict_res.ok) {
    DG_CHECK(strict_res.assets_mounted);
    DG_CHECK(strict_res.strict_assets);
    DG_CHECK_EQ(strict_res.boot_error_code, std::string("AssetMissing"));
    DG_CHECK_EQ(strict_res.final_state, std::string("error"));
    DG_CHECK_EQ(strict_res.boot_phase, std::string("Error"));
    DG_CHECK(!strict_res.boot_title_reached);
    DG_CHECK(strict_res.assets_trace.find("strict=1") != std::string::npos);
    DG_CHECK(strict_res.assets_trace.find("registry_loads=0") !=
             std::string::npos);
  }

  // Unknown probe entry is a runtime error through the CLI.
  const AppRun bad_probe = run_app({
      "--no-telemetry", "--data-root", repo_root(), "--assets", fixture,
      "--asset-probe", "no/such/entry", "--ticks", "2", "--width", "64",
      "--height", "36",
  });
  DG_CHECK_EQ(bad_probe.code, 1);
  DG_CHECK(bad_probe.err.find("asset probe") != std::string::npos);
}

DG_TEST(video_manifest_validation) {
  const std::string manifest =
      repo_root() + "/analysis/video/prepared_movies_manifest.json";
  DG_CHECK(file_exists(manifest));
  AppOptions options;
  options.ticks = 2;
  options.width = 64;
  options.height = 36;
  options.data_root = repo_root();
  options.video_manifest = manifest;
  const RuntimeRunResult res = run_runtime_session(options);
  DG_CHECK(res.ok);
  if (!res.ok) {
    std::fprintf(stderr, "    video session error: %s\n", res.error.c_str());
    return;
  }
  DG_CHECK(res.video_manifest_checked);
  DG_CHECK(res.video_manifest_ok);
  DG_CHECK_EQ(res.video_manifest_videos, std::uint64_t{85});
  DG_CHECK_EQ(res.video_manifest_sha256.size(), std::size_t{64});
  DG_CHECK(res.trace_text.find("summary_video checked=1 ok=1 videos=85") !=
           std::string::npos);
  DG_CHECK(res.trace_text.find("video_manifest=ok") != std::string::npos);

  const TempDir tmp("video");
  AppOptions bad = options;
  bad.video_manifest = tmp.file("missing_manifest.json");
  const RuntimeRunResult bad_res = run_runtime_session(bad);
  DG_CHECK(!bad_res.ok);
  DG_CHECK_EQ(bad_res.exit_code, 1);
  DG_CHECK(bad_res.error.find("video manifest") != std::string::npos);
  DG_CHECK(bad_res.video_manifest_checked);
  DG_CHECK(!bad_res.video_manifest_ok);
}

DG_TEST(replay_golden_verification) {
  const std::vector<std::string> base = base_args();
  std::vector<std::string> all = base;
  all.push_back("--verify-replay-golden");
  const AppRun full = run_app(all);
  DG_CHECK_EQ(full.code, 0);
  DG_CHECK(full.out.find("replay-golden: total=2 checked=2 passed=2 failed=0 ok=1") !=
           std::string::npos);
  DG_CHECK(full.out.find("entry=boot_flow passed=1") != std::string::npos);
  DG_CHECK(full.out.find("entry=avsync_manual_scheduler passed=1") !=
           std::string::npos);

  std::vector<std::string> one = base;
  one.push_back("--verify-replay-golden=boot_flow");
  const AppRun single = run_app(one);
  DG_CHECK_EQ(single.code, 0);
  DG_CHECK(single.out.find(
               "replay-golden: total=2 checked=1 passed=1 failed=0 ok=1") !=
           std::string::npos);

  std::vector<std::string> unknown = base;
  unknown.push_back("--verify-replay-golden=no_such_entry");
  const AppRun bad_entry = run_app(unknown);
  DG_CHECK_EQ(bad_entry.code, 4);
  DG_CHECK(bad_entry.err.find("replay golden verification failed") !=
           std::string::npos);

  const TempDir tmp("replay");
  std::vector<std::string> missing = {
      "--no-telemetry",
      "--verify-replay-golden",
      "--replay-golden-manifest",
      tmp.file("missing.json"),
  };
  const AppRun missing_manifest = run_app(missing);
  DG_CHECK_EQ(missing_manifest.code, 4);
  DG_CHECK(!missing_manifest.err.empty());
}

DG_TEST(self_test_action) {
  const AppRun cli = run_app({"--self-test", "--no-telemetry"});
  DG_CHECK_EQ(cli.code, 0);
  DG_CHECK(cli.out.find("[FAIL]") == std::string::npos);
  DG_CHECK(cli.out.find("session_deterministic") != std::string::npos);
  DG_CHECK(cli.out.find("self-test: passed=") != std::string::npos);

  int reported = 0;
  int reported_failed = 0;
  const dg::core::SelfTestResult result = run_runtime_app_self_tests(
      [&](std::string_view, bool ok, std::string_view) {
        ++reported;
        if (!ok) {
          ++reported_failed;
        }
      });
  DG_CHECK(result.ok());
  DG_CHECK(result.failed == 0);
  DG_CHECK(result.passed >= 7);
  DG_CHECK_EQ(reported, result.total());
  DG_CHECK_EQ(reported_failed, 0);
}

DG_TEST(telemetry_and_log_files) {
  const TempDir tmp("telemetry");
  const std::string telemetry_path = tmp.file("telemetry.log");
  const std::string log_path = tmp.file("runtime.log");
  const AppRun run = run_app({
      "--ticks", "8",
      "--skip-boot-flow",
      "--skip-splash",
      "--width", "96",
      "--height", "54",
      "--data-root", repo_root(),
      "--telemetry-file", telemetry_path,
      "--log-file", log_path,
      "--log-level", "debug",
  });
  DG_CHECK_EQ(run.code, 0);
  DG_CHECK(run.out.find("ticks_run=8") != std::string::npos);
  DG_CHECK(file_exists(telemetry_path));
  DG_CHECK(file_exists(log_path));
  const std::string telemetry = read_text(telemetry_path);
  DG_CHECK(telemetry.find("MILESTONE name=process_start") != std::string::npos);
  DG_CHECK(telemetry.find("MILESTONE name=startup_complete") !=
           std::string::npos);
  // Disabled telemetry must not create the file.
  const std::string disabled_path = tmp.file("disabled.log");
  const AppRun disabled = run_app({
      "--ticks", "4",
      "--width", "64",
      "--height", "36",
      "--data-root", repo_root(),
      "--no-telemetry",
      "--telemetry-file", disabled_path,
  });
  DG_CHECK_EQ(disabled.code, 0);
  DG_CHECK(!file_exists(disabled_path));
}

DG_TEST(runtime_error_exit_codes) {
  const TempDir tmp("errors");
  const AppRun bad_script = run_app({
      "--no-telemetry", "--data-root", repo_root(),
      "--script", tmp.file("missing.script"),
      "--ticks", "4", "--width", "64", "--height", "36",
  });
  DG_CHECK_EQ(bad_script.code, 1);
  DG_CHECK(bad_script.err.find("input script error") != std::string::npos);

  const AppRun bad_data = run_app({
      "--no-telemetry",
      "--data-root", tmp.file("no_such_data_root"),
      "--ticks", "2", "--width", "64", "--height", "36",
  });
  DG_CHECK_EQ(bad_data.code, 1);
  DG_CHECK(bad_data.err.find("localization") != std::string::npos);

  const AppRun bad_assets = run_app({
      "--no-telemetry", "--data-root", repo_root(),
      "--assets", tmp.file("no_such_assets"),
      "--ticks", "2", "--width", "64", "--height", "36",
  });
  DG_CHECK_EQ(bad_assets.code, 1);
  DG_CHECK(bad_assets.err.find("failed to mount asset registry") !=
           std::string::npos);

  // Invalid trace destination is a runtime error after the session.
  std::ofstream blocked(tmp.file("blocked_dir"));
  blocked << "x";
  blocked.close();
  const AppRun bad_trace = run_app({
      "--no-telemetry", "--data-root", repo_root(),
      "--skip-boot-flow", "--skip-splash",
      "--trace", tmp.file("blocked_dir") + "/trace.txt",
      "--ticks", "2", "--width", "64", "--height", "36",
  });
  DG_CHECK_EQ(bad_trace.code, 1);
  DG_CHECK(bad_trace.err.find("failed to write trace") != std::string::npos);
}

DG_TEST(windowed_path_optional) {
  const TempDir tmp("windowed");
  AppOptions options = fast_session_options();
  options.ticks = 4;
  options.windowed = true;
  options.window_title = "dg_runtime test";
  const RuntimeRunResult res = run_runtime_session(options);
  if (res.ok) {
    DG_CHECK(res.windowed_requested);
    DG_CHECK(res.windowed_active);
    DG_CHECK(res.ticks_run >= 1);
    DG_CHECK(res.trace_text.find(" windowed=1 ") != std::string::npos);
    DG_CHECK(res.trace_text.find(" window_active=1") != std::string::npos);
  } else {
    // Headless CI hosts without a display fail cleanly rather than crashing.
    DG_CHECK_EQ(res.exit_code, 1);
    DG_CHECK(res.error.find("window creation failed") != std::string::npos);
    DG_CHECK(res.error.find(tmp.str()) != std::string::npos ||
             res.error.find("window") != std::string::npos);
  }
}

// ---------------------------------------------------------------------------
// Wave-5 p19 wiring: recovered BCS save/settings, cue audio, input repeat,
// and DGRP runtime replay.
// ---------------------------------------------------------------------------

DG_TEST(recovered_bcs_settings_ini_roundtrip_and_unknowns) {
  const TempDir tmp("bcs_settings");
  const std::string fixture = fixture_path("game_user_settings.ini");
  DG_CHECK(file_exists(fixture));
  const std::string cfg_dir = tmp.file("cfg");
  const std::string ini_path = cfg_dir + "/GameUserSettings.ini";
  ensure_parent_dir(ini_path);
  const std::string original = read_text(fixture);
  DG_CHECK(!original.empty());
  DG_CHECK(write_text(ini_path, original));

  const BcsSettingsLoadResult loaded = load_bcs_settings(ini_path);
  DG_CHECK(loaded.file_found);
  DG_CHECK(loaded.parse_ok);
  DG_CHECK(!loaded.recovered);
  DG_CHECK(loaded.settings.text_speed_type == dg::save::BcsTextSpeedType::Fast);
  DG_CHECK_EQ(loaded.settings.sound_volume_master, 80);
  DG_CHECK_EQ(loaded.settings.sound_volume_bgm, 70);
  DG_CHECK_EQ(loaded.settings.sound_volume_se, 60);
  DG_CHECK_EQ(loaded.settings.sound_volume_voice, 90);
  DG_CHECK_EQ(loaded.settings.look_sensitivity_mouse, 4);
  DG_CHECK_EQ(loaded.settings.look_sensitivity_gamepad, 5);
  DG_CHECK(!loaded.settings.special_screen_effect);
  DG_CHECK_EQ(loaded.settings.search_field_of_view, 95);
  DG_CHECK_EQ(loaded.settings.search_move_speed_percent, 120);
  DG_CHECK(loaded.settings.invert_look_y_mouse);
  DG_CHECK(loaded.settings.invert_look_y_gamepad);
  DG_CHECK_EQ(loaded.settings.move_key_preset, std::string("IJKL"));
  DG_CHECK_EQ(loaded.settings.borderless_render_resolution_x, 1280);
  DG_CHECK_EQ(loaded.settings.borderless_render_resolution_y, 720);
  DG_CHECK(loaded.settings.bacchus_defaults_applied);
  DG_CHECK(loaded.settings.move_key_preset_initialized);
  DG_CHECK_EQ(loaded.unknown_keys.size(), std::size_t{11});
  bool saw_vsync = false;
  bool saw_hdr_nits = false;
  for (const std::string& key : loaded.unknown_keys) {
    if (key == "bUseVSync") saw_vsync = true;
    if (key == "HDRDisplayOutputNits") saw_hdr_nits = true;
  }
  DG_CHECK(saw_vsync);
  DG_CHECK(saw_hdr_nits);

  // Runtime loads the same INI, maps BCS sliders onto the audio cue buses, and
  // leaves valid files (including unknown keys) untouched.
  AppOptions options = fast_session_options();
  options.ticks = 4;
  options.config_dir = cfg_dir;
  const RuntimeRunResult res = run_runtime_session(options);
  DG_CHECK(res.ok);
  if (res.ok) {
    DG_CHECK(res.bcs_settings_file_found);
    DG_CHECK(res.bcs_settings_parse_ok);
    DG_CHECK(!res.bcs_settings_recovered);
    DG_CHECK(!res.bcs_settings_written);
    DG_CHECK_EQ(res.bcs_settings_unknown_keys, std::uint64_t{11});
    DG_CHECK_EQ(res.settings_sound_volume_master, 80);
    DG_CHECK_EQ(res.settings_sound_volume_bgm, 70);
    DG_CHECK_EQ(res.settings_sound_volume_se, 60);
    DG_CHECK_EQ(res.settings_sound_volume_voice, 90);
    DG_CHECK_EQ(res.settings_move_key_preset, std::string("IJKL"));
    DG_CHECK_NEAR(res.audio_bus_master, 0.80, 1e-9);
    DG_CHECK_NEAR(res.audio_bus_bgm, 0.70, 1e-9);
    DG_CHECK_NEAR(res.audio_bus_sfx, 0.60, 1e-9);
    DG_CHECK_NEAR(res.audio_bus_voice, 0.90, 1e-9);
    DG_CHECK(res.trace_text.find("settings_found=1 settings_parse_ok=1 "
                                 "settings_recovered=0 settings_written=0 "
                                 "settings_unknown=11") != std::string::npos);
    DG_CHECK(res.trace_text.find("bus_master=0.8000 bus_bgm=0.7000 "
                                 "bus_sfx=0.6000 bus_voice=0.9000") !=
             std::string::npos);
  }
  DG_CHECK_EQ(read_text(ini_path), original);

  // Applying edits preserves comments, other sections and unknown keys.
  dg::save::BcsGameUserSettings updated = loaded.settings;
  updated.sound_volume_master = 65;
  updated.sound_volume_bgm = 42;
  updated.sound_volume_se = 37;
  updated.sound_volume_voice = 55;
  std::string save_error;
  DG_CHECK(save_bcs_settings(ini_path, updated, &save_error));
  DG_CHECK(save_error.empty());
  const std::string rewritten = read_text(ini_path);
  DG_CHECK(rewritten.find("SoundVolumeMaster=65") != std::string::npos);
  DG_CHECK(rewritten.find("SoundVolumeBGM=42") != std::string::npos);
  DG_CHECK(rewritten.find("SoundVolumeSE=37") != std::string::npos);
  DG_CHECK(rewritten.find("SoundVolumeVoice=55") != std::string::npos);
  DG_CHECK(rewritten.find("MoveKeyPreset=IJKL") != std::string::npos);
  DG_CHECK(rewritten.find("bUseVSync=True") != std::string::npos);
  DG_CHECK(rewritten.find("HDRDisplayOutputNits=1000") != std::string::npos);
  DG_CHECK(rewritten.find("[/Script/Engine.GameUserSettings]") !=
           std::string::npos);
  DG_CHECK(rewritten.find("[ScalabilityGroups]") != std::string::npos);
  DG_CHECK(rewritten.find("; Synthetic fixture") != std::string::npos);
  const BcsSettingsLoadResult reloaded = load_bcs_settings(ini_path);
  DG_CHECK(reloaded.file_found);
  DG_CHECK(reloaded.parse_ok);
  DG_CHECK(!reloaded.recovered);
  DG_CHECK_EQ(reloaded.settings.sound_volume_master, 65);
  DG_CHECK_EQ(reloaded.settings.sound_volume_bgm, 42);
  DG_CHECK_EQ(reloaded.settings.sound_volume_se, 37);
  DG_CHECK_EQ(reloaded.settings.sound_volume_voice, 55);
  DG_CHECK_EQ(reloaded.settings.move_key_preset, std::string("IJKL"));
  DG_CHECK_EQ(reloaded.unknown_keys.size(), std::size_t{11});
}

DG_TEST(recovered_bcs_settings_missing_corrupt_and_paths) {
  const TempDir tmp("bcs_settings_recover");

  // Recovered path layout: slot files directly under save_root, INI in the
  // config dir (or next to the slots for a self-contained --save-dir run).
  const dg::save::BcsPaths p_save_cfg =
      bcs_runtime_paths("", "S", "C");
  DG_CHECK_EQ(p_save_cfg.system_data_path(), std::string("S/SystemData.sav"));
  DG_CHECK_EQ(p_save_cfg.game_data_path(), std::string("S/GameData.sav"));
  DG_CHECK_EQ(p_save_cfg.challenge_data_path(),
              std::string("S/ChallengeData.sav"));
  DG_CHECK_EQ(p_save_cfg.game_user_settings_ini,
              std::string("C/GameUserSettings.ini"));
  const dg::save::BcsPaths p_save_only =
      bcs_runtime_paths("", "S", "");
  DG_CHECK_EQ(p_save_only.game_user_settings_ini,
              std::string("S/GameUserSettings.ini"));
  const dg::save::BcsPaths p_lad = bcs_runtime_paths("L", "", "");
  DG_CHECK_EQ(p_lad.save_root,
              std::string("L/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRI"
                          "CK"));
  DG_CHECK_EQ(p_lad.game_user_settings_ini,
              std::string("L/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/"
                          "GameUserSettings.ini"));

  // Missing INI: recovered class defaults are loaded and persisted as a clean
  // document; the second run parses it normally.
  const std::string missing_cfg = tmp.file("cfg_missing");
  AppOptions options = fast_session_options();
  options.ticks = 4;
  options.config_dir = missing_cfg;
  const RuntimeRunResult first = run_runtime_session(options);
  DG_CHECK(first.ok);
  const std::string missing_ini = missing_cfg + "/GameUserSettings.ini";
  if (first.ok) {
    DG_CHECK(!first.bcs_settings_file_found);
    DG_CHECK(!first.bcs_settings_parse_ok);
    DG_CHECK(!first.bcs_settings_recovered);
    DG_CHECK(first.bcs_settings_written);
    DG_CHECK_EQ(first.settings_sound_volume_master, 100);
    DG_CHECK_EQ(first.settings_sound_volume_bgm, 100);
    DG_CHECK_EQ(first.settings_sound_volume_se, 100);
    DG_CHECK_EQ(first.settings_sound_volume_voice, 100);
    DG_CHECK_EQ(first.settings_move_key_preset, std::string("WASD"));
    DG_CHECK(first.trace_text.find("settings_found=0 settings_parse_ok=0 "
                                   "settings_recovered=0 settings_written=1 "
                                   "settings_unknown=0") != std::string::npos);
  }
  DG_CHECK(file_exists(missing_ini));
  const std::string written_ini = read_text(missing_ini);
  DG_CHECK(written_ini.find("[/Script/Bacchus.BCS_GameUserSettings]") !=
           std::string::npos);
  DG_CHECK(written_ini.find("TextSpeedType=EBCS_TextSpeedType_Normal") !=
           std::string::npos);
  DG_CHECK(written_ini.find("MoveKeyPreset=WASD") != std::string::npos);
  const RuntimeRunResult second = run_runtime_session(options);
  DG_CHECK(second.ok);
  if (second.ok) {
    DG_CHECK(second.bcs_settings_file_found);
    DG_CHECK(second.bcs_settings_parse_ok);
    DG_CHECK(!second.bcs_settings_recovered);
    DG_CHECK(!second.bcs_settings_written);
    DG_CHECK_EQ(second.settings_sound_volume_master, 100);
  }

  // Corrupt INI: defaults recovered, clean document rewritten, next load OK.
  const std::string corrupt_cfg = tmp.file("cfg_corrupt");
  const std::string corrupt_ini = corrupt_cfg + "/GameUserSettings.ini";
  ensure_parent_dir(corrupt_ini);
  DG_CHECK(write_text(corrupt_ini,
                      read_text(fixture_path("game_user_settings_corrupt.ini"))));
  AppOptions corrupt_options = fast_session_options();
  corrupt_options.ticks = 2;
  corrupt_options.config_dir = corrupt_cfg;
  const RuntimeRunResult corrupt = run_runtime_session(corrupt_options);
  DG_CHECK(corrupt.ok);
  if (corrupt.ok) {
    DG_CHECK(corrupt.bcs_settings_file_found);
    DG_CHECK(!corrupt.bcs_settings_parse_ok);
    DG_CHECK(corrupt.bcs_settings_recovered);
    DG_CHECK(corrupt.bcs_settings_written);
    DG_CHECK_EQ(corrupt.settings_sound_volume_master, 100);
    DG_CHECK_EQ(corrupt.settings_move_key_preset, std::string("WASD"));
    DG_CHECK(corrupt.trace_text.find("settings_found=1 settings_parse_ok=0 "
                                     "settings_recovered=1 settings_written=1") !=
             std::string::npos);
  }
  const BcsSettingsLoadResult after_corrupt =
      load_bcs_settings(corrupt_ini);
  DG_CHECK(after_corrupt.file_found);
  DG_CHECK(after_corrupt.parse_ok);
  DG_CHECK(!after_corrupt.recovered);
  DG_CHECK_EQ(after_corrupt.settings.sound_volume_master, 100);
  const RuntimeRunResult corrupt_next = run_runtime_session(corrupt_options);
  DG_CHECK(corrupt_next.ok);
  DG_CHECK(!corrupt_next.bcs_settings_recovered);
  DG_CHECK(!corrupt_next.bcs_settings_written);

  // Minimal real fixture: non-default values + defaults for omitted keys; the
  // file is left byte-identical.
  const std::string minimal_cfg = tmp.file("cfg_minimal");
  const std::string minimal_ini = minimal_cfg + "/GameUserSettings.ini";
  ensure_parent_dir(minimal_ini);
  const std::string minimal_text =
      read_text(fixture_path("game_user_settings_minimal.ini"));
  DG_CHECK(write_text(minimal_ini, minimal_text));
  AppOptions minimal_options = fast_session_options();
  minimal_options.ticks = 2;
  minimal_options.config_dir = minimal_cfg;
  const RuntimeRunResult minimal = run_runtime_session(minimal_options);
  DG_CHECK(minimal.ok);
  if (minimal.ok) {
    DG_CHECK(minimal.bcs_settings_file_found);
    DG_CHECK(minimal.bcs_settings_parse_ok);
    DG_CHECK(!minimal.bcs_settings_written);
    DG_CHECK_EQ(minimal.settings_sound_volume_master, 55);
    DG_CHECK_EQ(minimal.settings_sound_volume_bgm, 100);
    DG_CHECK_EQ(minimal.settings_sound_volume_se, 100);
    DG_CHECK_EQ(minimal.settings_sound_volume_voice, 100);
    DG_CHECK_EQ(minimal.settings_move_key_preset, std::string("WASD"));
    DG_CHECK_NEAR(minimal.audio_bus_master, 0.55, 1e-9);
    DG_CHECK_NEAR(minimal.audio_bus_sfx, 1.0, 1e-9);
  }
  DG_CHECK_EQ(read_text(minimal_ini), minimal_text);
}

DG_TEST(recovered_bcs_system_save_roundtrip_unknowns_newer_corrupt) {
  const TempDir tmp("bcs_system");
  const dg::save::GvasProperty future_field = [] {
    dg::save::GvasProperty p;
    p.name = dg::save::GvasFString::from_text("FutureField");
    p.type_tree.name = "IntProperty";
    p.value.kind = dg::save::GvasKind::Int;
    p.value.int_value = 4242;
    return p;
  }();

  // 1. Round-trip Version=1 (live original writer value) + CultureName
  // through BcsBootSaveStore.
  const std::string save_dir = tmp.file("save_root");
  const dg::save::BcsPaths paths = bcs_runtime_paths("", save_dir, "");
  const std::string sav_path = paths.system_data_path();
  DG_CHECK_EQ(sav_path, save_dir + "/SystemData.sav");
  BcsBootSaveStore store(paths);
  const auto empty_load = store.load();
  DG_CHECK(empty_load.status == dg::gameplay::boot::BootSaveStatus::NotFound);
  DG_CHECK_EQ(store.load_calls(), 1);
  DG_CHECK(!store.system_file_present());
  DG_CHECK_EQ(store.loaded_version(), 0);

  dg::gameplay::boot::BootSystemData data;
  data.has_played_boot_flow = true;
  data.has_saved_language = true;
  data.language_code = "ja";
  std::string error;
  ensure_parent_dir(sav_path);
  DG_CHECK(store.save(data, &error));
  DG_CHECK(error.empty());
  DG_CHECK_EQ(store.save_calls(), 1);
  DG_CHECK_EQ(store.loaded_version(), 1);
  DG_CHECK_EQ(store.last_save_detail(),
              std::string("bcs:SystemData.sav version=1 culture=ja"));
  DG_CHECK(file_exists(sav_path));
  const std::string bytes = read_text(sav_path);
  DG_CHECK(bytes.size() > 100);
  DG_CHECK(bytes.compare(0, 4, "GVAS") == 0);
  dg::save::Result<dg::save::BcsSystemSaveFile> parsed =
      dg::save::load_bcs_system_save_file(bytes);
  DG_CHECK(parsed.ok());
  if (parsed.ok()) {
    DG_CHECK_EQ(parsed.value().data.save_data_version, 1);
    DG_CHECK_EQ(parsed.value().data.culture_name, std::string("ja"));
  }

  BcsBootSaveStore reopened(paths);
  const auto loaded = reopened.load();
  DG_CHECK(loaded.status == dg::gameplay::boot::BootSaveStatus::Ok);
  DG_CHECK(loaded.data.has_played_boot_flow);
  DG_CHECK(loaded.data.has_saved_language);
  DG_CHECK_EQ(loaded.data.language_code, std::string("ja"));
  DG_CHECK(reopened.system_file_present());
  DG_CHECK_EQ(reopened.loaded_version(), 1);
  DG_CHECK_EQ(reopened.unknown_property_count(), std::size_t{0});
  DG_CHECK(reopened.save(data, &error));
  DG_CHECK_EQ(read_text(sav_path), bytes);

  // 2. Forward/unknown properties survive load -> edit culture -> save.
  const std::string save_dir2 = tmp.file("save_unknown");
  const dg::save::BcsPaths paths2 = bcs_runtime_paths("", save_dir2, "");
  dg::save::BcsSystemSaveFile with_unknown;
  with_unknown.data.save_data_version = 3;
  with_unknown.data.culture_name = "fr";
  with_unknown.unknown_properties.push_back(future_field);
  dg::save::Result<std::string> encoded =
      dg::save::save_bcs_system_save_file(with_unknown);
  DG_CHECK(encoded.ok());
  if (encoded.ok()) {
    ensure_parent_dir(paths2.system_data_path());
    DG_CHECK(write_text(paths2.system_data_path(), encoded.value()));
  }
  BcsBootSaveStore unknown_store(paths2);
  const auto unknown_loaded = unknown_store.load();
  DG_CHECK(unknown_loaded.status == dg::gameplay::boot::BootSaveStatus::Ok);
  DG_CHECK_EQ(unknown_store.loaded_version(), 3);
  DG_CHECK_EQ(unknown_store.unknown_property_count(), std::size_t{1});
  DG_CHECK_EQ(unknown_loaded.data.language_code, std::string("fr"));
  dg::gameplay::boot::BootSystemData de_data = data;
  de_data.language_code = "de";
  ensure_parent_dir(paths2.system_data_path());
  DG_CHECK(unknown_store.save(de_data, &error));
  dg::save::Result<dg::save::BcsSystemSaveFile> preserved =
      dg::save::load_bcs_system_save_file(
          read_text(paths2.system_data_path()));
  DG_CHECK(preserved.ok());
  if (preserved.ok()) {
    DG_CHECK_EQ(preserved.value().data.save_data_version, 3);
    DG_CHECK_EQ(preserved.value().data.culture_name, std::string("de"));
    DG_CHECK_EQ(preserved.value().unknown_properties.size(), std::size_t{1});
    if (!preserved.value().unknown_properties.empty()) {
      const dg::save::GvasProperty& p =
          preserved.value().unknown_properties[0];
      DG_CHECK_EQ(p.name_text(), std::string("FutureField"));
      DG_CHECK_EQ(p.type_name(), std::string("IntProperty"));
      DG_CHECK(p.value.kind == dg::save::GvasKind::Int);
      DG_CHECK_EQ(p.value.int_value, 4242);
    }
    DG_CHECK(preserved.value().header == with_unknown.header);
  }

  // 3. Higher SaveDataVersion (9) has no upper bound: the shipping original
  // never compares against the property (literals 19/1 are only written), so
  // the port loads it and preserves version 9 on re-save.
  const std::string save_dir3 = tmp.file("save_newer");
  const dg::save::BcsPaths paths3 = bcs_runtime_paths("", save_dir3, "");
  const std::string newer_bytes = make_system_gvas_bytes(9, "en");
  DG_CHECK(newer_bytes.size() > 100);
  ensure_parent_dir(paths3.system_data_path());
  DG_CHECK(write_text(paths3.system_data_path(), newer_bytes));
  BcsBootSaveStore newer_store(paths3);
  const auto newer_load = newer_store.load();
  DG_CHECK(newer_load.status == dg::gameplay::boot::BootSaveStatus::Ok);
  DG_CHECK(!newer_store.refuse_overwrite_newer());
  DG_CHECK(newer_store.system_file_present());
  DG_CHECK_EQ(newer_store.loaded_version(), 9);
  DG_CHECK_EQ(newer_load.data.language_code, std::string("en"));
  std::string newer_error;
  DG_CHECK(newer_store.save(data, &newer_error));
  const std::string newer_saved = read_text(paths3.system_data_path());
  dg::save::Result<dg::save::BcsSystemSaveFile> newer_parsed =
      dg::save::load_bcs_system_save_file(newer_saved);
  DG_CHECK(newer_parsed.ok());
  if (newer_parsed.ok()) {
    DG_CHECK_EQ(newer_parsed.value().data.save_data_version, 9);
    DG_CHECK_EQ(newer_parsed.value().data.culture_name, std::string("ja"));
  }

  // 3b. Unrecognised GVAS envelope (FileVersion 2 < 3): load reports corrupt
  // and save() refuses to overwrite the untouched file (conservative policy
  // for pre-v3 containers the shipping writer never produces).
  const std::string save_dir3b = tmp.file("save_fv2");
  const dg::save::BcsPaths paths3b = bcs_runtime_paths("", save_dir3b, "");
  std::string fv2_bytes = make_system_gvas_bytes(1, "en");
  DG_CHECK(fv2_bytes.size() > 100);
  fv2_bytes[4] = 2;
  ensure_parent_dir(paths3b.system_data_path());
  DG_CHECK(write_text(paths3b.system_data_path(), fv2_bytes));
  BcsBootSaveStore fv2_store(paths3b);
  const auto fv2_load = fv2_store.load();
  DG_CHECK(fv2_load.status == dg::gameplay::boot::BootSaveStatus::Corrupt);
  DG_CHECK(fv2_store.refuse_overwrite_newer());
  DG_CHECK(fv2_store.last_load_error().find("UnsupportedVersion") !=
           std::string::npos);
  std::string fv2_error;
  DG_CHECK(!fv2_store.save(data, &fv2_error));
  DG_CHECK(fv2_error.find("refusing to overwrite") != std::string::npos);
  DG_CHECK_EQ(read_text(paths3b.system_data_path()), fv2_bytes);

  // 4. Corrupt garbage: recovered with defaults and overwritten on save with
  // a fresh SaveDataVersion=1 (live original writer value).
  const std::string save_dir4 = tmp.file("save_corrupt");
  const dg::save::BcsPaths paths4 = bcs_runtime_paths("", save_dir4, "");
  ensure_parent_dir(paths4.system_data_path());
  DG_CHECK(write_text(paths4.system_data_path(), "not a gvas file"));
  BcsBootSaveStore corrupt_store(paths4);
  const auto corrupt_load = corrupt_store.load();
  DG_CHECK(corrupt_load.status == dg::gameplay::boot::BootSaveStatus::Corrupt);
  DG_CHECK(!corrupt_store.refuse_overwrite_newer());
  DG_CHECK_EQ(corrupt_store.loaded_version(), 0);
  DG_CHECK(corrupt_store.last_load_error().find("InvalidEnvelope") !=
           std::string::npos);
  DG_CHECK(corrupt_store.save(de_data, &error));
  DG_CHECK_EQ(corrupt_store.loaded_version(), 1);
  const std::string recovered = read_text(paths4.system_data_path());
  DG_CHECK(recovered.compare(0, 4, "GVAS") == 0);
  dg::save::Result<dg::save::BcsSystemSaveFile> recovered_file =
      dg::save::load_bcs_system_save_file(recovered);
  DG_CHECK(recovered_file.ok());
  if (recovered_file.ok()) {
    DG_CHECK_EQ(recovered_file.value().data.save_data_version, 1);
    DG_CHECK_EQ(recovered_file.value().data.culture_name, std::string("de"));
  }
}

DG_TEST(runtime_save_accepts_high_sdv_refuses_fv2_and_recovers_corrupt) {
  const TempDir tmp("runtime_save");
  const std::string script_path = tmp.file("boot_flow.script");
  DG_CHECK(write_boot_script(script_path));

  dg::gameplay::boot::BootSystemData save_data;
  save_data.has_played_boot_flow = true;
  save_data.has_saved_language = true;
  save_data.language_code = "en";

  AppOptions base_opts;
  base_opts.ticks = 100;
  base_opts.width = 64;
  base_opts.height = 36;
  base_opts.data_root = repo_root();
  base_opts.script_path = script_path;
  base_opts.backend = AppBackend::Software;

  // High SaveDataVersion (7): the shipping original has no SaveDataVersion
  // comparison, so the port loads it Ok, reaches gameplay, does not rewrite
  // the slot, and keeps version 7 byte-identical.
  const std::string newer_dir = tmp.file("newer_root");
  ensure_parent_dir(newer_dir + "/SystemData.sav");
  const std::string newer_bytes = make_system_gvas_bytes(7, "en");
  DG_CHECK(newer_bytes.size() > 100);
  DG_CHECK(write_text(newer_dir + "/SystemData.sav", newer_bytes));
  AppOptions newer_opts = base_opts;
  newer_opts.save_dir = newer_dir;
  const RuntimeRunResult newer_run = run_runtime_session(newer_opts);
  DG_CHECK(newer_run.ok);
  if (newer_run.ok) {
    DG_CHECK(newer_run.persistence_disk);
    DG_CHECK(newer_run.save_store_loads >= 1);
    // Valid SystemData.sav already records the boot flow as done, so boot
    // does not rewrite it (original preserves the file on load).
    DG_CHECK_EQ(newer_run.save_store_saves, std::uint64_t{0});
    DG_CHECK(!newer_run.bcs_refused_overwrite_newer);
    DG_CHECK(newer_run.bcs_system_present);
    DG_CHECK_EQ(newer_run.bcs_system_version, 7);
    DG_CHECK_EQ(newer_run.boot_error_code, std::string("None"));
    DG_CHECK(newer_run.entered_gameplay);
    DG_CHECK(newer_run.trace_text.find("system_present=1 system_version=7") !=
             std::string::npos);
    DG_CHECK(newer_run.trace_text.find("refused_newer=0") !=
             std::string::npos);
  }
  DG_CHECK_EQ(read_text(newer_dir + "/SystemData.sav"), newer_bytes);
  dg::save::Result<dg::save::BcsSystemSaveFile> newer_parsed =
      dg::save::load_bcs_system_save_file(
          read_text(newer_dir + "/SystemData.sav"));
  DG_CHECK(newer_parsed.ok());
  if (newer_parsed.ok()) {
    DG_CHECK_EQ(newer_parsed.value().data.save_data_version, 7);
    DG_CHECK_EQ(newer_parsed.value().data.culture_name, std::string("en"));
  }
  DG_CHECK(file_exists(newer_dir + "/GameUserSettings.ini"));

  // Unsupported GVAS envelope (FileVersion=2 < 3): the store refuses to
  // overwrite it; BootFlow reports SaveWriteFailed and retries; the file is
  // preserved byte-identical (conservative host policy).
  const std::string fv2_dir = tmp.file("fv2_root");
  ensure_parent_dir(fv2_dir + "/SystemData.sav");
  std::string fv2_bytes = make_system_gvas_bytes(1, "en");
  DG_CHECK(fv2_bytes.size() > 100);
  fv2_bytes[4] = 2;
  DG_CHECK(write_text(fv2_dir + "/SystemData.sav", fv2_bytes));
  AppOptions fv2_opts = base_opts;
  fv2_opts.save_dir = fv2_dir;
  const RuntimeRunResult fv2_run = run_runtime_session(fv2_opts);
  DG_CHECK(fv2_run.ok);
  if (fv2_run.ok) {
    DG_CHECK(fv2_run.persistence_disk);
    // BootFlow retries after SaveWriteFailed (loads/runs boot checks again),
    // so the store observes at least the initial load and the retry load.
    DG_CHECK(fv2_run.save_store_loads >= 1);
    DG_CHECK(fv2_run.save_store_saves >= 1);
    DG_CHECK(fv2_run.bcs_refused_overwrite_newer);
    DG_CHECK(fv2_run.bcs_system_present);
    DG_CHECK_EQ(fv2_run.bcs_system_version, 0);
    // The save attempt fails with SaveWriteFailed; BootFlow's automatic retry
    // clears the current error code, so the refusal is asserted via the boot
    // trace and summary rather than the final boot_error field.
    DG_CHECK(!fv2_run.entered_gameplay);
    DG_CHECK(fv2_run.last_save_detail.find("refusing to overwrite") !=
             std::string::npos);
    DG_CHECK(fv2_run.trace_text.find("refused_newer=1") !=
             std::string::npos);
    DG_CHECK(fv2_run.trace_text.find("retry|error|SaveWriteFailed") !=
             std::string::npos);
  }
  DG_CHECK_EQ(read_text(fv2_dir + "/SystemData.sav"), fv2_bytes);
  DG_CHECK(file_exists(fv2_dir + "/GameUserSettings.ini"));

  // Corrupt garbage slot: BootFlow recovers defaults, rewrites valid
  // SaveDataVersion=1 SystemData.sav + GameUserSettings.ini, reaches gameplay.
  const std::string corrupt_dir = tmp.file("corrupt_root");
  ensure_parent_dir(corrupt_dir + "/SystemData.sav");
  DG_CHECK(write_text(corrupt_dir + "/SystemData.sav", "not a gvas file"));
  AppOptions corrupt_opts = base_opts;
  corrupt_opts.save_dir = corrupt_dir;
  const RuntimeRunResult corrupt_run = run_runtime_session(corrupt_opts);
  DG_CHECK(corrupt_run.ok);
  if (corrupt_run.ok) {
    DG_CHECK(corrupt_run.persistence_disk);
    DG_CHECK_EQ(corrupt_run.save_store_loads, std::uint64_t{1});
    DG_CHECK(corrupt_run.save_store_saves >= 2);
    DG_CHECK(!corrupt_run.bcs_refused_overwrite_newer);
    DG_CHECK(corrupt_run.bcs_system_present);
    DG_CHECK_EQ(corrupt_run.bcs_system_version, 1);
    DG_CHECK_EQ(corrupt_run.boot_error_code, std::string("None"));
    DG_CHECK(corrupt_run.entered_gameplay);
    DG_CHECK(corrupt_run.bcs_settings_written);
    DG_CHECK(corrupt_run.trace_text.find("recovered_corrupt") !=
             std::string::npos);
    DG_CHECK(corrupt_run.trace_text.find("refused_newer=0") !=
             std::string::npos);
    DG_CHECK(corrupt_run.trace_text.find("system_present=1 system_version=1") !=
             std::string::npos);
    DG_CHECK_EQ(corrupt_run.last_save_detail,
                std::string("bcs:SystemData.sav version=1 culture=") +
                    corrupt_run.boot_active_language);
  }
  const std::string rewritten =
      read_text(corrupt_dir + "/SystemData.sav");
  DG_CHECK(rewritten.size() > 100);
  DG_CHECK(rewritten.compare(0, 4, "GVAS") == 0);
  dg::save::Result<dg::save::BcsSystemSaveFile> parsed =
      dg::save::load_bcs_system_save_file(rewritten);
  DG_CHECK(parsed.ok());
  if (parsed.ok()) {
    DG_CHECK_EQ(parsed.value().data.save_data_version, 1);
    DG_CHECK(!parsed.value().data.culture_name.empty());
  }
  const std::string boot_ini =
      read_text(corrupt_dir + "/GameUserSettings.ini");
  DG_CHECK(boot_ini.find("[/Script/Bacchus.BCS_GameUserSettings]") !=
           std::string::npos);
}

DG_TEST(recovered_audio_cues_wav_assets_and_volumes) {
  const TempDir tmp("audio_cues");
  const std::string manifest =
      repo_root() + "/data/audio/audio_cue_manifest.json";
  DG_CHECK(file_exists(manifest));
  const std::string wav_root = tmp.file("wav");
  DG_CHECK(write_tone_wav(wav_root + "/se/ClickButton.wav", 440.0, 0.5f));
  DG_CHECK(write_tone_wav(wav_root + "/se/CancelSelected.wav", 660.0, 0.5f));

  // Direct AppAudio cue sequence: Confirm -> se/ClickButton, Cancel ->
  // se/CancelSelected with real WAV playback and BCS bus gain scaling.
  AppAudio audio;
  DG_CHECK(audio.loadManifestFile(manifest, wav_root));
  DG_CHECK(audio.ready());
  DG_CHECK_EQ(audio.sampleRate(), std::uint32_t{48000});
  const dg::audio::PlayResult confirm = audio.playUiConfirm();
  DG_CHECK(confirm.status == dg::audio::CueStatus::Ok);
  DG_CHECK_EQ(confirm.resolvedAssetId, std::string("se/ClickButton"));
  const AudioTickResult tick1 = audio.renderTick(0.2);
  DG_CHECK_EQ(tick1.frames, std::uint64_t{9600});
  DG_CHECK(tick1.nonzero);
  DG_CHECK_NEAR(tick1.peak, 0.5, 0.02);
  const std::vector<dg::audio::CueEvent> events1 = audio.takeCueEvents();
  bool click_started = false;
  bool click_finished = false;
  for (const dg::audio::CueEvent& ev : events1) {
    if (ev.type == dg::audio::CueEventType::SeStarted &&
        ev.assetId == "se/ClickButton") {
      click_started = true;
    }
    if (ev.type == dg::audio::CueEventType::SeFinished &&
        ev.assetId == "se/ClickButton") {
      click_finished = true;
    }
  }
  DG_CHECK(click_started);
  DG_CHECK(click_finished);

  const dg::audio::PlayResult cancel = audio.playUiCancel();
  DG_CHECK(cancel.status == dg::audio::CueStatus::Ok);
  DG_CHECK_EQ(cancel.resolvedAssetId, std::string("se/CancelSelected"));
  const AudioTickResult tick2 = audio.renderTick(0.2);
  DG_CHECK(tick2.nonzero);
  DG_CHECK_NEAR(tick2.peak, 0.5, 0.02);
  const std::vector<dg::audio::CueEvent> events2 = audio.takeCueEvents();
  bool cancel_started = false;
  for (const dg::audio::CueEvent& ev : events2) {
    if (ev.type == dg::audio::CueEventType::SeStarted &&
        ev.assetId == "se/CancelSelected") {
      cancel_started = true;
    }
  }
  DG_CHECK(cancel_started);
  DG_CHECK_EQ(audio.oneShotsTriggered(), std::uint64_t{2});
  DG_CHECK_EQ(audio.missingAssets(), std::uint64_t{0});
  DG_CHECK_EQ(audio.provider().missingRequests(), std::size_t{0});
  DG_CHECK(audio.provider().clipsLoaded() >= 2);

  // BCS sliders 50/50 on Master/SFX attenuate a 0.5 clip to 0.125 peak.
  dg::save::BcsGameUserSettings settings;
  settings.sound_volume_master = 50;
  settings.sound_volume_bgm = 25;
  settings.sound_volume_se = 50;
  settings.sound_volume_voice = 75;
  audio.applyBcsVolumes(settings);
  DG_CHECK_EQ(audio.volumePercent("Master"), 50);
  DG_CHECK_EQ(audio.volumePercent("BGM"), 25);
  DG_CHECK_EQ(audio.volumePercent("SFX"), 50);
  DG_CHECK_EQ(audio.volumePercent("Voice"), 75);
  const dg::audio::PlayResult scaled = audio.playUiConfirm();
  DG_CHECK(scaled.status == dg::audio::CueStatus::Ok);
  const AudioTickResult tick3 = audio.renderTick(0.2);
  DG_CHECK(tick3.nonzero);
  DG_CHECK_NEAR(tick3.peak, 0.125, 0.012);
  const std::vector<dg::audio::CueEvent> events3 = audio.takeCueEvents();
  bool scaled_started = false;
  for (const dg::audio::CueEvent& ev : events3) {
    if (ev.type == dg::audio::CueEventType::SeStarted &&
        ev.assetId == "se/ClickButton") {
      scaled_started = true;
    }
  }
  DG_CHECK(scaled_started);

  // Missing converted WAV root: truthful AssetUnavailable, no synthesis.
  AppAudio missing_audio;
  DG_CHECK(missing_audio.loadManifestFile(manifest, tmp.file("no_wavs")));
  const dg::audio::PlayResult missing = missing_audio.playUiConfirm();
  DG_CHECK(missing.status == dg::audio::CueStatus::AssetUnavailable);
  DG_CHECK_EQ(missing_audio.missingAssets(), std::uint64_t{1});
  DG_CHECK_EQ(missing_audio.oneShotsTriggered(), std::uint64_t{0});
  const AudioTickResult silent_tick = missing_audio.renderTick(0.05);
  DG_CHECK(!silent_tick.nonzero);
  DG_CHECK_NEAR(silent_tick.peak, 0.0, 1e-9);

  // Runtime scripted confirm/cancel with fixture INI volumes (Master=80,
  // SE=60 => 0.5 * 0.8 * 0.6 = 0.24 peak) and non-overlapping 100 ms clips.
  const std::string script_path = tmp.file("audio.script");
  DG_CHECK(write_text(script_path,
                      "idle 2\n"
                      "press confirm\n"
                      "idle 8\n"
                      "press cancel\n"
                      "idle 8\n"));
  const std::string cfg_dir = tmp.file("cfg");
  ensure_parent_dir(cfg_dir + "/GameUserSettings.ini");
  DG_CHECK(write_text(cfg_dir + "/GameUserSettings.ini",
                      read_text(fixture_path("game_user_settings.ini"))));
  AppOptions options = fast_session_options();
  options.ticks = 20;
  options.script_path = script_path;
  options.config_dir = cfg_dir;
  options.audio_assets = wav_root;
  options.trace_path = tmp.file("audio_wav.trace");
  const RuntimeRunResult res = run_runtime_session(options);
  DG_CHECK(res.ok);
  if (res.ok) {
    DG_CHECK(res.audio_manifest_loaded);
    DG_CHECK_EQ(res.audio_cue_requests, std::uint64_t{2});
    DG_CHECK_EQ(res.audio_missing_assets, std::uint64_t{0});
    DG_CHECK_EQ(res.audio_one_shots, std::uint64_t{2});
    DG_CHECK(res.audio_nonzero_blocks >= 10);
    DG_CHECK(res.audio_nonzero_blocks <= 14);
    DG_CHECK_NEAR(res.audio_peak, 0.24, 0.015);
    DG_CHECK_EQ(res.audio_last_cue, std::string("se/CancelSelected"));
    DG_CHECK_EQ(res.audio_last_status, std::string("Ok"));
    DG_CHECK_NEAR(res.audio_bus_master, 0.80, 1e-9);
    DG_CHECK_NEAR(res.audio_bus_sfx, 0.60, 1e-9);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000003 ")
                 .find("audio_nz=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000013 ")
                 .find("audio_nz=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000012 ")
                 .find("audio_nz=0") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000004 ")
                 .find("audio_nz=1") != std::string::npos);
    DG_CHECK(res.trace_text.find("manifest=loaded cue_requests=2 "
                                 "missing_assets=0") != std::string::npos);
    DG_CHECK(res.trace_text.find("one_shots=2") != std::string::npos);
    DG_CHECK(res.trace_text.find("last_cue=se/CancelSelected "
                                 "last_status=Ok") != std::string::npos);
    DG_CHECK(res.trace_text.find("bus_master=0.8000") != std::string::npos);
    DG_CHECK(res.trace_text.find("bus_sfx=0.6000") != std::string::npos);
  }

  // Same runtime script without converted WAVs: silent, missing countable.
  AppOptions silent_options = options;
  silent_options.audio_assets.clear();
  silent_options.trace_path.clear();
  const RuntimeRunResult silent = run_runtime_session(silent_options);
  DG_CHECK(silent.ok);
  if (silent.ok) {
    DG_CHECK(silent.audio_manifest_loaded);
    DG_CHECK_EQ(silent.audio_cue_requests, std::uint64_t{2});
    DG_CHECK_EQ(silent.audio_missing_assets, std::uint64_t{2});
    DG_CHECK_EQ(silent.audio_one_shots, std::uint64_t{0});
    DG_CHECK_EQ(silent.audio_nonzero_blocks, std::uint64_t{0});
    DG_CHECK_NEAR(silent.audio_peak, 0.0, 1e-9);
    DG_CHECK_EQ(silent.audio_last_cue, std::string("se/CancelSelected"));
    DG_CHECK_EQ(silent.audio_last_status, std::string("AssetUnavailable"));
    DG_CHECK(silent.trace_text.find("audio_nz=1") == std::string::npos);
    DG_CHECK(silent.trace_text.find("missing_assets=2") !=
             std::string::npos);
    DG_CHECK(silent.trace_text.find("last_status=AssetUnavailable") !=
             std::string::npos);
  }
}

DG_TEST(runtime_uinav_timed_repeat_matches_recovered_timing) {
  const TempDir tmp("uinav_repeat");
  const std::string script_path = tmp.file("repeat.script");
  DG_CHECK(write_text(script_path, "idle 4\npress menu\nhold down 60\nidle 10\n"));

  // 60 Hz: Down just pressed at tick 7; repeats after the recovered 0.5 s hold
  // wait and every 0.15 s chain interval (9 ticks) -> ticks 36, 45, 54, 63.
  AppOptions options = fast_session_options();
  options.ticks = 80;
  options.width = 64;
  options.height = 36;
  options.script_path = script_path;
  const RuntimeRunResult res = run_runtime_session(options);
  DG_CHECK(res.ok);
  if (res.ok) {
    DG_CHECK_EQ(count_occurrences(res.trace_text, "input=Down pushes=1"),
                std::size_t{5});
    DG_CHECK(line_starting_with(res.trace_text, "tick=000007 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000035 ")
                 .find("input=Down pushes=0") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000036 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000045 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000054 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000063 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res.trace_text, "tick=000064 ")
                 .find("input=Down pushes=0") != std::string::npos);
  }

  // 50 Hz (dt=0.02): the same 60-frame hold covers 1.2 s and repeats at
  // ticks 31, 39, 46, 54, 62 (seconds-based, not frame-based).
  AppOptions options20 = options;
  options20.fixed_dt = 0.02;
  options20.trace_path = tmp.file("repeat20.trace");
  const RuntimeRunResult res20 = run_runtime_session(options20);
  DG_CHECK(res20.ok);
  if (res20.ok) {
    DG_CHECK_EQ(count_occurrences(res20.trace_text, "input=Down pushes=1"),
                std::size_t{6});
    DG_CHECK(line_starting_with(res20.trace_text, "tick=000007 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res20.trace_text, "tick=000031 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res20.trace_text, "tick=000039 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res20.trace_text, "tick=000046 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res20.trace_text, "tick=000054 ")
                 .find("input=Down pushes=1") != std::string::npos);
    DG_CHECK(line_starting_with(res20.trace_text, "tick=000062 ")
                 .find("input=Down pushes=1") != std::string::npos);
  }
}

DG_TEST(runtime_replay_record_verify_determinism_and_tamper) {
  const TempDir tmp("dgrp_replay");
  const std::string script_path = tmp.file("flow.script");
  DG_CHECK(write_flow_script(script_path));

  AppOptions record_opts = fast_session_options();
  record_opts.ticks = 30;
  record_opts.script_path = script_path;
  record_opts.record_replay_path = tmp.file("run.dgrp");
  record_opts.trace_path = tmp.file("record.trace");
  const RuntimeRunResult record = run_runtime_session(record_opts);
  DG_CHECK(record.ok);
  if (!record.ok) {
    std::fprintf(stderr, "    record error: %s\n", record.error.c_str());
    return;
  }
  DG_CHECK_EQ(record.exit_code, 0);
  DG_CHECK(record.replay_recorded);
  DG_CHECK(record.replay_written);
  DG_CHECK(!record.replay_loaded);
  DG_CHECK(record.replay_hash_matches);
  DG_CHECK_EQ(record.replay_format, std::string("binary"));
  DG_CHECK_EQ(record.replay_frames, std::uint64_t{30});
  DG_CHECK_EQ(record.replay_events, std::uint64_t{48});
  DG_CHECK_EQ(record.replay_expected_hash, record.replay_actual_hash);
  DG_CHECK_EQ(record.replay_expected_hash.size(), std::size_t{64});
  DG_CHECK_EQ(record.replay_scenario, std::string("flow"));
  const std::vector<std::uint8_t> binary_bytes =
      read_bytes(record_opts.record_replay_path);
  DG_CHECK(binary_bytes.size() > 100);
  DG_CHECK(binary_bytes.size() >= 4 && binary_bytes[0] == 'D' &&
           binary_bytes[1] == 'G' && binary_bytes[2] == 'R' &&
           binary_bytes[3] == 'P');

  // Deterministic re-record produces byte-identical DGRP output and traces.
  AppOptions record_again_opts = record_opts;
  record_again_opts.record_replay_path = tmp.file("again.dgrp");
  record_again_opts.trace_path = tmp.file("record_again.trace");
  const RuntimeRunResult record_again =
      run_runtime_session(record_again_opts);
  DG_CHECK(record_again.ok);
  if (record_again.ok) {
    DG_CHECK_EQ(record_again.trace_sha256, record.trace_sha256);
    DG_CHECK_EQ(record_again.replay_expected_hash,
                record.replay_expected_hash);
    DG_CHECK(read_bytes(record_again_opts.record_replay_path) ==
             binary_bytes);
  }

  // JSON record carries the same replay model and expected trace digest.
  AppOptions json_record_opts = record_opts;
  json_record_opts.record_replay_path = tmp.file("run.json");
  json_record_opts.trace_path = tmp.file("json_record.trace");
  const RuntimeRunResult json_record = run_runtime_session(json_record_opts);
  DG_CHECK(json_record.ok);
  if (!json_record.ok) {
    std::fprintf(stderr, "    json record error: %s\n",
                 json_record.error.c_str());
    return;
  }
  DG_CHECK_EQ(json_record.replay_format, std::string("json"));
  DG_CHECK_EQ(json_record.replay_frames, std::uint64_t{30});
  DG_CHECK_EQ(json_record.replay_events, record.replay_events);
  DG_CHECK_EQ(json_record.replay_expected_hash, record.replay_expected_hash);
  DG_CHECK_EQ(json_record.trace_sha256, record.trace_sha256);
  const std::string json_text = read_text(json_record_opts.record_replay_path);
  DG_CHECK(!json_text.empty() && json_text[0] == '{');
  {
    const dg::replay::ReplayLoadResult bin_loaded =
        dg::replay::load_replay_file(record_opts.record_replay_path);
    DG_CHECK(bin_loaded.ok);
    DG_CHECK_EQ(bin_loaded.data.header.scenario, std::string("flow"));
    DG_CHECK_EQ(bin_loaded.data.frames.size(), std::size_t{30});
    DG_CHECK_EQ(bin_loaded.data.event_count(), std::size_t{48});
    DG_CHECK_EQ(bin_loaded.data.header.expected_trace_hash,
                record.replay_expected_hash);
    std::string validation;
    DG_CHECK(dg::replay::validate_replay(bin_loaded.data, &validation));
    const dg::replay::ReplayLoadResult json_loaded =
        dg::replay::load_replay_file(json_record_opts.record_replay_path);
    DG_CHECK(json_loaded.ok);
    DG_CHECK_EQ(json_loaded.data.frames.size(), std::size_t{30});
    DG_CHECK_EQ(json_loaded.data.event_count(), std::size_t{48});
    DG_CHECK_EQ(json_loaded.data.header.expected_trace_hash,
                record.replay_expected_hash);
  }

  // Binary replay: frame count overrides --ticks, per-frame logical state and
  // trace digest verify, and all non-config trace lines match the recording.
  AppOptions replay_opts = fast_session_options();
  replay_opts.ticks = 7;
  replay_opts.replay_path = record_opts.record_replay_path;
  replay_opts.trace_path = tmp.file("replay.trace");
  const RuntimeRunResult replay = run_runtime_session(replay_opts);
  DG_CHECK(replay.ok);
  if (!replay.ok) {
    std::fprintf(stderr, "    replay error: %s\n", replay.error.c_str());
    return;
  }
  DG_CHECK_EQ(replay.exit_code, 0);
  DG_CHECK(replay.replay_loaded);
  DG_CHECK(!replay.replay_recorded);
  DG_CHECK(replay.replay_hash_matches);
  DG_CHECK_EQ(replay.replay_format, std::string("binary"));
  DG_CHECK_EQ(replay.replay_frames, std::uint64_t{30});
  DG_CHECK_EQ(replay.replay_events, record.replay_events);
  DG_CHECK_EQ(replay.ticks_requested, std::uint64_t{30});
  DG_CHECK_EQ(replay.ticks_run, std::uint64_t{30});
  DG_CHECK_EQ(replay.final_state, std::string("gameplay"));
  DG_CHECK_EQ(replay.score, std::uint64_t{30});
  DG_CHECK_EQ(replay.audio_cue_requests, std::uint64_t{7});
  DG_CHECK_EQ(replay.replay_expected_hash, record.replay_expected_hash);
  DG_CHECK_EQ(replay.replay_actual_hash, record.replay_expected_hash);
  DG_CHECK_EQ(strip_config_line(read_text(record_opts.trace_path)),
             strip_config_line(read_text(replay_opts.trace_path)));
  DG_CHECK_EQ(strip_config_line(replay.trace_text),
             strip_config_line(record.trace_text));
  DG_CHECK_EQ(count_lines_starting_with(replay.trace_text, "tick="),
              std::size_t{30});
  // Replaying again with identical inputs is deterministic.
  AppOptions replay_again_opts = replay_opts;
  replay_again_opts.trace_path.clear();
  const RuntimeRunResult replay_again =
      run_runtime_session(replay_again_opts);
  DG_CHECK(replay_again.ok);
  DG_CHECK_EQ(replay_again.trace_sha256, replay.trace_sha256);
  DG_CHECK_EQ(replay_again.replay_actual_hash, replay.replay_actual_hash);

  // JSON replay verifies the same digest and trace.
  AppOptions json_replay_opts = replay_opts;
  json_replay_opts.replay_path = json_record_opts.record_replay_path;
  json_replay_opts.trace_path = tmp.file("json_replay.trace");
  const RuntimeRunResult json_replay = run_runtime_session(json_replay_opts);
  DG_CHECK(json_replay.ok);
  if (json_replay.ok) {
    DG_CHECK(json_replay.replay_loaded);
    DG_CHECK(json_replay.replay_hash_matches);
    DG_CHECK_EQ(json_replay.replay_format, std::string("json"));
    DG_CHECK_EQ(json_replay.ticks_run, std::uint64_t{30});
    DG_CHECK_EQ(json_replay.score, std::uint64_t{30});
    DG_CHECK_EQ(json_replay.replay_expected_hash,
                record.replay_expected_hash);
    DG_CHECK_EQ(strip_config_line(json_replay.trace_text),
                strip_config_line(record.trace_text));
  }

  // Tampered expected digest -> exit code 6 with replay mismatch detail.
  const dg::replay::ReplayLoadResult json_loaded =
      dg::replay::load_replay_file(json_record_opts.record_replay_path);
  DG_CHECK(json_loaded.ok);
  if (json_loaded.ok) {
    dg::replay::ReplayData tampered = json_loaded.data;
    DG_CHECK(!tampered.header.expected_trace_hash.empty());
    if (!tampered.header.expected_trace_hash.empty()) {
      tampered.header.expected_trace_hash[0] =
          tampered.header.expected_trace_hash[0] == '0' ? '1' : '0';
    }
    std::string save_error;
    DG_CHECK(dg::replay::save_replay_file(
        tampered, tmp.file("tampered_hash.json"), dg::replay::ReplayFormat::Json,
        &save_error));
    AppOptions tamper_opts = replay_opts;
    tamper_opts.replay_path = tmp.file("tampered_hash.json");
    tamper_opts.trace_path.clear();
    const RuntimeRunResult tampered_run = run_runtime_session(tamper_opts);
    DG_CHECK(!tampered_run.ok);
    DG_CHECK_EQ(tampered_run.exit_code, 6);
    DG_CHECK(tampered_run.replay_loaded);
    DG_CHECK(!tampered_run.replay_hash_matches);
    DG_CHECK(tampered_run.error.find("replay trace mismatch") !=
             std::string::npos);
    const AppRun cli_tamper = run_app({
        "--no-telemetry", "--data-root", repo_root(), "--skip-boot-flow",
        "--skip-splash", "--width", "160", "--height", "90", "--replay",
        tmp.file("tampered_hash.json"),
    });
    DG_CHECK_EQ(cli_tamper.code, 6);
    DG_CHECK(cli_tamper.out.find("replay=mismatch") != std::string::npos);
    DG_CHECK(cli_tamper.err.find("replay verification failed") !=
             std::string::npos);
  }

  // Tampered raw input (press state cleared while logical event remains):
  // per-frame derived logical state check fails with exit code 6.
  const dg::replay::ReplayLoadResult bin_loaded =
      dg::replay::load_replay_file(record_opts.record_replay_path);
  DG_CHECK(bin_loaded.ok);
  if (bin_loaded.ok) {
    dg::replay::ReplayData tampered = bin_loaded.data;
    bool mutated = false;
    for (dg::replay::ReplayFrame& frame : tampered.frames) {
      for (dg::replay::InputEvent& event : frame.events) {
        if (event.kind == dg::replay::InputEventKind::RawKeyboard &&
            event.keyboard_bits != 0) {
          event.keyboard_bits = 0;
          mutated = true;
          break;
        }
      }
      if (mutated) break;
    }
    DG_CHECK(mutated);
    std::string save_error;
    DG_CHECK(dg::replay::save_replay_file(
        tampered, tmp.file("tampered_input.dgrp"),
        dg::replay::ReplayFormat::Binary, &save_error));
    AppOptions tamper_opts = replay_opts;
    tamper_opts.replay_path = tmp.file("tampered_input.dgrp");
    tamper_opts.trace_path.clear();
    const RuntimeRunResult tampered_run = run_runtime_session(tamper_opts);
    DG_CHECK(!tampered_run.ok);
    DG_CHECK_EQ(tampered_run.exit_code, 6);
    DG_CHECK(tampered_run.error.find("logical input mismatch") !=
             std::string::npos);
    const AppRun cli_tamper = run_app({
        "--no-telemetry", "--data-root", repo_root(), "--skip-boot-flow",
        "--skip-splash", "--width", "160", "--height", "90", "--replay",
        tmp.file("tampered_input.dgrp"),
    });
    DG_CHECK_EQ(cli_tamper.code, 6);
    DG_CHECK(cli_tamper.err.find("logical input mismatch") !=
             std::string::npos);
  }

  // Missing replay file is a runtime error (exit 1).
  AppOptions missing_opts = replay_opts;
  missing_opts.replay_path = tmp.file("does_not_exist.dgrp");
  missing_opts.trace_path.clear();
  const RuntimeRunResult missing_run = run_runtime_session(missing_opts);
  DG_CHECK(!missing_run.ok);
  DG_CHECK_EQ(missing_run.exit_code, 1);
  DG_CHECK(missing_run.error.find("replay load error") != std::string::npos);
}

}  // namespace

int main() {
  const auto& tests = dg::test::registry();
  int failed_tests = 0;
  std::printf("Running %llu dg_runtime_app tests\n",
              static_cast<unsigned long long>(tests.size()));
  for (const auto& test : tests) {
    const int before = dg::test::failure_count();
    std::printf("[ RUN  ] %s\n", test.name.c_str());
    test.fn();
    const int after = dg::test::failure_count();
    if (after == before) {
      std::printf("[  OK  ] %s\n", test.name.c_str());
    } else {
      std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(),
                  after - before);
      ++failed_tests;
    }
  }
  const int total = static_cast<int>(tests.size());
  std::printf("Summary: %d/%d tests passed, %d failed checks\n",
              total - failed_tests, total, dg::test::failure_count());
  return failed_tests == 0 ? 0 : 1;
}
