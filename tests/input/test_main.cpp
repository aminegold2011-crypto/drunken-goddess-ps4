#include <string>

#include "test_framework.hpp"

int main(int argc, char** argv) {
  std::string filter;
  if (argc > 1) {
    filter = argv[1];
  }
  return dgtest::run_all(filter.c_str());
}
