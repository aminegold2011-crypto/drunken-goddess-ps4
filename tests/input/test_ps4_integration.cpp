// Host tests for PS4 user-service wiring and the DualShock 4 input
// integration adapter / isolated runtime hook (task r26).
//
// Exercises:
//   * Ps4UserResolver with a scriptable C++ Ps4UserServiceSource fake;
//   * src/input/ps4_user_service_sce.cpp against fake_orbis/orbis/UserService.h
//     + fake_sce_user_service.cpp (real OpenOrbis call sequence/field copy);
//   * Ps4InputIntegration + Ps4RuntimeInput (src/input/ps4_input_integration.cpp,
//     src/input/ps4_runtime_input_sce.cpp) against fake_sce_pad.cpp;
//   * DS4 button/stick mapping through the integration adapter into InputManager
//     in both GameControls and SearchControls.
#include <cstdint>
#include <memory>

#include "fake_sce_pad.hpp"
#include "fake_sce_user_service.hpp"
#include "input/input.hpp"
#include "input/ps4_input_integration.hpp"
#include "input/ps4_input_sce.hpp"
#include "input/ps4_runtime_input_sce.hpp"
#include "input/ps4_user_service.hpp"
#include "input/ps4_user_service_sce.hpp"
#include "input/runtime_input.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

class FakeUserSource final : public Ps4UserServiceSource {
 public:
  std::int32_t init_rc = 0;
  std::int32_t initial_rc = 0;
  std::int32_t foreground_rc = 0;
  std::int32_t terminate_rc = 0;
  std::int32_t initial_id = 2;
  std::int32_t foreground_id = 3;

  int init_calls = 0;
  int initial_calls = 0;
  int foreground_calls = 0;
  int terminate_calls = 0;
  std::uint32_t last_priority = 0;

  std::int32_t initialize(std::uint32_t priority) override {
    ++init_calls;
    last_priority = priority;
    return init_rc;
  }
  std::int32_t get_initial_user(std::int32_t& user_id) override {
    ++initial_calls;
    if (initial_rc == 0) {
      user_id = initial_id;
    }
    return initial_rc;
  }
  std::int32_t get_foreground_user(std::int32_t& user_id) override {
    ++foreground_calls;
    if (foreground_rc == 0) {
      user_id = foreground_id;
    }
    return foreground_rc;
  }
  std::int32_t terminate() override {
    ++terminate_calls;
    return terminate_rc;
  }
};

OrbisPadData pad_data(std::uint32_t buttons = 0u) {
  OrbisPadData data{};
  data.buttons = buttons;
  data.leftStick.x = 128;
  data.leftStick.y = 128;
  data.rightStick.x = 128;
  data.rightStick.y = 128;
  data.connected = 1;
  return data;
}

}  // namespace

// ---------------------------------------------------------------------------
// Ps4UserResolver (portable, C++ fake source)
// ---------------------------------------------------------------------------

TEST(Ps4UserService, InitialUserResolvedAfterInitializeAndTerminated) {
  FakeUserSource source;
  Ps4UserConfig config;
  config.priority = kPs4UserServicePriorityNormal;
  Ps4UserResolver resolver(source, config);

  CHECK(!resolver.has_user_id());
  CHECK_EQ(resolver.user_id(), kPs4UserIdInvalid);
  CHECK(!resolver.resolve());  // not started yet
  CHECK_EQ(source.initial_calls, 0);

  CHECK(resolver.start());
  CHECK(resolver.started());
  CHECK(resolver.initialized());
  CHECK(resolver.has_user_id());
  CHECK_EQ(resolver.user_id(), 2);
  CHECK(resolver.method() == Ps4UserResolveMethod::InitialUser);
  CHECK_STREQ(ps4_user_resolve_method_name(resolver.method()), "InitialUser");
  CHECK_EQ(source.init_calls, 1);
  CHECK_EQ(source.last_priority, kPs4UserServicePriorityNormal);
  CHECK_EQ(source.initial_calls, 1);
  CHECK_EQ(source.foreground_calls, 0);
  CHECK_EQ(resolver.stats().init_calls, 1u);
  CHECK_EQ(resolver.stats().resolve_attempts, 1u);
  CHECK_EQ(resolver.stats().resolve_successes, 1u);
  CHECK_EQ(resolver.stats().resolve_failures, 0u);

  resolver.stop();
  CHECK(!resolver.started());
  CHECK(!resolver.initialized());
  CHECK(!resolver.has_user_id());
  CHECK_EQ(resolver.user_id(), kPs4UserIdInvalid);
  CHECK(resolver.method() == Ps4UserResolveMethod::None);
  CHECK_EQ(source.terminate_calls, 1);
  CHECK_EQ(resolver.stats().terminate_calls, 1u);

  // Idempotent stop does not call terminate again.
  resolver.stop();
  CHECK_EQ(source.terminate_calls, 1);
}

