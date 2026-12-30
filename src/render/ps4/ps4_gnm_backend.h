// PS4 GNM RenderBackend (task s06, milestones M1/M2 of docs/ps4/renderer_plan.md).
//
// The backend implements the full dg::render::RenderBackend contract from
// src/render/backend.h on top of a Ps4GnmDevice. Host builds compile and test
// the shared backend logic with a fake device; PS4 builds (DG_PS4_GNM=1) also
// compile ps4_gnm_device_ps4.cpp and define createPs4GcmBackend() here instead
// of linking the host stub ps4_gcm_hooks.cpp.
#pragma once

#include <memory>

#include "render/backend.h"
#include "render/ps4/ps4_gnm_device.h"

namespace dg::render {

// Creates the GNM backend around a caller-supplied device (used by unit tests
// and by the PS4 factory). `device` must be non-null.
std::unique_ptr<RenderBackend> createPs4GnmBackendWithDevice(std::unique_ptr<Ps4GnmDevice> device);

// Directory containing the PSBC .sb shader binaries: $DG_PS4_SHADER_DIR when
// set and non-empty, else DG_PS4_DEFAULT_SHADER_DIR (compile-time override),
// else kDefaultPs4ShaderDir ("/app0/assets/shaders").
std::string default_ps4_shader_dir();

}  // namespace dg::render
