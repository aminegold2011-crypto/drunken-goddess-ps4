#include "gameplay/bar_runtime_parse_util.h"

#include <cmath>
#include <cstdio>
#include <map>
#include <set>
#include <utility>

namespace dg::gameplay::bar_runtime::internal {

namespace {

using data::JsonValue;

JsonValue num(int value) {
  return JsonValue::make_number(static_cast<double>(value));
}
JsonValue counts_obj(JsonValue::Object fields) {
  return JsonValue::make_object(std::move(fields));
}
std::string basename_of(const std::string& path) {
  const std::size_t slash = path.find_last_of('/');
  return slash == std::string::npos ? path : path.substr(slash + 1);
}

bool nullable_script_ref(const Reader& r, const JsonValue& obj, std::string_view key,
                         const std::string& path) {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return r.fail(child, "missing field");
  }
  if (value->is_null()) {
    return true;
  }
  std::string asset;
  std::string cls;
  int export_index = 0;
  return r.script_ref(*value, child, asset, cls, export_index);
}

bool nullable_video_ref(const Reader& r, const JsonValue& obj, std::string_view key,
                        const std::string& path) {
  const JsonValue* value = obj.find(key);
  const std::string child = path + "." + std::string(key);
  if (value == nullptr) {
    return r.fail(child, "missing field");
  }
  if (value->is_null()) {
    return true;
  }
  std::string asset;
  return r.video_ref(*value, child, asset);
}

enum class NameShape { None, KeyTable, Literal };

bool parse_name_value(const Reader& r, const JsonValue& v, const std::string& path,
                      NameShape& shape, std::string& key) {
  if (v.is_null()) {
    shape = NameShape::None;
    key.clear();
    return true;
  }
  if (!v.is_object()) {
    return r.fail(path, "expected object or null");
  }
  if (v.find("literal") != nullptr) {
    std::string literal;
    if (!r.expect_keys(v, path, {"literal"}) ||
        !r.get_string(v, "literal", path, literal)) {
      return false;
    }
    if (literal.empty()) {
      return r.fail(path + ".literal", "literal name must be non-empty");
    }
    shape = NameShape::Literal;
    key.clear();
    return true;
  }
  LocRef ref;
  if (!r.loc_ref(v, path, ref)) {
    return false;
  }
  shape = NameShape::KeyTable;
  key = ref.key;
  return true;
}

bool parse_skill_rank_list(const Reader& r, const JsonValue& skill_obj,
                           const std::string& path, bool fam_style,
                           std::vector<RawRank>& ranks,
                           std::vector<RawAbility>* fam_abilities) {
  const JsonValue::Array* raw_ranks = nullptr;
  if (!r.field_arr(skill_obj, "ranks", path, raw_ranks)) {
    return false;
  }
  ranks.clear();
  for (std::size_t i = 0; i < raw_ranks->size(); ++i) {
    const std::string rpath = path + ".ranks[" + std::to_string(i) + "]";
    const JsonValue& item = (*raw_ranks)[i];
    if (!r.expect_keys(item, rpath,
                       {"description", "effects", "rank", "rankKey"})) {
      return false;
    }
    RawRank rank;
    std::string rank_key;
    if (!r.get_int(item, "rank", rpath, rank.rank) ||
        !r.get_string(item, "rankKey", rpath, rank_key)) {
      return false;
    }
    if (rank.rank != static_cast<int>(i)) {
      return r.fail(rpath + ".rank", "rank must be sequential from 0");
    }
    if (rank_key != std::to_string(rank.rank)) {
      return r.fail(rpath + ".rankKey", "rankKey must equal decimal rank");
    }
    const JsonValue* description = nullptr;
    LocRef desc_ref;
    if (!r.field_obj(item, "description", rpath, description) ||
        !r.loc_ref(*description, rpath + ".description", desc_ref)) {
      return false;
    }
    rank.description_key = desc_ref.key;

    const JsonValue::Array* effects = nullptr;
    if (!r.field_arr(item, "effects", rpath, effects)) {
      return false;
    }
    for (std::size_t e = 0; e < effects->size(); ++e) {
      const std::string epath = rpath + ".effects[" + std::to_string(e) + "]";
      const JsonValue& effect_item = (*effects)[e];
      if (!r.expect_keys(effect_item, epath,
                         {"className", "name", "objectKey", "properties",
                          "template"})) {
        return false;
      }
      std::string class_name;
      std::string effect_name;
      std::string object_key;
      if (!r.get_string(effect_item, "className", epath, class_name) ||
          !r.get_string(effect_item, "name", epath, effect_name) ||
          !r.get_string(effect_item, "objectKey", epath, object_key)) {
        return false;
      }
      if (effect_name.empty() || object_key.empty()) {
        return r.fail(epath, "effect name/objectKey must be non-empty");
      }
      const JsonValue* properties = nullptr;
      if (!r.field_obj(effect_item, "properties", epath, properties)) {
        return false;
      }
      const JsonValue* tmpl = effect_item.find("template");
      if (tmpl == nullptr) {
        return r.fail(epath + ".template", "missing field");
      }
      if (!fam_style) {
        if (!properties->as_object().empty()) {
          return r.fail(epath + ".properties",
                        "skill effect properties must be {}; scalar payload is "
                        "bridged from g01 default_catalog data");
        }
        if (!tmpl->is_object()) {
          return r.fail(epath + ".template", "expected object");
        }
        if (!r.expect_keys(*tmpl, epath + ".template",
                           {"asset", "class", "export", "name"})) {
          return false;
        }
        std::string tmpl_asset;
        std::string tmpl_class;
        std::string tmpl_name;
        int tmpl_export = 0;
        if (!r.get_string(*tmpl, "asset", epath + ".template", tmpl_asset) ||
            !r.get_string(*tmpl, "class", epath + ".template", tmpl_class) ||
            !r.get_int(*tmpl, "export", epath + ".template", tmpl_export) ||
            !r.get_string(*tmpl, "name", epath + ".template", tmpl_name)) {
          return false;
        }
        if (tmpl_asset.empty() || tmpl_name.empty() ||
            tmpl_class != class_name) {
          return r.fail(epath + ".template",
                        "template asset/name must be non-empty and class must "
                        "match effect className");
        }
        RawEffect effect;
        effect.class_name = class_name;
        if (!parse_effect_class(class_name, effect.effect)) {
          return r.fail(epath + ".className",
                        "unknown skill effect class '" + class_name + "'");
        }
        rank.effects.push_back(effect);
      } else {
        if (!tmpl->is_null()) {
          return r.fail(epath + ".template",
                        "Fam rule effect template must be null");
        }
        if (class_name != "BCS_SkillEffect_ActivateDirectorAbility_Fam") {
          return r.fail(epath + ".className",
                        "expected BCS_SkillEffect_ActivateDirectorAbility_Fam");
        }
        for (const auto& prop : properties->as_object()) {
          if (prop.first != "FamAbilityClass" &&
              prop.first != "EventMagnitude") {
            return r.fail(epath + ".properties",
                          "unexpected property '" + prop.first + "'");
          }
        }
        const JsonValue* ability = properties->find("FamAbilityClass");
        if (ability == nullptr) {
          return r.fail(epath + ".properties",
                        "missing FamAbilityClass on Fam rule effect");
        }
        if (!ability->is_object()) {
          return r.fail(epath + ".properties.FamAbilityClass",
                        "expected object");
        }
        const std::string apath = epath + ".properties.FamAbilityClass";
        RawAbility parsed;
        if (!r.get_string(*ability, "name", apath, parsed.class_name)) {
          return false;
        }
        if (parsed.class_name.empty()) {
          return r.fail(apath + ".name", "ability class name must be non-empty");
        }
        if (ability->find("nativeModule") != nullptr) {
          if (!r.expect_keys(*ability, apath,
                             {"class", "name", "nativeModule"})) {
            return false;
          }
          std::string cls;
          std::string native_module;
          if (!r.get_string(*ability, "class", apath, cls) ||
              !r.get_string(*ability, "nativeModule", apath, native_module)) {
            return false;
          }
          if (cls != "Class" || native_module.empty()) {
            return r.fail(apath, "invalid native ability reference");
          }
          parsed.is_native = native_module == "/Script/Bacchus";
        } else {
          if (!r.expect_keys(*ability, apath, {"asset", "class", "name"})) {
            return false;
          }
          std::string asset;
          std::string cls;
          if (!r.get_string(*ability, "asset", apath, asset) ||
              !r.get_string(*ability, "class", apath, cls)) {
            return false;
          }
          if (asset.empty() || cls.empty()) {
            return r.fail(apath,
                          "blueprint ability asset/class must be non-empty");
          }
          parsed.is_native = false;
        }
        const JsonValue* magnitude = properties->find("EventMagnitude");
        if (magnitude != nullptr) {
          if (!magnitude->is_number() ||
              !std::isfinite(magnitude->as_number())) {
            return r.fail(epath + ".properties.EventMagnitude",
                          "expected finite number");
          }
          parsed.has_magnitude = true;
          parsed.magnitude = magnitude->as_number();
        }
        if (fam_abilities != nullptr) {
          fam_abilities->push_back(parsed);
        }
      }
    }
    ranks.push_back(std::move(rank));
  }
  return true;
}

} // namespace

