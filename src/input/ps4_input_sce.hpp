// PS4-only OpenOrbis scePad source factory.
//
// Declared for consumers that build the PS4 backend (`src/input/ps4_input.cpp`
// is selected by src/input/CMakeLists.txt when targeting PS4, which also
// defines DG_INPUT_PS4_SCE_PAD=1 and links -lScePad). Host unit tests compile
// ps4_input.cpp against tests/input/fake_orbis/orbis/Pad.h + fake_sce_pad.cpp
// instead. The returned source has virtual methods implemented in that
// translation unit; keep it alive for as long as the Ps4InputBackend built
// over it is used.
#pragma once

#include <memory>

#include "input/ps4_input_core.hpp"

namespace dg::input {

std::unique_ptr<Ps4PadSource> make_sce_pad_source();

}  // namespace dg::input
