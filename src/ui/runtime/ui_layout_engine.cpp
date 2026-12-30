#include "ui/runtime/ui_layout_engine.h"

#include "ui/runtime/fit_text_block.h"

#include <algorithm>
#include <cmath>

namespace dg::ui {

namespace {

constexpr float kEps = 1e-4f;

float max0(float v)
{
    return v > 0.0f ? v : 0.0f;
}

float align_offset(HAlign align, float available, float size)
{
    switch (align) {
    case HAlign::Fill:
    case HAlign::Left: return 0.0f;
    case HAlign::Center: return (available - size) * 0.5f;
    case HAlign::Right: return available - size;
    }
    return 0.0f;
}

float align_offset(VAlign align, float available, float size)
{
    switch (align) {
    case VAlign::Fill:
    case VAlign::Top: return 0.0f;
    case VAlign::Center: return (available - size) * 0.5f;
    case VAlign::Bottom: return available - size;
    }
    return 0.0f;
}

UIRect inset_rect(const UIRect& r, const Margin& m)
{
    return UIRect{r.x + m.left, r.y + m.top, max0(r.w - m.left - m.right),
                  max0(r.h - m.top - m.bottom)};
}

UIRect aligned_child_rect(const UIRect& parent, const SlotData& slot, const Vec2f& desired)
{
    const UIRect inner = inset_rect(parent, slot.padding);
    const float w = slot.h_align == HAlign::Fill ? inner.w : std::min(max0(desired.x), inner.w);
    const float h = slot.v_align == VAlign::Fill ? inner.h : std::min(max0(desired.y), inner.h);
    const float x = inner.x + align_offset(slot.h_align, inner.w, w);
    const float y = inner.y + align_offset(slot.v_align, inner.h, h);
    return UIRect{x, y, w, h};
}

class LayoutEngine {
public:
    LayoutEngine(const ScreenModel& model, const std::vector<uint8_t>& flags,
                 const std::vector<float>& opacity, const TextMeasureFn& measure_text,
                 const FitTextMeasureFn& measure_fit, const std::string& culture)
        : model_(model), flags_(flags), opacity_(opacity), measure_text_(measure_text),
          measure_fit_(measure_fit), culture_(culture)
    {
        const std::size_t n = model.nodes.size();
        result_.rects.resize(n);
        result_.clips.resize(n);
        result_.desired.assign(n, Vec2f{0.0f, 0.0f});
        result_.fits.resize(n);
        result_.flags = flags;
        result_.opacity = opacity;
        result_.design_width = model.design_width;
        result_.design_height = model.design_height;
        cache_valid_.assign(n, 0);
        cache_avail_.assign(n, 0.0f);
    }

    LayoutResult run()
    {
        if (model_.nodes.empty()) {
            return result_;
        }
        const UIRect root_rect{0.0f, 0.0f, model_.design_width, model_.design_height};
        if (model_.nodes.size() > static_cast<std::size_t>(0) && flag(0, kNodeArranged)) {
            arrange_node(0, root_rect, root_rect);
        }
        return std::move(result_);
    }

private:
    bool flag(std::size_t i, uint8_t bit) const
    {
        return i < flags_.size() && (flags_[i] & bit) != 0;
    }

    bool arranged(int idx) const
    {
        return idx >= 0 && static_cast<std::size_t>(idx) < model_.nodes.size() &&
               flag(static_cast<std::size_t>(idx), kNodeArranged);
    }

