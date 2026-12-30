// Real OpenGNM/OpenOrbis PS4 implementation of the GNM 3D scene sink (p23).
//
// The host-testable plan layer (gnm_scene3d.h/.cpp) turns the recovered bar
// scene + x08/x09 runtime assets into ordered GNM 3D draw items and drives a
// GnmScene3DSink. This header exposes the factory for the real PS4 sink:
//   * VideoOut triple-buffered tiled R8G8B8A8_SRGB scanout targets
//     (gnm_videoout_ps4.cpp, same presentation path as the 2D device).
//   * One GNM_Z_32_FLOAT depth render target matching the frame size.
//   * dg_scene3d.vert/frag.sb (six-stream 64-byte Gnm3DVertex fetch, VS slot 6
//     constant descriptor, 0x40-byte PS descriptor set) and dg_2d.vert/frag.sb
//     for the screen-space flipbook/cut-in overlays.
//   * clear.frag.sb with the embedded fullscreen VS for colour + depth clears.
//
// Host builds (without DG_PS4_GNM) compile a nullptr stub factory so the
// shared host code always links; the real GNM calls only exist on PS4 builds.
#pragma once

#include <cstdint>
#include <memory>
#include <string>

#include "render/ps4/gnm_scene3d.h"

namespace dg::render::scene3d {

// Runtime configuration for the PS4 GNM 3D sink.
struct GnmScene3DDeviceConfig {
  std::uint32_t width = 0;
  std::uint32_t height = 0;
  // Outstanding flips allowed before the sink waits for one scanout
  // completion (1..kMaxBuffers-1; 2 pairs with the three tiled targets).
  std::uint32_t max_pending_flips = 2;
  // Directory containing clear.frag.sb, dg_scene3d.vert/frag.sb and
  // dg_2d.vert/frag.sb.
  std::string shader_dir;
};

// Creates the real PS4 GNM 3D sink. Returns nullptr and sets *error on host
// builds or when the configuration is invalid.
std::unique_ptr<GnmScene3DSink> createGnmScene3DSink(const GnmScene3DDeviceConfig& config,
                                                     std::string* error);

}  // namespace dg::render::scene3d
