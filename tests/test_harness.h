// Minimal dependency-free unit test harness for host builds.
#pragma once

#include <cstdio>
#include <sstream>
#include <string>
#include <vector>

namespace dg::test {

using TestFn = void (*)();

struct TestCase {
    std::string name;
    TestFn fn;
};

inline std::vector<TestCase>& registry() {
    static std::vector<TestCase> tests;
    return tests;
}

inline int& failure_count() {
    static int failures = 0;
    return failures;
}

struct Registrar {
    Registrar(const char* test_name, TestFn fn) { registry().push_back(TestCase{test_name, fn}); }
};

inline void report_failure(const char* file, int line, const std::string& message) {
    ++failure_count();
    std::fprintf(stderr, "    FAIL %s:%d: %s\n", file, line, message.c_str());
}

inline std::string to_text(const std::vector<std::string>& values) {
    std::string out = "[";
    for (std::size_t i = 0; i < values.size(); ++i) {
        if (i != 0) {
            out += ", ";
        }
        out += values[i];
    }
    out += "]";
    return out;
}

template <typename T>
std::string to_text(const T& value) {
    std::ostringstream oss;
    oss << value;
    return oss.str();
}

} // namespace dg::test

#define DG_TEST(fn_name)                                                                    \
    static void fn_name();                                                                  \
    static ::dg::test::Registrar dg_test_registrar_##fn_name(#fn_name, &fn_name);           \
    static void fn_name()

#define DG_CHECK(cond)                                                                      \
    do {                                                                                    \
        if (!(cond)) {                                                                      \
            ::dg::test::report_failure(__FILE__, __LINE__, #cond);                          \
        }                                                                                   \
    } while (0)

#define DG_CHECK_EQ(actual, expected)                                                       \
    do {                                                                                    \
        const auto dg_a = (actual);                                                         \
        const auto dg_b = (expected);                                                       \
        if (!(dg_a == dg_b)) {                                                              \
            ::dg::test::report_failure(                                                     \
                __FILE__, __LINE__,                                                         \
                std::string(#actual " == " #expected " (got ") +                            \
                    ::dg::test::to_text(dg_a) + " vs " + ::dg::test::to_text(dg_b) + ")");  \
        }                                                                                   \
    } while (0)

#define DG_CHECK_NEAR(actual, expected, eps)                                                \
    do {                                                                                    \
        const double dg_a = static_cast<double>(actual);                                    \
        const double dg_b = static_cast<double>(expected);                                  \
        const double dg_e = static_cast<double>(eps);                                       \
        const double dg_diff = dg_a > dg_b ? dg_a - dg_b : dg_b - dg_a;                     \
        if (!(dg_diff <= dg_e)) {                                                           \
            ::dg::test::report_failure(                                                     \
                __FILE__, __LINE__,                                                         \
                std::string(#actual " ~= " #expected " (got ") +                            \
                    ::dg::test::to_text(dg_a) + " vs " + ::dg::test::to_text(dg_b) + ")");  \
        }                                                                                   \
    } while (0)
