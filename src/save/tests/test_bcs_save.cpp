// Host unit tests for the recovered UE 5.8 GVAS save codec, the typed
// BCS_SaveGame / BCS_SystemSaveGame / BCS_GameUserSettings models, the
// GameUserSettings.ini document model and the recovered path helpers.
// Zero external dependencies; build via src/save/CMakeLists.txt or
// tools/save/run_host_tests.py.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/error.hpp"
#include "dg/save/gvas.hpp"

#ifndef DG_SAVE_FIXTURE_DIR
#define DG_SAVE_FIXTURE_DIR "tests/fixtures"
#endif
#ifndef DG_SAVE_LIVE_FIXTURE_DIR
#define DG_SAVE_LIVE_FIXTURE_DIR "tests/live_fixtures"
#endif

using namespace dg::save;

namespace {

int g_checks = 0;
int g_failures = 0;
std::string g_current;

struct TestEntry {
    const char* name;
    void (*fn)();
};

std::vector<TestEntry>& registry() {
    static std::vector<TestEntry> tests;
    return tests;
}

struct Registrar {
    Registrar(const char* name, void (*fn)()) { registry().push_back({name, fn}); }
};

#define TEST_CASE(name)                                    \
    static void test_##name();                             \
    static Registrar registrar_##name(#name, test_##name); \
    static void test_##name()

#define CHECK(cond)                                                          \
    do {                                                                     \
        ++g_checks;                                                          \
        if (!(cond)) {                                                       \
            ++g_failures;                                                    \
            std::fprintf(stderr, "  FAIL %s:%d [%s]: %s\n", __FILE__,       \
                         __LINE__, g_current.c_str(), #cond);                \
        }                                                                    \
    } while (0)

#define CHECK_EQ(actual, expected)                                           \
    do {                                                                     \
        ++g_checks;                                                          \
        const auto& a_ = (actual);                                           \
        const auto& e_ = (expected);                                         \
        if (!(a_ == e_)) {                                                   \
            ++g_failures;                                                    \
            std::fprintf(stderr, "  FAIL %s:%d [%s]: %s != %s\n", __FILE__, \
                         __LINE__, g_current.c_str(), #actual, #expected);   \
        }                                                                    \
    } while (0)

struct Fixture {
    bool ok = false;
    std::string bytes;
};

Fixture read_fixture_from(const std::string& dir, const std::string& name) {
    const std::string path = dir + "/" + name;
    std::ifstream in(path, std::ios::binary);
    Fixture f;
    if (!in) {
        std::fprintf(stderr, "  cannot open fixture %s\n", path.c_str());
        return f;
    }
    std::ostringstream ss;
    ss << in.rdbuf();
    f.bytes = ss.str();
    f.ok = true;
    return f;
}

Fixture read_fixture(const std::string& name) {
    return read_fixture_from(DG_SAVE_FIXTURE_DIR, name);
}

Fixture read_live_fixture(const std::string& name) {
    return read_fixture_from(DG_SAVE_LIVE_FIXTURE_DIR, name);
}

bool contains(const std::vector<std::string>& items, const std::string& needle) {
    for (const std::string& item : items) {
        if (item == needle) return true;
    }
    return false;
}

void put_i32(std::string& out, int32_t value) {
    const uint32_t u = static_cast<uint32_t>(value);
    for (int i = 0; i < 4; ++i) out.push_back(static_cast<char>((u >> (8 * i)) & 0xffu));
}

void put_u32(std::string& out, uint32_t value) {
    for (int i = 0; i < 4; ++i) out.push_back(static_cast<char>((value >> (8 * i)) & 0xffu));
}

void put_fstring(std::string& out, const std::string& text) {
    put_i32(out, static_cast<int32_t>(text.size() + 1));
    out += text;
    out.push_back('\0');
}

// Property header for a hand-built payload: name, type tree with no children,
// size, tag byte and raw payload bytes.
void put_raw_property(std::string& out, const std::string& name,
                      const std::string& type_tree, uint8_t tag_byte,
                      const std::string& payload) {
    put_fstring(out, name);
    put_fstring(out, type_tree);
    put_u32(out, 0);  // no type-tree children
    put_i32(out, static_cast<int32_t>(payload.size()));
    out.push_back(static_cast<char>(tag_byte));
    out += payload;
}

std::string fixture_prefix(const std::string& default_bytes) {
    // Header 0x6b4 bytes + class FString + leading byte (0x6b4..0x6d6 for
    // BCS_SaveGame).
    return default_bytes.substr(0, 0x6d6);
}

GvasProperty make_int_prop(const std::string& name, int32_t value) {
    GvasProperty p;
    p.name = GvasFString::from_text(name);
    p.type_tree.name = "IntProperty";
    p.value.kind = GvasKind::Int;
    p.value.int_value = value;
    return p;
}

GvasProperty make_bool_prop(const std::string& name, bool value) {
    GvasProperty p;
    p.name = GvasFString::from_text(name);
    p.type_tree.name = "BoolProperty";
    p.tag_byte = value ? 0x10 : 0x00;
    p.size = 0;
    p.value.kind = GvasKind::Bool;
    p.value.bool_value = value;
    return p;
}

GvasProperty make_str_prop(const std::string& name, const std::string& value) {
    GvasProperty p;
    p.name = GvasFString::from_text(name);
    p.type_tree.name = "StrProperty";
    p.value.kind = GvasKind::Str;
    p.value.string_value = GvasFString::from_text(value);
    return p;
}

GvasProperty make_enum_prop(const std::string& name, const std::string& enum_name,
                            const std::string& value) {
    GvasProperty p;
    p.name = GvasFString::from_text(name);
    p.type_tree.name = "EnumProperty";
    GvasTypeTree enum_node;
    enum_node.name = enum_name;
    GvasTypeTree pkg;
    pkg.name = "/Script/Bacchus";
    enum_node.children.push_back(pkg);
    p.type_tree.children.push_back(enum_node);
    GvasTypeTree byte_node;
    byte_node.name = "ByteProperty";
    p.type_tree.children.push_back(byte_node);
    p.value.kind = GvasKind::Enum;
    p.value.string_value = GvasFString::from_text(value);
    return p;
}

GvasDocument make_test_doc(const std::string& class_name) {
    GvasDocument doc;
    doc.header = default_gvas_header();
    doc.class_name = GvasFString::from_text(class_name);
    return doc;
}

const char* kSaveFixtures[] = {
    "bcs_savegame_default.sav",
    "bcs_savegame_scalars.sav",
    "bcs_savegame_search_state.sav",
    "bcs_savegame_map_int_int.sav",
    "bcs_savegame_map_name_int.sav",
    "bcs_savegame_soul_array.sav",
    "bcs_savegame_unknown_field.sav",
    "bcs_system_default.sav",
    "bcs_system_culture.sav",
};

// ---------------------------------------------------------------------------
// Generic GVAS codec
// ---------------------------------------------------------------------------

TEST_CASE(gvas_header_and_fixture_roundtrip) {
    const GvasHeader header = default_gvas_header();
    CHECK_EQ(header.file_version, 3);
    CHECK_EQ(header.ue4_version, 522);
    CHECK_EQ(header.ue5_version, 1018);
    CHECK_EQ(header.engine_major, 5);
    CHECK_EQ(header.engine_minor, 8);
    CHECK_EQ(header.engine_patch, 4);
    CHECK_EQ(header.engine_changelist, 58902052u);
    CHECK_EQ(header.engine_branch.text(), std::string("++UE5+Release-5.8"));
    CHECK_EQ(header.engine_branch.length, 18);
    CHECK_EQ(header.custom_version_format, 3);
    CHECK_EQ(header.custom_versions.size(), static_cast<size_t>(83));
    CHECK_EQ(header.custom_versions[0].version, 44);

    for (const char* name : kSaveFixtures) {
        Fixture fx = read_fixture(name);
        CHECK(fx.ok);
        if (!fx.ok) continue;
        Result<GvasDocument> parsed = parse_gvas(fx.bytes);
        CHECK(parsed.ok());
        if (!parsed.ok()) {
            std::fprintf(stderr, "    %s: %s\n", name, parsed.error().message.c_str());
            continue;
        }
        CHECK(parsed.value().header == default_gvas_header());
        Result<std::string> out = serialize_gvas(parsed.value());
        CHECK(out.ok());
        if (out.ok()) CHECK(out.value() == fx.bytes);
    }

    Fixture def = read_fixture("bcs_savegame_default.sav");
    CHECK(def.ok);
    if (def.ok) {
        CHECK_EQ(def.bytes.size(), static_cast<size_t>(1763));
        Result<GvasDocument> parsed = parse_gvas(def.bytes);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().class_name.text(), std::string(kBcsSaveGameClass));
            CHECK_EQ(parsed.value().class_leading_byte, static_cast<uint8_t>(0));
            CHECK(parsed.value().properties.empty());
            CHECK_EQ(parsed.value().trailer[0], static_cast<uint8_t>(0));
            CHECK_EQ(0x6b4u + 0x22u, static_cast<size_t>(0x6d6));  // header + class+lead
        }
    }
    Fixture sys = read_fixture("bcs_system_default.sav");
    CHECK(sys.ok);
    if (sys.ok) {
        CHECK_EQ(sys.bytes.size(), static_cast<size_t>(1769));
        Result<GvasDocument> parsed = parse_gvas(sys.bytes);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().class_name.text(),
                     std::string(kBcsSystemSaveGameClass));
            CHECK(parsed.value().properties.empty());
        }
    }
}

