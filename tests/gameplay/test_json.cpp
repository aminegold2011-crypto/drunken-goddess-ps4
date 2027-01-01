// Unit tests for the dependency-free strict JSON reader (r03).
#include <cstddef>
#include <string>

#include "gameplay/data/json.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

using namespace dg::gameplay::data;

namespace {

struct ParseFailureCase {
    std::string input;
    std::string expected_message;
};

} // namespace

DG_TEST(json_parse_valid_values) {
    JsonValue root;
    JsonParseError error;
    const bool ok = parse_json(
        R"({"bool":true,"false":false,"null":null,"int":-42,"double":2.5,"str":"ok","arr":[1,2,3],"obj":{"nested":1}})",
        root, &error);
    DG_CHECK(ok);
    DG_CHECK(error.message.empty());
    DG_CHECK(root.is_object());
    DG_CHECK(root.find("bool") != nullptr && root.find("bool")->as_bool());
    DG_CHECK(root.find("false") != nullptr && !root.find("false")->as_bool());
    DG_CHECK(root.find("null") != nullptr && root.find("null")->is_null());
    int value = 0;
    DG_CHECK(root.find("int")->as_int(value));
    DG_CHECK_EQ(value, -42);
    DG_CHECK(root.find("double")->is_number());
    DG_CHECK_NEAR(root.find("double")->as_number(), 2.5, 1e-12);
    DG_CHECK_EQ(root.find("str")->as_string(), std::string("ok"));
    DG_CHECK_EQ(static_cast<int>(root.find("arr")->as_array().size()), 3);
    DG_CHECK(root.find("obj")->find("nested") != nullptr);
    DG_CHECK(root.find("missing") == nullptr);
}

DG_TEST(json_parse_strings_and_unicode) {
    JsonValue root;
    JsonParseError error;
    const bool ok = parse_json(
        R"({"s":"line\nbreak \u0041 \u3042 \ud83d\ude00 \"quoted\" \\ \/ \t"})",
        root, &error);
    DG_CHECK(ok);
    const std::string expected =
        "line\nbreak A \xE3\x81\x82 \xF0\x9F\x98\x80 \"quoted\" \\ / \t";
    DG_CHECK_EQ(root.find("s")->as_string(), expected);
    // Raw UTF-8 passthrough is preserved byte-for-byte.
    JsonValue utf8;
    DG_CHECK(parse_json("{\"jp\":\"\xE3\x83\x98\xE3\x83\xAB\xE3\x83\xA2\xE3\x83\x83\xE3\x83\x88\"}",
                        utf8, &error));
    DG_CHECK_EQ(utf8.find("jp")->as_string(),
                std::string("\xE3\x83\x98\xE3\x83\xAB\xE3\x83\xA2\xE3\x83\x83\xE3\x83\x88"));
}

DG_TEST(json_parse_error_cases) {
    const ParseFailureCase cases[] = {
        {"{\"a\":1", "unterminated object"},
        {"{\"a\":1,\"a\":2}", "duplicate object key"},
        {"[1,]", "unexpected character"},
        {"{\"a\":01}", "leading zeros are not allowed"},
        {"{\"a\":1} trailing", "unexpected trailing characters"},
        {"\"\\uD800\"", "high surrogate without low surrogate"},
        {"\"\\uDC00\"", "unexpected low surrogate"},
        {"\"unterminated", "unterminated string"},
        {"\"\\q\"", "invalid escape sequence"},
        {"1.", "fraction requires at least one digit"},
        {"\"a\nb\"", "unescaped control character"},
        {"", "unexpected end of input"},
        {"{", "expected string key in object"},
        {"{\"a\" 1}", "expected ':' after object key"},
        {"[1 2]", "expected ',' or ']' in array"},
        {"tru", "invalid literal"},
    };
    for (const ParseFailureCase& test_case : cases) {
        JsonValue root;
        JsonParseError error;
        const bool ok = parse_json(test_case.input, root, &error);
        DG_CHECK(!ok);
        DG_CHECK(error.message.find(test_case.expected_message) !=
                 std::string::npos);
    }
    // Duplicate-key error points at the second key's opening quote (byte 7).
    JsonValue root;
    JsonParseError error;
    DG_CHECK(!parse_json("{\"a\":1,\"a\":2}", root, &error));
    DG_CHECK_EQ(static_cast<int>(error.offset), 7);
}

DG_TEST(json_rejects_excessive_nesting) {
    const std::string deep =
        std::string(100, '[') + "0" + std::string(100, ']');
    JsonValue root;
    JsonParseError error;
    DG_CHECK(!parse_json(deep, root, &error));
    DG_CHECK(error.message.find("maximum nesting depth exceeded") !=
             std::string::npos);
    // 32 levels is fine.
    const std::string shallow =
        std::string(32, '[') + "0" + std::string(32, ']');
    DG_CHECK(parse_json(shallow, root, &error));
}

DG_TEST(json_as_int_exactness) {
    JsonValue root;
    JsonParseError error;
    DG_CHECK(parse_json("[1,-2,2147483647,-2147483648,1.0,1.5,2147483648,\"7\",true]",
                        root, &error));
    const auto& items = root.as_array();
    int value = 0;
    DG_CHECK(items[0].as_int(value));
    DG_CHECK_EQ(value, 1);
    DG_CHECK(items[1].as_int(value));
    DG_CHECK_EQ(value, -2);
    DG_CHECK(items[2].as_int(value));
    DG_CHECK_EQ(value, 2147483647);
    DG_CHECK(items[3].as_int(value));
    DG_CHECK_EQ(value, -2147483647 - 1); // INT32_MIN without <cstdint> limits
    DG_CHECK(items[4].as_int(value)); // 1.0 has an exact int32 value
    DG_CHECK_EQ(value, 1);
    DG_CHECK(!items[5].as_int(value));
    DG_CHECK(!items[6].as_int(value));
    DG_CHECK(!items[7].as_int(value));
    DG_CHECK(!items[8].as_int(value));
}

DG_TEST(json_read_text_file_errors) {
    std::string out;
    std::string error;
    const bool ok =
        read_text_file("definitely-not-a-real-file-r03.json", out, &error);
    DG_CHECK(!ok);
    DG_CHECK(error.find("unable to open file") != std::string::npos);
}

int main() { return run_gameplay_test_suite("dg_gameplay_json"); }
