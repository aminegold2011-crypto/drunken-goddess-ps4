add_executable(dg_render_tests test_renderer.cpp)
target_link_libraries(dg_render_tests PRIVATE dg_render)
target_compile_definitions(dg_render_tests PRIVATE
  DG_RENDER_GOLDEN_DIR="${CMAKE_CURRENT_SOURCE_DIR}/golden"
)

if(MSVC)
  target_compile_options(dg_render_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_render_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(
  NAME renderer_host
  COMMAND dg_render_tests --output-dir "${CMAKE_CURRENT_BINARY_DIR}/output"
)

add_executable(dg_ps4_gnm_tests test_ps4_gnm_backend.cpp)
target_link_libraries(dg_ps4_gnm_tests PRIVATE dg_render)
if(MSVC)
  target_compile_options(dg_ps4_gnm_tests PRIVATE /W4 /permissive-)
else()
  target_compile_options(dg_ps4_gnm_tests PRIVATE -Wall -Wextra -Wpedantic)
endif()

add_test(NAME ps4_gnm_backend_host COMMAND dg_ps4_gnm_tests)
