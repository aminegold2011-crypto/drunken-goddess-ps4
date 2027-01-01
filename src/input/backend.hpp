// Polling interface implemented by host/platform/scripted input backends.
#pragma once

#include "input/raw_input.hpp"

namespace dg::input {

class InputBackend {
 public:
  virtual ~InputBackend() = default;

  // Fill `out` with the current raw sample. Returns true when a fresh sample
  // was produced, false when the backend has no sample (exhausted/not ready);
  // in the false case `out` must be left as an idle frame.
  virtual bool poll(RawInputFrame& out) = 0;
};

}  // namespace dg::input
