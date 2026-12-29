// Backend contract for dg::render. A backend receives validated-ish calls
// from Renderer (or may be driven directly) and is responsible for resource
// lifetime, frame state validation and reporting statistics.
//
// PS4 GCM/Vulkan backends implement this interface in platform-specific
// translation units selected at CMake configure time; host builds link the
// stubs in render/ps4/*_hooks.cpp.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "render/renderer.h"

namespace dg::render {

inline void set_error(std::string* error, std::string message) {
  if (error != nullptr) {
    *error = std::move(message);
  }
}

class RenderBackend {
 public:
  virtual ~RenderBackend() = default;

  virtual BackendKind kind() const = 0;
  virtual const char* name() const = 0;
  virtual BackendCapabilities capabilities() const = 0;

  virtual bool initialize(const RendererConfig& config, std::string* error) = 0;
  virtual void shutdown() = 0;
  virtual bool isInitialized() const = 0;

  virtual bool resize(std::uint32_t width, std::uint32_t height, std::string* error) = 0;

  virtual TextureId createTexture(const TextureDesc& desc, std::string* error) = 0;
  virtual bool updateTexture(TextureId texture, const void* pixels, std::size_t bytes,
                             std::string* error) = 0;
  virtual bool destroyTexture(TextureId texture, std::string* error) = 0;

  virtual PipelineId createPipeline(const PipelineDesc& desc, std::string* error) = 0;
  virtual bool destroyPipeline(PipelineId pipeline, std::string* error) = 0;

  virtual bool beginFrame(Color clear_color, std::string* error) = 0;
  virtual bool endFrame(std::string* error) = 0;

  virtual bool drawTriangles(PipelineId pipeline, TextureId texture, const Vertex* vertices,
                             std::size_t vertex_count, std::string* error) = 0;

  virtual bool captureFrame(std::vector<std::uint8_t>& rgba_out, std::string* error) const = 0;
  virtual RenderStats stats() const = 0;
};

// Host backends.
std::unique_ptr<RenderBackend> createNullBackend();
std::unique_ptr<RenderBackend> createSoftwareBackend();

// PS4 hooks. Host builds link stubs that return nullptr; PS4 builds replace
// the hook translation units (or provide strong definitions) with real
// GNM/GCM or Vulkan backends. See render/ps4/ps4_gcm_hooks.h and
// render/ps4/ps4_vulkan_hooks.h.
std::unique_ptr<RenderBackend> createPs4GcmBackend();
std::unique_ptr<RenderBackend> createPs4VulkanBackend();

// Dispatches on kind. Returns nullptr for backends not present in this build.
std::unique_ptr<RenderBackend> createBackend(BackendKind kind);
const char* backend_kind_name(BackendKind kind);

}  // namespace dg::render
