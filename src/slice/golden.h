// Golden hash manifest helpers for the r01 vertical slice.
#pragma once

#include <cstddef>
#include <string>
#include <vector>

#include "slice/vertical_slice.h"

namespace dg::slice {

struct GoldenVerifyResult {
  bool ok = false;
  std::size_t checked = 0;
  std::vector<std::string> mismatches;
  std::string error;
};

// Loads a key=value golden manifest (lines starting with '#' and blank lines
// are ignored) and compares every required key with the hashes/counts in
// `result`. Missing required keys or an unreadable file set `error`.
GoldenVerifyResult verify_against_golden(const SliceResult& result,
                                         const std::string& golden_path);

// Writes the canonical golden manifest for `result` (software backend run).
bool write_golden_manifest(const SliceResult& result, const std::string& golden_path,
                           std::string* error);

}  // namespace dg::slice
