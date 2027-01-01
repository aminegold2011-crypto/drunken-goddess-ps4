// Host tests for the fix05 production movie-command routing slice
// (helper agent-39): recovered EventScript movie commands and movie waits
// routed through MoviePresentationService onto the single VideoService.
//
// Covers:
//   * truthful router capability filtering (only recovered movie/wait kinds
//     are accepted; other presentation/dialogue/wait events stay unrouted);
//   * the 11 recovered comic movie data assets
//     (analysis/gameplay/extracted/ui/comic_movies.json) mapped to their
//     FamAnimationData.MediaSource movie paths;
//   * deterministic state-machine coverage over a synthetic 10-frame movie
//     with a fake PS4 decode hook: PlayFullscreenMovie / PlayMovie /
//     PreloadMovie / PauseMovie / StopMovie / HideFullscreenMovie /
//     WaitFullscreenMovie (+ recovered MaxWaitSeconds timer cap, default
//     15.0 s, 0 disables) / KeepOnEnd / WaitMovieTime, failure reporting;
//   * env-gated real original movie decode through OpenH264 + VideoService +
//     RuntimeEngine recovered scripts:
//       - CS_Battle_FamRule_CutIn (PlayFullscreenMovie T_FAM_RULE_CUTIN)
//       - CS_EVENT_END05_00 (PlayFullscreenMovie T_PRERENDER_TOILET_STAIRS_DEATH
//         + real WaitFullscreenMovie suspend/resume)
//       - CS_Search_FamRoomDocuments (PlayMovie DA_ComicMovie_SpecialArt000
//         -> T_SPECIALART_000 alias)
//
// No PS4 SDK headers are included; no original media is committed (originals
// are copied into a temp app0 directory at test time and removed).
#include "test_harness.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "dg/event_runtime/event_router.hpp"
#include "dg/save/json.hpp"
#include "dg/story/vm.hpp"
#include "ps4_app/movie_presentation_service.h"
#include "ps4_app/runtime_engine.h"
#include "runtime/sha256.h"
#include "runtime/video_service.h"
#include "video/ps4_decode_hook.h"
#include "video/ps4_openh264_hook.h"
#include "video/video_uploader.h"

#ifndef DG_MOVIE_ROUTING_TEST_REPO_ROOT
#define DG_MOVIE_ROUTING_TEST_REPO_ROOT "."
#endif

namespace {

using dg::event_runtime::EventRouter;
using dg::event_runtime::RecordingDialogueService;
using dg::event_runtime::RecordingPresentationService;
using dg::event_runtime::RouteCategory;
using dg::ps4app::MovieCommandStats;
using dg::ps4app::MoviePresentationService;
using dg::runtime::test::MemoryFrameUploader;
using dg::runtime::test::TempDir;
using dg::story::Json;
using dg::story::OutputEvent;

constexpr const char* kFakeMovieKey =
    "/Game/Bacchus/Movie/Event/T_TEST_FAKE.T_TEST_FAKE";
constexpr const char* kComicJsonSha256 =
    "0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6";

OutputEvent makeEvent(const std::string& kind, const std::string& movie = {},
                      bool keep_on_end = false) {
  OutputEvent event;
  event.kind = kind;
  event.payload = Json::object();
  if (!movie.empty()) {
    event.payload.set("movie", Json(movie));
  }
  if (keep_on_end) {
    event.payload.set("keep_on_end", Json(true));
  }
  return event;
}

// ---------------------------------------------------------------------------
// Fake PS4 decode hook + synthetic fixture (deterministic, no media files)
// ---------------------------------------------------------------------------
struct FakeMovieState {
  int openCalls = 0;
  int readCalls = 0;
  int closeCalls = 0;
  uint32_t width = 8;
  uint32_t height = 8;
  double fps = 10.0;
  uint32_t frameCount = 10;
};

class FakeMovieHook final : public dg::video::Ps4VideoDecodeHook {
 public:
  explicit FakeMovieHook(std::shared_ptr<FakeMovieState> state)
      : state_(std::move(state)) {}

  dg::video::Ps4DecodeCapabilities queryCapabilities() const override {
    dg::video::Ps4DecodeCapabilities caps;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "fix05 movie routing synthetic hook";
    return caps;
  }

  bool open(const dg::video::Ps4DecoderConfig& config,
            dg::video::VideoInfo* outInfo, std::string* error) override {
    ++state_->openCalls;
    if (config.streamUri.empty()) {
      if (error != nullptr) {
        *error = "fake-movie-hook: empty stream uri";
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
        *error = "fake-movie-hook: frame out of range";
      }
      return false;
    }
    outRgba = dg::runtime::test::makeUniformFrame(info_.width, info_.height,
                                                 frameIndex);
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
    return "fix05-movie-routing-fake-hook";
  }

 private:
  std::shared_ptr<FakeMovieState> state_;
  bool open_ = false;
  dg::video::VideoInfo info_;
};

struct SyntheticMovieFixture {
  std::unique_ptr<TempDir> dir;
  std::shared_ptr<FakeMovieState> hook_state =
      std::make_shared<FakeMovieState>();
  dg::runtime::MovieCatalog catalog;
  std::string app0_root;

  SyntheticMovieFixture() {
    dir = std::make_unique<TempDir>("fix05_movie_routing");
    app0_root = (dir->path() / "app0").generic_string();
  }

  bool build() {
    dg::runtime::test::CompactMovieSpec movie;
    movie.filename = "T_TEST_FAKE.mp4";
    movie.category = "Event";
    movie.action = "copy";
    movie.hasAudio = false;
    movie.width = hook_state->width;
    movie.height = hook_state->height;
    movie.fpsNum = static_cast<uint32_t>(hook_state->fps);
    movie.fpsDen = 1;
    movie.nbFrames = hook_state->frameCount;
    movie.outputHasCtts = false;
    if (!dg::runtime::test::buildCompactCatalog({movie}, &catalog, nullptr)) {
      return false;
    }
    const std::string payload =
        (dir->path() / "app0" / "movies" / "movie_00.mp4").generic_string();
    return dg::runtime::test::writeSyntheticDgfv(
        payload, hook_state->width, hook_state->height,
        static_cast<uint32_t>(hook_state->fps), 1, hook_state->frameCount);
  }

