#include "input/ps4_user_service.hpp"

namespace dg::input {

const char* ps4_user_resolve_method_name(Ps4UserResolveMethod method) {
  switch (method) {
    case Ps4UserResolveMethod::None:
      return "None";
    case Ps4UserResolveMethod::InitialUser:
      return "InitialUser";
    case Ps4UserResolveMethod::ForegroundUser:
      return "ForegroundUser";
  }
  return "Unknown";
}

Ps4UserResolver::Ps4UserResolver(Ps4UserServiceSource& source,
                                 Ps4UserConfig config)
    : source_(source), config_(config) {}

Ps4UserResolver::~Ps4UserResolver() { stop(); }

bool Ps4UserResolver::start() {
  started_ = true;
  if (!initialized_) {
    if (config_.call_initialize) {
      ++stats_.init_calls;
      const std::int32_t rc = source_.initialize(config_.priority);
      if (rc == 0) {
        initialized_ = true;
        owns_init_ = true;
      } else if (rc == kPs4UserServiceErrorAlreadyInitialized) {
        // Another subsystem (for example the PS4 AudioOut backend) already
        // called sceUserServiceInitialize. Reuse the service; do not call
        // sceUserServiceTerminate() in stop() because we do not own it.
        ++stats_.init_already_initialized;
        initialized_ = true;
        owns_init_ = false;
      } else {
        ++stats_.init_failures;
        return false;
      }
    } else {
      // Another subsystem (for example the AudioOut backend) owns the
      // process-wide user-service initialization.
      initialized_ = true;
      owns_init_ = false;
    }
  }
  return resolve();
}

bool Ps4UserResolver::resolve() {
  if (!started_ || !initialized_) {
    return false;
  }
  ++stats_.resolve_attempts;

  std::int32_t resolved_id = kPs4UserIdInvalid;
  Ps4UserResolveMethod resolved_method = Ps4UserResolveMethod::None;
  bool resolved = false;

  switch (config_.lookup_order) {
    case Ps4UserLookupOrder::InitialThenForeground:
      resolved = try_initial_user(resolved_id);
      if (resolved) {
        resolved_method = Ps4UserResolveMethod::InitialUser;
      } else if (try_foreground_user(resolved_id)) {
        resolved = true;
        resolved_method = Ps4UserResolveMethod::ForegroundUser;
      }
      break;
    case Ps4UserLookupOrder::ForegroundThenInitial:
      resolved = try_foreground_user(resolved_id);
      if (resolved) {
        resolved_method = Ps4UserResolveMethod::ForegroundUser;
      } else if (try_initial_user(resolved_id)) {
        resolved = true;
        resolved_method = Ps4UserResolveMethod::InitialUser;
      }
      break;
    case Ps4UserLookupOrder::InitialOnly:
      resolved = try_initial_user(resolved_id);
      if (resolved) {
        resolved_method = Ps4UserResolveMethod::InitialUser;
      }
      break;
    case Ps4UserLookupOrder::ForegroundOnly:
      resolved = try_foreground_user(resolved_id);
      if (resolved) {
        resolved_method = Ps4UserResolveMethod::ForegroundUser;
      }
      break;
  }

  if (!resolved) {
    ++stats_.resolve_failures;
    return false;
  }

  user_id_ = resolved_id;
  method_ = resolved_method;
  ++stats_.resolve_successes;
  return true;
}

void Ps4UserResolver::stop() {
  if (owns_init_) {
    ++stats_.terminate_calls;
    if (source_.terminate() != 0) {
      ++stats_.terminate_failures;
    }
  }
  owns_init_ = false;
  initialized_ = false;
  started_ = false;
  user_id_ = kPs4UserIdInvalid;
  method_ = Ps4UserResolveMethod::None;
}

bool Ps4UserResolver::try_initial_user(std::int32_t& out) {
  ++stats_.initial_user_calls;
  std::int32_t id = kPs4UserIdInvalid;
  if (source_.get_initial_user(id) != 0) {
    ++stats_.initial_user_failures;
    return false;
  }
  if (!accept_user_id(id)) {
    ++stats_.invalid_user_ids;
    ++stats_.initial_user_failures;
    return false;
  }
  out = id;
  return true;
}

bool Ps4UserResolver::try_foreground_user(std::int32_t& out) {
  ++stats_.foreground_user_calls;
  std::int32_t id = kPs4UserIdInvalid;
  if (source_.get_foreground_user(id) != 0) {
    ++stats_.foreground_user_failures;
    return false;
  }
  if (!accept_user_id(id)) {
    ++stats_.invalid_user_ids;
    ++stats_.foreground_user_failures;
    return false;
  }
  out = id;
  return true;
}

bool Ps4UserResolver::accept_user_id(std::int32_t id) const {
  if (id < 0) {
    return false;
  }
  if (config_.reject_system_user && id == kPs4UserIdSystem) {
    return false;
  }
  return true;
}

}  // namespace dg::input
