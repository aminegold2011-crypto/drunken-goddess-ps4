// Unit tests for the recovered BCS_FitTextBlock three-pass scale solver.
// The expected vectors mirror tools/text/probe_fit_textblock.py
// `reference_vectors()` and analysis/text/fit_textblock_evidence.json.
#include <cmath>
#include <vector>

#include "test_framework.h"
#include "ui/runtime/fit_text_block.h"

using namespace dg::ui;

namespace {

FitTextParams make_params(float font, float bw, float bh, float nowrap_min,
                          float min_scale, bool pref)
{
    FitTextParams p;
    p.font_size_px = font;
    p.bound_w = bw;
    p.bound_h = bh;
    p.nowrap_min_scale = nowrap_min;
    p.min_scale = min_scale;
    p.no_wrap_preferred = pref;
    return p;
}

struct VectorExpect {
    FitTextParams params;
    float width_units;
    float height_units;
    bool ok;
    float scale;
    bool has_mode;
    int mode;
    bool remeasured;
    std::vector<float> calls;
};

void check_vector(const VectorExpect& e)
{
    std::vector<float> calls;
    FitTextResult res = solve_fit_textblock(
        e.params, [&](float scale_px, bool wrap, float wrap_width_px) {
            calls.push_back(scale_px);
            CHECK(!wrap || wrap_width_px > 0.0f);
            return Vec2f{scale_px * e.width_units, scale_px * e.height_units};
        });
    CHECK_EQ(res.ok, e.ok);
    CHECK_EQ(res.has_mode, e.has_mode);
    CHECK_EQ(res.mode, e.mode);
    CHECK_EQ(res.remeasured, e.remeasured);
    if (e.ok) {
        CHECK_NEAR(res.scale_px, e.scale, 1e-6);
    }
    CHECK_EQ(res.calls.size(), e.calls.size());
    CHECK_EQ(calls.size(), e.calls.size());
    const std::size_t n = std::min(res.calls.size(), e.calls.size());
    for (std::size_t i = 0; i < n; ++i) {
        CHECK_NEAR(res.calls[i], e.calls[i], 1e-6);
        CHECK_NEAR(calls[i], e.calls[i], 1e-6);
    }
}

}  // namespace

TEST_CASE("fit_textblock_reference_vectors")
{
    // 1. fits_at_full_size_nowrap
    check_vector(VectorExpect{
        make_params(24.0f, 300.0f, 100.0f, 0.8f, 0.6f, false), 10.0f, 4.0f,
        true, 24.0f, true, 0, true, {21.5f, 23.0f, 23.5f, 24.0f, 24.0f}});
    // 2. shrinks_to_grid_point_nowrap
    check_vector(VectorExpect{
        make_params(24.0f, 300.0f, 401.0f, 0.8f, 0.6f, false), 10.0f, 20.0f,
        true, 20.0f, true, 0, true, {21.5f, 20.0f, 20.5f, 20.0f}});
    // 3. fallback_to_wrap_pass1
    check_vector(VectorExpect{
        make_params(24.0f, 300.0f, 301.0f, 0.8f, 0.6f, false), 10.0f, 20.0f,
        true, 15.0f, true, 1, true,
        {21.5f, 20.0f, 19.2f, 19.0f, 16.0f, 14.5f, 15.0f, 15.5f, 15.0f}});
    // 4. nowrap_pref_deepens_pass0
    check_vector(VectorExpect{
        make_params(24.0f, 300.0f, 301.0f, 0.8f, 0.6f, true), 10.0f, 20.0f,
        true, 15.0f, true, 0, true,
        {19.0f, 16.0f, 14.5f, 15.0f, 15.5f, 15.0f}});
    // 5. dense_fallback_below_min_scale
    check_vector(VectorExpect{
        make_params(24.0f, 500.0f, 200.1f, 0.8f, 0.6f, false), 10.0f, 20.0f,
        true, 9.5f, true, 2, true,
        {21.5f, 20.0f, 19.2f, 19.0f, 16.0f, 14.5f, 14.4f, 9.0f, 11.5f, 10.0f, 9.5f, 9.5f}});
    // 6. no_fit_sets_mode2
    check_vector(VectorExpect{
        make_params(24.0f, 500.0f, 51.0f, 0.8f, 0.6f, false), 10.0f, 20.0f,
        false, 0.0f, true, 2, false,
        {21.5f, 20.0f, 19.2f, 19.0f, 16.0f, 14.5f, 14.4f, 9.0f, 6.0f, 4.5f, 4.0f}});
    // 7. zero_bound_short_circuit (invalid bound: no mode, no measure calls)
    check_vector(VectorExpect{
        make_params(24.0f, 0.0f, 100.0f, 0.8f, 0.6f, false), 10.0f, 4.0f,
        false, 0.0f, false, 2, false, {}});
    // 8. remeasure_elision
    FitTextParams elide = make_params(24.0f, 300.0f, 100.0f, 0.8f, 0.6f, false);
    elide.has_current = true;
    elide.current_scale = 24.0f;
    elide.current_wrap = false;
    check_vector(VectorExpect{
        elide, 10.0f, 4.0f, true, 24.0f, true, 0, false,
        {21.5f, 23.0f, 23.5f, 24.0f}});
}

