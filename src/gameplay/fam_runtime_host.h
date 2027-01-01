// r19 headless Fam runtime host (manifest-driven over recovered Fam data).
//
// Wires the g04 runtime (FamCharacterRuntime + FamSequencePlayer + trick
// cut-in builder) to the d04 renderer through FamRenderBridge, the x10
// prepared-movie metadata and the x05 sound cue metadata, producing a
// deterministic, fixed-step, headless trace of everything that happened:
// chooser decisions, play requests, sequence/cut-in/sound/movie events,
// per-frame draw commands, per-tick UI state and (optionally) framebuffer
// pixel hashes.
//
// Design boundaries:
//   * No platform APIs, threads or wall clock: every frame is an explicit
//     tick(dt) + render_frame() call (or step(dt)).
//   * Renderer is owned by the caller and must outlive the host. Atlas page
//     pixels, DGFV clips and prepared movies are injected through the config
//     (all payloads in tests are synthetic; see tests/test_fam_integration.cpp).
//   * The sequence player never renders; this host maps its active cut-in
//     flipbook and fullscreen movie request onto the render bridge.
//   * Fullscreen movies (T_FAM_RULE_CUTIN) run fire-and-forget on a dedicated
//     VideoPlayer + RendererVideoUploader, independent of character animation
//     and of sequence completion.
//   * Audio is not played: SoundRequested events are enriched with cue
//     metadata from the catalog (resolved flag, duration, channels, rate,
//     format, data bytes, looping) and whether the cue resolved.
//   * The narrow UI hook is FamUiState + set_ui_listener(); no dg::ui screen
//     manager is touched (r13 owns that layer).
//
// Known gaps (documented in reports/tasks/r19.md):
//   * The d04 renderer has no depth buffer, alpha test or chroma-key stage.
//     Flipbook render_hints (overlay/depth_test/alpha_test) and the
//     fullscreen movie chroma_key flag are traced per draw command, but every
//     layer is alpha-blended in the fixed FamDrawLayer order.
//   * x08 GLB meshes are not rendered (the x08 notes state the current
//     runtime is 2D-only); the catalog exposes the staged entries/materials.
//   * Fullscreen movie playback uses the uncompressed DGFV frame-source path
//     only; H.264 decode of prepared movies is the PS4 decoder's job.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "avsync/renderer_video_uploader.h"
#include "gameplay/fam_asset_catalog.h"
#include "gameplay/fam_render_bridge.h"
#include "gameplay/fam_runtime.h"
#include "render/renderer.h"
#include "video/video_player.h"

