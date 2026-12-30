// PS4 input/save smoke payload entry point (task p65).
//
// Built only for DG_TARGET_PS4 as dg_ps4_input_save_smoke; the actual checks
// live in ps4_input_save_smoke.cpp so the same code is exercised by host unit
// tests against the fake SCE glue translation units.
#include "ps4_smoke/ps4_input_save_smoke.hpp"

int main(int argc, char** argv) {
  return dg::ps4smoke::run_smoke_cli(argc, argv, stdout);
}
