#include "dg/save/bcs_save.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <limits>
#include <set>
#include <utility>

namespace dg {
namespace save {

namespace {

// ---------------------------------------------------------------------------
// Enum value spellings
// ---------------------------------------------------------------------------

struct EnumMember {
    int32_t value;
    const char* member;
};

const EnumMember kDifficultyMembers[] = {
    {0, "Normal"},
    {1, "Hard"},
};

const EnumMember kTextSpeedMembers[] = {
    {0, "Slow"},
    {1, "Normal"},
    {2, "Fast"},
    {3, "Maximum"},
};

const char* member_name(const EnumMember* table, size_t count, int32_t value) {
    for (size_t i = 0; i < count; ++i) {
        if (table[i].value == value) return table[i].member;
    }
    return nullptr;
}

bool parse_member(const EnumMember* table, size_t count, std::string_view text,
                  int32_t& out) {
    for (size_t i = 0; i < count; ++i) {
        if (text == table[i].member) {
            out = table[i].value;
            return true;
        }
    }
    return false;
}

std::string gvas_enum(const char* enum_name, const char* member) {
    return std::string(enum_name) + "::" + member;
}

std::string ini_enum(const char* enum_name, const char* member) {
    return std::string(enum_name) + "_" + member;
}

bool parse_ini_enum(const EnumMember* table, size_t count, const char* enum_name,
                    std::string_view text, int32_t& out) {
    const std::string prefix_underscore = std::string(enum_name) + "_";
    const std::string prefix_colon = std::string(enum_name) + "::";
    std::string_view member = text;
    if (text.size() > prefix_underscore.size() &&
        text.substr(0, prefix_underscore.size()) == prefix_underscore) {
        member = text.substr(prefix_underscore.size());
    } else if (text.size() > prefix_colon.size() &&
               text.substr(0, prefix_colon.size()) == prefix_colon) {
        member = text.substr(prefix_colon.size());
    }
    return parse_member(table, count, member, out);
}

// ---------------------------------------------------------------------------
// GVAS property construction helpers
// ---------------------------------------------------------------------------

GvasTypeTree tree_leaf(std::string_view name) {
    GvasTypeTree t;
    t.name = std::string(name);
    return t;
}

GvasTypeTree tree_child(std::string_view name, std::string_view child) {
    GvasTypeTree t;
    t.name = std::string(name);
    t.children.push_back(tree_leaf(child));
    return t;
}

GvasTypeTree tree_enum(std::string_view enum_name) {
    GvasTypeTree t = tree_leaf("EnumProperty");
    t.children.push_back(tree_child(enum_name, kBcsScriptPackage));
    t.children.push_back(tree_leaf("ByteProperty"));
    return t;
}

GvasTypeTree tree_array(GvasTypeTree inner) {
    GvasTypeTree t = tree_leaf("ArrayProperty");
    t.children.push_back(std::move(inner));
    return t;
}

GvasTypeTree tree_map(const char* key_type, const char* value_type) {
    GvasTypeTree t = tree_leaf("MapProperty");
    t.children.push_back(tree_leaf(key_type));
    t.children.push_back(tree_leaf(value_type));
    return t;
}

GvasProperty base_prop(std::string_view name, GvasTypeTree tree, uint8_t tag_byte) {
    GvasProperty p;
    p.name = GvasFString::from_text(name);
    p.type_tree = std::move(tree);
    p.tag_byte = tag_byte;
    return p;
}

GvasProperty make_bool(std::string_view name, bool value) {
    GvasProperty p = base_prop(name, tree_leaf("BoolProperty"), value ? 0x10 : 0x00);
    p.size = 0;
    p.value.kind = GvasKind::Bool;
    p.value.bool_value = value;
    return p;
}

GvasProperty make_int(std::string_view name, int32_t value) {
    GvasProperty p = base_prop(name, tree_leaf("IntProperty"), 0x00);
    p.value.kind = GvasKind::Int;
    p.value.int_value = value;
    return p;
}

GvasProperty make_float(std::string_view name, float value) {
    GvasProperty p = base_prop(name, tree_leaf("FloatProperty"), 0x00);
    p.value.kind = GvasKind::Float;
    p.value.float_value = value;
    return p;
}

GvasProperty make_fstring_prop(std::string_view name, const char* type,
                               std::string_view value, GvasKind kind) {
    GvasProperty p = base_prop(name, tree_leaf(type), 0x00);
    p.value.kind = kind;
    p.value.string_value = GvasFString::from_text(value);
    return p;
}

GvasProperty make_name(std::string_view name, std::string_view value) {
    return make_fstring_prop(name, "NameProperty", value, GvasKind::Name);
}

GvasProperty make_str(std::string_view name, std::string_view value) {
    return make_fstring_prop(name, "StrProperty", value, GvasKind::Str);
}

GvasProperty make_enum(std::string_view name, std::string_view enum_name,
                       std::string_view value) {
    GvasProperty p = base_prop(name, tree_enum(enum_name), 0x00);
    p.value.kind = GvasKind::Enum;
    p.value.string_value = GvasFString::from_text(value);
    return p;
}

GvasProperty make_datetime(std::string_view name, uint64_t ticks) {
    GvasProperty p =
        base_prop(name, tree_child("StructProperty", "DateTime"), 0x08);
    // DateTime tree is StructProperty -> DateTime -> /Script/CoreUObject.
    p.type_tree.children[0].children.clear();
    p.type_tree.children[0].children.push_back(tree_leaf("/Script/CoreUObject"));
    p.value.kind = GvasKind::DateTime;
    p.value.uint64_value = ticks;
    return p;
}

GvasProperty make_int_point(std::string_view name, int32_t x, int32_t y) {
    GvasProperty p =
        base_prop(name, tree_child("StructProperty", "IntPoint"), 0x08);
    p.type_tree.children[0].children.clear();
    p.type_tree.children[0].children.push_back(tree_leaf("/Script/CoreUObject"));
    p.value.kind = GvasKind::IntPoint;
    p.value.point_x = x;
    p.value.point_y = y;
    return p;
}

GvasProperty make_struct_prop(std::string_view name, std::string_view struct_name) {
    GvasProperty p = base_prop(name, tree_child("StructProperty", struct_name), 0x00);
    p.type_tree.children[0].children.push_back(tree_leaf(kBcsScriptPackage));
    p.value.kind = GvasKind::Struct;
    return p;
}

GvasProperty make_int_array(std::string_view name, const std::vector<int32_t>& items) {
    GvasProperty p = base_prop(name, tree_array(tree_leaf("IntProperty")), 0x00);
    p.value.kind = GvasKind::Array;
    for (int32_t v : items) {
        GvasValue item;
        item.kind = GvasKind::Int;
        item.int_value = v;
        p.value.array_items.push_back(std::move(item));
    }
    return p;
}

GvasProperty make_name_array(std::string_view name,
                             const std::vector<std::string>& items) {
    GvasProperty p = base_prop(name, tree_array(tree_leaf("NameProperty")), 0x00);
    p.value.kind = GvasKind::Array;
    for (const std::string& v : items) {
        GvasValue item;
        item.kind = GvasKind::Name;
        item.string_value = GvasFString::from_text(v);
        p.value.array_items.push_back(std::move(item));
    }
    return p;
}

GvasProperty make_int_int_map(std::string_view name,
                              const BcsMap<int32_t, int32_t>& map) {
    GvasProperty p =
        base_prop(name, tree_map("IntProperty", "IntProperty"), 0x00);
    p.value.kind = GvasKind::Map;
    for (const auto& entry : map.entries) {
        GvasValue k;
        k.kind = GvasKind::Int;
        k.int_value = entry.first;
        GvasValue v;
        v.kind = GvasKind::Int;
        v.int_value = entry.second;
        p.value.map_keys.push_back(std::move(k));
        p.value.map_values.push_back(std::move(v));
    }
    return p;
}

GvasProperty make_name_int_map(std::string_view name,
                               const BcsMap<std::string, int32_t>& map) {
    GvasProperty p =
        base_prop(name, tree_map("NameProperty", "IntProperty"), 0x00);
    p.value.kind = GvasKind::Map;
    for (const auto& entry : map.entries) {
        GvasValue k;
        k.kind = GvasKind::Name;
        k.string_value = GvasFString::from_text(entry.first);
        GvasValue v;
        v.kind = GvasKind::Int;
        v.int_value = entry.second;
        p.value.map_keys.push_back(std::move(k));
        p.value.map_values.push_back(std::move(v));
    }
    return p;
}

GvasProperty make_struct_array(std::string_view name, std::string_view struct_name) {
    GvasTypeTree inner = tree_child("StructProperty", struct_name);
    inner.children[0].children.push_back(tree_leaf(kBcsScriptPackage));
    GvasProperty p = base_prop(name, tree_array(std::move(inner)), 0x00);
    p.value.kind = GvasKind::Array;
    return p;
}

// ---------------------------------------------------------------------------
// Parse context and field readers
// ---------------------------------------------------------------------------

struct BcsParseCtx {
    Error error;
    std::vector<std::string>* unknown_fields = nullptr;

    bool ok() const { return error.ok(); }

    bool fail(ErrorCode code, std::string message) {
        if (error.ok()) error = Error::make(code, std::move(message));
        return false;
    }

