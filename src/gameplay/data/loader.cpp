#include "gameplay/data/loader.h"

#include "gameplay/data/json.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace dg::gameplay::data {

void LoadReport::add_error(std::string path, std::string message) {
    errors.push_back(ValidationIssue{std::move(path), std::move(message)});
}

void LoadReport::add_warning(std::string path, std::string message) {
    warnings.push_back(ValidationIssue{std::move(path), std::move(message)});
}

bool LoadReport::has_error_containing(std::string_view needle) const {
    for (const ValidationIssue& issue : errors) {
        if (issue.path.find(needle) != std::string::npos ||
            issue.message.find(needle) != std::string::npos) {
            return true;
        }
    }
    return false;
}

bool LoadReport::has_warning_containing(std::string_view needle) const {
    for (const ValidationIssue& issue : warnings) {
        if (issue.path.find(needle) != std::string::npos ||
            issue.message.find(needle) != std::string::npos) {
            return true;
        }
    }
    return false;
}

std::string LoadReport::format() const {
    std::string out;
    for (const ValidationIssue& issue : errors) {
        out += "error: " + issue.path + ": " + issue.message + "\n";
    }
    for (const ValidationIssue& issue : warnings) {
        out += "warning: " + issue.path + ": " + issue.message + "\n";
    }
    return out;
}

