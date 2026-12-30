// Scenario JSON parser for the p75 boot harness (data/config/
// boot_harness_scenarios.json, schema dgps4.boot_harness_scenarios/1).
#include "boot_harness/boot_harness.h"

#include <cctype>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "input/mappings.hpp"

namespace dg::boot_harness {
namespace {

struct Json {
    enum class Kind { Null, Bool, Number, String, Array, Object };

    Kind kind = Kind::Null;
    bool boolean = false;
    double number = 0.0;
    bool is_integer = false;
    long long integer = 0;
    std::string text;
    std::vector<Json> array;
    std::map<std::string, Json> object;

    const Json* find(const std::string& key) const {
        if (kind != Kind::Object) return nullptr;
        const auto it = object.find(key);
        return it == object.end() ? nullptr : &it->second;
    }
};

class JsonParser {
public:
    explicit JsonParser(const std::string& input) : input_(input) {}

    bool parse(Json* out, std::string* error) {
        skip_ws();
        if (!parse_value(out, 0)) {
            if (error != nullptr) *error = error_;
            return false;
        }
        skip_ws();
        if (pos_ != input_.size()) {
            if (error != nullptr) {
                *error = "trailing characters at offset " + std::to_string(pos_);
            }
            return false;
        }
        return true;
    }

private:
    void skip_ws() {
        while (pos_ < input_.size()) {
            const unsigned char c = static_cast<unsigned char>(input_[pos_]);
            if (c == ' ' || c == '\t' || c == '\n' || c == '\r') {
                ++pos_;
            } else {
                break;
            }
        }
    }

    bool fail(const std::string& message) {
        if (error_.empty()) {
            error_ = message + " at offset " + std::to_string(pos_);
        }
        return false;
    }

    bool parse_value(Json* out, int depth) {
        if (depth > 64) return fail("JSON nesting too deep");
        skip_ws();
        if (pos_ >= input_.size()) return fail("unexpected end of JSON");
        const char c = input_[pos_];
        if (c == '{') return parse_object(out, depth);
        if (c == '[') return parse_array(out, depth);
        if (c == '"') {
            out->kind = Json::Kind::String;
            return parse_string(&out->text);
        }
        if (c == 't') {
            if (input_.compare(pos_, 4, "true") != 0) return fail("invalid literal");
            pos_ += 4;
            out->kind = Json::Kind::Bool;
            out->boolean = true;
            return true;
        }
        if (c == 'f') {
            if (input_.compare(pos_, 5, "false") != 0) return fail("invalid literal");
            pos_ += 5;
            out->kind = Json::Kind::Bool;
            out->boolean = false;
            return true;
        }
        if (c == 'n') {
            if (input_.compare(pos_, 4, "null") != 0) return fail("invalid literal");
            pos_ += 4;
            out->kind = Json::Kind::Null;
            return true;
        }
        if (c == '-' || (c >= '0' && c <= '9')) return parse_number(out);
        return fail("unexpected character in JSON");
    }

