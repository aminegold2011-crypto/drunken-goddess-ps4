// Deterministic deadzone helpers.
#pragma once

#include "input/raw_input.hpp"

namespace dg::input {

// Clamp both axes to [-1, 1]; non-finite values become 0.
Stick clamp_stick(Stick raw);

// Radial deadzone with rescaling:
//   |raw| <= inner            -> (0, 0)
//   inner < |raw| < outer     -> direction preserved, magnitude rescaled to
//                                (|raw| - inner) / (outer - inner)
//   |raw| >= outer            -> unit vector in the raw direction
// If outer <= inner, any magnitude above inner maps to a unit vector.
Stick apply_radial_deadzone(Stick raw, float inner, float outer);

// Trigger deadzone: values <= threshold become 0 and the remaining range is
// rescaled to [0, 1]. Input is clamped to [0, 1].
float apply_trigger_deadzone(float raw, float threshold);

}  // namespace dg::input