namespace {

struct ParseCtx {
    LoadReport* report = nullptr;
};

void err(const ParseCtx& ctx, const std::string& path, const std::string& message) {
    if (ctx.report) {
        ctx.report->add_error(path, message);
    }
}

std::string child(const std::string& base, const char* key) {
    return base + "." + key;
}

std::string child(const std::string& base, const std::string& key) {
    return base + "." + key;
}

std::string index_path(const std::string& base, std::size_t index) {
    return base + "[" + std::to_string(index) + "]";
}

// Strict canonical non-negative decimal key ("0", "1", ..., no leading zeros).
bool parse_decimal_key(std::string_view text, int& out, bool allow_zero) {
    if (text.empty()) {
        return false;
    }
    if (text.size() > 1 && text[0] == '0') {
        return false;
    }
    long long value = 0;
    for (const char c : text) {
        if (c < '0' || c > '9') {
            return false;
        }
        value = value * 10 + (c - '0');
        if (value > static_cast<long long>(std::numeric_limits<int>::max())) {
            return false;
        }
    }
    if (!allow_zero && value == 0) {
        return false;
    }
    out = static_cast<int>(value);
    return true;
}

int req_int(const JsonValue& obj, const char* key, const std::string& path,
            const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    const std::string field_path = child(path, key);
    if (!value) {
        err(ctx, field_path, "missing required integer field");
        return 0;
    }
    int out = 0;
    if (!value->as_int(out)) {
        err(ctx, field_path, "expected exact integer");
        return 0;
    }
    return out;
}

std::optional<int> opt_int(const JsonValue& obj, const char* key,
                           const std::string& path, const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    if (!value || value->is_null()) {
        return std::nullopt;
    }
    int out = 0;
    if (!value->as_int(out)) {
        err(ctx, child(path, key), "expected exact integer");
        return std::nullopt;
    }
    return out;
}

double req_number(const JsonValue& obj, const char* key, const std::string& path,
                  const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    const std::string field_path = child(path, key);
    if (!value) {
        err(ctx, field_path, "missing required numeric field");
        return 0.0;
    }
    if (!value->is_number() || !std::isfinite(value->as_number())) {
        err(ctx, field_path, "expected finite number");
        return 0.0;
    }
    return value->as_number();
}

std::optional<double> opt_number(const JsonValue& obj, const char* key,
                                 const std::string& path, const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    if (!value || value->is_null()) {
        return std::nullopt;
    }
    if (!value->is_number() || !std::isfinite(value->as_number())) {
        err(ctx, child(path, key), "expected finite number");
        return std::nullopt;
    }
    return value->as_number();
}

std::optional<bool> opt_bool(const JsonValue& obj, const char* key,
                             const std::string& path, const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    if (!value || value->is_null()) {
        return std::nullopt;
    }
    if (!value->is_bool()) {
        err(ctx, child(path, key), "expected boolean");
        return std::nullopt;
    }
    return value->as_bool();
}

bool req_bool(const JsonValue& obj, const char* key, const std::string& path,
              const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    const std::string field_path = child(path, key);
    if (!value) {
        err(ctx, field_path, "missing required boolean field");
        return false;
    }
    if (!value->is_bool()) {
        err(ctx, field_path, "expected boolean");
        return false;
    }
    return value->as_bool();
}

std::string req_string(const JsonValue& obj, const char* key,
                       const std::string& path, const ParseCtx& ctx,
                       bool allow_empty = false) {
    const JsonValue* value = obj.find(key);
    const std::string field_path = child(path, key);
    if (!value) {
        err(ctx, field_path, "missing required string field");
        return {};
    }
    if (!value->is_string()) {
        err(ctx, field_path, "expected string");
        return {};
    }
    if (!allow_empty && value->as_string().empty()) {
        err(ctx, field_path, "must not be empty");
        return {};
    }
    return value->as_string();
}

std::optional<std::string> opt_string(const JsonValue& obj, const char* key,
                                      const std::string& path,
                                      const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    if (!value || value->is_null()) {
        return std::nullopt;
    }
    if (!value->is_string()) {
        err(ctx, child(path, key), "expected string");
        return std::nullopt;
    }
    if (value->as_string().empty()) {
        err(ctx, child(path, key), "must not be empty");
        return std::nullopt;
    }
    return value->as_string();
}

const JsonValue* req_array_field(const JsonValue& obj, const char* key,
                                 const std::string& path, const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    const std::string field_path = child(path, key);
    if (!value) {
        err(ctx, field_path, "missing required array field");
        return nullptr;
    }
    if (!value->is_array()) {
        err(ctx, field_path, "expected array");
        return nullptr;
    }
    return value;
}

const JsonValue* req_object_field(const JsonValue& obj, const char* key,
                                  const std::string& path, const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    const std::string field_path = child(path, key);
    if (!value) {
        err(ctx, field_path, "missing required object field");
        return nullptr;
    }
    if (!value->is_object()) {
        err(ctx, field_path, "expected object");
        return nullptr;
    }
    return value;
}

std::vector<int> parse_int_array_value(const JsonValue* arr,
                                       const std::string& path,
                                       const ParseCtx& ctx) {
    std::vector<int> out;
    if (!arr) {
        return out;
    }
    if (!arr->is_array()) {
        err(ctx, path, "expected array");
        return out;
    }
    const JsonValue::Array& items = arr->as_array();
    for (std::size_t i = 0; i < items.size(); ++i) {
        int value = 0;
        if (!items[i].as_int(value)) {
            err(ctx, index_path(path, i), "expected exact integer");
            continue;
        }
        out.push_back(value);
    }
    return out;
}

// ---------------------------------------------------------------------------
// FText and asset references
// ---------------------------------------------------------------------------

bool parse_text_ref_value(const JsonValue* value, const std::string& path,
                          const ParseCtx& ctx, bool nullable, TextRef& out) {
    out = TextRef{};
    if (!value || value->is_null()) {
        if (nullable) {
            return true;
        }
        err(ctx, path, "missing required FText");
        return false;
    }
    if (!value->is_object()) {
        err(ctx, path, "expected FText object with table/key or literal");
        return false;
    }
    if (const JsonValue* literal = value->find("literal")) {
        if (!literal->is_string()) {
            err(ctx, child(path, "literal"), "expected string literal");
            return false;
        }
        out.literal = true;
        out.literal_text = literal->as_string();
        return true;
    }
    const JsonValue* table = value->find("table");
    const JsonValue* key = value->find("key");
    if (!table || !key) {
        err(ctx, path, "FText requires either 'literal' or 'table'+'key'");
        return false;
    }
    if (!table->is_string() || table->as_string().empty()) {
        err(ctx, child(path, "table"), "expected non-empty table name");
        return false;
    }
    if (!key->is_string() || key->as_string().empty()) {
        err(ctx, child(path, "key"), "expected non-empty localization key");
        return false;
    }
    out.table = table->as_string();
    out.key = key->as_string();
    return true;
}

TextRef req_text_field(const JsonValue& obj, const char* key,
                       const std::string& path, const ParseCtx& ctx) {
    TextRef out;
    parse_text_ref_value(obj.find(key), child(path, key), ctx, false, out);
    return out;
}

TextRef opt_text_field(const JsonValue& obj, const char* key,
                       const std::string& path, const ParseCtx& ctx) {
    TextRef out;
    parse_text_ref_value(obj.find(key), child(path, key), ctx, true, out);
    return out;
}

bool parse_asset_ref_value(const JsonValue* value, const std::string& path,
                           const ParseCtx& ctx, bool nullable, AssetRef& out) {
    out = AssetRef{};
    if (!value || value->is_null()) {
        if (nullable) {
            return true;
        }
        err(ctx, path, "missing required asset reference");
        return false;
    }
    if (!value->is_object()) {
        err(ctx, path, "expected asset reference object with 'asset'");
        return false;
    }
    const JsonValue* asset = value->find("asset");
    if (!asset || !asset->is_string() || asset->as_string().empty()) {
        err(ctx, child(path, "asset"), "expected non-empty asset path string");
        return false;
    }
    out.asset = asset->as_string();
    if (const JsonValue* klass = value->find("class")) {
        if (!klass->is_string()) {
            err(ctx, child(path, "class"), "expected string");
        } else {
            out.class_name = klass->as_string();
        }
    }
    if (const JsonValue* name = value->find("name")) {
        if (!name->is_string()) {
            err(ctx, child(path, "name"), "expected string");
        } else {
            out.export_name = name->as_string();
        }
    }
    if (const JsonValue* export_index = value->find("export")) {
        int ignored = 0;
        if (!export_index->as_int(ignored)) {
            err(ctx, child(path, "export"), "expected exact integer");
        }
    }
    return true;
}

std::optional<AssetRef> opt_asset_ref_field(const JsonValue& obj, const char* key,
                                            const std::string& path,
                                            const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    if (!value || value->is_null()) {
        return std::nullopt;
    }
    AssetRef ref;
    if (!parse_asset_ref_value(value, child(path, key), ctx, true, ref) ||
        ref.empty()) {
        return std::nullopt;
    }
    return ref;
}

std::string req_asset_path(const JsonValue& obj, const char* key,
                           const std::string& path, const ParseCtx& ctx) {
    const std::string field_path = child(path, key);
    AssetRef ref;
    if (!parse_asset_ref_value(obj.find(key), field_path, ctx, false, ref)) {
        return {};
    }
    return ref.asset;
}

std::optional<std::string> opt_asset_path_field(const JsonValue& obj,
                                                const char* key,
                                                const std::string& path,
                                                const ParseCtx& ctx) {
    const std::optional<AssetRef> ref = opt_asset_ref_field(obj, key, path, ctx);
    if (!ref) {
        return std::nullopt;
    }
    return ref->asset;
}

std::vector<std::string> parse_asset_array_value(const JsonValue* arr,
                                                 const std::string& path,
                                                 const ParseCtx& ctx) {
    std::vector<std::string> out;
    if (!arr) {
        return out;
    }
    if (!arr->is_array()) {
        err(ctx, path, "expected array of asset references");
        return out;
    }
    const JsonValue::Array& items = arr->as_array();
    for (std::size_t i = 0; i < items.size(); ++i) {
        AssetRef ref;
        if (!parse_asset_ref_value(&items[i], index_path(path, i), ctx, false,
                                   ref)) {
            continue;
        }
        if (!ref.empty()) {
            out.push_back(ref.asset);
        }
    }
    return out;
}

std::vector<std::string> req_asset_array_field(const JsonValue& obj,
                                               const char* key,
                                               const std::string& path,
                                               const ParseCtx& ctx) {
    const JsonValue* arr = req_array_field(obj, key, path, ctx);
    return parse_asset_array_value(arr, child(path, key), ctx);
}

std::vector<std::string> opt_asset_array_field(const JsonValue& obj,
                                               const char* key,
                                               const std::string& path,
                                               const ParseCtx& ctx) {
    const JsonValue* value = obj.find(key);
    if (!value || value->is_null()) {
        return {};
    }
    return parse_asset_array_value(value, child(path, key), ctx);
}

// ---------------------------------------------------------------------------
// Multi-export object map (objects keyed by export index string)
// ---------------------------------------------------------------------------

struct RawObject {
    int index = 0;
    std::string name;
    std::string class_name;
    std::optional<double> event_magnitude;
    std::string ability_class_kind;
    std::string ability_name;
    std::string ability_native_module;
    std::string ability_asset;
};

bool parse_objects_map(const JsonValue* value, const std::string& path,
                       const ParseCtx& ctx, std::map<int, RawObject>& out) {
    if (!value || value->is_null()) {
        return true;
    }
    if (!value->is_object()) {
        err(ctx, path, "expected map of object export index to object record");
        return false;
    }
    for (const auto& entry : value->as_object()) {
        const std::string object_path = child(path, entry.first);
        int index = 0;
        if (!parse_decimal_key(entry.first, index, true)) {
            err(ctx, object_path,
                "object key must be a canonical non-negative export index");
            continue;
        }
        if (out.find(index) != out.end()) {
            err(ctx, object_path,
                "duplicate object export index " + std::to_string(index));
            continue;
        }
        if (!entry.second.is_object()) {
            err(ctx, object_path, "expected object export record");
            continue;
        }
        const JsonValue& object = entry.second;
        RawObject raw;
        raw.index = index;
        raw.name = req_string(object, "name", object_path, ctx);
        raw.class_name = req_string(object, "className", object_path, ctx);
        const std::string props_path = child(object_path, "properties");
        const JsonValue* props = object.find("properties");
        if (props && !props->is_null()) {
            if (!props->is_object()) {
                err(ctx, props_path, "expected object");
            } else {
                raw.event_magnitude =
                    opt_number(*props, "EventMagnitude", props_path, ctx);
                const JsonValue* ability = props->find("FamAbilityClass");
                if (ability && !ability->is_null()) {
                    const std::string ability_path =
                        child(props_path, "FamAbilityClass");
                    if (!ability->is_object()) {
                        err(ctx, ability_path,
                            "expected class reference object");
                    } else {
                        raw.ability_name =
                            req_string(*ability, "name", ability_path, ctx);
                        raw.ability_class_kind =
                            opt_string(*ability, "class", ability_path, ctx)
                                .value_or("");
                        raw.ability_native_module =
                            opt_string(*ability, "nativeModule", ability_path, ctx)
                                .value_or("");
                        raw.ability_asset =
                            opt_string(*ability, "asset", ability_path, ctx)
                                .value_or("");
                    }
                }
            }
        }
        out.emplace(index, std::move(raw));
    }
    return true;
}

bool parse_local_object_ref(const std::string& ref, int& out) {
    static const std::string kPrefix = "#/objects/";
    if (ref.compare(0, kPrefix.size(), kPrefix) != 0) {
        return false;
    }
    return parse_decimal_key(std::string_view(ref).substr(kPrefix.size()), out,
                             true);
}

std::vector<int> parse_effect_refs(const JsonValue* arr, const std::string& path,
                                   const ParseCtx& ctx,
                                   const std::map<int, RawObject>& objects) {
    std::vector<int> out;
    if (!arr) {
        return out;
    }
    if (!arr->is_array()) {
        err(ctx, path, "expected array of local object references");
        return out;
    }
    const JsonValue::Array& items = arr->as_array();
    for (std::size_t i = 0; i < items.size(); ++i) {
        const std::string item_path = index_path(path, i);
        if (!items[i].is_object()) {
            err(ctx, item_path,
                "expected local reference object {\"$ref\":\"#/objects/N\"}");
            continue;
        }
        const JsonValue* ref = items[i].find("$ref");
        if (!ref || !ref->is_string()) {
            err(ctx, item_path, "missing string '$ref' field");
            continue;
        }
        int index = 0;
        if (!parse_local_object_ref(ref->as_string(), index)) {
            err(ctx, item_path,
                "invalid local object reference '" + ref->as_string() + "'");
            continue;
        }
        if (objects.find(index) == objects.end()) {
            err(ctx, item_path,
                "unresolved local object reference '#/objects/" +
                    std::to_string(index) + "'");
            continue;
        }
        out.push_back(index);
    }
    return out;
}

// ---------------------------------------------------------------------------
// SkillType / enum helpers
// ---------------------------------------------------------------------------

SkillType parse_skill_type_string(const std::string& value) {
    if (value == "EBCS_SkillType::ActiveSkill") {
        return SkillType::ActiveSkill;
    }
    if (value == "EBCS_SkillType::BuffDebuff") {
        return SkillType::BuffDebuff;
    }
    if (value == "EBCS_SkillType::Immediately") {
        return SkillType::Immediately;
    }
    return SkillType::Unknown;
}

SkillType req_skill_type(const JsonValue& obj, const char* key,
                         const std::string& path, const ParseCtx& ctx) {
    const std::string field_path = child(path, key);
    const JsonValue* value = obj.find(key);
    if (!value) {
        err(ctx, field_path, "missing required enum string field");
        return SkillType::Unknown;
    }
    if (!value->is_string()) {
        err(ctx, field_path, "expected enum string");
        return SkillType::Unknown;
    }
    const SkillType parsed = parse_skill_type_string(value->as_string());
    if (parsed == SkillType::Unknown) {
        err(ctx, field_path,
            "unknown EBCS_SkillType value '" + value->as_string() + "'");
    }
    return parsed;
}

WeightScaling req_weight_scaling(const JsonValue& obj, const char* key,
                                 const std::string& path, const ParseCtx& ctx) {
    const std::string field_path = child(path, key);
    const JsonValue* value = obj.find(key);
    if (!value) {
        err(ctx, field_path, "missing required WeightScaling enum field");
        return WeightScaling::None;
    }
    if (!value->is_string()) {
        err(ctx, field_path, "expected enum string");
        return WeightScaling::None;
    }
    if (value->as_string() == "EBCS_FamSkillWeightScaling::None") {
        return WeightScaling::None;
    }
    if (value->as_string() == "EBCS_FamSkillWeightScaling::FamAlcoholRatio") {
        return WeightScaling::FamAlcoholRatio;
    }
    if (value->as_string() ==
        "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble") {
        return WeightScaling::FamAlcoholHalfDouble;
    }
    err(ctx, field_path, "unknown EBCS_FamSkillWeightScaling value '" +
                             value->as_string() + "'");
    return WeightScaling::None;
}

// Parses SkillDataMap (shared by skill_items and fam_skills).
void parse_skill_data_map(const JsonValue& props, const std::string& props_path,
                          const ParseCtx& ctx,
                          const std::map<int, RawObject>& objects,
                          std::vector<SkillDataEntry>& out) {
    const JsonValue* map = req_array_field(props, "SkillDataMap", props_path, ctx);
    if (!map) {
        return;
    }
    const std::string map_path = child(props_path, "SkillDataMap");
    const JsonValue::Array& entries = map->as_array();
    for (std::size_t i = 0; i < entries.size(); ++i) {
        const std::string entry_path = index_path(map_path, i);
        if (!entries[i].is_object()) {
            err(ctx, entry_path, "expected SkillDataMap entry object");
            continue;
        }
        const JsonValue& entry = entries[i];
        SkillDataEntry parsed;
        parsed.key_type = req_skill_type(entry, "Key", entry_path, ctx);
        const JsonValue* value = req_object_field(entry, "Value", entry_path, ctx);
        if (!value) {
            out.push_back(std::move(parsed));
            continue;
        }
        const std::string value_path = child(entry_path, "Value");
        parsed.icon_assets =
            req_asset_array_field(*value, "Icons", value_path, ctx);
        parsed.skill_name = opt_text_field(*value, "SkillName", value_path, ctx);
        parsed.value_type = req_skill_type(*value, "SkillType", value_path, ctx);
        if (parsed.key_type != SkillType::Unknown &&
            parsed.value_type != SkillType::Unknown &&
            parsed.key_type != parsed.value_type) {
            err(ctx, child(value_path, "SkillType"),
                "SkillType does not match SkillDataMap Key");
        }
        parsed.force_move_to_select_glass =
            opt_bool(*value, "bForceMoveToSelectGlass", value_path, ctx)
                .value_or(false);
        const JsonValue* rank_map =
            req_array_field(*value, "RankDataMap", value_path, ctx);
        if (rank_map) {
            const std::string ranks_path = child(value_path, "RankDataMap");
            const JsonValue::Array& ranks = rank_map->as_array();
            std::set<int> seen_ranks;
            for (std::size_t r = 0; r < ranks.size(); ++r) {
                const std::string rank_path = index_path(ranks_path, r);
                if (!ranks[r].is_object()) {
                    err(ctx, rank_path, "expected RankDataMap entry object");
                    continue;
                }
                const JsonValue& rank_entry = ranks[r];
                int rank_number = 0;
                const JsonValue* rank_key = rank_entry.find("Key");
                if (!rank_key || !rank_key->is_string()) {
                    err(ctx, child(rank_path, "Key"),
                        "missing string rank key");
                } else if (!parse_decimal_key(rank_key->as_string(), rank_number,
                                              true)) {
                    err(ctx, child(rank_path, "Key"),
                        "rank key must be a canonical non-negative integer "
                        "string");
                }
                const JsonValue* rank_value =
                    req_object_field(rank_entry, "Value", rank_path, ctx);
                if (!rank_value) {
                    continue;
                }
                const std::string rank_value_path = child(rank_path, "Value");
                SkillRankData rank;
                rank.rank = rank_number;
                const JsonValue* effects =
                    req_array_field(*rank_value, "SkillEffects", rank_value_path,
                                    ctx);
                rank.effect_refs = parse_effect_refs(
                    effects, child(rank_value_path, "SkillEffects"), ctx, objects);
                rank.description = req_text_field(
                    *rank_value, "SkillDescriptionMain", rank_value_path, ctx);
                if (!seen_ranks.insert(rank_number).second) {
                    err(ctx, child(rank_path, "Key"),
                        "duplicate rank key " + std::to_string(rank_number));
                }
                parsed.ranks.push_back(std::move(rank));
            }
        }
        parsed.skill_video =
            opt_asset_ref_field(*value, "SkillVideo", value_path, ctx);
        parsed.skill_script =
            opt_asset_ref_field(*value, "SkillScript", value_path, ctx);
        parsed.reaction_script =
            opt_asset_ref_field(*value, "ReactionScript", value_path, ctx);
        parsed.after_cheer_script =
            opt_asset_ref_field(*value, "AfterCheerScript", value_path, ctx);
        out.push_back(std::move(parsed));
    }
}

// Opens an e08 asset-wrapper table and validates its category/assetCount.
const JsonValue* open_wrapper(const JsonValue* tables, const char* table_name,
                              const char* expected_category, const ParseCtx& ctx) {
    const std::string base = std::string("tables.") + table_name;
    const JsonValue* table = tables->find(table_name);
    if (!table) {
        err(ctx, base, "missing required table");
        return nullptr;
    }
    if (!table->is_object()) {
        err(ctx, base, "expected table object");
        return nullptr;
    }
    const JsonValue* category = table->find("category");
    if (!category) {
        err(ctx, child(base, "category"), "missing required field");
    } else if (!category->is_string()) {
        err(ctx, child(base, "category"), "expected string");
    } else if (category->as_string() != expected_category) {
        err(ctx, child(base, "category"),
            std::string("expected category '") + expected_category + "'");
    }
    const JsonValue* count = table->find("assetCount");
    int declared = 0;
    bool count_ok = false;
    if (!count) {
        err(ctx, child(base, "assetCount"), "missing required field");
    } else if (!count->as_int(declared)) {
        err(ctx, child(base, "assetCount"), "expected exact integer");
    } else if (declared < 0) {
        err(ctx, child(base, "assetCount"), "must not be negative");
    } else {
        count_ok = true;
    }
    const JsonValue* assets = table->find("assets");
    const JsonValue* result = nullptr;
    if (!assets) {
        err(ctx, child(base, "assets"), "missing required field");
    } else if (!assets->is_array()) {
        err(ctx, child(base, "assets"), "expected array");
    } else {
        result = assets;
    }
    if (result && count_ok &&
        static_cast<std::size_t>(declared) != result->as_array().size()) {
        err(ctx, child(base, "assetCount"),
            "declared assetCount " + std::to_string(declared) +
                " does not match assets length " +
                std::to_string(result->as_array().size()));
    }
    return result;
}

const JsonValue* read_asset_header(const JsonValue& record,
                                   const std::string& path,
                                   const char* expected_class,
                                   const ParseCtx& ctx, std::string& asset,
                                   std::string& class_name, std::string& name) {
    if (!record.is_object()) {
        err(ctx, path, "expected asset record object");
        return nullptr;
    }
    asset = req_string(record, "asset", path, ctx);
    class_name = req_string(record, "className", path, ctx);
    if (!expected_class || !expected_class[0]) {
        // no expected class supplied
    } else if (!class_name.empty() && class_name != expected_class) {
        err(ctx, child(path, "className"),
            std::string("expected className '") + expected_class + "', got '" +
                class_name + "'");
    }
    name = req_string(record, "name", path, ctx);
    (void)req_int(record, "exportIndex", path, ctx);
    return req_object_field(record, "properties", path, ctx);
}

// ---------------------------------------------------------------------------
// Table record parsers
// ---------------------------------------------------------------------------

void parse_drink_record(const JsonValue& record, const std::string& path,
                        const ParseCtx& ctx, DrinkData& drink) {
    std::string class_name;
    const JsonValue* props =
        read_asset_header(record, path, "BCS_DrinkDataAsset", ctx, drink.asset,
                          class_name, drink.asset_name);
    if (!props) {
        return;
    }
    const std::string pp = child(path, "properties");
    drink.drink_id = req_int(*props, "DrinkID", pp, ctx);
    if (drink.drink_id <= 0) {
        err(ctx, child(pp, "DrinkID"), "must be positive");
    }
    drink.name = req_text_field(*props, "DrinkName", pp, ctx);
    drink.alcohol = req_int(*props, "Alcohol", pp, ctx);
    drink.tp = opt_int(*props, "TP", pp, ctx);
    drink.icon_asset = req_asset_path(*props, "Icon", pp, ctx);
    drink.draw_only_by_transform =
        opt_bool(*props, "bDrawOnlyByTransform", pp, ctx).value_or(false);
    drink.ignore_per_glass_alcohol_effects =
        opt_bool(*props, "bIgnorePerGlassAlcoholEffects", pp, ctx)
            .value_or(false);
    drink.is_special = opt_bool(*props, "bIsSpecial", pp, ctx).value_or(false);
    drink.alcohol_follows_bartender =
        opt_bool(*props, "bAlcoholFollowsBartender", pp, ctx).value_or(false);
    const JsonValue* skills =
        req_array_field(*props, "AdditionalSkills", pp, ctx);
    if (skills) {
        const std::string skills_path = child(pp, "AdditionalSkills");
        const JsonValue::Array& items = skills->as_array();
        for (std::size_t i = 0; i < items.size(); ++i) {
            const std::string item_path = index_path(skills_path, i);
            if (!items[i].is_object()) {
                err(ctx, item_path, "expected weighted skill entry object");
                continue;
            }
            WeightedSkillRef entry;
            entry.skill_asset =
                req_asset_path(items[i], "Skill", item_path, ctx);
            entry.weight = req_number(items[i], "Weight", item_path, ctx);
            if (entry.weight < 0.0) {
                err(ctx, child(item_path, "Weight"), "must not be negative");
            }
            if (!entry.skill_asset.empty()) {
                drink.additional_skills.push_back(std::move(entry));
            }
        }
    }
    drink.additional_special_skill =
        opt_asset_path_field(*props, "AdditionalSpecialSkill", pp, ctx);
}

void parse_skill_item_record(const JsonValue& record, const std::string& path,
                             const ParseCtx& ctx, SkillItemData& skill) {
    std::string class_name;
    const JsonValue* props = read_asset_header(
        record, path, "BCS_SkillItemDataAsset", ctx, skill.asset, class_name,
        skill.asset_name);
    if (!props) {
        return;
    }
    const std::string pp = child(path, "properties");

    std::map<int, RawObject> raw_objects;
    parse_objects_map(record.find("objects"), child(path, "objects"), ctx,
                      raw_objects);
    for (const auto& kv : raw_objects) {
        const RawObject& raw = kv.second;
        SkillEffectObject effect;
        effect.index = raw.index;
        effect.key = std::to_string(raw.index);
        effect.name = raw.name;
        effect.class_name = raw.class_name;
        effect.event_magnitude = raw.event_magnitude;
        effect.ability_name = raw.ability_name;
        effect.ability_class_kind = raw.ability_class_kind;
        effect.ability_native_module = raw.ability_native_module;
        effect.ability_asset = raw.ability_asset;
        skill.objects.emplace(effect.index, std::move(effect));
    }

    skill.skill_item_id = req_int(*props, "SkillItemID", pp, ctx);
    if (skill.skill_item_id <= 0) {
        err(ctx, child(pp, "SkillItemID"), "must be positive");
    }
    skill.item_name = req_text_field(*props, "ItemName", pp, ctx);
    skill.icon_asset = req_asset_path(*props, "Icon", pp, ctx);
    skill.description_image_asset =
        opt_asset_path_field(*props, "DescriptionImage", pp, ctx).value_or("");
    skill.description_image_scale =
        opt_number(*props, "DescriptionImageScale", pp, ctx);
    if (skill.description_image_scale &&
        *skill.description_image_scale <= 0.0) {
        err(ctx, child(pp, "DescriptionImageScale"), "must be positive");
    }
    skill.enabled = opt_bool(*props, "bIsEnabled", pp, ctx);
    skill.special = opt_bool(*props, "bIsSpecial", pp, ctx);
    skill.can_select = opt_bool(*props, "bCanSelect", pp, ctx);
    skill.auto_remove = opt_bool(*props, "bAutoRemove", pp, ctx).value_or(false);
    skill.auto_remove_remain_turn =
        opt_int(*props, "AutoRemoveRemainTurn", pp, ctx);
    if (skill.auto_remove_remain_turn && *skill.auto_remove_remain_turn < 0) {
        err(ctx, child(pp, "AutoRemoveRemainTurn"), "must not be negative");
    }
    skill.random_draw_rate = opt_int(*props, "RandomDrawRate", pp, ctx);
    if (skill.random_draw_rate && *skill.random_draw_rate < 0) {
        err(ctx, child(pp, "RandomDrawRate"), "must not be negative");
    }
    skill.hand_count_draw_decay =
        opt_number(*props, "HandCountDrawDecay", pp, ctx);
    if (skill.hand_count_draw_decay &&
        (*skill.hand_count_draw_decay <= 0.0 ||
         *skill.hand_count_draw_decay > 1.0)) {
        err(ctx, child(pp, "HandCountDrawDecay"),
            "must be in the interval (0, 1]");
    }
    skill.required_alcohol = opt_int(*props, "RequiredAlcohol", pp, ctx);
    const JsonValue* rank_required = props->find("RankRequiredAlcohol");
    if (rank_required && !rank_required->is_null()) {
        skill.rank_required_alcohol = parse_int_array_value(
            rank_required, child(pp, "RankRequiredAlcohol"), ctx);
    }
    const JsonValue* rank_mode = props->find("RankRequiredAlcoholMode");
    if (rank_mode && !rank_mode->is_null()) {
        const std::string mode_path = child(pp, "RankRequiredAlcoholMode");
        if (!rank_mode->is_string()) {
            err(ctx, mode_path, "expected enum string");
        } else if (rank_mode->as_string() ==
                   "EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax") {
            skill.rank_required_alcohol_mode =
                RankRequiredAlcoholMode::OffsetFromAlcoholMax;
        } else if (rank_mode->as_string() ==
                   "EBCS_RankRequiredAlcoholMode::Absolute") {
            skill.rank_required_alcohol_mode =
                RankRequiredAlcoholMode::Absolute;
        } else {
            err(ctx, mode_path,
                "unknown EBCS_RankRequiredAlcoholMode value '" +
                    rank_mode->as_string() + "'");
        }
    }
    skill.requires_unopened_glass =
        opt_bool(*props, "bRequiresUnopenedGlass", pp, ctx).value_or(false);
    skill.no_fade_on_movie_finish =
        opt_bool(*props, "bNoFadeOnMovieFinish", pp, ctx).value_or(false);
    parse_skill_data_map(*props, pp, ctx, raw_objects, skill.skill_data);
}

void parse_fam_skill_record(const JsonValue& record, const std::string& path,
                            const ParseCtx& ctx, FamSkillData& skill) {
    std::string class_name;
    const JsonValue* props = read_asset_header(
        record, path, "BCS_FamSkillItemDataAsset", ctx, skill.asset, class_name,
        skill.asset_name);
    if (!props) {
        return;
    }
    const std::string pp = child(path, "properties");

    std::map<int, RawObject> raw_objects;
    parse_objects_map(record.find("objects"), child(path, "objects"), ctx,
                      raw_objects);
    for (const auto& kv : raw_objects) {
        const RawObject& raw = kv.second;
        if (raw.class_name != "BCS_SkillEffect_ActivateDirectorAbility_Fam") {
            err(ctx,
                child(child(path, "objects"), std::to_string(raw.index)) +
                    ".className",
                "expected BCS_SkillEffect_ActivateDirectorAbility_Fam");
        }
        if (raw.ability_name.empty()) {
            err(ctx,
                child(child(path, "objects"), std::to_string(raw.index)) +
                    ".properties.FamAbilityClass",
                "missing required FamAbilityClass reference");
        }
        FamSkillEffect effect;
        effect.object_index = raw.index;
        effect.effect_class = raw.class_name;
        effect.ability_class_kind = raw.ability_class_kind;
        effect.ability_name = raw.ability_name;
        effect.ability_native_module = raw.ability_native_module;
        effect.ability_asset = raw.ability_asset;
        effect.event_magnitude = raw.event_magnitude;
        skill.effects.push_back(std::move(effect));
    }

    const JsonValue* cutin = props->find("CutInCategory");
    if (cutin && !cutin->is_null()) {
        const std::string cutin_path = child(pp, "CutInCategory");
        if (!cutin->is_string()) {
            err(ctx, cutin_path, "expected enum string");
        } else if (cutin->as_string() == "EBCS_FamTrickCategory::Rule") {
            skill.has_cutin_category = true;
            skill.cutin_category = FamTrickCategory::Rule;
        } else if (cutin->as_string() == "EBCS_FamTrickCategory::Bottle") {
            skill.has_cutin_category = true;
            skill.cutin_category = FamTrickCategory::Bottle;
        } else if (cutin->as_string() == "EBCS_FamTrickCategory::Card") {
            skill.has_cutin_category = true;
            skill.cutin_category = FamTrickCategory::Card;
        } else {
            err(ctx, cutin_path,
                "unknown EBCS_FamTrickCategory value '" + cutin->as_string() +
                    "'");
        }
    }
    skill.skill_item_id = req_int(*props, "SkillItemID", pp, ctx);
    if (skill.skill_item_id <= 0) {
        err(ctx, child(pp, "SkillItemID"), "must be positive");
    }
    skill.item_name = req_text_field(*props, "ItemName", pp, ctx);
    skill.icon_asset = req_asset_path(*props, "Icon", pp, ctx);
    skill.enabled = opt_bool(*props, "bIsEnabled", pp, ctx);
    skill.required_unlocked_special_drink_count =
        opt_int(*props, "RequiredUnlockedSpecialDrinkCount", pp, ctx);
    if (skill.required_unlocked_special_drink_count &&
        *skill.required_unlocked_special_drink_count < 0) {
        err(ctx, child(pp, "RequiredUnlockedSpecialDrinkCount"),
            "must not be negative");
    }
    skill.required_unlocked_drinks =
        opt_asset_array_field(*props, "RequiredUnlockedDrinks", pp, ctx);
    skill.required_fam_alcohol_percent =
        opt_int(*props, "RequiredFamAlcoholPercent", pp, ctx);
    if (skill.required_fam_alcohol_percent &&
        (*skill.required_fam_alcohol_percent < 0 ||
         *skill.required_fam_alcohol_percent > 100)) {
        err(ctx, child(pp, "RequiredFamAlcoholPercent"),
            "must be in the range [0, 100]");
    }
    parse_skill_data_map(*props, pp, ctx, raw_objects, skill.skill_data);
}

void parse_key_item_record(const JsonValue& record, const std::string& path,
                           const ParseCtx& ctx, KeyItemData& item) {
    std::string class_name;
    const JsonValue* props = read_asset_header(
        record, path, "BCS_KeyItemDataAsset", ctx, item.asset, class_name,
        item.asset_name);
    if (!props) {
        return;
    }
    const std::string pp = child(path, "properties");
    item.key_item_id = req_string(*props, "KeyItemID", pp, ctx);
    item.name = req_text_field(*props, "KeyItemName", pp, ctx);
    item.description = req_text_field(*props, "Description", pp, ctx);
    item.display_spot_id = req_string(*props, "DisplaySpotID", pp, ctx);
    item.icon_asset = opt_asset_path_field(*props, "Icon", pp, ctx).value_or("");
    item.unlock_drinks_on_first_grant = opt_asset_array_field(
        *props, "UnlockDrinksOnFirstGrant", pp, ctx);
    item.grant_on_fam_defeated_by =
        opt_asset_path_field(*props, "GrantOnFamDefeatedBy", pp, ctx);
}

void parse_deck_template_record(const JsonValue& record,
                                const std::string& path, const ParseCtx& ctx,
                                DeckTemplateData& deck) {
    std::string class_name;
    const JsonValue* props = read_asset_header(
        record, path, "BCS_DrinkDeckTemplateDataAsset", ctx, deck.asset,
        class_name, deck.asset_name);
    if (!props) {
        return;
    }
    const std::string pp = child(path, "properties");
    deck.rate = opt_int(*props, "Rate", pp, ctx);
    if (deck.rate && *deck.rate < 0) {
        err(ctx, child(pp, "Rate"), "must not be negative");
    }
    const int strong = req_int(*props, "StrongDrinkCount", pp, ctx);
    if (strong < 0) {
        err(ctx, child(pp, "StrongDrinkCount"), "must not be negative");
    }
    deck.strong_drink_count = strong;
    deck.weak_drink_count = opt_int(*props, "WeakDrinkCount", pp, ctx);
    if (deck.weak_drink_count && *deck.weak_drink_count < 0) {
        err(ctx, child(pp, "WeakDrinkCount"), "must not be negative");
    }
}

void parse_game_level_record(const JsonValue& record, const std::string& path,
                             const ParseCtx& ctx, GameLevelData& level) {
    std::string class_name;
    const JsonValue* props = read_asset_header(
        record, path, "BCS_GameLevelDataAsset", ctx, level.asset, class_name,
        level.asset_name);
    if (!props) {
        return;
    }
    const std::string pp = child(path, "properties");

    level.level_index = opt_int(*props, "LevelIndex", pp, ctx);
    if (level.level_index && *level.level_index < 0) {
        err(ctx, child(pp, "LevelIndex"), "must not be negative");
    }
    level.reroll_cost_base = opt_int(*props, "RerollCostBase", pp, ctx);
    if (level.reroll_cost_base && *level.reroll_cost_base < 0) {
        err(ctx, child(pp, "RerollCostBase"), "must not be negative");
    }

    const JsonValue* rounds = req_array_field(*props, "Rounds", pp, ctx);
    if (rounds) {
        const std::string rounds_path = child(pp, "Rounds");
        if (rounds->as_array().empty()) {
            err(ctx, rounds_path, "must contain at least one round");
        }
        const JsonValue::Array& items = rounds->as_array();
        for (std::size_t i = 0; i < items.size(); ++i) {
            const std::string round_path = index_path(rounds_path, i);
            if (!items[i].is_object()) {
                err(ctx, round_path, "expected round object");
                continue;
            }
            RoundData round;
            round.internal_level =
                req_int(items[i], "InternalLevel", round_path, ctx);
            round.fam_table_level =
                req_int(items[i], "FamTableLevel", round_path, ctx);
            round.fam_alcohol_max =
                req_int(items[i], "FamAlcoholMax", round_path, ctx);
            round.reroll_cost_base_override =
                req_int(items[i], "RerollCostBaseOverride", round_path, ctx);
            if (round.internal_level < 0) {
                err(ctx, child(round_path, "InternalLevel"),
                    "must not be negative");
            }
            if (round.fam_table_level < 0) {
                err(ctx, child(round_path, "FamTableLevel"),
                    "must not be negative");
            }
            if (round.fam_alcohol_max < 0) {
                err(ctx, child(round_path, "FamAlcoholMax"),
                    "must not be negative");
            }
            if (round.reroll_cost_base_override < 0) {
                err(ctx, child(round_path, "RerollCostBaseOverride"),
                    "must not be negative");
            }
            level.rounds.push_back(round);
        }
    }

    const JsonValue* advance =
        req_object_field(*props, "AdvanceCondition", pp, ctx);
    if (advance) {
        const std::string ap = child(pp, "AdvanceCondition");
        level.advance_condition.enabled =
            req_bool(*advance, "bEnabled", ap, ctx);
        level.advance_condition.require_script_approval =
            opt_bool(*advance, "bRequireScriptApproval", ap, ctx)
                .value_or(false);
        level.advance_condition.required_key_items = opt_asset_array_field(
            *advance, "RequiredKeyItems", ap, ctx);
        level.advance_condition.required_level_win_count =
            opt_int(*advance, "RequiredLevelWinCount", ap, ctx);
        if (level.advance_condition.required_level_win_count &&
            *level.advance_condition.required_level_win_count < 0) {
            err(ctx, child(ap, "RequiredLevelWinCount"),
                "must not be negative");
        }
    }

    const JsonValue* bgm =
        req_array_field(*props, "BattleBGMByAlcohol", pp, ctx);
    if (bgm) {
        const std::string bgm_path = child(pp, "BattleBGMByAlcohol");
        if (bgm->as_array().empty()) {
            err(ctx, bgm_path, "must contain at least one entry");
        }
        int previous_threshold = 0;
        bool have_threshold = false;
        const JsonValue::Array& items = bgm->as_array();
        for (std::size_t i = 0; i < items.size(); ++i) {
            const std::string entry_path = index_path(bgm_path, i);
            if (!items[i].is_object()) {
                err(ctx, entry_path, "expected BGM entry object");
                continue;
            }
            BattleBgmEntry entry;
            entry.min_alcohol =
                req_int(items[i], "MinAlcohol", entry_path, ctx);
            if (entry.min_alcohol < 0) {
                err(ctx, child(entry_path, "MinAlcohol"),
                    "must not be negative");
            }
            if (have_threshold && entry.min_alcohol <= previous_threshold) {
                err(ctx, child(entry_path, "MinAlcohol"),
                    "BGM thresholds must be strictly ascending");
            }
            previous_threshold = entry.min_alcohol;
            have_threshold = true;
            entry.sound_asset =
                req_asset_path(items[i], "Sound", entry_path, ctx);
            level.battle_bgm_by_alcohol.push_back(std::move(entry));
        }
    }
    level.search_bgm_asset = req_asset_path(*props, "SearchBGM", pp, ctx);

    level.key_items_lost_on_level_start = opt_asset_array_field(
        *props, "KeyItemsLostOnLevelStart", pp, ctx);
    const JsonValue* returned = props->find("KeyItemsReturnedOnWin");
    if (returned && !returned->is_null()) {
        const std::string returned_path =
            child(pp, "KeyItemsReturnedOnWin");
        if (!returned->is_array()) {
            err(ctx, returned_path, "expected array");
        } else {
            const JsonValue::Array& items = returned->as_array();
            for (std::size_t i = 0; i < items.size(); ++i) {
                const std::string entry_path = index_path(returned_path, i);
                if (!items[i].is_object()) {
                    err(ctx, entry_path, "expected key item return entry");
                    continue;
                }
                KeyItemsReturnedOnWin entry;
                entry.level_win_count =
                    req_int(items[i], "LevelWinCount", entry_path, ctx);
                if (entry.level_win_count < 0) {
                    err(ctx, child(entry_path, "LevelWinCount"),
                        "must not be negative");
                }
                entry.key_items =
                    req_asset_array_field(items[i], "KeyItems", entry_path, ctx);
                level.key_items_returned_on_win.push_back(std::move(entry));
            }
        }
    }

    const JsonValue* fam_items =
        req_array_field(*props, "FamSkillItems", pp, ctx);
    if (fam_items) {
        const std::string items_path = child(pp, "FamSkillItems");
        const JsonValue::Array& items = fam_items->as_array();
        for (std::size_t i = 0; i < items.size(); ++i) {
            const std::string entry_path = index_path(items_path, i);
            if (!items[i].is_object()) {
                err(ctx, entry_path, "expected FamSkillItems entry object");
                continue;
            }
            FamSkillEntry entry;
            entry.skill_item =
                req_asset_path(items[i], "SkillItem", entry_path, ctx);
            entry.weight = req_number(items[i], "Weight", entry_path, ctx);
            if (!(entry.weight > 0.0)) {
                err(ctx, child(entry_path, "Weight"), "must be positive");
            }
            entry.weight_scaling =
                req_weight_scaling(items[i], "WeightScaling", entry_path, ctx);
            entry.change_cost =
                req_int(items[i], "ChangeCost", entry_path, ctx);
            if (entry.change_cost < 0) {
                err(ctx, child(entry_path, "ChangeCost"),
                    "must not be negative");
            }
            if (!entry.skill_item.empty()) {
                level.fam_skill_items.push_back(std::move(entry));
            }
        }
    }

    level.fam_skill_combo_base_chance =
        opt_number(*props, "FamSkillComboBaseChance", pp, ctx);
    if (level.fam_skill_combo_base_chance &&
        (*level.fam_skill_combo_base_chance < 0.0 ||
         *level.fam_skill_combo_base_chance > 1.0)) {
        err(ctx, child(pp, "FamSkillComboBaseChance"),
            "must be in the range [0, 1]");
    }
    const JsonValue* combos = props->find("FamSkillCombos");
    if (combos && !combos->is_null()) {
        const std::string combos_path = child(pp, "FamSkillCombos");
        if (!combos->is_array()) {
            err(ctx, combos_path, "expected array");
        } else {
            const JsonValue::Array& items = combos->as_array();
            for (std::size_t i = 0; i < items.size(); ++i) {
                const std::string entry_path = index_path(combos_path, i);
                if (!items[i].is_object()) {
                    err(ctx, entry_path, "expected FamSkillCombos entry object");
                    continue;
                }
                FamSkillCombo combo;
                combo.random_pair =
                    req_bool(items[i], "bRandomPair", entry_path, ctx);
                combo.skill_item = opt_asset_path_field(
                    items[i], "SkillItem", entry_path, ctx);
                combo.partner_skill_item = opt_asset_path_field(
                    items[i], "PartnerSkillItem", entry_path, ctx);
                if (!combo.random_pair) {
                    if (!combo.skill_item) {
                        err(ctx, child(entry_path, "SkillItem"),
                            "required when bRandomPair is false");
                    }
                    if (!combo.partner_skill_item) {
                        err(ctx, child(entry_path, "PartnerSkillItem"),
                            "required when bRandomPair is false");
                    }
                }
                combo.weight = req_number(items[i], "Weight", entry_path, ctx);
                if (!(combo.weight > 0.0)) {
                    err(ctx, child(entry_path, "Weight"), "must be positive");
                }
                combo.weight_scaling =
                    req_weight_scaling(items[i], "WeightScaling", entry_path, ctx);
                combo.change_cost =
                    req_int(items[i], "ChangeCost", entry_path, ctx);
                if (combo.change_cost < 0) {
                    err(ctx, child(entry_path, "ChangeCost"),
                        "must not be negative");
                }
                level.fam_skill_combos.push_back(std::move(combo));
            }
        }
    }
}

void parse_main_game_rule(const JsonValue* tables, const ParseCtx& ctx,
                          GameplayBundle& bundle) {
    const JsonValue* assets =
        open_wrapper(tables, "main_game_rule", "main_game_rule", ctx);
    if (!assets) {
        return;
    }
    const std::string base = "tables.main_game_rule.assets";
    const JsonValue::Array& items = assets->as_array();
    if (items.size() != 1) {
        err(ctx, base,
            "expected exactly 1 asset, got " + std::to_string(items.size()));
        if (items.empty()) {
            return;
        }
    }
    const std::string record_path = index_path(base, 0);
    if (!items[0].is_object()) {
        err(ctx, record_path, "expected asset record object");
        return;
    }
    MainGameRuleData& rule = bundle.main_game_rule;
    std::string class_name;
    const JsonValue* props = read_asset_header(
        items[0], record_path, "BCS_MainGameRuleDataAsset", ctx, rule.asset,
        class_name, rule.asset_name);
    if (!props) {
        return;
    }
    bundle.has_main_game_rule = true;
    const std::string pp = child(record_path, "properties");

    rule.initial_alcohol_max =
        req_int(*props, "InitialAlcoholMax", pp, ctx);
    if (rule.initial_alcohol_max < 0) {
        err(ctx, child(pp, "InitialAlcoholMax"), "must not be negative");
    }
    rule.initial_unlocked_drinks =
        req_asset_array_field(*props, "InitialUnlockedDrinks", pp, ctx);
    rule.game_level_assets =
        req_asset_array_field(*props, "GameLevelDatas", pp, ctx);
    rule.player_level_data_table =
        req_asset_path(*props, "PlayerLevelDataTable", pp, ctx);

    const JsonValue* patterns =
        req_array_field(*props, "DrinkDeckPatterns", pp, ctx);
    if (patterns) {
        const std::string path_p = child(pp, "DrinkDeckPatterns");
        const JsonValue::Array& list = patterns->as_array();
        for (std::size_t i = 0; i < list.size(); ++i) {
            const std::string ip = index_path(path_p, i);
            if (!list[i].is_object()) {
                err(ctx, ip, "expected DrinkDeckPatterns entry object");
                continue;
            }
            DrinkDeckPattern pattern;
            pattern.strong_drink_count =
                req_int(list[i], "StrongDrinkCount", ip, ctx);
            pattern.weak_drink_count =
                req_int(list[i], "WeakDrinkCount", ip, ctx);
            pattern.weight = req_int(list[i], "Weight", ip, ctx);
            if (pattern.strong_drink_count < 0) {
                err(ctx, child(ip, "StrongDrinkCount"),
                    "must not be negative");
            }
            if (pattern.weak_drink_count < 0) {
                err(ctx, child(ip, "WeakDrinkCount"), "must not be negative");
            }
            if (pattern.weight <= 0) {
                err(ctx, child(ip, "Weight"), "must be positive");
            }
            rule.drink_deck_patterns.push_back(pattern);
        }
    }

    const JsonValue* transforms =
        req_array_field(*props, "DrinkTransformRules", pp, ctx);
    if (transforms) {
        const std::string path_t = child(pp, "DrinkTransformRules");
        const JsonValue::Array& list = transforms->as_array();
        for (std::size_t i = 0; i < list.size(); ++i) {
            const std::string ip = index_path(path_t, i);
            if (!list[i].is_object()) {
                err(ctx, ip, "expected DrinkTransformRules entry object");
                continue;
            }
            const JsonValue& entry = list[i];
            DrinkTransformRule transform;
            transform.source_type = req_string(entry, "SourceType", ip, ctx);
            if (!transform.source_type.empty() &&
                transform.source_type !=
                    "EBCS_DrinkTransformSourceType::SpecificDrink") {
                err(ctx, child(ip, "SourceType"),
                    "unknown EBCS_DrinkTransformSourceType value '" +
                        transform.source_type + "'");
            }
            const std::string source_drink =
                req_asset_path(entry, "SourceDrink", ip, ctx);
            if (!source_drink.empty()) {
                transform.source_drink = source_drink;
            }
            transform.source_alcohol_type =
                req_string(entry, "SourceAlcoholType", ip, ctx);
            if (!transform.source_alcohol_type.empty() &&
                transform.source_alcohol_type != "EBCS_DrinkAlcoholType::Weak") {
                err(ctx, child(ip, "SourceAlcoholType"),
                    "unknown EBCS_DrinkAlcoholType value '" +
                        transform.source_alcohol_type + "'");
            }
            transform.target_drink =
                req_asset_path(entry, "TargetDrink", ip, ctx);
            transform.rate = req_int(entry, "Rate", ip, ctx);
            if (transform.rate < 0) {
                err(ctx, child(ip, "Rate"), "must not be negative");
            }
            transform.require_target_unlocked =
                req_bool(entry, "bRequireTargetUnlocked", ip, ctx);
            rule.drink_transform_rules.push_back(std::move(transform));
        }
    }

    rule.fam_skill_item_assets =
        req_asset_array_field(*props, "FamSkillItemDataAssets", pp, ctx);
    rule.check_skill_item =
        req_asset_path(*props, "CheckSkillItem", pp, ctx);
    rule.max_search_available_count =
        req_int(*props, "MaxSearchAvailableCount", pp, ctx);
    if (rule.max_search_available_count < 0) {
        err(ctx, child(pp, "MaxSearchAvailableCount"),
            "must not be negative");
    }
    rule.search_available_count_denominator =
        req_int(*props, "SearchAvailableCountDenominator", pp, ctx);
    if (rule.search_available_count_denominator <= 0) {
        err(ctx, child(pp, "SearchAvailableCountDenominator"),
            "must be positive");
    }
    rule.escape_special_souls =
        req_asset_array_field(*props, "EscapeSpecialSouls", pp, ctx);
    rule.self_destruct_trick =
        req_asset_path(*props, "SelfDestructTrick", pp, ctx);
    rule.self_destruct_use_count =
        req_int(*props, "SelfDestructUseCount", pp, ctx);
    if (rule.self_destruct_use_count < 0) {
        err(ctx, child(pp, "SelfDestructUseCount"), "must not be negative");
    }

    const JsonValue* hard = req_object_field(*props, "HardModifiers", pp, ctx);
    if (hard) {
        const std::string hp = child(pp, "HardModifiers");
        rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition =
            req_asset_array_field(*hard,
                                  "FamSkillsIgnoringFamAlcoholCondition", hp,
                                  ctx);
        const JsonValue* multipliers = req_array_field(
            *hard, "FamSkillComboWeightMultipliers", hp, ctx);
        if (multipliers) {
            const std::string mp =
                child(hp, "FamSkillComboWeightMultipliers");
            const JsonValue::Array& list = multipliers->as_array();
            for (std::size_t i = 0; i < list.size(); ++i) {
                const std::string ip = index_path(mp, i);
                if (!list[i].is_object()) {
                    err(ctx, ip, "expected combo weight multiplier object");
                    continue;
                }
                ComboWeightMultiplier entry;
                entry.skill_item =
                    req_asset_path(list[i], "SkillItem", ip, ctx);
                entry.multiplier =
                    req_number(list[i], "Multiplier", ip, ctx);
                if (!(entry.multiplier > 0.0)) {
                    err(ctx, child(ip, "Multiplier"), "must be positive");
                }
                if (!entry.skill_item.empty()) {
                    rule.hard_modifiers.fam_skill_combo_weight_multipliers
                        .push_back(std::move(entry));
                }
            }
        }
        rule.hard_modifiers.fam_alcohol_max_multiplier =
            req_number(*hard, "FamAlcoholMaxMultiplier", hp, ctx);
        if (!(rule.hard_modifiers.fam_alcohol_max_multiplier > 0.0)) {
            err(ctx, child(hp, "FamAlcoholMaxMultiplier"), "must be positive");
        }
    }
}

void parse_player_levels(const JsonValue* tables, const ParseCtx& ctx,
                         GameplayBundle& bundle) {
    const std::string base = "tables.player_levels";
    const JsonValue* table = tables->find("player_levels");
    if (!table) {
        err(ctx, base, "missing required table");
        return;
    }
    if (!table->is_object()) {
        err(ctx, base, "expected table object");
        return;
    }
    PlayerLevelTable& out = bundle.player_levels;
    out.asset = req_string(*table, "asset", base, ctx);
    const std::string cls = req_string(*table, "className", base, ctx);
    if (!cls.empty() && cls != "DataTable") {
        err(ctx, child(base, "className"),
            "expected className 'DataTable', got '" + cls + "'");
    }
    out.name = req_string(*table, "name", base, ctx);
    out.row_struct = req_string(*table, "rowStruct", base, ctx);
    (void)req_int(*table, "exportIndex", base, ctx);
    out.declared_row_count = req_int(*table, "rowCount", base, ctx);
    if (out.declared_row_count < 0) {
        err(ctx, child(base, "rowCount"), "must not be negative");
    }
    const JsonValue* rows = req_object_field(*table, "rows", base, ctx);
    if (!rows) {
        return;
    }
    const std::string rows_path = child(base, "rows");
    std::map<int, PlayerLevelRow> ordered;
    for (const auto& entry : rows->as_object()) {
        const std::string row_path = child(rows_path, entry.first);
        int level_number = 0;
        if (!parse_decimal_key(entry.first, level_number, false)) {
            err(ctx, row_path,
                "row key must be a positive canonical decimal level number");
            continue;
        }
        if (ordered.find(level_number) != ordered.end()) {
            err(ctx, row_path,
                "duplicate player level " + std::to_string(level_number));
            continue;
        }
        if (!entry.second.is_object()) {
            err(ctx, row_path, "expected player level row object");
            continue;
        }
        const JsonValue& r = entry.second;
        PlayerLevelRow row;
        row.level = level_number;
        row.xp_to_this_level = req_int(r, "XPToThisLevel", row_path, ctx);
        row.xp_to_this_level_hard =
            req_int(r, "XPToThisLevelHard", row_path, ctx);
        row.alcohol_max = req_int(r, "AlcoholMax", row_path, ctx);
        row.trick_count = req_int(r, "TrickCount", row_path, ctx);
        row.hand_limit = req_int(r, "HandLimit", row_path, ctx);
        row.lp = req_int(r, "LP", row_path, ctx);
        row.soul_capacity = req_int(r, "SoulCapacity", row_path, ctx);
        row.soul_variety = req_int(r, "SoulVariety", row_path, ctx);
        if (row.xp_to_this_level < 0 || row.xp_to_this_level_hard < 0 ||
            row.alcohol_max < 0 || row.trick_count < 0 ||
            row.hand_limit < 0 || row.lp < 0 || row.soul_capacity < 0 ||
            row.soul_variety < 0) {
            err(ctx, row_path, "all numeric player level columns must be >= 0");
        }
        ordered.emplace(level_number, row);
    }
    out.rows.clear();
    for (const auto& entry : ordered) {
        out.rows.push_back(entry.second);
    }
    if (out.rows.empty()) {
        err(ctx, rows_path, "must contain at least one player level row");
    }
    if (static_cast<std::size_t>(out.declared_row_count) != out.rows.size() &&
        out.declared_row_count >= 0) {
        err(ctx, child(base, "rowCount"),
            "declared rowCount " + std::to_string(out.declared_row_count) +
                " does not match rows length " +
                std::to_string(out.rows.size()));
    }
    bundle.has_player_levels = true;
}

void parse_text_tables(const JsonValue* tables, const ParseCtx& ctx,
                       GameplayBundle& bundle) {
    const std::string base = "tables.text_tables";
    const JsonValue* list = tables->find("text_tables");
    if (!list) {
        err(ctx, base, "missing required table");
        return;
    }
    if (!list->is_array()) {
        err(ctx, base, "expected array of localization tables");
        return;
    }
    const JsonValue::Array& table_items = list->as_array();
    for (std::size_t t = 0; t < table_items.size(); ++t) {
        const std::string tp = index_path(base, t);
        if (!table_items[t].is_object()) {
            err(ctx, tp, "expected localization table object");
            continue;
        }
        const JsonValue& table = table_items[t];
        LocalizationTable parsed;
        parsed.asset = req_string(table, "asset", tp, ctx);
        const std::string cls = req_string(table, "className", tp, ctx);
        if (!cls.empty() && cls != "LocalizeTextData") {
            err(ctx, child(tp, "className"),
                "expected className 'LocalizeTextData', got '" + cls + "'");
        }
        parsed.name = req_string(table, "name", tp, ctx);
        (void)req_int(table, "exportIndex", tp, ctx);
        const JsonValue* languages = req_array_field(table, "languages", tp, ctx);
        std::set<std::string> language_set;
        if (languages) {
            const std::string lp = child(tp, "languages");
            const JsonValue::Array& langs = languages->as_array();
            if (langs.empty()) {
                err(ctx, lp, "must contain at least one language");
            }
            for (std::size_t i = 0; i < langs.size(); ++i) {
                const std::string ip = index_path(lp, i);
                if (!langs[i].is_string() || langs[i].as_string().empty()) {
                    err(ctx, ip, "expected non-empty language code string");
                    continue;
                }
                if (!language_set.insert(langs[i].as_string()).second) {
                    err(ctx, ip,
                        "duplicate language code '" + langs[i].as_string() +
                            "'");
                    continue;
                }
                parsed.languages.push_back(langs[i].as_string());
            }
        }
        const int declared_entries = req_int(table, "entryCount", tp, ctx);
        if (declared_entries < 0) {
            err(ctx, child(tp, "entryCount"), "must not be negative");
        }
        const JsonValue* entries = req_array_field(table, "entries", tp, ctx);
        if (entries) {
            const std::string ep = child(tp, "entries");
            const JsonValue::Array& items = entries->as_array();
            for (std::size_t i = 0; i < items.size(); ++i) {
                const std::string entry_path = index_path(ep, i);
                if (!items[i].is_object()) {
                    err(ctx, entry_path, "expected localization entry object");
                    continue;
                }
                const std::string key =
                    req_string(items[i], "key", entry_path, ctx);
                const JsonValue* texts =
                    req_object_field(items[i], "texts", entry_path, ctx);
                if (!texts) {
                    continue;
                }
                const std::string texts_path = child(entry_path, "texts");
                std::map<std::string, std::string> localized;
                for (const auto& kv : texts->as_object()) {
                    const std::string text_path = child(texts_path, kv.first);
                    if (language_set.find(kv.first) == language_set.end()) {
                        err(ctx, text_path,
                            "language key '" + kv.first +
                                "' is not declared in languages");
                    }
                    if (!kv.second.is_string()) {
                        err(ctx, text_path, "expected text string");
                        continue;
                    }
                    localized[kv.first] = kv.second.as_string();
                }
                for (const std::string& language : parsed.languages) {
                    if (localized.find(language) == localized.end()) {
                        err(ctx, child(texts_path, language),
                            "missing translation for declared language '" +
                                language + "'");
                    }
                }
                if (!key.empty()) {
                    if (parsed.entries.find(key) != parsed.entries.end()) {
                        err(ctx, child(entry_path, "key"),
                            "duplicate localization key '" + key + "'");
                    } else {
                        parsed.entries.emplace(key, std::move(localized));
                    }
                }
            }
            if (declared_entries >= 0 &&
                static_cast<std::size_t>(declared_entries) !=
                    parsed.entries.size()) {
                err(ctx, child(tp, "entryCount"),
                    "declared entryCount " + std::to_string(declared_entries) +
                        " does not match parsed entry count " +
                        std::to_string(parsed.entries.size()));
            }
        }
        bundle.text_tables.push_back(std::move(parsed));
    }
}

template <typename Record, typename ParseFn>
void parse_wrapper_records(const JsonValue* tables, const char* table_name,
                           const char* category, ParseFn parse_one,
                           const ParseCtx& ctx, std::vector<Record>& out) {
    const JsonValue* assets = open_wrapper(tables, table_name, category, ctx);
    if (!assets) {
        return;
    }
    const std::string base = std::string("tables.") + table_name + ".assets";
    const JsonValue::Array& items = assets->as_array();
    for (std::size_t i = 0; i < items.size(); ++i) {
        const std::string path = index_path(base, i);
        if (!items[i].is_object()) {
            err(ctx, path, "expected asset record object");
            continue;
        }
        Record record;
        parse_one(items[i], path, ctx, record);
        out.push_back(std::move(record));
    }
}

// ---------------------------------------------------------------------------
// Semantic validation and cross-table reference checks
// ---------------------------------------------------------------------------

bool ref_matches(const std::string& ref, const std::string& asset,
                 const std::string& name) {
    return asset_ref_matches(ref, asset) ||
           (!name.empty() && asset_ref_matches(ref, name));
}

const DrinkData* lookup_drink_ref(const GameplayBundle& bundle,
                                  const std::string& ref) {
    for (const DrinkData& drink : bundle.drinks) {
        if (ref_matches(ref, drink.asset, drink.asset_name)) {
            return &drink;
        }
    }
    return nullptr;
}

const SkillItemData* lookup_skill_ref(const GameplayBundle& bundle,
                                      const std::string& ref) {
    for (const SkillItemData& skill : bundle.skill_items) {
        if (ref_matches(ref, skill.asset, skill.asset_name)) {
            return &skill;
        }
    }
    return nullptr;
}

const FamSkillData* lookup_fam_ref(const GameplayBundle& bundle,
                                   const std::string& ref) {
    for (const FamSkillData& skill : bundle.fam_skills) {
        if (ref_matches(ref, skill.asset, skill.asset_name)) {
            return &skill;
        }
    }
    return nullptr;
}

const KeyItemData* lookup_key_item_ref(const GameplayBundle& bundle,
                                       const std::string& ref) {
    for (const KeyItemData& item : bundle.key_items) {
        if (ref_matches(ref, item.asset, item.asset_name)) {
            return &item;
        }
    }
    return nullptr;
}

const GameLevelData* lookup_level_ref(const GameplayBundle& bundle,
                                      const std::string& ref) {
    for (const GameLevelData& level : bundle.game_levels) {
        if (ref_matches(ref, level.asset, level.asset_name)) {
            return &level;
        }
    }
    return nullptr;
}

std::string join_owners(const std::set<std::string>& owners) {
    std::string out;
    bool first = true;
    for (const std::string& owner : owners) {
        if (!first) {
            out += ", ";
        }
        first = false;
        out += owner;
    }
    return out;
}

void validate_localization_refs(const GameplayBundle& bundle,
                                LoadReport& report) {
    using UsageMap =
        std::map<std::pair<std::string, std::string>, std::set<std::string>>;
    UsageMap usages;
    auto add_ref = [&usages](const TextRef& ref, const std::string& owner) {
        if (ref.literal || ref.table.empty() || ref.key.empty()) {
            return;
        }
        usages[{ref.table, ref.key}].insert(owner);
    };
    for (std::size_t i = 0; i < bundle.drinks.size(); ++i) {
        add_ref(bundle.drinks[i].name,
                "drinks[" + std::to_string(i) + "].DrinkName");
    }
    for (std::size_t i = 0; i < bundle.skill_items.size(); ++i) {
        const SkillItemData& skill = bundle.skill_items[i];
        const std::string base = "skill_items[" + std::to_string(i) + "]";
        add_ref(skill.item_name, base + ".ItemName");
        for (std::size_t e = 0; e < skill.skill_data.size(); ++e) {
            add_ref(skill.skill_data[e].skill_name,
                    base + ".SkillDataMap[" + std::to_string(e) +
                        "].SkillName");
            for (std::size_t r = 0; r < skill.skill_data[e].ranks.size(); ++r) {
                add_ref(skill.skill_data[e].ranks[r].description,
                        base + ".SkillDataMap[" + std::to_string(e) +
                            "].RankDataMap[" + std::to_string(r) +
                            "].SkillDescriptionMain");
            }
        }
    }
    for (std::size_t i = 0; i < bundle.fam_skills.size(); ++i) {
        const FamSkillData& skill = bundle.fam_skills[i];
        const std::string base = "fam_skills[" + std::to_string(i) + "]";
        add_ref(skill.item_name, base + ".ItemName");
        for (std::size_t e = 0; e < skill.skill_data.size(); ++e) {
            add_ref(skill.skill_data[e].skill_name,
                    base + ".SkillDataMap[" + std::to_string(e) +
                        "].SkillName");
            for (std::size_t r = 0; r < skill.skill_data[e].ranks.size(); ++r) {
                add_ref(skill.skill_data[e].ranks[r].description,
                        base + ".SkillDataMap[" + std::to_string(e) +
                            "].RankDataMap[" + std::to_string(r) +
                            "].SkillDescriptionMain");
            }
        }
    }
    for (std::size_t i = 0; i < bundle.key_items.size(); ++i) {
        const KeyItemData& item = bundle.key_items[i];
        const std::string base = "key_items[" + std::to_string(i) + "]";
        add_ref(item.name, base + ".KeyItemName");
        add_ref(item.description, base + ".Description");
    }
    for (const auto& usage : usages) {
        const std::string& table_name = usage.first.first;
        const std::string& key = usage.first.second;
        const std::string owner_text = join_owners(usage.second);
        const std::string path = "localization/" + table_name + "/" + key;
        const LocalizationTable* table = bundle.find_text_table(table_name);
        if (!table) {
            report.add_warning(
                path, "missing localization table '" + table_name +
                          "' (referenced by " + owner_text + ")");
        } else if (table->entries.find(key) == table->entries.end()) {
            report.add_warning(
                path, "missing localization key " + table_name + ":" + key +
                          " (referenced by " + owner_text + ")");
        }
    }
}

} // namespace

