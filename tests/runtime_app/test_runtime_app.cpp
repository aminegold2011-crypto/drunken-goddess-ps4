// r11 unified host runtime app shell tests (unit + CLI contract).
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <system_error>
#include <vector>

#include "runtime/app_audio.h"
#include "runtime/app_options.h"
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
      "--verify-replay-golden=placeholder_demo",
      "--replay-golden-manifest",
      "custom.json",
  });
  DG_CHECK(replay.ok);
  if (replay.ok) {
    DG_CHECK(replay.options.action == AppAction::VerifyReplayGolden);
    DG_CHECK_EQ(replay.options.replay_golden_entry,
                std::string("placeholder_demo"));
    DG_CHECK_EQ(replay.options.replay_golden_manifest,
                std::string("custom.json"));
  }
  DG_CHECK(parse_app_options(std::vector<std::string>{"--verify-replay-golden"})
               .options.action == AppAction::VerifyReplayGolden);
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
  DG_CHECK_EQ(res.audio_one_shots, std::uint64_t{7});  // 6 confirm + 1 cancel
  DG_CHECK(res.audio_nonzero_blocks > 0);
  DG_CHECK(res.audio_peak > 0.0);
  DG_CHECK_EQ(res.render_frames, std::uint64_t{30});
  DG_CHECK(res.scene_frames == 30);
  DG_CHECK(res.framebuffer_sha256.size() == 64);

  // Trace encodes state/action transitions and audio activity per tick.
  DG_CHECK(res.trace_text.find("tick=000005 state=gameplay") != std::string::npos);
  DG_CHECK(res.trace_text.find("action=NewGame") != std::string::npos);
  DG_CHECK(res.trace_text.find("state=pause") != std::string::npos);
  DG_CHECK(res.trace_text.find("state=settings") != std::string::npos);
  DG_CHECK(res.trace_text.find("audio_nz=1") != std::string::npos);
  DG_CHECK(count_lines_starting_with(res.trace_text, "tick=") == 30);
  DG_CHECK(res.trace_text.find("summary_audio blocks=30") != std::string::npos);
  DG_CHECK(res.trace_text.find("one_shots=7") != std::string::npos);

  std::string value;
  DG_CHECK(golden_has_key(res.golden_text, "score", &value));
  DG_CHECK_EQ(value, std::string("30"));
  DG_CHECK(golden_has_key(res.golden_text, "pause_opens", &value));
  DG_CHECK_EQ(value, std::string("1"));
  DG_CHECK(golden_has_key(res.golden_text, "settings_opens", &value));
  DG_CHECK_EQ(value, std::string("1"));
  DG_CHECK(golden_has_key(res.golden_text, "audio_one_shots", &value));
  DG_CHECK_EQ(value, std::string("7"));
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
  DG_CHECK(file_exists(save_dir + "/save/system.sav"));
  DG_CHECK(file_exists(save_dir + "/config/settings.sav"));
  DG_CHECK(first.trace_text.find("summary_save kind=disk loads=1") !=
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
  DG_CHECK(second.trace_text.find("state=language_select") ==
           std::string::npos);
  DG_CHECK(second.trace_text.find("state=loading") != std::string::npos);
  DG_CHECK(second.trace_text.find("state=title") != std::string::npos);
  DG_CHECK(second.trace_text.find("summary_save kind=disk loads=1 saves=0") !=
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
  DG_CHECK(full.out.find("entry=placeholder_demo passed=1") != std::string::npos);
  DG_CHECK(full.out.find("entry=avsync_manual_scheduler passed=1") !=
           std::string::npos);

  std::vector<std::string> one = base;
  one.push_back("--verify-replay-golden=placeholder_demo");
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
