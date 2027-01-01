// UE 5.8 GVAS SaveGame container codec recovered from the shipping build
// (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe).  This is the real on-disk
// format written by GameplayStatics::SaveGameToSlot -> SaveGameToMemory
// (writer VA 0x14289ad60, loader VA 0x142890130) and stored raw in
// %LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/<slot>.sav.
//
// The codec parses and serializes the complete tag stream:
//   * GVAS header (FileVersion=3, UE4/UE5 package versions, engine version,
//     branch string, CustomVersionFormat=3 and the 83 custom version entries)
//   * SaveGameClassName FString + one observed leading byte (0x00)
//   * tagged properties (FString name, type tree, i32 size, u8 tag byte,
//     value bytes) terminated by the FString "None"
//   * 4-byte trailer (writer emits 00 00 00 00)
//
// Supported property types are the ones observed in the recovered classes:
// Bool, Int, UInt32, Int64, UInt64, Float, Double, Str, Name, Enum,
// StructProperty (DateTime, IntPoint and tagged nested structs), ArrayProperty
// (Int/UInt32/Int64/UInt64/Float/Double/Name/Str/Enum/Struct elements) and
// MapProperty (scalar keys/values).  Any other type is preserved verbatim as
// raw value bytes and flagged explicitly through GvasProperty::unknown_type.
#pragma once

#include <array>
#include <cstdint>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/save/error.hpp"

namespace dg {
namespace save {

constexpr int32_t kGvasFileVersion = 3;
constexpr int32_t kGvasPackageVersionUe4 = 522;
constexpr int32_t kGvasPackageVersionUe5 = 1018;
constexpr int32_t kGvasCustomVersionFormat = 3;
constexpr uint16_t kGvasEngineMajor = 5;
constexpr uint16_t kGvasEngineMinor = 8;
constexpr uint16_t kGvasEnginePatch = 4;
constexpr uint32_t kGvasEngineChangelist = 58902052u;
constexpr const char* kGvasEngineBranch = "++UE5+Release-5.8";
constexpr size_t kGvasCustomVersionCount = 83;
constexpr uint8_t kGvasBoolTrue = 0x10;
constexpr uint8_t kGvasBoolFalse = 0x00;
constexpr size_t kGvasMaxTypeTreeDepth = 16;
constexpr size_t kGvasMaxPropertyDepth = 32;
constexpr size_t kGvasMaxCustomVersions = 4096;

// UE FString wire representation.  Positive length counts ANSI bytes including
// the NUL terminator; negative length counts UTF-16 code units including the
// NUL terminator; zero is the empty string (no bytes on the wire).  Raw bytes
// are kept so parse -> serialize is byte exact for any original encoding.
struct GvasFString {
    int32_t length = 0;
    std::string bytes;

    static GvasFString from_text(std::string_view text);
    std::string text() const;
    bool empty_text() const { return text().empty(); }
    bool operator==(const GvasFString& other) const {
        return length == other.length && bytes == other.bytes;
    }
    bool operator!=(const GvasFString& other) const { return !(*this == other); }
};

struct GvasCustomVersion {
    std::array<uint8_t, 16> guid{};
    int32_t version = 0;
    bool operator==(const GvasCustomVersion& other) const {
        return guid == other.guid && version == other.version;
    }
};

struct GvasHeader {
    int32_t file_version = kGvasFileVersion;
    int32_t ue4_version = kGvasPackageVersionUe4;
    int32_t ue5_version = kGvasPackageVersionUe5;
    uint16_t engine_major = kGvasEngineMajor;
    uint16_t engine_minor = kGvasEngineMinor;
    uint16_t engine_patch = kGvasEnginePatch;
    uint32_t engine_changelist = kGvasEngineChangelist;
    GvasFString engine_branch;
    int32_t custom_version_format = kGvasCustomVersionFormat;
    std::vector<GvasCustomVersion> custom_versions;

    bool operator==(const GvasHeader& other) const;
    bool operator!=(const GvasHeader& other) const { return !(*this == other); }
};

struct GvasTypeTree {
    std::string name;
    std::vector<GvasTypeTree> children;

