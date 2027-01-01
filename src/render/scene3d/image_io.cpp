#include <fstream>

#define STB_IMAGE_IMPLEMENTATION
#include <stb_image.h>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>

#include "render/scene3d/scene3d.h"

namespace dg::render::scene3d {

bool load_image_file(const std::string& path, Texture* out, std::string* error) {
  if (out == nullptr) {
    if (error) *error = "null texture output";
    return false;
  }
  int w = 0, h = 0, channels = 0;
  stbi_uc* pixels = stbi_load(path.c_str(), &w, &h, &channels, 4);
  if (pixels == nullptr || w <= 0 || h <= 0) {
    if (error) {
      *error = "image decode failed for " + path + ": " +
               (stbi_failure_reason() ? stbi_failure_reason() : "unknown");
    }
    if (pixels) stbi_image_free(pixels);
    return false;
  }
  out->width = static_cast<std::uint32_t>(w);
  out->height = static_cast<std::uint32_t>(h);
  out->rgba.assign(pixels, pixels + static_cast<std::size_t>(w) * h * 4);
  stbi_image_free(pixels);
  return true;
}

bool write_png_file(const std::string& path, std::uint32_t width, std::uint32_t height,
                    const std::uint8_t* rgba, std::string* error) {
  if (width == 0 || height == 0 || rgba == nullptr) {
    if (error) *error = "invalid image buffer";
    return false;
  }
  const int ok = stbi_write_png(path.c_str(), static_cast<int>(width), static_cast<int>(height), 4,
                                rgba, static_cast<int>(width * 4));
  if (ok == 0) {
    if (error) *error = "stb_image_write failed for " + path;
    return false;
  }
  return true;
}

bool write_text_file(const std::string& path, const std::string& text, std::string* error) {
  std::ofstream out(path, std::ios::binary);
  if (!out) {
    if (error) *error = "cannot open for writing: " + path;
    return false;
  }
  out.write(text.data(), static_cast<std::streamsize>(text.size()));
  if (!out) {
    if (error) *error = "write failed: " + path;
    return false;
  }
  return true;
}

}  // namespace dg::render::scene3d
