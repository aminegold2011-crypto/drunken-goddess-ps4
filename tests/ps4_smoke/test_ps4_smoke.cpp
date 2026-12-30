// Host tests for the p65 PS4 input/save smoke core (src/ps4_smoke).
//
// Covers:
//   * run_ds4_mapping_self_test(): the full DS4 -> recovered action mapping
//     table through the real src/input pipeline (both action sets);
//   * parse_smoke_cli() / smoke_usage() / run_smoke_cli() CLI behavior and exit
//     codes, including refusal of a filesystem root as --save-root;
//   * run_live_input_probe() through the real Ps4RuntimeInput + the real
//     OpenOrbis glue TUs compiled against tests/input/fake_orbis and the fake
//     scePad/sceUserService sources (observed transitions, disconnect/reconnect
//     retry, PENDING without a pad, --require-live failure, late open retry);
//   * run_persistence_smoke() / clean_smoke_root() over real temp files:
//     typed round-trips, .bak rotation, corrupt-primary recovery, double
//     corruption quarantine, newer-schema preservation, slot lifecycle,
//     language sync, artifact SHA-256 listing, dirty-root cleanup (known smoke
//     files only) and unsafe-root/failure detection.
#include <orbis/Pad.h>

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <initializer_list>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/save_io.hpp"
#include "fake_sce_pad.hpp"
#include "fake_sce_user_service.hpp"
#include "input/ps4_runtime_input_sce.hpp"
#include "ps4_smoke/ps4_input_save_smoke.hpp"
#include "test_framework.hpp"

namespace {

namespace dp = ::dg::persistence;
namespace ds = ::dg::save;
namespace dgi = ::dg::input;
using dg::ps4smoke::LiveInputOptions;
using dg::ps4smoke::LiveInputSummary;
using dg::ps4smoke::PersistenceSmokeSummary;
using dg::ps4smoke::SmokeCliOptions;
using dg::ps4smoke::SmokeSink;

struct TempDir {
  std::filesystem::path path;

  explicit TempDir(const char* tag) {
    static std::atomic<int> counter{0};
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path = std::filesystem::temp_directory_path() /
           ("dg_p65_" + std::string(tag) + "_" + std::to_string(stamp) + "_" +
            std::to_string(counter.fetch_add(1)));
    std::error_code ec;
    std::filesystem::create_directories(path, ec);
  }

  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path, ec);
  }

  TempDir(const TempDir&) = delete;
  TempDir& operator=(const TempDir&) = delete;

  std::string root() const { return path.generic_string(); }
  std::string sub(const std::string& child) const {
    return (path / child).generic_string();
  }
};

bool write_text_file(const std::string& path, const std::string& text) {
  const std::filesystem::path p(path);
  std::error_code ec;
  if (p.has_parent_path()) {
    std::filesystem::create_directories(p.parent_path(), ec);
  }
  std::ofstream out(p, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  return static_cast<bool>(out);
}

std::string read_text_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) return std::string();
  return std::string((std::istreambuf_iterator<char>(in)),
                     std::istreambuf_iterator<char>());
}

bool fs_exists(const std::string& path) {
  std::error_code ec;
  return std::filesystem::exists(std::filesystem::path(path), ec);
}

bool contains(const std::string& text, const std::string& needle) {
  return text.find(needle) != std::string::npos;
}

int count_occurrences(const std::string& text, const std::string& needle) {
  int count = 0;
  std::size_t pos = 0;
  while ((pos = text.find(needle, pos)) != std::string::npos) {
    ++count;
    pos += needle.size();
  }
  return count;
}

bool is_lower_hex_64(const std::string& value) {
  if (value.size() != 64) return false;
  for (char c : value) {
    const bool digit = c >= '0' && c <= '9';
    const bool lower = c >= 'a' && c <= 'f';
    if (!digit && !lower) return false;
  }
  return true;
}

bool parse_args(std::initializer_list<std::string> args,
                SmokeCliOptions& out, std::string& error) {
  std::vector<std::string> storage;
  storage.reserve(args.size());
  for (const std::string& arg : args) storage.push_back(arg);
  std::vector<char*> argv;
  argv.reserve(storage.size() + 1);
  for (std::string& s : storage) argv.push_back(s.data());
  argv.push_back(nullptr);
  return dg::ps4smoke::parse_smoke_cli(static_cast<int>(storage.size()),
                                       argv.data(), out, error);
}

