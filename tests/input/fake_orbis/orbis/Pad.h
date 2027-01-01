/* Host-test stub mirroring the subset of OpenOrbis v0.5.4 used by
 * src/input/ps4_input.cpp.
 *
 * Primary source: v0.5.4 release toolchain asset toolchain-llvm-18.tar.gz
 * (the sysroot pinned by .github/workflows/build-ps4.yml; SHA-256
 * 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526):
 *   include/orbis/Pad.h        b2964a4f42d25fbf77a44ab13a1bb30410847f8491354ce25809d412576f6400
 *   include/orbis/_types/pad.h 4e48eeba93631f57bc44e77632915b3c03016df2d19e5355fe693ca995be7839
 * The v0.5.4 git tag tree carries slightly newer header copies
 *   include/orbis/Pad.h        aba1a03c45155d6a4a926ee78f3cc8261a270e4254b6d0e4ba81b552e9448c0c
 *   include/orbis/_types/pad.h 4b71d30c7f070bd8574c0b9b5d00a876fa7767501aa033fbb67402fa871151fc
 * that rename the unused motion fields quat/vel/acell to
 * orientation/acceleration/angularVelocity. The fields read by ps4_input.cpp
 * are identical in both revisions.
 *
 * Only host tests include this file; PS4 builds use the toolchain sysroot
 * header. Keep declarations aligned with the pinned OpenOrbis release.
 */
#ifndef DG_TEST_ORBIS_PAD_H_
#define DG_TEST_ORBIS_PAD_H_

#include <stdint.h>

#define ORBIS_PAD_PORT_TYPE_STANDARD 0
#define ORBIS_PAD_PORT_TYPE_SPECIAL 2

#define ORBIS_PAD_DEVICE_CLASS_PAD 0
#define ORBIS_PAD_DEVICE_CLASS_GUITAR 1
#define ORBIS_PAD_DEVICE_CLASS_DRUMS 2

#define ORBIS_PAD_CONNECTION_TYPE_STANDARD 0
#define ORBIS_PAD_CONNECTION_TYPE_REMOTE 2

enum OrbisPadButton {
  ORBIS_PAD_BUTTON_L3 = 0x0002,
  ORBIS_PAD_BUTTON_R3 = 0x0004,
  ORBIS_PAD_BUTTON_OPTIONS = 0x0008,
  ORBIS_PAD_BUTTON_UP = 0x0010,
  ORBIS_PAD_BUTTON_RIGHT = 0x0020,
  ORBIS_PAD_BUTTON_DOWN = 0x0040,
  ORBIS_PAD_BUTTON_LEFT = 0x0080,

  ORBIS_PAD_BUTTON_L2 = 0x0100,
  ORBIS_PAD_BUTTON_R2 = 0x0200,
  ORBIS_PAD_BUTTON_L1 = 0x0400,
  ORBIS_PAD_BUTTON_R1 = 0x0800,

  ORBIS_PAD_BUTTON_TRIANGLE = 0x1000,
  ORBIS_PAD_BUTTON_CIRCLE = 0x2000,
  ORBIS_PAD_BUTTON_CROSS = 0x4000,
  ORBIS_PAD_BUTTON_SQUARE = 0x8000,

  ORBIS_PAD_BUTTON_TOUCH_PAD = 0x100000
};

#define ORBIS_PAD_MAX_TOUCH_NUM 2
#define ORBIS_PAD_MAX_DATA_NUM 0x40

typedef struct vec_float3 {
  float x;
  float y;
  float z;
} vec_float3;

typedef struct vec_float4 {
  float x;
  float y;
  float z;
  float w;
} vec_float4;

typedef struct stick {
  uint8_t x;
  uint8_t y;
} stick;

typedef struct analog {
  uint8_t l2;
  uint8_t r2;
} analog;

typedef struct OrbisPadTouch {
  uint16_t x, y;
  uint8_t finger;
  uint8_t pad[3];
} OrbisPadTouch;

typedef struct OrbisPadTouchData {
  uint8_t fingers;
  uint8_t pad1[3];
  uint32_t pad2;
  OrbisPadTouch touch[ORBIS_PAD_MAX_TOUCH_NUM];
} OrbisPadTouchData;

typedef struct OrbisPadData {
  uint32_t buttons;
  stick leftStick;
  stick rightStick;
  analog analogButtons;
  uint16_t padding;
  vec_float4 quat;
  vec_float3 vel;
  vec_float3 acell;
  OrbisPadTouchData touch;
  uint8_t connected;
  uint64_t timestamp;
  uint8_t ext[16];
  uint8_t count;
  uint8_t unknown[15];
} OrbisPadData;

typedef struct _OrbisPadInformation {
  float touchpadDensity;
  uint16_t touchResolutionX;
  uint16_t touchResolutionY;
  uint8_t stickDeadzoneL;
  uint8_t stickDeadzoneR;
  uint8_t connectionType;
  uint8_t count;
  int32_t connected;
  int32_t deviceClass;
  uint8_t unknown[8];
} OrbisPadInformation;

#ifdef __cplusplus
extern "C" {
#endif

int32_t scePadInit(void);
int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void *param);
int32_t scePadClose(int32_t handle);
int32_t scePadRead(int32_t handle, OrbisPadData *data, int32_t count);
int32_t scePadReadState(int32_t handle, OrbisPadData *data);
int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation *info);

#ifdef __cplusplus
}
#endif

#endif /* DG_TEST_ORBIS_PAD_H_ */