TEST_CASE(gvas_additional_kinds_and_utf16) {
    GvasDocument doc = make_test_doc("TestClass");
    doc.class_leading_byte = 1;
    {
        GvasProperty p;
        p.name = GvasFString::from_text("U32");
        p.type_tree.name = "UInt32Property";
        p.value.kind = GvasKind::UInt32;
        p.value.uint_value = 0xdeadbeefu;
        doc.properties.push_back(p);
    }
    {
        GvasProperty p;
        p.name = GvasFString::from_text("I64");
        p.type_tree.name = "Int64Property";
        p.value.kind = GvasKind::Int64;
        p.value.int64_value = -1234567890123LL;
        doc.properties.push_back(p);
    }
    {
        GvasProperty p;
        p.name = GvasFString::from_text("U64");
        p.type_tree.name = "UInt64Property";
        p.value.kind = GvasKind::UInt64;
        p.value.uint64_value = 0xfedcba9876543210ULL;
        doc.properties.push_back(p);
    }
    {
        GvasProperty p;
        p.name = GvasFString::from_text("F32");
        p.type_tree.name = "FloatProperty";
        p.value.kind = GvasKind::Float;
        p.value.float_value = 1.25f;
        doc.properties.push_back(p);
    }
    {
        GvasProperty p;
        p.name = GvasFString::from_text("F64");
        p.type_tree.name = "DoubleProperty";
        p.value.kind = GvasKind::Double;
        p.value.double_value = -2.5;
        doc.properties.push_back(p);
    }
    {
        GvasProperty p;
        p.name = GvasFString::from_text("Text");
        p.type_tree.name = "StrProperty";
        p.value.kind = GvasKind::Str;
        p.value.string_value = GvasFString::from_text("caf\xC3\xA9");  // UTF-8 non-ASCII
        doc.properties.push_back(p);
    }
    {
        GvasProperty p;
        p.name = GvasFString::from_text("Names");
        p.type_tree.name = "ArrayProperty";
        GvasTypeTree inner;
        inner.name = "NameProperty";
        p.type_tree.children.push_back(inner);
        p.value.kind = GvasKind::Array;
        for (const char* s : {"Alpha", "Beta"}) {
            GvasValue v;
            v.kind = GvasKind::Name;
            v.string_value = GvasFString::from_text(s);
            p.value.array_items.push_back(v);
        }
        doc.properties.push_back(p);
    }
    {
        // Map with a removed key plus one live entry.
        GvasProperty p;
        p.name = GvasFString::from_text("DeltaMap");
        p.type_tree.name = "MapProperty";
        GvasTypeTree k;
        k.name = "IntProperty";
        GvasTypeTree v;
        v.name = "IntProperty";
        p.type_tree.children.push_back(k);
        p.type_tree.children.push_back(v);
        p.value.kind = GvasKind::Map;
        GvasValue removed;
        removed.kind = GvasKind::Int;
        removed.int_value = 5;
        p.value.map_removed.push_back(removed);
        GvasValue key;
        key.kind = GvasKind::Int;
        key.int_value = 6;
        GvasValue val;
        val.kind = GvasKind::Int;
        val.int_value = 7;
        p.value.map_keys.push_back(key);
        p.value.map_values.push_back(val);
        doc.properties.push_back(p);
    }

    Result<std::string> encoded = serialize_gvas(doc);
    CHECK(encoded.ok());
    if (encoded.ok()) {
        Result<GvasDocument> parsed = parse_gvas(encoded.value());
        CHECK(parsed.ok());
        if (parsed.ok()) {
            const GvasDocument& d = parsed.value();
            CHECK_EQ(d.class_leading_byte, static_cast<uint8_t>(1));
            CHECK_EQ(d.properties.size(), static_cast<size_t>(8));
            CHECK_EQ(d.properties[0].value.uint_value, 0xdeadbeefu);
            CHECK_EQ(d.properties[1].value.int64_value, -1234567890123LL);
            CHECK_EQ(d.properties[2].value.uint64_value, 0xfedcba9876543210ULL);
            CHECK(std::fabs(d.properties[3].value.float_value - 1.25f) < 1e-6f);
            CHECK(std::fabs(d.properties[4].value.double_value + 2.5) < 1e-12);
            CHECK_EQ(d.properties[5].value.string_value.text(),
                     std::string("caf\xC3\xA9"));
            // "café" is 4 code points + NUL stored as UTF-16 -> length -5.
            CHECK_EQ(d.properties[5].value.string_value.length, static_cast<int32_t>(-5));
            CHECK_EQ(d.properties[6].value.array_items.size(), static_cast<size_t>(2));
            CHECK_EQ(d.properties[6].value.array_items[1].string_value.text(),
                     std::string("Beta"));
            CHECK_EQ(d.properties[7].value.map_removed.size(), static_cast<size_t>(1));
            CHECK_EQ(d.properties[7].value.map_removed[0].int_value, 5);
            CHECK_EQ(d.properties[7].value.map_keys[0].int_value, 6);
            CHECK_EQ(d.properties[7].value.map_values[0].int_value, 7);
            Result<std::string> re = serialize_gvas(d);
            CHECK(re.ok());
            if (re.ok()) CHECK(re.value() == encoded.value());
        }
    }

    // Manual UTF-16 FString payload inside a StrProperty (negative length
    // counts UTF-16 code units including the NUL).
    Fixture def = read_fixture("bcs_savegame_default.sav");
    CHECK(def.ok);
    if (def.ok) {
        std::string raw = fixture_prefix(def.bytes);
        put_fstring(raw, "Utf16Note");
        put_fstring(raw, "StrProperty");
        put_u32(raw, 0);
        std::string payload;
        put_i32(payload, -3);
        payload.push_back('A');
        payload.push_back('\0');
        payload.push_back('B');
        payload.push_back('\0');
        payload.push_back('\0');
        payload.push_back('\0');
        put_i32(raw, static_cast<int32_t>(payload.size()));
        raw.push_back('\0');
        raw += payload;
        put_fstring(raw, "None");
        raw.append(4, '\0');

        Result<GvasDocument> parsed = parse_gvas(raw);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().properties.size(), static_cast<size_t>(1));
            const GvasProperty& p = parsed.value().properties[0];
            CHECK_EQ(p.value.kind, GvasKind::Str);
            CHECK_EQ(p.value.string_value.length, static_cast<int32_t>(-3));
            CHECK_EQ(p.value.string_value.text(), std::string("AB"));
            Result<std::string> out = serialize_gvas(parsed.value());
            CHECK(out.ok());
            if (out.ok()) CHECK(out.value() == raw);
        }
        std::vector<std::string> unknown;
        Result<BcsSaveGameFile> typed = load_bcs_savegame_file(raw);
        CHECK(typed.ok());
        if (typed.ok()) {
            CHECK_EQ(typed.value().unknown_fields.size(), static_cast<size_t>(1));
            CHECK(contains(typed.value().unknown_fields,
                           "BCS_SaveGame.Utf16Note (StrProperty)"));
            Result<std::string> resaved = save_bcs_savegame_file(typed.value());
            CHECK(resaved.ok());
            if (resaved.ok()) CHECK(resaved.value() == raw);
        }
    }
}

// ---------------------------------------------------------------------------
// Typed BCS save files
// ---------------------------------------------------------------------------

TEST_CASE(typed_default_savegame) {
    Fixture fx = read_fixture("bcs_savegame_default.sav");
    CHECK(fx.ok);
    if (!fx.ok) return;
    BcsSaveGame defaults;
    CHECK_EQ(defaults.save_data_version, 0);
    CHECK_EQ(defaults.game_level, 1);
    CHECK_EQ(defaults.challenge_max_started_internal_level, 1);
    CHECK_EQ(defaults.player_level, 1);
    CHECK_EQ(defaults.difficulty, BcsDifficulty::Normal);
    CHECK_EQ(defaults.last_saved_time, 0ULL);
    CHECK_EQ(defaults.search_state.win, true);
    CHECK_EQ(defaults.search_state.in_progress, false);

    std::vector<std::string> unknown;
    Result<BcsSaveGame> loaded = load_bcs_savegame(fx.bytes, &unknown);
    CHECK(loaded.ok());
    if (loaded.ok()) {
        CHECK(loaded.value() == defaults);
        CHECK(unknown.empty());
    }

    Result<std::string> out = save_bcs_savegame(defaults);
    CHECK(out.ok());
    if (out.ok()) CHECK(out.value() == fx.bytes);

    Result<BcsSaveGameFile> file = load_bcs_savegame_file(fx.bytes);
    CHECK(file.ok());
    if (file.ok()) {
        CHECK(file.value().header == default_gvas_header());
        CHECK(file.value().unknown_properties.empty());
        CHECK(file.value().unknown_fields.empty());
        Result<std::string> fout = save_bcs_savegame_file(file.value());
        CHECK(fout.ok());
        if (fout.ok()) CHECK(fout.value() == fx.bytes);
    }
}

TEST_CASE(typed_scalars_roundtrip) {
    Fixture fx = read_fixture("bcs_savegame_scalars.sav");
    CHECK(fx.ok);
    if (!fx.ok) return;
    std::vector<std::string> unknown;
    Result<BcsSaveGame> loaded = load_bcs_savegame(fx.bytes, &unknown);
    CHECK(loaded.ok());
    if (!loaded.ok()) {
        std::fprintf(stderr, "    %s\n", loaded.error().message.c_str());
        return;
    }
    const BcsSaveGame& g = loaded.value();
    CHECK(unknown.empty());
    CHECK_EQ(g.save_data_version, 3);
    CHECK_EQ(g.clear_round_index, 7);
    CHECK_EQ(g.game_level, 4);
    CHECK_EQ(g.level_win_count, 9);
    CHECK_EQ(g.challenge_battle_uses_level4, true);
    CHECK_EQ(g.unlocked_drink_ids.size(), static_cast<size_t>(3));
    if (g.unlocked_drink_ids.size() == 3) {
        CHECK_EQ(g.unlocked_drink_ids[0], 1);
        CHECK_EQ(g.unlocked_drink_ids[1], 2);
        CHECK_EQ(g.unlocked_drink_ids[2], 3);
    }
    CHECK_EQ(g.difficulty, BcsDifficulty::Hard);
    CHECK_EQ(g.last_saved_time, 0x0123456789ABCDEFULL);
    // Untouched fields keep class defaults.
    CHECK_EQ(g.player_level, 1);
    CHECK_EQ(g.challenge_max_started_internal_level, 1);
    CHECK_EQ(g.search_state.win, true);
    CHECK(g.each_round_win_counts.empty());

    BcsSaveGame copy = g;
    copy.coins = 123;
    Result<std::string> out = save_bcs_savegame(copy);
    CHECK(out.ok());
    if (out.ok()) {
        Result<BcsSaveGame> back = load_bcs_savegame(out.value());
        CHECK(back.ok());
        if (back.ok()) CHECK(back.value() == copy);
    }
    Result<std::string> exact = save_bcs_savegame(g);
    CHECK(exact.ok());
    if (exact.ok()) CHECK(exact.value() == fx.bytes);

    // A new profile sets SaveDataVersion=3; verify the emitted tag sits in
    // schema order right before ClearRoundIndex.
    BcsSaveGame fresh;
    fresh.save_data_version = kCurrentBcsSaveDataVersion;
    Result<std::string> fresh_bytes = save_bcs_savegame(fresh);
    CHECK(fresh_bytes.ok());
    if (fresh_bytes.ok()) {
        Result<GvasDocument> parsed = parse_gvas(fresh_bytes.value());
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().properties.size(), static_cast<size_t>(1));
            if (!parsed.value().properties.empty()) {
                CHECK_EQ(parsed.value().properties[0].name.text(),
                         std::string("SaveDataVersion"));
                CHECK_EQ(parsed.value().properties[0].value.int_value, 3);
            }
        }
        // 1763-byte empty file + 49-byte SaveDataVersion tag.
        CHECK_EQ(fresh_bytes.value().size(), static_cast<size_t>(1812));
    }
}

TEST_CASE(typed_search_state_struct) {
    Fixture fx = read_fixture("bcs_savegame_search_state.sav");
    CHECK(fx.ok);
    if (!fx.ok) return;
    std::vector<std::string> unknown;
    Result<BcsSaveGame> loaded = load_bcs_savegame(fx.bytes, &unknown);
    CHECK(loaded.ok());
    if (!loaded.ok()) return;
    const BcsSaveGame& g = loaded.value();
    CHECK(unknown.empty());
    CHECK_EQ(g.clear_round_index, 7);
    CHECK_EQ(g.challenge_battle_uses_level4, true);
    CHECK_EQ(g.has_acquired_rabbit_memo, true);
    const BcsSearchSaveState& s = g.search_state;
    CHECK_EQ(s.in_progress, true);
    CHECK_EQ(s.win, true);
    CHECK_EQ(s.player_alcohol, 15);
    CHECK_EQ(s.fam_alcohol, 20);
    CHECK_EQ(s.max_search_count, 5);
    CHECK_EQ(s.remaining_search_count, 0);
    CHECK(s.soul_assignments.empty());
    CHECK(s.rabbit_assignments.empty());
    CHECK_EQ(s.rabbit_spot_name, std::string("None"));
    CHECK_EQ(s.fam_room_documents_read, false);
    CHECK_EQ(s.bar_drink_used, false);
    Result<std::string> out = save_bcs_savegame(g);
    CHECK(out.ok());
    if (out.ok()) CHECK(out.value() == fx.bytes);

    // Explicitly test the non-default bWin=false orientation and omitted
    // default search state.
    BcsSaveGame flipped;
    flipped.search_state.win = false;
    Result<std::string> flipped_bytes = save_bcs_savegame(flipped);
    CHECK(flipped_bytes.ok());
    if (flipped_bytes.ok()) {
        Result<BcsSaveGame> back = load_bcs_savegame(flipped_bytes.value());
        CHECK(back.ok());
        if (back.ok()) {
            CHECK_EQ(back.value().search_state.win, false);
            CHECK(back.value() == flipped);
        }
    }
}