    void note_unknown(const std::string& path, const GvasProperty& prop) {
        if (unknown_fields != nullptr) {
            unknown_fields->push_back(path + "." + prop.name.text() + " (" +
                                      prop.type_tree.name + ")");
        }
    }

    bool require_type(const GvasProperty& prop, const std::string& path,
                      const char* expected_type, GvasKind expected_kind) {
        if (prop.type_tree.name != expected_type || prop.value.kind != expected_kind ||
            prop.unknown_type) {
            return fail(ErrorCode::KindMismatch,
                        path + "." + prop.name.text() + " expected " + expected_type +
                            " but found " + prop.type_tree.name);
        }
        return true;
    }
};

bool read_int_prop(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                   int32_t& out) {
    if (!ctx.require_type(p, path, "IntProperty", GvasKind::Int)) return false;
    out = p.value.int_value;
    return true;
}

bool read_bool_prop(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                    bool& out) {
    if (!ctx.require_type(p, path, "BoolProperty", GvasKind::Bool)) return false;
    out = p.value.bool_value;
    return true;
}

bool read_float_prop(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                     float& out) {
    if (!ctx.require_type(p, path, "FloatProperty", GvasKind::Float)) return false;
    out = p.value.float_value;
    return true;
}

bool read_str_prop(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                   std::string& out) {
    if (!ctx.require_type(p, path, "StrProperty", GvasKind::Str)) return false;
    out = p.value.string_value.text();
    return true;
}

bool read_name_prop(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                    std::string& out) {
    if (!ctx.require_type(p, path, "NameProperty", GvasKind::Name)) return false;
    out = p.value.string_value.text();
    return true;
}

bool read_datetime_prop(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                        uint64_t& out) {
    if (p.type_tree.name != "StructProperty" || p.type_tree.children.empty() ||
        p.type_tree.children[0].name != "DateTime" ||
        p.value.kind != GvasKind::DateTime || p.unknown_type) {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected StructProperty<DateTime>");
    }
    out = p.value.uint64_value;
    return true;
}

bool read_int_point_prop(BcsParseCtx& ctx, const GvasProperty& p,
                         const std::string& path, int32_t& x, int32_t& y) {
    if (p.type_tree.name != "StructProperty" || p.type_tree.children.empty() ||
        p.type_tree.children[0].name != "IntPoint" ||
        p.value.kind != GvasKind::IntPoint || p.unknown_type) {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected StructProperty<IntPoint>");
    }
    x = p.value.point_x;
    y = p.value.point_y;
    return true;
}

bool read_int_array_prop(BcsParseCtx& ctx, const GvasProperty& p,
                         const std::string& path, std::vector<int32_t>& out) {
    if (p.type_tree.name != "ArrayProperty" || p.value.kind != GvasKind::Array ||
        p.unknown_type || p.type_tree.children.size() != 1 ||
        p.type_tree.children[0].name != "IntProperty") {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected ArrayProperty<IntProperty>");
    }
    out.clear();
    out.reserve(p.value.array_items.size());
    for (const GvasValue& item : p.value.array_items) {
        if (item.kind != GvasKind::Int) {
            return ctx.fail(ErrorCode::KindMismatch,
                            path + "." + p.name.text() + " array element is not Int");
        }
        out.push_back(item.int_value);
    }
    return true;
}

bool read_name_array_prop(BcsParseCtx& ctx, const GvasProperty& p,
                          const std::string& path, std::vector<std::string>& out) {
    if (p.type_tree.name != "ArrayProperty" || p.value.kind != GvasKind::Array ||
        p.unknown_type || p.type_tree.children.size() != 1 ||
        p.type_tree.children[0].name != "NameProperty") {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected ArrayProperty<NameProperty>");
    }
    out.clear();
    out.reserve(p.value.array_items.size());
    for (const GvasValue& item : p.value.array_items) {
        if (item.kind != GvasKind::Name) {
            return ctx.fail(ErrorCode::KindMismatch,
                            path + "." + p.name.text() + " array element is not Name");
        }
        out.push_back(item.string_value.text());
    }
    return true;
}

bool read_int_int_map_prop(BcsParseCtx& ctx, const GvasProperty& p,
                           const std::string& path, BcsMap<int32_t, int32_t>& out) {
    if (p.type_tree.name != "MapProperty" || p.value.kind != GvasKind::Map ||
        p.unknown_type || p.type_tree.children.size() != 2 ||
        p.type_tree.children[0].name != "IntProperty" ||
        p.type_tree.children[1].name != "IntProperty") {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected MapProperty<Int,Int>");
    }
    if (p.value.map_keys.size() != p.value.map_values.size()) {
        return ctx.fail(ErrorCode::ParseError, path + "." + p.name.text() + " map size mismatch");
    }
    out.clear();
    for (size_t i = 0; i < p.value.map_keys.size(); ++i) {
        if (p.value.map_keys[i].kind != GvasKind::Int ||
            p.value.map_values[i].kind != GvasKind::Int) {
            return ctx.fail(ErrorCode::KindMismatch,
                            path + "." + p.name.text() + " map element is not Int");
        }
        out.entries.emplace_back(p.value.map_keys[i].int_value,
                                 p.value.map_values[i].int_value);
    }
    return true;
}

bool read_name_int_map_prop(BcsParseCtx& ctx, const GvasProperty& p,
                            const std::string& path, BcsMap<std::string, int32_t>& out) {
    if (p.type_tree.name != "MapProperty" || p.value.kind != GvasKind::Map ||
        p.unknown_type || p.type_tree.children.size() != 2 ||
        p.type_tree.children[0].name != "NameProperty" ||
        p.type_tree.children[1].name != "IntProperty") {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected MapProperty<Name,Int>");
    }
    if (p.value.map_keys.size() != p.value.map_values.size()) {
        return ctx.fail(ErrorCode::ParseError, path + "." + p.name.text() + " map size mismatch");
    }
    out.clear();
    for (size_t i = 0; i < p.value.map_keys.size(); ++i) {
        if (p.value.map_keys[i].kind != GvasKind::Name ||
            p.value.map_values[i].kind != GvasKind::Int) {
            return ctx.fail(ErrorCode::KindMismatch,
                            path + "." + p.name.text() + " map element kind mismatch");
        }
        out.entries.emplace_back(p.value.map_keys[i].string_value.text(),
                                 p.value.map_values[i].int_value);
    }
    return true;
}

bool read_difficulty_prop(BcsParseCtx& ctx, const GvasProperty& p,
                          const std::string& path, BcsDifficulty& out) {
    if (p.type_tree.name != "EnumProperty" || p.value.kind != GvasKind::Enum ||
        p.unknown_type) {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() + " expected EnumProperty<EBCS_Difficulty>");
    }
    const std::string text = p.value.string_value.text();
    if (!parse_bcs_difficulty_gvas(text, out)) {
        return ctx.fail(ErrorCode::ValidationFailed,
                        path + "." + p.name.text() +
                            " has unknown EBCS_Difficulty value \"" + text + "\"");
    }
    return true;
}

bool read_text_speed_prop(BcsParseCtx& ctx, const GvasProperty& p,
                          const std::string& path, BcsTextSpeedType& out) {
    if (p.type_tree.name != "EnumProperty" || p.value.kind != GvasKind::Enum ||
        p.unknown_type) {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + "." + p.name.text() +
                            " expected EnumProperty<EBCS_TextSpeedType>");
    }
    const std::string text = p.value.string_value.text();
    if (!parse_bcs_text_speed_gvas(text, out)) {
        return ctx.fail(ErrorCode::ValidationFailed,
                        path + "." + p.name.text() +
                            " has unknown EBCS_TextSpeedType value \"" + text + "\"");
    }
    return true;
}

// ---------------------------------------------------------------------------
// Search state / element struct parsing and emission
// ---------------------------------------------------------------------------

bool parse_soul_element(BcsParseCtx& ctx, const GvasValue& item,
                        const std::string& path,
                        BcsSearchSavedSoulAssignment& out) {
    if (item.kind != GvasKind::Struct) {
        return ctx.fail(ErrorCode::KindMismatch, path + " element is not a struct");
    }
    std::set<std::string> seen;
    for (const GvasProperty& p : item.struct_fields) {
        const std::string name = p.name.text();
        const std::string field_path = path + "." + name;
        if (name == "SpotName") {
            if (!seen.insert(name).second)
                return ctx.fail(ErrorCode::ParseError, path + " duplicate field " + name);
            if (!read_name_prop(ctx, p, path, out.spot_name)) return false;
        } else if (name == "SoulID") {
            if (!seen.insert(name).second)
                return ctx.fail(ErrorCode::ParseError, path + " duplicate field " + name);
            if (!read_name_prop(ctx, p, path, out.soul_id)) return false;
        } else {
            ctx.note_unknown(path, p);
            out.unknown_properties.push_back(p);
        }
    }
    return true;
}

bool parse_rabbit_element(BcsParseCtx& ctx, const GvasValue& item,
                          const std::string& path,
                          BcsSearchSavedRabbitAssignment& out) {
    if (item.kind != GvasKind::Struct) {
        return ctx.fail(ErrorCode::KindMismatch, path + " element is not a struct");
    }
    std::set<std::string> seen;
    for (const GvasProperty& p : item.struct_fields) {
        const std::string name = p.name.text();
        if (name == "SpotName") {
            if (!seen.insert(name).second)
                return ctx.fail(ErrorCode::ParseError, path + " duplicate field " + name);
            if (!read_name_prop(ctx, p, path, out.spot_name)) return false;
        } else if (name == "MemoID") {
            if (!seen.insert(name).second)
                return ctx.fail(ErrorCode::ParseError, path + " duplicate field " + name);
            if (!read_name_prop(ctx, p, path, out.memo_id)) return false;
        } else if (name == "bFound") {
            if (!seen.insert(name).second)
                return ctx.fail(ErrorCode::ParseError, path + " duplicate field " + name);
            if (!read_bool_prop(ctx, p, path, out.found)) return false;
        } else {
            ctx.note_unknown(path, p);
            out.unknown_properties.push_back(p);
        }
    }
    return true;
}

bool parse_soul_array(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                      std::vector<BcsSearchSavedSoulAssignment>& out) {
    if (p.type_tree.name != "ArrayProperty" || p.value.kind != GvasKind::Array ||
        p.unknown_type || p.type_tree.children.size() != 1 ||
        p.type_tree.children[0].name != "StructProperty" ||
        p.type_tree.children[0].children.empty() ||
        p.type_tree.children[0].children[0].name != kBcsSearchSavedSoulAssignmentStruct) {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + " expected ArrayProperty<StructProperty<BCS_SearchSavedSoulAssignment>>");
    }
    out.clear();
    out.reserve(p.value.array_items.size());
    for (size_t i = 0; i < p.value.array_items.size(); ++i) {
        BcsSearchSavedSoulAssignment element;
        if (!parse_soul_element(ctx, p.value.array_items[i],
                                path + "[" + std::to_string(i) + "]", element)) {
            return false;
        }
        out.push_back(std::move(element));
    }
    return true;
}

