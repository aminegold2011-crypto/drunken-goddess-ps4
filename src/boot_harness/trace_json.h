// Canonical JSON / trace / SHA-256 helpers for the p75 boot harness.
//
// Canonical JSON matches Python json.dumps(..., ensure_ascii=True,
// sort_keys=True, separators=(",", ":"), allow_nan=False) as used by p14's
// tools/parity/schema.py: UTF-8 input is emitted as ASCII with \uXXXX escapes
// (surrogate pairs above the BMP), object keys are sorted bytewise, no
// whitespace between tokens and integers are emitted without a decimal point.
#pragma once

#include <array>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

namespace dg::boot_harness::detail {

// ---------------------------------------------------------------------------
// SHA-256 (FIPS 180-4), self-contained
// ---------------------------------------------------------------------------

class Sha256 {
public:
    Sha256();
    void update(const void* data, std::size_t size);
    void update(std::string_view text) { update(text.data(), text.size()); }
    std::array<std::uint8_t, 32> finish();
    std::string finish_hex();

private:
    void block(const std::uint8_t* chunk);
    std::uint32_t state_[8];
    std::uint64_t total_bytes_ = 0;
    std::uint8_t buffer_[64];
    std::size_t buffer_size_ = 0;
    bool finished_ = false;
    std::array<std::uint8_t, 32> digest_{};
};

std::string sha256_hex(std::string_view text);

// ---------------------------------------------------------------------------
// Canonical JSON value
// ---------------------------------------------------------------------------

struct JVal {
    enum class Kind { String, Int, Bool, Array, Object };

    Kind kind = Kind::String;
    std::string s;
    long long i = 0;
    bool b = false;
    std::vector<JVal> arr;
    std::map<std::string, JVal> obj;

    static JVal str(std::string value);
    static JVal integer(long long value);
    static JVal boolean(bool value);
    static JVal array(std::vector<JVal> items);
    static JVal object(std::map<std::string, JVal> items);

    std::string dump() const;
};

// Escapes valid UTF-8 as ASCII JSON string content (without quotes).
std::string escape_json_string(std::string_view text);

// Canonical compact JSON object for a map of values.
std::string dump_object(const std::map<std::string, JVal>& fields);

std::string ascii_lower(std::string text);

}  // namespace dg::boot_harness::detail