    Vec2f measure_node(int idx, float avail_w)
    {
        if (!arranged(idx)) {
            return Vec2f{0.0f, 0.0f};
        }
        if (avail_w < 0.0f) {
            avail_w = 0.0f;
        }
        const std::size_t i = static_cast<std::size_t>(idx);
        if (cache_valid_[i] && std::fabs(cache_avail_[i] - avail_w) < 1e-3f) {
            return result_.desired[i];
        }
        const WidgetNode& node = model_.nodes[i];
        Vec2f d{0.0f, 0.0f};
        const float child_avail = avail_w;

        switch (node.kind) {
        case WidgetKind::CanvasPanel: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const Vec2f cd = measure_node(c, child_avail);
                d.x = std::max(d.x, cd.x);
                d.y = std::max(d.y, cd.y);
            }
            break;
        }
        case WidgetKind::Overlay: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, child_avail);
                d.x = std::max(d.x, cd.x + child.slot.padding.left + child.slot.padding.right);
                d.y = std::max(d.y, cd.y + child.slot.padding.top + child.slot.padding.bottom);
            }
            break;
        }
        case WidgetKind::VerticalBox:
        case WidgetKind::ScrollBox: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, child_avail);
                const float h = max0(cd.y + child.slot.padding.top + child.slot.padding.bottom);
                const float w = max0(cd.x + child.slot.padding.left + child.slot.padding.right);
                d.y += h;
                d.x = std::max(d.x, w);
            }
            break;
        }
        case WidgetKind::HorizontalBox: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, child_avail);
                const float w = max0(cd.x + child.slot.padding.left + child.slot.padding.right);
                const float h = max0(cd.y + child.slot.padding.top + child.slot.padding.bottom);
                d.x += w;
                d.y = std::max(d.y, h);
            }
            break;
        }
        case WidgetKind::SizeBox: {
            Vec2f cd{0.0f, 0.0f};
            if (!node.children.empty() && arranged(node.children[0])) {
                const float wrap_w = node.has_width_override ? max0(node.width_override) : child_avail;
                cd = measure_node(node.children[0], wrap_w);
            }
            d.x = node.has_width_override ? max0(node.width_override) : cd.x;
            d.y = node.has_height_override ? max0(node.height_override) : cd.y;
            break;
        }
        case WidgetKind::ScaleBox: {
            Vec2f cd{0.0f, 0.0f};
            if (!node.children.empty() && arranged(node.children[0])) {
                cd = measure_node(node.children[0], child_avail);
            }
            float s = 1.0f;
            if (node.scale_stretch == 2) {
                s = node.scale_user > 0.0f ? node.scale_user : 1.0f;
            } else if (node.scale_stretch == 3) {
                s = 1.0f;
            }
            d = Vec2f{max0(cd.x * s), max0(cd.y * s)};
            break;
        }
        case WidgetKind::Border: {
            Vec2f cd{0.0f, 0.0f};
            if (!node.children.empty() && arranged(node.children[0])) {
                cd = measure_node(node.children[0], child_avail);
            }
            const Margin pad = node.content_padding;
            const SlotData& s = node.children.empty()
                                    ? node.slot
                                    : model_.nodes[static_cast<std::size_t>(node.children[0])].slot;
            d.x = max0(cd.x + pad.left + pad.right + s.padding.left + s.padding.right);
            d.y = max0(cd.y + pad.top + pad.bottom + s.padding.top + s.padding.bottom);
            break;
        }
        case WidgetKind::WidgetSwitcher: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, child_avail);
                d.x = std::max(d.x, cd.x + child.slot.padding.left + child.slot.padding.right);
                d.y = std::max(d.y, cd.y + child.slot.padding.top + child.slot.padding.bottom);
            }
            break;
        }
        case WidgetKind::Button: {
            Vec2f cd{0.0f, 0.0f};
            if (!node.children.empty() && arranged(node.children[0])) {
                cd = measure_node(node.children[0], child_avail);
                const SlotData& s = model_.nodes[static_cast<std::size_t>(node.children[0])].slot;
                d.x = max0(cd.x + s.padding.left + s.padding.right);
                d.y = max0(cd.y + s.padding.top + s.padding.bottom);
            }
            break;
        }
        case WidgetKind::GridPanel: {
            std::vector<float> col_w;
            std::vector<float> row_h;
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const int col = std::max(0, child.slot.column);
                const int row = std::max(0, child.slot.row);
                if (static_cast<int>(col_w.size()) <= col) col_w.resize(static_cast<std::size_t>(col) + 1, 0.0f);
                if (static_cast<int>(row_h.size()) <= row) row_h.resize(static_cast<std::size_t>(row) + 1, 0.0f);
                const Vec2f cd = measure_node(c, child_avail);
                col_w[static_cast<std::size_t>(col)] =
                    std::max(col_w[static_cast<std::size_t>(col)],
                             max0(cd.x + child.slot.padding.left + child.slot.padding.right));
                row_h[static_cast<std::size_t>(row)] =
                    std::max(row_h[static_cast<std::size_t>(row)],
                             max0(cd.y + child.slot.padding.top + child.slot.padding.bottom));
            }
            for (float w : col_w) d.x += w;
            for (float h : row_h) d.y += h;
            break;
        }
        case WidgetKind::UniformGridPanel: {
            int count = 0;
            Vec2f cell{0.0f, 0.0f};
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, child_avail);
                cell.x = std::max(cell.x, max0(cd.x + child.slot.padding.left + child.slot.padding.right +
                                                     node.grid_padding.left + node.grid_padding.right));
                cell.y = std::max(cell.y, max0(cd.y + child.slot.padding.top + child.slot.padding.bottom +
                                                     node.grid_padding.top + node.grid_padding.bottom));
                ++count;
            }
            if (count > 0) {
                int cols = 1;
                while (cols * cols < count) ++cols;
                const int rows = (count + cols - 1) / cols;
                d = Vec2f{cell.x * static_cast<float>(cols), cell.y * static_cast<float>(rows)};
            }
            break;
        }
        case WidgetKind::Image: {
            if (node.brush.has_image_size) {
                d = Vec2f{max0(node.brush.image_size.x), max0(node.brush.image_size.y)};
            }
            break;
        }
        case WidgetKind::TextBlock: {
            if (node.resolved_text.empty()) {
                d = Vec2f{0.0f, 0.0f};
                break;
            }
            float max_w = 0.0f;
            if (node.text.auto_wrap) {
                if (node.text.wrap_text_at > 0.0f) {
                    max_w = node.text.wrap_text_at;
                } else if (child_avail > 0.0f) {
                    max_w = child_avail;
                }
            }
            if (measure_text_) {
                d = measure_text_(node, node.resolved_text, max_w);
            }
            d.x = max0(d.x);
            d.y = max0(d.y);
            break;
        }
        case WidgetKind::Spacer: {
            if (node.has_spacer_size) {
                d = Vec2f{max0(node.spacer_size.x), max0(node.spacer_size.y)};
            }
            break;
        }
        case WidgetKind::ProgressBar: {
            if (node.brush.has_image_size) {
                d.x = std::max(d.x, max0(node.brush.image_size.x));
                d.y = std::max(d.y, max0(node.brush.image_size.y));
            }
            if (node.brush_hovered.has_image_size) {
                d.x = std::max(d.x, max0(node.brush_hovered.image_size.x));
                d.y = std::max(d.y, max0(node.brush_hovered.image_size.y));
            }
            break;
        }
        case WidgetKind::Slider:
        case WidgetKind::BackgroundBlur:
        case WidgetKind::Unknown:
        default:
            break;
        }
        d.x = max0(d.x);
        d.y = max0(d.y);
        result_.desired[i] = d;
        cache_avail_[i] = avail_w;
        cache_valid_[i] = 1;
        return d;
    }

    void arrange_node(int idx, const UIRect& rect, const UIRect& inherited_clip)
    {
        if (idx < 0 || static_cast<std::size_t>(idx) >= model_.nodes.size()) {
            return;
        }
        if (!flag(static_cast<std::size_t>(idx), kNodeArranged)) {
            return;
        }
        result_.rects[static_cast<std::size_t>(idx)] = rect;
        result_.clips[static_cast<std::size_t>(idx)] = inherited_clip;
        const WidgetNode& node = model_.nodes[static_cast<std::size_t>(idx)];
        if (node.kind == WidgetKind::TextBlock && node.text.is_fit_text &&
            node.text.fit_to_box && !node.resolved_text.empty() && measure_fit_) {
            FitLayout& fl = result_.fits[static_cast<std::size_t>(idx)];
            fl.solved = true;
            FitTextParams fp;
            constexpr float kPointsToPixels = 4.0f / 3.0f;
            fp.font_size_px = node.text.font_size * kPointsToPixels;
            fp.bound_w = rect.w;
            fp.bound_h = rect.h;
            fp.nowrap_min_scale = node.text.fit_no_wrap_min_scale;
            fp.min_scale = node.text.fit_min_scale;
            fp.no_wrap_preferred = culture_matches_languages(
                culture_, node.text.fit_no_wrap_preferred_languages);
            const FitTextResult res = solve_fit_textblock(
                fp, [this, &node](float scale_px, bool wrap, float wrap_width_px) {
                    return measure_fit_(node, node.resolved_text, scale_px,
                                        wrap ? wrap_width_px : 0.0f);
                });
            fl.ok = res.ok;
            fl.has_mode = res.has_mode;
            fl.mode = res.mode;
            fl.scale_px = res.scale_px;
            fl.wrap = res.wrap;
            fl.wrap_width = max0(rect.w - 1.0f);
            fl.remeasured = res.remeasured;
        }
        const UIRect child_clip =
            node.clip_children ? intersect_rect(inherited_clip, rect) : inherited_clip;

        switch (node.kind) {
        case WidgetKind::CanvasPanel: {
            // Stable z-order: CanvasPanelSlot.z_order ascending, then tree order.
            std::vector<int> order;
            for (int c : node.children) {
                if (arranged(c)) order.push_back(c);
            }
            std::stable_sort(order.begin(), order.end(), [this](int a, int b) {
                return model_.nodes[static_cast<std::size_t>(a)].slot.z_order <
                       model_.nodes[static_cast<std::size_t>(b)].slot.z_order;
            });
            for (int c : order) {
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const SlotData& s = child.slot;
                const Vec2f cd = measure_node(c, rect.w);
                float x = 0.0f, y = 0.0f, w = 0.0f, h = 0.0f;
                // Horizontal axis.
                if (s.anchor_max.x > s.anchor_min.x + kEps) {
                    const float min_pos = rect.x + s.anchor_min.x * rect.w + s.offsets.left;
                    const float max_pos = rect.x + s.anchor_max.x * rect.w - s.offsets.right;
                    x = min_pos;
                    w = max0(max_pos - min_pos);
                } else {
                    const float anchor = rect.x + s.anchor_min.x * rect.w;
                    w = (s.auto_size && cd.x > 0.0f) ? cd.x : max0(s.offsets.right);
                    x = anchor + s.offsets.left - s.alignment.x * w;
                }
                // Vertical axis.
                if (s.anchor_max.y > s.anchor_min.y + kEps) {
                    const float min_pos = rect.y + s.anchor_min.y * rect.h + s.offsets.top;
                    const float max_pos = rect.y + s.anchor_max.y * rect.h - s.offsets.bottom;
                    y = min_pos;
                    h = max0(max_pos - min_pos);
                } else {
                    const float anchor = rect.y + s.anchor_min.y * rect.h;
                    h = (s.auto_size && cd.y > 0.0f) ? cd.y : max0(s.offsets.bottom);
                    y = anchor + s.offsets.top - s.alignment.y * h;
                }
                arrange_node(c, UIRect{x, y, max0(w), max0(h)}, child_clip);
            }
            break;
        }
        case WidgetKind::Overlay: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, rect.w);
                arrange_node(c, aligned_child_rect(rect, child.slot, cd), child_clip);
            }
            break;
        }
        case WidgetKind::VerticalBox:
        case WidgetKind::ScrollBox: {
            float all_pad_y = 0.0f;
            float fixed_h = 0.0f;
            float fill_weight = 0.0f;
            struct Item {
                int child;
                Vec2f desired;
            };
            std::vector<Item> items;
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, rect.w);
                items.push_back(Item{c, cd});
                const float pad_y = child.slot.padding.top + child.slot.padding.bottom;
                all_pad_y += pad_y;
                if (child.slot.size_rule == SizeRule::Fill) {
                    fill_weight += std::max(0.0f, child.slot.size_value);
                } else {
                    fixed_h += cd.y;
                }
            }
            const float remaining = max0(rect.h - all_pad_y - fixed_h);
            float cursor = rect.y;
            for (const Item& item : items) {
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(item.child)];
                const SlotData& s = child.slot;
                float inner_h = item.desired.y;
                if (s.size_rule == SizeRule::Fill && fill_weight > 0.0f) {
                    inner_h = remaining * std::max(0.0f, s.size_value) / fill_weight;
                }
                const float pad_l = s.padding.left;
                const float pad_t = s.padding.top;
                const float cell_w = max0(rect.w - pad_l - s.padding.right);
                const float cell_h = max0(inner_h);
                const float x = rect.x + pad_l;
                const float y = cursor + pad_t;
                float cw = cell_w;
                float cx = x;
                if (s.h_align != HAlign::Fill) {
                    cw = std::min(max0(item.desired.x), cell_w);
                    cx = x + align_offset(s.h_align, cell_w, cw);
                }
                float ch = cell_h;
                float cy = y;
                if (s.size_rule != SizeRule::Fill && s.v_align != VAlign::Fill) {
                    ch = std::min(max0(item.desired.y), cell_h);
                    cy = y + align_offset(s.v_align, cell_h, ch);
                }
                arrange_node(item.child, UIRect{cx, cy, cw, ch}, child_clip);
                cursor += max0(inner_h + s.padding.top + s.padding.bottom);
            }
            break;
        }
        case WidgetKind::HorizontalBox: {
            float all_pad_x = 0.0f;
            float fixed_w = 0.0f;
            float fill_weight = 0.0f;
            struct Item {
                int child;
                Vec2f desired;
            };
            std::vector<Item> items;
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, rect.w);
                items.push_back(Item{c, cd});
                all_pad_x += child.slot.padding.left + child.slot.padding.right;
                if (child.slot.size_rule == SizeRule::Fill) {
                    fill_weight += std::max(0.0f, child.slot.size_value);
                } else {
                    fixed_w += cd.x;
                }
            }
            const float remaining = max0(rect.w - all_pad_x - fixed_w);
            float cursor = rect.x;
            for (const Item& item : items) {
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(item.child)];
                const SlotData& s = child.slot;
                float inner_w = item.desired.x;
                if (s.size_rule == SizeRule::Fill && fill_weight > 0.0f) {
                    inner_w = remaining * std::max(0.0f, s.size_value) / fill_weight;
                }
                const float pad_l = s.padding.left;
                const float pad_t = s.padding.top;
                const float cell_h = max0(rect.h - pad_t - s.padding.bottom);
                const float cell_w = max0(inner_w);
                const float x = cursor + pad_l;
                const float y = rect.y + pad_t;
                float ch = cell_h;
                float cy = y;
                if (s.v_align != VAlign::Fill) {
                    ch = std::min(max0(item.desired.y), cell_h);
                    cy = y + align_offset(s.v_align, cell_h, ch);
                }
                float cw = cell_w;
                float cx = x;
                if (s.size_rule != SizeRule::Fill && s.h_align != HAlign::Fill) {
                    cw = std::min(max0(item.desired.x), cell_w);
                    cx = x + align_offset(s.h_align, cell_w, cw);
                }
                arrange_node(item.child, UIRect{cx, cy, cw, ch}, child_clip);
                cursor += max0(inner_w + s.padding.left + s.padding.right);
            }
            break;
        }
        case WidgetKind::SizeBox: {
            if (node.children.empty()) break;
            const int c = node.children[0];
            if (!arranged(c)) break;
            const Vec2f cd = measure_node(c, rect.w);
            arrange_node(c, aligned_child_rect(rect, model_.nodes[static_cast<std::size_t>(c)].slot, cd),
                         child_clip);
            break;
        }
        case WidgetKind::ScaleBox: {
            if (node.children.empty()) break;
            const int c = node.children[0];
            if (!arranged(c)) break;
            const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
            if (node.scale_stretch == 3) {
                // EStretch::Fill: child takes the full ScaleBox rect.
                arrange_node(c, aligned_child_rect(rect, child.slot, Vec2f{rect.w, rect.h}), child_clip);
                break;
            }
            const Vec2f cd = measure_node(c, rect.w);
            float scale = 1.0f;
            if (node.scale_stretch == 2) {
                scale = node.scale_user > 0.0f ? node.scale_user : 1.0f;
            } else if (cd.x > 0.0f && cd.y > 0.0f && rect.w > 0.0f && rect.h > 0.0f) {
                const float fit = std::min(rect.w / cd.x, rect.h / cd.y);
                const float fill = std::max(rect.w / cd.x, rect.h / cd.y);
                scale = node.scale_stretch == 1 ? fill : fit;
                if (node.scale_direction == 1) {
                    scale = std::min(scale, 1.0f);
                } else if (node.scale_direction == 2) {
                    scale = std::max(scale, 1.0f);
                }
            }
            const Vec2f scaled{max0(cd.x * scale), max0(cd.y * scale)};
            const float ax = node.children.empty() ? 0.5f : 0.5f;
            (void)ax;
            const float align_x = child.slot.h_align == HAlign::Fill
                                      ? 0.5f
                                      : (child.slot.h_align == HAlign::Left ? 0.0f
                                         : child.slot.h_align == HAlign::Right ? 1.0f : 0.5f);
            const float align_y = child.slot.v_align == VAlign::Fill
                                      ? 0.5f
                                      : (child.slot.v_align == VAlign::Top ? 0.0f
                                         : child.slot.v_align == VAlign::Bottom ? 1.0f : 0.5f);
            const UIRect child_rect{rect.x + (rect.w - scaled.x) * align_x,
                                    rect.y + (rect.h - scaled.y) * align_y, scaled.x, scaled.y};
            arrange_node(c, child_rect, child_clip);
            break;
        }
        case WidgetKind::Border: {
            if (node.children.empty()) break;
            const int c = node.children[0];
            if (!arranged(c)) break;
            const UIRect content = inset_rect(rect, node.content_padding);
            const Vec2f cd = measure_node(c, content.w);
            arrange_node(c, aligned_child_rect(content, model_.nodes[static_cast<std::size_t>(c)].slot, cd),
                         child_clip);
            break;
        }
        case WidgetKind::WidgetSwitcher: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, rect.w);
                arrange_node(c, aligned_child_rect(rect, child.slot, cd), child_clip);
            }
            break;
        }
        case WidgetKind::Button: {
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const Vec2f cd = measure_node(c, rect.w);
                arrange_node(c, aligned_child_rect(rect, child.slot, cd), child_clip);
            }
            break;
        }
        case WidgetKind::GridPanel: {
            std::vector<float> col_w;
            std::vector<float> row_h;
            struct Info {
                int child;
                Vec2f desired;
            };
            std::vector<Info> infos;
            for (int c : node.children) {
                if (!arranged(c)) continue;
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const int col = std::max(0, child.slot.column);
                const int row = std::max(0, child.slot.row);
                if (static_cast<int>(col_w.size()) <= col) col_w.resize(static_cast<std::size_t>(col) + 1, 0.0f);
                if (static_cast<int>(row_h.size()) <= row) row_h.resize(static_cast<std::size_t>(row) + 1, 0.0f);
                const Vec2f cd = measure_node(c, rect.w);
                col_w[static_cast<std::size_t>(col)] =
                    std::max(col_w[static_cast<std::size_t>(col)],
                             max0(cd.x + child.slot.padding.left + child.slot.padding.right));
                row_h[static_cast<std::size_t>(row)] =
                    std::max(row_h[static_cast<std::size_t>(row)],
                             max0(cd.y + child.slot.padding.top + child.slot.padding.bottom));
                infos.push_back(Info{c, cd});
            }
            std::vector<float> col_x(col_w.size() + 1, 0.0f);
            for (std::size_t k = 0; k < col_w.size(); ++k) col_x[k + 1] = col_x[k] + col_w[k];
            std::vector<float> row_y(row_h.size() + 1, 0.0f);
            for (std::size_t k = 0; k < row_h.size(); ++k) row_y[k + 1] = row_y[k] + row_h[k];
            for (const Info& info : infos) {
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(info.child)];
                const std::size_t col = static_cast<std::size_t>(std::max(0, child.slot.column));
                const std::size_t row = static_cast<std::size_t>(std::max(0, child.slot.row));
                const float cx = rect.x + col_x[col];
                const float cy = rect.y + row_y[row];
                const UIRect cell{cx + child.slot.padding.left, cy + child.slot.padding.top,
                                  max0(col_w[col] - child.slot.padding.left - child.slot.padding.right),
                                  max0(row_h[row] - child.slot.padding.top - child.slot.padding.bottom)};
                const float cw = child.slot.h_align == HAlign::Fill
                                     ? cell.w
                                     : std::min(max0(info.desired.x), cell.w);
                const float ch = child.slot.v_align == VAlign::Fill
                                     ? cell.h
                                     : std::min(max0(info.desired.y), cell.h);
                const UIRect target{cell.x + align_offset(child.slot.h_align, cell.w, cw),
                                    cell.y + align_offset(child.slot.v_align, cell.h, ch), cw, ch};
                arrange_node(info.child, target, child_clip);
            }
            break;
        }
        case WidgetKind::UniformGridPanel: {
            std::vector<int> kids;
            for (int c : node.children) {
                if (arranged(c)) kids.push_back(c);
            }
            const int n = static_cast<int>(kids.size());
            if (n == 0) break;
            int cols = 1;
            while (cols * cols < n) ++cols;
            const int rows = (n + cols - 1) / cols;
            const float cell_w = rect.w / static_cast<float>(cols);
            const float cell_h = rect.h / static_cast<float>(rows);
            for (int k = 0; k < n; ++k) {
                const int c = kids[static_cast<std::size_t>(k)];
                const WidgetNode& child = model_.nodes[static_cast<std::size_t>(c)];
                const int col = k % cols;
                const int row = k / cols;
                const Margin pad{node.grid_padding.left + child.slot.padding.left,
                                 node.grid_padding.top + child.slot.padding.top,
                                 node.grid_padding.right + child.slot.padding.right,
                                 node.grid_padding.bottom + child.slot.padding.bottom};
                const UIRect cell{rect.x + static_cast<float>(col) * cell_w + pad.left,
                                  rect.y + static_cast<float>(row) * cell_h + pad.top,
                                  max0(cell_w - pad.left - pad.right),
                                  max0(cell_h - pad.top - pad.bottom)};
                const Vec2f cd = measure_node(c, cell.w);
                const float cw = child.slot.h_align == HAlign::Fill
                                     ? cell.w
                                     : std::min(max0(cd.x), cell.w);
                const float ch = child.slot.v_align == VAlign::Fill
                                     ? cell.h
                                     : std::min(max0(cd.y), cell.h);
                const SlotData no_pad = child.slot;
                const UIRect target{cell.x + align_offset(child.slot.h_align, cell.w, cw),
                                    cell.y + align_offset(child.slot.v_align, cell.h, ch), cw, ch};
                (void)no_pad;
                arrange_node(c, target, child_clip);
            }
            break;
        }
        case WidgetKind::Image:
        case WidgetKind::TextBlock:
        case WidgetKind::Spacer:
        case WidgetKind::ProgressBar:
        case WidgetKind::Slider:
        case WidgetKind::BackgroundBlur:
        case WidgetKind::Unknown:
        default:
            break;
        }
    }

    const ScreenModel& model_;
    const std::vector<uint8_t>& flags_;
    const std::vector<float>& opacity_;
    const TextMeasureFn& measure_text_;
    const FitTextMeasureFn& measure_fit_;
    std::string culture_;
    LayoutResult result_;
    std::vector<uint8_t> cache_valid_;
    std::vector<float> cache_avail_;
};

}  // namespace

