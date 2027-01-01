// r19 Fam render bridge implementation.
#include "gameplay/fam_render_bridge.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <fstream>
#include <string>
#include <utility>

namespace dg::gameplay::fam::integration {

const char* to_string(FamDrawLayer layer) noexcept {
  switch (layer) {
    case FamDrawLayer::CharacterBack:
      return "character_back";
    case FamDrawLayer::CharacterFront:
      return "character_front";
    case FamDrawLayer::CharacterMedia:
      return "character_media";
    case FamDrawLayer::SequenceCutIn:
      return "sequence_cutin";
    case FamDrawLayer::FullscreenMovie:
      return "fullscreen_movie";
  }
  return "unknown";
}

// ---------------------------------------------------------------------------
// FamFileAtlasPageProvider
// ---------------------------------------------------------------------------

FamFileAtlasPageProvider::FamFileAtlasPageProvider(std::string payload_root)
    : root_(std::move(payload_root)) {
  while (!root_.empty() &&
         (root_.back() == '/' || root_.back() == '\\')) {
    root_.pop_back();
  }
}

bool FamFileAtlasPageProvider::operator()(const FamAtlasPage& page,
                                          FamLoadedAtlasPage* out,
                                          std::string* error) const {
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (out == nullptr) {
    return fail("output page buffer is null");
  }
  if (root_.empty()) {
    return fail("atlas payload root is empty");
  }
  if (page.path.empty()) {
    return fail("atlas page path is empty");
  }
  std::string normalized = page.path;
  std::replace(normalized.begin(), normalized.end(), '\\', '/');
  if (normalized.front() == '/' || normalized.back() == '/' ||
      normalized.find(':') != std::string::npos) {
    return fail("atlas page path '" + page.path + "' must be relative");
  }
  for (std::size_t start = 0; start <= normalized.size();) {
    std::size_t slash = normalized.find('/', start);
    if (slash == std::string::npos) {
      slash = normalized.size();
    }
    const std::string component = normalized.substr(start, slash - start);
    if (component.empty() || component == "." || component == "..") {
      return fail("atlas page path '" + page.path + "' is not normalized");
    }
    if (slash == normalized.size()) {
      break;
    }
    start = slash + 1;
  }
  if (page.width == 0 || page.height == 0) {
    return fail("atlas page '" + page.path + "' has zero dimensions");
  }
  const std::uint64_t expected =
      static_cast<std::uint64_t>(page.width) * page.height * 4u;
  if (page.bytes != 0 && page.bytes != expected) {
    return fail("atlas page '" + page.path +
                "' descriptor bytes do not match width*height*4");
  }
  const std::string file = root_ + "/" + normalized;
  std::ifstream in(file, std::ios::binary | std::ios::ate);
  if (!in) {
    return fail("atlas page '" + page.path + "' not found under payload root");
  }
  const std::streamoff file_size = in.tellg();
  if (file_size < 0 || static_cast<std::uint64_t>(file_size) != expected) {
    return fail("atlas page '" + page.path + "' size mismatch");
  }
  in.seekg(0, std::ios::beg);
  std::vector<std::uint8_t> bytes(static_cast<std::size_t>(expected));
  in.read(reinterpret_cast<char*>(bytes.data()),
          static_cast<std::streamsize>(bytes.size()));
  if (!in || in.gcount() != static_cast<std::streamsize>(bytes.size())) {
    return fail("atlas page '" + page.path + "' short read");
  }
  out->width = page.width;
  out->height = page.height;
  out->rgba = std::move(bytes);
  return true;
}

// ---------------------------------------------------------------------------
// FamRenderBridge
// ---------------------------------------------------------------------------

FamRenderBridge::FamRenderBridge(dg::render::Renderer* renderer,
                                 const FamAssetCatalog* catalog,
                                 FamAtlasPageProvider provider)
    : renderer_(renderer), catalog_(catalog), provider_(std::move(provider)) {}

FamRenderBridge::~FamRenderBridge() { clear(); }

bool FamRenderBridge::initialize(std::string* error) {
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (initialized_) {
    return true;
  }
  if (renderer_ == nullptr) {
    return fail("renderer is null");
  }
  if (!renderer_->isInitialized()) {
    return fail("renderer is not initialized");
  }
  if (catalog_ == nullptr || !catalog_->loaded()) {
    return fail("asset catalog is not loaded");
  }
  if (!provider_) {
    return fail("atlas page provider is not configured");
  }
  dg::render::PipelineDesc desc;
  desc.topology = dg::render::PrimitiveTopology::TriangleList;
  desc.blend = dg::render::BlendMode::Alpha;
  desc.filter = dg::render::FilterMode::Nearest;
  desc.wrap = dg::render::WrapMode::Clamp;
  std::string create_error;
  pipeline_ = renderer_->createPipeline(desc, &create_error);
  if (pipeline_ == dg::render::kInvalidPipeline) {
    return fail("pipeline creation failed: " +
                (create_error.empty() ? std::string("unknown error")
                                      : create_error));
  }
  initialized_ = true;
  return true;
}

void FamRenderBridge::clear() {
  if (renderer_ != nullptr && renderer_->isInitialized()) {
    for (const auto& entry : textures_) {
      if (entry.second.texture != dg::render::kInvalidTexture) {
        renderer_->destroyTexture(entry.second.texture);
      }
    }
    if (pipeline_ != dg::render::kInvalidPipeline) {
      renderer_->destroyPipeline(pipeline_);
    }
  }
  textures_.clear();
  pipeline_ = dg::render::kInvalidPipeline;
  initialized_ = false;
}

dg::render::TextureId FamRenderBridge::ensure_page_texture(
    const FamAtlasPage& page, std::string* error) {
  const auto fail = [error](const std::string& message) {
    if (error != nullptr) {
      *error = message;
    }
    return dg::render::kInvalidTexture;
  };
  const auto cached = textures_.find(page.path);
  if (cached != textures_.end()) {
    if (cached->second.width != page.width ||
        cached->second.height != page.height) {
      return fail("cached atlas texture dimensions differ for '" + page.path +
                  "'");
    }
    ++page_cache_hits_;
    return cached->second.texture;
  }
  if (!provider_) {
    return fail("no atlas page provider configured");
  }
  if (renderer_ == nullptr) {
    return fail("renderer is null");
  }
  FamLoadedAtlasPage loaded;
  std::string provider_error;
  if (!provider_(page, &loaded, &provider_error)) {
    return fail("atlas page '" + page.path + "' load failed: " +
                (provider_error.empty() ? std::string("provider returned false")
                                        : provider_error));
  }
  if (!loaded.valid()) {
    return fail("atlas page '" + page.path +
                "' provider returned an invalid RGBA8 buffer");
  }
  if (loaded.width != page.width || loaded.height != page.height) {
    return fail("atlas page '" + page.path + "' dimensions mismatch");
  }
  if (page.bytes != 0 && page.bytes != loaded.rgba.size()) {
    return fail("atlas page '" + page.path + "' byte size mismatch");
  }
  dg::render::TextureDesc desc;
  desc.width = page.width;
  desc.height = page.height;
  desc.format = dg::render::TextureFormat::RGBA8;
  desc.pixels = loaded.rgba.data();
  desc.pixels_size = loaded.rgba.size();
  std::string create_error;
  const dg::render::TextureId texture =
      renderer_->createTexture(desc, &create_error);
  if (texture == dg::render::kInvalidTexture) {
    return fail("texture creation failed for '" + page.path + "': " +
                (create_error.empty() ? std::string("unknown error")
                                      : create_error));
  }
  ++page_loads_;
  ++textures_created_;
  textures_.emplace(page.path, CachedPageTexture{texture, page.width,
                                                 page.height});
  return texture;
}

bool FamRenderBridge::draw_flipbook(const FamFlipbookDescriptor& descriptor,
                                    std::uint32_t frame_index,
                                    std::string_view animation,
                                    FamDrawLayer layer,
                                    FamDrawCommand* command_out,
                                    std::string* error) {
  FamDrawCommand cmd;
  cmd.layer = layer;
  cmd.layer_name = to_string(layer);
  cmd.descriptor_id = descriptor.id;
  cmd.asset_name = descriptor.asset_name;
  cmd.animation = std::string(animation);
  cmd.frame_index = frame_index;
  cmd.hints = descriptor.render_hints;
  cmd.pipeline = pipeline_;
  const auto reject = [this, &cmd, command_out, error](
                          const std::string& message) {
    cmd.drawn = false;
    cmd.error = message;
    ++draw_failures_;
    if (command_out != nullptr) {
      *command_out = cmd;
    }
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (!initialized_ || renderer_ == nullptr ||
      pipeline_ == dg::render::kInvalidPipeline) {
    return reject("render bridge is not initialized");
  }
  if (!renderer_->inFrame()) {
    return reject("renderer is not inside beginFrame/endFrame");
  }
  const FamAtlasPage* page = nullptr;
  const FamAtlasFrame* frame =
      descriptor.frame_for_playback(frame_index, &page);
  if (frame == nullptr || page == nullptr) {
    return reject("playback frame " + std::to_string(frame_index) +
                  " is out of range for " + descriptor.asset_name);
  }
  const std::uint32_t viewport_width = renderer_->width();
  const std::uint32_t viewport_height = renderer_->height();
  if (viewport_width == 0 || viewport_height == 0) {
    return reject("renderer viewport is empty");
  }
  cmd.page_path = page->path;
  cmd.source_rect = frame->rect;

  const double scale_x =
      static_cast<double>(viewport_width) / descriptor.canvas_width;
  const double scale_y =
      static_cast<double>(viewport_height) / descriptor.canvas_height;
  const double scale = std::min(scale_x, scale_y);
  const double offset_x =
      (static_cast<double>(viewport_width) -
       static_cast<double>(descriptor.canvas_width) * scale) *
      0.5;
  const double offset_y =
      (static_cast<double>(viewport_height) -
       static_cast<double>(descriptor.canvas_height) * scale) *
      0.5;
  cmd.dst.x = static_cast<float>(offset_x +
                                 descriptor.content_rect.x * scale);
  cmd.dst.y = static_cast<float>(offset_y +
                                 descriptor.content_rect.y * scale);
  cmd.dst.width =
      static_cast<float>(descriptor.content_rect.width * scale);
  cmd.dst.height =
      static_cast<float>(descriptor.content_rect.height * scale);
  if (!(cmd.dst.width > 0.0f) || !(cmd.dst.height > 0.0f)) {
    return reject("computed destination rect is empty");
  }
  const double page_width = static_cast<double>(page->width);
  const double page_height = static_cast<double>(page->height);
  cmd.uv.u0 = static_cast<float>(frame->rect.x / page_width);
  cmd.uv.v0 = static_cast<float>(frame->rect.y / page_height);
  cmd.uv.u1 =
      static_cast<float>((frame->rect.x + frame->rect.width) / page_width);
  cmd.uv.v1 =
      static_cast<float>((frame->rect.y + frame->rect.height) / page_height);

  std::string texture_error;
  const dg::render::TextureId texture =
      ensure_page_texture(*page, &texture_error);
  if (texture == dg::render::kInvalidTexture) {
    return reject(texture_error.empty() ? "failed to create atlas texture"
                                        : texture_error);
  }
  cmd.texture = texture;

  dg::render::Rect dst;
  dst.x = cmd.dst.x;
  dst.y = cmd.dst.y;
  dst.width = cmd.dst.width;
  dst.height = cmd.dst.height;
  dg::render::UvRect uv;
  uv.u0 = cmd.uv.u0;
  uv.v0 = cmd.uv.v0;
  uv.u1 = cmd.uv.u1;
  uv.v1 = cmd.uv.v1;
  std::string draw_error;
  if (!renderer_->drawRect(pipeline_, texture, dst, dg::render::Color::white(),
                          uv, &draw_error)) {
    return reject(draw_error.empty() ? "renderer drawRect failed"
                                     : draw_error);
  }
  cmd.drawn = true;
  ++draws_submitted_;
  if (command_out != nullptr) {
    *command_out = cmd;
  }
  return true;
}

bool FamRenderBridge::submit_video_layer(FamDrawLayer layer,
                                         std::string_view animation,
                                         std::string_view asset_name,
                                         dg::render::TextureId texture,
                                         std::uint32_t frame_index,
                                         bool chroma_key,
                                         FamDrawCommand* command_out,
                                         std::string* error) {
  FamDrawCommand cmd;
  cmd.layer = layer;
  cmd.layer_name = to_string(layer);
  cmd.descriptor_id = std::string(asset_name);
  cmd.asset_name = std::string(asset_name);
  cmd.animation = std::string(animation);
  cmd.frame_index = frame_index;
  cmd.texture = texture;
  cmd.chroma_key = chroma_key;
  cmd.pipeline = pipeline_;
  const auto reject = [this, &cmd, command_out, error](
                          const std::string& message) {
    cmd.drawn = false;
    cmd.error = message;
    ++draw_failures_;
    if (command_out != nullptr) {
      *command_out = cmd;
    }
    if (error != nullptr) {
      *error = message;
    }
    return false;
  };
  if (!initialized_ || renderer_ == nullptr ||
      pipeline_ == dg::render::kInvalidPipeline) {
    return reject("render bridge is not initialized");
  }
  if (!renderer_->inFrame()) {
    return reject("renderer is not inside beginFrame/endFrame");
  }
  if (texture == dg::render::kInvalidTexture) {
    return reject("video texture is not available");
  }
  const std::uint32_t viewport_width = renderer_->width();
  const std::uint32_t viewport_height = renderer_->height();
  if (viewport_width == 0 || viewport_height == 0) {
    return reject("renderer viewport is empty");
  }
  cmd.dst.x = 0.0f;
  cmd.dst.y = 0.0f;
  cmd.dst.width = static_cast<float>(viewport_width);
  cmd.dst.height = static_cast<float>(viewport_height);
  cmd.uv.u0 = 0.0f;
  cmd.uv.v0 = 0.0f;
  cmd.uv.u1 = 1.0f;
  cmd.uv.v1 = 1.0f;

  dg::render::Rect dst;
  dst.x = cmd.dst.x;
  dst.y = cmd.dst.y;
  dst.width = cmd.dst.width;
  dst.height = cmd.dst.height;
  dg::render::UvRect uv = dg::render::UvRect::full();
  std::string draw_error;
  if (!renderer_->drawRect(pipeline_, texture, dst, dg::render::Color::white(),
                          uv, &draw_error)) {
    return reject(draw_error.empty() ? "renderer drawRect failed"
                                     : draw_error);
  }
  cmd.drawn = true;
  ++draws_submitted_;
  if (command_out != nullptr) {
    *command_out = cmd;
  }
  return true;
}

bool FamRenderBridge::draw_character_media(std::string_view animation,
                                           std::string_view media_name,
                                           dg::render::TextureId texture,
                                           std::uint32_t media_frame,
                                           bool chroma_key,
                                           FamDrawCommand* command_out,
                                           std::string* error) {
  return submit_video_layer(FamDrawLayer::CharacterMedia, animation,
                            media_name, texture, media_frame, chroma_key,
                            command_out, error);
}

bool FamRenderBridge::draw_fullscreen_movie(std::string_view movie_name,
                                            dg::render::TextureId texture,
                                            std::uint32_t movie_frame,
                                            bool chroma_key,
                                            FamDrawCommand* command_out,
                                            std::string* error) {
  return submit_video_layer(FamDrawLayer::FullscreenMovie, movie_name,
                            movie_name, texture, movie_frame, chroma_key,
                            command_out, error);
}

}  // namespace dg::gameplay::fam::integration
