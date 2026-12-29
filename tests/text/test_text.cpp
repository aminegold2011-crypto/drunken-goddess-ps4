// Host unit tests for the clean-room localization/text runtime.
// Fixture strings are synthetic; test_real_extracted_data additionally loads
// the small committed real localization extract subset (data/text/).
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <exception>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "src/text/json_lite.h"
#include "src/text/line_wrap.h"
#include "src/text/loc_formatter.h"
#include "src/text/loc_language.h"
#include "src/text/loc_runtime.h"
#include "src/text/loc_table.h"
#include "src/text/loc_validation.h"
#include "src/text/unicode.h"
#include "src/text/utf8.h"

namespace {

using namespace dg::text;

int g_checks = 0;
int g_failures = 0;

void record_failure(const char* file, int line, const std::string& message) {
  ++g_failures;
  std::cout << "  FAIL " << file << ":" << line << ": " << message << "\n";
}

// ostream has no char32_t overload in C++20 (and MinGW libstdc++ deletes it),
// so format code points explicitly when a failing check prints them.
inline std::string show(char32_t value) {
  std::ostringstream os;
  os << "U+" << std::hex << static_cast<std::uint32_t>(value);
  return os.str();
}

template <typename T>
std::string show(const T& value) {
  std::ostringstream os;
  os << value;
  return os.str();
}

template <typename A, typename B>
void check_eq_impl(const A& actual, const B& expected, const char* actual_expr,
                   const char* expected_expr, const char* file, int line) {
  ++g_checks;
  if (!(actual == expected)) {
    record_failure(file, line,
                   std::string("CHECK_EQ(") + actual_expr + ", " +
                       expected_expr + ")\n    actual:   " + show(actual) +
                       "\n    expected: " + show(expected));
  }
}

std::string joined(const std::vector<std::string>& lines,
                   const char* sep = "|") {
  return join_lines(lines, sep);
}

#define CHECK(cond)                                                        \
  do {                                                                     \
    ++g_checks;                                                            \
    if (!(cond)) {                                                         \
      record_failure(__FILE__, __LINE__, std::string("CHECK(") + #cond + ")"); \
    }                                                                      \
  } while (0)

#define CHECK_EQ(actual, expected)                                         \
  check_eq_impl((actual), (expected), #actual, #expected, __FILE__, __LINE__)

#define CHECK_THROWS_CONTAINS(expr, ExceptionType, needle)                    \
  do {                                                                        \
    ++g_checks;                                                               \
    bool threw = false;                                                       \
    std::string what;                                                         \
    try {                                                                     \
      (void)(expr);                                                           \
    } catch (const ExceptionType& e) {                                        \
      threw = true;                                                           \
      what = e.what();                                                        \
    } catch (const std::exception& e) {                                       \
      what = std::string("wrong exception type: ") + e.what();                \
    } catch (...) {                                                           \
      what = "unknown exception type";                                        \
    }                                                                         \
    if (!threw) {                                                             \
      record_failure(__FILE__, __LINE__,                                      \
                     std::string("expected ") + #ExceptionType + " from " +   \
                         #expr + " but none thrown");                         \
    } else if (what.find(needle) == std::string::npos) {                      \
      record_failure(__FILE__, __LINE__,                                      \
                     std::string("exception from ") + #expr +                 \
                         " did not contain \"" + std::string(needle) +         \
                         "\"; got: " + what);                                 \
    }                                                                         \
  } while (0)

#define CHECK_THROWS(expr, ExceptionType)                                     \
  do {                                                                        \
    ++g_checks;                                                               \
    bool threw = false;                                                       \
    std::string what;                                                         \
    try {                                                                     \
      (void)(expr);                                                           \
    } catch (const ExceptionType&) {                                          \
      threw = true;                                                           \
    } catch (const std::exception& e) {                                       \
      what = std::string("wrong exception type: ") + e.what();                \
    } catch (...) {                                                           \
      what = "unknown exception type";                                        \
    }                                                                         \
    if (!threw) {                                                             \
      record_failure(__FILE__, __LINE__,                                      \
                     std::string("expected ") + #ExceptionType + " from " +   \
                         #expr + (what.empty() ? " but none thrown"           \
                                               : " but got: " + what));       \
    }                                                                         \
  } while (0)

const std::string kFixtureDir = DG_TEXT_FIXTURE_DIR;
const std::string kRepoRoot = DG_TEXT_REPO_ROOT;

// ===========================================================================
// UTF-8
// ===========================================================================
void test_utf8() {
  CHECK(utf8_valid(""));
  CHECK(utf8_valid("plain ASCII 123"));
  CHECK(utf8_valid("caf\xC3\xA9"));                    // café
  CHECK(utf8_valid("\xE3\x81\x82"));                   // あ
  CHECK(utf8_valid("\xED\x95\x9C"));                   // 한
  CHECK(utf8_valid("\xF0\x9F\x98\x80"));               // 😀
  CHECK(utf8_valid("\xF4\x8F\xBF\xBF"));               // U+10FFFF

  // Invalid sequences: overlong, surrogate, too large, stray continuation,
  // truncated, 0xFF.
  CHECK(!utf8_valid("\xC0\xAF"));
  CHECK(!utf8_valid("\xC1\xBF"));
  CHECK(!utf8_valid("\xE0\x80\xAF"));
  CHECK(!utf8_valid("\xE0\x9F\xBF"));
  CHECK(!utf8_valid("\xED\xA0\x80"));
  CHECK(!utf8_valid("\xED\xBF\xBF"));
  CHECK(!utf8_valid("\xF0\x80\x80\x80"));
  CHECK(!utf8_valid("\xF4\x90\x80\x80"));
  CHECK(!utf8_valid("\xF5\x80\x80\x80"));
  CHECK(!utf8_valid("\x80"));
  CHECK(!utf8_valid("\xBF"));
  CHECK(!utf8_valid("\xE3\x81"));
  CHECK(!utf8_valid("\xE3\x81\x20"));
  CHECK(!utf8_valid("\xFF"));
  CHECK(!utf8_valid("ok\xC3"));

  size_t pos = 0;
  char32_t cp = 0;
  CHECK(utf8_next("A", pos, cp));
  CHECK_EQ(cp, static_cast<char32_t>('A'));
  CHECK_EQ(pos, size_t(1));
  pos = 0;
  CHECK(!utf8_next("\xC0\xAF", pos, cp));
  CHECK_EQ(cp, kReplacementCodepoint);
  CHECK_EQ(pos, size_t(1));  // resynchronises one byte at a time

  bool all_valid = false;
  const std::vector<char32_t> decoded = utf8_decode("A\xC3\xA9\xE3\x81\x82\xF0\x9F\x98\x80", &all_valid);
  CHECK(all_valid);
  CHECK_EQ(decoded.size(), size_t(4));
  CHECK_EQ(decoded[0], static_cast<char32_t>(0x41));
  CHECK_EQ(decoded[1], static_cast<char32_t>(0xE9));
  CHECK_EQ(decoded[2], static_cast<char32_t>(0x3042));
  CHECK_EQ(decoded[3], static_cast<char32_t>(0x1F600));

  bool bad_valid = true;
  const std::vector<char32_t> bad = utf8_decode("a\xFF" "b", &bad_valid);
  CHECK(!bad_valid);
  CHECK_EQ(bad.size(), size_t(3));
  CHECK_EQ(bad[1], kReplacementCodepoint);

  CHECK_EQ(utf8_encode(U"A\x00E9\x3042\xD55C\x1F600"),
           std::string("A\xC3\xA9\xE3\x81\x82\xED\x95\x9C\xF0\x9F\x98\x80"));
  std::string built;
  utf8_append(built, 0x1F600);
  utf8_append(built, 0xD800);  // surrogate -> replacement
  utf8_append(built, 0x110000);  // out of range -> replacement
  CHECK_EQ(built, std::string("\xF0\x9F\x98\x80\xEF\xBF\xBD\xEF\xBF\xBD"));

  CHECK_EQ(utf8_length("A\xC3\xA9\xE3\x81\x82\xF0\x9F\x98\x80"), size_t(4));
  CHECK_EQ(utf8_length("\xFF\xFE"), size_t(2));
}

// ===========================================================================
// Unicode properties / width / kinsoku tables
// ===========================================================================
void test_unicode_props() {
  CHECK_EQ(codepoint_width('A'), 1);
  CHECK_EQ(codepoint_width(' '), 1);
  CHECK_EQ(codepoint_width('\t'), 1);
  CHECK_EQ(codepoint_width(0x3042), 2);        // あ
  CHECK_EQ(codepoint_width(0x3002), 2);        // 。
  CHECK_EQ(codepoint_width(0xD55C), 2);        // 한
  CHECK_EQ(codepoint_width(0x4E16), 2);        // 世
  CHECK_EQ(codepoint_width(0xFF21), 2);        // Ａ fullwidth
  CHECK_EQ(codepoint_width(0x1F600), 2);       // 😀
  CHECK_EQ(codepoint_width(0x0301), 0);        // combining acute
  CHECK_EQ(codepoint_width(0x3099), 0);        // combining voiced sound mark
  CHECK_EQ(codepoint_width(0xFE0F), 0);        // variation selector-16
  CHECK_EQ(codepoint_width(0x200D), 0);        // ZWJ
  CHECK_EQ(codepoint_width(0x200B), 0);        // zero width space
  CHECK_EQ(codepoint_width('\n'), 0);
  CHECK_EQ(codepoint_width(0x00A0), 1);        // NBSP narrow
  // Ambiguous-width selectors.
  CHECK_EQ(codepoint_width(0x2026, false), 1); // …
  CHECK_EQ(codepoint_width(0x2026, true), 2);
  CHECK_EQ(codepoint_width(0x03B1, false), 1); // α
  CHECK_EQ(codepoint_width(0x03B1, true), 2);
  CHECK_EQ(codepoint_width(0x0410, false), 1); // Cyrillic А
  CHECK_EQ(codepoint_width(0x0410, true), 2);
  CHECK_EQ(codepoint_width(0x2014, false), 1); // —
  CHECK_EQ(codepoint_width(0x2014, true), 2);
  CHECK_EQ(codepoint_width(0x00D7, false), 1); // ×
  CHECK_EQ(codepoint_width(0x00D7, true), 2);

  CHECK(is_cjk_ideograph(0x4E16));
  CHECK(is_cjk_ideograph(0x20000));
  CHECK(!is_cjk_ideograph('A'));
  CHECK(is_kana(0x3042));
  CHECK(is_kana(0x30AB));
  CHECK(is_kana(0xFF76));
  CHECK(!is_kana(0x4E16));
  CHECK(is_hangul(0xD55C));
  CHECK(is_hangul(0x1100));
  CHECK(!is_hangul('A'));
  CHECK(is_cjk_punctuation(0x3002));
  CHECK(is_cjk_punctuation(0xFF0C));
  CHECK(is_fullwidth_form(0xFF21));
  CHECK(is_cjk_char(0x4E16));
  CHECK(is_cjk_char(0x3042));
  CHECK(!is_cjk_char('A'));
  CHECK(is_wide_breakable(0x4E16));
  CHECK(is_wide_breakable(0x1F600));
  CHECK(!is_wide_breakable('A'));
  CHECK(is_space_break(' '));
  CHECK(is_space_break('\t'));
  CHECK(is_space_break(0x3000));
  CHECK(!is_space_break(0x00A0));
  CHECK(is_glue_char(0x00A0));
  CHECK(is_glue_char(0x2060));
  CHECK(!is_glue_char(' '));
  CHECK(is_hyphen_break('-'));
  CHECK(is_hyphen_break(0x2010));

  CHECK(is_combining_mark(0x0301));
  CHECK(is_combining_mark(0x3099));
  CHECK(is_variation_selector(0xFE0F));
  CHECK(is_variation_selector(0xE0100));
  CHECK(is_zero_width(0x200D));

  // Kinsoku sets.
  CHECK(is_no_line_start(0x3002));  // 。
  CHECK(is_no_line_start(0x3001));  // 、
  CHECK(is_no_line_start(0x300D));  // 」
  CHECK(is_no_line_start(0x300F));  // 』
  CHECK(is_no_line_start(0xFF09));  // ）
  CHECK(is_no_line_start(0xFF01));  // ！
  CHECK(is_no_line_start(0xFF1F));  // ？
  CHECK(is_no_line_start(0x30FC));  // ー
  CHECK(is_no_line_start(0x3063));  // っ
  CHECK(is_no_line_start(0x30A1));  // ァ
  CHECK(is_no_line_start(','));
  CHECK(is_no_line_start('.'));
  CHECK(!is_no_line_start(0x4E16));
  CHECK(!is_no_line_start(0x300C));  // 「 opening
  CHECK(!is_no_line_start('a'));

  CHECK(is_no_line_end(0x300C));  // 「
  CHECK(is_no_line_end(0x300E));  // 『
  CHECK(is_no_line_end(0xFF08));  // （
  CHECK(is_no_line_end('('));
  CHECK(is_no_line_end('['));
  CHECK(!is_no_line_end(0x300D));
  CHECK(!is_no_line_end(0x3002));
}

// ===========================================================================
// Language tags and truncation chains
// ===========================================================================
void test_language_tags() {
  CHECK_EQ(normalize_language_tag("ja"), std::string("ja"));
  CHECK_EQ(normalize_language_tag("JA"), std::string("ja"));
  CHECK_EQ(normalize_language_tag("ja_jp"), std::string("ja-JP"));
  CHECK_EQ(normalize_language_tag("zh-hans-cn"), std::string("zh-Hans-CN"));
  CHECK_EQ(normalize_language_tag("zh_HANT_tw"), std::string("zh-Hant-TW"));
  CHECK_EQ(normalize_language_tag("EN-us"), std::string("en-US"));
  CHECK_EQ(normalize_language_tag("pt_br"), std::string("pt-BR"));
  CHECK_EQ(normalize_language_tag("es-419"), std::string("es-419"));
  CHECK_EQ(normalize_language_tag("sr-latn-rs"), std::string("sr-Latn-RS"));
  CHECK_EQ(normalize_language_tag("de-ch-1996"), std::string("de-CH-1996"));
  CHECK_EQ(normalize_language_tag("en-u-ca-gregory"), std::string("en-u-ca-gregory"));
  CHECK_EQ(normalize_language_tag("ko"), std::string("ko"));
  // Only case/separator canonicalisation is performed; deprecated aliases such
  // as "jp" or "zh-CN" are NOT remapped (importers must emit proper tags).
  CHECK_EQ(normalize_language_tag("jp_jp"), std::string("jp-JP"));

  std::string untouched = "keep";
  CHECK(!try_normalize_language_tag("", &untouched));
  CHECK_EQ(untouched, std::string("keep"));
  CHECK(!try_normalize_language_tag("e", &untouched));
  CHECK(!try_normalize_language_tag("1en", &untouched));
  CHECK(!try_normalize_language_tag("en--US", &untouched));
  CHECK(!try_normalize_language_tag("en-", &untouched));
  CHECK(!try_normalize_language_tag("-en", &untouched));
  CHECK(!try_normalize_language_tag("en US", &untouched));
  CHECK(!try_normalize_language_tag("en-US-", &untouched));
  std::string variant;
  CHECK(try_normalize_language_tag("en-Latn1", &variant));
  CHECK_EQ(variant, std::string("en-latn1"));
  CHECK(!try_normalize_language_tag("toolongprimary", &untouched));  // 14 letters
  CHECK(!try_normalize_language_tag("en-abcdefghi", &untouched));  // 9-char subtag
  CHECK(!try_normalize_language_tag("日本語", &untouched));
  CHECK(!try_normalize_language_tag("en/us", &untouched));
  CHECK_THROWS_CONTAINS(normalize_language_tag("bad tag"), LocError,
                        "invalid language tag");

  CHECK_EQ(joined(language_truncation_chain("ja-JP")), std::string("ja-JP|ja"));
  CHECK_EQ(joined(language_truncation_chain("zh-Hans-CN")),
           std::string("zh-Hans-CN|zh-Hans|zh"));
  CHECK_EQ(joined(language_truncation_chain("en")), std::string("en"));
  CHECK_EQ(joined(language_truncation_chain("en-u-ca-gregory")),
           std::string("en-u-ca-gregory|en"));
  CHECK_EQ(joined(language_truncation_chain("de-CH-1996")),
           std::string("de-CH-1996|de-CH|de"));
}

// ===========================================================================
// JSON parser
// ===========================================================================
void test_json_parser() {
  const JsonValue v = parse_json(R"json(
    {
      "str": "line\n\ttab \"q\" \\ \/ \u3042 \uD83D\uDE00",
      "num": -12.5e2,
      "int": 0,
      "t": true,
      "f": false,
      "n": null,
      "arr": [1, [2, 3], {"k": "v"}]
    }
  )json",
                                 "test.json");
  CHECK(v.is_object());
  CHECK_EQ(v.object_items.size(), size_t(7));
  const JsonValue* str = v.find("str");
  CHECK(str != nullptr && str->is_string());
  CHECK_EQ(str->string_value,
           std::string("line\n\ttab \"q\" \\ / あ 😀"));
  CHECK_EQ(v.find("num")->number_value, -1250.0);
  CHECK_EQ(v.find("int")->number_value, 0.0);
  CHECK(v.find("t")->bool_value);
  CHECK(!v.find("f")->bool_value);
  CHECK(v.find("n")->is_null());
  CHECK_EQ(v.find("arr")->array_items.size(), size_t(3));
  CHECK(v.find("missing") == nullptr);

  // BOM and surrounding whitespace are tolerated.
  const JsonValue bom = parse_json("\xEF\xBB\xBF  [1, 2, 3]  ");
  CHECK_EQ(bom.array_items.size(), size_t(3));
  CHECK_EQ(parse_json("0.5").number_value, 0.5);
  CHECK_EQ(parse_json("1e3").number_value, 1000.0);
  CHECK_EQ(parse_json("1E-2").number_value, 0.01);
  CHECK_EQ(parse_json("\"\\u0000\"").string_value, std::string(1, '\0'));

  CHECK_THROWS_CONTAINS(parse_json("", "e.json"), JsonParseError, "empty");
  CHECK_THROWS_CONTAINS(parse_json("{]", "e.json"), JsonParseError, "e.json:1:");
  CHECK_THROWS_CONTAINS(parse_json("{\"a\":1,}", "e.json"), JsonParseError,
                        "trailing comma");
  CHECK_THROWS_CONTAINS(parse_json("[1,]", "e.json"), JsonParseError,
                        "trailing comma");
  CHECK_THROWS_CONTAINS(parse_json("{\"a\":1,\"a\":2}", "e.json"),
                        JsonParseError, "duplicate JSON object key");
  CHECK_THROWS_CONTAINS(parse_json("{\"a\" 1}", "e.json"), JsonParseError,
                        "expected ':'");
  CHECK_THROWS_CONTAINS(parse_json("{\"a\":}", "e.json"), JsonParseError,
                        "unexpected character");
  CHECK_THROWS_CONTAINS(parse_json("{\"a\":1} extra", "e.json"), JsonParseError,
                        "trailing characters");
  CHECK_THROWS_CONTAINS(parse_json("[1] // comment", "e.json"), JsonParseError,
                        "trailing characters");
  CHECK_THROWS_CONTAINS(parse_json("\"abc", "e.json"), JsonParseError,
                        "unterminated JSON string");
  CHECK_THROWS_CONTAINS(parse_json("\"a\nb\"", "e.json"), JsonParseError,
                        "control character");
  CHECK_THROWS_CONTAINS(parse_json("\"\\x\"", "e.json"), JsonParseError,
                        "invalid escape");
  CHECK_THROWS_CONTAINS(parse_json("\"\\u12\"", "e.json"), JsonParseError,
                        "invalid hex digit in \\u escape");
  CHECK_THROWS_CONTAINS(parse_json("\"\\u12", "e.json"), JsonParseError,
                        "unexpected end");
  CHECK_THROWS_CONTAINS(parse_json("\"\\uD83D\"", "e.json"), JsonParseError,
                        "high surrogate");
  CHECK_THROWS_CONTAINS(parse_json("\"\\uD83D\\u0041\"", "e.json"),
                        JsonParseError, "invalid low surrogate");
  CHECK_THROWS_CONTAINS(parse_json("\"\\uDE00\"", "e.json"), JsonParseError,
                        "unpaired low surrogate");
  CHECK_EQ(parse_json("\"\\uD83D\\uDE00\"").string_value,
           std::string("\xF0\x9F\x98\x80"));
  CHECK_THROWS_CONTAINS(parse_json("\"\xC3\x28\"", "e.json"), JsonParseError,
                        "invalid UTF-8");
  CHECK_THROWS_CONTAINS(parse_json("01", "e.json"), JsonParseError,
                        "leading zeros");
  CHECK_THROWS_CONTAINS(parse_json("1.", "e.json"), JsonParseError,
                        "decimal point");
  CHECK_THROWS_CONTAINS(parse_json("1e", "e.json"), JsonParseError,
                        "exponent");
  CHECK_THROWS_CONTAINS(parse_json("-", "e.json"), JsonParseError,
                        "invalid JSON number");
  CHECK_THROWS_CONTAINS(parse_json("tru", "e.json"), JsonParseError,
                        "invalid JSON literal");
  CHECK_THROWS_CONTAINS(parse_json("NaN", "e.json"), JsonParseError,
                        "unexpected character");
  CHECK_THROWS_CONTAINS(parse_json("[" + std::string(200, '[') + "]"),
                        JsonParseError, "nesting too deep");

  // json_quote round trip.
  const std::string tricky = std::string("a\"b\\c\n\t\r\b\f") + "\x01" + "éあ";
  const std::string quoted = json_quote(tricky);
  CHECK(quoted.front() == '"' && quoted.back() == '"');
  CHECK_EQ(parse_json(quoted).string_value, tricky);
  CHECK_EQ(json_quote("plain"), std::string("\"plain\""));
}

// ===========================================================================
// LocTable: JSON schema
// ===========================================================================
const char* kBaseTableJson = R"json({
  "format": "dg-loc",
  "version": 1,
  "default_language": "en",
  "languages": ["en", "ja", "zh-Hans", "ko", "fr"],
  "fallback": {
    "ja": ["en"],
    "zh-Hans": ["en"],
    "ko": ["ja", "en"]
  },
  "entries": {
    "K.ALL": {
      "en": "English",
      "ja": "日本語",
      "zh-Hans": "简体中文",
      "zh-Hant": "繁體中文",
      "zh": "中文",
      "fr": "Français",
      "ko": "한국어"
    },
    "K.ENJA": {"en": "Only English", "ja": "日本語のみ"},
    "K.JA": {"ja": "日本語だけ"},
    "K.EMPTY": {"en": "Fallback English", "ja": ""},
    "K.NULL": {"en": "Fallback English", "ja": null},
    "K.KO": {"ko": "한국어만"}
  }
})json";

