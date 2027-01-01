#include "dg/audio/cue_manifest.hpp"

#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <limits>
#include <sstream>
#include <utility>

namespace dg::audio {

namespace {

// ---------------------------------------------------------------------------
// Minimal strict JSON DOM parser (RFC 8259 subset sufficient for the manifest:
// no leading zeros, full string escapes, nesting depth limit, trailing data
// rejected). Dependency-free so dg_audio stays standalone.
// ---------------------------------------------------------------------------
struct JsonValue {
  enum class Type { Null, Bool, Number, String, Array, Object };
  Type type = Type::Null;
  bool boolean = false;
  double number = 0.0;
  std::string string;
  std::vector<JsonValue> array;
  std::map<std::string, JsonValue> object;

  bool isObject() const noexcept { return type == Type::Object; }
  bool isArray() const noexcept { return type == Type::Array; }
  bool isString() const noexcept { return type == Type::String; }
  bool isNumber() const noexcept { return type == Type::Number; }
  bool isBool() const noexcept { return type == Type::Bool; }

  const JsonValue* find(std::string_view key) const {
    if (type != Type::Object) {
      return nullptr;
    }
    const auto it = object.find(std::string(key));
    return it == object.end() ? nullptr : &it->second;
  }
};

class JsonParser {
public:
  explicit JsonParser(std::string_view text) : text_(text) {}

  bool parse(JsonValue& out) {
    skipWhitespace();
    if (!parseValue(out, 0)) {
      return false;
    }
    skipWhitespace();
    if (pos_ != text_.size()) {
      return fail("trailing data after JSON value");
    }
    return true;
  }

  const std::string& error() const noexcept { return error_; }

private:
  static constexpr int kMaxDepth = 64;

  bool fail(const std::string& message) {
    if (error_.empty()) {
      error_ = message + " at byte " + std::to_string(pos_);
    }
    return false;
  }

  void skipWhitespace() {
    while (pos_ < text_.size()) {
      const char c = text_[pos_];
      if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
        ++pos_;
      } else {
        break;
      }
    }
  }

  bool parseValue(JsonValue& out, int depth) {
    if (depth > kMaxDepth) {
      return fail("nesting too deep");
    }
    skipWhitespace();
    if (pos_ >= text_.size()) {
      return fail("unexpected end of input");
    }
    const char c = text_[pos_];
    switch (c) {
      case '{':
        return parseObject(out, depth);
      case '[':
        return parseArray(out, depth);
      case '"':
        out = JsonValue{};
        out.type = JsonValue::Type::String;
        return parseString(out.string);
      case 't':
        return parseLiteral("true", JsonValue::Type::Bool, true, out);
      case 'f':
        return parseLiteral("false", JsonValue::Type::Bool, false, out);
      case 'n':
        return parseLiteral("null", JsonValue::Type::Null, false, out);
      default:
        if (c == '-' || (c >= '0' && c <= '9')) {
          return parseNumber(out);
        }
        return fail("unexpected character in JSON value");
    }
  }

  bool parseLiteral(const char* literal, JsonValue::Type type, bool boolean, JsonValue& out) {
    const std::string_view lit(literal);
    if (text_.substr(pos_, lit.size()) != lit) {
      return fail("invalid literal");
    }
    pos_ += lit.size();
    out = JsonValue{};
    out.type = type;
    if (type == JsonValue::Type::Bool) {
      out.boolean = boolean;
    }
    return true;
  }

  bool parseHex4(unsigned& value) {
    if (pos_ + 4 > text_.size()) {
      return fail("truncated unicode escape");
    }
    value = 0;
    for (int i = 0; i < 4; ++i) {
      const char c = text_[pos_++];
      value <<= 4;
      if (c >= '0' && c <= '9') {
        value |= static_cast<unsigned>(c - '0');
      } else if (c >= 'a' && c <= 'f') {
        value |= static_cast<unsigned>(c - 'a' + 10);
      } else if (c >= 'A' && c <= 'F') {
        value |= static_cast<unsigned>(c - 'A' + 10);
      } else {
        return fail("invalid unicode escape digit");
      }
    }
    return true;
  }