bool parse_skill_subskill(const Reader& r, const JsonValue& item,
                          const std::string& path, bool fam_style,
                          RawSkillSubSkill& out,
                          std::vector<RawAbility>* fam_abilities) {
  if (!r.expect_keys(item, path,
                     {"afterCheerScript", "forceMoveToSelectGlass", "icons",
                      "keyType", "name", "ranks", "reactionScript",
                      "skillScript", "skillType", "video"})) {
    return false;
  }
  if (!r.get_string(item, "skillType", path, out.skill_type) ||
      !r.get_string(item, "keyType", path, out.key_type) ||
      !r.get_bool(item, "forceMoveToSelectGlass", path,
                  out.force_move_to_select_glass)) {
    return false;
  }
  const std::set<std::string> kTypes = {
      "EBCS_SkillType::ActiveSkill", "EBCS_SkillType::BuffDebuff",
      "EBCS_SkillType::Immediately"};
  if (kTypes.find(out.skill_type) == kTypes.end()) {
    return r.fail(path + ".skillType",
                  "unknown skill type '" + out.skill_type + "'");
  }
  if (kTypes.find(out.key_type) == kTypes.end()) {
    return r.fail(path + ".keyType",
                  "unknown key type '" + out.key_type + "'");
  }
  const JsonValue::Array* icons = nullptr;
  std::vector<std::string> icon_list;
  if (!r.field_arr(item, "icons", path, icons) ||
      !r.string_array(*icons, path + ".icons", icon_list)) {
    return false;
  }
  if (!nullable_script_ref(r, item, "afterCheerScript", path) ||
      !nullable_script_ref(r, item, "reactionScript", path) ||
      !nullable_script_ref(r, item, "skillScript", path) ||
      !nullable_video_ref(r, item, "video", path)) {
    return false;
  }
  const JsonValue* name_value = item.find("name");
  if (name_value == nullptr) {
    return r.fail(path + ".name", "missing field");
  }
  NameShape name_shape = NameShape::None;
  std::string name_key;
  if (!parse_name_value(r, *name_value, path + ".name", name_shape,
                        name_key)) {
    return false;
  }
  if (fam_style &&
      (name_shape != NameShape::KeyTable || name_key.empty())) {
    return r.fail(path + ".name",
                  "Fam rule skill name must be a localization key");
  }
  return parse_skill_rank_list(r, item, path, fam_style, out.ranks,
                               fam_abilities);
}

