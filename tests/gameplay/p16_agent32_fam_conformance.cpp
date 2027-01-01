// p16 agent-32 real-exe FAM conformance harness (FDA-independent).
//
// Loads the 867 vectors in analysis/gameplay/p16_agent32_fam_exe_vectors.json
// emitted from the original shipping executable by
// tools/rev/p16_agent32_fam_exe_probe.py (Unicorn full-body emulation of the
// pinned native functions) and compares every value against the public
// dg_fam_runtime C++ implementation (src/gameplay/fam_skill_runtime.cpp):
//
//   * GetCurrentFamAlcoholMax  0x144df0df0 (238 vectors)
//   * CostScaler               0x144decd20 (234 vectors)
//   * WeightScaling            0x144ded240 (150 vectors, bit-exact float32)
//   * CompareOp64              0x144d61630 (104 vectors)
//   * CompareOp32              0x14448d300 (104 vectors)
//   * CombineCutinCategories   0x144dce340 ( 37 vectors)
//
// Native ABI adaptations used by this thin harness:
//   * alcohol_max: the Python probe exercises the native early-out through its
//     four helper stubs.  Native returns 12 (no round lookup recorded) when
//     the subsystem (0x144df17e0) or skill context (0x144e0a880) is null; the
//     C++ API takes std::optional<int> round_fam_alcohol_max and maps nullopt
//     to that same fallback-12 path.  Otherwise the int32 base is passed
//     directly and the multiplier is reconstructed bit-exactly from
//     mult_bits (float32 register value).
//   * cost_scaler: native b/c are float32 XMM registers.  The C++ API widens
//     them to double and rounds them back to float32 in its prologue, so the
//     harness reconstructs the exact float32 values from b_bits/c_bits and
//     passes them as double.
//   * compare_op32: the C++ runtime exposes the shared comparator as 64-bit
//     (fam_compare_op); int32 operands are sign-extended, which preserves the
//     native signed 32-bit comparison result for all int32 inputs.
//
// Usage: dg_p16_agent32_fam_conformance [vectors.json]
// Exits 0 only when every group count and every vector matches.
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "gameplay/fam_skill_runtime.h"
#include "text/json_lite.h"

#ifndef DG_P16_AGENT32_FAM_VECTORS_PATH
#define DG_P16_AGENT32_FAM_VECTORS_PATH \
  "analysis/gameplay/p16_agent32_fam_exe_vectors.json"
#endif

namespace {

using dg::text::JsonValue;

struct GroupStats {
  std::string name;
  std::size_t expected = 0;
  std::size_t total = 0;
  std::size_t passed = 0;
};

[[noreturn]] void bad_vectors(const std::string& message) {
  throw std::runtime_error("p16 agent-32 fam vectors: " + message);
}

const JsonValue& member(const JsonValue& object, const char* key) {
  if (!object.is_object()) {
    bad_vectors(std::string("expected object while reading '") + key + "'");
  }
  const JsonValue* value = object.find(key);
  if (value == nullptr) {
    bad_vectors(std::string("missing key '") + key + "'");
  }
  return *value;
}

std::string jstr(const JsonValue& value) {
  if (!value.is_string()) {
    bad_vectors("expected string");
  }
  return value.string_value;
}

bool jbool(const JsonValue& value) {
  if (!value.is_bool()) {
    bad_vectors("expected bool");
  }
  return value.bool_value;
}

double jnum(const JsonValue& value) {
  if (!value.is_number()) {
    bad_vectors("expected number");
  }
  return value.number_value;
}

std::int64_t jint64(const JsonValue& value) {
  const double n = jnum(value);
  if (std::floor(n) != n || n < -9007199254740992.0 ||
      n > 9007199254740992.0) {
    bad_vectors("expected exact integer number");
  }
  return static_cast<std::int64_t>(n);
}

int jint(const JsonValue& value) {
  const std::int64_t n = jint64(value);
  if (n < std::numeric_limits<int>::min() ||
      n > std::numeric_limits<int>::max()) {
    bad_vectors("expected 32-bit integer");
  }
  return static_cast<int>(n);
}

int jint_or(const JsonValue& object, const char* key, int fallback) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  return jint(*value);
}

