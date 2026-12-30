// Host tests for the g04 Fam sequence player and trick cut-in flow
// reconstruction (CS_Battle_FamRule_CutIn), driven by deterministic 1/60 s
// fixed-step ticks.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "avsync/renderer_video_uploader.h"
#include "core/game_loop.h"
#include "core/state_machine.h"
#include "fam_test_support.h"

using namespace dg::fam_test;

namespace {

// State used by the fixed-step GameLoop integration test. Starts the supplied
// sequence in on_enter() and advances the optional character runtime before
// the sequence player each update (the recommended tick order).
class FamSequenceLoopState final : public dg::core::State {
 public:
  FamSequenceLoopState(FamSequencePlayer& player, FamSequence sequence,
                       FamCharacterRuntime* character = nullptr)
      : player_(player),
        sequence_(std::move(sequence)),
        character_(character) {}

  std::string_view name() const override { return "fam_sequence_loop_test"; }

  void on_enter(dg::core::StateMachine& sm) override {
    (void)sm;
    started_ = player_.start(std::move(sequence_), &start_error_);
  }

  void update(dg::core::StateMachine& sm,
              const dg::core::TickContext& ctx) override {
    ++updates_;
    last_tick_ = ctx.tick;
    last_dt_ = ctx.dt;
    if (!started_) {
      sm.request_quit();
      return;
    }
    if (character_ != nullptr) {
      character_->tick(ctx.dt);
    }
    player_.tick(ctx.dt);
    if (player_.state() == FamSequenceState::Completed ||
        player_.state() == FamSequenceState::Interrupted) {
      sm.request_quit();
    }
  }

  bool started() const { return started_; }
  const std::string& start_error() const { return start_error_; }
  std::uint64_t updates() const { return updates_; }
  std::uint64_t last_tick() const { return last_tick_; }
  double last_dt() const { return last_dt_; }

 private:
  FamSequencePlayer& player_;
  FamSequence sequence_;
  FamCharacterRuntime* character_ = nullptr;
  bool started_ = false;
  std::string start_error_;
  std::uint64_t updates_ = 0;
  std::uint64_t last_tick_ = 0;
  double last_dt_ = 0.0;
};

}  // namespace

TEST_CASE("fam_sequence.synthetic_ordering_events_and_callbacks") {
  const FamManifest& m = shipped_manifest();
  FamSequencePlayer player(&m);

  std::vector<std::string> started;
  std::vector<std::size_t> step_started;
  std::vector<std::size_t> step_completed;
  std::vector<std::uint32_t> looped;
  int completed = 0;
  std::vector<std::string> interrupted;
  std::vector<std::pair<FamSequenceState, FamSequenceState>> transitions;
  int callback_events = 0;
  int listener_events = 0;
  FamSequenceCallbacks cbs;
  cbs.on_started = [&](const FamSequence& s) { started.push_back(s.name); };
  cbs.on_step_started = [&](const FamSequence&, std::size_t index,
                            const FamSequenceStep&) {
    step_started.push_back(index);
  };
  cbs.on_step_completed = [&](const FamSequence&, std::size_t index,
                              const FamSequenceStep&) {
    step_completed.push_back(index);
  };
  cbs.on_looped = [&](const FamSequence&, std::uint32_t index) {
    looped.push_back(index);
  };
  cbs.on_completed = [&](const FamSequence&) { ++completed; };
  cbs.on_interrupted = [&](const FamSequence&, const std::string& reason) {
    interrupted.push_back(reason);
  };
  cbs.on_state_changed = [&](FamSequenceState from, FamSequenceState to) {
    transitions.emplace_back(from, to);
  };
  cbs.on_event = [&](const FamEvent&) { ++callback_events; };
  player.set_callbacks(cbs);
  player.set_event_listener([&](const FamEvent&) { ++listener_events; });
  int total_events = 0;
  const auto take = [&]() {
    std::vector<FamEvent> events = player.take_events();
    total_events += static_cast<int>(events.size());
    return events;
  };

  FamSequence seq;
  seq.name = "synthetic_mix";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "sfx_a";
    s.asset = "cue_alpha";
    seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "gap";
    s.duration_seconds = 0.05;
    seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "movie";
    s.asset = "T_FAM_RULE_CUTIN";
    s.duration_seconds = 0.1;
    s.wait = true;
    s.chroma_key = true;
    seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "zero_wait";
    s.duration_seconds = 0.0;
    seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "sfx_b";
    s.asset = "cue_beta";
    seq.steps.push_back(s);
  }

  CHECK(player.state() == FamSequenceState::Idle);
  CHECK(!player.has_sequence());
  std::string error = "untouched";
  REQUIRE(player.start(seq, &error));
  CHECK(error == "untouched");
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(player.has_sequence());
  CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(1));
  CHECK(player.current_step() != nullptr);
  CHECK(player.current_step()->label == "gap");
  CHECK(near(player.step_elapsed_seconds(), 0.0));
  CHECK(near(player.sequence_elapsed_seconds(), 0.0));

  // start() executes step 0 (instant sound) and blocks on step 1 (wait).
  std::vector<FamEvent> events = take();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted, FamEventType::StepStarted);
  CHECK_EQ(events[0].animation, std::string("synthetic_mix"));
  CHECK_EQ(events[0].time_seconds, 0.0);
  CHECK_EQ(events[1].asset, std::string("sfx_a"));
  CHECK_EQ(events[1].detail, std::string("play_sound"));
  CHECK_EQ(events[1].step_index, static_cast<std::size_t>(0));
  CHECK_EQ(events[2].asset, std::string("cue_alpha"));
  CHECK_EQ(events[2].detail, std::string("sfx_a"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(0));
  CHECK_EQ(events[3].asset, std::string("sfx_a"));
  CHECK_EQ(events[3].detail, std::string("play_sound"));
  CHECK_EQ(events[4].asset, std::string("gap"));
  CHECK_EQ(events[4].detail, std::string("wait"));
  CHECK_EQ(events[4].step_index, static_cast<std::size_t>(1));
  CHECK_EQ(started.size(), 1u);
  CHECK_EQ(step_started.size(), 2u);
  CHECK_EQ(step_completed.size(), 1u);
  CHECK_EQ(transitions.size(), 1u);
  CHECK(transitions[0].first == FamSequenceState::Idle);
  CHECK(transitions[0].second == FamSequenceState::Running);

  // Ticks 1-2: wait not elapsed yet (2/60 < 0.05).
  player.tick(kDt);
  CHECK_EQ(take().size(), 0u);
  player.tick(kDt);
  CHECK_EQ(take().size(), 0u);
  CHECK(player.state() == FamSequenceState::Running);
  CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(1));
  CHECK(near(player.sequence_elapsed_seconds(), 2.0 / 60.0));

  // Tick 3: wait completes (3/60 >= 0.05), movie step starts and blocks.
  player.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::StepStarted,
                    FamEventType::FullscreenMovieRequested);
  CHECK_EQ(events[0].asset, std::string("gap"));
  CHECK_EQ(events[0].step_index, static_cast<std::size_t>(1));
  CHECK_EQ(events[1].asset, std::string("movie"));
  CHECK_EQ(events[1].detail, std::string("fullscreen_movie"));
  CHECK_EQ(events[1].step_index, static_cast<std::size_t>(2));
  CHECK_EQ(events[2].asset, std::string("T_FAM_RULE_CUTIN"));
  CHECK_EQ(events[2].detail, std::string("chroma_key=1"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(2));
  CHECK(near(events[2].time_seconds, 3.0 / 60.0));
  CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(2));
  CHECK(near(player.step_elapsed_seconds(), 0.0));

  // Ticks 4-8: 5/60 < 0.1, movie still blocking.
  for (int tick = 4; tick <= 8; ++tick) {
    player.tick(kDt);
    CHECK_EQ(take().size(), 0u);
    CHECK(player.state() == FamSequenceState::Running);
    CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(2));
  }
  CHECK(near(player.step_elapsed_seconds(), 5.0 / 60.0));

  // Tick 9: movie completes, instant steps 3 and 4 run, sequence completes.
  player.tick(kDt);
  events = take();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::StepStarted, FamEventType::StepCompleted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  CHECK_EQ(events[0].asset, std::string("movie"));
  CHECK_EQ(events[0].step_index, static_cast<std::size_t>(2));
  CHECK_EQ(events[1].asset, std::string("zero_wait"));
  CHECK_EQ(events[1].detail, std::string("wait"));
  CHECK_EQ(events[2].asset, std::string("zero_wait"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(3));
  CHECK_EQ(events[3].asset, std::string("sfx_b"));
  CHECK_EQ(events[4].asset, std::string("cue_beta"));
  CHECK_EQ(events[4].detail, std::string("sfx_b"));
  CHECK_EQ(events[5].step_index, static_cast<std::size_t>(4));
  CHECK_EQ(events[6].animation, std::string("synthetic_mix"));
  CHECK_EQ(events[6].loop_index, 0u);
  CHECK(near(events[6].time_seconds, 9.0 / 60.0));
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK_EQ(player.current_step_index(), kNoStep);
  CHECK(player.current_step() == nullptr);
  CHECK_EQ(player.laps_completed(), 1u);  // final lap counts; event says 0
  CHECK(near(player.sequence_elapsed_seconds(), 0.15));
  CHECK_EQ(completed, 1);
  CHECK(looped.empty());
  CHECK_EQ(started.size(), 1u);
  CHECK_EQ(step_started.size(), 5u);
  CHECK_EQ(step_completed.size(), 5u);
  for (std::size_t i = 0; i < 5; ++i) {
    CHECK_EQ(step_started[i], i);
    CHECK_EQ(step_completed[i], i);
  }
  CHECK_EQ(transitions.size(), 2u);
  CHECK(transitions[1].first == FamSequenceState::Running);
  CHECK(transitions[1].second == FamSequenceState::Completed);

  // Further ticks after completion do nothing.
  player.tick(kDt);
  CHECK_EQ(take().size(), 0u);
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(!player.cancel());
  CHECK(!player.pause());
  CHECK(!player.resume());
  CHECK_EQ(take().size(), 0u);

  CHECK_EQ(total_events, callback_events);
  CHECK_EQ(total_events, listener_events);
}