TEST_CASE(typed_soul_and_rabbit_arrays) {
    Fixture fx = read_fixture("bcs_savegame_soul_array.sav");
    CHECK(fx.ok);
    if (!fx.ok) return;
    std::vector<std::string> unknown;
    Result<BcsSaveGame> loaded = load_bcs_savegame(fx.bytes, &unknown);
    CHECK(loaded.ok());
    if (!loaded.ok()) return;
    CHECK(unknown.empty());
    const BcsSaveGame& g = loaded.value();
    CHECK_EQ(g.search_state.soul_assignments.size(), static_cast<size_t>(1));
    if (g.search_state.soul_assignments.size() == 1) {
        CHECK_EQ(g.search_state.soul_assignments[0].spot_name, std::string("None"));
        CHECK_EQ(g.search_state.soul_assignments[0].soul_id, std::string("None"));
    }
    Result<std::string> out = save_bcs_savegame(g);
    CHECK(out.ok());
    if (out.ok()) CHECK(out.value() == fx.bytes);

    // Elements emit every field in schema order even when equal to defaults.
    Result<GvasDocument> parsed = parse_gvas(fx.bytes);
    CHECK(parsed.ok());
    if (parsed.ok()) {
        const GvasProperty* st = find_gvas_property(parsed.value().properties, "SearchState");
        CHECK(st != nullptr);
        if (st != nullptr) {
            const GvasProperty* arr =
                find_gvas_property(st->value.struct_fields, "SoulAssignments");
            CHECK(arr != nullptr);
            if (arr != nullptr && arr->value.array_items.size() == 1) {
                const GvasValue& elem = arr->value.array_items[0];
                CHECK(elem.kind == GvasKind::Struct);
                CHECK_EQ(elem.struct_fields.size(), static_cast<size_t>(2));
                if (elem.struct_fields.size() == 2) {
                    CHECK_EQ(elem.struct_fields[0].name.text(), std::string("SpotName"));
                    CHECK_EQ(elem.struct_fields[1].name.text(), std::string("SoulID"));
                    CHECK_EQ(elem.struct_fields[0].value.string_value.text(),
                             std::string("None"));
                }
            }
        }
    }

    BcsSaveGame rabbit;
    rabbit.save_data_version = 3;
    BcsSearchSavedSoulAssignment soul;
    soul.spot_name = "SpotA";
    soul.soul_id = "SoulX";
    rabbit.search_state.soul_assignments.push_back(soul);
    rabbit.search_state.rabbit_spot_name = "RabbitSpot";
    rabbit.search_state.rabbit_found = true;
    BcsSearchSavedRabbitAssignment r;
    r.spot_name = "RabbitSpot";
    r.memo_id = "MemoA";
    r.found = true;
    rabbit.search_state.rabbit_assignments.push_back(r);
    Result<std::string> bytes = save_bcs_savegame(rabbit);
    CHECK(bytes.ok());
    if (bytes.ok()) {
        Result<BcsSaveGame> back = load_bcs_savegame(bytes.value());
        CHECK(back.ok());
        if (back.ok()) CHECK(back.value() == rabbit);
        Result<GvasDocument> doc = parse_gvas(bytes.value());
        CHECK(doc.ok());
        if (doc.ok()) {
            const GvasProperty* st = find_gvas_property(doc.value().properties, "SearchState");
            CHECK(st != nullptr);
            if (st != nullptr) {
                const GvasProperty* rr =
                    find_gvas_property(st->value.struct_fields, "RabbitAssignments");
                CHECK(rr != nullptr);
                if (rr != nullptr && rr->value.array_items.size() == 1) {
                    const GvasValue& elem = rr->value.array_items[0];
                    CHECK_EQ(elem.struct_fields.size(), static_cast<size_t>(3));
                    if (elem.struct_fields.size() == 3) {
                        CHECK_EQ(elem.struct_fields[0].name.text(),
                                 std::string("SpotName"));
                        CHECK_EQ(elem.struct_fields[1].name.text(), std::string("MemoID"));
                        CHECK_EQ(elem.struct_fields[2].name.text(), std::string("bFound"));
                        CHECK_EQ(elem.struct_fields[2].tag_byte, static_cast<uint8_t>(0x10));
                        CHECK_EQ(elem.struct_fields[2].value.bool_value, true);
                    }
                }
            }
        }
    }
}

TEST_CASE(typed_maps) {
    {
        Fixture fx = read_fixture("bcs_savegame_map_int_int.sav");
        CHECK(fx.ok);
        if (fx.ok) {
            Result<BcsSaveGame> loaded = load_bcs_savegame(fx.bytes);
            CHECK(loaded.ok());
            if (loaded.ok()) {
                const BcsSaveGame& g = loaded.value();
                CHECK_EQ(g.clear_round_index, 42);
                CHECK_EQ(g.each_round_win_counts.size(), static_cast<size_t>(2));
                if (g.each_round_win_counts.size() == 2) {
                    CHECK_EQ(g.each_round_win_counts.entries[0].first, 1);
                    CHECK_EQ(g.each_round_win_counts.entries[0].second, 10);
                    CHECK_EQ(g.each_round_win_counts.entries[1].first, 2);
                    CHECK_EQ(g.each_round_win_counts.entries[1].second, 20);
                }
                const int32_t* v = g.each_round_win_counts.find(2);
                CHECK(v != nullptr && *v == 20);
                CHECK(g.each_round_win_counts.find(99) == nullptr);
                BcsSaveGame copy = g;
                copy.each_round_win_counts.set(3, 30);
                copy.each_round_win_counts.erase(1);
                Result<std::string> out = save_bcs_savegame(copy);
                CHECK(out.ok());
                if (out.ok()) {
                    Result<BcsSaveGame> back = load_bcs_savegame(out.value());
                    CHECK(back.ok());
                    if (back.ok()) CHECK(back.value() == copy);
                }
                Result<std::string> exact = save_bcs_savegame(g);
                CHECK(exact.ok());
                if (exact.ok()) CHECK(exact.value() == fx.bytes);
            }
        }
    }
    {
        Fixture fx = read_fixture("bcs_savegame_map_name_int.sav");
        CHECK(fx.ok);
        if (fx.ok) {
            std::vector<std::string> unknown;
            Result<BcsSaveGame> loaded = load_bcs_savegame(fx.bytes, &unknown);
            CHECK(loaded.ok());
            if (loaded.ok()) {
                CHECK(unknown.empty());
                const BcsSaveGame& g = loaded.value();
                CHECK_EQ(g.acquired_soul_counts.size(), static_cast<size_t>(1));
                if (g.acquired_soul_counts.size() == 1) {
                    CHECK_EQ(g.acquired_soul_counts.entries[0].first,
                             std::string("SoulABC"));
                    CHECK_EQ(g.acquired_soul_counts.entries[0].second, 3);
                }
                const int32_t* v = g.acquired_soul_counts.find("SoulABC");
                CHECK(v != nullptr && *v == 3);
                Result<std::string> exact = save_bcs_savegame(g);
                CHECK(exact.ok());
                if (exact.ok()) CHECK(exact.value() == fx.bytes);
            }
        }
    }
}

TEST_CASE(typed_system_save) {
    Fixture def = read_fixture("bcs_system_default.sav");
    CHECK(def.ok);
    if (def.ok) {
        BcsSystemSaveGame defaults;
        CHECK_EQ(defaults.save_data_version, 0);
        CHECK_EQ(defaults.culture_name, std::string());
        Result<BcsSystemSaveGame> loaded = load_bcs_system_savegame(def.bytes);
        CHECK(loaded.ok());
        if (loaded.ok()) CHECK(loaded.value() == defaults);
        Result<std::string> out = save_bcs_system_savegame(defaults);
        CHECK(out.ok());
        if (out.ok()) CHECK(out.value() == def.bytes);
        Result<BcsSystemSaveFile> file = load_bcs_system_save_file(def.bytes);
        CHECK(file.ok());
        if (file.ok()) {
            Result<std::string> fout = save_bcs_system_save_file(file.value());
            CHECK(fout.ok());
            if (fout.ok()) CHECK(fout.value() == def.bytes);
        }
    }
    Fixture fx = read_fixture("bcs_system_culture.sav");
    CHECK(fx.ok);
    if (fx.ok) {
        std::vector<std::string> unknown;
        Result<BcsSystemSaveGame> loaded = load_bcs_system_savegame(fx.bytes, &unknown);
        CHECK(loaded.ok());
        if (loaded.ok()) {
            CHECK(unknown.empty());
            CHECK_EQ(loaded.value().save_data_version, 3);
            CHECK_EQ(loaded.value().culture_name, std::string("en-US"));
            Result<std::string> exact = save_bcs_system_savegame(loaded.value());
            CHECK(exact.ok());
            if (exact.ok()) CHECK(exact.value() == fx.bytes);
            BcsSystemSaveGame copy = loaded.value();
            copy.culture_name = "ja-JP";
            Result<std::string> out = save_bcs_system_savegame(copy);
            CHECK(out.ok());
            if (out.ok()) {
                Result<BcsSystemSaveGame> back = load_bcs_system_savegame(out.value());
                CHECK(back.ok());
                if (back.ok()) CHECK(back.value() == copy);
            }
        }
    }
    // Class mismatch in both directions.
    Fixture savegame = read_fixture("bcs_savegame_default.sav");
    CHECK(savegame.ok);
    if (savegame.ok) {
        Result<BcsSystemSaveFile> wrong = load_bcs_system_save_file(savegame.bytes);
        CHECK(!wrong.ok());
        if (!wrong.ok()) CHECK_EQ(wrong.error().code, ErrorCode::KindMismatch);
    }
    if (def.ok) {
        Result<BcsSaveGameFile> wrong = load_bcs_savegame_file(def.bytes);
        CHECK(!wrong.ok());
        if (!wrong.ok()) CHECK_EQ(wrong.error().code, ErrorCode::KindMismatch);
    }
}

