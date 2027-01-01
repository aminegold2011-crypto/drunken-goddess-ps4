// Production movie command routing for the recovered EventScript runtime
// (fix05, helper agent-39).
//
// The decoded EventScript library (analysis/gameplay/story_bundle.json)
// contains 74 movie-command nodes: PlayMovie (13), PlayFullscreenMovie (9),
// WaitFullscreenMovie (4), HideFullscreenMovie (3), PlaySkillMovie (2),
// PreloadMovie (2), WaitMovieTime (2), StopMovie (1), PauseMovie (1). Before
// this service, RuntimeEngine installed no PresentationService or
// DialogueService on its EventRouter, so every movie/wait event was counted
// unrouted and never reached the VideoService.
//
// MoviePresentationService maps those recovered events onto the single
// RuntimeEngine VideoService:
//
//   Movie category (PresentationService):
//     preload_movie          -> VideoService::preload(movie key)
//     play_fullscreen_movie  -> preload + play(0.0); tracked as the active
//                               fullscreen movie (KeepOnEnd keeps the final
//                               frame, otherwise the finished movie is
//                               stopped/cleared on the next tick)
//     play_movie             -> preload + play(0.0) (comic-media playback)
//     play_skill_movie       -> preload + play(0.0) (player skill movie)
//     pause_movie            -> VideoService::pause() while a movie is active
//     stop_movie             -> VideoService::stop() while a movie is active
//     hide_fullscreen_movie  -> VideoService::stop() for the active fullscreen
//                               movie (the service owns one texture/quad, so
//                               hiding the fullscreen layer releases it)
//   Wait category (DialogueService):
//     wait_fullscreen_movie  -> arms a pending wait; resolved on a later tick
//                               once the active fullscreen movie has ended or
//                               stopped (or immediately when nothing is
//                               playing). The resume callback never fires
//                               synchronously during event dispatch because the
//                               VM switches to WaitingExternal only after the
//                               event sink returns.
//     wait_movie_time        -> the recovered VM handler already arms its own
//                               Seconds timer and resumes on step(dt); the
//                               event is accepted and recorded only.
//
// Only these recovered kinds are accepted: accepts_presentation_event /
// accepts_dialogue_event return false for every other presentation/dialogue
// event so EventRouter keeps counting them as unrouted (no fake routing
// credit for animation/camera/comic/ui/dialogue commands that are still not
// implemented in the port).
//
// Movie references in the VM payload are grounded in the decoded assets:
//   * direct media path  /Game/Bacchus/Movie/<Category>/<Name>.<Name>
//     (MovieCatalog::find resolves UE logical object paths directly);
//   * comic movie data asset
//     /Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_<X>.DA_ComicMovie_<X>
//     mapped through the 11 recovered FamAnimationData.MediaSource entries of
//     analysis/gameplay/extracted/ui/comic_movies.json
//     (sha256 0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6).
#pragma once

#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <string_view>

#include "dg/event_runtime/event_router.hpp"

namespace dg::runtime {
class VideoService;
}

namespace dg::ps4app {

struct MovieCommandStats {
  // Recovered movie/wait-movie commands accepted by this service.
  std::uint64_t commands_handled = 0;
  std::uint64_t play_movie = 0;
  std::uint64_t play_fullscreen_movie = 0;
  std::uint64_t play_skill_movie = 0;
  std::uint64_t preload_movie = 0;
  std::uint64_t stop_movie = 0;
  std::uint64_t pause_movie = 0;
  std::uint64_t hide_fullscreen_movie = 0;
  std::uint64_t wait_fullscreen_movie = 0;
  std::uint64_t wait_movie_time = 0;

  // VideoService interactions.
  std::uint64_t preload_requests = 0;
  std::uint64_t preloads_ok = 0;
  std::uint64_t play_requests = 0;
  std::uint64_t plays_started = 0;
  std::uint64_t play_failures = 0;
  std::uint64_t pauses = 0;
  std::uint64_t stops = 0;

  // Fullscreen movie / wait tracking.
  std::uint64_t fullscreen_movies_ended = 0;
  std::uint64_t waits_armed = 0;
  std::uint64_t waits_resolved = 0;
  std::uint64_t waits_resolved_after_playback = 0;
  std::uint64_t waits_resolved_immediately = 0;
  // fix05 agent-59: waits resolved by the recovered MaxWaitSeconds cap
  // (BCS_ChobiCommand_WaitFullscreenMovie CField MaxWaitSeconds @0x98,
  //  exe default 15.0f = 0x41700000) while the movie was still playing.
  std::uint64_t waits_resolved_by_timeout = 0;

