# fix05 agent-35 — PS4-only sources host syntax check and console status

The PS4-only files touched by this fix (`src/ps4_app/ps4_runtime_ports.cpp`,
`src/ps4_app/ps4_entry.cpp`) are compiled only for `DG_TARGET_PS4` and are not
part of any host library/test target. Both were parsed against the real project
headers on this Windows host with MinGW g++ 14.2.0 (no Orbis SDK headers
needed for syntax-only; this is not an Orbis compile/link and executes no
console code):

```text
$ g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1 -DDG_PLATFORM_PS4=1 \
    -DDG_PLATFORM_WINDOWS=0 -DDG_PLATFORM_LINUX=0 -Isrc \
    src/ps4_app/ps4_entry.cpp
EXIT=0

$ g++ -std=c++20 -fsyntax-only -DDG_TARGET_PS4=1 -DDG_PLATFORM_PS4=1 \
    -DDG_PLATFORM_WINDOWS=0 -DDG_PLATFORM_LINUX=0 -Isrc -Isrc/video \
    -I<each src/**/include directory> \
    src/ps4_app/ps4_runtime_ports.cpp
EXIT=0
```

This confirms the new declarations/definitions/lambdas compile:
- `Ps4RuntimePorts::pollBootSkipRequest()` declaration
  (`ps4_runtime_ports.h`) and definition (`ps4_runtime_ports.cpp`) calling
  `impl_->input->poll()` / `impl_->input->state()` /
  `bootLogoSkipRequested(...)` and `dg::core::log_info("boot", ...)`;
- `engine.config().boot_logo_skip_requested = [&ports]{ return
  ports.pollBootSkipRequest(); };` in `ps4_entry.cpp`;
- `RuntimeEngineConfig::boot_logo_skip_requested` and
  `RuntimeEngineStatus::boot_{logo,notice}_skips` / `boot_ignored_inputs` are
  host-compiled and exercised by `dg_ps4_boot_logo_skip_tests`.

## Console status: PENDING

No OpenOrbis toolchain and no PS4 hardware exist on this RDP, so the following
are **CONSOLE-PENDING** (not claimed verified):
- Orbis compilation/linking of the edited `ps4_entry.cpp` / `ps4_runtime_ports.cpp`;
- live DualShock 4 polling inside the synchronous boot slice on hardware
  (`Ps4InputIntegration::poll()` at 60 Hz during boot, Confirm/Cancel mapping);
- whether a real pad press during the 40.54 s OP actually routes to the title
  on the PS4 build (host proof is the fake decode + real original OpenH264
  engine test through the same `RuntimeEngineConfig::boot_logo_skip_requested`
  seam and `VideoServiceBootLogoBackend`).