int run_cli_capture(std::initializer_list<std::string> args,
                    const std::string& out_path, std::string& output) {
  std::vector<std::string> storage;
  storage.reserve(args.size());
  for (const std::string& arg : args) storage.push_back(arg);
  std::vector<char*> argv;
  argv.reserve(storage.size() + 1);
  for (std::string& s : storage) argv.push_back(s.data());
  argv.push_back(nullptr);
  std::FILE* file = std::fopen(out_path.c_str(), "wb");
  if (!file) return -1;
  const int rc = dg::ps4smoke::run_smoke_cli(
      static_cast<int>(storage.size()), argv.data(), file);
  std::fclose(file);
  output = read_text_file(out_path);
  return rc;
}

void reset_fake_sce() {
  fake_sce::reset();
  fake_sce_user::reset();
}

OrbisPadData connected_pad(std::uint32_t buttons = 0u) {
  OrbisPadData data{};
  data.buttons = buttons;
  data.leftStick.x = 128;
  data.leftStick.y = 128;
  data.rightStick.x = 128;
  data.rightStick.y = 128;
  data.connected = 1;
  return data;
}

}  // namespace

// ---------------------------------------------------------------------------
// Deterministic DS4 mapping self-test
// ---------------------------------------------------------------------------

TEST(SmokeCore, SelfTestMappingChecksPassAndFormattingWorks) {
  SmokeSink quiet(nullptr);
  const bool ok = dg::ps4smoke::run_ds4_mapping_self_test(quiet);
  CHECK(ok);
  CHECK(quiet.ok());
  CHECK_EQ(quiet.failures(), 0);
  CHECK_EQ(quiet.failures_in("input"), 0);
  // 5 layout/conversion checks + 18 button mappings (9 x 2 sets) + 2 unbound
  // controls + 2 left stick + 2 right stick + action-set switch + auto-repeat
  // + disconnect + custom layout + analog triggers = 34.
  CHECK_EQ(quiet.checks(), 34);

  // Output lines use the greppable "[ OK ] p65:<group> <name>" format.
  TempDir tmp("map_out");
  const std::string out_path = tmp.sub("map.txt");
  std::FILE* file = std::fopen(out_path.c_str(), "wb");
  CHECK(file != nullptr);
  if (file != nullptr) {
    SmokeSink sink(file);
    CHECK(dg::ps4smoke::run_ds4_mapping_self_test(sink));
    CHECK_EQ(sink.checks(), 34);
    // Synthetic failure increments only its group.
    CHECK(!sink.check("input", "synthetic_fail", false, "detail"));
    CHECK(!sink.ok());
    CHECK_EQ(sink.failures(), 1);
    CHECK_EQ(sink.failures_in("input"), 1);
    CHECK_EQ(sink.failures_in("save"), 0);
    std::fclose(file);
    const std::string text = read_text_file(out_path);
    CHECK_EQ(count_occurrences(text, "[ OK ] p65:input "), 34);
    CHECK_EQ(count_occurrences(text, "map_GameControls_cross "), 1);
    CHECK_EQ(count_occurrences(text, "map_SearchControls_cross "), 1);
    CHECK(contains(text, "layout_masks_match_openorbis_v054"));
    CHECK(contains(text, "menu_auto_repeat_schedule -- delay=12 interval=4 "
                         "repeated_frames=[13,17,21]"));
    CHECK(contains(text, "[FAIL] p65:input synthetic_fail -- detail\n"));
  }

  // A failed check makes the self-test report false without throwing.
  SmokeSink failing(nullptr);
  CHECK(!failing.check("input", "forced", false, "x"));
  CHECK_EQ(failing.failures_in("input"), 1);
}

// ---------------------------------------------------------------------------
// CLI parsing / usage / run_smoke_cli
// ---------------------------------------------------------------------------