namespace dg::gameplay::fam::integration {

// Enriched record of the most recent SoundRequested event.
struct FamSoundRequest {
  std::string cue;
  bool resolved = false;  // cue found in the x05 audio metadata catalog
  double duration_seconds = 0.0;
  std::uint32_t channels = 0;
  std::uint32_t sample_rate = 0;
  bool looping = false;
  std::string stream_format;
  std::uint64_t stream_data_bytes = 0;
  std::string step_label;
  std::string sequence_name;
  std::uint64_t tick = 0;
};

// State of the fire-and-forget fullscreen movie layer.
struct FamMovieState {
  bool active = false;   // player open and owned by the host
  bool ended = false;    // playback reached the end; kept for the current tick
  std::string name;      // g04 media source / movie name (T_FAM_RULE_CUTIN)
  std::string media_source;
  std::string prepared_relpath;  // x10 movies/movie_XX.mp4 (if catalog join)
  std::uint32_t prepared_index = 0;
  std::string resolution_method;  // custom_resolver | media_root | prepared_movie
  bool chroma_key = false;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint32_t frame_count = 0;
  double fps = 0.0;
  double duration_seconds = 0.0;
  std::uint32_t current_frame = kNoFrame;
  std::uint64_t frames_presented = 0;
  std::uint64_t opens = 0;
  std::uint64_t completed = 0;
  std::string last_error;
};

// Narrow UI hook: everything a HUD/cut-in overlay would read this tick.
struct FamUiState {
  // Character animation.
  std::string character_animation;
  std::string character_backend;  // media | flipbook | (empty)
  std::string character_state;
  double character_elapsed_seconds = 0.0;
  double character_duration_seconds = 0.0;
  bool character_looping = false;
  std::uint32_t character_frame = kNoFrame;
  std::uint32_t character_back_frame = kNoFrame;
  // Character media video layer.
  bool character_media_active = false;
  std::string character_media_name;
  std::uint32_t character_media_frame = kNoFrame;
  // Sequence / cut-in flipbook.
  std::string sequence_name;
  std::string sequence_state;
  std::size_t sequence_step = kNoStep;
  bool cutin_active = false;
  std::string cutin_asset;
  std::uint32_t cutin_frame = kNoFrame;
  // Fullscreen movie.
  bool fullscreen_movie_active = false;
  std::string fullscreen_movie_name;
  std::uint32_t fullscreen_movie_frame = kNoFrame;
  bool fullscreen_movie_chroma_key = false;
  // Last sound request.
  std::string last_sound_cue;
  bool last_sound_resolved = false;
  double last_sound_duration_seconds = 0.0;
  // Last chooser lookup.
  std::string chooser_phase;
  std::uint32_t chooser_row = 0;
  bool chooser_fallback = false;
  std::string chooser_animation;
};

// One deterministic trace line. Serialized as:
//   #<sequence_no> tick=<tick> kind=<kind> <detail>
struct FamTraceEntry {
  std::uint64_t sequence_no = 0;
  std::uint64_t tick = 0;
  std::string kind;
  std::string detail;
};

struct FamRuntimeHostConfig {
  // Required; must be initialized and outlive the host.
  dg::render::Renderer* renderer = nullptr;
  // When non-zero and different from the renderer size, initialize() resizes
  // the renderer before creating the render bridge. 0 = use renderer size.
  std::uint32_t viewport_width = 0;
  std::uint32_t viewport_height = 0;
  // Directory containing DGFV clips named <mp4_filename> or <media name>.
  std::string media_root;
  // Directory corresponding to /app0 for x10 prepared movies
  // (movies/movie_XX.mp4); resolved through the catalog join + MovieCatalog.
  std::string prepared_movies_root;
  // Root of the extracted x09 atlas payload tree (textures/anim/<slug>/pN).
  std::string atlas_payload_root;
  // Overrides atlas_payload_root when set (tests use synthetic pages).
  FamAtlasPageProvider atlas_provider;
  // Overrides media_root/prepared_movies_root when set.
  FamMediaSourceResolver media_resolver;
  // Captures the framebuffer and records a FNV-1a 64 hash per render_frame.
  bool capture_frame_hash = true;
};

class FamRuntimeHost {
 public:
  // `catalog` must be loaded and outlive the host.
  FamRuntimeHost(const FamAssetCatalog* catalog, FamRuntimeHostConfig config);
  ~FamRuntimeHost();

  FamRuntimeHost(const FamRuntimeHost&) = delete;
  FamRuntimeHost& operator=(const FamRuntimeHost&) = delete;

  // Creates the render bridge pipeline and uploaders, constructs the
  // character runtime and sequence player, and attaches the live event
  // listeners. On failure fills *error and leaves the host uninitialized.
  bool initialize(std::string* error = nullptr);
  bool initialized() const noexcept { return initialized_; }
  // Releases movie/character resources, owned textures and the pipeline.
  void shutdown();
  void set_ui_listener(std::function<void(const FamUiState&)> listener);
  void set_capture_frame_hash(bool enabled) noexcept;

  // --- Character control -------------------------------------------------
  // Plays a Fam animation and records a Play trace entry (the entry is
  // inserted before the runtime events caused by the call).
  FamPlayResult play(std::string_view animation_name,
                     const FamPlayRequest& request = {});
  // Chooser lookup through FamCharacterRuntime::play_search (records Chooser
  // + Play trace entries; state is exposed through ui_state()).
  FamPlayResult play_chooser(std::string_view phase_key,
                             std::uint32_t row_index,
                             const FamPlayRequest& request = {});
  void stop_character(std::string reason = "stopped");

  // --- Sequence control --------------------------------------------------
  // Builds the trick cut-in sequence via build_trick_cutin_sequence() and
  // starts it. Invalid requests record a failed TrickRequest trace and return
  // false without disturbing a running sequence.
  bool start_trick(const FamTrickCutInRequest& request,
                   std::string* error = nullptr);
  bool start_sequence(FamSequence sequence, std::string* error = nullptr);
  bool cancel_sequence(std::string reason = "cancelled");