void test_loc_table_json() {
  // The zh-Hant/zh languages above must be declared or schema validation fails.
  CHECK_THROWS_CONTAINS(LocTable::parse_json(kBaseTableJson, "base.json"),
                        LocError, "not listed in \"languages\"");
  std::string full = kBaseTableJson;
  const std::string from = R"(["en", "ja", "zh-Hans", "ko", "fr"])";
  const std::string to = R"(["en", "ja", "zh-Hans", "zh-Hant", "zh", "ko", "fr"])";
  full.replace(full.find(from), from.size(), to);
  const LocTable table = LocTable::parse_json(full, "base.json");
  CHECK_EQ(table.default_language(), std::string("en"));
  CHECK_EQ(joined(table.languages()), std::string("en|fr|ja|ko|zh|zh-Hans|zh-Hant"));
  CHECK_EQ(table.entries().size(), size_t(6));
  CHECK_EQ(joined(table.fallbacks().at("ja")), std::string("en"));
  CHECK_EQ(joined(table.fallbacks().at("ko")), std::string("ja|en"));
  CHECK_EQ(joined(table.fallbacks().at("zh-Hans")), std::string("en"));
  CHECK(table.has_key("K.ALL"));
  CHECK(!table.has_key("K.MISSING"));
  CHECK_EQ(*table.find_translation("K.ALL", "ja"), std::string("日本語"));
  CHECK_EQ(*table.find_translation("K.ALL", "zh-hans"), std::string("简体中文"));
  CHECK_EQ(*table.find_translation("K.EMPTY", "ja"), std::string(""));
  CHECK(table.find_translation("K.NULL", "ja") == nullptr);
  CHECK(table.find_entry("K.NULL") != nullptr);
  CHECK(table.find_entry("K.NULL")->translations.count("ja") == 0);
  CHECK(table.find_translation("K.MISSING", "en") == nullptr);

  // Fixture written by tools/text/loc_import.py.
  const LocTable fixture = LocTable::load_json_file(kFixtureDir + "/sample.loc.json");
  CHECK_EQ(fixture.default_language(), std::string("en"));
  CHECK_EQ(joined(fixture.languages()), std::string("en|fr|ja|ko|zh-Hans"));
  CHECK_EQ(fixture.entries().size(), size_t(5));
  CHECK_EQ(*fixture.find_translation("UI.MENU.START", "ja"),
           std::string("合成ゲームを開始"));
  CHECK_EQ(*fixture.find_translation("UI.MENU.START", "zh-Hans"),
           std::string("开始合成游戏"));
  CHECK_EQ(*fixture.find_translation("UI.MENU.START", "ko"),
           std::string("합성 게임 시작"));
  CHECK_EQ(*fixture.find_translation("UI.HUD.SCORE", "fr"),
           std::string("Score : {score}"));
  CHECK_EQ(*fixture.find_translation("UI.NOTE.EMPTY", "en"), std::string(""));
  CHECK(fixture.find_translation("UI.NOTE.NULL", "en") == nullptr);
  CHECK_EQ(*fixture.find_translation("UI.NOTE.NULL", "ja"),
           std::string("合成メモ"));
  CHECK_EQ(joined(fixture.fallbacks().at("ko")), std::string("en|ja"));
  CHECK_EQ(joined(fixture.fallbacks().at("zh-Hans")), std::string("en"));

  // Canonicalisation and duplicate detection inside entries.
  const LocTable canon = LocTable::parse_json(R"json({
    "format": "dg-loc", "version": 1, "default_language": "EN",
    "metadata": {"anything": [1, 2, 3]}, "description": "ignored",
    "entries": {
      "A": {"ja_jp": "x", "ZH-HANS": "y"},
      "B": {"EN": null}
    }
  })json");
  CHECK_EQ(canon.default_language(), std::string("en"));
  CHECK_EQ(joined(canon.languages()), std::string("en|ja-JP|zh-Hans"));
  CHECK_EQ(*canon.find_translation("A", "ja-JP"), std::string("x"));
  CHECK(canon.find_entry("B") != nullptr);
  CHECK(canon.find_entry("B")->translations.empty());

  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"A":{"en":"x","EN":"y"}}})json"),
      LocError, "duplicate language");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"A":{"bad tag":"x"}}})json"),
      LocError, "invalid language tag");
  // Empty-string values survive while null is absent.
  const LocTable empties = LocTable::parse_json(R"json({
    "format": "dg-loc", "version": 1, "default_language": "en",
    "entries": {"E": {"en": ""}, "N": {"en": null}}
  })json");
  CHECK_EQ(*empties.find_translation("E", "en"), std::string(""));
  CHECK(empties.find_translation("N", "en") == nullptr);

  // Schema and syntax errors.
  CHECK_THROWS_CONTAINS(LocTable::parse_json("[]", "x.json"), LocError,
                        "must be an object");
  CHECK_THROWS_CONTAINS(LocTable::parse_json("", "x.json"), LocError,
                        "x.json:1:1");
  CHECK_THROWS_CONTAINS(LocTable::parse_json("{\"format\":", "x.json"),
                        LocError, "x.json:1:");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"version":1,"default_language":"en","entries":{}})json"),
      LocError, "missing required field \"format\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"other","version":1,"default_language":"en","entries":{}})json"),
      LocError, "must be the string \"dg-loc\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":2,"default_language":"en","entries":{}})json"),
      LocError, "must be the number 1");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1.5,"default_language":"en","entries":{}})json"),
      LocError, "must be the number 1");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":"1","default_language":"en","entries":{}})json"),
      LocError, "must be the number 1");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"entries":{}})json"),
      LocError, "missing required field \"default_language\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"bad tag","entries":{}})json"),
      LocError, "invalid default_language");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{}})json" "bogus"),
      LocError, "trailing characters");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","unknown":1,"entries":{}})json"),
      LocError, "unknown top-level field \"unknown\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en"})json"),
      LocError, "missing required field \"entries\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":[]})json"),
      LocError, "\"entries\" must be an object");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"A":"text"}})json"),
      LocError, "must be an object of language -> string");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"A":{"en":5}}})json"),
      LocError, "must be a string or null");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"":{"en":"x"}}})json"),
      LocError, "key must not be empty");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{" bad":{"en":"x"}}})json"),
      LocError, "leading or trailing whitespace");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"A\nB":{"en":"x"}}})json"),
      LocError, "control characters");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","languages":"en","entries":{}})json"),
      LocError, "\"languages\" must be an array");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","languages":["en","EN"],"entries":{}})json"),
      LocError, "duplicate language");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"fr","languages":["en"],"entries":{}})json"),
      LocError, "default_language \"fr\" is not listed");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","languages":["en"],"entries":{"A":{"ja":"x"}}})json"),
      LocError, "is not listed in \"languages\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","fallback":[],"entries":{}})json"),
      LocError, "\"fallback\" must be an object");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","fallback":{"en":["en"]},"entries":{}})json"),
      LocError, "references itself");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","fallback":{"en":["ja"],"ja":["en"]},"entries":{}})json"),
      LocError, "creates a cycle");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","languages":["en"],"fallback":{"en":["ja"]},"entries":{}})json"),
      LocError, "is not listed in \"languages\"");
  CHECK_THROWS_CONTAINS(
      LocTable::parse_json(R"json({"format":"dg-loc","version":1,"default_language":"en","fallback":{"en":"ja"},"entries":{}})json"),
      LocError, "must be an array");

  // JSON serialisation round trip.
  const std::string json = table.to_json();
  const LocTable reparsed = LocTable::parse_json(json, "roundtrip.json");
  CHECK(reparsed == table);
  CHECK(json.find("\"format\": \"dg-loc\"") != std::string::npos);
  CHECK(json.find("\"version\": 1") != std::string::npos);
  CHECK_THROWS_CONTAINS(LocTable::load_json_file(kFixtureDir + "/does-not-exist.json"),
                        LocError, "cannot open");
}