TEST(SmokeCore, CliParsingValidAndInvalid) {
  SmokeCliOptions options;
  std::string error;
  CHECK(parse_args({"dg_ps4_input_save_smoke"}, options, error));
  CHECK(options.save_root.empty());
  CHECK_EQ(options.input_seconds, 10);
  CHECK(!options.require_live);
  CHECK(!options.help);
  CHECK(error.empty());

  CHECK(parse_args({"prog", "--save-root", "C:/tmp/save", "--input-seconds",
                    "5", "--require-live"},
                   options, error));
  CHECK_EQ(options.save_root, std::string("C:/tmp/save"));
  CHECK_EQ(options.input_seconds, 5);
  CHECK(options.require_live);

  CHECK(parse_args({"prog", "--save-root=/data/x", "--input-seconds=0"},
                   options, error));
  CHECK_EQ(options.save_root, std::string("/data/x"));
  CHECK_EQ(options.input_seconds, 0);

  CHECK(parse_args({"prog", "--input-seconds=600", "--help"}, options, error));
  CHECK_EQ(options.input_seconds, 600);
  CHECK(options.help);

  CHECK(parse_args({"prog", "-h"}, options, error));
  CHECK(options.help);

  CHECK(!parse_args({"prog", "--bogus"}, options, error));
  CHECK(contains(error, "unknown argument: --bogus"));
  CHECK(!parse_args({"prog", "--save-root"}, options, error));
  CHECK(contains(error, "missing value for --save-root"));
  CHECK(!parse_args({"prog", "--save-root="}, options, error));
  CHECK(contains(error, "--save-root must not be empty"));
  CHECK(!parse_args({"prog", "--input-seconds"}, options, error));
  CHECK(contains(error, "missing value for --input-seconds"));
  CHECK(!parse_args({"prog", "--input-seconds", "abc"}, options, error));
  CHECK(contains(error, "invalid --input-seconds value 'abc'"));
  CHECK(!parse_args({"prog", "--input-seconds", "-1"}, options, error));
  CHECK(contains(error, "expected integer 0..600"));
  CHECK(!parse_args({"prog", "--input-seconds=601"}, options, error));
  CHECK(contains(error, "expected integer 0..600"));

  const std::string usage = dg::ps4smoke::smoke_usage("smoke");
  CHECK(contains(usage, "usage: smoke [--save-root <dir>] [--input-seconds"));
  CHECK(contains(usage, "--require-live"));
  CHECK(contains(usage, "--save-root <dir>"));
  CHECK(contains(usage, "--input-seconds <n>"));
  CHECK(contains(usage, "-h, --help"));
}

TEST(SmokeCore, CliHelpBadArgAndUnsafeRootExitCodes) {
  TempDir tmp("cli_err");
  std::string output;

  int rc = run_cli_capture({"smoke", "--help"}, tmp.sub("help.txt"), output);
  CHECK_EQ(rc, 0);
  CHECK(contains(output, "usage: smoke"));
  CHECK(contains(output, "--require-live"));
  CHECK(!contains(output, "phase 1:"));

  rc = run_cli_capture({"smoke", "--nope"}, tmp.sub("bad.txt"), output);
  CHECK_EQ(rc, 1);
  CHECK(contains(output, "argument error: unknown argument: --nope"));
  CHECK(contains(output, "usage: smoke"));

  rc = run_cli_capture({"smoke", "--save-root", "/", "--input-seconds", "0"},
                       tmp.sub("root.txt"), output);
  CHECK_EQ(rc, 3);
  CHECK(contains(output, "[FAIL] p65:save base_save_root_available -- "
                         "refusing filesystem root"));
  CHECK(contains(output, "RESULT FAIL"));
  CHECK(contains(output, "save_failures=1"));
  CHECK(contains(output, "input_failures=0"));

  rc = run_cli_capture({"smoke", "--save-root", "C:/", "--input-seconds", "0"},
                       tmp.sub("drive.txt"), output);
  CHECK_EQ(rc, 3);
  CHECK(contains(output, "[FAIL] p65:save base_save_root_available"));

  rc = run_cli_capture(
      {"smoke", "--save-root", tmp.sub("late_bad"), "--input-seconds", "999"},
      tmp.sub("seconds.txt"), output);
  CHECK_EQ(rc, 1);
  CHECK(contains(output, "invalid --input-seconds value '999'"));
}