TEST(Ps4UserService, InitialFailureFallsBackToForegroundUser) {
  FakeUserSource source;
  source.initial_rc = -5;
  source.foreground_id = 11;
  Ps4UserResolver resolver(source);

  CHECK(resolver.start());
  CHECK(resolver.has_user_id());
  CHECK_EQ(resolver.user_id(), 11);
  CHECK(resolver.method() == Ps4UserResolveMethod::ForegroundUser);
  CHECK_EQ(source.initial_calls, 1);
  CHECK_EQ(source.foreground_calls, 1);
  CHECK_EQ(resolver.stats().initial_user_failures, 1u);
  CHECK_EQ(resolver.stats().foreground_user_calls, 1u);
  CHECK_EQ(resolver.stats().resolve_successes, 1u);
  resolver.stop();
}

TEST(Ps4UserService, LookupOrderModes) {
  // ForegroundThenInitial: foreground succeeds, initial is not queried.
  FakeUserSource source;
  source.foreground_id = 7;
  Ps4UserConfig config;
  config.lookup_order = Ps4UserLookupOrder::ForegroundThenInitial;
  Ps4UserResolver foreground_first(source, config);
  CHECK(foreground_first.start());
  CHECK_EQ(foreground_first.user_id(), 7);
  CHECK(foreground_first.method() == Ps4UserResolveMethod::ForegroundUser);
  CHECK_EQ(source.initial_calls, 0);
  CHECK_EQ(source.foreground_calls, 1);
  foreground_first.stop();

  // ForegroundThenInitial falls back to initial user.
  FakeUserSource source2;
  source2.foreground_rc = -4;
  source2.initial_id = 5;
  Ps4UserResolver fallback_initial(source2, config);
  CHECK(fallback_initial.start());
  CHECK_EQ(fallback_initial.user_id(), 5);
  CHECK(fallback_initial.method() == Ps4UserResolveMethod::InitialUser);
  CHECK_EQ(source2.foreground_calls, 1);
  CHECK_EQ(source2.initial_calls, 1);
  fallback_initial.stop();

  // InitialOnly never calls foreground.
  FakeUserSource source3;
  source3.initial_rc = -1;
  Ps4UserConfig initial_only;
  initial_only.lookup_order = Ps4UserLookupOrder::InitialOnly;
  Ps4UserResolver only_initial(source3, initial_only);
  CHECK(!only_initial.start());
  CHECK(!only_initial.has_user_id());
  CHECK_EQ(source3.initial_calls, 1);
  CHECK_EQ(source3.foreground_calls, 0);
  only_initial.stop();

  // ForegroundOnly never calls initial.
  FakeUserSource source4;
  source4.foreground_rc = -1;
  Ps4UserConfig foreground_only;
  foreground_only.lookup_order = Ps4UserLookupOrder::ForegroundOnly;
  Ps4UserResolver only_foreground(source4, foreground_only);
  CHECK(!only_foreground.start());
  CHECK_EQ(source4.initial_calls, 0);
  CHECK_EQ(source4.foreground_calls, 1);
  only_foreground.stop();
}