TEST_CASE("fam_sequence.loops_extra_loops_and_loop_forever") {
  const FamManifest& m = shipped_manifest();
  FamSequencePlayer player(&m);
  std::vector<std::uint32_t> looped;
  int completed = 0;
  FamSequenceCallbacks cbs;
  cbs.on_looped = [&](const FamSequence&, std::uint32_t index) {
    looped.push_back(index);
  };
  cbs.on_completed = [&](const FamSequence&) { ++completed; };
  player.set_callbacks(cbs);

  // Two-lap sequence via extra_loops=1: sound -> wait 0.05 -> movie 0.05.
  FamSequence lap;
  lap.name = "two_laps";
  lap.extra_loops = 1;
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "ping";
    s.asset = "ping_cue";
    lap.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "w";
    s.duration_seconds = 0.05;
    lap.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "m";
    s.asset = "T_FAM_RULE_CUTIN";
    s.duration_seconds = 0.05;
    s.wait = true;
    s.chroma_key = false;
    lap.steps.push_back(s);
  }
  REQUIRE(player.start(lap));
  std::vector<FamEvent> events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted, FamEventType::StepStarted);

  int sound_count = 1;
  int movie_count = 0;
  int loop_event_count = 0;
  int completed_event_count = 0;
  std::vector<std::uint32_t> loop_event_indices;
  // Each step lasts 3 ticks. Tick 3: wait completes, movie starts and blocks.
  // Tick 6: movie completes, lap 1 loops, lap 2 sound fires and wait starts.
  // Tick 9: lap 2 movie starts. Tick 12: lap 2 completes.
  for (int tick = 1; tick <= 12; ++tick) {
    player.tick(kDt);
    events = player.take_events();
    for (const FamEvent& event : events) {
      if (event.type == FamEventType::SoundRequested) {
        ++sound_count;
        CHECK_EQ(event.asset, std::string("ping_cue"));
        CHECK_EQ(event.detail, std::string("ping"));
        CHECK_EQ(event.step_index, static_cast<std::size_t>(0));
      } else if (event.type == FamEventType::FullscreenMovieRequested) {
        ++movie_count;
        CHECK_EQ(event.detail, std::string("chroma_key=0"));
        CHECK_EQ(event.asset, std::string("T_FAM_RULE_CUTIN"));
        CHECK_EQ(event.step_index, static_cast<std::size_t>(2));
      } else if (event.type == FamEventType::SequenceLooped) {
        ++loop_event_count;
        loop_event_indices.push_back(event.loop_index);
        CHECK_EQ(event.animation, std::string("two_laps"));
        CHECK_EQ(event.loop_index, 1u);
        CHECK(near(event.time_seconds, 0.1));
      } else if (event.type == FamEventType::SequenceCompleted) {
        ++completed_event_count;
        CHECK_EQ(event.loop_index, 1u);
        CHECK(near(event.time_seconds, 0.2));
      }
    }
    if (tick < 3) {
      CHECK(events.empty());
      CHECK(player.state() == FamSequenceState::Running);
      CHECK_EQ(player.laps_completed(), 0u);
    } else if (tick == 3 || tick == 9) {
      CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                        FamEventType::StepStarted,
                        FamEventType::FullscreenMovieRequested);
      REQUIRE(events.size() == 3u);
      CHECK_EQ(events[0].step_index, static_cast<std::size_t>(1));
      CHECK_EQ(events[1].step_index, static_cast<std::size_t>(2));
      CHECK_EQ(events[1].detail, std::string("fullscreen_movie"));
      CHECK(player.state() == FamSequenceState::Running);
      CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(2));
      CHECK_EQ(player.laps_completed(), tick == 3 ? 0u : 1u);
    } else if (tick == 6) {
      CHECK_EVENT_TYPES(
          events, FamEventType::StepCompleted, FamEventType::SequenceLooped,
          FamEventType::StepStarted, FamEventType::SoundRequested,
          FamEventType::StepCompleted, FamEventType::StepStarted);
      REQUIRE(events.size() == 6u);
      CHECK_EQ(events[0].step_index, static_cast<std::size_t>(2));
      CHECK_EQ(events[3].step_index, static_cast<std::size_t>(0));
      CHECK_EQ(events[5].step_index, static_cast<std::size_t>(1));
      CHECK(player.state() == FamSequenceState::Running);
      CHECK_EQ(player.laps_completed(), 1u);
      CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(1));
    } else if (tick < 12) {
      CHECK(events.empty());
      CHECK(player.state() == FamSequenceState::Running);
      CHECK_EQ(player.laps_completed(), tick < 6 ? 0u : 1u);
    } else {
      CHECK(player.state() == FamSequenceState::Completed);
      CHECK_EQ(player.laps_completed(), 2u);
      CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                        FamEventType::SequenceCompleted);
    }
  }
  CHECK_EQ(sound_count, 2);
  CHECK_EQ(movie_count, 2);
  CHECK_EQ(loop_event_count, 1);
  CHECK_EQ(completed_event_count, 1);
  CHECK(looped.size() == 1u && looped[0] == 1u);
  CHECK_EQ(completed, 1);
  CHECK(near(player.sequence_elapsed_seconds(), 0.2));

  // loop_forever: sound + wait 1/30 s repeats until cancelled.
  looped.clear();
  completed = 0;
  FamSequence forever;
  forever.name = "forever";
  forever.loop_forever = true;
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "tick";
    s.asset = "tick_cue";
    forever.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "tiny_wait";
    s.duration_seconds = 1.0 / 30.0;
    forever.steps.push_back(s);
  }
  REQUIRE(player.start(forever));
  CHECK(player.state() == FamSequenceState::Running);
  CHECK_EQ(player.laps_completed(), 0u);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted, FamEventType::StepStarted);

  // Each 2 ticks completes one lap.
  for (int lap_index = 1; lap_index <= 3; ++lap_index) {
    player.tick(kDt);
    CHECK_EQ(player.take_events().size(), 0u);
    player.tick(kDt);
    events = player.take_events();
    CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                      FamEventType::SequenceLooped, FamEventType::StepStarted,
                      FamEventType::SoundRequested,
                      FamEventType::StepCompleted, FamEventType::StepStarted);
    CHECK_EQ(events[1].loop_index, static_cast<std::uint32_t>(lap_index));
    CHECK(near(events[1].time_seconds, lap_index * 2.0 / 60.0));
    CHECK_EQ(player.laps_completed(), static_cast<std::uint32_t>(lap_index));
    CHECK(player.state() == FamSequenceState::Running);
    CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(1));
  }
  CHECK(looped.size() == 3u);
  CHECK_EQ(looped[0], 1u);
  CHECK_EQ(looped[1], 2u);
  CHECK_EQ(looped[2], 3u);
  CHECK_EQ(completed, 0);

  // Cancel interrupts an active sequence.
  REQUIRE(player.cancel("halt"));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceInterrupted);
  CHECK_EQ(events[0].animation, std::string("forever"));
  CHECK_EQ(events[0].detail, std::string("halt"));
  CHECK_EQ(events[0].step_index, static_cast<std::size_t>(1));
  CHECK(near(events[0].time_seconds, 6.0 / 60.0));
  CHECK(player.state() == FamSequenceState::Interrupted);
  CHECK(!player.cancel());
  CHECK(player.take_events().empty());
  player.tick(kDt);
  CHECK(player.take_events().empty());
  CHECK(player.state() == FamSequenceState::Interrupted);
}

