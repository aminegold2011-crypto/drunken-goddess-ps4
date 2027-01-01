#include <iostream>
#include <string>
#include <string_view>

#include "test_framework.h"

int main(int argc, char** argv) {
  std::string filter;
  bool list_only = false;
  for (int i = 1; i < argc; ++i) {
    const std::string_view arg = argv[i] != nullptr ? std::string_view(argv[i]) : std::string_view();
    if (arg == "--list") {
      list_only = true;
    } else if (arg == "--filter") {
      if (i + 1 >= argc || argv[i + 1] == nullptr) {
        std::cerr << "error: --filter requires a value\n";
        return 2;
      }
      filter = argv[++i];
    } else if (arg.rfind("--filter=", 0) == 0) {
      filter = std::string(arg.substr(9));
    } else {
      std::cerr << "error: unknown test argument: " << arg << "\n";
      return 2;
    }
  }
  if (list_only) {
    for (const dg::test::TestCase& test_case : dg::test::registry()) {
      std::cout << test_case.name << '\n';
    }
    return 0;
  }
  return dg::test::run_all(filter);
}