TEST(SmokeCore, CliEndToEndPersistenceOnlyPasses) {
  TempDir tmp("cli_ok");
  const std::string saves = tmp.sub("saves");
  std::string output;
  const int rc = run_cli_capture(
      {"smoke", "--save-root", saves, "--input-seconds", "0"},
      tmp.sub("run.txt"), output);
  CHECK_EQ(rc, 0);
  CHECK(contains(output, "p65: DG-PS4-INPUT-SAVE-SMOKE-v1 (task p65)\n"));
  CHECK(contains(output, "phase 1: DS4 mapping self-test"));
  CHECK(contains(output, "phase 2: live pad probe disabled "
                         "(--input-seconds 0)\n"));
  CHECK(contains(output, "phase 2 summary: result=disabled polls=0 "
                         "fresh_frames=0 transitions=0\n"));
  CHECK(contains(output, "p65: save: platform_resolved_root="));
  CHECK(contains(output, "p65: save: production_paths profile="));
  CHECK(contains(output, "p65: save: base_root=" + saves +
                         " (from --save-root)\n"));
  CHECK(contains(output, "p65: save: smoke_root=" + saves + "/p65-smoke\n"));
  CHECK(contains(output, "RESULT PASS checks="));
  CHECK(contains(output, "failures=0 input_failures=0 save_failures=0\n"));
  CHECK(!contains(output, "[FAIL]"));
  CHECK_EQ(count_occurrences(output, "[ OK ] p65:input "), 34);
  CHECK(contains(output, "[ OK ] p65:save profile_corrupt_primary_recovers_backup"));
  CHECK(contains(output, "[ OK ] p65:save load_all_snapshot_consistent"));
  CHECK(fs_exists(saves + "/p65-smoke/save/profile.sav"));
  CHECK(fs_exists(saves + "/p65-smoke/save/slots/slot_0.sav"));
  CHECK(fs_exists(saves + "/p65-smoke/config/settings.sav"));
  CHECK(fs_exists(saves + "/p65-smoke/newer/save/system.sav"));
  // The smoke root is a dedicated subdirectory; the base root itself gets no
  // save files.
  CHECK(!fs_exists(saves + "/save/profile.sav"));

  // Second run over the same base root succeeds (known smoke files wiped).
  std::string output2;
  const int rc2 = run_cli_capture(
      {"smoke", "--save-root", saves, "--input-seconds", "0"},
      tmp.sub("run2.txt"), output2);
  CHECK_EQ(rc2, 0);
  CHECK(contains(output2, "RESULT PASS"));
}

// ---------------------------------------------------------------------------
// Live probe through real Ps4RuntimeInput + fake OpenOrbis SCE sources
// ---------------------------------------------------------------------------

TEST(SmokeCore, LiveProbeObservesTransitionsDisconnectAndReconnect) {
  reset_fake_sce();
  fake_sce::State& pad = fake_sce::state();
  pad.open_rc = 9;
  pad.read_state_rc = 0;
  pad.info_rc = 0;
  pad.read_state_data = connected_pad(0u);

  dgi::Ps4RuntimeInput input;
  LiveInputOptions options;
  options.max_frames = 70;
  options.frame_delay_ms = 0;
  options.require_fresh = true;

  SmokeSink sink(nullptr);
  LiveInputSummary summary;
  const bool ok = dg::ps4smoke::run_live_input_probe(
      input, options, sink, &summary, [&pad](std::uint64_t frame) {
        if (frame == 1) {
          pad.read_state_data =
              connected_pad(ORBIS_PAD_BUTTON_CROSS);
        } else if (frame == 3) {
          pad.read_state_data =
              connected_pad(ORBIS_PAD_BUTTON_CROSS | ORBIS_PAD_BUTTON_CIRCLE);
        } else if (frame == 4) {
          pad.read_state_data = connected_pad(0u);
        } else if (frame == 5) {
          // Disconnected sample: backend closes handle and schedules a retry
          // after retry_interval_frames (60) polls.
          pad.read_state_data = OrbisPadData{};
          pad.read_state_data.connected = 0;
        } else if (frame == 10) {
          pad.read_state_data =
              connected_pad(ORBIS_PAD_BUTTON_CROSS);
        }
      });

  CHECK(ok);
  CHECK(sink.ok());
  CHECK_EQ(sink.failures(), 0);
  CHECK_EQ(sink.checks(), 3);
  CHECK_EQ(summary.result, std::string("observed"));
  CHECK(summary.started);
  CHECK(summary.connected);
  CHECK(summary.fresh_observed);
  CHECK_EQ(summary.polls, std::uint64_t{70});
  CHECK_EQ(summary.fresh_frames, std::uint64_t{10});  // f0..f4 + f65..f69
  CHECK_EQ(summary.action_transitions, std::uint64_t{5});
  const std::vector<std::string> expected = {
      "GameControls:Confirm+", "GameControls:Cancel+",
      "GameControls:Confirm-", "GameControls:Cancel-",
      "GameControls:Confirm+"};
  CHECK(summary.transitions == expected);

  // Real OpenOrbis glue call sequence: user id 3 resolved from fake
  // UserService, standard DS4 port 0 index 0; handle closed on disconnect and
  // reopened on the retry; stop() closes again and terminates user service.
  CHECK_EQ(fake_sce_user::state().calls.init, 1);
  CHECK_EQ(fake_sce_user::state().calls.initial_user, 1);
  CHECK_EQ(fake_sce_user::state().calls.terminate, 1);
  CHECK_EQ(pad.calls.init, 1);
  CHECK_EQ(pad.calls.open, 2);
  CHECK_EQ(pad.calls.close, 2);
  CHECK_EQ(pad.calls.read_state, 11);  // 5 fresh + 1 disconnected + 5 after reopen
  CHECK_EQ(pad.calls.read, 0);
  CHECK_EQ(pad.calls.controller_info, 2);
  CHECK_EQ(pad.last_open_user, 3);
  CHECK_EQ(pad.last_open_type, 0);
  CHECK_EQ(pad.last_open_index, 0);
  CHECK(pad.last_open_param_was_null);
  CHECK_EQ(pad.last_close_handle, 9);
  CHECK_EQ(input.integration().backend().stats().disconnected_samples,
           std::uint64_t{1});
  CHECK_EQ(input.integration().backend().stats().reconnects, std::uint64_t{1});
  CHECK_EQ(input.integration().backend().stats().open_failures, std::uint64_t{0});
  CHECK_EQ(input.integration().stats().fresh_frames, std::uint64_t{10});
  CHECK_EQ(input.integration().stats().idle_frames, std::uint64_t{60});
  CHECK(!input.connected());
}

