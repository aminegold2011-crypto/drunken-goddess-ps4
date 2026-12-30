#include "ui/utf8.h"

namespace dg::ui {

Utf8DecodeResult utf8_decode(std::string_view text, std::size_t pos)
{
    Utf8DecodeResult out;
    if (pos >= text.size()) {
        out.length = 0;
        return out;
    }
    const auto byte_at = [&](std::size_t i) -> uint8_t {
        return static_cast<uint8_t>(text[i]);
    };
    const uint8_t b0 = byte_at(pos);
    if (b0 < 0x80) {
        out.codepoint = b0;
        out.length = 1;
        out.valid = true;
        return out;
    }

    std::size_t need = 0;
    char32_t cp = 0;
    char32_t min_cp = 0;
    if ((b0 & 0xE0) == 0xC0) {
        need = 2;
        cp = b0 & 0x1F;
        min_cp = 0x80;
    } else if ((b0 & 0xF0) == 0xE0) {
        need = 3;
        cp = b0 & 0x0F;
        min_cp = 0x800;
    } else if ((b0 & 0xF8) == 0xF0) {
        need = 4;
        cp = b0 & 0x07;
        min_cp = 0x10000;
    } else {
        out.length = 1;  // stray continuation byte or 0xF8..0xFF
        return out;
    }

    if (pos + need > text.size()) {
        out.length = 1;  // truncated sequence
        return out;
    }
    for (std::size_t i = 1; i < need; ++i) {
        const uint8_t b = byte_at(pos + i);
        if ((b & 0xC0) != 0x80) {
            out.length = 1;
            return out;
        }
        cp = (cp << 6) | (b & 0x3F);
    }
    if (cp < min_cp || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
        out.length = 1;  // overlong, surrogate or out of range
        return out;
    }
    out.codepoint = cp;
    out.length = static_cast<uint8_t>(need);
    out.valid = true;
    return out;
}

std::vector<char32_t> utf8_to_codepoints(std::string_view text)
{
    std::vector<char32_t> out;
    out.reserve(text.size());
    std::size_t pos = 0;
    while (pos < text.size()) {
        const Utf8DecodeResult r = utf8_decode(text, pos);
        if (r.length == 0) {
            break;
        }
        out.push_back(r.codepoint);
        pos += r.length;
    }
    return out;
}

void append_utf8(std::string& out, char32_t cp)
{
    if (cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)) {
        cp = 0xFFFD;
    }
    if (cp < 0x80) {
        out.push_back(static_cast<char>(cp));
    } else if (cp < 0x800) {
        out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp < 0x10000) {
        out.push_back(static_cast<char>(0xE0 | (cp >> 12)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else {
        out.push_back(static_cast<char>(0xF0 | (cp >> 18)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 12) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | ((cp >> 6) & 0x3F)));
        out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    }
}

std::string codepoint_to_utf8(char32_t cp)
{
    std::string out;
    append_utf8(out, cp);
    return out;
}

}  // namespace dg::ui