  static void appendUtf8(std::string& out, unsigned cp) {
    if (cp <= 0x7F) {
      out.push_back(static_cast<char>(cp));
    } else if (cp <= 0x7FF) {
      out.push_back(static_cast<char>(0xC0 | (cp >> 6)));
      out.push_back(static_cast<char>(0x80 | (cp & 0x3F)));
    } else if (cp <= 0xFFFF) {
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

  bool parseString(std::string& out) {
    if (pos_ >= text_.size() || text_[pos_] != '"') {
      return fail("expected string");
    }
    ++pos_;
    out.clear();
    while (pos_ < text_.size()) {
      const unsigned char c = static_cast<unsigned char>(text_[pos_++]);
      if (c == '"') {
        return true;
      }
      if (c < 0x20) {
        return fail("raw control character in string");
      }
      if (c != '\\') {
        out.push_back(static_cast<char>(c));
        continue;
      }
      if (pos_ >= text_.size()) {
        return fail("truncated escape sequence");
      }
      const char esc = text_[pos_++];
      switch (esc) {
        case '"':
          out.push_back('"');
          break;
        case '\\':
          out.push_back('\\');
          break;
        case '/':
          out.push_back('/');
          break;
        case 'b':
          out.push_back('\b');
          break;
        case 'f':
          out.push_back('\f');
          break;
        case 'n':
          out.push_back('\n');
          break;
        case 'r':
          out.push_back('\r');
          break;
        case 't':
          out.push_back('\t');
          break;
        case 'u': {
          unsigned cp = 0;
          if (!parseHex4(cp)) {
            return false;
          }
          if (cp >= 0xD800 && cp <= 0xDBFF) {
            if (pos_ + 2 > text_.size() || text_[pos_] != '\\' || text_[pos_ + 1] != 'u') {
              return fail("missing low surrogate");
            }
            pos_ += 2;
            unsigned low = 0;
            if (!parseHex4(low)) {
              return false;
            }
            if (low < 0xDC00 || low > 0xDFFF) {
              return fail("invalid low surrogate");
            }
            cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00);
          } else if (cp >= 0xDC00 && cp <= 0xDFFF) {
            return fail("unexpected low surrogate");
          }
          appendUtf8(out, cp);
          break;
        }
        default:
          return fail("unknown escape sequence");
      }
    }
    return fail("unterminated string");
  }

  bool parseNumber(JsonValue& out) {
    const size_t start = pos_;
    if (pos_ < text_.size() && text_[pos_] == '-') {
      ++pos_;
    }
    if (pos_ >= text_.size()) {
      return fail("truncated number");
    }
    if (text_[pos_] == '0') {
      ++pos_;
      if (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
        return fail("leading zero in number");
      }
    } else if (text_[pos_] >= '1' && text_[pos_] <= '9') {
      while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
        ++pos_;
      }
    } else {
      return fail("invalid number");
    }
    if (pos_ < text_.size() && text_[pos_] == '.') {
      ++pos_;
      if (pos_ >= text_.size() || text_[pos_] < '0' || text_[pos_] > '9') {
        return fail("missing fraction digits");
      }
      while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
        ++pos_;
      }
    }
    if (pos_ < text_.size() && (text_[pos_] == 'e' || text_[pos_] == 'E')) {
      ++pos_;
      if (pos_ < text_.size() && (text_[pos_] == '+' || text_[pos_] == '-')) {
        ++pos_;
      }
      if (pos_ >= text_.size() || text_[pos_] < '0' || text_[pos_] > '9') {
        return fail("missing exponent digits");
      }
      while (pos_ < text_.size() && text_[pos_] >= '0' && text_[pos_] <= '9') {
        ++pos_;
      }
    }
    const std::string token(text_.substr(start, pos_ - start));
    errno = 0;
    char* end = nullptr;
    const double value = std::strtod(token.c_str(), &end);
    if (end == nullptr || *end != '\0' || !std::isfinite(value)) {
      return fail("unrepresentable number");
    }
    out = JsonValue{};
    out.type = JsonValue::Type::Number;
    out.number = value;
    return true;
  }

