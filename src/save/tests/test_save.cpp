// Host unit tests for the persistence layer (task d09).
// Zero external dependencies; build via src/save/CMakeLists.txt or
// tools/save/run_host_tests.py.
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#ifdef _WIN32
#include <process.h>
#define DG_TEST_GETPID _getpid
#else
#include <unistd.h>
#define DG_TEST_GETPID getpid
#endif

#include "dg/save/codec.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/json.hpp"
#include "dg/save/paths.hpp"
#include "dg/save/save_io.hpp"
#include "dg/save/settings.hpp"
#include "dg/save/settings_store.hpp"
#include "dg/save/store.hpp"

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

#define TEST_CASE(name)                                      \
    static void test_##name();                               \
    static Registrar registrar_##name(#name, test_##name);   \
    static void test_##name()

void report_failure(const char* file, int line, const std::string& message) {
    ++g_failures;
    std::cerr << "  FAIL [" << g_current << "] " << file << ":" << line << ": " << message
              << "\n";
}

#define CHECK(cond)                                                          \
    do {                                                                     \
        ++g_checks;                                                          \
        if (!(cond)) report_failure(__FILE__, __LINE__, #cond);              \
    } while (0)

#define CHECK_MSG(cond, msg)                                                 \
    do {                                                                     \
        ++g_checks;                                                          \
        if (!(cond))                                                         \
            report_failure(__FILE__, __LINE__,                               \
                           std::string(#cond) + " -- " + std::string(msg));  \
    } while (0)

template <typename A, typename B>
void check_eq_impl(const A& a, const B& b, const char* ea, const char* eb, const char* file,
                   int line) {
    ++g_checks;
    if (!(a == b)) {
        std::ostringstream os;
        os << "expected " << ea << " == " << eb << " (got [" << a << "] vs [" << b << "])";
        report_failure(file, line, os.str());
    }
}

#define CHECK_EQ(a, b) check_eq_impl((a), (b), #a, #b, __FILE__, __LINE__)

std::filesystem::path path_from_utf8(const std::string& s) {
#if defined(__cpp_char8_t)
    return std::filesystem::path(
        std::u8string(reinterpret_cast<const char8_t*>(s.data()), s.size()));
#else
    return std::filesystem::u8path(s);
#endif
}

std::string path_to_utf8(const std::filesystem::path& p) {
#if defined(__cpp_char8_t)
    const std::u8string u = p.u8string();
    return std::string(reinterpret_cast<const char*>(u.data()), u.size());
#else
    return p.u8string();
#endif
}

struct TempDir {
    std::filesystem::path path;

    TempDir() {
        auto base = std::filesystem::temp_directory_path();
        auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
        path = base / ("dg_save_tests_" + std::to_string(static_cast<long long>(DG_TEST_GETPID())) +
                       "_" + std::to_string(stamp));
        std::error_code ec;
        std::filesystem::create_directories(path, ec);
    }

    ~TempDir() {
        std::error_code ec;
        std::filesystem::remove_all(path, ec);
    }

    std::string file(const std::string& relative) const {
        return path_to_utf8(path / path_from_utf8(relative));
    }
};

void set_env_var(const char* name, const char* value) {
#ifdef _WIN32
    _putenv_s(name, value ? value : "");
#else
    if (value) {
        setenv(name, value, 1);
    } else {
        unsetenv(name);
    }
#endif
}

Json make_sample_payload() {
    Json payload = Json::object();
    payload.set("name", "sample");
    payload.set("count", 3);
    payload.set("enabled", true);
    return payload;
}

// ---------------------------------------------------------------------------

TEST_CASE(JsonParseSerializeBasics) {
    auto parsed = parse_json(R"({"b":[1,2.5,true,null,"x"],"a":{"k":"v"}})");
    CHECK(parsed.ok());
    if (!parsed.ok()) return;
    const Json& j = parsed.value();
    CHECK(j.is_object());
    CHECK_EQ(j.size(), static_cast<size_t>(2));
    const Json* a = j.find("a");
    CHECK(a != nullptr && a->is_object());
    if (a) {
        const Json* k = a->find("k");
        CHECK(k != nullptr && k->is_string());
        if (k) CHECK_EQ(k->as_string(), std::string("v"));
    }
    const Json* b = j.find("b");
    CHECK(b != nullptr && b->is_array());
    if (b) {
        const auto& arr = b->as_array();
        CHECK_EQ(arr.size(), static_cast<size_t>(5));
        if (arr.size() == 5) {
            CHECK(arr[0].is_integer());
            CHECK_EQ(arr[0].as_int(), static_cast<int64_t>(1));
            CHECK(arr[1].is_real());
            CHECK(arr[1].as_double() == 2.5);
            CHECK(arr[2].is_bool() && arr[2].as_bool());
            CHECK(arr[3].is_null());
            CHECK(arr[4].is_string());
            CHECK_EQ(arr[4].as_string(), std::string("x"));
        }
    }
    std::string compact = dump_json(j, false);
    CHECK_EQ(compact, std::string(R"({"a":{"k":"v"},"b":[1,2.5,true,null,"x"]})"));
    auto reparsed = parse_json(compact);
    CHECK(reparsed.ok());
    if (reparsed.ok()) {
        CHECK_EQ(dump_json(reparsed.value(), true), dump_json(j, true));
    }
    // Accessor fallbacks never throw.
    CHECK_EQ(Json().as_int(7), static_cast<int64_t>(7));
    CHECK_EQ(Json("text").as_bool(true), true);
    CHECK(Json(3).as_string().empty());
    CHECK_EQ(Json(5).as_double(), 5.0);
    CHECK_EQ(Json(1.25).as_int(9), static_cast<int64_t>(9));
}

TEST_CASE(JsonUnicodeAndEscapes) {
    std::string src =
        "\"a\\\"b\\\\c\\/d\\b\\f\\n\\r\\t\\u00e9\\u3042\\ud83d\\ude00\"";
    auto parsed = parse_json(src);
    CHECK(parsed.ok());
    if (!parsed.ok()) return;
    std::string expected = std::string("a\"b\\c/d\b\f\n\r\t") + "\xC3\xA9" +
                           "\xE3\x81\x82" + "\xF0\x9F\x98\x80";
    CHECK_EQ(parsed.value().as_string(), expected);
    std::string dumped = dump_json(parsed.value(), false);
    auto reparsed = parse_json(dumped);
    CHECK(reparsed.ok());
    if (reparsed.ok()) CHECK_EQ(reparsed.value().as_string(), expected);
    CHECK(dump_json(Json(std::string("a\nb"))).find("\\n") != std::string::npos);
    CHECK(dump_json(Json(std::string("q\"x"))).find("\\\"") != std::string::npos);
    // Raw UTF-8 passes through unchanged.
    auto raw = parse_json("\"drunk\\u00e9n\"");
    CHECK(raw.ok());
    if (raw.ok()) CHECK_EQ(raw.value().as_string(), std::string("drunk\xC3\xA9n"));
}

TEST_CASE(JsonNumbers) {
    struct IntCase {
        const char* text;
        int64_t value;
    };
    const IntCase ints[] = {
        {"0", 0},
        {"-0", 0},
        {"123", 123},
        {"-9223372036854775808", std::numeric_limits<int64_t>::min()},
        {"9223372036854775807", std::numeric_limits<int64_t>::max()},
    };
    for (const auto& c : ints) {
        auto p = parse_json(c.text);
        CHECK(p.ok());
        if (p.ok()) {
            CHECK(p.value().is_integer());
            CHECK_EQ(p.value().as_int(), c.value);
        }
    }
    const double doubles[] = {0.1, 0.8, 1.0, 1.5, -2.5e-2, 1e20, 123456.789, 3.141592653589793};
    for (double d : doubles) {
        std::string dumped = dump_json(Json(d), false);
        auto p = parse_json(dumped);
        CHECK(p.ok());
        if (p.ok()) {
            CHECK(p.value().is_real());
            CHECK(p.value().as_double() == d);
        }
    }
    // 1.0 keeps a decimal marker so it parses back as Real.
    CHECK(dump_json(Json(1.0)).find('.') != std::string::npos);
    auto exp = parse_json("1e3");
    CHECK(exp.ok() && exp.value().is_real() && exp.value().as_double() == 1000.0);
    auto big = parse_json("9223372036854775808");  // > int64 -> Real
    CHECK(big.ok() && big.value().is_real());
    CHECK(!parse_json("1e999").ok());
    const char* invalid[] = {"01", "-", "1.", ".5", "1e", "1e+", "+1", "--1", "0x10", "NaN", "Infinity"};
    for (const char* text : invalid) {
        auto p = parse_json(text);
        CHECK_MSG(!p.ok(), text);
        if (!p.ok()) CHECK(p.error().code == ErrorCode::ParseError);
    }
    // Non-finite doubles serialize as null.
    CHECK_EQ(dump_json(Json(std::numeric_limits<double>::quiet_NaN())),
             std::string("null"));
}

TEST_CASE(JsonRejectsInvalidInput) {
    const std::string invalid[] = {
        "",
        "   ",
        "{",
        "[",
        "[1,]",
        "{\"a\":1,}",
        "{\"a\":1} trailing",
        "{} {}",
        "{\"a\":1,\"a\":2}",
        "\"unterminated",
        "\"bad \\x escape\"",
        "\"\\ud800\"",
        "\"\\udc00\"",
        "\"\\ud800\\u0041\"",
        "\"\\u12\"",
        "\"a\nb\"",
        "tru",
        "nul",
        "fals",
        "{a:1}",
        "{\"a\" 1}",
    };
    for (const auto& text : invalid) {
        auto p = parse_json(text);
        CHECK_MSG(!p.ok(), text);
        if (!p.ok()) {
            CHECK(p.error().code == ErrorCode::ParseError);
            CHECK(!p.error().message.empty());
        }
    }
    // Nesting beyond 64 levels is rejected; 60 levels is accepted.
    std::string deep;
    for (int i = 0; i < 100; ++i) deep += "[";
    deep += "1";
    for (int i = 0; i < 100; ++i) deep += "]";
    auto too_deep = parse_json(deep);
    CHECK(!too_deep.ok());
    if (!too_deep.ok()) CHECK(too_deep.error().message.find("depth") != std::string::npos);

    std::string ok_deep;
    for (int i = 0; i < 60; ++i) ok_deep += "[";
    ok_deep += "1";
    for (int i = 0; i < 60; ++i) ok_deep += "]";
    CHECK(parse_json(ok_deep).ok());
}

TEST_CASE(JsonPrettyAndDeterministic) {
    Json obj = Json::object();
    obj.set("z", 1);
    obj.set("a", Json::array().push(1).push(2));
    obj.set("m", Json::object().set("y", true).set("b", nullptr));
    std::string pretty = dump_json(obj, true);
    CHECK(pretty.find('\n') != std::string::npos);
    CHECK(pretty.find("  \"a\": [") != std::string::npos);
    CHECK(dump_json(obj, true) == pretty);
    CHECK(pretty.back() != '\n');
    auto parsed = parse_json(pretty + "  \n\t");
    CHECK(parsed.ok());
    if (parsed.ok()) {
        CHECK_EQ(dump_json(parsed.value(), false),
                 std::string(R"({"a":[1,2],"m":{"b":null,"y":true},"z":1})"));
    }
    // Empty containers render compact even in pretty mode.
    CHECK_EQ(dump_json(Json::object(), true), std::string("{}"));
    CHECK_EQ(dump_json(Json::array(), true), std::string("[]"));
    CHECK_EQ(dump_json(Json(nullptr)), std::string("null"));
    CHECK_EQ(dump_json(Json(false)), std::string("false"));
}

TEST_CASE(EnvelopeRoundTripAndErrors) {
    // Known FNV-1a 64-bit vectors.
    CHECK_EQ(fnv1a64(""), static_cast<uint64_t>(0xcbf29ce484222325ull));
    CHECK_EQ(fnv1a64("hello"), static_cast<uint64_t>(0xa430d84680aabd0bull));
    CHECK(checksum_string("{}").rfind("fnv1a64:", 0) == 0);
    CHECK_EQ(checksum_string("{}").size(), static_cast<size_t>(24));

    Envelope env;
    env.kind = "settings";
    env.version = 1;
    env.payload = make_sample_payload();
    auto encoded = encode_envelope(env, true);
    CHECK(encoded.ok());
    if (!encoded.ok()) return;
    CHECK(encoded.value().find("\"format\": \"drunken-goddess-save\"") != std::string::npos);
    CHECK(encoded.value().rfind("{\n", 0) == 0);
    auto decoded = decode_envelope(encoded.value());
    CHECK(decoded.ok());
    if (decoded.ok()) {
        CHECK_EQ(decoded.value().kind, std::string("settings"));
        CHECK_EQ(decoded.value().version, 1);
        CHECK_EQ(dump_json(decoded.value().payload, false),
                 dump_json(env.payload, false));
    }
    // Pretty vs compact produce identical decoded data and stable checksum.
    auto compact = encode_envelope(env, false);
    CHECK(compact.ok());
    if (compact.ok()) {
        auto d2 = decode_envelope(compact.value());
        CHECK(d2.ok());
        CHECK(compact.value().find('\n') == std::string::npos);
    }
    // Re-encoding is deterministic.
    auto encoded2 = encode_envelope(env, true);
    CHECK(encoded2.ok());
    if (encoded2.ok()) CHECK_EQ(encoded2.value(), encoded.value());

    // Tampered payload without checksum update -> ChecksumMismatch.
    auto parsed = parse_json(encoded.value());
    CHECK(parsed.ok());
    if (parsed.ok()) {
        Json root = parsed.value();
        Json payload = make_sample_payload();
        payload.set("count", 4);
        root.set("payload", payload);
        auto tampered = decode_envelope(dump_json(root, true));
        CHECK(!tampered.ok());
        if (!tampered.ok()) CHECK(tampered.error().code == ErrorCode::ChecksumMismatch);
    }
    // Tampered checksum -> ChecksumMismatch.
    std::string bad_checksum = encoded.value();
    auto pos = bad_checksum.find("\"checksum\": \"fnv1a64:");
    CHECK(pos != std::string::npos);
    if (pos != std::string::npos) {
        size_t digit = bad_checksum.find_first_of("0123456789abcdef", pos + 22);
        CHECK(digit != std::string::npos);
        if (digit != std::string::npos) {
            bad_checksum[digit] = (bad_checksum[digit] == '0') ? '1' : '0';
            auto r = decode_envelope(bad_checksum);
            CHECK(!r.ok());
            if (!r.ok()) CHECK(r.error().code == ErrorCode::ChecksumMismatch);
        }
    }
    // Truncated envelope -> ParseError.
    for (size_t cut : {static_cast<size_t>(1), encoded.value().size() / 2,
                       encoded.value().size() - 1}) {
        auto r = decode_envelope(std::string_view(encoded.value()).substr(0, cut));
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::ParseError);
    }
    // Invalid envelope shapes.
    auto expect_invalid = [](const Json& root) {
        auto r = decode_envelope(dump_json(root, false));
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::InvalidEnvelope);
    };
    {
        Json root = make_sample_payload();  // no format/kind/version/checksum
        expect_invalid(root);
    }
    {
        Json root = Json::object();
        root.set("format", "something-else");
        root.set("kind", "settings");
        root.set("version", 1);
        root.set("payload", Json::object());
        root.set("checksum", checksum_string("{}"));
        expect_invalid(root);
    }
    {
        Json root = Json::object();
        root.set("format", kEnvelopeFormat);
        root.set("kind", "settings");
        root.set("version", "1");
        root.set("payload", Json::object());
        root.set("checksum", checksum_string("{}"));
        expect_invalid(root);
    }
    {
        Json root = Json::object();
        root.set("format", kEnvelopeFormat);
        root.set("kind", "settings");
        root.set("version", 0);
        root.set("payload", Json::object());
        root.set("checksum", checksum_string("{}"));
        expect_invalid(root);
    }
    {
        Json root = Json::object();
        root.set("format", kEnvelopeFormat);
        root.set("kind", "settings");
        root.set("version", 1);
        root.set("payload", Json::array());
        root.set("checksum", checksum_string("[]"));
        expect_invalid(root);
    }
    // encode_envelope input validation.
    CHECK(!encode_envelope(Envelope{"", 1, Json::object()}).ok());
    CHECK(!encode_envelope(Envelope{"settings", 0, Json::object()}).ok());
    CHECK(!encode_envelope(Envelope{"settings", 1, Json::array()}).ok());
}

TEST_CASE(CodecMigrationsAndErrors) {
    auto make_v2_validator = []() {
        return [](const Json& payload, std::string& error) {
            const Json* name = payload.find("name");
            const Json* score = payload.find("score");
            const Json* extra = payload.find("extra");
            if (!name || !name->is_string()) {
                error = "name must be a string";
                return false;
            }
            if (!score || !score->is_number()) {
                error = "score must be a number";
                return false;
            }
            if (!extra || !extra->is_bool()) {
                error = "extra must be a boolean";
                return false;
            }
            return true;
        };
    };

    SaveCodec codec("settings", 3, make_v2_validator());
    CHECK(codec.kind() == "settings");
    CHECK_EQ(codec.current_version(), 3);
    CHECK(!codec.register_migration(0, [](Json&, std::string&) { return true; }));
    CHECK(!codec.register_migration(3, [](Json&, std::string&) { return true; }));
    CHECK(!codec.register_migration(1, MigrationFn()));
    CHECK(!codec.has_migration(1));
    CHECK(codec.register_migration(1, [](Json& payload, std::string& error) {
        const Json* player = payload.find("player");
        const Json* points = payload.find("points");
        if (!payload.is_object() || !player || !player->is_string() || !points ||
            !points->is_integer()) {
            error = "invalid v1 payload";
            return false;
        }
        Json next = Json::object();
        next.set("name", player->as_string());
        next.set("score", points->as_int());
        payload = next;
        return true;
    }));
    CHECK(codec.register_migration(2, [](Json& payload, std::string& error) {
        const Json* name = payload.find("name");
        const Json* score = payload.find("score");
        if (!payload.is_object() || !name || !name->is_string() || !score ||
            !score->is_number()) {
            error = "invalid v2 payload";
            return false;
        }
        Json next = Json::object();
        next.set("name", name->as_string());
        next.set("score", score->as_double() * 100.0);
        next.set("extra", true);
        payload = next;
        return true;
    }));
    CHECK(codec.has_migration(1));
    CHECK(codec.has_migration(2));

    // v1 -> v2 -> v3 migration chain.
    Json v1 = Json::object();
    v1.set("player", "Alice");
    v1.set("points", 5);
    auto encoded_v1 = encode_envelope(Envelope{"settings", 1, v1}, false);
    CHECK(encoded_v1.ok());
    if (encoded_v1.ok()) {
        auto decoded = codec.decode(encoded_v1.value());
        CHECK(decoded.ok());
        if (decoded.ok()) {
            CHECK_EQ(decoded.value().find("name")->as_string(), std::string("Alice"));
            CHECK(decoded.value().find("score")->as_double() == 500.0);
            CHECK(decoded.value().find("extra")->as_bool(true) == true);
            CHECK(decoded.value().find("player") == nullptr);
        }
        // Tampering with the v1 payload must fail checksum before migration.
        auto parsed = parse_json(encoded_v1.value());
        CHECK(parsed.ok());
        if (parsed.ok()) {
            Json root = parsed.value();
            Json bad_v1 = v1;
            bad_v1.set("points", 6);
            root.set("payload", bad_v1);
            auto bad = codec.decode(dump_json(root, true));
            CHECK(!bad.ok());
            if (!bad.ok()) CHECK(bad.error().code == ErrorCode::ChecksumMismatch);
        }
    }
    // v2 -> v3.
    Json v2 = Json::object();
    v2.set("name", "Bob");
    v2.set("score", 7);
    auto encoded_v2 = encode_envelope(Envelope{"settings", 2, v2}, false);
    CHECK(encoded_v2.ok());
    if (encoded_v2.ok()) {
        auto decoded = codec.decode(encoded_v2.value());
        CHECK(decoded.ok());
        if (decoded.ok()) {
            CHECK(decoded.value().find("score")->as_double() == 700.0);
            CHECK(decoded.value().find("extra")->as_bool(false) == true);
        }
    }
    // Current version passes through without migration.
    Json current = Json::object();
    current.set("name", "Cara");
    current.set("score", 1);
    current.set("extra", false);
    auto enc_current = codec.encode(current, true);
    CHECK(enc_current.ok());
    if (enc_current.ok()) {
        auto dec = codec.decode(enc_current.value());
        CHECK(dec.ok());
        if (dec.ok()) CHECK_EQ(dump_json(dec.value(), false), dump_json(current, false));
    }
    // encode validates.
    auto bad_encode = codec.encode(Json::object(), true);
    CHECK(!bad_encode.ok());
    if (!bad_encode.ok()) CHECK(bad_encode.error().code == ErrorCode::ValidationFailed);

    // Missing migration.
    SaveCodec v2_only("settings", 2);
    if (encoded_v1.ok()) {
        auto missing = v2_only.decode(encoded_v1.value());
        CHECK(!missing.ok());
        if (!missing.ok()) {
            CHECK(missing.error().code == ErrorCode::MigrationMissing);
            CHECK(missing.error().message.find("version 1") != std::string::npos);
        }
    }
    // Failing migration aborts load with MigrationFailed.
    SaveCodec failing("settings", 2);
    CHECK(failing.register_migration(1, [](Json&, std::string& error) {
        error = "boom";
        return false;
    }));
    if (encoded_v1.ok()) {
        auto failed = failing.decode(encoded_v1.value());
        CHECK(!failed.ok());
        if (!failed.ok()) {
            CHECK(failed.error().code == ErrorCode::MigrationFailed);
            CHECK(failed.error().message.find("boom") != std::string::npos);
        }
    }
    // Newer version.
    SaveCodec older("settings", 1);
    if (encoded_v2.ok()) {
        auto newer = older.decode(encoded_v2.value());
        CHECK(!newer.ok());
        if (!newer.ok()) CHECK(newer.error().code == ErrorCode::UnsupportedVersion);
    }
    // Kind mismatch.
    SaveCodec other_kind("save", 3);
    if (encoded_v1.ok()) {
        auto kind = other_kind.decode(encoded_v1.value());
        CHECK(!kind.ok());
        if (!kind.ok()) CHECK(kind.error().code == ErrorCode::KindMismatch);
    }
    // Envelope with valid checksum but invalid current payload -> ValidationFailed.
    auto bad_payload_env = encode_envelope(Envelope{"settings", 3, Json::object()}, false);
    CHECK(bad_payload_env.ok());
    if (bad_payload_env.ok()) {
        auto invalid = codec.decode(bad_payload_env.value());
        CHECK(!invalid.ok());
        if (!invalid.ok()) {
            CHECK(invalid.error().code == ErrorCode::ValidationFailed);
            CHECK(invalid.error().message.find("name") != std::string::npos);
        }
    }
}

TEST_CASE(FileIoAtomicAndErrors) {
    TempDir dir;
    const std::string path = dir.file("nested/dir/data.bin");
    const std::string payload("hello\0world\n", 12);
    auto w = atomic_write_file(path, payload);
    CHECK(w.ok());
    CHECK(path_exists(path));
    CHECK(!path_exists(path + ".tmp"));
    auto r = read_file(path);
    CHECK(r.ok());
    CHECK_EQ(r.bytes.size(), static_cast<size_t>(12));
    CHECK(r.bytes == payload);

    // Overwrite in place, no temp left behind.
    CHECK(atomic_write_file(path, std::string("second")).ok());
    CHECK(!path_exists(path + ".tmp"));
    auto r2 = read_file(path);
    CHECK(r2.ok());
    CHECK_EQ(r2.bytes, std::string("second"));

    // Empty file round-trips.
    const std::string empty_path = dir.file("empty.json");
    CHECK(atomic_write_file(empty_path, "").ok());
    auto er = read_file(empty_path);
    CHECK(er.ok() && er.bytes.empty());

    // Missing file.
    auto missing = read_file(dir.file("missing.json"));
    CHECK(missing.code == ErrorCode::NotFound);

    // Oversized read is rejected.
    auto too_big = read_file(path, 2);
    CHECK(too_big.code == ErrorCode::IoError);
    CHECK(too_big.detail.find("exceeds") != std::string::npos);

    // Parent path is a regular file -> failure, no partial output.
    CHECK(atomic_write_file(dir.file("blocker"), "x").ok());
    auto bad = atomic_write_file(dir.file("blocker/child.json"), "x");
    CHECK(!bad.ok());
    if (!bad.ok()) CHECK(bad.error().code == ErrorCode::IoError);

    // rename_replace replaces destination atomically and reports missing source.
    const std::string a = dir.file("a.txt");
    const std::string b = dir.file("b.txt");
    CHECK(atomic_write_file(a, "AAA").ok());
    CHECK(atomic_write_file(b, "BBB").ok());
    CHECK(rename_replace(a, b).ok());
    CHECK(!path_exists(a));
    auto br = read_file(b);
    CHECK(br.ok());
    CHECK_EQ(br.bytes, std::string("AAA"));
    auto rn = rename_replace(dir.file("nope.txt"), dir.file("x.txt"));
    CHECK(!rn.ok());
    if (!rn.ok()) CHECK(rn.error().code == ErrorCode::NotFound);

    // remove_file tolerates missing paths.
    CHECK(remove_file(b).ok());
    CHECK(!path_exists(b));
    CHECK(remove_file(b).ok());

    // UTF-8 paths work on host filesystems.
    const std::string utf8_path =
        dir.file("saves_\xE6\x97\xA5\xE6\x9C\xAC\xE8\xAA\x9E/settings.json");
    CHECK(atomic_write_file(utf8_path, "{\"ok\":true}").ok());
    auto ur = read_file(utf8_path);
    CHECK(ur.ok());
    CHECK_EQ(ur.bytes, std::string("{\"ok\":true}"));

    // join_path behavior.
    CHECK_EQ(join_path("root", "child"), std::string("root/child"));
    CHECK_EQ(join_path("root/", "/child"), std::string("root/child"));
    CHECK_EQ(join_path("/", "settings.json"), std::string("/settings.json"));
    CHECK_EQ(join_path("", "x"), std::string("x"));
    CHECK_EQ(join_path("x", ""), std::string("x"));
}

TEST_CASE(SettingsDefaultsRoundTrip) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    SettingsStore store(path);

    auto initial = store.load();
    CHECK(initial.status == LoadStatus::DefaultsFileMissing);
    CHECK(initial.used_defaults);
    CHECK(initial.error == ErrorCode::Ok);
    CHECK(initial.settings == default_settings());
    CHECK(!path_exists(path));

    Settings s;
    s.audio.master_volume = 0.6;
    s.audio.bgm_volume = 0.25;
    s.audio.se_volume = 0.5;
    s.audio.voice_volume = 0.75;
    s.audio.muted = true;
    s.display.width = 1280;
    s.display.height = 720;
    s.display.fullscreen = false;
    s.display.vsync = false;
    s.display.brightness = 1.25;
    s.display.ui_scale = 1.1;
    s.input.mouse_sensitivity = 1.75;
    s.input.gamepad_sensitivity = 2.0;
    s.input.invert_y = true;
    s.input.vibration = false;
    s.input.layout = "keyboard_default";
    s.input.remaps["jump"] = "Space";
    s.input.remaps["shoot"] = "LeftMouse";
    s.language.language = "ja";
    s.language.subtitles = false;
    s.language.text_speed = 1.5;

    auto saved = store.save(s);
    CHECK(saved.ok());
    if (!saved.ok()) std::cerr << saved.error().message << "\n";
    CHECK(path_exists(path));
    CHECK(!path_exists(path + ".bak"));
    CHECK(!path_exists(path + ".tmp"));

    auto loaded = store.load();
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(!loaded.used_defaults);
    CHECK(loaded.error == ErrorCode::Ok);
    CHECK(loaded.settings == s);

    // On-disk envelope shape and schema version.
    auto raw = read_file(path);
    CHECK(raw.ok());
    auto env = decode_envelope(raw.bytes);
    CHECK(env.ok());
    if (env.ok()) {
        CHECK_EQ(env.value().kind, std::string("settings"));
        CHECK_EQ(env.value().version, kSettingsSchemaVersion);
        const Json& payload = env.value().payload;
        CHECK(payload.find("audio") != nullptr);
        CHECK(payload.find("display") != nullptr);
        CHECK(payload.find("input") != nullptr);
        CHECK(payload.find("language") != nullptr);
        CHECK(payload.find("audio")->find("master_volume") != nullptr);
        CHECK(payload.find("input")->find("remaps") != nullptr);
        CHECK(payload.find("language")->find("language") != nullptr);
    }
    CHECK(raw.bytes.find("\"format\": \"drunken-goddess-save\"") != std::string::npos);
    CHECK(raw.bytes.find("\"version\": 1") != std::string::npos);
    CHECK(raw.bytes.find("\"checksum\": \"fnv1a64:") != std::string::npos);

    // Empty payload maps to defaults; to_json/from_json is a fixed point.
    auto empty = settings_from_json(Json::object());
    CHECK(empty.ok());
    if (empty.ok()) CHECK(empty.value() == default_settings());
    auto json = settings_to_json(s);
    auto parsed = settings_from_json(json);
    CHECK(parsed.ok());
    if (parsed.ok()) CHECK(parsed.value() == s);

    // SettingsStore sanitizes values before writing.
    Settings wild = default_settings();
    wild.audio.master_volume = 9.0;
    wild.language.language = "INVALID LANGUAGE";
    const std::string wild_path = dir.file("wild.json");
    SettingsStore wild_store(wild_path);
    CHECK(wild_store.save(wild).ok());
    auto wild_loaded = wild_store.load();
    CHECK(wild_loaded.status == LoadStatus::Loaded);
    CHECK(wild_loaded.settings.audio.master_volume == 1.0);
    CHECK_EQ(wild_loaded.settings.language.language, std::string("en"));
}

