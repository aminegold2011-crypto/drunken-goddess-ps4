// r19 Fam integration asset catalog (manifest-driven over extracted data).
//
// Joins the compiled manifests produced by the upstream kits into one
// validated, read-only catalog consumed by the headless Fam runtime host:
//   * g04  analysis/gameplay/fam_runtime_manifest.json  (FamManifest)
//   * x09  analysis/flipbooks/flipbook_manifest.json    (74 PaperFlipbook
//          descriptors with atlas page/frame/keyframe geometry)
//   * x10  analysis/video/prepared_movies_manifest.json (85 prepared movies,
//          54 Fam entries) through dg::runtime::loadPreparedMovieManifest +
//          MovieCatalog
//   * x08  analysis/models/model_fragment.json          (354 model fragment
//          entries; material references and raw GLB staging notes)
//   * x05  data/gameplay/audio_metadata.json            (optional; 890 sound
//          wave cues used to enrich trick SoundRequested trace entries)
//
// Every join is validated at load time (counts, fps, frame counts, durations,
// references, material names, prepared movie metadata). Structural mismatches
// fail load() with a descriptive error instead of silently producing a
// half-valid catalog.
//
// No game payload bytes are read here: the catalog only parses committed JSON
// manifests. Atlas pages, DGFV clips and movie payloads are supplied to the
// renderer/runtime layers at run time.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/fam_runtime.h"
#include "runtime/video_service.h"

namespace dg::gameplay::fam::integration {

// Exact rational used by x09 for fps and duration_seconds.
struct FamRational {
  std::uint32_t num = 0;
  std::uint32_t den = 1;
  double value() const noexcept {
    return den == 0 ? 0.0 : static_cast<double>(num) / static_cast<double>(den);
  }
};

struct FamRect {
  std::uint32_t x = 0;
  std::uint32_t y = 0;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
};

struct FamRenderHints {
  bool overlay = false;
  bool depth_test = false;
  bool alpha_test = false;
};

struct FamAtlasPage {
  std::uint32_t page = 0;
  std::string path;  // logical payload path, e.g. textures/anim/<slug>/p0
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint32_t columns = 0;
  std::uint32_t rows = 0;
  std::uint32_t slots = 0;
  std::uint64_t bytes = 0;
  std::string sha256;
  std::string codec;
};

struct FamAtlasFrame {
  std::uint32_t slot = 0;
  std::string sprite;
  std::uint32_t page = 0;
  FamRect rect;  // cell rect in page pixels
  std::string pixel_sha256;
  std::string canvas_sha256;
};

struct FamKeyframe {
  std::uint32_t slot = 0;
  std::string pixel_sha256;
};

struct FamFlipbookBinding {
  std::string asset_name;  // DA_FamAnim_*
  std::string side;        // front | back
  bool looping = false;
  bool keep_loaded = false;
};

// One x09 PaperFlipbook descriptor. `frames` is indexed by slot
// (frames[slot].slot == slot); `keyframes` preserves playback order.
struct FamFlipbookDescriptor {
  std::string schema;
  std::string id;
  std::string asset_path;
  std::string asset_name;
  std::string group;
  std::string category;
  std::uint32_t canvas_width = 0;
  std::uint32_t canvas_height = 0;
  FamRect content_rect;
  std::string pixel_format;
  bool srgb = false;
  FamRational fps{0, 1};
  std::uint32_t frame_count = 0;
  std::uint32_t duration_ms = 0;
  FamRational duration_seconds{0, 1};
  bool loop = false;
  std::string loop_source;
  bool has_default_material = false;
  std::string default_material;
  std::string default_material_entry_path;  // x08 data/models/materials/<lower>
  FamRenderHints render_hints;
  std::vector<FamAtlasPage> pages;
  std::vector<FamAtlasFrame> frames;  // indexed by slot
  std::vector<FamKeyframe> keyframes;  // playback order, size == frame_count
  std::vector<FamFlipbookBinding> fam_bindings;

