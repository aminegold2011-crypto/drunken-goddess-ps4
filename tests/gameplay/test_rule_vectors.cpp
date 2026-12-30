// p72 deterministic gameplay rule vectors + canonical FNV-1a transcript hash.
//
// Fixture: tests/fixtures/gameplay/p72_rule_vectors.json
// Covers:
//   * Fam cut-in combiner / comparators / conditions / sound switch
//     (native exe 0x144DCE340, 0x144D91840, 0x144D91720, 0x144D61630,
//      0x14448D300 + decoded CS_Battle_FamRule_CutIn).
//   * Scoring GetCumulativeXPTable / GetMaxPlayerLevel
//     (native exe 0x144E0A7B0, 0x144E0B670, CDO 0x144D0F1C0).
//   * Rule contract registry JSON / status counts / required statuses.
// The whole evaluated output is also hashed with canonical FNV-1a 64 over a
// stable line transcript so any drift in vectors or output is caught.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/fam_trick_rules.h"
#include "gameplay/rule_contract.h"
#include "gameplay/scoring.h"
#include "gameplay_test_runner.h"

using namespace dg::gameplay;
using namespace dg::gameplay::data;
using namespace dg::gameplay::fam;
using namespace dg::gameplay::scoring;

namespace {

std::uint64_t fnv1a64(std::string_view bytes) {
  std::uint64_t hash = 14695981039346656037ULL;
  for (unsigned char ch : bytes) {
    hash ^= static_cast<std::uint64_t>(ch);
    hash *= 1099511628211ULL;
  }
  return hash;
}

std::string hex64(std::uint64_t value) {
  char buffer[32];
  std::snprintf(buffer, sizeof(buffer), "0x%016llx",
                static_cast<unsigned long long>(value));
  return buffer;
}

std::uint64_t parse_hex64(std::string_view text) {
  if (text.size() > 2 && text[0] == '0' && (text[1] == 'x' || text[1] == 'X')) {
    text.remove_prefix(2);
  }
  std::uint64_t value = 0;
  for (char ch : text) {
    std::uint64_t nibble = 0;
    if (ch >= '0' && ch <= '9') {
      nibble = static_cast<std::uint64_t>(ch - '0');
    } else if (ch >= 'a' && ch <= 'f') {
      nibble = static_cast<std::uint64_t>(ch - 'a' + 10);
    } else if (ch >= 'A' && ch <= 'F') {
      nibble = static_cast<std::uint64_t>(ch - 'A' + 10);
    } else {
      DG_CHECK(false);
      return 0;
    }
    value = (value << 4) | nibble;
  }
  return value;
}

const JsonValue& vectors() {
  static const JsonValue root = [] {
    std::string text;
    std::string error;
    if (!read_text_file(DG_P72_VECTORS_PATH, text, &error)) {
      DG_CHECK(false);
      return JsonValue();
    }
    JsonValue out;
    JsonParseError parse_error;
    if (!parse_json(text, out, &parse_error)) {
      std::fprintf(stderr, "vector fixture parse error at %llu: %s\n",
                   static_cast<unsigned long long>(parse_error.offset),
                   parse_error.message.c_str());
      DG_CHECK(false);
      return JsonValue();
    }
    return out;
  }();
  return root;
}

const JsonValue::Array& array_of(const JsonValue& object, const char* key) {
  static const JsonValue::Array empty;
  const JsonValue* value = object.find(key);
  DG_CHECK(value != nullptr && value->is_array());
  if (value == nullptr || !value->is_array()) {
    return empty;
  }
  return value->as_array();
}

std::string string_of(const JsonValue& object, const char* key) {
  const JsonValue* value = object.find(key);
  DG_CHECK(value != nullptr && value->is_string());
  if (value == nullptr || !value->is_string()) {
    return {};
  }
  return value->as_string();
}

int int_of(const JsonValue& object, const char* key, int fallback = 0) {
  const JsonValue* value = object.find(key);
  int out = fallback;
  if (value == nullptr || !value->as_int(out)) {
    DG_CHECK(false);
    return fallback;
  }
  return out;
}

std::int64_t int64_of(const JsonValue& object, const char* key) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || !value->is_number()) {
    DG_CHECK(false);
    return 0;
  }
  const double number = value->as_number();
  DG_CHECK(number >= -9007199254740992.0 && number <= 9007199254740992.0);
  DG_CHECK(static_cast<double>(static_cast<std::int64_t>(number)) == number);
  return static_cast<std::int64_t>(number);
}

bool bool_of(const JsonValue& object, const char* key) {
  const JsonValue* value = object.find(key);
  DG_CHECK(value != nullptr && value->is_bool());
  if (value == nullptr || !value->is_bool()) {
    return false;
  }
  return value->as_bool();
}