TEST_CASE(SettingsSanitizeAndValidation) {
    using std::numeric_limits;
    Settings s;
    s.audio.master_volume = 5.0;
    s.audio.bgm_volume = -1.0;
    s.audio.se_volume = numeric_limits<double>::quiet_NaN();
    s.audio.voice_volume = numeric_limits<double>::infinity();
    s.display.width = 10;
    s.display.height = 999999;
    s.display.brightness = 0.0;
    s.display.ui_scale = 100.0;
    s.input.mouse_sensitivity = -3.0;
    s.input.gamepad_sensitivity = 99.0;
    s.input.layout = "";
    s.input.remaps[""] = "x";
    s.input.remaps["ok"] = "Space";
    s.input.remaps["bad"] = "line\nbreak";
    s.input.remaps["toolong"] = std::string(200, 'a');
    s.language.language = "JA-jp";
    s.language.subtitles = false;
    s.language.text_speed = 99.0;

    Json j = settings_to_json(s);
    // Sanitization happened before serialization.
    CHECK(j.find("audio")->find("master_volume")->as_double() == 1.0);
    auto parsed = settings_from_json(j);
    CHECK(parsed.ok());
    if (parsed.ok()) {
        const Settings& r = parsed.value();
        CHECK(r.audio.master_volume == 1.0);
        CHECK(r.audio.bgm_volume == 0.0);
        CHECK(r.audio.se_volume == 0.8);
        CHECK(r.audio.voice_volume == 0.9);
        CHECK(r.display.width == 640);
        CHECK(r.display.height == 4320);
        CHECK(r.display.brightness == 0.5);
        CHECK(r.display.ui_scale == 2.0);
        CHECK(r.input.mouse_sensitivity == 0.1);
        CHECK(r.input.gamepad_sensitivity == 5.0);
        CHECK_EQ(r.input.layout, std::string("default"));
        CHECK_EQ(r.input.remaps.size(), static_cast<size_t>(1));
        CHECK_EQ(r.input.remaps.at("ok"), std::string("Space"));
        CHECK_EQ(r.language.language, std::string("ja-jp"));
        CHECK(r.language.subtitles == false);
        CHECK(r.language.text_speed == 2.0);
    }

    // Language normalization fallbacks.
    const char* bad_langs[] = {"a", "english language!", "-en", "en-", "en--us", "123", ""};
    for (const char* lang : bad_langs) {
        Settings t = default_settings();
        t.language.language = lang;
        sanitize_settings(t);
        CHECK_MSG(t.language.language == "en", lang);
    }
    Settings upper = default_settings();
    upper.language.language = "PT-BR";
    sanitize_settings(upper);
    CHECK_EQ(upper.language.language, std::string("pt-br"));

    // Wrong field types are rejected by settings_from_json.
    Json bad_audio = Json::object();
    bad_audio.set("audio", Json::object().set("master_volume", "loud"));
    auto bad1 = settings_from_json(bad_audio);
    CHECK(!bad1.ok());
    if (!bad1.ok()) {
        CHECK(bad1.error().code == ErrorCode::ValidationFailed);
        CHECK(bad1.error().message.find("audio.master_volume") != std::string::npos);
    }
    auto bad2 = settings_from_json(Json::object().set("display", Json::array()));
    CHECK(!bad2.ok());
    auto bad3 = settings_from_json(Json::object().set(
        "input", Json::object().set("remaps", Json::object().set("jump", 1))));
    CHECK(!bad3.ok());
    auto bad4 = settings_from_json(Json::object().set("display", Json::object().set("width", 1.5)));
    CHECK(!bad4.ok());
    auto bad5 = settings_from_json(Json::object().set("language", Json::object().set("subtitles", "yes")));
    CHECK(!bad5.ok());
    CHECK(!settings_from_json(Json::array()).ok());

    // Missing fields default; unknown fields are ignored.
    Json partial = Json::object();
    partial.set("audio", Json::object().set("master_volume", 0.5).set("future_field", true));
    partial.set("future_category", Json::array());
    auto pp = settings_from_json(partial);
    CHECK(pp.ok());
    if (pp.ok()) {
        CHECK(pp.value().audio.master_volume == 0.5);
        CHECK(pp.value().audio.bgm_volume == 0.8);
        CHECK(pp.value().display.width == 1920);
    }

    // Validator catches shape errors before decoding settings.
    std::string err;
    CHECK(validate_settings_payload(settings_to_json(default_settings()), err));
    CHECK(!validate_settings_payload(Json::object().set("audio", "no"), err));
    CHECK(err.find("audio") != std::string::npos);
    CHECK(!validate_settings_payload(Json::object().set("display", Json::object().set("vsync", 1)), err));
    CHECK(!validate_settings_payload(Json::object().set("input", Json::object().set("remaps", Json::array())), err));
    CHECK(!validate_settings_payload(Json::array(), err));
    err.clear();
    CHECK(!validate_settings_payload(Json::object().set("input", Json::object().set("layout", 5)), err));
}