// ===========================================================================
// LocTable: CSV
// ===========================================================================
void test_loc_table_csv() {
  const LocTable fixture = LocTable::load_csv_file(kFixtureDir + "/sample.loc.csv");
  CHECK_EQ(fixture.default_language(), std::string("en"));
  CHECK_EQ(joined(fixture.languages()), std::string("en|fr|ja|ko|zh-Hans"));
  CHECK_EQ(fixture.entries().size(), size_t(5));
  CHECK_EQ(*fixture.find_translation("UI.MENU.START", "ja"),
           std::string("合成ゲームを開始"));
  CHECK(fixture.find_translation("UI.DIALOG.GREET", "fr") == nullptr);
  CHECK(fixture.find_translation("UI.NOTE.EMPTY", "en") == nullptr);
  CHECK_EQ(*fixture.find_translation("UI.NOTE.NULL", "ja"),
           std::string("合成メモ"));
  CHECK(fixture.fallbacks().empty());

  const std::string csv =
      "\xEF\xBB\xBFkey,EN,JA_jp\r\n"
      "\r\n"
      "K.SIMPLE,Hello,こんにちは\r\n"
      "K.QUOTED,\"a,b\",\"say \"\"hi\"\"\"\r\n"
      "K.MULTI,\"line1\r\nline2\",\"tab\there\"\r\n"
      "K.EMPTY,,\r\n"
      "K.ONLY_EN,only,\r\n"
      "\r\n";
  const LocTable table = LocTable::parse_csv(csv, "en", "inline.csv");
  CHECK_EQ(table.default_language(), std::string("en"));
  CHECK_EQ(joined(table.languages()), std::string("en|ja-JP"));
  CHECK_EQ(table.entries().size(), size_t(5));
  CHECK_EQ(*table.find_translation("K.SIMPLE", "ja-JP"), std::string("こんにちは"));
  CHECK_EQ(*table.find_translation("K.QUOTED", "en"), std::string("a,b"));
  CHECK_EQ(*table.find_translation("K.QUOTED", "ja-JP"), std::string("say \"hi\""));
  CHECK_EQ(*table.find_translation("K.MULTI", "en"), std::string("line1\nline2"));
  CHECK_EQ(*table.find_translation("K.MULTI", "ja-JP"), std::string("tab\there"));
  CHECK(table.find_translation("K.EMPTY", "en") == nullptr);
  CHECK(table.find_entry("K.EMPTY") != nullptr);
  CHECK(table.find_translation("K.ONLY_EN", "ja-JP") == nullptr);
  CHECK_EQ(*table.find_translation("K.ONLY_EN", "en"), std::string("only"));

  // Header-only CSV and custom default language.
  const LocTable header_only = LocTable::parse_csv("key,fr,en\n", "fr");
  CHECK(header_only.entries().empty());
  CHECK_EQ(header_only.default_language(), std::string("fr"));
  CHECK_EQ(joined(header_only.languages()), std::string("en|fr"));

  // CSV errors.
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("", "en", "e.csv"), LocError,
                        "CSV table is empty");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("\n\n", "en", "e.csv"), LocError,
                        "CSV table is empty");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("id,en\nA,x\n", "en", "e.csv"),
                        LocError, "must start with the column \"key\"");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key\n", "en", "e.csv"), LocError,
                        "at least one language column");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en,\n", "en", "e.csv"),
                        LocError, "empty language column");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en,BAD TAG\n", "en", "e.csv"),
                        LocError, "invalid language tag");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en,EN\n", "en", "e.csv"),
                        LocError, "duplicate language column");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en,ja\nA,x\n", "en", "e.csv"),
                        LocError, "e.csv:2:1");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en,ja\nA,x,y,z\n", "en", "e.csv"),
                        LocError, "has 4 columns but header has 3");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\nA,x\nA,y\n", "en", "e.csv"),
                        LocError, "duplicate key \"A\"");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\n,x\n", "en", "e.csv"),
                        LocError, "key must not be empty");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\nA,a\"b\n", "en", "e.csv"),
                        LocError, "quote character inside unquoted CSV field");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\nA,\"unterminated\n", "en", "e.csv"),
                        LocError, "unterminated quoted CSV field");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\nA,\"x\"y\n", "en", "e.csv"),
                        LocError, "unexpected character after closing quote");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\nA,\xFF\n", "en", "e.csv"),
                        LocError, "invalid UTF-8");
  CHECK_THROWS_CONTAINS(LocTable::parse_csv("key,en\nA,ok\n", "bad tag", "e.csv"),
                        LocError, "invalid default language tag");

  // Serialisation round trip (fallbacks are not representable in wide CSV).
  const std::string rendered = table.to_csv();
  CHECK(rendered.rfind("key,en,ja-JP\n", 0) == 0);
  const LocTable round = LocTable::parse_csv(rendered, "en", "round.csv");
  CHECK(round.entries() == table.entries());
  CHECK_EQ(joined(round.languages()), joined(table.languages()));
  CHECK(rendered.find("K.QUOTED,\"a,b\",\"say \"\"hi\"\"\"\n") != std::string::npos);
  CHECK(rendered.find("K.MULTI,\"line1\nline2\",tab\there\n") != std::string::npos);

  // Documented limitation: present empty strings cannot be represented in CSV.
  LocTable with_empty;
  with_empty.set_translation("K", "en", "");
  const std::string empty_csv = with_empty.to_csv();
  CHECK_EQ(empty_csv, std::string("key,en\nK,\n"));
  const LocTable empty_back = LocTable::parse_csv(empty_csv, "en");
  CHECK(empty_back.find_translation("K", "en") == nullptr);

  // JSON -> CSV -> CSV preserves all non-empty translations.
  LocTable json_table;
  json_table.set_translation("B", "ja", "二番");
  json_table.set_translation("A", "en", "first");
  json_table.set_translation("A", "ja", "一番");
  CHECK_EQ(json_table.to_csv(), std::string("key,en,ja\nA,first,一番\nB,,二番\n"));
  CHECK(LocTable::parse_csv(json_table.to_csv(), "en").entries() ==
        json_table.entries());
}

// ===========================================================================
// LocTable manipulation helpers
// ===========================================================================
void test_loc_table_helpers() {
  LocTable t;
  CHECK_EQ(t.default_language(), std::string("en"));
  CHECK(is_valid_key("UI.MENU.START"));
  CHECK(is_valid_key("a"));
  CHECK(is_valid_key("ns/key:sub-1"));
  CHECK(!is_valid_key(""));
  CHECK(!is_valid_key(" leading"));
  CHECK(!is_valid_key("trailing "));
  CHECK(!is_valid_key("tab\tinside"));
  CHECK(!is_valid_key("nl\ninside"));
  CHECK(!is_valid_key("\xFF"));
  CHECK_THROWS_CONTAINS(validate_key(" bad"), LocError, "leading or trailing whitespace");

  CHECK(t.set_translation("UI.B", "en", "B"));
  CHECK(t.set_translation("UI.A", "EN", "A"));
  CHECK(t.set_translation("UI.A", "ja", "A-ja"));
  CHECK_THROWS_CONTAINS(t.set_translation("UI.A", "en", "again"), LocError,
                        "duplicate translation");
  CHECK_EQ(*t.find_translation("UI.A", "en"), std::string("A"));
  CHECK(!t.set_translation("UI.A", "en", "again", DuplicatePolicy::KeepExisting));
  CHECK_EQ(*t.find_translation("UI.A", "en"), std::string("A"));
  CHECK(t.set_translation("UI.A", "en", "A2", DuplicatePolicy::Overwrite));
  CHECK_EQ(*t.find_translation("UI.A", "en"), std::string("A2"));
  CHECK_THROWS_CONTAINS(t.set_translation("bad key ", "en", "x"), LocError,
                        "leading or trailing whitespace");
  CHECK_THROWS_CONTAINS(t.set_translation("K", "bad tag", "x"), LocError,
                        "invalid language tag");
  CHECK_THROWS_CONTAINS(t.set_translation("K", "en", "\xFF"), LocError,
                        "not valid UTF-8");
  CHECK_EQ(t.entries().size(), size_t(2));
  CHECK_EQ(joined(t.languages()), std::string("en|ja"));

  t.set_translation("UI.C", "en", "C");
  t.set_translation("UIMain.X", "en", "X");
  t.set_translation("UI/X", "en", "slash");
  t.set_translation("Other", "en", "o");
  CHECK_EQ(joined(t.keys_with_prefix("UI")), std::string("UI.A|UI.B|UI.C|UI/X"));
  CHECK_EQ(joined(t.keys_with_prefix("UI.")), std::string("UI.A|UI.B|UI.C"));
  CHECK_EQ(joined(t.keys_with_prefix("UI/")), std::string("UI/X"));
  CHECK_EQ(joined(t.keys_with_prefix("Nope")), std::string(""));
  CHECK_EQ(t.keys_with_prefix("").size(), size_t(6));

  CHECK(t.remove_key("UI.C"));
  CHECK(!t.remove_key("UI.C"));
  CHECK(!t.has_key("UI.C"));

  // Fallback validation and language registration.
  t.set_fallback("ja", {"en"});
  CHECK_EQ(joined(t.fallbacks().at("ja")), std::string("en"));
  CHECK_THROWS_CONTAINS(t.set_fallback("en", {"ja"}), LocError, "creates a cycle");
  CHECK_THROWS_CONTAINS(t.set_fallback("en", {"en"}), LocError, "references itself");
  CHECK_THROWS_CONTAINS(t.set_fallback("en", {"ja", "JA"}), LocError, "more than once");
  CHECK_THROWS_CONTAINS(t.set_fallback("fr", {"bad tag"}), LocError,
                        "invalid language tag");
  t.set_fallback("fr", {});
  CHECK(t.fallbacks().count("fr") == 0);
  t.clear_fallbacks();
  CHECK(t.fallbacks().empty());

  // Merge policies.
  LocTable patch;
  patch.set_translation("UI.A", "en", "patched");
  patch.set_translation("UI.D", "en", "D");
  patch.set_fallback("zh-Hans", {"en"});
  LocTable merged = t;
  CHECK_THROWS_CONTAINS(merged.merge(patch, DuplicatePolicy::Error, "patch.json"),
                        LocError, "patch.json");
  LocTable keep = t;
  keep.merge(patch, DuplicatePolicy::KeepExisting);
  CHECK_EQ(*keep.find_translation("UI.A", "en"), std::string("A2"));
  CHECK(keep.has_key("UI.D"));
  LocTable over = t;
  over.merge(patch, DuplicatePolicy::Overwrite);
  CHECK_EQ(*over.find_translation("UI.A", "en"), std::string("patched"));
  CHECK_EQ(over.fallbacks().at("zh-Hans").front(), std::string("en"));
}