TEST_CASE(unknown_fields_preserved_and_reported) {
    Fixture fx = read_fixture("bcs_savegame_unknown_field.sav");
    CHECK(fx.ok);
    if (!fx.ok) return;
    Result<BcsSaveGameFile> loaded = load_bcs_savegame_file(fx.bytes);
    CHECK(loaded.ok());
    if (!loaded.ok()) return;
    CHECK_EQ(loaded.value().unknown_fields.size(), static_cast<size_t>(1));
    CHECK(contains(loaded.value().unknown_fields,
                   "BCS_SaveGame.FutureFlag (BoolProperty)"));
    CHECK_EQ(loaded.value().unknown_properties.size(), static_cast<size_t>(1));
    if (!loaded.value().unknown_properties.empty()) {
        CHECK_EQ(loaded.value().unknown_properties[0].name.text(),
                 std::string("FutureFlag"));
        CHECK_EQ(loaded.value().unknown_properties[0].value.bool_value, true);
    }
    Result<std::string> exact = save_bcs_savegame_file(loaded.value());
    CHECK(exact.ok());
    if (exact.ok()) CHECK(exact.value() == fx.bytes);

    // Editing a known field keeps the unknown property verbatim.
    BcsSaveGameFile edited = loaded.value();
    edited.game.coins = 77;
    edited.game.save_data_version = 3;
    Result<std::string> edited_bytes = save_bcs_savegame_file(edited);
    CHECK(edited_bytes.ok());
    if (edited_bytes.ok()) {
        CHECK(edited_bytes.value() != fx.bytes);
        Result<BcsSaveGameFile> back = load_bcs_savegame_file(edited_bytes.value());
        CHECK(back.ok());
        if (back.ok()) {
            CHECK_EQ(back.value().game.coins, 77);
            CHECK_EQ(back.value().game.save_data_version, 3);
            CHECK_EQ(back.value().unknown_fields.size(), static_cast<size_t>(1));
            CHECK(contains(back.value().unknown_fields,
                           "BCS_SaveGame.FutureFlag (BoolProperty)"));
            Result<std::string> again = save_bcs_savegame_file(back.value());
            CHECK(again.ok());
            if (again.ok()) CHECK(again.value() == edited_bytes.value());
        }
    }

    // Nested SearchState + array-element unknown fields survive and are
    // reported with their full path.
    BcsSaveGame game;
    game.save_data_version = 3;
    game.search_state.in_progress = true;
    game.search_state.player_alcohol = 15;
    game.search_state.soul_assignments.push_back(BcsSearchSavedSoulAssignment{});
    Result<std::string> base_bytes = save_bcs_savegame(game);
    CHECK(base_bytes.ok());
    if (base_bytes.ok()) {
        Result<GvasDocument> parsed = parse_gvas(base_bytes.value());
        CHECK(parsed.ok());
        if (parsed.ok()) {
            GvasDocument doc = parsed.take();
            GvasProperty* state = nullptr;
            for (GvasProperty& p : doc.properties) {
                if (p.name.text() == "SearchState") state = &p;
            }
            CHECK(state != nullptr);
            if (state != nullptr) {
                GvasProperty* arr = nullptr;
                for (GvasProperty& p : state->value.struct_fields) {
                    if (p.name.text() == "SoulAssignments") arr = &p;
                }
                CHECK(arr != nullptr);
                if (arr != nullptr && !arr->value.array_items.empty()) {
                    arr->value.array_items[0].struct_fields.push_back(
                        make_int_prop("FutureElementBonus", 9));
                }
                state->value.struct_fields.push_back(make_int_prop("FutureNested", 77));
            }
            Result<std::string> injected = serialize_gvas(doc);
            CHECK(injected.ok());
            if (injected.ok()) {
                Result<BcsSaveGameFile> back = load_bcs_savegame_file(injected.value());
                CHECK(back.ok());
                if (back.ok()) {
                    CHECK(contains(back.value().unknown_fields,
                                   "BCS_SaveGame.SearchState.SoulAssignments[0]."
                                   "FutureElementBonus (IntProperty)"));
                    CHECK(contains(back.value().unknown_fields,
                                   "BCS_SaveGame.SearchState.FutureNested (IntProperty)"));
                    Result<std::string> resaved = save_bcs_savegame_file(back.value());
                    CHECK(resaved.ok());
                    if (resaved.ok()) CHECK(resaved.value() == injected.value());
                }
            }
        }
    }

    // Unknown property type (custom type tree) is preserved raw.
    Fixture def = read_fixture("bcs_savegame_default.sav");
    CHECK(def.ok);
    if (def.ok) {
        std::string raw = fixture_prefix(def.bytes);
        std::string payload;
        payload.push_back(static_cast<char>(0xAA));
        payload.push_back(static_cast<char>(0xBB));
        payload.push_back(static_cast<char>(0xCC));
        put_raw_property(raw, "CustomBlob", "BlobProperty", 0, payload);
        put_fstring(raw, "None");
        raw.append(4, '\0');
        Result<GvasDocument> parsed = parse_gvas(raw);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().properties.size(), static_cast<size_t>(1));
            const GvasProperty& p = parsed.value().properties[0];
            CHECK_EQ(p.unknown_type, true);
            CHECK_EQ(p.value.kind, GvasKind::Raw);
            CHECK(p.value.raw == payload);
            CHECK(!is_modeled_gvas_property_type("BlobProperty"));
            Result<std::string> out = serialize_gvas(parsed.value());
            CHECK(out.ok());
            if (out.ok()) CHECK(out.value() == raw);
        }
        Result<BcsSaveGameFile> typed = load_bcs_savegame_file(raw);
        CHECK(typed.ok());
        if (typed.ok()) {
            CHECK(contains(typed.value().unknown_fields,
                           "BCS_SaveGame.CustomBlob (BlobProperty)"));
            CHECK_EQ(typed.value().unknown_properties.size(), static_cast<size_t>(1));
            Result<std::string> out = save_bcs_savegame_file(typed.value());
            CHECK(out.ok());
            if (out.ok()) CHECK(out.value() == raw);
        }
    }
}

TEST_CASE(version_and_envelope_refusals) {
    Fixture def = read_fixture("bcs_savegame_default.sav");
    CHECK(def.ok);
    Fixture future = read_fixture("bcs_savegame_future_data_version.sav");
    CHECK(future.ok);
    Fixture fv4 = read_fixture("bcs_savegame_file_version4.sav");
    CHECK(fv4.ok);
    if (!def.ok || !future.ok || !fv4.ok) return;

    {
        Result<BcsSaveGame> r = load_bcs_savegame(future.bytes);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::UnsupportedVersion);
        Result<GvasDocument> generic = parse_gvas(future.bytes);
        CHECK(generic.ok());
    }
    {
        Result<BcsSaveGame> r = load_bcs_savegame(fv4.bytes);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::UnsupportedVersion);
    }
    {
        BcsSaveGame g;
        g.save_data_version = 4;
        Result<std::string> r = save_bcs_savegame(g);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::UnsupportedVersion);
        g.save_data_version = -1;
        r = save_bcs_savegame(g);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
    }
    {
        Result<BcsSystemSaveFile> r = load_bcs_system_save_file(future.bytes);
        // Future file is a BCS_SaveGame, so the class check fires first.
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::KindMismatch);
        BcsSystemSaveGame sys;
        sys.save_data_version = 4;
        Result<std::string> out = save_bcs_system_savegame(sys);
        CHECK(!out.ok());
        if (!out.ok()) CHECK_EQ(out.error().code, ErrorCode::UnsupportedVersion);
    }
    {
        std::string bad_magic = def.bytes;
        bad_magic[0] = 'X';
        Result<GvasDocument> r = parse_gvas(bad_magic);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::InvalidEnvelope);
        Result<BcsSaveGame> typed = load_bcs_savegame(bad_magic);
        CHECK(!typed.ok());
        if (!typed.ok()) CHECK_EQ(typed.error().code, ErrorCode::InvalidEnvelope);
    }
    {
        // customVersionFormat at header offset 0x30, custom count at 0x34.
        std::string cvf2 = def.bytes;
        cvf2[0x30] = 2;
        Result<GvasDocument> r = parse_gvas(cvf2);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::UnsupportedVersion);

        std::string huge_count = def.bytes;
        huge_count[0x34] = static_cast<char>(0xff);
        huge_count[0x35] = static_cast<char>(0xff);
        huge_count[0x36] = static_cast<char>(0xff);
        huge_count[0x37] = static_cast<char>(0x7f);
        r = parse_gvas(huge_count);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);

        std::string ue4_old = def.bytes;
        ue4_old[8] = 0;
        ue4_old[9] = 0;
        r = parse_gvas(ue4_old);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::UnsupportedVersion);
    }
    {
        const size_t n = def.bytes.size();
        const size_t cut_points[] = {0, 1, 3, 4, 7, 8, 26, 0x30, 0x34, 0x6b4, 0x6d6, n / 2,
                                     n - 8, n - 5, n - 4, n - 1};
        for (size_t cut : cut_points) {
            Result<GvasDocument> r = parse_gvas(std::string_view(def.bytes).substr(0, cut));
            CHECK(!r.ok());
            if (!r.ok()) {
                const ErrorCode expected =
                    cut < 4 ? ErrorCode::InvalidEnvelope : ErrorCode::ParseError;
                CHECK_EQ(r.error().code, expected);
            }
        }
        std::string extra = def.bytes;
        extra.push_back('\0');
        Result<GvasDocument> r = parse_gvas(extra);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);

        std::string short_trailer = def.bytes.substr(0, n - 1);
        r = parse_gvas(short_trailer);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);
    }
    {
        // File version 4 also rejects typed load of a system file.
        Result<BcsSystemSaveFile> r = load_bcs_system_save_file(fv4.bytes);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::UnsupportedVersion);
    }
}

