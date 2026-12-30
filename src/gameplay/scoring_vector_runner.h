// Vector adapter for the 414 committed p07 scoring vectors
// (analysis/gameplay/scoring_vectors.json).  Mirrors tools/gameplay/p07_vectors.py
// runner semantics on top of the recovered C++ scoring runtime, so an
// independent differential harness (agent-5) can run every vector through the
// same JSON interface.
#pragma once

#include "gameplay/data/json.h"

#include <string>

namespace dg::gameplay::scoring::recovered {

// Execute one vector runner.  Returns false and fills *error on malformed
// input or unknown runner.  `out` receives a JsonValue matching the vector
// contract (semantic JSON equality with the committed expected value).
bool run_scoring_vector(const std::string& runner, const data::JsonValue& inputs,
                        data::JsonValue& out, std::string* error = nullptr);

// Parse `inputs_json` as the vector inputs object and return canonical JSON.
// Returns an empty string and fills *error on failure.
std::string run_scoring_vector_json(const std::string& runner,
                                    const std::string& inputs_json,
                                    std::string* error = nullptr);

// Deterministic JSON serialization of a JsonValue (ASCII-safe strings, UTF-8
// passthrough, %.17g numbers).  Used by the CLI/test harness and agent-5.
std::string json_to_string(const data::JsonValue& value);

}  // namespace dg::gameplay::scoring::recovered