bool parse_rabbit_array(BcsParseCtx& ctx, const GvasProperty& p, const std::string& path,
                        std::vector<BcsSearchSavedRabbitAssignment>& out) {
    if (p.type_tree.name != "ArrayProperty" || p.value.kind != GvasKind::Array ||
        p.unknown_type || p.type_tree.children.size() != 1 ||
        p.type_tree.children[0].name != "StructProperty" ||
        p.type_tree.children[0].children.empty() ||
        p.type_tree.children[0].children[0].name != kBcsSearchSavedRabbitAssignmentStruct) {
        return ctx.fail(ErrorCode::KindMismatch,
                        path + " expected ArrayProperty<StructProperty<BCS_SearchSavedRabbitAssignment>>");
    }
    out.clear();
    out.reserve(p.value.array_items.size());
    for (size_t i = 0; i < p.value.array_items.size(); ++i) {
        BcsSearchSavedRabbitAssignment element;
        if (!parse_rabbit_element(ctx, p.value.array_items[i],
                                  path + "[" + std::to_string(i) + "]", element)) {
            return false;
        }
        out.push_back(std::move(element));
    }
    return true;
}

Result<BcsSearchSaveState> parse_search_state_fields(
    const std::vector<GvasProperty>& properties, BcsParseCtx& ctx,
    const std::string& path) {
    BcsSearchSaveState state;
    std::set<std::string> seen;
    for (const GvasProperty& p : properties) {
        const std::string name = p.name.text();
        const bool known =
            name == "bInProgress" || name == "bWin" || name == "PlayerAlcohol" ||
            name == "FamAlcohol" || name == "RemainingSearchCount" ||
            name == "MaxSearchCount" || name == "SoulAssignments" ||
            name == "RabbitSpotName" || name == "bRabbitFound" ||
            name == "RabbitAssignments" || name == "bFamRoomDocumentsRead" ||
            name == "bBarDrinkUsed";
        if (!known) {
            ctx.note_unknown(path, p);
            state.unknown_properties.push_back(p);
            continue;
        }
        if (!seen.insert(name).second) {
            ctx.fail(ErrorCode::ParseError, path + " duplicate field " + name);
            return Result<BcsSearchSaveState>::failure(ctx.error);
        }
        bool ok = true;
        if (name == "bInProgress")
            ok = read_bool_prop(ctx, p, path, state.in_progress);
        else if (name == "bWin")
            ok = read_bool_prop(ctx, p, path, state.win);
        else if (name == "PlayerAlcohol")
            ok = read_int_prop(ctx, p, path, state.player_alcohol);
        else if (name == "FamAlcohol")
            ok = read_int_prop(ctx, p, path, state.fam_alcohol);
        else if (name == "RemainingSearchCount")
            ok = read_int_prop(ctx, p, path, state.remaining_search_count);
        else if (name == "MaxSearchCount")
            ok = read_int_prop(ctx, p, path, state.max_search_count);
        else if (name == "SoulAssignments")
            ok = parse_soul_array(ctx, p, path + ".SoulAssignments",
                                  state.soul_assignments);
        else if (name == "RabbitSpotName")
            ok = read_name_prop(ctx, p, path, state.rabbit_spot_name);
        else if (name == "bRabbitFound")
            ok = read_bool_prop(ctx, p, path, state.rabbit_found);
        else if (name == "RabbitAssignments")
            ok = parse_rabbit_array(ctx, p, path + ".RabbitAssignments",
                                    state.rabbit_assignments);
        else if (name == "bFamRoomDocumentsRead")
            ok = read_bool_prop(ctx, p, path, state.fam_room_documents_read);
        else if (name == "bBarDrinkUsed")
            ok = read_bool_prop(ctx, p, path, state.bar_drink_used);
        if (!ok) return Result<BcsSearchSaveState>::failure(ctx.error);
    }
    return Result<BcsSearchSaveState>::success(std::move(state));
}

void emit_soul_element(GvasValue& item, const BcsSearchSavedSoulAssignment& element,
                       bool force_all) {
    item.kind = GvasKind::Struct;
    item.struct_fields.clear();
    // Elements are always emitted with every field in schema order; force_all
    // documents that canonical behavior even when values are defaults.
    (void)force_all;
    item.struct_fields.push_back(make_name("SpotName", element.spot_name));
    item.struct_fields.push_back(make_name("SoulID", element.soul_id));
    for (const GvasProperty& extra : element.unknown_properties) {
        item.struct_fields.push_back(extra);
    }
}

void emit_rabbit_element(GvasValue& item,
                         const BcsSearchSavedRabbitAssignment& element,
                         bool force_all) {
    item.kind = GvasKind::Struct;
    item.struct_fields.clear();
    (void)force_all;
    item.struct_fields.push_back(make_name("SpotName", element.spot_name));
    item.struct_fields.push_back(make_name("MemoID", element.memo_id));
    item.struct_fields.push_back(make_bool("bFound", element.found));
    for (const GvasProperty& extra : element.unknown_properties) {
        item.struct_fields.push_back(extra);
    }
}

std::vector<GvasProperty> emit_search_state_fields(const BcsSearchSaveState& state,
                                                   bool force_all) {
    std::vector<GvasProperty> out;
    auto add_bool = [&](std::string_view name, bool value, bool def) {
        if (force_all || value != def) out.push_back(make_bool(name, value));
    };
    auto add_int = [&](std::string_view name, int32_t value, int32_t def) {
        if (force_all || value != def) out.push_back(make_int(name, value));
    };
    add_bool("bInProgress", state.in_progress, false);
    add_bool("bWin", state.win, true);
    add_int("PlayerAlcohol", state.player_alcohol, 0);
    add_int("FamAlcohol", state.fam_alcohol, 0);
    add_int("RemainingSearchCount", state.remaining_search_count, 0);
    add_int("MaxSearchCount", state.max_search_count, 0);
    if (force_all || !state.soul_assignments.empty()) {
        GvasProperty arr =
            make_struct_array("SoulAssignments", kBcsSearchSavedSoulAssignmentStruct);
        for (const auto& element : state.soul_assignments) {
            GvasValue item;
            emit_soul_element(item, element, true);
            arr.value.array_items.push_back(std::move(item));
        }
        out.push_back(std::move(arr));
    }
    if (force_all || state.rabbit_spot_name != "None") {
        out.push_back(make_name("RabbitSpotName", state.rabbit_spot_name));
    }
    add_bool("bRabbitFound", state.rabbit_found, false);
    if (force_all || !state.rabbit_assignments.empty()) {
        GvasProperty arr =
            make_struct_array("RabbitAssignments", kBcsSearchSavedRabbitAssignmentStruct);
        for (const auto& element : state.rabbit_assignments) {
            GvasValue item;
            emit_rabbit_element(item, element, true);
            arr.value.array_items.push_back(std::move(item));
        }
        out.push_back(std::move(arr));
    }
    add_bool("bFamRoomDocumentsRead", state.fam_room_documents_read, false);
    add_bool("bBarDrinkUsed", state.bar_drink_used, false);
    for (const GvasProperty& extra : state.unknown_properties) {
        out.push_back(extra);
    }
    return out;
}

bool search_state_is_default(const BcsSearchSaveState& state) {
    return state == BcsSearchSaveState{};
}

// ---------------------------------------------------------------------------
// Generic class-level load/save helpers
// ---------------------------------------------------------------------------

}  // namespace

// ---------------------------------------------------------------------------
// Public enum helpers
// ---------------------------------------------------------------------------