TEST_CASE(corrupt_and_typed_mismatch_errors) {
    {
        GvasDocument doc = make_test_doc(kBcsSaveGameClass);
        doc.properties.push_back(make_int_prop("SaveDataVersion", 3));
        doc.properties.push_back(make_int_prop("SaveDataVersion", 3));
        Result<std::string> bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<BcsSaveGame> r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);
        }
    }
    {
        GvasDocument doc = make_test_doc(kBcsSaveGameClass);
        doc.properties.push_back(make_bool_prop("SaveDataVersion", true));
        Result<std::string> bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<BcsSaveGame> r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::KindMismatch);
        }
    }
    {
        GvasDocument doc = make_test_doc(kBcsSaveGameClass);
        doc.properties.push_back(make_str_prop("GameLevel", "four"));
        Result<std::string> bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<BcsSaveGame> r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::KindMismatch);
        }
    }
    {
        GvasDocument doc = make_test_doc(kBcsSaveGameClass);
        doc.properties.push_back(
            make_enum_prop("Difficulty", "EBCS_Difficulty", "EBCS_Difficulty::Nightmare"));
        Result<std::string> bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<BcsSaveGame> r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        }
        doc.properties.clear();
        doc.properties.push_back(make_enum_prop("Difficulty", "EBCS_Difficulty",
                                                "Hard"));  // missing Enum:: prefix
        bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<BcsSaveGame> r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        }
    }
    {
        Result<BcsSaveGame> r = load_bcs_savegame(
            serialize_gvas(make_test_doc(kBcsSaveGameClass)).value());
        CHECK(r.ok());  // empty tag list is a valid default file
        GvasDocument doc = make_test_doc(kBcsSaveGameClass);
        doc.properties.push_back(make_int_prop("SaveDataVersion", -3));
        Result<std::string> bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        }
    }
    {
        BcsSaveGame g;
        g.difficulty = static_cast<BcsDifficulty>(7);
        Result<std::string> out = save_bcs_savegame(g);
        CHECK(!out.ok());
        if (!out.ok()) CHECK_EQ(out.error().code, ErrorCode::ValidationFailed);
    }
    {
        // Unknown class name.
        GvasDocument doc = make_test_doc("/Script/Bacchus.BCS_SomethingElse");
        Result<std::string> bytes = serialize_gvas(doc);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<BcsSaveGame> r = load_bcs_savegame(bytes.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::KindMismatch);
        }
    }
    {
        // Duplicate field inside SearchState struct.
        BcsSaveGame g;
        g.search_state.in_progress = true;
        Result<std::string> bytes = save_bcs_savegame(g);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<GvasDocument> parsed = parse_gvas(bytes.value());
            CHECK(parsed.ok());
            if (parsed.ok()) {
                GvasDocument doc = parsed.take();
                for (GvasProperty& p : doc.properties) {
                    if (p.name.text() == "SearchState") {
                        p.value.struct_fields.push_back(make_bool_prop("bInProgress", true));
                    }
                }
                Result<std::string> dup = serialize_gvas(doc);
                CHECK(dup.ok());
                if (dup.ok()) {
                    Result<BcsSaveGame> r = load_bcs_savegame(dup.value());
                    CHECK(!r.ok());
                    if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);
                }
            }
        }
    }
    {
        // SearchState with wrong struct type tree is a header KindMismatch
        // (found at the top-level, generic parse accepts any struct tree).
        BcsSaveGame g;
        g.search_state.in_progress = true;
        Result<std::string> bytes = save_bcs_savegame(g);
        CHECK(bytes.ok());
        if (bytes.ok()) {
            Result<GvasDocument> parsed = parse_gvas(bytes.value());
            CHECK(parsed.ok());
            if (parsed.ok()) {
                GvasDocument doc = parsed.take();
                for (GvasProperty& p : doc.properties) {
                    if (p.name.text() == "SearchState") {
                        p.type_tree.children[0].name = "BCS_WrongStruct";
                    }
                }
                Result<std::string> wrong = serialize_gvas(doc);
                CHECK(wrong.ok());
                if (wrong.ok()) {
                    Result<BcsSaveGame> r = load_bcs_savegame(wrong.value());
                    CHECK(!r.ok());
                    if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::KindMismatch);
                }
            }
        }
    }
    {
        // Oversized array count in a real capture -> ParseError.
        Fixture fx = read_fixture("bcs_savegame_scalars.sav");
        CHECK(fx.ok);
        if (fx.ok) {
            const std::string needle = "UnlockedDrinkIDs";
            size_t pos = fx.bytes.find(needle);
            CHECK(pos != std::string::npos);
            if (pos != std::string::npos) {
                // pos points at the FString bytes; the name length field is at
                // pos-4.  The header after the name is:
                //   ArrayProperty tree + "IntProperty" leaf + size + tag byte.
                const size_t header = 4 + 14 + 4 + 12 + 4 + 4 + 1;
                const size_t count_pos = (pos - 4) + 4 + needle.size() + 1 + header;
                std::string evil = fx.bytes;
                CHECK(count_pos + 4 <= evil.size());
                evil[count_pos] = static_cast<char>(0xff);
                evil[count_pos + 1] = static_cast<char>(0xff);
                evil[count_pos + 2] = static_cast<char>(0xff);
                evil[count_pos + 3] = static_cast<char>(0x7f);
                Result<GvasDocument> r = parse_gvas(evil);
                CHECK(!r.ok());
                if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);
            }
        }
    }
    {
        // Truncating a property payload in the middle of a declared size.
        Fixture fx = read_fixture("bcs_savegame_scalars.sav");
        CHECK(fx.ok);
        if (fx.ok) {
            for (size_t cut : {fx.bytes.size() - 4 - 20, fx.bytes.size() / 2 + 100}) {
                Result<GvasDocument> r =
                    parse_gvas(std::string_view(fx.bytes).substr(0, cut));
                CHECK(!r.ok());
                if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ParseError);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// GVAS BCS_GameUserSettings model
// ---------------------------------------------------------------------------

TEST_CASE(game_user_settings_gvas) {
    const BcsGameUserSettings defaults;
    CHECK_EQ(defaults.text_speed_type, BcsTextSpeedType::Normal);
    CHECK_EQ(defaults.sound_volume_master, 100);
    CHECK_EQ(defaults.sound_volume_bgm, 100);
    CHECK_EQ(defaults.sound_volume_se, 100);
    CHECK_EQ(defaults.sound_volume_voice, 100);
    CHECK_EQ(defaults.look_sensitivity_mouse, 3);
    CHECK_EQ(defaults.look_sensitivity_gamepad, 3);
    CHECK_EQ(defaults.special_screen_effect, true);
    CHECK_EQ(defaults.search_field_of_view, 80);
    CHECK_EQ(defaults.search_move_speed_percent, 100);
    CHECK_EQ(defaults.invert_look_y_mouse, false);
    CHECK_EQ(defaults.invert_look_y_gamepad, false);
    CHECK_EQ(defaults.move_key_preset, std::string("WASD"));
    CHECK_EQ(defaults.borderless_render_resolution_x, 0);
    CHECK_EQ(defaults.borderless_render_resolution_y, 0);
    CHECK_EQ(defaults.dialogue_text_speed_scale, 1.0f);
    CHECK_EQ(defaults.dialogue_ignore_user_text_speed, false);
    CHECK_EQ(defaults.bacchus_defaults_applied, true);
    CHECK_EQ(defaults.move_key_preset_initialized, true);

    // Default-valued settings serialize to a zero-property GVAS document.
    Result<std::string> def_bytes = save_bcs_game_user_settings(defaults);
    CHECK(def_bytes.ok());
    if (def_bytes.ok()) {
        Result<GvasDocument> parsed = parse_gvas(def_bytes.value());
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().class_name.text(),
                     std::string(kBcsGameUserSettingsClass));
            CHECK(parsed.value().properties.empty());
        }
        Result<BcsGameUserSettings> back = load_bcs_game_user_settings(def_bytes.value());
        CHECK(back.ok());
        if (back.ok()) CHECK(back.value() == defaults);
    }

    BcsGameUserSettings s;
    s.text_speed_type = BcsTextSpeedType::Fast;
    s.sound_volume_master = 42;
    s.sound_volume_bgm = 43;
    s.sound_volume_se = 44;
    s.sound_volume_voice = 45;
    s.look_sensitivity_mouse = 6;
    s.look_sensitivity_gamepad = 7;
    s.special_screen_effect = false;
    s.search_field_of_view = 95;
    s.search_move_speed_percent = 120;
    s.invert_look_y_mouse = true;
    s.invert_look_y_gamepad = true;
    s.move_key_preset = "IJKL";
    s.borderless_render_resolution_x = 1920;
    s.borderless_render_resolution_y = 1080;
    s.dialogue_text_speed_scale = 1.25f;
    s.dialogue_ignore_user_text_speed = true;
    s.bacchus_defaults_applied = false;
    s.move_key_preset_initialized = false;
    Result<std::string> bytes = save_bcs_game_user_settings(s);
    CHECK(bytes.ok());
    if (!bytes.ok()) return;
    Result<GvasDocument> doc = parse_gvas(bytes.value());
    CHECK(doc.ok());
    if (doc.ok()) {
        const std::vector<GvasProperty>& props = doc.value().properties;
        CHECK_EQ(props.size(), static_cast<size_t>(18));
        if (props.size() == 18) {
            CHECK_EQ(props[0].name.text(), std::string("TextSpeedType"));
            CHECK_EQ(props[0].type_tree.name, std::string("EnumProperty"));
            CHECK_EQ(props[0].type_tree.children.size(), static_cast<size_t>(2));
            if (props[0].type_tree.children.size() == 2) {
                CHECK_EQ(props[0].type_tree.children[0].name,
                         std::string("EBCS_TextSpeedType"));
                CHECK_EQ(props[0].type_tree.children[1].name,
                         std::string("ByteProperty"));
            }
            CHECK_EQ(props[0].value.string_value.text(),
                     std::string("EBCS_TextSpeedType::Fast"));
            CHECK_EQ(props[7].name.text(), std::string("bSpecialScreenEffect"));
            CHECK_EQ(props[7].type_tree.name, std::string("BoolProperty"));
            CHECK_EQ(props[7].size, 0);
            CHECK_EQ(props[7].tag_byte, static_cast<uint8_t>(0x00));
            CHECK_EQ(props[7].value.bool_value, false);
            CHECK_EQ(props[12].name.text(), std::string("MoveKeyPreset"));
            CHECK_EQ(props[12].type_tree.name, std::string("NameProperty"));
            CHECK_EQ(props[12].value.string_value.text(), std::string("IJKL"));
            CHECK_EQ(props[13].name.text(), std::string("BorderlessRenderResolution"));
            CHECK_EQ(props[13].type_tree.name, std::string("StructProperty"));
            CHECK_EQ(props[13].type_tree.children.size(), static_cast<size_t>(1));
            if (!props[13].type_tree.children.empty()) {
                CHECK_EQ(props[13].type_tree.children[0].name, std::string("IntPoint"));
            }
            CHECK_EQ(props[13].tag_byte, static_cast<uint8_t>(0x08));
            CHECK_EQ(props[13].value.point_x, 1920);
            CHECK_EQ(props[13].value.point_y, 1080);
            CHECK_EQ(props[13].size, 8);
            CHECK_EQ(props[14].name.text(), std::string("DialogueTextSpeedScale"));
            CHECK_EQ(props[14].type_tree.name, std::string("FloatProperty"));
            CHECK(std::fabs(props[14].value.float_value - 1.25f) < 1e-6f);
            CHECK_EQ(props[15].name.text(),
                     std::string("bDialogueIgnoreUserTextSpeed"));
            CHECK_EQ(props[15].tag_byte, static_cast<uint8_t>(0x10));
            CHECK_EQ(props[16].name.text(), std::string("bBacchusDefaultsApplied"));
            CHECK_EQ(props[16].tag_byte, static_cast<uint8_t>(0x00));
            CHECK_EQ(props[17].name.text(), std::string("bMoveKeyPresetInitialized"));
            CHECK_EQ(props[17].tag_byte, static_cast<uint8_t>(0x00));
        }
    }
    Result<BcsGameUserSettings> back = load_bcs_game_user_settings(bytes.value());
    CHECK(back.ok());
    if (back.ok()) CHECK(back.value() == s);
    Result<std::string> again = save_bcs_game_user_settings(back.ok() ? back.value() : defaults);
    CHECK(again.ok());
    if (again.ok()) CHECK(again.value() == bytes.value());

    // Unknown field + unknown enum value.
    {
        Result<GvasDocument> parsed = parse_gvas(bytes.value());
        CHECK(parsed.ok());
        if (parsed.ok()) {
            GvasDocument d = parsed.take();
            GvasProperty extra;
            extra.name = GvasFString::from_text("FutureSetting");
            extra.type_tree.name = "IntProperty";
            extra.value.kind = GvasKind::Int;
            extra.value.int_value = 5;
            d.properties.push_back(extra);
            Result<std::string> with_extra = serialize_gvas(d);
            CHECK(with_extra.ok());
            if (with_extra.ok()) {
                Result<BcsGameUserSettingsFile> file =
                    load_bcs_game_user_settings_file(with_extra.value());
                CHECK(file.ok());
                if (file.ok()) {
                    // unknown_fields comes from the typed property reader.
                    CHECK(contains(file.value().unknown_fields,
                                   "BCS_GameUserSettings.FutureSetting (IntProperty)"));
                    Result<std::string> resaved = save_bcs_game_user_settings_file(file.value());
                    CHECK(resaved.ok());
                    if (resaved.ok()) CHECK(resaved.value() == with_extra.value());
                }
            }
        }
    }
    {
        GvasDocument d = make_test_doc(kBcsGameUserSettingsClass);
        d.properties.push_back(make_enum_prop("TextSpeedType", "EBCS_TextSpeedType",
                                              "EBCS_TextSpeedType::Ludicrous"));
        Result<std::string> b = serialize_gvas(d);
        CHECK(b.ok());
        if (b.ok()) {
            Result<BcsGameUserSettings> r = load_bcs_game_user_settings(b.value());
            CHECK(!r.ok());
            if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        }
    }
    {
        BcsGameUserSettings bad;
        bad.text_speed_type = static_cast<BcsTextSpeedType>(9);
        Result<std::string> r = save_bcs_game_user_settings(bad);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
    }
}

// ---------------------------------------------------------------------------
// GameUserSettings.ini document model
// ---------------------------------------------------------------------------