Difficulty difficulty_of(std::string_view name) {
  if (name == "Normal") {
    return Difficulty::Normal;
  }
  if (name == "Hard") {
    return Difficulty::Hard;
  }
  DG_CHECK(false);
  return Difficulty::Normal;
}

CompareOp compare_op_of(const JsonValue& entry) {
  const JsonValue* raw = entry.find("op_raw");
  if (raw != nullptr && raw->is_number()) {
    int value = 0;
    DG_CHECK(raw->as_int(value));
    return static_cast<CompareOp>(static_cast<std::uint8_t>(value));
  }
  const std::optional<CompareOp> parsed = parse_compare_op(string_of(entry, "op"));
  DG_CHECK(parsed.has_value());
  return parsed.value_or(CompareOp::Equal);
}

FamTrickCutIn cutin_of(std::string_view name) {
  const std::optional<FamTrickCutIn> parsed = parse_fam_trick_cutin(name);
  DG_CHECK(parsed.has_value());
  return parsed.value_or(FamTrickCutIn::None);
}

std::string join_ints(const std::vector<int>& values) {
  std::string out;
  for (std::size_t i = 0; i < values.size(); ++i) {
    if (i != 0) {
      out.push_back(',');
    }
    out += std::to_string(values[i]);
  }
  return out;
}

std::vector<int> expected_ints(const JsonValue& entry, const char* key) {
  std::vector<int> out;
  for (const JsonValue& value : array_of(entry, key)) {
    int parsed = 0;
    DG_CHECK(value.as_int(parsed));
    out.push_back(parsed);
  }
  return out;
}

void eval_fam_vectors(std::string& transcript) {
  const JsonValue& root = vectors();

  for (const JsonValue& entry : array_of(root, "fam_combiner")) {
    std::vector<std::optional<FamTrickCategory>> items;
    for (const JsonValue& item : array_of(entry, "items")) {
      if (item.is_null()) {
        items.emplace_back(std::nullopt);
      } else if (item.is_string()) {
        const auto parsed = parse_fam_trick_category(item.as_string());
        DG_CHECK(parsed.has_value());
        items.emplace_back(parsed);
      } else {
        DG_CHECK(false);
      }
    }
    const FamTrickCutIn got = combine_fam_trick_cutin_categories(items);
    const std::string expected_name = string_of(entry, "expected");
    const FamTrickCutIn expected = cutin_of(expected_name);
    DG_CHECK_EQ(std::string(fam_trick_cutin_name(got)), expected_name);
    DG_CHECK(got == expected);
    transcript += "fam.combiner|" + string_of(entry, "id") + "|" +
                  fam_trick_cutin_name(got) + "\n";
  }

  for (const JsonValue& entry : array_of(root, "fam_compare")) {
    const std::string kind = string_of(entry, "kind");
    const std::int64_t lhs = int64_of(entry, "lhs");
    const std::int64_t rhs = int64_of(entry, "rhs");
    const CompareOp op = compare_op_of(entry);
    bool got = false;
    if (kind == "int32") {
      DG_CHECK(lhs >= -2147483648LL && lhs <= 2147483647LL);
      DG_CHECK(rhs >= -2147483648LL && rhs <= 2147483647LL);
      got = fam_compare_int32(static_cast<std::int32_t>(lhs), op,
                              static_cast<std::int32_t>(rhs));
    } else if (kind == "int64") {
      got = fam_compare_int64(lhs, op, rhs);
    } else {
      DG_CHECK(false);
    }
    DG_CHECK_EQ(got, bool_of(entry, "expected"));
    transcript += "fam.compare|" + string_of(entry, "id") + "|" +
                  (got ? "1" : "0") + "\n";
  }

  for (const JsonValue& entry : array_of(root, "fam_cutin_condition")) {
    const FamTrickCutIn computed = cutin_of(string_of(entry, "computed"));
    const FamTrickCutIn value = cutin_of(string_of(entry, "value"));
    const CompareOp op = compare_op_of(entry);
    const bool got = eval_fam_trick_cutin_condition(computed, op, value);
    DG_CHECK_EQ(got, bool_of(entry, "expected"));
    transcript += "fam.cutin_condition|" +
                  std::string(fam_trick_cutin_name(computed)) + "|" +
                  compare_op_name(op) + "|" + fam_trick_cutin_name(value) + "|" +
                  (got ? "1" : "0") + "\n";
  }

  for (const JsonValue& entry : array_of(root, "fam_entry_default")) {
    const FamTrickCutIn computed = cutin_of(string_of(entry, "computed"));
    const FamTrickCutInCondition condition;  // ctor defaults: Equal None
    const bool got = eval_fam_trick_cutin_condition(computed, condition);
    DG_CHECK_EQ(got, bool_of(entry, "expected"));
    transcript += "fam.entry_default|" +
                  std::string(fam_trick_cutin_name(computed)) + "|" +
                  (got ? "1" : "0") + "\n";
  }

  for (const JsonValue& entry : array_of(root, "fam_table_condition")) {
    const int level = int_of(entry, "level");
    const int value = int_of(entry, "value");
    const CompareOp op = compare_op_of(entry);
    const bool got = eval_fam_table_level_condition(level, op, value);
    DG_CHECK_EQ(got, bool_of(entry, "expected"));
    transcript += "fam.table_condition|" + std::to_string(level) + "|" +
                  compare_op_name(op) + "|" + std::to_string(value) + "|" +
                  (got ? "1" : "0") + "\n";
  }

  for (const JsonValue& entry : array_of(root, "fam_table_default")) {
    const int level = int_of(entry, "level");
    const FamTableLevelCondition condition;  // Equal, value 4
    const bool got = eval_fam_table_level_condition(level, condition);
    DG_CHECK_EQ(got, bool_of(entry, "expected"));
    transcript += "fam.table_default|" + std::to_string(level) + "|" +
                  (got ? "1" : "0") + "\n";
  }

  for (const JsonValue& entry : array_of(root, "fam_sound")) {
    const FamTrickCutIn cutin = cutin_of(string_of(entry, "cutin"));
    const int level = int_of(entry, "level");
    const std::string got(select_fam_trick_cutin_sound(
        cutin, level, "FemmeTrick_Bottle", "FemmeTrick_Rule",
        "FemmeTrick_Card", "FemmeTrick_Combo2", "FemmeTrick_Combo1"));
    const std::string expected = string_of(entry, "expected");
    DG_CHECK_EQ(got, expected);
    transcript += "fam.sound|" + std::string(fam_trick_cutin_name(cutin)) + "|" +
                  std::to_string(level) + "|" + got + "\n";
  }
}

