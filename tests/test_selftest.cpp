#include <string>
#include <string_view>
#include <vector>

#include "core/selftest.h"
#include "test_framework.h"

using namespace dg::core;

TEST_CASE("selftest.builtin_checks_pass") {
  struct Entry {
    std::string name;
    bool passed = false;
    std::string detail;
  };
  std::vector<Entry> entries;
  const SelfTestResult result = run_self_tests(
      [&entries](std::string_view name, bool passed, std::string_view detail) {
        entries.push_back(Entry{std::string(name), passed, std::string(detail)});
      });

  CHECK(result.failed == 0);
  CHECK(result.passed >= 6);
  CHECK(result.ok());
  CHECK_EQ(static_cast<int>(entries.size()), result.total());

  for (const Entry& entry : entries) {
    if (!entry.passed) {
      dg_ctx.fail(__FILE__, __LINE__,
                  "self-test check failed: " + entry.name + " (" + entry.detail + ")");
    }
    CHECK(!entry.name.empty());
  }

  const SelfTestResult silent = run_self_tests();
  CHECK(silent.ok());
  CHECK_EQ(silent.total(), result.total());
  CHECK_EQ(silent.passed, result.passed);
  CHECK_EQ(silent.failed, result.failed);
}