bool jbool_or(const JsonValue& object, const char* key, bool fallback) {
  const JsonValue* value = object.find(key);
  if (value == nullptr || value->is_null()) {
    return fallback;
  }
  return jbool(*value);
}

std::uint32_t parse_hex_bits(const JsonValue& value) {
  const std::string text = jstr(value);
  if (text.empty() || text.size() > 8) {
    bad_vectors("expected 32-bit hex string, got '" + text + "'");
  }
  std::size_t consumed = 0;
  const unsigned long parsed = std::stoul(text, &consumed, 16);
  if (consumed != text.size() || parsed > 0xFFFFFFFFul) {
    bad_vectors("invalid 32-bit hex string '" + text + "'");
  }
  return static_cast<std::uint32_t>(parsed);
}

float float_from_bits(std::uint32_t bits) {
  float out = 0.0f;
  std::memcpy(&out, &bits, sizeof(out));
  return out;
}

std::uint32_t float_bits(float value) {
  std::uint32_t bits = 0;
  std::memcpy(&bits, &value, sizeof(bits));
  return bits;
}

std::int64_t parse_i64_string(const JsonValue& value) {
  const std::string text = jstr(value);
  if (text.empty()) {
    bad_vectors("empty 64-bit integer string");
  }
  std::size_t consumed = 0;
  std::int64_t parsed = 0;
  try {
    parsed = std::stoll(text, &consumed, 10);
  } catch (const std::exception&) {
    bad_vectors("invalid 64-bit integer string '" + text + "'");
  }
  if (consumed != text.size()) {
    bad_vectors("invalid 64-bit integer string '" + text + "'");
  }
  return parsed;
}

std::string hex32(std::uint32_t value) {
  std::ostringstream out;
  out << std::hex << value;
  return out.str();
}

struct Failure {
  std::string group;
  std::size_t index = 0;
  std::string detail;
};

void record(GroupStats& stats, std::size_t index, bool ok,
            const std::string& detail, std::vector<Failure>& failures) {
  ++stats.total;
  if (ok) {
    ++stats.passed;
    return;
  }
  if (failures.size() < 50) {
    failures.push_back(Failure{stats.name, index, detail});
  }
}

const std::vector<JsonValue>& group_array(const JsonValue& vectors,
                                          const char* name) {
  const JsonValue& value = member(vectors, name);
  if (!value.is_array()) {
    bad_vectors(std::string("group '") + name + "' is not an array");
  }
  return value.array_items;
}

}  // namespace

