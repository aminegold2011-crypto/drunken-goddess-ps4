// r19 headless Fam runtime host implementation.
#include "gameplay/fam_runtime_host.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "runtime/video_service.h"
#include "video/host_sources.h"
#include "video/video_source.h"

namespace dg::gameplay::fam::integration {
namespace {

namespace fs = std::filesystem;

// Same adapter as g04's internal ResolvedVideoSource: host resolvers return an
// already-open source (openDgfvFileSource), while VideoPlayer::open() calls
// source->open(uri) with the logical media name.
class HostResolvedVideoSource final : public dg::video::VideoSource {
 public:
  explicit HostResolvedVideoSource(
      std::unique_ptr<dg::video::VideoSource> inner)
      : inner_(std::move(inner)) {}

  bool open(const std::string& uri, std::string* error) override {
    if (inner_->isOpen() && inner_->info().valid()) {
      return true;
    }
    return inner_->open(uri, error);
  }
  void close() override { inner_->close(); }
  bool isOpen() const override { return inner_->isOpen(); }
  const dg::video::VideoInfo& info() const override { return inner_->info(); }
  bool readFrame(std::uint32_t frameIndex, std::vector<std::uint8_t>& outRgba,
                 std::string* error) override {
    return inner_->readFrame(frameIndex, outRgba, error);
  }
  const char* backendName() const noexcept override {
    return inner_->backendName();
  }
  bool isHardwareAccelerated() const noexcept override {
    return inner_->isHardwareAccelerated();
  }

 private:
  std::unique_ptr<dg::video::VideoSource> inner_;
};

std::uint64_t fnv1a64(const std::vector<std::uint8_t>& data) noexcept {
  std::uint64_t hash = 14695981039346656037ull;
  for (std::uint8_t byte : data) {
    hash ^= static_cast<std::uint64_t>(byte);
    hash *= 1099511628211ull;
  }
  return hash;
}

std::string hex64(std::uint64_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "%016llx",
                static_cast<unsigned long long>(value));
  return std::string(buffer);
}

std::string fixed(double value, int digits) {
  if (value == 0.0) {
    value = 0.0;  // normalize -0.0
  }
  char buffer[64];
  std::snprintf(buffer, sizeof(buffer), "%.*f", digits, value);
  return std::string(buffer);
}

long long to_ms(double seconds) {
  if (!std::isfinite(seconds)) {
    return 0;
  }
  return static_cast<long long>(std::llround(seconds * 1000.0));
}

std::string frame_text(std::uint32_t frame) {
  return frame == kNoFrame ? std::string("-") : std::to_string(frame);
}

std::string step_text(std::size_t step) {
  return step == kNoStep ? std::string("-") : std::to_string(step);
}

std::string dashed(std::string_view text) {
  return text.empty() ? std::string("-") : std::string(text);
}

std::string sanitize_detail(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (char c : text) {
    if (c == '\n' || c == '\r' || c == '\t') {
      out.push_back(' ');
    } else {
      out.push_back(c);
    }
  }
  return out;
}

std::string join_path(const std::string& root, const std::string& leaf) {
  if (root.empty()) {
    return leaf;
  }
  const char last = root.back();
  if (last == '/' || last == '\\') {
    return root + leaf;
  }
  return root + '/' + leaf;
}

bool path_is_regular_file(const std::string& path) {
  std::error_code ec;
  return fs::is_regular_file(fs::path(path), ec) && !ec;
}

std::string format_event_detail(const char* source, const FamEvent& event) {
  std::ostringstream out;
  out << "source=" << source << " type=" << to_string(event.type)
      << " animation=" << dashed(event.animation)
      << " asset=" << dashed(event.asset)
      << " layer=" << dashed(event.layer) << " frame=" << frame_text(event.frame_index)
      << " loop=" << event.loop_index << " step=" << step_text(event.step_index)
      << " time_ms=" << to_ms(event.time_seconds)
      << " detail=" << sanitize_detail(event.detail);
  return out.str();
}

std::string format_draw_detail(const FamDrawCommand& cmd) {
  std::ostringstream out;
  out << "layer=" << cmd.layer_name
      << " animation=" << dashed(cmd.animation)
      << " asset=" << dashed(cmd.asset_name)
      << " descriptor=" << dashed(cmd.descriptor_id)
      << " frame=" << frame_text(cmd.frame_index)
      << " page=" << dashed(cmd.page_path) << " texture=" << cmd.texture
      << " dst=" << fixed(cmd.dst.x, 2) << "," << fixed(cmd.dst.y, 2) << ","
      << fixed(cmd.dst.width, 2) << "," << fixed(cmd.dst.height, 2)
      << " uv=" << fixed(cmd.uv.u0, 5) << "," << fixed(cmd.uv.v0, 5) << ","
      << fixed(cmd.uv.u1, 5) << "," << fixed(cmd.uv.v1, 5)
      << " chroma=" << (cmd.chroma_key ? 1 : 0) << " hints="
      << (cmd.hints.overlay ? 1 : 0) << (cmd.hints.depth_test ? 1 : 0)
      << (cmd.hints.alpha_test ? 1 : 0)
      << " drawn=" << (cmd.drawn ? 1 : 0);
  if (!cmd.drawn) {
    out << " error=" << sanitize_detail(dashed(cmd.error));
  }
  return out.str();
}

std::string format_ui_detail(const FamUiState& s) {
  std::ostringstream out;
  out << "char=" << dashed(s.character_animation)
      << " backend=" << dashed(s.character_backend)
      << " state=" << dashed(s.character_state)
      << " elapsed_ms=" << to_ms(s.character_elapsed_seconds)
      << " duration_ms=" << to_ms(s.character_duration_seconds)
      << " loop=" << (s.character_looping ? 1 : 0)
      << " frame=" << frame_text(s.character_frame)
      << " back_frame=" << frame_text(s.character_back_frame)
      << " media=" << (s.character_media_active ? 1 : 0)
      << " media_name=" << dashed(s.character_media_name)
      << " media_frame=" << frame_text(s.character_media_frame)
      << " cutin=" << (s.cutin_active ? 1 : 0)
      << " cutin_asset=" << dashed(s.cutin_asset)
      << " cutin_frame=" << frame_text(s.cutin_frame)
      << " movie=" << (s.fullscreen_movie_active ? 1 : 0)
      << " movie_name=" << dashed(s.fullscreen_movie_name)
      << " movie_frame=" << frame_text(s.fullscreen_movie_frame)
      << " movie_chroma=" << (s.fullscreen_movie_chroma_key ? 1 : 0)
      << " sound=" << dashed(s.last_sound_cue)
      << " sound_resolved=" << (s.last_sound_resolved ? 1 : 0)
      << " sound_ms=" << to_ms(s.last_sound_duration_seconds)
      << " seq=" << dashed(s.sequence_name) << " seq_state=" << dashed(s.sequence_state)
      << " seq_step=" << step_text(s.sequence_step)
      << " chooser=" << dashed(s.chooser_phase) << ":" << s.chooser_row
      << ":fallback=" << (s.chooser_fallback ? 1 : 0) << ":"
      << dashed(s.chooser_animation);
  return out.str();
}

}  // namespace

