// p16 agent-5 independent scoring conformance harness (verification-only).
//
// This program does NOT contain any scoring logic.  It is a thin, strict JSONL
// adapter that reads the committed p07 vector corpus (analysis/gameplay/
// scoring_vectors.json) plus optional supplemental vectors, feeds every
// vector's `runner` + `inputs` through the public C++ vector adapter
// (gameplay/scoring_vector_runner.h) and prints one JSON object per vector on
// stdout:
//
//   {"id":"<vector id>","runner":"<runner>","output":<actual JSON>}
//   {"id":"<vector id>","runner":"<runner>","error":"<reason>"}
//
// The differential comparison against `expected` is performed independently by
// tools/gameplay/p16_agent5_scoring_conformance.py so the C++ comparison in
// test_scoring_recovered_vectors.cpp is cross-checked by a separate toolchain.
//
// Usage:
//   dg_p16_agent5_scoring_conformance --vectors <scoring_vectors.json>
//       [--extra-vectors <p16_agent5_extra_vectors.json>]
#include <cstdio>
#include <string>
#include <vector>

#include "gameplay/data/json.h"
#include "gameplay/scoring_vector_runner.h"

namespace {

using dg::gameplay::data::JsonValue;
using dg::gameplay::scoring::recovered::json_to_string;
using dg::gameplay::scoring::recovered::run_scoring_vector;

bool load_json_file(const std::string& path, JsonValue* out, std::string* error) {
  std::string text;
  if (!dg::gameplay::data::read_text_file(path, text, error)) {
    return false;
  }
  dg::gameplay::data::JsonParseError perr;
  if (!dg::gameplay::data::parse_json(text, *out, &perr)) {
    *error = "parse error at offset " + std::to_string(perr.offset) + ": " + perr.message;
    return false;
  }
  return true;
}

std::size_t emit_vectors(const JsonValue& root, bool* had_error) {
  const JsonValue* vectors = root.find("vectors");
  if (vectors == nullptr || !vectors->is_array()) {
    std::fprintf(stderr, "vectors array missing\n");
    *had_error = true;
    return 0;
  }
  std::size_t emitted = 0;
  for (const auto& vec : vectors->as_array()) {
    JsonValue record = JsonValue::make_object();
    const JsonValue* idv = vec.find("id");
    const JsonValue* runnerv = vec.find("runner");
    const JsonValue* inputs = vec.find("inputs");
    const std::string id = idv != nullptr && idv->is_string() ? idv->as_string() : "<no-id>";
    const std::string runner =
        runnerv != nullptr && runnerv->is_string() ? runnerv->as_string() : "<no-runner>";
    record.as_object()["id"] = JsonValue::make_string(id);
    record.as_object()["runner"] = JsonValue::make_string(runner);
    if (runnerv == nullptr || !runnerv->is_string() || inputs == nullptr || !inputs->is_object()) {
      record.as_object()["error"] = JsonValue::make_string("malformed vector (runner/inputs)");
    } else {
      JsonValue actual;
      std::string run_error;
      if (!run_scoring_vector(runner, *inputs, actual, &run_error)) {
        record.as_object()["error"] = JsonValue::make_string(run_error);
      } else {
        record.as_object()["output"] = actual;
      }
    }
    std::string line = json_to_string(record);
    std::fputs(line.c_str(), stdout);
    std::fputc('\n', stdout);
    ++emitted;
  }
  return emitted;
}

}  // namespace

int main(int argc, char** argv) {
  std::string vectors_path;
  std::string extra_path;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--vectors" && i + 1 < argc) {
      vectors_path = argv[++i];
    } else if (arg == "--extra-vectors" && i + 1 < argc) {
      extra_path = argv[++i];
    } else {
      std::fprintf(stderr, "unknown or incomplete argument: %s\n", arg.c_str());
      return 2;
    }
  }
  if (vectors_path.empty()) {
    std::fprintf(stderr, "usage: %s --vectors <scoring_vectors.json> [--extra-vectors <file>]\n",
                 argv[0]);
    return 2;
  }
  bool had_error = false;
  JsonValue root;
  std::string error;
  if (!load_json_file(vectors_path, &root, &error)) {
    std::fprintf(stderr, "cannot load %s: %s\n", vectors_path.c_str(), error.c_str());
    return 2;
  }
  std::size_t emitted = emit_vectors(root, &had_error);
  if (!extra_path.empty()) {
    JsonValue extra_root;
    if (!load_json_file(extra_path, &extra_root, &error)) {
      std::fprintf(stderr, "cannot load %s: %s\n", extra_path.c_str(), error.c_str());
      return 2;
    }
    emitted += emit_vectors(extra_root, &had_error);
  }
  std::fflush(stdout);
  if (had_error) return 1;
  if (emitted == 0) {
    std::fprintf(stderr, "no vectors emitted\n");
    return 1;
  }
  return 0;
}