// ===========================================================================
// Localizer: language fallback / missing keys / merging
// ===========================================================================
std::string make_base_json() {
  std::string full = kBaseTableJson;
  const std::string from = R"(["en", "ja", "zh-Hans", "ko", "fr"])";
  const std::string to = R"(["en", "ja", "zh-Hans", "zh-Hant", "zh", "ko", "fr"])";
  full.replace(full.find(from), from.size(), to);
  return full;
}

void test_language_fallback() {
  Localizer loc;
  loc.load_json(make_base_json(), "base.json");
  CHECK_EQ(loc.default_language(), std::string("en"));
  CHECK_EQ(joined(loc.lookup_chain("ja-JP")), std::string("ja-JP|ja|en"));
  CHECK_EQ(joined(loc.lookup_chain("zh-Hans-CN")),
           std::string("zh-Hans-CN|zh-Hans|en|zh"));
  CHECK_EQ(joined(loc.lookup_chain("ko-KR")),
           std::string("ko-KR|ko|ja|en"));
  CHECK_EQ(joined(loc.lookup_chain("fr-CA")), std::string("fr-CA|fr|en"));
  CHECK_EQ(joined(loc.lookup_chain("xx-YY")), std::string("xx-YY|xx|en"));
  CHECK_EQ(joined(loc.lookup_chain("")), std::string("en"));

  // Exact and truncation matches.
  LookupResult r = loc.lookup("K.ALL", "ja-JP");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("日本語"));
  CHECK_EQ(r.resolved_language, std::string("ja"));
  CHECK_EQ(r.requested_language, std::string("ja-JP"));
  CHECK_EQ(r.fallback_index, size_t(1));

  r = loc.lookup("K.ALL", "JA_jp");
  CHECK(r.found);
  CHECK_EQ(r.resolved_language, std::string("ja"));
  CHECK_EQ(r.requested_language, std::string("ja-JP"));

  r = loc.lookup("K.ALL", "zh-Hans-CN");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("简体中文"));
  CHECK_EQ(r.resolved_language, std::string("zh-Hans"));
  CHECK_EQ(r.fallback_index, size_t(1));

  r = loc.lookup("K.ALL", "zh-Hant-TW");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("繁體中文"));
  CHECK_EQ(r.resolved_language, std::string("zh-Hant"));

  // zh-CN truncates directly to zh (no script specified).
  r = loc.lookup("K.ALL", "zh-CN");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("中文"));
  CHECK_EQ(r.resolved_language, std::string("zh"));

  // Unknown languages fall through to the default language.
  r = loc.lookup("K.ENJA", "fr");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("Only English"));
  CHECK_EQ(r.resolved_language, std::string("en"));
  CHECK_EQ(joined(loc.lookup_chain("fr")), std::string("fr|en"));

  // Explicit fallback chain order: ko -> ja -> en.
  r = loc.lookup("K.ENJA", "ko");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("日本語のみ"));
  CHECK_EQ(r.resolved_language, std::string("ja"));
  CHECK_EQ(r.fallback_index, size_t(1));

  // Default language has no explicit fallback to ja in this table, so a key
  // that exists only in ja is missing when English is requested.
  loc.clear_missing_keys();
  r = loc.lookup("K.JA", "en");
  CHECK(!r.found);
  CHECK_EQ(r.text, std::string("K.JA"));

  // Empty string is a present translation and stops fallback.
  r = loc.lookup("K.EMPTY", "ja");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string(""));
  CHECK_EQ(r.resolved_language, std::string("ja"));
  CHECK_EQ(r.fallback_index, size_t(0));
  r = loc.lookup("K.EMPTY", "fr");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("Fallback English"));
  CHECK_EQ(r.resolved_language, std::string("en"));

  // JSON null is missing and triggers fallback.
  r = loc.lookup("K.NULL", "ja");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("Fallback English"));
  CHECK_EQ(r.resolved_language, std::string("en"));

  // Missing key policy: ReturnKey (default) + missing key tracking.
  loc.clear_missing_keys();
  r = loc.lookup("NO.SUCH.KEY", "ja");
  CHECK(!r.found);
  CHECK_EQ(r.text, std::string("NO.SUCH.KEY"));
  CHECK_EQ(r.resolved_language, std::string(""));
  CHECK_EQ(r.key, std::string("NO.SUCH.KEY"));
  CHECK_EQ(loc.missing_keys().size(), size_t(1));
  CHECK(loc.missing_keys().count("NO.SUCH.KEY") == 1);
  loc.lookup("NO.SUCH.KEY", "en");
  CHECK_EQ(loc.missing_keys().size(), size_t(1));

  // Invalid requested language -> default chain, raw tag preserved.
  r = loc.lookup("K.ALL", "not a tag!");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("English"));
  CHECK_EQ(r.requested_language, std::string("not a tag!"));
  CHECK_EQ(r.resolved_language, std::string("en"));
  r = loc.lookup("K.ALL", "");
  CHECK(r.found);
  CHECK_EQ(r.requested_language, std::string("en"));

  // EmptyString missing policy.
  LocalizerOptions empty_opts;
  empty_opts.missing_policy = MissingKeyPolicy::EmptyString;
  empty_opts.record_missing_keys = false;
  Localizer empty_loc(empty_opts);
  empty_loc.load_json(make_base_json());
  r = empty_loc.lookup("NO.SUCH.KEY", "en");
  CHECK(!r.found);
  CHECK_EQ(r.text, std::string(""));
  CHECK(empty_loc.missing_keys().empty());
  CHECK(empty_loc.missing_policy() == MissingKeyPolicy::EmptyString);
}

void test_fallback_rules() {
  // Explicit chain that is not reachable from the requested tag's default:
  LocalizerOptions opts;
  opts.default_language = "en";
  opts.fallbacks = {{"en", {"ja"}}};
  Localizer loc(opts);
  loc.load_json(make_base_json());
  // Exact chain: en, then option fallback ja (ja's table fallback en is
  // already seen); the table has no fallback entry for en itself.
  CHECK_EQ(joined(loc.lookup_chain("en")), std::string("en|ja"));
  LookupResult r = loc.lookup("K.JA", "en");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("日本語だけ"));
  CHECK_EQ(r.resolved_language, std::string("ja"));
  CHECK_EQ(r.fallback_index, size_t(1));
  // K.KO is not reachable from en (ko is not a target); missing.
  r = loc.lookup("K.KO", "en");
  CHECK(!r.found);
  CHECK_EQ(r.text, std::string("K.KO"));

  // Options fallbacks take precedence over table fallbacks for the same base.
  LocalizerOptions opts2;
  opts2.fallbacks = {{"ko", {"zh-Hans"}}};
  Localizer loc2(opts2);
  loc2.load_json(make_base_json());
  CHECK_EQ(joined(loc2.lookup_chain("ko")),
           std::string("ko|zh-Hans|en|ja"));
  r = loc2.lookup("K.ALL", "ko");
  CHECK(r.found);
  CHECK_EQ(r.resolved_language, std::string("ko"));  // exact ko wins
  r = loc2.lookup("K.ENJA", "ko");
  // Option targets (zh-Hans -> en) precede the table's ko -> ja,en chain.
  CHECK(r.found);
  CHECK_EQ(r.resolved_language, std::string("en"));
  CHECK_EQ(r.fallback_index, size_t(2));
  CHECK_EQ(r.text, std::string("Only English"));

  // Transitive fallback expansion: ko -> ja -> en.
  const char* json = R"json({
    "format": "dg-loc", "version": 1, "default_language": "en",
    "fallback": {"ko": ["ja"], "ja": ["en"]},
    "entries": {
      "A": {"en": "EN"},
      "B": {"ja": "JA"}
    }
  })json";
  Localizer trans;
  trans.load_json(json);
  CHECK_EQ(joined(trans.lookup_chain("ko")), std::string("ko|ja|en"));
  r = trans.lookup("A", "ko");
  CHECK(r.found);
  CHECK_EQ(r.text, std::string("EN"));
  CHECK_EQ(r.resolved_language, std::string("en"));
  CHECK_EQ(r.fallback_index, size_t(2));

  // Options cycle rejected at construction.
  LocalizerOptions cyclic;
  cyclic.fallbacks = {{"ja", {"en"}}, {"en", {"ja"}}};
  CHECK_THROWS_CONTAINS(Localizer(cyclic), LocError, "creates a cycle");
  LocalizerOptions self;
  self.fallbacks = {{"ja", {"ja"}}};
  CHECK_THROWS_CONTAINS(Localizer(self), LocError, "references itself");
  LocalizerOptions bad_default;
  bad_default.default_language = "bad tag";
  CHECK_THROWS_CONTAINS(Localizer(bad_default), LocError, "invalid language tag");
}

void test_localizer_loading() {
  // Default language adoption from the first table.
  const char* ja_default = R"json({
    "format": "dg-loc", "version": 1, "default_language": "ja",
    "entries": {"K": {"en": "English", "ja": "日本語"}}
  })json";
  Localizer adopted;
  adopted.load_json(ja_default);
  CHECK_EQ(adopted.default_language(), std::string("ja"));
  CHECK_EQ(adopted.lookup("K").text, std::string("日本語"));
  CHECK_EQ(adopted.lookup("K", "en-US").resolved_language, std::string("en"));

  // Explicit option overrides table default.
  LocalizerOptions fr_opts;
  fr_opts.default_language = "fr";
  Localizer forced(fr_opts);
  forced.load_json(ja_default);
  CHECK_EQ(forced.default_language(), std::string("fr"));
  LookupResult r = forced.lookup("K");
  CHECK(!r.found);
  CHECK_EQ(r.text, std::string("K"));
  r = forced.lookup("K", "ja");
  CHECK(r.found);

  // Patch semantics: later JSON overrides, DuplicatePolicy::Error rejects.
  Localizer loc;
  loc.load_json(make_base_json(), "base.json");
  loc.load_json(R"json({
    "format": "dg-loc", "version": 1, "default_language": "en",
    "entries": {"K.ALL": {"en": "Patched English"}, "NEW": {"en": "New"}}
  })json", "patch.json");
  CHECK_EQ(loc.lookup("K.ALL", "en").text, std::string("Patched English"));
  CHECK_EQ(loc.lookup("K.ALL", "ja").text, std::string("日本語"));
  CHECK_EQ(loc.lookup("NEW", "en").text, std::string("New"));
  CHECK_THROWS_CONTAINS(
      loc.load_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"NEW":{"en":"x"}}})json",
                    "dup.json", DuplicatePolicy::Error),
      LocError, "dup.json");
  // KeepExisting keeps original.
  loc.load_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"NEW":{"en":"ignored"}}})json",
                "keep.json", DuplicatePolicy::KeepExisting);
  CHECK_EQ(loc.lookup("NEW", "en").text, std::string("New"));
  // Failed load must not partially mutate the localizer.
  CHECK_THROWS_CONTAINS(
      loc.load_json(R"json({"format":"dg-loc","version":1,"default_language":"en","entries":{"PARTIAL":{"en":"x"},"BAD":{"en":5}}})json",
                    "bad.json"),
      LocError, "must be a string or null");
  CHECK(!loc.has_key("PARTIAL"));

  // CSV loading and overlaying on top of JSON.
  Localizer csv_loc;
  csv_loc.load_csv_file(kFixtureDir + "/sample.loc.csv", DuplicatePolicy::Error, "en");
  CHECK_EQ(csv_loc.default_language(), std::string("en"));
  CHECK_EQ(csv_loc.lookup("UI.MENU.START", "ja-JP").text,
           std::string("合成ゲームを開始"));

  Localizer overlay;
  overlay.load_json_file(kFixtureDir + "/sample.loc.json");
  overlay.load_csv("key,ja\nUI.MENU.START,更新開始\nUI.NOTE.EMPTY,メモ\n", "patch.csv");
  CHECK_EQ(overlay.lookup("UI.MENU.START", "ja").text, std::string("更新開始"));
  CHECK_EQ(overlay.lookup("UI.MENU.START", "en").text,
           std::string("Start Synthetic Game"));
  CHECK_EQ(overlay.lookup("UI.DIALOG.GREET", "ja").text,
           std::string("{player}さん、こんにちは！コインは{count}枚です。"));
  // CSV empty cell does not erase existing translations during merge.
  overlay.load_csv("key,ja\nUI.MENU.START,\n", "empty-cell.csv");
  CHECK_EQ(overlay.lookup("UI.MENU.START", "ja").text, std::string("更新開始"));

  // load_file dispatch.
  Localizer dispatch;
  dispatch.load_json_file(kFixtureDir + "/sample.loc.json");
  LocTable csv_dispatch = LocTable::load_file(kFixtureDir + "/sample.loc.csv", "en");
  CHECK_EQ(csv_dispatch.entries().size(), size_t(5));
  LocTable json_dispatch = LocTable::load_file(kFixtureDir + "/sample.loc.json");
  CHECK_EQ(json_dispatch.entries().size(), size_t(5));
  CHECK_THROWS_CONTAINS(LocTable::load_file(kFixtureDir + "/missing.csv"), LocError,
                        "cannot open");
  CHECK_THROWS_CONTAINS(overlay.load_json_file(kFixtureDir + "/nope.json"),
                        LocError, "cannot open");
  CHECK_THROWS_CONTAINS(overlay.load_csv_file(kFixtureDir + "/nope.csv"),
                        LocError, "cannot open");

  // Fixture formatting through Localizer.
  FormatArgs args;
  args.set("score", "1200");
  FormatKeyResult f = overlay.format_key("UI.HUD.SCORE", args, "ja");
  CHECK(f.lookup.found);
  CHECK(f.format.ok);
  CHECK_EQ(f.format.text, std::string("スコア: 1200"));
  args.set("score", "42");
  f = overlay.format_key("UI.HUD.SCORE", args, "zh-Hans");
  CHECK_EQ(f.format.text, std::string("分数：42"));
  f = overlay.format_key("UI.HUD.SCORE", args, "fr");
  CHECK_EQ(f.format.text, std::string("Score : 42"));
  f = overlay.format_key("UI.MISSING", args, "en");
  CHECK(!f.lookup.found);
  CHECK(f.format.ok);
  CHECK_EQ(f.format.text, std::string("UI.MISSING"));
  CHECK_EQ(f.format.errors.size(), size_t(0));

  // Fixture: ko falls back to en then ja ordering (en exists for HUD.SCORE).
  f = overlay.format_key("UI.HUD.SCORE", args, "ko");
  CHECK_EQ(f.format.text, std::string("점수: 42"));

  // Fixture: DIALOG.GREET exists only en/ja; unknown fr falls to en.
  FormatArgs greet;
  greet.set("player", "Alex").set("count", "7");
  f = overlay.format_key("UI.DIALOG.GREET", greet, "fr");
  CHECK_EQ(f.format.text, std::string("Hello, Alex! You have 7 coins."));
  CHECK_EQ(f.lookup.resolved_language, std::string("en"));
  f = overlay.format_key("UI.DIALOG.GREET", greet, "ja");
  CHECK_EQ(f.format.text,
           std::string("Alexさん、こんにちは！コインは7枚です。"));
}