// ---------------------------------------------------------------------------
// Construction / lifecycle
// ---------------------------------------------------------------------------

FamRuntimeHost::FamRuntimeHost(const FamAssetCatalog* catalog,
                               FamRuntimeHostConfig config)
    : catalog_(catalog), config_(std::move(config)) {}

FamRuntimeHost::~FamRuntimeHost() { shutdown(); }

bool FamRuntimeHost::initialize(std::string* error) {
  const auto fail = [this, error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    shutdown();
    return false;
  };
  if (initialized_) {
    return true;
  }
  if (catalog_ == nullptr || !catalog_->loaded()) {
    return fail("FamAssetCatalog is null or not loaded");
  }
  if (config_.renderer == nullptr) {
    return fail("FamRuntimeHostConfig.renderer is null");
  }
  dg::render::Renderer* renderer = config_.renderer;
  if (!renderer->isInitialized()) {
    return fail("renderer is not initialized");
  }
  if (config_.viewport_width != 0 || config_.viewport_height != 0) {
    const std::uint32_t width =
        config_.viewport_width != 0 ? config_.viewport_width : renderer->width();
    const std::uint32_t height = config_.viewport_height != 0
                                     ? config_.viewport_height
                                     : renderer->height();
    if (width != renderer->width() || height != renderer->height()) {
      std::string resize_error;
      if (!renderer->resize(width, height, &resize_error)) {
        return fail("renderer resize to " + std::to_string(width) + "x" +
                    std::to_string(height) + " failed: " + resize_error);
      }
    }
  }

  FamAtlasPageProvider page_provider = config_.atlas_provider;
  if (!page_provider) {
    if (config_.atlas_payload_root.empty()) {
      return fail(
          "atlas_provider or atlas_payload_root is required to load x09 atlas "
          "pages");
    }
    page_provider = FamFileAtlasPageProvider(config_.atlas_payload_root);
  }
  if (!config_.media_resolver && config_.media_root.empty() &&
      config_.prepared_movies_root.empty()) {
    return fail(
        "media_resolver, media_root or prepared_movies_root is required to "
        "open Fam media");
  }

  bridge_ = std::make_unique<FamRenderBridge>(renderer, catalog_,
                                              std::move(page_provider));
  std::string bridge_error;
  if (!bridge_->initialize(&bridge_error)) {
    return fail(bridge_error);
  }
  character_uploader_ = std::make_unique<dg::avsync::RendererVideoUploader>(renderer);
  movie_uploader_ = std::make_unique<dg::avsync::RendererVideoUploader>(renderer);

  FamMediaSourceResolver resolver;
  if (config_.media_resolver) {
    resolver = config_.media_resolver;
  } else {
    resolver = [this](const FamMediaSource& media,
                      std::string* resolve_error)
        -> std::unique_ptr<dg::video::VideoSource> {
      std::string method;
      return resolve_media_source(media, resolve_error, &method);
    };
  }

  FamCharacterConfig character_config;
  character_config.media_resolver = resolver;
  character_config.video_uploader = character_uploader_.get();
  character_config.media_stall_timeout_seconds = 0.5;
  character_ = std::make_unique<FamCharacterRuntime>(catalog_->fam(), character_config);
  character_->set_event_listener(
      [this](const FamEvent& event) { on_character_event(event); });

  sequence_ = std::make_unique<FamSequencePlayer>(&catalog_->fam());
  sequence_->set_character(character_.get());
  sequence_->set_event_listener(
      [this](const FamEvent& event) { on_sequence_event(event); });

  initialized_ = true;
  refresh_ui_state();
  return true;
}