TEST(Ps4UserService, InitializeFailureStopsLookupAndRetries) {
  FakeUserSource source;
  source.init_rc = -2;
  Ps4UserResolver resolver(source);

  CHECK(!resolver.start());
  CHECK(resolver.started());
  CHECK(!resolver.initialized());
  CHECK(!resolver.has_user_id());
  CHECK_EQ(source.init_calls, 1);
  CHECK_EQ(source.initial_calls, 0);
  CHECK_EQ(resolver.stats().init_failures, 1u);
  CHECK_EQ(resolver.stats().resolve_attempts, 0u);

  source.init_rc = 0;
  source.initial_id = 6;
  CHECK(resolver.start());
  CHECK_EQ(source.init_calls, 2);
  CHECK_EQ(source.initial_calls, 1);
  CHECK_EQ(resolver.user_id(), 6);
  CHECK_EQ(resolver.stats().init_calls, 2u);
  CHECK_EQ(resolver.stats().init_failures, 1u);
  resolver.stop();
  CHECK_EQ(source.terminate_calls, 1);
}

TEST(Ps4UserService, RejectsInvalidAndSystemUserIds) {
  FakeUserSource source;
  source.initial_id = kPs4UserIdInvalid;
  source.foreground_id = kPs4UserIdSystem;
  Ps4UserResolver resolver(source);

  CHECK(!resolver.start());
  CHECK(!resolver.has_user_id());
  CHECK_EQ(source.initial_calls, 1);
  CHECK_EQ(source.foreground_calls, 1);
  CHECK_EQ(resolver.stats().invalid_user_ids, 2u);
  CHECK_EQ(resolver.stats().initial_user_failures, 1u);
  CHECK_EQ(resolver.stats().foreground_user_failures, 1u);
  CHECK_EQ(resolver.stats().resolve_failures, 1u);
  resolver.stop();

  // Any negative id is invalid; system id can be opted into.
  FakeUserSource source2;
  source2.initial_id = -2;
  source2.foreground_id = kPs4UserIdSystem;
  Ps4UserConfig config;
  config.reject_system_user = false;
  Ps4UserResolver allow_system(source2, config);
  CHECK(allow_system.start());
  CHECK_EQ(allow_system.user_id(), kPs4UserIdSystem);
  CHECK(allow_system.method() == Ps4UserResolveMethod::ForegroundUser);
  CHECK_EQ(allow_system.stats().invalid_user_ids, 1u);
  allow_system.stop();
}

TEST(Ps4UserService, FailedResolveKeepsPreviousValidUser) {
  FakeUserSource source;
  Ps4UserResolver resolver(source);
  CHECK(resolver.start());
  CHECK_EQ(resolver.user_id(), 2);

  source.initial_rc = -1;
  source.foreground_rc = -1;
  CHECK(!resolver.resolve());
  CHECK(resolver.has_user_id());
  CHECK_EQ(resolver.user_id(), 2);
  CHECK(resolver.method() == Ps4UserResolveMethod::InitialUser);
  CHECK_EQ(resolver.stats().resolve_attempts, 2u);
  CHECK_EQ(resolver.stats().resolve_successes, 1u);
  CHECK_EQ(resolver.stats().resolve_failures, 1u);
  resolver.stop();
}

TEST(Ps4UserService, AlreadyInitializedByAudioBackendIsReusedWithoutTerminate) {
  FakeUserSource source;
  source.init_rc = kPs4UserServiceErrorAlreadyInitialized;
  source.initial_id = 10;
  Ps4UserResolver resolver(source);

  CHECK(resolver.start());
  CHECK(resolver.initialized());
  CHECK_EQ(resolver.user_id(), 10);
  CHECK_EQ(source.init_calls, 1);
  CHECK_EQ(resolver.stats().init_calls, 1u);
  CHECK_EQ(resolver.stats().init_failures, 0u);
  CHECK_EQ(resolver.stats().init_already_initialized, 1u);

  resolver.stop();
  CHECK_EQ(source.terminate_calls, 0);
  CHECK_EQ(resolver.stats().terminate_calls, 0u);
}