// ===========================================================================
// Placeholder formatting
// ===========================================================================
void test_placeholder_format() {
  FormatArgs args;
  args.set("name", "World").set("x", "a").add("first").add("second").add("third");

  FormatResult r = format_text("Hello {name}!", args);
  CHECK(r.ok);
  CHECK_EQ(r.text, std::string("Hello World!"));
  CHECK(r.errors.empty());

  CHECK_EQ(format_text("{x}-{x}", args).text, std::string("a-a"));
  CHECK_EQ(format_text("{name}{x}", args).text, std::string("Worlda"));
  CHECK_EQ(format_text("{ name }", args).text, std::string("World"));
  CHECK_EQ(format_text("{0} + {1} = {2}", args).text,
           std::string("first + second = third"));
  CHECK_EQ(format_text("{0}{0}{2:x}", args).text, std::string("firstfirst{2:x}"));
  CHECK_EQ(format_text("{0} {name} {2}", args).text,
           std::string("first World third"));
  CHECK_EQ(format_text("{{}}", args).text, std::string("{}"));
  CHECK_EQ(format_text("{{name}}", args).text, std::string("{name}"));
  CHECK_EQ(format_text("{{{name}}}", args).text, std::string("{World}"));
  CHECK_EQ(format_text("no placeholders", args).text,
           std::string("no placeholders"));
  CHECK_EQ(format_text("", args).text, std::string(""));
  CHECK_EQ(format_text("日本語 {name}。", args).text,
           std::string("日本語 World。"));

  // Single-pass substitution: values are never re-scanned.
  FormatArgs nested;
  nested.set("a", "{b}").set("b", "X");
  CHECK_EQ(format_text("{a} {b}", nested).text, std::string("{b} X"));

  // Missing named placeholder (strict).
  r = format_text("Hi {missing}!", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("Hi {missing}!"));
  CHECK_EQ(r.errors.size(), size_t(1));
  CHECK(r.errors[0].find("missing named placeholder {missing}") != std::string::npos);
  CHECK(r.errors[0].find("byte offset 3") != std::string::npos);

  // Missing positional.
  r = format_text("{0} {5}", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("first {5}"));
  CHECK_EQ(r.errors.size(), size_t(1));
  CHECK(r.errors[0].find("missing positional placeholder {5}") != std::string::npos);
  CHECK(r.errors[0].find("byte offset 4") != std::string::npos);

  // Byte offsets count UTF-8 bytes (あ is 3 bytes).
  r = format_text("あ{missing}", args);
  CHECK(!r.ok);
  CHECK(r.errors[0].find("byte offset 3") != std::string::npos);

  // Invalid names and malformed braces (strict errors, best-effort literals).
  r = format_text("{}", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("{}"));
  CHECK(r.errors[0].find("empty placeholder") != std::string::npos);
  r = format_text("{   }", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("{   }"));
  r = format_text("{1a}", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("{1a}"));
  CHECK(r.errors[0].find("invalid placeholder name") != std::string::npos);
  r = format_text("{-x}", args);
  CHECK(!r.ok);
  r = format_text("{a b}", args);
  CHECK(!r.ok);
  r = format_text("{a$}", args);
  CHECK(!r.ok);
  r = format_text("{01}", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("{01}"));
  CHECK(r.errors[0].find("invalid positional placeholder {01}") != std::string::npos);
  r = format_text("{999999999999999999999999}", args);
  CHECK(!r.ok);
  CHECK(r.errors[0].find("missing positional placeholder") != std::string::npos);
  r = format_text("tail }", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("tail }"));
  CHECK(r.errors[0].find("unmatched '}'") != std::string::npos);
  r = format_text("open {name", args);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("open {name"));
  CHECK(r.errors[0].find("unclosed or nested placeholder") != std::string::npos);
  r = format_text("nest {a{b}}", args);
  CHECK(!r.ok);
  CHECK(r.errors[0].find("unclosed or nested placeholder") != std::string::npos);

  // Multiple errors are collected.
  r = format_text("{x} {missing1} {missing2}", args);
  CHECK(!r.ok);
  CHECK_EQ(r.errors.size(), size_t(2));
  CHECK_EQ(r.text, std::string("a {missing1} {missing2}"));

  // Non-strict mode tolerates every problem and keeps literals.
  FormatOptions lenient;
  lenient.strict = false;
  r = format_text("Hi {missing} {0} {} {name} }", args, lenient);
  CHECK(r.ok);
  CHECK(r.errors.empty());
  CHECK_EQ(r.text, std::string("Hi {missing} first {} World }"));
  r = format_text("open {name", args, lenient);
  CHECK(r.ok);
  CHECK_EQ(r.text, std::string("open {name"));
  r = format_text("nest {a{b}}", args, lenient);
  CHECK(r.ok);
  // Best-effort: outer '{' literal, inner {b} resolves (b missing -> literal).
  CHECK_EQ(r.text, std::string("nest {a{b}}"));

  // FormatArgs overwrite and numeric named keys are not positional.
  FormatArgs a2;
  a2.set("k", "one").set("k", "two").set("0", "named-zero");
  CHECK_EQ(format_text("{k}", a2).text, std::string("two"));
  r = format_text("{0}", a2);
  CHECK(!r.ok);
  CHECK_EQ(r.text, std::string("{0}"));

  // Unicode values.
  FormatArgs uni;
  uni.set("v", "日本語😀").add("一");
  CHECK_EQ(format_text("{0}-{v}", uni).text, std::string("一-日本語😀"));
}

// ===========================================================================
// Line wrapping: Latin
// ===========================================================================
void test_line_wrap_latin() {
  CHECK_EQ(measure_text_width("abc"), 3);
  CHECK_EQ(measure_text_width("aあb"), 4);
  CHECK_EQ(measure_text_width("😀"), 2);
  CHECK_EQ(measure_text_width("e\xCC\x81"), 1);  // e + combining acute
  CHECK_EQ(measure_text_width("\xE2\x80\xA6"), 1);  // …
  CHECK_EQ(measure_text_width("\xE2\x80\xA6", AmbiguousWidth::Wide), 2);
  CHECK_EQ(measure_text_width("\xCE\xB1"), 1);  // α
  CHECK_EQ(measure_text_width("\xCE\xB1", AmbiguousWidth::Wide), 2);
  CHECK_EQ(measure_text_width("a\nb"), 2);
  CHECK_EQ(measure_text_width("a\tb"), 3);

  WrapOptions o;
  o.width = 20;
  WrapResult r = wrap_text("", o);
  CHECK(!r.truncated);
  CHECK_EQ(joined(r.lines), std::string(""));

  r = wrap_text("Hello world", o);
  CHECK_EQ(joined(r.lines), std::string("Hello world"));
  CHECK(!r.truncated);

  o.width = 11;
  CHECK_EQ(joined(wrap_text("Hello world", o).lines), std::string("Hello world"));
  o.width = 10;
  CHECK_EQ(joined(wrap_text("Hello world", o).lines), std::string("Hello|world"));
  o.width = 5;
  CHECK_EQ(joined(wrap_text("Hello world", o).lines), std::string("Hello|world"));
  o.width = 4;
  CHECK_EQ(joined(wrap_text("Hello world", o).lines),
           std::string("Hell|o|worl|d"));

  // Multiple spaces are preserved when not at a wrap point.
  o.width = 20;
  CHECK_EQ(joined(wrap_text("Hello   world", o).lines), std::string("Hello   world"));
  o.width = 8;
  CHECK_EQ(joined(wrap_text("Hello   world", o).lines), std::string("Hello|world"));
  // trim_trailing_spaces=false keeps spaces that fit at the end of a line.
  o.trim_trailing_spaces = false;
  CHECK_EQ(joined(wrap_text("Hello   world", o).lines),
           std::string("Hello   |world"));
  o.width = 20;
  CHECK_EQ(joined(wrap_text("abc  ", o).lines), std::string("abc  "));
  o.trim_trailing_spaces = true;
  CHECK_EQ(joined(wrap_text("abc  ", o).lines), std::string("abc"));

  // Leading paragraph indentation is preserved when it fits with the first word.
  o.width = 20;
  CHECK_EQ(joined(wrap_text("  hello world", o).lines),
           std::string("  hello world"));
  o.width = 8;
  CHECK_EQ(joined(wrap_text("  hello world", o).lines),
           std::string("  hello|world"));
  o.width = 6;  // indent + hello (7) does not fit -> indent dropped
  CHECK_EQ(joined(wrap_text("  hello world", o).lines),
           std::string("hello|world"));
  // All-space paragraphs.
  o.width = 5;
  CHECK_EQ(joined(wrap_text("   ", o).lines), std::string(""));
  o.trim_trailing_spaces = false;
  CHECK_EQ(joined(wrap_text("   ", o).lines), std::string("   "));
  o.width = 2;
  CHECK_EQ(joined(wrap_text("   ", o).lines), std::string(""));
  o.trim_trailing_spaces = true;

  // Hyphen breaks.
  o.width = 10;
  CHECK_EQ(joined(wrap_text("well-known fact", o).lines),
           std::string("well-known|fact"));
  o.width = 6;
  CHECK_EQ(joined(wrap_text("well-known fact", o).lines),
           std::string("well-|known|fact"));
  o.width = 7;
  CHECK_EQ(joined(wrap_text("state-of-the-art", o).lines),
           std::string("state-|of-the-|art"));
  o.width = 3;
  CHECK_EQ(joined(wrap_text("a - b", o).lines), std::string("a -|b"));

  // Hard-splitting long words.
  o.width = 6;
  CHECK_EQ(joined(wrap_text("Supercalifragilistic", o).lines),
           std::string("Superc|alifra|gilist|ic"));
  o.break_long_words = false;
  CHECK_EQ(joined(wrap_text("Supercalifragilistic", o).lines),
           std::string("Supercalifragilistic"));
  o.break_long_words = true;
  CHECK_EQ(joined(wrap_text("ab Supercalifragilistic cd", o).lines),
           std::string("ab|Superc|alifra|gilist|ic cd"));

  // Explicit newlines, CRLF/CR normalisation, blank lines, trailing newline.
  o.width = 20;
  CHECK_EQ(joined(wrap_text("one two\nthree four", o).lines),
           std::string("one two|three four"));
  CHECK_EQ(joined(wrap_text("a\n\nb", o).lines), std::string("a||b"));
  CHECK_EQ(joined(wrap_text("a\r\nb\rc", o).lines), std::string("a|b|c"));
  CHECK_EQ(joined(wrap_text("a\nb\n", o).lines), std::string("a|b"));
  CHECK_EQ(joined(wrap_text("a\n\n", o).lines), std::string("a|"));
  CHECK_EQ(joined(wrap_text("\n", o).lines), std::string(""));
  CHECK_EQ(joined(wrap_text("a\nb", o).lines), std::string("a|b"));

  // Tabs collapse to single spaces.
  o.width = 10;
  CHECK_EQ(joined(wrap_text("a\tb", o).lines), std::string("a b"));

  // Wide emoji and ambiguous width.
  o.width = 4;
  CHECK_EQ(joined(wrap_text("😀😀😀", o).lines), std::string("😀😀|😀"));
  o.width = 4;
  CHECK_EQ(joined(wrap_text("αβγ", o).lines), std::string("αβγ"));
  o.ambiguous_width = AmbiguousWidth::Wide;
  CHECK_EQ(joined(wrap_text("αβγ", o).lines), std::string("αβ|γ"));
  o.ambiguous_width = AmbiguousWidth::Narrow;
  o.width = 2;
  CHECK_EQ(joined(wrap_text("e\xCC\x81" "e\xCC\x81" "e\xCC\x81", o).lines),
           std::string("e\xCC\x81" "e\xCC\x81|e\xCC\x81"));

  // ZWJ emoji sequence stays one cluster of width 2.
  const std::string family = "\xF0\x9F\x91\xA8\xE2\x80\x8D\xF0\x9F\x91\xA9\xE2\x80\x8D\xF0\x9F\x91\xA7";
  CHECK_EQ(measure_text_width(family), 2);
  o.width = 2;
  CHECK_EQ(joined(wrap_text(family, o).lines), family);
  CHECK_EQ(joined(wrap_text(family + family, o).lines), family + "|" + family);

  // Width overflow only when a single cluster is wider than the width.
  o.width = 1;
  CHECK_EQ(joined(wrap_text("あい", o).lines), std::string("あ|い"));

  // Invalid options.
  WrapOptions bad;
  bad.width = 0;
  CHECK_THROWS(wrap_text("x", bad), std::invalid_argument);
  bad.width = -3;
  CHECK_THROWS(wrap_text("x", bad), std::invalid_argument);
  bad.width = 5;
  bad.max_lines = -1;
  CHECK_THROWS(wrap_text("x", bad), std::invalid_argument);
}