void FamRuntimeHost::shutdown() {
  if (movie_player_ || movie_state_.active || movie_state_.ended) {
    close_fullscreen_movie("shutdown");
  }
  movie_player_.reset();
  sequence_.reset();
  character_.reset();  // closes its video -> character uploader releases texture
  if (character_uploader_) {
    character_uploader_->releaseTexture();
    character_uploader_.reset();
  }
  if (movie_uploader_) {
    movie_uploader_->releaseTexture();
    movie_uploader_.reset();
  }
  if (bridge_) {
    bridge_->clear();
    bridge_.reset();
  }
  initialized_ = false;
  ui_state_ = FamUiState{};
}

void FamRuntimeHost::set_ui_listener(
    std::function<void(const FamUiState&)> listener) {
  ui_listener_ = std::move(listener);
}

void FamRuntimeHost::set_capture_frame_hash(bool enabled) noexcept {
  config_.capture_frame_hash = enabled;
}

// ---------------------------------------------------------------------------
// Trace helpers
// ---------------------------------------------------------------------------

void FamRuntimeHost::append_trace(std::string kind, std::string detail) {
  FamTraceEntry entry;
  entry.sequence_no = trace_.size() + 1;
  entry.tick = tick_index_;
  entry.kind = std::move(kind);
  entry.detail = std::move(detail);
  trace_.push_back(std::move(entry));
  next_trace_seq_ = trace_.size();
}

void FamRuntimeHost::insert_trace(std::size_t index, std::string kind,
                                  std::string detail) {
  FamTraceEntry entry;
  entry.tick = tick_index_;
  entry.kind = std::move(kind);
  entry.detail = std::move(detail);
  if (index > trace_.size()) {
    index = trace_.size();
  }
  trace_.insert(trace_.begin() + static_cast<std::ptrdiff_t>(index),
                std::move(entry));
  for (std::size_t i = 0; i < trace_.size(); ++i) {
    trace_[i].sequence_no = i + 1;
  }
  next_trace_seq_ = trace_.size();
}

std::string FamRuntimeHost::trace_text() const {
  std::string out;
  for (const FamTraceEntry& entry : trace_) {
    out += "#" + std::to_string(entry.sequence_no);
    out += " tick=" + std::to_string(entry.tick);
    out += " kind=" + entry.kind;
    out += " " + entry.detail;
    out += "\n";
  }
  return out;
}

void FamRuntimeHost::clear_trace() {
  trace_.clear();
  next_trace_seq_ = 0;
}

std::size_t FamRuntimeHost::trace_count(std::string_view kind) const noexcept {
  std::size_t count = 0;
  for (const FamTraceEntry& entry : trace_) {
    if (entry.kind == kind) {
      ++count;
    }
  }
  return count;
}

