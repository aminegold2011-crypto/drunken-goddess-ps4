// r19 Fam render bridge (clean-room): x09 flipbook descriptors -> d04 renderer
// draw commands, plus fullscreen video texture layers for character media and
// cut-in movies.
//
// The bridge sits on top of the existing dg::render::Renderer interface and
// never touches platform APIs. It owns:
//   * one alpha-blended, nearest-filtered, clamp-wrapped triangle-list
//     pipeline created through Renderer::createPipeline();
//   * a texture cache per x09 atlas page path (raw RGBA8 pages loaded lazily
//     through an injected FamAtlasPageProvider);
//   * deterministic FamDrawCommand records of every layer it submits.
//
// Coordinate mapping (reconstruction documented in reports/tasks/r19.md):
// each descriptor canvas is fit into the renderer viewport with a uniform
// contain scale and centred; content_rect is mapped through the same transform
// and the x09 cell rect selects the UV sub-rectangle inside the atlas page.
// Draw order is fixed by FamDrawLayer: character back, character front (or
// character media), sequence cut-in flipbook, fullscreen movie.
//
// Known renderer gaps (recorded per command, not silently dropped):
//   * d04 has no depth buffer, alpha test or chroma-key stage; depth_test /
//     alpha_test render hints and the fullscreen movie chroma_key flag are
//     traced but every layer is alpha-blended in the fixed order above;
//   * fullscreen movie chroma keying and x08 3D GLB rendering are not
//     implemented (x08 model notes state the current runtime is 2D-only).
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/fam_asset_catalog.h"
#include "render/renderer.h"

namespace dg::gameplay::fam::integration {

enum class FamDrawLayer : std::uint8_t {
  CharacterBack = 0,
  CharacterFront = 1,
  CharacterMedia = 2,
  SequenceCutIn = 3,
  FullscreenMovie = 4,
};

const char* to_string(FamDrawLayer layer) noexcept;

struct FamLoadedAtlasPage {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  std::vector<std::uint8_t> rgba;  // raw RGBA8, width*height*4 bytes

  bool valid() const noexcept {
    return width > 0 && height > 0 &&
           rgba.size() == static_cast<std::size_t>(width) * height * 4;
  }
};

// Loads a page's raw RGBA8 payload. Returns false and fills *error on failure.
using FamAtlasPageProvider = std::function<bool(
    const FamAtlasPage& page, FamLoadedAtlasPage* out, std::string* error)>;

// Production provider for the extracted x09 payload tree: reads
// <payload_root>/<page.path> (e.g. <root>/textures/anim/<slug>/p0). Rejects
// absolute or parent-traversing paths and enforces the exact page byte size.
class FamFileAtlasPageProvider {
 public:
  explicit FamFileAtlasPageProvider(std::string payload_root);
  bool operator()(const FamAtlasPage& page, FamLoadedAtlasPage* out,
                  std::string* error) const;
  const std::string& payload_root() const noexcept { return root_; }

 private:
  std::string root_;
};

struct FamRectF {
  float x = 0.0f;
  float y = 0.0f;
  float width = 0.0f;
  float height = 0.0f;
};

struct FamUvRectF {
  float u0 = 0.0f;
  float v0 = 0.0f;
  float u1 = 1.0f;
  float v1 = 1.0f;
};

// One submitted (or rejected) draw layer. `drawn == false` means the command
// was recorded but Renderer::drawRect was not called or was rejected; `error`
// then carries the reason.
struct FamDrawCommand {
  FamDrawLayer layer = FamDrawLayer::CharacterBack;
  std::string layer_name;
  std::string descriptor_id;  // x09 id, or media/movie asset name
  std::string asset_name;     // x09 asset_name, media source, or movie name
  std::string animation;      // DA name, sequence name or movie name
  std::uint32_t frame_index = kNoFrame;
  std::string page_path;      // logical x09 atlas page path
  dg::render::TextureId texture = dg::render::kInvalidTexture;
  FamRectF dst;               // viewport pixels
  FamUvRectF uv;              // normalized page coordinates
  FamRect source_rect;        // x09 cell rect in page pixels (flipbooks)
  FamRenderHints hints;
  bool chroma_key = false;
  dg::render::PipelineId pipeline = dg::render::kInvalidPipeline;
  bool drawn = false;
  std::string error;
};

class FamRenderBridge {
 public:
  // `renderer` and `catalog` must outlive the bridge. `provider` is copied.
  FamRenderBridge(dg::render::Renderer* renderer,
                  const FamAssetCatalog* catalog,
                  FamAtlasPageProvider provider);
  ~FamRenderBridge();

  FamRenderBridge(const FamRenderBridge&) = delete;
  FamRenderBridge& operator=(const FamRenderBridge&) = delete;

  // Creates the shared draw pipeline. Safe to call again once initialized.
  bool initialize(std::string* error = nullptr);
  bool initialized() const noexcept { return initialized_; }

  // Destroys owned pipeline and cached page textures.
  void clear();

  // Draws one flipbook playback frame (keyframe -> slot -> cell -> atlas
  // page texture). `command_out` receives the recorded command whether the
  // draw succeeded or failed.
  bool draw_flipbook(const FamFlipbookDescriptor& descriptor,
                     std::uint32_t frame_index, std::string_view animation,
                     FamDrawLayer layer, FamDrawCommand* command_out,
                     std::string* error = nullptr);

  // Draws the character media uploader texture across the full viewport.
  bool draw_character_media(std::string_view animation,
                            std::string_view media_name,
                            dg::render::TextureId texture,
                            std::uint32_t media_frame, bool chroma_key,
                            FamDrawCommand* command_out,
                            std::string* error = nullptr);

  // Draws the cut-in movie uploader texture across the full viewport.
  bool draw_fullscreen_movie(std::string_view movie_name,
                             dg::render::TextureId texture,
                             std::uint32_t movie_frame, bool chroma_key,
                             FamDrawCommand* command_out,
                             std::string* error = nullptr);

  std::size_t cached_page_count() const noexcept { return textures_.size(); }
  std::uint64_t page_loads() const noexcept { return page_loads_; }
  std::uint64_t page_cache_hits() const noexcept { return page_cache_hits_; }
  std::uint64_t textures_created() const noexcept { return textures_created_; }
  std::uint64_t draws() const noexcept { return draws_submitted_; }
  std::uint64_t draw_failures() const noexcept { return draw_failures_; }

 private:
  struct CachedPageTexture {
    dg::render::TextureId texture = dg::render::kInvalidTexture;
    std::uint32_t width = 0;
    std::uint32_t height = 0;
  };

  dg::render::TextureId ensure_page_texture(const FamAtlasPage& page,
                                            std::string* error);
  bool submit_video_layer(FamDrawLayer layer, std::string_view animation,
                          std::string_view asset_name,
                          dg::render::TextureId texture,
                          std::uint32_t frame_index, bool chroma_key,
                          FamDrawCommand* command_out, std::string* error);

  dg::render::Renderer* renderer_ = nullptr;
  const FamAssetCatalog* catalog_ = nullptr;
  FamAtlasPageProvider provider_;
  dg::render::PipelineId pipeline_ = dg::render::kInvalidPipeline;
  bool initialized_ = false;
  std::map<std::string, CachedPageTexture> textures_;
  std::uint64_t page_loads_ = 0;
  std::uint64_t page_cache_hits_ = 0;
  std::uint64_t textures_created_ = 0;
  std::uint64_t draws_submitted_ = 0;
  std::uint64_t draw_failures_ = 0;
};

}  // namespace dg::gameplay::fam::integration
