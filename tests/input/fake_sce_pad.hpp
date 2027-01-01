// Host fake of the OpenOrbis libScePad C entry points used by
// src/input/ps4_input.cpp.
//
// Only compiled into host tests together with tests/input/fake_orbis/orbis/Pad.h
// (which mirrors OpenOrbis v0.5.4 include/orbis/Pad.h + _types/pad.h). The fake
// records call arguments and lets each test script return codes and pad state.
#pragma once

#include <cstdint>

#include <orbis/Pad.h>

namespace fake_sce {

struct CallCounts {
  std::int32_t init = 0;
  std::int32_t open = 0;
  std::int32_t close = 0;
  std::int32_t read = 0;
  std::int32_t read_state = 0;
  std::int32_t controller_info = 0;
};

struct State {
  // Return codes: 0 = success for init/read/read_state/close/info.
  // open_rc is a handle when >= 0 and an error when < 0.
  std::int32_t init_rc = 0;
  std::int32_t open_rc = 7;
  std::int32_t close_rc = 0;
  std::int32_t read_rc = 0;
  std::int32_t read_state_rc = 0;
  std::int32_t info_rc = 0;

  // Recorded call arguments (last call wins).
  std::int32_t last_open_user = -1;
  std::int32_t last_open_type = -1;
  std::int32_t last_open_index = -1;
  bool last_open_param_was_null = false;
  std::int32_t last_close_handle = -1;
  std::int32_t last_read_handle = -1;
  std::int32_t last_read_count = -1;
  std::int32_t last_read_state_handle = -1;
  std::int32_t last_info_handle = -1;

  // Payload copied on success.
  OrbisPadData read_state_data{};
  OrbisPadData read_data{};
  OrbisPadInformation info{};

  CallCounts calls{};
};

State& state();
void reset();

}  // namespace fake_sce