  bool parseArray(JsonValue& out, int depth) {
    ++pos_; // '['
    out = JsonValue{};
    out.type = JsonValue::Type::Array;
    skipWhitespace();
    if (pos_ < text_.size() && text_[pos_] == ']') {
      ++pos_;
      return true;
    }
    while (true) {
      JsonValue item;
      if (!parseValue(item, depth + 1)) {
        return false;
      }
      out.array.push_back(std::move(item));
      skipWhitespace();
      if (pos_ >= text_.size()) {
        return fail("unterminated array");
      }
      if (text_[pos_] == ',') {
        ++pos_;
        continue;
      }
      if (text_[pos_] == ']') {
        ++pos_;
        return true;
      }
      return fail("expected ',' or ']' in array");
    }
  }

  bool parseObject(JsonValue& out, int depth) {
    ++pos_; // '{'
    out = JsonValue{};
    out.type = JsonValue::Type::Object;
    skipWhitespace();
    if (pos_ < text_.size() && text_[pos_] == '}') {
      ++pos_;
      return true;
    }
    while (true) {
      skipWhitespace();
      std::string key;
      if (pos_ >= text_.size() || text_[pos_] != '"') {
        return fail("expected object key string");
      }
      if (!parseString(key)) {
        return false;
      }
      skipWhitespace();
      if (pos_ >= text_.size() || text_[pos_] != ':') {
        return fail("expected ':' after object key");
      }
      ++pos_;
      JsonValue value;
      if (!parseValue(value, depth + 1)) {
        return false;
      }
      if (!out.object.emplace(std::move(key), std::move(value)).second) {
        return fail("duplicate object key");
      }
      skipWhitespace();
      if (pos_ >= text_.size()) {
        return fail("unterminated object");
      }
      if (text_[pos_] == ',') {
        ++pos_;
        continue;
      }
      if (text_[pos_] == '}') {
        ++pos_;
        return true;
      }
      return fail("expected ',' or '}' in object");
    }
  }

  std::string_view text_;
  size_t pos_ = 0;
  std::string error_;
};

// ---------------------------------------------------------------------------
// Manifest field helpers
// ---------------------------------------------------------------------------

const char* busForCategory(std::string_view category) {
  if (category == "bgm") {
    return "BGM";
  }
  if (category == "se" || category == "me") {
    return "SFX";
  }
  if (category == "voice") {
    return "Voice";
  }
  return "";
}

int priorityScoreFor(std::string_view priority) {
  if (priority == "P0") {
    return 3;
  }
  if (priority == "P1") {
    return 2;
  }
  if (priority == "P2") {
    return 1;
  }
  if (priority == "P3") {
    return 0;
  }
  return 0;
}

struct ReadContext {
  std::string* error = nullptr;
  bool fail(const std::string& message) const {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  }
};

bool readStringField(const JsonValue& obj, std::string_view key, std::string& out, bool required,
                     const ReadContext& ctx, const std::string& where) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    if (required) {
      return ctx.fail(where + ": missing string field '" + std::string(key) + "'");
    }
    return true;
  }
  if (!value->isString()) {
    return ctx.fail(where + ": field '" + std::string(key) + "' must be a string");
  }
  out = value->string;
  return true;
}

bool readStringArray(const JsonValue& obj, std::string_view key, std::vector<std::string>& out,
                     bool required, const ReadContext& ctx, const std::string& where) {
  const JsonValue* value = obj.find(key);
  if (value == nullptr) {
    if (required) {
      return ctx.fail(where + ": missing array field '" + std::string(key) + "'");
    }
    return true;
  }
  if (!value->isArray()) {
    return ctx.fail(where + ": field '" + std::string(key) + "' must be an array");
  }
  out.clear();
  for (const JsonValue& item : value->array) {
    if (!item.isString()) {
      return ctx.fail(where + ": array '" + std::string(key) + "' must contain strings");
    }
    out.push_back(item.string);
  }
  return true;
}

bool readNumberField(const JsonValue* obj, std::string_view key, double& out, bool required,
                     const ReadContext& ctx, const std::string& where) {
  if (obj == nullptr) {
    if (required) {
      return ctx.fail(where + ": missing number field '" + std::string(key) + "'");
    }
    return true;
  }
  const JsonValue* value = obj->find(key);
  if (value == nullptr) {
    if (required) {
      return ctx.fail(where + ": missing number field '" + std::string(key) + "'");
    }
    return true;
  }
  if (!value->isNumber()) {
    return ctx.fail(where + ": field '" + std::string(key) + "' must be a number");
  }
  out = value->number;
  return true;
}

