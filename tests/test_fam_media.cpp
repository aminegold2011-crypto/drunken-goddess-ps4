// Host tests for g04 Fam character runtime media playback: d11 VideoPlayer
// driven through the d04 RendererVideoUploader onto the software renderer,
// loop/complete/replay policy, preload, host resolver and failure paths.
//
// All media fixtures are synthetic 4x4 DGFV files written to a temp directory
// during the test. No original game assets are read or written.
#include <cmath>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "avsync/renderer_video_uploader.h"
#include "fam_test_support.h"

using namespace dg::fam_test;

namespace {

// Install a pixel assertion lambda usable from any test case.
bool clip_pixel_matches(OffscreenVideo& off, dg::render::TextureId texture,
                        std::uint32_t x, std::uint32_t y, int frame,
                        std::string* error) {
  return capture_pixel_matches(off, texture, x, y, kClipColors[frame], error);
}

}  // namespace

TEST_CASE("fam_media.play_loop_complete_and_d04_upload") {
  const FamManifest& m = shipped_manifest();
  TempDir tmp("media_clip");
  const std::string clip = tmp.file("clip.dgfv");
  std::string fixture_error;
  REQUIRE(write_clip_fixture(clip, &fixture_error));

  OffscreenVideo off;
  std::string init_error;
  REQUIRE(off.init(&init_error));
  dg::avsync::RendererVideoUploader uploader(&off.renderer);

  int resolver_calls = 0;
  std::string last_media;
  FamCharacterConfig cfg;
  cfg.media_resolver = fixture_resolver(clip, &resolver_calls, &last_media);
  cfg.video_uploader = &uploader;
  FamCharacterRuntime rt(m, cfg);

  std::vector<std::string> started;
  std::vector<std::string> interrupted;
  std::vector<std::string> completed;
  std::vector<std::uint32_t> looped;
  std::vector<std::pair<FamPlaybackState, FamPlaybackState>> transitions;
  FamCharacterCallbacks cbs;
  cbs.on_animation_started = [&](const FamAnimation& a) {
    started.push_back(a.name);
  };
  cbs.on_animation_interrupted = [&](const FamAnimation& a,
                                     const std::string& reason) {
    interrupted.push_back(a.name + ":" + reason);
  };
  cbs.on_animation_completed = [&](const FamAnimation& a) {
    completed.push_back(a.name);
  };
  cbs.on_animation_looped = [&](const FamAnimation&, std::uint32_t index) {
    looped.push_back(index);
  };
  cbs.on_state_changed = [&](FamPlaybackState from, FamPlaybackState to) {
    transitions.emplace_back(from, to);
  };
  rt.set_callbacks(cbs);
  int listener_events = 0;
  rt.set_event_listener([&](const FamEvent&) { ++listener_events; });
  int total_events = 0;
  const auto take = [&]() {
    std::vector<FamEvent> events = rt.take_events();
    total_events += static_cast<int>(events.size());
    return events;
  };
  const auto check_pixel = [&](dg::render::TextureId texture, int frame) {
    std::string pixel_error;
    if (!clip_pixel_matches(off, texture, 0, 0, frame, &pixel_error)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  "corner pixel mismatch for frame " + std::to_string(frame) +
                      ": " + pixel_error);
    }
    if (!clip_pixel_matches(off, texture, 3, 3, frame, &pixel_error)) {
      dg_ctx.fail(__FILE__, __LINE__,
                  "far pixel mismatch for frame " + std::to_string(frame) +
                      ": " + pixel_error);
    }
  };

  // --- Fresh non-looping media clip (DA_FamAnim_Drink_A_Key, fixture 4f@30). ---
  CHECK(rt.state() == FamPlaybackState::Idle);
  CHECK(rt.current_media_frame() == kNoFrame);
  const FamPlayResult drink = rt.play("DA_FamAnim_Drink_A_Key");
  if (!drink.ok) {
    dg_ctx.fail(__FILE__, __LINE__, "drink play error: " + drink.error);
  }
  CHECK(drink.ok);
  CHECK(drink.started_new);
  CHECK(!drink.replayed);
  CHECK(!drink.interrupted_previous);
  CHECK(!drink.reopened_media);
  CHECK_EQ(drink.animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK(drink.error.empty());
  CHECK_EQ(resolver_calls, 1);
  CHECK_EQ(last_media, std::string("T_FAM_DRINK_A_KEY"));
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(rt.is_playing());
  CHECK(!rt.loop_enabled());
  CHECK(near(rt.duration_seconds(), kClipDuration, 1e-6));
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK(near(rt.current_media_time(), 0.0));
  CHECK_EQ(rt.current_media_frame(), 0u);
  CHECK_EQ(rt.current_frame(), kNoFrame);
  CHECK(rt.current_texture().empty());
  CHECK(rt.front_timeline() == nullptr);
  REQUIRE(rt.current_animation() != nullptr);
  CHECK_EQ(rt.current_animation()->name,
           std::string("DA_FamAnim_Drink_A_Key"));
  REQUIRE(rt.video_player() != nullptr);
  CHECK(rt.video_player()->isOpen());
  CHECK(rt.video_player()->isPlaying());
  CHECK(rt.video_player()->options().loopCount == 0);
  CHECK(uploader.hasTexture());
  CHECK_EQ(uploader.textureWidth(), 4u);
  CHECK_EQ(uploader.textureHeight(), 4u);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(1));
  CHECK_EQ(uploader.textureCreates(), static_cast<std::uint64_t>(1));
  check_pixel(uploader.textureId(), 0);

  std::vector<FamEvent> events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK(events[0].detail.empty());
  CHECK_EQ(events[1].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[1].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK(events[1].detail.empty());
  CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[2].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK_EQ(events[2].frame_index, 0u);
  CHECK_EQ(events[2].loop_index, 0u);
  CHECK(near(events[2].time_seconds, 0.0));
  CHECK_EQ(started.size(), 1u);
  CHECK_EQ(transitions.size(), 1u);
  CHECK(transitions[0].first == FamPlaybackState::Idle);
  CHECK(transitions[0].second == FamPlaybackState::Playing);

  // Ticks 1..7: frames advance at ticks 2, 4 and 6.
  struct FrameStep {
    int tick;
    std::uint32_t frame;
    std::uint64_t uploads;
  };
  const FrameStep steps[3] = {{2, 1, 2}, {4, 2, 3}, {6, 3, 4}};
  int step_cursor = 0;
  for (int tick = 1; tick <= 7; ++tick) {
    rt.tick(kDt);
    events = take();
    if (step_cursor < 3 && tick == steps[step_cursor].tick) {
      CHECK_EVENT_TYPES(events, FamEventType::VideoFramePresented);
      REQUIRE(events.size() == 1u);
      CHECK_EQ(events[0].frame_index, steps[step_cursor].frame);
      CHECK_EQ(events[0].loop_index, 0u);
      CHECK_EQ(rt.current_media_frame(), steps[step_cursor].frame);
      CHECK_EQ(uploader.uploads(), steps[step_cursor].uploads);
      CHECK(rt.state() == FamPlaybackState::Playing);
      check_pixel(uploader.textureId(),
                  static_cast<int>(steps[step_cursor].frame));
      ++step_cursor;
    } else {
      CHECK_EQ(events.size(), 0u);
    }
  }
  CHECK_EQ(step_cursor, 3);
  CHECK(near(rt.elapsed_seconds(), 7.0 / 60.0));

  // Tick 8: clip end. Frame 3 was already presented, so only completion fires.
  rt.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationCompleted);
  REQUIRE(events.size() == 1u);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK_EQ(events[0].frame_index, 3u);
  CHECK_EQ(events[0].loop_index, 0u);
  CHECK(near(events[0].time_seconds, kClipDuration, 1e-6));
  CHECK(rt.state() == FamPlaybackState::Completed);
  CHECK(!rt.is_playing());
  CHECK(near(rt.elapsed_seconds(), kClipDuration, 1e-6));
  CHECK_EQ(rt.current_media_frame(), 3u);
  CHECK(rt.video_player() != nullptr);
  CHECK(rt.video_player()->isOpen());  // stays open for replay
  CHECK_EQ(completed.size(), 1u);
  CHECK_EQ(completed[0], std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(4));
  check_pixel(uploader.textureId(), 3);
  // Ticking while Completed is a no-op.
  rt.tick(kDt);
  CHECK_EQ(take().size(), 0u);
  CHECK(rt.state() == FamPlaybackState::Completed);

  // --- Replay from Completed (seek path, reopen_on_replay=false). ---
  const FamPlayResult drink_again = rt.play("DA_FamAnim_Drink_A_Key");
  CHECK(drink_again.ok);
  CHECK(drink_again.replayed);
  CHECK(drink_again.started_new);
  CHECK(!drink_again.interrupted_previous);
  CHECK(!drink_again.reopened_media);
  CHECK_EQ(resolver_calls, 1);
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(near(rt.elapsed_seconds(), 0.0));
  CHECK_EQ(rt.current_media_frame(), 0u);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(5));
  check_pixel(uploader.textureId(), 0);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("restart_from_completed"));
  CHECK_EQ(events[1].frame_index, 0u);
  CHECK_EQ(started.size(), 2u);
  CHECK_EQ(completed.size(), 1u);

  // Advance to frame 1, then replay while Playing: seek without interrupt.
  rt.tick(kDt);
  CHECK_EQ(take().size(), 0u);
  rt.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].frame_index, 1u);
  const FamPlayResult seek_replay = rt.play("DA_FamAnim_Drink_A_Key");
  CHECK(seek_replay.ok);
  CHECK(seek_replay.replayed);
  CHECK(!seek_replay.started_new);
  CHECK(!seek_replay.interrupted_previous);
  CHECK(!seek_replay.reopened_media);
  CHECK_EQ(resolver_calls, 1);
  CHECK(interrupted.empty());
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(7));
  check_pixel(uploader.textureId(), 0);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationReplayed,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK_EQ(events[0].detail, std::string("seek"));
  CHECK_EQ(events[1].frame_index, 0u);
  CHECK_EQ(rt.video_player()->stats().seeks, static_cast<std::uint64_t>(2));

  // --- Interrupt with a different media DA (DA_FamAnim_Cheer_A_00). ---
  rt.tick(kDt);
  take();
  const FamPlayResult cheer = rt.play("DA_FamAnim_Cheer_A_00");
  CHECK(cheer.ok);
  CHECK(cheer.started_new);
  CHECK(!cheer.replayed);
  CHECK(cheer.interrupted_previous);
  CHECK(!cheer.reopened_media);
  CHECK_EQ(resolver_calls, 2);
  CHECK_EQ(last_media, std::string("T_FAM_CHEERS_A_TYPEA"));
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(!rt.loop_enabled());  // UseMediaPlayerSetting defaults to false
  CHECK(near(rt.duration_seconds(), kClipDuration, 1e-6));
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(8));
  check_pixel(uploader.textureId(), 0);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationInterrupted,
                    FamEventType::MediaClosed, FamEventType::AnimationStarted,
                    FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK_EQ(events[0].detail, std::string("replaced"));
  CHECK_EQ(events[1].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[1].asset, std::string("T_FAM_DRINK_A_KEY"));
  CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Cheer_A_00"));
  CHECK_EQ(events[2].asset, std::string("T_FAM_CHEERS_A_TYPEA"));
  CHECK_EQ(events[3].animation, std::string("DA_FamAnim_Cheer_A_00"));
  CHECK_EQ(events[3].detail, std::string());
  CHECK_EQ(events[4].frame_index, 0u);
  REQUIRE(interrupted.size() == 1u);
  CHECK_EQ(interrupted[0], std::string("DA_FamAnim_Drink_A_Key:replaced"));
  CHECK_EQ(started.size(), 3u);

  // --- Replay with reopen_on_replay=true: close + reopen + preload-style. ---
  const std::uint64_t releases_before = uploader.textureReleases();
  const FamPlayResult cheer_reopen = rt.play("DA_FamAnim_Cheer_A_00");
  CHECK(cheer_reopen.ok);
  CHECK(cheer_reopen.replayed);
  CHECK(!cheer_reopen.started_new);
  CHECK(!cheer_reopen.interrupted_previous);
  CHECK(cheer_reopen.reopened_media);
  CHECK_EQ(resolver_calls, 3);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(9));
  CHECK(uploader.textureReleases() > releases_before);
  CHECK(uploader.hasTexture());
  check_pixel(uploader.textureId(), 0);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationReplayed,
                    FamEventType::MediaClosed, FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("reopen"));
  CHECK_EQ(events[1].animation, std::string("DA_FamAnim_Cheer_A_00"));
  CHECK_EQ(events[1].asset, std::string("T_FAM_CHEERS_A_TYPEA"));
  CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Cheer_A_00"));
  CHECK_EQ(events[2].detail, std::string());
  CHECK_EQ(events[3].frame_index, 0u);
  CHECK_EQ(started.size(), 3u);  // active replay does not re-fire started

  // --- Interrupt back to Drink, then force_restart replay. ---
  const FamPlayResult back = rt.play("DA_FamAnim_Drink_A_500");  // unknown
  CHECK(!back.ok);
  CHECK_EQ(take().size(), 1u);
  const FamPlayResult back_ok = rt.play("DA_FamAnim_Drink_A_Key");
  CHECK(back_ok.ok);
  CHECK(back_ok.interrupted_previous);
  CHECK_EQ(resolver_calls, 4);
  take();
  FamPlayRequest force_req;
  force_req.force_restart = true;
  const FamPlayResult forced = rt.play("DA_FamAnim_Drink_A_Key", force_req);
  CHECK(forced.ok);
  CHECK(forced.replayed);
  CHECK(forced.reopened_media);
  CHECK_EQ(resolver_calls, 5);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationReplayed,
                    FamEventType::MediaClosed, FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("reopen"));
  CHECK_EQ(events[3].frame_index, 0u);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(11));

  // --- Looping media DA (DA_FamAnim_Idle_A_00 loop from manifest). ---
  const FamPlayResult idle = rt.play("DA_FamAnim_Idle_A_00");
  CHECK(idle.ok);
  CHECK(idle.started_new);
  CHECK(rt.loop_enabled());
  CHECK(rt.video_player()->options().loopCount == -1);
  CHECK_EQ(resolver_calls, 6);
  CHECK_EQ(last_media, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationInterrupted,
                    FamEventType::MediaClosed, FamEventType::AnimationStarted,
                    FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(events[2].asset, std::string("T_FAM_STANDBY_A_TYPEA_01"));

  // Ticks 1..7 advance frames 1, 2, 3; tick 8 wraps to frame 0.
  for (int tick = 1; tick <= 7; ++tick) {
    rt.tick(kDt);
    events = take();
    if (tick == 2 || tick == 4 || tick == 6) {
      CHECK_EVENT_TYPES(events, FamEventType::VideoFramePresented);
      CHECK_EQ(events[0].frame_index, static_cast<std::uint32_t>(tick / 2));
      CHECK_EQ(events[0].loop_index, 0u);
    } else {
      CHECK_EQ(events.size(), 0u);
    }
  }
  check_pixel(uploader.textureId(), 3);
  rt.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationLooped,
                    FamEventType::VideoFramePresented);
  REQUIRE(events.size() == 2u);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(events[0].loop_index, 1u);
  CHECK_EQ(events[0].frame_index, 0u);
  CHECK_EQ(events[1].frame_index, 0u);
  CHECK_EQ(events[1].loop_index, 1u);
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK_EQ(rt.loops_completed(), 1u);
  CHECK(near(rt.elapsed_seconds(), 0.0, 1e-6));
  check_pixel(uploader.textureId(), 0);

  // Second lap: ticks 9..16, wrap again at tick 16 (loop_index 2).
  for (int tick = 9; tick <= 15; ++tick) {
    rt.tick(kDt);
    events = take();
    if (tick == 10 || tick == 12 || tick == 14) {
      CHECK_EVENT_TYPES(events, FamEventType::VideoFramePresented);
      CHECK_EQ(events[0].frame_index, static_cast<std::uint32_t>((tick - 8) / 2));
      CHECK_EQ(events[0].loop_index, 1u);
    } else {
      CHECK_EQ(events.size(), 0u);
    }
  }
  rt.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationLooped,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].loop_index, 2u);
  CHECK_EQ(events[1].loop_index, 2u);
  CHECK_EQ(rt.loops_completed(), 2u);
  REQUIRE(looped.size() == 2u);
  CHECK_EQ(looped[0], 1u);
  CHECK_EQ(looped[1], 2u);

  // --- loop_override=false on the looping DA: replay seek + one-shot end. ---
  rt.tick(kDt);
  rt.tick(kDt);  // frame 1
  take();
  FamPlayRequest once_req;
  once_req.loop_override = false;
  const FamPlayResult once = rt.play("DA_FamAnim_Idle_A_00", once_req);
  CHECK(once.ok);
  CHECK(once.replayed);
  CHECK(!once.started_new);
  CHECK(!once.reopened_media);
  CHECK(!rt.loop_enabled());
  CHECK(rt.video_player()->options().loopCount == 0);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationReplayed,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("seek"));
  CHECK_EQ(events[1].frame_index, 0u);
  for (int tick = 1; tick <= 7; ++tick) {
    rt.tick(kDt);
    take();
  }
  CHECK(rt.state() == FamPlaybackState::Playing);
  rt.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationCompleted);
  CHECK_EQ(events[0].loop_index, 0u);
  CHECK(rt.state() == FamPlaybackState::Completed);
  CHECK_EQ(rt.loops_completed(), 0u);

  // --- Pause / resume a media animation. ---
  FamPlayRequest loop_req;
  loop_req.loop_override = true;
  const FamPlayResult resume_play = rt.play("DA_FamAnim_Idle_A_00", loop_req);
  CHECK(resume_play.ok);
  CHECK(resume_play.replayed);
  CHECK(resume_play.started_new);
  CHECK(rt.loop_enabled());
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("restart_from_completed"));
  rt.tick(kDt);
  rt.tick(kDt);  // frame 1
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].frame_index, 1u);
  CHECK(rt.pause());
  CHECK(rt.state() == FamPlaybackState::Paused);
  CHECK(rt.is_paused());
  CHECK(!rt.video_player()->isPlaying());
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationPaused);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK(!rt.pause());
  const double paused_elapsed = rt.elapsed_seconds();
  for (int i = 0; i < 6; ++i) {
    rt.tick(0.05);
  }
  CHECK(near(rt.elapsed_seconds(), paused_elapsed));
  CHECK_EQ(take().size(), 0u);
  CHECK(rt.resume());
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(rt.video_player()->isPlaying());
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationResumed);
  CHECK(!rt.resume());
  rt.tick(kDt);  // wall time 3/60 = 0.05 s -> frame 1, no new present
  CHECK_EQ(take().size(), 0u);
  rt.tick(kDt);  // 4/60 s -> frame 2
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].frame_index, 2u);
  CHECK_EQ(events[0].loop_index, 0u);  // replay reset the lap counter

  // --- Stop releases the video texture and returns to Idle. ---
  rt.stop("media_done");
  CHECK(rt.state() == FamPlaybackState::Idle);
  CHECK(rt.video_player() == nullptr);
  CHECK(!uploader.hasTexture());
  CHECK(rt.current_animation() == nullptr);
  CHECK_EQ(rt.current_media_frame(), kNoFrame);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStopped,
                    FamEventType::MediaClosed);
  CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(events[0].asset, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  CHECK_EQ(events[0].detail, std::string("media_done"));
  CHECK_EQ(events[1].animation, std::string("DA_FamAnim_Idle_A_00"));
  CHECK_EQ(events[1].asset, std::string("T_FAM_STANDBY_A_TYPEA_01"));
  rt.stop();
  CHECK_EQ(take().size(), 0u);

  CHECK_EQ(total_events, listener_events);
}

