# r03 gameplay data loader + pure rules modules.
#
# Both libraries are dependency-free runtime code (no engine/platform calls) so
# they build on host and PS4 alike and can be unit-tested without a GPU.

add_library(dg_gameplay_data STATIC
  data/json.cpp
  data/model.cpp
  data/loader.cpp
)
add_library(dg::gameplay::data ALIAS dg_gameplay_data)
target_include_directories(dg_gameplay_data PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_gameplay_data PUBLIC dg_warnings)

add_library(dg_gameplay_rules STATIC
  rules/rules.cpp
)
add_library(dg::gameplay::rules ALIAS dg_gameplay_rules)
target_include_directories(dg_gameplay_rules PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_gameplay_rules PUBLIC dg_gameplay_data dg_warnings)
