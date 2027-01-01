#include "dg/save/gvas.hpp"

#include <cstring>
#include <limits>
#include <utility>

namespace dg {
namespace save {

namespace {

constexpr size_t kMaxStringBytes = 64u * 1024u * 1024u;

void append_u8(std::string& out, uint8_t v) { out.push_back(static_cast<char>(v)); }

void append_u16(std::string& out, uint16_t v) {
    append_u8(out, static_cast<uint8_t>(v & 0xffu));
    append_u8(out, static_cast<uint8_t>((v >> 8) & 0xffu));
}

void append_u32(std::string& out, uint32_t v) {
    for (int i = 0; i < 4; ++i) append_u8(out, static_cast<uint8_t>((v >> (8 * i)) & 0xffu));
}

void append_i32(std::string& out, int32_t v) { append_u32(out, static_cast<uint32_t>(v)); }

void append_u64(std::string& out, uint64_t v) {
    for (int i = 0; i < 8; ++i) append_u8(out, static_cast<uint8_t>((v >> (8 * i)) & 0xffu));
}

void append_f32(std::string& out, float v) {
    uint32_t bits = 0;
    std::memcpy(&bits, &v, sizeof(bits));
    append_u32(out, bits);
}

void append_f64(std::string& out, double v) {
    uint64_t bits = 0;
    std::memcpy(&bits, &v, sizeof(bits));
    append_u64(out, bits);
}

class Reader {
public:
    Reader(const uint8_t* data, size_t size) : data_(data), size_(size), pos_(0) {}
    explicit Reader(std::string_view bytes)
        : data_(reinterpret_cast<const uint8_t*>(bytes.data())),
          size_(bytes.size()),
          pos_(0) {}

    size_t pos() const { return pos_; }
    size_t size() const { return size_; }
    size_t remaining() const { return size_ - pos_; }
    const uint8_t* data() const { return data_; }
    const uint8_t* current() const { return data_ + pos_; }

    bool skip(size_t n) {
        if (n > remaining()) return false;
        pos_ += n;
        return true;
    }

    bool read_bytes(void* out, size_t n) {
        if (n > remaining()) return false;
        if (n != 0) std::memcpy(out, data_ + pos_, n);
        pos_ += n;
        return true;
    }

