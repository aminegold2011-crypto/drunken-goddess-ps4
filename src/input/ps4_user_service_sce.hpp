// PS4-only OpenOrbis user-service source factory (task r26).
//
// Declared for consumers that build the PS4 backend/glue
// (src/input/ps4_user_service_sce.cpp is compiled by src/input/CMakeLists.txt
// when DG_INPUT_BUILD_PS4_SCE_PAD is ON, which also links -lSceUserService).
// Host tests compile the same translation unit against
// tests/input/fake_orbis/orbis/UserService.h + fake_sce_user_service.cpp.
#pragma once

#include <memory>

#include "input/ps4_user_service.hpp"

namespace dg::input {

std::unique_ptr<Ps4UserServiceSource> make_sce_user_service_source();

}  // namespace dg::input
