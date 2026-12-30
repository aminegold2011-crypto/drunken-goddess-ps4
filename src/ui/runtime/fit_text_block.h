// Recovered BCS_FitTextBlock scale-to-box solver (task p35).
//
// Ports the three-pass solver wrapper @ 0x144e901a0 and candidate/solver
// @ 0x144e8f780 of the original shipping executable. See
// docs/text/fit_textblock.md and analysis/text/fit_textblock_evidence.json.
// Reference vectors live in tools/text/probe_fit_textblock.py and are repeated
// as unit-test vectors in src/ui/tests/test_fit_text_block.cpp.
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "ui/runtime/ui_types.h"

namespace dg::ui {

constexpr float kFitSolverEpsilon = 9.99999993922529e-09f;  // 0x14693de04
constexpr float kFitEpsilon = 9.999999747378752e-05f;       // 0x1469262b8
constexpr float kFitMinSize = 4.0f;                         // 0x1469263ac
constexpr float kFitScaleStep = 0.5f;                       // 0x14692631c

struct FitTextParams {
    // ctx[+0x58] base font size in design-space pixels (> 0 required).
    float font_size_px = 0.0f;
    // ctx[+0x9c] / ctx[+0xa0]: available box before the wrapper's 1 px inset.
    float bound_w = 0.0f;
    float bound_h = 0.0f;
    // ctx[+0xa8] widget +0x34c NoWrapMinScale (default 0.8).
    float nowrap_min_scale = 0.8f;
    // ctx[+0xac] widget +0x350 MinScale (default 0.6).
    float min_scale = 0.6f;
    // ctx[+0xb1] active culture is in NoWrapPreferredLanguages (+0x358).
    bool no_wrap_preferred = false;
    // Optional previous chosen scale / wrap flag (ctx[+0x18] / ctx[+0x20]).
    // When unchanged after a search, the final re-measure is elided.
    bool has_current = false;
    float current_scale = 0.0f;
    bool current_wrap = false;
};

struct FitTextResult {
    bool ok = false;
    // False only when the wrapper short-circuited on invalid bounds/font size.
    bool has_mode = false;
    // 0 = pass0 no-wrap, 1 = pass1 wrap, 2 = pass2 dense wrap / no fit.
    int mode = 2;
    // Chosen absolute font size in design-space pixels (valid when ok).
    float scale_px = 0.0f;
    bool wrap = false;  // dl: wrap at max(bound_w - 1, 0) when true
    bool remeasured = false;
    // Recorded measure calls (scale_px, wrap), for evidence/parity vectors.
    std::vector<float> calls;
};

// measure(scale_px, wrap, wrap_width_px) returns the measured text size in
// design-space pixels. `wrap_width_px` is > 0 only when `wrap` is true.
using FitMeasureFn =
    std::function<Vec2f(float scale_px, bool wrap, float wrap_width_px)>;

FitTextResult solve_fit_textblock(const FitTextParams& params,
                                  const FitMeasureFn& measure);

// True when `culture` matches any entry of a widget's NoWrapPreferredLanguages
// list. Comparison is case-insensitive and accepts a matching primary language
// subtag (e.g. culture "ja-JP" matches "ja", "zh-Hans" matches "zh"); the
// original compares the active culture against the list (see
// docs/text/fit_textblock.md). Exact culture matches also succeed.
bool culture_matches_languages(const std::string& culture,
                               const std::vector<std::string>& languages);

}  // namespace dg::ui