TEST_CASE(SettingsSaveBackupRecovery) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    SettingsStore store(path);

    Settings v1;
    v1.audio.master_volume = 0.25;
    v1.language.language = "ja";
    CHECK(store.save(v1).ok());
    CHECK(!path_exists(path + ".bak"));

    Settings v2 = v1;
    v2.audio.master_volume = 0.75;
    v2.language.language = "fr";
    CHECK(store.save(v2).ok());
    CHECK(path_exists(path + ".bak"));
    CHECK(!path_exists(path + ".tmp"));

    // Backup holds previous committed settings (v1).
    auto bak_bytes = read_file(path + ".bak");
    CHECK(bak_bytes.ok());
    auto bak_decoded = store.store().codec().decode(bak_bytes.bytes);
    CHECK(bak_decoded.ok());
    if (bak_decoded.ok()) {
        auto bak_settings = settings_from_json(bak_decoded.value());
        CHECK(bak_settings.ok());
        if (bak_settings.ok()) CHECK(bak_settings.value() == v1);
    }

    // Truncate primary mid-file -> recover from backup, quarantine corrupt file.
    auto full = read_file(path);
    CHECK(full.ok());
    if (!full.ok()) return;
    CHECK(atomic_write_file(path, full.bytes.substr(0, full.bytes.size() / 2)).ok());
    auto rec = store.load();
    CHECK(rec.status == LoadStatus::RecoveredFromBackup);
    CHECK(!rec.used_defaults);
    CHECK(rec.error == ErrorCode::Ok);
    CHECK(rec.settings == v1);
    CHECK(rec.detail.find("quarantined") != std::string::npos);
    CHECK(rec.detail.find("recovered from backup") != std::string::npos);
    CHECK(path_exists(path + ".corrupt"));
    CHECK(!path_exists(path + ".tmp"));
    auto after = store.load();
    CHECK(after.status == LoadStatus::Loaded);
    CHECK(after.settings == v1);

    // Bit flip inside payload (valid JSON, invalid checksum) -> same recovery.
    std::string valid = read_file(path).bytes;
    auto pos = valid.find("0.25");
    CHECK(pos != std::string::npos);
    if (pos != std::string::npos) {
        std::string tampered = valid;
        tampered.replace(pos, 4, "0.26");
        CHECK(atomic_write_file(path, tampered).ok());
        auto rec2 = store.load();
        CHECK(rec2.status == LoadStatus::RecoveredFromBackup);
        CHECK(rec2.settings == v1);
        CHECK(rec2.detail.find("checksum mismatch") != std::string::npos);
    }
}

TEST_CASE(TruncatedAndCorruptWithoutBackup) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    SettingsStore store(path);
    Settings s;
    s.audio.bgm_volume = 0.33;

    // Truncated primary with no backup.
    CHECK(store.save(s).ok());
    auto full = read_file(path);
    CHECK(full.ok());
    if (!full.ok()) return;
    CHECK(atomic_write_file(path, full.bytes.substr(0, full.bytes.size() - 3)).ok());
    auto out = store.load();
    CHECK(out.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(out.used_defaults);
    CHECK(out.error == ErrorCode::ParseError);
    CHECK(out.settings == default_settings());
    CHECK(path_exists(path + ".corrupt"));
    CHECK(!path_exists(path));
    CHECK(out.detail.find("quarantined") != std::string::npos);
    // A second load creates nothing new and still reports missing.
    auto out_again = store.load();
    CHECK(out_again.status == LoadStatus::DefaultsFileMissing);

    // Corrupt primary AND corrupt backup -> both quarantined, defaults returned.
    CHECK(store.save(s).ok());
    Settings s2 = s;
    s2.audio.bgm_volume = 0.44;
    CHECK(store.save(s2).ok());
    CHECK(path_exists(path + ".bak"));
    CHECK(atomic_write_file(path, std::string("{not json")).ok());
    CHECK(atomic_write_file(path + ".bak", std::string("garbage")).ok());
    auto out2 = store.load();
    CHECK(out2.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(out2.used_defaults);
    CHECK(out2.settings == default_settings());
    CHECK(out2.error == ErrorCode::ParseError);
    CHECK(path_exists(path + ".corrupt"));
    CHECK(path_exists(path + ".bak.corrupt"));
    CHECK(!path_exists(path));
    CHECK(!path_exists(path + ".bak"));
    CHECK(out2.detail.find("backup invalid") != std::string::npos);

    // Empty primary file with backup disabled -> corrupt, not crash.
    const std::string no_bak_path = dir.file("nobak.json");
    StoreOptions opts;
    opts.enable_backup = false;
    SettingsStore no_bak(no_bak_path, opts);
    CHECK(atomic_write_file(no_bak_path, "").ok());
    auto out3 = no_bak.load();
    CHECK(out3.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(out3.settings == default_settings());
    CHECK(path_exists(no_bak_path + ".corrupt"));
    // Backup rotation is disabled entirely.
    CHECK(no_bak.save(s).ok());
    CHECK(no_bak.save(s2).ok());
    CHECK(!path_exists(no_bak_path + ".bak"));
    auto loaded = no_bak.load();
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(loaded.settings == s2);
}

TEST_CASE(PrimaryMissingBackupRecoveryAndCorruptBackup) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    SettingsStore store(path);
    Settings v1;
    v1.audio.master_volume = 0.2;
    Settings v2 = v1;
    v2.audio.master_volume = 0.9;
    CHECK(store.save(v1).ok());
    CHECK(store.save(v2).ok());

    // Delete primary -> recover backup and rewrite primary.
    CHECK(remove_file(path).ok());
    auto out = store.load();
    CHECK(out.status == LoadStatus::RecoveredFromBackup);
    CHECK(!out.used_defaults);
    CHECK(out.settings == v1);
    CHECK(path_exists(path));
    auto again = store.load();
    CHECK(again.status == LoadStatus::Loaded);
    CHECK(again.settings == v1);

    // Missing primary and corrupt backup -> quarantine backup, defaults.
    CHECK(remove_file(path).ok());
    CHECK(atomic_write_file(path + ".bak", "truncated").ok());
    auto out2 = store.load();
    CHECK(out2.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(out2.used_defaults);
    CHECK(out2.settings == default_settings());
    CHECK(out2.error == ErrorCode::ParseError);
    CHECK(path_exists(path + ".bak.corrupt"));
    CHECK(!path_exists(path + ".bak"));
    CHECK(!path_exists(path));
}

TEST_CASE(NewerVersionFileLeftUntouched) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    Json payload = settings_to_json(default_settings());
    auto enc = encode_envelope(Envelope{"settings", 2, payload}, true);
    CHECK(enc.ok());
    if (!enc.ok()) return;
    CHECK(atomic_write_file(path, enc.value()).ok());

    SettingsStore store(path);
    auto out = store.load();
    CHECK(out.status == LoadStatus::UnsupportedNewerVersion);
    CHECK(out.error == ErrorCode::UnsupportedVersion);
    CHECK(out.used_defaults);
    CHECK(out.settings == default_settings());
    CHECK(path_exists(path));
    CHECK(!path_exists(path + ".corrupt"));
    auto intact = read_file(path);
    CHECK(intact.ok());
    if (intact.ok()) CHECK_EQ(intact.bytes, enc.value());
}

TEST_CASE(OnDiskMigrationSettingsFile) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    Json legacy = Json::object();
    legacy.set("master_volume", 0.4);
    legacy.set("old_bgm", 0.3);
    auto enc = encode_envelope(Envelope{"settings", 1, legacy}, true);
    CHECK(enc.ok());
    if (!enc.ok()) return;
    CHECK(atomic_write_file(path, enc.value()).ok());

    SaveCodec codec("settings", 2, [](const Json& payload, std::string& error) {
        const Json* audio = payload.find("audio");
        if (!audio || !audio->is_object()) {
            error = "audio must be an object";
            return false;
        }
        const Json* master = audio->find("master_volume");
        if (!master || !master->is_number()) {
            error = "audio.master_volume must be a number";
            return false;
        }
        return true;
    });
    CHECK(codec.register_migration(1, [](Json& payload, std::string& error) {
        const Json* master = payload.find("master_volume");
        const Json* bgm = payload.find("old_bgm");
        if (!master || !master->is_number() || !bgm || !bgm->is_number()) {
            error = "legacy fields missing";
            return false;
        }
        Json audio = Json::object();
        audio.set("master_volume", master->as_double());
        audio.set("bgm_volume", bgm->as_double());
        Json next = Json::object();
        next.set("audio", audio);
        payload = next;
        return true;
    }));

    SaveStore store(codec, path);
    LoadOutcome out = store.load(Json::object());
    CHECK(out.status == LoadStatus::Loaded);
    CHECK(!out.used_defaults);
    CHECK(out.payload.find("audio") != nullptr);
    if (out.payload.find("audio")) {
        CHECK(out.payload.find("audio")->find("master_volume")->as_double() == 0.4);
        CHECK(out.payload.find("audio")->find("bgm_volume")->as_double() == 0.3);
    }

    // Saving re-encodes at version 2 and rotates the migrated v1 file to .bak.
    CHECK(store.save(out.payload).ok());
    auto saved_raw = read_file(path);
    CHECK(saved_raw.ok());
    auto saved_env = decode_envelope(saved_raw.bytes);
    CHECK(saved_env.ok());
    if (saved_env.ok()) CHECK_EQ(saved_env.value().version, 2);
    CHECK(path_exists(path + ".bak"));
    auto bak_env = decode_envelope(read_file(path + ".bak").bytes);
    CHECK(bak_env.ok());
    if (bak_env.ok()) CHECK_EQ(bak_env.value().version, 1);
}

TEST_CASE(GenericGameSavePayload) {
    TempDir dir;
    const std::string path = dir.file("saves/slot_0.json");
    SaveCodec codec("save", 1, [](const Json& payload, std::string& error) {
        if (!payload.is_object()) {
            error = "payload must be an object";
            return false;
        }
        const Json* chapter = payload.find("chapter");
        if (chapter && !chapter->is_integer()) {
            error = "chapter must be an integer";
            return false;
        }
        return true;
    });
    SaveStore store(codec, path);
    Json defaults = Json::object();
    defaults.set("chapter", 0);
    defaults.set("unlocked", Json::array());

    auto missing = store.load(defaults);
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.used_defaults);
    if (missing.payload.find("chapter")) {
        CHECK_EQ(missing.payload.find("chapter")->as_int(), static_cast<int64_t>(0));
    }

    Json save = Json::object();
    save.set("chapter", 3);
    save.set("unlocked", Json::array());
    Json* unlocked = save.find("unlocked");
    CHECK(unlocked != nullptr);
    if (unlocked) {
        unlocked->push("drink_a");
        unlocked->push("drink_b");
    }
    save.set("generic_future_blob", Json::object().set("k", 1));
    CHECK(store.save(save).ok());

    auto loaded = store.load(defaults);
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(!loaded.used_defaults);
    CHECK_EQ(dump_json(loaded.payload, false), dump_json(save, false));

    // Invalid payload is rejected before touching disk.
    Json bad = Json::object();
    bad.set("chapter", "three");
    auto bw = store.save(bad);
    CHECK(!bw.ok());
    if (!bw.ok()) CHECK(bw.error().code == ErrorCode::ValidationFailed);
    CHECK(store.load(defaults).status == LoadStatus::Loaded);

    // Save slot paths are deterministic.
    SavePaths paths;
    paths.root = dir.file("profile");
    CHECK_EQ(paths.slot_path(0), paths.root + "/saves/slot_0.json");
}