TEST(Ps4UserService, SkipInitializeModeDoesNotOwnTerminate) {
  FakeUserSource source;
  source.initial_id = 4;
  Ps4UserConfig config;
  config.call_initialize = false;
  Ps4UserResolver resolver(source, config);

  CHECK(resolver.start());
  CHECK(resolver.initialized());
  CHECK_EQ(resolver.user_id(), 4);
  CHECK_EQ(source.init_calls, 0);
  CHECK_EQ(source.initial_calls, 1);
  resolver.stop();
  CHECK_EQ(source.terminate_calls, 0);
  CHECK_EQ(resolver.stats().terminate_calls, 0u);
}

TEST(Ps4UserService, TerminateFailureCountedAndRestartReinitializes) {
  FakeUserSource source;
  source.terminate_rc = -3;
  Ps4UserResolver resolver(source);

  CHECK(resolver.start());
  CHECK_EQ(resolver.user_id(), 2);
  resolver.stop();
  CHECK_EQ(source.terminate_calls, 1);
  CHECK_EQ(resolver.stats().terminate_failures, 1u);

  CHECK(resolver.start());
  CHECK_EQ(source.init_calls, 2);
  CHECK_EQ(source.initial_calls, 2);
  CHECK_EQ(source.terminate_calls, 1);
  source.terminate_rc = 0;
  resolver.stop();
  CHECK_EQ(source.terminate_calls, 2);
  CHECK_EQ(resolver.stats().terminate_calls, 2u);
  CHECK_EQ(resolver.stats().terminate_failures, 1u);
}

// ---------------------------------------------------------------------------
// SceUserServiceSource (src/input/ps4_user_service_sce.cpp + fake lib)
// ---------------------------------------------------------------------------

TEST(Ps4UserService, SceSourceCallsOpenOrbisUserServiceFunctions) {
  fake_sce_user::reset();
  fake_sce_user::State& f = fake_sce_user::state();
  f.initial_user = 9;
  f.foreground_user = 12;

  std::unique_ptr<Ps4UserServiceSource> source = make_sce_user_service_source();
  CHECK(source != nullptr);
  Ps4UserResolver resolver(*source);
  CHECK(resolver.start());
  CHECK_EQ(resolver.user_id(), 9);
  CHECK(resolver.method() == Ps4UserResolveMethod::InitialUser);
  CHECK_EQ(f.calls.init, 1);
  CHECK(!f.last_init_param_was_null);
  CHECK_EQ(f.last_init_priority, kPs4UserServicePriorityLowest);
  CHECK_EQ(f.calls.initial_user, 1);
  CHECK_EQ(f.calls.foreground_user, 0);
  CHECK_EQ(f.calls.terminate, 0);

  resolver.stop();
  CHECK_EQ(f.calls.terminate, 1);
  CHECK(!resolver.has_user_id());

  // Foreground fallback through the same OpenOrbis source.
  fake_sce_user::reset();
  fake_sce_user::State& f2 = fake_sce_user::state();
  f2.initial_user_rc = -5;
  f2.foreground_user = 13;
  CHECK(resolver.start());
  CHECK_EQ(resolver.user_id(), 13);
  CHECK(resolver.method() == Ps4UserResolveMethod::ForegroundUser);
  CHECK_EQ(f2.calls.initial_user, 1);
  CHECK_EQ(f2.calls.foreground_user, 1);
  resolver.stop();
  CHECK_EQ(f2.calls.terminate, 1);
}

// ---------------------------------------------------------------------------
// Ps4InputIntegration adapter (fakes + real SCE glue translation units)
// ---------------------------------------------------------------------------