    const GvasTypeTree* child(size_t index) const {
        return index < children.size() ? &children[index] : nullptr;
    }
    bool operator==(const GvasTypeTree& other) const {
        return name == other.name && children == other.children;
    }
};

enum class GvasKind {
    Bool,
    Int,
    UInt32,
    Int64,
    UInt64,
    Float,
    Double,
    Str,
    Name,
    Enum,
    DateTime,
    IntPoint,
    Struct,
    Array,
    Map,
    Raw,
};

struct GvasProperty;

struct GvasValue {
    GvasKind kind = GvasKind::Raw;
    bool bool_value = false;
    int32_t int_value = 0;
    uint32_t uint_value = 0;
    int64_t int64_value = 0;
    uint64_t uint64_value = 0;
    float float_value = 0.0f;
    double double_value = 0.0;
    GvasFString string_value;           // Str / Name / Enum
    int32_t point_x = 0;                // IntPoint
    int32_t point_y = 0;                // IntPoint
    std::vector<GvasProperty> struct_fields;  // Struct (tagged nested list)
    std::vector<GvasValue> array_items;       // Array
    std::vector<GvasValue> map_removed;       // Map removed keys (delta)
    std::vector<GvasValue> map_keys;          // Map entry keys
    std::vector<GvasValue> map_values;        // Map entry values
    std::string raw;                          // Raw / unknown payload bytes
};

struct GvasProperty {
    GvasFString name;
    GvasTypeTree type_tree;
    int32_t size = 0;       // size as parsed (ignored/recomputed on write)
    uint8_t tag_byte = 0;   // Bool uses bit 0x10 for true; others 0x00
    bool unknown_type = false;  // true when value is preserved raw bytes
    GvasValue value;

    std::string name_text() const { return name.text(); }
    const std::string& type_name() const { return type_tree.name; }
};

struct GvasDocument {
    GvasHeader header;
    GvasFString class_name;
    uint8_t class_leading_byte = 0;  // observed 0x00 after class name
    std::vector<GvasProperty> properties;
    std::array<uint8_t, 4> trailer{{0, 0, 0, 0}};

    const GvasProperty* find(const std::string& name) const;
    bool has_unknown_properties() const;
};

// Default header of the shipping 5.8.4 build, including all 83 custom version
// entries captured from the original SaveGameToMemory writer output.
GvasHeader default_gvas_header();

// True for property type names the codec models semantically.  Unknown types
// are still parsed as raw property values (explicit, lossless).
bool is_modeled_gvas_property_type(std::string_view type_name);
bool is_native_struct_name(std::string_view struct_name);

// Container acceptance policy for parse_gvas.  The default keeps the host
// strict policy (FileVersion == 3, UE4/UE5 package version floors).  Setting
// tolerant_version mirrors the original loader (VA 0x142890130: it compares
// FileVersion < 3 at 0x1428902f1 and then parses with the same v3 layout, with
// no upper bound and no package-version floor): FileVersion >= 3 is accepted
// and parsed with the recovered v3 layout.  This matches the Python
// ORIGINAL_TOLERANT_POLICY (tools/gameplay/bcs_save_codec.py).
struct GvasParseOptions {
    bool tolerant_version = false;
};

// Parses a complete raw .sav GVAS stream.  Host strictness policy:
//   * magic must be "GVAS" (ErrorCode::InvalidEnvelope)
//   * FileVersion must be exactly 3 (or >= 3 with
//     GvasParseOptions::tolerant_version), CustomVersionFormat exactly 3
//     (ErrorCode::UnsupportedVersion).  The original loader tolerated
//     FileVersion > 3 in probes; the strict host loader still refuses unknown
//     newer containers by default.  The writer always emits version 3 unless
//     the loaded header is preserved verbatim by the tolerant path.
//   * all sizes, counts and strings must fit the input and known values must
//     consume exactly their declared size (ErrorCode::ParseError)
//   * exactly one 4-byte trailer must follow the "None" terminator; unknown
//     property types are preserved with unknown_type=true rather than dropped.
Result<GvasDocument> parse_gvas(std::string_view bytes);
Result<GvasDocument> parse_gvas(std::string_view bytes, const GvasParseOptions& options);

// Serializes a document using the UE 5.8 tagged-property grammar.  Type trees
// and values are emitted in vector order; known values are encoded from the
// semantic fields and raw values are emitted verbatim.
Result<std::string> serialize_gvas(const GvasDocument& document);

// Builds a document skeleton for a class with a fresh default header.
GvasDocument make_gvas_document(std::string_view class_name);

// Finds a direct child property in a property list (nullptr when absent).
const GvasProperty* find_gvas_property(const std::vector<GvasProperty>& properties,
                                       std::string_view name);

}  // namespace save
}  // namespace dg