TEST_CASE("fit_textblock_wrap_flag_and_width")
{
    bool saw_wrap = false;
    float wrap_width_seen = 0.0f;
    FitTextParams p = make_params(24.0f, 300.0f, 301.0f, 0.8f, 0.6f, false);
    FitTextResult res = solve_fit_textblock(p, [&](float scale_px, bool wrap, float wrap_width_px) {
        if (wrap) {
            saw_wrap = true;
            wrap_width_seen = wrap_width_px;
            // Wrapped layout: pretend 2 lines fit height.
            return Vec2f{scale_px * 5.0f, scale_px * 8.0f};
        }
        return Vec2f{scale_px * 10.0f, scale_px * 20.0f};
    });
    CHECK(res.ok);
    CHECK(res.wrap);
    CHECK_EQ(res.mode, 1);
    CHECK(saw_wrap);
    CHECK_NEAR(wrap_width_seen, 299.0f, 1e-6);  // bound_w - 1 px inset
}

TEST_CASE("fit_textblock_invalid_font_and_cache_mismatch")
{
    std::vector<float> calls;
    FitTextParams zero_font = make_params(0.0f, 300.0f, 100.0f, 0.8f, 0.6f, false);
    FitTextResult r = solve_fit_textblock(zero_font, [&](float s, bool, float) {
        calls.push_back(s);
        return Vec2f{s, s};
    });
    CHECK(!r.ok);
    CHECK(!r.has_mode);
    CHECK(calls.empty());

    // Previous scale differs -> trailing remeasure still occurs.
    FitTextParams p = make_params(24.0f, 300.0f, 100.0f, 0.8f, 0.6f, false);
    p.has_current = true;
    p.current_scale = 23.0f;
    p.current_wrap = false;
    FitTextResult r2 = solve_fit_textblock(p, [&](float s, bool, float) {
        return Vec2f{s * 10.0f, s * 4.0f};
    });
    CHECK(r2.ok);
    CHECK(r2.remeasured);
    CHECK_EQ(r2.calls.size(), static_cast<std::size_t>(5));

    // Previous flag differs -> trailing remeasure even with same scale.
    p.current_scale = 24.0f;
    p.current_wrap = true;
    FitTextResult r3 = solve_fit_textblock(p, [&](float s, bool, float) {
        return Vec2f{s * 10.0f, s * 4.0f};
    });
    CHECK(r3.ok);
    CHECK(r3.remeasured);
}

TEST_CASE("fit_textblock_culture_matching")
{
    CHECK(culture_matches_languages("ja", {"ja", "zh"}));
    CHECK(culture_matches_languages("ja-JP", {"ja", "zh"}));
    CHECK(culture_matches_languages("zh-Hans", {"ja", "zh"}));
    CHECK(culture_matches_languages("zh-Hant", {"ja", "zh"}));
    CHECK(culture_matches_languages("th", {"ja", "zh", "th"}));
    CHECK(culture_matches_languages("JA_jp", {"ja"}));
    CHECK(!culture_matches_languages("en", {"ja", "zh"}));
    CHECK(!culture_matches_languages("", {"ja", "zh"}));
    CHECK(!culture_matches_languages("th", {"ja", "zh"}));
}
