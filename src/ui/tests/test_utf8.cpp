#include "test_framework.h"
#include "ui/utf8.h"

using namespace dg::ui;

TEST_CASE("utf8: decodes ASCII, 2/3/4-byte sequences and mixed text")
{
    const auto cps = utf8_to_codepoints("A\xC3\xA9\xE6\x97\xA5\xF0\x9F\x98\x80Z");
    CHECK_EQ(cps.size(), static_cast<std::size_t>(5));
    CHECK_EQ(static_cast<uint32_t>(cps[0]), 0x41u);
    CHECK_EQ(static_cast<uint32_t>(cps[1]), 0xE9u);
    CHECK_EQ(static_cast<uint32_t>(cps[2]), 0x65E5u);
    CHECK_EQ(static_cast<uint32_t>(cps[3]), 0x1F600u);
    CHECK_EQ(static_cast<uint32_t>(cps[4]), 0x5Au);

    const Utf8DecodeResult r = utf8_decode("A\xC3\xA9", 1);
    CHECK(r.valid);
    CHECK_EQ(r.length, static_cast<uint8_t>(2));
    CHECK_EQ(static_cast<uint32_t>(r.codepoint), 0xE9u);
}

TEST_CASE("utf8: invalid sequences become U+FFFD and make progress")
{
    const auto stray = utf8_to_codepoints("\x80" "A");
    CHECK_EQ(stray.size(), static_cast<std::size_t>(2));
    CHECK_EQ(static_cast<uint32_t>(stray[0]), 0xFFFDu);
    CHECK_EQ(static_cast<uint32_t>(stray[1]), 0x41u);

    const auto truncated = utf8_to_codepoints("\xE3\x81");
    CHECK_EQ(truncated.size(), static_cast<std::size_t>(2));
    CHECK_EQ(static_cast<uint32_t>(truncated[0]), 0xFFFDu);
    CHECK_EQ(static_cast<uint32_t>(truncated[1]), 0xFFFDu);

    const auto overlong = utf8_to_codepoints("\xC0\xAF");
    CHECK_EQ(overlong.size(), static_cast<std::size_t>(2));
    CHECK_EQ(static_cast<uint32_t>(overlong[0]), 0xFFFDu);

    const auto surrogate = utf8_to_codepoints("\xED\xA0\x80");
    CHECK_EQ(surrogate.size(), static_cast<std::size_t>(3));
    for (char32_t cp : surrogate) {
        CHECK_EQ(static_cast<uint32_t>(cp), 0xFFFDu);
    }

    const auto too_large = utf8_to_codepoints("\xF4\x90\x80\x80");
    CHECK_EQ(too_large.size(), static_cast<std::size_t>(4));
    CHECK_EQ(static_cast<uint32_t>(too_large[0]), 0xFFFDu);
    CHECK_EQ(static_cast<uint32_t>(too_large[3]), 0xFFFDu);

    const auto middle = utf8_to_codepoints("A\xFF" "B");
    CHECK_EQ(middle.size(), static_cast<std::size_t>(3));
    CHECK_EQ(static_cast<uint32_t>(middle[1]), 0xFFFDu);

    const Utf8DecodeResult bad = utf8_decode("\xC3\x28", 0);  // bad continuation
    CHECK(!bad.valid);
    CHECK_EQ(bad.length, static_cast<uint8_t>(1));
}

TEST_CASE("utf8: encoder round-trips scalars and replaces invalid values")
{
    const char32_t samples[] = {0x20, 0x7E, 0x7F, 0xA0, 0xE9, 0x3A9, 0x65E5, 0xAC00, 0xFFFD,
                                0x1F600, 0x20000, 0x10FFFF};
    for (char32_t cp : samples) {
        const std::string encoded = codepoint_to_utf8(cp);
        const auto decoded = utf8_to_codepoints(encoded);
        CHECK_EQ(decoded.size(), static_cast<std::size_t>(1));
        CHECK_EQ(static_cast<uint32_t>(decoded[0]), static_cast<uint32_t>(cp));
    }
    CHECK_EQ(codepoint_to_utf8(0xD800), std::string("\xEF\xBF\xBD"));
    CHECK_EQ(codepoint_to_utf8(0x110000), std::string("\xEF\xBF\xBD"));
    CHECK_EQ(codepoint_to_utf8(0x41), std::string("A"));
}
