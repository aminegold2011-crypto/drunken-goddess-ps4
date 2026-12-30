// r11 unified host runtime app shell - process entry point.
#include <iostream>

#include "runtime/runtime_app.h"

int main(int argc, char** argv) {
  std::ios::sync_with_stdio(false);
  return dg::app::run_runtime_app(argc, static_cast<const char* const*>(argv),
                                  std::cout, std::cerr);
}