TEST(SmokeCore, LiveProbePendingWithoutPadReportsButPasses) {
  reset_fake_sce();
  fake_sce::State& pad = fake_sce::state();
  pad.open_rc = -1;  // scePadOpen fails: no controller attached.

  TempDir tmp("live_pending");
  const std::string out_path = tmp.sub("pending.txt");
  std::FILE* file = std::fopen(out_path.c_str(), "wb");
  CHECK(file != nullptr);
  if (file != nullptr) {
    dgi::Ps4RuntimeInput input;
    LiveInputOptions options;
    options.max_frames = 5;
    options.frame_delay_ms = 0;
    options.require_fresh = false;
    SmokeSink sink(file);
    LiveInputSummary summary;
    const bool ok =
        dg::ps4smoke::run_live_input_probe(input, options, sink, &summary);
    std::fclose(file);
    CHECK(ok);
    CHECK(sink.ok());
    CHECK_EQ(sink.failures(), 0);
    CHECK_EQ(sink.checks(), 1);  // only live_stop_releases_actions
    CHECK_EQ(summary.result, std::string("pending"));
    CHECK(!summary.started);
    CHECK(!summary.connected);
    CHECK(!summary.fresh_observed);
    CHECK_EQ(summary.polls, std::uint64_t{5});
    CHECK_EQ(summary.fresh_frames, std::uint64_t{0});
    CHECK_EQ(summary.action_transitions, std::uint64_t{0});
    CHECK(summary.transitions.empty());
    const std::string text = read_text_file(out_path);
    CHECK(contains(text, "input: start() -> not ready yet"));
    CHECK(contains(text, "input: PENDING no fresh scePad sample within 5 polls"));
    CHECK(contains(text, "user_ready=1 user_id=3 user_method=InitialUser"));
    CHECK(contains(text, "backend_polls=5 read_ok=0 read_failures=0 "
                         "open_attempts=1 open_failures=1"));
    CHECK(contains(text, "[ OK ] p65:input live_stop_releases_actions"));
    CHECK(!contains(text, "[FAIL]"));
    CHECK_EQ(fake_sce_user::state().calls.terminate, 1);
    CHECK_EQ(pad.calls.open, 1);
    CHECK_EQ(pad.calls.close, 0);
  }
}

TEST(SmokeCore, LiveProbePendingFailsWhenRequireFreshIsSet) {
  reset_fake_sce();
  fake_sce::State& pad = fake_sce::state();
  pad.open_rc = -1;

  dgi::Ps4RuntimeInput input;
  LiveInputOptions options;
  options.max_frames = 3;
  options.frame_delay_ms = 0;
  options.require_fresh = true;
  SmokeSink sink(nullptr);
  LiveInputSummary summary;
  const bool ok = dg::ps4smoke::run_live_input_probe(input, options, sink,
                                                     &summary);
  CHECK(!ok);
  CHECK(!sink.ok());
  CHECK_EQ(sink.failures(), 1);
  CHECK_EQ(sink.failures_in("input"), 1);
  CHECK_EQ(sink.failures_in("save"), 0);
  CHECK_EQ(sink.checks(), 2);  // failed fresh check + stop release check
  CHECK_EQ(summary.result, std::string("pending"));
  CHECK(!summary.fresh_observed);
  CHECK_EQ(summary.polls, std::uint64_t{3});
  CHECK(!input.connected());
}