    bool read_u8(uint8_t& v) { return read_bytes(&v, 1); }
    bool read_u16(uint16_t& v) {
        uint8_t b[2];
        if (!read_bytes(b, 2)) return false;
        v = static_cast<uint16_t>(b[0]) | (static_cast<uint16_t>(b[1]) << 8);
        return true;
    }
    bool read_u32(uint32_t& v) {
        uint8_t b[4];
        if (!read_bytes(b, 4)) return false;
        v = static_cast<uint32_t>(b[0]) | (static_cast<uint32_t>(b[1]) << 8) |
            (static_cast<uint32_t>(b[2]) << 16) | (static_cast<uint32_t>(b[3]) << 24);
        return true;
    }
    bool read_i32(int32_t& v) {
        uint32_t u = 0;
        if (!read_u32(u)) return false;
        v = static_cast<int32_t>(u);
        return true;
    }
    bool read_u64(uint64_t& v) {
        uint8_t b[8];
        if (!read_bytes(b, 8)) return false;
        v = 0;
        for (int i = 0; i < 8; ++i) v |= static_cast<uint64_t>(b[i]) << (8 * i);
        return true;
    }
    bool read_i64(int64_t& v) {
        uint64_t u = 0;
        if (!read_u64(u)) return false;
        v = static_cast<int64_t>(u);
        return true;
    }
    bool read_f32(float& v) {
        uint32_t u = 0;
        if (!read_u32(u)) return false;
        std::memcpy(&v, &u, sizeof(v));
        return true;
    }
    bool read_f64(double& v) {
        uint64_t u = 0;
        if (!read_u64(u)) return false;
        std::memcpy(&v, &u, sizeof(v));
        return true;
    }

private:
    const uint8_t* data_;
    size_t size_;
    size_t pos_;
};

struct ParseCtx {
    ErrorCode code = ErrorCode::Ok;
    std::string message;
};

bool fail(ParseCtx& ctx, ErrorCode code, std::string message) {
    if (ctx.code == ErrorCode::Ok) {
        ctx.code = code;
        ctx.message = std::move(message);
    }
    return false;
}

bool read_fstring(Reader& r, ParseCtx& ctx, GvasFString& out, const char* what) {
    int32_t len = 0;
    if (!r.read_i32(len)) return fail(ctx, ErrorCode::ParseError, std::string("truncated FString length for ") + what);
    out.length = len;
    out.bytes.clear();
    if (len == 0) return true;
    if (len > 0) {
        const size_t n = static_cast<size_t>(len);
        if (n > kMaxStringBytes || n > r.remaining()) {
            return fail(ctx, ErrorCode::ParseError, std::string("FString length out of bounds for ") + what);
        }
        out.bytes.resize(n);
        r.read_bytes(&out.bytes[0], n);
        if (out.bytes.back() != '\0') {
            return fail(ctx, ErrorCode::ParseError, std::string("FString missing NUL terminator for ") + what);
        }
        return true;
    }
    const int64_t units = -static_cast<int64_t>(len);
    if (units > static_cast<int64_t>(kMaxStringBytes / 2) ||
        static_cast<uint64_t>(units) * 2u > r.remaining()) {
        return fail(ctx, ErrorCode::ParseError, std::string("UTF-16 FString length out of bounds for ") + what);
    }
    const size_t n = static_cast<size_t>(units) * 2u;
    out.bytes.resize(n);
    if (n != 0) r.read_bytes(&out.bytes[0], n);
    if (n < 2 || out.bytes[n - 2] != '\0' || out.bytes[n - 1] != '\0') {
        return fail(ctx, ErrorCode::ParseError, std::string("UTF-16 FString missing NUL terminator for ") + what);
    }
    return true;
}

bool read_type_tree(Reader& r, ParseCtx& ctx, GvasTypeTree& out, size_t depth) {
    if (depth > kGvasMaxTypeTreeDepth) {
        return fail(ctx, ErrorCode::ParseError, "type tree nesting too deep");
    }
    GvasFString node_name;
    if (!read_fstring(r, ctx, node_name, "TypeTree node name")) return false;
    out.name = node_name.text();
    if (out.name.empty()) {
        return fail(ctx, ErrorCode::ParseError, "empty TypeTree node name");
    }
    uint32_t child_count = 0;
    if (!r.read_u32(child_count)) return fail(ctx, ErrorCode::ParseError, "truncated TypeTree child count");
    if (child_count > 4096u || static_cast<size_t>(child_count) > r.remaining() / 8u) {
        return fail(ctx, ErrorCode::ParseError, "TypeTree child count out of bounds");
    }
    out.children.clear();
    out.children.reserve(child_count);
    for (uint32_t i = 0; i < child_count; ++i) {
        GvasTypeTree child;
        if (!read_type_tree(r, ctx, child, depth + 1)) return false;
        out.children.push_back(std::move(child));
    }
    return true;
}

bool is_map_elem_type(std::string_view name) {
    return name == "IntProperty" || name == "UInt32Property" || name == "Int64Property" ||
           name == "UInt64Property" || name == "FloatProperty" || name == "DoubleProperty" ||
           name == "StrProperty" || name == "NameProperty" || name == "EnumProperty";
}

size_t min_wire_size(std::string_view type_name) {
    if (type_name == "IntProperty" || type_name == "UInt32Property" || type_name == "FloatProperty" ||
        type_name == "StrProperty" || type_name == "NameProperty" || type_name == "EnumProperty") {
        return 4;
    }
    if (type_name == "Int64Property" || type_name == "UInt64Property" ||
        type_name == "DoubleProperty") {
        return 8;
    }
    if (type_name == "BoolProperty") return 0;
    if (type_name == "StructProperty") return 9;  // FString "None" terminator minimum
    return 0;
}

bool parse_property_list(Reader& r, ParseCtx& ctx, std::vector<GvasProperty>& out, size_t depth);

bool parse_scalar_value(const GvasTypeTree& type, Reader& r, ParseCtx& ctx, GvasValue& out) {
    const std::string& t = type.name;
    if (t == "IntProperty") {
        out.kind = GvasKind::Int;
        return r.read_i32(out.int_value) ||
               fail(ctx, ErrorCode::ParseError, "truncated IntProperty value");
    }
    if (t == "UInt32Property") {
        out.kind = GvasKind::UInt32;
        return r.read_u32(out.uint_value) ||
               fail(ctx, ErrorCode::ParseError, "truncated UInt32Property value");
    }
    if (t == "Int64Property") {
        out.kind = GvasKind::Int64;
        return r.read_i64(out.int64_value) ||
               fail(ctx, ErrorCode::ParseError, "truncated Int64Property value");
    }
    if (t == "UInt64Property") {
        out.kind = GvasKind::UInt64;
        return r.read_u64(out.uint64_value) ||
               fail(ctx, ErrorCode::ParseError, "truncated UInt64Property value");
    }
    if (t == "FloatProperty") {
        out.kind = GvasKind::Float;
        return r.read_f32(out.float_value) ||
               fail(ctx, ErrorCode::ParseError, "truncated FloatProperty value");
    }
    if (t == "DoubleProperty") {
        out.kind = GvasKind::Double;
        return r.read_f64(out.double_value) ||
               fail(ctx, ErrorCode::ParseError, "truncated DoubleProperty value");
    }
    if (t == "StrProperty") {
        out.kind = GvasKind::Str;
        return read_fstring(r, ctx, out.string_value, "StrProperty value");
    }
    if (t == "NameProperty") {
        out.kind = GvasKind::Name;
        return read_fstring(r, ctx, out.string_value, "NameProperty value");
    }
    if (t == "EnumProperty") {
        out.kind = GvasKind::Enum;
        return read_fstring(r, ctx, out.string_value, "EnumProperty value");
    }
    return fail(ctx, ErrorCode::ParseError, "not a scalar property type: " + t);
}

bool parse_typed_element(const GvasTypeTree& type, Reader& r, ParseCtx& ctx, GvasValue& out,
                         size_t depth) {
    if (is_map_elem_type(type.name)) return parse_scalar_value(type, r, ctx, out);
    if (type.name == "StructProperty") {
        if (type.children.empty()) {
            return fail(ctx, ErrorCode::ParseError, "StructProperty missing struct type tree");
        }
        if (is_native_struct_name(type.children[0].name)) {
            return fail(ctx, ErrorCode::ParseError, "native struct array element unsupported");
        }
        out.kind = GvasKind::Struct;
        return parse_property_list(r, ctx, out.struct_fields, depth + 1);
    }
    return fail(ctx, ErrorCode::ParseError, "unsupported element type: " + type.name);
}

bool parse_array_value(const GvasTypeTree& type, Reader& r, ParseCtx& ctx, GvasValue& out,
                       size_t depth, bool& raw_preserve) {
    raw_preserve = false;
    if (type.children.size() != 1) {
        return fail(ctx, ErrorCode::ParseError, "ArrayProperty type tree must have one child");
    }
    const GvasTypeTree& inner = type.children[0];
    const bool supported_inner =
        is_map_elem_type(inner.name) ||
        (inner.name == "StructProperty" && !inner.children.empty() &&
         !is_native_struct_name(inner.children[0].name));
    if (!supported_inner) {
        raw_preserve = true;
        out.kind = GvasKind::Raw;
        out.raw.resize(r.remaining());
        if (!out.raw.empty()) r.read_bytes(&out.raw[0], out.raw.size());
        return true;
    }
    int32_t count = 0;
    if (!r.read_i32(count)) return fail(ctx, ErrorCode::ParseError, "truncated array count");
    if (count < 0) return fail(ctx, ErrorCode::ParseError, "negative array count");
    const size_t min_size = min_wire_size(inner.name);
    if (min_size == 0 || static_cast<size_t>(count) > r.remaining() / min_size) {
        return fail(ctx, ErrorCode::ParseError, "array count out of bounds");
    }
    out.kind = GvasKind::Array;
    out.array_items.clear();
    out.array_items.reserve(static_cast<size_t>(count));
    for (int32_t i = 0; i < count; ++i) {
        GvasValue item;
        if (!parse_typed_element(inner, r, ctx, item, depth)) return false;
        out.array_items.push_back(std::move(item));
    }
    return true;
}

bool parse_map_value(const GvasTypeTree& type, Reader& r, ParseCtx& ctx, GvasValue& out,
                     bool& raw_preserve) {
    raw_preserve = false;
    if (type.children.size() != 2) {
        return fail(ctx, ErrorCode::ParseError, "MapProperty type tree must have two children");
    }
    const GvasTypeTree& key_type = type.children[0];
    const GvasTypeTree& value_type = type.children[1];
    if (!is_map_elem_type(key_type.name) || !is_map_elem_type(value_type.name)) {
        raw_preserve = true;
        out.kind = GvasKind::Raw;
        out.raw.resize(r.remaining());
        if (!out.raw.empty()) r.read_bytes(&out.raw[0], out.raw.size());
        return true;
    }
    int32_t removed = 0;
    if (!r.read_i32(removed)) return fail(ctx, ErrorCode::ParseError, "truncated map removed count");
    if (removed < 0) return fail(ctx, ErrorCode::ParseError, "negative map removed count");
    const size_t key_min = min_wire_size(key_type.name);
    const size_t value_min = min_wire_size(value_type.name);
    if (static_cast<size_t>(removed) > r.remaining() / key_min) {
        return fail(ctx, ErrorCode::ParseError, "map removed count out of bounds");
    }
    out.kind = GvasKind::Map;
    out.map_removed.clear();
    out.map_keys.clear();
    out.map_values.clear();
    for (int32_t i = 0; i < removed; ++i) {
        GvasValue key;
        if (!parse_scalar_value(key_type, r, ctx, key)) return false;
        out.map_removed.push_back(std::move(key));
    }
    int32_t entries = 0;
    if (!r.read_i32(entries)) return fail(ctx, ErrorCode::ParseError, "truncated map entry count");
    if (entries < 0) return fail(ctx, ErrorCode::ParseError, "negative map entry count");
    if (static_cast<size_t>(entries) > r.remaining() / (key_min + value_min)) {
        return fail(ctx, ErrorCode::ParseError, "map entry count out of bounds");
    }
    out.map_keys.reserve(static_cast<size_t>(entries));
    out.map_values.reserve(static_cast<size_t>(entries));
    for (int32_t i = 0; i < entries; ++i) {
        GvasValue key;
        GvasValue value;
        if (!parse_scalar_value(key_type, r, ctx, key)) return false;
        if (!parse_scalar_value(value_type, r, ctx, value)) return false;
        out.map_keys.push_back(std::move(key));
        out.map_values.push_back(std::move(value));
    }
    return true;
}

bool parse_property_list(Reader& r, ParseCtx& ctx, std::vector<GvasProperty>& out, size_t depth) {
    if (depth > kGvasMaxPropertyDepth) {
        return fail(ctx, ErrorCode::ParseError, "property nesting too deep");
    }
    for (;;) {
        GvasProperty prop;
        if (!read_fstring(r, ctx, prop.name, "property name")) return false;
        const std::string name = prop.name.text();
        if (name == "None") break;
        if (name.empty()) {
            return fail(ctx, ErrorCode::ParseError, "empty property name before terminator");
        }
        if (!read_type_tree(r, ctx, prop.type_tree, 0)) return false;
        if (!r.read_i32(prop.size)) {
            return fail(ctx, ErrorCode::ParseError, "truncated property size for " + name);
        }
        if (prop.size < 0) {
            return fail(ctx, ErrorCode::ParseError, "negative property size for " + name);
        }
        if (!r.read_u8(prop.tag_byte)) {
            return fail(ctx, ErrorCode::ParseError, "truncated property tag byte for " + name);
        }
        const size_t value_size = static_cast<size_t>(prop.size);
        if (value_size > r.remaining()) {
            return fail(ctx, ErrorCode::ParseError, "property value truncated for " + name);
        }
        Reader vr(r.current(), value_size);
        r.skip(value_size);

        const std::string& t = prop.type_tree.name;
        bool raw_preserve = false;
        if (t == "BoolProperty") {
            if (prop.size != 0) {
                return fail(ctx, ErrorCode::ParseError, "BoolProperty must have size 0: " + name);
            }
            prop.value.kind = GvasKind::Bool;
            prop.value.bool_value = (prop.tag_byte & kGvasBoolTrue) != 0;
        } else if (t == "IntProperty" || t == "UInt32Property" || t == "Int64Property" ||
                   t == "UInt64Property" || t == "FloatProperty" || t == "DoubleProperty" ||
                   t == "StrProperty" || t == "NameProperty" || t == "EnumProperty") {
            if (!parse_scalar_value(prop.type_tree, vr, ctx, prop.value)) return false;
        } else if (t == "StructProperty") {
            if (prop.type_tree.children.empty() ||
                prop.type_tree.children[0].name.empty()) {
                return fail(ctx, ErrorCode::ParseError,
                            "StructProperty missing struct type tree: " + name);
            }
            const std::string& struct_name = prop.type_tree.children[0].name;
            if (struct_name == "DateTime") {
                prop.value.kind = GvasKind::DateTime;
                if (prop.size != 8 || !vr.read_u64(prop.value.uint64_value)) {
                    return fail(ctx, ErrorCode::ParseError,
                                "DateTime struct must be 8 bytes: " + name);
                }
            } else if (struct_name == "IntPoint") {
                prop.value.kind = GvasKind::IntPoint;
                if (prop.size != 8 || !vr.read_i32(prop.value.point_x) ||
                    !vr.read_i32(prop.value.point_y)) {
                    return fail(ctx, ErrorCode::ParseError,
                                "IntPoint struct must be 8 bytes: " + name);
                }
            } else if (is_native_struct_name(struct_name)) {
                raw_preserve = true;
                prop.value.kind = GvasKind::Raw;
                prop.value.raw.resize(value_size);
                if (value_size != 0) vr.read_bytes(&prop.value.raw[0], value_size);
            } else {
                prop.value.kind = GvasKind::Struct;
                if (!parse_property_list(vr, ctx, prop.value.struct_fields, depth + 1)) {
                    return false;
                }
            }
        } else if (t == "ArrayProperty") {
            if (!parse_array_value(prop.type_tree, vr, ctx, prop.value, depth + 1,
                                   raw_preserve)) {
                return false;
            }
        } else if (t == "MapProperty") {
            if (!parse_map_value(prop.type_tree, vr, ctx, prop.value, raw_preserve)) {
                return false;
            }
        } else {
            raw_preserve = true;
            prop.value.kind = GvasKind::Raw;
            prop.value.raw.resize(value_size);
            if (value_size != 0) vr.read_bytes(&prop.value.raw[0], value_size);
        }
        if (raw_preserve) prop.unknown_type = true;
        if (vr.remaining() != 0) {
            return fail(ctx, ErrorCode::ParseError,
                        "property size mismatch for " + name + " (" +
                            std::to_string(value_size - vr.remaining()) + " of " +
                            std::to_string(value_size) + " bytes consumed)");
        }
        out.push_back(std::move(prop));
    }
    return true;
}

void append_fstring(std::string& out, const GvasFString& s) {
    append_i32(out, s.length);
    out.append(s.bytes);
}

bool encode_type_tree(const GvasTypeTree& tree, std::string& out) {
    if (tree.name.empty()) return false;
    append_fstring(out, GvasFString::from_text(tree.name));
    append_u32(out, static_cast<uint32_t>(tree.children.size()));
    for (const GvasTypeTree& child : tree.children) {
        if (!encode_type_tree(child, out)) return false;
    }
    return true;
}

bool encode_value_bytes(const GvasTypeTree& type, const GvasValue& value, std::string& out);

bool encode_property_list(const std::vector<GvasProperty>& props, std::string& out);

bool encode_payload(const GvasProperty& prop, std::string& out) {
    const std::string& t = prop.type_tree.name;
    if (prop.unknown_type || prop.value.kind == GvasKind::Raw) {
        if (prop.unknown_type) {
            out.append(prop.value.raw);
            return true;
        }
    }
    if (t == "BoolProperty") {
        if (prop.size != 0) {
            // size is recomputed on write; value carries no bytes
        }
        return true;
    }
    return encode_value_bytes(prop.type_tree, prop.value, out);
}

bool encode_scalar_element(const GvasTypeTree& type, const GvasValue& v, std::string& out) {
    const std::string& t = type.name;
    if (t == "IntProperty") {
        append_i32(out, v.int_value);
        return true;
    }
    if (t == "UInt32Property") {
        append_u32(out, v.uint_value);
        return true;
    }
    if (t == "Int64Property") {
        append_u64(out, static_cast<uint64_t>(v.int64_value));
        return true;
    }
    if (t == "UInt64Property") {
        append_u64(out, v.uint64_value);
        return true;
    }
    if (t == "FloatProperty") {
        append_f32(out, v.float_value);
        return true;
    }
    if (t == "DoubleProperty") {
        append_f64(out, v.double_value);
        return true;
    }
    if (t == "StrProperty" || t == "NameProperty" || t == "EnumProperty") {
        append_fstring(out, v.string_value);
        return true;
    }
    return false;
}

bool encode_value_bytes(const GvasTypeTree& type, const GvasValue& value, std::string& out) {
    const std::string& t = type.name;
    if (t == "BoolProperty") return true;
    if (is_map_elem_type(t)) return encode_scalar_element(type, value, out);
    if (t == "StructProperty") {
        if (type.children.empty()) return false;
        const std::string& struct_name = type.children[0].name;
        if (struct_name == "DateTime") {
            append_u64(out, value.uint64_value);
            return true;
        }
        if (struct_name == "IntPoint") {
            append_i32(out, value.point_x);
            append_i32(out, value.point_y);
            return true;
        }
        if (is_native_struct_name(struct_name)) {
            out.append(value.raw);
            return true;
        }
        if (!encode_property_list(value.struct_fields, out)) return false;
        append_fstring(out, GvasFString::from_text("None"));
        return true;
    }
    if (t == "ArrayProperty") {
        if (type.children.size() != 1) return false;
        const GvasTypeTree& inner = type.children[0];
        append_i32(out, static_cast<int32_t>(value.array_items.size()));
        for (const GvasValue& item : value.array_items) {
            if (!encode_value_bytes(inner, item, out)) return false;
        }
        return true;
    }
    if (t == "MapProperty") {
        if (type.children.size() != 2) return false;
        const GvasTypeTree& key_type = type.children[0];
        const GvasTypeTree& value_type = type.children[1];
        if (value.map_keys.size() != value.map_values.size()) return false;
        append_i32(out, static_cast<int32_t>(value.map_removed.size()));
        for (const GvasValue& key : value.map_removed) {
            if (!encode_scalar_element(key_type, key, out)) return false;
        }
        append_i32(out, static_cast<int32_t>(value.map_keys.size()));
        for (size_t i = 0; i < value.map_keys.size(); ++i) {
            if (!encode_scalar_element(key_type, value.map_keys[i], out)) return false;
            if (!encode_scalar_element(value_type, value.map_values[i], out)) return false;
        }
        return true;
    }
    out.append(value.raw);
    return true;
}

bool encode_property(const GvasProperty& prop, std::string& out) {
    std::string payload;
    if (!encode_payload(prop, payload)) return false;
    append_fstring(out, prop.name);
    if (!encode_type_tree(prop.type_tree, out)) return false;
    append_i32(out, static_cast<int32_t>(payload.size()));
    uint8_t tag_byte = prop.tag_byte;
    if (!prop.unknown_type && prop.type_tree.name == "BoolProperty") {
        tag_byte = static_cast<uint8_t>((tag_byte & ~kGvasBoolTrue) |
                                        (prop.value.bool_value ? kGvasBoolTrue : 0));
    }
    append_u8(out, tag_byte);
    out.append(payload);
    return true;
}

bool encode_property_list(const std::vector<GvasProperty>& props, std::string& out) {
    for (const GvasProperty& prop : props) {
        if (!encode_property(prop, out)) return false;
    }
    return true;
}

}  // namespace

GvasFString GvasFString::from_text(std::string_view text) {
    GvasFString out;
    if (text.empty()) {
        out.length = 0;
        return out;
    }
    bool ascii = true;
    for (unsigned char c : text) {
        if (c >= 0x80) {
            ascii = false;
            break;
        }
    }
    if (ascii) {
        out.length = static_cast<int32_t>(text.size() + 1);
        out.bytes.assign(text.data(), text.size());
        out.bytes.push_back('\0');
        return out;
    }
    // Decode UTF-8 into UTF-16 code units; malformed bytes become U+FFFD.
    std::u16string wide;
    size_t i = 0;
    while (i < text.size()) {
        const unsigned char c = static_cast<unsigned char>(text[i]);
        uint32_t cp = 0xFFFDu;
        size_t extra = 0;
        if (c < 0x80) {
            cp = c;
            extra = 0;
        } else if ((c & 0xE0u) == 0xC0u) {
            cp = c & 0x1Fu;
            extra = 1;
        } else if ((c & 0xF0u) == 0xE0u) {
            cp = c & 0x0Fu;
            extra = 2;
        } else if ((c & 0xF8u) == 0xF0u) {
            cp = c & 0x07u;
            extra = 3;
        } else {
            ++i;
            wide.push_back(0xFFFD);
            continue;
        }
        if (i + extra >= text.size()) {
            ++i;
            wide.push_back(0xFFFD);
            continue;
        }
        bool ok = true;
        for (size_t k = 1; k <= extra; ++k) {
            const unsigned char cc = static_cast<unsigned char>(text[i + k]);
            if ((cc & 0xC0u) != 0x80u) {
                ok = false;
                break;
            }
            cp = (cp << 6) | (cc & 0x3Fu);
        }
        if (!ok) {
            ++i;
            wide.push_back(0xFFFD);
            continue;
        }
        i += extra + 1;
        if (cp <= 0xFFFFu) {
            wide.push_back(static_cast<char16_t>(cp));
        } else {
            cp -= 0x10000u;
            wide.push_back(static_cast<char16_t>(0xD800u + (cp >> 10)));
            wide.push_back(static_cast<char16_t>(0xDC00u + (cp & 0x3FFu)));
        }
    }
    wide.push_back(0);
    out.length = -static_cast<int32_t>(wide.size());
    out.bytes.resize(wide.size() * 2u);
    for (size_t k = 0; k < wide.size(); ++k) {
        out.bytes[k * 2] = static_cast<char>(wide[k] & 0xFFu);
        out.bytes[k * 2 + 1] = static_cast<char>((wide[k] >> 8) & 0xFFu);
    }
    return out;
}

std::string GvasFString::text() const {
    if (length == 0) return std::string();
    if (length > 0) {
        size_t n = bytes.size();
        if (n != 0 && bytes.back() == '\0') --n;
        return bytes.substr(0, n);
    }
    size_t units = bytes.size() / 2u;
    if (units != 0) --units;  // trailing NUL unit
    std::string out;
    for (size_t i = 0; i < units; ++i) {
        uint16_t u = static_cast<uint16_t>(static_cast<unsigned char>(bytes[i * 2])) |
                     (static_cast<uint16_t>(static_cast<unsigned char>(bytes[i * 2 + 1])) << 8);
        uint32_t cp = u;
        if (u >= 0xD800u && u <= 0xDBFFu && i + 1 < units) {
            const uint16_t lo =
                static_cast<uint16_t>(static_cast<unsigned char>(bytes[(i + 1) * 2])) |
                (static_cast<uint16_t>(static_cast<unsigned char>(bytes[(i + 1) * 2 + 1])) << 8);
            if (lo >= 0xDC00u && lo <= 0xDFFFu) {
                cp = 0x10000u + ((static_cast<uint32_t>(u - 0xD800u) << 10) |
                                 static_cast<uint32_t>(lo - 0xDC00u));
                ++i;
            }
        }
        if (cp < 0x80u) {
            out.push_back(static_cast<char>(cp));
        } else if (cp < 0x800u) {
            out.push_back(static_cast<char>(0xC0u | (cp >> 6)));
            out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        } else if (cp < 0x10000u) {
            out.push_back(static_cast<char>(0xE0u | (cp >> 12)));
            out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
            out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        } else {
            out.push_back(static_cast<char>(0xF0u | (cp >> 18)));
            out.push_back(static_cast<char>(0x80u | ((cp >> 12) & 0x3Fu)));
            out.push_back(static_cast<char>(0x80u | ((cp >> 6) & 0x3Fu)));
            out.push_back(static_cast<char>(0x80u | (cp & 0x3Fu)));
        }
    }
    return out;
}

bool GvasHeader::operator==(const GvasHeader& other) const {
    return file_version == other.file_version && ue4_version == other.ue4_version &&
           ue5_version == other.ue5_version && engine_major == other.engine_major &&
           engine_minor == other.engine_minor && engine_patch == other.engine_patch &&
           engine_changelist == other.engine_changelist && engine_branch == other.engine_branch &&
           custom_version_format == other.custom_version_format &&
           custom_versions == other.custom_versions;
}

GvasHeader default_gvas_header() {
    GvasHeader h;
    h.file_version = kGvasFileVersion;
    h.ue4_version = kGvasPackageVersionUe4;
    h.ue5_version = kGvasPackageVersionUe5;
    h.engine_major = kGvasEngineMajor;
    h.engine_minor = kGvasEngineMinor;
    h.engine_patch = kGvasEnginePatch;
    h.engine_changelist = kGvasEngineChangelist;
    h.engine_branch = GvasFString::from_text(kGvasEngineBranch);
    h.custom_version_format = kGvasCustomVersionFormat;
    // Captured verbatim from the original SaveGameToMemory output header
    // (83 entries, 0x38..0x6b4 in the default save fixture).
    h.custom_versions = {
        {{0x22, 0xd5, 0x54, 0x9c, 0xbe, 0x4f, 0x26, 0xa8, 0x46, 0x07, 0x21, 0x94, 0xd0, 0x82, 0xb4, 0x61}, 44},
        {{0xa3, 0x5c, 0x91, 0x62, 0xf7, 0x4b, 0x8e, 0x1c, 0xc7, 0x12, 0x0e, 0xa3, 0xf7, 0x9d, 0x21, 0xc8}, 44},
        {{0x24, 0x0d, 0x40, 0xcc, 0x7b, 0x4e, 0xe9, 0xe0, 0x83, 0xa2, 0xf9, 0x9b, 0x27, 0xc0, 0xc0, 0xdc}, 0},
        {{0xe4, 0x32, 0xd8, 0xb0, 0x0d, 0x4f, 0x89, 0x1f, 0xb7, 0x7e, 0xcf, 0xac, 0xa2, 0x4a, 0xfd, 0x36}, 10},
        {{0x28, 0x43, 0xc6, 0xe1, 0x53, 0x4d, 0x2c, 0xa2, 0x86, 0x8e, 0x6c, 0xa3, 0x8c, 0xbd, 0x17, 0x64}, 0},
        {{0x3c, 0xc1, 0x5e, 0x37, 0xfb, 0x48, 0xe4, 0x06, 0xf0, 0x84, 0x00, 0xb5, 0x7e, 0x71, 0x2a, 0x26}, 4},
        {{0xed, 0x68, 0xb0, 0xe4, 0xe9, 0x42, 0x94, 0xf4, 0x0b, 0xda, 0x31, 0xa2, 0x41, 0xbb, 0x46, 0x2e}, 40},
        {{0x3f, 0x74, 0xfc, 0xcf, 0x80, 0x44, 0xb0, 0x43, 0xdf, 0x14, 0x91, 0x93, 0x73, 0x20, 0x1d, 0x17}, 37},
        {{0xb5, 0x49, 0x2b, 0xb0, 0xe9, 0x44, 0x20, 0xbb, 0xb7, 0x32, 0x04, 0xa3, 0x60, 0x03, 0xe4, 0x52}, 3},
        {{0x5c, 0x10, 0xe4, 0xa4, 0xb5, 0x49, 0xa1, 0x59, 0xc4, 0x40, 0xc5, 0xa7, 0xee, 0xdf, 0x7e, 0x54}, 0},
        {{0xc9, 0x31, 0xc8, 0x39, 0xdc, 0x47, 0xe6, 0x5a, 0x17, 0x9c, 0x44, 0x9a, 0x7c, 0x8e, 0x1c, 0x3e}, 0},
        {{0x33, 0x1b, 0xf0, 0x78, 0x98, 0x4f, 0xea, 0xeb, 0xea, 0x84, 0xb4, 0xb9, 0xa2, 0x5a, 0xb9, 0xcc}, 20},
        {{0x0f, 0x38, 0x31, 0x66, 0xe0, 0x43, 0x4d, 0x2d, 0x27, 0xcf, 0x09, 0x80, 0x5a, 0xa9, 0x56, 0x69}, 0},
        {{0x9f, 0x8b, 0xf8, 0x12, 0xfc, 0x4a, 0x75, 0x88, 0x0c, 0xd9, 0x7c, 0xa6, 0x29, 0xbd, 0x3a, 0x38}, 49},
        {{0x4c, 0xe7, 0x5a, 0x7b, 0x10, 0x4c, 0x70, 0xd2, 0x98, 0x57, 0x58, 0xa9, 0x5a, 0x2a, 0x21, 0x0b}, 13},
        {{0x18, 0x69, 0x29, 0xd7, 0xdd, 0x4b, 0xd6, 0x1d, 0xa8, 0x64, 0xe2, 0x9d, 0x84, 0x38, 0xc1, 0x3c}, 3},
        {{0x78, 0x52, 0xa1, 0xc2, 0xfe, 0x4a, 0xe7, 0xbf, 0xff, 0x90, 0x17, 0x6c, 0x55, 0xf7, 0x1d, 0x53}, 1},
        {{0xd4, 0xa3, 0xac, 0x6e, 0xc1, 0x4c, 0xec, 0x40, 0xed, 0x8b, 0x86, 0xb7, 0xc5, 0x8f, 0x42, 0x09}, 3},
        {{0xdd, 0x75, 0xe5, 0x29, 0x27, 0x46, 0xa3, 0xe0, 0x76, 0xd2, 0x10, 0x9d, 0xea, 0xdc, 0x2c, 0x23}, 17},
        {{0x5d, 0xa6, 0x43, 0xaf, 0x47, 0x49, 0xd3, 0x7f, 0x8e, 0x3e, 0x73, 0x98, 0x05, 0xbb, 0xc1, 0xd9}, 15},
        {{0xec, 0x6c, 0x26, 0x6b, 0x8f, 0x4b, 0xc7, 0x1e, 0xd9, 0xe4, 0x0b, 0xa3, 0x07, 0xfc, 0x42, 0x09}, 1},
        {{0x61, 0x3d, 0xf7, 0x0d, 0xea, 0x47, 0x3f, 0xa2, 0xe9, 0x89, 0x27, 0xb7, 0x9a, 0x49, 0x41, 0x0c}, 1},
        {{0x86, 0x18, 0x1d, 0x60, 0x84, 0x4f, 0x64, 0xac, 0xde, 0xd3, 0x16, 0xaa, 0xd6, 0xc7, 0xea, 0x0d}, 268},
        {{0x5b, 0x2c, 0xbc, 0x8d, 0xe0, 0x43, 0xa7, 0x54, 0xbb, 0xfc, 0x68, 0xa7, 0x60, 0x90, 0xa2, 0x7d}, 8},
        {{0xb7, 0x06, 0x4c, 0x5b, 0xf8, 0x4a, 0x63, 0x24, 0x70, 0xbf, 0x5b, 0x80, 0xdd, 0xd0, 0xf5, 0xcd}, 15},
        {{0x68, 0x63, 0x08, 0xe7, 0x58, 0x4c, 0x23, 0x6b, 0x70, 0x1b, 0x39, 0x84, 0x91, 0x5e, 0x26, 0x16}, 20},
        {{0xd6, 0xbc, 0xff, 0x9d, 0x58, 0x01, 0x4f, 0x49, 0x82, 0x12, 0x21, 0xe2, 0x88, 0xa8, 0x92, 0x3c}, 11},
        {{0xac, 0xd0, 0xae, 0xf2, 0x6f, 0x41, 0xfe, 0x9a, 0x7f, 0xaa, 0x64, 0x86, 0xfc, 0xd6, 0x26, 0xfa}, 1},
        {{0x0b, 0x1f, 0x4f, 0x17, 0xa5, 0x45, 0xc6, 0xb4, 0xe8, 0x2e, 0x3f, 0xb1, 0x7d, 0x91, 0xfb, 0xd0}, 10},
        {{0x83, 0x4a, 0xf9, 0x35, 0x6c, 0x40, 0x58, 0xe2, 0xf5, 0x09, 0x18, 0xa3, 0x7c, 0x24, 0x10, 0x96}, 41},
        {{0x6e, 0xc1, 0x8f, 0xb6, 0xe2, 0x42, 0x1b, 0x8b, 0x5c, 0x21, 0x53, 0xb4, 0xfe, 0x44, 0x88, 0x05}, 1},
        {{0x06, 0x85, 0xe1, 0xb2, 0xc2, 0xcf, 0x73, 0x42, 0xbb, 0xf4, 0x4e, 0xa5, 0x07, 0xba, 0x8b, 0x75}, 1},
        {{0x36, 0x89, 0xf5, 0x64, 0xba, 0x42, 0x1b, 0xfd, 0x89, 0x72, 0x96, 0xba, 0x4e, 0xfa, 0xd0, 0xd5}, 1},
        {{0x81, 0xd5, 0x7d, 0x69, 0xab, 0x41, 0x4f, 0xe6, 0xec, 0x51, 0x4a, 0xaa, 0x28, 0xb6, 0xb7, 0xbe}, 123},
        {{0x42, 0x5e, 0x9b, 0xd8, 0x46, 0x4d, 0xbd, 0x24, 0xa8, 0xac, 0x12, 0x84, 0x79, 0x17, 0x64, 0xdf}, 68},
        {{0x52, 0x5d, 0xda, 0x59, 0x48, 0x49, 0x32, 0x12, 0x78, 0x59, 0x78, 0xb8, 0x8b, 0xe9, 0xb8, 0x70}, 9},
        {{0x27, 0xd8, 0x0e, 0x6f, 0x95, 0x48, 0x09, 0xa6, 0x8d, 0x99, 0x91, 0x9c, 0xa4, 0x0e, 0x18, 0x90}, 2},
        {{0xe3, 0x8b, 0xd5, 0x30, 0x82, 0x42, 0xea, 0x95, 0x59, 0xb1, 0xe3, 0xa6, 0x6a, 0xb0, 0xeb, 0xd8}, 1},
        {{0xe7, 0x9e, 0x7f, 0x71, 0x3a, 0x49, 0xb0, 0xe9, 0x32, 0x91, 0xb3, 0x88, 0x07, 0x81, 0x38, 0x1b}, 24},
        {{0xaa, 0x1c, 0x1e, 0xe2, 0x5e, 0x42, 0x47, 0xaf, 0xd4, 0x6a, 0xbf, 0x89, 0xbb, 0xa8, 0x44, 0x4c}, 0},
        {{0x7e, 0x15, 0x4a, 0x13, 0xa3, 0x49, 0xe2, 0xd5, 0x3c, 0x84, 0x4e, 0x8d, 0x31, 0x9e, 0xfe, 0x98}, 5},
        {{0xfc, 0x09, 0xc4, 0x68, 0x86, 0x49, 0x95, 0x70, 0xd2, 0xac, 0x63, 0x89, 0x83, 0x51, 0x86, 0xc4}, 3},
        {{0x2e, 0x20, 0x13, 0x95, 0x79, 0xb2, 0xa1, 0xeb, 0xba, 0xe5, 0x7f, 0xf1, 0xf2, 0xc3, 0x90, 0xab}, 5},
        {{0x1c, 0x1b, 0xe3, 0xb6, 0xec, 0x11, 0x9f, 0xd2, 0x85, 0x9f, 0x7e, 0x85, 0xe2, 0x70, 0x99, 0x6f}, 1},
        {{0x40, 0xeb, 0x56, 0x4a, 0xdc, 0x11, 0xf5, 0x10, 0x7e, 0x34, 0xd3, 0x92, 0xe7, 0x6a, 0xc9, 0xb2}, 3},
        {{0xf2, 0x15, 0xc2, 0xdc, 0xd0, 0x4c, 0xb4, 0x6c, 0xa0, 0xa2, 0x93, 0x96, 0x23, 0x6d, 0x6a, 0xbe}, 2},
        {{0x8a, 0x99, 0x17, 0x84, 0xec, 0x43, 0xc0, 0xbb, 0x19, 0xd1, 0xb3, 0x81, 0x22, 0x27, 0x2d, 0x07}, 19},
        {{0x00, 0x4a, 0x8a, 0xd7, 0x97, 0x46, 0x58, 0xe8, 0xb5, 0x19, 0xa8, 0xba, 0xb4, 0x46, 0x7d, 0x48}, 18},
        {{0x86, 0xf8, 0x79, 0x55, 0x1f, 0x4c, 0x3a, 0x93, 0x7b, 0x08, 0xba, 0x83, 0x2f, 0xb9, 0x61, 0x63}, 2},
        {{0x52, 0xbe, 0x2f, 0x61, 0x0b, 0x40, 0x53, 0xda, 0x91, 0x4f, 0x0d, 0x91, 0x7c, 0x85, 0xb1, 0x9f}, 1},
        {{0x01, 0x53, 0xd2, 0x79, 0xf8, 0x41, 0xaf, 0x47, 0xe7, 0x10, 0xcf, 0xad, 0x16, 0x5c, 0x41, 0x97}, 2},
        {{0x75, 0x3f, 0x4e, 0x80, 0x49, 0x4b, 0x88, 0x70, 0x06, 0x8c, 0xd6, 0xa4, 0xdc, 0xb6, 0x7e, 0x3c}, 5},
        {{0xf4, 0x48, 0xd0, 0x1e, 0x68, 0x4c, 0x2e, 0x2f, 0xa4, 0x53, 0xd0, 0x89, 0x2d, 0x10, 0x8f, 0xf1}, 1},
        {{0xea, 0xb7, 0x62, 0xa4, 0x3a, 0x4e, 0x99, 0xf4, 0x1f, 0xec, 0xc1, 0x99, 0xb2, 0xe1, 0x24, 0x82}, 4},
        {{0x4f, 0x35, 0x9d, 0x50, 0x2f, 0x49, 0xe6, 0xf6, 0xb2, 0x85, 0x49, 0xa7, 0x1c, 0x63, 0x3c, 0x07}, 0},
        {{0xbd, 0xfd, 0xb5, 0x2e, 0x10, 0x4d, 0xac, 0x01, 0x8f, 0xf3, 0x36, 0x81, 0xda, 0xa5, 0x93, 0x33}, 5},
        {{0x78, 0x56, 0x34, 0x12, 0x78, 0x56, 0x34, 0x12, 0x78, 0x56, 0x34, 0x12, 0x78, 0x56, 0x34, 0x12}, 5},
        {{0x8e, 0xe1, 0xaf, 0x23, 0x58, 0x4e, 0xe1, 0x4c, 0x52, 0xc2, 0x61, 0x8d, 0xb7, 0xbe, 0x53, 0xb9}, 11},
        {{0x3e, 0xf0, 0xa4, 0x95, 0xe4, 0x49, 0x0b, 0x7e, 0x56, 0xd3, 0x43, 0xba, 0xd9, 0x87, 0xff, 0x94}, 7},
        {{0x19, 0x4d, 0x0c, 0x43, 0x70, 0x49, 0x54, 0x71, 0x69, 0x9b, 0x69, 0x87, 0xe5, 0xb0, 0x90, 0xdf}, 15},
        {{0xbd, 0x32, 0xfe, 0xaa, 0x14, 0x4c, 0x95, 0x53, 0x25, 0x5e, 0x6a, 0xb6, 0xdd, 0xd1, 0x32, 0x10}, 1},
        {{0xf2, 0x0a, 0x68, 0xfb, 0xa3, 0x4b, 0xef, 0x59, 0xb5, 0x19, 0xa8, 0xba, 0x3d, 0x44, 0xc8, 0x73}, 2},
        {{0x0e, 0xb7, 0x50, 0x99, 0x17, 0x4e, 0x1a, 0xb4, 0x0d, 0xfa, 0xcc, 0xbb, 0xd6, 0x7f, 0x81, 0x57}, 1},
        {{0xfa, 0x7a, 0xf5, 0xfc, 0x83, 0x42, 0x76, 0x50, 0x58, 0xe6, 0xa9, 0xb9, 0x32, 0x2d, 0xa0, 0xff}, 93},
        {{0x31, 0x13, 0xe2, 0x28, 0x23, 0x47, 0x1f, 0x50, 0x64, 0xfa, 0x10, 0x81, 0x1e, 0xda, 0x10, 0xea}, 19},
        {{0xde, 0xf0, 0xc4, 0x60, 0x34, 0x4c, 0x26, 0x8b, 0x01, 0x72, 0x93, 0xaa, 0xcc, 0x09, 0xff, 0x5d}, 1},
        {{0xa9, 0x8c, 0xcb, 0x8b, 0x7c, 0x49, 0x2b, 0x64, 0x54, 0x98, 0x75, 0xab, 0xe1, 0x5c, 0x87, 0x44}, 1},
        {{0x27, 0xc2, 0x26, 0x54, 0xb2, 0x45, 0x31, 0x4b, 0x1f, 0xed, 0x9b, 0x9b, 0x26, 0xb1, 0x7f, 0x32}, 2},
        {{0xed, 0x0a, 0x31, 0x11, 0x61, 0x4d, 0x55, 0x2e, 0xa3, 0x9a, 0x67, 0xaf, 0x2c, 0x08, 0xa1, 0xc5}, 17},
        {{0xed, 0x0a, 0x31, 0x11, 0x61, 0x4d, 0x55, 0x2e, 0xa3, 0x9a, 0x67, 0xaf, 0x2a, 0x08, 0xa1, 0xc5}, 7},
        {{0x4e, 0x7c, 0xe7, 0x82, 0xa5, 0x43, 0x23, 0x33, 0xc5, 0x13, 0x6b, 0xb4, 0xf3, 0x0d, 0x31, 0x97}, 0},
        {{0x7b, 0x47, 0x25, 0x09, 0x01, 0x40, 0x3d, 0x76, 0x73, 0xd6, 0x91, 0x9d, 0x11, 0xb4, 0x75, 0x0b}, 1},
        {{0x1b, 0x21, 0x88, 0x42, 0xc6, 0x16, 0x48, 0x45, 0xb2, 0x67, 0x76, 0x1a, 0x00, 0x2a, 0x7a, 0x50}, 1},
        {{0xe7, 0xa3, 0x04, 0x63, 0x59, 0x4f, 0x59, 0x00, 0xbd, 0x21, 0xfc, 0x8c, 0x4e, 0xfd, 0x21, 0x77}, 0},
        {{0x9b, 0x95, 0x49, 0xdc, 0xe7, 0x4d, 0xc0, 0x53, 0x88, 0xea, 0x56, 0x91, 0x39, 0x5d, 0x7c, 0x5e}, 25},
        {{0xfb, 0x0c, 0x82, 0xa7, 0x59, 0x43, 0xa7, 0x20, 0x14, 0x2c, 0x54, 0x8c, 0x50, 0xcf, 0x23, 0x96}, 43},
        {{0x1a, 0x5c, 0x8a, 0xe6, 0x0d, 0xca, 0xc3, 0x42, 0xb2, 0x41, 0x14, 0xb0, 0xdd, 0xf2, 0xc1, 0x28}, 33},
        {{0x85, 0xd2, 0xf3, 0xb7, 0x08, 0x5e, 0x1c, 0x4a, 0x71, 0x9f, 0x6b, 0x2d, 0x14, 0x8a, 0x0e, 0xc5}, 6},
        {{0xaa, 0xe1, 0xed, 0x93, 0x75, 0x73, 0xca, 0x10, 0x28, 0x8a, 0xf9, 0x4d, 0xa0, 0x57, 0xb1, 0x49}, 14},
        {{0x78, 0xbb, 0xdf, 0xf6, 0xe4, 0xa0, 0x50, 0xbb, 0x4d, 0xb8, 0x18, 0x40, 0x23, 0xaf, 0xcb, 0x60}, 14},
        {{0x9b, 0x35, 0x49, 0xdc, 0xe7, 0x4d, 0xc0, 0x53, 0x88, 0xea, 0x26, 0x91, 0x39, 0x5d, 0x1c, 0x5e}, 0},
        {{0x96, 0x51, 0x96, 0xab, 0xfc, 0x08, 0xd8, 0x45, 0x8d, 0x22, 0xd7, 0xb7, 0x9e, 0x56, 0xad, 0x78}, 1},
        {{0xcd, 0xb0, 0x8a, 0xcb, 0xde, 0x4b, 0x8c, 0xe7, 0x93, 0x13, 0x62, 0xa8, 0x62, 0xef, 0xe9, 0x14}, 0},
    };
    return h;
}

bool is_modeled_gvas_property_type(std::string_view type_name) {
    return type_name == "BoolProperty" || type_name == "IntProperty" ||
           type_name == "UInt32Property" || type_name == "Int64Property" ||
           type_name == "UInt64Property" || type_name == "FloatProperty" ||
           type_name == "DoubleProperty" || type_name == "StrProperty" ||
           type_name == "NameProperty" || type_name == "EnumProperty" ||
           type_name == "StructProperty" || type_name == "ArrayProperty" ||
           type_name == "MapProperty";
}

bool is_native_struct_name(std::string_view struct_name) {
    // Native (non-tagged) UE structs.  DateTime and IntPoint have typed
    // handling in the parser; the remaining names are preserved raw.
    static const char* kNative[] = {
        "DateTime", "IntPoint", "Vector", "Vector2D", "Vector3f", "Vector3d", "Vector4",
        "Vector4f", "Vector4d", "Rotator", "Rotator3f", "Rotator3d", "Quat", "Quat4f", "Quat4d",
        "Color", "LinearColor", "Guid", "Box", "Box2D", "Box3f", "Box3d", "Matrix", "Plane",
        "Sphere", "Range", "Interval", "SoftObjectPath", "SoftClassPath", "FrameNumber",
        "FrameTime", "Timecode", "RichCurveKey", "KeyHandleMap", "GameplayTagContainer",
    };
    for (const char* n : kNative) {
        if (struct_name == n) return true;
    }
    return false;
}

const GvasProperty* find_gvas_property(const std::vector<GvasProperty>& properties,
                                       std::string_view name) {
    for (const GvasProperty& p : properties) {
        if (p.name.text() == name) return &p;
    }
    return nullptr;
}

const GvasProperty* GvasDocument::find(const std::string& name) const {
    return find_gvas_property(properties, name);
}

bool GvasDocument::has_unknown_properties() const {
    for (const GvasProperty& prop : properties) {
        if (prop.unknown_type) return true;
    }
    return false;
}

GvasDocument make_gvas_document(std::string_view class_name) {
    GvasDocument doc;
    doc.header = default_gvas_header();
    doc.class_name = GvasFString::from_text(class_name);
    doc.class_leading_byte = 0;
    doc.trailer = {{0, 0, 0, 0}};
    return doc;
}

Result<GvasDocument> parse_gvas(std::string_view bytes) {
    return parse_gvas(bytes, GvasParseOptions{});
}

Result<GvasDocument> parse_gvas(std::string_view bytes, const GvasParseOptions& options) {
    ParseCtx ctx;
    Reader r(bytes);
    char magic[4];
    if (!r.read_bytes(magic, 4) || std::memcmp(magic, "GVAS", 4) != 0) {
        return Result<GvasDocument>::failure(ErrorCode::InvalidEnvelope,
                                             "bad GVAS magic (expected 47 56 41 53)");
    }
    GvasDocument doc;
    if (!r.read_i32(doc.header.file_version)) {
        return Result<GvasDocument>::failure(ErrorCode::ParseError, "truncated GVAS header");
    }
    if (options.tolerant_version) {
        // Original loader 0x1428902f1: `cmp [rsp+0x54], 3; jl legacy`.  The
        // legacy layout is not used by the shipping writer, so < 3 is
        // rejected; >= 3 is parsed with the recovered v3 layout and the
        // package-version floors are not enforced (probes accepted v4 with
        // UE4 523 / UE5 1019).
        if (doc.header.file_version < kGvasFileVersion) {
            return Result<GvasDocument>::failure(
                ErrorCode::UnsupportedVersion,
                "GVAS FileVersion " + std::to_string(doc.header.file_version) +
                    " is older than the recovered v3 layout");
        }
    } else if (doc.header.file_version != kGvasFileVersion) {
        return Result<GvasDocument>::failure(
            ErrorCode::UnsupportedVersion,
            "unsupported GVAS FileVersion " + std::to_string(doc.header.file_version) +
                " (host loader accepts only " + std::to_string(kGvasFileVersion) + ")");
    }
    if (!r.read_i32(doc.header.ue4_version) || !r.read_i32(doc.header.ue5_version) ||
        !r.read_u16(doc.header.engine_major) || !r.read_u16(doc.header.engine_minor) ||
        !r.read_u16(doc.header.engine_patch) || !r.read_u32(doc.header.engine_changelist)) {
        return Result<GvasDocument>::failure(ErrorCode::ParseError, "truncated GVAS header");
    }
    if (!options.tolerant_version &&
        (doc.header.ue4_version < kGvasPackageVersionUe4 ||
         doc.header.ue5_version < kGvasPackageVersionUe5)) {
        return Result<GvasDocument>::failure(
            ErrorCode::UnsupportedVersion,
            "unsupported package file version UE4=" + std::to_string(doc.header.ue4_version) +
                " UE5=" + std::to_string(doc.header.ue5_version));
    }
    if (!read_fstring(r, ctx, doc.header.engine_branch, "engine branch")) {
        return Result<GvasDocument>::failure(ctx.code, ctx.message);
    }
    if (!r.read_i32(doc.header.custom_version_format)) {
        return Result<GvasDocument>::failure(ErrorCode::ParseError, "truncated custom version format");
    }
    if (doc.header.custom_version_format != kGvasCustomVersionFormat) {
        return Result<GvasDocument>::failure(
            ErrorCode::UnsupportedVersion,
            "unsupported CustomVersionFormat " +
                std::to_string(doc.header.custom_version_format));
    }
    int32_t custom_count = 0;
    if (!r.read_i32(custom_count) || custom_count < 0 ||
        static_cast<size_t>(custom_count) > kGvasMaxCustomVersions ||
        static_cast<size_t>(custom_count) > r.remaining() / 20u) {
        return Result<GvasDocument>::failure(ErrorCode::ParseError,
                                             "invalid custom version count");
    }
    doc.header.custom_versions.resize(static_cast<size_t>(custom_count));
    for (int32_t i = 0; i < custom_count; ++i) {
        GvasCustomVersion& cv = doc.header.custom_versions[static_cast<size_t>(i)];
        if (!r.read_bytes(cv.guid.data(), cv.guid.size()) || !r.read_i32(cv.version)) {
            return Result<GvasDocument>::failure(ErrorCode::ParseError,
                                                 "truncated custom version entry");
        }
    }
    if (!read_fstring(r, ctx, doc.class_name, "save game class name")) {
        return Result<GvasDocument>::failure(ctx.code, ctx.message);
    }
    if (doc.class_name.text().empty()) {
        return Result<GvasDocument>::failure(ErrorCode::ParseError, "empty save game class name");
    }
    if (!r.read_u8(doc.class_leading_byte)) {
        return Result<GvasDocument>::failure(ErrorCode::ParseError,
                                             "truncated byte after save game class name");
    }
    if (!parse_property_list(r, ctx, doc.properties, 0)) {
        return Result<GvasDocument>::failure(ctx.code, ctx.message);
    }
    if (r.remaining() != 4) {
        return Result<GvasDocument>::failure(
            ErrorCode::ParseError,
            r.remaining() < 4 ? "truncated GVAS trailer"
                              : "trailing bytes after GVAS trailer");
    }
    r.read_bytes(doc.trailer.data(), doc.trailer.size());
    return Result<GvasDocument>::success(std::move(doc));
}

Result<std::string> serialize_gvas(const GvasDocument& doc) {
    std::string out;
    out.reserve(2048);
    out.append("GVAS", 4);
    append_i32(out, doc.header.file_version);
    append_i32(out, doc.header.ue4_version);
    append_i32(out, doc.header.ue5_version);
    append_u16(out, doc.header.engine_major);
    append_u16(out, doc.header.engine_minor);
    append_u16(out, doc.header.engine_patch);
    append_u32(out, doc.header.engine_changelist);
    append_fstring(out, doc.header.engine_branch);
    append_i32(out, doc.header.custom_version_format);
    if (doc.header.custom_versions.size() > kGvasMaxCustomVersions) {
        return Result<std::string>::failure(ErrorCode::ValidationFailed,
                                            "too many custom version entries");
    }
    append_i32(out, static_cast<int32_t>(doc.header.custom_versions.size()));
    for (const GvasCustomVersion& cv : doc.header.custom_versions) {
        out.append(reinterpret_cast<const char*>(cv.guid.data()), cv.guid.size());
        append_i32(out, cv.version);
    }
    append_fstring(out, doc.class_name);
    append_u8(out, doc.class_leading_byte);
    if (!encode_property_list(doc.properties, out)) {
        return Result<std::string>::failure(ErrorCode::ValidationFailed,
                                            "failed to encode GVAS property list");
    }
    append_fstring(out, GvasFString::from_text("None"));
    out.append(reinterpret_cast<const char*>(doc.trailer.data()), doc.trailer.size());
    return Result<std::string>::success(std::move(out));
}

}  // namespace save
}  // namespace dg
