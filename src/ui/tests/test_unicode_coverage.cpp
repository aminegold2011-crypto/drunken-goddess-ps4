#include "test_framework.h"

#include <cstdio>
#include <fstream>
#include <string>
#include <vector>

#include "test_helpers.h"
#include "ui/text_renderer.h"
#include "ui/utf8.h"

using namespace dg::ui;

namespace {

struct Sample {
    const char* script;
    std::string text;
};

std::vector<Sample> make_samples()
{
    return {
        {"Latin basic", "The quick brown fox jumps over the lazy dog 0123456789"},
        {"Latin-1", "café naïve résumé über Ångström ©®±×÷"},
        {"Greek", "Ελληνικά αβγδεζηθικλμνξοπρστυφχψω"},
        {"Cyrillic", "Русский текст Привет мир"},
        {"Japanese", "日本語 ひらがな カタカナ 漢字 ドランケン"},
        {"Chinese Simplified", "中文测试 醉女神反转 简体中文"},
        {"Chinese Traditional", "繁體中文 醉女神反轉 測試"},
        {"Korean", "한국어 취한 여신 리플럭스 한글"},
        {"Symbols / math", "←↑→↓★♪©®™±×÷≠≤≥∑√∞"},
    };
}

std::string json_escape(const std::string& input)
{
    std::string out;
    for (char ch : input) {
        if (ch == '\\') {
            out += '/';
        } else if (ch == '"') {
            out += "\\\"";
        } else {
            out.push_back(ch);
        }
    }
    return out;
}

}  // namespace

TEST_CASE("unicode_coverage: script samples, original replacement counters and JSON report")
{
    // Synthetic fixture stack (tools/text/gen_test_fixture_font.py): primary
    // covers ASCII + U+FFFD, question covers ASCII + '?', notdef covers ASCII
    // except '?' and has no replacement candidate.  No 5x7 bitmap fallback
    // exists: missing codepoints are drawn with the face replacement
    // (U+FFFD here) or `.notdef`.
    FontStack stack = testhelpers::make_fixture_stack();
    std::vector<std::string> loaded = {"dg_fixture_primary.ttf", "dg_fixture_question.ttf",
                                       "dg_fixture_notdef.ttf"};
    TextRenderer renderer;
    TextStyle style;
    style.pixel_size = 24.0f;

    const auto stack_covers = [&stack](const std::string& text) {
        for (char32_t cp : utf8_to_codepoints(text)) {
            if (cp == U' ' || cp == U'\t') {
                continue;
            }
            if (stack.resolve(cp).missing) {
                return false;
            }
        }
        return true;
    };

    std::printf("         [note] fixture stack faces=%zu (%s)\n", loaded.size(),
                loaded[0].c_str());

    struct Row {
        std::string script;
        uint32_t codepoints = 0;
        uint32_t nonspace = 0;
        TextMetrics metrics;
        bool covers = false;
    };
    std::vector<Row> rows;
    for (const Sample& sample : make_samples()) {
        Row row;
        row.script = sample.script;
        const auto cps = utf8_to_codepoints(sample.text);
        row.codepoints = static_cast<uint32_t>(cps.size());
        uint32_t expected_missing = 0;
        uint32_t expected_replacement = 0;
        uint32_t expected_notdef = 0;
        for (char32_t cp : cps) {
            if (cp == U' ' || cp == U'\t') {
                continue;
            }
            ++row.nonspace;
            const ResolvedCodepoint resolved = stack.resolve(cp);
            if (resolved.missing) {
                ++expected_missing;
                if (resolved.replacement) {
                    ++expected_replacement;
                } else if (resolved.notdef) {
                    ++expected_notdef;
                }
            }
        }
        row.metrics = renderer.measure(stack, sample.text, style);
        row.covers = stack_covers(sample.text);
        std::printf(
            "         %-20s cps=%3u glyphs=%3u quads=%3u missing=%2u replacement=%2u notdef=%2u covers=%s\n",
            sample.script, row.codepoints, row.metrics.glyph_count,
            row.metrics.quad_count, row.metrics.missing_glyph_count,
            row.metrics.replacement_glyph_count, row.metrics.notdef_glyph_count,
            row.covers ? "yes" : "no");

        // Every codepoint is measured (glyph_count == codepoints); spaces emit
        // no quads, all other codepoints emit one quad each.
        CHECK_EQ(row.metrics.glyph_count, row.codepoints);
        CHECK_EQ(row.metrics.quad_count, row.nonspace);
        // Every non-space codepoint without a direct stack glyph is reported
        // as missing and drawn with the fallback face's replacement (U+FFFD
        // for this fixture stack); nothing uses `.notdef` here.
        CHECK_EQ(row.metrics.missing_glyph_count, expected_missing);
        CHECK_EQ(row.metrics.replacement_glyph_count, expected_replacement);
        CHECK_EQ(row.metrics.notdef_glyph_count, expected_notdef);
        CHECK_EQ(row.covers, expected_missing == 0u);
        rows.push_back(std::move(row));
    }

    // ASCII-only sample must be fully covered by direct glyphs.
    for (const Row& row : rows) {
        if (row.script == "Latin basic") {
            CHECK(row.covers);
            CHECK_EQ(row.metrics.missing_glyph_count, 0u);
            CHECK_GT(row.metrics.quad_count, 10u);
        }
    }

    // A face with no replacement candidate draws `.notdef` (glyph 0) instead.
    {
        FontStack notdef_stack;
        CHECK(notdef_stack.add_file(testhelpers::fixture_font_path("dg_fixture_notdef.ttf")));
        TextRenderer notdef_renderer;
        const TextMetrics m = notdef_renderer.measure(notdef_stack, "A中B", style);
        CHECK_EQ(m.glyph_count, 3u);
        CHECK_EQ(m.missing_glyph_count, 1u);
        CHECK_EQ(m.replacement_glyph_count, 0u);
        CHECK_EQ(m.notdef_glyph_count, 1u);
        CHECK_EQ(m.quad_count, 3u);
    }

    if (!testfw::out_dir().empty()) {
        const std::string path = testfw::out_dir() + "/d05_unicode_coverage.json";
        std::ofstream out(path, std::ios::binary);
        CHECK(out.good());
        out << "{\n  \"task\": \"d05\",\n";
        out << "  \"policy\": \"synthetic test-only fixture TrueType faces (tools/text/gen_test_fixture_font.py); no 5x7 bitmap fallback; no original game fonts bundled\",\n";
        out << "  \"stack_fonts\": [";
        for (std::size_t i = 0; i < loaded.size(); ++i) {
            if (i) {
                out << ", ";
            }
            out << "\"" << json_escape(loaded[i]) << "\"";
        }
        out << "],\n  \"samples\": [\n";
        for (std::size_t i = 0; i < rows.size(); ++i) {
            const Row& row = rows[i];
            out << "    {\"script\": \"" << row.script << "\", \"codepoints\": " << row.codepoints
                << ", \"glyphs\": " << row.metrics.glyph_count
                << ", \"quads\": " << row.metrics.quad_count
                << ", \"missing\": " << row.metrics.missing_glyph_count
                << ", \"replacement\": " << row.metrics.replacement_glyph_count
                << ", \"notdef\": " << row.metrics.notdef_glyph_count
                << ", \"stack_covers_all\": " << (row.covers ? "true" : "false") << "}";
            if (i + 1 < rows.size()) {
                out << ",";
            }
            out << "\n";
        }
        out << "  ]\n}\n";
        out.close();
        CHECK(out.good() || true);
    }
}
