#include "dg/replay/replay_codec.hpp"

#include "dg/replay/sha256.hpp"

#include <cerrno>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <limits>
#include <utility>

namespace dg::replay {
namespace {

constexpr char kBinaryMagic[4] = {'D', 'G', 'R', 'P'};
constexpr std::uint8_t kBinaryEndMagic[8] = {'D', 'G', 'R', 'P', 'E', 'N', 'D', 0};

std::uint32_t crc32_bytes(const std::uint8_t* data, std::size_t size) {
    static std::uint32_t table[256];
    static bool ready = false;
    if (!ready) {
        for (std::uint32_t i = 0; i < 256; ++i) {
            std::uint32_t c = i;
            for (int bit = 0; bit < 8; ++bit) {
                c = (c & 1u) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
            }
            table[i] = c;
        }
        ready = true;
    }
    std::uint32_t crc = 0xFFFFFFFFu;
    for (std::size_t i = 0; i < size; ++i) {
        crc = table[(crc ^ data[i]) & 0xFFu] ^ (crc >> 8);
    }
    return crc ^ 0xFFFFFFFFu;
}

class ByteWriter {
public:
    void u8(std::uint8_t v) { bytes_.push_back(v); }
    void u16(std::uint16_t v) {
        bytes_.push_back(static_cast<std::uint8_t>(v & 0xFFu));
        bytes_.push_back(static_cast<std::uint8_t>((v >> 8) & 0xFFu));
    }
    void u32(std::uint32_t v) {
        for (int i = 0; i < 4; ++i) {
            bytes_.push_back(static_cast<std::uint8_t>((v >> (i * 8)) & 0xFFu));
        }
    }
    void u64(std::uint64_t v) {
        for (int i = 0; i < 8; ++i) {
            bytes_.push_back(static_cast<std::uint8_t>((v >> (i * 8)) & 0xFFu));
        }
    }
    void f32(float v) { u32(float_bits(v)); }
    void f64(double v) { u64(double_bits(v)); }
    void raw(const std::uint8_t* data, std::size_t size) {
        bytes_.insert(bytes_.end(), data, data + size);
    }
    void str(const std::string& text) {
        u16(static_cast<std::uint16_t>(text.size()));
        raw(reinterpret_cast<const std::uint8_t*>(text.data()), text.size());
    }
    const std::vector<std::uint8_t>& bytes() const { return bytes_; }
    std::vector<std::uint8_t> take() { return std::move(bytes_); }

private:
    std::vector<std::uint8_t> bytes_;
};

class ByteReader {
public:
    ByteReader(const std::uint8_t* data, std::size_t size) : data_(data), size_(size) {}