// ===========================================================================
// Line wrapping: CJK, kinsoku, mixed, truncation
// ===========================================================================
void test_line_wrap_cjk() {
  WrapOptions o;
  o.width = 10;
  WrapResult r = wrap_text("あいうえおかきくけこ", o);
  CHECK_EQ(joined(r.lines), std::string("あいうえお|かきくけこ"));
  o.width = 8;
  CHECK_EQ(joined(wrap_text("あいうえおかきくけこ", o).lines),
           std::string("あいうえ|おかきく|けこ"));

  // Closing punctuation never starts a line.
  o.width = 8;
  CHECK_EQ(joined(wrap_text("あいう。えお", o).lines),
           std::string("あいう。|えお"));
  o.width = 6;
  CHECK_EQ(joined(wrap_text("あいう。えお", o).lines),
           std::string("あい|う。え|お"));
  // Opening bracket never ends a line.
  o.width = 6;
  CHECK_EQ(joined(wrap_text("あ「いう」え", o).lines),
           std::string("あ「い|う」え"));
  // Consecutive closers stay together.
  o.width = 4;
  CHECK_EQ(joined(wrap_text("あ。」い", o).lines),
           std::string("あ。」|い"));
  // Small kana and prolonged sound mark never start a line.
  o.width = 4;
  CHECK_EQ(joined(wrap_text("きょう", o).lines), std::string("きょ|う"));
  o.width = 4;
  CHECK_EQ(joined(wrap_text("コーヒー", o).lines), std::string("コー|ヒー"));
  // Chinese punctuation.
  o.width = 6;
  CHECK_EQ(joined(wrap_text("你好，世界！", o).lines),
           std::string("你好，|世界！"));
  o.width = 4;
  CHECK_EQ(joined(wrap_text("你好，世界", o).lines),
           std::string("你|好，|世界"));
  // Korean syllables break without spaces.
  o.width = 8;
  CHECK_EQ(joined(wrap_text("안녕하세요세계", o).lines),
           std::string("안녕하세|요세계"));

  // Mixed Latin + CJK without spaces.
  o.width = 8;
  CHECK_EQ(joined(wrap_text("Hello世界", o).lines),
           std::string("Hello世|界"));
  o.width = 6;
  CHECK_EQ(joined(wrap_text("Hello世界", o).lines),
           std::string("Hello|世界"));
  o.width = 10;
  CHECK_EQ(joined(wrap_text("Drunken 世界 test", o).lines),
           std::string("Drunken 世|界 test"));
  // Emoji behave as wide breakable characters.
  o.width = 4;
  CHECK_EQ(joined(wrap_text("あ😀い", o).lines), std::string("あ😀|い"));
  // NBSP glues CJK characters together (no break across NBSP).
  o.width = 2;
  CHECK_EQ(joined(wrap_text("あ\xC2\xA0" "い", o).lines),
           std::string("あ\xC2\xA0" "い"));

  // Width invariant across a varied corpus (no truncation).
  const char* samples[] = {
      "The quick brown fox jumps over the lazy dog.",
      "あいうえおかきくけこ。さしすせそ「たちつてと」",
      "你好，世界！这是一个合成的测试句子。",
      "안녕하세요 세계 여러분 반갑습니다",
      "Mixed 日本語 and English well-known text 1234567890",
      "Supercalifragilisticexpialidocious",
      "line one\nline two is a bit longer\n\nline four",
  };
  for (int width = 1; width <= 24; ++width) {
    WrapOptions opts;
    opts.width = width;
    for (const char* sample : samples) {
      const WrapResult res = wrap_text(sample, opts);
      CHECK(!res.lines.empty());
      for (const std::string& line : res.lines) {
        if (measure_text_width(line) > width) {
          // Overflow is only allowed when the line has no legal break point
          // inside it: a single cluster wider than `width`, or an atomic
          // kinsoku/glue run such as "こ。", "「た", "と」", "g." or "あ\u00A0い".
          const std::vector<char32_t> cps = utf8_decode(line);
          bool has_legal_break = false;
          for (size_t i = 1; i < cps.size(); ++i) {
            const char32_t prev = cps[i - 1];
            const char32_t next = cps[i];
            const bool forbidden = is_glue_char(prev) || is_no_line_end(prev) ||
                                   is_glue_char(next) || is_no_line_start(next) ||
                                   is_hyphen_break(next);
            if (!forbidden) {
              has_legal_break = true;
              break;
            }
          }
          CHECK(!has_legal_break);
        }
      }
      // No line starts with forbidden punctuation (unless the original
      // paragraph itself begins with it, or it is glued by NBSP).
      for (size_t li = 0; li < res.lines.size(); ++li) {
        const std::string& line = res.lines[li];
        if (line.empty() || li == 0) {
          continue;
        }
        const std::vector<char32_t> cps = utf8_decode(line);
        if (!cps.empty()) {
          CHECK(!is_no_line_start(cps.front()));
        }
      }
    }
  }

  // Truncation with ellipsis.
  o = WrapOptions();
  o.width = 10;
  o.max_lines = 2;
  r = wrap_text("one two three four five", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("one two|three fou…"));

  o.max_lines = 3;
  r = wrap_text("one two three four five", o);
  CHECK(!r.truncated);
  CHECK_EQ(joined(r.lines), std::string("one two|three four|five"));

  o.max_lines = 1;
  o.width = 10;
  o.ellipsis = "...";
  r = wrap_text("Hello wonderful world", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("Hello..."));

  // Ellipsis with ambiguous wide width.
  o.width = 4;
  o.max_lines = 1;
  o.ellipsis = "…";
  o.ambiguous_width = AmbiguousWidth::Wide;
  r = wrap_text("ab cd ef", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("ab…"));
  o.ambiguous_width = AmbiguousWidth::Narrow;

  // Ellipsis wider than the line width is itself truncated to fit.
  o.width = 1;
  o.max_lines = 1;
  o.ellipsis = "...";
  r = wrap_text("abcdef", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("."));
  o.ellipsis = "";
  r = wrap_text("abcdef", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("a"));

  // CJK truncation: ellipsis counts as a narrow column with default settings.
  o.width = 8;
  o.max_lines = 1;
  o.ellipsis = "…";
  r = wrap_text("あいうえおかきくけこ", o);
  CHECK(r.truncated);
  // First line is あいうえ (8 cols); trim until width<=7: あいう (6) + … (1).
  CHECK_EQ(joined(r.lines), std::string("あいう…"));

  // Truncation across paragraphs.
  o.width = 10;
  o.max_lines = 2;
  o.ellipsis = "…";
  r = wrap_text("a\nb\nc\nd", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("a|b…"));

  // Truncation after hard-split long word.
  o.width = 4;
  o.max_lines = 2;
  o.ellipsis = "~";
  r = wrap_text("abcdefghij", o);
  CHECK(r.truncated);
  CHECK_EQ(joined(r.lines), std::string("abcd|efg~"));

  // wrap_text_string convenience and custom separator.
  o = WrapOptions();
  o.width = 5;
  CHECK_EQ(wrap_text_string("Hello world", o), std::string("Hello\nworld"));
  CHECK_EQ(join_lines({"a", "b", "c"}, "/"), std::string("a/b/c"));
}