const char* bcs_difficulty_gvas_value(BcsDifficulty value) {
    const char* member = member_name(kDifficultyMembers,
                                     sizeof(kDifficultyMembers) / sizeof(kDifficultyMembers[0]),
                                     static_cast<int32_t>(value));
    if (member == nullptr) return nullptr;
    static thread_local std::string text;
    text = gvas_enum("EBCS_Difficulty", member);
    return text.c_str();
}

bool parse_bcs_difficulty_gvas(std::string_view text, BcsDifficulty& out) {
    const std::string prefix = "EBCS_Difficulty::";
    if (text.size() <= prefix.size() || text.substr(0, prefix.size()) != prefix) {
        return false;
    }
    int32_t value = 0;
    if (!parse_member(kDifficultyMembers,
                      sizeof(kDifficultyMembers) / sizeof(kDifficultyMembers[0]),
                      text.substr(prefix.size()), value)) {
        return false;
    }
    out = static_cast<BcsDifficulty>(value);
    return true;
}

const char* bcs_text_speed_gvas_value(BcsTextSpeedType value) {
    const char* member = member_name(kTextSpeedMembers,
                                     sizeof(kTextSpeedMembers) / sizeof(kTextSpeedMembers[0]),
                                     static_cast<int32_t>(value));
    if (member == nullptr) return nullptr;
    static thread_local std::string text;
    text = gvas_enum("EBCS_TextSpeedType", member);
    return text.c_str();
}

bool parse_bcs_text_speed_gvas(std::string_view text, BcsTextSpeedType& out) {
    const std::string prefix = "EBCS_TextSpeedType::";
    if (text.size() <= prefix.size() || text.substr(0, prefix.size()) != prefix) {
        return false;
    }
    int32_t value = 0;
    if (!parse_member(kTextSpeedMembers,
                      sizeof(kTextSpeedMembers) / sizeof(kTextSpeedMembers[0]),
                      text.substr(prefix.size()), value)) {
        return false;
    }
    out = static_cast<BcsTextSpeedType>(value);
    return true;
}

const char* bcs_text_speed_ini_value(BcsTextSpeedType value) {
    const char* member = member_name(kTextSpeedMembers,
                                     sizeof(kTextSpeedMembers) / sizeof(kTextSpeedMembers[0]),
                                     static_cast<int32_t>(value));
    if (member == nullptr) return nullptr;
    static thread_local std::string text;
    text = ini_enum("EBCS_TextSpeedType", member);
    return text.c_str();
}

bool parse_bcs_text_speed_ini(std::string_view text, BcsTextSpeedType& out) {
    int32_t value = 0;
    if (!parse_ini_enum(kTextSpeedMembers,
                        sizeof(kTextSpeedMembers) / sizeof(kTextSpeedMembers[0]),
                        "EBCS_TextSpeedType", text, value)) {
        return false;
    }
    out = static_cast<BcsTextSpeedType>(value);
    return true;
}

const char* bcs_difficulty_ini_value(BcsDifficulty value) {
    const char* member = member_name(kDifficultyMembers,
                                     sizeof(kDifficultyMembers) / sizeof(kDifficultyMembers[0]),
                                     static_cast<int32_t>(value));
    if (member == nullptr) return nullptr;
    static thread_local std::string text;
    text = ini_enum("EBCS_Difficulty", member);
    return text.c_str();
}

bool parse_bcs_difficulty_ini(std::string_view text, BcsDifficulty& out) {
    int32_t value = 0;
    if (!parse_ini_enum(kDifficultyMembers,
                        sizeof(kDifficultyMembers) / sizeof(kDifficultyMembers[0]),
                        "EBCS_Difficulty", text, value)) {
        return false;
    }
    out = static_cast<BcsDifficulty>(value);
    return true;
}

// ---------------------------------------------------------------------------
// Typed equality
// ---------------------------------------------------------------------------

bool BcsSaveGame::operator==(const BcsSaveGame& o) const {
    return save_data_version == o.save_data_version &&
           clear_round_index == o.clear_round_index && game_level == o.game_level &&
           level_win_count == o.level_win_count &&
           challenge_max_started_internal_level == o.challenge_max_started_internal_level &&
           challenge_battle_round == o.challenge_battle_round &&
           challenge_battle_uses_level4 == o.challenge_battle_uses_level4 &&
           challenge_bgm_game_level == o.challenge_bgm_game_level &&
           each_round_win_counts == o.each_round_win_counts &&
           unlocked_drink_ids == o.unlocked_drink_ids &&
           current_skill_item_ids == o.current_skill_item_ids &&
           skill_item_ranks == o.skill_item_ranks &&
           seen_skill_ranks == o.seen_skill_ranks &&
           achieved_ending_ids == o.achieved_ending_ids &&
           ending_ids_reached_this_run == o.ending_ids_reached_this_run &&
           has_seen_fam_rule_suggest == o.has_seen_fam_rule_suggest &&
           has_seen_drink_deck_help == o.has_seen_drink_deck_help &&
           has_seen_first_play_help == o.has_seen_first_play_help &&
           has_seen_level_help == o.has_seen_level_help &&
           has_seen_fam_trick_help == o.has_seen_fam_trick_help &&
           has_acquired_rabbit_memo == o.has_acquired_rabbit_memo &&
           acquired_tip_ids == o.acquired_tip_ids && read_tip_ids == o.read_tip_ids &&
           seen_painting_ids == o.seen_painting_ids &&
           has_pressed_challenge_button == o.has_pressed_challenge_button &&
           fam_in_room == o.fam_in_room &&
           fam_room_morning_talk_pending == o.fam_room_morning_talk_pending &&
           one_night_count == o.one_night_count &&
           has_won_against_fam == o.has_won_against_fam &&
           alcohol_max == o.alcohol_max &&
           persistent_alcohol_max_bonus == o.persistent_alcohol_max_bonus &&
           coins == o.coins && lp == o.lp &&
           initial_active_trick_count == o.initial_active_trick_count &&
           player_level == o.player_level && total_xp == o.total_xp &&
           difficulty == o.difficulty && run_alcohol_consumed == o.run_alcohol_consumed &&
           bar_drink_bonus_pending == o.bar_drink_bonus_pending &&
           last_saved_time == o.last_saved_time &&
           acquired_soul_counts == o.acquired_soul_counts &&
           owned_key_item_ids == o.owned_key_item_ids &&
           ever_acquired_key_item_ids == o.ever_acquired_key_item_ids &&
           pending_next_round_soul_ids == o.pending_next_round_soul_ids &&
           recent_acquired_soul_ids == o.recent_acquired_soul_ids &&
           search_state == o.search_state;
}

bool BcsGameUserSettings::operator==(const BcsGameUserSettings& o) const {
    return text_speed_type == o.text_speed_type &&
           sound_volume_master == o.sound_volume_master &&
           sound_volume_bgm == o.sound_volume_bgm &&
           sound_volume_se == o.sound_volume_se &&
           sound_volume_voice == o.sound_volume_voice &&
           look_sensitivity_mouse == o.look_sensitivity_mouse &&
           look_sensitivity_gamepad == o.look_sensitivity_gamepad &&
           special_screen_effect == o.special_screen_effect &&
           search_field_of_view == o.search_field_of_view &&
           search_move_speed_percent == o.search_move_speed_percent &&
           invert_look_y_mouse == o.invert_look_y_mouse &&
           invert_look_y_gamepad == o.invert_look_y_gamepad &&
           move_key_preset == o.move_key_preset &&
           borderless_render_resolution_x == o.borderless_render_resolution_x &&
           borderless_render_resolution_y == o.borderless_render_resolution_y &&
           dialogue_text_speed_scale == o.dialogue_text_speed_scale &&
           dialogue_ignore_user_text_speed == o.dialogue_ignore_user_text_speed &&
           bacchus_defaults_applied == o.bacchus_defaults_applied &&
           move_key_preset_initialized == o.move_key_preset_initialized;
}

// ---------------------------------------------------------------------------
// Property-list conversions
// ---------------------------------------------------------------------------

Result<BcsSearchSaveState> bcs_search_state_from_properties(
    const std::vector<GvasProperty>& properties, std::vector<std::string>* unknown_fields,
    const std::string& path_prefix) {
    BcsParseCtx ctx;
    ctx.unknown_fields = unknown_fields;
    return parse_search_state_fields(properties, ctx, path_prefix);
}

Result<std::vector<GvasProperty>> bcs_search_state_to_properties(
    const BcsSearchSaveState& state, bool force_all_fields) {
    return Result<std::vector<GvasProperty>>::success(
        emit_search_state_fields(state, force_all_fields));
}

