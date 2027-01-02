add_library(dg_core STATIC
  core/version.cpp
  core/log.cpp
  core/cli.cpp
  core/selftest.cpp
  core/telemetry.cpp
  core/app_telemetry.cpp
)
add_library(dg::core ALIAS dg_core)

target_include_directories(dg_core PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_definitions(dg_core PUBLIC
  DG_VERSION_MAJOR=${PROJECT_VERSION_MAJOR}
  DG_VERSION_MINOR=${PROJECT_VERSION_MINOR}
  DG_VERSION_PATCH=${PROJECT_VERSION_PATCH}
  DG_VERSION_STRING="${PROJECT_VERSION}"
)
if(DG_TARGET_PS4)
  target_compile_definitions(dg_core PUBLIC DG_TARGET_PS4=1)
endif()
if(WIN32)
  target_compile_definitions(dg_core PRIVATE _CRT_SECURE_NO_WARNINGS)
endif()
# Telemetry uses d02 paths/threading/timer primitives.
target_link_libraries(dg_core PUBLIC dg_warnings dg_platform)

add_executable(drunken_goddess)
if(DG_TARGET_PS4)
  # s12: PS4 entry point driving the runtime facade + concrete PS4 ports.
  # Host builds keep the original main.cpp CLI executable.
  # fix04: direct_mmap.cpp is compiled into the executable object list so its
  # strong __mmap/__munmap/__madvise symbols precede -lc on the ld.lld command
  # line; otherwise libc.a is scanned first and pulls its own mmap.lo.o.
  target_sources(drunken_goddess PRIVATE ps4_app/ps4_entry.cpp ps4_app/direct_mmap.cpp)
  target_link_libraries(drunken_goddess PRIVATE dg_ps4_app dg_core)
else()
  target_sources(drunken_goddess PRIVATE main.cpp)
  # dg_ps4_app provides the shared device marker helpers (p29) used by the
  # host --console-commands-check / --simulate-fatal paths; dg_runtime_app
  # drives the real recovered host runtime session in the default run action.
  target_link_libraries(drunken_goddess PRIVATE dg_core dg_ps4_app dg_runtime_app)
endif()

if(DG_TARGET_PS4)
  # PS4 integration hooks: an OpenOrbis/ps4-kit linker script and SDK
  # libraries can be supplied from the toolchain file or the command line.
  if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
    target_link_options(drunken_goddess PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
  endif()
  if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
    target_link_libraries(drunken_goddess PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
  endif()
else()
  install(TARGETS drunken_goddess RUNTIME DESTINATION bin)
endif()

add_library(dg_core_state STATIC
  core/event_queue.cpp
  core/state_machine.cpp
  core/game_loop.cpp
  core/placeholder_states.cpp
  core/headless_host.cpp
)
target_include_directories(dg_core_state PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(dg_core_state PRIVATE dg_warnings)

add_executable(dg_headless_loop host/headless_main.cpp)
target_link_libraries(dg_headless_loop PRIVATE dg_core_state dg_core)

add_library(dg_boot_sequence STATIC
  gameplay/boot_sequence.cpp
)
add_library(dg::gameplay::boot ALIAS dg_boot_sequence)
target_include_directories(dg_boot_sequence PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(dg_boot_sequence PUBLIC dg_core_state PRIVATE dg_warnings)

add_library(dg_bar_rules STATIC
  gameplay/bar_rules.cpp
)
add_library(dg::gameplay::bar ALIAS dg_bar_rules)
target_include_directories(dg_bar_rules PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(dg_bar_rules PRIVATE dg_warnings)

add_executable(dg_telemetry_demo host/telemetry_demo_main.cpp)
target_link_libraries(dg_telemetry_demo PRIVATE dg_core)
if(NOT DG_TARGET_PS4)
  install(TARGETS dg_telemetry_demo RUNTIME DESTINATION bin)
endif()

# r02 EventScript decoded-JSON loader and clean-room VM.
add_subdirectory(story)
