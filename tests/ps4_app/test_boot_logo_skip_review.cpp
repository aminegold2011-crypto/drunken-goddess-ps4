// fix05 helper review test (agent-35): original-vs-port boot OP skip parity.
//
// Original evidence (recovered exe + p49 capture + UMG):
//   * WB_Boot Root/SkipButton (WB_Common_SkipButton_C, label "スキップ",
//     220x60, visible while the localized logo movie plays) ->
//     BCS_SkipButton::HandleButtonClicked 0x144e59d40 -> RequestSkip
//     0x144e5b990 (availability guard [this+0x710], one-shot guard
//     [this+0x712]) -> BCS_BootNoticeWidget finishes the logo with
//     bSkipped=true (OnLogoMovieFinished).
//   * p49 boot_title capture: mouse click at 61.857s -> title reached at
//     63.886s (fade-out) instead of waiting for the 40.54s OP end.
//   * Port BootFlow LogoState already implements the skip semantics
//     (min_input_seconds gate -> ignored_inputs, else logo_skips++,
//     media->stop(), complete_and_route("skipped")) but nothing ever injected
//     a live input during the synchronous boot slice.
//
// This test locks the new seam:
//   * bootslice::BootSliceOptions::logo_skip_requested polled once per
//     LogoState tick; queues kConfirm so LogoState::handle_event runs the
//     recovered skip path;
//   * no probe (or an always-false probe) leaves the deterministic baseline
//     trace bit-identical;
//   * skip before min_input_seconds is rejected ("ignored" trace, no route);
//   * skip after min_input_seconds routes to language select/title early,
//     records logo_skips=1, trace "skip"/"complete_flow ... skipped", and
//     stops the media/VideoService instead of playing the whole logo;
//   * RuntimeEngineConfig::boot_logo_skip_requested forwards the probe and
//     exposes boot_logo_skips/boot_ignored_inputs, both with a deterministic
//     fake PS4 decode hook and (env-gated) the real original
//     T_PRERENDER_OP_EN.mp4 through OpenH264;
//   * bootLogoSkipRequested maps a fresh Confirm/Cancel edge (just_pressed)
//     to a skip request and ignores held/other actions.
//
// No PS4 SDK headers; no original media committed (the real logo is copied
// into a temp app0 dir at test time and removed).
#include "test_harness.h"

#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "bootslice/boot_slice.h"
#include "input/input_manager.hpp"
#include "ps4_app/boot_logo_video_backend.h"
#include "ps4_app/runtime_engine.h"
#include "runtime/video_service.h"
#include "video/ps4_decode_hook.h"
#include "video/ps4_openh264_hook.h"
#include "video/video_uploader.h"

#ifndef DG_BOOT_LOGO_TEST_REPO_ROOT
#define DG_BOOT_LOGO_TEST_REPO_ROOT "."
#endif

