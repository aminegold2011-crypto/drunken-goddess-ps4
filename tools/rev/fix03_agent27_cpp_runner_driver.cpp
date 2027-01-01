// fix03 / agent-27 H3: generic driver over the candidate C++ scoring vector runner.
//
// Reads one request per line from stdin:  <runner>\t<json inputs object>
// Writes one JSON result per line to stdout, produced by
// dg::gameplay::scoring::recovered::run_scoring_vector_json (the same adapter
// exercised by dg_scoring_recovered_tests).  Used to cross-check the compiled
// C++ libdg_scoring behaviour against shipping-exe Unicorn emulation without
// touching the implementation files owned by agent-37.
#include <iostream>
#include <string>

#include "gameplay/scoring_vector_runner.h"

int main() {
  std::ios::sync_with_stdio(false);
  std::cin.tie(nullptr);
  std::string line;
  while (std::getline(std::cin, line)) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
    if (line.empty()) continue;
    const std::size_t tab = line.find('\t');
    if (tab == std::string::npos) {
      std::cout << "{\"error\":\"missing tab separator\"}\n";
      continue;
    }
    const std::string runner = line.substr(0, tab);
    const std::string inputs = line.substr(tab + 1);
    std::string err;
    const std::string out = dg::gameplay::scoring::recovered::run_scoring_vector_json(
        runner, inputs, &err);
    if (out.empty()) {
      std::string esc;
      for (char c : err) {
        if (c == '\\' || c == '"') esc.push_back('\\');
        if (c == '\n' || c == '\r') c = ' ';
        esc.push_back(c);
      }
      std::cout << "{\"error\":\"" << esc << "\"}\n";
    } else {
      std::cout << out << "\n";
    }
  }
  return 0;
}
