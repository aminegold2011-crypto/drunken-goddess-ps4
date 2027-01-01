// Host-testable PS4 user-service wiring for the DualShock 4 input adapter
// (task r26).
//
// No PS4 SDK header is included here. src/input/ps4_user_service_sce.cpp
// implements Ps4UserServiceSource with OpenOrbis <orbis/UserService.h>; host
// tests inject either FakePs4UserServiceSource or compile the real source
// against tests/input/fake_orbis/orbis/UserService.h + fake_sce_user_service.
#pragma once

#include <cstdint>

namespace dg::input {

// OpenOrbis v0.5.4 include/orbis/_types/user.h constants
// (ORBIS_USER_SERVICE_USER_ID_SYSTEM / _INVALID; ORBIS_KERNEL_PRIO_FIFO_*).
inline constexpr std::int32_t kPs4UserIdSystem = 0xFF;
inline constexpr std::int32_t kPs4UserIdInvalid = -1;
inline constexpr std::uint32_t kPs4UserServicePriorityLowest = 0x2FF;
inline constexpr std::uint32_t kPs4UserServicePriorityNormal = 0x2BC;
inline constexpr std::uint32_t kPs4UserServicePriorityHighest = 0x100;

// PS4 UserService error for a second sceUserServiceInitialize() in the same
// process. The audio backend (src/audio/ps4_audio_out_backend) may initialize
// the service first with sceUserServiceInitialize(nullptr); the resolver
// treats this code as "already initialized, reuse without owning terminate".
inline constexpr std::int32_t kPs4UserServiceErrorAlreadyInitialized =
    static_cast<std::int32_t>(0x80960003u);

enum class Ps4UserResolveMethod : std::uint8_t {
  None = 0,
  InitialUser = 1,
  ForegroundUser = 2,
};

const char* ps4_user_resolve_method_name(Ps4UserResolveMethod method);

// Abstract <orbis/UserService.h> surface used by Ps4UserResolver. The PS4
// implementation lives in ps4_user_service_sce.cpp; host tests use a C++ fake
// or the fake libSceUserService entry points.
class Ps4UserServiceSource {
 public:
  virtual ~Ps4UserServiceSource() = default;

  // sceUserServiceInitialize(&params): 0 on success. `priority` is
  // OrbisUserServiceInitializeParams::priority (OpenOrbis sample uses
  // ORBIS_KERNEL_PRIO_FIFO_LOWEST = 0x2FF; UserService.md documents the range).
  virtual std::int32_t initialize(std::uint32_t priority) = 0;

  // sceUserServiceGetInitialUser(&user_id): 0 on success.
  virtual std::int32_t get_initial_user(std::int32_t& user_id) = 0;

  // sceUserServiceGetForegroundUser(&user_id): 0 on success.
  virtual std::int32_t get_foreground_user(std::int32_t& user_id) = 0;

  // sceUserServiceTerminate(): 0 on success.
  virtual std::int32_t terminate() = 0;
};

enum class Ps4UserLookupOrder : std::uint8_t {
  // OpenOrbis samples/input/input/controller.cpp:22-32 order.
  InitialThenForeground = 0,
  ForegroundThenInitial = 1,
  InitialOnly = 2,
  ForegroundOnly = 3,
};

struct Ps4UserConfig {
  // Passed to OrbisUserServiceInitializeParams::priority.
  std::uint32_t priority = kPs4UserServicePriorityLowest;
  // When false, the caller already initialized libSceUserService (for example
  // the PS4 AudioOut backend); start()/stop() skip initialize/terminate and
  // only perform user lookups.
  bool call_initialize = true;
  Ps4UserLookupOrder lookup_order = Ps4UserLookupOrder::InitialThenForeground;
  // Reject ORBIS_USER_SERVICE_USER_ID_SYSTEM (0xFF) as a pad user.
  bool reject_system_user = true;
};

struct Ps4UserServiceStats {
  std::uint64_t init_calls = 0;
  std::uint64_t init_failures = 0;
  std::uint64_t init_already_initialized = 0;
  std::uint64_t initial_user_calls = 0;
  std::uint64_t initial_user_failures = 0;
  std::uint64_t foreground_user_calls = 0;
  std::uint64_t foreground_user_failures = 0;
  std::uint64_t resolve_attempts = 0;
  std::uint64_t resolve_successes = 0;
  std::uint64_t resolve_failures = 0;
  std::uint64_t invalid_user_ids = 0;
  std::uint64_t terminate_calls = 0;
  std::uint64_t terminate_failures = 0;
};

// Resolves the PS4 user id used by scePadOpen(). Session-scoped, single owner
// of the user-service initialize/terminate pair when call_initialize is true.
// A failed resolve() keeps the previously resolved id (if any); callers check
// has_user_id()/start() return values.
class Ps4UserResolver {
 public:
  explicit Ps4UserResolver(Ps4UserServiceSource& source,
                           Ps4UserConfig config = {});
  ~Ps4UserResolver();

  Ps4UserResolver(const Ps4UserResolver&) = delete;
  Ps4UserResolver& operator=(const Ps4UserResolver&) = delete;

  // Initializes once (unless call_initialize is false) and resolves a user id.
  // Safe to call again after a failed initialize/resolve to retry.
  bool start();

  // Re-runs the configured lookup order. Requires start()/initialized state;
  // returns false without touching the source when not started.
  bool resolve();

  // Calls sceUserServiceTerminate() once when this resolver owns the
  // successful initialize (rc == 0; not when ALREADY_INITIALIZED was returned
  // or call_initialize is false); clears the resolved user id. Idempotent.
  void stop();

  bool started() const { return started_; }
  bool initialized() const { return initialized_; }
  bool has_user_id() const { return user_id_ >= 0; }
  std::int32_t user_id() const { return user_id_; }
  Ps4UserResolveMethod method() const { return method_; }
  const Ps4UserConfig& config() const { return config_; }
  const Ps4UserServiceStats& stats() const { return stats_; }

 private:
  bool try_initial_user(std::int32_t& out);
  bool try_foreground_user(std::int32_t& out);
  bool accept_user_id(std::int32_t id) const;

  Ps4UserServiceSource& source_;
  Ps4UserConfig config_;
  bool started_ = false;
  bool initialized_ = false;
  bool owns_init_ = false;
  std::int32_t user_id_ = kPs4UserIdInvalid;
  Ps4UserResolveMethod method_ = Ps4UserResolveMethod::None;
  Ps4UserServiceStats stats_{};
};

}  // namespace dg::input