TEST_CASE("fam_sequence.pause_resume_and_replacement") {
  const FamManifest& m = shipped_manifest();
  FamSequencePlayer player(&m);

  std::vector<std::string> started;
  std::vector<std::string> interrupted;
  std::vector<std::pair<FamSequenceState, FamSequenceState>> transitions;
  FamSequenceCallbacks cbs;
  cbs.on_started = [&](const FamSequence& s) { started.push_back(s.name); };
  cbs.on_interrupted = [&](const FamSequence& s, const std::string& reason) {
    interrupted.push_back(s.name + ":" + reason);
  };
  cbs.on_state_changed = [&](FamSequenceState from, FamSequenceState to) {
    transitions.emplace_back(from, to);
  };
  player.set_callbacks(cbs);

  // --- pause / resume and invalid dt handling on a 0.1 s wait. ---
  FamSequence wait_seq;
  wait_seq.name = "pause_wait";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "hold";
    s.duration_seconds = 0.1;
    wait_seq.steps.push_back(s);
  }
  REQUIRE(player.start(wait_seq));
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(player.current_step() != nullptr);
  CHECK_EQ(player.current_step()->label, std::string("hold"));
  std::vector<FamEvent> events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted);
  CHECK_EQ(events[1].asset, std::string("hold"));
  CHECK_EQ(events[1].detail, std::string("wait"));
  CHECK_EQ(events[1].step_index, static_cast<std::size_t>(0));

  // Invalid dt values are ignored while Running.
  player.tick(0.0);
  player.tick(-1.0);
  player.tick(std::numeric_limits<double>::quiet_NaN());
  player.tick(std::numeric_limits<double>::infinity());
  CHECK(player.take_events().empty());
  CHECK(near(player.sequence_elapsed_seconds(), 0.0));

  player.tick(kDt);
  player.tick(kDt);
  CHECK(near(player.sequence_elapsed_seconds(), 2.0 / 60.0, 1e-9));
  CHECK(player.pause());
  CHECK(player.state() == FamSequenceState::Paused);
  CHECK(!player.pause());

  // Paused ticks do not advance time or emit events.
  for (int i = 0; i < 10; ++i) {
    player.tick(kDt);
  }
  CHECK(player.take_events().empty());
  CHECK(player.state() == FamSequenceState::Paused);
  CHECK(near(player.sequence_elapsed_seconds(), 2.0 / 60.0, 1e-9));
  CHECK(player.resume());
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(!player.resume());

  // Tick 3 of 6: still waiting (3/60 < 0.1).
  player.tick(kDt);
  CHECK(player.take_events().empty());
  CHECK(player.state() == FamSequenceState::Running);
  for (int i = 0; i < 2; ++i) {
    player.tick(kDt);
    CHECK(player.take_events().empty());
    CHECK(player.state() == FamSequenceState::Running);
  }
  player.tick(kDt);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(near(player.sequence_elapsed_seconds(), 0.1, 1e-9));
  REQUIRE(transitions.size() == 4u);
  CHECK(transitions[0].first == FamSequenceState::Idle);
  CHECK(transitions[0].second == FamSequenceState::Running);
  CHECK(transitions[1].first == FamSequenceState::Running);
  CHECK(transitions[1].second == FamSequenceState::Paused);
  CHECK(transitions[2].first == FamSequenceState::Paused);
  CHECK(transitions[2].second == FamSequenceState::Running);
  CHECK(transitions[3].first == FamSequenceState::Running);
  CHECK(transitions[3].second == FamSequenceState::Completed);

  // --- Replacement while a cut-in flipbook is active. ---
  FamSequence cutin_seq;
  cutin_seq.name = "cutin_a";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayCutIn;
    s.label = "cutin_step";
    s.flipbook = "PF_FAM_TRICK_TYPE-BOTTLE";
    s.asset = "Bottle";
    cutin_seq.steps.push_back(s);
  }
  REQUIRE(player.start(cutin_seq));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::CutInStarted,
                    FamEventType::FrameChanged);
  REQUIRE(events.size() == 4u);
  CHECK_EQ(events[2].asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(events[2].detail, std::string("cutin_step"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(0));
  CHECK_EQ(events[3].layer, std::string("cutin"));
  CHECK_EQ(events[3].frame_index, 0u);
  CHECK(player.active_flipbook() != nullptr);
  CHECK_EQ(player.active_flipbook_frame(), 0u);
  for (int i = 0; i < 5; ++i) {
    player.tick(kDt);
  }
  CHECK(player.state() == FamSequenceState::Running);
  CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(0));
  CHECK_EQ(player.active_flipbook_frame(), 2u);  // 5/60 s * 24 fps = 2
  CHECK(near(player.step_elapsed_seconds(), 5.0 / 60.0, 1e-9));
  player.take_events();

  FamSequence wait_b;
  wait_b.name = "wait_b";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "hold_b";
    s.duration_seconds = 0.1;
    wait_b.steps.push_back(s);
  }
  std::string start_error = "untouched";
  REQUIRE(player.start(wait_b, &start_error));
  CHECK(start_error == "untouched");
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::CutInInterrupted,
                    FamEventType::SequenceInterrupted,
                    FamEventType::SequenceStarted, FamEventType::StepStarted);
  REQUIRE(events.size() == 4u);
  CHECK_EQ(events[0].animation, std::string("cutin_a"));
  CHECK_EQ(events[0].asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(events[0].detail, std::string("replaced"));
  CHECK_EQ(events[0].step_index, static_cast<std::size_t>(0));
  CHECK(near(events[0].time_seconds, 5.0 / 60.0, 1e-9));
  CHECK_EQ(events[1].animation, std::string("cutin_a"));
  CHECK_EQ(events[1].detail, std::string("replaced"));
  CHECK(near(events[1].time_seconds, 5.0 / 60.0, 1e-9));
  CHECK_EQ(events[2].animation, std::string("wait_b"));
  CHECK_EQ(events[3].asset, std::string("hold_b"));
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(player.active_flipbook() == nullptr);
  CHECK_EQ(player.active_flipbook_frame(), kNoFrame);
  CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(0));
  CHECK(near(player.sequence_elapsed_seconds(), 0.0));
  REQUIRE(interrupted.size() == 1u);
  CHECK_EQ(interrupted[0], std::string("cutin_a:replaced"));
  REQUIRE(started.size() == 3u);
  CHECK_EQ(started[2], std::string("wait_b"));

  // --- Replacement while Paused: no CutInInterrupted (no active cut-in). ---
  player.tick(kDt);
  CHECK(player.pause());
  CHECK(player.state() == FamSequenceState::Paused);
  FamSequence wait_c;
  wait_c.name = "wait_c";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "hold_c";
    s.duration_seconds = 0.05;
    wait_c.steps.push_back(s);
  }
  REQUIRE(player.start(wait_c));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceInterrupted,
                    FamEventType::SequenceStarted, FamEventType::StepStarted);
  REQUIRE(events.size() == 3u);
  CHECK_EQ(events[0].animation, std::string("wait_b"));
  CHECK_EQ(events[0].detail, std::string("replaced"));
  CHECK(near(events[0].time_seconds, 1.0 / 60.0, 1e-9));
  CHECK_EQ(events[2].asset, std::string("hold_c"));
  CHECK(player.state() == FamSequenceState::Running);
  REQUIRE(interrupted.size() == 2u);
  CHECK_EQ(interrupted[1], std::string("wait_b:replaced"));
  CHECK(std::find(transitions.begin(), transitions.end(),
                  std::make_pair(FamSequenceState::Paused,
                                 FamSequenceState::Interrupted)) !=
        transitions.end());

  // Starting from Completed does not emit interruption events.
  for (int i = 0; i < 3; ++i) {
    player.tick(kDt);
  }
  CHECK(player.state() == FamSequenceState::Completed);
  player.take_events();
  FamSequence wait_d;
  wait_d.name = "wait_d";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "hold_d";
    s.duration_seconds = 0.02;
    wait_d.steps.push_back(s);
  }
  REQUIRE(player.start(wait_d));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted);
  CHECK_EQ(interrupted.size(), 2u);
  REQUIRE(started.size() == 5u);
  CHECK_EQ(started[3], std::string("wait_c"));
  CHECK_EQ(started[4], std::string("wait_d"));
  CHECK(transitions.back().first == FamSequenceState::Completed);
  CHECK(transitions.back().second == FamSequenceState::Running);
}

TEST_CASE("fam_sequence.invalid_start_rejected_preserves_running") {
  const FamManifest& m = shipped_manifest();
  FamSequencePlayer player(&m);

  FamSequence keep;
  keep.name = "keep_running";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "keep_wait";
    s.duration_seconds = 0.5;
    keep.steps.push_back(s);
  }
  REQUIRE(player.start(keep));
  player.tick(kDt);
  player.tick(kDt);
  player.take_events();
  const double elapsed_before = player.sequence_elapsed_seconds();
  CHECK(near(elapsed_before, 2.0 / 60.0, 1e-9));

  const auto expect_rejected = [&](FamSequence seq,
                                   const std::string& wanted_error) {
    std::string error;
    const bool ok = player.start(std::move(seq), &error);
    CHECK(!ok);
    CHECK_EQ(error, wanted_error);
    CHECK(player.state() == FamSequenceState::Running);
    CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(0));
    CHECK(player.current_step() != nullptr);
    if (player.current_step() != nullptr) {
      CHECK_EQ(player.current_step()->label, std::string("keep_wait"));
    }
    CHECK(near(player.sequence_elapsed_seconds(), elapsed_before, 1e-9));
    CHECK(player.take_events().empty());
  };

  FamSequence empty;
  empty.name = "empty";
  expect_rejected(empty, "sequence has no steps");
  CHECK(!player.start(empty));  // null error pointer is accepted

  FamSequence invalid_flag;
  invalid_flag.name = "invalid_flag";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "w";
    s.duration_seconds = 0.1;
    invalid_flag.steps.push_back(s);
  }
  invalid_flag.valid = false;
  invalid_flag.error = "built invalid: missing asset";
  expect_rejected(invalid_flag, "built invalid: missing asset");
  invalid_flag.error.clear();
  expect_rejected(invalid_flag, "invalid sequence");

  FamSequence bad_anim;
  bad_anim.name = "bad_anim";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "ok";
    s.duration_seconds = 0.1;
    bad_anim.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "bad";
    s.animation = "DA_FamAnim_Nope";
    bad_anim.steps.push_back(s);
  }
  expect_rejected(
      bad_anim,
      "step 1: PlayAnimation step references unknown animation "
      "'DA_FamAnim_Nope'");

  FamSequence empty_anim;
  empty_anim.name = "empty_anim";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "no_anim";
    empty_anim.steps.push_back(s);
  }
  expect_rejected(empty_anim, "step 0: PlayAnimation step missing animation");

  FamSequence bad_fb;
  bad_fb.name = "bad_fb";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayFlipbook;
    s.label = "fb";
    s.flipbook = "PF_MISSING";
    bad_fb.steps.push_back(s);
  }
  expect_rejected(bad_fb,
                  "step 0: flipbook step references unknown flipbook "
                  "'PF_MISSING'");

  FamSequence bad_cutin = bad_fb;
  bad_cutin.name = "bad_cutin";
  bad_cutin.steps[0].kind = FamStepKind::PlayCutIn;
  expect_rejected(bad_cutin,
                  "step 0: flipbook step references unknown flipbook "
                  "'PF_MISSING'");

  FamSequence empty_fb;
  empty_fb.name = "empty_fb";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayFlipbook;
    s.label = "fb";
    empty_fb.steps.push_back(s);
  }
  expect_rejected(empty_fb, "step 0: flipbook step missing flipbook name");

  FamSequence no_cue;
  no_cue.name = "no_cue";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "ping";
    no_cue.steps.push_back(s);
  }
  expect_rejected(no_cue, "step 0: PlaySound step missing asset cue");

  FamSequence no_movie;
  no_movie.name = "no_movie";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "m";
    no_movie.steps.push_back(s);
  }
  expect_rejected(no_movie, "step 0: FullscreenMovie step missing movie asset");

  FamSequence negative_duration;
  negative_duration.name = "negative_duration";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "neg";
    s.duration_seconds = -0.1;
    negative_duration.steps.push_back(s);
  }
  expect_rejected(negative_duration,
                  "step 0: step 'neg' has invalid duration_seconds");

  FamSequence nan_duration = negative_duration;
  nan_duration.steps[0].label = "nan";
  nan_duration.steps[0].duration_seconds =
      std::numeric_limits<double>::quiet_NaN();
  expect_rejected(nan_duration,
                  "step 0: step 'nan' has invalid duration_seconds");

  FamSequence inf_duration = negative_duration;
  inf_duration.steps[0].label = "inf";
  inf_duration.steps[0].duration_seconds =
      std::numeric_limits<double>::infinity();
  expect_rejected(inf_duration,
                  "step 0: step 'inf' has invalid duration_seconds");

  // Duration validation applies to every step kind (here PlaySound).
  FamSequence sound_negative;
  sound_negative.name = "sound_negative";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "snd";
    s.asset = "cue";
    s.duration_seconds = -1.0;
    sound_negative.steps.push_back(s);
  }
  expect_rejected(sound_negative,
                  "step 0: step 'snd' has invalid duration_seconds");

  // loop_forever requires at least one blocking step.
  FamSequence endless_instant;
  endless_instant.name = "endless_instant";
  endless_instant.loop_forever = true;
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "ping";
    s.asset = "cue";
    endless_instant.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "zero";
    s.duration_seconds = 0.0;
    endless_instant.steps.push_back(s);
  }
  expect_rejected(endless_instant,
                  "loop_forever sequence has no blocking step");

  FamSequence endless_movie;
  endless_movie.name = "endless_movie";
  endless_movie.loop_forever = true;
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "nowait";
    s.asset = "T_FAM_RULE_CUTIN";
    s.wait = false;
    endless_movie.steps.push_back(s);
  }
  expect_rejected(endless_movie, "loop_forever sequence has no blocking step");

  FamSequence endless_anim;
  endless_anim.name = "endless_anim";
  endless_anim.loop_forever = true;
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "nowait_anim";
    s.animation = "DA_FamAnim_Win_00";
    s.wait = false;
    endless_anim.steps.push_back(s);
  }
  expect_rejected(endless_anim, "loop_forever sequence has no blocking step");

  // Separate player: PlayAnimation/PlayFlipbook require a manifest, and
  // Wait-only sequences work without one.
  FamSequencePlayer no_manifest(nullptr);
  FamSequence anim_step;
  anim_step.name = "anim_step";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "play";
    s.animation = "DA_FamAnim_Win_00";
    anim_step.steps.push_back(s);
  }
  std::string err;
  CHECK(!no_manifest.start(anim_step, &err));
  CHECK_EQ(err, std::string("step 0: PlayAnimation step requires a manifest"));
  CHECK(no_manifest.state() == FamSequenceState::Idle);

  FamSequence fb_step;
  fb_step.name = "fb_step";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayFlipbook;
    s.label = "fb";
    s.flipbook = "PF_FAM_WIN_A_TYPEA_FRONT";
    fb_step.steps.push_back(s);
  }
  CHECK(!no_manifest.start(fb_step, &err));
  CHECK_EQ(err, std::string("step 0: flipbook step requires a manifest"));

  FamSequence wait_only;
  wait_only.name = "wait_only";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "w";
    s.duration_seconds = 0.05;
    wait_only.steps.push_back(s);
  }
  REQUIRE(no_manifest.start(wait_only));
  for (int i = 0; i < 3; ++i) {
    no_manifest.tick(kDt);
  }
  CHECK(no_manifest.state() == FamSequenceState::Completed);

  // A loop_forever sequence with a blocking Wait is accepted.
  FamSequencePlayer solo(&m);
  FamSequence forever;
  forever.name = "forever_tiny";
  forever.loop_forever = true;
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "tiny";
    s.duration_seconds = 0.02;
    forever.steps.push_back(s);
  }
  REQUIRE(solo.start(forever));
  CHECK(solo.state() == FamSequenceState::Running);
  solo.tick(kDt);
  solo.tick(kDt);
  CHECK(solo.state() == FamSequenceState::Running);
  CHECK_EQ(solo.laps_completed(), 1u);
  REQUIRE(solo.cancel("done"));
  CHECK(solo.state() == FamSequenceState::Interrupted);

  // The original sequence was never disturbed by any rejected start.
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(player.current_step() != nullptr);
  if (player.current_step() != nullptr) {
    CHECK_EQ(player.current_step()->label, std::string("keep_wait"));
  }
  CHECK(near(player.sequence_elapsed_seconds(), elapsed_before, 1e-9));
  CHECK(player.take_events().empty());
  for (int i = 0; i < 27; ++i) {
    player.tick(kDt);
  }
  CHECK(player.state() == FamSequenceState::Running);
  player.tick(kDt);
  std::vector<FamEvent> events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(near(player.sequence_elapsed_seconds(), 0.5, 1e-9));
}