    bool parse_object(Json* out, int depth) {
        out->kind = Json::Kind::Object;
        ++pos_;  // '{'
        skip_ws();
        if (pos_ < input_.size() && input_[pos_] == '}') {
            ++pos_;
            return true;
        }
        while (true) {
            skip_ws();
            if (pos_ >= input_.size() || input_[pos_] != '"') {
                return fail("expected object key string");
            }
            std::string key;
            if (!parse_string(&key)) return false;
            skip_ws();
            if (pos_ >= input_.size() || input_[pos_] != ':') {
                return fail("expected ':' after object key");
            }
            ++pos_;
            Json value;
            if (!parse_value(&value, depth + 1)) return false;
            if (out->object.count(key) != 0) {
                return fail("duplicate object key '" + key + "'");
            }
            out->object.emplace(std::move(key), std::move(value));
            skip_ws();
            if (pos_ >= input_.size()) return fail("unterminated object");
            if (input_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (input_[pos_] == '}') {
                ++pos_;
                return true;
            }
            return fail("expected ',' or '}' in object");
        }
    }

    bool parse_array(Json* out, int depth) {
        out->kind = Json::Kind::Array;
        ++pos_;  // '['
        skip_ws();
        if (pos_ < input_.size() && input_[pos_] == ']') {
            ++pos_;
            return true;
        }
        while (true) {
            Json value;
            if (!parse_value(&value, depth + 1)) return false;
            out->array.push_back(std::move(value));
            skip_ws();
            if (pos_ >= input_.size()) return fail("unterminated array");
            if (input_[pos_] == ',') {
                ++pos_;
                continue;
            }
            if (input_[pos_] == ']') {
                ++pos_;
                return true;
            }
            return fail("expected ',' or ']' in array");
        }
    }

    bool parse_number(Json* out) {
        const std::size_t start = pos_;
        if (input_[pos_] == '-') ++pos_;
        bool is_float = false;
        while (pos_ < input_.size() && std::isdigit(static_cast<unsigned char>(input_[pos_]))) {
            ++pos_;
        }
        if (pos_ < input_.size() && input_[pos_] == '.') {
            is_float = true;
            ++pos_;
            while (pos_ < input_.size() &&
                   std::isdigit(static_cast<unsigned char>(input_[pos_]))) {
                ++pos_;
            }
        }
        if (pos_ < input_.size() && (input_[pos_] == 'e' || input_[pos_] == 'E')) {
            is_float = true;
            ++pos_;
            if (pos_ < input_.size() && (input_[pos_] == '+' || input_[pos_] == '-')) ++pos_;
            while (pos_ < input_.size() &&
                   std::isdigit(static_cast<unsigned char>(input_[pos_]))) {
                ++pos_;
            }
        }
        const std::string token = input_.substr(start, pos_ - start);
        if (token.empty() || token == "-") return fail("invalid number");
        out->kind = Json::Kind::Number;
        char* end = nullptr;
        if (!is_float) {
            const long long value = std::strtoll(token.c_str(), &end, 10);
            if (end != nullptr && *end == '\0') {
                out->is_integer = true;
                out->integer = value;
                out->number = static_cast<double>(value);
                return true;
            }
        }
        const double value = std::strtod(token.c_str(), &end);
        if (end == nullptr || *end != '\0' || !std::isfinite(value)) {
            return fail("invalid number '" + token + "'");
        }
        out->number = value;
        return true;
    }

    static void append_utf8(std::string& out, unsigned long cp) {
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

    bool parse_hex4(unsigned long* out) {
        if (pos_ + 4 > input_.size()) return fail("truncated \\u escape");
        unsigned long value = 0;
        for (int i = 0; i < 4; ++i) {
            const char c = input_[pos_ + static_cast<std::size_t>(i)];
            value <<= 4;
            if (c >= '0' && c <= '9') value |= static_cast<unsigned long>(c - '0');
            else if (c >= 'a' && c <= 'f') value |= static_cast<unsigned long>(c - 'a' + 10);
            else if (c >= 'A' && c <= 'F') value |= static_cast<unsigned long>(c - 'A' + 10);
            else return fail("invalid \\u escape");
        }
        pos_ += 4;
        *out = value;
        return true;
    }

    bool parse_string(std::string* out) {
        out->clear();
        ++pos_;  // opening quote
        while (pos_ < input_.size()) {
            const unsigned char c = static_cast<unsigned char>(input_[pos_++]);
            if (c == '"') return true;
            if (c < 0x20) return fail("control character in string");
            if (c != '\\') {
                out->push_back(static_cast<char>(c));
                continue;
            }
            if (pos_ >= input_.size()) return fail("unterminated escape");
            const char esc = input_[pos_++];
            switch (esc) {
                case '"': out->push_back('"'); break;
                case '\\': out->push_back('\\'); break;
                case '/': out->push_back('/'); break;
                case 'b': out->push_back('\b'); break;
                case 'f': out->push_back('\f'); break;
                case 'n': out->push_back('\n'); break;
                case 'r': out->push_back('\r'); break;
                case 't': out->push_back('\t'); break;
                case 'u': {
                    unsigned long cp = 0;
                    if (!parse_hex4(&cp)) return false;
                    if (cp >= 0xD800 && cp <= 0xDBFF) {
                        if (pos_ + 2 > input_.size() || input_[pos_] != '\\' ||
                            input_[pos_ + 1] != 'u') {
                            return fail("missing low surrogate");
                        }
                        pos_ += 2;
                        unsigned long low = 0;
                        if (!parse_hex4(&low)) return false;
                        if (low < 0xDC00 || low > 0xDFFF) return fail("invalid low surrogate");
                        cp = 0x10000 + ((cp - 0xD800) << 10) + (low - 0xDC00);
                    } else if (cp >= 0xDC00 && cp <= 0xDFFF) {
                        return fail("unexpected low surrogate");
                    }
                    append_utf8(*out, cp);
                    break;
                }
                default: return fail("invalid escape sequence");
            }
        }
        return fail("unterminated string");
    }

    const std::string& input_;
    std::size_t pos_ = 0;
    std::string error_;
};

bool starts_with_id_char(char c) {
    return std::isalnum(static_cast<unsigned char>(c)) != 0;
}

bool valid_scenario_name(const std::string& name) {
    if (name.empty() || name.size() > 96) return false;
    if (!starts_with_id_char(name[0])) return false;
    for (char c : name) {
        const bool ok = std::isalnum(static_cast<unsigned char>(c)) != 0 || c == '_' ||
                        c == '.' || c == ':' || c == '/' || c == '-';
        if (!ok) return false;
    }
    return true;
}

bool valid_key_name(const std::string& name) {
    for (int i = 0; i < static_cast<int>(dg::input::Key::Count); ++i) {
        if (name == dg::input::key_name(static_cast<dg::input::Key>(i))) return true;
    }
    return false;
}

bool get_bool(const Json& obj, const char* key, bool fallback, bool* out,
              std::string* error, const std::string& ctx) {
    const Json* value = obj.find(key);
    if (value == nullptr) {
        *out = fallback;
        return true;
    }
    if (value->kind != Json::Kind::Bool) {
        *error = ctx + ": '" + key + "' must be a boolean";
        return false;
    }
    *out = value->boolean;
    return true;
}

bool get_int(const Json& obj, const char* key, long long fallback, long long minimum,
             long long maximum, long long* out, std::string* error,
             const std::string& ctx) {
    const Json* value = obj.find(key);
    if (value == nullptr) {
        *out = fallback;
        return true;
    }
    if (value->kind != Json::Kind::Number || !value->is_integer) {
        *error = ctx + ": '" + key + "' must be an integer";
        return false;
    }
    if (value->integer < minimum || value->integer > maximum) {
        *error = ctx + ": '" + key + "' out of range [" + std::to_string(minimum) + ", " +
                 std::to_string(maximum) + "]";
        return false;
    }
    *out = value->integer;
    return true;
}

bool get_string(const Json& obj, const char* key, std::string* out, std::string* error,
                const std::string& ctx) {
    const Json* value = obj.find(key);
    if (value == nullptr) return true;
    if (value->kind != Json::Kind::String) {
        *error = ctx + ": '" + key + "' must be a string";
        return false;
    }
    *out = value->text;
    return true;
}

bool parse_seed(const Json& root, ScenarioSeed* seed, std::string* error,
                const std::string& ctx) {
    const Json* obj = root.find("seed");
    if (obj == nullptr) return true;
    if (obj->kind != Json::Kind::Object) {
        *error = ctx + ": 'seed' must be an object";
        return false;
    }
    if (!get_bool(*obj, "has_played_boot_flow", false, &seed->has_played_boot_flow, error, ctx)) {
        return false;
    }
    if (!get_bool(*obj, "has_saved_language", false, &seed->has_saved_language, error, ctx)) {
        return false;
    }
    if (!get_string(*obj, "language_code", &seed->language_code, error, ctx)) return false;
    if (!get_bool(*obj, "has_game_save", false, &seed->has_game_save, error, ctx)) return false;
    return true;
}

bool parse_options(const Json& root, ScenarioOptions* options, std::string* error,
                   const std::string& ctx) {
    const Json* obj = root.find("options");
    if (obj == nullptr) return true;
    if (obj->kind != Json::Kind::Object) {
        *error = ctx + ": 'options' must be an object";
        return false;
    }
    if (!get_bool(*obj, "skip_splash", false, &options->skip_splash, error, ctx)) return false;
    if (!get_bool(*obj, "replay_boot_flow", false, &options->replay_boot_flow, error, ctx)) {
        return false;
    }
    if (!get_bool(*obj, "memory_save", true, &options->memory_save, error, ctx)) return false;
    if (!get_string(*obj, "system_language", &options->system_language, error, ctx)) {
        return false;
    }
    if (!get_bool(*obj, "no_language_select", false, &options->no_language_select, error,
                  ctx)) {
        return false;
    }
    return true;
}

bool parse_steps(const Json& root, std::vector<ScriptStep>* steps, std::string* error,
                 const std::string& ctx) {
    const Json* arr = root.find("steps");
    if (arr == nullptr || arr->kind != Json::Kind::Array) {
        *error = ctx + ": 'steps' must be an array";
        return false;
    }
    if (arr->array.empty()) {
        *error = ctx + ": 'steps' must not be empty";
        return false;
    }
    int index = 0;
    for (const Json& item : arr->array) {
        const std::string step_ctx = ctx + ".steps[" + std::to_string(index) + "]";
        ++index;
        if (item.kind != Json::Kind::Object) {
            *error = step_ctx + ": step must be an object";
            return false;
        }
        ScriptStep step;
        const Json* wait = item.find("wait");
        if (wait == nullptr || wait->kind != Json::Kind::String) {
            *error = step_ctx + ": 'wait' must be a phase name string";
            return false;
        }
        step.wait_state = wait->text;
        if (phase_from_name(step.wait_state) == Phase::None) {
            *error = step_ctx + ": unknown wait state '" + step.wait_state + "'";
            return false;
        }
        if (!get_string(item, "wait_focus", &step.wait_focus, error, step_ctx)) return false;
        if (!get_string(item, "note", &step.note, error, step_ctx)) return false;
        const Json* keys = item.find("keys");
        if (keys != nullptr) {
            if (keys->kind != Json::Kind::Array) {
                *error = step_ctx + ": 'keys' must be an array of strings";
                return false;
            }
            for (const Json& key : keys->array) {
                if (key.kind != Json::Kind::String) {
                    *error = step_ctx + ": 'keys' entries must be strings";
                    return false;
                }
                if (!valid_key_name(key.text)) {
                    *error = step_ctx + ": unknown key name '" + key.text + "'";
                    return false;
                }
                step.keys.push_back(key.text);
            }
        }
        long long value = 0;
        if (!get_int(item, "min_ticks", 0, 0, 100000000, &value, error, step_ctx)) return false;
        step.min_ticks = static_cast<int>(value);
        if (!get_int(item, "timeout_ticks", 4000, 1, 100000000, &value, error, step_ctx)) {
            return false;
        }
        step.timeout_ticks = static_cast<int>(value);
        if (!get_int(item, "hold_frames", 2, 1, 1000, &value, error, step_ctx)) return false;
        step.hold_frames = static_cast<int>(value);
        if (!get_int(item, "gap_frames", 1, 0, 1000, &value, error, step_ctx)) return false;
        step.gap_frames = static_cast<int>(value);
        if (step.note.size() > 160) {
            *error = step_ctx + ": 'note' exceeds 160 characters";
            return false;
        }
        steps->push_back(std::move(step));
    }
    return true;
}

}  // namespace

bool parse_scenarios_json(const std::string& json_text, std::vector<Scenario>* out,
                          std::string* error) {
    if (error != nullptr) error->clear();
    if (out == nullptr) {
        if (error != nullptr) *error = "out must not be null";
        return false;
    }
    out->clear();
    Json root;
    std::string parse_error;
    JsonParser parser(json_text);
    if (!parser.parse(&root, &parse_error)) {
        if (error != nullptr) *error = "scenario JSON: " + parse_error;
        return false;
    }
    if (root.kind != Json::Kind::Object) {
        if (error != nullptr) *error = "scenario JSON: root must be an object";
        return false;
    }
    std::string schema;
    if (!get_string(root, "schema", &schema, error, "scenarios")) return false;
    if (schema != kScenarioSchema) {
        if (error != nullptr) {
            *error = "scenario JSON: schema must be '" + std::string(kScenarioSchema) +
                     "' (got '" + schema + "')";
        }
        return false;
    }
    const Json* arr = root.find("scenarios");
    if (arr == nullptr || arr->kind != Json::Kind::Array) {
        if (error != nullptr) *error = "scenario JSON: 'scenarios' must be an array";
        return false;
    }
    std::vector<Scenario> parsed;
    int index = 0;
    for (const Json& item : arr->array) {
        const std::string ctx = "scenarios[" + std::to_string(index) + "]";
        ++index;
        if (item.kind != Json::Kind::Object) {
            if (error != nullptr) *error = ctx + ": scenario must be an object";
            return false;
        }
        Scenario scenario;
        const Json* name = item.find("name");
        if (name == nullptr || name->kind != Json::Kind::String) {
            if (error != nullptr) *error = ctx + ": 'name' must be a string";
            return false;
        }
        scenario.name = name->text;
        if (!valid_scenario_name(scenario.name)) {
            if (error != nullptr) *error = ctx + ": invalid scenario name '" + scenario.name + "'";
            return false;
        }
        for (const Scenario& existing : parsed) {
            if (existing.name == scenario.name) {
                if (error != nullptr) *error = ctx + ": duplicate scenario name '" + scenario.name + "'";
                return false;
            }
        }
        if (!get_string(item, "description", &scenario.description, error, ctx)) return false;
        if (scenario.description.size() > 400) {
            if (error != nullptr) *error = ctx + ": 'description' exceeds 400 characters";
            return false;
        }
        if (!parse_seed(item, &scenario.seed, error, ctx)) return false;
        if (!parse_options(item, &scenario.options, error, ctx)) return false;
        if (!parse_steps(item, &scenario.steps, error, ctx)) return false;
        parsed.push_back(std::move(scenario));
    }
    *out = std::move(parsed);
    return true;
}

bool load_scenarios_from_repo(const std::string& repo_root, std::vector<Scenario>* out,
                              std::string* error) {
    if (error != nullptr) error->clear();
    namespace fs = std::filesystem;
    const fs::path path =
        fs::path(repo_root.empty() ? "." : repo_root) / kScenariosRelativePath;
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        if (error != nullptr) {
            *error = "cannot read scenario file: " + std::string(kScenariosRelativePath);
        }
        return false;
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    return parse_scenarios_json(buffer.str(), out, error);
}

const Scenario* find_scenario(const std::vector<Scenario>& scenarios,
                              const std::string& name) {
    for (const Scenario& scenario : scenarios) {
        if (scenario.name == name) return &scenario;
    }
    return nullptr;
}

}  // namespace dg::boot_harness