TEST(Ps4Integration, StartWiresResolvedUserIdIntoPadOpen) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 21;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  user.initial_user = 5;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegration integration(*pad_source, *user_source);

  CHECK(!integration.started());
  CHECK(!integration.user_ready());
  CHECK(!integration.connected());
  CHECK_EQ(integration.user_id(), kPs4UserIdInvalid);

  CHECK(integration.start());
  CHECK(integration.started());
  CHECK(integration.user_ready());
  CHECK(integration.pad_started());
  CHECK(integration.connected());
  CHECK_EQ(integration.user_id(), 5);
  CHECK(integration.user_method() == Ps4UserResolveMethod::InitialUser);
  CHECK_EQ(user.calls.init, 1);
  CHECK_EQ(user.calls.initial_user, 1);
  CHECK_EQ(pad.calls.init, 1);
  CHECK_EQ(pad.calls.open, 1);
  CHECK_EQ(pad.last_open_user, 5);
  CHECK_EQ(pad.last_open_type, kPs4PadPortTypeStandard);
  CHECK_EQ(pad.last_open_index, 0);
  CHECK(pad.last_open_param_was_null);

  // Second start() while connected is a no-op.
  CHECK(integration.start());
  CHECK_EQ(user.calls.initial_user, 1);
  CHECK_EQ(pad.calls.open, 1);
  CHECK_EQ(integration.stats().start_calls, 2u);

  CHECK(integration.poll());
  CHECK(integration.action_held(LogicalAction::Confirm));
  CHECK(integration.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(integration.stats().fresh_frames, 1u);

  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  CHECK(integration.poll());
  CHECK(!integration.action_held(LogicalAction::Confirm));
  CHECK(integration.action_just_released(LogicalAction::Confirm));
  CHECK(integration.action_just_pressed(LogicalAction::Cancel));

  integration.stop();
  CHECK(!integration.started());
  CHECK(!integration.connected());
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
  CHECK(!integration.action_held(LogicalAction::Cancel));
}

TEST(Ps4Integration, ForegroundFallbackUsedWhenInitialUserFails) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 4;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_OPTIONS);
  user.initial_user_rc = -1;
  user.foreground_user = 6;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegration integration(*pad_source, *user_source);

  CHECK(integration.start());
  CHECK_EQ(integration.user_id(), 6);
  CHECK(integration.user_method() == Ps4UserResolveMethod::ForegroundUser);
  CHECK_EQ(user.calls.initial_user, 1);
  CHECK_EQ(user.calls.foreground_user, 1);
  CHECK_EQ(pad.last_open_user, 6);
  CHECK(integration.poll());
  CHECK(integration.action_just_pressed(LogicalAction::Menu));

  integration.stop();
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
}

TEST(Ps4Integration, UserServiceFailureRetriesAfterBackoff) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 8;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  user.init_rc = -2;
  user.initial_user = 7;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegrationConfig config;
  config.user_retry_interval_frames = 3;
  config.backend.retry_interval_frames = 4;
  Ps4InputIntegration integration(*pad_source, *user_source, config);

  CHECK(!integration.start());
  CHECK(integration.started());
  CHECK(!integration.user_ready());
  CHECK(!integration.pad_started());
  CHECK(!integration.connected());
  CHECK_EQ(user.calls.init, 1);
  CHECK_EQ(user.calls.initial_user, 0);
  CHECK_EQ(pad.calls.init, 0);
  CHECK_EQ(pad.calls.open, 0);

  // Two polls are backoff frames; the third retries initialize.
  CHECK(!integration.poll());
  CHECK(!integration.poll());
  CHECK_EQ(user.calls.init, 1);
  CHECK(!integration.action_held(LogicalAction::Confirm));
  CHECK_EQ(integration.stats().idle_frames, 2u);

  user.init_rc = 0;
  CHECK(integration.poll());
  CHECK(integration.user_ready());
  CHECK(integration.pad_started());
  CHECK(integration.connected());
  CHECK_EQ(integration.user_id(), 7);
  CHECK_EQ(user.calls.init, 2);
  CHECK_EQ(user.calls.initial_user, 1);
  CHECK_EQ(pad.calls.init, 1);
  CHECK_EQ(pad.calls.open, 1);
  CHECK_EQ(pad.last_open_user, 7);
  CHECK(integration.action_just_pressed(LogicalAction::Confirm));
  CHECK_EQ(integration.stats().user_resolve_attempts, 2u);
  CHECK_EQ(integration.stats().user_ready_events, 1u);
  CHECK_EQ(integration.stats().pad_start_attempts, 1u);
  CHECK_EQ(integration.stats().fresh_frames, 1u);

  integration.stop();
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
}