  // --- Fixed-step loop ---------------------------------------------------
  // Advances character, sequence and fullscreen movie by dt, then refreshes
  // UI state and records one UiState trace entry. Does not render.
  bool tick(double dt = 1.0 / 60.0);
  // Renders one frame: clears transparent, submits layers in FamDrawLayer
  // order through the bridge, ends the frame and optionally captures the
  // framebuffer hash. Records one Draw trace per attempted layer and one
  // Frame trace on success. Returns false when a layer/frame op fails.
  bool render_frame(std::string* error = nullptr);
  // tick(dt) followed by render_frame(error).
  bool step(double dt = 1.0 / 60.0, std::string* error = nullptr);

  // Closes an active fullscreen movie (if any) and records MovieClosed.
  void close_fullscreen_movie(std::string reason = "closed");

  // --- Observation -------------------------------------------------------
  const FamAssetCatalog& catalog() const noexcept { return *catalog_; }
  dg::render::Renderer* renderer() const noexcept { return config_.renderer; }
  FamRenderBridge& bridge() noexcept { return *bridge_; }
  const FamRenderBridge& bridge() const noexcept { return *bridge_; }
  FamCharacterRuntime& character() noexcept { return *character_; }
  const FamCharacterRuntime& character() const noexcept { return *character_; }
  FamSequencePlayer& sequence() noexcept { return *sequence_; }
  const FamSequencePlayer& sequence() const noexcept { return *sequence_; }
  const FamMovieState& movie_state() const noexcept { return movie_state_; }
  const FamSoundRequest& last_sound() const noexcept { return last_sound_; }
  const FamUiState& ui_state() const noexcept { return ui_state_; }
  const std::vector<FamDrawCommand>& draw_commands() const noexcept {
    return draw_commands_;
  }
  const std::vector<FamEvent>& events_this_tick() const noexcept {
    return events_this_tick_;
  }
  std::uint64_t tick_index() const noexcept { return tick_index_; }
  std::uint64_t last_frame_hash() const noexcept { return last_frame_hash_; }
  const std::vector<std::uint8_t>& last_frame_capture() const noexcept {
    return last_frame_capture_;
  }
  std::uint64_t frames_rendered() const noexcept { return frames_rendered_; }

  const std::vector<FamTraceEntry>& trace() const noexcept { return trace_; }
  // Joins all trace entries as "#<seq> tick=<n> kind=<k> <detail>\n".
  std::string trace_text() const;
  void clear_trace();
  std::size_t trace_count(std::string_view kind) const noexcept;
  const FamTraceEntry* last_trace_of_kind(std::string_view kind) const noexcept;

 private:
  void append_trace(std::string kind, std::string detail);
  void insert_trace(std::size_t index, std::string kind, std::string detail);
  void on_character_event(const FamEvent& event);
  void on_sequence_event(const FamEvent& event);
  void handle_sound_requested(const FamEvent& event);
  void start_fullscreen_movie(const FamEvent& event);
  void advance_fullscreen_movie(double dt);
  void apply_movie_update(const dg::video::UpdateResult& update);
  std::unique_ptr<dg::video::VideoSource> resolve_media_source(
      const FamMediaSource& media, std::string* error,
      std::string* method_out);
  void refresh_ui_state();

  const FamAssetCatalog* catalog_ = nullptr;
  FamRuntimeHostConfig config_;
  bool initialized_ = false;

  std::unique_ptr<FamRenderBridge> bridge_;
  std::unique_ptr<dg::avsync::RendererVideoUploader> character_uploader_;
  std::unique_ptr<dg::avsync::RendererVideoUploader> movie_uploader_;
  std::unique_ptr<FamCharacterRuntime> character_;
  std::unique_ptr<FamSequencePlayer> sequence_;

  std::unique_ptr<dg::video::VideoPlayer> movie_player_;
  FamMovieState movie_state_;
  FamSoundRequest last_sound_;

  std::string chooser_phase_;
  std::uint32_t chooser_row_ = 0;
  bool chooser_fallback_ = false;
  std::string chooser_animation_;

  FamUiState ui_state_;
  std::function<void(const FamUiState&)> ui_listener_;

  std::vector<FamEvent> events_this_tick_;
  std::vector<FamDrawCommand> draw_commands_;
  std::vector<FamTraceEntry> trace_;
  std::uint64_t next_trace_seq_ = 0;
  std::uint64_t tick_index_ = 0;
  std::uint64_t frames_rendered_ = 0;
  std::uint64_t last_frame_hash_ = 0;
  std::vector<std::uint8_t> last_frame_capture_;
};

}  // namespace dg::gameplay::fam::integration
