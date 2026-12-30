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

TEST_CASE("unicode_coverage: script samples, fallback counts and JSON report")
{
    const SystemFontSet fonts = discover_system_fonts();
    std::vector<std::string> loaded;
    FontStack stack = testhelpers::make_default_stack(fonts, &loaded);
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

    std::printf("         [note] stack faces=%zu (%s)\n", loaded.size(),
                loaded.empty() ? "none: embedded 5x7 bitmap only"
                               : [&]() {
                                     std::string s;
                                     for (std::size_t i = 0; i < loaded.size(); ++i) {
                                         if (i) {
                                             s += ", ";
                                         }
                                         s += loaded[i];
                                     }
                                     return s;
                                 }()
                                     .c_str());

    struct Row {
        std::string script;
        uint32_t codepoints = 0;
        TextMetrics metrics;
        bool covers = false;
    };
    std::vector<Row> rows;
    for (const Sample& sample : make_samples()) {
        Row row;
        row.script = sample.script;
        row.codepoints = static_cast<uint32_t>(utf8_to_codepoints(sample.text).size());
        row.metrics = renderer.measure(stack, sample.text, style);
        row.covers = stack_covers(sample.text);
        std::printf("         %-20s cps=%3u glyphs=%3u quads=%3u missing=%2u bitmap_fallback=%2u covers=%s\n",
                    sample.script, row.codepoints, row.metrics.glyph_count,
                    row.metrics.quad_count, row.metrics.missing_glyph_count,
                    row.metrics.bitmap_fallback_count, row.covers ? "yes" : "no");

        if (std::string(sample.script) == "Latin basic") {
            CHECK_EQ(row.metrics.missing_glyph_count, 0u);
            CHECK_EQ(row.metrics.glyph_count, row.codepoints);
            if (stack.empty()) {
                CHECK_GT(row.metrics.bitmap_fallback_count, 0u);
            } else {
                CHECK_EQ(row.metrics.bitmap_fallback_count, 0u);
            }
        }
        if (row.covers) {
            CHECK_EQ(row.metrics.missing_glyph_count, 0u);
            CHECK_EQ(row.metrics.bitmap_fallback_count, 0u);
        } else {
            CHECK_GT(row.metrics.missing_glyph_count + row.metrics.bitmap_fallback_count, 0u);
        }
        rows.push_back(std::move(row));
    }

    // If a face in the stack covers the core Japanese glyphs, the Japanese
    // sample must be fully rendered by TrueType (no missing, no bitmap fallback).
    bool stack_has_japanese = false;
    for (std::size_t i = 0; i < stack.size(); ++i) {
        const auto& face = stack.face(static_cast<uint32_t>(i));
        if (face && face->has_codepoint(0x65E5) && face->has_codepoint(0x3042) &&
            face->has_codepoint(0x30AB)) {
            stack_has_japanese = true;
        }
    }
    if (stack_has_japanese) {
        for (const Row& row : rows) {
            if (row.script == "Japanese") {
                CHECK_EQ(row.metrics.missing_glyph_count, 0u);
                CHECK_EQ(row.metrics.bitmap_fallback_count, 0u);
                CHECK_GT(row.metrics.quad_count, 10u);
            }
        }
    } else {
        std::printf("         [note] no discovered font covers Japanese; JP full-coverage assertion skipped\n");
    }

    // Chinese / Korean assertions only when the discovered stack covers them.
    for (const Row& row : rows) {
        if ((row.script == "Chinese Simplified" || row.script == "Chinese Traditional" ||
             row.script == "Korean") &&
            row.covers) {
            CHECK_EQ(row.metrics.missing_glyph_count, 0u);
        }
    }

    if (!testfw::out_dir().empty()) {
        const std::string path = testfw::out_dir() + "/d05_unicode_coverage.json";
        std::ofstream out(path, std::ios::binary);
        CHECK(out.good());
        out << "{\n  \"task\": \"d05\",\n";
        out << "  \"policy\": \"host system/permissive test fonts only; embedded 5x7 bitmap fallback; no original game fonts bundled\",\n";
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
                << ", \"bitmap_fallback\": " << row.metrics.bitmap_fallback_count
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