TEST_CASE(BackupRotationSkipsCorruptPrimary) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    SaveStore store(make_settings_codec(), path);

    Settings s1;
    s1.audio.master_volume = 0.2;
    Json p1 = settings_to_json(s1);
    CHECK(store.save(p1).ok());
    Settings s2 = s1;
    s2.audio.master_volume = 0.4;
    Json p2 = settings_to_json(s2);
    CHECK(store.save(p2).ok());

    // Corrupt primary, then save p3: backup must stay p1, not the corrupt bytes.
    CHECK(atomic_write_file(path, "corrupt").ok());
    Settings s3 = s1;
    s3.audio.master_volume = 0.6;
    Json p3 = settings_to_json(s3);
    CHECK(store.save(p3).ok());

    auto bak = read_file(path + ".bak");
    CHECK(bak.ok());
    auto bak_dec = store.codec().decode(bak.bytes);
    CHECK(bak_dec.ok());
    if (bak_dec.ok()) {
        CHECK_EQ(dump_json(bak_dec.value(), false), dump_json(p1, false));
    }
    auto loaded = store.load(Json::object());
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK_EQ(dump_json(loaded.payload, false), dump_json(p3, false));
}

TEST_CASE(EveryProperPrefixRejected) {
    TempDir dir;
    const std::string path = dir.file("settings.json");
    SettingsStore store(path);
    Settings s;
    s.audio.master_volume = 0.37;
    s.input.remaps["shoot"] = "ButtonX";
    s.language.language = "ja-jp";
    CHECK(store.save(s).ok());
    auto raw = read_file(path);
    CHECK(raw.ok());
    if (!raw.ok()) return;
    const std::string& full = raw.bytes;
    CHECK(full.size() > 32);
    SaveCodec codec = make_settings_codec();
    size_t ok_prefixes = 0;
    for (size_t n = 0; n < full.size(); ++n) {
        auto decoded = codec.decode(std::string_view(full).substr(0, n));
        if (decoded.ok()) ++ok_prefixes;
    }
    CHECK_EQ(ok_prefixes, static_cast<size_t>(0));
    auto full_decoded = codec.decode(full);
    CHECK(full_decoded.ok());
}

TEST_CASE(PathsDefaultsAndEnvOverride) {
    SavePaths ps4;
    ps4.root = "/data/drunken-goddess-reflux";
    CHECK_EQ(ps4.settings_path(), std::string("/data/drunken-goddess-reflux/settings.json"));
    CHECK_EQ(ps4.slot_path(0), std::string("/data/drunken-goddess-reflux/saves/slot_0.json"));
    CHECK_EQ(ps4.slot_path(12), std::string("/data/drunken-goddess-reflux/saves/slot_12.json"));
    CHECK_EQ(ps4.slot_path(-1), std::string(""));

    const char* existing = std::getenv("DG_SAVE_DIR");
    const bool had_env = existing != nullptr;
    const std::string old_env = had_env ? existing : "";

    set_env_var("DG_SAVE_DIR", "C:/tmp/dg-save-env/");
    SavePaths overridden = default_save_paths();
    CHECK_EQ(overridden.root, std::string("C:/tmp/dg-save-env"));
    CHECK_EQ(overridden.settings_path(), std::string("C:/tmp/dg-save-env/settings.json"));
    CHECK_EQ(overridden.slot_path(3), std::string("C:/tmp/dg-save-env/saves/slot_3.json"));

    set_env_var("DG_SAVE_DIR", nullptr);
    SavePaths fallback = default_save_paths();
    CHECK(!fallback.root.empty());
#if !defined(__ORBIS__) && !(defined(DG_PLATFORM_PS4) && DG_PLATFORM_PS4)
    CHECK_EQ(fallback.root, std::string("dg-savedata"));
#else
    CHECK_EQ(fallback.root, std::string("/data/drunken-goddess-reflux"));
#endif

    if (had_env) {
        set_env_var("DG_SAVE_DIR", old_env.c_str());
    } else {
        set_env_var("DG_SAVE_DIR", nullptr);
    }
}

// ---------------------------------------------------------------------------
// r04: DGRS envelope, b08-reconciled settings/gameplay schemas and stores
// ---------------------------------------------------------------------------

uint16_t test_u16_at(const std::string& bytes, size_t off) {
    return static_cast<uint16_t>(static_cast<unsigned char>(bytes[off]) |
                                 (static_cast<unsigned char>(bytes[off + 1]) << 8));
}

uint32_t test_u32_at(const std::string& bytes, size_t off) {
    return static_cast<uint32_t>(static_cast<unsigned char>(bytes[off])) |
           (static_cast<uint32_t>(static_cast<unsigned char>(bytes[off + 1])) << 8) |
           (static_cast<uint32_t>(static_cast<unsigned char>(bytes[off + 2])) << 16) |
           (static_cast<uint32_t>(static_cast<unsigned char>(bytes[off + 3])) << 24);
}

void test_put_u16(std::string& out, uint16_t v) {
    out.push_back(static_cast<char>(v & 0xFFu));
    out.push_back(static_cast<char>((v >> 8) & 0xFFu));
}

void test_put_u32(std::string& out, uint32_t v) {
    out.push_back(static_cast<char>(v & 0xFFu));
    out.push_back(static_cast<char>((v >> 8) & 0xFFu));
    out.push_back(static_cast<char>((v >> 16) & 0xFFu));
    out.push_back(static_cast<char>((v >> 24) & 0xFFu));
}

std::string test_dgrs_frame(const std::string& body, uint16_t env_version,
                            uint16_t encoding, uint32_t length_override, bool bad_crc,
                            bool bad_sha, bool raw_crc) {
    std::string out;
    out.append(kDgrsMagic, 4);
    test_put_u16(out, env_version);
    test_put_u16(out, encoding);
    test_put_u32(out, length_override);
    uint32_t crc = raw_crc ? 0u : crc32_ieee(body);
    if (bad_crc) crc ^= 0x1u;
    test_put_u32(out, crc);
    auto sha = sha256_bytes(body);
    if (bad_sha) sha[0] = static_cast<uint8_t>(sha[0] ^ 0x01u);
    out.append(reinterpret_cast<const char*>(sha.data()), sha.size());
    out.append(body);
    return out;
}

TEST_CASE(DgrsEnvelopeVectorsAndRoundTrip) {
    CHECK_EQ(crc32_ieee(""), static_cast<uint32_t>(0u));
    CHECK_EQ(crc32_ieee("123456789"), static_cast<uint32_t>(0xCBF43926u));
    CHECK_EQ(crc32_ieee("The quick brown fox jumps over the lazy dog"),
             static_cast<uint32_t>(0x414FA339u));

    CHECK_EQ(sha256_hex(""),
             std::string("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"));
    CHECK_EQ(sha256_hex("abc"),
             std::string("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"));
    auto sha = sha256_bytes("abc");
    CHECK_EQ(bytes_to_hex(std::string_view(reinterpret_cast<const char*>(sha.data()), sha.size())),
             sha256_hex("abc"));

    Json payload = Json::object();
    payload.set("alpha", 1);
    payload.set("name", std::string("dgrs"));
    auto encoded = encode_dgrs(payload, false);
    CHECK(encoded.ok());
    if (!encoded.ok()) return;
    const std::string& bytes = encoded.value();
    CHECK(bytes.size() > kDgrsHeaderSize);
    CHECK_EQ(bytes.substr(0, 4), std::string("DGRS"));
    CHECK_EQ(test_u16_at(bytes, 4), static_cast<uint16_t>(1));
    CHECK_EQ(test_u16_at(bytes, 6), static_cast<uint16_t>(1));
    const std::string body = bytes.substr(kDgrsHeaderSize);
    CHECK_EQ(test_u32_at(bytes, 8), static_cast<uint32_t>(body.size()));
    CHECK_EQ(test_u32_at(bytes, 12), crc32_ieee(body));
    CHECK_EQ(bytes_to_hex(std::string_view(bytes.data() + 16, 32)), sha256_hex(body));

    auto decoded = decode_dgrs(bytes);
    CHECK(decoded.ok());
    if (decoded.ok()) {
        CHECK_EQ(decoded.value().envelope_version, static_cast<uint16_t>(1));
        CHECK_EQ(decoded.value().payload_encoding, static_cast<uint16_t>(1));
        CHECK_EQ(decoded.value().payload_crc32, crc32_ieee(body));
        CHECK_EQ(decoded.value().payload_sha256_hex, sha256_hex(body));
        CHECK(decoded.value().payload.is_object());
        CHECK(decoded.value().payload.find("alpha") != nullptr);
        CHECK_EQ(decoded.value().payload.find("alpha")->as_int(), static_cast<int64_t>(1));
        CHECK_EQ(decoded.value().payload.find("name")->as_string(), std::string("dgrs"));
    }

    // Non-object payloads are rejected by the encoder.
    auto bad_payload = encode_dgrs(Json::array(), false);
    CHECK(!bad_payload.ok());
    CHECK(bad_payload.error().code == ErrorCode::InvalidEnvelope);
    auto scalar_payload = encode_dgrs(Json(std::string("x")), false);
    CHECK(!scalar_payload.ok());

    // Every proper prefix of a valid file is rejected.
    CHECK(decode_dgrs(bytes.substr(0, kDgrsHeaderSize - 1)).ok() == false);
    for (size_t len = 0; len < bytes.size(); ++len) {
        if (decode_dgrs(bytes.substr(0, len)).ok()) {
            CHECK_MSG(false, "prefix accepted");
            break;
        }
    }
    CHECK(decode_dgrs(bytes + "x").ok() == false);  // trailing byte rejected

    // Header corruption cases.
    {
        std::string b = bytes;
        b[0] = 'X';
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::InvalidEnvelope);
    }
    {
        std::string b = bytes;
        b[4] = static_cast<char>(kDgrsEnvelopeVersion + 1);
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::UnsupportedVersion);
    }
    {
        std::string b = bytes;
        b[6] = 9;
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::InvalidEnvelope);
    }
    {
        std::string b = bytes;
        b[8] = static_cast<char>(b[8] + 1);  // wrong length
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::ParseError);
    }
    {
        std::string b = bytes;
        b[12] = static_cast<char>(b[12] ^ 0x01);  // wrong CRC
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::ChecksumMismatch);
    }
    {
        std::string b = bytes;
        b[16] = static_cast<char>(b[16] ^ 0x01);  // wrong SHA-256
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::ChecksumMismatch);
    }
    {
        std::string b = bytes;
        b[b.size() - 1] = static_cast<char>(b[b.size() - 1] ^ 0x01);  // flipped body byte
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::ChecksumMismatch);
    }

    // Declared oversize payload rejected via header before allocation.
    {
        std::string b = test_dgrs_frame("{}", 1, 1, kDgrsMaxPayloadBytes + 1, false, false,
                                        true);
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::InvalidEnvelope);
    }
    // Valid frame with non-JSON payload body -> ParseError.
    {
        std::string b = test_dgrs_frame("not json", 1, 1, 8, false, false, false);
        auto r = decode_dgrs(b);
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::ParseError);
    }
}

TEST_CASE(DgrsCodecMigrationsAndVersioning) {
    auto failing_validator = [](const Json& payload, std::string& error) {
        const Json* v = payload.find("value");
        if (!v || !v->is_integer()) {
            error = "value must be an integer";
            return false;
        }
        return true;
    };
    DgrsCodec codec("demo", 2, failing_validator);
    CHECK_EQ(codec.name(), std::string("demo"));
    CHECK_EQ(codec.current_version(), 2);
    CHECK(!codec.has_migration(1));
    CHECK(!codec.register_migration(2, [](Json&, std::string&) { return true; }));
    CHECK(!codec.register_migration(0, [](Json&, std::string&) { return true; }));
    CHECK(codec.register_migration(1, [](Json& payload, std::string& error) {
        const Json* old = payload.find("oldValue");
        if (!old || !old->is_integer()) {
            error = "oldValue missing";
            return false;
        }
        payload.set("value", old->as_int() * 2);
        return true;
    }));
    CHECK(codec.has_migration(1));

    Json current = Json::object();
    current.set("value", 7);
    auto enc = codec.encode(current, false);
    CHECK(enc.ok());
    if (enc.ok()) {
        auto raw = decode_dgrs(enc.value());
        CHECK(raw.ok());
        if (raw.ok()) {
            const Json* sv = raw.value().payload.find("schemaVersion");
            CHECK(sv != nullptr && sv->is_integer() && sv->as_int() == 2);
        }
        auto dec = codec.decode(enc.value());
        CHECK(dec.ok());
        if (dec.ok()) CHECK_EQ(dec.value().find("value")->as_int(), static_cast<int64_t>(7));
    }

    // Explicit mismatching schemaVersion rejected on encode.
    Json wrong = Json::object();
    wrong.set("value", 1);
    wrong.set("schemaVersion", 1);
    auto bad = codec.encode(wrong, false);
    CHECK(!bad.ok());
    if (!bad.ok()) CHECK(bad.error().code == ErrorCode::ValidationFailed);

    // Validation failure on encode.
    Json invalid = Json::object();
    invalid.set("value", std::string("not-int"));
    auto inv = codec.encode(invalid, false);
    CHECK(!inv.ok());
    if (!inv.ok()) CHECK(inv.error().code == ErrorCode::ValidationFailed);

    // v1 payload migrates to v2 via decode.
    Json legacy = Json::object();
    legacy.set("schemaVersion", 1);
    legacy.set("oldValue", 21);
    auto legacy_bytes = encode_dgrs(legacy, false);
    CHECK(legacy_bytes.ok());
    if (legacy_bytes.ok()) {
        auto dec = codec.decode(legacy_bytes.value());
        CHECK(dec.ok());
        if (dec.ok()) {
            CHECK_EQ(dec.value().find("value")->as_int(), static_cast<int64_t>(42));
            CHECK_EQ(dec.value().find("schemaVersion")->as_int(), static_cast<int64_t>(2));
        }
    }

    // Newer payload schemaVersion -> UnsupportedVersion.
    Json newer = Json::object();
    newer.set("schemaVersion", 3);
    newer.set("value", 1);
    auto newer_bytes = encode_dgrs(newer, false);
    CHECK(newer_bytes.ok());
    if (newer_bytes.ok()) {
        auto dec = codec.decode(newer_bytes.value());
        CHECK(!dec.ok());
        if (!dec.ok()) CHECK(dec.error().code == ErrorCode::UnsupportedVersion);
    }

    // Missing schemaVersion -> InvalidEnvelope.
    Json no_version = Json::object();
    no_version.set("value", 1);
    auto no_version_bytes = encode_dgrs(no_version, false);
    CHECK(no_version_bytes.ok());
    if (no_version_bytes.ok()) {
        auto dec = codec.decode(no_version_bytes.value());
        CHECK(!dec.ok());
        if (!dec.ok()) CHECK(dec.error().code == ErrorCode::InvalidEnvelope);
    }

    // Missing migration -> MigrationMissing; failing migration -> MigrationFailed.
    DgrsCodec v3("demo3", 3, failing_validator);
    CHECK(v3.register_migration(2, [](Json&, std::string&) { return true; }));
    auto missing = v3.decode(legacy_bytes.ok() ? legacy_bytes.value() : std::string());
    CHECK(!missing.ok());
    if (!missing.ok()) CHECK(missing.error().code == ErrorCode::MigrationMissing);

    DgrsCodec bad_mig("demo_bad", 2, failing_validator);
    CHECK(bad_mig.register_migration(1, [](Json&, std::string& error) {
        error = "boom";
        return false;
    }));
    if (legacy_bytes.ok()) {
        auto r = bad_mig.decode(legacy_bytes.value());
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::MigrationFailed);
    }
}