TEST_CASE(settings_ini_roundtrip_and_typed) {
    Fixture fx = read_fixture("game_user_settings.ini");
    CHECK(fx.ok);
    if (!fx.ok) return;
    Result<IniDocument> parsed = IniDocument::parse(fx.bytes);
    CHECK(parsed.ok());
    if (!parsed.ok()) return;
    IniDocument& doc = parsed.value();
    CHECK_EQ(doc.newline, std::string("\r\n"));
    CHECK_EQ(doc.section_count(), static_cast<size_t>(4));
    CHECK_EQ(doc.serialize(), fx.bytes);
    CHECK(doc.has_section(kBcsGameUserSettingsIniSection));
    CHECK_EQ(doc.keys(kBcsGameUserSettingsIniSection).size(), static_cast<size_t>(27));
    CHECK_EQ(doc.get("ScalabilityGroups", "sg.ResolutionQuality"), std::string("75"));
    CHECK_EQ(doc.get("/Script/Bacchus.BCS_UserSettingsSubsystem", "LastWindowTitle"),
             std::string("Drunken Goddess Reflux"));

    std::vector<std::string> unknown;
    Result<BcsGameUserSettings> typed = bcs_game_user_settings_from_ini(doc, &unknown);
    CHECK(typed.ok());
    if (!typed.ok()) {
        std::fprintf(stderr, "    %s\n", typed.error().message.c_str());
        return;
    }
    const BcsGameUserSettings& s = typed.value();
    CHECK_EQ(s.text_speed_type, BcsTextSpeedType::Fast);
    CHECK_EQ(s.sound_volume_master, 80);
    CHECK_EQ(s.sound_volume_bgm, 70);
    CHECK_EQ(s.sound_volume_se, 60);
    CHECK_EQ(s.sound_volume_voice, 90);
    CHECK_EQ(s.look_sensitivity_mouse, 4);
    CHECK_EQ(s.look_sensitivity_gamepad, 5);
    CHECK_EQ(s.special_screen_effect, false);
    CHECK_EQ(s.search_field_of_view, 95);
    CHECK_EQ(s.search_move_speed_percent, 120);
    CHECK_EQ(s.invert_look_y_mouse, true);
    CHECK_EQ(s.invert_look_y_gamepad, true);
    CHECK_EQ(s.move_key_preset, std::string("IJKL"));
    CHECK_EQ(s.borderless_render_resolution_x, 1280);
    CHECK_EQ(s.borderless_render_resolution_y, 720);
    CHECK_EQ(s.dialogue_text_speed_scale, 1.0f);
    CHECK_EQ(s.dialogue_ignore_user_text_speed, false);
    CHECK_EQ(s.bacchus_defaults_applied, true);
    CHECK_EQ(s.move_key_preset_initialized, true);
    CHECK_EQ(unknown.size(), static_cast<size_t>(11));
    CHECK(contains(unknown, "bUseVSync"));
    CHECK(contains(unknown, "ResolutionSizeX"));
    CHECK(contains(unknown, "FrameRateLimit"));
    CHECK(contains(unknown, "HDRDisplayOutputNits"));

    // Applying unchanged typed values reproduces the input byte-for-byte.
    Result<void> applied = apply_bcs_game_user_settings_to_ini(doc, s, true);
    CHECK(applied.ok());
    CHECK_EQ(doc.serialize(), fx.bytes);

    // A change rewrites only the affected line; inherited keys and other
    // sections stay untouched.
    BcsGameUserSettings edited = s;
    edited.sound_volume_master = 42;
    edited.text_speed_type = BcsTextSpeedType::Maximum;
    edited.invert_look_y_mouse = false;
    edited.borderless_render_resolution_x = 1920;
    edited.borderless_render_resolution_y = 1080;
    CHECK(apply_bcs_game_user_settings_to_ini(doc, edited, true).ok());
    const std::string rewritten = doc.serialize();
    CHECK(rewritten != fx.bytes);
    CHECK(rewritten.find("TextSpeedType=EBCS_TextSpeedType_Maximum\r\n") !=
          std::string::npos);
    CHECK(rewritten.find("SoundVolumeMaster=42\r\n") != std::string::npos);
    CHECK(rewritten.find("bInvertLookYMouse=False\r\n") != std::string::npos);
    CHECK(rewritten.find("BorderlessRenderResolution=(X=1920,Y=1080)\r\n") !=
          std::string::npos);
    CHECK(rewritten.find("bUseVSync=True\r\n") != std::string::npos);
    CHECK(rewritten.find("sg.ResolutionQuality=75\r\n") != std::string::npos);
    CHECK(rewritten.find("LastWindowTitle=Drunken Goddess Reflux\r\n") !=
          std::string::npos);
    Result<IniDocument> reparsed = IniDocument::parse(rewritten);
    CHECK(reparsed.ok());
    if (reparsed.ok()) {
        CHECK_EQ(reparsed.value().serialize(), rewritten);
        std::vector<std::string> unknown2;
        Result<BcsGameUserSettings> typed2 =
            bcs_game_user_settings_from_ini(reparsed.value(), &unknown2);
        CHECK(typed2.ok());
        if (typed2.ok()) CHECK(typed2.value() == edited);
        CHECK_EQ(unknown2.size(), static_cast<size_t>(11));
    }

    // Minimal LF fixture.
    Fixture mini = read_fixture("game_user_settings_minimal.ini");
    CHECK(mini.ok);
    if (mini.ok) {
        Result<IniDocument> mini_doc = IniDocument::parse(mini.bytes);
        CHECK(mini_doc.ok());
        if (mini_doc.ok()) {
            CHECK_EQ(mini_doc.value().newline, std::string("\n"));
            std::vector<std::string> mini_unknown;
            Result<BcsGameUserSettings> mini_typed =
                bcs_game_user_settings_from_ini(mini_doc.value(), &mini_unknown);
            CHECK(mini_typed.ok());
            if (mini_typed.ok()) {
                CHECK(mini_unknown.empty());
                CHECK_EQ(mini_typed.value().text_speed_type, BcsTextSpeedType::Slow);
                CHECK_EQ(mini_typed.value().sound_volume_master, 55);
                CHECK_EQ(mini_typed.value().sound_volume_bgm, 100);  // default
                CHECK_EQ(mini_typed.value().special_screen_effect, true);
                CHECK_EQ(mini_typed.value().move_key_preset, std::string("WASD"));
                BcsGameUserSettings target = mini_typed.value();
                target.sound_volume_voice = 33;
                target.search_field_of_view = 90;
                target.bacchus_defaults_applied = false;
                CHECK(apply_bcs_game_user_settings_to_ini(mini_doc.value(), target, true).ok());
                const std::string mini_out = mini_doc.value().serialize();
                CHECK(mini_out.find("\r\n") == std::string::npos);
                const std::vector<std::string> keys =
                    mini_doc.value().keys(kBcsGameUserSettingsIniSection);
                CHECK_EQ(keys.size(), static_cast<size_t>(16));
                if (!keys.empty()) {
                    CHECK_EQ(keys[0], std::string("TextSpeedType"));
                    CHECK_EQ(keys[1], std::string("SoundVolumeMaster"));
                    CHECK_EQ(keys[2], std::string("bSpecialScreenEffect"));
                }
                Result<IniDocument> re_mini = IniDocument::parse(mini_out);
                CHECK(re_mini.ok());
                if (re_mini.ok()) {
                    Result<BcsGameUserSettings> re_typed =
                        bcs_game_user_settings_from_ini(re_mini.value());
                    CHECK(re_typed.ok());
                    if (re_typed.ok()) CHECK(re_typed.value() == target);
                }
            }
        }
    }
}

BcsGameUserSettings read_ini_settings(const std::string& text, ErrorCode* code) {
    Result<IniDocument> parsed = IniDocument::parse(text);
    if (!parsed.ok()) {
        *code = parsed.error().code;
        return BcsGameUserSettings{};
    }
    Result<BcsGameUserSettings> typed =
        bcs_game_user_settings_from_ini(parsed.value());
    if (!typed.ok()) {
        *code = typed.error().code;
        return BcsGameUserSettings{};
    }
    *code = ErrorCode::Ok;
    return typed.value();
}

