// Production movie command routing for the recovered EventScript runtime
// (fix05, helper agent-39). See movie_presentation_service.h.
#include "ps4_app/movie_presentation_service.h"

#include <cctype>
#include <utility>
#include <vector>

#include "dg/save/json.hpp"
#include "runtime/video_service.h"

namespace dg::ps4app {
namespace {

using dg::runtime::VideoServiceState;

// Recovered comic movie data assets
// (analysis/gameplay/extracted/ui/comic_movies.json, sha256
// 0f487b3c9ab79b87b5c2295e1cabb87e3c93c34e041f59b46a049b7b09242ed6):
// asset path -> FamAnimationData.MediaSource.asset.
struct ComicMovieAlias {
  const char* asset_path;
  const char* media_source;
};

constexpr ComicMovieAlias kComicMovieAliases[] = {
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_Corrido",
     "/Game/Bacchus/Movie/Event/T_PRERENDER_CORRIDO"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_EV010_090",
     "/Game/Bacchus/Movie/Event/T_EVENT_010_090"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_EV030_030",
     "/Game/Bacchus/Movie/Event/T_EVENT_030_030"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_Painful",
     "/Game/Bacchus/Movie/Event/T_PRERENDER_PAINFUL"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_PlayerBloodVomit",
     "/Game/Bacchus/Movie/Player/T_PLAYER_BLOODVOMIT_A"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_PukeyCorrido",
     "/Game/Bacchus/Movie/Event/T_PRERENDER_PUKEY_CORRIDO"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_SpecialArt000",
     "/Game/Bacchus/Movie/Event/T_SPECIALART_000"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_SpecialArt010",
     "/Game/Bacchus/Movie/Event/T_SPECIALART_010"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_SpecialArt020",
     "/Game/Bacchus/Movie/Event/T_SPECIALART_020"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_SpecialArt030",
     "/Game/Bacchus/Movie/Event/T_SPECIALART_030"},
    {"/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_Title",
     "/Game/Bacchus/Movie/Event/T_PRERENDER_TITLE"},
};

std::string trimCopy(std::string_view text) {
  std::size_t begin = 0;
  std::size_t end = text.size();
  while (begin < end &&
         std::isspace(static_cast<unsigned char>(text[begin])) != 0) {
    ++begin;
  }
  while (end > begin &&
         std::isspace(static_cast<unsigned char>(text[end - 1])) != 0) {
    --end;
  }
  return std::string(text.substr(begin, end - begin));
}

std::string payloadString(const dg::story::Json& payload, std::string_view key) {
  if (!payload.is_object()) {
    return {};
  }
  const dg::story::Json* value = payload.find(key);
  if (value == nullptr || !value->is_string()) {
    return {};
  }
  return value->as_string();
}

bool payloadBool(const dg::story::Json& payload, std::string_view key,
                 bool fallback = false) {
  if (!payload.is_object()) {
    return fallback;
  }
  const dg::story::Json* value = payload.find(key);
  if (value == nullptr || !value->is_bool()) {
    return fallback;
  }
  return value->as_bool();
}

bool jsonNumber(const dg::story::Json& payload, std::string_view key,
                double* out) {
  if (!payload.is_object()) {
    return false;
  }
  const dg::story::Json* value = payload.find(key);
  if (value == nullptr || !value->is_number()) {
    return false;
  }
  *out = value->as_double();
  return true;
}

// fix05 agent-59: VM wait_fullscreen_movie events use handle_external() in
// src/story/src/vm.cpp, which only copies the raw `properties` object (no
// normalized top-level fields). Other callers/tests pass normalized
// `max_wait_seconds`. Accept both, then the recovered default.
double payloadMaxWaitSeconds(const dg::story::Json& payload,
                             double fallback) {
  double value = 0.0;
  if (jsonNumber(payload, "max_wait_seconds", &value) ||
      jsonNumber(payload, "MaxWaitSeconds", &value)) {
    return value;
  }
  const dg::story::Json* properties =
      payload.is_object() ? payload.find("properties") : nullptr;
  if (properties != nullptr && properties->is_object()) {
    if (jsonNumber(*properties, "MaxWaitSeconds", &value) ||
        jsonNumber(*properties, "max_wait_seconds", &value)) {
      return value;
    }
  }
  return fallback;
}

}  // namespace

MoviePresentationService::MoviePresentationService(
    dg::runtime::VideoService* video, PreloadFn preload_override)
    : video_(video), preload_override_(std::move(preload_override)) {}