// ===========================================================================
// Fixture end-to-end sanity (JSON and CSV)
// ===========================================================================
std::string read_fixture_bytes(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

void test_fixture_integration() {
  // Byte-for-byte round trip of the artifacts generated by
  // tools/text/loc_import.py (proves Python and C++ canonical renderers agree).
  const LocTable json_only = LocTable::load_json_file(kFixtureDir + "/sample.loc.json");
  CHECK_EQ(json_only.to_json(),
           read_fixture_bytes(kFixtureDir + "/sample.loc.json"));
  const LocTable csv_only = LocTable::load_csv_file(kFixtureDir + "/sample.loc.csv");
  CHECK_EQ(csv_only.to_csv(),
           read_fixture_bytes(kFixtureDir + "/sample.loc.csv"));

  Localizer loc;
  loc.load_json_file(kFixtureDir + "/sample.loc.json");
  loc.load_csv_file(kFixtureDir + "/sample.loc.csv");
  CHECK_EQ(loc.table().entries().size(), size_t(5));
  CHECK_EQ(loc.lookup("UI.HUD.SCORE", "ko").text, std::string("점수: {score}"));
  CHECK_EQ(loc.lookup("UI.HUD.SCORE", "fr").text, std::string("Score : {score}"));
  CHECK_EQ(loc.lookup("UI.NOTE.NULL", "ja").text, std::string("合成メモ"));
  FormatArgs args;
  args.set("player", "Synthetic").set("count", "3");
  FormatKeyResult f = loc.format_key("UI.DIALOG.GREET", args, "ja");
  CHECK_EQ(f.format.text,
           std::string("Syntheticさん、こんにちは！コインは3枚です。"));
  WrapOptions wrap;
  wrap.width = 10;
  wrap.max_lines = 2;
  const WrapResult wrapped = wrap_text(f.format.text, wrap);
  CHECK_EQ(wrapped.lines.size(), size_t(2));
  CHECK(wrapped.truncated);
  CHECK(wrapped.lines.back().find("…") != std::string::npos);
  for (const std::string& line : wrapped.lines) {
    CHECK(measure_text_width(line) <= 10);
  }
}

// ===========================================================================
// Compact table format (dg-loc-compact v1)
// ===========================================================================
void test_loc_table_compact() {
  const std::string canonical_bytes =
      read_fixture_bytes(kFixtureDir + "/sample.loc.json");
  const std::string compact_bytes =
      read_fixture_bytes(kFixtureDir + "/sample.loc.compact.json");
  CHECK(!compact_bytes.empty());

  const LocTable from_canonical =
      LocTable::parse_json(canonical_bytes, "sample.loc.json");
  CHECK_EQ(from_canonical.to_compact_json(), compact_bytes);

  const LocTable from_compact =
      LocTable::parse_compact_json(compact_bytes, "sample.loc.compact.json");
  CHECK_EQ(from_compact.to_json(), canonical_bytes);
  CHECK_EQ(from_compact.to_compact_json(), compact_bytes);
  CHECK(from_compact == from_canonical);
  CHECK_EQ(from_compact.default_language(), std::string("en"));
  CHECK_EQ(join_lines(from_compact.languages(), ","),
           std::string("en,fr,ja,ko,zh-Hans"));
  CHECK_EQ(from_compact.fallbacks().size(), size_t(2));
  CHECK_EQ(from_compact.fallbacks().at("ko").size(), size_t(2));
  CHECK_EQ(from_compact.fallbacks().at("zh-Hans")[0], std::string("en"));
  CHECK_EQ(*from_compact.find_translation("UI.NOTE.EMPTY", "en"),
           std::string(""));
  CHECK(from_compact.find_translation("UI.NOTE.NULL", "en") == nullptr);
  CHECK(from_compact.find_translation("UI.NOTE.NULL", "ja") != nullptr);

  // Localizer compact loaders (inline and file).
  Localizer inline_loc;
  inline_loc.load_compact_json(compact_bytes, "sample.compact.json");
  CHECK_EQ(inline_loc.table().entries().size(), size_t(5));
  CHECK_EQ(inline_loc.lookup("UI.HUD.SCORE", "fr").text,
           std::string("Score : {score}"));
  Localizer file_loc;
  file_loc.load_compact_json_file(kFixtureDir + "/sample.loc.compact.json");
  FormatArgs args;
  args.set("player", "P").set("count", "2");
  const FormatKeyResult formatted =
      file_loc.format_key("UI.DIALOG.GREET", args, "en");
  CHECK(formatted.lookup.found);
  CHECK(formatted.format.ok);
  CHECK_EQ(formatted.format.text,
           std::string("Hello, P! You have 2 coins."));

  LocalizerOptions empty_opts;
  empty_opts.missing_policy = MissingKeyPolicy::EmptyString;
  empty_opts.record_missing_keys = false;
  Localizer missing_loc(empty_opts);
  missing_loc.load_compact_json(compact_bytes);
  const LookupResult miss = missing_loc.lookup("UI.NOPE", "en");
  CHECK(!miss.found);
  CHECK_EQ(miss.text, std::string(""));
  CHECK(missing_loc.missing_keys().empty());

  // Semantics of missing translations, present empty strings and fallbacks.
  const char* kCustom = R"({
    "format": "dg-loc-compact",
    "version": 1,
    "default_language": "en",
    "languages": ["en", "fr", "ja"],
    "fallback": {"fr": ["en"]},
    "strings": ["", "Start", "開始"],
    "entries": {
      "UI.ALLMISSING": [-1, -1, -1],
      "UI.EMPTY": [0, -1, -1],
      "UI.START": [1, -1, 2]
    }
  })";
  const LocTable custom = LocTable::parse_compact_json(kCustom, "custom");
  CHECK(custom.has_key("UI.ALLMISSING"));
  CHECK(custom.find_translation("UI.ALLMISSING", "en") == nullptr);
  CHECK_EQ(*custom.find_translation("UI.EMPTY", "en"), std::string(""));
  CHECK_EQ(*custom.find_translation("UI.START", "ja"), std::string("開始"));
  CHECK(custom.find_translation("UI.START", "fr") == nullptr);
  CHECK_EQ(custom.fallbacks().at("fr")[0], std::string("en"));
  CHECK_EQ(join_lines(custom.languages(), ","), std::string("en,fr,ja"));
  const LocTable custom_reparsed =
      LocTable::parse_compact_json(custom.to_compact_json(), "recompacted");
  CHECK(custom_reparsed == custom);
  CHECK_EQ(custom_reparsed.to_json(), custom.to_json());
  CHECK_EQ(custom_reparsed.to_compact_json(), custom.to_compact_json());

  const std::string minimal_compact =
      R"({"format":"dg-loc-compact","version":1,"default_language":"en",)"
      R"("languages":["en"],"strings":[],"entries":{}})";
  const LocTable minimal = LocTable::parse_compact_json(minimal_compact);
  CHECK(minimal.entries().empty());
  CHECK(minimal.to_compact_json().find("\"strings\": []") !=
        std::string::npos);
  CHECK(minimal.to_compact_json().find("\"entries\": {}") !=
        std::string::npos);
  CHECK(LocTable::parse_compact_json(minimal.to_compact_json()) == minimal);
  CHECK_EQ(LocTable::parse_json(minimal.to_json()).to_json(),
           minimal.to_json());

  auto expect_compact_error = [&](const std::string& text,
                                  const char* needle) {
    CHECK_THROWS_CONTAINS(LocTable::parse_compact_json(text, "bad.compact"),
                          LocError, needle);
  };
  expect_compact_error(
      R"({"format":"dg-loc","version":1,"default_language":"en","languages":["en"],"strings":[],"entries":{}})",
      "format");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":2,"default_language":"en","languages":["en"],"strings":[],"entries":{}})",
      "version");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"entries":{}})",
      "missing required field \"strings\"");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["ja"],"strings":[],"entries":{}})",
      "default_language");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en","ja"],"strings":["x"],"entries":{"K":[0]}})",
      "indices");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":["x"],"entries":{"K":[1]}})",
      "out of range");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":["x"],"entries":{"K":[-2]}})",
      "out of range");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":["x"],"entries":{"K":[0.5]}})",
      "integer");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":["x"],"entries":{"K":["0"]}})",
      "integer");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":[],"entries":{},"extra":1})",
      "unknown top-level field");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"fallback":{"fr":["en"]},"strings":[],"entries":{}})",
      "not listed in \"languages\"");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":[1],"entries":{}})",
      "must contain only strings");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":["x"],"entries":{"bad key ":[0]}})",
      "key");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"strings":["x"],"entries":{"K":[0],"K":[0]}})",
      "duplicate");
  expect_compact_error(
      R"({"format":"dg-loc-compact","version":1,"default_language":"en","languages":["en"],"fallback":{"en":["en"]},"strings":[],"entries":{}})",
      "itself");
}

// ===========================================================================
// Placeholder scanning and whole-table validation
// ===========================================================================
void test_placeholder_validation() {
  const PlaceholderScan ok = scan_placeholders(
      "Hello {name}, {0}/{1} and {{literal}} { name }");
  CHECK(ok.ok);
  CHECK(ok.errors.empty());
  CHECK_EQ(ok.occurrences, size_t(4));
  CHECK_EQ(ok.placeholders.size(), size_t(3));
  CHECK_EQ(ok.placeholders[0], std::string("{0}"));
  CHECK_EQ(ok.placeholders[1], std::string("{1}"));
  CHECK_EQ(ok.placeholders[2], std::string("{name}"));

  const PlaceholderScan escaped =
      scan_placeholders("Literal {{braces}} and }} only");
  CHECK(escaped.ok);
  CHECK_EQ(escaped.occurrences, size_t(0));
  CHECK(escaped.placeholders.empty());

  const PlaceholderScan unclosed = scan_placeholders("open {name");
  CHECK(!unclosed.ok);
  CHECK_EQ(unclosed.errors.size(), size_t(1));
  CHECK(unclosed.errors[0].find("unclosed") != std::string::npos);
  CHECK(unclosed.errors[0].find("byte offset 5") != std::string::npos);

  const PlaceholderScan empty = scan_placeholders("empty {}");
  CHECK(!empty.ok);
  CHECK(empty.errors[0].find("empty placeholder") != std::string::npos);
  CHECK(empty.errors[0].find("byte offset 6") != std::string::npos);

  const PlaceholderScan leading = scan_placeholders("{01}");
  CHECK(!leading.ok);
  CHECK(leading.errors[0].find("invalid positional placeholder") !=
        std::string::npos);

  const PlaceholderScan bad_name = scan_placeholders("{1bad}");
  CHECK(!bad_name.ok);
  CHECK(bad_name.errors[0].find("invalid placeholder name") !=
        std::string::npos);

  const PlaceholderScan unmatched = scan_placeholders("tail }");
  CHECK(!unmatched.ok);
  CHECK(unmatched.errors[0].find("unmatched '}'") != std::string::npos);
  CHECK(unmatched.errors[0].find("byte offset 5") != std::string::npos);

  // Offsets are byte offsets, matching the C++ scanner.
  const PlaceholderScan utf8_bad = scan_placeholders("あ{bad!}");
  CHECK(!utf8_bad.ok);
  CHECK(utf8_bad.errors[0].find("byte offset 3") != std::string::npos);
  const PlaceholderScan utf8_ok = scan_placeholders("あ{名前}");
  CHECK(!utf8_ok.ok);  // placeholder names are ASCII-only
  const PlaceholderScan nested = scan_placeholders("a {b {c}}");
  CHECK(!nested.ok);
  CHECK(nested.errors[0].find("unclosed or nested") != std::string::npos);

  const char* kAuditJson = R"({
    "format": "dg-loc",
    "version": 1,
    "default_language": "en",
    "languages": ["en", "fr", "ja"],
    "entries": {
      "UI.A": {
        "en": "Hi {name} {1}",
        "fr": "Salut {name}",
        "ja": "こんにちは {name} {0}"
      },
      "UI.B": {
        "en": "No placeholders",
        "fr": "Aucun"
      },
      "UI.C": {
        "en": "Broken {",
        "fr": "Casse {",
        "ja": "壊れ {"
      }
    }
  })";
  const LocTable audit_table = LocTable::parse_json(kAuditJson, "audit");
  const PlaceholderAudit audit = audit_placeholders(audit_table);
  CHECK(!audit.ok());
  CHECK_EQ(audit.keys_checked, size_t(3));
  CHECK_EQ(audit.values_checked, size_t(8));
  CHECK_EQ(audit.keys_with_placeholders, size_t(1));
  CHECK_EQ(audit.placeholder_occurrences, size_t(5));
  CHECK_EQ(audit.syntax_error_count, size_t(3));
  CHECK_EQ(audit.mismatch_count, size_t(2));
  CHECK_EQ(audit.issues.size(), size_t(5));
  CHECK_EQ(audit.issues[0].key, std::string("UI.A"));
  CHECK_EQ(audit.issues[0].language, std::string("fr"));
  CHECK_EQ(audit.issues[0].kind, std::string("mismatch"));
  CHECK(audit.issues[0].message.find("differs from reference language \"en\"") !=
        std::string::npos);
  CHECK(audit.issues[0].message.find("{1}, {name}") != std::string::npos);
  CHECK_EQ(audit.issues[1].language, std::string("ja"));
  CHECK_EQ(audit.issues[1].kind, std::string("mismatch"));
  CHECK(audit.issues[1].message.find("{0}, {name}") != std::string::npos);
  CHECK_EQ(audit.issues[2].key, std::string("UI.C"));
  CHECK_EQ(audit.issues[2].language, std::string("en"));
  CHECK_EQ(audit.issues[2].kind, std::string("syntax"));
  CHECK(audit.issues[2].message.find("byte offset 7") != std::string::npos);
  CHECK_EQ(audit.issues[3].language, std::string("fr"));
  CHECK(audit.issues[3].message.find("byte offset 6") != std::string::npos);
  CHECK_EQ(audit.issues[4].language, std::string("ja"));
  CHECK(audit.issues[4].message.find("byte offset 7") != std::string::npos);

  const LocTable sample =
      LocTable::load_json_file(kFixtureDir + "/sample.loc.json");
  const PlaceholderAudit sample_audit = audit_placeholders(sample);
  CHECK(sample_audit.ok());
  CHECK_EQ(sample_audit.keys_checked, size_t(5));
  CHECK_EQ(sample_audit.values_checked, size_t(13));
  CHECK_EQ(sample_audit.keys_with_placeholders, size_t(2));
  CHECK_EQ(sample_audit.placeholder_occurrences, size_t(9));
  CHECK_EQ(sample_audit.issues.size(), size_t(0));
}