int main(int argc, char** argv) {
  const std::string path =
      argc > 1 ? std::string(argv[1]) : std::string(DG_P16_AGENT32_FAM_VECTORS_PATH);
  std::ifstream input(path, std::ios::binary);
  if (!input.good()) {
    std::cerr << "error: cannot open " << path << '\n';
    return 2;
  }
  std::ostringstream buffer;
  buffer << input.rdbuf();

  JsonValue doc;
  try {
    doc = dg::text::parse_json(buffer.str(), path);
  } catch (const std::exception& exc) {
    std::cerr << "error: JSON parse failed: " << exc.what() << '\n';
    return 2;
  }

  try {
    if (jstr(member(doc, "schema")) !=
        "dgps4.p16-agent32-fam-exe-vectors.v1") {
      bad_vectors("unexpected schema");
    }
    if (jint(member(doc, "total")) != 867) {
      bad_vectors("unexpected total vector count");
    }
    const JsonValue& vectors = member(doc, "vectors");
    const JsonValue& counts = member(doc, "counts");

    std::vector<GroupStats> order;
    auto add_group = [&](const char* name, std::size_t expected) {
      order.push_back(GroupStats{name, expected, 0, 0});
    };
    add_group("alcohol_max", 238);
    add_group("cost_scaler", 234);
    add_group("weight_scaling", 150);
    add_group("compare_op64", 104);
    add_group("compare_op32", 104);
    add_group("combine_categories", 37);
    std::size_t total = 0;
    for (const GroupStats& group : order) {
      const std::size_t actual = group_array(vectors, group.name.c_str()).size();
      if (jint(member(counts, group.name.c_str())) !=
          static_cast<int>(group.expected)) {
        bad_vectors("counts mismatch for " + group.name);
      }
      if (actual != group.expected) {
        bad_vectors("vector count mismatch for " + group.name);
      }
      total += actual;
    }
    if (total != 867) {
      bad_vectors("sum of group counts != 867");
    }

    std::vector<Failure> failures;
    std::vector<GroupStats>& stats = order;

    // --- alcohol_max: 0x144df0df0 -------------------------------------
    {
      GroupStats& g = stats[0];
      const auto& list = group_array(vectors, "alcohol_max");
      for (std::size_t i = 0; i < list.size(); ++i) {
        const JsonValue& v = list[i];
        const bool subsystem = jbool_or(v, "subsystem", true);
        const bool skill_context = jbool_or(v, "skill_context", true);
        const int round_index = jint_or(v, "round_index", 0);
        const int base = jint(member(v, "base"));
        const std::uint32_t mult_bits = parse_hex_bits(member(v, "mult_bits"));
        const float mult = float_from_bits(mult_bits);
        const JsonValue* lookup_value = v.find("expected_lookup_round_index");
        if (lookup_value == nullptr) {
          bad_vectors("missing expected_lookup_round_index");
        }
        bool lookup_ok = false;
        if (!subsystem || !skill_context) {
          lookup_ok = lookup_value->is_null();
        } else {
          lookup_ok = !lookup_value->is_null() &&
                      jint(*lookup_value) == round_index + 1;
        }
        const std::optional<int> round_fam_alcohol_max =
            (subsystem && skill_context) ? std::optional<int>(base)
                                         : std::nullopt;
        const int actual =
            dg::gameplay::fam::fam_current_alcohol_max(round_fam_alcohol_max,
                                                       mult);
        const int expected = jint(member(v, "expected"));
        const bool ok = lookup_ok && actual == expected;
        std::ostringstream detail;
        detail << "mult_bits=" << hex32(mult_bits)
               << " base=" << base << " expected=" << expected
               << " actual=" << actual
               << " lookup_ok=" << (lookup_ok ? "true" : "false");
        record(g, i, ok, detail.str(), failures);
      }
    }

    // --- cost_scaler: 0x144decd20 -------------------------------------
    {
      GroupStats& g = stats[1];
      const auto& list = group_array(vectors, "cost_scaler");
      for (std::size_t i = 0; i < list.size(); ++i) {
        const JsonValue& v = list[i];
        const std::int64_t value = jint64(member(v, "value"));
        const std::uint32_t b_bits = parse_hex_bits(member(v, "b_bits"));
        const std::uint32_t c_bits = parse_hex_bits(member(v, "c_bits"));
        const float b = float_from_bits(b_bits);
        const float c = float_from_bits(c_bits);
        const int actual = dg::gameplay::fam::fam_cost_scaler(
            value, static_cast<double>(b), static_cast<double>(c));
        const int expected = jint(member(v, "expected"));
        std::ostringstream detail;
        detail << "value=" << value << " b_bits=" << hex32(b_bits)
               << " c_bits=" << hex32(c_bits) << " expected=" << expected
               << " actual=" << actual;
        record(g, i, actual == expected, detail.str(), failures);
      }
    }

    // --- weight_scaling: 0x144ded240 ----------------------------------
    {
      GroupStats& g = stats[2];
      const auto& list = group_array(vectors, "weight_scaling");
      for (std::size_t i = 0; i < list.size(); ++i) {
        const JsonValue& v = list[i];
        const int mode = jint(member(v, "mode"));
        const int alcohol = jint(member(v, "fam_alcohol"));
        const int alcohol_max = jint(member(v, "fam_alcohol_max"));
        const std::uint32_t expected_bits =
            parse_hex_bits(member(v, "expected_bits"));
        const float actual = dg::gameplay::fam::fam_weight_scaling(
            mode, alcohol, alcohol_max);
        const std::uint32_t actual_bits = float_bits(actual);
        std::ostringstream detail;
        detail << "mode=" << mode << " alcohol=" << alcohol
               << " max=" << alcohol_max << " expected_bits="
               << hex32(expected_bits) << " actual_bits="
               << hex32(actual_bits);
        record(g, i, actual_bits == expected_bits, detail.str(), failures);
      }
    }

    // --- compare_op64: 0x144d61630 ------------------------------------
    {
      GroupStats& g = stats[3];
      const auto& list = group_array(vectors, "compare_op64");
      for (std::size_t i = 0; i < list.size(); ++i) {
        const JsonValue& v = list[i];
        const int op = jint(member(v, "op"));
        const std::int64_t lhs = parse_i64_string(member(v, "lhs"));
        const std::int64_t rhs = parse_i64_string(member(v, "rhs"));
        const bool expected = jbool(member(v, "expected"));
        const bool actual =
            dg::gameplay::fam::fam_compare_op(op, lhs, rhs);
        std::ostringstream detail;
        detail << "op=" << op << " lhs=" << lhs << " rhs=" << rhs
               << " expected=" << (expected ? "true" : "false")
               << " actual=" << (actual ? "true" : "false");
        record(g, i, actual == expected, detail.str(), failures);
      }
    }

    // --- compare_op32: 0x14448d300 ------------------------------------
    {
      GroupStats& g = stats[4];
      const auto& list = group_array(vectors, "compare_op32");
      for (std::size_t i = 0; i < list.size(); ++i) {
        const JsonValue& v = list[i];
        const int op = jint(member(v, "op"));
        const int lhs32 = jint(member(v, "lhs"));
        const int rhs32 = jint(member(v, "rhs"));
        const bool expected = jbool(member(v, "expected"));
        const bool actual = dg::gameplay::fam::fam_compare_op(
            op, static_cast<std::int64_t>(lhs32),
            static_cast<std::int64_t>(rhs32));
        std::ostringstream detail;
        detail << "op=" << op << " lhs=" << lhs32 << " rhs=" << rhs32
               << " expected=" << (expected ? "true" : "false")
               << " actual=" << (actual ? "true" : "false");
        record(g, i, actual == expected, detail.str(), failures);
      }
    }

    // --- combine_categories: 0x144dce340 ------------------------------
    {
      GroupStats& g = stats[5];
      const auto& list = group_array(vectors, "combine_categories");
      for (std::size_t i = 0; i < list.size(); ++i) {
        const JsonValue& v = list[i];
        const JsonValue& cats_value = member(v, "categories");
        if (!cats_value.is_array()) {
          bad_vectors("categories is not an array");
        }
        std::vector<std::optional<int>> cats;
        for (const JsonValue& c : cats_value.array_items) {
          if (c.is_null()) {
            cats.push_back(std::nullopt);
          } else {
            cats.push_back(jint(c));
          }
        }
        const int expected = jint(member(v, "expected"));
        const int actual =
            dg::gameplay::fam::combine_cutin_categories(cats);
        std::ostringstream detail;
        detail << "categories_len=" << cats.size() << " expected="
               << expected << " actual=" << actual;
        record(g, i, actual == expected, detail.str(), failures);
      }
    }

    for (const GroupStats& group : stats) {
      std::cout << "  " << group.name << " " << group.passed << "/"
                << group.total << '\n';
    }
    for (const Failure& failure : failures) {
      std::cerr << "FAIL " << failure.group << "[" << failure.index
                << "]: " << failure.detail << '\n';
    }
    std::size_t passed = 0;
    for (const GroupStats& group : stats) {
      passed += group.passed;
    }
    std::cout << "p16_agent32_fam_conformance: total=" << total
              << " passed=" << passed << " failed=" << (total - passed)
              << " groups=" << stats.size() << '\n';
    return passed == total ? 0 : 1;
  } catch (const std::exception& exc) {
    std::cerr << "error: " << exc.what() << '\n';
    return 2;
  }
}