namespace {

bool parse_skill_items_data(const Reader& r, const JsonValue& root,
                            const JsonValue& data, RawSkillItems& out) {
  if (!r.expect_keys(data, "data", {"skillItems"})) {
    return false;
  }
  const JsonValue::Array* items = nullptr;
  if (!r.field_arr(data, "skillItems", "data", items)) {
    return false;
  }
  int disabled = 0;
  int enabled = 0;
  int legacy_count = 0;
  int v2_count = 0;
  int skill_entries = 0;
  int rank_entries = 0;
  int effect_refs = 0;
  std::vector<int> all_ids;
  std::vector<int> duplicate_ids;
  int prev_id = -1;
  int prev_variant_rank = -1;
  for (std::size_t i = 0; i < items->size(); ++i) {
    const std::string path = "data.skillItems[" + std::to_string(i) + "]";
    const JsonValue& item = (*items)[i];
    if (!r.expect_keys(item, path,
                       {"asset", "autoRemove", "autoRemoveRemainTurn",
                        "canSelect", "className", "descriptionImage",
                        "descriptionImageScale", "enabled", "handCountDrawDecay",
                        "icon", "id", "itemName", "noFadeOnMovieFinish",
                        "randomDrawRate", "rankRequiredAlcohol",
                        "rankRequiredAlcoholMode", "requiredAlcohol",
                        "requiresUnopenedGlass", "skillItemId", "skills",
                        "special", "variant"})) {
      return false;
    }
    RawSkillEntry entry;
    std::string class_name;
    std::string icon;
    if (!r.get_string(item, "asset", path, entry.asset) ||
        !r.get_string(item, "id", path, entry.id) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "icon", path, icon) ||
        !r.get_string(item, "variant", path, entry.variant) ||
        !r.get_int(item, "skillItemId", path, entry.skill_id) ||
        !r.get_bool(item, "special", path, entry.is_special) ||
        !r.get_bool(item, "enabled", path, entry.enabled) ||
        !r.get_bool(item, "canSelect", path, entry.can_select) ||
        !r.get_bool(item, "autoRemove", path, entry.auto_remove) ||
        !r.get_bool(item, "requiresUnopenedGlass", path,
                    entry.requires_unopened_glass)) {
      return false;
    }
    bool no_fade = false;
    if (!r.get_bool(item, "noFadeOnMovieFinish", path, no_fade)) {
      return false;
    }
    bool has_desc_image = false;
    std::string desc_image;
    bool has_desc_scale = false;
    double desc_scale = 0.0;
    bool has_remain = false;
    int remain_turn = 0;
    bool has_random = false;
    int random_rate = 0;
    bool has_rank_req = false;
    bool has_mode = false;
    std::string mode_value;
    if (!r.get_nullable_string(item, "descriptionImage", path, has_desc_image,
                               desc_image) ||
        !r.get_nullable_number(item, "descriptionImageScale", path,
                               has_desc_scale, desc_scale) ||
        !r.get_nullable_int(item, "autoRemoveRemainTurn", path, has_remain,
                            remain_turn) ||
        !r.get_nullable_int(item, "randomDrawRate", path, has_random,
                            random_rate) ||
        !r.get_nullable_number(item, "handCountDrawDecay", path,
                               entry.has_hand_count_decay,
                               entry.hand_count_decay) ||
        !r.get_nullable_int(item, "requiredAlcohol", path,
                            entry.has_required_alcohol,
                            entry.required_alcohol) ||
        !r.get_nullable_int_array(item, "rankRequiredAlcohol", path,
                                  has_rank_req, entry.rank_required_alcohol) ||
        !r.get_nullable_string(item, "rankRequiredAlcoholMode", path, has_mode,
                               mode_value)) {
      return false;
    }
    entry.auto_remove_remain_turn = has_remain ? remain_turn : 0;
    entry.random_draw_rate = has_random ? random_rate : 0;
    if (has_mode) {
      if (!parse_rank_alcohol_mode(mode_value, entry.rank_mode)) {
        return r.fail(path + ".rankRequiredAlcoholMode",
                      "unknown rank alcohol mode '" + mode_value + "'");
      }
    } else {
      entry.rank_mode = bar::RankAlcoholMode::Absolute;
    }

    const JsonValue* item_name = nullptr;
    if (!r.field_obj(item, "itemName", path, item_name)) {
      return false;
    }
    NameShape item_name_shape = NameShape::None;
    if (!parse_name_value(r, *item_name, path + ".itemName",
                          item_name_shape, entry.name_key)) {
      return false;
    }
    if (class_name != "BCS_SkillItemDataAsset") {
      return r.fail(path + ".className", "expected BCS_SkillItemDataAsset");
    }
    if (entry.variant != "v2" && entry.variant != "legacy") {
      return r.fail(path + ".variant", "expected 'v2' or 'legacy'");
    }
    if (entry.id != basename_of(entry.asset)) {
      return r.fail(path + ".id", "id does not match asset basename");
    }
    int suffix = 0;
    if (!asset_suffix_id(entry.asset, suffix) || suffix != entry.skill_id) {
      return r.fail(path + ".asset", "asset suffix does not match skillItemId");
    }
    char expected_id[64];
    if (entry.variant == "v2") {
      std::snprintf(expected_id, sizeof(expected_id), "DA_SkillItemV2_%04d",
                    entry.skill_id);
      if (item_name_shape != NameShape::KeyTable) {
        return r.fail(path + ".itemName",
                      "v2 itemName must be a localization key");
      }
    } else {
      std::snprintf(expected_id, sizeof(expected_id), "DA_SkillItem_%04d",
                    entry.skill_id);
      if (item_name_shape != NameShape::Literal) {
        return r.fail(path + ".itemName", "legacy itemName must be a literal");
      }
    }
    if (entry.id != expected_id) {
      return r.fail(path + ".id", "unexpected id naming for skill variant");
    }
    int variant_rank = entry.variant == "legacy" ? 1 : 0;
    if (prev_id > entry.skill_id ||
        (prev_id == entry.skill_id && prev_variant_rank >= variant_rank)) {
      return r.fail(path,
                    "skillItems must be ordered by ascending skillItemId with "
                    "v2 before legacy");
    }
    if (prev_id == entry.skill_id &&
        (duplicate_ids.empty() || duplicate_ids.back() != entry.skill_id)) {
      duplicate_ids.push_back(entry.skill_id);
    }
    prev_id = entry.skill_id;
    prev_variant_rank = variant_rank;
    all_ids.push_back(entry.skill_id);

    const JsonValue::Array* skills = nullptr;
    if (!r.field_arr(item, "skills", path, skills)) {
      return false;
    }
    if (entry.variant == "v2" && skills->size() != 1) {
      return r.fail(path + ".skills",
                    "v2 skill item must have exactly one skill");
    }
    if (entry.variant == "legacy" && skills->size() != 2) {
      return r.fail(path + ".skills",
                    "legacy skill item must have two skills");
    }
    for (std::size_t s = 0; s < skills->size(); ++s) {
      RawSkillSubSkill sub;
      const std::string spath = path + ".skills[" + std::to_string(s) + "]";
      if (!parse_skill_subskill(r, (*skills)[s], spath, false, sub, nullptr)) {
        return false;
      }
      NameShape name_shape = NameShape::None;
      std::string unused_key;
      const JsonValue* name_value = (*skills)[s].find("name");
      if (name_value == nullptr ||
          !parse_name_value(r, *name_value, spath + ".name", name_shape,
                            unused_key)) {
        return false;
      }
      if (entry.variant == "v2") {
        if (sub.skill_type == "EBCS_SkillType::Immediately") {
          return r.fail(spath + ".skillType",
                        "v2 skill cannot use Immediately");
        }
        if (name_shape != NameShape::KeyTable) {
          return r.fail(spath + ".name",
                        "v2 skill name must be a localization key");
        }
        if (sub.ranks.empty()) {
          return r.fail(spath + ".ranks", "v2 skill must have ranks");
        }
      } else {
        if (s == 0 && (sub.skill_type != "EBCS_SkillType::ActiveSkill" ||
                       name_shape != NameShape::Literal)) {
          return r.fail(
              spath, "legacy first skill must be ActiveSkill with literal name");
        }
        if (s == 1 && (sub.skill_type != "EBCS_SkillType::Immediately" ||
                       name_shape != NameShape::None)) {
          return r.fail(
              spath,
              "legacy second skill must be Immediately with null name");
        }
        if (!sub.ranks.empty()) {
          return r.fail(spath + ".ranks", "legacy skill ranks must be empty");
        }
      }
      skill_entries += 1;
      for (const RawRank& rank : sub.ranks) {
        rank_entries += 1;
        effect_refs += static_cast<int>(rank.effects.size());
      }
      entry.skills.push_back(std::move(sub));
    }
    if (entry.skills.empty()) {
      return r.fail(path + ".skills", "skill item has no skills");
    }
    entry.kind = entry.variant == "legacy"
                     ? bar::SkillKind::Legacy
                     : (entry.skills[0].skill_type ==
                                "EBCS_SkillType::BuffDebuff"
                            ? bar::SkillKind::BuffDebuff
                            : bar::SkillKind::Active);
    if (entry.enabled) {
      ++enabled;
    } else {
      ++disabled;
    }
    if (entry.variant == "legacy") {
      ++legacy_count;
    } else {
      ++v2_count;
    }
    out.items.push_back(std::move(entry));
  }

  JsonValue::Array duplicate_array;
  duplicate_array.reserve(duplicate_ids.size());
  for (int id : duplicate_ids) {
    duplicate_array.push_back(num(id));
  }
  JsonValue::Object computed;
  computed["disabledItems"] = num(disabled);
  computed["duplicateSkillItemIds"] =
      JsonValue::make_array(std::move(duplicate_array));
  computed["effectRefs"] = num(effect_refs);
  computed["enabledItems"] = num(enabled);
  computed["legacyItems"] = num(legacy_count);
  computed["rankEntries"] = num(rank_entries);
  computed["skillEntries"] = num(skill_entries);
  computed["skillItems"] = num(static_cast<int>(out.items.size()));
  computed["v2Items"] = num(v2_count);
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

} // namespace

bool parse_skill_items_file(const std::string& data_dir, SourceDigests& sources,
                            RawSkillItems& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "skill_items", "dgps4.gameplay.skill_items/1",
                    sources, root, data_ptr, error)) {
    return false;
  }
  Reader r{"skill_items.json", error};
  return parse_skill_items_data(r, root, *data_ptr, out);
}

} // namespace dg::gameplay::bar_runtime::internal