Result<BcsSaveGame> bcs_savegame_from_properties(
    const std::vector<GvasProperty>& properties, std::vector<std::string>* unknown_fields) {
    BcsParseCtx ctx;
    ctx.unknown_fields = unknown_fields;
    const std::string path = "BCS_SaveGame";
    BcsSaveGame game;
    std::set<std::string> seen;
    const std::vector<std::string> known_names = {
        "SaveDataVersion", "ClearRoundIndex", "GameLevel", "LevelWinCount",
        "ChallengeMaxStartedInternalLevel", "ChallengeBattleRound",
        "bChallengeBattleUsesLevel4", "ChallengeBGMGameLevel", "EachRoundWinCounts",
        "UnlockedDrinkIDs", "CurrentSkillItemIDs", "SkillItemRanks", "SeenSkillRanks",
        "AchievedEndingIDs", "EndingIDsReachedThisRun", "bHasSeenFamRuleSuggest",
        "bHasSeenDrinkDeckHelp", "bHasSeenFirstPlayHelp", "bHasSeenLevelHelp",
        "bHasSeenFamTrickHelp", "bHasAcquiredRabbitMemo", "AcquiredTipIDs",
        "ReadTipIDs", "SeenPaintingIDs", "bHasPressedChallengeButton", "bFamInRoom",
        "bFamRoomMorningTalkPending", "OneNightCount", "bHasWonAgainstFam", "AlcoholMax",
        "PersistentAlcoholMaxBonus", "Coins", "LP", "InitialActiveTrickCount",
        "PlayerLevel", "TotalXP", "Difficulty", "RunAlcoholConsumed",
        "bBarDrinkBonusPending", "LastSavedTime", "AcquiredSoulCounts", "OwnedKeyItemIDs",
        "EverAcquiredKeyItemIDs", "PendingNextRoundSoulIDs", "RecentAcquiredSoulIDs",
        "SearchState"};
    for (const GvasProperty& p : properties) {
        const std::string name = p.name.text();
        if (std::find(known_names.begin(), known_names.end(), name) == known_names.end()) {
            ctx.note_unknown(path, p);
            continue;
        }
        if (!seen.insert(name).second) {
            return Result<BcsSaveGame>::failure(
                ErrorCode::ParseError, path + " duplicate field " + name);
        }
        bool ok = true;
        if (name == "SaveDataVersion")
            ok = read_int_prop(ctx, p, path, game.save_data_version);
        else if (name == "ClearRoundIndex")
            ok = read_int_prop(ctx, p, path, game.clear_round_index);
        else if (name == "GameLevel")
            ok = read_int_prop(ctx, p, path, game.game_level);
        else if (name == "LevelWinCount")
            ok = read_int_prop(ctx, p, path, game.level_win_count);
        else if (name == "ChallengeMaxStartedInternalLevel")
            ok = read_int_prop(ctx, p, path, game.challenge_max_started_internal_level);
        else if (name == "ChallengeBattleRound")
            ok = read_int_prop(ctx, p, path, game.challenge_battle_round);
        else if (name == "bChallengeBattleUsesLevel4")
            ok = read_bool_prop(ctx, p, path, game.challenge_battle_uses_level4);
        else if (name == "ChallengeBGMGameLevel")
            ok = read_int_prop(ctx, p, path, game.challenge_bgm_game_level);
        else if (name == "EachRoundWinCounts")
            ok = read_int_int_map_prop(ctx, p, path, game.each_round_win_counts);
        else if (name == "UnlockedDrinkIDs")
            ok = read_int_array_prop(ctx, p, path, game.unlocked_drink_ids);
        else if (name == "CurrentSkillItemIDs")
            ok = read_int_array_prop(ctx, p, path, game.current_skill_item_ids);
        else if (name == "SkillItemRanks")
            ok = read_int_int_map_prop(ctx, p, path, game.skill_item_ranks);
        else if (name == "SeenSkillRanks")
            ok = read_int_int_map_prop(ctx, p, path, game.seen_skill_ranks);
        else if (name == "AchievedEndingIDs")
            ok = read_int_array_prop(ctx, p, path, game.achieved_ending_ids);
        else if (name == "EndingIDsReachedThisRun")
            ok = read_int_array_prop(ctx, p, path, game.ending_ids_reached_this_run);
        else if (name == "bHasSeenFamRuleSuggest")
            ok = read_bool_prop(ctx, p, path, game.has_seen_fam_rule_suggest);
        else if (name == "bHasSeenDrinkDeckHelp")
            ok = read_bool_prop(ctx, p, path, game.has_seen_drink_deck_help);
        else if (name == "bHasSeenFirstPlayHelp")
            ok = read_bool_prop(ctx, p, path, game.has_seen_first_play_help);
        else if (name == "bHasSeenLevelHelp")
            ok = read_bool_prop(ctx, p, path, game.has_seen_level_help);
        else if (name == "bHasSeenFamTrickHelp")
            ok = read_bool_prop(ctx, p, path, game.has_seen_fam_trick_help);
        else if (name == "bHasAcquiredRabbitMemo")
            ok = read_bool_prop(ctx, p, path, game.has_acquired_rabbit_memo);
        else if (name == "AcquiredTipIDs")
            ok = read_name_array_prop(ctx, p, path, game.acquired_tip_ids);
        else if (name == "ReadTipIDs")
            ok = read_name_array_prop(ctx, p, path, game.read_tip_ids);
        else if (name == "SeenPaintingIDs")
            ok = read_name_array_prop(ctx, p, path, game.seen_painting_ids);
        else if (name == "bHasPressedChallengeButton")
            ok = read_bool_prop(ctx, p, path, game.has_pressed_challenge_button);
        else if (name == "bFamInRoom")
            ok = read_bool_prop(ctx, p, path, game.fam_in_room);
        else if (name == "bFamRoomMorningTalkPending")
            ok = read_bool_prop(ctx, p, path, game.fam_room_morning_talk_pending);
        else if (name == "OneNightCount")
            ok = read_int_prop(ctx, p, path, game.one_night_count);
        else if (name == "bHasWonAgainstFam")
            ok = read_bool_prop(ctx, p, path, game.has_won_against_fam);
        else if (name == "AlcoholMax")
            ok = read_int_prop(ctx, p, path, game.alcohol_max);
        else if (name == "PersistentAlcoholMaxBonus")
            ok = read_int_prop(ctx, p, path, game.persistent_alcohol_max_bonus);
        else if (name == "Coins")
            ok = read_int_prop(ctx, p, path, game.coins);
        else if (name == "LP")
            ok = read_int_prop(ctx, p, path, game.lp);
        else if (name == "InitialActiveTrickCount")
            ok = read_int_prop(ctx, p, path, game.initial_active_trick_count);
        else if (name == "PlayerLevel")
            ok = read_int_prop(ctx, p, path, game.player_level);
        else if (name == "TotalXP")
            ok = read_int_prop(ctx, p, path, game.total_xp);
        else if (name == "Difficulty")
            ok = read_difficulty_prop(ctx, p, path, game.difficulty);
        else if (name == "RunAlcoholConsumed")
            ok = read_int_prop(ctx, p, path, game.run_alcohol_consumed);
        else if (name == "bBarDrinkBonusPending")
            ok = read_bool_prop(ctx, p, path, game.bar_drink_bonus_pending);
        else if (name == "LastSavedTime")
            ok = read_datetime_prop(ctx, p, path, game.last_saved_time);
        else if (name == "AcquiredSoulCounts")
            ok = read_name_int_map_prop(ctx, p, path, game.acquired_soul_counts);
        else if (name == "OwnedKeyItemIDs")
            ok = read_name_array_prop(ctx, p, path, game.owned_key_item_ids);
        else if (name == "EverAcquiredKeyItemIDs")
            ok = read_name_array_prop(ctx, p, path, game.ever_acquired_key_item_ids);
        else if (name == "PendingNextRoundSoulIDs")
            ok = read_name_array_prop(ctx, p, path, game.pending_next_round_soul_ids);
        else if (name == "RecentAcquiredSoulIDs")
            ok = read_name_array_prop(ctx, p, path, game.recent_acquired_soul_ids);
        else if (name == "SearchState") {
            if (p.type_tree.name != "StructProperty" || p.type_tree.children.empty() ||
                p.type_tree.children[0].name != kBcsSearchSaveStateStruct ||
                p.value.kind != GvasKind::Struct || p.unknown_type) {
                ok = ctx.fail(ErrorCode::KindMismatch,
                              path + ".SearchState expected StructProperty<BCS_SearchSaveState>");
            } else {
                Result<BcsSearchSaveState> state = parse_search_state_fields(
                    p.value.struct_fields, ctx, path + ".SearchState");
                if (!state.ok()) {
                    return Result<BcsSaveGame>::failure(state.error());
                }
                game.search_state = state.take();
            }
        }
        if (!ok) return Result<BcsSaveGame>::failure(ctx.error);
    }
    if (game.save_data_version < 0) {
        return Result<BcsSaveGame>::failure(
            ErrorCode::ValidationFailed,
            path + ".SaveDataVersion is negative (" +
                std::to_string(game.save_data_version) + ")");
    }
    // No upper bound: the shipping original writes SaveDataVersion=19 and the
    // recovered property layout is the same for every observed value, so any
    // non-negative version is accepted and preserved on re-save.
    return Result<BcsSaveGame>::success(std::move(game));
}