TEST_CASE("fam_media.failures_keep_current_animation") {
  const FamManifest& m = shipped_manifest();
  TempDir tmp("media_fail");
  const std::string clip = tmp.file("clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  // No uploader configured at all: flipbooks still work, media is rejected.
  {
    FamCharacterRuntime rt(m);
    const FamPlayResult fb = rt.play("DA_FamAnim_Win_00");
    CHECK(fb.ok);
    CHECK(fb.started_new);
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.current_frame(), 0u);
    CHECK(rt.take_events().size() == 3u);
    const FamPlayResult media = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!media.ok);
    CHECK(!media.started_new);
    CHECK(!media.interrupted_previous);
    CHECK(contains(media.error, "requires a video frame uploader"));
    CHECK(rt.state() == FamPlaybackState::Playing);
    REQUIRE(rt.current_animation() != nullptr);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Win_00"));
    std::vector<FamEvent> events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::PlaybackFailed);
    CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(events[0].asset, std::string("T_FAM_DRINK_A_KEY"));
    CHECK_EQ(events[0].detail, media.error);
    CHECK(rt.last_error() == media.error);
  }

  // Uploader present, resolver missing / failing / returning null; unknown DA.
  {
    SwitchableUploader uploader;
    FamCharacterConfig cfg;
    cfg.video_uploader = &uploader;
    FamCharacterRuntime rt(m, cfg);
    // Play a flipbook first so we can prove failures leave it untouched.
    CHECK(rt.play("DA_FamAnim_Idle_C_02").ok);
    rt.take_events();
    const FamPlayResult no_resolver = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!no_resolver.ok);
    CHECK(contains(no_resolver.error, "requires a media source resolver"));
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));
    std::vector<FamEvent> events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::PlaybackFailed);
    CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(events[0].asset, std::string("T_FAM_DRINK_A_KEY"));

    const FamPlayResult unknown = rt.play("DA_FamAnim_Does_Not_Exist");
    CHECK(!unknown.ok);
    CHECK(contains(unknown.error, "unknown Fam animation 'DA_FamAnim_Does_Not_Exist'"));
    CHECK_EQ(unknown.animation, std::string("DA_FamAnim_Does_Not_Exist"));
    events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::PlaybackFailed);
    CHECK(events[0].asset.empty());
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));

    // Resolver that reports an error.
    int calls = 0;
    rt.set_media_resolver(
        [&](const FamMediaSource&, std::string* error)
            -> std::unique_ptr<dg::video::VideoSource> {
          ++calls;
          if (error != nullptr) {
            *error = "synthetic resolve failure";
          }
          return nullptr;
        });
    const FamPlayResult resolve_error = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!resolve_error.ok);
    CHECK(contains(resolve_error.error,
                   "failed to open media source 'T_FAM_DRINK_A_KEY': "
                   "synthetic resolve failure"));
    CHECK_EQ(calls, 1);
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));
    // Flipbook kept its timeline and kept playing.
    const double before_elapsed = rt.elapsed_seconds();
    rt.tick(kDt);
    CHECK(rt.elapsed_seconds() > before_elapsed);
    rt.take_events();

    // Resolver returning null without an error string.
    rt.set_media_resolver(
        [](const FamMediaSource&, std::string*)
            -> std::unique_ptr<dg::video::VideoSource> { return nullptr; });
    const FamPlayResult null_source = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!null_source.ok);
    CHECK(contains(null_source.error, "resolver returned null"));
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));
    rt.take_events();

    // A resolver that opens a path that does not exist fails at open().
    rt.set_media_resolver(make_host_media_resolver(tmp.path()));
    const FamPlayResult missing_file = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!missing_file.ok);
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));
    CHECK(contains(missing_file.error,
                   "failed to open media source 'T_FAM_DRINK_A_KEY'"));
    CHECK_EQ(uploader.closed_count, 0);
  }

  // Upload failure at start: open succeeds, the first upload fails, runtime
  // enters Failed; a later play from Failed starts fresh and can recover.
  {
    SwitchableUploader uploader;
    int calls = 0;
    FamCharacterConfig cfg;
    cfg.media_resolver = fixture_resolver(clip, &calls);
    cfg.video_uploader = &uploader;
    FamCharacterRuntime rt(m, cfg);
    uploader.fail = true;
    const FamPlayResult failed = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!failed.ok);
    CHECK(!failed.started_new);
    CHECK_EQ(calls, 1);
    std::vector<FamEvent> events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                      FamEventType::MediaOpened,
                      FamEventType::MediaUploadFailed);
    CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(events[2].asset, std::string("T_FAM_DRINK_A_KEY"));
    CHECK(contains(events[2].detail, "synthetic upload failure"));
    CHECK_EQ(events[2].frame_index, 0u);
    CHECK(rt.state() == FamPlaybackState::Failed);
    CHECK(!failed.error.empty());
    CHECK(contains(rt.last_error(), "synthetic upload failure"));
    REQUIRE(rt.current_animation() != nullptr);
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Drink_A_Key"));
    // Ticking while Failed does nothing.
    rt.tick(kDt);
    CHECK_EQ(rt.take_events().size(), 0u);

    // Recover: playing the same DA from Failed performs a fresh start.
    uploader.fail = false;
    const FamPlayResult recovered = rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(recovered.ok);
    CHECK(recovered.started_new);
    CHECK(!recovered.replayed);
    CHECK(!recovered.interrupted_previous);
    CHECK_EQ(calls, 2);
    CHECK(rt.state() == FamPlaybackState::Playing);
    events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::MediaClosed,
                      FamEventType::AnimationStarted, FamEventType::MediaOpened,
                      FamEventType::VideoFramePresented);
    CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(events[3].frame_index, 0u);

    // Upload failure during a tick moves the runtime to Failed.
    uploader.fail = true;
    rt.tick(kDt);
    CHECK_EQ(rt.take_events().size(), 0u);
    rt.tick(kDt);  // frame 1 upload fails
    events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::MediaUploadFailed);
    CHECK_EQ(events[0].frame_index, 1u);
    CHECK(contains(events[0].detail, "synthetic upload failure"));
    CHECK(rt.state() == FamPlaybackState::Failed);
    CHECK(contains(rt.last_error(), "synthetic upload failure"));
    rt.tick(kDt);
    CHECK_EQ(rt.take_events().size(), 0u);

    // Play from Failed again with uploader working: fresh path works, then a
    // flipbook can interrupt the media animation.
    uploader.fail = false;
    CHECK(rt.play("DA_FamAnim_Drink_A_Key").ok);
    rt.take_events();
    rt.tick(kDt);
    rt.tick(kDt);
    rt.take_events();
    const FamPlayResult flip = rt.play("DA_FamAnim_Win_00");
    CHECK(flip.ok);
    CHECK(flip.interrupted_previous);
    CHECK_EQ(calls, 3);
    events = rt.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::AnimationInterrupted,
                      FamEventType::MediaClosed, FamEventType::AnimationStarted,
                      FamEventType::FrameChanged, FamEventType::FrameChanged);
    CHECK_EQ(events[0].animation, std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(events[1].animation, std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Win_00"));
    CHECK(rt.state() == FamPlaybackState::Playing);
    CHECK_EQ(uploader.closed_count, 3);
  }
}

