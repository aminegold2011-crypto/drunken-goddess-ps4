// PS4 OpenOrbis <orbis/UserService.h> implementation of
// dg::input::Ps4UserServiceSource (task r26).
//
// Compiled only for PS4 targets by src/input/CMakeLists.txt (which links
// SceUserService). Host tests compile this same translation unit against
// tests/input/fake_orbis/orbis/UserService.h + fake_sce_user_service.cpp.
//
// OpenOrbis v0.5.4 release toolchain citations (toolchain-llvm-18.tar.gz,
// SHA-256 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526):
//   include/orbis/UserService.h:13  int32_t sceUserServiceGetInitialUser(int32_t *);
//   include/orbis/UserService.h:15  int32_t sceUserServiceInitialize(void *);
//   include/orbis/UserService.h:17  int32_t sceUserServiceGetForegroundUser(int32_t* user_id);
//   include/orbis/UserService.h:352 int32_t sceUserServiceTerminate();
//   include/orbis/_types/user.h     OrbisUserServiceInitializeParams,
//                                   ORBIS_USER_SERVICE_USER_ID_SYSTEM (0xFF),
//                                   ORBIS_USER_SERVICE_USER_ID_INVALID (-1),
//                                   ORBIS_KERNEL_PRIO_FIFO_{LOWEST,NORMAL,HIGHEST}
//   samples/input/input/controller.cpp:12-44  scePadInit -> user-service
//     initialize (priority ORBIS_KERNEL_PRIO_FIFO_LOWEST) ->
//     sceUserServiceGetInitialUser -> scePadOpen(userID, 0, 0, NULL)
//   samples/input/Makefile:8   LIBS := ... -lScePad -lSceUserService
//
// Header SHA-256 (v0.5.4 tarball sysroot):
//   include/orbis/UserService.h     251076b4443a4d8e286d953b61710aeb81f99c7c4f58896f6f3c4f5354f8c35f
//   include/orbis/_types/user.h     2caf5b5c8dea7aaebaab827169d838717fd1dc12188349237092bc27643692a4
//   lib/libSceUserService.so        c46bc91258ccc3b19f4a0349dc63f62f73bc90e5ca398e27e954ca9776462af6
#include "input/ps4_user_service_sce.hpp"

#include <orbis/UserService.h>

namespace dg::input {
namespace {

static_assert(kPs4UserIdSystem == ORBIS_USER_SERVICE_USER_ID_SYSTEM,
              "OpenOrbis system user id changed");
static_assert(kPs4UserIdInvalid == ORBIS_USER_SERVICE_USER_ID_INVALID,
              "OpenOrbis invalid user id changed");
static_assert(kPs4UserServicePriorityLowest == ORBIS_KERNEL_PRIO_FIFO_LOWEST,
              "OpenOrbis lowest FIFO priority changed");
static_assert(kPs4UserServicePriorityNormal == ORBIS_KERNEL_PRIO_FIFO_NORMAL,
              "OpenOrbis normal FIFO priority changed");
static_assert(kPs4UserServicePriorityHighest == ORBIS_KERNEL_PRIO_FIFO_HIGHEST,
              "OpenOrbis highest FIFO priority changed");

class SceUserServiceSource final : public Ps4UserServiceSource {
 public:
  std::int32_t initialize(std::uint32_t priority) override {
    OrbisUserServiceInitializeParams params{};
    params.priority = priority;
    return sceUserServiceInitialize(&params);
  }

  std::int32_t get_initial_user(std::int32_t& user_id) override {
    user_id = kPs4UserIdInvalid;
    std::int32_t resolved = kPs4UserIdInvalid;
    const std::int32_t rc = sceUserServiceGetInitialUser(&resolved);
    if (rc == 0) {
      user_id = resolved;
    }
    return rc;
  }

  std::int32_t get_foreground_user(std::int32_t& user_id) override {
    user_id = kPs4UserIdInvalid;
    std::int32_t resolved = kPs4UserIdInvalid;
    const std::int32_t rc = sceUserServiceGetForegroundUser(&resolved);
    if (rc == 0) {
      user_id = resolved;
    }
    return rc;
  }

  std::int32_t terminate() override { return sceUserServiceTerminate(); }
};

}  // namespace

std::unique_ptr<Ps4UserServiceSource> make_sce_user_service_source() {
  return std::make_unique<SceUserServiceSource>();
}

}  // namespace dg::input