Result<std::vector<GvasProperty>> bcs_savegame_to_properties(
    const BcsSaveGame& game, const std::vector<GvasProperty>& extra_properties) {
    if (game.save_data_version < 0) {
        return Result<std::vector<GvasProperty>>::failure(
            ErrorCode::ValidationFailed, "BCS_SaveGame.SaveDataVersion is negative");
    }
    std::vector<GvasProperty> out;
    auto add_int = [&](std::string_view name, int32_t value, int32_t def) {
        if (value != def) out.push_back(make_int(name, value));
    };
    auto add_bool = [&](std::string_view name, bool value) {
        if (value) out.push_back(make_bool(name, value));
    };
    add_int("SaveDataVersion", game.save_data_version, 0);
    add_int("ClearRoundIndex", game.clear_round_index, 0);
    add_int("GameLevel", game.game_level, 1);
    add_int("LevelWinCount", game.level_win_count, 0);
    add_int("ChallengeMaxStartedInternalLevel", game.challenge_max_started_internal_level, 1);
    add_int("ChallengeBattleRound", game.challenge_battle_round, 0);
    add_bool("bChallengeBattleUsesLevel4", game.challenge_battle_uses_level4);
    add_int("ChallengeBGMGameLevel", game.challenge_bgm_game_level, 0);
    if (!game.each_round_win_counts.empty())
        out.push_back(make_int_int_map("EachRoundWinCounts", game.each_round_win_counts));
    if (!game.unlocked_drink_ids.empty())
        out.push_back(make_int_array("UnlockedDrinkIDs", game.unlocked_drink_ids));
    if (!game.current_skill_item_ids.empty())
        out.push_back(make_int_array("CurrentSkillItemIDs", game.current_skill_item_ids));
    if (!game.skill_item_ranks.empty())
        out.push_back(make_int_int_map("SkillItemRanks", game.skill_item_ranks));
    if (!game.seen_skill_ranks.empty())
        out.push_back(make_int_int_map("SeenSkillRanks", game.seen_skill_ranks));
    if (!game.achieved_ending_ids.empty())
        out.push_back(make_int_array("AchievedEndingIDs", game.achieved_ending_ids));
    if (!game.ending_ids_reached_this_run.empty())
        out.push_back(make_int_array("EndingIDsReachedThisRun",
                                     game.ending_ids_reached_this_run));
    add_bool("bHasSeenFamRuleSuggest", game.has_seen_fam_rule_suggest);
    add_bool("bHasSeenDrinkDeckHelp", game.has_seen_drink_deck_help);
    add_bool("bHasSeenFirstPlayHelp", game.has_seen_first_play_help);
    add_bool("bHasSeenLevelHelp", game.has_seen_level_help);
    add_bool("bHasSeenFamTrickHelp", game.has_seen_fam_trick_help);
    add_bool("bHasAcquiredRabbitMemo", game.has_acquired_rabbit_memo);
    if (!game.acquired_tip_ids.empty())
        out.push_back(make_name_array("AcquiredTipIDs", game.acquired_tip_ids));
    if (!game.read_tip_ids.empty())
        out.push_back(make_name_array("ReadTipIDs", game.read_tip_ids));
    if (!game.seen_painting_ids.empty())
        out.push_back(make_name_array("SeenPaintingIDs", game.seen_painting_ids));
    add_bool("bHasPressedChallengeButton", game.has_pressed_challenge_button);
    add_bool("bFamInRoom", game.fam_in_room);
    add_bool("bFamRoomMorningTalkPending", game.fam_room_morning_talk_pending);
    add_int("OneNightCount", game.one_night_count, 0);
    add_bool("bHasWonAgainstFam", game.has_won_against_fam);
    add_int("AlcoholMax", game.alcohol_max, 0);
    add_int("PersistentAlcoholMaxBonus", game.persistent_alcohol_max_bonus, 0);
    add_int("Coins", game.coins, 0);
    add_int("LP", game.lp, 0);
    add_int("InitialActiveTrickCount", game.initial_active_trick_count, 0);
    add_int("PlayerLevel", game.player_level, 1);
    add_int("TotalXP", game.total_xp, 0);
    if (game.difficulty != BcsDifficulty::Normal) {
        const char* text = bcs_difficulty_gvas_value(game.difficulty);
        if (text == nullptr) {
            return Result<std::vector<GvasProperty>>::failure(
                ErrorCode::ValidationFailed, "invalid BcsDifficulty value");
        }
        out.push_back(make_enum("Difficulty", "EBCS_Difficulty", text));
    }
    add_int("RunAlcoholConsumed", game.run_alcohol_consumed, 0);
    add_bool("bBarDrinkBonusPending", game.bar_drink_bonus_pending);
    if (game.last_saved_time != 0)
        out.push_back(make_datetime("LastSavedTime", game.last_saved_time));
    if (!game.acquired_soul_counts.empty())
        out.push_back(make_name_int_map("AcquiredSoulCounts", game.acquired_soul_counts));
    if (!game.owned_key_item_ids.empty())
        out.push_back(make_name_array("OwnedKeyItemIDs", game.owned_key_item_ids));
    if (!game.ever_acquired_key_item_ids.empty())
        out.push_back(
            make_name_array("EverAcquiredKeyItemIDs", game.ever_acquired_key_item_ids));
    if (!game.pending_next_round_soul_ids.empty())
        out.push_back(
            make_name_array("PendingNextRoundSoulIDs", game.pending_next_round_soul_ids));
    if (!game.recent_acquired_soul_ids.empty())
        out.push_back(
            make_name_array("RecentAcquiredSoulIDs", game.recent_acquired_soul_ids));
    if (!search_state_is_default(game.search_state)) {
        GvasProperty p = make_struct_prop("SearchState", kBcsSearchSaveStateStruct);
        p.value.struct_fields = emit_search_state_fields(game.search_state, false);
        out.push_back(std::move(p));
    }
    for (const GvasProperty& extra : extra_properties) out.push_back(extra);
    return Result<std::vector<GvasProperty>>::success(std::move(out));
}

Result<BcsSystemSaveGame> bcs_system_savegame_from_properties(
    const std::vector<GvasProperty>& properties, std::vector<std::string>* unknown_fields) {
    BcsParseCtx ctx;
    ctx.unknown_fields = unknown_fields;
    const std::string path = "BCS_SystemSaveGame";
    BcsSystemSaveGame save;
    std::set<std::string> seen;
    for (const GvasProperty& p : properties) {
        const std::string name = p.name.text();
        if (name == "SaveDataVersion") {
            if (!seen.insert(name).second)
                return Result<BcsSystemSaveGame>::failure(ErrorCode::ParseError,
                                                          path + " duplicate field " + name);
            if (!read_int_prop(ctx, p, path, save.save_data_version))
                return Result<BcsSystemSaveGame>::failure(ctx.error);
        } else if (name == "CultureName") {
            if (!seen.insert(name).second)
                return Result<BcsSystemSaveGame>::failure(ErrorCode::ParseError,
                                                          path + " duplicate field " + name);
            if (!read_str_prop(ctx, p, path, save.culture_name))
                return Result<BcsSystemSaveGame>::failure(ctx.error);
        } else {
            ctx.note_unknown(path, p);
        }
    }
    if (save.save_data_version < 0) {
        return Result<BcsSystemSaveGame>::failure(
            ErrorCode::ValidationFailed, path + ".SaveDataVersion is negative");
    }
    // No upper bound (see BCS_SaveGame comment above): the live original wrote
    // SaveDataVersion=1 and the layout is unchanged for newer values.
    return Result<BcsSystemSaveGame>::success(std::move(save));
}

Result<std::vector<GvasProperty>> bcs_system_savegame_to_properties(
    const BcsSystemSaveGame& save, const std::vector<GvasProperty>& extra_properties) {
    if (save.save_data_version < 0) {
        return Result<std::vector<GvasProperty>>::failure(
            ErrorCode::ValidationFailed, "BCS_SystemSaveGame.SaveDataVersion is negative");
    }
    std::vector<GvasProperty> out;
    if (save.save_data_version != 0)
        out.push_back(make_int("SaveDataVersion", save.save_data_version));
    if (!save.culture_name.empty())
        out.push_back(make_str("CultureName", save.culture_name));
    for (const GvasProperty& extra : extra_properties) out.push_back(extra);
    return Result<std::vector<GvasProperty>>::success(std::move(out));
}

