// Factory for the real PS4 GNM device (OpenGNM + OpenOrbis build).
#pragma once

#include <memory>

#include "render/ps4/ps4_gnm_device.h"

namespace dg::render {

// Returns the OpenGNM/VideoOut device when compiled with DG_PS4_GNM=1; returns
// nullptr in stub builds (no PS4 GNM implementation compiled in).
std::unique_ptr<Ps4GnmDevice> createPs4GnmDevice();

}  // namespace dg::render
