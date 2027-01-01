#include "fake_sce_pad.hpp"

namespace fake_sce {
namespace {

State g_state{};

}  // namespace

State& state() { return g_state; }
void reset() { g_state = State{}; }

}  // namespace fake_sce

extern "C" {

int32_t scePadInit(void) {
  fake_sce::State& s = fake_sce::state();
  ++s.calls.init;
  return s.init_rc;
}

int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void* param) {
  fake_sce::State& s = fake_sce::state();
  ++s.calls.open;
  s.last_open_user = userID;
  s.last_open_type = type;
  s.last_open_index = index;
  s.last_open_param_was_null = (param == nullptr);
  return s.open_rc;
}

int32_t scePadClose(int32_t handle) {
  fake_sce::State& s = fake_sce::state();
  ++s.calls.close;
  s.last_close_handle = handle;
  return s.close_rc;
}

int32_t scePadRead(int32_t handle, OrbisPadData* data, int32_t count) {
  fake_sce::State& s = fake_sce::state();
  ++s.calls.read;
  s.last_read_handle = handle;
  s.last_read_count = count;
  if (s.read_rc == 0 && data != nullptr) {
    *data = s.read_data;
  }
  return s.read_rc;
}

int32_t scePadReadState(int32_t handle, OrbisPadData* data) {
  fake_sce::State& s = fake_sce::state();
  ++s.calls.read_state;
  s.last_read_state_handle = handle;
  if (s.read_state_rc == 0 && data != nullptr) {
    *data = s.read_state_data;
  }
  return s.read_state_rc;
}

int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation* info) {
  fake_sce::State& s = fake_sce::state();
  ++s.calls.controller_info;
  s.last_info_handle = handle;
  if (s.info_rc == 0 && info != nullptr) {
    *info = s.info;
  }
  return s.info_rc;
}

}  // extern "C"