Result<BcsGameUserSettings> bcs_game_user_settings_from_properties(
    const std::vector<GvasProperty>& properties, std::vector<std::string>* unknown_fields) {
    BcsParseCtx ctx;
    ctx.unknown_fields = unknown_fields;
    const std::string path = "BCS_GameUserSettings";
    BcsGameUserSettings s;
    std::set<std::string> seen;
    const std::vector<std::string> known_names = {
        "TextSpeedType", "SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE",
        "SoundVolumeVoice", "LookSensitivityMouse", "LookSensitivityGamepad",
        "bSpecialScreenEffect", "SearchFieldOfView", "SearchMoveSpeedPercent",
        "bInvertLookYMouse", "bInvertLookYGamepad", "MoveKeyPreset",
        "BorderlessRenderResolution", "DialogueTextSpeedScale",
        "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
        "bMoveKeyPresetInitialized"};
    for (const GvasProperty& p : properties) {
        const std::string name = p.name.text();
        if (std::find(known_names.begin(), known_names.end(), name) == known_names.end()) {
            ctx.note_unknown(path, p);
            continue;
        }
        if (!seen.insert(name).second) {
            return Result<BcsGameUserSettings>::failure(
                ErrorCode::ParseError, path + " duplicate field " + name);
        }
        bool ok = true;
        if (name == "TextSpeedType")
            ok = read_text_speed_prop(ctx, p, path, s.text_speed_type);
        else if (name == "SoundVolumeMaster")
            ok = read_int_prop(ctx, p, path, s.sound_volume_master);
        else if (name == "SoundVolumeBGM")
            ok = read_int_prop(ctx, p, path, s.sound_volume_bgm);
        else if (name == "SoundVolumeSE")
            ok = read_int_prop(ctx, p, path, s.sound_volume_se);
        else if (name == "SoundVolumeVoice")
            ok = read_int_prop(ctx, p, path, s.sound_volume_voice);
        else if (name == "LookSensitivityMouse")
            ok = read_int_prop(ctx, p, path, s.look_sensitivity_mouse);
        else if (name == "LookSensitivityGamepad")
            ok = read_int_prop(ctx, p, path, s.look_sensitivity_gamepad);
        else if (name == "bSpecialScreenEffect")
            ok = read_bool_prop(ctx, p, path, s.special_screen_effect);
        else if (name == "SearchFieldOfView")
            ok = read_int_prop(ctx, p, path, s.search_field_of_view);
        else if (name == "SearchMoveSpeedPercent")
            ok = read_int_prop(ctx, p, path, s.search_move_speed_percent);
        else if (name == "bInvertLookYMouse")
            ok = read_bool_prop(ctx, p, path, s.invert_look_y_mouse);
        else if (name == "bInvertLookYGamepad")
            ok = read_bool_prop(ctx, p, path, s.invert_look_y_gamepad);
        else if (name == "MoveKeyPreset")
            ok = read_name_prop(ctx, p, path, s.move_key_preset);
        else if (name == "BorderlessRenderResolution")
            ok = read_int_point_prop(ctx, p, path, s.borderless_render_resolution_x,
                                     s.borderless_render_resolution_y);
        else if (name == "DialogueTextSpeedScale")
            ok = read_float_prop(ctx, p, path, s.dialogue_text_speed_scale);
        else if (name == "bDialogueIgnoreUserTextSpeed")
            ok = read_bool_prop(ctx, p, path, s.dialogue_ignore_user_text_speed);
        else if (name == "bBacchusDefaultsApplied")
            ok = read_bool_prop(ctx, p, path, s.bacchus_defaults_applied);
        else if (name == "bMoveKeyPresetInitialized")
            ok = read_bool_prop(ctx, p, path, s.move_key_preset_initialized);
        if (!ok) return Result<BcsGameUserSettings>::failure(ctx.error);
    }
    return Result<BcsGameUserSettings>::success(std::move(s));
}

Result<std::vector<GvasProperty>> bcs_game_user_settings_to_properties(
    const BcsGameUserSettings& s, const std::vector<GvasProperty>& extra_properties) {
    std::vector<GvasProperty> out;
    auto add_int = [&](std::string_view name, int32_t value, int32_t def) {
        if (value != def) out.push_back(make_int(name, value));
    };
    auto add_bool = [&](std::string_view name, bool value, bool def) {
        if (value != def) out.push_back(make_bool(name, value));
    };
    if (s.text_speed_type != BcsTextSpeedType::Normal) {
        const char* text = bcs_text_speed_gvas_value(s.text_speed_type);
        if (text == nullptr) {
            return Result<std::vector<GvasProperty>>::failure(
                ErrorCode::ValidationFailed, "invalid BcsTextSpeedType value");
        }
        out.push_back(make_enum("TextSpeedType", "EBCS_TextSpeedType", text));
    }
    add_int("SoundVolumeMaster", s.sound_volume_master, 100);
    add_int("SoundVolumeBGM", s.sound_volume_bgm, 100);
    add_int("SoundVolumeSE", s.sound_volume_se, 100);
    add_int("SoundVolumeVoice", s.sound_volume_voice, 100);
    add_int("LookSensitivityMouse", s.look_sensitivity_mouse, 3);
    add_int("LookSensitivityGamepad", s.look_sensitivity_gamepad, 3);
    add_bool("bSpecialScreenEffect", s.special_screen_effect, true);
    add_int("SearchFieldOfView", s.search_field_of_view, 80);
    add_int("SearchMoveSpeedPercent", s.search_move_speed_percent, 100);
    add_bool("bInvertLookYMouse", s.invert_look_y_mouse, false);
    add_bool("bInvertLookYGamepad", s.invert_look_y_gamepad, false);
    if (s.move_key_preset != "WASD")
        out.push_back(make_name("MoveKeyPreset", s.move_key_preset));
    if (s.borderless_render_resolution_x != 0 ||
        s.borderless_render_resolution_y != 0) {
        out.push_back(make_int_point("BorderlessRenderResolution",
                                     s.borderless_render_resolution_x,
                                     s.borderless_render_resolution_y));
    }
    if (s.dialogue_text_speed_scale != 1.0f)
        out.push_back(make_float("DialogueTextSpeedScale", s.dialogue_text_speed_scale));
    add_bool("bDialogueIgnoreUserTextSpeed", s.dialogue_ignore_user_text_speed, false);
    add_bool("bBacchusDefaultsApplied", s.bacchus_defaults_applied, true);
    add_bool("bMoveKeyPresetInitialized", s.move_key_preset_initialized, true);
    for (const GvasProperty& extra : extra_properties) out.push_back(extra);
    return Result<std::vector<GvasProperty>>::success(std::move(out));
}

// ---------------------------------------------------------------------------
// File-level load / save
// ---------------------------------------------------------------------------

namespace {

GvasParseOptions gvas_options(bool tolerant) {
    GvasParseOptions options;
    options.tolerant_version = tolerant;
    return options;
}

Result<BcsSaveGameFile> load_bcs_savegame_file_impl(std::string_view bytes,
                                                    bool tolerant) {
    Result<GvasDocument> parsed = parse_gvas(bytes, gvas_options(tolerant));
    if (!parsed.ok()) return Result<BcsSaveGameFile>::failure(parsed.error());
    const GvasDocument& doc = parsed.value();
    const std::string class_name = doc.class_name.text();
    if (class_name != kBcsSaveGameClass) {
        return Result<BcsSaveGameFile>::failure(
            ErrorCode::KindMismatch,
            "unexpected save game class \"" + class_name + "\" (expected \"" +
                kBcsSaveGameClass + "\")");
    }
    std::vector<std::string> unknown_fields;
    std::vector<GvasProperty> unknown_props;
    {
        // First collect top-level unknowns, then attach them to the file
        // object so they survive save_bcs_savegame_file().
        const std::vector<std::string> known_names = {
            "SaveDataVersion", "ClearRoundIndex", "GameLevel", "LevelWinCount",
            "ChallengeMaxStartedInternalLevel", "ChallengeBattleRound",
            "bChallengeBattleUsesLevel4", "ChallengeBGMGameLevel", "EachRoundWinCounts",
            "UnlockedDrinkIDs", "CurrentSkillItemIDs", "SkillItemRanks",
            "SeenSkillRanks", "AchievedEndingIDs", "EndingIDsReachedThisRun",
            "bHasSeenFamRuleSuggest", "bHasSeenDrinkDeckHelp", "bHasSeenFirstPlayHelp",
            "bHasSeenLevelHelp", "bHasSeenFamTrickHelp", "bHasAcquiredRabbitMemo",
            "AcquiredTipIDs", "ReadTipIDs", "SeenPaintingIDs",
            "bHasPressedChallengeButton", "bFamInRoom", "bFamRoomMorningTalkPending",
            "OneNightCount", "bHasWonAgainstFam", "AlcoholMax",
            "PersistentAlcoholMaxBonus", "Coins", "LP", "InitialActiveTrickCount",
            "PlayerLevel", "TotalXP", "Difficulty", "RunAlcoholConsumed",
            "bBarDrinkBonusPending", "LastSavedTime", "AcquiredSoulCounts",
            "OwnedKeyItemIDs", "EverAcquiredKeyItemIDs", "PendingNextRoundSoulIDs",
            "RecentAcquiredSoulIDs", "SearchState"};
        for (const GvasProperty& p : doc.properties) {
            const std::string name = p.name.text();
            if (std::find(known_names.begin(), known_names.end(), name) ==
                known_names.end()) {
                unknown_props.push_back(p);
            }
        }
    }
    Result<BcsSaveGame> game = bcs_savegame_from_properties(doc.properties, &unknown_fields);
    if (!game.ok()) return Result<BcsSaveGameFile>::failure(game.error());
    BcsSaveGameFile file;
    file.header = doc.header;
    file.game = game.take();
    file.unknown_properties = std::move(unknown_props);
    file.unknown_fields = std::move(unknown_fields);
    return Result<BcsSaveGameFile>::success(std::move(file));
}

}  // namespace

Result<BcsSaveGameFile> load_bcs_savegame_file(std::string_view bytes) {
    return load_bcs_savegame_file_impl(bytes, true);
}

Result<BcsSaveGameFile> load_bcs_savegame_file_tolerant(std::string_view bytes) {
    return load_bcs_savegame_file_impl(bytes, true);
}

Result<std::string> save_bcs_savegame_file(const BcsSaveGameFile& file) {
    Result<std::vector<GvasProperty>> props =
        bcs_savegame_to_properties(file.game, file.unknown_properties);
    if (!props.ok()) return Result<std::string>::failure(props.error());
    GvasDocument doc;
    doc.header = file.header;
    doc.class_name = GvasFString::from_text(kBcsSaveGameClass);
    doc.properties = props.take();
    return serialize_gvas(doc);
}

