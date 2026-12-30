# r28 runtime persistence service + BootFlow adapter tests (host only).
add_executable(dg_persistence_tests test_persistence.cpp)
target_include_directories(dg_persistence_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_persistence_tests PRIVATE dg_persistence dg_warnings)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_persistence_tests COMMAND dg_persistence_tests)
endif()