namespace {

using dg::runtime::test::CompactMovieSpec;
using dg::runtime::test::MemoryFrameUploader;
using dg::runtime::test::TempDir;
using dg::runtime::test::buildCompactCatalog;
using dg::runtime::test::makeUniformFrame;
using dg::runtime::test::writeSyntheticDgfv;

constexpr const char* kLogoUri = "Movie/Logo/T_PRERENDER_OP_EN.mp4";
constexpr const char* kLogoKey = "T_PRERENDER_OP_EN.mp4";
constexpr double kLogoDuration = 40.541667;

constexpr const char* kTraceIgnored = "ignored";
constexpr const char* kTraceSkip = "skip";

// Counts trace entries with the given action/state pair.
int countTrace(const dg::bootslice::BootSliceResult& result,
               const std::string& action, const std::string& state) {
  int count = 0;
  for (const auto& entry : result.trace) {
    if (entry.action == action && entry.state == state) {
      ++count;
    }
  }
  return count;
}

// First trace tick for an action/state pair (-1 when absent).
long long firstTraceTick(const dg::bootslice::BootSliceResult& result,
                         const std::string& action, const std::string& state) {
  for (const auto& entry : result.trace) {
    if (entry.action == action && entry.state == state) {
      return static_cast<long long>(entry.tick);
    }
  }
  return -1;
}

dg::bootslice::BootSliceOptions baseSliceOptions(const TempDir& dir,
                                                 const std::string& tag) {
  dg::bootslice::BootSliceOptions options;
  options.repo_root = DG_BOOT_LOGO_TEST_REPO_ROOT;
  options.output_dir = dir.file("out_" + tag);
  options.fresh = true;
  options.write_outputs = false;
  options.skip_splash = false;
  options.use_persistence_save = true;
  return options;
}

void test_skip_input_mapping() {
  std::cout << "[test] bootLogoSkipRequested maps fresh Confirm/Cancel edges\n";
  dg::input::FrameState state;
  CHECK(!dg::ps4app::bootLogoSkipRequested(state));

  // Held Confirm without a fresh edge must not retrigger (the original
  // BCS_SkipButton one-shot guard [this+0x712] plays the same role).
  state.actions[dg::input::logical_action_index(
      dg::input::LogicalAction::Confirm)]
      .held = true;
  CHECK(!dg::ps4app::bootLogoSkipRequested(state));
  state.actions[dg::input::logical_action_index(
      dg::input::LogicalAction::Confirm)]
      .just_pressed = true;
  CHECK(dg::ps4app::bootLogoSkipRequested(state));

  dg::input::FrameState cancel_state;
  cancel_state.actions[dg::input::logical_action_index(
      dg::input::LogicalAction::Cancel)]
      .just_pressed = true;
  CHECK(dg::ps4app::bootLogoSkipRequested(cancel_state));
  cancel_state.actions[dg::input::logical_action_index(
      dg::input::LogicalAction::Cancel)]
      .just_pressed = false;
  CHECK(!dg::ps4app::bootLogoSkipRequested(cancel_state));

  // Unrelated fresh actions never request a skip.
  for (dg::input::LogicalAction action :
       {dg::input::LogicalAction::Up, dg::input::LogicalAction::Down,
        dg::input::LogicalAction::Left, dg::input::LogicalAction::Right,
        dg::input::LogicalAction::Menu, dg::input::LogicalAction::TabLeft,
        dg::input::LogicalAction::TabRight,
        dg::input::LogicalAction::CameraStick,
        dg::input::LogicalAction::MoveStick}) {
    dg::input::FrameState other;
    other.actions[dg::input::logical_action_index(action)].just_pressed = true;
    CHECK(!dg::ps4app::bootLogoSkipRequested(other));
  }
}

void test_headless_skip_parity() {
  std::cout << "[test] headless BootFlow logo skip seam (min-input gate, trace, "
               "early title)\n";
  TempDir dir("fix05_skip_slice");

  // 1) Baseline without any probe.
  const auto baseline = dg::bootslice::run_boot_slice(
      baseSliceOptions(dir, "baseline"));
  CHECK(baseline.ok);
  CHECK(baseline.reached_title);
  CHECK(baseline.final_phase == "title");
  CHECK(baseline.ticks > 2400);
  CHECK(baseline.logo_skips == 0u);
  CHECK(baseline.notice_skips == 0u);
  CHECK(baseline.ignored_inputs == 0u);
  CHECK(baseline.logo_played);
  CHECK(baseline.logo_finished);
  CHECK(countTrace(baseline, kTraceSkip, "boot_logo") == 0);
  CHECK(countTrace(baseline, "logo_finished", "boot_logo") == 1);

  // 2) Always-false probe: identical deterministic run (trace hash + ticks).
  int false_polls = 0;
  auto false_options = baseSliceOptions(dir, "always_false");
  false_options.logo_skip_requested = [&false_polls]() {
    ++false_polls;
    return false;
  };
  const auto false_run = dg::bootslice::run_boot_slice(false_options);
  CHECK(false_run.ok);
  CHECK(false_run.reached_title);
  CHECK(false_run.ticks == baseline.ticks);
  CHECK(false_run.trace_hash == baseline.trace_hash);
  CHECK(false_run.trace_text == baseline.trace_text);
  CHECK(false_run.logo_skips == 0u);
  CHECK(false_run.ignored_inputs == 0u);
  CHECK(false_run.logo_finished);
  // The probe is polled only while BootFlow is in LogoState: the metadata
  // timer logo lasts 2433 ticks (40.541667s at 60 Hz) out of the 2482 tick
  // baseline run, so notice/language-select/title ticks are never polled.
  CHECK(false_polls == 2433);
  CHECK(baseline.ticks == 2482);
  std::cout << "skip-parity: baseline ticks=" << baseline.ticks
            << " false_probe_polls=" << false_polls
            << " trace_hash=" << baseline.trace_hash << "\n";

  // 3) Always-true probe: presses before min_input_seconds (0.5s = 30 ticks)
  // are rejected ("ignored"), the first eligible tick skips the logo.
  int true_polls = 0;
  auto early_options = baseSliceOptions(dir, "always_true");
  early_options.logo_skip_requested = [&true_polls]() {
    ++true_polls;
    return true;
  };
  const auto early_run = dg::bootslice::run_boot_slice(early_options);
  CHECK(early_run.ok);
  CHECK(early_run.reached_title);
  CHECK(early_run.final_phase == "title");
  CHECK(early_run.logo_skips == 1u);
  // min_input_seconds=0.5 -> 30 fixed 60 Hz ticks rejected before the gate.
  CHECK(early_run.ignored_inputs == 30u);
  CHECK(early_run.notice_skips == 0u);
  CHECK(!early_run.logo_finished);
  CHECK(early_run.logo_played);
  CHECK(early_run.ticks < baseline.ticks - 2300);
  CHECK(countTrace(early_run, "ignored", "boot_logo") ==
        static_cast<int>(early_run.ignored_inputs));
  CHECK(countTrace(early_run, kTraceSkip, "boot_logo") == 1);
  CHECK(countTrace(early_run, "complete_flow", "boot_logo") == 1);
  CHECK(countTrace(early_run, "logo_finished", "boot_logo") == 0);
  // Polls stop as soon as the logo is left: each ignored probe plus the
  // successful one (no polling during notice/language_select/title ticks).
  CHECK(true_polls == static_cast<int>(early_run.ignored_inputs) + 1);
  const long long play_tick = firstTraceTick(early_run, "play_media", "boot_logo");
  const long long skip_tick = firstTraceTick(early_run, kTraceSkip, "boot_logo");
  CHECK(play_tick >= 0);
  CHECK(skip_tick > play_tick);
  CHECK(skip_tick - play_tick >= 30);
  bool found_skipped_detail = false;
  for (const auto& entry : early_run.trace) {
    if (entry.action == "complete_flow" && entry.state == "boot_logo" &&
        entry.detail == "skipped") {
      found_skipped_detail = true;
    }
  }
  CHECK(found_skipped_detail);
  CHECK(early_run.entered_states_joined.find("boot_logo") !=
        std::string::npos);
  std::cout << "skip-parity: early skip polls=" << true_polls
            << " ignored=" << early_run.ignored_inputs
            << " logo_skips=" << early_run.logo_skips
            << " ticks=" << early_run.ticks
            << " play_tick=" << play_tick << " skip_tick=" << skip_tick
            << " trace_hash=" << early_run.trace_hash << "\n";

  // 4) Requested skip after 1.0s of logo (60th LogoState tick): well past the
  // 0.5s gate, far before the 40.54s metadata timer end.
  int target_polls = 60;
  int later_polls = 0;
  auto later_options = baseSliceOptions(dir, "skip_after_60");
  later_options.logo_skip_requested = [&later_polls, target_polls]() {
    ++later_polls;
    return later_polls == target_polls;
  };
  const auto later_run = dg::bootslice::run_boot_slice(later_options);
  CHECK(later_run.ok);
  CHECK(later_run.reached_title);
  CHECK(later_run.final_phase == "title");
  CHECK(later_run.logo_skips == 1u);
  CHECK(later_run.ignored_inputs == 0u);
  CHECK(later_run.notice_skips == 0u);
  CHECK(!later_run.logo_finished);
  CHECK(later_polls == target_polls);
  CHECK(countTrace(later_run, kTraceSkip, "boot_logo") == 1);
  CHECK(countTrace(later_run, "logo_finished", "boot_logo") == 0);
  CHECK(later_run.ticks > 50);
  CHECK(later_run.ticks < 140);
  CHECK(later_run.ticks < baseline.ticks - 2300);
  // The language-select phase after the logo still reports the confirmed
  // first language and the title labels are resolved.
  CHECK(later_run.active_language == "en");
  CHECK(later_run.entered_states_joined.find("language_select") !=
        std::string::npos);
  CHECK(!later_run.title_new_game_label.empty());
  std::cout << "skip-parity: skip@poll60 polls=" << later_polls
            << " ticks=" << later_run.ticks
            << " logo_skips=" << later_run.logo_skips
            << " trace_hash=" << later_run.trace_hash << "\n";

  // 5) A probe that fires at the exact 60-tick logo boundary still yields the
  // same semantics: exactly one skip event recorded, media stopped.
  CHECK(later_run.trace_hash != baseline.trace_hash);
}

struct FakeHookState {
  int openCalls = 0;
  int closeCalls = 0;
  int readCalls = 0;
  uint32_t lastReadFrame = 0;
  uint32_t width = 8;
  uint32_t height = 8;
  double fps = 10.0;
  uint32_t frameCount = 10;
};

class FakePs4DecodeHook final : public dg::video::Ps4VideoDecodeHook {
 public:
  explicit FakePs4DecodeHook(std::shared_ptr<FakeHookState> state)
      : state_(std::move(state)) {}

