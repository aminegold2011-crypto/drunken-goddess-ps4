# Deterministic input replay + trace harness (r07).
# Works from the root build (when dg_core_state / dg_input already exist) and
# standalone via add_subdirectory(src/replay). See tests/replay/CMakeLists.txt.

if(NOT TARGET dg_core_state)
  add_library(dg_core_state STATIC
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/event_queue.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/state_machine.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/game_loop.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/headless_host.cpp
  )
  target_include_directories(dg_core_state PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
  target_compile_features(dg_core_state PUBLIC cxx_std_17)
  if(NOT MSVC)
    target_compile_options(dg_core_state PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endif()

# The built-in replay scenario drives the recovered g06 BootFlow state machine.
# The root build defines dg_boot_sequence in src/CMakeLists.txt; standalone
# replay test builds compile the same source here.
if(NOT TARGET dg_boot_sequence)
  add_library(dg_boot_sequence STATIC
    ${CMAKE_CURRENT_SOURCE_DIR}/../gameplay/boot_sequence.cpp
  )
  target_include_directories(dg_boot_sequence PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
  target_compile_features(dg_boot_sequence PUBLIC cxx_std_17)
  target_link_libraries(dg_boot_sequence PUBLIC dg_core_state)
  if(NOT MSVC)
    target_compile_options(dg_boot_sequence PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endif()

if(NOT TARGET dg_input)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../input ${CMAKE_CURRENT_BINARY_DIR}/dg_input_build)
endif()

# r24 manifest parsing uses the strict JSON reader from dg_text (root build
# already defines dg_text; standalone tests/replay builds it here).
if(NOT TARGET dg_text)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../text ${CMAKE_CURRENT_BINARY_DIR}/dg_text_build)
endif()

add_library(dg_replay STATIC
  src/harness.cpp
  src/player.cpp
  src/recorder.cpp
  src/regression.cpp
  src/replay_codec.cpp
  src/replay_types.cpp
  src/sha256.cpp
  src/shell_adapter.cpp
  src/trace.cpp
)

target_include_directories(dg_replay PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}/include
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/../..>
)
target_compile_features(dg_replay PUBLIC cxx_std_17)
target_link_libraries(dg_replay PUBLIC dg_core_state dg_input PRIVATE dg_text dg_boot_sequence)

# r09 avsync golden scenario support is compiled in when the platform stack
# (dg_avsync) is present; the root build adds src/avsync before src/replay.
if(TARGET dg_avsync)
  target_compile_definitions(dg_replay PRIVATE DG_REPLAY_HAVE_AVSYNC=1)
  target_link_libraries(dg_replay PRIVATE dg_avsync)
endif()

if(MSVC)
  target_compile_options(dg_replay PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_replay PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_executable(dg_replay_cli src/cli_main.cpp)
target_link_libraries(dg_replay_cli PRIVATE dg_replay)
if(MSVC)
  target_compile_options(dg_replay_cli PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_replay_cli PRIVATE -Wall -Wextra -Wpedantic)
endif()
set_target_properties(dg_replay_cli PROPERTIES OUTPUT_NAME dg_replay)

# r24 standalone replay/regression golden corpus runner.
add_executable(dg_regression_runner src/regression_main.cpp)
target_link_libraries(dg_regression_runner PRIVATE dg_replay dg_text)
if(MSVC)
  target_compile_options(dg_regression_runner PRIVATE /W4 /utf-8)
else()
  target_compile_options(dg_regression_runner PRIVATE -Wall -Wextra -Wpedantic)
endif()