bool validate_gameplay_bundle(const GameplayBundle& bundle, LoadReport& report,
                              const LoadOptions& options) {
    const std::size_t errors_before = report.errors.size();
    auto add_error = [&report](const std::string& path,
                               const std::string& message) {
        report.add_error(path, message);
    };

    if (bundle.drinks.empty()) {
        add_error("drinks", "must contain at least one drink");
    }
    if (bundle.skill_items.empty()) {
        add_error("skill_items", "must contain at least one skill item");
    }
    if (bundle.fam_skills.empty()) {
        add_error("fam_skills", "must contain at least one fam skill");
    }
    if (bundle.key_items.empty()) {
        add_error("key_items", "must contain at least one key item");
    }
    if (bundle.deck_templates.empty()) {
        add_error("deck_templates", "must contain at least one deck template");
    }
    if (bundle.game_levels.empty()) {
        add_error("game_levels", "must contain at least one game level");
    }
    if (bundle.text_tables.empty()) {
        add_error("text_tables", "must contain at least one localization table");
    }
    if (!bundle.has_main_game_rule) {
        add_error("main_game_rule", "missing main game rule table");
    }
    if (!bundle.has_player_levels) {
        add_error("player_levels", "missing player level status table");
    } else if (bundle.player_levels.rows.empty()) {
        add_error("player_levels.rows", "must contain at least one row");
    }

    // Duplicate identities within each table.
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        std::set<int> ids;
        for (std::size_t i = 0; i < bundle.drinks.size(); ++i) {
            const DrinkData& d = bundle.drinks[i];
            const std::string p = "drinks[" + std::to_string(i) + "]";
            if (!assets.insert(d.asset).second) {
                add_error(p + ".asset",
                          "duplicate drink asset '" + d.asset + "'");
            }
            if (!names.insert(d.asset_name).second) {
                add_error(p + ".asset_name",
                          "duplicate drink name '" + d.asset_name + "'");
            }
            if (!ids.insert(d.drink_id).second) {
                add_error(p + ".drink_id",
                          "duplicate DrinkID " + std::to_string(d.drink_id));
            }
        }
    }
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        std::set<int> enabled_ids;
        for (std::size_t i = 0; i < bundle.skill_items.size(); ++i) {
            const SkillItemData& s = bundle.skill_items[i];
            const std::string p = "skill_items[" + std::to_string(i) + "]";
            if (!assets.insert(s.asset).second) {
                add_error(p + ".asset",
                          "duplicate skill item asset '" + s.asset + "'");
            }
            if (!names.insert(s.asset_name).second) {
                add_error(p + ".asset_name",
                          "duplicate skill item name '" + s.asset_name + "'");
            }
            // Legacy disabled placeholders intentionally reuse numeric IDs
            // (6..8) with DA_SkillItemV2_0006..0008, so uniqueness is
            // enforced among enabled items only.
            if (s.is_enabled() && !enabled_ids.insert(s.skill_item_id).second) {
                add_error(p + ".skill_item_id",
                          "duplicate enabled SkillItemID " +
                              std::to_string(s.skill_item_id));
            }
        }
    }
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        std::set<int> ids;
        for (std::size_t i = 0; i < bundle.fam_skills.size(); ++i) {
            const FamSkillData& f = bundle.fam_skills[i];
            const std::string p = "fam_skills[" + std::to_string(i) + "]";
            if (!assets.insert(f.asset).second) {
                add_error(p + ".asset",
                          "duplicate fam skill asset '" + f.asset + "'");
            }
            if (!names.insert(f.asset_name).second) {
                add_error(p + ".asset_name",
                          "duplicate fam skill name '" + f.asset_name + "'");
            }
            if (!ids.insert(f.skill_item_id).second) {
                add_error(p + ".skill_item_id",
                          "duplicate fam SkillItemID " +
                              std::to_string(f.skill_item_id));
            }
        }
    }
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        std::set<std::string> ids;
        for (std::size_t i = 0; i < bundle.key_items.size(); ++i) {
            const KeyItemData& k = bundle.key_items[i];
            const std::string p = "key_items[" + std::to_string(i) + "]";
            if (!assets.insert(k.asset).second) {
                add_error(p + ".asset",
                          "duplicate key item asset '" + k.asset + "'");
            }
            if (!names.insert(k.asset_name).second) {
                add_error(p + ".asset_name",
                          "duplicate key item name '" + k.asset_name + "'");
            }
            if (!ids.insert(k.key_item_id).second) {
                add_error(p + ".key_item_id",
                          "duplicate KeyItemID '" + k.key_item_id + "'");
            }
        }
    }
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        for (std::size_t i = 0; i < bundle.deck_templates.size(); ++i) {
            const DeckTemplateData& d = bundle.deck_templates[i];
            const std::string p = "deck_templates[" + std::to_string(i) + "]";
            if (!assets.insert(d.asset).second) {
                add_error(p + ".asset",
                          "duplicate deck template asset '" + d.asset + "'");
            }
            if (!names.insert(d.asset_name).second) {
                add_error(p + ".asset_name",
                          "duplicate deck template name '" + d.asset_name +
                              "'");
            }
        }
    }
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        for (std::size_t i = 0; i < bundle.game_levels.size(); ++i) {
            const GameLevelData& level = bundle.game_levels[i];
            const std::string p = "game_levels[" + std::to_string(i) + "]";
            if (!assets.insert(level.asset).second) {
                add_error(p + ".asset",
                          "duplicate game level asset '" + level.asset + "'");
            }
            if (!names.insert(level.asset_name).second) {
                add_error(p + ".asset_name",
                          "duplicate game level name '" + level.asset_name +
                              "'");
            }
        }
    }
    {
        std::set<std::string> assets;
        std::set<std::string> names;
        for (std::size_t i = 0; i < bundle.text_tables.size(); ++i) {
            const LocalizationTable& table = bundle.text_tables[i];
            const std::string p = "text_tables[" + std::to_string(i) + "]";
            if (!assets.insert(table.asset).second) {
                add_error(p + ".asset",
                          "duplicate localization table asset '" + table.asset +
                              "'");
            }
            if (!names.insert(table.name).second) {
                add_error(p + ".asset_name",
                          "duplicate localization table name '" + table.name +
                              "'");
            }
        }
    }
    if (bundle.has_player_levels) {
        int previous_level = 0;
        int previous_xp = 0;
        int previous_xp_hard = 0;
        bool have_previous = false;
        for (std::size_t i = 0; i < bundle.player_levels.rows.size(); ++i) {
            const PlayerLevelRow& row = bundle.player_levels.rows[i];
            const std::string p =
                "player_levels.rows[" + std::to_string(i) + "]";
            if (row.level <= 0) {
                add_error(p + ".level", "player level must be positive");
            }
            if (have_previous && row.level <= previous_level) {
                add_error(p + ".level",
                          "player levels must be strictly increasing");
            }
            if (have_previous && row.xp_to_this_level < previous_xp) {
                add_error(p + ".xp_to_this_level",
                          "XP thresholds must be non-decreasing across levels");
            }
            if (have_previous &&
                row.xp_to_this_level_hard < previous_xp_hard) {
                add_error(
                    p + ".xp_to_this_level_hard",
                    "hard XP thresholds must be non-decreasing across levels");
            }
            previous_level = row.level;
            previous_xp = row.xp_to_this_level;
            previous_xp_hard = row.xp_to_this_level_hard;
            have_previous = true;
        }
    }

    if (bundle.has_main_game_rule) {
        int total_weight = 0;
        for (const DrinkDeckPattern& pattern :
             bundle.main_game_rule.drink_deck_patterns) {
            total_weight += pattern.weight;
        }
        if (total_weight <= 0) {
            add_error("main_game_rule.drink_deck_patterns",
                      "total deck pattern weight must be positive");
        }
    }

    if (options.validate_references) {
        auto require_drink = [&](const std::string& path,
                                 const std::string& ref) {
            if (!lookup_drink_ref(bundle, ref)) {
                add_error(path, "unresolved drink asset reference '" + ref +
                                    "'");
            }
        };
        auto require_skill = [&](const std::string& path,
                                 const std::string& ref) {
            if (!lookup_skill_ref(bundle, ref)) {
                add_error(path, "unresolved skill item asset reference '" +
                                    ref + "'");
            }
        };
        auto require_fam = [&](const std::string& path,
                               const std::string& ref) {
            if (!lookup_fam_ref(bundle, ref)) {
                add_error(path, "unresolved fam skill asset reference '" + ref +
                                    "'");
            }
        };
        auto require_key_item = [&](const std::string& path,
                                    const std::string& ref) {
            if (!lookup_key_item_ref(bundle, ref)) {
                add_error(path, "unresolved key item asset reference '" + ref +
                                    "'");
            }
        };
        auto require_level = [&](const std::string& path,
                                 const std::string& ref) {
            if (!lookup_level_ref(bundle, ref)) {
                add_error(path, "unresolved game level asset reference '" +
                                    ref + "'");
            }
        };

        for (std::size_t i = 0; i < bundle.drinks.size(); ++i) {
            const DrinkData& d = bundle.drinks[i];
            const std::string p = "drinks[" + std::to_string(i) + "]";
            for (std::size_t j = 0; j < d.additional_skills.size(); ++j) {
                require_skill(p + ".AdditionalSkills[" + std::to_string(j) +
                                  "].Skill",
                              d.additional_skills[j].skill_asset);
            }
            if (d.additional_special_skill) {
                require_skill(p + ".AdditionalSpecialSkill",
                              *d.additional_special_skill);
            }
        }

        for (std::size_t i = 0; i < bundle.skill_items.size(); ++i) {
            const SkillItemData& s = bundle.skill_items[i];
            const std::string p = "skill_items[" + std::to_string(i) + "]";
            for (std::size_t e = 0; e < s.skill_data.size(); ++e) {
                for (std::size_t r = 0; r < s.skill_data[e].ranks.size(); ++r) {
                    const SkillRankData& rank = s.skill_data[e].ranks[r];
                    for (const int index : rank.effect_refs) {
                        if (!s.find_object(index)) {
                            add_error(p + ".SkillDataMap[" +
                                          std::to_string(e) +
                                          "].RankDataMap[" +
                                          std::to_string(r) +
                                          "].SkillEffects",
                                      "unresolved local object reference "
                                      "'#/objects/" +
                                          std::to_string(index) + "'");
                        }
                    }
                }
            }
        }

        for (std::size_t i = 0; i < bundle.fam_skills.size(); ++i) {
            const FamSkillData& f = bundle.fam_skills[i];
            const std::string p = "fam_skills[" + std::to_string(i) + "]";
            for (std::size_t j = 0; j < f.required_unlocked_drinks.size();
                 ++j) {
                require_drink(p + ".RequiredUnlockedDrinks[" +
                                  std::to_string(j) + "]",
                              f.required_unlocked_drinks[j]);
            }
            for (std::size_t e = 0; e < f.skill_data.size(); ++e) {
                for (std::size_t r = 0; r < f.skill_data[e].ranks.size(); ++r) {
                    const SkillRankData& rank = f.skill_data[e].ranks[r];
                    for (const int index : rank.effect_refs) {
                        bool found = false;
                        for (const FamSkillEffect& effect : f.effects) {
                            if (effect.object_index == index) {
                                found = true;
                                break;
                            }
                        }
                        if (!found) {
                            add_error(p + ".SkillDataMap[" +
                                          std::to_string(e) +
                                          "].RankDataMap[" +
                                          std::to_string(r) +
                                          "].SkillEffects",
                                      "unresolved local object reference "
                                      "'#/objects/" +
                                          std::to_string(index) + "'");
                        }
                    }
                }
            }
        }

        for (std::size_t i = 0; i < bundle.key_items.size(); ++i) {
            const KeyItemData& k = bundle.key_items[i];
            const std::string p = "key_items[" + std::to_string(i) + "]";
            for (std::size_t j = 0; j < k.unlock_drinks_on_first_grant.size();
                 ++j) {
                require_drink(p + ".UnlockDrinksOnFirstGrant[" +
                                  std::to_string(j) + "]",
                              k.unlock_drinks_on_first_grant[j]);
            }
            if (k.grant_on_fam_defeated_by) {
                require_skill(p + ".GrantOnFamDefeatedBy",
                              *k.grant_on_fam_defeated_by);
            }
        }

        for (std::size_t i = 0; i < bundle.game_levels.size(); ++i) {
            const GameLevelData& level = bundle.game_levels[i];
            const std::string p = "game_levels[" + std::to_string(i) + "]";
            for (std::size_t j = 0;
                 j < level.key_items_lost_on_level_start.size(); ++j) {
                require_key_item(p + ".KeyItemsLostOnLevelStart[" +
                                     std::to_string(j) + "]",
                                 level.key_items_lost_on_level_start[j]);
            }
            for (std::size_t j = 0; j < level.key_items_returned_on_win.size();
                 ++j) {
                for (std::size_t k = 0;
                     k < level.key_items_returned_on_win[j].key_items.size();
                     ++k) {
                    require_key_item(p + ".KeyItemsReturnedOnWin[" +
                                         std::to_string(j) + "].KeyItems[" +
                                         std::to_string(k) + "]",
                                     level.key_items_returned_on_win[j]
                                         .key_items[k]);
                }
            }
            for (std::size_t j = 0;
                 j < level.advance_condition.required_key_items.size(); ++j) {
                require_key_item(p + ".AdvanceCondition.RequiredKeyItems[" +
                                     std::to_string(j) + "]",
                                 level.advance_condition.required_key_items[j]);
            }
            for (std::size_t j = 0; j < level.fam_skill_items.size(); ++j) {
                require_fam(p + ".FamSkillItems[" + std::to_string(j) +
                                "].SkillItem",
                            level.fam_skill_items[j].skill_item);
            }
            for (std::size_t j = 0; j < level.fam_skill_combos.size(); ++j) {
                const FamSkillCombo& combo = level.fam_skill_combos[j];
                const std::string cp =
                    p + ".FamSkillCombos[" + std::to_string(j) + "]";
                if (combo.skill_item) {
                    require_fam(cp + ".SkillItem", *combo.skill_item);
                } else if (!combo.random_pair) {
                    add_error(cp + ".SkillItem",
                              "required when bRandomPair is false");
                }
                if (combo.partner_skill_item) {
                    require_fam(cp + ".PartnerSkillItem",
                                *combo.partner_skill_item);
                } else if (!combo.random_pair) {
                    add_error(cp + ".PartnerSkillItem",
                              "required when bRandomPair is false");
                }
            }
        }

        if (bundle.has_main_game_rule) {
            const MainGameRuleData& rule = bundle.main_game_rule;
            for (std::size_t i = 0; i < rule.initial_unlocked_drinks.size();
                 ++i) {
                require_drink("main_game_rule.initial_unlocked_drinks[" +
                                  std::to_string(i) + "]",
                              rule.initial_unlocked_drinks[i]);
            }
            for (std::size_t i = 0; i < rule.game_level_assets.size(); ++i) {
                require_level("main_game_rule.game_level_assets[" +
                                  std::to_string(i) + "]",
                              rule.game_level_assets[i]);
            }
            for (std::size_t i = 0; i < rule.drink_transform_rules.size();
                 ++i) {
                const DrinkTransformRule& transform =
                    rule.drink_transform_rules[i];
                const std::string tp = "main_game_rule.drink_transform_rules[" +
                                       std::to_string(i) + "]";
                if (transform.source_drink) {
                    require_drink(tp + ".source_drink", *transform.source_drink);
                } else if (transform.source_type ==
                           "EBCS_DrinkTransformSourceType::SpecificDrink") {
                    add_error(tp + ".source_drink",
                              "required for SpecificDrink transform");
                }
                require_drink(tp + ".target_drink", transform.target_drink);
            }
            for (std::size_t i = 0; i < rule.fam_skill_item_assets.size();
                 ++i) {
                require_fam("main_game_rule.fam_skill_item_assets[" +
                                std::to_string(i) + "]",
                            rule.fam_skill_item_assets[i]);
            }
            require_skill("main_game_rule.check_skill_item",
                          rule.check_skill_item);
            require_skill("main_game_rule.self_destruct_trick",
                          rule.self_destruct_trick);
            for (std::size_t i = 0;
                 i < rule.hard_modifiers
                         .fam_skills_ignoring_fam_alcohol_condition.size();
                 ++i) {
                require_fam(
                    "main_game_rule.hard_modifiers."
                    "fam_skills_ignoring_fam_alcohol_condition[" +
                        std::to_string(i) + "]",
                    rule.hard_modifiers
                        .fam_skills_ignoring_fam_alcohol_condition[i]);
            }
            for (std::size_t i = 0;
                 i < rule.hard_modifiers.fam_skill_combo_weight_multipliers
                         .size();
                 ++i) {
                require_fam(
                    "main_game_rule.hard_modifiers."
                    "fam_skill_combo_weight_multipliers[" +
                        std::to_string(i) + "].skill_item",
                    rule.hard_modifiers.fam_skill_combo_weight_multipliers[i]
                        .skill_item);
            }
            if (bundle.has_player_levels &&
                !asset_ref_matches(rule.player_level_data_table,
                                   bundle.player_levels.asset) &&
                !asset_ref_matches(rule.player_level_data_table,
                                   bundle.player_levels.name)) {
                add_error("main_game_rule.player_level_data_table",
                          "does not match loaded player level table '" +
                              bundle.player_levels.asset + "'");
            }
        }
    }

    if (options.validate_localization) {
        validate_localization_refs(bundle, report);
    }

    return report.errors.size() == errors_before;
}