  dg::video::Ps4DecodeCapabilities queryCapabilities() const override {
    dg::video::Ps4DecodeCapabilities caps;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "fix05 skip review fake ps4 hook";
    return caps;
  }

  bool open(const dg::video::Ps4DecoderConfig& config,
            dg::video::VideoInfo* outInfo, std::string* error) override {
    ++state_->openCalls;
    if (config.streamUri.empty()) {
      if (error != nullptr) {
        *error = "fake-fix05-skip-hook: empty stream uri";
      }
      return false;
    }
    info_ = dg::video::VideoInfo{};
    info_.width = state_->width;
    info_.height = state_->height;
    info_.fps = state_->fps;
    info_.frameCount = state_->frameCount;
    info_.format = dg::video::PixelFormat::Rgba8;
    open_ = true;
    if (outInfo != nullptr) {
      *outInfo = info_;
    }
    return true;
  }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    ++state_->readCalls;
    if (!open_ || frameIndex >= info_.frameCount) {
      if (error != nullptr) {
        *error = "fake-fix05-skip-hook: frame out of range";
      }
      return false;
    }
    state_->lastReadFrame = frameIndex;
    outRgba = makeUniformFrame(info_.width, info_.height, frameIndex);
    return true;
  }

  void close() override {
    if (open_) {
      ++state_->closeCalls;
    }
    open_ = false;
  }