TEST(Ps4Integration, PadOpenFailureRetriesThroughBackendKeepingUser) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = -1;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_R1);
  user.initial_user = 8;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegrationConfig config;
  config.backend.retry_interval_frames = 2;
  Ps4InputIntegration integration(*pad_source, *user_source, config);

  CHECK(!integration.start());
  CHECK(integration.started());
  CHECK(integration.user_ready());
  CHECK(integration.pad_started());
  CHECK(!integration.connected());
  CHECK_EQ(pad.calls.init, 1);
  CHECK_EQ(pad.calls.open, 1);
  CHECK_EQ(pad.last_open_user, 8);
  CHECK_EQ(user.calls.initial_user, 1);

  // Backend backoff is 2 polls: first idle, second reopens and reads.
  pad.open_rc = 22;
  CHECK(!integration.poll());
  CHECK_EQ(pad.calls.open, 1);
  CHECK(integration.poll());
  CHECK_EQ(pad.calls.open, 2);
  CHECK_EQ(pad.last_open_user, 8);
  CHECK_EQ(user.calls.initial_user, 1);
  CHECK(integration.connected());
  CHECK(integration.action_just_pressed(LogicalAction::TabRight));
  CHECK_EQ(integration.stats().pad_start_attempts, 1u);
  CHECK_EQ(integration.stats().pad_start_failures, 1u);
  CHECK_EQ(integration.stats().fresh_frames, 1u);
  CHECK_EQ(integration.stats().idle_frames, 1u);

  integration.stop();
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
}

TEST(Ps4Integration, StopIsIdempotentAndAllowsRestart) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 9;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_L1);
  user.initial_user = 3;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegration integration(*pad_source, *user_source);

  CHECK(integration.start());
  CHECK(integration.connected());
  integration.stop();
  CHECK(!integration.started());
  CHECK(!integration.user_ready());
  CHECK(!integration.pad_started());
  CHECK(!integration.connected());
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
  integration.stop();
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);

  // Poll while stopped feeds an idle frame and touches no SDK calls.
  CHECK(!integration.poll());
  CHECK(!integration.action_held(LogicalAction::TabLeft));
  CHECK_EQ(pad.calls.init, 1);
  CHECK_EQ(user.calls.init, 1);

  // Restart re-initializes, re-resolves and re-opens.
  pad.open_rc = 10;
  CHECK(integration.start());
  CHECK(integration.connected());
  CHECK_EQ(pad.calls.init, 2);
  CHECK_EQ(pad.calls.open, 2);
  CHECK_EQ(pad.last_open_user, 3);
  CHECK_EQ(user.calls.init, 2);
  CHECK_EQ(user.calls.initial_user, 2);
  CHECK_EQ(user.calls.terminate, 1);
  CHECK_EQ(integration.stats().start_calls, 2u);

  integration.stop();
  CHECK_EQ(pad.calls.close, 2);
  CHECK_EQ(user.calls.terminate, 2);
}

TEST(Ps4Integration, SystemUserRejectedBeforeAnyPadCall) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 1;
  user.initial_user = kPs4UserIdSystem;
  user.foreground_user = kPs4UserIdSystem;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegration integration(*pad_source, *user_source);

  CHECK(!integration.start());
  CHECK(integration.started());
  CHECK(!integration.user_ready());
  CHECK(!integration.connected());
  CHECK_EQ(pad.calls.init, 0);
  CHECK_EQ(pad.calls.open, 0);
  CHECK_EQ(user.calls.initial_user, 1);
  CHECK_EQ(user.calls.foreground_user, 1);
  CHECK_EQ(integration.user_resolver().stats().invalid_user_ids, 2u);

  integration.stop();
  CHECK_EQ(user.calls.terminate, 1);
}

TEST(Ps4Integration, SkipInitializeReusesExistingUserService) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 2;
  pad.read_state_data = pad_data();
  user.initial_user = 14;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegrationConfig config;
  config.user.call_initialize = false;
  Ps4InputIntegration integration(*pad_source, *user_source, config);

  CHECK(integration.start());
  CHECK_EQ(integration.user_id(), 14);
  CHECK_EQ(pad.last_open_user, 14);
  CHECK_EQ(user.calls.init, 0);
  CHECK_EQ(user.calls.initial_user, 1);
  integration.stop();
  CHECK_EQ(user.calls.terminate, 0);
}