TEST(SmokeCore, LiveProbeRetriesOpenAfterStartFailure) {
  reset_fake_sce();
  fake_sce::State& pad = fake_sce::state();
  pad.open_rc = -1;  // start() fails to open; backend schedules retry in 60 polls.
  pad.read_state_rc = 0;
  pad.info_rc = 0;
  pad.read_state_data = connected_pad(0u);

  dgi::Ps4RuntimeInput input;
  LiveInputOptions options;
  options.max_frames = 64;
  options.frame_delay_ms = 0;
  options.require_fresh = true;
  SmokeSink sink(nullptr);
  LiveInputSummary summary;
  const bool ok = dg::ps4smoke::run_live_input_probe(
      input, options, sink, &summary, [&pad](std::uint64_t frame) {
        if (frame == 59) {
          pad.open_rc = 9;
          pad.read_state_data = connected_pad(ORBIS_PAD_BUTTON_CROSS);
        }
      });
  CHECK(ok);
  CHECK(sink.ok());
  CHECK_EQ(sink.failures(), 0);
  CHECK_EQ(summary.result, std::string("observed"));
  CHECK(!summary.started);
  CHECK(summary.connected);
  CHECK(summary.fresh_observed);
  CHECK_EQ(summary.polls, std::uint64_t{64});
  CHECK_EQ(summary.fresh_frames, std::uint64_t{5});  // frames 59..63
  CHECK_EQ(summary.action_transitions, std::uint64_t{1});
  CHECK(summary.transitions ==
        std::vector<std::string>{"GameControls:Confirm+"});
  CHECK_EQ(pad.calls.open, 2);
  CHECK_EQ(pad.calls.read_state, 5);
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(input.integration().backend().stats().open_failures,
           std::uint64_t{1});
  CHECK_EQ(input.integration().backend().stats().reconnects, std::uint64_t{0});
  CHECK(!input.connected());
}

// ---------------------------------------------------------------------------
// Persistence smoke over real files
// ---------------------------------------------------------------------------

