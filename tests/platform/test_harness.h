// Minimal dependency-free test harness for dg::platform host tests.
#pragma once

#include <cmath>
#include <cstdio>
#include <sstream>
#include <string>
#include <type_traits>
#include <utility>

namespace dg::test {

inline int& failureCount() {
  static int count = 0;
  return count;
}

inline int& checkCount() {
  static int count = 0;
  return count;
}

template <typename T, typename = void>
struct HasOstream : std::false_type {};

template <typename T>
struct HasOstream<T, std::void_t<decltype(std::declval<std::ostream&>()
                                          << std::declval<const T&>())>>
    : std::true_type {};

template <typename T>
std::string describe(const T& value) {
  if constexpr (std::is_same_v<T, bool>) {
    return value ? "true" : "false";
  } else if constexpr (HasOstream<T>::value) {
    std::ostringstream stream;
    stream << value;
    return stream.str();
  } else {
    return "<value>";
  }
}

inline void reportCheck(bool ok, const char* expression, const char* file,
                        int line) {
  ++checkCount();
  if (!ok) {
    ++failureCount();
    std::fprintf(stderr, "FAIL %s:%d: %s\n", file, line, expression);
  }
}

template <typename A, typename B>
void reportEqual(const A& actual, const B& expected, const char* exprA,
                 const char* exprB, const char* file, int line) {
  ++checkCount();
  if (!(actual == expected)) {
    ++failureCount();
    std::fprintf(stderr,
                 "FAIL %s:%d: %s == %s\n  actual:   %s\n  expected: %s\n",
                 file, line, exprA, exprB, describe(actual).c_str(),
                 describe(expected).c_str());
  }
}

inline void reportNear(double actual, double expected, double tolerance,
                       const char* expr, const char* file, int line) {
  ++checkCount();
  if (!(std::fabs(actual - expected) <= tolerance)) {
    ++failureCount();
    std::fprintf(stderr,
                 "FAIL %s:%d: %s (actual %.9f, expected %.9f +/- %.9f)\n",
                 file, line, expr, actual, expected, tolerance);
  }
}

inline int finish(const char* suite) {
  if (failureCount() == 0) {
    std::printf("PASS %s (%d checks)\n", suite, checkCount());
    return 0;
  }
  std::fprintf(stderr, "FAILED %s (%d of %d checks failed)\n", suite,
               failureCount(), checkCount());
  return 1;
}

}  // namespace dg::test

#define DG_EXPECT(condition) \
  ::dg::test::reportCheck(static_cast<bool>(condition), #condition, __FILE__, \
                          __LINE__)

#define DG_EXPECT_EQ(actual, expected)                                      \
  ::dg::test::reportEqual((actual), (expected), #actual, #expected, __FILE__, \
                          __LINE__)

#define DG_EXPECT_NEAR(actual, expected, tolerance)                       \
  ::dg::test::reportNear((actual), (expected), (tolerance), #actual,      \
                         __FILE__, __LINE__)
