/* Host-test stub mirroring the subset of OpenOrbis v0.5.4 used by
 * src/input/ps4_user_service_sce.cpp.
 *
 * Primary source: v0.5.4 release toolchain asset toolchain-llvm-18.tar.gz
 * (SHA-256 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526):
 *   include/orbis/UserService.h  251076b4443a4d8e286d953b61710aeb81f99c7c4f58896f6f3c4f5354f8c35f
 *   include/orbis/_types/user.h  2caf5b5c8dea7aaebaab827169d838717fd1dc12188349237092bc27643692a4
 *
 * Only host tests include this file; PS4 builds use the toolchain sysroot
 * header. Keep declarations aligned with the pinned OpenOrbis release.
 */
#ifndef DG_TEST_ORBIS_USER_SERVICE_H_
#define DG_TEST_ORBIS_USER_SERVICE_H_

#include <stdint.h>

#define ORBIS_USER_SERVICE_USER_ID_SYSTEM 0xFF
#define ORBIS_USER_SERVICE_USER_ID_INVALID -1

#define ORBIS_KERNEL_PRIO_FIFO_LOWEST 0x2FF
#define ORBIS_KERNEL_PRIO_FIFO_NORMAL 0x2BC
#define ORBIS_KERNEL_PRIO_FIFO_HIGHEST 0x100

typedef int32_t OrbisUserServiceUserId;

typedef struct OrbisUserServiceInitializeParams {
  uint32_t priority;
} OrbisUserServiceInitializeParams;

#ifdef __cplusplus
extern "C" {
#endif

int32_t sceUserServiceGetInitialUser(int32_t *);
int32_t sceUserServiceInitialize(void *);
int32_t sceUserServiceGetForegroundUser(int32_t *user_id);
int32_t sceUserServiceTerminate();

#ifdef __cplusplus
}
#endif

#endif /* DG_TEST_ORBIS_USER_SERVICE_H_ */