void eval_scoring_vectors(std::string& transcript) {
  const JsonValue& root = vectors();
  const ScoringCatalog& catalog = default_catalog();

  for (const JsonValue& entry : array_of(root, "scoring_xp")) {
    const Difficulty difficulty = difficulty_of(string_of(entry, "difficulty"));
    const int max_level = int_of(entry, "max_level");
    const std::vector<int> got =
        native_cumulative_xp_table(catalog, difficulty, max_level);
    const std::vector<int> expected = expected_ints(entry, "expected");
    DG_CHECK_EQ(got.size(), expected.size());
    DG_CHECK(got == expected);
    transcript += "scoring.xp|" + string_of(entry, "id") + "|" +
                  join_ints(got) + "\n";
  }

  for (const JsonValue& entry : array_of(root, "scoring_override")) {
    const Difficulty difficulty = difficulty_of(string_of(entry, "difficulty"));
    const int override_value = int_of(entry, "override");
    const std::vector<int> got =
        resolve_cumulative_xp_table(difficulty, override_value);
    const std::vector<int> expected = expected_ints(entry, "expected");
    DG_CHECK_EQ(got.size(), expected.size());
    DG_CHECK(got == expected);
    transcript += "scoring.override|" + string_of(entry, "id") + "|" +
                  join_ints(got) + "\n";
  }

  for (const JsonValue& entry : array_of(root, "scoring_max_level")) {
    const int row_count = int_of(entry, "row_count");
    const int override_value = int_of(entry, "override");
    const int expected = int_of(entry, "expected");
    const int got = native_max_player_level(row_count, override_value);
    DG_CHECK_EQ(got, expected);
    transcript += "scoring.max_level|" + std::to_string(row_count) + "|" +
                  std::to_string(override_value) + "|" + std::to_string(got) +
                  "\n";
  }

  for (const JsonValue& entry : array_of(root, "scoring_xp_synthetic")) {
    ScoringCatalog custom = catalog;
    custom.level_table.clear();
    for (const JsonValue& row_value : array_of(entry, "rows")) {
      PlayerLevelRow row;
      row.level = int_of(row_value, "level");
      row.xp_to_this_level = int_of(row_value, "xp");
      row.xp_to_this_level_hard = int_of(row_value, "hard");
      custom.level_table.push_back(row);
    }
    const Difficulty difficulty = difficulty_of(string_of(entry, "difficulty"));
    const int max_level = int_of(entry, "max_level");
    const std::vector<int> got =
        native_cumulative_xp_table(custom, difficulty, max_level);
    const std::vector<int> expected = expected_ints(entry, "expected");
    DG_CHECK_EQ(got.size(), expected.size());
    DG_CHECK(got == expected);
    transcript += "scoring.xp_synthetic|" + string_of(entry, "id") + "|" +
                  join_ints(got) + "\n";
  }
}