    bool u8(std::uint8_t& out) {
        if (remaining() < 1) return false;
        out = data_[pos_++];
        return true;
    }
    bool u16(std::uint16_t& out) {
        if (remaining() < 2) return false;
        out = static_cast<std::uint16_t>(data_[pos_]) |
              (static_cast<std::uint16_t>(data_[pos_ + 1]) << 8);
        pos_ += 2;
        return true;
    }
    bool u32(std::uint32_t& out) {
        if (remaining() < 4) return false;
        out = 0;
        for (int i = 0; i < 4; ++i) {
            out |= static_cast<std::uint32_t>(data_[pos_ + static_cast<std::size_t>(i)]) << (i * 8);
        }
        pos_ += 4;
        return true;
    }
    bool u64(std::uint64_t& out) {
        if (remaining() < 8) return false;
        out = 0;
        for (int i = 0; i < 8; ++i) {
            out |= static_cast<std::uint64_t>(data_[pos_ + static_cast<std::size_t>(i)])
                   << (i * 8);
        }
        pos_ += 8;
        return true;
    }
    bool f32(float& out) {
        std::uint32_t bits = 0;
        if (!u32(bits)) return false;
        out = float_from_bits(bits);
        return true;
    }
    bool f64(double& out) {
        std::uint64_t bits = 0;
        if (!u64(bits)) return false;
        out = double_from_bits(bits);
        return true;
    }
    bool raw(std::uint8_t* out, std::size_t size) {
        if (remaining() < size) return false;
        std::memcpy(out, data_ + pos_, size);
        pos_ += size;
        return true;
    }
    bool str(std::string& out, std::size_t max_length) {
        std::uint16_t len = 0;
        if (!u16(len)) return false;
        if (len > max_length || remaining() < len) return false;
        out.assign(reinterpret_cast<const char*>(data_ + pos_), len);
        pos_ += len;
        return true;
    }
    std::size_t remaining() const { return size_ - pos_; }
    std::size_t position() const { return pos_; }
    const std::uint8_t* current() const { return data_ + pos_; }
    bool skip(std::size_t size) {
        if (remaining() < size) return false;
        pos_ += size;
        return true;
    }

private:
    const std::uint8_t* data_;
    std::size_t size_;
    std::size_t pos_ = 0;
};

// ---------------------------------------------------------------------------
// Binary encoding
// ---------------------------------------------------------------------------

void encode_event(ByteWriter& writer, const InputEvent& event) {
    writer.u64(event.timestamp_ns);
    writer.u8(static_cast<std::uint8_t>(event.kind));
    switch (event.kind) {
    case InputEventKind::RawKeyboard:
        writer.u64(event.keyboard_bits);
        break;
    case InputEventKind::RawGamepad:
        writer.u32(event.gamepad.buttons);
        writer.f32(event.gamepad.left_stick.x);
        writer.f32(event.gamepad.left_stick.y);
        writer.f32(event.gamepad.right_stick.x);
        writer.f32(event.gamepad.right_stick.y);
        writer.f32(event.gamepad.left_trigger);
        writer.f32(event.gamepad.right_trigger);
        writer.u8(event.gamepad.connected ? 1u : 0u);
        break;
    case InputEventKind::ActionSet:
        writer.u8(static_cast<std::uint8_t>(event.action_set));
        break;
    case InputEventKind::LogicalAction: {
        writer.u8(static_cast<std::uint8_t>(event.logical_action));
        writer.u8(static_cast<std::uint8_t>(event.action_set));
        std::uint8_t flags = 0;
        if (event.action_state.held) flags |= 1u;
        if (event.action_state.just_pressed) flags |= 2u;
        if (event.action_state.just_released) flags |= 4u;
        if (event.action_state.repeated) flags |= 8u;
        writer.u8(flags);
        writer.u32(event.action_state.held_frames);
        writer.f32(event.action_state.x);
        writer.f32(event.action_state.y);
        writer.f32(event.action_state.magnitude);
        break;
    }
    case InputEventKind::CoreEvent: {
        writer.u32(event.core_event.type);
        const std::uint8_t size =
            static_cast<std::uint8_t>(event.core_event.payload_size);
        writer.u8(size);
        writer.raw(event.core_event.payload.data(), size);
        break;
    }
    }
}

std::vector<std::uint8_t> encode_body(const ReplayData& data) {
    ByteWriter body;
    for (const ReplayFrame& frame : data.frames) {
        body.u64(frame.timestamp_ns);
        body.f64(frame.real_dt);
        body.u8(frame.paused ? 1u : 0u);
        body.u16(static_cast<std::uint16_t>(frame.events.size()));
        for (const InputEvent& event : frame.events) {
            encode_event(body, event);
        }
    }
    return body.take();
}

bool decode_event(ByteReader& reader, InputEvent& event, std::string* error) {
    event = InputEvent{};
    std::uint8_t kind = 0;
    if (!reader.u64(event.timestamp_ns) || !reader.u8(kind)) {
        *error = "binary: truncated input event";
        return false;
    }
    event.kind = static_cast<InputEventKind>(kind);
    switch (event.kind) {
    case InputEventKind::RawKeyboard:
        if (!reader.u64(event.keyboard_bits)) {
            *error = "binary: truncated keyboard event";
            return false;
        }
        return true;
    case InputEventKind::RawGamepad: {
        std::uint8_t connected = 0;
        if (!reader.u32(event.gamepad.buttons) || !reader.f32(event.gamepad.left_stick.x) ||
            !reader.f32(event.gamepad.left_stick.y) || !reader.f32(event.gamepad.right_stick.x) ||
            !reader.f32(event.gamepad.right_stick.y) || !reader.f32(event.gamepad.left_trigger) ||
            !reader.f32(event.gamepad.right_trigger) || !reader.u8(connected)) {
            *error = "binary: truncated gamepad event";
            return false;
        }
        if (connected > 1) {
            *error = "binary: gamepad connected flag must be 0 or 1";
            return false;
        }
        event.gamepad.connected = connected != 0;
        return true;
    }
    case InputEventKind::ActionSet: {
        std::uint8_t set = 0;
        if (!reader.u8(set)) {
            *error = "binary: truncated action_set event";
            return false;
        }
        event.action_set = static_cast<input::ActionSetId>(set);
        return true;
    }
    case InputEventKind::LogicalAction: {
        std::uint8_t action = 0;
        std::uint8_t set = 0;
        std::uint8_t flags = 0;
        if (!reader.u8(action) || !reader.u8(set) || !reader.u8(flags) ||
            !reader.u32(event.action_state.held_frames) ||
            !reader.f32(event.action_state.x) || !reader.f32(event.action_state.y) ||
            !reader.f32(event.action_state.magnitude)) {
            *error = "binary: truncated logical action event";
            return false;
        }
        if ((flags & ~0x0Fu) != 0) {
            *error = "binary: logical action flags contain unknown bits";
            return false;
        }
        event.logical_action = static_cast<input::LogicalAction>(action);
        event.action_set = static_cast<input::ActionSetId>(set);
        event.action_state.held = (flags & 1u) != 0;
        event.action_state.just_pressed = (flags & 2u) != 0;
        event.action_state.just_released = (flags & 4u) != 0;
        event.action_state.repeated = (flags & 8u) != 0;
        return true;
    }
    case InputEventKind::CoreEvent: {
        std::uint8_t payload_size = 0;
        if (!reader.u32(event.core_event.type) || !reader.u8(payload_size)) {
            *error = "binary: truncated core_event header";
            return false;
        }
        if (payload_size > core::kMaxEventPayloadBytes) {
            *error = "binary: core_event payload exceeds 32 bytes";
            return false;
        }
        if (!reader.raw(event.core_event.payload.data(), payload_size)) {
            *error = "binary: truncated core_event payload";
            return false;
        }
        event.core_event.payload_size = payload_size;
        return true;
    }
    }
    *error = "binary: unknown input event kind";
    return false;
}

// ---------------------------------------------------------------------------
// JSON value / strict parser
// ---------------------------------------------------------------------------

struct JsonValue {
    enum class Type { Null, Bool, Number, String, Array, Object };
    Type type = Type::Null;
    bool boolean = false;
    std::string text; // Number raw token or String contents
    std::vector<JsonValue> array;
    std::vector<std::pair<std::string, JsonValue>> object;
};

class JsonParser {
public:
    explicit JsonParser(const std::string& source) : source_(source) {}

