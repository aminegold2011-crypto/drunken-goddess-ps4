// PS4-only OpenOrbis glue for the isolated runtime input hook (task r26).
//
// Ps4RuntimeInput owns make_sce_user_service_source() and make_sce_pad_source()
// and exposes their Ps4InputIntegration adapter through the SDK-free
// dg::input::RuntimeInput interface. r11's runtime only needs
// input/runtime_input.hpp for the loop contract; on PS4 targets it can obtain
// this implementation with make_ps4_runtime_input().
//
// Compiled only when DG_INPUT_BUILD_PS4_SCE_PAD is ON (src/input/CMakeLists.txt
// links ScePad + SceUserService); host tests compile it against
// tests/input/fake_orbis headers + fake_sce_{pad,user_service}.cpp.
#pragma once

#include <memory>

#include "input/ps4_input_integration.hpp"
#include "input/runtime_input.hpp"

namespace dg::input {

class Ps4RuntimeInput final : public RuntimeInput {
 public:
  explicit Ps4RuntimeInput(Ps4InputIntegrationConfig config = {});
  ~Ps4RuntimeInput() override;

  Ps4RuntimeInput(const Ps4RuntimeInput&) = delete;
  Ps4RuntimeInput& operator=(const Ps4RuntimeInput&) = delete;

  bool start() override;
  void stop() override;
  bool poll() override;
  bool poll(double dt_seconds) override;
  void set_action_set(ActionSetId set) override;
  void set_search_controls(bool enabled) override;
  ActionSetId action_set() const override;
  const FrameState& state() const override;
  bool connected() const override;

  Ps4InputIntegration& integration() { return integration_; }
  const Ps4InputIntegration& integration() const { return integration_; }

 private:
  // Declaration order guarantees destruction order: integration_ holds
  // references to the two sources and is destroyed first.
  std::unique_ptr<Ps4UserServiceSource> user_source_;
  std::unique_ptr<Ps4PadSource> pad_source_;
  Ps4InputIntegration integration_;
};

std::unique_ptr<RuntimeInput> make_ps4_runtime_input(
    Ps4InputIntegrationConfig config = {});

}  // namespace dg::input
