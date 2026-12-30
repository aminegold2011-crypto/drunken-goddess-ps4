// PS4 scePad / UserService cookbook snippet: resolve the initial user, init
// and open the first DualShock 4, read state, LED/vibration, close.
//
// Compile-checked against OpenOrbis v0.5.4 <orbis/Pad.h>,
// <orbis/_types/pad.h>, <orbis/UserService.h> and <orbis/_types/user.h>
// (console-PENDING). Mirrors
//   - samples/input/input/controller.cpp (init/open/read sequence)
//   - src/input/ps4_input.cpp (ScePadSource), ps4_user_service_sce.cpp,
//     ps4_input_core.hpp (BUTTON/ROTATE mapping, ReadState vs Read question)
//   - docs/ps4/input_ps4.md (c07 pin table and OpenOrbis citations).
//
// Pins: OpenOrbis toolchain v0.5.4
//   Pad.h SHA-256 b2964a4f42d25fbf77a44ab13a1bb30410847f8491354ce25809d412576f6400
// Link libraries: -lScePad -lSceUserService -lkernel.
#include <orbis/Pad.h>
#include <orbis/UserService.h>

#include <cstdint>
#include <cstring>

static_assert(ORBIS_PAD_PORT_TYPE_STANDARD == 0, "standard port constant changed");
static_assert(ORBIS_PAD_BUTTON_CROSS == 0x4000, "CROSS mask changed");
static_assert(ORBIS_PAD_BUTTON_CIRCLE == 0x2000, "CIRCLE mask changed");
static_assert(ORBIS_PAD_BUTTON_SQUARE == 0x8000, "SQUARE mask changed");
static_assert(ORBIS_PAD_BUTTON_TRIANGLE == 0x1000, "TRIANGLE mask changed");
static_assert(ORBIS_PAD_BUTTON_OPTIONS == 0x0008, "OPTIONS mask changed");
static_assert(ORBIS_PAD_BUTTON_UP == 0x0010 && ORBIS_PAD_BUTTON_RIGHT == 0x0020 &&
                  ORBIS_PAD_BUTTON_DOWN == 0x0040 && ORBIS_PAD_BUTTON_LEFT == 0x0080,
              "D-pad masks changed");
static_assert(ORBIS_PAD_BUTTON_L1 == 0x0400 && ORBIS_PAD_BUTTON_R1 == 0x0800 &&
                  ORBIS_PAD_BUTTON_L2 == 0x0100 && ORBIS_PAD_BUTTON_R2 == 0x0200,
              "shoulder/trigger masks changed");
static_assert(ORBIS_USER_SERVICE_USER_ID_SYSTEM == 0xFF, "system user id changed");
static_assert(ORBIS_PAD_MAX_TOUCH_NUM == 2, "touch count changed");

// Plain copy of the fields the game's Steam Input mapping actually consumes
// (docs/ps4/runtime_constraints.md section 7, ps4_pad_hook.hpp): buttons
// bitmask, four stick bytes (0..255, 128 = centre), two analog trigger bytes,
// connected flag and timestamp. Touch/gyro/acceleration are not bound by the
// shipped VDF action sets.
struct DgCookbookPadState {
  uint32_t buttons;
  uint8_t left_x;
  uint8_t left_y;
  uint8_t right_x;
  uint8_t right_y;
  uint8_t l2;
  uint8_t r2;
  uint8_t connected;
  uint64_t timestamp;
};

namespace {

void copy_pad_state(const OrbisPadData& in, DgCookbookPadState* out) {
  out->buttons = in.buttons;
  out->left_x = in.leftStick.x;
  out->left_y = in.leftStick.y;
  out->right_x = in.rightStick.x;
  out->right_y = in.rightStick.y;
  out->l2 = in.analogButtons.l2;
  out->r2 = in.analogButtons.r2;
  out->connected = in.connected != 0 ? 1u : 0u;
  out->timestamp = in.timestamp;
}

}  // namespace