bool readStringListMap(const JsonValue& root, std::string_view key,
                       std::map<std::string, std::vector<std::string>>& out,
                       const ReadContext& ctx, bool required) {
  const JsonValue* value = root.find(key);
  if (value == nullptr) {
    if (required) {
      return ctx.fail(std::string("manifest: missing object '") + std::string(key) + "'");
    }
    return true;
  }
  if (!value->isObject()) {
    return ctx.fail(std::string("manifest: '") + std::string(key) + "' must be an object");
  }
  out.clear();
  for (const auto& entry : value->object) {
    if (!entry.second.isArray()) {
      return ctx.fail(std::string("manifest: '") + std::string(key) + "." + entry.first +
                      "' must be an array");
    }
    std::vector<std::string> items;
    for (const JsonValue& item : entry.second.array) {
      if (!item.isString()) {
        return ctx.fail(std::string("manifest: '") + std::string(key) + "." + entry.first +
                        "' must contain strings");
      }
      items.push_back(item.string);
    }
    out.emplace(entry.first, std::move(items));
  }
  return true;
}

} // namespace

bool CueManifest::loadFromFile(const std::string& path, std::string* error) {
  std::ifstream stream(path, std::ios::binary);
  if (!stream) {
    if (error != nullptr) {
      *error = "cannot open manifest file: " + path;
    }
    return false;
  }
  std::ostringstream buffer;
  buffer << stream.rdbuf();
  if (stream.bad()) {
    if (error != nullptr) {
      *error = "failed reading manifest file: " + path;
    }
    return false;
  }
  return loadFromJson(buffer.str(), error);
}