void eval_contract_vectors(std::string& transcript) {
  const JsonValue& root = vectors();
  const JsonValue& section = *root.find("rule_contract");
  DG_CHECK(section.is_object());

  const std::string json = rule_contracts_json();
  DG_CHECK(json.rfind("{\"schema\":\"dgps4.rule-contracts.v1\",\"rules\":[", 0) ==
           0);
  DG_CHECK_EQ(string_of(section, "schema"), std::string("dgps4.rule-contracts.v1"));

  // Canonical compact JSON must parse with the repo JSON reader.
  JsonValue parsed;
  JsonParseError parse_error;
  DG_CHECK(parse_json(json, parsed, &parse_error));
  DG_CHECK(parsed.is_object());
  const JsonValue* rules = parsed.find("rules");
  DG_CHECK(rules != nullptr && rules->is_array());
  const std::size_t expected_count =
      static_cast<std::size_t>(int_of(section, "count"));
  DG_CHECK_EQ(rule_contracts().size(), expected_count);
  if (rules != nullptr && rules->is_array()) {
    DG_CHECK_EQ(rules->as_array().size(), expected_count);
  }

  const std::vector<int> expected_counts = expected_ints(section, "status_counts");
  const std::vector<std::size_t> counts = rule_contract_status_counts();
  DG_CHECK_EQ(counts.size(), expected_counts.size());
  for (std::size_t i = 0;
       i < counts.size() && i < expected_counts.size(); ++i) {
    DG_CHECK_EQ(counts[i], static_cast<std::size_t>(expected_counts[i]));
  }

  const JsonValue* required = section.find("required_statuses");
  DG_CHECK(required != nullptr && required->is_object());
  if (required != nullptr && required->is_object()) {
    for (const auto& pair : required->as_object()) {
      const RuleContract* contract = find_rule_contract(pair.first);
      DG_CHECK(contract != nullptr);
      if (contract != nullptr) {
        DG_CHECK_EQ(std::string(rule_status_name(contract->status)),
                    pair.second.as_string());
      }
    }
  }

  for (const RuleContract& contract : rule_contracts()) {
    DG_CHECK(!contract.id.empty());
    DG_CHECK(contract.module == "search" || contract.module == "scoring" ||
             contract.module == "fam");
    DG_CHECK(!contract.evidence.empty());
    if (contract.status == RuleStatus::NativeResolved ||
        contract.status == RuleStatus::DataResolved) {
      DG_CHECK(contract.remaining_unknown.empty());
    } else {
      DG_CHECK(!contract.remaining_unknown.empty());
    }
  }

  const std::string got_hash = hex64(fnv1a64(json));
  const std::string expected_hash = string_of(section, "json_fnv1a64");
  DG_CHECK_EQ(got_hash, expected_hash);
  std::printf("[ VECTORS ] rule_contracts_json bytes=%llu fnv1a64=%s\n",
              static_cast<unsigned long long>(json.size()), got_hash.c_str());
  transcript += "rule_contract|" + got_hash + "\n";
}

DG_TEST(p72_fam_rule_vectors) {
  std::string transcript;
  eval_fam_vectors(transcript);
  DG_CHECK(!transcript.empty());
}

DG_TEST(p72_scoring_rule_vectors) {
  std::string transcript;
  eval_scoring_vectors(transcript);
  DG_CHECK(!transcript.empty());
}

DG_TEST(p72_rule_contract_vectors) {
  std::string transcript;
  eval_contract_vectors(transcript);
  DG_CHECK(!transcript.empty());
}

DG_TEST(p72_canonical_transcript_fnv1a64) {
  std::string transcript;
  eval_fam_vectors(transcript);
  eval_scoring_vectors(transcript);
  eval_contract_vectors(transcript);
  const std::string got = hex64(fnv1a64(transcript));
  const std::string expected = string_of(vectors(), "transcript_fnv1a64");
  DG_CHECK_EQ(got, expected);
  DG_CHECK(parse_hex64(got) != 0);
  std::printf("[ VECTORS ] canonical transcript lines=%llu fnv1a64=%s\n",
              static_cast<unsigned long long>(
                  static_cast<std::size_t>(
                      std::count(transcript.begin(), transcript.end(), '\n'))),
              got.c_str());
}

}  // namespace

int main() { return run_gameplay_test_suite("dg_gameplay_vectors"); }