// ===========================================================================
// Real extracted localization subset integration
// ===========================================================================
void test_real_extracted_data() {
  const std::string subset_path =
      kRepoRoot + "/data/text/localization_extract_subset.compact.json";
  const std::string subset_bytes = read_fixture_bytes(subset_path);
  CHECK(!subset_bytes.empty());

  const LocTable table =
      LocTable::parse_compact_json(subset_bytes, subset_path);
  CHECK_EQ(table.to_compact_json(), subset_bytes);
  CHECK_EQ(table.default_language(), std::string("en"));
  CHECK_EQ(table.entries().size(), size_t(39));
  CHECK_EQ(table.languages().size(), size_t(15));
  CHECK_EQ(join_lines(table.languages(), ","),
           std::string("de,en,es,es-419,fr,it,ja,ko,pl,pt-BR,ru,th,tr,"
                       "zh-Hans,zh-Hant"));
  CHECK(table.fallbacks().empty());

  size_t total_values = 0;
  bool all_have_15 = true;
  for (const auto& kv : table.entries()) {
    total_values += kv.second.translations.size();
    if (kv.second.translations.size() != 15) {
      all_have_15 = false;
    }
  }
  CHECK_EQ(total_values, size_t(585));
  CHECK(all_have_15);
  CHECK(table.to_json().find("\"format\": \"dg-loc\"") != std::string::npos);
  const LocTable reparsed = LocTable::parse_json(table.to_json(), "reparsed");
  CHECK(reparsed == table);
  CHECK_EQ(reparsed.to_compact_json(), subset_bytes);

  auto expect_text = [&](const char* key, const char* lang,
                         const char* expected) {
    const std::string* actual = table.find_translation(key, lang);
    CHECK(actual != nullptr);
    if (actual != nullptr) {
      CHECK_EQ(*actual, std::string(expected));
    }
  };

  // One real key (boot notice) across all 15 extracted languages.
  const char* kStartup = "SYS_STARTUP.SYS_STARTUP_000";
  expect_text(kStartup, "de", "Vertrag geschlossen.");
  expect_text(kStartup, "en", "Pact sealed.");
  expect_text(kStartup, "es", "Contrato cerrado.");
  expect_text(kStartup, "es-419", "Pacto sellado.");
  expect_text(kStartup, "fr", "Pacte conclu.");
  expect_text(kStartup, "it", "Contratto stipulato.");
  expect_text(kStartup, "ja", "契約成立。");
  expect_text(kStartup, "ko", "계약 성립.");
  expect_text(kStartup, "pl", "Umowa zawarta.");
  expect_text(kStartup, "pt-BR", "Contrato firmado.");
  expect_text(kStartup, "ru", "Контракт заключён.");
  expect_text(kStartup, "th", "สัญญาเสร็จสมบูรณ์");
  expect_text(kStartup, "tr", "Anlaşma tamam.");
  expect_text(kStartup, "zh-Hans", "契约已成。");
  expect_text(kStartup, "zh-Hant", "契約成立。");

  // Language menu labels.
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_000", "en", "English");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_010", "en", "日本語");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_020", "en", "简体中文");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_030", "en", "繁體中文");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_040", "en", "한국어");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_050", "en", "Русский");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_060", "en", "Français");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_070", "en", "Deutsch");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_080", "en",
              "Español (España)");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_090", "en",
              "Español (Latinoamérica)");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_100", "en", "Italiano");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_110", "en",
              "Português (Brasil)");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_120", "en", "Polski");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_130", "en", "Türkçe");
  expect_text("SYS_05BTN_LNG.SYS_05BTN_LNG_140", "en", "ไทย");

  // Placeholder keys and trailing-whitespace / newline / quote anomalies.
  expect_text("SYS_05BTN_MNU.SYS_05BTN_MNU_051", "en",
              "Required Intoxication: {0}");
  expect_text("SYS_05BTN_MNU.SYS_05BTN_MNU_051", "ja",
              "必要酔い度：{0}");
  expect_text("SYS_05BTN_MNU.SYS_05BTN_MNU_051", "de",
              "Benötigter Trunkenheitsgrad: {0}");
  expect_text("SYS_05BTN_TURN.SYS_05BTN_TURN_000", "fr", "Niveau {0}");
  expect_text("SYS_05BTN_TURN.SYS_05BTN_TURN_010", "de", "Runde {0}");
  expect_text("SYS_VERSION.SYS_VERSION_000", "en", "Ver.1.0.2");
  expect_text("SYS_VERSION.SYS_VERSION_DEMO_000", "en", "DEMO");
  expect_text("SYS_VERSION.SYS_VERSION_DEMO_000", "ja", "DEMO ");
  expect_text(
      "DEMO_LAST.DEMO_LAST_EXPLANATION", "en",
      "Thank you for playing the demo.\nThe story ends here, but you can "
      "keep toasting with Femme Soule.");
  expect_text(
      "DEMO_LAST.DEMO_LAST_EXPLANATION", "ja",
      "デモ版をプレイいただきありがとうございます。\nストーリーは終わりです"
      "がファムとの乾杯は続けられます。\n");
  expect_text(
      "SYS_00TRK.SYS_00TRK_01_02", "en",
      "Light a fire to check the contents of a glass.\n30% chance to check "
      "another random glass.");
  expect_text(
      "SYS_00TRK.SYS_00TRK_01_02", "ja",
      "火をつけて、グラスひとつの中身を確認する\n30%の確率でランダムにもう"
      "ひとつ確認する");
  const std::string* select_ja = table.find_translation(
      "SYS_SELECT.SYS_SELECT_DIFFICULTY_01_TEXT", "ja");
  CHECK(select_ja != nullptr);
  if (select_ja != nullptr) {
    CHECK(!select_ja->empty());
    CHECK_EQ(select_ja->back(), '\n');
  }
  const std::string* quote_ru = table.find_translation(
      "BAR_F_START.BAR_F_START010_PHASE000_050", "ru");
  CHECK(quote_ru != nullptr);
  if (quote_ru != nullptr) {
    CHECK(quote_ru->find("\"жить\"") != std::string::npos);
  }

  // Localizer: formatting, fallback selection, region truncation.
  Localizer loc;
  loc.load_compact_json_file(subset_path);
  FormatArgs pos_args;
  pos_args.add("42");
  const FormatKeyResult formatted =
      loc.format_key("SYS_05BTN_MNU.SYS_05BTN_MNU_051", pos_args, "ja");
  CHECK(formatted.lookup.found);
  CHECK_EQ(formatted.lookup.resolved_language, std::string("ja"));
  CHECK(formatted.format.ok);
  CHECK_EQ(formatted.format.text, std::string("必要酔い度：42"));
  const FormatKeyResult missing_arg =
      loc.format_key("SYS_05BTN_MNU.SYS_05BTN_MNU_051", FormatArgs(), "en");
  CHECK(!missing_arg.format.ok);
  CHECK(!missing_arg.format.errors.empty());
  CHECK_EQ(missing_arg.format.text,
           std::string("Required Intoxication: {0}"));

  const LookupResult es_mx = loc.lookup(kStartup, "es-MX");
  CHECK(es_mx.found);
  CHECK_EQ(es_mx.requested_language, std::string("es-MX"));
  CHECK_EQ(es_mx.resolved_language, std::string("es"));
  CHECK_EQ(es_mx.fallback_index, size_t(1));
  CHECK_EQ(es_mx.text, std::string("Contrato cerrado."));

  const LookupResult es_es = loc.lookup(kStartup, "es-ES");
  CHECK_EQ(es_es.resolved_language, std::string("es"));
  CHECK_EQ(es_es.fallback_index, size_t(1));

  const LookupResult zh_cn = loc.lookup(kStartup, "zh-Hans-CN");
  CHECK_EQ(zh_cn.resolved_language, std::string("zh-Hans"));
  CHECK_EQ(zh_cn.fallback_index, size_t(1));
  CHECK_EQ(zh_cn.text, std::string("契约已成。"));

  const LookupResult zh_tw = loc.lookup(kStartup, "zh-Hant-TW");
  CHECK_EQ(zh_tw.resolved_language, std::string("zh-Hant"));
  CHECK_EQ(zh_tw.fallback_index, size_t(1));
  CHECK_EQ(zh_tw.text, std::string("契約成立。"));

  const LookupResult pt_pt = loc.lookup(kStartup, "pt-PT");
  CHECK_EQ(pt_pt.resolved_language, std::string("en"));
  CHECK_EQ(pt_pt.fallback_index, size_t(2));
  CHECK_EQ(pt_pt.text, std::string("Pact sealed."));

  LocalizerOptions pt_options;
  pt_options.fallbacks["pt-PT"] = std::vector<std::string>{"pt-BR"};
  Localizer pt_loc(pt_options);
  pt_loc.load_compact_json_file(subset_path);
  const LookupResult pt_fallback = pt_loc.lookup(kStartup, "pt-PT");
  CHECK(pt_fallback.found);
  CHECK_EQ(pt_fallback.resolved_language, std::string("pt-BR"));
  CHECK_EQ(pt_fallback.fallback_index, size_t(1));
  CHECK_EQ(pt_fallback.text, std::string("Contrato firmado."));

  // Partial translation patch: a key present only in en/ja falls back to the
  // default language, while an exact language still resolves directly.
  LocTable partial = table;
  CHECK(partial.remove_key("SYS_VERSION.SYS_VERSION_000"));
  partial.set_translation("SYS_VERSION.SYS_VERSION_000", "en", "Ver.1.0.2");
  partial.set_translation("SYS_VERSION.SYS_VERSION_000", "ja", "Ver.1.0.2");
  Localizer partial_loc;
  partial_loc.add_table(partial);
  const LookupResult fr_fallback =
      partial_loc.lookup("SYS_VERSION.SYS_VERSION_000", "fr");
  CHECK(fr_fallback.found);
  CHECK_EQ(fr_fallback.resolved_language, std::string("en"));
  CHECK_EQ(fr_fallback.fallback_index, size_t(1));
  CHECK_EQ(fr_fallback.text, std::string("Ver.1.0.2"));
  const LookupResult ja_exact =
      partial_loc.lookup("SYS_VERSION.SYS_VERSION_000", "ja");
  CHECK_EQ(ja_exact.resolved_language, std::string("ja"));
  CHECK_EQ(ja_exact.fallback_index, size_t(0));

  // Missing key handling and policies.
  const LookupResult miss = loc.lookup("SYS_NOT_A_REAL_KEY", "ja");
  CHECK(!miss.found);
  CHECK_EQ(miss.text, std::string("SYS_NOT_A_REAL_KEY"));
  CHECK_EQ(miss.resolved_language, std::string(""));
  CHECK_EQ(miss.resolved_key, std::string("SYS_NOT_A_REAL_KEY"));
  CHECK_EQ(loc.missing_keys().count("SYS_NOT_A_REAL_KEY"), size_t(1));
  const FormatKeyResult miss_format =
      loc.format_key("SYS_NOT_A_REAL_KEY", pos_args, "ja");
  CHECK(!miss_format.lookup.found);
  CHECK(miss_format.format.ok);
  CHECK_EQ(miss_format.format.text, std::string("SYS_NOT_A_REAL_KEY"));

  LocalizerOptions empty_options;
  empty_options.missing_policy = MissingKeyPolicy::EmptyString;
  empty_options.record_missing_keys = false;
  Localizer empty_loc(empty_options);
  empty_loc.load_compact_json_file(subset_path);
  const LookupResult empty_miss = empty_loc.lookup("SYS_NOT_A_REAL_KEY", "ja");
  CHECK(!empty_miss.found);
  CHECK_EQ(empty_miss.text, std::string(""));
  CHECK(empty_loc.missing_keys().empty());

  // Unqualified keys used by boot/UI metadata resolve uniquely when enabled.
  CHECK(!loc.has_key("SYS_STARTUP_000"));
  LocalizerOptions bare_options;
  bare_options.resolve_bare_keys = true;
  Localizer bare(bare_options);
  bare.load_compact_json_file(subset_path);
  CHECK(bare.has_key("SYS_STARTUP_000"));
  CHECK(bare.has_key("SYS_05BTN_LNG_020"));
  CHECK(!bare.has_key("NOPE_NOT_A_KEY"));
  const LookupResult bare_startup = bare.lookup("SYS_STARTUP_000", "en");
  CHECK(bare_startup.found);
  CHECK_EQ(bare_startup.key, std::string("SYS_STARTUP_000"));
  CHECK_EQ(bare_startup.resolved_key,
           std::string("SYS_STARTUP.SYS_STARTUP_000"));
  CHECK_EQ(bare_startup.text, std::string("Pact sealed."));
  const LookupResult bare_lng = bare.lookup("SYS_05BTN_LNG_020", "en");
  CHECK_EQ(bare_lng.text, std::string("简体中文"));
  CHECK_EQ(bare.lookup("SYS_05BTN.LNG_MISSING", "en").resolved_key,
           std::string("SYS_05BTN.LNG_MISSING"));
  const char* kAmbiguous = R"({
    "format": "dg-loc",
    "version": 1,
    "default_language": "en",
    "languages": ["en"],
    "entries": {"A.DUP": {"en": "A"}, "B.DUP": {"en": "B"}}
  })";
  Localizer ambiguous(bare_options);
  ambiguous.load_json(kAmbiguous, "ambiguous");
  const LookupResult dup = ambiguous.lookup("DUP", "en");
  CHECK(!dup.found);
  CHECK_EQ(dup.resolved_key, std::string("DUP"));
  CHECK_EQ(ambiguous.lookup("A.DUP", "en").text, std::string("A"));
  CHECK_EQ(ambiguous.lookup("B.DUP", "en").text, std::string("B"));

  // Real subset placeholder audit.
  const PlaceholderAudit audit = audit_placeholders(table);
  CHECK(audit.ok());
  CHECK(audit.issues.empty());
  CHECK_EQ(audit.keys_checked, size_t(39));
  CHECK_EQ(audit.values_checked, size_t(585));
  CHECK_EQ(audit.keys_with_placeholders, size_t(3));
  CHECK_EQ(audit.placeholder_occurrences, size_t(45));
  CHECK_EQ(audit.syntax_error_count, size_t(0));
  CHECK_EQ(audit.mismatch_count, size_t(0));
}

void run_test(const char* name, void (*fn)()) {
  const int before_failures = g_failures;
  const int before_checks = g_checks;
  try {
    fn();
  } catch (const std::exception& e) {
    ++g_failures;
    std::cout << "  UNCAUGHT EXCEPTION in " << name << ": " << e.what() << "\n";
  } catch (...) {
    ++g_failures;
    std::cout << "  UNCAUGHT UNKNOWN EXCEPTION in " << name << "\n";
  }
  const int checks = g_checks - before_checks;
  const int failures = g_failures - before_failures;
  std::cout << (failures == 0 ? "[ OK ] " : "[FAIL] ") << name << " ("
            << checks << " checks, " << failures << " failures)\n";
}

}  // namespace

int main() {
  run_test("utf8", test_utf8);
  run_test("unicode_props", test_unicode_props);
  run_test("language_tags", test_language_tags);
  run_test("json_parser", test_json_parser);
  run_test("loc_table_json", test_loc_table_json);
  run_test("loc_table_csv", test_loc_table_csv);
  run_test("loc_table_helpers", test_loc_table_helpers);
  run_test("loc_table_compact", test_loc_table_compact);
  run_test("language_fallback", test_language_fallback);
  run_test("fallback_rules", test_fallback_rules);
  run_test("localizer_loading", test_localizer_loading);
  run_test("placeholder_format", test_placeholder_format);
  run_test("placeholder_validation", test_placeholder_validation);
  run_test("line_wrap_latin", test_line_wrap_latin);
  run_test("line_wrap_cjk", test_line_wrap_cjk);
  run_test("fixture_integration", test_fixture_integration);
  run_test("real_extracted_data", test_real_extracted_data);
  std::cout << "TOTAL: " << g_checks << " checks, " << g_failures
            << " failure(s)\n";
  return g_failures == 0 ? 0 : 1;
}