TEST_CASE(settings_ini_new_and_errors) {
    // Empty document + create_if_missing writes the full observed fresh
    // original document (;METADATA, 4 sections, 72 key lines, 81 CRLF lines,
    // trailing blank) using neutral FreshSettingsIniRuntime defaults.
    {
        Result<IniDocument> parsed = IniDocument::parse("");
        CHECK(parsed.ok());
        if (parsed.ok()) {
            IniDocument& doc = parsed.value();
            CHECK(doc.lines.empty());
            std::vector<std::string> unknown;
            Result<BcsGameUserSettings> typed =
                bcs_game_user_settings_from_ini(doc, &unknown);
            CHECK(typed.ok());
            if (typed.ok()) CHECK(typed.value() == BcsGameUserSettings{});
            CHECK(unknown.empty());

            Result<void> missing =
                apply_bcs_game_user_settings_to_ini(doc, BcsGameUserSettings{}, false);
            CHECK(!missing.ok());
            if (!missing.ok()) CHECK_EQ(missing.error().code, ErrorCode::NotFound);
            CHECK(doc.lines.empty());

            CHECK(apply_bcs_game_user_settings_to_ini(doc, BcsGameUserSettings{}, true).ok());
            const std::string text = doc.serialize();
            CHECK(text.find(";METADATA=(Diff=true, UseCommands=true)\r\n") == 0u);
            CHECK(text.find("[ScalabilityGroups]\r\n"
                            "sg.ResolutionQuality=0\r\n") != std::string::npos);
            CHECK(text.find(std::string("[") + kBcsGameUserSettingsIniSection + "]\r\n"
                            "TextSpeedType=EBCS_TextSpeedType_Normal\r\n") !=
                  std::string::npos);
            CHECK(text.find("MoveKeyPreset=WASD\r\n") != std::string::npos);
            CHECK(text.find("BorderlessRenderResolution=(X=0,Y=0)\r\n") !=
                  std::string::npos);
            CHECK(text.find("FrameRateLimit=0.000000\r\n") != std::string::npos);
            CHECK(text.find("[/Script/Engine.GameUserSettings]\r\n"
                            "bUseDesiredScreenHeight=False\r\n") != std::string::npos);
            CHECK(text.find("[/Script/Bacchus.BCS_UserSettingsSubsystem]\r\n"
                            "LastWindowTitle=Drunken Goddess Reflux\r\n") !=
                  std::string::npos);
            CHECK_EQ(doc.section_count(), static_cast<size_t>(4));
            CHECK_EQ(doc.lines.size(), static_cast<size_t>(81));
            size_t key_lines = 0;
            size_t crlf_lines = 0;
            for (const IniLine& line : doc.lines) {
                if (line.kind == IniLine::Kind::KeyValue) ++key_lines;
                if (line.eol == "\r\n") ++crlf_lines;
            }
            CHECK_EQ(key_lines, static_cast<size_t>(72));
            CHECK_EQ(crlf_lines, static_cast<size_t>(81));
            CHECK(text.size() >= 4 &&
                  text.compare(text.size() - 4, 4, "\r\n\r\n") == 0);
            // C++ keys() returns every key line in file order (16 observed +
            // 42 inherited, including repeated benchmark step keys).
            CHECK_EQ(doc.keys(kBcsGameUserSettingsIniSection).size(),
                     static_cast<size_t>(58));
            // Re-applying to the now non-empty document is idempotent.
            CHECK(apply_bcs_game_user_settings_to_ini(doc, BcsGameUserSettings{}, true).ok());
            CHECK_EQ(doc.serialize(), text);
            Result<IniDocument> reparsed = IniDocument::parse(text);
            CHECK(reparsed.ok());
            if (reparsed.ok()) {
                std::vector<std::string> unknown2;
                Result<BcsGameUserSettings> typed2 =
                    bcs_game_user_settings_from_ini(reparsed.value(), &unknown2);
                CHECK(typed2.ok());
                if (typed2.ok()) CHECK(typed2.value() == BcsGameUserSettings{});
                CHECK_EQ(unknown2.size(), static_cast<size_t>(42));
                CHECK_EQ(reparsed.value().serialize(), text);
            }
        }
    }

    // Hidden class fields are read/updated only when already present.
    {
        const std::string text =
            "; comment\r\n"
            "[/Script/Bacchus.BCS_GameUserSettings]\r\n"
            "TextSpeedType=EBCS_TextSpeedType_Fast\r\n"
            "DialogueTextSpeedScale=1.250000\r\n"
            "bDialogueIgnoreUserTextSpeed=True\r\n"
            "SoundVolumeMaster=77\r\n";
        Result<IniDocument> parsed = IniDocument::parse(text);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            CHECK_EQ(parsed.value().serialize(), text);
            std::vector<std::string> unknown;
            Result<BcsGameUserSettings> typed =
                bcs_game_user_settings_from_ini(parsed.value(), &unknown);
            CHECK(typed.ok());
            if (typed.ok()) {
                CHECK(unknown.empty());
                CHECK_EQ(typed.value().text_speed_type, BcsTextSpeedType::Fast);
                CHECK_EQ(typed.value().sound_volume_master, 77);
                CHECK(std::fabs(typed.value().dialogue_text_speed_scale - 1.25f) <
                      1e-6f);
                CHECK_EQ(typed.value().dialogue_ignore_user_text_speed, true);
                BcsGameUserSettings edited = typed.value();
                edited.dialogue_text_speed_scale = 0.75f;
                edited.dialogue_ignore_user_text_speed = false;
                CHECK(apply_bcs_game_user_settings_to_ini(parsed.value(), edited, true).ok());
                const std::string out = parsed.value().serialize();
                CHECK(out.find("DialogueTextSpeedScale=0.750000\r\n") !=
                      std::string::npos);
                CHECK(out.find("bDialogueIgnoreUserTextSpeed=False\r\n") !=
                      std::string::npos);
                CHECK(out.find("SoundVolumeMaster=77\r\n") != std::string::npos);
                Result<IniDocument> re = IniDocument::parse(out);
                CHECK(re.ok());
                if (re.ok()) {
                    Result<BcsGameUserSettings> t2 =
                        bcs_game_user_settings_from_ini(re.value());
                    CHECK(t2.ok());
                    if (t2.ok()) CHECK(t2.value() == edited);
                }
            }
        }
    }

    // Corruption and malformed value rejection.
    {
        Fixture corrupt = read_fixture("game_user_settings_corrupt.ini");
        CHECK(corrupt.ok);
        if (corrupt.ok) {
            Result<IniDocument> parsed = IniDocument::parse(corrupt.bytes);
            CHECK(!parsed.ok());
            if (!parsed.ok()) {
                CHECK_EQ(parsed.error().code, ErrorCode::ParseError);
                CHECK(parsed.error().message.find("line 3") != std::string::npos);
            }
        }
        for (const char* bad : {"[NoClose\nKey=1\n", "[]\n", "=5\n",
                                "[S]\njusttext\n"}) {
            Result<IniDocument> parsed = IniDocument::parse(bad);
            CHECK(!parsed.ok());
            if (!parsed.ok()) CHECK_EQ(parsed.error().code, ErrorCode::ParseError);
        }
        ErrorCode code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nTextSpeedType=Bogus\n", &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nSoundVolumeMaster=abc\n", &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nSoundVolumeMaster=99999999999\n",
            &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nbSpecialScreenEffect=yes\n",
            &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nBorderlessRenderResolution=(X=1)\n",
            &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nBorderlessRenderResolution=(X=1,Y=2))\n",
            &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        code = ErrorCode::Ok;
        read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\nDialogueTextSpeedScale=nan\n",
            &code);
        CHECK_EQ(code, ErrorCode::ValidationFailed);
        // Valid alternate spellings: lowercase booleans, bare enum member,
        // GVAS "::" enum form, whitespace around values.
        code = ErrorCode::Ok;
        BcsGameUserSettings ok_settings = read_ini_settings(
            "[/Script/Bacchus.BCS_GameUserSettings]\n"
            "TextSpeedType=EBCS_TextSpeedType_Maximum\n"
            "bSpecialScreenEffect=FALSE\n"
            "SoundVolumeMaster= 44 \n"
            "BorderlessRenderResolution=( X = 640 , Y = 480 )\n",
            &code);
        CHECK_EQ(code, ErrorCode::Ok);
        CHECK_EQ(ok_settings.text_speed_type, BcsTextSpeedType::Maximum);
        CHECK_EQ(ok_settings.special_screen_effect, false);
        CHECK_EQ(ok_settings.sound_volume_master, 44);
        CHECK_EQ(ok_settings.borderless_render_resolution_x, 640);
        CHECK_EQ(ok_settings.borderless_render_resolution_y, 480);
    }

    // Low-level document behavior: unchanged set keeps raw spacing, changed set
    // canonicalizes only that line, BOM lines round-trip, LF/CRLF preserved.
    {
        const std::string text = "[S]\nKey = old \nNum=5\n";
        Result<IniDocument> parsed = IniDocument::parse(text);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            IniDocument& doc = parsed.value();
            CHECK_EQ(doc.newline, std::string("\n"));
            CHECK_EQ(doc.get("S", "Key"), std::string(" old "));
            CHECK_EQ(doc.get("S", "Num"), std::string("5"));
            CHECK_EQ(doc.get("S", "Missing", "fallback"), std::string("fallback"));
            CHECK(doc.set("S", "Num", "5"));
            CHECK_EQ(doc.serialize(), text);
            CHECK(doc.set("S", "Num", "6"));
            CHECK_EQ(doc.serialize(), std::string("[S]\nKey = old \nNum=6\n"));
            CHECK(!doc.set("S", "Unknown", "1"));
            CHECK(!doc.set("NoSection", "Num", "1"));
            CHECK(!doc.set("S", "Key", "bad\nvalue"));
            CHECK(!doc.add_key("S", "bad\nkey", "1"));
            CHECK(!doc.add_key("S", "has=eq", "1"));
            CHECK(!doc.add_key("NoSection", "K", "V", false));
            CHECK(doc.add_key("S", "Extra", "7", false));
            CHECK_EQ(doc.serialize(), std::string("[S]\nKey = old \nNum=6\nExtra=7\n"));
            CHECK(doc.add_key("Second", "A", "B", true));
            const std::string two_sections = doc.serialize();
            CHECK(two_sections.find("\n[Second]\nA=B\n") != std::string::npos);
        }
        const std::string bom = "\xEF\xBB\xBF" "[S]\r\nK=V\r\n";
        Result<IniDocument> bom_parsed = IniDocument::parse(bom);
        CHECK(bom_parsed.ok());
        if (bom_parsed.ok()) {
            CHECK_EQ(bom_parsed.value().serialize(), bom);
            CHECK_EQ(bom_parsed.value().get("S", "K"), std::string("V"));
        }
        // Comment variants and blank lines stay byte-identical.
        const std::string comments =
            "; head\n# hash comment\n\n[S]\n; inside\nK=1\n\n";
        Result<IniDocument> cparsed = IniDocument::parse(comments);
        CHECK(cparsed.ok());
        if (cparsed.ok()) CHECK_EQ(cparsed.value().serialize(), comments);
    }
}

TEST_CASE(settings_ini_fresh_writer_matches_live_original) {
    // boot1 live Windows capture (2232 B, sha256 270902ab...) replayed from
    // the runtime-discovered values.  Only the 11 benchmark-leader values
    // differ across boot1/boot2/boot3; the layout and other values are
    // identical, so reproducing boot1 byte-exact covers the full layout.
    Fixture fx = read_live_fixture("game_user_settings_fresh_live.ini");
    CHECK(fx.ok);
    if (!fx.ok) return;
    CHECK_EQ(fx.bytes.size(), static_cast<size_t>(2232));

    BcsGameUserSettings settings;
    settings.text_speed_type = BcsTextSpeedType::Normal;
    settings.sound_volume_master = 100;
    settings.sound_volume_bgm = 100;
    settings.sound_volume_se = 100;
    settings.sound_volume_voice = 100;
    settings.look_sensitivity_mouse = 3;
    settings.look_sensitivity_gamepad = 3;
    settings.special_screen_effect = true;
    settings.search_field_of_view = 80;
    settings.search_move_speed_percent = 100;
    settings.invert_look_y_mouse = false;
    settings.invert_look_y_gamepad = false;
    settings.move_key_preset = "WASD";
    settings.borderless_render_resolution_x = 960;
    settings.borderless_render_resolution_y = 720;
    settings.bacchus_defaults_applied = true;
    settings.move_key_preset_initialized = true;

    FreshSettingsIniRuntime rt;
    rt.sg_resolution_quality = 93.75f;
    rt.sg_effects_quality = 3;
    rt.resolution_size_x = 960;
    rt.resolution_size_y = 540;
    rt.last_user_confirmed_resolution_size_x = 960;
    rt.last_user_confirmed_resolution_size_y = 540;
    rt.fullscreen_mode = 1;
    rt.last_confirmed_fullscreen_mode = 1;
    rt.preferred_fullscreen_mode = 1;
    rt.frame_rate_limit = 30.0f;
    rt.desired_screen_width = 1280;
    rt.desired_screen_height = 720;
    rt.last_user_confirmed_desired_screen_width = 1280;
    rt.last_user_confirmed_desired_screen_height = 720;
    rt.last_cpu_benchmark_result = 163.497223f;
    rt.last_gpu_benchmark_result = 3.637414f;
    rt.last_cpu_benchmark_steps = {166.659622f, 161.388962f};
    rt.last_gpu_benchmark_steps = {1.632271f, 1.485639f, 1.126598f, 2.019072f,
                                   10.963841f, 6.744454f, 10.038966f};

    // Direct fresh writer reproduces the live capture byte-for-byte.
    {
        IniDocument doc;
        Result<void> written =
            write_fresh_bcs_game_user_settings_ini(doc, settings, &rt);
        CHECK(written.ok());
        if (!written.ok()) {
            std::fprintf(stderr, "    %s\n", written.error().message.c_str());
            return;
        }
        CHECK_EQ(doc.serialize(), fx.bytes);
        CHECK_EQ(doc.lines.size(), static_cast<size_t>(81));
        CHECK_EQ(doc.section_count(), static_cast<size_t>(4));
        CHECK_EQ(doc.get("ScalabilityGroups", "sg.ResolutionQuality"),
                 std::string("93.75"));
        CHECK_EQ(doc.get(kBcsGameUserSettingsIniSection, "BorderlessRenderResolution"),
                 std::string("(X=960,Y=720)"));
        CHECK_EQ(doc.get(kBcsGameUserSettingsIniSection, "FrameRateLimit"),
                 std::string("30.000000"));
        // Typed read-back: 16 observed BCS values + 42 inherited/other keys.
        std::vector<std::string> unknown;
        Result<BcsGameUserSettings> typed =
            bcs_game_user_settings_from_ini(doc, &unknown);
        CHECK(typed.ok());
        if (typed.ok()) CHECK(typed.value() == settings);
        CHECK_EQ(unknown.size(), static_cast<size_t>(42));

        // Refuses a non-empty document (never appends a second fresh doc).
        Result<void> again = write_fresh_bcs_game_user_settings_ini(doc, settings, &rt);
        CHECK(!again.ok());
        if (!again.ok()) CHECK_EQ(again.error().code, ErrorCode::ValidationFailed);
        CHECK_EQ(doc.serialize(), fx.bytes);
    }

    // Empty-document apply with the optional runtime reproduces the capture
    // and leaves create_if_missing=false untouched.
    {
        IniDocument doc;
        Result<void> applied =
            apply_bcs_game_user_settings_to_ini(doc, settings, true, &rt);
        CHECK(applied.ok());
        CHECK_EQ(doc.serialize(), fx.bytes);

        IniDocument untouched;
        Result<void> skipped =
            apply_bcs_game_user_settings_to_ini(untouched, settings, false, &rt);
        CHECK(!skipped.ok());
        if (!skipped.ok()) CHECK_EQ(skipped.error().code, ErrorCode::NotFound);
        CHECK(untouched.lines.empty());
    }

    // A runtime change changes the emitted document (not a static template).
    {
        FreshSettingsIniRuntime rt2 = rt;
        rt2.frame_rate_limit = 60.0f;
        rt2.sg_resolution_quality = 100.0f;
        rt2.display_index = 0;
        IniDocument doc;
        CHECK(write_fresh_bcs_game_user_settings_ini(doc, settings, &rt2).ok());
        const std::string text = doc.serialize();
        CHECK(text != fx.bytes);
        CHECK(text.find("FrameRateLimit=60.000000\r\n") != std::string::npos);
        CHECK(text.find("sg.ResolutionQuality=100\r\n") != std::string::npos);
        CHECK(text.find("DisplayIndex=0\r\n") != std::string::npos);
        CHECK_EQ(doc.lines.size(), static_cast<size_t>(81));
    }

    // Input validation: invalid enum, non-finite float, newline in text.
    {
        BcsGameUserSettings bad = settings;
        bad.text_speed_type = static_cast<BcsTextSpeedType>(99);
        IniDocument doc;
        Result<void> r = write_fresh_bcs_game_user_settings_ini(doc, bad);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        CHECK(doc.lines.empty());

        FreshSettingsIniRuntime nan_rt;
        nan_rt.frame_rate_limit = std::nanf("");
        r = write_fresh_bcs_game_user_settings_ini(doc, settings, &nan_rt);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        CHECK(doc.lines.empty());

        FreshSettingsIniRuntime nl_rt;
        nl_rt.last_window_title = "bad\r\nline";
        r = write_fresh_bcs_game_user_settings_ini(doc, settings, &nl_rt);
        CHECK(!r.ok());
        if (!r.ok()) CHECK_EQ(r.error().code, ErrorCode::ValidationFailed);
        CHECK(doc.lines.empty());

        // Null runtime uses neutral defaults, still 4 sections / 72 keys.
        r = write_fresh_bcs_game_user_settings_ini(doc, settings);
        CHECK(r.ok());
        if (r.ok()) {
            CHECK_EQ(doc.lines.size(), static_cast<size_t>(81));
            CHECK_EQ(doc.get("ScalabilityGroups", "sg.ResolutionQuality"),
                     std::string("0"));
            CHECK_EQ(doc.get(kBcsGameUserSettingsIniSection,
                             "BorderlessRenderResolution"),
                     std::string("(X=960,Y=720)"));
        }
    }
}

