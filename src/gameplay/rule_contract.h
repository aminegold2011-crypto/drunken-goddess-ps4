// Machine-readable rule contract registry for the host search, scoring/result
// and Fam modules (task p72).
//
// Each recovered or still-unresolved mechanic is listed with a stable ID,
// status, implementation entry point, native evidence and remaining unknown.
// Resolved items (NativeResolved) are implemented exactly and no longer have
// host guess hooks; PartiallyResolved items keep a documented hook only for
// the still-unknown input; Unresolved items keep explicit RuleHooks and are
// also listed by the module unresolved_mechanics() tables.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay {

enum class RuleStatus : std::uint8_t {
  NativeResolved = 0,
  DataResolved = 1,
  PartiallyResolved = 2,
  Unresolved = 3,
};

struct RuleContract {
  std::string_view id;
  std::string_view module;  // "search", "scoring" or "fam"
  std::string_view title;
  RuleStatus status = RuleStatus::Unresolved;
  // Native entry point(s) / helper address(es) in the shipping exe, or "-".
  std::string_view native_va;
  // C++ implementation or explicit unresolved hook point.
  std::string_view implementation;
  // Repo evidence files plus the direct observation used.
  std::string_view evidence;
  // Empty when fully resolved; otherwise the precise open question.
  std::string_view remaining_unknown;
};

const char* rule_status_name(RuleStatus status);

const std::vector<RuleContract>& rule_contracts();
const RuleContract* find_rule_contract(std::string_view id);

// Deterministic compact JSON for CI/regression hashing. Key order is fixed:
// id, module, title, status, native_va, implementation, evidence,
// remaining_unknown.
std::string rule_contracts_json();

// Count of entries per status, indexed by static_cast<int>(RuleStatus).
std::vector<std::size_t> rule_contract_status_counts();

}  // namespace dg::gameplay