TEST_CASE("fam_media.preload_host_resolver_and_open_media_player") {
  const FamManifest& m = shipped_manifest();
  TempDir tmp("media_preload");
  const std::string clip = tmp.file("clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  // Flipbook preload needs no uploader or resolver and emits nothing.
  {
    FamCharacterRuntime rt(m);
    std::string error = "untouched";
    CHECK(rt.preload("DA_FamAnim_Win_00", &error));
    CHECK_EQ(error, std::string("untouched"));
    CHECK(rt.preloaded_animation().empty());
    CHECK_EQ(rt.pending_events().size(), 0u);
    error.clear();
    CHECK(!rt.preload("DA_FamAnim_Drink_A_Key", &error));
    CHECK(contains(error, "media preload requires a video frame uploader"));
    CHECK_EQ(rt.last_error(), error);
    CHECK(rt.preloaded_animation().empty());
  }

  OffscreenVideo off;
  REQUIRE(off.init());
  dg::avsync::RendererVideoUploader uploader(&off.renderer);
  int calls = 0;
  FamCharacterConfig cfg;
  cfg.media_resolver = fixture_resolver(clip, &calls);
  cfg.video_uploader = &uploader;
  FamCharacterRuntime rt(m, cfg);

  // --- Preload a media DA: opened paused, frame 0 uploaded, no events. ---
  std::string error;
  CHECK(rt.preload("DA_FamAnim_Drink_A_Key", &error));
  CHECK(error.empty());
  CHECK_EQ(calls, 1);
  CHECK_EQ(rt.preloaded_animation(), std::string("DA_FamAnim_Drink_A_Key"));
  CHECK_EQ(rt.pending_events().size(), 0u);
  CHECK(rt.state() == FamPlaybackState::Idle);
  CHECK(rt.video_player() == nullptr);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(1));
  CHECK(uploader.hasTexture());
  CHECK(clip_pixel_matches(off, uploader.textureId(), 0, 0, 0, &error));
  // Preloading the same DA again is a cheap no-op.
  CHECK(rt.preload("DA_FamAnim_Drink_A_Key", &error));
  CHECK_EQ(calls, 1);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(1));

  // Play consumes the preload: no resolver call, MediaOpened detail=preload.
  FamPlayRequest tagged;
  tagged.tag = "from_tag";
  const FamPlayResult played = rt.play("DA_FamAnim_Drink_A_Key", tagged);
  CHECK(played.ok);
  CHECK(played.started_new);
  CHECK(!played.reopened_media);
  CHECK_EQ(calls, 1);
  CHECK(rt.preloaded_animation().empty());
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(2));
  CHECK(rt.video_player()->stats().seeks == 1u);
  CHECK(rt.video_player()->options().loopCount == 0);
  CHECK(clip_pixel_matches(off, uploader.textureId(), 0, 0, 0, &error));
  std::vector<FamEvent> events = rt.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("from_tag"));
  CHECK_EQ(events[1].detail, std::string("preload"));
  CHECK_EQ(events[2].frame_index, 0u);

  // Preload constraints while a media video is open.
  CHECK(rt.preload("DA_FamAnim_Drink_A_Key", &error));
  CHECK_EQ(calls, 1);
  error.clear();
  CHECK(!rt.preload("DA_FamAnim_Cheer_A_00", &error));
  CHECK(contains(error,
                 "cannot preload while a media video is open (single frame "
                 "uploader)"));
  CHECK(rt.preloaded_animation().empty());
  CHECK_EQ(calls, 1);

  // --- Preload of a missing DA keeps the previous preload. ---
  rt.stop("after_play");
  rt.take_events();
  CHECK(!uploader.hasTexture());
  CHECK(rt.preload("DA_FamAnim_Cheer_A_00", &error));
  CHECK_EQ(calls, 2);
  CHECK_EQ(uploader.uploads(), static_cast<std::uint64_t>(3));
  CHECK_EQ(rt.preloaded_animation(), std::string("DA_FamAnim_Cheer_A_00"));
  error.clear();
  CHECK(!rt.preload("DA_FamAnim_Nope", &error));
  CHECK(contains(error, "unknown Fam animation 'DA_FamAnim_Nope'"));
  CHECK_EQ(rt.preloaded_animation(), std::string("DA_FamAnim_Cheer_A_00"));
  rt.clear_preload();
  CHECK(rt.preloaded_animation().empty());
  CHECK(!uploader.hasTexture());
  rt.clear_preload();  // idempotent

  // Playing after clear_preload resolves a fresh source (no preload detail).
  FamPlayRequest loop_req;
  loop_req.loop_override = true;
  loop_req.tag = "hello";
  const FamPlayResult cheer = rt.play("DA_FamAnim_Cheer_A_00", loop_req);
  CHECK(cheer.ok);
  CHECK(cheer.started_new);
  CHECK_EQ(calls, 3);
  CHECK(rt.loop_enabled());
  CHECK(rt.video_player()->options().loopCount == -1);
  events = rt.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::AnimationStarted,
                    FamEventType::MediaOpened,
                    FamEventType::VideoFramePresented);
  CHECK_EQ(events[0].detail, std::string("hello"));
  CHECK_EQ(events[1].detail, std::string());
  rt.stop();
  rt.take_events();

  // Preload failure paths.
  rt.set_media_resolver(
      [](const FamMediaSource&, std::string* err)
          -> std::unique_ptr<dg::video::VideoSource> {
        if (err != nullptr) {
          *err = "preload refused";
        }
        return nullptr;
      });
  error.clear();
  CHECK(!rt.preload("DA_FamAnim_Drink_A_Key", &error));
  CHECK(contains(error,
                 "failed to open media source 'T_FAM_DRINK_A_KEY': preload "
                 "refused"));
  CHECK(rt.preloaded_animation().empty());

  // --- make_host_media_resolver: DGFV file named after mp4_filename. ---
  TempDir host_dir("host_resolver");
  const std::string host_clip = host_dir.file("T_FAM_CHEERS_A_TYPEA.mp4");
  REQUIRE(write_clip_fixture(host_clip));
  REQUIRE(write_clip_fixture(
      host_dir.file("T_FAM_STANDBY_A_TYPEA_01.mp4")));
  REQUIRE(write_clip_fixture(host_dir.file("T_FAM_RULE_CUTIN.mp4")));
  {
    dg::avsync::RendererVideoUploader host_uploader(&off.renderer);
    FamCharacterConfig host_cfg;
    host_cfg.media_resolver = make_host_media_resolver(host_dir.path());
    host_cfg.video_uploader = &host_uploader;
    FamCharacterRuntime host_rt(m, host_cfg);
    const FamPlayResult ok = host_rt.play("DA_FamAnim_Cheer_A_00");
    CHECK(ok.ok);
    CHECK(ok.started_new);
    CHECK(host_rt.state() == FamPlaybackState::Playing);
    CHECK(host_rt.video_player() != nullptr);
    CHECK(near(host_rt.duration_seconds(), kClipDuration, 1e-6));
    CHECK_EQ(host_uploader.textureWidth(), 4u);
    CHECK_EQ(host_uploader.textureHeight(), 4u);
    std::string pixel_error;
    CHECK(clip_pixel_matches(off, host_uploader.textureId(), 0, 0, 0,
                             &pixel_error));
    std::vector<FamEvent> host_events = host_rt.take_events();
    CHECK_EVENT_TYPES(host_events, FamEventType::AnimationStarted,
                      FamEventType::MediaOpened,
                      FamEventType::VideoFramePresented);
    host_rt.stop();
    host_rt.take_events();

    // A source that has no host file fails without changing state.
    const FamPlayResult missing = host_rt.play("DA_FamAnim_Drink_A_Key");
    CHECK(!missing.ok);
    CHECK(contains(missing.error,
                   "failed to open media source 'T_FAM_DRINK_A_KEY'"));
    CHECK(host_rt.state() == FamPlaybackState::Idle);
    CHECK(host_rt.current_animation() == nullptr);
    std::vector<FamEvent> failed_events = host_rt.take_events();
    CHECK_EVENT_TYPES(failed_events, FamEventType::PlaybackFailed);
    CHECK_EQ(failed_events[0].animation,
             std::string("DA_FamAnim_Drink_A_Key"));
    CHECK_EQ(failed_events[0].asset, std::string("T_FAM_DRINK_A_KEY"));

    // --- open_media_player (fullscreen cut-in movie contract). ---
    std::string open_error;
    std::unique_ptr<dg::video::VideoPlayer> movie =
        host_rt.open_media_player("T_FAM_RULE_CUTIN", false, 1.0, &open_error);
    REQUIRE(movie != nullptr);
    CHECK(open_error.empty());
    CHECK(movie->isOpen());
    CHECK(!movie->isPlaying());  // autoplay=false: caller plays/updates
    CHECK(movie->state() == dg::video::PlaybackState::Paused);
    CHECK_EQ(movie->uri(), std::string("T_FAM_RULE_CUTIN"));
    CHECK(movie->options().loopCount == 0);
    CHECK(near(movie->options().playbackRate, 1.0));
    CHECK(near(movie->durationSeconds(), kClipDuration, 1e-6));
    movie->play();
    const dg::video::UpdateResult first = movie->update(0.0);
    CHECK(first.framePresented);
    CHECK(!first.uploadFailed);
    CHECK_EQ(first.frameIndex, 0u);
    CHECK(clip_pixel_matches(off, host_uploader.textureId(), 0, 0, 0,
                             &pixel_error));
    movie->close();
    movie.reset();
    CHECK(!host_uploader.hasTexture());

    std::unique_ptr<dg::video::VideoPlayer> loop_movie =
        host_rt.open_media_player("T_FAM_STANDBY_A_TYPEA_01", true, 2.0,
                                  &open_error);
    REQUIRE(loop_movie != nullptr);
    CHECK(loop_movie->options().loopCount == -1);
    CHECK(near(loop_movie->options().playbackRate, 2.0));
    loop_movie.reset();

    open_error.clear();
    CHECK(host_rt.open_media_player("T_FAM_NO_SUCH_MOVIE", false, 1.0,
                                    &open_error) == nullptr);
    CHECK(contains(open_error, "unknown media source 'T_FAM_NO_SUCH_MOVIE'"));

    // open_media_player uses the runtime resolver; failure is reported.
    host_rt.set_media_resolver(
        [](const FamMediaSource&, std::string* err)
            -> std::unique_ptr<dg::video::VideoSource> {
          if (err != nullptr) {
            *err = "no cutin movie";
          }
          return nullptr;
        });
    open_error.clear();
    CHECK(host_rt.open_media_player("T_FAM_RULE_CUTIN", false, 1.0,
                                    &open_error) == nullptr);
    CHECK(contains(open_error, "failed to open media source 'T_FAM_RULE_CUTIN': no cutin movie"));
  }
  {
    // open_media_player without uploader / resolver.
    FamCharacterRuntime bare(m);
    std::string e;
    CHECK(bare.open_media_player("T_FAM_RULE_CUTIN", false, 1.0, &e) == nullptr);
    CHECK(contains(e, "requires a video frame uploader"));
    FamCharacterConfig uploader_only;
    dg::avsync::RendererVideoUploader tmp_uploader(&off.renderer);
    uploader_only.video_uploader = &tmp_uploader;
    FamCharacterRuntime no_resolver(m, uploader_only);
    e.clear();
    CHECK(no_resolver.open_media_player("T_FAM_RULE_CUTIN", false, 1.0, &e) ==
          nullptr);
    CHECK(contains(e, "requires a media source resolver"));
  }
}
