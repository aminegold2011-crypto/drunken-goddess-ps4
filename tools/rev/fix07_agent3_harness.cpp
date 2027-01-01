// fix07 helper agent-3: tiny independent C++ harness linked against the
// candidate tree's built dg::gameplay::rules / data libraries.
//
// It exists so tools/rev/fix07_agent3_verify.py can compare the candidate
// WeightScaling enum mapping and weight-scaling functions against the real
// original executable function (Unicorn emulation of VA 0x144ded240) and
// against the cooked level data, without relying on the owner's test binary.
//
// Usage:
//   fix07_agent3_harness --describe
//   fix07_agent3_harness < cases.txt
// Case lines (one per line, all integers decimal):
//   S <mode> <alcohol> <max>            -> fam_weight_scaling_multiplier
//   E <mode> <weight_bits_hex> <alcohol> <max> -> fam_skill_entry_effective_weight
//   C <mode> <weight_bits_hex> <alcohol> <max> -> fam_combo_effective_weight
// Each result line: "<kind> <float32_bits_hex> <double %.17g>".

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <string>

#include "gameplay/data/model.h"
#include "gameplay/rules/rules.h"

namespace {

std::uint32_t bits_of_double_as_float(double value) {
    const float narrowed = static_cast<float>(value);
    std::uint32_t bits = 0;
    std::memcpy(&bits, &narrowed, sizeof(bits));
    return bits;
}

float float_from_bits(std::uint32_t bits) {
    float value = 0.0f;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

dg::gameplay::data::WeightScaling scaling_from_mode(unsigned long long mode) {
    return static_cast<dg::gameplay::data::WeightScaling>(
        static_cast<unsigned int>(mode & 0xFFFFFFFFull));
}

}  // namespace

int main(int argc, char** argv) {
    using dg::gameplay::data::FamSkillCombo;
    using dg::gameplay::data::FamSkillEntry;
    using dg::gameplay::data::WeightScaling;
    using dg::gameplay::data::weight_scaling_name;
    using dg::gameplay::rules::MainGameRuleData;
    using dg::gameplay::rules::fam_combo_effective_weight;
    using dg::gameplay::rules::fam_skill_entry_effective_weight;
    using dg::gameplay::rules::fam_weight_scaling_multiplier;

    static_assert(static_cast<std::uint8_t>(WeightScaling::None) == 0,
                  "WeightScaling::None must be 0");
    static_assert(static_cast<std::uint8_t>(WeightScaling::FamAlcoholRatio) == 1,
                  "WeightScaling::FamAlcoholRatio must be 1");
    static_assert(
        static_cast<std::uint8_t>(WeightScaling::FamAlcoholHalfDouble) == 2,
        "WeightScaling::FamAlcoholHalfDouble must be 2");

    if (argc > 1 && std::string(argv[1]) == "--describe") {
        const WeightScaling values[] = {WeightScaling::None,
                                        WeightScaling::FamAlcoholRatio,
                                        WeightScaling::FamAlcoholHalfDouble};
        for (const WeightScaling value : values) {
            std::printf("enum %u %s\n",
                        static_cast<unsigned int>(
                            static_cast<std::uint8_t>(value)),
                        weight_scaling_name(value));
        }
        return 0;
    }

    char kind = 0;
    while (std::cin >> kind) {
        if (kind == 'S') {
            unsigned long long mode = 0;
            long long alcohol = 0;
            long long max = 0;
            if (!(std::cin >> mode >> alcohol >> max)) return 2;
            const double result = fam_weight_scaling_multiplier(
                scaling_from_mode(mode), static_cast<int>(alcohol),
                static_cast<int>(max));
            std::printf("S %08x %.17g\n", bits_of_double_as_float(result),
                        result);
        } else if (kind == 'E' || kind == 'C') {
            unsigned long long mode = 0;
            std::uint32_t weight_bits = 0;
            long long alcohol = 0;
            long long max = 0;
            if (!(std::cin >> mode >> std::hex >> weight_bits >> std::dec >>
                  alcohol >> max)) {
                return 2;
            }
            const double weight =
                static_cast<double>(float_from_bits(weight_bits));
            double result = 0.0;
            if (kind == 'E') {
                FamSkillEntry entry;
                entry.weight = weight;
                entry.weight_scaling = scaling_from_mode(mode);
                result = fam_skill_entry_effective_weight(
                    entry, static_cast<int>(alcohol), static_cast<int>(max));
            } else {
                FamSkillCombo combo;
                combo.weight = weight;
                combo.weight_scaling = scaling_from_mode(mode);
                MainGameRuleData rule;
                result = fam_combo_effective_weight(
                    rule, combo, false, static_cast<int>(alcohol),
                    static_cast<int>(max));
            }
            std::printf("%c %08x %.17g\n", kind, bits_of_double_as_float(result),
                        result);
        } else {
            return 3;
        }
    }
    return 0;
}