namespace {

Result<BcsSystemSaveFile> load_bcs_system_save_file_impl(std::string_view bytes,
                                                         bool tolerant) {
    Result<GvasDocument> parsed = parse_gvas(bytes, gvas_options(tolerant));
    if (!parsed.ok()) return Result<BcsSystemSaveFile>::failure(parsed.error());
    const GvasDocument& doc = parsed.value();
    const std::string class_name = doc.class_name.text();
    if (class_name != kBcsSystemSaveGameClass) {
        return Result<BcsSystemSaveFile>::failure(
            ErrorCode::KindMismatch,
            "unexpected save game class \"" + class_name + "\" (expected \"" +
                kBcsSystemSaveGameClass + "\")");
    }
    std::vector<std::string> unknown_fields;
    std::vector<GvasProperty> unknown_props;
    for (const GvasProperty& p : doc.properties) {
        const std::string name = p.name.text();
        if (name != "SaveDataVersion" && name != "CultureName") {
            unknown_props.push_back(p);
        }
    }
    Result<BcsSystemSaveGame> data =
        bcs_system_savegame_from_properties(doc.properties, &unknown_fields);
    if (!data.ok()) return Result<BcsSystemSaveFile>::failure(data.error());
    BcsSystemSaveFile file;
    file.header = doc.header;
    file.data = data.take();
    file.unknown_properties = std::move(unknown_props);
    file.unknown_fields = std::move(unknown_fields);
    return Result<BcsSystemSaveFile>::success(std::move(file));
}

}  // namespace

Result<BcsSystemSaveFile> load_bcs_system_save_file(std::string_view bytes) {
    return load_bcs_system_save_file_impl(bytes, true);
}

Result<BcsSystemSaveFile> load_bcs_system_save_file_tolerant(std::string_view bytes) {
    return load_bcs_system_save_file_impl(bytes, true);
}

Result<std::string> save_bcs_system_save_file(const BcsSystemSaveFile& file) {
    Result<std::vector<GvasProperty>> props =
        bcs_system_savegame_to_properties(file.data, file.unknown_properties);
    if (!props.ok()) return Result<std::string>::failure(props.error());
    GvasDocument doc;
    doc.header = file.header;
    doc.class_name = GvasFString::from_text(kBcsSystemSaveGameClass);
    doc.properties = props.take();
    return serialize_gvas(doc);
}

namespace {

Result<BcsGameUserSettingsFile> load_bcs_game_user_settings_file_impl(
    std::string_view bytes, bool tolerant) {
    Result<GvasDocument> parsed = parse_gvas(bytes, gvas_options(tolerant));
    if (!parsed.ok()) return Result<BcsGameUserSettingsFile>::failure(parsed.error());
    const GvasDocument& doc = parsed.value();
    const std::string class_name = doc.class_name.text();
    if (class_name != kBcsGameUserSettingsClass) {
        return Result<BcsGameUserSettingsFile>::failure(
            ErrorCode::KindMismatch,
            "unexpected save game class \"" + class_name + "\" (expected \"" +
                kBcsGameUserSettingsClass + "\")");
    }
    const std::vector<std::string> known_names = {
        "TextSpeedType", "SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE",
        "SoundVolumeVoice", "LookSensitivityMouse", "LookSensitivityGamepad",
        "bSpecialScreenEffect", "SearchFieldOfView", "SearchMoveSpeedPercent",
        "bInvertLookYMouse", "bInvertLookYGamepad", "MoveKeyPreset",
        "BorderlessRenderResolution", "DialogueTextSpeedScale",
        "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
        "bMoveKeyPresetInitialized"};
    std::vector<std::string> unknown_fields;
    std::vector<GvasProperty> unknown_props;
    for (const GvasProperty& p : doc.properties) {
        if (std::find(known_names.begin(), known_names.end(), p.name.text()) ==
            known_names.end()) {
            unknown_props.push_back(p);
        }
    }
    Result<BcsGameUserSettings> settings =
        bcs_game_user_settings_from_properties(doc.properties, &unknown_fields);
    if (!settings.ok()) return Result<BcsGameUserSettingsFile>::failure(settings.error());
    BcsGameUserSettingsFile file;
    file.header = doc.header;
    file.settings = settings.take();
    file.unknown_properties = std::move(unknown_props);
    file.unknown_fields = std::move(unknown_fields);
    return Result<BcsGameUserSettingsFile>::success(std::move(file));
}

}  // namespace

Result<BcsGameUserSettingsFile> load_bcs_game_user_settings_file(std::string_view bytes) {
    return load_bcs_game_user_settings_file_impl(bytes, true);
}

Result<BcsGameUserSettingsFile> load_bcs_game_user_settings_file_tolerant(
    std::string_view bytes) {
    return load_bcs_game_user_settings_file_impl(bytes, true);
}

Result<std::string> save_bcs_game_user_settings_file(const BcsGameUserSettingsFile& file) {
    Result<std::vector<GvasProperty>> props =
        bcs_game_user_settings_to_properties(file.settings, file.unknown_properties);
    if (!props.ok()) return Result<std::string>::failure(props.error());
    GvasDocument doc;
    doc.header = file.header;
    doc.class_name = GvasFString::from_text(kBcsGameUserSettingsClass);
    doc.properties = props.take();
    return serialize_gvas(doc);
}

// ---------------------------------------------------------------------------
// Convenience wrappers
// ---------------------------------------------------------------------------

Result<BcsSaveGame> load_bcs_savegame(std::string_view bytes,
                                      std::vector<std::string>* unknown_fields) {
    Result<BcsSaveGameFile> file = load_bcs_savegame_file(bytes);
    if (!file.ok()) return Result<BcsSaveGame>::failure(file.error());
    if (unknown_fields != nullptr) *unknown_fields = file.value().unknown_fields;
    return Result<BcsSaveGame>::success(file.take().game);
}

Result<std::string> save_bcs_savegame(const BcsSaveGame& game,
                                      const std::vector<GvasProperty>& extra_properties) {
    BcsSaveGameFile file;
    file.game = game;
    file.unknown_properties = extra_properties;
    return save_bcs_savegame_file(file);
}

Result<BcsSystemSaveGame> load_bcs_system_savegame(
    std::string_view bytes, std::vector<std::string>* unknown_fields) {
    Result<BcsSystemSaveFile> file = load_bcs_system_save_file(bytes);
    if (!file.ok()) return Result<BcsSystemSaveGame>::failure(file.error());
    if (unknown_fields != nullptr) *unknown_fields = file.value().unknown_fields;
    return Result<BcsSystemSaveGame>::success(file.take().data);
}

Result<std::string> save_bcs_system_savegame(
    const BcsSystemSaveGame& save, const std::vector<GvasProperty>& extra_properties) {
    BcsSystemSaveFile file;
    file.data = save;
    file.unknown_properties = extra_properties;
    return save_bcs_system_save_file(file);
}

Result<BcsGameUserSettings> load_bcs_game_user_settings(
    std::string_view bytes, std::vector<std::string>* unknown_fields) {
    Result<BcsGameUserSettingsFile> file = load_bcs_game_user_settings_file(bytes);
    if (!file.ok()) return Result<BcsGameUserSettings>::failure(file.error());
    if (unknown_fields != nullptr) *unknown_fields = file.value().unknown_fields;
    return Result<BcsGameUserSettings>::success(file.take().settings);
}

Result<std::string> save_bcs_game_user_settings(
    const BcsGameUserSettings& settings,
    const std::vector<GvasProperty>& extra_properties) {
    BcsGameUserSettingsFile file;
    file.settings = settings;
    file.unknown_properties = extra_properties;
    return save_bcs_game_user_settings_file(file);
}

Result<BcsSaveGame> load_bcs_savegame_tolerant(
    std::string_view bytes, std::vector<std::string>* unknown_fields) {
    Result<BcsSaveGameFile> file = load_bcs_savegame_file_tolerant(bytes);
    if (!file.ok()) return Result<BcsSaveGame>::failure(file.error());
    if (unknown_fields != nullptr) *unknown_fields = file.value().unknown_fields;
    return Result<BcsSaveGame>::success(file.take().game);
}

Result<BcsSystemSaveGame> load_bcs_system_savegame_tolerant(
    std::string_view bytes, std::vector<std::string>* unknown_fields) {
    Result<BcsSystemSaveFile> file = load_bcs_system_save_file_tolerant(bytes);
    if (!file.ok()) return Result<BcsSystemSaveGame>::failure(file.error());
    if (unknown_fields != nullptr) *unknown_fields = file.value().unknown_fields;
    return Result<BcsSystemSaveGame>::success(file.take().data);
}

Result<BcsGameUserSettings> load_bcs_game_user_settings_tolerant(
    std::string_view bytes, std::vector<std::string>* unknown_fields) {
    Result<BcsGameUserSettingsFile> file = load_bcs_game_user_settings_file_tolerant(bytes);
    if (!file.ok()) return Result<BcsGameUserSettings>::failure(file.error());
    if (unknown_fields != nullptr) *unknown_fields = file.value().unknown_fields;
    return Result<BcsGameUserSettings>::success(file.take().settings);
}

}  // namespace save
}  // namespace dg