TEST_CASE("fam_sequence.play_animation_character_wait_fail_stop") {
  const FamManifest& m = shipped_manifest();
  TempDir tmp("seq_character");
  const std::string clip = tmp.file("clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  OffscreenVideo off;
  REQUIRE(off.init());
  dg::avsync::RendererVideoUploader uploader(&off.renderer);

  FamCharacterConfig cfg;
  cfg.media_resolver = fixture_resolver(clip);
  cfg.video_uploader = &uploader;
  FamCharacterRuntime rt(m, cfg);
  FamSequencePlayer player(&m);
  player.set_character(&rt);

  // --- wait=true on a flipbook DA completes on the DA's last tick. ---
  FamSequence puke_seq;
  puke_seq.name = "wait_for_puke";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "play_puke";
    s.animation = "DA_FamAnim_Puke_00";
    s.wait = true;
    puke_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "after_puke";
    s.asset = "cue_after_puke";
    puke_seq.steps.push_back(s);
  }
  REQUIRE(player.start(puke_seq));
  std::vector<FamEvent> events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted);
  REQUIRE(events.size() == 2u);
  CHECK_EQ(events[1].asset, std::string("play_puke"));
  CHECK_EQ(events[1].detail, std::string("play_animation"));
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(rt.current_animation() != nullptr);
  if (rt.current_animation() != nullptr) {
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Puke_00"));
  }
  CHECK(rt.state() == FamPlaybackState::Playing);
  // Keep the character's start events (AnimationStarted + frame 0 events):
  // char_events below covers the whole animation including the initial frame.
  std::vector<FamEvent> char_events;
  int completed_tick = 0;
  for (int tick = 1; tick <= 90; ++tick) {
    rt.tick(kDt);
    const std::vector<FamEvent> ce = rt.take_events();
    char_events.insert(char_events.end(), ce.begin(), ce.end());
    player.tick(kDt);
    events = player.take_events();
    if (!events.empty()) {
      CHECK_EQ(completed_tick, 0);
      completed_tick = tick;
      CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                        FamEventType::StepStarted,
                        FamEventType::SoundRequested,
                        FamEventType::StepCompleted,
                        FamEventType::SequenceCompleted);
      REQUIRE(events.size() == 5u);
      CHECK_EQ(events[0].asset, std::string("play_puke"));
      CHECK_EQ(events[0].step_index, static_cast<std::size_t>(0));
      CHECK_EQ(events[1].asset, std::string("after_puke"));
      CHECK_EQ(events[2].asset, std::string("cue_after_puke"));
      CHECK_EQ(events[2].detail, std::string("after_puke"));
      CHECK(near(events[0].time_seconds, tick / 60.0, 1e-9));
      CHECK(near(events[4].time_seconds, tick / 60.0, 1e-9));
    }
    if (player.state() != FamSequenceState::Running) {
      break;
    }
  }
  CHECK_EQ(completed_tick, 83);  // 33 frames @ 24 fps = 1.375 s
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(rt.state() == FamPlaybackState::Completed);
  CHECK(rt.current_animation() != nullptr);
  if (rt.current_animation() != nullptr) {
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Puke_00"));
  }
  CHECK(near(player.sequence_elapsed_seconds(), 83.0 / 60.0, 1e-9));
  CHECK_EQ(events_of_type(char_events, FamEventType::AnimationStarted).size(),
           1u);
  CHECK_EQ(events_of_type(char_events, FamEventType::AnimationCompleted).size(),
           1u);
  CHECK_EQ(events_of_type(char_events, FamEventType::FrameChanged).size(),
           66u);  // 33 frames x front/back

  // --- Replacing the animation externally satisfies wait=true. ---
  rt.take_events();
  FamSequence loop_seq;
  loop_seq.name = "wait_loop_replaced";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "idle_wait";
    s.animation = "DA_FamAnim_Idle_C_02";
    s.wait = true;
    loop_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "after_replace";
    s.asset = "cue_after_replace";
    loop_seq.steps.push_back(s);
  }
  REQUIRE(player.start(loop_seq));
  CHECK(player.state() == FamSequenceState::Running);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted);
  CHECK(rt.current_animation() != nullptr);
  if (rt.current_animation() != nullptr) {
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));
  }
  CHECK(rt.loop_enabled());
  rt.take_events();
  for (int i = 0; i < 5; ++i) {
    rt.tick(kDt);
    player.tick(kDt);
    CHECK(player.take_events().empty());
  }
  CHECK(player.state() == FamSequenceState::Running);
  const FamPlayResult replace_play = rt.play("DA_FamAnim_Win_00");
  REQUIRE(replace_play.ok);
  rt.take_events();
  rt.tick(kDt);
  player.tick(kDt);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::StepStarted,
                    FamEventType::SoundRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 5u);
  CHECK_EQ(events[0].asset, std::string("idle_wait"));
  CHECK_EQ(events[2].asset, std::string("cue_after_replace"));
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(rt.current_animation() != nullptr);
  if (rt.current_animation() != nullptr) {
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Win_00"));
  }

  // --- Stopping the character also satisfies wait=true. ---
  rt.take_events();
  FamSequence stop_seq;
  stop_seq.name = "wait_loop_stopped";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "idle_wait";
    s.animation = "DA_FamAnim_Idle_C_02";
    s.wait = true;
    stop_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "after_stop";
    s.asset = "cue_after_stop";
    stop_seq.steps.push_back(s);
  }
  REQUIRE(player.start(stop_seq));
  CHECK(player.state() == FamSequenceState::Running);
  player.take_events();
  rt.tick(kDt);
  player.tick(kDt);
  CHECK(player.take_events().empty());
  CHECK(player.state() == FamSequenceState::Running);
  rt.stop("halted_by_test");
  rt.take_events();
  rt.tick(kDt);
  player.tick(kDt);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::StepStarted,
                    FamEventType::SoundRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 5u);
  CHECK_EQ(events[2].asset, std::string("cue_after_stop"));
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(rt.state() == FamPlaybackState::Idle);
  CHECK(rt.current_animation() == nullptr);

  // --- A failed PlayAnimation emits PlaybackFailed and interrupts. ---
  FamCharacterConfig no_resolver_cfg;
  no_resolver_cfg.video_uploader = &uploader;
  FamCharacterRuntime failing_rt(m, no_resolver_cfg);
  FamSequencePlayer failing_player(&m);
  failing_player.set_character(&failing_rt);
  int fail_interrupted = 0;
  std::string fail_reason;
  FamSequenceCallbacks fail_cbs;
  fail_cbs.on_interrupted = [&](const FamSequence&, const std::string& reason) {
    ++fail_interrupted;
    fail_reason = reason;
  };
  failing_player.set_callbacks(fail_cbs);

  FamSequence fail_seq;
  fail_seq.name = "failing_play";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "cheer";
    s.animation = "DA_FamAnim_Cheer_A_00";
    s.wait = true;
    fail_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "never";
    s.asset = "cue_never";
    fail_seq.steps.push_back(s);
  }
  std::string start_err = "untouched";
  REQUIRE(failing_player.start(fail_seq, &start_err));
  CHECK(start_err == "untouched");
  events = failing_player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::PlaybackFailed,
                    FamEventType::SequenceInterrupted);
  REQUIRE(events.size() == 4u);
  CHECK_EQ(events[0].animation, std::string("failing_play"));
  CHECK_EQ(events[1].asset, std::string("cheer"));
  CHECK_EQ(events[2].animation, std::string("DA_FamAnim_Cheer_A_00"));
  CHECK_EQ(events[2].asset, std::string("T_FAM_CHEERS_A_TYPEA"));
  CHECK(contains(events[2].detail, "requires a media source resolver"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(0));
  CHECK_EQ(events[2].time_seconds, 0.0);
  CHECK_EQ(events[3].animation, std::string("failing_play"));
  CHECK(contains(events[3].detail, "play_failed: "));
  CHECK(contains(events[3].detail, "requires a media source resolver"));
  CHECK_EQ(events[3].step_index, static_cast<std::size_t>(0));
  CHECK(failing_player.state() == FamSequenceState::Interrupted);
  CHECK(contains(failing_player.last_error(),
                 "requires a media source resolver"));
  CHECK_EQ(failing_player.current_step_index(), static_cast<std::size_t>(0));
  CHECK(failing_player.current_step() != nullptr);
  if (failing_player.current_step() != nullptr) {
    CHECK_EQ(failing_player.current_step()->label, std::string("cheer"));
  }
  CHECK_EQ(fail_interrupted, 1);
  CHECK(contains(fail_reason, "play_failed: "));
  const std::vector<FamEvent> failed_char_events = failing_rt.take_events();
  CHECK_EVENT_TYPES(failed_char_events, FamEventType::PlaybackFailed);
  REQUIRE(failed_char_events.size() == 1u);
  CHECK_EQ(failed_char_events[0].animation,
           std::string("DA_FamAnim_Cheer_A_00"));
  CHECK_EQ(failed_char_events[0].asset, std::string("T_FAM_CHEERS_A_TYPEA"));
  CHECK(failing_rt.state() == FamPlaybackState::Idle);
  failing_player.tick(kDt);
  CHECK(failing_player.take_events().empty());
  CHECK(failing_player.state() == FamSequenceState::Interrupted);

  // --- wait=false PlayAnimation starts the DA and advances immediately. ---
  rt.take_events();
  FamSequence instant_seq;
  instant_seq.name = "instant_play";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "start_idle";
    s.animation = "DA_FamAnim_Idle_C_02";
    s.wait = false;
    instant_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "instant_sound";
    s.asset = "cue_instant";
    instant_seq.steps.push_back(s);
  }
  REQUIRE(player.start(instant_seq));
  CHECK(player.state() == FamSequenceState::Completed);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::StepCompleted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 7u);
  CHECK_EQ(events[1].asset, std::string("start_idle"));
  CHECK_EQ(events[2].asset, std::string("start_idle"));
  CHECK_EQ(events[4].asset, std::string("cue_instant"));
  CHECK_EQ(events[4].detail, std::string("instant_sound"));
  CHECK_EQ(events[4].step_index, static_cast<std::size_t>(1));
  CHECK(rt.current_animation() != nullptr);
  if (rt.current_animation() != nullptr) {
    CHECK_EQ(rt.current_animation()->name, std::string("DA_FamAnim_Idle_C_02"));
  }
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK_EQ(player.sequence_elapsed_seconds(), 0.0);

  // --- Without an attached character runtime, wait=true uses the manifest
  //     duration. Flipbook Puke_00: 33 frames @ 24 fps = 1.375 s -> 83 ticks.
  FamSequencePlayer timed_player(&m);
  FamSequence timed_seq;
  timed_seq.name = "timed_puke";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "puke_duration";
    s.animation = "DA_FamAnim_Puke_00";
    s.wait = true;
    timed_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "puke_done";
    s.asset = "cue_puke_done";
    timed_seq.steps.push_back(s);
  }
  REQUIRE(timed_player.start(timed_seq));
  std::vector<FamEvent> timed_events = timed_player.take_events();
  CHECK_EVENT_TYPES(timed_events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted);
  int timed_done_tick = 0;
  for (int tick = 1; tick <= 90; ++tick) {
    timed_player.tick(kDt);
    timed_events = timed_player.take_events();
    if (!timed_events.empty()) {
      CHECK_EQ(timed_done_tick, 0);
      timed_done_tick = tick;
      CHECK_EVENT_TYPES(timed_events, FamEventType::StepCompleted,
                        FamEventType::StepStarted,
                        FamEventType::SoundRequested,
                        FamEventType::StepCompleted,
                        FamEventType::SequenceCompleted);
      REQUIRE(timed_events.size() == 5u);
      CHECK(near(timed_events[0].time_seconds, tick / 60.0, 1e-9));
    }
    if (timed_player.state() != FamSequenceState::Running) {
      break;
    }
  }
  CHECK_EQ(timed_done_tick, 83);
  CHECK(timed_player.state() == FamSequenceState::Completed);

  // Media DA uses the manifest duration_seconds (0.791667 s -> 48 ticks).
  FamSequencePlayer media_timed_player(&m);
  FamSequence media_seq;
  media_seq.name = "timed_idle_media";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayAnimation;
    s.label = "idle_media";
    s.animation = "DA_FamAnim_Idle_C_06_Loop";
    s.wait = true;
    media_seq.steps.push_back(s);
  }
  REQUIRE(media_timed_player.start(media_seq));
  media_timed_player.take_events();
  for (int i = 0; i < 47; ++i) {
    media_timed_player.tick(kDt);
    CHECK(media_timed_player.take_events().empty());
    CHECK(media_timed_player.state() == FamSequenceState::Running);
  }
  media_timed_player.tick(kDt);
  CHECK(media_timed_player.state() == FamSequenceState::Completed);
  CHECK_EVENT_TYPES(media_timed_player.take_events(),
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
}

