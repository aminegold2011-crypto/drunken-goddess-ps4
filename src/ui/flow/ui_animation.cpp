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

bool has_transform_channel(const JsonValue& channels)
{
    return find_channel(channels, "Translation") != nullptr ||
           find_channel(channels, "Rotation") != nullptr ||
           find_channel(channels, "Scale") != nullptr ||
           find_channel(channels, "Shear") != nullptr;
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
        // Intervals are half-open [a, b): a keyframe exactly on a later key's
        // frame belongs to the interval starting there. This matters for
        // RCIM_Constant keys (e.g. WB_MainGame_SkillCard_Draw
        // ChangeToCard_INST Image scale, 1.39/1.39/0.91/1.02/... every 2000
        // ticks), which hold the previous key up to -- but not including --
        // the next key frame.
        if (frame < a.frame || frame >= b.frame) {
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
    // Names of widget nodes/paths present in the layout document. A binding
    // target missing from this set is checked against the animation's
    // is_root_widget bindings and remapped to the document's root widget.
    std::vector<std::string> widget_names;
    if (const JsonValue* widgets = document.find("widgets"); widgets != nullptr && widgets->is_array()) {
        for (const JsonValue& w : widgets->array_items) {
            if (!w.is_object()) {
                continue;
            }
            const std::string wn = w.get_string("name", "");
            if (!wn.empty()) {
                widget_names.push_back(wn);
            }
            const std::string wp = w.get_string("path", "");
            if (!wp.empty()) {
                widget_names.push_back(wp);
            }
        }
    }
    std::string root_widget;
    if (const JsonValue* rw = document.find("root_widget"); rw != nullptr && rw->is_string()) {
        root_widget = rw->string_value;
    }
    if (root_widget.empty() && !widget_names.empty()) {
        root_widget = widget_names.front();
    }
    const auto is_widget = [&widget_names](const std::string& name) {
        return std::find(widget_names.begin(), widget_names.end(), name) != widget_names.end();
    };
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

        // Binding targets that address the UserWidget root itself (flagged
        // is_root_widget in animation_bindings); remap them to root_widget.
        std::vector<std::string> root_binding_names;
        if (const JsonValue* abind = a.find("animation_bindings"); abind != nullptr && abind->is_array()) {
            for (const JsonValue& ab : abind->array_items) {
                if (ab.is_object() && ab.get_bool("is_root_widget", false)) {
                    const std::string rn = ab.get_string("widget_name", "");
                    if (!rn.empty()) {
                        root_binding_names.push_back(rn);
                    }
                }
            }
        }
        double detected_tick = 60000.0;
        const JsonValue* bindings = a.find("bindings");
        if (bindings != nullptr && bindings->is_array()) {
            for (const JsonValue& b : bindings->array_items) {
                if (!b.is_object()) {
                    continue;
                }
                std::string widget = widget_name_for_binding(a, b);
                if (widget.empty()) {
                    continue;
                }
                if (!is_widget(widget) && !root_widget.empty() &&
                    std::find(root_binding_names.begin(), root_binding_names.end(), widget) !=
                        root_binding_names.end()) {
                    widget = root_widget;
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
                        if (has_transform_channel(*channels)) {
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
                            for (const char* cn : {"Translation", "Rotation", "Scale", "Shear"}) {
                                if (find_channel(*channels, cn) != nullptr) {
                                    detected_tick = read_curve_tick(*channels, cn);
                                }
                            }
                            if (!tt.empty()) {
                                anim.transform_tracks.push_back(std::move(tt));
                            }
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
            if (tr.curve.empty() || !tr.active_at(frame)) {
                continue;
            }
            const double v = tr.curve.sample(frame);
            if (tr.property == "RenderOpacity") {
                auto it = state.opacity_scale.find(tr.widget_name);
                const float prev = it == state.opacity_scale.end() ? 1.0f : it->second;
                state.opacity_scale[tr.widget_name] =
                    static_cast<float>(std::max(0.0, prev * std::max(0.0, v)));
                state.opacity[tr.widget_name] =
                    static_cast<float>(std::clamp(v, 0.0, 1.0));
            } else if (tr.property == "BlurStrength") {
                state.blur_strength[tr.widget_name] =
                    static_cast<float>(std::max(0.0, v));
            }
        }
        for (const TransformTrack& tr : anim.transform_tracks) {
            if (!tr.active_at(frame) || tr.empty()) {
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
        for (const auto& kv : previous->opacity) {
            if (state.opacity.find(kv.first) == state.opacity.end()) {
                const std::string path = resolve_path(kv.first);
                if (!path.empty()) {
                    runtime.clear_render_opacity(path);
                }
            }
        }
        for (const auto& kv : previous->opacity_scale) {
            // Clear a previous multiplicative scale when it disappears or when
            // the new state assigns the absolute RenderOpacity property for
            // the same widget (the absolute override takes over rendering).
            if (state.opacity_scale.find(kv.first) == state.opacity_scale.end() ||
                state.opacity.find(kv.first) != state.opacity.end()) {
                const std::string path = resolve_path(kv.first);
                if (!path.empty()) {
                    runtime.clear_opacity_scale(path);
                }
            }
        }
        for (const auto& kv : previous->blur_strength) {
            if (state.blur_strength.find(kv.first) == state.blur_strength.end()) {
                const std::string path = resolve_path(kv.first);
                if (!path.empty()) {
                    runtime.clear_blur_strength(path);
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

    for (const auto& kv : state.opacity) {
        const std::string path = resolve_path(kv.first);
        if (path.empty()) {
            note_unresolved(kv.first);
            continue;
        }
        runtime.set_render_opacity(path, kv.second);
    }
    for (const auto& kv : state.opacity_scale) {
        if (state.opacity.find(kv.first) != state.opacity.end()) {
            continue;  // absolute override already applied for this widget
        }
        const std::string path = resolve_path(kv.first);
        if (path.empty()) {
            note_unresolved(kv.first);
            continue;
        }
        runtime.set_opacity_scale(path, kv.second);
    }
    for (const auto& kv : state.blur_strength) {
        const std::string path = resolve_path(kv.first);
        if (path.empty()) {
            note_unresolved(kv.first);
            continue;
        }
        runtime.set_blur_strength(path, kv.second);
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