TEST_CASE(DgrsStoreRoundTripBackupRecoveryAndNewerUntouched) {
    TempDir dir;
    const std::string path = dir.file("save/profile.sav");
    DgrsCodec codec("demo", 1, [](const Json& payload, std::string& error) {
        const Json* v = payload.find("level");
        if (!v || !v->is_integer() || v->as_int() < 0) {
            error = "level must be a non-negative integer";
            return false;
        }
        return true;
    });
    DgrsStore store(codec, path);
    CHECK_EQ(store.primary_path(), path);
    CHECK_EQ(store.backup_path(), path + ".bak");
    CHECK_EQ(store.quarantine_path(), path + ".corrupt");

    Json defaults = Json::object();
    defaults.set("level", 0);

    auto missing = store.load(defaults);
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.used_defaults);
    CHECK_EQ(missing.payload.find("level")->as_int(), static_cast<int64_t>(0));

    Json one = Json::object();
    one.set("level", 1);
    CHECK(store.save(one).ok());
    auto raw_one = read_file(path);
    CHECK(raw_one.ok());
    if (raw_one.ok()) CHECK(raw_one.bytes.compare(0, 4, "DGRS") == 0);

    Json two = Json::object();
    two.set("level", 2);
    CHECK(store.save(two).ok());
    auto bak = read_file(path + ".bak");
    CHECK(bak.ok());
    if (bak.ok() && raw_one.ok()) CHECK_EQ(bak.bytes, raw_one.bytes);

    auto loaded = store.load(defaults);
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(!loaded.used_defaults);
    CHECK_EQ(loaded.payload.find("level")->as_int(), static_cast<int64_t>(2));

    // Invalid payload rejected without touching files.
    Json invalid = Json::object();
    invalid.set("level", -5);
    auto bad_save = store.save(invalid);
    CHECK(!bad_save.ok());
    if (!bad_save.ok()) CHECK(bad_save.error().code == ErrorCode::ValidationFailed);
    auto still = store.load(defaults);
    CHECK_EQ(still.payload.find("level")->as_int(), static_cast<int64_t>(2));

    // Corrupt primary -> recovered from backup (level 1) and primary rewritten.
    CHECK(atomic_write_file(path, std::string("garbage-not-dgrs")).ok());
    auto recovered = store.load(defaults);
    CHECK(recovered.status == LoadStatus::RecoveredFromBackup);
    CHECK(!recovered.used_defaults);
    CHECK_EQ(recovered.payload.find("level")->as_int(), static_cast<int64_t>(1));
    CHECK(path_exists(path + ".corrupt"));
    CHECK(path_exists(path));
    auto rewritten = read_file(path);
    CHECK(rewritten.ok());
    if (rewritten.ok()) CHECK(rewritten.bytes.compare(0, 4, "DGRS") == 0);

    // Corrupt primary + corrupt backup -> quarantined, defaults returned.
    CHECK(atomic_write_file(path, std::string("bad-primary")).ok());
    CHECK(atomic_write_file(path + ".bak", std::string("bad-backup")).ok());
    auto double_corrupt = store.load(defaults);
    CHECK(double_corrupt.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(double_corrupt.used_defaults);
    CHECK_EQ(double_corrupt.payload.find("level")->as_int(), static_cast<int64_t>(0));
    CHECK(path_exists(path + ".bak.corrupt"));
    CHECK(!path_exists(path + ".bak"));

    // Newer schema version -> file left byte-identical and untouched.
    CHECK(remove_file(path + ".corrupt").ok());
    CHECK(remove_file(path + ".bak.corrupt").ok());
    Json newer = Json::object();
    newer.set("schemaVersion", 99);
    newer.set("level", 5);
    auto newer_bytes = encode_dgrs(newer, false);
    CHECK(newer_bytes.ok());
    if (!newer_bytes.ok()) return;
    CHECK(atomic_write_file(path, newer_bytes.value()).ok());
    auto nudged = store.load(defaults);
    CHECK(nudged.status == LoadStatus::UnsupportedNewerVersion);
    CHECK(nudged.error == ErrorCode::UnsupportedVersion);
    CHECK(nudged.used_defaults);
    CHECK(!path_exists(path + ".corrupt"));
    auto intact = read_file(path);
    CHECK(intact.ok());
    if (intact.ok()) CHECK_EQ(intact.bytes, newer_bytes.value());

    // Backup disabled: missing primary and corrupt primary both return defaults.
    CHECK(remove_file(path).ok());
    StoreOptions no_backup;
    no_backup.enable_backup = false;
    DgrsStore plain(codec, path, no_backup);
    auto plain_missing = plain.load(defaults);
    CHECK(plain_missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(plain_missing.used_defaults);
    CHECK(atomic_write_file(path, std::string("corrupt")).ok());
    auto plain_corrupt = plain.load(defaults);
    CHECK(plain_corrupt.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(plain_corrupt.used_defaults);
    CHECK(path_exists(path + ".corrupt"));

    // Primary missing, valid backup -> recovered and primary rewritten.
    Json three = Json::object();
    three.set("level", 3);
    CHECK(store.save(three).ok());
    CHECK(store.save(three).ok());  // second save rotates valid primary into .bak
    CHECK(remove_file(path).ok());
    auto from_bak = store.load(defaults);
    CHECK(from_bak.status == LoadStatus::RecoveredFromBackup);
    CHECK_EQ(from_bak.payload.find("level")->as_int(), static_cast<int64_t>(3));
    CHECK(path_exists(path));
}

TEST_CASE(GameUserSettingsDefaultsAndValidation) {
    const GameUserSettings defaults = default_game_user_settings();
    CHECK_EQ(defaults.text_speed_type, std::string("Normal"));
    CHECK_EQ(defaults.sound_volume_master, 100);
    CHECK_EQ(defaults.sound_volume_bgm, 100);
    CHECK_EQ(defaults.sound_volume_se, 100);
    CHECK_EQ(defaults.sound_volume_voice, 100);
    CHECK_EQ(defaults.language, std::string("en"));
    CHECK_EQ(defaults.borderless_render_resolution, std::string("1080p"));

    const auto& cultures = supported_culture_names();
    CHECK_EQ(cultures.size(), static_cast<size_t>(15));
    CHECK_EQ(canonical_culture_name("pt-br"), std::string("pt-BR"));
    CHECK_EQ(canonical_culture_name("ZH-HANS"), std::string("zh-Hans"));
    CHECK_EQ(canonical_culture_name("es-419"), std::string("es-419"));
    CHECK_EQ(canonical_culture_name("xx"), std::string(""));
    CHECK(is_supported_culture_name("zh-Hant"));
    CHECK(!is_supported_culture_name("zh-hant"));
    CHECK_EQ(screen_resolution_names().size(), static_cast<size_t>(7));

    Json json = game_user_settings_to_json(defaults);
    CHECK(json.is_object());
    for (const char* key : {"textSpeedType", "soundVolumeMaster", "soundVolumeBGM",
                            "soundVolumeSE", "soundVolumeVoice", "lookSensitivityMouse",
                            "lookSensitivityGamepad", "bSpecialScreenEffect",
                            "searchFieldOfView", "searchMoveSpeedPercent", "bInvertLookYMouse",
                            "bInvertLookYGamepad", "moveKeyPreset",
                            "borderlessRenderResolution", "dialogueTextSpeedScale",
                            "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
                            "bMoveKeyPresetInitialized", "keyMappings", "keySwaps",
                            "autoSelectLayoutKeys", "frameRateIndex", "windowModeIndex",
                            "qualityIndex", "resolutionSizeX", "resolutionSizeY",
                            "lastUserConfirmedResolutionSizeX", "lastUserConfirmedResolutionSizeY",
                            "preferredFullscreenMode", "frameRateLimit", "bUseVSync",
                            "audioQualityLevel", "bUseDynamicResolution",
                            "lastCPUBenchmarkResult", "lastGPUBenchmarkResult", "language"}) {
        CHECK_MSG(json.find(key) != nullptr, key);
    }

    auto back = game_user_settings_from_json(json);
    CHECK(back.ok());
    if (back.ok()) CHECK(back.value() == defaults);

    // Missing fields default, unknown fields ignored.
    auto empty = game_user_settings_from_json(Json::object());
    CHECK(empty.ok());
    if (empty.ok()) CHECK(empty.value() == defaults);
    Json unknown = Json::object();
    unknown.set("someFutureField", 123);
    unknown.set("language", "fr");
    auto unknown_res = game_user_settings_from_json(unknown);
    CHECK(unknown_res.ok());
    if (unknown_res.ok()) CHECK_EQ(unknown_res.value().language, std::string("fr"));

    // Sanitization clamps and normalizes.
    GameUserSettings wild = defaults;
    wild.sound_volume_master = 250;
    wild.sound_volume_bgm = -10;
    wild.look_sensitivity_mouse = 99.0;
    wild.look_sensitivity_gamepad = 0.0;
    wild.search_field_of_view = 500.0;
    wild.search_move_speed_percent = 1.0;
    wild.dialogue_text_speed_scale = std::numeric_limits<double>::quiet_NaN();
    wild.quality_index = 7;
    wild.frame_rate_index = -3;
    wild.preferred_fullscreen_mode = 9;
    wild.text_speed_type = "Bogus";
    wild.borderless_render_resolution = "8K";
    wild.language = "pt-br";
    wild.key_mappings.push_back(KeyMapping{"W", "Up", "Up"});
    wild.key_mappings.push_back(
        KeyMapping{std::string("bad\nkey"), std::string("bad\x7f"), ""});
    wild.key_swaps.push_back(KeySwap{"A", "B"});
    sanitize_game_user_settings(wild);
    CHECK_EQ(wild.sound_volume_master, 100);
    CHECK_EQ(wild.sound_volume_bgm, 0);
    CHECK_EQ(wild.look_sensitivity_mouse, 5.0);
    CHECK_EQ(wild.look_sensitivity_gamepad, 0.1);
    CHECK_EQ(wild.search_field_of_view, 120.0);
    CHECK_EQ(wild.search_move_speed_percent, 10.0);
    CHECK_EQ(wild.dialogue_text_speed_scale, 1.0);
    CHECK_EQ(wild.quality_index, 3);
    CHECK_EQ(wild.frame_rate_index, 0);
    CHECK_EQ(wild.preferred_fullscreen_mode, 2);
    CHECK_EQ(wild.text_speed_type, std::string("Normal"));
    CHECK_EQ(wild.borderless_render_resolution, std::string("1080p"));
    CHECK_EQ(wild.language, std::string("pt-BR"));
    CHECK_EQ(wild.key_mappings.size(), static_cast<size_t>(1));
    if (!wild.key_mappings.empty()) {
        CHECK_EQ(wild.key_mappings[0].from_key, std::string("W"));
    }
    CHECK_EQ(wild.key_swaps.size(), static_cast<size_t>(1));

    // Strict JSON type errors.
    auto check_type_error = [&](const char* key, Json bad_value) {
        Json bad = game_user_settings_to_json(defaults);
        bad.set(key, std::move(bad_value));
        std::string error;
        CHECK_MSG(!validate_game_user_settings_payload(bad, error), key);
        auto parsed = game_user_settings_from_json(bad);
        CHECK_MSG(!parsed.ok(), key);
        if (!parsed.ok()) CHECK_MSG(parsed.error().code == ErrorCode::ValidationFailed, key);
    };
    check_type_error("soundVolumeMaster", Json(std::string("loud")));
    check_type_error("lookSensitivityMouse", Json(true));
    check_type_error("bUseVSync", Json(1));
    check_type_error("language", Json(5));
    check_type_error("textSpeedType", Json(1));
    check_type_error("keyMappings", Json::object());
    check_type_error("keySwaps", Json(3));

    // Key array cap enforced by validator.
    Json too_many = game_user_settings_to_json(defaults);
    Json arr = Json::array();
    for (size_t i = 0; i <= kMaxKeyMappingEntries; ++i) {
        Json item = Json::object();
        item.set("keyA", std::string("A"));
        item.set("keyB", std::string("B"));
        arr.push(std::move(item));
    }
    too_many.set("keySwaps", std::move(arr));
    std::string cap_error;
    CHECK(!validate_game_user_settings_payload(too_many, cap_error));
    CHECK(cap_error.find("maximum") != std::string::npos);
}

TEST_CASE(GameUserSettingsLegacyMigration) {
    Settings legacy = default_settings();
    legacy.audio.master_volume = 0.4;
    legacy.audio.bgm_volume = 0.25;
    legacy.audio.se_volume = 0.8;
    legacy.audio.voice_volume = 0.9;
    legacy.input.mouse_sensitivity = 2.5;
    legacy.input.gamepad_sensitivity = 0.5;
    legacy.input.invert_y = true;
    legacy.language.language = "pt-br";
    legacy.language.text_speed = 0.5;
    legacy.display.width = 1280;
    legacy.display.height = 720;
    legacy.display.fullscreen = false;
    legacy.display.vsync = false;

    GameUserSettings migrated = game_user_settings_from_legacy_v1(legacy);
    CHECK_EQ(migrated.sound_volume_master, 40);
    CHECK_EQ(migrated.sound_volume_bgm, 25);
    CHECK_EQ(migrated.sound_volume_se, 80);
    CHECK_EQ(migrated.sound_volume_voice, 90);
    CHECK_EQ(migrated.text_speed_type, std::string("Slow"));
    CHECK_EQ(migrated.dialogue_text_speed_scale, 0.5);
    CHECK_EQ(migrated.look_sensitivity_mouse, 2.5);
    CHECK_EQ(migrated.look_sensitivity_gamepad, 0.5);
    CHECK(migrated.invert_look_y_mouse);
    CHECK(migrated.invert_look_y_gamepad);
    CHECK_EQ(migrated.language, std::string("pt-BR"));
    CHECK_EQ(migrated.resolution_size_x, 1280);
    CHECK_EQ(migrated.resolution_size_y, 720);
    CHECK_EQ(migrated.last_user_confirmed_resolution_size_x, 1280);
    CHECK_EQ(migrated.last_user_confirmed_resolution_size_y, 720);
    CHECK_EQ(migrated.preferred_fullscreen_mode, 2);
    CHECK(!migrated.use_vsync);

    // Threshold boundaries are clean-room guesses documented as such.
    auto speed_type = [](double scale) {
        Settings s = default_settings();
        s.language.text_speed = scale;
        return game_user_settings_from_legacy_v1(s).text_speed_type;
    };
    CHECK_EQ(speed_type(0.5), std::string("Slow"));
    CHECK_EQ(speed_type(0.75), std::string("Normal"));
    CHECK_EQ(speed_type(1.0), std::string("Normal"));
    CHECK_EQ(speed_type(1.25), std::string("Normal"));
    CHECK_EQ(speed_type(1.5), std::string("Fast"));
    CHECK_EQ(speed_type(1.75), std::string("Fast"));
    CHECK_EQ(speed_type(2.0), std::string("Maximum"));

    // JSON payload migration hook (v1 d09 payload -> v2 GameUserSettings).
    Json v1 = settings_to_json(legacy);
    v1.set("schemaVersion", 1);
    auto wrapped = encode_dgrs(v1, false);
    CHECK(wrapped.ok());
    if (wrapped.ok()) {
        auto codec = make_game_user_settings_codec();
        CHECK_EQ(codec.name(), std::string("settings"));
        CHECK_EQ(codec.current_version(), 2);
        CHECK(codec.has_migration(1));
        auto decoded = codec.decode(wrapped.value());
        CHECK(decoded.ok());
        if (decoded.ok()) {
            CHECK_EQ(decoded.value().find("schemaVersion")->as_int(), static_cast<int64_t>(2));
            CHECK(decoded.value().find("master_volume") == nullptr);
            auto parsed = game_user_settings_from_json(decoded.value());
            CHECK(parsed.ok());
            if (parsed.ok()) {
                CHECK_EQ(parsed.value().sound_volume_master, 40);
                CHECK_EQ(parsed.value().language, std::string("pt-BR"));
                CHECK_EQ(parsed.value().text_speed_type, std::string("Slow"));
            }
        }
    }

    // Invalid v1 payload fails migration with MigrationFailed.
    Json broken_v1 = Json::object();
    broken_v1.set("schemaVersion", 1);
    broken_v1.set("audio", std::string("nope"));
    auto broken_bytes = encode_dgrs(broken_v1, false);
    CHECK(broken_bytes.ok());
    if (broken_bytes.ok()) {
        auto codec = make_game_user_settings_codec();
        auto r = codec.decode(broken_bytes.value());
        CHECK(!r.ok());
        if (!r.ok()) CHECK(r.error().code == ErrorCode::MigrationFailed);
    }
}

TEST_CASE(GameUserSettingsStoreLegacyImportAndMigration) {
    TempDir dir;

    // 1) Legacy d09 FNV JSON envelope at the settings path is imported,
    //    migrated, rotated to .bak and rewritten as DGRS v2.
    const std::string legacy_path = dir.file("config/settings.sav");
    Settings legacy = default_settings();
    legacy.audio.master_volume = 0.4;
    legacy.language.text_speed = 1.5;
    legacy.language.language = "ja";
    auto legacy_env =
        encode_envelope(Envelope{"settings", 1, settings_to_json(legacy)}, true);
    CHECK(legacy_env.ok());
    if (!legacy_env.ok()) return;
    CHECK(atomic_write_file(legacy_path, legacy_env.value()).ok());

    GameUserSettingsStore store(legacy_path);
    auto imported = store.load();
    CHECK(imported.status == LoadStatus::Loaded);
    CHECK(imported.error == ErrorCode::Ok);
    CHECK(!imported.used_defaults);
    CHECK_EQ(imported.settings.sound_volume_master, 40);
    CHECK_EQ(imported.settings.text_speed_type, std::string("Fast"));
    CHECK_EQ(imported.settings.language, std::string("ja"));
    CHECK(imported.detail.find("migrated legacy d09 settings envelope v1") !=
          std::string::npos);
    CHECK(imported.detail.find(".bak") != std::string::npos);

    auto rewritten = read_file(legacy_path);
    CHECK(rewritten.ok());
    if (rewritten.ok()) CHECK(rewritten.bytes.compare(0, 4, "DGRS") == 0);
    auto backup = read_file(legacy_path + ".bak");
    CHECK(backup.ok());
    if (backup.ok()) CHECK_EQ(backup.bytes, legacy_env.value());
    CHECK(!path_exists(legacy_path + ".corrupt"));

    // Subsequent load is a plain DGRS load with identical values.
    auto reloaded = store.load();
    CHECK(reloaded.status == LoadStatus::Loaded);
    CHECK(reloaded.settings == imported.settings);
    CHECK(reloaded.detail.find("migrated legacy") == std::string::npos);

    // 2) Legacy envelope version newer than v2 -> unsupported, untouched.
    const std::string newer_path = dir.file("config/settings_newer.sav");
    auto newer_env =
        encode_envelope(Envelope{"settings", 3, settings_to_json(legacy)}, true);
    CHECK(newer_env.ok());
    if (newer_env.ok()) {
        CHECK(atomic_write_file(newer_path, newer_env.value()).ok());
        GameUserSettingsStore newer_store(newer_path);
        auto out = newer_store.load();
        CHECK(out.status == LoadStatus::UnsupportedNewerVersion);
        CHECK(out.error == ErrorCode::UnsupportedVersion);
        CHECK(out.used_defaults);
        CHECK(out.settings == default_game_user_settings());
        auto intact = read_file(newer_path);
        CHECK(intact.ok());
        if (intact.ok()) CHECK_EQ(intact.bytes, newer_env.value());
        CHECK(!path_exists(newer_path + ".corrupt"));
    }

    // 3) Invalid legacy envelope payload falls through to DGRS corruption
    //    handling: primary quarantined, defaults returned.
    const std::string broken_path = dir.file("config/settings_broken.sav");
    Json broken_payload = Json::object();
    broken_payload.set("audio", std::string("bad"));
    auto broken_env = encode_envelope(Envelope{"settings", 1, broken_payload}, true);
    CHECK(broken_env.ok());
    if (broken_env.ok()) {
        CHECK(atomic_write_file(broken_path, broken_env.value()).ok());
        GameUserSettingsStore broken_store(broken_path);
        auto out = broken_store.load();
        CHECK(out.status == LoadStatus::DefaultsAfterCorruption);
        CHECK(out.used_defaults);
        CHECK(out.settings == default_game_user_settings());
        CHECK(path_exists(broken_path + ".corrupt"));
        CHECK(!path_exists(broken_path));
    }

    // 4) DGRS-framed v1 legacy payload migrates in memory via the codec.
    const std::string dgrs_v1_path = dir.file("config/settings_dgrs_v1.sav");
    Json dgrs_v1 = settings_to_json(legacy);
    dgrs_v1.set("schemaVersion", 1);
    auto dgrs_v1_bytes = encode_dgrs(dgrs_v1, false);
    CHECK(dgrs_v1_bytes.ok());
    if (dgrs_v1_bytes.ok()) {
        CHECK(atomic_write_file(dgrs_v1_path, dgrs_v1_bytes.value()).ok());
        GameUserSettingsStore v1_store(dgrs_v1_path);
        auto out = v1_store.load();
        CHECK(out.status == LoadStatus::Loaded);
        CHECK(!out.used_defaults);
        CHECK_EQ(out.settings.sound_volume_master, 40);
        CHECK_EQ(out.settings.language, std::string("ja"));
    }

    // 5) DGRS-framed newer schema -> UnsupportedNewerVersion, untouched.
    const std::string dgrs_newer_path = dir.file("config/settings_dgrs_newer.sav");
    Json dgrs_newer = game_user_settings_to_json(default_game_user_settings());
    dgrs_newer.set("schemaVersion", 3);
    auto dgrs_newer_bytes = encode_dgrs(dgrs_newer, false);
    CHECK(dgrs_newer_bytes.ok());
    if (dgrs_newer_bytes.ok()) {
        CHECK(atomic_write_file(dgrs_newer_path, dgrs_newer_bytes.value()).ok());
        GameUserSettingsStore newer_store(dgrs_newer_path);
        auto out = newer_store.load();
        CHECK(out.status == LoadStatus::UnsupportedNewerVersion);
        CHECK(out.used_defaults);
        auto intact = read_file(dgrs_newer_path);
        CHECK(intact.ok());
        if (intact.ok()) CHECK_EQ(intact.bytes, dgrs_newer_bytes.value());
    }

    // 6) DGRS corrupt primary + valid backup -> recovered from backup.
    const std::string rec_path = dir.file("config/settings_recover.sav");
    GameUserSettingsStore rec_store(rec_path);
    GameUserSettings custom = default_game_user_settings();
    custom.sound_volume_bgm = 30;
    custom.language = "de";
    CHECK(rec_store.save(custom).ok());
    CHECK(rec_store.save(custom).ok());
    CHECK(atomic_write_file(rec_path, std::string("corrupt!")).ok());
    auto rec = rec_store.load();
    CHECK(rec.status == LoadStatus::RecoveredFromBackup);
    CHECK(!rec.used_defaults);
    CHECK_EQ(rec.settings.sound_volume_bgm, 30);
    CHECK_EQ(rec.settings.language, std::string("de"));
    CHECK(path_exists(rec_path + ".corrupt"));

    // 7) Save sanitizes input and missing file loads defaults.
    const std::string sanitize_path = dir.file("config/settings_sanitize.sav");
    GameUserSettingsStore sanitize_store(sanitize_path);
    auto missing = sanitize_store.load();
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.used_defaults);
    CHECK(missing.settings == default_game_user_settings());
    GameUserSettings loud = default_game_user_settings();
    loud.sound_volume_master = 999;
    loud.language = "pt-br";
    CHECK(sanitize_store.save(loud).ok());
    auto sanitized = sanitize_store.load();
    CHECK(sanitized.status == LoadStatus::Loaded);
    CHECK_EQ(sanitized.settings.sound_volume_master, 100);
    CHECK_EQ(sanitized.settings.language, std::string("pt-BR"));
}

TEST_CASE(ProfileSaveRoundTripAndValidation) {
    ProfileSave profile = default_profile_save();
    CHECK(profile == default_profile_save());
    profile.last_saved_time = "2026-12-29T12:00:00Z";
    profile.clear_round_index = 3;
    profile.unlocked_drink_ids = {"drink_a", "drink_b"};
    profile.current_skill_item_ids = {"skill_1"};
    profile.achieved_ending_ids = {"ending_true"};
    profile.ending_ids_reached_this_run = {"ending_a"};
    profile.acquired_tip_ids = {"tip_1"};
    profile.read_tip_ids = {"tip_1"};
    profile.seen_painting_ids = {"paint_2"};
    profile.owned_key_item_ids = {"key_main"};
    profile.ever_acquired_key_item_ids = {"key_main", "key_old"};
    profile.pending_next_round_soul_ids = {"soul_9"};
    profile.recent_acquired_soul_ids = {"soul_1"};
    profile.acquired_soul_counts = {{"soul_1", 2}, {"soul_2", 1}};
    profile.each_round_win_counts = {{"round_1", 4}};
    profile.search.in_progress = true;
    profile.search.win = true;
    profile.search.player_alcohol = 12.5;
    profile.search.fam_alcohol = 3.0;
    profile.search.remaining_search_count = 2;
    profile.search.max_search_count = 5;
    profile.search.lock_drink = "drink_a";
    profile.search.reset_glass_location = true;
    profile.search.soul_assignments.push_back(SoulAssignment{"spot_3", "soul_7"});
    profile.search.rabbit_spot_name = "spot_4";
    profile.search.rabbit_found = true;
    profile.search.rabbit_assignments.push_back(RabbitAssignment{"spot_5", "memo_2", true});
    profile.search.fam_room_documents_read = true;
    profile.search.bar_drink_used = true;
    profile.has_seen_fam_rule_suggest = true;
    profile.has_seen_drink_deck_help = true;
    profile.has_seen_first_play_help = true;
    profile.has_seen_level_help = true;
    profile.has_seen_fam_trick_help = true;
    profile.has_acquired_rabbit_memo = true;
    profile.has_pressed_challenge_button = true;
    profile.one_night_count = 2;
    profile.coins = 150;
    profile.player_level = 4;
    profile.total_xp = 980;
    profile.run_alcohol_consumed = 42.5;
    profile.game_level = 3;
    profile.level_win_count = 5;
    profile.skill_item_ranks = {{"101", 2}, {"205", 1}};
    profile.seen_skill_ranks = {{"101", 1}};
    profile.has_won_against_fam = true;
    profile.bar_drink_bonus_pending = true;
    profile.fam_room_morning_talk_pending = true;
    profile.fam_in_room = true;

    Json json = profile_to_json(profile);
    for (const char* key : {"lastSavedTime", "clearRoundIndex", "unlockedDrinkIDs",
                            "currentSkillItemIDs", "achievedEndingIDs",
                            "endingIDsReachedThisRun", "acquiredTipIDs", "readTipIDs",
                            "seenPaintingIDs", "ownedKeyItemIDs", "everAcquiredKeyItemIDs",
                            "pendingNextRoundSoulIDs", "recentAcquiredSoulIDs",
                            "acquiredSoulCounts", "eachRoundWinCounts", "search",
                            "bHasSeenFamRuleSuggest", "bHasSeenDrinkDeckHelp",
                            "bHasSeenFirstPlayHelp", "bHasSeenLevelHelp",
                            "bHasSeenFamTrickHelp", "bHasAcquiredRabbitMemo",
                            "bHasPressedChallengeButton", "oneNightCount", "coins",
                            "playerLevel", "totalXP", "runAlcoholConsumed", "gameLevel",
                            "levelWinCount", "skillItemRanks", "seenSkillRanks",
                            "bHasWonAgainstFam", "bBarDrinkBonusPending",
                            "bFamRoomMorningTalkPending", "bFamInRoom"}) {
        CHECK_MSG(json.find(key) != nullptr, key);
    }
    const Json* ranks_json = json.find("skillItemRanks");
    CHECK(ranks_json != nullptr && ranks_json->is_object());
    if (ranks_json) {
        const Json* r101 = ranks_json->find("101");
        CHECK(r101 != nullptr && r101->is_integer() && r101->as_int() == 2);
    }
    const Json* search = json.find("search");
    CHECK(search != nullptr && search->is_object());
    if (search) {
        for (const char* key : {"bInProgress", "bWin", "playerAlcohol", "famAlcohol",
                                "remainingSearchCount", "maxSearchCount", "lockDrink",
                                "bResetGlassLocation", "soulAssignments", "rabbitSpotName",
                                "bRabbitFound", "rabbitAssignments", "bFamRoomDocumentsRead",
                                "bBarDrinkUsed"}) {
            CHECK_MSG(search->find(key) != nullptr, key);
        }
    }
    auto parsed = profile_from_json(json);
    CHECK(parsed.ok());
    if (parsed.ok()) CHECK(parsed.value() == profile);

    // JSON integer ID tokens normalize to decimal strings.
    Json int_ids = Json::object();
    int_ids.set("unlockedDrinkIDs", Json::array({Json(static_cast<int64_t>(7)), Json(static_cast<int64_t>(-2))}));
    auto int_parsed = profile_from_json(int_ids);
    CHECK(int_parsed.ok());
    if (int_parsed.ok()) {
        CHECK_EQ(int_parsed.value().unlocked_drink_ids.size(), static_cast<size_t>(2));
        if (int_parsed.value().unlocked_drink_ids.size() == 2) {
            CHECK_EQ(int_parsed.value().unlocked_drink_ids[0], std::string("7"));
            CHECK_EQ(int_parsed.value().unlocked_drink_ids[1], std::string("-2"));
        }
    }

    // Unknown fields ignored, missing fields default.
    Json sparse = Json::object();
    sparse.set("futureField", "ignored");
    auto sparse_parsed = profile_from_json(sparse);
    CHECK(sparse_parsed.ok());
    if (sparse_parsed.ok()) CHECK(sparse_parsed.value() == default_profile_save());

    // Validation errors.
    auto check_invalid = [](const Json& payload, bool expect_parse_error) {
        std::string error;
        bool valid = validate_profile_payload(payload, error);
        CHECK_MSG(!valid, error);
        auto parsed = profile_from_json(payload);
        if (expect_parse_error) {
            CHECK(!parsed.ok());
            if (!parsed.ok()) {
                CHECK(parsed.error().code == ErrorCode::ValidationFailed);
            }
        } else {
            // Shape-valid but out-of-range/content-invalid values are rejected
            // by the on-disk validator and clamped/cleaned by from_json.
            CHECK_MSG(parsed.ok(), error);
        }
    };
    {
        Json p = Json::object();
        p.set("coins", std::string("many"));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        p.set("coins", -1);
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("playerLevel", static_cast<int64_t>(kMaxGameplayCounter) + 1);
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("runAlcoholConsumed", -0.5);
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("lastSavedTime", std::string(1, '\n'));
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("unlockedDrinkIDs", Json(std::string("not-array")));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        p.set("gameLevel", -1);
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("levelWinCount", std::string("5"));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json ranks = Json::object();
        ranks.set("101", std::string("two"));
        p.set("skillItemRanks", std::move(ranks));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        p.set("seenSkillRanks", Json::array({Json(static_cast<int64_t>(1))}));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json ranks = Json::object();
        ranks.set("101", -2);
        p.set("skillItemRanks", std::move(ranks));
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("bHasWonAgainstFam", std::string("true"));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        p.set("bFamInRoom", 1);
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json arr = Json::array();
        for (size_t i = 0; i <= kMaxIdEntries; ++i) arr.push(Json(std::string("id")));
        p.set("unlockedDrinkIDs", std::move(arr));
        std::string error;
        CHECK(!validate_profile_payload(p, error));
        CHECK(error.find("maximum") != std::string::npos);
    }
    {
        Json p = Json::object();
        p.set("unlockedDrinkIDs", Json::array({Json(std::string(kMaxIdLength + 1, 'x'))}));
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        Json counts = Json::object();
        counts.set("soul_1", -3);
        p.set("acquiredSoulCounts", std::move(counts));
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        Json s = Json::object();
        s.set("bInProgress", std::string("yes"));
        p.set("search", std::move(s));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json s = Json::object();
        Json arr = Json::array();
        for (size_t i = 0; i <= kMaxAssignments; ++i) {
            Json item = Json::object();
            item.set("spotID", std::string("s"));
            item.set("soulID", std::string("x"));
            arr.push(std::move(item));
        }
        s.set("soulAssignments", std::move(arr));
        p.set("search", std::move(s));
        std::string error;
        CHECK(!validate_profile_payload(p, error));
        CHECK(error.find("maximum") != std::string::npos);
    }

    // Sanitization clamps, dedupes, drops invalid entries and caps lists.
    ProfileSave wild = profile;
    wild.coins = -50;
    wild.player_level = kMaxGameplayCounter + 50;
    wild.total_xp = kMaxGameplayCounter + 100;
    wild.run_alcohol_consumed = std::numeric_limits<double>::infinity();
    wild.unlocked_drink_ids = {"ok", "ok", "", "bad\nid", std::string(kMaxIdLength + 1, 'a')};
    wild.acquired_soul_counts = {{"soul_1", -4}, {"", 2}, {"soul_2", 7}};
    wild.game_level = -2;
    wild.level_win_count = kMaxGameplayCounter + 10;
    wild.skill_item_ranks = {{"101", -3}, {"", 2}, {"205", 7}};
    wild.seen_skill_ranks = {{"101", kMaxGameplayCounter + 5}};
    wild.search.player_alcohol = -2.0;
    wild.search.max_search_count = -9;
    wild.search.soul_assignments = {SoulAssignment{"spot_1", "soul_1"},
                                    SoulAssignment{"", "soul_2"},
                                    SoulAssignment{"spot_2", ""}};
    wild.search.rabbit_assignments = {RabbitAssignment{"spot", "memo", true},
                                      RabbitAssignment{"", "memo", false}};
    wild.search.rabbit_spot_name = "bad\tname";
    sanitize_profile_save(wild);
    CHECK_EQ(wild.coins, 0);
    CHECK_EQ(wild.player_level, kMaxGameplayCounter);
    CHECK_EQ(wild.total_xp, kMaxGameplayCounter);
    CHECK_EQ(wild.run_alcohol_consumed, 0.0);
    CHECK_EQ(wild.unlocked_drink_ids.size(), static_cast<size_t>(1));
    if (!wild.unlocked_drink_ids.empty()) {
        CHECK_EQ(wild.unlocked_drink_ids[0], std::string("ok"));
    }
    CHECK_EQ(wild.acquired_soul_counts.size(), static_cast<size_t>(2));
    CHECK_EQ(wild.acquired_soul_counts["soul_1"], 0);
    CHECK_EQ(wild.acquired_soul_counts["soul_2"], 7);
    CHECK_EQ(wild.game_level, 0);
    CHECK_EQ(wild.level_win_count, kMaxGameplayCounter);
    CHECK_EQ(wild.skill_item_ranks.size(), static_cast<size_t>(2));
    CHECK_EQ(wild.skill_item_ranks["101"], 0);
    CHECK_EQ(wild.skill_item_ranks["205"], 7);
    CHECK_EQ(wild.seen_skill_ranks.size(), static_cast<size_t>(1));
    CHECK_EQ(wild.seen_skill_ranks["101"], kMaxGameplayCounter);
    CHECK_EQ(wild.search.player_alcohol, 0.0);
    CHECK_EQ(wild.search.max_search_count, 0);
    CHECK_EQ(wild.search.soul_assignments.size(), static_cast<size_t>(1));
    CHECK_EQ(wild.search.rabbit_assignments.size(), static_cast<size_t>(1));
    CHECK_EQ(wild.search.rabbit_spot_name, std::string(""));

    // Store round-trip, sanitization on save, missing/corrupt handling.
    TempDir dir;
    const std::string path = dir.file("save/profile.sav");
    ProfileStore store(path);
    ProfileLoadOutcome missing = store.load();
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.used_defaults);
    CHECK(missing.save == default_profile_save());
    CHECK(store.save(profile).ok());
    CHECK(store.save(wild).ok());
    CHECK(store.save(wild).ok());  // backup now holds sanitized wild payload
    auto loaded = store.load();
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(!loaded.used_defaults);
    CHECK(loaded.save.coins == 0);
    CHECK_EQ(loaded.save.player_level, kMaxGameplayCounter);
    CHECK_EQ(loaded.save.unlocked_drink_ids.size(), static_cast<size_t>(1));
    ProfileSave check_wild = wild;
    sanitize_profile_save(check_wild);
    CHECK(loaded.save == check_wild);
    CHECK(atomic_write_file(path, std::string("corrupt profile")).ok());
    auto recovered = store.load();
    CHECK(recovered.status == LoadStatus::RecoveredFromBackup);
    CHECK(recovered.save == check_wild);
    CHECK(path_exists(path + ".corrupt"));
}

