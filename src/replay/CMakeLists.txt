# Deterministic input replay + trace harness (r07).
# Works from the root build (when dg_core_state / dg_input already exist) and
# standalone via add_subdirectory(src/replay). See tests/replay/CMakeLists.txt.

if(NOT TARGET dg_core_state)
  add_library(dg_core_state STATIC
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/event_queue.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/state_machine.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/game_loop.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/placeholder_states.cpp
    ${CMAKE_CURRENT_SOURCE_DIR}/../core/headless_host.cpp
  )
  target_include_directories(dg_core_state PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..)
  target_compile_features(dg_core_state PUBLIC cxx_std_17)
  if(NOT MSVC)
    target_compile_options(dg_core_state PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endif()

if(NOT TARGET dg_input)
  add_subdirectory(${CMAKE_CURRENT_SOURCE_DIR}/../input ${CMAKE_CURRENT_BINARY_DIR}/dg_input_build)
endif()

add_library(dg_replay STATIC
  src/harness.cpp
  src/player.cpp
  src/recorder.cpp
  src/replay_codec.cpp
  src/replay_types.cpp
  src/sha256.cpp
  src/trace.cpp
)

target_include_directories(dg_replay PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}/include
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/../..>
)
target_compile_features(dg_replay PUBLIC cxx_std_17)
target_link_libraries(dg_replay PUBLIC dg_core_state dg_input)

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
