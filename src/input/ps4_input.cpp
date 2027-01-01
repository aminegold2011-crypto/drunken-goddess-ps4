// PS4 OpenOrbis scePad implementation of dg::input::Ps4PadSource.
//
// Compiled only for PS4 targets (DG_TARGET_PS4 / CMAKE_SYSTEM_NAME=Orbis /
// DG_PLATFORM_TARGET=ps4) by src/input/CMakeLists.txt. Host tests compile this
// same translation unit against tests/input/fake_orbis/orbis/Pad.h and link
// tests/input/fake_sce_pad.cpp so the field-copy and call sequence are covered
// without an SDK.
//
// OpenOrbis v0.5.4 release toolchain citations (toolchain-llvm-18.tar.gz,
// SHA-256 3c7cd5bb593ca74fa1c13fd59f3938dc0fc07985167f7275063019e63abe4526;
// the sysroot pinned by .github/workflows/build-ps4.yml):
//   include/orbis/Pad.h:22  int32_t scePadInit(void);
//   include/orbis/Pad.h:23  int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void *param);
//   include/orbis/Pad.h:25  int32_t scePadClose(int32_t handle);
//   include/orbis/Pad.h:26  int32_t scePadRead(int32_t handle, OrbisPadData *data, int32_t count);
//   include/orbis/Pad.h:27  int32_t scePadReadState(int32_t handle, OrbisPadData *data);
//   include/orbis/Pad.h:30  int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation *info);
//   include/orbis/_types/pad.h:83-98  OrbisPadData fields
//   samples/input/Makefile:8          LIBS := ... -lScePad ...
//   lib/libScePad.so                  exports the six named symbols (readelf -sW)
// The same declarations/lines exist in the v0.5.4 git tag tree headers (Pad.h
// SHA-256 aba1a03c...); the tag only differs in unused motion-field names and
// adds two reversed declarations after line 35.
// Reference NIDs for the same imports (idc/ps4libdoc 5.05,
// system/common/lib/libScePad.sprx.json, SHA-256
// 91c382b925809da4e60c02322002a2d2e45b995d9528ecb3840a3f5cf336dc2b; the
// database ref 5.05 consumed by the OpenOrbis stub-generation workflow):
//   scePadInit                     0x86FD65BA226BA903
//   scePadOpen                     0xC64D0071AACFDD5E
//   scePadClose                    0xEA77207B9FA5E50B
//   scePadRead                     0xAB570735F1B270B2
//   scePadReadState                0x6277605EA41557B7
//   scePadGetControllerInformation 0x8233FDFCA433A149
#include "input/ps4_input_sce.hpp"

#include <orbis/Pad.h>

namespace dg::input {
namespace {

static_assert(kPs4PadPortTypeStandard == ORBIS_PAD_PORT_TYPE_STANDARD,
              "Ps4BackendConfig port_type must match OpenOrbis Pad.h");
static_assert(kPs4PadPortTypeSpecial == ORBIS_PAD_PORT_TYPE_SPECIAL,
              "Ps4PadPortTypeSpecial must match OpenOrbis Pad.h");

class ScePadSource final : public Ps4PadSource {
 public:
  std::int32_t init() override {
    return scePadInit();
  }

  std::int32_t open(std::int32_t user_id, std::int32_t port_type,
                    std::int32_t index) override {
    return scePadOpen(user_id, port_type, index, nullptr);
  }

  std::int32_t read(std::int32_t handle, Ps4PadReadApi api,
                    Ps4PadSample& out) override {
    out = Ps4PadSample{};
    OrbisPadData state{};
    const std::int32_t rc =
        (api == Ps4PadReadApi::Read) ? scePadRead(handle, &state, 1)
                                     : scePadReadState(handle, &state);
    if (rc != 0) {
      return rc;
    }
    out.buttons = state.buttons;
    out.left_x = state.leftStick.x;
    out.left_y = state.leftStick.y;
    out.right_x = state.rightStick.x;
    out.right_y = state.rightStick.y;
    out.l2 = state.analogButtons.l2;
    out.r2 = state.analogButtons.r2;
    out.connected = state.connected != 0;
    // c07 section 3.2: the motion fields (quat/vel/acell in the release
    // tarball headers, orientation/acceleration/angularVelocity in the v0.5.4
    // git tag headers) and state.touch are intentionally not sampled; no
    // shipped VDF action binds motion or touchpad input.
    return 0;
  }

  std::int32_t close(std::int32_t handle) override {
    return scePadClose(handle);
  }

  std::int32_t get_controller_info(std::int32_t handle,
                                   Ps4ControllerInfo& out) override {
    OrbisPadInformation info{};
    const std::int32_t rc = scePadGetControllerInformation(handle, &info);
    if (rc != 0) {
      return rc;
    }
    out.touchpad_density = info.touchpadDensity;
    out.touch_resolution_x = info.touchResolutionX;
    out.touch_resolution_y = info.touchResolutionY;
    out.stick_deadzone_l = info.stickDeadzoneL;
    out.stick_deadzone_r = info.stickDeadzoneR;
    out.connection_type = info.connectionType;
    out.count = info.count;
    out.connected = info.connected;
    out.device_class = info.deviceClass;
    return 0;
  }
};

}  // namespace

std::unique_ptr<Ps4PadSource> make_sce_pad_source() {
  return std::make_unique<ScePadSource>();
}

}  // namespace dg::input