bool CueManifest::loadFromJson(std::string_view json, std::string* error) {
  ReadContext ctx{error};
  JsonValue root;
  JsonParser parser(json);
  if (!parser.parse(root)) {
    return ctx.fail("manifest JSON parse error: " + parser.error());
  }
  if (!root.isObject()) {
    return ctx.fail("manifest root must be an object");
  }
  std::string schema;
  if (!readStringField(root, "schema", schema, true, ctx, "manifest")) {
    return false;
  }
  if (schema != kSchema) {
    return ctx.fail("unsupported manifest schema '" + schema + "' (expected '" +
                    std::string(kSchema) + "')");
  }

  CueManifest parsed;

  // ---- source / summary
  const JsonValue* source = root.find("source");
  if (source != nullptr && source->isObject()) {
    readStringField(*source, "sha256", parsed.summary_.sourceSha256, false, ctx, "source");
    if (const JsonValue* match = source->find("sha256_match");
        match != nullptr && match->isBool()) {
      parsed.summary_.sourceShaMatch = match->boolean;
    }
  }
  const JsonValue* summary = root.find("summary");
  if (summary == nullptr || !summary->isObject()) {
    return ctx.fail("manifest: missing object 'summary'");
  }
  const auto readU64 = [&](std::string_view key, uint64_t& out) -> bool {
    double value = 0.0;
    if (!readNumberField(summary, key, value, true, ctx, "summary")) {
      return false;
    }
    if (value < 0.0 || std::floor(value) != value) {
      return ctx.fail("summary." + std::string(key) + " must be a non-negative integer");
    }
    out = static_cast<uint64_t>(value);
    return true;
  };
  const auto readCountMap = [&](std::string_view key, std::map<std::string, uint64_t>& out) -> bool {
    const JsonValue* map = summary->find(key);
    if (map == nullptr || !map->isObject()) {
      return ctx.fail("summary: missing object '" + std::string(key) + "'");
    }
    out.clear();
    for (const auto& entry : map->object) {
      if (!entry.second.isNumber() || entry.second.number < 0.0 ||
          std::floor(entry.second.number) != entry.second.number) {
        return ctx.fail("summary." + std::string(key) + "." + entry.first +
                        " must be a non-negative integer");
      }
      out.emplace(entry.first, static_cast<uint64_t>(entry.second.number));
    }
    return true;
  };
  if (!readU64("b12_assets", parsed.summary_.b12Assets) ||
      !readU64("waves", parsed.summary_.waves) ||
      !readU64("sound_cues", parsed.summary_.soundCues) ||
      !readU64("controls", parsed.summary_.controls) ||
      !readU64("sc_cues", parsed.summary_.scCues) ||
      !readU64("cs_cues", parsed.summary_.csCues) ||
      !readU64("total_cues", parsed.summary_.totalCues) ||
      !readU64("mapped_assets", parsed.summary_.mappedAssets) ||
      !readU64("unmapped_waves", parsed.summary_.unmappedWaves) ||
      !readU64("unreferenced_assets", parsed.summary_.unreferencedAssets) ||
      !readU64("unresolved_sound_class", parsed.summary_.unresolvedSoundClass) ||
      !readCountMap("waves_by_category", parsed.summary_.wavesByCategory) ||
      !readCountMap("cs_cues_by_category", parsed.summary_.csCuesByCategory) ||
      !readCountMap("cs_effective_by_category", parsed.summary_.csEffectiveByCategory)) {
    return false;
  }

  // ---- mix
  const JsonValue* mix = root.find("mix");
  if (mix == nullptr || !mix->isObject()) {
    return ctx.fail("manifest: missing object 'mix'");
  }
  {
    const auto readMixNumber = [&](std::string_view key, double& out) -> bool {
      const JsonValue* value = mix->find(key);
      if (value == nullptr) {
        return true;
      }
      if (!value->isNumber()) {
        return ctx.fail("mix." + std::string(key) + " must be a number");
      }
      out = value->number;
      return true;
    };
    double number = 0.0;
    if (!readMixNumber("sample_rate", number)) {
      return false;
    }
    if (mix->find("sample_rate") != nullptr) {
      if (number <= 0.0 || std::floor(number) != number) {
        return ctx.fail("mix.sample_rate must be a positive integer");
      }
      parsed.mix_.sampleRate = static_cast<uint32_t>(number);
    }
    if (!readMixNumber("channels", number)) {
      return false;
    }
    if (mix->find("channels") != nullptr) {
      if (number != 1.0 && number != 2.0) {
        return ctx.fail("mix.channels must be 1 or 2");
      }
      parsed.mix_.channels = static_cast<uint16_t>(number);
    }
    if (!readMixNumber("bgm_fade_in_ms", number)) {
      return false;
    }
    if (mix->find("bgm_fade_in_ms") != nullptr) {
      if (number < 0.0) {
        return ctx.fail("mix.bgm_fade_in_ms must be non-negative");
      }
      parsed.mix_.bgmFadeInMs = static_cast<float>(number);
    }
    if (!readMixNumber("bgm_crossfade_ms", number)) {
      return false;
    }
    if (mix->find("bgm_crossfade_ms") != nullptr) {
      if (number < 0.0) {
        return ctx.fail("mix.bgm_crossfade_ms must be non-negative");
      }
      parsed.mix_.bgmCrossfadeMs = static_cast<float>(number);
    }
    const auto readMixCount = [&](std::string_view key, uint32_t& out, bool positive) -> bool {
      if (!readMixNumber(key, number)) {
        return false;
      }
      if (mix->find(key) == nullptr) {
        return true;
      }
      if (number < 0.0 || std::floor(number) != number || (positive && number <= 0.0)) {
        return ctx.fail("mix." + std::string(key) +
                        (positive ? " must be a positive integer" : " must be a non-negative integer"));
      }
      out = static_cast<uint32_t>(number);
      return true;
    };
    if (!readMixCount("fade_quantum_frames", parsed.mix_.fadeQuantumFrames, true) ||
        !readMixCount("se_pool_size", parsed.mix_.sePoolSize, false) ||
        !readMixCount("se_pool_max_size", parsed.mix_.sePoolMaxSize, false) ||
        !readMixCount("se_pool_max_per_cue", parsed.mix_.sePoolMaxPerCue, false) ||
        !readMixCount("voice_slots", parsed.mix_.voiceSlots, true)) {
      return false;
    }
  }
  if (const JsonValue* buses = mix->find("buses"); buses != nullptr) {
    if (!buses->isObject()) {
      return ctx.fail("mix.buses must be an object");
    }
    for (const auto& entry : buses->object) {
      if (!entry.second.isNumber()) {
        return ctx.fail("mix.buses." + entry.first + " must be a number");
      }
      parsed.mix_.busGains[entry.first] = static_cast<float>(entry.second.number);
    }
  }
  if (!readStringArray(*mix, "bgm_slots", parsed.mix_.bgmSlots, false, ctx, "mix")) {
    return false;
  }
  if (const JsonValue* ducking = mix->find("ducking"); ducking != nullptr) {
    if (!ducking->isArray()) {
      return ctx.fail("mix.ducking must be an array");
    }
    for (const JsonValue& item : ducking->array) {
      if (!item.isObject()) {
        return ctx.fail("mix.ducking entries must be objects");
      }
      DuckRuleConfig rule;
      if (!readStringField(item, "id", rule.id, true, ctx, "mix.ducking") ||
          !readStringField(item, "trigger", rule.trigger, true, ctx, "mix.ducking") ||
          !readStringField(item, "target", rule.target, true, ctx, "mix.ducking")) {
        return false;
      }
      double number = 0.0;
      if (!readNumberField(&item, "gain", number, true, ctx, "mix.ducking")) {
        return false;
      }
      rule.gain = static_cast<float>(number);
      if (!readNumberField(&item, "attack_ms", number, true, ctx, "mix.ducking")) {
        return false;
      }
      if (number < 0.0) {
        return ctx.fail("mix.ducking.attack_ms must be non-negative");
      }
      rule.attackMs = static_cast<float>(number);
      if (!readNumberField(&item, "release_ms", number, true, ctx, "mix.ducking")) {
        return false;
      }
      if (number < 0.0) {
        return ctx.fail("mix.ducking.release_ms must be non-negative");
      }
      rule.releaseMs = static_cast<float>(number);
      if (!readNumberField(&item, "priority", number, true, ctx, "mix.ducking")) {
        return false;
      }
      if (std::floor(number) != number || number < static_cast<double>(INT32_MIN) ||
          number > static_cast<double>(INT32_MAX)) {
        return ctx.fail("mix.ducking.priority must be an integer");
      }
      rule.priority = static_cast<int>(number);
      parsed.mix_.ducking.push_back(std::move(rule));
    }
  }
  if (parsed.mix_.fadeQuantumFrames == 0) {
    parsed.mix_.fadeQuantumFrames = 64;
  }
  if (parsed.mix_.sampleRate == 0) {
    parsed.mix_.sampleRate = 48000;
  }

  // ---- sound classes
  if (const JsonValue* sc = root.find("sound_classes"); sc != nullptr) {
    if (!sc->isObject()) {
      return ctx.fail("manifest: 'sound_classes' must be an object");
    }
    for (const auto& entry : sc->object) {
      if (!entry.second.isObject()) {
        return ctx.fail("sound_classes." + entry.first + " must be an object");
      }
      std::string bus;
      if (!readStringField(entry.second, "bus", bus, true, ctx, "sound_classes." + entry.first)) {
        return false;
      }
      parsed.soundClassBuses_[entry.first] = bus;
    }
  }

  // ---- assets
  const JsonValue* assets = root.find("assets");
  if (assets == nullptr || !assets->isObject()) {
    return ctx.fail("manifest: missing object 'assets'");
  }
  for (const auto& entry : assets->object) {
    const std::string& id = entry.first;
    const JsonValue& value = entry.second;
    if (!value.isObject()) {
      return ctx.fail("assets." + id + " must be an object");
    }
    CueAssetInfo info;
    info.id = id;
    const size_t slash = id.find('/');
    if (slash == std::string::npos || slash == 0 || slash + 1 >= id.size()) {
      return ctx.fail("assets: invalid asset id '" + id + "'");
    }
    info.name = id.substr(slash + 1);
    if (!readStringField(value, "cat", info.category, true, ctx, "assets." + id) ||
        !readStringField(value, "fam", info.family, true, ctx, "assets." + id) ||
        !readStringField(value, "prio", info.priority, true, ctx, "assets." + id) ||
        !readStringField(value, "conf", info.confidence, true, ctx, "assets." + id)) {
      return false;
    }
    if (info.category != "bgm" && info.category != "se" && info.category != "me" &&
        info.category != "voice") {
      return ctx.fail("assets." + id + ": unsupported category '" + info.category + "'");
    }
    info.bus = busForCategory(info.category);
    info.priorityScore = priorityScoreFor(info.priority);
    std::vector<std::string> flags;
    if (!readStringArray(value, "flags", flags, false, ctx, "assets." + id)) {
      return false;
    }
    for (const std::string& flag : flags) {
      if (flag == "loop") {
        info.defaultLoop = true;
      }
    }
    parsed.assets_.emplace(id, std::move(info));
  }

  // ---- name collisions / families / controls
  if (!readStringListMap(root, "name_collisions", parsed.nameCollisions_, ctx, false) ||
      !readStringListMap(root, "bgm_families", parsed.bgmFamilies_, ctx, false) ||
      !readStringListMap(root, "se_numbered_groups", parsed.seNumberedGroups_, ctx, false)) {
    return false;
  }
  if (const JsonValue* controls = root.find("controls"); controls != nullptr) {
    if (!controls->isObject()) {
      return ctx.fail("manifest: 'controls' must be an object");
    }
    for (const auto& entry : controls->object) {
      if (!entry.second.isObject()) {
        return ctx.fail("controls." + entry.first + " must be an object");
      }
      std::string kind;
      if (!readStringField(entry.second, "kind", kind, true, ctx, "controls." + entry.first)) {
        return false;
      }
      parsed.controls_[entry.first] = kind;
    }
  }

  // ---- cues
  const JsonValue* cues = root.find("cues");
  if (cues == nullptr || !cues->isObject()) {
    return ctx.fail("manifest: missing object 'cues'");
  }
  for (const auto& entry : cues->object) {
    const std::string& name = entry.first;
    const JsonValue& value = entry.second;
    if (!value.isObject()) {
      return ctx.fail("cues." + name + " must be an object");
    }
    const std::string where = "cues." + name;
    CueDefinition def;
    def.name = name;
    if (!readStringField(value, "src", def.source, true, ctx, where) ||
        !readStringField(value, "cat", def.category, true, ctx, where)) {
      return false;
    }
    if (def.source == "SC") {
      def.kind = "sound_cue";
      if (!readStringField(value, "bus", def.bus, false, ctx, where) ||
          !readStringField(value, "mode", def.mode, true, ctx, where) ||
          !readStringArray(value, "variants", def.variants, true, ctx, where) ||
          !readStringArray(value, "nodes", def.nodes, false, ctx, where) ||
          !readStringArray(value, "switch", def.switchParams, false, ctx, where) ||
          !readStringArray(value, "cs_refs", def.csRefs, false, ctx, where)) {
        return false;
      }
      if (def.bus.empty()) {
        def.bus = busForCategory(def.category);
      }
      if (def.variants.empty()) {
        return ctx.fail(where + ": SoundCue must have at least one variant");
      }
      for (const std::string& variant : def.variants) {
        if (parsed.assets_.find(variant) == parsed.assets_.end()) {
          return ctx.fail(where + ": unknown variant asset '" + variant + "'");
        }
      }
    } else if (def.source == "CS") {
      def.kind = "event_script";
      if (!readStringField(value, "pkg", def.package, false, ctx, where)) {
        return false;
      }
      const JsonValue* refs = value.find("refs");
      if (refs == nullptr || !refs->isObject()) {
        return ctx.fail(where + ": missing object 'refs'");
      }
      if (!readStringArray(*refs, "bgm", def.refs.bgm, true, ctx, where + ".refs") ||
          !readStringArray(*refs, "se", def.refs.se, true, ctx, where + ".refs") ||
          !readStringArray(*refs, "me", def.refs.me, true, ctx, where + ".refs") ||
          !readStringArray(*refs, "voice", def.refs.voice, true, ctx, where + ".refs") ||
          !readStringArray(value, "cues", def.refs.cues, false, ctx, where)) {
        return false;
      }
      const auto checkAssets = [&](const std::vector<std::string>& list) -> bool {
        for (const std::string& id : list) {
          if (parsed.assets_.find(id) == parsed.assets_.end()) {
            return ctx.fail(where + ": references unknown asset '" + id + "'");
          }
        }
        return true;
      };
      if (!checkAssets(def.refs.bgm) || !checkAssets(def.refs.se) || !checkAssets(def.refs.me) ||
          !checkAssets(def.refs.voice)) {
        return false;
      }
    } else {
      return ctx.fail(where + ": unsupported cue src '" + def.source + "'");
    }
    parsed.cues_.emplace(name, std::move(def));
  }
  // Nested SoundCue references are validated after all cues are loaded (CS_*
  // entries sort before SC_* entries in the JSON map).
  for (const auto& entry : parsed.cues_) {
    for (const std::string& nested : entry.second.refs.cues) {
      const CueDefinition* target = parsed.findCue(nested);
      if (target == nullptr || !target->isSoundCue()) {
        return ctx.fail("cues." + entry.first + ": references unknown SoundCue '" + nested + "'");
      }
    }
  }

  // ---- unresolved
  if (const JsonValue* unresolved = root.find("unresolved"); unresolved != nullptr) {
    if (!unresolved->isObject()) {
      return ctx.fail("manifest: 'unresolved' must be an object");
    }
    if (!readStringArray(*unresolved, "unreferenced_assets", parsed.unreferencedAssets_, false,
                         ctx, "unresolved") ||
        !readStringArray(*unresolved, "unresolved_sound_class", parsed.unresolvedSoundClass_,
                         false, ctx, "unresolved") ||
        !readStringArray(*unresolved, "unmapped_waves", parsed.unmappedWaves_, false, ctx,
                         "unresolved")) {
      return false;
    }
    if (const JsonValue* pending = unresolved->find("pending_conversion");
        pending != nullptr && pending->isObject()) {
      double value = 0.0;
      if (readNumberField(pending, "pending", value, false, ctx, "unresolved.pending_conversion")) {
        parsed.summary_.pendingConversion = static_cast<uint64_t>(value);
      }
    }
  }

  // Build bare-name lookup after all assets are final.
  parsed.assetsByName_.clear();
  for (const auto& entry : parsed.assets_) {
    parsed.assetsByName_[entry.second.name].push_back(entry.first);
  }

  *this = std::move(parsed);
  return true;
}

