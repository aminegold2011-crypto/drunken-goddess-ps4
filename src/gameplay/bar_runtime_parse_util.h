// Internal JSON parsing/validation helpers for the r16 x05 data loader.
#pragma once

#include <initializer_list>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/bar_runtime_internal.h"
#include "gameplay/data/json.h"

namespace dg::gameplay::bar_runtime::internal {

struct Reader {
  std::string file;
  std::string* error = nullptr;

  bool fail(const std::string& path, const std::string& message) const;

  bool obj(const data::JsonValue& v, const std::string& path,
           const data::JsonValue*& out) const;
  bool arr(const data::JsonValue& v, const std::string& path,
           const data::JsonValue::Array*& out) const;
  bool expect_keys(const data::JsonValue& v, const std::string& path,
                   std::initializer_list<std::string_view> keys) const;

  bool field_obj(const data::JsonValue& parent, std::string_view key,
                 const std::string& path, const data::JsonValue*& out) const;
  bool field_arr(const data::JsonValue& parent, std::string_view key,
                 const std::string& path, const data::JsonValue::Array*& out) const;

  bool get_string(const data::JsonValue& obj, std::string_view key,
                  const std::string& path, std::string& out) const;
  bool get_bool(const data::JsonValue& obj, std::string_view key,
                const std::string& path, bool& out) const;
  bool get_int(const data::JsonValue& obj, std::string_view key,
               const std::string& path, int& out) const;
  bool get_number(const data::JsonValue& obj, std::string_view key,
                  const std::string& path, double& out) const;
  bool get_nullable_string(const data::JsonValue& obj, std::string_view key,
                           const std::string& path, bool& has, std::string& out) const;
  bool get_nullable_int(const data::JsonValue& obj, std::string_view key,
                        const std::string& path, bool& has, int& out) const;
  bool get_nullable_number(const data::JsonValue& obj, std::string_view key,
                           const std::string& path, bool& has, double& out) const;

  bool loc_ref(const data::JsonValue& v, const std::string& path, LocRef& out) const;
  bool widget_ref(const data::JsonValue& v, const std::string& path, WidgetRef& out) const;
  bool script_ref(const data::JsonValue& v, const std::string& path,
                  std::string& asset, std::string& cls, int& export_index) const;
  bool video_ref(const data::JsonValue& v, const std::string& path,
                 std::string& asset) const;
  bool string_array(const data::JsonValue& v, const std::string& path,
                    std::vector<std::string>& out) const;
  bool string_array(const data::JsonValue::Array& v, const std::string& path,
                    std::vector<std::string>& out) const;
  bool int_array(const data::JsonValue& v, const std::string& path,
                 std::vector<int>& out) const;
  bool int_array(const data::JsonValue::Array& v, const std::string& path,
                 std::vector<int>& out) const;
  bool get_nullable_string_array(const data::JsonValue& obj, std::string_view key,
                                 const std::string& path, bool& has,
                                 std::vector<std::string>& out) const;
  bool get_nullable_int_array(const data::JsonValue& obj, std::string_view key,
                              const std::string& path, bool& has,
                              std::vector<int>& out) const;
};

struct SourceDigests {
  bool have = false;
  std::string census_sha256;
  std::string extracted_index_sha256;
};

bool open_dataset(const std::string& data_dir, const std::string& name,
                  const std::string& schema, SourceDigests& sources,
                  data::JsonValue& root, const data::JsonValue*& data,
                  std::string* error);

bool verify_counts(const Reader& r, const data::JsonValue& root,
                   const data::JsonValue& computed);

bool json_equal(const data::JsonValue& a, const data::JsonValue& b);
std::string json_brief(const data::JsonValue& v);

// Parses the trailing decimal id of an asset path such as DA_Drink_0120.
bool asset_suffix_id(const std::string& asset, int& out);

// Shared skill entry parser (also used by the fam_rules parser parse3.cpp).
bool parse_skill_subskill(const Reader& r, const data::JsonValue& item,
                          const std::string& path, bool fam_style,
                          RawSkillSubSkill& out,
                          std::vector<RawAbility>* fam_abilities);
bool parse_transform_source(const std::string& value, bar::TransformSource& out);
bool parse_alcohol_type(const std::string& value, bar::AlcoholType& out);
bool parse_cut_in_category(const std::string& value, bar::CutInCategory& out);
bool parse_effect_class(const std::string& value, bar::EffectClass& out);
bool parse_rank_alcohol_mode(const std::string& value, bar::RankAlcoholMode& out);

bool parse_bar_rules_file(const std::string& data_dir, SourceDigests& sources,
                          RawBarRules& out, std::string* error);
bool parse_config_file(const std::string& data_dir, SourceDigests& sources,
                       RawConfig& out, std::string* error);
bool parse_drinks_file(const std::string& data_dir, SourceDigests& sources,
                       RawDrinks& out, std::string* error);
bool parse_decks_file(const std::string& data_dir, SourceDigests& sources,
                      RawDecks& out, std::string* error);
bool parse_skill_items_file(const std::string& data_dir, SourceDigests& sources,
                            RawSkillItems& out, std::string* error);
bool parse_fam_rules_file(const std::string& data_dir, SourceDigests& sources,
                          RawFamRules& out, std::string* error);
bool parse_scoring_file(const std::string& data_dir, SourceDigests& sources,
                        RawScoring& out, std::string* error);
bool parse_search_mode_file(const std::string& data_dir, SourceDigests& sources,
                            RawSearchMode& out, std::string* error);

} // namespace dg::gameplay::bar_runtime::internal