// ---------------------------------------------------------------------------
// DS4 mapping through the integration adapter in both action sets
// ---------------------------------------------------------------------------

TEST(Ps4Integration, MappingCoversButtonsAndSticksInBothActionSets) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 30;
  pad.read_state_data = pad_data();
  user.initial_user = 1;

  std::unique_ptr<Ps4PadSource> pad_source = make_sce_pad_source();
  std::unique_ptr<Ps4UserServiceSource> user_source =
      make_sce_user_service_source();
  Ps4InputIntegration integration(*pad_source, *user_source);
  CHECK(integration.start());

  struct ButtonCase {
    std::uint32_t mask;
    LogicalAction action;
  };
  const ButtonCase cases[] = {
      {ORBIS_PAD_BUTTON_CROSS, LogicalAction::Confirm},
      {ORBIS_PAD_BUTTON_CIRCLE, LogicalAction::Cancel},
      {ORBIS_PAD_BUTTON_OPTIONS, LogicalAction::Menu},
      {ORBIS_PAD_BUTTON_L1, LogicalAction::TabLeft},
      {ORBIS_PAD_BUTTON_R1, LogicalAction::TabRight},
      {ORBIS_PAD_BUTTON_UP, LogicalAction::Up},
      {ORBIS_PAD_BUTTON_DOWN, LogicalAction::Down},
      {ORBIS_PAD_BUTTON_LEFT, LogicalAction::Left},
      {ORBIS_PAD_BUTTON_RIGHT, LogicalAction::Right},
  };

  for (ActionSetId set : kAllActionSets) {
    integration.set_action_set(set);
    pad.read_state_data = pad_data();
    CHECK(integration.poll());  // switch frame, suppressed edges
    for (const ButtonCase& c : cases) {
      pad.read_state_data = pad_data(c.mask);
      CHECK(integration.poll());
      CHECK(integration.action_held(c.action));
      CHECK(integration.action_just_pressed(c.action));
      pad.read_state_data = pad_data();
      CHECK(integration.poll());
      CHECK(!integration.action_held(c.action));
      CHECK(integration.action_just_released(c.action));
    }
  }

  // Unbound buttons and triggers produce no logical actions.
  integration.set_action_set(ActionSetId::GameControls);
  pad.read_state_data = pad_data();
  CHECK(integration.poll());
  OrbisPadData unbound = pad_data(ORBIS_PAD_BUTTON_SQUARE |
                                  ORBIS_PAD_BUTTON_TRIANGLE |
                                  ORBIS_PAD_BUTTON_L3 | ORBIS_PAD_BUTTON_R3 |
                                  ORBIS_PAD_BUTTON_L2 | ORBIS_PAD_BUTTON_R2 |
                                  ORBIS_PAD_BUTTON_TOUCH_PAD);
  unbound.analogButtons.l2 = 200;
  unbound.analogButtons.r2 = 250;
  pad.read_state_data = unbound;
  CHECK(integration.poll());
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!integration.action_held(action));
  }

  // Left stick: digital D-pad in GameControls, analog Move in SearchControls.
  OrbisPadData left = pad_data();
  left.leftStick.x = 255;
  left.leftStick.y = 128;
  pad.read_state_data = left;
  integration.set_action_set(ActionSetId::GameControls);
  CHECK(integration.poll());  // switch frame
  CHECK(integration.poll());
  CHECK(integration.action_held(LogicalAction::Right));
  CHECK(!integration.action_held(LogicalAction::Up));
  CHECK(!integration.action_held(LogicalAction::MoveStick));

  integration.set_action_set(ActionSetId::SearchControls);
  CHECK(integration.poll());  // switch frame
  CHECK(integration.poll());
  CHECK(!integration.action_held(LogicalAction::Right));
  CHECK(integration.action_held(LogicalAction::MoveStick));
  const ActionState& move = integration.state().action(LogicalAction::MoveStick);
  CHECK(move.magnitude > 0.9f);
  CHECK(move.x > 0.9f);
  CHECK_NEAR(move.y, 0.0, 1e-5);

  // Right stick is analog camera in both sets.
  OrbisPadData right = pad_data();
  right.rightStick.x = 128;
  right.rightStick.y = 0;
  pad.read_state_data = right;
  for (ActionSetId set : kAllActionSets) {
    integration.set_action_set(set);
    CHECK(integration.poll());  // switch frame
    CHECK(integration.poll());
    CHECK(integration.action_held(LogicalAction::CameraStick));
    const ActionState& camera =
        integration.state().action(LogicalAction::CameraStick);
    CHECK(camera.magnitude > 0.9f);
    CHECK_NEAR(camera.x, 0.0, 1e-5);
    CHECK(camera.y > 0.9f);
  }

  // Disconnect feeds an idle frame and releases every action.
  pad.read_state_data = pad_data();
  pad.read_state_data.connected = 0;
  CHECK(!integration.poll());
  CHECK(!integration.connected());
  for (LogicalAction action : kAllLogicalActions) {
    CHECK(!integration.action_held(action));
  }

  integration.stop();
}

