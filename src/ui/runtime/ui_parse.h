// Shared JSON -> runtime-model parsers for extracted e06 layouts and the
// synthetic dgps4.ui_screen/1 test format.
#pragma once

#include <string>

#include "ui/runtime/ui_json.h"
#include "ui/runtime/ui_types.h"

namespace dg::ui::detail {

// Extracts the final component of an Unreal enum string ("ESlateVisibility::Visible"
// or "Visible" both yield "Visible").
std::string enum_suffix(const std::string& text);

bool parse_color_value(const JsonValue& value, Color* out);
// Accepts either a direct FLinearColor {r,g,b,a}, an FSlateColor
// {SpecifiedColor:{r,g,b,a}}, or a "#RRGGBB[AA]" string.
bool parse_color_field(const JsonValue& object, const char* key, Color* out, bool* present = nullptr);
// Parses a margin object {left,top,right,bottom} (also accepts Left/Top/... and
// array [left,top,right,bottom]).
bool parse_margin_value(const JsonValue& value, Margin* out);
bool parse_vec2_value(const JsonValue& value, Vec2f* out);

HAlign parse_halign(const std::string& text, HAlign def);
VAlign parse_valign(const std::string& text, VAlign def);
SizeRule parse_size_rule(const std::string& text, SizeRule def);

// Parses a normalized e06 slot object (or the equivalent synthetic slot).
SlotData parse_slot(const JsonValue& value, SlotData::Kind default_kind);

Brush parse_brush(const JsonValue& value);
void parse_brush_state_map(const JsonValue& style, Brush* normal, Brush* hovered,
                           Brush* pressed, Brush* disabled);
// Parses Button Style DisabledForeground when it carries an explicit color
// (ESlateColorStylingMode::UseColor_Specified). Template placeholders using
// UseColor_Foreground (e.g. FF00FF) return false.
bool parse_button_disabled_foreground(const JsonValue& style, Color* out);

// Reads FText fields (history_type/key/table/source_string/localized_string/
// text/culture_invariant_string/namespace) into `spec`; sets spec.present when
// the object carries a key or literal text.
void parse_ftext_object(const JsonValue& value, TextSpec* spec);

}  // namespace dg::ui::detail
