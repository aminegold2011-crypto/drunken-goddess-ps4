#pragma once

#include <functional>
#include <string_view>

namespace dg::core {

struct SelfTestResult {
  int passed = 0;
  int failed = 0;

  int total() const noexcept { return passed + failed; }
  bool ok() const noexcept { return failed == 0 && total() > 0; }
};

// Optional observer: (check name, passed, failure detail or empty).
using SelfTestReporter =
    std::function<void(std::string_view name, bool passed, std::string_view detail)>;

// Dependency-free smoke checks used by `drunken_goddess --self-test`.
SelfTestResult run_self_tests(const SelfTestReporter& reporter = {});

}  // namespace dg::core