TEST_CASE(ProfileSaveV1Migration) {
    // Schema v1 payload as written before b20: only the r04 fields exist.
    Json v1 = Json::object();
    v1.set("schemaVersion", 1);
    v1.set("lastSavedTime", std::string("2026-12-29T12:00:00Z"));
    v1.set("clearRoundIndex", 4);
    v1.set("unlockedDrinkIDs", Json::array({Json(std::string("3")), Json(std::string("9"))}));
    v1.set("currentSkillItemIDs", Json::array({Json(std::string("101"))}));
    Json wins = Json::object();
    wins.set("2", 3);
    v1.set("eachRoundWinCounts", std::move(wins));
    v1.set("bHasSeenLevelHelp", true);
    v1.set("oneNightCount", 2);
    v1.set("coins", 321);
    v1.set("playerLevel", 7);
    v1.set("totalXP", 1234);
    v1.set("runAlcoholConsumed", 12.5);

    auto encoded = encode_dgrs(v1, false);
    CHECK(encoded.ok());
    if (!encoded.ok()) return;

    auto codec = make_profile_codec();
    CHECK_EQ(codec.current_version(), 2);
    CHECK(codec.has_migration(1));
    auto decoded = codec.decode(encoded.value());
    CHECK(decoded.ok());
    if (decoded.ok()) {
        const Json& p = decoded.value();
        const Json* sv = p.find("schemaVersion");
        CHECK(sv != nullptr && sv->is_integer() && sv->as_int() == 2);
        for (const char* key : {"gameLevel", "levelWinCount", "skillItemRanks",
                                "seenSkillRanks", "bHasWonAgainstFam", "bBarDrinkBonusPending",
                                "bFamRoomMorningTalkPending", "bFamInRoom"}) {
            CHECK_MSG(p.find(key) != nullptr, key);
        }
        auto parsed = profile_from_json(p);
        CHECK(parsed.ok());
        if (parsed.ok()) {
            const ProfileSave& s = parsed.value();
            CHECK_EQ(s.clear_round_index, 4);
            CHECK_EQ(s.coins, 321);
            CHECK_EQ(s.player_level, 7);
            CHECK_EQ(s.total_xp, 1234);
            CHECK_EQ(s.run_alcohol_consumed, 12.5);
            CHECK_EQ(s.one_night_count, 2);
            CHECK(s.has_seen_level_help);
            CHECK_EQ(s.unlocked_drink_ids.size(), static_cast<size_t>(2));
            CHECK_EQ(s.current_skill_item_ids.size(), static_cast<size_t>(1));
            CHECK_EQ(s.each_round_win_counts.at("2"), 3);
            CHECK_EQ(s.game_level, 0);
            CHECK_EQ(s.level_win_count, 0);
            CHECK(s.skill_item_ranks.empty());
            CHECK(s.seen_skill_ranks.empty());
            CHECK(!s.has_won_against_fam);
            CHECK(!s.bar_drink_bonus_pending);
            CHECK(!s.fam_room_morning_talk_pending);
            CHECK(!s.fam_in_room);
        }
    }

    // ProfileStore loads a v1 file on disk and migrates it to v2 fields.
    TempDir dir;
    const std::string path = dir.file("save/profile_v1.sav");
    CHECK(atomic_write_file(path, encoded.value()).ok());
    ProfileStore store(path);
    auto loaded = store.load();
    CHECK(loaded.status == LoadStatus::Loaded);
    if (loaded.status == LoadStatus::Loaded) {
        CHECK_EQ(loaded.save.clear_round_index, 4);
        CHECK_EQ(loaded.save.coins, 321);
        CHECK_EQ(loaded.save.game_level, 0);
        CHECK_EQ(loaded.save.level_win_count, 0);
        CHECK(loaded.save.skill_item_ranks.empty());
        CHECK(loaded.save.seen_skill_ranks.empty());
        CHECK(!loaded.save.fam_in_room);
    }

    // Invalid v1 payload fails migration instead of silently defaulting.
    Json bad_v1 = Json::object();
    bad_v1.set("schemaVersion", 1);
    bad_v1.set("coins", std::string("oops"));
    auto bad_bytes = encode_dgrs(bad_v1, false);
    CHECK(bad_bytes.ok());
    if (bad_bytes.ok()) {
        auto bad_dec = codec.decode(bad_bytes.value());
        CHECK(!bad_dec.ok());
        if (!bad_dec.ok()) CHECK(bad_dec.error().code == ErrorCode::MigrationFailed);
    }
}