  dg::runtime::VideoServiceConfig serviceConfig() const {
    dg::runtime::VideoServiceConfig cfg;
    cfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
    cfg.audioSync = dg::runtime::AudioSyncMode::None;
    cfg.paths.app0Root = app0_root;
    cfg.paths.app0Mount = "/app0";
    cfg.ps4HookFactory = [state = hook_state]() {
      return std::make_unique<FakeMovieHook>(state);
    };
    return cfg;
  }
};

// ---------------------------------------------------------------------------
// Router capability filter + comic alias table
// ---------------------------------------------------------------------------
void test_router_capability_filter() {
  std::cout << "[test] EventRouter movie/wait capability filter keeps other "
               "events truthfully unrouted\n";
  MoviePresentationService service(nullptr);
  EventRouter router;
  router.set_presentation_service(&service);
  router.set_dialogue_service(&service);

  CHECK(router.dispatch(makeEvent("play_movie", kFakeMovieKey)) ==
        RouteCategory::Movie);
  CHECK(router.dispatch(makeEvent("wait_movie_time")) ==
        RouteCategory::Wait);
  CHECK(router.dispatch(makeEvent("wait_fullscreen_movie")) ==
        RouteCategory::Wait);
  CHECK(router.dispatch(makeEvent("fade_in")) == RouteCategory::Fade);
  CHECK(router.dispatch(makeEvent("start_comic")) == RouteCategory::Comic);
  CHECK(router.dispatch(makeEvent("dialogue")) == RouteCategory::Dialogue);
  CHECK(router.dispatch(makeEvent("wait_next")) == RouteCategory::Wait);
  CHECK(router.dispatch(makeEvent("wait_select_glass")) ==
        RouteCategory::Wait);

  const dg::event_runtime::RouterStats stats = router.stats();
  CHECK(stats.total_events == 8);
  CHECK(stats.typed_command_events == 8);
  CHECK(stats.routed_events == 3);
  CHECK(stats.unrouted_events == 5);
  CHECK(stats.unrouted_by_category.at("fade") == 1);
  CHECK(stats.unrouted_by_category.at("comic") == 1);
  CHECK(stats.unrouted_by_category.at("dialogue") == 1);
  CHECK(stats.unrouted_by_category.at("wait") == 2);
  CHECK(stats.unhandled_kinds.count("fade_in") == 1);
  CHECK(stats.unhandled_kinds.count("start_comic") == 1);
  CHECK(stats.unhandled_kinds.count("dialogue") == 1);
  CHECK(stats.unhandled_kinds.count("wait_next") == 1);
  CHECK(stats.unhandled_kinds.count("wait_select_glass") == 1);
  CHECK(stats.unhandled_kinds.count("play_movie") == 0);
  CHECK(stats.unhandled_kinds.count("wait_movie_time") == 0);
  CHECK(stats.unhandled_kinds.count("wait_fullscreen_movie") == 0);

  const MovieCommandStats movie = service.stats();
  CHECK(movie.commands_handled == 3);
  CHECK(movie.play_movie == 1);
  CHECK(movie.wait_movie_time == 1);
  CHECK(movie.wait_fullscreen_movie == 1);
  CHECK(movie.waits_armed == 1);
  CHECK(movie.waits_resolved == 0);
  CHECK(movie.play_failures == 1);
  CHECK(movie.last_error.find("video service unavailable") !=
        std::string::npos);

  // Unmodified recording services keep the default accepts=true behaviour.
  RecordingPresentationService presentation;
  RecordingDialogueService dialogue;
  EventRouter legacy;
  legacy.set_presentation_service(&presentation);
  legacy.set_dialogue_service(&dialogue);
  legacy.dispatch(makeEvent("fade_in"));
  legacy.dispatch(makeEvent("dialogue"));
  CHECK(legacy.stats().routed_events == 2);
  CHECK(legacy.stats().unrouted_events == 0);
}

void test_comic_alias_table_matches_recovered_json() {
  std::cout << "[test] comic movie data-asset aliases match recovered "
               "comic_movies.json\n";
  const std::string json_path =
      std::string(DG_MOVIE_ROUTING_TEST_REPO_ROOT) +
      "/analysis/gameplay/extracted/ui/comic_movies.json";
  std::ifstream in(json_path, std::ios::binary);
  CHECK_MSG(in.good(), "cannot open " << json_path);
  if (!in.good()) {
    return;
  }
  std::stringstream buffer;
  buffer << in.rdbuf();
  const std::string text = buffer.str();
  CHECK(dg::runtime::sha256Hex(text) == kComicJsonSha256);

  const dg::save::Result<Json> parsed = dg::save::parse_json(text);
  CHECK(parsed.ok());
  if (!parsed.ok()) {
    return;
  }
  const Json* assets = parsed.value().find("assets");
  CHECK(assets != nullptr && assets->is_array());
  if (assets == nullptr || !assets->is_array()) {
    return;
  }
  int checked = 0;
  for (const Json& asset : assets->as_array()) {
    const Json* asset_path = asset.find("asset");
    const Json* properties = asset.find("properties");
    if (asset_path == nullptr || !asset_path->is_string() ||
        properties == nullptr) {
      CHECK(false);
      continue;
    }
    const Json* fam = properties->find("FamAnimationData");
    const Json* media = fam != nullptr ? fam->find("MediaSource") : nullptr;
    const Json* source = media != nullptr ? media->find("asset") : nullptr;
    CHECK(source != nullptr && source->is_string());
    if (source == nullptr || !source->is_string()) {
      continue;
    }
    const std::string path = asset_path->as_string();
    const std::string base = path.substr(path.rfind('/') + 1);
    const std::string object_path = path + "." + base;
    const std::string media_source = source->as_string();
    CHECK(MoviePresentationService::resolveComicMovieSource(object_path) ==
          media_source);
    CHECK(MoviePresentationService::resolveComicMovieSource(path) ==
          media_source);
    CHECK(MoviePresentationService::resolveComicMovieSource(base) ==
          media_source);
    CHECK(MoviePresentationService::resolveMovieKey(object_path) ==
          media_source);
    ++checked;
  }
  CHECK(checked == 11);
  std::cout << "comic-alias: checked=" << checked
            << " json_sha256=" << kComicJsonSha256 << "\n";

  // Direct UE movie paths pass through unchanged; unknown comic assets do not
  // silently resolve to some other movie.
  const std::string direct =
      "/Game/Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.T_FAM_RULE_CUTIN";
  CHECK(MoviePresentationService::resolveMovieKey(direct) == direct);
  CHECK(MoviePresentationService::resolveComicMovieSource(direct).empty());
  const std::string unknown =
      "/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_DoesNotExist."
      "DA_ComicMovie_DoesNotExist";
  CHECK(MoviePresentationService::resolveComicMovieSource(unknown).empty());
  CHECK(MoviePresentationService::resolveMovieKey(unknown) == unknown);
  CHECK(MoviePresentationService::resolveMovieKey("").empty());
}

// ---------------------------------------------------------------------------
// Deterministic synthetic state-machine coverage
// ---------------------------------------------------------------------------
void test_synthetic_movie_state_machine() {
  std::cout << "[test] MoviePresentationService state machine over synthetic "
               "10-frame movie\n";

  // 1. Fullscreen movie + wait resolves only after the movie ends;
  //    KeepOnEnd=false auto-stops and releases the texture.
  {
    SyntheticMovieFixture fx;
    CHECK_MSG(fx.build(), "synthetic fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    int resumes = 0;
    service.setResumeExternalCallback([&resumes]() { ++resumes; });
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);

    CHECK(router.dispatch(makeEvent("play_fullscreen_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Playing);
    CHECK(service.fullscreenMovieActive());
    CHECK(service.stats().plays_started == 1);
    CHECK(service.stats().preloads_ok == 1);
    CHECK(service.stats().play_failures == 0);

    CHECK(router.dispatch(makeEvent("wait_fullscreen_movie")) ==
          RouteCategory::Wait);
    CHECK(service.waitPending());
    CHECK(service.stats().waits_armed == 1);
    CHECK(resumes == 0);

    int steps = 0;
    while (service.waitPending() && steps < 200) {
      video.update(0.1);
      const dg::runtime::VideoServiceState before_tick = video.state();
      if (before_tick == dg::runtime::VideoServiceState::Playing ||
          before_tick == dg::runtime::VideoServiceState::FadingIn) {
        CHECK(resumes == 0);
      }
      service.tick(0.1);
      ++steps;
    }
    CHECK(!service.waitPending());
    CHECK(resumes == 1);
    CHECK(service.stats().waits_resolved == 1);
    CHECK(service.stats().waits_resolved_after_playback == 1);
    CHECK(service.stats().waits_resolved_immediately == 0);
    CHECK(service.stats().fullscreen_movies_ended == 1);
    CHECK(service.stats().stops == 1);
    CHECK(!service.fullscreenMovieActive());
    CHECK(video.state() == dg::runtime::VideoServiceState::Idle);
    CHECK(video.stats().ends == 1);
    CHECK(video.stats().framesPresented == mem.uploadCount);
    CHECK(video.stats().framesPresented >= 10u);
    CHECK(mem.lastFrameIndex == 9u);
    CHECK(video.stats().uploadFailures == 0);
    std::cout << "synthetic: fullscreen_wait steps=" << steps
              << " presented=" << video.stats().framesPresented
              << " uploads=" << mem.uploadCount
              << " stops=" << service.stats().stops << "\n";
  }

  // 2. PlayMovie / PauseMovie / StopMovie / unknown movie / empty payload.
  {
    SyntheticMovieFixture fx;
    CHECK_MSG(fx.build(), "synthetic fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);

    CHECK(router.dispatch(makeEvent("play_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Playing);
    CHECK(!service.fullscreenMovieActive());
    CHECK(service.stats().play_movie == 1);
    CHECK(service.stats().plays_started == 1);
    video.update(0.1);
    service.tick(0.1);
    video.update(0.1);
    service.tick(0.1);
    const uint32_t frame_before_pause = video.currentFrameIndex();
    const uint64_t presented_before_pause = video.stats().framesPresented;
    CHECK(presented_before_pause > 0u);

    CHECK(router.dispatch(makeEvent("pause_movie")) == RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Paused);
    CHECK(service.stats().pauses == 1);
    for (int i = 0; i < 5; ++i) {
      video.update(0.1);
      service.tick(0.1);
    }
    CHECK(video.state() == dg::runtime::VideoServiceState::Paused);
    CHECK(video.currentFrameIndex() == frame_before_pause);
    CHECK(video.stats().framesPresented == presented_before_pause);

    CHECK(router.dispatch(makeEvent("stop_movie")) == RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Idle);
    CHECK(service.stats().stops == 1);
    CHECK(service.stats().fullscreen_movies_ended == 0);

    CHECK(router.dispatch(makeEvent("play_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Playing);
    CHECK(router.dispatch(makeEvent(
              "play_movie",
              "/Game/Bacchus/Movie/Event/T_MISSING.T_MISSING")) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Error);
    CHECK(service.stats().play_failures == 1);
    CHECK(service.stats().last_error.find("preload failed") !=
          std::string::npos);
    CHECK(service.stats().last_error.find("T_MISSING") != std::string::npos);

    CHECK(router.dispatch(makeEvent("preload_movie", "")) ==
          RouteCategory::Movie);
    CHECK(service.stats().last_error.find("no movie reference") !=
          std::string::npos);
    CHECK(service.stats().play_failures == 1);

    // wait_movie_time is accepted by the movie dialogue consumer (the VM
    // itself owns the Seconds timer wait) and never touches the video.
    CHECK(router.dispatch(makeEvent("wait_movie_time")) ==
          RouteCategory::Wait);
    CHECK(service.stats().wait_movie_time == 1);
    CHECK(video.state() == dg::runtime::VideoServiceState::Error);
  }

  // 3. KeepOnEnd=true holds the last frame; wait resolves on end and
  //    HideFullscreenMovie releases the held frame.
  {
    SyntheticMovieFixture fx;
    CHECK_MSG(fx.build(), "synthetic fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    int resumes = 0;
    service.setResumeExternalCallback([&resumes]() { ++resumes; });
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);

    CHECK(router.dispatch(makeEvent("play_fullscreen_movie", kFakeMovieKey,
                                    /*keep_on_end=*/true)) ==
          RouteCategory::Movie);
    CHECK(router.dispatch(makeEvent("wait_fullscreen_movie")) ==
          RouteCategory::Wait);
    int steps = 0;
    while (service.waitPending() && steps < 200) {
      video.update(0.1);
      service.tick(0.1);
      ++steps;
    }
    CHECK(!service.waitPending());
    CHECK(resumes == 1);
    CHECK(service.stats().waits_resolved_after_playback == 1);
    CHECK(service.stats().fullscreen_movies_ended == 1);
    CHECK(service.stats().stops == 0);
    CHECK(!service.fullscreenMovieActive());
    CHECK(video.state() == dg::runtime::VideoServiceState::Ended);
    CHECK(mem.lastFrameIndex == 9u);

    CHECK(router.dispatch(makeEvent("hide_fullscreen_movie")) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Idle);
    CHECK(service.stats().stops == 1);
    CHECK(!service.fullscreenMovieActive());
  }

  // 4. WaitFullscreenMovie with nothing playing resolves on the next tick.
  {
    MoviePresentationService service(nullptr);
    int resumes = 0;
    service.setResumeExternalCallback([&resumes]() { ++resumes; });
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);
    CHECK(router.dispatch(makeEvent("wait_fullscreen_movie")) ==
          RouteCategory::Wait);
    CHECK(service.waitPending());
    CHECK(service.stats().waits_armed == 1);
    CHECK(resumes == 0);
    service.tick(0.016);
    CHECK(!service.waitPending());
    CHECK(resumes == 1);
    CHECK(service.stats().waits_resolved == 1);
    CHECK(service.stats().waits_resolved_immediately == 1);
    CHECK(service.stats().waits_resolved_after_playback == 0);
  }

  // 4b. fix05 agent-59: WaitFullscreenMovie MaxWaitSeconds cap (recovered
  //     BCS_ChobiCommand_WaitFullscreenMovie CField @0x98, exe default 15.0f =
  //     0x41700000). A 10 s movie with max_wait_seconds=1.0 resolves the wait
  //     at the cap while the fullscreen movie keeps playing; max_wait_seconds
  //     =0 disables the timer so the wait resolves only when the movie ends;
  //     a payload without max_wait_seconds uses the recovered 15.0 s default.
  {
    SyntheticMovieFixture fx;
    fx.hook_state->frameCount = 300;
    fx.hook_state->fps = 30.0;
    CHECK_MSG(fx.build(), "synthetic timeout fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    int resumes = 0;
    service.setResumeExternalCallback([&resumes]() { ++resumes; });
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);

    CHECK(router.dispatch(makeEvent("play_fullscreen_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    CHECK(service.fullscreenMovieActive());
    CHECK(video.state() == dg::runtime::VideoServiceState::Playing);

    OutputEvent wait_event = makeEvent("wait_fullscreen_movie");
    wait_event.payload.set("max_wait_seconds", Json(1.0));
    CHECK(router.dispatch(wait_event) == RouteCategory::Wait);
    CHECK(service.waitPending());
    CHECK(service.waitMaxSeconds() == 1.0);
    CHECK(service.stats().waits_armed == 1);

    int steps = 0;
    while (service.waitPending() && steps < 100) {
      video.update(0.1);
      service.tick(0.1);
      ++steps;
    }
    CHECK(steps == 10);
    CHECK(!service.waitPending());
    CHECK(resumes == 1);
    CHECK(service.stats().waits_resolved == 1);
    CHECK(service.stats().waits_resolved_by_timeout == 1);
    CHECK(service.stats().waits_resolved_after_playback == 0);
    CHECK(service.stats().waits_resolved_immediately == 0);
    // The movie itself is NOT stopped by the wait timer.
    CHECK(service.fullscreenMovieActive());
    CHECK(video.state() == dg::runtime::VideoServiceState::Playing ||
          video.state() == dg::runtime::VideoServiceState::FadingIn);
    std::cout << "wait-max-default: recovered="
              << MoviePresentationService::kDefaultWaitMaxSeconds << "\n";
  }
  {
    // VM shape: ScriptVm::handle_external emits the raw `properties` object
    // (no normalized top-level max_wait_seconds). A serialized MaxWaitSeconds
    // property must still set the timer cap.
    SyntheticMovieFixture fx;
    fx.hook_state->frameCount = 300;
    fx.hook_state->fps = 30.0;
    CHECK_MSG(fx.build(), "synthetic vm-payload fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    int resumes = 0;
    service.setResumeExternalCallback([&resumes]() { ++resumes; });
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);
    CHECK(router.dispatch(makeEvent("play_fullscreen_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    OutputEvent wait_event;
    wait_event.kind = "wait_fullscreen_movie";
    wait_event.payload = Json::object();
    Json::Object props;
    props["MaxWaitSeconds"] = Json(0.5);
    wait_event.payload.set("properties", Json(std::move(props)));
    CHECK(router.dispatch(wait_event) == RouteCategory::Wait);
    CHECK(service.waitMaxSeconds() == 0.5);
    int steps = 0;
    while (service.waitPending() && steps < 100) {
      video.update(0.1);
      service.tick(0.1);
      ++steps;
    }
    CHECK(steps == 5);
    CHECK(!service.waitPending());
    CHECK(resumes == 1);
    CHECK(service.stats().waits_resolved_by_timeout == 1);
    CHECK(service.fullscreenMovieActive());
  }
  {
    SyntheticMovieFixture fx;
    fx.hook_state->frameCount = 60;
    fx.hook_state->fps = 30.0;
    CHECK_MSG(fx.build(), "synthetic default-wait fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);
    CHECK(router.dispatch(makeEvent("play_fullscreen_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    // No max_wait_seconds in the payload -> recovered default 15.0 s; the 2 s
    // movie ends first, so the wait resolves after playback, not by timeout.
    CHECK(router.dispatch(makeEvent("wait_fullscreen_movie")) ==
          RouteCategory::Wait);
    CHECK(service.waitMaxSeconds() ==
          MoviePresentationService::kDefaultWaitMaxSeconds);
    int steps = 0;
    while (service.waitPending() && steps < 200) {
      video.update(0.1);
      service.tick(0.1);
      ++steps;
    }
    CHECK(!service.waitPending());
    CHECK(service.stats().waits_resolved_by_timeout == 0);
    CHECK(service.stats().waits_resolved_after_playback == 1);
  }
  {
    SyntheticMovieFixture fx;
    fx.hook_state->frameCount = 300;
    fx.hook_state->fps = 30.0;
    CHECK_MSG(fx.build(), "synthetic timer-off fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);
    CHECK(router.dispatch(makeEvent("play_fullscreen_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    // max_wait_seconds <= 0 disables the timer like bcs_arm_wait_timer's
    // `max_wait_seconds > 0` guard: the wait only resolves when the movie ends.
    OutputEvent wait_event = makeEvent("wait_fullscreen_movie");
    wait_event.payload.set("max_wait_seconds", Json(0.0));
    CHECK(router.dispatch(wait_event) == RouteCategory::Wait);
    CHECK(service.waitMaxSeconds() == 0.0);
    int steps = 0;
    while (service.waitPending() && steps < 400) {
      video.update(0.1);
      service.tick(0.1);
      ++steps;
    }
    CHECK(!service.waitPending());
    CHECK(service.stats().waits_resolved_by_timeout == 0);
    CHECK(service.stats().waits_resolved_after_playback == 1);
  }

  // 5. PreloadMovie -> PlayMovie (non-fullscreen) -> natural end (held) ->
  //    StopMovie releases the ended movie.
  {
    SyntheticMovieFixture fx;
    CHECK_MSG(fx.build(), "synthetic fixture build failed");
    MemoryFrameUploader mem;
    auto cfg = fx.serviceConfig();
    cfg.uploader = &mem;
    dg::runtime::VideoService video(cfg);
    video.setCatalog(fx.catalog);
    MoviePresentationService service(&video);
    EventRouter router;
    router.set_presentation_service(&service);
    router.set_dialogue_service(&service);

    CHECK(router.dispatch(makeEvent("preload_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Ready);
    CHECK(service.stats().preloads_ok == 1);
    CHECK(service.stats().plays_started == 0);
    CHECK(service.stats().preload_requests == 1);

    CHECK(router.dispatch(makeEvent("play_movie", kFakeMovieKey)) ==
          RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Playing);
    CHECK(service.stats().preloads_ok == 2);
    CHECK(service.stats().plays_started == 1);
    CHECK(service.stats().preload_requests == 2);

    int steps = 0;
    while (video.state() != dg::runtime::VideoServiceState::Ended &&
           steps < 200) {
      video.update(0.1);
      service.tick(0.1);
      ++steps;
    }
    CHECK(video.state() == dg::runtime::VideoServiceState::Ended);
    CHECK(service.stats().fullscreen_movies_ended == 0);
    CHECK(service.stats().stops == 0);
    CHECK(mem.lastFrameIndex == 9u);

    CHECK(router.dispatch(makeEvent("stop_movie")) == RouteCategory::Movie);
    CHECK(video.state() == dg::runtime::VideoServiceState::Idle);
    CHECK(service.stats().stops == 1);
  }
}

// ---------------------------------------------------------------------------
// Real original movies through VideoService + RuntimeEngine recovered scripts
// ---------------------------------------------------------------------------
struct RealMovieSource {
  const char* relpath;
  const char* filename;
  const char* app0_name;
};

const RealMovieSource kRealMovies[] = {
    {"Fam/T_FAM_RULE_CUTIN.mp4", "T_FAM_RULE_CUTIN.mp4", "movie_51.mp4"},
    {"Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4",
     "T_PRERENDER_TOILET_STAIRS_DEATH.mp4", "movie_09.mp4"},
    {"Event/T_SPECIALART_000.mp4", "T_SPECIALART_000.mp4", "movie_10.mp4"},
};

// Unused source (T_EVENT_010_090 keeps the alias table anchored on a second
// recovered script asset); copied only when present.
const RealMovieSource kOptionalMovie = {
    "Event/T_EVENT_010_090.mp4", "T_EVENT_010_090.mp4", "movie_00.mp4"};

std::string findOriginalMovie(const std::filesystem::path& base,
                              const RealMovieSource& movie) {
  const std::filesystem::path candidates[] = {
      base / movie.relpath,
      base / movie.filename,
      base / "Content" / "Bacchus" / "Movie" / movie.relpath,
      base / "Bacchus" / "Movie" / movie.relpath,
  };
  for (const auto& candidate : candidates) {
    if (std::filesystem::exists(candidate)) {
      return candidate.generic_string();
    }
  }
  return {};
}

std::filesystem::path originalsBase() {
  if (const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
      env != nullptr && env[0] != '\0') {
    return std::filesystem::path(env);
  }
  const std::filesystem::path cache_default =
      "C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/"
      "Bacchus/Movie";
  if (std::filesystem::exists(cache_default)) {
    return cache_default;
  }
  return {};
}

struct PreloadRecord {
  std::string key;
  std::string backend;
  dg::video::VideoInfo info;
  double duration = 0.0;
  bool has_audio = false;
};

bool readFileBytes(const std::string& path, std::string* out) {
  std::ifstream in(path, std::ios::binary);
  if (!in.good()) {
    return false;
  }
  std::stringstream buffer;
  buffer << in.rdbuf();
  *out = buffer.str();
  return true;
}

void test_real_original_script_movies() {
  std::cout << "[test] real original movie decode through recovered scripts "
               "(OpenH264 + VideoService + RuntimeEngine)\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "real-movies: skipped (OpenH264 hook not compiled in this "
                 "build)\n";
    return;
  }
  const std::filesystem::path base = originalsBase();
  if (base.empty() || !std::filesystem::exists(base)) {
    std::cout << "real-movies: skipped (set DG_VIDEO_ORIGINAL_DIR or stage "
                 "the original movie extraction)\n";
    return;
  }

  std::vector<std::string> sources;
  for (const RealMovieSource& movie : kRealMovies) {
    const std::string found = findOriginalMovie(base, movie);
    if (found.empty()) {
      std::cout << "real-movies: skipped (missing " << movie.relpath
                << " under " << base.generic_string() << ")\n";
      return;
    }
    sources.push_back(found);
  }

  TempDir dir("fix05_movie_routing_real");
  const std::filesystem::path app0 = dir.path() / "app0";
  std::error_code ec;
  std::filesystem::create_directories(app0 / "movies", ec);
  CHECK(!ec);

  constexpr std::size_t kRealMovieCount =
      sizeof(kRealMovies) / sizeof(kRealMovies[0]);
  for (std::size_t i = 0; i < kRealMovieCount; ++i) {
    std::string bytes;
    CHECK_MSG(readFileBytes(sources[i], &bytes),
              "read " << sources[i] << " failed");
    const std::string sha = dg::runtime::sha256Hex(bytes);
    const std::filesystem::path dst = app0 / "movies" / kRealMovies[i].app0_name;
    std::filesystem::copy_file(std::filesystem::path(sources[i]), dst,
                               std::filesystem::copy_options::overwrite_existing,
                               ec);
    CHECK_MSG(!ec, "copy " << sources[i] << " failed: " << ec.message());
    std::cout << "real-movies: source=" << kRealMovies[i].relpath
              << " bytes=" << bytes.size() << " sha256=" << sha
              << " -> app0/movies/" << kRealMovies[i].app0_name << "\n";
  }
  if (!findOriginalMovie(base, kOptionalMovie).empty()) {
    const std::string found = findOriginalMovie(base, kOptionalMovie);
    std::filesystem::copy_file(
        std::filesystem::path(found),
        app0 / "movies" / kOptionalMovie.app0_name,
        std::filesystem::copy_options::overwrite_existing, ec);
    CHECK(!ec);
  }

  MemoryFrameUploader mem;
  dg::runtime::VideoServiceConfig vcfg;
  vcfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
  vcfg.audioSync = dg::runtime::AudioSyncMode::None;
  vcfg.paths.app0Root = app0.generic_string();
  vcfg.paths.app0Mount = "/app0";
  vcfg.uploader = &mem;
  dg::runtime::VideoService service(vcfg);

  std::string error;
  dg::runtime::ManifestValidationReport report;
  const std::string manifest_path =
      std::string(DG_MOVIE_ROUTING_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";
  CHECK_MSG(service.loadManifest(manifest_path, &report, &error), error);
  CHECK(report.ok);
  CHECK(report.videosChecked == 85u);
  CHECK(service.catalog().size() == 85u);

  std::vector<PreloadRecord> preloads;
  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = DG_MOVIE_ROUTING_TEST_REPO_ROOT;
  config.save_root = (dir.path() / "save").generic_string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  config.enable_boot_slice = false;
  config.enable_ui = false;
  config.shared_video_service = &service;
  config.shared_video_preload =
      [&service, &preloads](std::string_view key, std::string* err) {
        if (!service.preload(key, err)) {
          return false;
        }
        PreloadRecord record;
        record.key.assign(key.data(), key.size());
        record.backend = service.player().backendName();
        record.info = service.player().info();
        record.duration = service.durationSeconds();
        record.has_audio = service.hasAudioTrack();
        preloads.push_back(std::move(record));
        return true;
      };

  dg::ps4app::RuntimeEngine engine(config);
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(engine.status().video_manifest_loaded);
  CHECK(engine.status().video_movie_count == 85u);
  CHECK(engine.status().story_loaded);
  CHECK(engine.status().movie_routing_enabled);
  CHECK_MSG(engine.start(&error), error);
  CHECK(engine.running());
  CHECK(engine.status().movie_routing_enabled);

  // ---- Script 1: CS_Battle_FamRule_CutIn (PlayFullscreenMovie) ----
  error.clear();
  CHECK_MSG(engine.runStoryScript(
                "/Game/Bacchus/EventScript/Battle/CS_Battle_FamRule_CutIn",
                &error),
            error);
  {
    const dg::ps4app::RuntimeEngineStatus st = engine.status();
    CHECK(!st.story_waiting_external);
    CHECK(st.story_last_error.empty());
    CHECK(st.movie_last_key ==
          "/Game/Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.T_FAM_RULE_CUTIN");
    CHECK(st.movie_play_commands == 1);
    CHECK(st.movie_plays_started == 1);
    CHECK(st.movie_preloads_ok == 1);
    CHECK(st.movie_play_failures == 0);
    CHECK(st.movie_fullscreen_active);
    CHECK(st.movie_stops == 0);
    CHECK(st.movie_last_error.empty());
    CHECK(st.story_scripts_finished == 1);
    CHECK(st.story_router_routed_events == 1);
    CHECK(st.story_router_unrouted_events == 0);
    CHECK(preloads.size() == 1);
    if (!preloads.empty()) {
      CHECK(preloads[0].key ==
            "/Game/Bacchus/Movie/Fam/T_FAM_RULE_CUTIN.T_FAM_RULE_CUTIN");
      CHECK(preloads[0].backend == "ps4-openh264-software-decode");
      CHECK(preloads[0].info.width == 1920u);
      CHECK(preloads[0].info.height == 1080u);
      CHECK_NEAR(preloads[0].info.fps, 24.0, 1e-6);
      CHECK(preloads[0].info.frameCount == 42u);
      CHECK_NEAR(preloads[0].duration, 1.75, 1e-3);
      CHECK(!preloads[0].has_audio);
    }
    CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  }

  int fam_ticks = 0;
  const double dt24 = 1.0 / 24.0;
  while (engine.status().movie_fullscreen_active && fam_ticks < 2000) {
    service.update(dt24);
    CHECK(engine.tick(dt24));
    ++fam_ticks;
  }
  {
    const dg::ps4app::RuntimeEngineStatus st = engine.status();
    CHECK(!st.movie_fullscreen_active);
    CHECK(st.movie_stops == 1);
    CHECK(st.movie_waits_armed == 0);
    CHECK(st.story_scripts_finished == 1);
    CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
    CHECK(service.stats().ends == 1);
    CHECK(service.stats().framesPresented == mem.uploadCount);
    CHECK(service.stats().framesPresented >= 42u);
    CHECK(mem.lastFrameIndex == 41u);
    CHECK(service.stats().uploadFailures == 0);
    std::cout << "real-movies: script=CS_Battle_FamRule_CutIn key="
              << st.movie_last_key << " ticks=" << fam_ticks
              << " presented=" << service.stats().framesPresented
              << " uploads=" << mem.uploadCount << " last_frame="
              << mem.lastFrameIndex << " ends=" << service.stats().ends
              << " auto_stops=" << st.movie_stops << "\n";
  }

  // ---- Script 2: CS_EVENT_END05_00 (fullscreen movie + WaitFullscreenMovie) ----
  const std::uint64_t uploads_before_end05 = mem.uploadCount;
  const uint64_t presented_before_end05 = service.stats().framesPresented;
  {
    const std::uint64_t uploads_before = mem.uploadCount;
    const std::uint64_t routed_before =
        engine.status().story_router_routed_events;
    const std::uint64_t unrouted_before =
        engine.status().story_router_unrouted_events;
    const std::uint64_t waits_armed_before = engine.status().movie_waits_armed;
    error.clear();
    CHECK_MSG(
        engine.runStoryScript(
            "/Game/Bacchus/EventScript/Event/EVENT_END05/CS_EVENT_END05_00",
            &error),
        error);
    const dg::ps4app::RuntimeEngineStatus st = engine.status();
    CHECK(st.story_waiting_external);
    CHECK(st.story_wait_reason == "wait_fullscreen_movie");
    CHECK(st.movie_wait_pending);
    CHECK(st.movie_fullscreen_active);
    CHECK(st.story_movie_wait_resumes == 0);
    CHECK(st.movie_waits_armed == waits_armed_before + 1);
    CHECK(st.movie_waits_resolved == 0);
    CHECK(st.movie_play_commands == 2);
    CHECK(st.movie_plays_started == 2);
    CHECK(st.movie_preloads_ok == 2);
    CHECK(st.movie_play_failures == 0);
    CHECK(st.movie_stops == 1);
    CHECK(st.movie_last_key ==
          "/Game/Bacchus/Movie/Event/T_PRERENDER_TOILET_STAIRS_DEATH."
          "T_PRERENDER_TOILET_STAIRS_DEATH");
    CHECK(st.story_scripts_finished == 1);
    CHECK(st.story_last_error.empty());
    // Before the wait: play_fullscreen_movie (movie) + play_se (audio) +
    // wait_fullscreen_movie (wait) are routed; 1 dialogue stays unrouted.
    CHECK(st.story_router_routed_events == routed_before + 3);
    CHECK(st.story_router_unrouted_events == unrouted_before + 1);
    CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
    CHECK(preloads.size() == 2);
    if (preloads.size() >= 2) {
      CHECK(preloads[1].key ==
            "/Game/Bacchus/Movie/Event/T_PRERENDER_TOILET_STAIRS_DEATH."
            "T_PRERENDER_TOILET_STAIRS_DEATH");
      CHECK(preloads[1].backend == "ps4-openh264-software-decode");
      CHECK(preloads[1].info.width == 1920u);
      CHECK(preloads[1].info.height == 1080u);
      CHECK_NEAR(preloads[1].info.fps, 30.0, 1e-6);
      CHECK(preloads[1].info.frameCount == 270u);
      CHECK_NEAR(preloads[1].duration, 9.0, 1e-3);
      CHECK(preloads[1].has_audio);
    }
    CHECK(mem.uploadCount - uploads_before >= 1u);
    CHECK(mem.lastFrameIndex < 269u);
  }

  int wait_ticks = 0;
  bool resolved_before_movie_end = false;
  std::uint64_t uploads_at_resolution = 0;
  const double dt30 = 1.0 / 30.0;
  while (engine.status().story_waiting_external && wait_ticks < 4000) {
    if (engine.status().story_movie_wait_resumes > 0) {
      resolved_before_movie_end = true;
    }
    service.update(dt30);
    CHECK(engine.tick(dt30));
    ++wait_ticks;
    if (engine.status().movie_waits_resolved > 0 &&
        uploads_at_resolution == 0) {
      uploads_at_resolution = mem.uploadCount;
    }
  }
  resolved_before_movie_end = resolved_before_movie_end ||
                              (uploads_at_resolution != 0 &&
                               uploads_at_resolution <
                                   uploads_before_end05 + 270u);
  {
    const dg::ps4app::RuntimeEngineStatus st = engine.status();
    CHECK(!resolved_before_movie_end);
    CHECK(!st.story_waiting_external);
    CHECK(st.story_wait_reason.empty());
    CHECK(st.story_movie_wait_resumes == 1);
    CHECK(st.movie_waits_resolved == 1);
    CHECK(!st.movie_wait_pending);
    CHECK(!st.movie_fullscreen_active);
    CHECK(st.story_scripts_finished == 2);
    CHECK(st.story_last_error.empty());
    CHECK(st.movie_stops == 2);
    CHECK(st.movie_waits_resolved == 1);
    CHECK(wait_ticks >= 250 && wait_ticks <= 290);
    CHECK(uploads_at_resolution >= uploads_before_end05 + 270u);
    CHECK(mem.uploadCount == uploads_before_end05 + 270u);
    CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
    CHECK(service.stats().ends == 2);
    CHECK(service.stats().framesPresented == mem.uploadCount);
    const uint64_t presented_delta =
        service.stats().framesPresented - presented_before_end05;
    CHECK(presented_delta == 270u);
    CHECK(mem.uploadCount - uploads_before_end05 == 270u);
    CHECK(mem.lastFrameIndex == 269u);
    std::cout << "real-movies: script=CS_EVENT_END05_00 key="
              << st.movie_last_key << " wait_ticks=" << wait_ticks
              << " presented_delta=" << presented_delta
              << " upload_delta="
              << (mem.uploadCount - uploads_before_end05)
              << " uploads_at_resolution=" << uploads_at_resolution
              << " last_frame=" << mem.lastFrameIndex
              << " wait_resumes=" << st.story_movie_wait_resumes
              << " finished=" << st.story_scripts_finished << "\n";
  }

  // ---- Script 3: CS_Search_FamRoomDocuments (comic alias PlayMovie) ----
  {
    const std::uint64_t routed_before =
        engine.status().story_router_routed_events;
    const std::uint64_t unrouted_before =
        engine.status().story_router_unrouted_events;
    const uint64_t presented_before = service.stats().framesPresented;
    error.clear();
    CHECK_MSG(engine.runStoryScript(
                  "/Game/Bacchus/EventScript/Search/FamRoom/"
                  "CS_Search_FamRoomDocuments",
                  &error),
              error);
    const dg::ps4app::RuntimeEngineStatus st = engine.status();
    CHECK(!st.story_waiting_external);
    CHECK(st.story_last_error.empty());
    CHECK(st.story_scripts_finished == 3);
    CHECK(st.movie_last_key == "/Game/Bacchus/Movie/Event/T_SPECIALART_000");
    CHECK(st.movie_play_commands == 3);
    CHECK(st.movie_plays_started == 3);
    CHECK(st.movie_preloads_ok == 3);
    CHECK(st.movie_play_failures == 0);
    CHECK(st.movie_stops == 2);
    CHECK(!st.movie_fullscreen_active);
    CHECK(st.story_router_routed_events > routed_before);
    CHECK(st.story_router_unrouted_events > unrouted_before);
    CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
    CHECK(preloads.size() == 3);
    if (preloads.size() >= 3) {
      CHECK(preloads[2].key == "/Game/Bacchus/Movie/Event/T_SPECIALART_000");
      CHECK(preloads[2].backend == "ps4-openh264-software-decode");
      CHECK(preloads[2].info.width == 1920u);
      CHECK(preloads[2].info.height == 1080u);
      CHECK_NEAR(preloads[2].info.fps, 24.0, 1e-6);
      CHECK(preloads[2].info.frameCount == 144u);
      CHECK(preloads[2].has_audio);
    }

    int comic_ticks = 0;
    while (service.state() == dg::runtime::VideoServiceState::Playing &&
           comic_ticks < 4000) {
      service.update(dt24);
      CHECK(engine.tick(dt24));
      ++comic_ticks;
    }
    CHECK(service.state() == dg::runtime::VideoServiceState::Ended);
    CHECK(mem.lastFrameIndex == 143u);
    const uint64_t presented_delta =
        service.stats().framesPresented - presented_before;
    CHECK(presented_delta >= 144u);
    CHECK(service.stats().framesPresented == mem.uploadCount);
    CHECK(engine.status().movie_stops == 2);
    CHECK(!engine.status().movie_fullscreen_active);
    std::cout << "real-movies: script=CS_Search_FamRoomDocuments key="
              << engine.status().movie_last_key
              << " ticks=" << comic_ticks
              << " presented_delta=" << presented_delta
              << " last_frame=" << mem.lastFrameIndex
              << " routed_delta="
              << (engine.status().story_router_routed_events - routed_before)
              << " unrouted_delta="
              << (engine.status().story_router_unrouted_events -
                  unrouted_before)
              << "\n";
  }

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
  CHECK(service.hasCatalog());
  CHECK(service.stop());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
}

}  // namespace

int main() {
  test_router_capability_filter();
  test_comic_alias_table_matches_recovered_json();
  test_synthetic_movie_state_machine();
  test_real_original_script_movies();

  if (dg::runtime::test::g_failures == 0) {
    std::printf("dg_ps4_movie_command_routing_tests: PASS checks=%d\n",
                dg::runtime::test::g_checks);
    return 0;
  }
  std::printf(
      "dg_ps4_movie_command_routing_tests: %d failure(s) of %d checks\n",
      dg::runtime::test::g_failures, dg::runtime::test::g_checks);
  return 1;
}