  double fps_value() const noexcept { return fps.value(); }
  double duration_value() const noexcept { return duration_seconds.value(); }
  const FamAtlasPage* find_page(std::uint32_t page_index) const noexcept;
  const FamAtlasFrame* find_frame(std::uint32_t slot) const noexcept;
  // Playback frame -> keyframe slot -> frame cells. Returns nullptr when the
  // frame index is out of range or the descriptor tables are inconsistent.
  const FamAtlasFrame* frame_for_playback(
      std::uint32_t frame_index,
      const FamAtlasPage** page_out = nullptr) const noexcept;
};

// Validated join between a g04 media source and its x10 prepared movie.
struct FamMediaJoin {
  std::string media_name;                // g04 source name (== DA asset name)
  std::string mp4_filename;              // e.g. T_FAM_RULE_CUTIN.mp4
  std::string file_path;                 // g04 ./Bacchus/Movie/Fam/...
  std::string source_relpath;            // x10 source pak relpath
  std::string output_relpath;            // x10 movies/movie_XX.mp4
  std::string app0_path;                 // x10 /app0/movies/movie_XX.mp4
  std::string prepared_action;           // copy | remux_faststart | transcode
  std::string logical_id;                // x10 logical UE package id
  std::uint32_t prepared_index = 0;
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::uint32_t frame_count = 0;
  double fps = 0.0;
  double duration_seconds = 0.0;
  std::string input_sha256;
  std::uint64_t input_bytes = 0;
  std::string output_sha256;
  std::uint64_t output_bytes = 0;
  std::uint32_t output_width = 0;
  std::uint32_t output_height = 0;
};

struct FamModelEntry {
  std::string path;
  std::string source;
  std::string type;    // data | raw
  std::string format;  // json | glb
  std::string sha256;
  std::uint64_t raw_size = 0;
  std::string dataset;
  std::string schema;
  std::string encoding;
};

struct FamAudioCue {
  std::string id;
  std::string name;
  std::string asset;
  std::string audio_category;
  std::string class_name;
  double duration_seconds = 0.0;
  std::uint32_t channels = 0;
  std::uint32_t sample_rate = 0;
  bool looping = false;
  bool has_stream = false;
  std::string stream_format;
  std::uint64_t stream_data_bytes = 0;
};

struct FamCatalogPaths {
  std::string fam_manifest;
  std::string flipbook_manifest;
  std::string prepared_movies_manifest;
  std::string model_fragment;
  // Optional; empty disables audio cue metadata enrichment.
  std::string audio_metadata;
};

struct FamCatalogSummary {
  std::size_t animations = 0;
  std::size_t media_animations = 0;
  std::size_t flipbook_animations = 0;
  std::size_t g04_flipbooks = 0;
  std::size_t flipbook_descriptors = 0;
  std::size_t flipbook_joins_matched = 0;
  std::size_t flipbook_bindings_matched = 0;
  std::size_t total_flipbook_pages = 0;
  std::size_t multi_page_flipbooks = 0;
  std::size_t resolved_flipbook_materials = 0;
  std::size_t flipbook_materials_unset = 0;
  std::size_t media_sources = 0;
  std::size_t media_joins_matched = 0;
  std::size_t prepared_movies = 0;
  std::size_t prepared_fam_movies = 0;
  std::size_t chooser_phases = 0;
  std::size_t chooser_rows = 0;
  std::size_t trick_cutins = 0;
  std::size_t trick_skill_items = 0;
  std::size_t trick_audio_cues_resolved = 0;
  std::size_t model_entries = 0;
  std::size_t model_data_entries = 0;
  std::size_t model_raw_entries = 0;
  std::size_t model_materials = 0;
  std::size_t fam_model_materials = 0;
  std::size_t audio_cues = 0;
  std::size_t audio_unique_names = 0;
};

// Result of mapping a chooser phase + row to an animation DataAsset.
struct FamChosenAnimation {
  std::string phase_key;
  std::uint32_t row_index = 0;
  std::string animation;
  bool fallback_used = false;
  bool animation_exists = false;
  Backend backend = Backend::Media;
  std::string media_source;
  std::string flipbook_front;
  std::string flipbook_back;
};

class FamAssetCatalog {
 public:
  FamAssetCatalog() = default;

  // Loads and validates all manifests. Returns false and fills *error on any
  // I/O, JSON, schema or cross-manifest join failure; `*out` is only replaced
  // on success.
  static bool load(const FamCatalogPaths& paths, FamAssetCatalog* out,
                   std::string* error = nullptr);

  bool loaded() const noexcept { return loaded_; }
  const FamCatalogPaths& paths() const noexcept { return paths_; }

  const FamManifest& fam() const noexcept { return fam_; }
  const std::vector<FamFlipbookDescriptor>& flipbooks() const noexcept {
    return flipbooks_;
  }
  const FamFlipbookDescriptor* find_flipbook(
      std::string_view asset_name) const noexcept;
  // Resolves a g04 manifest flipbook name (e.g. PF_FAM_TRICK_TYPE-BOTTLE) to
  // the x09 descriptor with the same asset_name.
  const FamFlipbookDescriptor* descriptor_for_flipbook(
      std::string_view flipbook_name) const noexcept;

  const dg::runtime::MovieCatalog& movies() const noexcept { return movies_; }
  const std::vector<FamMediaJoin>& media_joins() const noexcept {
    return media_joins_;
  }
  const FamMediaJoin* find_media(std::string_view media_name) const noexcept;
  const dg::runtime::PreparedMovieInfo* prepared_movie_for(
      const FamMediaJoin& join) const noexcept;

  const std::vector<FamModelEntry>& models() const noexcept { return models_; }
  const FamModelEntry* find_model(std::string_view path) const noexcept;
  bool has_model_material(std::string_view material_name) const noexcept;
  // Returns the x08 entry path (data/models/materials/<lower>) or empty.
  std::string model_material_path(std::string_view material_name) const;
  const std::string& model_notes() const noexcept { return model_notes_; }

  const std::vector<FamAudioCue>& audio_cues() const noexcept {
    return audio_cues_;
  }
  const FamAudioCue* find_audio_cue(std::string_view name) const noexcept;

  const FamCatalogSummary& summary() const noexcept { return summary_; }
  const std::vector<std::string>& issues() const noexcept { return issues_; }

  // Chooser table lookup (mirrors FamManifest::chooser, enriched with backend
  // metadata for the chosen animation). Unknown phase or row resolves to the
  // manifest fallback (DA_FamAnim_Idle_A_00) with fallback_used == true.
  FamChosenAnimation choose(std::string_view phase_key,
                            std::uint32_t row_index) const;

 private:
  bool loaded_ = false;
  FamCatalogPaths paths_;
  FamManifest fam_;
  std::vector<FamFlipbookDescriptor> flipbooks_;
  std::map<std::string, std::size_t> flipbook_by_name_;
  dg::runtime::MovieCatalog movies_;
  std::vector<FamMediaJoin> media_joins_;
  std::map<std::string, std::size_t> media_by_name_;
  std::vector<FamModelEntry> models_;
  std::map<std::string, std::size_t> model_by_path_;
  std::map<std::string, std::string> material_paths_;
  std::string model_notes_;
  std::vector<FamAudioCue> audio_cues_;
  std::map<std::string, std::vector<std::size_t>> audio_by_name_;
  FamCatalogSummary summary_;
  std::vector<std::string> issues_;
};

}  // namespace dg::gameplay::fam::integration