// ---------------------------------------------------------------------------
// Isolated runtime hook (input/runtime_input.hpp + PS4 factory)
// ---------------------------------------------------------------------------

TEST(Ps4Integration, RuntimeHookFactoryExposesInputThroughInterface) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 15;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  user.initial_user = 2;

  std::unique_ptr<RuntimeInput> hook = make_ps4_runtime_input();
  CHECK(hook != nullptr);
  CHECK(!hook->connected());
  CHECK(hook->start());
  CHECK(hook->connected());
  CHECK_EQ(pad.last_open_user, 2);
  CHECK_EQ(user.calls.init, 1);
  CHECK_EQ(user.last_init_priority, kPs4UserServicePriorityLowest);

  CHECK(hook->poll());
  CHECK(hook->action_held(LogicalAction::Confirm));
  CHECK(hook->action_just_pressed(LogicalAction::Confirm));
  CHECK(hook->action_set() == ActionSetId::GameControls);
  CHECK(hook->state().frame_index == 1u);

  // Switch to SearchControls: first frame suppresses edges while held state
  // follows the new set; then the mapping continues normally.
  hook->set_search_controls(true);
  CHECK(hook->action_set() == ActionSetId::SearchControls);
  pad.read_state_data = pad_data();
  CHECK(hook->poll());
  CHECK(!hook->action_held(LogicalAction::Confirm));
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  CHECK(hook->poll());
  CHECK(hook->action_held(LogicalAction::Cancel));
  CHECK(hook->action_just_pressed(LogicalAction::Cancel));
  CHECK(hook->action_set() == ActionSetId::SearchControls);

  hook->stop();
  CHECK(!hook->connected());
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
}

TEST(Ps4Integration, RuntimeHookCanRemapThroughPs4RuntimeInputAccessor) {
  fake_sce::reset();
  fake_sce_user::reset();
  fake_sce::State& pad = fake_sce::state();
  fake_sce_user::State& user = fake_sce_user::state();
  pad.open_rc = 5;
  pad.read_state_data = pad_data(ORBIS_PAD_BUTTON_CROSS);
  user.initial_user = 4;

  Ps4RuntimeInput runtime;
  CHECK(runtime.start());
  CHECK(runtime.connected());
  CHECK_EQ(runtime.integration().user_id(), 4);
  CHECK(runtime.poll());
  CHECK(runtime.action_just_pressed(LogicalAction::Confirm));

  // The OpenOrbis read fallback remains switchable through the adapter.
  runtime.integration().backend().set_read_api(Ps4PadReadApi::Read);
  pad.read_data = pad_data(ORBIS_PAD_BUTTON_CIRCLE);
  CHECK(runtime.poll());
  CHECK_EQ(pad.calls.read, 1);
  CHECK(runtime.action_held(LogicalAction::Cancel));

  runtime.stop();
  CHECK_EQ(pad.calls.close, 1);
  CHECK_EQ(user.calls.terminate, 1);
}