const CueAssetInfo* CueManifest::findAsset(std::string_view id) const noexcept {
  const auto it = assets_.find(std::string(id));
  return it == assets_.end() ? nullptr : &it->second;
}

std::vector<const CueAssetInfo*> CueManifest::findAssetsByName(std::string_view name) const {
  std::vector<const CueAssetInfo*> out;
  const auto it = assetsByName_.find(std::string(name));
  if (it == assetsByName_.end()) {
    return out;
  }
  out.reserve(it->second.size());
  for (const std::string& id : it->second) {
    const auto assetIt = assets_.find(id);
    if (assetIt != assets_.end()) {
      out.push_back(&assetIt->second);
    }
  }
  return out;
}

const CueDefinition* CueManifest::findCue(std::string_view name) const noexcept {
  const auto it = cues_.find(std::string(name));
  return it == cues_.end() ? nullptr : &it->second;
}

std::vector<const CueAssetInfo*> CueManifest::assetsByCategory(std::string_view category) const {
  std::vector<const CueAssetInfo*> out;
  for (const auto& entry : assets_) {
    if (entry.second.category == category) {
      out.push_back(&entry.second);
    }
  }
  return out;
}

std::vector<std::string> CueManifest::resolveCueAssets(std::string_view cueName) const {
  std::vector<std::string> out;
  const CueDefinition* cue = findCue(cueName);
  if (cue == nullptr) {
    return out;
  }
  const auto addUnique = [&out](const std::string& id) {
    for (const std::string& existing : out) {
      if (existing == id) {
        return;
      }
    }
    out.push_back(id);
  };
  if (cue->isSoundCue()) {
    for (const std::string& id : cue->variants) {
      addUnique(id);
    }
    return out;
  }
  for (const auto* list : {&cue->refs.bgm, &cue->refs.se, &cue->refs.me, &cue->refs.voice}) {
    for (const std::string& id : *list) {
      addUnique(id);
    }
  }
  for (const std::string& nestedName : cue->refs.cues) {
    if (const CueDefinition* nested = findCue(nestedName); nested != nullptr &&
        nested->isSoundCue()) {
      for (const std::string& id : nested->variants) {
        addUnique(id);
      }
    }
  }
  return out;
}

} // namespace dg::audio