TEST(SmokeCore, PersistenceSmokePassesAndListsArtifacts) {
  TempDir tmp("save_ok");
  const std::string root = tmp.sub("p65-smoke");
  SmokeSink sink(nullptr);
  PersistenceSmokeSummary summary;
  const bool ok = dg::ps4smoke::run_persistence_smoke(root, sink, &summary);
  CHECK(ok);
  CHECK(summary.ok);
  CHECK(sink.ok());
  CHECK_EQ(sink.failures(), 0);
  CHECK_EQ(sink.failures_in("save"), 0);
  CHECK_EQ(sink.failures_in("input"), 0);
  CHECK_EQ(sink.checks(), 27);
  CHECK_EQ(summary.root, root);

  // 9 artifacts: profile, challenge, system, system.bak (language sync second
  // save rotates), settings, achievements, slot 0, and the two newer-schema
  // files under newer/.
  CHECK_EQ(summary.artifacts.size(), std::size_t{9});
  bool saw_profile = false;
  bool saw_system_bak = false;
  bool saw_slot0 = false;
  bool saw_newer_system = false;
  bool saw_newer_slot7 = false;
  for (const dg::ps4smoke::ArtifactDigest& digest : summary.artifacts) {
    CHECK(digest.bytes > 0);
    CHECK(is_lower_hex_64(digest.sha256_hex));
    const std::string full = root + "/" + digest.relative_path;
    CHECK(fs_exists(full));
    const ds::FileReadResult bytes = ds::read_file(full, 8 * 1024 * 1024);
    CHECK(bytes.ok());
    if (bytes.ok()) {
      CHECK_EQ(digest.bytes, static_cast<std::uint64_t>(bytes.bytes.size()));
      CHECK_EQ(digest.sha256_hex, ds::sha256_hex(bytes.bytes));
    }
    if (digest.relative_path == "save/profile.sav") saw_profile = true;
    if (digest.relative_path == "save/system.sav.bak") saw_system_bak = true;
    if (digest.relative_path == "save/slots/slot_0.sav") saw_slot0 = true;
    if (digest.relative_path == "newer/save/system.sav") {
      saw_newer_system = true;
    }
    if (digest.relative_path == "newer/save/slots/slot_7.sav") {
      saw_newer_slot7 = true;
    }
  }
  CHECK(saw_profile);
  CHECK(saw_system_bak);
  CHECK(saw_slot0);
  CHECK(saw_newer_system);
  CHECK(saw_newer_slot7);

  // Independent re-read through a fresh PersistenceService confirms the final
  // on-disk state the smoke left behind.
  const dp::PersistencePaths paths = dp::persistence_paths_for_root(root);
  const dp::PersistenceService service(paths);
  const dp::PersistenceSnapshot snapshot = service.load_all();
  CHECK(snapshot.has_game_save);
  CHECK(snapshot.profile.usable());
  CHECK_EQ(snapshot.profile.value.coins, 3456);
  CHECK(snapshot.system.usable());
  CHECK_EQ(snapshot.system.value.language, std::string("fr"));
  CHECK(snapshot.settings.usable());
  CHECK_EQ(snapshot.settings.value.language, std::string("fr"));
  CHECK_EQ(snapshot.settings.value.sound_volume_master, 73);
  CHECK(snapshot.challenge.usable());
  CHECK_EQ(snapshot.challenge.value.battle_round, 3);
  CHECK(snapshot.achievements.usable());
  CHECK_EQ(snapshot.achievements.value.records.size(), std::size_t{2});
  CHECK_EQ(snapshot.slots.size(), std::size_t{16});
  CHECK(snapshot.slots[0].state == dp::SlotState::Valid);
  CHECK_EQ(snapshot.slots[0].summary.coins, 888);
  CHECK_EQ(snapshot.slots[0].summary.label, std::string("p65-final-slot"));
  for (int i = 1; i < dp::kMaxSaveSlots; ++i) {
    CHECK(snapshot.slots[static_cast<std::size_t>(i)].state ==
          dp::SlotState::Empty);
  }
  // Quarantine artifacts from the double-corruption checks remain on disk.
  CHECK(fs_exists(paths.profile_path() + ".corrupt"));
  CHECK(fs_exists(paths.profile_path() + ".bak.corrupt"));
  CHECK(fs_exists(paths.slot_path(0) + ".corrupt"));
  CHECK(fs_exists(paths.slot_path(0) + ".bak.corrupt"));
  // Newer-schema files were not modified by the later main-root operations.
  const std::string newer_system =
      read_text_file(root + "/newer/save/system.sav");
  CHECK(newer_system.size() > 4);
  CHECK_EQ(newer_system.compare(0, 4, "DGRS"), 0);
  CHECK(!fs_exists(root + "/newer/save/system.sav.bak"));
  CHECK(!fs_exists(root + "/newer/save/slots/slot_7.sav.bak"));
  CHECK(!fs_exists(paths.system_path() + ".tmp"));
  CHECK(!fs_exists(paths.system_path() + ".lock"));
}