LayoutResult compute_layout(const ScreenModel& model, const std::vector<uint8_t>& flags,
                            const std::vector<float>& opacity,
                            const TextMeasureFn& measure_text,
                            const FitTextMeasureFn& measure_fit,
                            const std::string& culture)
{
    LayoutEngine engine(model, flags, opacity, measure_text, measure_fit, culture);
    return engine.run();
}

ViewTransform compute_view_transform(float design_w, float design_h, float viewport_w,
                                     float viewport_h, ScaleMode mode)
{
    ViewTransform vt;
    vt.mode = mode;
    if (design_w <= 0.0f || design_h <= 0.0f || viewport_w <= 0.0f || viewport_h <= 0.0f) {
        return vt;
    }
    if (mode == ScaleMode::Stretch) {
        vt.scale_x = viewport_w / design_w;
        vt.scale_y = viewport_h / design_h;
        vt.scale = std::min(vt.scale_x, vt.scale_y);
        vt.offset_x = 0.0f;
        vt.offset_y = 0.0f;
    } else {
        vt.scale = std::min(viewport_w / design_w, viewport_h / design_h);
        vt.scale_x = vt.scale;
        vt.scale_y = vt.scale;
        vt.offset_x = (viewport_w - design_w * vt.scale) * 0.5f;
        vt.offset_y = (viewport_h - design_h * vt.scale) * 0.5f;
    }
    return vt;
}

UIRect ViewTransform::to_screen(const UIRect& design) const
{
    return UIRect{offset_x + design.x * scale_x, offset_y + design.y * scale_y,
                  design.w * scale_x, design.h * scale_y};
}

bool ViewTransform::to_design(float screen_x, float screen_y, float* design_x,
                              float* design_y) const
{
    if (scale_x <= 0.0f || scale_y <= 0.0f) {
        return false;
    }
    if (design_x) {
        *design_x = (screen_x - offset_x) / scale_x;
    }
    if (design_y) {
        *design_y = (screen_y - offset_y) / scale_y;
    }
    return true;
}

}  // namespace dg::ui
