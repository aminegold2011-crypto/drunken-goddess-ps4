# r28 runtime persistence service + BootFlow adapter tests (host only).
add_executable(dg_persistence_tests test_persistence.cpp)
target_include_directories(dg_persistence_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_persistence_tests PRIVATE dg_persistence dg_warnings)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_persistence_tests COMMAND dg_persistence_tests)
endif()

# Wave-5 p19 helper slice (agent-52): recovered BCS save-slot store tests.
add_executable(dg_bcs_slots_tests test_bcs_slots.cpp)
target_include_directories(dg_bcs_slots_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_bcs_slots_tests PRIVATE dg_persistence dg_warnings)
target_compile_features(dg_bcs_slots_tests PRIVATE cxx_std_17)
set_target_properties(dg_bcs_slots_tests PROPERTIES CXX_EXTENSIONS OFF)
target_compile_definitions(dg_bcs_slots_tests PRIVATE
  DG_P19_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
)
if(NOT DG_TARGET_PS4)
  add_test(NAME dg_bcs_slots_tests COMMAND dg_bcs_slots_tests)
endif()

if(TARGET dg_runtime_app)
  add_executable(dg_bcs_boot_save_store_tests test_bcs_boot_save_store.cpp)
  target_include_directories(dg_bcs_boot_save_store_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
  target_link_libraries(dg_bcs_boot_save_store_tests PRIVATE dg_runtime_app dg_warnings)
  target_compile_features(dg_bcs_boot_save_store_tests PRIVATE cxx_std_17)
  set_target_properties(dg_bcs_boot_save_store_tests PROPERTIES CXX_EXTENSIONS OFF)
  target_compile_definitions(dg_bcs_boot_save_store_tests PRIVATE
    DG_P19_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."
  )
  if(NOT DG_TARGET_PS4)
    add_test(NAME dg_bcs_boot_save_store_tests COMMAND dg_bcs_boot_save_store_tests)
  endif()
endif()