// Resolves the first logged-in user. Use the returned id for scePadOpen; all
// users fail with ORBIS_USER_SERVICE_USER_ID_INVALID (-1) if none is logged in.
extern "C" int32_t dg_cookbook_user_service_get_initial_user(int32_t* out_user_id) {
  if (out_user_id == nullptr) {
    return static_cast<int32_t>(0x80020016u);  // EINVAL-like; caller bug
  }
  *out_user_id = ORBIS_USER_SERVICE_USER_ID_INVALID;
  OrbisUserServiceInitializeParams params;
  std::memset(&params, 0, sizeof(params));
  params.priority = ORBIS_KERNEL_PRIO_FIFO_LOWEST;
  const int32_t init_rc = sceUserServiceInitialize(&params);
  // ALREADY_INIT-style returns are not documented in OpenOrbis headers; keep
  // the sample convention and still attempt GetInitialUser.
  (void)init_rc;
  int32_t resolved = ORBIS_USER_SERVICE_USER_ID_INVALID;
  const int32_t rc = sceUserServiceGetInitialUser(&resolved);
  if (rc == 0) {
    *out_user_id = resolved;
  }
  return rc;
}

// Calls scePadInit() and opens the first standard DualShock 4 for user_id.
// Pass user_id < 0 to resolve it via dg_cookbook_user_service_get_initial_user.
// Returns the pad handle (>= 0) or a negative error code. A caller that gets a
// read failure should close and retry open with backoff (ps4_input_core.hpp
// uses 60 frames) and feed neutral input while disconnected.
extern "C" int32_t dg_cookbook_pad_open(int32_t user_id) {
  if (user_id < 0) {
    const int32_t urc = dg_cookbook_user_service_get_initial_user(&user_id);
    if (urc != 0 || user_id < 0) {
      return urc != 0 ? urc : ORBIS_USER_SERVICE_USER_ID_INVALID;
    }
  }
  const int32_t init_rc = scePadInit();
  if (init_rc != 0) {
    return init_rc;
  }
  // OpenOrbis samples/input passes literal ORBIS_PAD_PORT_TYPE_STANDARD (0)
  // and index 0; param is NULL.
  return scePadOpen(user_id, ORBIS_PAD_PORT_TYPE_STANDARD, 0, nullptr);
}

// Polls one state with scePadReadState(handle, &data). Returns 0 and fills
// *out on success, or the negative SDK error code. Note: Pad.md claims
// scePadReadState is button-only while the OpenOrbis sample reads buttons and
// analog fields from it; if sticks/triggers stay zero on hardware, switch to
// scePadRead(handle, &data, 1) (the repo keeps both behind Ps4PadReadApi).
extern "C" int32_t dg_cookbook_pad_read_state(int32_t handle, DgCookbookPadState* out) {
  if (out == nullptr) {
    return static_cast<int32_t>(0x80020016u);
  }
  std::memset(out, 0, sizeof(*out));
  OrbisPadData data;
  std::memset(&data, 0, sizeof(data));
  const int32_t rc = scePadReadState(handle, &data);
  if (rc != 0) {
    return rc;
  }
  copy_pad_state(data, out);
  return 0;
}

// Full-state read variant: count == 1 reads one OrbisPadData record.
extern "C" int32_t dg_cookbook_pad_read(int32_t handle, DgCookbookPadState* out) {
  if (out == nullptr) {
    return static_cast<int32_t>(0x80020016u);
  }
  std::memset(out, 0, sizeof(*out));
  OrbisPadData data;
  std::memset(&data, 0, sizeof(data));
  const int32_t rc = scePadRead(handle, &data, 1);
  if (rc != 0) {
    return rc;
  }
  copy_pad_state(data, out);
  return 0;
}

// Optional diagnostics: controller class/capability info. Fills *out with the
// raw OpenOrbis struct; failures are non-fatal for input polling.
extern "C" int32_t dg_cookbook_pad_get_info(int32_t handle, OrbisPadInformation* out) {
  if (out == nullptr) {
    return static_cast<int32_t>(0x80020016u);
  }
  std::memset(out, 0, sizeof(*out));
  return scePadGetControllerInformation(handle, out);
}

// DS4 lightbar (RGB) and vibration (large/small motor 0..255). Both are
// optional; the repo does not depend on their return values for gameplay.
extern "C" int32_t dg_cookbook_pad_set_led(int32_t handle, uint8_t r, uint8_t g,
                                           uint8_t b) {
  OrbisPadColor color;
  color.r = r;
  color.g = g;
  color.b = b;
  color.a = 0xFF;
  return scePadSetLightBar(handle, &color);
}

extern "C" int32_t dg_cookbook_pad_set_vibration(int32_t handle, uint8_t large_motor,
                                                 uint8_t small_motor) {
  OrbisPadVibeParam param;
  param.lgMotor = large_motor;
  param.smMotor = small_motor;
  return scePadSetVibration(handle, &param);
}

extern "C" int32_t dg_cookbook_pad_close(int32_t handle) {
  if (handle < 0) {
    return 0;
  }
  return scePadClose(handle);
}
