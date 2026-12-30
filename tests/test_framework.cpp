#include "test_framework.h"

#include <exception>
#include <iostream>

namespace dg::test {

void CheckContext::fail(const char* file, int line, const std::string& message) {
  if (!failures.empty()) {
    failures += '\n';
  }
  failures += std::string(file) + ":" + std::to_string(line) + ": " + message;
}

std::vector<TestCase>& registry() {
  static std::vector<TestCase> cases;
  return cases;
}

Registrar::Registrar(const char* name, void (*fn)(CheckContext&)) {
  registry().push_back(TestCase{name, fn});
}

int run_all(const std::string& filter) {
  int matched = 0;
  int failed = 0;
  for (const TestCase& test_case : registry()) {
    if (!filter.empty() && test_case.name.find(filter) == std::string::npos) {
      continue;
    }
    ++matched;
    std::cout << "[ RUN      ] " << test_case.name << '\n';
    CheckContext ctx;
    try {
      test_case.fn(ctx);
    } catch (const std::exception& error) {
      ctx.fail("<exception>", 0, std::string("uncaught std::exception: ") + error.what());
    } catch (...) {
      ctx.fail("<exception>", 0, "uncaught unknown exception");
    }
    if (ctx.failures.empty()) {
      std::cout << "[       OK ] " << test_case.name << '\n';
    } else {
      ++failed;
      std::cout << "[  FAILED  ] " << test_case.name << '\n' << ctx.failures << '\n';
    }
  }
  if (matched == 0) {
    std::cout << "[  ERROR   ] no tests matched filter '" << filter << "' ("
              << registry().size() << " registered)\n";
    return 2;
  }
  std::cout << "[==========] " << matched << " test(s) run, " << failed << " failed\n";
  return failed == 0 ? 0 : 1;
}

}  // namespace dg::test