TEST_CASE(ChallengeSaveRoundTripAndValidation) {
    ChallengeSave challenge = default_challenge_save();
    CHECK(challenge == default_challenge_save());
    challenge.last_saved_time = "2026-12-29T12:00:00Z";
    challenge.max_started_internal_level = 3;
    challenge.battle_round = 2;
    challenge.battle_uses_level4 = true;
    challenge.bgm_game_level = 5;

    Json json = challenge_to_json(challenge);
    for (const char* key : {"lastSavedTime", "maxStartedInternalLevel", "battleRound",
                            "battleUsesLevel4", "bgmGameLevel"}) {
        CHECK_MSG(json.find(key) != nullptr, key);
    }
    auto parsed = challenge_from_json(json);
    CHECK(parsed.ok());
    if (parsed.ok()) CHECK(parsed.value() == challenge);
    CHECK(challenge != default_challenge_save());

    Json wild = Json::object();
    wild.set("maxStartedInternalLevel", -4);
    wild.set("battleRound", static_cast<int64_t>(kMaxGameplayCounter) + 50);
    wild.set("bgmGameLevel", -1);
    auto wild_parsed = challenge_from_json(wild);
    CHECK(wild_parsed.ok());
    if (wild_parsed.ok()) {
        CHECK_EQ(wild_parsed.value().max_started_internal_level, 0);
        CHECK_EQ(wild_parsed.value().battle_round, kMaxGameplayCounter);
        CHECK_EQ(wild_parsed.value().bgm_game_level, 0);
    }

    auto check_invalid = [](const Json& payload, bool expect_parse_error) {
        std::string error;
        CHECK(!validate_challenge_payload(payload, error));
        auto parsed = challenge_from_json(payload);
        if (expect_parse_error) {
            CHECK(!parsed.ok());
            if (!parsed.ok()) {
                CHECK(parsed.error().code == ErrorCode::ValidationFailed);
            }
        } else {
            CHECK_MSG(parsed.ok(), error);
        }
    };
    {
        Json p = Json::object();
        p.set("battleRound", std::string("two"));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        p.set("battleRound", -1);
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        p.set("battleUsesLevel4", 1);
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        p.set("maxStartedInternalLevel", static_cast<int64_t>(kMaxGameplayCounter) + 1);
        check_invalid(p, false);
    }
    {
        Json p = Json::array();
        check_invalid(p, true);
    }

    TempDir dir;
    const std::string path = dir.file("save/challenge.sav");
    ChallengeStore store(path);
    auto missing = store.load();
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.used_defaults);
    CHECK(missing.save == default_challenge_save());
    CHECK(store.save(challenge).ok());
    auto loaded = store.load();
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(loaded.save == challenge);
    CHECK(atomic_write_file(path, std::string("junk")).ok());
    auto corrupt = store.load();
    CHECK(corrupt.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(corrupt.used_defaults);
    CHECK(corrupt.save == default_challenge_save());
    CHECK(path_exists(path + ".corrupt"));
}