const FamTraceEntry* FamRuntimeHost::last_trace_of_kind(
    std::string_view kind) const noexcept {
  for (auto it = trace_.rbegin(); it != trace_.rend(); ++it) {
    if (it->kind == kind) {
      return &*it;
    }
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Media resolution
// ---------------------------------------------------------------------------

std::unique_ptr<dg::video::VideoSource> FamRuntimeHost::resolve_media_source(
    const FamMediaSource& media, std::string* error, std::string* method_out) {
  const auto set_method = [method_out](const char* method) {
    if (method_out != nullptr) {
      *method_out = method;
    }
  };
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return std::unique_ptr<dg::video::VideoSource>();
  };
  set_method("none");
  if (config_.media_resolver) {
    set_method("custom_resolver");
    std::string resolver_error;
    auto source = config_.media_resolver(media, &resolver_error);
    if (!source) {
      return fail("media_resolver failed for '" + media.name + "': " +
                  (resolver_error.empty() ? "returned null" : resolver_error));
    }
    return source;
  }

  std::string last_error;
  if (!config_.media_root.empty()) {
    const std::string leaves[2] = {
        media.mp4_filename.empty() ? media.name : media.mp4_filename,
        media.name};
    for (int i = 0; i < 2; ++i) {
      if (i == 1 && leaves[1] == leaves[0]) {
        break;
      }
      const std::string candidate = join_path(config_.media_root, leaves[i]);
      if (!path_is_regular_file(candidate)) {
        continue;
      }
      std::string open_error;
      auto source = dg::video::openDgfvFileSource(candidate, &open_error);
      if (source) {
        set_method("media_root");
        return source;
      }
      last_error = "DGFV open failed for '" + leaves[i] + "': " +
                   (open_error.empty() ? std::string("unknown error")
                                       : open_error);
    }
  }

  if (!config_.prepared_movies_root.empty()) {
    const FamMediaJoin* join = catalog_->find_media(media.name);
    const dg::runtime::PreparedMovieInfo* movie =
        join != nullptr ? catalog_->prepared_movie_for(*join) : nullptr;
    if (movie != nullptr) {
      dg::runtime::VideoPathConfig path_config;
      path_config.app0Root = config_.prepared_movies_root;
      const dg::runtime::ResolvedMoviePath resolved =
          dg::runtime::resolvePreparedMoviePath(*movie, path_config);
      if (resolved.ok && resolved.exists) {
        std::string open_error;
        auto source = dg::video::openDgfvFileSource(resolved.filesystemPath,
                                                    &open_error);
        if (source) {
          set_method("prepared_movie");
          return source;
        }
        last_error = "DGFV open failed for prepared movie '" +
                     movie->outputRelpath + "': " +
                     (open_error.empty() ? std::string("unknown error")
                                         : open_error);
      } else {
        last_error = "prepared movie '" + movie->outputRelpath +
                     "' not found under prepared_movies_root";
      }
    }
  }

  std::string message = "no payload for media '" + media.name + "' (" +
                        media.mp4_filename + ")";
  if (!last_error.empty()) {
    message += ": " + last_error;
  }
  return fail(message);
}

// ---------------------------------------------------------------------------
// Event listeners
// ---------------------------------------------------------------------------

void FamRuntimeHost::on_character_event(const FamEvent& event) {
  events_this_tick_.push_back(event);
  append_trace("Event", format_event_detail("character", event));
}

void FamRuntimeHost::on_sequence_event(const FamEvent& event) {
  events_this_tick_.push_back(event);
  if (event.type == FamEventType::SoundRequested) {
    handle_sound_requested(event);
    return;
  }
  append_trace("Event", format_event_detail("sequence", event));
  if (event.type == FamEventType::FullscreenMovieRequested) {
    start_fullscreen_movie(event);
  }
}

void FamRuntimeHost::handle_sound_requested(const FamEvent& event) {
  FamSoundRequest sound;
  sound.cue = event.asset;
  sound.step_label = event.detail;
  sound.sequence_name = event.animation;
  sound.tick = tick_index_;
  if (const FamAudioCue* cue = catalog_->find_audio_cue(sound.cue)) {
    sound.resolved = true;
    sound.duration_seconds = cue->duration_seconds;
    sound.channels = cue->channels;
    sound.sample_rate = cue->sample_rate;
    sound.looping = cue->looping;
    sound.stream_format = cue->stream_format;
    sound.stream_data_bytes = cue->stream_data_bytes;
  }
  last_sound_ = sound;
  std::ostringstream out;
  out << "cue=" << dashed(sound.cue)
      << " resolved=" << (sound.resolved ? 1 : 0)
      << " duration_ms=" << to_ms(sound.duration_seconds)
      << " channels=" << sound.channels
      << " sample_rate=" << sound.sample_rate
      << " format=" << dashed(sound.stream_format)
      << " data_bytes=" << sound.stream_data_bytes
      << " looping=" << (sound.looping ? 1 : 0)
      << " step=" << dashed(sound.step_label)
      << " sequence=" << dashed(sound.sequence_name)
      << " time_ms=" << to_ms(event.time_seconds);
  append_trace("Sound", out.str());
}

void FamRuntimeHost::start_fullscreen_movie(const FamEvent& event) {
  const std::string movie_name = event.asset;
  const bool chroma_key =
      event.detail.find("chroma_key=1") != std::string::npos;
  const std::uint64_t previous_opens = movie_state_.opens;
  const std::uint64_t previous_completed = movie_state_.completed;
  if (movie_state_.active || movie_state_.ended) {
    close_fullscreen_movie("replaced");
  }
  const auto fail_open = [this, &movie_name, chroma_key, previous_opens,
                          previous_completed](const std::string& method,
                                              const std::string& message,
                                              const std::string& relpath,
                                              std::uint32_t prepared_index) {
    movie_state_ = FamMovieState{};
    movie_state_.opens = previous_opens;
    movie_state_.completed = previous_completed;
    movie_state_.name = movie_name;
    movie_state_.media_source = movie_name;
    movie_state_.prepared_relpath = relpath;
    movie_state_.prepared_index = prepared_index;
    movie_state_.resolution_method = method;
    movie_state_.chroma_key = chroma_key;
    movie_state_.last_error = message;
    std::ostringstream out;
    out << "name=" << movie_name << " method=" << dashed(method)
        << " error=" << sanitize_detail(dashed(message));
    append_trace("MovieOpenFailed", out.str());
  };

  const FamMediaSource* media = catalog_->fam().find_media_source(movie_name);
  if (media == nullptr) {
    fail_open("none", "unknown media source '" + movie_name + "'", "-", 0);
    return;
  }
  const FamMediaJoin* join = catalog_->find_media(movie_name);
  const std::string relpath = join != nullptr ? join->output_relpath : std::string("-");
  const std::uint32_t prepared_index = join != nullptr ? join->prepared_index : 0;

  std::string method = "none";
  std::string resolve_error;
  auto source = resolve_media_source(*media, &resolve_error, &method);
  if (!source) {
    fail_open(method, resolve_error, relpath, prepared_index);
    return;
  }

  auto player = std::make_unique<dg::video::VideoPlayer>();
  dg::video::PlaybackOptions options;
  options.loopCount = 0;
  options.playbackRate = 1.0;
  options.autoplay = false;
  std::string open_error;
  if (!player->open(
          std::make_unique<HostResolvedVideoSource>(std::move(source)),
          media->name, options, movie_uploader_.get(), nullptr, &open_error)) {
    fail_open(method, "video open failed: " + open_error, relpath,
              prepared_index);
    return;
  }

  movie_player_ = std::move(player);
  const dg::video::VideoInfo& info = movie_player_->info();
  movie_state_ = FamMovieState{};
  movie_state_.active = true;
  movie_state_.name = movie_name;
  movie_state_.media_source = media->name;
  movie_state_.prepared_relpath = relpath;
  movie_state_.prepared_index = prepared_index;
  movie_state_.resolution_method = method;
  movie_state_.chroma_key = chroma_key;
  movie_state_.width = info.width;
  movie_state_.height = info.height;
  movie_state_.frame_count = info.frameCount;
  movie_state_.fps = info.fps;
  movie_state_.duration_seconds = info.durationSeconds();
  movie_state_.completed = previous_completed;
  movie_state_.opens = previous_opens + 1;

  std::ostringstream out;
  out << "name=" << movie_name << " media_source=" << dashed(movie_state_.media_source)
      << " method=" << dashed(method) << " relpath=" << relpath
      << " index=" << prepared_index << " width=" << info.width
      << " height=" << info.height << " frames=" << info.frameCount
      << " fps=" << fixed(info.fps, 3)
      << " duration_ms=" << to_ms(info.durationSeconds())
      << " chroma_key=" << (chroma_key ? 1 : 0);
  append_trace("MovieOpen", out.str());

  movie_player_->play();
  apply_movie_update(movie_player_->update(0.0));
}

void FamRuntimeHost::apply_movie_update(const dg::video::UpdateResult& update) {
  if (!movie_state_.active || !movie_player_) {
    return;
  }
  if (update.uploadFailed) {
    const std::string error =
        movie_player_->lastError().empty() ? std::string("movie frame upload failed")
                                           : movie_player_->lastError();
    const std::string name = movie_state_.name;
    movie_state_.last_error = error;
    std::ostringstream out;
    out << "name=" << dashed(name) << " error=" << sanitize_detail(error);
    append_trace("MovieFailed", out.str());
    close_fullscreen_movie("failed");
    return;
  }
  if (update.framePresented) {
    movie_state_.current_frame = update.frameIndex;
    ++movie_state_.frames_presented;
    std::ostringstream out;
    out << "name=" << dashed(movie_state_.name) << " frame=" << update.frameIndex
        << " time_ms=" << to_ms(update.mediaTimeSeconds)
        << " presented=" << movie_state_.frames_presented;
    append_trace("MovieFrame", out.str());
  }
  if (update.ended) {
    movie_state_.ended = true;
    ++movie_state_.completed;
    std::ostringstream out;
    out << "name=" << dashed(movie_state_.name)
        << " frames=" << movie_state_.frame_count
        << " duration_ms=" << to_ms(movie_state_.duration_seconds)
        << " presented=" << movie_state_.frames_presented;
    append_trace("MovieEnded", out.str());
  }
}

void FamRuntimeHost::advance_fullscreen_movie(double dt) {
  if (!movie_state_.active) {
    return;
  }
  if (movie_state_.ended) {
    close_fullscreen_movie("ended");
    return;
  }
  if (!movie_player_) {
    movie_state_.active = false;
    return;
  }
  apply_movie_update(movie_player_->update(dt));
}

void FamRuntimeHost::close_fullscreen_movie(std::string reason) {
  const bool had_movie = movie_state_.active || movie_state_.ended ||
                         movie_player_ != nullptr;
  const std::string name = movie_state_.name;
  if (movie_player_) {
    movie_player_->close();  // calls movie_uploader_->onVideoClosed()
    movie_player_.reset();
  }
  if (movie_uploader_) {
    movie_uploader_->releaseTexture();
  }
  if (had_movie) {
    append_trace("MovieClosed", "name=" + dashed(name) + " reason=" +
                                    dashed(reason));
  }
  movie_state_.active = false;
  movie_state_.ended = false;
  movie_state_.current_frame = kNoFrame;
  if (initialized_) {
    refresh_ui_state();
  }
}

// ---------------------------------------------------------------------------
// Character / sequence control
// ---------------------------------------------------------------------------

FamPlayResult FamRuntimeHost::play(std::string_view animation_name,
                                   const FamPlayRequest& request) {
  FamPlayResult result;
  result.animation = std::string(animation_name);
  if (!initialized_ || !character_) {
    result.error = "FamRuntimeHost is not initialized";
    return result;
  }
  const std::size_t position = trace_.size();
  result = character_->play(animation_name, request);
  std::ostringstream out;
  out << "animation=" << dashed(result.animation)
      << " requested=" << dashed(animation_name)
      << " ok=" << (result.ok ? 1 : 0)
      << " started_new=" << (result.started_new ? 1 : 0)
      << " replayed=" << (result.replayed ? 1 : 0)
      << " interrupted_previous=" << (result.interrupted_previous ? 1 : 0)
      << " reopened_media=" << (result.reopened_media ? 1 : 0)
      << " tag=" << dashed(request.tag)
      << " error=" << sanitize_detail(dashed(result.error));
  insert_trace(position, "Play", out.str());
  refresh_ui_state();
  return result;
}

FamPlayResult FamRuntimeHost::play_chooser(std::string_view phase_key,
                                           std::uint32_t row_index,
                                           const FamPlayRequest& request) {
  FamPlayResult result;
  if (!initialized_ || !character_) {
    result.error = "FamRuntimeHost is not initialized";
    return result;
  }
  const FamChosenAnimation chosen = catalog_->choose(phase_key, row_index);
  chooser_phase_ = chosen.phase_key;
  chooser_row_ = chosen.row_index;
  chooser_fallback_ = chosen.fallback_used;
  chooser_animation_ = chosen.animation;
  {
    std::ostringstream out;
    out << "phase=" << dashed(chosen.phase_key) << " row=" << chosen.row_index
        << " fallback=" << (chosen.fallback_used ? 1 : 0)
        << " animation=" << dashed(chosen.animation)
        << " exists=" << (chosen.animation_exists ? 1 : 0)
        << " backend="
        << (chosen.animation_exists ? to_string(chosen.backend) : "-");
    append_trace("Chooser", out.str());
  }
  const std::size_t position = trace_.size();
  result = character_->play_search(phase_key, row_index, request);
  std::ostringstream out;
  out << "animation=" << dashed(result.animation)
      << " phase=" << dashed(phase_key) << " row=" << row_index
      << " chooser_fallback=" << (chosen.fallback_used ? 1 : 0)
      << " ok=" << (result.ok ? 1 : 0)
      << " started_new=" << (result.started_new ? 1 : 0)
      << " replayed=" << (result.replayed ? 1 : 0)
      << " interrupted_previous=" << (result.interrupted_previous ? 1 : 0)
      << " tag=" << dashed(request.tag)
      << " error=" << sanitize_detail(dashed(result.error));
  insert_trace(position, "Play", out.str());
  refresh_ui_state();
  return result;
}

void FamRuntimeHost::stop_character(std::string reason) {
  if (initialized_ && character_) {
    character_->stop(reason);
    refresh_ui_state();
  }
}

bool FamRuntimeHost::start_trick(const FamTrickCutInRequest& request,
                                 std::string* error) {
  if (!initialized_ || !sequence_) {
    if (error != nullptr) {
      *error = "FamRuntimeHost is not initialized";
    }
    return false;
  }
  FamSequence sequence = build_trick_cutin_sequence(catalog_->fam(), request);
  const std::size_t steps = sequence.steps.size();
  const bool built_valid = sequence.valid;
  const std::string build_error = sequence.error;
  const std::size_t position = trace_.size();
  std::string start_error;
  const bool ok = sequence_->start(std::move(sequence), &start_error);
  std::string final_error = start_error;
  if (!ok && final_error.empty()) {
    final_error = build_error;
  }
  const bool movie_branch =
      request.use_recovered_conditions
          ? fam_trick_cutin_evaluate(request.computed_cutin_category,
                                     request.cutin_condition_op,
                                     request.cutin_condition_rhs)
          : request.cutin_movie_branch;
  std::string trace_key = request.cutin_key;
  if (trace_key.empty() && request.use_recovered_conditions &&
      !movie_branch) {
    trace_key = fam_cutin_key_for_category(request.computed_cutin_category);
  }
  std::ostringstream out;
  out << "cutin=" << dashed(trace_key)
      << " level=" << request.table_level
      << " movie_branch=" << (movie_branch ? 1 : 0)
      << " built=" << (built_valid ? 1 : 0) << " ok=" << (ok ? 1 : 0)
      << " steps=" << steps
      << " error=" << sanitize_detail(dashed(final_error));
  insert_trace(position, "TrickRequest", out.str());
  if (!ok && error != nullptr) {
    *error = final_error;
  }
  refresh_ui_state();
  return ok;
}

bool FamRuntimeHost::start_sequence(FamSequence sequence, std::string* error) {
  if (!initialized_ || !sequence_) {
    if (error != nullptr) {
      *error = "FamRuntimeHost is not initialized";
    }
    return false;
  }
  const std::string name = sequence.name;
  const std::size_t steps = sequence.steps.size();
  const std::size_t position = trace_.size();
  std::string start_error;
  const bool ok = sequence_->start(std::move(sequence), &start_error);
  std::ostringstream out;
  out << "name=" << dashed(name) << " ok=" << (ok ? 1 : 0)
      << " steps=" << steps
      << " error=" << sanitize_detail(dashed(start_error));
  insert_trace(position, "SequenceStart", out.str());
  if (!ok && error != nullptr) {
    *error = start_error;
  }
  refresh_ui_state();
  return ok;
}

bool FamRuntimeHost::cancel_sequence(std::string reason) {
  if (!initialized_ || !sequence_) {
    return false;
  }
  const bool ok = sequence_->cancel(reason);
  refresh_ui_state();
  return ok;
}

// ---------------------------------------------------------------------------
// Fixed-step loop
// ---------------------------------------------------------------------------

bool FamRuntimeHost::tick(double dt) {
  if (!initialized_ || !character_ || !sequence_) {
    return false;
  }
  if (!(dt > 0.0) || !std::isfinite(dt)) {
    dt = 0.0;
  }
  ++tick_index_;
  events_this_tick_.clear();
  character_->tick(dt);
  sequence_->tick(dt);
  advance_fullscreen_movie(dt);
  refresh_ui_state();
  append_trace("UiState", format_ui_detail(ui_state_));
  if (ui_listener_) {
    ui_listener_(ui_state_);
  }
  return true;
}

bool FamRuntimeHost::render_frame(std::string* error) {
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (!initialized_ || !bridge_ || config_.renderer == nullptr) {
    return fail("FamRuntimeHost is not initialized");
  }
  dg::render::Renderer* renderer = config_.renderer;
  if (!renderer->isInitialized()) {
    return fail("renderer is not initialized");
  }
  if (renderer->inFrame()) {
    return fail("render_frame called while a renderer frame is already open");
  }
  std::string frame_error;
  if (!renderer->beginFrame(dg::render::Color{0, 0, 0, 0}, &frame_error)) {
    std::string message = "beginFrame failed: " + frame_error;
    append_trace("RenderFailed", "stage=beginFrame error=" +
                                      sanitize_detail(dashed(frame_error)));
    return fail(message);
  }
  draw_commands_.clear();
  bool frame_ok = true;
  std::string first_error;

  const auto record = [this, &frame_ok, &first_error](
                          const FamDrawCommand& cmd) {
    draw_commands_.push_back(cmd);
    append_trace("Draw", format_draw_detail(cmd));
    if (!cmd.drawn && frame_ok) {
      frame_ok = false;
      first_error = cmd.error.empty() ? std::string("draw command failed")
                                      : cmd.error;
      append_trace("RenderFailed", "stage=draw layer=" + cmd.layer_name +
                                       " error=" +
                                       sanitize_detail(dashed(cmd.error)));
    }
  };
  const auto missing_descriptor = [this, &record](
                                      FamDrawLayer layer,
                                      std::string_view animation,
                                      std::string_view flipbook_name,
                                      std::uint32_t frame_index) {
    FamDrawCommand cmd;
    cmd.layer = layer;
    cmd.layer_name = to_string(layer);
    cmd.descriptor_id = std::string(flipbook_name);
    cmd.asset_name = std::string(flipbook_name);
    cmd.animation = std::string(animation);
    cmd.frame_index = frame_index;
    cmd.drawn = false;
    cmd.error = "no x09 flipbook descriptor for '" +
                std::string(flipbook_name) + "'";
    record(cmd);
  };
  const auto draw_flipbook_layer = [this, &record, &missing_descriptor](
                                       std::string_view flipbook_name,
                                       std::uint32_t frame_index,
                                       std::string_view animation,
                                       FamDrawLayer layer) {
    const FamFlipbookDescriptor* descriptor =
        catalog_->descriptor_for_flipbook(flipbook_name);
    if (descriptor == nullptr) {
      missing_descriptor(layer, animation, flipbook_name, frame_index);
      return;
    }
    FamDrawCommand cmd;
    std::string draw_error;
    bridge_->draw_flipbook(*descriptor, frame_index, animation, layer, &cmd,
                           &draw_error);
    record(cmd);
  };

  // 1. Character layers (flipbook back/front or media video layer).
  const FamAnimation* anim = character_->current_animation();
  const FamPlaybackState character_state = character_->state();
  if (anim != nullptr && character_state != FamPlaybackState::Idle &&
      character_state != FamPlaybackState::Failed) {
    if (anim->backend == Backend::Flipbook) {
      if (character_->back_timeline() != nullptr &&
          character_->back_frame() != kNoFrame) {
        draw_flipbook_layer(anim->flipbook.back, character_->back_frame(),
                            anim->name, FamDrawLayer::CharacterBack);
      }
      if (character_->front_timeline() != nullptr &&
          character_->current_frame() != kNoFrame) {
        draw_flipbook_layer(anim->flipbook.front, character_->current_frame(),
                            anim->name, FamDrawLayer::CharacterFront);
      }
    } else if (character_uploader_ && character_uploader_->hasTexture()) {
      FamDrawCommand cmd;
      std::string draw_error;
      bridge_->draw_character_media(
          anim->name, anim->media_source, character_uploader_->textureId(),
          character_->current_media_frame(), false, &cmd, &draw_error);
      record(cmd);
    }
  }

  // 2. Active sequence flipbook (trick cut-in).
  if (sequence_ && sequence_->active_flipbook() != nullptr) {
    const FamFlipbookTimeline* timeline = sequence_->active_flipbook();
    draw_flipbook_layer(timeline->flipbook_name(),
                        sequence_->active_flipbook_frame(),
                        sequence_->sequence() != nullptr
                            ? sequence_->sequence()->name
                            : std::string("sequence"),
                        FamDrawLayer::SequenceCutIn);
  }

  // 3. Fullscreen movie layer (fire-and-forget, independent of sequence).
  if (movie_state_.active && movie_uploader_ &&
      movie_uploader_->hasTexture()) {
    FamDrawCommand cmd;
    std::string draw_error;
    bridge_->draw_fullscreen_movie(movie_state_.name,
                                   movie_uploader_->textureId(),
                                   movie_state_.current_frame,
                                   movie_state_.chroma_key, &cmd, &draw_error);
    record(cmd);
  }

  std::string end_error;
  if (!renderer->endFrame(&end_error)) {
    if (frame_ok) {
      frame_ok = false;
      first_error = "endFrame failed: " + end_error;
    }
    append_trace("RenderFailed",
                 "stage=endFrame error=" +
                     sanitize_detail(dashed(end_error)));
  }
  if (!frame_ok) {
    return fail(first_error);
  }

  if (config_.capture_frame_hash) {
    std::vector<std::uint8_t> capture;
    std::string capture_error;
    if (!renderer->captureFrame(capture, &capture_error)) {
      append_trace("RenderFailed",
                   "stage=captureFrame error=" +
                       sanitize_detail(dashed(capture_error)));
      return fail("captureFrame failed: " + capture_error);
    }
    last_frame_capture_ = std::move(capture);
    last_frame_hash_ = fnv1a64(last_frame_capture_);
    ++frames_rendered_;
    std::ostringstream out;
    out << "hash=" << hex64(last_frame_hash_)
        << " bytes=" << last_frame_capture_.size()
        << " draws=" << draw_commands_.size();
    append_trace("Frame", out.str());
  } else {
    ++frames_rendered_;
  }
  return true;
}

bool FamRuntimeHost::step(double dt, std::string* error) {
  if (!tick(dt)) {
    if (error != nullptr) {
      *error = "FamRuntimeHost is not initialized";
    }
    return false;
  }
  return render_frame(error);
}

// ---------------------------------------------------------------------------
// UI state
// ---------------------------------------------------------------------------

void FamRuntimeHost::refresh_ui_state() {
  FamUiState state;
  state.last_sound_cue = last_sound_.cue;
  state.last_sound_resolved = last_sound_.resolved;
  state.last_sound_duration_seconds = last_sound_.duration_seconds;
  state.chooser_phase = chooser_phase_;
  state.chooser_row = chooser_row_;
  state.chooser_fallback = chooser_fallback_;
  state.chooser_animation = chooser_animation_;

  if (character_) {
    const FamAnimation* anim = character_->current_animation();
    if (anim != nullptr) {
      state.character_animation = anim->name;
      state.character_backend = to_string(anim->backend);
    }
    state.character_state = to_string(character_->state());
    state.character_elapsed_seconds = character_->elapsed_seconds();
    state.character_duration_seconds = character_->duration_seconds();
    state.character_looping = character_->loop_enabled();
    state.character_frame = character_->current_frame();
    state.character_back_frame = character_->back_frame();
    if (anim != nullptr && anim->backend == Backend::Media &&
        character_uploader_ && character_uploader_->hasTexture() &&
        character_->state() != FamPlaybackState::Idle &&
        character_->state() != FamPlaybackState::Failed) {
      state.character_media_active = true;
      state.character_media_name = anim->media_source;
      state.character_media_frame = character_->current_media_frame();
    }
  }
  if (sequence_) {
    if (sequence_->has_sequence() && sequence_->sequence() != nullptr) {
      state.sequence_name = sequence_->sequence()->name;
      state.sequence_step = sequence_->current_step_index();
    }
    state.sequence_state = to_string(sequence_->state());
    if (sequence_->active_flipbook() != nullptr) {
      state.cutin_active = true;
      state.cutin_asset = sequence_->active_flipbook()->flipbook_name();
      state.cutin_frame = sequence_->active_flipbook_frame();
    }
  }
  state.fullscreen_movie_active = movie_state_.active;
  state.fullscreen_movie_name = movie_state_.name;
  state.fullscreen_movie_frame = movie_state_.current_frame;
  state.fullscreen_movie_chroma_key = movie_state_.chroma_key;
  ui_state_ = std::move(state);
}

}  // namespace dg::gameplay::fam::integration
