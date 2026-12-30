#include "ui/runtime/fit_text_block.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace dg::ui {

namespace {

// Mirrors the Python reference probe (tools/text/probe_fit_textblock.py) and
// the original SSE cvtss2si (round half to even) plus arithmetic `sar 1`.
int32_t round_half_even_i32(float value)
{
    return static_cast<int32_t>(std::nearbyint(value));
}

int32_t sar1(int32_t value)
{
    if (value >= 0) {
        return value >> 1;
    }
    const uint32_t magnitude = static_cast<uint32_t>(-(value + 1)) + 1u;
    return -static_cast<int32_t>((magnitude + 1u) >> 1);
}

std::vector<float> generate_candidates(float base, float upper, float lower,
                                       bool sil, int mode)
{
    std::vector<float> cands;
    bool fallback = false;
    const float floor_bound = lower - kFitEpsilon;

    if (mode == 2) {
        float t = ((base - upper) * 2.0f) * 2.0f;
        t = t - kFitScaleStep;
        int32_t k = sar1(round_half_even_i32(t));
        k += 1;
        for (;;) {
            const float cand = base - static_cast<float>(k) * kFitScaleStep;
            if (!(cand >= floor_bound)) {
                fallback = true;
                break;
            }
            cands.push_back(cand);
            k += 1;
            const float next = base - static_cast<float>(k) * kFitScaleStep;
            if (!(next >= floor_bound)) {
                if ((lower + kFitEpsilon) < cands.back()) {
                    fallback = true;
                }
                break;
            }
        }
    } else {
        if (upper < floor_bound) {
            fallback = true;
        } else {
            float cand = upper;
            for (;;) {
                if (!((!sil) && std::fabs(cand - upper) <= kFitSolverEpsilon)) {
                    cands.push_back(cand);
                }
                cand = cand + (-kFitScaleStep);
                if (!(cand >= floor_bound)) {
                    break;
                }
            }
            if (cands.empty()) {
                fallback = true;
            } else if ((lower + kFitEpsilon) < cands.back()) {
                fallback = true;
            }
        }
    }

    if (fallback) {
        if (sil) {
            cands.push_back(lower);
        } else if (!(lower >= (upper - kFitEpsilon))) {
            cands.push_back(lower);
        }
    }
    return cands;
}

struct PassResult {
    bool ok = false;
    float scale_px = 0.0f;
    bool remeasured = false;
    std::vector<float> calls;
};

PassResult solve_pass(const FitMeasureFn& measure, float avail_w, float avail_h,
                      float base, float upper, float lower, bool dl, bool sil,
                      int mode, const FitTextParams& params)
{
    PassResult out;
    const std::vector<float> cands =
        generate_candidates(base, upper, lower, sil, mode);
    if (cands.empty()) {
        return out;
    }

    std::size_t lo = 0;
    std::size_t hi = cands.size();
    const float wrap_width = dl ? avail_w : 0.0f;
    while (lo < hi) {
        const std::size_t mid = (lo + hi) / 2;
        const Vec2f measured = measure(cands[mid], dl, wrap_width);
        out.calls.push_back(cands[mid]);
        const bool fits = (avail_w >= measured.x) && (avail_h >= measured.y);
        if (fits) {
            hi = mid;
        } else {
            lo = mid + 1;
        }
    }
    if (lo == cands.size()) {
        return out;
    }

    const float chosen = cands[lo];
    bool remeasure = true;
    if (params.has_current) {
        if (std::fabs(params.current_scale - chosen) <= kFitSolverEpsilon &&
            params.current_wrap == dl) {
            remeasure = false;
        }
    }
    if (remeasure) {
        (void)measure(chosen, dl, wrap_width);
        out.calls.push_back(chosen);
    }
    out.ok = true;
    out.scale_px = chosen;
    out.remeasured = remeasure;
    return out;
}

std::string normalize_tag(const std::string& tag)
{
    std::string out;
    out.reserve(tag.size());
    for (unsigned char c : tag) {
        if (c == '_') {
            out.push_back('-');
        } else if (c >= 'A' && c <= 'Z') {
            out.push_back(static_cast<char>(c - 'A' + 'a'));
        } else if (c != ' ') {
            out.push_back(static_cast<char>(c));
        }
    }
    return out;
}

std::string primary_subtag(const std::string& normalized)
{
    const std::size_t pos = normalized.find('-');
    return pos == std::string::npos ? normalized : normalized.substr(0, pos);
}

}  // namespace

bool culture_matches_languages(const std::string& culture,
                               const std::vector<std::string>& languages)
{
    const std::string c = normalize_tag(culture);
    if (c.empty()) {
        return false;
    }
    const std::string c_primary = primary_subtag(c);
    for (const std::string& raw : languages) {
        const std::string lang = normalize_tag(raw);
        if (lang.empty()) {
            continue;
        }
        if (c == lang) {
            return true;
        }
        if (c_primary == primary_subtag(lang)) {
            return true;
        }
    }
    return false;
}

FitTextResult solve_fit_textblock(const FitTextParams& params,
                                  const FitMeasureFn& measure)
{
    FitTextResult out;
    const float font = params.font_size_px;
    const float bw = params.bound_w;
    const float bh = params.bound_h;
    if (!(font > 0.0f) || !(bw > 0.0f) || !(bh > 0.0f)) {
        return out;
    }
    const float avail_w = std::max(bw - 1.0f, 0.0f);
    const float avail_h = std::max(bh - 1.0f, 0.0f);
    const float min4 = std::min(font, kFitMinSize);

    const auto clamp_scale = [&](float frac) {
        frac = std::min(frac, 1.0f);
        frac = std::max(frac, 0.0f);
        float size = frac * font;
        size = std::min(size, font);
        size = std::max(size, min4);
        return size;
    };
    const float nowrap_min_px = clamp_scale(params.nowrap_min_scale);
    const float min_scale_px = clamp_scale(params.min_scale);
    const float pass0_lower =
        params.no_wrap_preferred ? min_scale_px : nowrap_min_px;

    struct Pass {
        float upper;
        float lower;
        bool dl;
        bool sil;
        int mode;
    };
    const Pass passes[3] = {
        {font, pass0_lower, false, true, 0},
        {font, min_scale_px, true, true, 1},
        {min_scale_px, min4, true, false, 2},
    };

    for (const Pass& pass : passes) {
        if (pass.mode == 2) {
            // 0x144e906c4..0x144e906d3: pass 2 is gated on min_scale_px > min4+eps.
            if (!(min_scale_px > (min4 + kFitEpsilon))) {
                out.has_mode = true;
                out.mode = 2;
                return out;
            }
        }
        PassResult res = solve_pass(measure, avail_w, avail_h, font, pass.upper,
                                    pass.lower, pass.dl, pass.sil, pass.mode,
                                    params);
        out.calls.insert(out.calls.end(), res.calls.begin(), res.calls.end());
        if (res.ok) {
            out.ok = true;
            out.has_mode = true;
            out.mode = pass.mode;
            out.scale_px = res.scale_px;
            out.wrap = pass.dl;
            out.remeasured = res.remeasured;
            return out;
        }
    }
    out.has_mode = true;
    out.mode = 2;
    return out;
}

}  // namespace dg::ui