  std::string last_movie_request;
  std::string last_movie_key;
  std::string last_error;
};

class MoviePresentationService final
    : public dg::event_runtime::PresentationService,
      public dg::event_runtime::DialogueService {
 public:
  using PreloadFn = std::function<bool(std::string_view, std::string*)>;

  explicit MoviePresentationService(
      dg::runtime::VideoService* video,
      PreloadFn preload_override = {});
  ~MoviePresentationService() override;

  MoviePresentationService(const MoviePresentationService&) = delete;
  MoviePresentationService& operator=(const MoviePresentationService&) = delete;

  // fix05 agent-59: recovered default of
  // BCS_ChobiCommand_WaitFullscreenMovie.MaxWaitSeconds (exe CField @0x98,
  // float32 0x41700000 = 15.0). The original handler arms this max-wait timer
  // when max_wait_seconds > 0 and the world is valid; the wait resolves when
  // the movie end delegate fires or when this cap elapses, whichever first.
  static constexpr double kDefaultWaitMaxSeconds = 15.0;

  // Recovered event-kind queries.
  static bool isMovieKind(std::string_view kind);
  static bool isMovieWaitKind(std::string_view kind);

  // Resolves a comic movie data-asset reference (full UE object path, package
  // path or bare DA_ComicMovie_* name) to its recovered MediaSource asset path
  // (/Game/Bacchus/Movie/...); returns an empty string when it is not one of
  // the 11 recovered comic movie assets.
  static std::string resolveComicMovieSource(std::string_view movie_ref);

  // Normalizes a VM payload `movie` reference to the key passed to
  // VideoService::preload: direct /Game paths (and other catalog keys) pass
  // through unchanged; comic movie data assets map to their MediaSource path.
  static std::string resolveMovieKey(std::string_view movie_ref);

  // PresentationService: Movie category movie commands only.
  bool accepts_presentation_event(
      dg::event_runtime::RouteCategory category,
      const story::OutputEvent& event) const override;
  void on_presentation_event(dg::event_runtime::RouteCategory category,
                             const story::OutputEvent& event) override;

  // DialogueService: wait_fullscreen_movie / wait_movie_time only.
  bool accepts_dialogue_event(const story::OutputEvent& event) const override;
  void on_dialogue_event(const story::OutputEvent& event) override;

  // Installed by RuntimeEngine; invoked once when a pending
  // wait_fullscreen_movie is resolved. It is only ever called from tick().
  void setResumeExternalCallback(std::function<void()> callback);

  // Advances wait state once per engine frame.
  void tick(double delta_seconds);

  const MovieCommandStats& stats() const noexcept { return stats_; }
  void resetStats() noexcept { stats_ = MovieCommandStats{}; }

  bool fullscreenMovieActive() const noexcept { return active_fullscreen_; }
  bool waitPending() const noexcept { return wait_pending_; }
  // Seconds accumulated on the active WaitFullscreenMovie wait and its
  // effective MaxWaitSeconds cap (0 = timer disabled, as in the original).
  double waitElapsedSeconds() const noexcept { return wait_elapsed_seconds_; }
  double waitMaxSeconds() const noexcept { return wait_max_seconds_; }
  bool videoAvailable() const noexcept { return video_ != nullptr; }
  const std::string& fullscreenMovieKey() const noexcept {
    return fullscreen_key_;
  }

 private:
  void startMovie(const story::OutputEvent& event, const char* kind,
                  bool fullscreen);
  void handleStopOrHide(const story::OutputEvent& event, const char* kind);
  void handlePause();

  dg::runtime::VideoService* video_ = nullptr;
  PreloadFn preload_override_;
  std::function<void()> resume_external_;
  MovieCommandStats stats_;

  bool active_fullscreen_ = false;
  bool fullscreen_keep_on_end_ = false;
  std::string fullscreen_key_;

  bool wait_pending_ = false;
  bool wait_saw_playback_ = false;
  double wait_elapsed_seconds_ = 0.0;
  double wait_max_seconds_ = kDefaultWaitMaxSeconds;
};

}  // namespace dg::ps4app
