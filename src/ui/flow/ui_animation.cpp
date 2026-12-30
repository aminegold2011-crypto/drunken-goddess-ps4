#include "ui/flow/ui_animation.h"

#include <algorithm>
#include <cmath>

namespace dg::ui::flow {

namespace {

AnimInterp parse_interp(const std::string& raw)
{
    if (raw == "RCIM_Linear") {
        return AnimInterp::Linear;
    }
    if (raw == "RCIM_Constant") {
        return AnimInterp::Constant;
    }
    if (raw == "RCIM_Cubic") {
        return AnimInterp::Cubic;
    }
    if (raw == "RCIM_None" || raw.empty()) {
        return AnimInterp::None;
    }
    return AnimInterp::Cubic;
}

double read_tick_resolution(const JsonValue& channel)
{
    const JsonValue* res = channel.find("tick_resolution");
    if (res == nullptr || !res->is_object()) {
        return 60000.0;
    }
    const double num = res->get_number("numerator", 60000.0);
    const double den = res->get_number("denominator", 1.0);
    if (num <= 0.0 || den <= 0.0) {
        return 60000.0;
    }
    return num / den;
}

AnimCurve parse_curve(const JsonValue& channel)
{
    AnimCurve curve;
    curve.default_value = channel.get_number("default_value", 0.0);
    curve.has_default = channel.get_bool("has_default_value", false);
    const JsonValue* keys = channel.find("keys");
    if (keys == nullptr || !keys->is_array()) {
        return curve;
    }
    for (const JsonValue& k : keys->array_items) {
        if (!k.is_object()) {
            continue;
        }
        AnimKey key;
        key.frame = k.get_number("frame", 0.0);
        key.value = k.get_number("value", 0.0);
        key.interp = parse_interp(k.get_string("interp_mode", "RCIM_Cubic"));
        curve.keys.push_back(key);
    }
    std::stable_sort(curve.keys.begin(), curve.keys.end(),
                     [](const AnimKey& a, const AnimKey& b) { return a.frame < b.frame; });
    return curve;
}

const JsonValue* find_channel(const JsonValue& channels, const char* name)
{
    const JsonValue* arr = channels.find(name);
    if (arr == nullptr || !arr->is_array() || arr->array_items.empty()) {
        return nullptr;
    }
    const JsonValue& first = arr->array_items.front();
    return first.is_object() ? &first : nullptr;
}

AnimCurve channel_curve(const JsonValue& channels, const char* name, int index)
{
    const JsonValue* arr = channels.find(name);
    if (arr == nullptr || !arr->is_array()) {
        return AnimCurve{};
    }
    if (index < 0 || index >= static_cast<int>(arr->array_items.size())) {
        return AnimCurve{};
    }
    const JsonValue& ch = arr->array_items[static_cast<std::size_t>(index)];
    if (!ch.is_object()) {
        return AnimCurve{};
    }
    return parse_curve(ch);
}

double read_curve_tick(const JsonValue& channels, const char* name)
{
    const JsonValue* arr = channels.find(name);
    if (arr == nullptr || !arr->is_array() || arr->array_items.empty()) {
        return 60000.0;
    }
    const JsonValue& ch = arr->array_items.front();
    return ch.is_object() ? read_tick_resolution(ch) : 60000.0;
}

AnimInterp prev_interp(const std::vector<AnimKey>& keys, std::size_t i)
{
    if (i == 0) {
        return AnimInterp::Cubic;
    }
    return keys[i - 1].interp;
}

double tangent(const std::vector<AnimKey>& keys, std::size_t i)
{
    const std::size_t n = keys.size();
    if (i == 0 || i + 1 >= n) {
        return 0.0;
    }
    const double dt_prev = keys[i].frame - keys[i - 1].frame;
    const double dt_next = keys[i + 1].frame - keys[i].frame;
    if (dt_prev <= 0.0 || dt_next <= 0.0) {
        return 0.0;
    }
    const double d_prev = (keys[i].value - keys[i - 1].value) / dt_prev;
    const double d_next = (keys[i + 1].value - keys[i].value) / dt_next;
    if (d_prev * d_next <= 0.0) {
        return 0.0;
    }
    // Monotone auto tangent: harmonic mean of neighbouring slopes.
    return 2.0 * d_prev * d_next / (d_prev + d_next);
}

double hermite(double v0, double v1, double m0, double m1, double dt, double u)
{
    const double u2 = u * u;
    const double u3 = u2 * u;
    const double h00 = 2.0 * u3 - 3.0 * u2 + 1.0;
    const double h10 = u3 - 2.0 * u2 + u;
    const double h01 = -2.0 * u3 + 3.0 * u2;
    const double h11 = u3 - u2;
    return h00 * v0 + h10 * dt * m0 + h01 * v1 + h11 * dt * m1;
}

std::string widget_name_for_binding(const JsonValue& anim, const JsonValue& binding)
{
    const std::string name = binding.get_string("widget_name", "");
    if (!name.empty()) {
        return name;
    }
    const std::string guid = binding.get_string("object_guid", "");
    if (guid.empty()) {
        return {};
    }
    const JsonValue* bindings = anim.find("animation_bindings");
    if (bindings != nullptr && bindings->is_array()) {
        for (const JsonValue& b : bindings->array_items) {
            if (b.is_object() && b.get_string("animation_guid", "") == guid) {
                return b.get_string("widget_name", "");
            }
        }
    }
    return {};
}

}  // namespace

double AnimCurve::sample(double frame) const
{
    if (keys.empty()) {
        return default_value;
    }
    if (keys.size() == 1 || frame <= keys.front().frame) {
        return keys.front().value;
    }
    if (frame >= keys.back().frame) {
        return keys.back().value;
    }
    for (std::size_t i = 0; i + 1 < keys.size(); ++i) {
        const AnimKey& a = keys[i];
        const AnimKey& b = keys[i + 1];
        if (frame < a.frame || frame > b.frame) {
            continue;
        }
        const double dt = b.frame - a.frame;
        if (dt <= 0.0) {
            return b.value;
        }
        const double u = (frame - a.frame) / dt;
        switch (a.interp) {
        case AnimInterp::Constant:
        case AnimInterp::None:
            return a.value;
        case AnimInterp::Linear:
            return a.value + (b.value - a.value) * u;
        case AnimInterp::Cubic:
        default:
            return hermite(a.value, b.value, tangent(keys, i), tangent(keys, i + 1), dt, u);
        }
    }
    return keys.back().value;
}

int VisibilityTrack::sample(double frame) const
{
    if (keys.empty()) {
        return 0;
    }
    int value = keys.front().second;
    for (const auto& kv : keys) {
        if (kv.first <= frame) {
            value = kv.second;
        } else {
            break;
        }
    }
    return value;
}

Visibility visibility_from_eslate_byte(int value)
{
    switch (value) {
    case 1: return Visibility::Collapsed;
    case 2: return Visibility::Hidden;
    case 3: return Visibility::HitTestInvisible;
    case 4: return Visibility::SelfHitTestInvisible;
    case 0:
    default:
        return Visibility::Visible;
    }
}

std::vector<WidgetAnimation> parse_widget_animations(const JsonValue& document)
{
    std::vector<WidgetAnimation> out;
    const JsonValue* anims = document.find("animations");
    if (anims == nullptr || !anims->is_array()) {
        return out;
    }
    for (const JsonValue& a : anims->array_items) {
        if (!a.is_object()) {
            continue;
        }
        WidgetAnimation anim;
        anim.name = a.get_string("name", "");
        anim.display_label = a.get_string("display_label", "");
        if (anim.name.empty()) {
            continue;
        }
        double start = 0.0;
        double end = 0.0;
        const JsonValue* pb = a.find("playback_range");
        if (pb != nullptr && pb->is_object()) {
            start = pb->get_number("start_frame", 0.0);
            end = pb->get_number("end_frame", 0.0);
        }
        anim.start_frame = start;
        anim.end_frame = end;

        double detected_tick = 60000.0;
        const JsonValue* bindings = a.find("bindings");
        if (bindings != nullptr && bindings->is_array()) {
            for (const JsonValue& b : bindings->array_items) {
                if (!b.is_object()) {
                    continue;
                }
                const std::string widget = widget_name_for_binding(a, b);
                if (widget.empty()) {
                    continue;
                }
                const JsonValue* tracks = b.find("tracks");
                if (tracks == nullptr || !tracks->is_array()) {
                    continue;
                }
                for (const JsonValue& t : tracks->array_items) {
                    if (!t.is_object()) {
                        continue;
                    }
                    const JsonValue* pbind = t.find("property_binding");
                    const std::string prop =
                        pbind != nullptr && pbind->is_object()
                            ? pbind->get_string("property_name", "")
                            : std::string();
                    const JsonValue* sections = t.find("sections");
                    if (sections == nullptr || !sections->is_array() || sections->array_items.empty()) {
                        continue;
                    }
                    for (const JsonValue& sec : sections->array_items) {
                        if (!sec.is_object()) {
                            continue;
                        }
                        double rstart = start;
                        double rend = end;
                        const JsonValue* rng = sec.find("range");
                        if (rng != nullptr && rng->is_object()) {
                            rstart = rng->get_number("start_frame", start);
                            rend = rng->get_number("end_frame", end);
                        }
                        const JsonValue* channels = sec.find("channels");
                        if (channels == nullptr || !channels->is_object()) {
                            continue;
                        }
                        if (const JsonValue* fc = find_channel(*channels, "FloatCurve")) {
                            FloatTrack ft;
                            ft.widget_name = widget;
                            ft.property = prop.empty() ? "RenderOpacity" : prop;
                            ft.range_start = rstart;
                            ft.range_end = rend;
                            ft.curve = parse_curve(*fc);
                            detected_tick = read_curve_tick(*channels, "FloatCurve");
                            if (!ft.curve.empty()) {
                                anim.float_tracks.push_back(std::move(ft));
                            }
                        }
                        if (const JsonValue* tr = find_channel(*channels, "Translation")) {
                            TransformTrack tt;
                            tt.widget_name = widget;
                            tt.range_start = rstart;
                            tt.range_end = rend;
                            tt.translation_x = channel_curve(*channels, "Translation", 0);
                            tt.translation_y = channel_curve(*channels, "Translation", 1);
                            tt.rotation = channel_curve(*channels, "Rotation", 0);
                            tt.scale_x = channel_curve(*channels, "Scale", 0);
                            tt.scale_y = channel_curve(*channels, "Scale", 1);
                            tt.shear_x = channel_curve(*channels, "Shear", 0);
                            tt.shear_y = channel_curve(*channels, "Shear", 1);
                            detected_tick = read_curve_tick(*channels, "Translation");
                            (void)tr;
                            anim.transform_tracks.push_back(std::move(tt));
                        }
                        if (const JsonValue* bc = find_channel(*channels, "ByteCurve")) {
                            VisibilityTrack vt;
                            vt.widget_name = widget;
                            vt.range_start = rstart;
                            vt.range_end = rend;
                            const JsonValue* keys = bc->find("keys");
                            if (keys != nullptr && keys->is_array()) {
                                for (const JsonValue& k : keys->array_items) {
                                    if (k.is_object()) {
                                        vt.keys.emplace_back(k.get_number("frame", 0.0),
                                                             k.get_int("value", 0));
                                    }
                                }
                            }
                            std::stable_sort(vt.keys.begin(), vt.keys.end(),
                                             [](const auto& a, const auto& b) {
                                                 return a.first < b.first;
                                             });
                            detected_tick = read_curve_tick(*channels, "ByteCurve");
                            if (!vt.keys.empty()) {
                                anim.visibility_tracks.push_back(std::move(vt));
                            }
                        }
                    }
                }
            }
        }
        anim.tick_resolution = detected_tick > 0.0 ? detected_tick : 60000.0;
        if (anim.end_frame <= anim.start_frame) {
            double max_end = anim.start_frame;
            for (const FloatTrack& t : anim.float_tracks) {
                max_end = std::max(max_end, t.range_end);
            }
            for (const TransformTrack& t : anim.transform_tracks) {
                max_end = std::max(max_end, t.range_end);
            }
            for (const VisibilityTrack& t : anim.visibility_tracks) {
                max_end = std::max(max_end, t.range_end);
            }
            anim.end_frame = max_end;
        }
        out.push_back(std::move(anim));
    }
    return out;
}

const WidgetAnimation* find_animation(const std::vector<WidgetAnimation>& animations,
                                      const std::string& name)
{
    for (const WidgetAnimation& a : animations) {
        if (a.name == name) {
            return &a;
        }
    }
    return nullptr;
}

LayerAnimationState sample_animation_state(
    const std::vector<ActiveAnimationRef>& active,
    const std::map<std::string, RenderTransformData>& base_transforms)
{
    LayerAnimationState state;
    for (const ActiveAnimationRef& ref : active) {
        if (ref.animation == nullptr) {
            continue;
        }
        const WidgetAnimation& anim = *ref.animation;
        double seconds = ref.time_seconds;
        if (ref.loop && anim.duration_seconds() > 0.0) {
            seconds = std::fmod(seconds, anim.duration_seconds());
            if (seconds < 0.0) {
                seconds += anim.duration_seconds();
            }
        }
        const double frame = anim.frame_at_seconds(seconds);
        for (const FloatTrack& tr : anim.float_tracks) {
            if (tr.property != "RenderOpacity" || tr.curve.empty() || !tr.active_at(frame)) {
                continue;
            }
            const double v = tr.curve.sample(frame);
            auto it = state.opacity_scale.find(tr.widget_name);
            const float prev = it == state.opacity_scale.end() ? 1.0f : it->second;
            state.opacity_scale[tr.widget_name] =
                static_cast<float>(std::max(0.0, prev * std::max(0.0, v)));
        }
        for (const TransformTrack& tr : anim.transform_tracks) {
            if (!tr.active_at(frame)) {
                continue;
            }
            RenderTransformData base;
            if (auto cur = state.transforms.find(tr.widget_name); cur != state.transforms.end()) {
                base = cur->second;
            } else if (auto bt = base_transforms.find(tr.widget_name); bt != base_transforms.end()) {
                base = bt->second;
            }
            base.present = true;
            if (!tr.translation_x.empty()) {
                base.translation.x = static_cast<float>(tr.translation_x.sample(frame));
            }
            if (!tr.translation_y.empty()) {
                base.translation.y = static_cast<float>(tr.translation_y.sample(frame));
            }
            if (!tr.rotation.empty()) {
                base.angle = static_cast<float>(tr.rotation.sample(frame));
            }
            if (!tr.scale_x.empty()) {
                base.scale.x = static_cast<float>(tr.scale_x.sample(frame));
            }
            if (!tr.scale_y.empty()) {
                base.scale.y = static_cast<float>(tr.scale_y.sample(frame));
            }
            state.transforms[tr.widget_name] = base;
        }
        for (const VisibilityTrack& tr : anim.visibility_tracks) {
            if (!tr.active_at(frame) || tr.keys.empty()) {
                continue;
            }
            state.visibility[tr.widget_name] = visibility_from_eslate_byte(tr.sample(frame));
        }
    }
    return state;
}

void apply_animation_state(ScreenRuntime& runtime,
                           const LayerAnimationState& state,
                           LayerAnimationState* previous,
                           std::vector<std::string>* unresolved_widgets)
{
    const auto resolve_path = [&runtime](const std::string& widget) -> std::string {
        for (const WidgetNode& node : runtime.model().nodes) {
            if (node.name == widget) {
                return node.path;
            }
        }
        if (runtime.find_node(widget) >= 0) {
            return widget;
        }
        return {};
    };

    runtime.begin_update();
    if (previous != nullptr) {
        for (const auto& kv : previous->opacity_scale) {
            if (state.opacity_scale.find(kv.first) == state.opacity_scale.end()) {
                const std::string path = resolve_path(kv.first);
                if (!path.empty()) {
                    runtime.clear_opacity_override(path);
                }
            }
        }
        for (const auto& kv : previous->transforms) {
            if (state.transforms.find(kv.first) == state.transforms.end()) {
                const std::string path = resolve_path(kv.first);
                if (!path.empty()) {
                    runtime.clear_render_transform(path);
                }
            }
        }
        for (const auto& kv : previous->visibility) {
            if (state.visibility.find(kv.first) == state.visibility.end()) {
                const std::string path = resolve_path(kv.first);
                if (!path.empty()) {
                    runtime.clear_visibility(path);
                }
            }
        }
    }

    const auto note_unresolved = [&](const std::string& widget) {
        if (unresolved_widgets == nullptr) {
            return;
        }
        if (std::find(unresolved_widgets->begin(), unresolved_widgets->end(), widget) ==
            unresolved_widgets->end()) {
            unresolved_widgets->push_back(widget);
        }
    };

    for (const auto& kv : state.opacity_scale) {
        const std::string path = resolve_path(kv.first);
        if (path.empty()) {
            note_unresolved(kv.first);
            continue;
        }
        runtime.set_opacity_override(path, kv.second);
    }
    for (const auto& kv : state.transforms) {
        const std::string path = resolve_path(kv.first);
        if (path.empty()) {
            note_unresolved(kv.first);
            continue;
        }
        runtime.set_render_transform(path, kv.second);
    }
    for (const auto& kv : state.visibility) {
        const std::string path = resolve_path(kv.first);
        if (path.empty()) {
            note_unresolved(kv.first);
            continue;
        }
        runtime.set_visibility(path, kv.second);
    }
    runtime.end_update();

    if (previous != nullptr) {
        *previous = state;
    }
}

}  // namespace dg::ui::flow