TEST_CASE(enum_spellings) {
    BcsDifficulty d = BcsDifficulty::Normal;
    CHECK_EQ(std::string(bcs_difficulty_gvas_value(BcsDifficulty::Hard)),
             std::string("EBCS_Difficulty::Hard"));
    CHECK(parse_bcs_difficulty_gvas("EBCS_Difficulty::Hard", d));
    CHECK_EQ(d, BcsDifficulty::Hard);
    CHECK(!parse_bcs_difficulty_gvas("EBCS_Difficulty::Nightmare", d));
    CHECK(!parse_bcs_difficulty_gvas("EBCS_Difficulty_Hard", d));
    CHECK_EQ(std::string(bcs_difficulty_ini_value(BcsDifficulty::Hard)),
             std::string("EBCS_Difficulty_Hard"));
    CHECK(parse_bcs_difficulty_ini("EBCS_Difficulty_Hard", d));
    CHECK_EQ(d, BcsDifficulty::Hard);
    d = BcsDifficulty::Normal;
    CHECK(parse_bcs_difficulty_ini("EBCS_Difficulty::Hard", d));
    CHECK_EQ(d, BcsDifficulty::Hard);
    CHECK(parse_bcs_difficulty_ini("Hard", d));
    CHECK_EQ(d, BcsDifficulty::Hard);
    CHECK(!parse_bcs_difficulty_ini("EBCS_Difficulty_Easy", d));

    BcsTextSpeedType t = BcsTextSpeedType::Normal;
    CHECK_EQ(std::string(bcs_text_speed_gvas_value(BcsTextSpeedType::Maximum)),
             std::string("EBCS_TextSpeedType::Maximum"));
    CHECK(parse_bcs_text_speed_gvas("EBCS_TextSpeedType::Slow", t));
    CHECK_EQ(t, BcsTextSpeedType::Slow);
    CHECK(!parse_bcs_text_speed_gvas("EBCS_TextSpeedType::Instant", t));
    CHECK_EQ(std::string(bcs_text_speed_ini_value(BcsTextSpeedType::Fast)),
             std::string("EBCS_TextSpeedType_Fast"));
    CHECK(parse_bcs_text_speed_ini("EBCS_TextSpeedType_Fast", t));
    CHECK_EQ(t, BcsTextSpeedType::Fast);
    CHECK(parse_bcs_text_speed_ini("EBCS_TextSpeedType::Maximum", t));
    CHECK_EQ(t, BcsTextSpeedType::Maximum);
    CHECK(parse_bcs_text_speed_ini("Slow", t));
    CHECK_EQ(t, BcsTextSpeedType::Slow);
    CHECK(!parse_bcs_text_speed_ini("EBCS_TextSpeedType_Bogus", t));
    CHECK(bcs_difficulty_gvas_value(static_cast<BcsDifficulty>(9)) == nullptr);
    CHECK(bcs_text_speed_ini_value(static_cast<BcsTextSpeedType>(9)) == nullptr);
}

// ---------------------------------------------------------------------------
// Recovered path helpers
// ---------------------------------------------------------------------------

void set_env_var(const char* name, const char* value) {
#ifdef _WIN32
    _putenv_s(name, value != nullptr ? value : "");
#else
    if (value != nullptr && *value != '\0') {
        setenv(name, value, 1);
    } else {
        unsetenv(name);
    }
#endif
}

std::string get_env_var(const char* name) {
    const char* v = std::getenv(name);
    return v != nullptr ? std::string(v) : std::string();
}

TEST_CASE(paths_host_ps4_and_overrides) {
    BcsPaths host = bcs_paths_for_host("C:/Users/demo/AppData/Local");
    CHECK(host.platform == SavePlatform::Host);
    CHECK_EQ(host.save_root,
             std::string("C:/Users/demo/AppData/Local/../LocalLow/AllianceArts/"
                         "PUKEY_GODDESS_SHOT_TRICK"));
    CHECK_EQ(host.game_data_path(), host.save_root + "/GameData.sav");
    CHECK_EQ(host.challenge_data_path(), host.save_root + "/ChallengeData.sav");
    CHECK_EQ(host.system_data_path(), host.save_root + "/SystemData.sav");
    CHECK_EQ(host.slot_path("CustomSlot"), host.save_root + "/CustomSlot.sav");
    CHECK(host.slot_path("").empty());
    CHECK(host.slot_path(".").empty());
    CHECK(host.slot_path("..").empty());
    CHECK(host.slot_path("../evil").empty());
    CHECK(host.slot_path("a/b").empty());
    CHECK(host.slot_path("a\\b").empty());
    CHECK(host.slot_path("C:evil").empty());
    CHECK_EQ(host.game_user_settings_ini,
             std::string("C:/Users/demo/AppData/Local/PUKEY_GODDESS_SHOT_TRICK/"
                         "Saved/Config/Windows/GameUserSettings.ini"));
    CHECK_EQ(host.legacy_save_root,
             std::string("C:/Users/demo/AppData/Local/../LocalLow/AllianceArts/"
                         "DrunkenGoddessReflux"));

    BcsPaths host_override = bcs_paths_for_host("C:/L", "D:/saves/", "D:/cfg.ini");
    CHECK_EQ(host_override.save_root, std::string("D:/saves"));
    CHECK_EQ(host_override.game_data_path(), std::string("D:/saves/GameData.sav"));
    CHECK_EQ(host_override.game_user_settings_ini, std::string("D:/cfg.ini"));
    CHECK_EQ(host_override.legacy_save_root,
             std::string("C:/L/../LocalLow/AllianceArts/DrunkenGoddessReflux"));

    BcsPaths host_empty = bcs_paths_for_host("");
    CHECK_EQ(host_empty.save_root,
             std::string("LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK"));
    CHECK_EQ(host_empty.game_data_path(),
             std::string("LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/GameData.sav"));
    CHECK_EQ(host_empty.game_user_settings_ini,
             std::string("PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/"
                         "GameUserSettings.ini"));
    CHECK(host_empty.legacy_save_root.empty());

    BcsPaths ps4 = bcs_paths_for_ps4();
    CHECK(ps4.platform == SavePlatform::PS4);
    CHECK_EQ(ps4.save_root, std::string("/data/DrunkenGoddessReflux"));
    CHECK_EQ(ps4.game_data_path(), std::string("/data/DrunkenGoddessReflux/GameData.sav"));
    CHECK_EQ(ps4.challenge_data_path(),
             std::string("/data/DrunkenGoddessReflux/ChallengeData.sav"));
    CHECK_EQ(ps4.system_data_path(),
             std::string("/data/DrunkenGoddessReflux/SystemData.sav"));
    CHECK_EQ(ps4.game_user_settings_ini,
             std::string("/data/DrunkenGoddessReflux/GameUserSettings.ini"));
    CHECK_EQ(ps4.slot_path("../escape"), std::string());

    BcsPaths ps4_override = bcs_paths_for_ps4("/data/custom/", "/data/custom/cfg.ini");
    CHECK_EQ(ps4_override.save_root, std::string("/data/custom"));
    CHECK_EQ(ps4_override.slot_path("GameData"), std::string("/data/custom/GameData.sav"));
    CHECK_EQ(ps4_override.game_user_settings_ini, std::string("/data/custom/cfg.ini"));

    // Environment overrides.
    const std::string old_save = get_env_var("DG_SAVE_DIR");
    const std::string old_config = get_env_var("DG_CONFIG_DIR");
    const std::string old_local = get_env_var("LOCALAPPDATA");
    set_env_var("DG_SAVE_DIR", "E:/env-saves");
    set_env_var("DG_CONFIG_DIR", "E:/env-config.ini");
    BcsPaths envp = default_bcs_paths();
    CHECK_EQ(envp.save_root, std::string("E:/env-saves"));
    CHECK_EQ(envp.slot_path(kBcsSlotSystemData),
             std::string("E:/env-saves/SystemData.sav"));
    CHECK_EQ(envp.game_user_settings_ini, std::string("E:/env-config.ini"));

    set_env_var("DG_SAVE_DIR", "");
    set_env_var("DG_CONFIG_DIR", "");
    set_env_var("LOCALAPPDATA", "C:/FakeLocal");
    BcsPaths def = default_bcs_paths();
#if defined(__ORBIS__) || defined(DG_PLATFORM_PS4)
    CHECK(def.platform == SavePlatform::PS4);
    CHECK_EQ(def.save_root, std::string("/data/DrunkenGoddessReflux"));
    CHECK_EQ(def.game_data_path(), std::string("/data/DrunkenGoddessReflux/GameData.sav"));
    CHECK_EQ(def.game_user_settings_ini,
             std::string("/data/DrunkenGoddessReflux/GameUserSettings.ini"));
#else
    CHECK(def.platform == SavePlatform::Host);
    CHECK_EQ(def.save_root,
             std::string("C:/FakeLocal/../LocalLow/AllianceArts/"
                         "PUKEY_GODDESS_SHOT_TRICK"));
    CHECK_EQ(def.game_data_path(),
             std::string("C:/FakeLocal/../LocalLow/AllianceArts/"
                         "PUKEY_GODDESS_SHOT_TRICK/GameData.sav"));
    CHECK_EQ(def.game_user_settings_ini,
             std::string("C:/FakeLocal/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/"
                         "GameUserSettings.ini"));
#endif
    set_env_var("LOCALAPPDATA", old_local.c_str());
    set_env_var("DG_SAVE_DIR", old_save.c_str());
    set_env_var("DG_CONFIG_DIR", old_config.c_str());
}

}  // namespace

int main() {
    for (const TestEntry& test : registry()) {
        g_current = test.name;
        const int failures_before = g_failures;
        const int checks_before = g_checks;
        test.fn();
        const int checks = g_checks - checks_before;
        const int failures = g_failures - failures_before;
        if (failures == 0) {
            std::printf("[PASS] %s (%d checks)\n", test.name, checks);
        } else {
            std::printf("[FAIL] %s (%d checks, %d failures)\n", test.name, checks,
                        failures);
        }
    }
    std::printf("bcs_save tests: %d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
