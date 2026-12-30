#include "fake_sce_user_service.hpp"

namespace fake_sce_user {
namespace {

State g_state{};

}  // namespace

State& state() { return g_state; }
void reset() { g_state = State{}; }

}  // namespace fake_sce_user

extern "C" {

int32_t sceUserServiceInitialize(void* params) {
  fake_sce_user::State& s = fake_sce_user::state();
  ++s.calls.init;
  s.last_init_param_was_null = (params == nullptr);
  if (params != nullptr) {
    const auto* init_params =
        static_cast<const OrbisUserServiceInitializeParams*>(params);
    s.last_init_priority = init_params->priority;
  }
  return s.init_rc;
}

int32_t sceUserServiceGetInitialUser(int32_t* user_id) {
  fake_sce_user::State& s = fake_sce_user::state();
  ++s.calls.initial_user;
  if (s.initial_user_rc == 0 && user_id != nullptr) {
    *user_id = s.initial_user;
  }
  return s.initial_user_rc;
}

int32_t sceUserServiceGetForegroundUser(int32_t* user_id) {
  fake_sce_user::State& s = fake_sce_user::state();
  ++s.calls.foreground_user;
  if (s.foreground_user_rc == 0 && user_id != nullptr) {
    *user_id = s.foreground_user;
  }
  return s.foreground_user_rc;
}

int32_t sceUserServiceTerminate() {
  fake_sce_user::State& s = fake_sce_user::state();
  ++s.calls.terminate;
  return s.terminate_rc;
}

}  // extern "C"
