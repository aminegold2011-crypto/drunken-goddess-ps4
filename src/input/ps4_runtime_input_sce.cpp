#include "input/ps4_runtime_input_sce.hpp"

#include <utility>

#include "input/ps4_input_sce.hpp"
#include "input/ps4_user_service_sce.hpp"

namespace dg::input {

Ps4RuntimeInput::Ps4RuntimeInput(Ps4InputIntegrationConfig config)
    : user_source_(make_sce_user_service_source()),
      pad_source_(make_sce_pad_source()),
      integration_(*pad_source_, *user_source_, std::move(config)) {}

Ps4RuntimeInput::~Ps4RuntimeInput() { stop(); }

bool Ps4RuntimeInput::start() { return integration_.start(); }
void Ps4RuntimeInput::stop() { integration_.stop(); }
bool Ps4RuntimeInput::poll() { return integration_.poll(); }
bool Ps4RuntimeInput::poll(double dt_seconds) {
  return integration_.poll(dt_seconds);
}
void Ps4RuntimeInput::set_action_set(ActionSetId set) {
  integration_.set_action_set(set);
}
void Ps4RuntimeInput::set_search_controls(bool enabled) {
  integration_.set_search_controls(enabled);
}
ActionSetId Ps4RuntimeInput::action_set() const {
  return integration_.action_set();
}
const FrameState& Ps4RuntimeInput::state() const {
  return integration_.state();
}
bool Ps4RuntimeInput::connected() const { return integration_.connected(); }

std::unique_ptr<RuntimeInput> make_ps4_runtime_input(
    Ps4InputIntegrationConfig config) {
  return std::make_unique<Ps4RuntimeInput>(std::move(config));
}

}  // namespace dg::input
