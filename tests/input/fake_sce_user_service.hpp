// Host fake of the OpenOrbis libSceUserService C entry points used by
// src/input/ps4_user_service_sce.cpp.
//
// Compiled only into host tests together with
// tests/input/fake_orbis/orbis/UserService.h. Records call arguments and lets
// each test script return codes and user ids.
#pragma once

#include <cstdint>

#include <orbis/UserService.h>

namespace fake_sce_user {

struct CallCounts {
  std::int32_t init = 0;
  std::int32_t initial_user = 0;
  std::int32_t foreground_user = 0;
  std::int32_t terminate = 0;
};

struct State {
  // Return codes: 0 = success.
  std::int32_t init_rc = 0;
  std::int32_t initial_user_rc = 0;
  std::int32_t foreground_user_rc = 0;
  std::int32_t terminate_rc = 0;

  // Written to the out pointer only when the corresponding rc == 0.
  std::int32_t initial_user = 3;
  std::int32_t foreground_user = 4;

  // Recorded call arguments (last call wins).
  bool last_init_param_was_null = false;
  std::uint32_t last_init_priority = 0;

  CallCounts calls{};
};

State& state();
void reset();

}  // namespace fake_sce_user