MoviePresentationService::~MoviePresentationService() = default;

bool MoviePresentationService::isMovieKind(std::string_view kind) {
  return kind == "play_movie" || kind == "play_fullscreen_movie" ||
         kind == "play_skill_movie" || kind == "preload_movie" ||
         kind == "stop_movie" || kind == "pause_movie" ||
         kind == "hide_fullscreen_movie";
}

bool MoviePresentationService::isMovieWaitKind(std::string_view kind) {
  return kind == "wait_fullscreen_movie" || kind == "wait_movie_time";
}

std::string MoviePresentationService::resolveComicMovieSource(
    std::string_view movie_ref) {
  const std::string trimmed = trimCopy(movie_ref);
  if (trimmed.empty()) {
    return {};
  }
  // Strip an optional UE ".ObjectName" suffix and reduce to the asset path.
  std::string base = trimmed;
  const std::size_t slash = base.rfind('/');
  const std::size_t dot = base.find('.', slash == std::string::npos ? 0 : slash);
  if (dot != std::string::npos && dot > 0) {
    base = base.substr(0, dot);
  }
  for (const ComicMovieAlias& alias : kComicMovieAliases) {
    if (base == alias.asset_path) {
      return alias.media_source;
    }
  }
  // Basename-only lookup (UE Name.Name object form or bare asset name).
  const std::string name =
      slash == std::string::npos ? base : base.substr(slash + 1);
  for (const ComicMovieAlias& alias : kComicMovieAliases) {
    const std::string_view path(alias.asset_path);
    const std::size_t sep = path.rfind('/');
    const std::string_view alias_name =
        sep == std::string_view::npos ? path : path.substr(sep + 1);
    if (name == alias_name) {
      return alias.media_source;
    }
  }
  return {};
}

std::string MoviePresentationService::resolveMovieKey(
    std::string_view movie_ref) {
  const std::string trimmed = trimCopy(movie_ref);
  if (trimmed.empty()) {
    return {};
  }
  const std::string alias = resolveComicMovieSource(trimmed);
  if (!alias.empty()) {
    return alias;
  }
  return trimmed;
}

bool MoviePresentationService::accepts_presentation_event(
    dg::event_runtime::RouteCategory category,
    const story::OutputEvent& event) const {
  return category == dg::event_runtime::RouteCategory::Movie &&
         isMovieKind(event.kind);
}

void MoviePresentationService::on_presentation_event(
    dg::event_runtime::RouteCategory /*category*/,
    const story::OutputEvent& event) {
  const std::string& kind = event.kind;
  ++stats_.commands_handled;
  if (kind == "play_movie") {
    ++stats_.play_movie;
    startMovie(event, "play_movie", /*fullscreen=*/false);
  } else if (kind == "play_fullscreen_movie") {
    ++stats_.play_fullscreen_movie;
    startMovie(event, "play_fullscreen_movie", /*fullscreen=*/true);
  } else if (kind == "play_skill_movie") {
    ++stats_.play_skill_movie;
    startMovie(event, "play_skill_movie", /*fullscreen=*/false);
  } else if (kind == "preload_movie") {
    ++stats_.preload_movie;
    const std::string request = payloadString(event.payload, "movie");
    stats_.last_movie_request = request;
    const std::string key = resolveMovieKey(request);
    stats_.last_movie_key = key;
    if (key.empty()) {
      stats_.last_error = "preload_movie: payload has no movie reference";
      return;
    }
    if (video_ == nullptr) {
      stats_.last_error = "preload_movie: video service unavailable";
      return;
    }
    ++stats_.preload_requests;
    std::string error;
    // VideoService owns a single movie slot: a successful preload replaces
    // whatever was loaded, so any tracked fullscreen movie is no longer live.
    active_fullscreen_ = false;
    fullscreen_keep_on_end_ = false;
    fullscreen_key_.clear();
    const bool ok = preload_override_ ? preload_override_(key, &error)
                                      : video_->preload(key, &error);
    if (!ok) {
      if (error.empty()) {
        error = video_->lastError();
      }
      stats_.last_error = "preload_movie '" + key +
                          "': " + (error.empty() ? "preload failed" : error);
      return;
    }
    ++stats_.preloads_ok;
  } else if (kind == "stop_movie") {
    ++stats_.stop_movie;
    handleStopOrHide(event, "stop_movie");
  } else if (kind == "hide_fullscreen_movie") {
    ++stats_.hide_fullscreen_movie;
    handleStopOrHide(event, "hide_fullscreen_movie");
  } else if (kind == "pause_movie") {
    ++stats_.pause_movie;
    handlePause();
  }
}

