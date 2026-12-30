#include "render/ps4/ps4_gcm_hooks.h"

#include "render/backend.h"

namespace dg::render {

std::unique_ptr<RenderBackend> createPs4GcmBackend() {
  // TODO(ps4-gcm): Return std::make_unique<Ps4GcmBackend>() when building for
  // PS4 with OpenOrbis/OpenGNM. The backend must implement RenderBackend as
  // described in ps4_gcm_hooks.h and docs/architecture/renderer.md.
  return nullptr;
}

}  // namespace dg::render