bool load_gameplay_bundle_from_json(std::string_view json_text,
                                    GameplayBundle& out,
                                    LoadReport* report,
                                    const LoadOptions& options) {
    LoadReport local;
    ParseCtx ctx{&local};
    JsonValue root;
    JsonParseError parse_error;
    if (!parse_json(json_text, root, &parse_error)) {
        local.add_error("$", "JSON parse error at byte " +
                                 std::to_string(parse_error.offset) + ": " +
                                 parse_error.message);
        if (report) {
            *report = std::move(local);
        }
        return false;
    }
    if (!root.is_object()) {
        local.add_error("$", "top-level JSON value must be an object");
        if (report) {
            *report = std::move(local);
        }
        return false;
    }
    const JsonValue* version_value = root.find("schemaVersion");
    int version = 0;
    bool version_ok = false;
    if (!version_value) {
        local.add_error("schemaVersion", "missing required integer field");
    } else if (!version_value->as_int(version)) {
        local.add_error("schemaVersion", "expected exact integer");
    } else if (version != kGameplaySchemaVersion) {
        local.add_error("schemaVersion",
                        "unsupported schemaVersion " + std::to_string(version) +
                            " (expected " +
                            std::to_string(kGameplaySchemaVersion) + ")");
    } else {
        version_ok = true;
    }
    if (!version_ok) {
        if (report) {
            *report = std::move(local);
        }
        return false;
    }
    const JsonValue* tables = req_object_field(root, "tables", "$", ctx);
    if (!tables) {
        if (report) {
            *report = std::move(local);
        }
        return false;
    }

    GameplayBundle bundle;
    bundle.schema_version = version;
    parse_wrapper_records<DrinkData>(tables, "drinks", "drinks",
                                     parse_drink_record, ctx, bundle.drinks);
    parse_wrapper_records<SkillItemData>(
        tables, "skill_items", "skill_items", parse_skill_item_record, ctx,
        bundle.skill_items);
    parse_wrapper_records<FamSkillData>(
        tables, "fam_skills", "fam_skills", parse_fam_skill_record, ctx,
        bundle.fam_skills);
    parse_wrapper_records<KeyItemData>(
        tables, "key_items", "key_items", parse_key_item_record, ctx,
        bundle.key_items);
    parse_wrapper_records<DeckTemplateData>(
        tables, "deck_templates", "deck_templates",
        parse_deck_template_record, ctx, bundle.deck_templates);
    parse_wrapper_records<GameLevelData>(
        tables, "game_levels", "game_levels", parse_game_level_record, ctx,
        bundle.game_levels);
    parse_main_game_rule(tables, ctx, bundle);
    parse_player_levels(tables, ctx, bundle);
    parse_text_tables(tables, ctx, bundle);

    if (!local.ok()) {
        if (report) {
            *report = std::move(local);
        }
        return false;
    }
    if (!validate_gameplay_bundle(bundle, local, options)) {
        if (report) {
            *report = std::move(local);
        }
        return false;
    }
    bundle.rebuild_indexes();
    out = std::move(bundle);
    if (report) {
        *report = std::move(local);
    }
    return true;
}

bool load_gameplay_bundle_from_file(const std::string& path,
                                    GameplayBundle& out, LoadReport* report,
                                    const LoadOptions& options) {
    std::string text;
    std::string read_error;
    if (!read_text_file(path, text, &read_error)) {
        if (report) {
            LoadReport local;
            local.add_error(path, read_error);
            *report = std::move(local);
        }
        return false;
    }
    return load_gameplay_bundle_from_json(text, out, report, options);
}

} // namespace dg::gameplay::data