void MoviePresentationService::startMovie(const story::OutputEvent& event,
                                          const char* kind,
                                          bool fullscreen) {
  const std::string request = payloadString(event.payload, "movie");
  stats_.last_movie_request = request;
  const std::string key = resolveMovieKey(request);
  stats_.last_movie_key = key;
  if (key.empty()) {
    ++stats_.play_failures;
    stats_.last_error = std::string(kind) + ": payload has no movie reference";
    if (fullscreen) {
      active_fullscreen_ = false;
    }
    return;
  }
  if (video_ == nullptr) {
    ++stats_.play_failures;
    stats_.last_error = std::string(kind) + ": video service unavailable";
    if (fullscreen) {
      active_fullscreen_ = false;
    }
    return;
  }
  ++stats_.preload_requests;
  std::string error;
  // A new Play*Movie supersedes any tracked fullscreen movie (VideoService
  // closes the previous movie in preload), whether or not the new preload
  // succeeds.
  active_fullscreen_ = false;
  fullscreen_keep_on_end_ = false;
  fullscreen_key_.clear();
  const bool preloaded = preload_override_ ? preload_override_(key, &error)
                                           : video_->preload(key, &error);
  if (!preloaded) {
    if (error.empty()) {
      error = video_->lastError();
    }
    ++stats_.play_failures;
    stats_.last_error =
        std::string(kind) + " '" + key + "': preload failed: " +
        (error.empty() ? std::string("unknown error") : error);
    if (fullscreen) {
      active_fullscreen_ = false;
    }
    return;
  }
  ++stats_.preloads_ok;
  ++stats_.play_requests;
  if (!video_->play(0.0)) {
    ++stats_.play_failures;
    const std::string play_error = video_->lastError();
    stats_.last_error =
        std::string(kind) + " '" + key + "': play failed: " +
        (play_error.empty() ? std::string("unknown error") : play_error);
    if (fullscreen) {
      active_fullscreen_ = false;
    }
    return;
  }
  ++stats_.plays_started;
  if (fullscreen) {
    active_fullscreen_ = true;
    fullscreen_keep_on_end_ =
        payloadBool(event.payload, "keep_on_end", false);
    fullscreen_key_ = key;
  }
}

void MoviePresentationService::handleStopOrHide(const story::OutputEvent& /*event*/,
                                                const char* /*kind*/) {
  if (video_ != nullptr) {
    const VideoServiceState state = video_->state();
    // StopMovie ends the current movie and HideFullscreenMovie removes the
    // fullscreen layer. VideoService::stop() is valid from Ready/Playing/
    // Paused/Fading* AND Ended (releases a held KeepOnEnd final frame), so the
    // only states to leave alone are Idle and Error.
    if (state != VideoServiceState::Idle &&
        state != VideoServiceState::Error) {
      if (video_->stop()) {
        ++stats_.stops;
      } else if (!video_->lastError().empty()) {
        stats_.last_error = video_->lastError();
      }
    }
  }
  active_fullscreen_ = false;
  fullscreen_keep_on_end_ = false;
  fullscreen_key_.clear();
}

void MoviePresentationService::handlePause() {
  if (video_ == nullptr) {
    stats_.last_error = "pause_movie: video service unavailable";
    return;
  }
  const VideoServiceState state = video_->state();
  if (state == VideoServiceState::Playing ||
      state == VideoServiceState::FadingIn) {
    if (video_->pause()) {
      ++stats_.pauses;
    } else if (!video_->lastError().empty()) {
      stats_.last_error = video_->lastError();
    }
  }
}

bool MoviePresentationService::accepts_dialogue_event(
    const story::OutputEvent& event) const {
  return isMovieWaitKind(event.kind);
}