  bool isOpen() const override { return open_; }
  const dg::video::VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override {
    return "fake-fix05-skip-hook";
  }

 private:
  std::shared_ptr<FakeHookState> state_;
  bool open_ = false;
  dg::video::VideoInfo info_;
};

struct FakeLogoFixture {
  std::unique_ptr<TempDir> dir;
  std::shared_ptr<FakeHookState> hook_state =
      std::make_shared<FakeHookState>();
  dg::runtime::MovieCatalog catalog;
  std::string app0_root;

  FakeLogoFixture() {
    dir = std::make_unique<TempDir>("fix05_skip_engine");
    app0_root = (dir->path() / "app0").generic_string();
  }

  bool build() {
    CompactMovieSpec logo;
    logo.filename = kLogoKey;
    logo.category = "Logo";
    logo.action = "copy";
    logo.hasAudio = false;
    logo.width = hook_state->width;
    logo.height = hook_state->height;
    logo.fpsNum = static_cast<uint32_t>(hook_state->fps);
    logo.fpsDen = 1;
    logo.nbFrames = hook_state->frameCount;
    logo.outputHasCtts = false;
    if (!buildCompactCatalog({logo}, &catalog, nullptr)) {
      return false;
    }
    const std::string payload =
        (dir->path() / "app0" / "movies" / "movie_00.mp4").generic_string();
    return writeSyntheticDgfv(payload, hook_state->width, hook_state->height,
                              static_cast<uint32_t>(hook_state->fps), 1,
                              hook_state->frameCount);
  }

