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
#include "dg/save/error.hpp"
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
#if !defined(__ORBIS__) && !defined(DG_PLATFORM_PS4)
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