TEST_CASE(SystemSaveRoundTripAndValidation) {
    SystemSave def = default_system_save();
    CHECK_EQ(def.language, std::string(""));
    CHECK(def.no_language_select);
    CHECK(!def.boot_flow_played);
    CHECK_EQ(def.last_window_title, std::string(""));

    Json def_json = system_to_json(def);
    for (const char* key : {"language", "noLanguageSelect", "bootFlowPlayed",
                            "lastWindowTitle"}) {
        CHECK_MSG(def_json.find(key) != nullptr, key);
    }
    auto def_back = system_from_json(def_json);
    CHECK(def_back.ok());
    if (def_back.ok()) CHECK(def_back.value() == def);

    Json wild = Json::object();
    wild.set("language", "pt-br");
    wild.set("noLanguageSelect", true);
    wild.set("bootFlowPlayed", true);
    wild.set("lastWindowTitle", "Drunken Goddess");
    auto wild_parsed = system_from_json(wild);
    CHECK(wild_parsed.ok());
    if (wild_parsed.ok()) {
        CHECK_EQ(wild_parsed.value().language, std::string("pt-BR"));
        CHECK(!wild_parsed.value().no_language_select);
        CHECK(wild_parsed.value().boot_flow_played);
        CHECK_EQ(wild_parsed.value().last_window_title, std::string("Drunken Goddess"));
    }

    // Unknown culture is rejected by validation and cleared by sanitize.
    Json unknown_culture = Json::object();
    unknown_culture.set("language", "xx-YY");
    std::string error;
    CHECK(!validate_system_payload(unknown_culture, error));
    CHECK(error.find("language") != std::string::npos);
    SystemSave raw;
    raw.language = "xx-YY";
    raw.no_language_select = false;
    sanitize_system_save(raw);
    CHECK_EQ(raw.language, std::string(""));
    CHECK(raw.no_language_select);

    Json wrong_type = Json::object();
    wrong_type.set("bootFlowPlayed", std::string("yes"));
    CHECK(!validate_system_payload(wrong_type, error));
    auto bad_parsed = system_from_json(wrong_type);
    CHECK(!bad_parsed.ok());

    TempDir dir;
    const std::string path = dir.file("save/system.sav");
    SystemStore store(path);
    auto missing = store.load();
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.save == default_system_save());
    if (wild_parsed.ok()) {
        CHECK(store.save(wild_parsed.value()).ok());
        auto loaded = store.load();
        CHECK(loaded.status == LoadStatus::Loaded);
        CHECK_EQ(loaded.save.language, std::string("pt-BR"));
        CHECK(!loaded.save.no_language_select);
        CHECK(loaded.save.boot_flow_played);
        SystemSave expected = wild_parsed.value();
        sanitize_system_save(expected);
        CHECK(loaded.save == expected);
    }
}

TEST_CASE(AchievementsSaveRoundTripAndValidation) {
    AchievementsSave save = default_achievements_save();
    CHECK(save == default_achievements_save());
    AchievementRecord rec;
    rec.unlocked = true;
    rec.unlocked_at_utc = "2026-12-29T12:00:00Z";
    rec.pending = false;
    save.records["ACH_FIRST"] = rec;
    AchievementRecord pending;
    pending.pending = true;
    save.records["ACH_PENDING"] = pending;
    save.stats["STAT_DRINKS"].value = 12;
    save.stats["STAT_DRINKS"].pending_delta = -3;
    save.stats["STAT_RUNS"].value = 4;
    save.stats["STAT_RUNS"].pending_delta = 2;

    Json json = achievements_to_json(save);
    const Json* records = json.find("records");
    const Json* stats = json.find("stats");
    CHECK(records != nullptr && records->is_object());
    CHECK(stats != nullptr && stats->is_object());
    if (records && records->is_object()) {
        const Json* item = records->find("ACH_FIRST");
        CHECK(item != nullptr && item->is_object());
        if (item && item->is_object()) {
            CHECK(item->find("unlocked") != nullptr && item->find("unlocked")->as_bool());
            CHECK(item->find("unlockedAtUtc") != nullptr);
            CHECK(item->find("pending") != nullptr);
        }
    }
    if (stats && stats->is_object()) {
        const Json* item = stats->find("STAT_DRINKS");
        CHECK(item != nullptr && item->is_object());
        if (item && item->is_object()) {
            CHECK(item->find("value") != nullptr && item->find("value")->as_int() == 12);
            CHECK(item->find("pendingDelta") != nullptr &&
                  item->find("pendingDelta")->as_int() == -3);
        }
    }
    auto parsed = achievements_from_json(json);
    CHECK(parsed.ok());
    if (parsed.ok()) CHECK(parsed.value() == save);

    // Sanitization clamps and caps.
    AchievementsSave wild = save;
    wild.stats["STAT_DRINKS"].value = kMaxGameplayCounter + 10;
    wild.stats["STAT_DRINKS"].pending_delta = -kMaxGameplayCounter - 10;
    wild.records[""] = rec;
    wild.stats["bad\nkey"] = AchievementStatRecord{1, 1};
    sanitize_achievements_save(wild);
    CHECK(wild.records.find("") == wild.records.end());
    CHECK(wild.stats.find("bad\nkey") == wild.stats.end());
    CHECK_EQ(wild.stats["STAT_DRINKS"].value, kMaxGameplayCounter);
    CHECK_EQ(wild.stats["STAT_DRINKS"].pending_delta, -kMaxGameplayCounter);
    std::string wild_error;
    CHECK(validate_achievements_payload(achievements_to_json(wild), wild_error));

    // Validation errors.
    auto check_invalid = [](const Json& payload, bool expect_parse_error) {
        std::string error;
        CHECK(!validate_achievements_payload(payload, error));
        auto parsed = achievements_from_json(payload);
        if (expect_parse_error) {
            CHECK(!parsed.ok());
            if (!parsed.ok()) {
                CHECK(parsed.error().code == ErrorCode::ValidationFailed);
            }
        } else {
            CHECK_MSG(parsed.ok(), error);
        }
    };
    {
        Json p = Json::object();
        p.set("records", Json::array());
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json recs = Json::object();
        recs.set("ACH_X", std::string("bad"));
        p.set("records", std::move(recs));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json recs = Json::object();
        Json item = Json::object();
        item.set("unlocked", std::string("yes"));
        recs.set("ACH_X", std::move(item));
        p.set("records", std::move(recs));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json stats_obj = Json::object();
        Json item = Json::object();
        item.set("value", static_cast<int64_t>(kMaxGameplayCounter) + 1);
        stats_obj.set("STAT_X", std::move(item));
        p.set("stats", std::move(stats_obj));
        check_invalid(p, false);
    }
    {
        Json p = Json::object();
        Json recs = Json::object();
        Json item = Json::object();
        item.set("unlocked", true);
        for (size_t i = 0; i <= kMaxAchievementRecords; ++i) {
            recs.set("ACH_" + std::to_string(i), item);
        }
        p.set("records", std::move(recs));
        check_invalid(p, true);
    }
    {
        Json p = Json::object();
        Json stats_obj = Json::object();
        Json item = Json::object();
        item.set("value", 1);
        for (size_t i = 0; i <= kMaxAchievementStats; ++i) {
            stats_obj.set("STAT_" + std::to_string(i), item);
        }
        p.set("stats", std::move(stats_obj));
        check_invalid(p, true);
    }

    // Store round-trip and legacy corrupt-file behavior.
    TempDir dir;
    const std::string path = dir.file("config/achievements.sav");
    AchievementsStore store(path);
    auto missing = store.load();
    CHECK(missing.status == LoadStatus::DefaultsFileMissing);
    CHECK(missing.save == default_achievements_save());
    CHECK(store.save(save).ok());
    auto loaded = store.load();
    CHECK(loaded.status == LoadStatus::Loaded);
    CHECK(!loaded.used_defaults);
    CHECK(loaded.save == save);
    CHECK(atomic_write_file(path, std::string("corrupt achievements")).ok());
    auto corrupt = store.load();
    CHECK(corrupt.status == LoadStatus::DefaultsAfterCorruption);
    CHECK(corrupt.save == default_achievements_save());
    CHECK(path_exists(path + ".corrupt"));
}

TEST_CASE(PathLayoutsAndPs4Selection) {
    // Legacy d09 layout preserved exactly.
    SavePaths host_legacy = legacy_save_paths_for(SavePlatform::Host);
    CHECK_EQ(host_legacy.root, std::string("dg-savedata"));
    CHECK_EQ(host_legacy.settings_path(), std::string("dg-savedata/settings.json"));
    CHECK_EQ(host_legacy.slot_path(0), std::string("dg-savedata/saves/slot_0.json"));
    SavePaths ps4_legacy = legacy_save_paths_for(SavePlatform::PS4);
    CHECK_EQ(ps4_legacy.root, std::string(kPs4LegacySaveRoot));
    CHECK_EQ(ps4_legacy.root, std::string("/data/drunken-goddess-reflux"));
    CHECK_EQ(ps4_legacy.settings_path(),
             std::string("/data/drunken-goddess-reflux/settings.json"));
    CHECK_EQ(ps4_legacy.slot_path(7),
             std::string("/data/drunken-goddess-reflux/saves/slot_7.json"));
    CHECK_EQ(ps4_legacy.slot_path(-1), std::string(""));
    SavePaths overridden_legacy =
        legacy_save_paths_for(SavePlatform::PS4, "C:/tmp/override/");
    CHECK_EQ(overridden_legacy.root, std::string("C:/tmp/override"));

    // b08-reconciled DGRS layout.
    SavePaths host_dgrs = dgrs_save_paths_for(SavePlatform::Host);
    CHECK_EQ(host_dgrs.root, std::string("dg-savedata"));
    CHECK_EQ(host_dgrs.profile_path(), std::string("dg-savedata/save/profile.sav"));
    CHECK_EQ(host_dgrs.challenge_path(), std::string("dg-savedata/save/challenge.sav"));
    CHECK_EQ(host_dgrs.system_path(), std::string("dg-savedata/save/system.sav"));
    CHECK_EQ(host_dgrs.game_settings_path(),
             std::string("dg-savedata/config/settings.sav"));
    CHECK_EQ(host_dgrs.achievements_path(),
             std::string("dg-savedata/config/achievements.sav"));
    CHECK_EQ(host_dgrs.benchmark_marker_path(),
             std::string("dg-savedata/config/benchmark_in_progress.txt"));

    SavePaths ps4_dgrs = dgrs_save_paths_for(SavePlatform::PS4);
    CHECK_EQ(ps4_dgrs.root, std::string(kPs4DgrsSaveRoot));
    CHECK_EQ(ps4_dgrs.root, std::string("/data/DrunkenGoddessReflux"));
    CHECK_EQ(ps4_dgrs.profile_path(), std::string("/data/DrunkenGoddessReflux/save/profile.sav"));
    CHECK_EQ(ps4_dgrs.challenge_path(), std::string("/data/DrunkenGoddessReflux/save/challenge.sav"));
    CHECK_EQ(ps4_dgrs.system_path(), std::string("/data/DrunkenGoddessReflux/save/system.sav"));
    CHECK_EQ(ps4_dgrs.game_settings_path(),
             std::string("/data/DrunkenGoddessReflux/config/settings.sav"));
    CHECK_EQ(ps4_dgrs.achievements_path(),
             std::string("/data/DrunkenGoddessReflux/config/achievements.sav"));
    CHECK_EQ(ps4_dgrs.benchmark_marker_path(),
             std::string("/data/DrunkenGoddessReflux/config/benchmark_in_progress.txt"));
    SavePaths overridden_dgrs = dgrs_save_paths_for(SavePlatform::PS4, "C:/tmp/dg/");
    CHECK_EQ(overridden_dgrs.root, std::string("C:/tmp/dg"));
    CHECK_EQ(overridden_dgrs.profile_path(), std::string("C:/tmp/dg/save/profile.sav"));

    // Compile-time conditional path selection plus DG_SAVE_DIR override.
    const char* existing = std::getenv("DG_SAVE_DIR");
    const bool had_env = existing != nullptr;
    const std::string old_env = had_env ? existing : "";
    set_env_var("DG_SAVE_DIR", nullptr);

    SavePaths legacy_default = default_save_paths();
    SavePaths dgrs_default = default_dgrs_save_paths();
#if defined(__ORBIS__) || (defined(DG_PLATFORM_PS4) && DG_PLATFORM_PS4)
    CHECK_EQ(legacy_default.root, std::string("/data/drunken-goddess-reflux"));
    CHECK_EQ(dgrs_default.root, std::string("/data/DrunkenGoddessReflux"));
    CHECK_EQ(dgrs_default.game_settings_path(),
             std::string("/data/DrunkenGoddessReflux/config/settings.sav"));
#else
    CHECK_EQ(legacy_default.root, std::string("dg-savedata"));
    CHECK_EQ(dgrs_default.root, std::string("dg-savedata"));
    CHECK_EQ(dgrs_default.game_settings_path(),
             std::string("dg-savedata/config/settings.sav"));
#endif

    set_env_var("DG_SAVE_DIR", "C:/tmp/dg-save-env/");
    SavePaths legacy_env = default_save_paths();
    SavePaths dgrs_env = default_dgrs_save_paths();
    CHECK_EQ(legacy_env.root, std::string("C:/tmp/dg-save-env"));
    CHECK_EQ(dgrs_env.root, std::string("C:/tmp/dg-save-env"));
    CHECK_EQ(dgrs_env.achievements_path(),
             std::string("C:/tmp/dg-save-env/config/achievements.sav"));

    if (had_env) {
        set_env_var("DG_SAVE_DIR", old_env.c_str());
    } else {
        set_env_var("DG_SAVE_DIR", nullptr);
    }

    // End-to-end: all five b08 DGRS files fit under one root.
    TempDir dir;
    SavePaths paths = dgrs_save_paths_for(SavePlatform::Host, dir.file("root"));
    GameUserSettingsStore settings_store(paths.game_settings_path());
    ProfileStore profile_store(paths.profile_path());
    ChallengeStore challenge_store(paths.challenge_path());
    SystemStore system_store(paths.system_path());
    AchievementsStore achievements_store(paths.achievements_path());
    CHECK(settings_store.save(default_game_user_settings()).ok());
    CHECK(profile_store.save(default_profile_save()).ok());
    CHECK(challenge_store.save(default_challenge_save()).ok());
    CHECK(system_store.save(default_system_save()).ok());
    CHECK(achievements_store.save(default_achievements_save()).ok());
    CHECK(settings_store.load().status == LoadStatus::Loaded);
    CHECK(profile_store.load().status == LoadStatus::Loaded);
    CHECK(challenge_store.load().status == LoadStatus::Loaded);
    CHECK(system_store.load().status == LoadStatus::Loaded);
    CHECK(achievements_store.load().status == LoadStatus::Loaded);
    CHECK(path_exists(paths.benchmark_marker_path()) == false);
    CHECK(atomic_write_file(paths.benchmark_marker_path(), std::string("1")).ok());
    CHECK(path_exists(paths.benchmark_marker_path()));
}

// R04_MORE_TESTS
}  // namespace

int main() {
    int failed_tests = 0;
    for (const auto& test : registry()) {
        g_current = test.name;
        const int failures_before = g_failures;
        try {
            test.fn();
        } catch (const std::exception& ex) {
            ++g_failures;
            std::cerr << "  FAIL [" << g_current << "] uncaught exception: " << ex.what()
                      << "\n";
        } catch (...) {
            ++g_failures;
            std::cerr << "  FAIL [" << g_current << "] uncaught unknown exception\n";
        }
        if (g_failures == failures_before) {
            std::cout << "[PASS] " << test.name << "\n";
        } else {
            ++failed_tests;
            std::cout << "[FAIL] " << test.name << "\n";
        }
    }
    std::cout << "\nTests: " << registry().size() << ", Checks: " << g_checks
              << ", Failed tests: " << failed_tests << ", Failed checks: " << g_failures
              << "\n";
    return g_failures == 0 ? 0 : 1;
}