TEST_CASE("fam_sequence.play_flipbook_cutin_and_fullscreen_movie") {
  const FamManifest& m = shipped_manifest();
  const FamFlipbook* puke_front = m.find_flipbook("PF_FAM_PUKE_A_01_FRONT");
  const FamFlipbook* bottle = m.find_flipbook("PF_FAM_TRICK_TYPE-BOTTLE");
  REQUIRE(puke_front != nullptr);
  REQUIRE(bottle != nullptr);
  CHECK_EQ(puke_front->num_frames, 33u);
  CHECK_EQ(bottle->num_frames, 42u);
  const FamFlipbookTimeline puke_tl(*puke_front);
  const FamFlipbookTimeline bottle_tl(*bottle);

  FamSequencePlayer player(&m);

  // --- PlayFlipbook: 33 frames @ 24 fps = 1.375 s -> completes on tick 83. ---
  FamSequence fb_seq;
  fb_seq.name = "flipbook_seq";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayFlipbook;
    s.label = "puke_fb";
    s.flipbook = "PF_FAM_PUKE_A_01_FRONT";
    fb_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "fb_done";
    s.asset = "cue_fb_done";
    fb_seq.steps.push_back(s);
  }
  REQUIRE(player.start(fb_seq));
  std::vector<FamEvent> events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::FrameChanged);
  REQUIRE(events.size() == 3u);
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(0));
  CHECK_EQ(events[2].asset, std::string("PF_FAM_PUKE_A_01_FRONT"));
  CHECK_EQ(events[2].layer, std::string("flipbook"));
  CHECK_EQ(events[2].frame_index, 0u);
  CHECK_EQ(events[2].detail, puke_tl.texture_at(0));
  CHECK_EQ(events[2].time_seconds, 0.0);
  CHECK(player.active_flipbook() != nullptr);
  if (player.active_flipbook() != nullptr) {
    CHECK_EQ(player.active_flipbook()->flipbook_name(),
             std::string("PF_FAM_PUKE_A_01_FRONT"));
  }
  CHECK_EQ(player.active_flipbook_frame(), 0u);
  CHECK(player.state() == FamSequenceState::Running);
  CHECK_EQ(player.current_step_index(), static_cast<std::size_t>(0));

  std::vector<FamEvent> frame_events;
  int fb_completed_tick = 0;
  for (int tick = 1; tick <= 90; ++tick) {
    player.tick(kDt);
    events = player.take_events();
    if (tick < 83) {
      CHECK(player.state() == FamSequenceState::Running);
      for (const FamEvent& e : events) {
        CHECK(e.type == FamEventType::FrameChanged);
        CHECK_EQ(e.layer, std::string("flipbook"));
        const std::uint32_t expected_frame = puke_tl.frame_at(tick * kDt);
        CHECK_EQ(e.frame_index, expected_frame);
        CHECK_EQ(e.detail, puke_tl.texture_at(expected_frame));
        CHECK(e.step_index == 0);
        CHECK(near(e.time_seconds, tick / 60.0, 1e-9));
        frame_events.push_back(e);
      }
    } else if (tick == 83) {
      CHECK_EQ(fb_completed_tick, 0);
      fb_completed_tick = tick;
      CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                        FamEventType::StepStarted,
                        FamEventType::SoundRequested,
                        FamEventType::StepCompleted,
                        FamEventType::SequenceCompleted);
      REQUIRE(events.size() == 5u);
      CHECK_EQ(events[0].asset, std::string("puke_fb"));
      CHECK_EQ(events[0].detail, std::string("play_flipbook"));
      CHECK_EQ(events[3].asset, std::string("fb_done"));
      CHECK_EQ(events[3].detail, std::string("play_sound"));
      CHECK(player.state() == FamSequenceState::Completed);
      break;
    }
  }
  CHECK_EQ(fb_completed_tick, 83);
  // Every frame 1..32 was announced exactly once (frame 0 at step start).
  REQUIRE(frame_events.size() == 32u);
  for (std::size_t i = 0; i < frame_events.size(); ++i) {
    CHECK_EQ(frame_events[i].frame_index, static_cast<std::uint32_t>(i + 1));
  }
  CHECK(player.active_flipbook() == nullptr);
  CHECK_EQ(player.active_flipbook_frame(), kNoFrame);
  CHECK(near(player.sequence_elapsed_seconds(), 83.0 / 60.0, 1e-9));
  CHECK(player.take_events().empty());

  // --- PlayFlipbook duration_seconds override cuts the step short. ---
  FamSequence short_fb;
  short_fb.name = "short_flipbook";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayFlipbook;
    s.label = "short_cut";
    s.flipbook = "PF_FAM_PUKE_A_01_FRONT";
    s.duration_seconds = 0.05;  // 3 ticks (natural 1.375 s)
    short_fb.steps.push_back(s);
  }
  REQUIRE(player.start(short_fb));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::FrameChanged);
  for (int i = 0; i < 2; ++i) {
    player.tick(kDt);
    CHECK(player.take_events().empty());
    CHECK(player.state() == FamSequenceState::Running);
  }
  player.tick(kDt);
  events = player.take_events();
  // Tick 3 reaches frame 1 and then completes the shortened step.
  CHECK_EVENT_TYPES(events, FamEventType::FrameChanged,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 3u);
  CHECK_EQ(events[0].layer, std::string("flipbook"));
  CHECK_EQ(events[0].frame_index, 1u);
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(player.active_flipbook() == nullptr);

  // --- PlayCutIn: 42 frames @ 24 fps = 1.75 s -> completes on tick 105. ---
  FamSequence cutin_seq;
  cutin_seq.name = "cutin_seq";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlayCutIn;
    s.label = "bottle_cutin";
    s.flipbook = "PF_FAM_TRICK_TYPE-BOTTLE";
    s.asset = "Bottle";
    cutin_seq.steps.push_back(s);
  }
  REQUIRE(player.start(cutin_seq));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::CutInStarted,
                    FamEventType::FrameChanged);
  REQUIRE(events.size() == 4u);
  CHECK_EQ(events[2].asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(events[2].detail, std::string("bottle_cutin"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(0));
  CHECK_EQ(events[2].time_seconds, 0.0);
  CHECK_EQ(events[3].layer, std::string("cutin"));
  CHECK_EQ(events[3].asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(events[3].frame_index, 0u);
  CHECK_EQ(events[3].detail, bottle_tl.texture_at(0));
  CHECK(player.active_flipbook() != nullptr);

  std::vector<FamEvent> cutin_frame_events;
  int cutin_completed_tick = 0;
  for (int tick = 1; tick <= 110; ++tick) {
    player.tick(kDt);
    events = player.take_events();
    if (tick < 105) {
      CHECK(player.state() == FamSequenceState::Running);
      for (const FamEvent& e : events) {
        CHECK(e.type == FamEventType::FrameChanged);
        CHECK_EQ(e.layer, std::string("cutin"));
        const std::uint32_t expected_frame = bottle_tl.frame_at(tick * kDt);
        CHECK_EQ(e.frame_index, expected_frame);
        CHECK(e.step_index == 0);
        CHECK(near(e.time_seconds, tick / 60.0, 1e-9));
        cutin_frame_events.push_back(e);
      }
    } else if (tick == 105) {
      CHECK_EQ(cutin_completed_tick, 0);
      cutin_completed_tick = tick;
      // Frame 41 is reached on tick 103; tick 105 only completes the cut-in.
      CHECK_EVENT_TYPES(events, FamEventType::CutInCompleted,
                        FamEventType::StepCompleted,
                        FamEventType::SequenceCompleted);
      REQUIRE(events.size() == 3u);
      CHECK_EQ(events[0].animation, std::string("cutin_seq"));
      CHECK_EQ(events[0].asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
      CHECK_EQ(events[0].step_index, static_cast<std::size_t>(0));
      CHECK(near(events[0].time_seconds, 105.0 / 60.0, 1e-9));
      CHECK_EQ(events[1].asset, std::string("bottle_cutin"));
      CHECK_EQ(events[1].detail, std::string("play_cutin"));
      CHECK(player.state() == FamSequenceState::Completed);
      break;
    }
  }
  CHECK_EQ(cutin_completed_tick, 105);
  REQUIRE(cutin_frame_events.size() == 41u);  // frames 1..41 (frame 0 at start)
  for (std::size_t i = 0; i < cutin_frame_events.size(); ++i) {
    CHECK_EQ(cutin_frame_events[i].frame_index,
             static_cast<std::uint32_t>(i + 1));
  }
  CHECK(player.active_flipbook() == nullptr);

  // --- cancel() during a cut-in emits CutInInterrupted + SequenceInterrupted. ---
  REQUIRE(player.start(cutin_seq));
  player.take_events();
  for (int i = 0; i < 10; ++i) {
    player.tick(kDt);
  }
  player.take_events();
  CHECK(player.state() == FamSequenceState::Running);
  CHECK(player.active_flipbook() != nullptr);
  REQUIRE(player.cancel("aborted"));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::CutInInterrupted,
                    FamEventType::SequenceInterrupted);
  REQUIRE(events.size() == 2u);
  CHECK_EQ(events[0].animation, std::string("cutin_seq"));
  CHECK_EQ(events[0].asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(events[0].detail, std::string("aborted"));
  CHECK_EQ(events[0].step_index, static_cast<std::size_t>(0));
  CHECK(near(events[0].time_seconds, 10.0 / 60.0, 1e-9));
  CHECK_EQ(events[1].animation, std::string("cutin_seq"));
  CHECK_EQ(events[1].detail, std::string("aborted"));
  CHECK(near(events[1].time_seconds, 10.0 / 60.0, 1e-9));
  CHECK(player.state() == FamSequenceState::Interrupted);
  CHECK(player.active_flipbook() == nullptr);
  CHECK_EQ(player.active_flipbook_frame(), kNoFrame);
  player.tick(kDt);
  CHECK(player.take_events().empty());
  CHECK(player.state() == FamSequenceState::Interrupted);

  // --- FullscreenMovie wait=false: fire-and-forget, completes immediately. ---
  FamSequence movie_nowait;
  movie_nowait.name = "movie_nowait";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "movie_fire";
    s.asset = "T_FAM_RULE_CUTIN";
    s.chroma_key = true;
    s.wait = false;
    movie_nowait.steps.push_back(s);
  }
  REQUIRE(player.start(movie_nowait));
  CHECK(player.state() == FamSequenceState::Completed);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted,
                    FamEventType::FullscreenMovieRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 5u);
  CHECK_EQ(events[2].animation, std::string("movie_nowait"));
  CHECK_EQ(events[2].asset, std::string("T_FAM_RULE_CUTIN"));
  CHECK_EQ(events[2].detail, std::string("chroma_key=1"));
  CHECK_EQ(events[2].step_index, static_cast<std::size_t>(0));

  // --- FullscreenMovie wait=true: waits for the manifest media duration. ---
  // T_FAM_RULE_CUTIN duration_seconds = 1.749958 -> completes on tick 105.
  FamSequence movie_wait;
  movie_wait.name = "movie_wait";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "movie_block";
    s.asset = "T_FAM_RULE_CUTIN";
    s.chroma_key = false;
    s.wait = true;
    movie_wait.steps.push_back(s);
  }
  REQUIRE(player.start(movie_wait));
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted,
                    FamEventType::FullscreenMovieRequested);
  REQUIRE(events.size() == 3u);
  CHECK_EQ(events[2].detail, std::string("chroma_key=0"));
  int movie_done_tick = 0;
  for (int tick = 1; tick <= 110; ++tick) {
    player.tick(kDt);
    events = player.take_events();
    if (tick < 105) {
      CHECK(events.empty());
      CHECK(player.state() == FamSequenceState::Running);
    } else {
      CHECK_EQ(movie_done_tick, 0);
      movie_done_tick = tick;
      CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                        FamEventType::SequenceCompleted);
      REQUIRE(events.size() == 2u);
      CHECK(near(events[1].time_seconds, 105.0 / 60.0, 1e-9));
      CHECK(player.state() == FamSequenceState::Completed);
      break;
    }
  }
  CHECK_EQ(movie_done_tick, 105);

  // --- Explicit floating wait override (0.05 s -> 3 ticks). ---
  FamSequence movie_override;
  movie_override.name = "movie_override";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "movie_short";
    s.asset = "T_FAM_RULE_CUTIN";
    s.duration_seconds = 0.05;
    s.wait = true;
    movie_override.steps.push_back(s);
  }
  REQUIRE(player.start(movie_override));
  player.take_events();
  for (int i = 0; i < 2; ++i) {
    player.tick(kDt);
    CHECK(player.take_events().empty());
    CHECK(player.state() == FamSequenceState::Running);
  }
  player.tick(kDt);
  CHECK_EVENT_TYPES(player.take_events(), FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  CHECK(player.state() == FamSequenceState::Completed);

  // --- Unknown movie with wait=true and no duration completes inline. ---
  FamSequence movie_unknown;
  movie_unknown.name = "movie_unknown";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::FullscreenMovie;
    s.label = "movie_unknown_step";
    s.asset = "T_FAM_NOT_IN_MANIFEST";
    s.wait = true;
    movie_unknown.steps.push_back(s);
  }
  REQUIRE(player.start(movie_unknown));
  CHECK(player.state() == FamSequenceState::Completed);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted,
                    FamEventType::FullscreenMovieRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 5u);
  CHECK_EQ(events[2].asset, std::string("T_FAM_NOT_IN_MANIFEST"));

  // --- Timed Wait has no sub-tick carry-over: 0.33 s completes at tick 20. ---
  FamSequence timed_wait;
  timed_wait.name = "timed_wait";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "wait_033";
    s.duration_seconds = 0.33;
    timed_wait.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "after_033";
    s.asset = "cue_after";
    timed_wait.steps.push_back(s);
  }
  REQUIRE(player.start(timed_wait));
  player.take_events();
  for (int i = 0; i < 19; ++i) {
    player.tick(kDt);
    CHECK(player.take_events().empty());
    CHECK(player.state() == FamSequenceState::Running);
  }
  player.tick(kDt);
  events = player.take_events();
  CHECK_EVENT_TYPES(events, FamEventType::StepCompleted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(events.size() == 5u);
  CHECK(near(events[0].time_seconds, 20.0 / 60.0, 1e-9));
  CHECK(near(player.sequence_elapsed_seconds(), 20.0 / 60.0, 1e-9));
  CHECK_EQ(player.current_step_index(), kNoStep);
}

