add_library(dg_story STATIC
  src/command_table.cpp
  src/script.cpp
  src/vm.cpp
)
add_library(dg::story ALIAS dg_story)

target_include_directories(dg_story PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include")
target_compile_features(dg_story PUBLIC cxx_std_17)

if(TARGET dg_save)
  target_link_libraries(dg_story PUBLIC dg_save)
else()
  # Standalone story build fallback: reuse only the dependency-free JSON DOM.
  target_sources(dg_story PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/../save/src/json.cpp")
  target_include_directories(dg_story PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/../save/include")
endif()

if(TARGET dg_warnings)
  target_link_libraries(dg_story PUBLIC dg_warnings)
else()
  if(MSVC)
    target_compile_options(dg_story PRIVATE /W4 /permissive-)
  else()
    target_compile_options(dg_story PRIVATE -Wall -Wextra -Wpedantic)
  endif()
endif()
