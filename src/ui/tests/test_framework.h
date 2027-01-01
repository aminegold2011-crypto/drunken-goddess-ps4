// Tiny self-contained unit test framework (no external dependencies).
#pragma once

#include <cmath>
#include <cstdint>
#include <exception>
#include <sstream>
#include <string>
#include <vector>

namespace testfw {

struct TestCase {
    const char* name;
    void (*fn)();
};

inline std::vector<TestCase>& registry()
{
    static std::vector<TestCase> cases;
    return cases;
}

struct Registrar {
    Registrar(const char* name, void (*fn)()) { registry().push_back(TestCase{name, fn}); }
};

struct Failure : std::exception {
    std::string message;
    explicit Failure(std::string msg) : message(std::move(msg)) {}
    const char* what() const noexcept override { return message.c_str(); }
};

inline std::string& out_dir()
{
    static std::string dir;
    return dir;
}

template <typename T>
std::string to_string(const T& value)
{
    std::ostringstream os;
    os << value;
    return os.str();
}
template <typename T>
std::string to_string(const std::vector<T>& value)
{
    return "<vector size=" + std::to_string(value.size()) + ">";
}
inline std::string to_string(const std::string& value) { return "\"" + value + "\""; }
inline std::string to_string(const char* value) { return std::string("\"") + (value ? value : "") + "\""; }
inline std::string to_string(bool value) { return value ? "true" : "false"; }

[[noreturn]] inline void fail(const char* file, int line, const std::string& message)
{
    std::ostringstream os;
    os << file << ":" << line << ": " << message;
    throw Failure(os.str());
}

}  // namespace testfw

#define TESTFW_CONCAT2(a, b) a##b
#define TESTFW_CONCAT(a, b) TESTFW_CONCAT2(a, b)

#define TEST_CASE(name)                                                             \
    static void TESTFW_CONCAT(test_fn_, __LINE__)();                                \
    static ::testfw::Registrar TESTFW_CONCAT(test_reg_, __LINE__)(                  \
        name, &TESTFW_CONCAT(test_fn_, __LINE__));                                  \
    static void TESTFW_CONCAT(test_fn_, __LINE__)()

#define CHECK(cond)                                                                 \
    do {                                                                            \
        if (!(cond)) {                                                              \
            ::testfw::fail(__FILE__, __LINE__, std::string("CHECK failed: ") + #cond); \
        }                                                                           \
    } while (0)

#define CHECK_MSG(cond, msg)                                                        \
    do {                                                                            \
        if (!(cond)) {                                                              \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK failed: ") + #cond + " | " + (msg));  \
        }                                                                           \
    } while (0)

#define CHECK_EQ(a, b)                                                              \
    do {                                                                            \
        const auto& va_ = (a);                                                      \
        const auto& vb_ = (b);                                                      \
        if (!(va_ == vb_)) {                                                        \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_EQ failed: " #a " == " #b " (") +      \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ")");                     \
        }                                                                           \
    } while (0)

#define CHECK_NE(a, b)                                                              \
    do {                                                                            \
        const auto& va_ = (a);                                                      \
        const auto& vb_ = (b);                                                      \
        if (!(va_ != vb_)) {                                                        \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_NE failed: " #a " != " #b " (") +      \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ")");                     \
        }                                                                           \
    } while (0)

#define CHECK_NEAR(a, b, eps)                                                       \
    do {                                                                            \
        const double va_ = static_cast<double>(a);                                  \
        const double vb_ = static_cast<double>(b);                                  \
        if (!(std::fabs(va_ - vb_) <= static_cast<double>(eps))) {                  \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_NEAR failed: " #a " ~= " #b " (") +    \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ", eps " +                \
                               ::testfw::to_string(static_cast<double>(eps)) + ")"); \
        }                                                                           \
    } while (0)

#define CHECK_GT(a, b)                                                              \
    do {                                                                            \
        const auto& va_ = (a);                                                      \
        const auto& vb_ = (b);                                                      \
        if (!(va_ > vb_)) {                                                         \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_GT failed: " #a " > " #b " (") +       \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ")");                     \
        }                                                                           \
    } while (0)

#define CHECK_GE(a, b)                                                              \
    do {                                                                            \
        const auto& va_ = (a);                                                      \
        const auto& vb_ = (b);                                                      \
        if (!(va_ >= vb_)) {                                                        \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_GE failed: " #a " >= " #b " (") +      \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ")");                     \
        }                                                                           \
    } while (0)

#define CHECK_LE(a, b)                                                              \
    do {                                                                            \
        const auto& va_ = (a);                                                      \
        const auto& vb_ = (b);                                                      \
        if (!(va_ <= vb_)) {                                                        \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_LE failed: " #a " <= " #b " (") +      \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ")");                     \
        }                                                                           \
    } while (0)

#define CHECK_LT(a, b)                                                              \
    do {                                                                            \
        const auto& va_ = (a);                                                      \
        const auto& vb_ = (b);                                                      \
        if (!(va_ < vb_)) {                                                         \
            ::testfw::fail(__FILE__, __LINE__,                                      \
                           std::string("CHECK_LT failed: " #a " < " #b " (") +       \
                               ::testfw::to_string(va_) + " vs " +                  \
                               ::testfw::to_string(vb_) + ")");                     \
        }                                                                           \
    } while (0)

#define REQUIRE(cond) CHECK(cond)