void MoviePresentationService::on_dialogue_event(
    const story::OutputEvent& event) {
  const std::string& kind = event.kind;
  ++stats_.commands_handled;
  if (kind == "wait_movie_time") {
    ++stats_.wait_movie_time;
    // The recovered VM handler already executes the Seconds timer wait; this
    // event is recorded only so the router reports it routed to a real
    // consumer.
    return;
  }
  if (kind == "wait_fullscreen_movie") {
    ++stats_.wait_fullscreen_movie;
    // The VM reaches WaitingExternal only after this event sink returns, so
    // the wait is resolved from tick(), never synchronously here.
    if (!wait_pending_) {
      wait_pending_ = true;
      wait_saw_playback_ = active_fullscreen_;
      // fix05 agent-59: recovered BCS_ChobiCommand_WaitFullscreenMovie arms a
      // MaxWaitSeconds timer (CField @0x98, default 15.0f = 0x41700000). The
      // event payload carries the serialized MaxWaitSeconds property (or a
      // normalized max_wait_seconds); a non-positive value disables the timer
      // exactly like the original `max_wait_seconds > 0` guard in
      // bcs_arm_wait_timer.
      wait_elapsed_seconds_ = 0.0;
      const double max_wait =
          payloadMaxWaitSeconds(event.payload, kDefaultWaitMaxSeconds);
      wait_max_seconds_ = max_wait > 0.0 ? max_wait : 0.0;
      ++stats_.waits_armed;
    }
    return;
  }
}

void MoviePresentationService::setResumeExternalCallback(
    std::function<void()> callback) {
  resume_external_ = std::move(callback);
}

void MoviePresentationService::tick(double delta_seconds) {
  // 0. fix05 agent-59: advance the WaitFullscreenMovie MaxWaitSeconds timer.
  if (wait_pending_ && delta_seconds > 0.0) {
    wait_elapsed_seconds_ += delta_seconds;
  }
  // 1. Observe the active fullscreen movie.
  if (active_fullscreen_) {
    bool ended = false;
    bool failed = false;
    VideoServiceState state = VideoServiceState::Idle;
    if (video_ == nullptr) {
      ended = true;
      failed = true;
    } else {
      state = video_->state();
      if (state == VideoServiceState::Ended) {
        ended = true;
      } else if (state == VideoServiceState::Idle ||
                 state == VideoServiceState::Error) {
        ended = true;
        failed = state == VideoServiceState::Error;
      }
    }
    if (ended) {
      ++stats_.fullscreen_movies_ended;
      active_fullscreen_ = false;
      if (failed) {
        ++stats_.play_failures;
        if (stats_.last_error.empty() && video_ != nullptr &&
            !video_->lastError().empty()) {
          stats_.last_error = video_->lastError();
        }
      } else if (state == VideoServiceState::Ended &&
                 !fullscreen_keep_on_end_ && video_ != nullptr) {
        // KeepOnEnd=false: the recovered command does not hold the final
        // frame; release the single VideoService texture/quad.
        if (video_->stop()) {
          ++stats_.stops;
        }
      }
      fullscreen_keep_on_end_ = false;
      fullscreen_key_.clear();
    }
  }

  // 2. Resolve a pending WaitFullscreenMovie.
  if (!wait_pending_) {
    return;
  }
  if (active_fullscreen_) {
    // fix05 agent-59: the original handler's MaxWaitSeconds timer resolves
    // the wait while the fullscreen movie is still playing once the cap
    // elapses (0 disables the timer). The movie itself keeps playing and
    // stays tracked for its own end/hide handling.
    if (wait_max_seconds_ <= 0.0 ||
        wait_elapsed_seconds_ + 1e-9 < wait_max_seconds_) {
      return;
    }
    wait_pending_ = false;
    ++stats_.waits_resolved;
    ++stats_.waits_resolved_by_timeout;
    wait_saw_playback_ = false;
    wait_elapsed_seconds_ = 0.0;
    wait_max_seconds_ = kDefaultWaitMaxSeconds;
    if (resume_external_) {
      const std::function<void()> callback = resume_external_;
      callback();
    }
    return;
  }
  wait_pending_ = false;
  ++stats_.waits_resolved;
  if (wait_saw_playback_) {
    ++stats_.waits_resolved_after_playback;
  } else {
    ++stats_.waits_resolved_immediately;
  }
  wait_saw_playback_ = false;
  wait_elapsed_seconds_ = 0.0;
  wait_max_seconds_ = kDefaultWaitMaxSeconds;
  if (resume_external_) {
    // The callback may synchronously resume the VM, which can emit further
    // movie commands (including a new wait). It is copied first so the
    // callback object stays valid across re-entrant on_* calls.
    const std::function<void()> callback = resume_external_;
    callback();
  }
}

}  // namespace dg::ps4app