    bool parse(JsonValue& out, std::string& error) {
        skip_ws();
        if (!parse_value(out)) {
            error = error_;
            return false;
        }
        skip_ws();
        if (pos_ != source_.size()) {
            error = make_error("trailing data after JSON value");
            return false;
        }
        return true;
    }

private:
    std::string make_error(const std::string& message) const {
        return "json at offset " + std::to_string(pos_) + ": " + message;
    }
    bool fail(const std::string& message) {
        if (error_.empty()) {
            error_ = make_error(message);
        }
        return false;
    }
    void skip_ws() {
        while (pos_ < source_.size()) {
            const char c = source_[pos_];
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                ++pos_;
            } else {
                break;
            }
        }
    }
    bool parse_value(JsonValue& out) {
        if (depth_ >= 64) {
            return fail("nesting too deep");
        }
        ++depth_;
        bool ok = false;
        if (pos_ >= source_.size()) {
            ok = fail("unexpected end of input");
        } else {
            const char c = source_[pos_];
            if (c == '{') {
                ok = parse_object(out);
            } else if (c == '[') {
                ok = parse_array(out);
            } else if (c == '"') {
                out = JsonValue{};
                out.type = JsonValue::Type::String;
                ok = parse_string(out.text);
            } else if (c == 't' || c == 'f') {
                ok = parse_bool(out);
            } else if (c == 'n') {
                if (source_.compare(pos_, 4, "null") == 0) {
                    pos_ += 4;
                    out = JsonValue{};
                    out.type = JsonValue::Type::Null;
                    ok = true;
                } else {
                    ok = fail("invalid literal");
                }
            } else if (c == '-' || (c >= '0' && c <= '9')) {
                ok = parse_number(out);
            } else {
                ok = fail("unexpected character");
            }
        }
        --depth_;
        return ok;
    }
    bool parse_bool(JsonValue& out) {
        if (source_.compare(pos_, 4, "true") == 0) {
            pos_ += 4;
            out = JsonValue{};
            out.type = JsonValue::Type::Bool;
            out.boolean = true;
            return true;
        }
        if (source_.compare(pos_, 5, "false") == 0) {
            pos_ += 5;
            out = JsonValue{};
            out.type = JsonValue::Type::Bool;
            out.boolean = false;
            return true;
        }
        return fail("invalid literal");
    }
    static int hex_value(char c) {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        if (c >= 'A' && c <= 'F') return c - 'A' + 10;
        return -1;
    }
    bool parse_hex4(std::uint32_t& out) {
        if (pos_ + 4 > source_.size()) {
            return fail("truncated unicode escape");
        }
        out = 0;
        for (int i = 0; i < 4; ++i) {
            const int digit = hex_value(source_[pos_ + static_cast<std::size_t>(i)]);
            if (digit < 0) {
                return fail("invalid unicode escape");
            }
            out = (out << 4) | static_cast<std::uint32_t>(digit);
        }
        pos_ += 4;
        return true;
    }
    static void append_utf8(std::string& out, std::uint32_t codepoint) {
        if (codepoint <= 0x7F) {
            out.push_back(static_cast<char>(codepoint));
        } else if (codepoint <= 0x7FF) {
            out.push_back(static_cast<char>(0xC0 | (codepoint >> 6)));
            out.push_back(static_cast<char>(0x80 | (codepoint & 0x3F)));
        } else if (codepoint <= 0xFFFF) {
            out.push_back(static_cast<char>(0xE0 | (codepoint >> 12)));
            out.push_back(static_cast<char>(0x80 | ((codepoint >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (codepoint & 0x3F)));
        } else {
            out.push_back(static_cast<char>(0xF0 | (codepoint >> 18)));
            out.push_back(static_cast<char>(0x80 | ((codepoint >> 12) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | ((codepoint >> 6) & 0x3F)));
            out.push_back(static_cast<char>(0x80 | (codepoint & 0x3F)));
        }
    }
    bool parse_string(std::string& out) {
        if (pos_ >= source_.size() || source_[pos_] != '"') {
            return fail("expected string");
        }
        ++pos_;
        out.clear();
        while (pos_ < source_.size()) {
            const unsigned char c = static_cast<unsigned char>(source_[pos_++]);
            if (c == '"') {
                return true;
            }
            if (c < 0x20) {
                return fail("unescaped control character in string");
            }
            if (c != '\\') {
                out.push_back(static_cast<char>(c));
                continue;
            }
            if (pos_ >= source_.size()) {
                return fail("truncated escape sequence");
            }
            const char esc = source_[pos_++];
            switch (esc) {
            case '"': out.push_back('"'); break;
            case '\\': out.push_back('\\'); break;
            case '/': out.push_back('/'); break;
            case 'b': out.push_back('\b'); break;
            case 'f': out.push_back('\f'); break;
            case 'n': out.push_back('\n'); break;
            case 'r': out.push_back('\r'); break;
            case 't': out.push_back('\t'); break;
            case 'u': {
                std::uint32_t codepoint = 0;
                if (!parse_hex4(codepoint)) {
                    return false;
                }
                if (codepoint >= 0xD800 && codepoint <= 0xDBFF) {
                    if (pos_ + 2 > source_.size() || source_[pos_] != '\\' ||
                        source_[pos_ + 1] != 'u') {
                        return fail("unpaired high surrogate");
                    }
                    pos_ += 2;
                    std::uint32_t low = 0;
                    if (!parse_hex4(low)) {
                        return false;
                    }
                    if (low < 0xDC00 || low > 0xDFFF) {
                        return fail("invalid low surrogate");
                    }
                    codepoint = 0x10000u + ((codepoint - 0xD800u) << 10) + (low - 0xDC00u);
                } else if (codepoint >= 0xDC00 && codepoint <= 0xDFFF) {
                    return fail("unpaired low surrogate");
                }
                append_utf8(out, codepoint);
                break;
            }
            default:
                return fail("invalid escape sequence");
            }
        }
        return fail("unterminated string");
    }
    bool parse_number(JsonValue& out) {
        const std::size_t start = pos_;
        if (source_[pos_] == '-') {
            ++pos_;
            if (pos_ >= source_.size()) {
                return fail("invalid number");
            }
        }
        if (source_[pos_] == '0') {
            ++pos_;
            if (pos_ < source_.size() && source_[pos_] >= '0' && source_[pos_] <= '9') {
                return fail("leading zero in number");
            }
        } else if (source_[pos_] >= '1' && source_[pos_] <= '9') {
            while (pos_ < source_.size() && source_[pos_] >= '0' && source_[pos_] <= '9') {
                ++pos_;
            }
        } else {
            return fail("invalid number");
        }
        if (pos_ < source_.size() && source_[pos_] == '.') {
            ++pos_;
            if (pos_ >= source_.size() || source_[pos_] < '0' || source_[pos_] > '9') {
                return fail("invalid fraction");
            }
            while (pos_ < source_.size() && source_[pos_] >= '0' && source_[pos_] <= '9') {
                ++pos_;
            }
        }
        if (pos_ < source_.size() && (source_[pos_] == 'e' || source_[pos_] == 'E')) {
            ++pos_;
            if (pos_ < source_.size() && (source_[pos_] == '+' || source_[pos_] == '-')) {
                ++pos_;
            }
            if (pos_ >= source_.size() || source_[pos_] < '0' || source_[pos_] > '9') {
                return fail("invalid exponent");
            }
            while (pos_ < source_.size() && source_[pos_] >= '0' && source_[pos_] <= '9') {
                ++pos_;
            }
        }
        out = JsonValue{};
        out.type = JsonValue::Type::Number;
        out.text = source_.substr(start, pos_ - start);
        return true;
    }
    bool parse_array(JsonValue& out) {
        out = JsonValue{};
        out.type = JsonValue::Type::Array;
        ++pos_; // '['
        skip_ws();
        if (pos_ < source_.size() && source_[pos_] == ']') {
            ++pos_;
            return true;
        }
        while (true) {
            skip_ws();
            JsonValue item;
            if (!parse_value(item)) {
                return false;
            }
            out.array.push_back(std::move(item));
            skip_ws();
            if (pos_ >= source_.size()) {
                return fail("unterminated array");
            }
            if (source_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (source_[pos_] == ']') {
                ++pos_;
                return true;
            }
            return fail("expected ',' or ']' in array");
        }
    }
    bool parse_object(JsonValue& out) {
        out = JsonValue{};
        out.type = JsonValue::Type::Object;
        ++pos_; // '{'
        skip_ws();
        if (pos_ < source_.size() && source_[pos_] == '}') {
            ++pos_;
            return true;
        }
        while (true) {
            skip_ws();
            if (pos_ >= source_.size() || source_[pos_] != '"') {
                return fail("expected object key string");
            }
            std::string key;
            if (!parse_string(key)) {
                return false;
            }
            for (const auto& existing : out.object) {
                if (existing.first == key) {
                    return fail("duplicate object key '" + key + "'");
                }
            }
            skip_ws();
            if (pos_ >= source_.size() || source_[pos_] != ':') {
                return fail("expected ':' after object key");
            }
            ++pos_;
            skip_ws();
            JsonValue value;
            if (!parse_value(value)) {
                return false;
            }
            out.object.emplace_back(std::move(key), std::move(value));
            skip_ws();
            if (pos_ >= source_.size()) {
                return fail("unterminated object");
            }
            if (source_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (source_[pos_] == '}') {
                ++pos_;
                return true;
            }
            return fail("expected ',' or '}' in object");
        }
    }

    const std::string& source_;
    std::size_t pos_ = 0;
    int depth_ = 0;
    std::string error_;
};

const JsonValue* find_key(const JsonValue& object, const char* key) {
    for (const auto& entry : object.object) {
        if (entry.first == key) {
            return &entry.second;
        }
    }
    return nullptr;
}

bool check_keys(const JsonValue& object, std::initializer_list<const char*> keys,
                const std::string& context, std::string* error) {
    if (object.type != JsonValue::Type::Object) {
        *error = context + ": expected object";
        return false;
    }
    std::size_t expected = 0;
    for (const char* key : keys) {
        (void)key;
        ++expected;
    }
    if (object.object.size() != expected) {
        *error = context + ": wrong number of keys";
        return false;
    }
    for (const auto& entry : object.object) {
        bool found = false;
        for (const char* key : keys) {
            if (entry.first == key) {
                found = true;
                break;
            }
        }
        if (!found) {
            *error = context + ": unknown key '" + entry.first + "'";
            return false;
        }
    }
    return true;
}

bool get_string(const JsonValue& value, const std::string& context, std::string& out,
                std::string* error) {
    if (value.type != JsonValue::Type::String) {
        *error = context + ": expected string";
        return false;
    }
    out = value.text;
    return true;
}

bool get_bool(const JsonValue& value, const std::string& context, bool& out, std::string* error) {
    if (value.type != JsonValue::Type::Bool) {
        *error = context + ": expected bool";
        return false;
    }
    out = value.boolean;
    return true;
}

bool get_u64(const JsonValue& value, const std::string& context, std::uint64_t& out,
             std::string* error) {
    if (value.type != JsonValue::Type::Number || value.text.empty()) {
        *error = context + ": expected unsigned integer";
        return false;
    }
    std::uint64_t result = 0;
    for (char ch : value.text) {
        if (ch < '0' || ch > '9') {
            *error = context + ": expected unsigned integer";
            return false;
        }
        const std::uint64_t digit = static_cast<std::uint64_t>(ch - '0');
        if (result > (std::numeric_limits<std::uint64_t>::max() - digit) / 10u) {
            *error = context + ": unsigned integer overflow";
            return false;
        }
        result = result * 10u + digit;
    }
    out = result;
    return true;
}

bool get_u32(const JsonValue& value, const std::string& context, std::uint32_t& out,
             std::string* error) {
    std::uint64_t wide = 0;
    if (!get_u64(value, context, wide, error)) {
        return false;
    }
    if (wide > std::numeric_limits<std::uint32_t>::max()) {
        *error = context + ": u32 overflow";
        return false;
    }
    out = static_cast<std::uint32_t>(wide);
    return true;
}

bool get_double(const JsonValue& value, const std::string& context, double& out,
                std::string* error) {
    if (value.type != JsonValue::Type::Number || value.text.empty()) {
        *error = context + ": expected number";
        return false;
    }
    errno = 0;
    char* end = nullptr;
    const double result = std::strtod(value.text.c_str(), &end);
    if (end == nullptr || *end != '\0' || end == value.text.c_str()) {
        *error = context + ": invalid number";
        return false;
    }
    out = result;
    return true;
}

bool get_float(const JsonValue& value, const std::string& context, float& out,
               std::string* error) {
    double wide = 0.0;
    if (!get_double(value, context, wide, error)) {
        return false;
    }
    if (!std::isfinite(wide) || wide < -3.5e38 || wide > 3.5e38) {
        *error = context + ": float out of range";
        return false;
    }
    out = static_cast<float>(wide);
    return true;
}

void append_json_string(std::string& out, const std::string& text) {
    out.push_back('"');
    for (char ch : text) {
        const unsigned char c = static_cast<unsigned char>(ch);
        switch (c) {
        case '"': out += "\\\""; break;
        case '\\': out += "\\\\"; break;
        case '\b': out += "\\b"; break;
        case '\f': out += "\\f"; break;
        case '\n': out += "\\n"; break;
        case '\r': out += "\\r"; break;
        case '\t': out += "\\t"; break;
        default:
            if (c < 0x20) {
                char buf[8];
                std::snprintf(buf, sizeof(buf), "\\u%04x", static_cast<unsigned>(c));
                out += buf;
            } else {
                out.push_back(static_cast<char>(c));
            }
            break;
        }
    }
    out.push_back('"');
}

std::string fmt_double(double value) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.17g", value);
    return std::string(buf);
}

std::string fmt_float(float value) {
    char buf[64];
    std::snprintf(buf, sizeof(buf), "%.9g", static_cast<double>(value));
    return std::string(buf);
}

std::string bool_text(bool value) { return value ? "true" : "false"; }

std::string hex_encode(const std::uint8_t* data, std::size_t size) {
    return to_hex_lower(data, size);
}

bool parse_hex_payload(const std::string& text, std::uint32_t& payload_size,
                       std::array<std::uint8_t, core::kMaxEventPayloadBytes>& payload,
                       const std::string& context, std::string* error) {
    if (text.size() % 2 != 0 || text.size() > core::kMaxEventPayloadBytes * 2) {
        *error = context + ": payload hex has invalid length";
        return false;
    }
    payload.fill(0);
    auto digit = [](char c) -> int {
        if (c >= '0' && c <= '9') return c - '0';
        if (c >= 'a' && c <= 'f') return c - 'a' + 10;
        return -1;
    };
    for (std::size_t i = 0; i < text.size(); i += 2) {
        const int hi = digit(text[i]);
        const int lo = digit(text[i + 1]);
        if (hi < 0 || lo < 0) {
            *error = context + ": payload hex must be lowercase";
            return false;
        }
        payload[i / 2] = static_cast<std::uint8_t>((hi << 4) | lo);
    }
    payload_size = static_cast<std::uint32_t>(text.size() / 2);
    return true;
}

bool decode_input_config(const JsonValue& value, input::InputConfig& out, std::string* error) {
    const std::string ctx = "config.input";
    if (!check_keys(value,
                    {"stick_deadzone", "stick_outer_deadzone", "stick_as_dpad_threshold",
                     "trigger_deadzone", "repeat_delay_frames", "repeat_interval_frames"},
                    ctx, error)) {
        return false;
    }
    return get_float(*find_key(value, "stick_deadzone"), ctx + ".stick_deadzone",
                     out.stick_deadzone, error) &&
           get_float(*find_key(value, "stick_outer_deadzone"), ctx + ".stick_outer_deadzone",
                     out.stick_outer_deadzone, error) &&
           get_float(*find_key(value, "stick_as_dpad_threshold"),
                     ctx + ".stick_as_dpad_threshold", out.stick_as_dpad_threshold, error) &&
           get_float(*find_key(value, "trigger_deadzone"), ctx + ".trigger_deadzone",
                     out.trigger_deadzone, error) &&
           get_u32(*find_key(value, "repeat_delay_frames"), ctx + ".repeat_delay_frames",
                   out.repeat_delay_frames, error) &&
           get_u32(*find_key(value, "repeat_interval_frames"), ctx + ".repeat_interval_frames",
                   out.repeat_interval_frames, error);
}

bool decode_json_event(const JsonValue& value, const std::string& ctx, InputEvent& event,
                       std::string* error) {
    if (value.type != JsonValue::Type::Object) {
        *error = ctx + ": expected object";
        return false;
    }
    const JsonValue* t_ns = find_key(value, "t_ns");
    const JsonValue* kind = find_key(value, "kind");
    if (t_ns == nullptr || kind == nullptr) {
        *error = ctx + ": missing t_ns or kind";
        return false;
    }
    if (!get_u64(*t_ns, ctx + ".t_ns", event.timestamp_ns, error)) {
        return false;
    }
    std::string kind_name;
    if (!get_string(*kind, ctx + ".kind", kind_name, error)) {
        return false;
    }
    if (kind_name == "keyboard") {
        if (!check_keys(value, {"t_ns", "kind", "bits"}, ctx, error)) return false;
        event.kind = InputEventKind::RawKeyboard;
        return get_u64(*find_key(value, "bits"), ctx + ".bits", event.keyboard_bits, error);
    }
    if (kind_name == "gamepad") {
        if (!check_keys(value,
                        {"t_ns", "kind", "buttons", "lx", "ly", "rx", "ry", "lt", "rt",
                         "connected"},
                        ctx, error)) {
            return false;
        }
        event.kind = InputEventKind::RawGamepad;
        return get_u32(*find_key(value, "buttons"), ctx + ".buttons", event.gamepad.buttons,
                       error) &&
               get_float(*find_key(value, "lx"), ctx + ".lx", event.gamepad.left_stick.x,
                         error) &&
               get_float(*find_key(value, "ly"), ctx + ".ly", event.gamepad.left_stick.y,
                         error) &&
               get_float(*find_key(value, "rx"), ctx + ".rx", event.gamepad.right_stick.x,
                         error) &&
               get_float(*find_key(value, "ry"), ctx + ".ry", event.gamepad.right_stick.y,
                         error) &&
               get_float(*find_key(value, "lt"), ctx + ".lt", event.gamepad.left_trigger,
                         error) &&
               get_float(*find_key(value, "rt"), ctx + ".rt", event.gamepad.right_trigger,
                         error) &&
               get_bool(*find_key(value, "connected"), ctx + ".connected",
                        event.gamepad.connected, error);
    }
    if (kind_name == "action_set") {
        if (!check_keys(value, {"t_ns", "kind", "set"}, ctx, error)) return false;
        std::string set_name;
        if (!get_string(*find_key(value, "set"), ctx + ".set", set_name, error)) return false;
        const auto parsed = input::action_set_from_name(set_name);
        if (!parsed.has_value()) {
            *error = ctx + ".set: unknown action set '" + set_name + "'";
            return false;
        }
        event.kind = InputEventKind::ActionSet;
        event.action_set = *parsed;
        return true;
    }
    if (kind_name == "logical") {
        if (!check_keys(value,
                        {"t_ns", "kind", "action", "set", "held", "just_pressed",
                         "just_released", "repeated", "held_frames", "x", "y", "magnitude"},
                        ctx, error)) {
            return false;
        }
        event.kind = InputEventKind::LogicalAction;
        std::string action_name;
        std::string set_name;
        if (!get_string(*find_key(value, "action"), ctx + ".action", action_name, error) ||
            !get_string(*find_key(value, "set"), ctx + ".set", set_name, error)) {
            return false;
        }
        const auto action = input::logical_action_from_name(action_name);
        if (!action.has_value()) {
            *error = ctx + ".action: unknown logical action '" + action_name + "'";
            return false;
        }
        const auto set = input::action_set_from_name(set_name);
        if (!set.has_value()) {
            *error = ctx + ".set: unknown action set '" + set_name + "'";
            return false;
        }
        event.logical_action = *action;
        event.action_set = *set;
        return get_bool(*find_key(value, "held"), ctx + ".held", event.action_state.held, error) &&
               get_bool(*find_key(value, "just_pressed"), ctx + ".just_pressed",
                        event.action_state.just_pressed, error) &&
               get_bool(*find_key(value, "just_released"), ctx + ".just_released",
                        event.action_state.just_released, error) &&
               get_bool(*find_key(value, "repeated"), ctx + ".repeated",
                        event.action_state.repeated, error) &&
               get_u32(*find_key(value, "held_frames"), ctx + ".held_frames",
                       event.action_state.held_frames, error) &&
               get_float(*find_key(value, "x"), ctx + ".x", event.action_state.x, error) &&
               get_float(*find_key(value, "y"), ctx + ".y", event.action_state.y, error) &&
               get_float(*find_key(value, "magnitude"), ctx + ".magnitude",
                         event.action_state.magnitude, error);
    }
    if (kind_name == "core_event") {
        if (!check_keys(value, {"t_ns", "kind", "type", "payload"}, ctx, error)) return false;
        event.kind = InputEventKind::CoreEvent;
        std::string payload_hex;
        if (!get_u32(*find_key(value, "type"), ctx + ".type", event.core_event.type, error) ||
            !get_string(*find_key(value, "payload"), ctx + ".payload", payload_hex, error)) {
            return false;
        }
        return parse_hex_payload(payload_hex, event.core_event.payload_size,
                                 event.core_event.payload, ctx + ".payload", error);
    }
    *error = ctx + ".kind: unknown event kind '" + kind_name + "'";
    return false;
}

} // namespace

// ---------------------------------------------------------------------------
// Public binary API
// ---------------------------------------------------------------------------

std::vector<std::uint8_t> encode_replay_binary(const ReplayData& data, std::string* error) {
    std::string validation;
    if (!validate_replay(data, &validation)) {
        if (error != nullptr) *error = validation;
        return {};
    }
    const std::vector<std::uint8_t> body = encode_body(data);
    if (body.size() > 0xFFFFFFFFu || data.frames.size() > 0xFFFFFFFFu) {
        if (error != nullptr) *error = "binary: replay too large";
        return {};
    }
    ByteWriter writer;
    writer.raw(reinterpret_cast<const std::uint8_t*>(kBinaryMagic), 4);
    writer.u16(kReplayFormatVersion);
    writer.u16(0);
    writer.str(data.header.scenario);
    writer.f64(data.header.fixed_dt);
    writer.u32(data.header.max_fixed_steps_per_frame);
    writer.f64(data.header.max_frame_dt);
    writer.u8(data.header.stop_on_empty_stack ? 1u : 0u);
    const input::InputConfig& cfg = data.header.input_config;
    writer.f32(cfg.stick_deadzone);
    writer.f32(cfg.stick_outer_deadzone);
    writer.f32(cfg.stick_as_dpad_threshold);
    writer.f32(cfg.trigger_deadzone);
    writer.u32(cfg.repeat_delay_frames);
    writer.u32(cfg.repeat_interval_frames);
    writer.str(data.header.expected_trace_hash);
    writer.u32(static_cast<std::uint32_t>(data.frames.size()));
    writer.u32(static_cast<std::uint32_t>(body.size()));
    writer.u32(crc32_bytes(body.data(), body.size()));
    writer.raw(body.data(), body.size());
    writer.raw(kBinaryEndMagic, sizeof(kBinaryEndMagic));
    return writer.take();
}

ReplayLoadResult decode_replay_binary(const std::uint8_t* bytes, std::size_t size) {
    ReplayLoadResult result;
    auto fail = [&result](const std::string& message) {
        result.ok = false;
        result.data = ReplayData{};
        result.error = message;
        return result;
    };
    if (bytes == nullptr || size < 4 || std::memcmp(bytes, kBinaryMagic, 4) != 0) {
        return fail("binary: bad magic");
    }
    ByteReader reader(bytes, size);
    if (!reader.skip(4)) return fail("binary: truncated header");
    std::uint16_t version = 0;
    std::uint16_t reserved = 0;
    if (!reader.u16(version) || !reader.u16(reserved)) return fail("binary: truncated header");
    if (version != kReplayFormatVersion) {
        return fail("binary: unsupported version " + std::to_string(version));
    }
    if (reserved != 0) {
        return fail("binary: header reserved field must be 0");
    }
    ReplayData data;
    ReplayHeader& header = data.header;
    if (!reader.str(header.scenario, 4096)) return fail("binary: invalid scenario field");
    std::uint8_t stop_on_empty = 0;
    if (!reader.f64(header.fixed_dt) || !reader.u32(header.max_fixed_steps_per_frame) ||
        !reader.f64(header.max_frame_dt) || !reader.u8(stop_on_empty) ||
        !reader.f32(header.input_config.stick_deadzone) ||
        !reader.f32(header.input_config.stick_outer_deadzone) ||
        !reader.f32(header.input_config.stick_as_dpad_threshold) ||
        !reader.f32(header.input_config.trigger_deadzone) ||
        !reader.u32(header.input_config.repeat_delay_frames) ||
        !reader.u32(header.input_config.repeat_interval_frames)) {
        return fail("binary: truncated header");
    }
    if (stop_on_empty > 1) {
        return fail("binary: stop_on_empty_stack must be 0 or 1");
    }
    header.stop_on_empty_stack = stop_on_empty != 0;
    if (!reader.str(header.expected_trace_hash, 4096)) {
        return fail("binary: invalid expected_trace_hash field");
    }
    std::uint32_t frame_count = 0;
    std::uint32_t body_size = 0;
    std::uint32_t body_crc = 0;
    if (!reader.u32(frame_count) || !reader.u32(body_size) || !reader.u32(body_crc)) {
        return fail("binary: truncated header");
    }
    if (frame_count > kMaxFrames) {
        return fail("binary: frame count exceeds limit");
    }
    const std::size_t expected_remaining =
        static_cast<std::size_t>(body_size) + sizeof(kBinaryEndMagic);
    if (reader.remaining() < expected_remaining) {
        return fail("binary: truncated body");
    }
    if (reader.remaining() > expected_remaining) {
        return fail("binary: trailing bytes after end marker");
    }
    const std::uint8_t* body_ptr = reader.current();
    if (!reader.skip(body_size)) {
        return fail("binary: truncated body");
    }
    std::uint8_t end_magic[sizeof(kBinaryEndMagic)];
    if (!reader.raw(end_magic, sizeof(end_magic)) ||
        std::memcmp(end_magic, kBinaryEndMagic, sizeof(end_magic)) != 0) {
        return fail("binary: missing or corrupt end marker");
    }
    if (crc32_bytes(body_ptr, body_size) != body_crc) {
        return fail("binary: body CRC-32 mismatch");
    }
    ByteReader body(body_ptr, body_size);
    data.frames.reserve(frame_count);
    for (std::uint32_t i = 0; i < frame_count; ++i) {
        ReplayFrame frame;
        std::uint8_t flags = 0;
        std::uint16_t event_count = 0;
        if (!body.u64(frame.timestamp_ns) || !body.f64(frame.real_dt) || !body.u8(flags) ||
            !body.u16(event_count)) {
            return fail("binary: truncated frame header");
        }
        if ((flags & ~1u) != 0) {
            return fail("binary: unknown frame flag bits");
        }
        frame.paused = (flags & 1u) != 0;
        if (event_count > kMaxEventsPerFrame) {
            return fail("binary: event count exceeds limit");
        }
        frame.events.reserve(event_count);
        for (std::uint16_t j = 0; j < event_count; ++j) {
            InputEvent event;
            std::string event_error;
            if (!decode_event(body, event, &event_error)) {
                return fail(event_error);
            }
            frame.events.push_back(std::move(event));
        }
        data.frames.push_back(std::move(frame));
    }
    if (body.remaining() != 0) {
        return fail("binary: body size does not match frame data");
    }
    std::string validation;
    if (!validate_replay(data, &validation)) {
        return fail("binary: " + validation);
    }
    result.ok = true;
    result.data = std::move(data);
    return result;
}

ReplayLoadResult decode_replay_binary(const std::vector<std::uint8_t>& bytes) {
    return decode_replay_binary(bytes.data(), bytes.size());
}

// ---------------------------------------------------------------------------
// Public JSON API
// ---------------------------------------------------------------------------

std::string encode_replay_json(const ReplayData& data, std::string* error) {
    std::string validation;
    if (!validate_replay(data, &validation)) {
        if (error != nullptr) *error = validation;
        return {};
    }
    const ReplayHeader& header = data.header;
    const input::InputConfig& cfg = header.input_config;
    std::string out;
    out.reserve(256 + data.frames.size() * 64 + data.event_count() * 64);
    out += "{\"format\":\"dg-replay\",\"version\":";
    out += std::to_string(kReplayFormatVersion);
    out += ",\"scenario\":";
    append_json_string(out, header.scenario);
    out += ",\"config\":{\"fixed_dt\":";
    out += fmt_double(header.fixed_dt);
    out += ",\"max_fixed_steps_per_frame\":";
    out += std::to_string(header.max_fixed_steps_per_frame);
    out += ",\"max_frame_dt\":";
    out += fmt_double(header.max_frame_dt);
    out += ",\"stop_on_empty_stack\":";
    out += bool_text(header.stop_on_empty_stack);
    out += ",\"input\":{\"stick_deadzone\":";
    out += fmt_float(cfg.stick_deadzone);
    out += ",\"stick_outer_deadzone\":";
    out += fmt_float(cfg.stick_outer_deadzone);
    out += ",\"stick_as_dpad_threshold\":";
    out += fmt_float(cfg.stick_as_dpad_threshold);
    out += ",\"trigger_deadzone\":";
    out += fmt_float(cfg.trigger_deadzone);
    out += ",\"repeat_delay_frames\":";
    out += std::to_string(cfg.repeat_delay_frames);
    out += ",\"repeat_interval_frames\":";
    out += std::to_string(cfg.repeat_interval_frames);
    out += "}},\"expected_trace_hash\":";
    append_json_string(out, header.expected_trace_hash);
    out += ",\"frames\":[";
    for (std::size_t i = 0; i < data.frames.size(); ++i) {
        const ReplayFrame& frame = data.frames[i];
        if (i != 0) out.push_back(',');
        out += "{\"t_ns\":";
        out += std::to_string(frame.timestamp_ns);
        out += ",\"real_dt\":";
        out += fmt_double(frame.real_dt);
        out += ",\"paused\":";
        out += bool_text(frame.paused);
        out += ",\"events\":[";
        for (std::size_t j = 0; j < frame.events.size(); ++j) {
            const InputEvent& event = frame.events[j];
            if (j != 0) out.push_back(',');
            out += "{\"t_ns\":";
            out += std::to_string(event.timestamp_ns);
            out += ",\"kind\":\"";
            out += input_event_kind_name(event.kind);
            out += "\"";
            switch (event.kind) {
            case InputEventKind::RawKeyboard:
                out += ",\"bits\":";
                out += std::to_string(event.keyboard_bits);
                break;
            case InputEventKind::RawGamepad:
                out += ",\"buttons\":";
                out += std::to_string(event.gamepad.buttons);
                out += ",\"lx\":";
                out += fmt_float(event.gamepad.left_stick.x);
                out += ",\"ly\":";
                out += fmt_float(event.gamepad.left_stick.y);
                out += ",\"rx\":";
                out += fmt_float(event.gamepad.right_stick.x);
                out += ",\"ry\":";
                out += fmt_float(event.gamepad.right_stick.y);
                out += ",\"lt\":";
                out += fmt_float(event.gamepad.left_trigger);
                out += ",\"rt\":";
                out += fmt_float(event.gamepad.right_trigger);
                out += ",\"connected\":";
                out += bool_text(event.gamepad.connected);
                break;
            case InputEventKind::ActionSet:
                out += ",\"set\":";
                append_json_string(out, input::action_set_name(event.action_set));
                break;
            case InputEventKind::LogicalAction:
                out += ",\"action\":";
                append_json_string(out, input::logical_action_name(event.logical_action));
                out += ",\"set\":";
                append_json_string(out, input::action_set_name(event.action_set));
                out += ",\"held\":";
                out += bool_text(event.action_state.held);
                out += ",\"just_pressed\":";
                out += bool_text(event.action_state.just_pressed);
                out += ",\"just_released\":";
                out += bool_text(event.action_state.just_released);
                out += ",\"repeated\":";
                out += bool_text(event.action_state.repeated);
                out += ",\"held_frames\":";
                out += std::to_string(event.action_state.held_frames);
                out += ",\"x\":";
                out += fmt_float(event.action_state.x);
                out += ",\"y\":";
                out += fmt_float(event.action_state.y);
                out += ",\"magnitude\":";
                out += fmt_float(event.action_state.magnitude);
                break;
            case InputEventKind::CoreEvent:
                out += ",\"type\":";
                out += std::to_string(event.core_event.type);
                out += ",\"payload\":\"";
                out += hex_encode(event.core_event.payload.data(), event.core_event.payload_size);
                out += "\"";
                break;
            }
            out.push_back('}');
        }
        out += "]}";
    }
    out += "]}";
    return out;
}

ReplayLoadResult decode_replay_json(std::string_view text) {
    ReplayLoadResult result;
    auto fail = [&result](const std::string& message) {
        result.ok = false;
        result.data = ReplayData{};
        result.error = message;
        return result;
    };
    const std::string source(text);
    JsonValue root;
    std::string parse_error;
    JsonParser parser(source);
    if (!parser.parse(root, parse_error)) {
        return fail(parse_error);
    }
    std::string error;
    if (!check_keys(root,
                    {"format", "version", "scenario", "config", "expected_trace_hash", "frames"},
                    "root", &error)) {
        return fail("json: " + error);
    }
    std::string format;
    if (!get_string(*find_key(root, "format"), "format", format, &error)) {
        return fail("json: " + error);
    }
    if (format != "dg-replay") {
        return fail("json: format must be \"dg-replay\"");
    }
    std::uint32_t version = 0;
    if (!get_u32(*find_key(root, "version"), "version", version, &error)) {
        return fail("json: " + error);
    }
    if (version != kReplayFormatVersion) {
        return fail("json: unsupported version " + std::to_string(version));
    }
    ReplayData data;
    ReplayHeader& header = data.header;
    if (!get_string(*find_key(root, "scenario"), "scenario", header.scenario, &error) ||
        !get_string(*find_key(root, "expected_trace_hash"), "expected_trace_hash",
                    header.expected_trace_hash, &error)) {
        return fail("json: " + error);
    }
    const JsonValue& config = *find_key(root, "config");
    if (!check_keys(config,
                    {"fixed_dt", "max_fixed_steps_per_frame", "max_frame_dt",
                     "stop_on_empty_stack", "input"},
                    "config", &error)) {
        return fail("json: " + error);
    }
    if (!get_double(*find_key(config, "fixed_dt"), "config.fixed_dt", header.fixed_dt,
                    &error) ||
        !get_u32(*find_key(config, "max_fixed_steps_per_frame"),
                 "config.max_fixed_steps_per_frame", header.max_fixed_steps_per_frame, &error) ||
        !get_double(*find_key(config, "max_frame_dt"), "config.max_frame_dt", header.max_frame_dt,
                    &error) ||
        !get_bool(*find_key(config, "stop_on_empty_stack"), "config.stop_on_empty_stack",
                  header.stop_on_empty_stack, &error) ||
        !decode_input_config(*find_key(config, "input"), header.input_config, &error)) {
        return fail("json: " + error);
    }
    const JsonValue& frames = *find_key(root, "frames");
    if (frames.type != JsonValue::Type::Array) {
        return fail("json: frames: expected array");
    }
    if (frames.array.size() > kMaxFrames) {
        return fail("json: frame count exceeds limit");
    }
    data.frames.reserve(frames.array.size());
    for (std::size_t i = 0; i < frames.array.size(); ++i) {
        const JsonValue& frame_value = frames.array[i];
        const std::string ctx = "frames[" + std::to_string(i) + "]";
        if (!check_keys(frame_value, {"t_ns", "real_dt", "paused", "events"}, ctx, &error)) {
            return fail("json: " + error);
        }
        ReplayFrame frame;
        if (!get_u64(*find_key(frame_value, "t_ns"), ctx + ".t_ns", frame.timestamp_ns,
                     &error) ||
            !get_double(*find_key(frame_value, "real_dt"), ctx + ".real_dt", frame.real_dt,
                        &error) ||
            !get_bool(*find_key(frame_value, "paused"), ctx + ".paused", frame.paused, &error)) {
            return fail("json: " + error);
        }
        const JsonValue& events = *find_key(frame_value, "events");
        if (events.type != JsonValue::Type::Array) {
            return fail("json: " + ctx + ".events: expected array");
        }
        if (events.array.size() > kMaxEventsPerFrame) {
            return fail("json: " + ctx + ": event count exceeds limit");
        }
        frame.events.reserve(events.array.size());
        for (std::size_t j = 0; j < events.array.size(); ++j) {
            InputEvent event;
            const std::string ectx = ctx + ".events[" + std::to_string(j) + "]";
            if (!decode_json_event(events.array[j], ectx, event, &error)) {
                return fail("json: " + error);
            }
            frame.events.push_back(std::move(event));
        }
        data.frames.push_back(std::move(frame));
    }
    std::string validation;
    if (!validate_replay(data, &validation)) {
        return fail("json: " + validation);
    }
    result.ok = true;
    result.data = std::move(data);
    return result;
}

// ---------------------------------------------------------------------------
// File helpers
// ---------------------------------------------------------------------------

ReplayFormat detect_replay_format(const std::vector<std::uint8_t>& bytes) {
    if (bytes.size() >= 4 && std::memcmp(bytes.data(), kBinaryMagic, 4) == 0) {
        return ReplayFormat::Binary;
    }
    return ReplayFormat::Json;
}

bool save_replay_file(const ReplayData& data, const std::string& path, ReplayFormat format,
                      std::string* error) {
    std::string codec_error;
    if (format == ReplayFormat::Binary) {
        const std::vector<std::uint8_t> bytes = encode_replay_binary(data, &codec_error);
        if (bytes.empty() && !codec_error.empty()) {
            if (error != nullptr) *error = codec_error;
            return false;
        }
        std::ofstream out(path, std::ios::binary | std::ios::trunc);
        if (!out) {
            if (error != nullptr) *error = "cannot open output file: " + path;
            return false;
        }
        out.write(reinterpret_cast<const char*>(bytes.data()),
                  static_cast<std::streamsize>(bytes.size()));
        if (!out) {
            if (error != nullptr) *error = "failed writing output file: " + path;
            return false;
        }
        return true;
    }
    const std::string text = encode_replay_json(data, &codec_error);
    if (text.empty() && !codec_error.empty()) {
        if (error != nullptr) *error = codec_error;
        return false;
    }
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        if (error != nullptr) *error = "cannot open output file: " + path;
        return false;
    }
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    out.put('\n');
    if (!out) {
        if (error != nullptr) *error = "failed writing output file: " + path;
        return false;
    }
    return true;
}

ReplayLoadResult load_replay_file(const std::string& path) {
    ReplayLoadResult result;
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        result.error = "cannot open replay file: " + path;
        return result;
    }
    std::string bytes((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    if (!in.good() && !in.eof()) {
        result.error = "failed reading replay file: " + path;
        return result;
    }
    if (bytes.size() >= 4 && std::memcmp(bytes.data(), kBinaryMagic, 4) == 0) {
        return decode_replay_binary(reinterpret_cast<const std::uint8_t*>(bytes.data()),
                                    bytes.size());
    }
    return decode_replay_json(bytes);
}

} // namespace dg::replay