TEST(SmokeCore, PersistenceSmokeCleansKnownFilesOnlyAndReruns) {
  TempDir tmp("save_clean");
  const std::string root = tmp.sub("p65-smoke");
  const dp::PersistencePaths paths = dp::persistence_paths_for_root(root);
  const dp::PersistencePaths newer =
      dp::persistence_paths_for_root(root + "/newer");
  const std::string keep_save = root + "/save/keep-me.txt";
  const std::string keep_notes = root + "/notes/keep.txt";

  CHECK(write_text_file(paths.profile_path(), "dirty-primary"));
  CHECK(write_text_file(paths.profile_path() + ".bak", "dirty-bak"));
  CHECK(write_text_file(paths.challenge_path() + ".corrupt", "dirty-corrupt"));
  CHECK(write_text_file(paths.system_path() + ".bak.corrupt", "dirty-bakc"));
  CHECK(write_text_file(paths.settings_path() + ".tmp", "dirty-tmp"));
  CHECK(write_text_file(paths.achievements_path() + ".lock", "dirty-lock"));
  CHECK(write_text_file(paths.slot_path(3) + ".corrupt", "dirty-slot"));
  CHECK(write_text_file(newer.system_path(), "dirty-newer-system"));
  CHECK(write_text_file(newer.slot_path(7) + ".bak", "dirty-newer-slot"));
  CHECK(write_text_file(keep_save, "keep-save"));
  CHECK(write_text_file(keep_notes, "keep-notes"));

  dg::ps4smoke::clean_smoke_root(root);
  CHECK(!fs_exists(paths.profile_path()));
  CHECK(!fs_exists(paths.profile_path() + ".bak"));
  CHECK(!fs_exists(paths.challenge_path() + ".corrupt"));
  CHECK(!fs_exists(paths.system_path() + ".bak.corrupt"));
  CHECK(!fs_exists(paths.settings_path() + ".tmp"));
  CHECK(!fs_exists(paths.achievements_path() + ".lock"));
  CHECK(!fs_exists(paths.slot_path(3) + ".corrupt"));
  CHECK(!fs_exists(newer.system_path()));
  CHECK(!fs_exists(newer.slot_path(7) + ".bak"));
  CHECK_EQ(read_text_file(keep_save), std::string("keep-save"));
  CHECK_EQ(read_text_file(keep_notes), std::string("keep-notes"));
  // Smoke never created anything unexpected outside its dedicated directory
  // tree.
  CHECK(!fs_exists(tmp.sub("save/profile.sav")));
  CHECK(!fs_exists(tmp.sub("p65-smoke/other-root")));

  // A dirty smoke root is cleaned inside run_persistence_smoke and still
  // passes; unrelated files survive untouched, repeated runs pass.
  CHECK(write_text_file(paths.profile_path(), "dirty-again"));
  CHECK(write_text_file(paths.profile_path() + ".bak", "dirty-again-bak"));
  CHECK(write_text_file(paths.slot_path(0), "dirty-slot0"));
  SmokeSink sink(nullptr);
  PersistenceSmokeSummary summary;
  CHECK(dg::ps4smoke::run_persistence_smoke(root, sink, &summary));
  CHECK(sink.ok());
  CHECK_EQ(sink.failures(), 0);
  CHECK_EQ(read_text_file(keep_save), std::string("keep-save"));
  CHECK_EQ(read_text_file(keep_notes), std::string("keep-notes"));

  SmokeSink sink2(nullptr);
  CHECK(dg::ps4smoke::run_persistence_smoke(root, sink2, nullptr));
  CHECK(sink2.ok());
  CHECK_EQ(sink2.failures(), 0);
  CHECK_EQ(sink2.checks(), 27);
  CHECK_EQ(read_text_file(keep_save), std::string("keep-save"));
  CHECK_EQ(read_text_file(keep_notes), std::string("keep-notes"));
}

TEST(SmokeCore, PersistenceSmokeRejectsUnsafeRootsAndDetectsFailure) {
  SmokeSink empty_sink(nullptr);
  PersistenceSmokeSummary empty_summary;
  CHECK(!dg::ps4smoke::run_persistence_smoke("", empty_sink, &empty_summary));
  CHECK(!empty_sink.ok());
  CHECK_EQ(empty_sink.failures(), 1);
  CHECK_EQ(empty_sink.failures_in("save"), 1);
  CHECK(!empty_summary.ok);

  SmokeSink slash_sink(nullptr);
  CHECK(!dg::ps4smoke::run_persistence_smoke("/", slash_sink, nullptr));
  CHECK_EQ(slash_sink.failures_in("save"), 1);

  SmokeSink drive_sink(nullptr);
  CHECK(!dg::ps4smoke::run_persistence_smoke("C:/", drive_sink, nullptr));
  CHECK_EQ(drive_sink.failures_in("save"), 1);

  // These must be no-ops and never touch the filesystem root.
  dg::ps4smoke::clean_smoke_root("");
  dg::ps4smoke::clean_smoke_root("/");
  dg::ps4smoke::clean_smoke_root("C:/");

  // A regular file where the smoke root directory should be makes directory
  // creation fail; the smoke must report failures instead of passing.
  TempDir tmp("save_blocked");
  const std::string blocker = tmp.sub("blocked");
  CHECK(write_text_file(blocker, "not a directory"));
  SmokeSink blocked_sink(nullptr);
  PersistenceSmokeSummary blocked_summary;
  CHECK(!dg::ps4smoke::run_persistence_smoke(blocker + "/p65-smoke",
                                             blocked_sink, &blocked_summary));
  CHECK(!blocked_sink.ok());
  CHECK(!blocked_summary.ok);
  CHECK(blocked_sink.failures_in("save") > 0);
  CHECK_EQ(read_text_file(blocker), std::string("not a directory"));
}
