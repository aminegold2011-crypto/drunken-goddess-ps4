// Minimal dependency-free unit test harness for the input library.
#pragma once

#include <cmath>
#include <cstdio>
#include <sstream>
#include <string>
#include <vector>

namespace dgtest {

struct TestCase {
  const char* suite;
  const char* name;
  void (*fn)();
};

inline std::vector<TestCase>& registry() {
  static std::vector<TestCase> cases;
  return cases;
}

inline int& failure_count() {
  static int count = 0;
  return count;
}

inline int& check_count() {
  static int count = 0;
  return count;
}

struct Registrar {
  Registrar(const char* suite, const char* name, void (*fn)()) {
    registry().push_back(TestCase{suite, name, fn});
  }
};

inline void report_failure(const char* file, int line, const std::string& message) {
  ++failure_count();
  std::printf("    FAIL %s:%d: %s\n", file, line, message.c_str());
}

inline std::string to_string_repr(const std::string& value) { return value; }
inline std::string to_string_repr(const char* value) { return value ? value : "(null)"; }
inline std::string to_string_repr(bool value) { return value ? "true" : "false"; }
inline std::string to_string_repr(float value) {
  std::ostringstream out;
  out << value;
  return out.str();
}
template <typename T>
std::string to_string_repr(const T& value) {
  std::ostringstream out;
  out << value;
  return out.str();
}

inline int run_all(const char* filter) {
  int tests_run = 0;
  int tests_failed = 0;
  for (const TestCase& tc : registry()) {
    const std::string full = std::string(tc.suite) + "." + tc.name;
    if (filter != nullptr && *filter != '\0' && full.find(filter) == std::string::npos) {
      continue;
    }
    ++tests_run;
    const int before = failure_count();
    std::printf("[ RUN  ] %s\n", full.c_str());
    tc.fn();
    const bool failed = failure_count() != before;
    if (failed) {
      ++tests_failed;
    }
    std::printf("[ %s ] %s\n", failed ? "FAIL" : " OK ", full.c_str());
  }
  std::printf("tests=%d failed=%d checks=%d assertion_failures=%d\n", tests_run,
              tests_failed, check_count(), failure_count());
  return (tests_run > 0 && tests_failed == 0) ? 0 : 1;
}

}  // namespace dgtest

#define TEST(suite, name)                                                      \
  static void suite##_##name();                                                \
  static ::dgtest::Registrar reg_##suite##_##name(#suite, #name,               \
                                                  &suite##_##name);            \
  static void suite##_##name()

#define CHECK(cond)                                                            \
  do {                                                                         \
    ++::dgtest::check_count();                                                 \
    if (!(cond)) {                                                             \
      ::dgtest::report_failure(__FILE__, __LINE__, "CHECK(" #cond ")");        \
    }                                                                          \
  } while (0)

#define CHECK_EQ(actual, expected)                                             \
  do {                                                                         \
    ++::dgtest::check_count();                                                 \
    const auto& _actual = (actual);                                            \
    const auto& _expected = (expected);                                        \
    if (!(_actual == _expected)) {                                             \
      ::dgtest::report_failure(                                                \
          __FILE__, __LINE__,                                                  \
          std::string("CHECK_EQ(" #actual ", " #expected "): got ") +          \
              ::dgtest::to_string_repr(_actual) + ", expected " +              \
              ::dgtest::to_string_repr(_expected));                            \
    }                                                                          \
  } while (0)

#define CHECK_STREQ(actual, expected)                                          \
  do {                                                                         \
    ++::dgtest::check_count();                                                 \
    const std::string _actual((actual) ? (actual) : "");                       \
    const std::string _expected((expected) ? (expected) : "");                 \
    if (_actual != _expected) {                                                \
      ::dgtest::report_failure(                                                \
          __FILE__, __LINE__,                                                  \
          std::string("CHECK_STREQ(" #actual ", " #expected "): got \"") +     \
              _actual + "\", expected \"" + _expected + "\"");                 \
    }                                                                          \
  } while (0)

#define CHECK_NEAR(actual, expected, eps)                                      \
  do {                                                                         \
    ++::dgtest::check_count();                                                 \
    const double _actual = static_cast<double>(actual);                        \
    const double _expected = static_cast<double>(expected);                    \
    if (!(std::fabs(_actual - _expected) <= (eps))) {                          \
      ::dgtest::report_failure(                                                \
          __FILE__, __LINE__,                                                  \
          std::string("CHECK_NEAR(" #actual ", " #expected "): got ") +        \
              ::dgtest::to_string_repr(_actual) + ", expected " +              \
              ::dgtest::to_string_repr(_expected));                            \
    }                                                                          \
  } while (0)