  dg::runtime::VideoServiceConfig serviceConfig() const {
    dg::runtime::VideoServiceConfig cfg;
    cfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
    cfg.audioSync = dg::runtime::AudioSyncMode::None;
    cfg.paths.app0Root = app0_root;
    cfg.paths.app0Mount = "/app0";
    cfg.ps4HookFactory = [state = hook_state]() {
      return std::make_unique<FakePs4DecodeHook>(state);
    };
    return cfg;
  }
};

dg::ps4app::RuntimeEngineConfig baseEngineConfig(const TempDir& dir,
                                                 const std::string& tag) {
  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = DG_BOOT_LOGO_TEST_REPO_ROOT;
  config.save_root = (dir.path() / ("save_" + tag)).generic_string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  return config;
}

void test_runtime_engine_skip_with_fake_decode() {
  std::cout << "[test] RuntimeEngine boot_logo_skip_requested over shared "
               "VideoService (fake PS4 decode hook)\n";
  FakeLogoFixture fx;
  CHECK_MSG(fx.build(), "fake logo service fixture build failed");

  // Baseline engine: real logo plays to its natural end through the fake
  // decode hook (10 frames @ 10 fps).
  MemoryFrameUploader base_mem;
  auto base_cfg = fx.serviceConfig();
  base_cfg.uploader = &base_mem;
  dg::runtime::VideoService base_service(base_cfg);
  base_service.setCatalog(fx.catalog);
  dg::ps4app::RuntimeEngineConfig base_config =
      baseEngineConfig(*fx.dir, "base");
  base_config.shared_video_service = &base_service;
  dg::ps4app::RuntimeEngine base_engine(base_config);
  std::string error;
  CHECK_MSG(base_engine.initialize(&error), error);
  CHECK_MSG(base_engine.start(&error), error);
  CHECK(base_engine.status().boot_logo_skips == 0u);
  CHECK(base_engine.status().boot_ignored_inputs == 0u);
  CHECK(base_service.stats().ends == 1u);
  CHECK(base_service.stats().framesPresented == 10u);
  CHECK(base_mem.lastFrameIndex == 9u);
  CHECK(base_engine.currentState() == dg::ps4app::RuntimeFlowState::Title);
  const int baseline_ticks = base_engine.status().boot_ticks;
  const std::uint64_t baseline_presented =
      base_service.stats().framesPresented;
  base_engine.shutdown();

  // Always-false probe: identical run through RuntimeEngine.
  {
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService service(cfg);
    service.setCatalog(fx.catalog);
    dg::ps4app::RuntimeEngineConfig config =
        baseEngineConfig(*fx.dir, "false_probe");
    config.shared_video_service = &service;
    int probes = 0;
    config.boot_logo_skip_requested = [&probes]() {
      ++probes;
      return false;
    };
    dg::ps4app::RuntimeEngine engine(config);
    std::string probe_error;
    CHECK_MSG(engine.initialize(&probe_error), probe_error);
    CHECK_MSG(engine.start(&probe_error), probe_error);
    CHECK(engine.status().boot_logo_skips == 0u);
    CHECK(engine.status().boot_ignored_inputs == 0u);
    CHECK(engine.status().boot_ticks == baseline_ticks);
    CHECK(service.stats().ends == 1u);
    CHECK(service.stats().framesPresented == baseline_presented);
    CHECK(mem.lastFrameIndex == 9u);
    CHECK(probes > 0);
    engine.shutdown();
  }

  // Skip requested on the 40th LogoState tick (~0.67s into the 1.0s logo,
  // past the 0.5s min-input gate): engine reaches title early, shared service
  // is stopped, no end-of-movie event and fewer frames decoded.
  {
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService service(cfg);
    service.setCatalog(fx.catalog);
    dg::ps4app::RuntimeEngineConfig config =
        baseEngineConfig(*fx.dir, "skip");
    config.shared_video_service = &service;
    int probes = 0;
    const int target = 40;
    config.boot_logo_skip_requested = [&probes, target]() {
      ++probes;
      return probes == target;
    };
    dg::ps4app::RuntimeEngine engine(config);
    std::string skip_error;
    CHECK_MSG(engine.initialize(&skip_error), skip_error);
    CHECK_MSG(engine.start(&skip_error), skip_error);
    CHECK(engine.running());
    CHECK(engine.status().boot_slice_ok);
    CHECK(engine.status().boot_reached_title);
    CHECK(engine.status().boot_phase == "title");
    CHECK(engine.status().boot_logo_uri == kLogoUri);
    CHECK(engine.status().boot_logo_skips == 1u);
    CHECK(engine.status().boot_notice_skips == 0u);
    CHECK(engine.status().boot_ignored_inputs == 0u);
    CHECK(engine.currentState() == dg::ps4app::RuntimeFlowState::Title);
    CHECK(probes == target);
    CHECK(engine.status().boot_ticks < baseline_ticks);
    CHECK(engine.status().boot_ticks < baseline_ticks - 10);
    CHECK(service.stats().preloads == 1u);
    CHECK(service.stats().playCalls == 1u);
    CHECK(service.stats().ends == 0u);
    CHECK(service.stats().framesPresented > 0u);
    CHECK(service.stats().framesPresented < baseline_presented);
    CHECK(service.stats().framesPresented == mem.uploadCount);
    CHECK(mem.lastFrameIndex < 9u);
    CHECK(mem.closedCount >= 1);
    CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
    std::cout << "skip-parity: engine baseline_ticks=" << baseline_ticks
              << " skipped_ticks=" << engine.status().boot_ticks
              << " probes=" << probes
              << " frames_presented=" << service.stats().framesPresented
              << " last_frame=" << mem.lastFrameIndex
              << " ends=" << service.stats().ends
              << " logo_skips=" << engine.status().boot_logo_skips << "\n";
    engine.shutdown();
    CHECK(engine.videoService() == nullptr);
    CHECK(service.hasCatalog());
    CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  }
}

