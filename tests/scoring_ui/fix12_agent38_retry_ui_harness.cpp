// fix12 agent-38: stdin-driven differential harness for the scoring_ui copy of
// GetRetryOpenLevelOptions (original exe 0x144e65a70, FastCall thunk).
//
// The shipped tree carries TWO independent C++ implementations of the F6
// contract: src/gameplay/scoring_recovered.cpp (the gameplay/session source of
// truth) and src/scoring_ui/recovered_result_composition.cpp (the r17 result
// UI copy).  The gameplay copy can be driven through
// dg_p16_agent5_scoring_conformance; this tiny harness exposes the scoring_ui
// copy with the same inputs so tools/parity/fix12_agent38_retry_cpp_vs_exe.py
// can differential-test BOTH against the Unicorn-emulated original exe across
// the full 192-row canonical grid and 1600-row extended edge grid.
//
// Input (stdin, one row per line, 8 whitespace-separated fields):
//   <id> <has_gi> <has_subsystem> <f3f0> <f1b7> <f1d4> <f1b5> <demo>
// Output (stdout, one row per line):
//   <id>\t<result string>
// Exit codes: 0 ok, 2 malformed input row / stream error.
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>

#include "scoring_ui/recovered_result_composition.h"

int main() {
  std::ios::sync_with_stdio(false);
  std::string line;
  std::size_t rows = 0;
  while (std::getline(std::cin, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line.empty()) continue;
    std::istringstream in(line);
    std::string id;
    long long has_gi = 0, has_sub = 0, f3f0 = 0, f1b7 = 0, f1d4 = 0, f1b5 = 0,
              demo = 0;
    if (!(in >> id >> has_gi >> has_sub >> f3f0 >> f1b7 >> f1d4 >> f1b5 >> demo)) {
      std::cerr << "malformed input row: " << line << "\n";
      return 2;
    }
    const std::string out = dg::scoring_ui::recovered::get_retry_open_level_options(
        has_gi != 0, has_sub != 0, static_cast<std::int32_t>(f3f0),
        static_cast<std::int32_t>(f1b7), static_cast<std::int32_t>(f1d4),
        static_cast<std::int32_t>(f1b5), demo != 0);
    std::cout << id << '\t' << out << '\n';
    ++rows;
  }
  if (!std::cin.eof()) {
    std::cerr << "stdin read error after " << rows << " rows\n";
    return 2;
  }
  std::cout.flush();
  return 0;
}