TEST_CASE("fam_sequence.trick_cutin_builder_branches_and_errors") {
  const FamManifest& m = shipped_manifest();
  const FamTrickFlow& flow = m.trick;
  CHECK_EQ(flow.flow_script, std::string("CS_Battle_FamRule_CutIn"));
  CHECK(near(flow.entry_wait_seconds, 0.33));
  CHECK_EQ(flow.fullscreen_movie, std::string("T_FAM_RULE_CUTIN"));
  CHECK(flow.fullscreen_chroma_key);
  CHECK(!flow.fullscreen_wait);
  CHECK_EQ(flow.combo_threshold, 4);
  CHECK_EQ(flow.trailing_level_value, 4);
  CHECK(!flow.trailing_op_present);
  CHECK_EQ(flow.trailing_animation, std::string("DA_FamAnim_Idle_C_06_Loop"));
  CHECK_EQ(flow.deck_name, std::string("DA_FamSkillItem_Deck"));
  CHECK_EQ(flow.deck_slot_count, 20);
  CHECK_EQ(flow.deck_populated_slot_count, 0);

  // --- Default flipbook branch, level 4 includes the trailing idle loop. ---
  FamTrickCutInRequest bottle_req;
  bottle_req.selected_categories = {FamTrickCategory::Bottle};
  bottle_req.table_level = 4;
  FamSequence bottle_seq = build_trick_cutin_sequence(m, bottle_req);
  CHECK(bottle_seq.valid);
  CHECK(bottle_seq.error.empty());
  CHECK_EQ(bottle_seq.name, std::string("CS_Battle_FamRule_CutIn"));
  REQUIRE(bottle_seq.steps.size() == 4u);
  CHECK(bottle_seq.steps[0].kind == FamStepKind::Wait);
  CHECK_EQ(bottle_seq.steps[0].label, std::string("entry_wait"));
  CHECK(near(bottle_seq.steps[0].duration_seconds, 0.33));
  CHECK(bottle_seq.steps[1].kind == FamStepKind::PlaySound);
  CHECK_EQ(bottle_seq.steps[1].label, std::string("cutin_sound"));
  CHECK_EQ(bottle_seq.steps[1].asset, std::string("FemmeTrick_Bottle"));
  CHECK(bottle_seq.steps[2].kind == FamStepKind::PlayCutIn);
  CHECK_EQ(bottle_seq.steps[2].label, std::string("cutin_flipbook"));
  CHECK_EQ(bottle_seq.steps[2].flipbook,
           std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(bottle_seq.steps[2].asset, std::string("Bottle"));
  CHECK(bottle_seq.steps[2].wait);
  CHECK_EQ(bottle_seq.steps[2].duration_seconds, 0.0);
  CHECK(bottle_seq.steps[3].kind == FamStepKind::PlayAnimation);
  CHECK_EQ(bottle_seq.steps[3].label, std::string("trailing_idle_loop"));
  CHECK_EQ(bottle_seq.steps[3].animation,
           std::string("DA_FamAnim_Idle_C_06_Loop"));
  CHECK(!bottle_seq.steps[3].wait);

  // Sound selection matrix + single-sound rule.
  CHECK_EQ(flow.select_sound("Bottle", 0), std::string("FemmeTrick_Bottle"));
  CHECK_EQ(flow.select_sound("Bottle", 99), std::string("FemmeTrick_Bottle"));
  CHECK_EQ(flow.select_sound("Rule", 0), std::string("FemmeTrick_Rule"));
  CHECK_EQ(flow.select_sound("Card", 4), std::string("FemmeTrick_Card"));
  CHECK_EQ(flow.select_sound("BottleBottle", 3),
           std::string("FemmeTrick_Combo1"));
  CHECK_EQ(flow.select_sound("BottleBottle", 4),
           std::string("FemmeTrick_Combo2"));
  CHECK_EQ(flow.select_sound("RuleCard", 5), std::string("FemmeTrick_Combo2"));
  CHECK_EQ(flow.select_sound("CardCard", 0), std::string("FemmeTrick_Combo1"));
  CHECK_EQ(flow.select_sound("None", 4), std::string("FemmeTrick_Combo2"));
  CHECK_EQ(flow.select_sound("None", 0), std::string("FemmeTrick_Combo1"));
  CHECK_EQ(flow.select_sound("Nope", 4), std::string());
  CHECK_EQ(flow.select_cutin_flipbook("Bottle"),
           std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  CHECK_EQ(flow.select_cutin_flipbook("Nope"), std::string());

  // Double key at level 4: combo sound + trailing idle.
  FamTrickCutInRequest double_req;
  double_req.selected_categories = {FamTrickCategory::Bottle,
                                     FamTrickCategory::Bottle};
  double_req.table_level = 4;
  FamSequence double_seq = build_trick_cutin_sequence(m, double_req);
  CHECK(double_seq.valid);
  REQUIRE(double_seq.steps.size() == 4u);
  CHECK_EQ(double_seq.steps[1].asset, std::string("FemmeTrick_Combo2"));
  CHECK_EQ(double_seq.steps[2].flipbook,
           std::string("PF_FAM_TRICK_TYPE-BOTTLE-BOTTLE"));
  CHECK_EQ(double_seq.steps[2].asset, std::string("BottleBottle"));

  // Level 3 double: Combo1 and no trailing idle (native predicate is == 4).
  FamTrickCutInRequest low_req;
  low_req.selected_categories = {FamTrickCategory::Bottle,
                                 FamTrickCategory::Bottle};
  low_req.table_level = 3;
  FamSequence low_seq = build_trick_cutin_sequence(m, low_req);
  CHECK(low_seq.valid);
  REQUIRE(low_seq.steps.size() == 3u);
  CHECK_EQ(low_seq.steps[1].asset, std::string("FemmeTrick_Combo1"));

  // Bottle at level 3 also omits the trailing idle.
  FamTrickCutInRequest bottle_low = bottle_req;
  bottle_low.table_level = 3;
  FamSequence bottle_low_seq = build_trick_cutin_sequence(m, bottle_low);
  CHECK(bottle_low_seq.valid);
  REQUIRE(bottle_low_seq.steps.size() == 3u);
  CHECK(bottle_low_seq.steps[2].kind == FamStepKind::PlayCutIn);

  // Native trailing predicate is table_level == 4: level 2 and level 5 omit
  // the idle loop, level 4 includes it.
  FamTrickCutInRequest custom_req = bottle_req;
  custom_req.table_level = 2;
  FamSequence custom_seq = build_trick_cutin_sequence(m, custom_req);
  CHECK(custom_seq.valid);
  REQUIRE(custom_seq.steps.size() == 3u);
  CHECK(custom_seq.steps[2].kind == FamStepKind::PlayCutIn);
  custom_req.table_level = 5;
  FamSequence custom_high_seq = build_trick_cutin_sequence(m, custom_req);
  CHECK(custom_high_seq.valid);
  REQUIRE(custom_high_seq.steps.size() == 3u);
  CHECK(custom_high_seq.steps[2].kind == FamStepKind::PlayCutIn);

  // --- Movie branch (ThenCommands = computed trick == None): non-waiting
  // fullscreen movie. Empty selection and a None category both compute None.
  FamTrickCutInRequest movie_req;
  movie_req.selected_categories = {FamTrickCategory::None};
  movie_req.table_level = 4;
  FamSequence movie_seq = build_trick_cutin_sequence(m, movie_req);
  CHECK(movie_seq.valid);
  REQUIRE(movie_seq.steps.size() == 4u);
  CHECK(movie_seq.steps[0].kind == FamStepKind::Wait);
  CHECK(movie_seq.steps[1].kind == FamStepKind::PlaySound);
  CHECK_EQ(movie_seq.steps[1].asset, std::string("FemmeTrick_Combo2"));
  CHECK(movie_seq.steps[2].kind == FamStepKind::FullscreenMovie);
  CHECK_EQ(movie_seq.steps[2].label, std::string("cutin_movie"));
  CHECK_EQ(movie_seq.steps[2].asset, std::string("T_FAM_RULE_CUTIN"));
  CHECK(movie_seq.steps[2].chroma_key);
  CHECK(!movie_seq.steps[2].wait);
  CHECK_EQ(movie_seq.steps[2].duration_seconds, 0.0);
  CHECK(movie_seq.steps[3].kind == FamStepKind::PlayAnimation);
  CHECK_EQ(movie_seq.steps[3].animation,
           std::string("DA_FamAnim_Idle_C_06_Loop"));
  CHECK(!movie_seq.steps[3].wait);

  FamTrickCutInRequest movie_low = movie_req;
  movie_low.table_level = 0;
  FamSequence movie_low_seq = build_trick_cutin_sequence(m, movie_low);
  CHECK(movie_low_seq.valid);
  REQUIRE(movie_low_seq.steps.size() == 3u);
  CHECK_EQ(movie_low_seq.steps[1].asset, std::string("FemmeTrick_Combo1"));
  CHECK(movie_low_seq.steps[2].kind == FamStepKind::FullscreenMovie);

  // --- Skill items: 19 total, 16 trigger, 3 have CutInCategory None. ---
  CHECK_EQ(flow.skill_items.size(), 19u);
  int triggers = 0;
  int none_count = 0;
  for (const FamSkillItem& item : flow.skill_items) {
    if (skill_item_triggers_cutin(item)) {
      ++triggers;
      CHECK(item.cutin_category == "Bottle" ||
            item.cutin_category == "Rule" || item.cutin_category == "Card");
    } else {
      ++none_count;
      CHECK_EQ(item.cutin_category, std::string("None"));
    }
  }
  CHECK_EQ(triggers, 16);
  CHECK_EQ(none_count, 3);
  const FamSkillItem* item1 = flow.find_skill_item(1);
  REQUIRE(item1 != nullptr);
  CHECK(skill_item_triggers_cutin(*item1));
  CHECK_EQ(item1->cutin_category, std::string("Rule"));
  const FamSkillItem* item5 = flow.find_skill_item(5);
  REQUIRE(item5 != nullptr);
  CHECK(!skill_item_triggers_cutin(*item5));
  CHECK_EQ(item5->cutin_category, std::string("None"));
  const FamSkillItem* item10 = flow.find_skill_item(10);
  const FamSkillItem* item18 = flow.find_skill_item(18);
  REQUIRE(item10 != nullptr);
  REQUIRE(item18 != nullptr);
  CHECK(!skill_item_triggers_cutin(*item10));
  CHECK(!skill_item_triggers_cutin(*item18));
  CHECK(flow.find_skill_item(99) == nullptr);

  // --- Invalid builder requests (all driven by native computed trick). ---
  // Unknown computed cut-in enum (manifest trick.cutins entry removed).
  FamManifest missing_cutin = m;
  missing_cutin.trick.cutins.erase(
      std::remove_if(missing_cutin.trick.cutins.begin(),
                     missing_cutin.trick.cutins.end(),
                     [](const FamTrickCutInEntry& e) {
                       return e.enum_key == "Bottle";
                     }),
      missing_cutin.trick.cutins.end());
  FamSequence bad_seq = build_trick_cutin_sequence(missing_cutin, bottle_req);
  CHECK(!bad_seq.valid);
  CHECK(bad_seq.steps.empty());
  CHECK(contains(bad_seq.error, "unknown FamTrickCutIn enum key 'Bottle'"));
  FamSequencePlayer player(&m);
  std::string err;
  CHECK(!player.start(bad_seq, &err));
  CHECK_EQ(err, bad_seq.error);
  CHECK(player.state() == FamSequenceState::Idle);

  // Missing cut-in flipbook in manifest.
  FamManifest missing_fb = m;
  missing_fb.flipbooks.erase(
      std::remove_if(missing_fb.flipbooks.begin(),
                     missing_fb.flipbooks.end(),
                     [](const FamFlipbook& f) {
                       return f.name == "PF_FAM_TRICK_TYPE-BOTTLE";
                     }),
      missing_fb.flipbooks.end());
  bad_seq = build_trick_cutin_sequence(missing_fb, bottle_req);
  CHECK(!bad_seq.valid);
  CHECK(bad_seq.steps.empty());
  CHECK(contains(bad_seq.error,
                 "references missing flipbook 'PF_FAM_TRICK_TYPE-BOTTLE'"));

  // Missing trailing animation in manifest.
  FamManifest missing_anim = m;
  missing_anim.animations.erase(
      std::remove_if(missing_anim.animations.begin(),
                     missing_anim.animations.end(),
                     [](const FamAnimation& a) {
                       return a.name == "DA_FamAnim_Idle_C_06_Loop";
                     }),
      missing_anim.animations.end());
  bad_seq = build_trick_cutin_sequence(missing_anim, bottle_req);
  CHECK(!bad_seq.valid);
  CHECK(contains(bad_seq.error,
                 "trailing animation 'DA_FamAnim_Idle_C_06_Loop' is not in "
                 "the manifest"));

  // Movie branch (computed None) with no fullscreen_movie configured.
  FamManifest no_movie = m;
  no_movie.trick.fullscreen_movie.clear();
  bad_seq = build_trick_cutin_sequence(no_movie, movie_req);
  CHECK(!bad_seq.valid);
  CHECK(contains(bad_seq.error, "trick flow has no fullscreen_movie"));

  // No sound cue selected.
  FamManifest no_sound = m;
  no_sound.trick.single_sounds.clear();
  no_sound.trick.combo_then_sound.clear();
  no_sound.trick.combo_else_sound.clear();
  FamTrickCutInRequest no_sound_req = bottle_req;
  no_sound_req.table_level = 0;
  bad_seq = build_trick_cutin_sequence(no_sound, no_sound_req);
  CHECK(!bad_seq.valid);
  CHECK(contains(bad_seq.error,
                 "no cut-in sound cue selected for 'Bottle'"));
  // Same empty sound config on the None movie branch reports 'None'.
  no_sound_req.selected_categories = {FamTrickCategory::None};
  bad_seq = build_trick_cutin_sequence(no_sound, no_sound_req);
  CHECK(!bad_seq.valid);
  CHECK(contains(bad_seq.error,
                 "no cut-in sound cue selected for 'None'"));
}

TEST_CASE("fam_sequence.fixed_step_game_loop_integration") {
  const FamManifest& m = shipped_manifest();
  TempDir tmp("seq_loop");
  const std::string clip = tmp.file("loop_clip.dgfv");
  REQUIRE(write_clip_fixture(clip));

  OffscreenVideo off;
  REQUIRE(off.init());
  dg::avsync::RendererVideoUploader uploader(&off.renderer);

  FamCharacterConfig cfg;
  cfg.media_resolver = fixture_resolver(clip);
  cfg.video_uploader = &uploader;
  FamCharacterRuntime rt(m, cfg);
  FamSequencePlayer player(&m);
  player.set_character(&rt);

  std::vector<FamEvent> captured;
  player.set_event_listener(
      [&](const FamEvent& event) { captured.push_back(event); });

  FamTrickCutInRequest req;
  req.selected_categories = {FamTrickCategory::Bottle};
  req.table_level = 4;
  FamSequence cutin = build_trick_cutin_sequence(m, req);
  REQUIRE(cutin.valid);
  REQUIRE(cutin.steps.size() == 4u);

  dg::core::StateMachine machine;
  auto state =
      std::make_unique<FamSequenceLoopState>(player, std::move(cutin), &rt);
  FamSequenceLoopState* state_ptr = state.get();
  machine.request_push(std::move(state));

  dg::core::LoopConfig loop_cfg;
  loop_cfg.mode = dg::core::StepMode::Fixed;
  loop_cfg.fixed_dt = kDt;
  loop_cfg.max_fixed_steps_per_frame = 8;
  dg::core::GameLoop loop(machine, loop_cfg);
  const std::uint64_t ran = loop.run_fixed_ticks(200);
  CHECK_EQ(ran, 125u);
  CHECK_EQ(loop.stats().ticks, 125u);
  CHECK_EQ(machine.tick_index(), 125u);
  CHECK_EQ(state_ptr->updates(), 125u);
  CHECK_EQ(state_ptr->last_tick(), 125u);
  CHECK(near(state_ptr->last_dt(), kDt, 1e-15));
  CHECK(state_ptr->started());
  CHECK(state_ptr->start_error().empty());
  CHECK(machine.quit_requested());
  CHECK(player.state() == FamSequenceState::Completed);
  CHECK(near(player.sequence_elapsed_seconds(), 125.0 / 60.0, 1e-9));
  CHECK_EQ(player.current_step_index(), kNoStep);
  CHECK_EQ(player.laps_completed(), 1u);
  CHECK(player.active_flipbook() == nullptr);

  // Trailing idle loop started on the attached character runtime (media).
  CHECK(rt.current_animation() != nullptr);
  if (rt.current_animation() != nullptr) {
    CHECK_EQ(rt.current_animation()->name,
             std::string("DA_FamAnim_Idle_C_06_Loop"));
  }
  CHECK(rt.state() == FamPlaybackState::Playing);
  CHECK(rt.loop_enabled());
  CHECK(rt.video_player() != nullptr);
  if (rt.video_player() != nullptr) {
    CHECK(rt.video_player()->isOpen());
  }
  CHECK_EQ(rt.current_media_frame(), 0u);
  CHECK_EQ(uploader.textureCreates(), 1u);

  // Event totals across the whole run: sound at tick 20, cut-in 20..125.
  CHECK_EQ(events_of_type(captured, FamEventType::SequenceStarted).size(), 1u);
  CHECK_EQ(events_of_type(captured, FamEventType::SequenceCompleted).size(),
           1u);
  CHECK_EQ(events_of_type(captured, FamEventType::SequenceInterrupted).size(),
           0u);
  CHECK_EQ(events_of_type(captured, FamEventType::CutInStarted).size(), 1u);
  CHECK_EQ(events_of_type(captured, FamEventType::CutInCompleted).size(), 1u);
  CHECK_EQ(events_of_type(captured, FamEventType::CutInInterrupted).size(), 0u);
  CHECK_EQ(
      events_of_type(captured, FamEventType::FullscreenMovieRequested).size(),
      0u);
  CHECK_EQ(events_of_type(captured, FamEventType::StepStarted).size(), 4u);
  CHECK_EQ(events_of_type(captured, FamEventType::StepCompleted).size(), 4u);
  const std::vector<FamEvent> sounds =
      events_of_type(captured, FamEventType::SoundRequested);
  REQUIRE(sounds.size() == 1u);
  CHECK_EQ(sounds[0].asset, std::string("FemmeTrick_Bottle"));
  CHECK(near(sounds[0].time_seconds, 20.0 / 60.0, 1e-9));
  const std::vector<FamEvent> cutin_started =
      events_of_type(captured, FamEventType::CutInStarted);
  REQUIRE(cutin_started.size() == 1u);
  CHECK(near(cutin_started[0].time_seconds, 20.0 / 60.0, 1e-9));
  const std::vector<FamEvent> cutin_frames =
      events_of_type(captured, FamEventType::FrameChanged);
  REQUIRE(cutin_frames.size() == 42u);
  for (const FamEvent& e : cutin_frames) {
    CHECK_EQ(e.layer, std::string("cutin"));
    CHECK_EQ(e.asset, std::string("PF_FAM_TRICK_TYPE-BOTTLE"));
  }
  const std::vector<FamEvent> cutin_completed =
      events_of_type(captured, FamEventType::CutInCompleted);
  REQUIRE(cutin_completed.size() == 1u);
  CHECK(near(cutin_completed[0].time_seconds, 125.0 / 60.0, 1e-9));
  const std::vector<FamEvent> completed =
      events_of_type(captured, FamEventType::SequenceCompleted);
  REQUIRE(completed.size() == 1u);
  CHECK(near(completed[0].time_seconds, 125.0 / 60.0, 1e-9));
  const std::vector<FamEvent> steps =
      events_of_type(captured, FamEventType::StepStarted);
  REQUIRE(steps.size() == 4u);
  CHECK_EQ(steps[0].asset, std::string("entry_wait"));
  CHECK_EQ(steps[1].asset, std::string("cutin_sound"));
  CHECK_EQ(steps[2].asset, std::string("cutin_flipbook"));
  CHECK_EQ(steps[3].asset, std::string("trailing_idle_loop"));
  CHECK(near(steps[2].time_seconds, 20.0 / 60.0, 1e-9));
  CHECK(near(steps[3].time_seconds, 125.0 / 60.0, 1e-9));

  // Further loop calls do nothing after quit.
  const dg::core::AdvanceResult after_quit = loop.advance(kDt);
  CHECK_EQ(after_quit.ticks_run, 0u);
  CHECK_EQ(state_ptr->updates(), 125u);

  // --- Fixed-step accumulator via GameLoop::advance(real_dt). ---
  FamSequencePlayer wait_player(&m);
  std::vector<FamEvent> wait_events;
  wait_player.set_event_listener(
      [&](const FamEvent& event) { wait_events.push_back(event); });
  FamSequence wait_seq;
  wait_seq.name = "accum_wait";
  {
    FamSequenceStep s;
    s.kind = FamStepKind::Wait;
    s.label = "wait_three_ticks";
    s.duration_seconds = 0.05;
    wait_seq.steps.push_back(s);
  }
  {
    FamSequenceStep s;
    s.kind = FamStepKind::PlaySound;
    s.label = "sound_after_wait";
    s.asset = "cue_acc";
    wait_seq.steps.push_back(s);
  }
  dg::core::StateMachine wait_machine;
  auto wait_state = std::make_unique<FamSequenceLoopState>(
      wait_player, std::move(wait_seq), nullptr);
  FamSequenceLoopState* wait_state_ptr = wait_state.get();
  wait_machine.request_push(std::move(wait_state));
  dg::core::LoopConfig acc_cfg;
  acc_cfg.mode = dg::core::StepMode::Fixed;
  acc_cfg.fixed_dt = kDt;
  acc_cfg.max_fixed_steps_per_frame = 8;
  dg::core::GameLoop wait_loop(wait_machine, acc_cfg);

  // 1/30 s of real time = two fixed 1/60 s ticks.
  dg::core::AdvanceResult adv = wait_loop.advance(1.0 / 30.0);
  CHECK_EQ(adv.ticks_run, 2u);
  CHECK(adv.rendered);
  CHECK_EQ(wait_machine.tick_index(), 2u);
  CHECK(wait_player.state() == FamSequenceState::Running);
  CHECK(near(wait_player.sequence_elapsed_seconds(), 2.0 / 60.0, 1e-9));

  // The next 1/60 s runs tick 3: Wait 0.05 completes -> sound -> sequence end.
  adv = wait_loop.advance(1.0 / 60.0);
  CHECK_EQ(adv.ticks_run, 1u);
  CHECK_EQ(wait_machine.tick_index(), 3u);
  CHECK_EQ(wait_state_ptr->updates(), 3u);
  CHECK(wait_player.state() == FamSequenceState::Completed);
  CHECK(wait_machine.quit_requested());
  CHECK_EVENT_TYPES(wait_events, FamEventType::SequenceStarted,
                    FamEventType::StepStarted, FamEventType::StepCompleted,
                    FamEventType::StepStarted, FamEventType::SoundRequested,
                    FamEventType::StepCompleted,
                    FamEventType::SequenceCompleted);
  REQUIRE(wait_events.size() == 7u);
  CHECK_EQ(wait_events[4].asset, std::string("cue_acc"));
  CHECK(near(wait_events[4].time_seconds, 3.0 / 60.0, 1e-9));
  CHECK(near(wait_player.sequence_elapsed_seconds(), 3.0 / 60.0, 1e-9));

  adv = wait_loop.advance(1.0 / 60.0);
  CHECK_EQ(adv.ticks_run, 0u);
  CHECK_EQ(wait_state_ptr->updates(), 3u);
}