std::string findRealLogoPath() {
  if (const char* explicit_path = std::getenv("DG_FIX05_LOGO_MP4");
      explicit_path != nullptr && explicit_path[0] != '\0') {
    if (std::filesystem::exists(explicit_path)) {
      return std::filesystem::path(explicit_path).generic_string();
    }
    std::cout << "real-logo: DG_FIX05_LOGO_MP4 set but missing: "
              << explicit_path << "\n";
  }
  if (const char* original_dir = std::getenv("DG_VIDEO_ORIGINAL_DIR");
      original_dir != nullptr && original_dir[0] != '\0') {
    const std::filesystem::path base(original_dir);
    const std::filesystem::path candidates[] = {
        base / "Logo" / kLogoKey,
        base / kLogoKey,
    };
    for (const auto& candidate : candidates) {
      if (std::filesystem::exists(candidate)) {
        return candidate.generic_string();
      }
    }
  }
  const std::filesystem::path cache_default =
      "C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/"
      "Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4";
  if (std::filesystem::exists(cache_default)) {
    return cache_default.generic_string();
  }
  return {};
}

void test_real_original_logo_skip() {
  std::cout << "[test] real original boot logo skip through OpenH264 "
               "VideoService + RuntimeEngine\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "real-logo-skip: skipped (OpenH264 hook not compiled in this "
                 "build)\n";
    return;
  }
  const std::string logo_path = findRealLogoPath();
  if (logo_path.empty()) {
    std::cout << "real-logo-skip: skipped (set DG_FIX05_LOGO_MP4 or "
                 "DG_VIDEO_ORIGINAL_DIR to run)\n";
    return;
  }

  TempDir dir("fix05_real_logo_skip");
  const std::filesystem::path app0 = dir.path() / "app0";
  std::error_code ec;
  std::filesystem::create_directories(app0 / "movies", ec);
  CHECK(!ec);
  std::filesystem::copy_file(
      std::filesystem::path(logo_path), app0 / "movies" / "movie_68.mp4",
      std::filesystem::copy_options::overwrite_existing, ec);
  if (ec) {
    std::cout << "real-logo-skip: copy failed: " << ec.message() << "\n";
  }
  CHECK(!ec);

  MemoryFrameUploader mem;
  dg::runtime::VideoServiceConfig cfg;
  cfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
  cfg.audioSync = dg::runtime::AudioSyncMode::None;
  cfg.paths.app0Root = app0.generic_string();
  cfg.paths.app0Mount = "/app0";
  cfg.uploader = &mem;
  dg::runtime::VideoService service(cfg);

  std::string error;
  dg::runtime::ManifestValidationReport report;
  const std::string manifest_path =
      std::string(DG_BOOT_LOGO_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";
  CHECK_MSG(service.loadManifest(manifest_path, &report, &error), error);
  CHECK(report.ok);
  CHECK(service.catalog().size() == 85u);

  std::string backend_name;
  int preload_calls = 0;
  dg::ps4app::RuntimeEngineConfig config =
      baseEngineConfig(dir, "real_skip");
  config.shared_video_service = &service;
  config.shared_video_preload =
      [&service, &backend_name, &preload_calls](std::string_view key,
                                                std::string* err) {
        ++preload_calls;
        if (!service.preload(key, err)) {
          return false;
        }
        backend_name = service.player().backendName();
        return true;
      };
  int probes = 0;
  const int target = 90;  // 1.5s into the 40.54s OP, past 0.5s min_input
  config.boot_logo_skip_requested = [&probes, target]() {
    ++probes;
    return probes == target;
  };
  dg::ps4app::RuntimeEngine engine(config);
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(engine.status().video_manifest_loaded);
  CHECK(engine.status().video_movie_count == 85u);
  CHECK_MSG(engine.start(&error), error);

  CHECK(engine.running());
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK(engine.status().boot_phase == "title");
  CHECK(engine.status().boot_logo_uri == kLogoUri);
  CHECK(engine.status().boot_logo_skips == 1u);
  CHECK(engine.status().boot_notice_skips == 0u);
  CHECK(engine.status().boot_ignored_inputs == 0u);
  CHECK(engine.status().boot_ticks < 300);
  CHECK(engine.currentState() == dg::ps4app::RuntimeFlowState::Title);
  CHECK(probes == target);
  CHECK(preload_calls == 1);
  CHECK(backend_name == "ps4-openh264-software-decode");
  const dg::runtime::VideoServiceStats& stats = service.stats();
  CHECK(stats.preloads == 1u);
  CHECK(stats.preloadFailures == 0u);
  CHECK(stats.playCalls == 1u);
  CHECK(stats.uploadFailures == 0u);
  CHECK(stats.ends == 0u);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(stats.framesPresented > 0u);
  CHECK(stats.framesPresented < 973u);
  CHECK(stats.framesPresented == mem.uploadCount);
  CHECK(mem.lastFrameIndex < 972u);
  CHECK(mem.width == 1920u && mem.height == 1080u);
  CHECK(mem.closedCount >= 1);
  std::cout << "real-logo-skip: backend=" << backend_name
            << " probes=" << probes
            << " boot_ticks=" << engine.status().boot_ticks
            << " presented=" << stats.framesPresented
            << " last_frame=" << mem.lastFrameIndex
            << " ends=" << stats.ends
            << " logo_skips=" << engine.status().boot_logo_skips << "\n";
  engine.shutdown();
  CHECK(engine.videoService() == nullptr);
  CHECK(service.hasCatalog());
}

}  // namespace

int main() {
  test_skip_input_mapping();
  test_headless_skip_parity();
  test_runtime_engine_skip_with_fake_decode();
  test_real_original_logo_skip();

  if (dg::runtime::test::g_failures == 0) {
    std::printf("dg_ps4_boot_logo_skip_tests: PASS checks=%d\n",
                dg::runtime::test::g_checks);
    return 0;
  }
  std::printf("dg_ps4_boot_logo_skip_tests: %d failure(s) of %d checks\n",
              dg::runtime::test::g_failures, dg::runtime::test::g_checks);
  return 1;
}
