#pragma once

#include <chrono>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

namespace dg::test {

struct CheckContext {
  std::string failures;
  void fail(const char* file, int line, const std::string& message);
};

struct TestCase {
  std::string name;
  void (*fn)(CheckContext&);
};

std::vector<TestCase>& registry();

struct Registrar {
  Registrar(const char* name, void (*fn)(CheckContext&));
};

// Returns 0 if all selected tests passed, 1 if any failed, 2 if the filter
// matched no tests.
int run_all(const std::string& filter);

inline std::string to_display(const std::string& value) {
  return "\"" + value + "\"";
}
inline std::string to_display(std::string_view value) {
  return "\"" + std::string(value) + "\"";
}
inline std::string to_display(const char* value) {
  return value != nullptr ? "\"" + std::string(value) + "\"" : "(null)";
}
inline std::string to_display(bool value) {
  return value ? "true" : "false";
}
template <typename Clock, typename Duration>
std::string to_display(const std::chrono::time_point<Clock, Duration>& value) {
  return "time_point(" + std::to_string(value.time_since_epoch().count()) + ")";
}
template <typename T>
std::string to_display(const T& value) {
  std::ostringstream out;
  out << value;
  return out.str();
}

template <typename A, typename B>
void check_eq(CheckContext& ctx, const char* file, int line, const char* expr_a,
              const char* expr_b, const A& actual, const B& expected) {
  if (!(actual == expected)) {
    std::ostringstream message;
    message << "CHECK_EQ(" << expr_a << ", " << expr_b << ") failed: " << to_display(actual)
            << " != " << to_display(expected);
    ctx.fail(file, line, message.str());
  }
}

template <typename A, typename B>
void check_ne(CheckContext& ctx, const char* file, int line, const char* expr_a,
              const char* expr_b, const A& actual, const B& expected) {
  if (!(actual != expected)) {
    std::ostringstream message;
    message << "CHECK_NE(" << expr_a << ", " << expr_b << ") failed: both are "
            << to_display(actual);
    ctx.fail(file, line, message.str());
  }
}

}  // namespace dg::test

#define DG_TEST_CONCAT_INNER(a, b) a##b
#define DG_TEST_CONCAT(a, b) DG_TEST_CONCAT_INNER(a, b)

#define TEST_CASE(name)                                                           \
  static void DG_TEST_CONCAT(dg_test_fn_, __LINE__)(::dg::test::CheckContext&);   \
  [[maybe_unused]] static const ::dg::test::Registrar                             \
      DG_TEST_CONCAT(dg_test_reg_, __LINE__)(name,                                \
                                             &DG_TEST_CONCAT(dg_test_fn_, __LINE__)); \
  static void DG_TEST_CONCAT(dg_test_fn_, __LINE__)(::dg::test::CheckContext& dg_ctx)

#define CHECK(condition)                                                          \
  do {                                                                            \
    if (!(condition)) {                                                           \
      dg_ctx.fail(__FILE__, __LINE__, std::string("CHECK failed: ") + #condition); \
    }                                                                             \
  } while (false)

#define CHECK_EQ(actual, expected)                                                \
  ::dg::test::check_eq(dg_ctx, __FILE__, __LINE__, #actual, #expected, (actual),  \
                       (expected))

#define CHECK_NE(actual, expected)                                                \
  ::dg::test::check_ne(dg_ctx, __FILE__, __LINE__, #actual, #expected, (actual),  \
                       (expected))

#define REQUIRE(condition)                                                        \
  do {                                                                            \
    if (!(condition)) {                                                           \
      dg_ctx.fail(__FILE__, __LINE__, std::string("REQUIRE failed: ") + #condition); \
      return;                                                                     \
    }                                                                             \
  } while (false)
