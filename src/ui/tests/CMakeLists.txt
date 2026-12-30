# DG_UI_TEST_OUTPUT_DIR is set by src/ui/CMakeLists.txt (standalone builds use
# <build>/test_output, root-project builds use <build>/ui_test_output).
file(MAKE_DIRECTORY ${DG_UI_TEST_OUTPUT_DIR})

set(DG_UI_TEST_SOURCES
    ui_tests_main.cpp
    test_utf8.cpp
    test_bitmap_font.cpp
    test_font_face.cpp
    test_font_stack.cpp
    test_glyph_atlas.cpp
    test_text_renderer.cpp
    test_unicode_coverage.cpp
    test_ui_runtime.cpp
    test_ui_extracted_screen.cpp
    test_ui_native_overkill_bonus.cpp
    test_ui_screens.cpp
    test_ui_real_renderer.cpp
    test_ui_real_sprite.cpp
    test_ui_navigation.cpp
    test_ui_animation.cpp
    test_ui_flow_runtime.cpp
    test_ui_runtime_content.cpp
    test_ui_p18_agent43_preconstruct.cpp
    test_ui_p18_agent58_video_brush.cpp
)
if(DG_UI_D04_AVAILABLE)
    list(APPEND DG_UI_TEST_SOURCES test_d04_render_sink.cpp test_ui2d_scene.cpp)
endif()

get_filename_component(DG_UI_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../.." ABSOLUTE)

add_executable(dg_ui_tests ${DG_UI_TEST_SOURCES})
target_link_libraries(dg_ui_tests PRIVATE dg_ui)
target_include_directories(dg_ui_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_definitions(dg_ui_tests PRIVATE DG_UI_REPO_ROOT="${DG_UI_REPO_ROOT}")
if(MSVC)
    target_compile_options(dg_ui_tests PRIVATE /utf-8)
endif()

add_executable(dg_ui_text_demo ${CMAKE_CURRENT_SOURCE_DIR}/../demo/text_demo.cpp)
target_link_libraries(dg_ui_text_demo PRIVATE dg_ui)
if(MSVC)
    target_compile_options(dg_ui_text_demo PRIVATE /utf-8)
endif()

add_executable(dg_ui_screen_demo ${CMAKE_CURRENT_SOURCE_DIR}/../demo/screen_demo.cpp)
target_link_libraries(dg_ui_screen_demo PRIVATE dg_ui)
target_compile_definitions(dg_ui_screen_demo PRIVATE DG_UI_REPO_ROOT="${DG_UI_REPO_ROOT}")
if(MSVC)
    target_compile_options(dg_ui_screen_demo PRIVATE /utf-8)
endif()

if(DG_UI_REAL_ASSETS_AVAILABLE)
    add_executable(dg_ui_real_demo ${CMAKE_CURRENT_SOURCE_DIR}/../demo/real_screen_demo.cpp)
    target_link_libraries(dg_ui_real_demo PRIVATE dg_ui)
    target_compile_definitions(dg_ui_real_demo PRIVATE DG_UI_REPO_ROOT="${DG_UI_REPO_ROOT}")
    if(MSVC)
        target_compile_options(dg_ui_real_demo PRIVATE /utf-8)
    endif()

    add_executable(dg_ui_real_flow_demo ${CMAKE_CURRENT_SOURCE_DIR}/../demo/real_flow_demo.cpp)
    target_link_libraries(dg_ui_real_flow_demo PRIVATE dg_ui)
    target_compile_definitions(dg_ui_real_flow_demo PRIVATE DG_UI_REPO_ROOT="${DG_UI_REPO_ROOT}")
    if(MSVC)
        target_compile_options(dg_ui_real_flow_demo PRIVATE /utf-8)
    endif()

    # Helper p18/agent-58: flow demo with decoded movie-frame registration.
    add_executable(dg_ui_p18_agent58_video_demo
        ${CMAKE_CURRENT_SOURCE_DIR}/../demo/p18_agent58_video_demo.cpp)
    target_link_libraries(dg_ui_p18_agent58_video_demo PRIVATE dg_ui)
    target_compile_definitions(dg_ui_p18_agent58_video_demo
        PRIVATE DG_UI_REPO_ROOT="${DG_UI_REPO_ROOT}")
    if(MSVC)
        target_compile_options(dg_ui_p18_agent58_video_demo PRIVATE /utf-8)
    endif()
endif()

add_test(NAME dg_ui_tests
    COMMAND dg_ui_tests --out-dir ${DG_UI_TEST_OUTPUT_DIR})

add_test(NAME dg_ui_render_sample
    COMMAND dg_ui_text_demo --out ${DG_UI_TEST_OUTPUT_DIR}/d05_sample_text.ppm)
set_tests_properties(dg_ui_render_sample PROPERTIES DEPENDS dg_ui_tests)

add_test(NAME dg_ui_sample_ppm_check
    COMMAND ${CMAKE_COMMAND}
        -DPPM=${DG_UI_TEST_OUTPUT_DIR}/d05_sample_text.ppm
        -DEXPECT_W=960 -DEXPECT_H=540
        -P ${CMAKE_CURRENT_SOURCE_DIR}/check_ppm.cmake)
set_tests_properties(dg_ui_sample_ppm_check PROPERTIES DEPENDS dg_ui_render_sample)

# r06 golden frame: written by dg_ui_tests (test r06_extracted_wb_title_renders_deterministic_golden).
add_test(NAME dg_ui_title_golden_ppm_check
    COMMAND ${CMAKE_COMMAND}
        -DPPM=${DG_UI_TEST_OUTPUT_DIR}/r06_title_golden.ppm
        -DEXPECT_W=960 -DEXPECT_H=540
        -P ${CMAKE_CURRENT_SOURCE_DIR}/check_ppm.cmake)
set_tests_properties(dg_ui_title_golden_ppm_check PROPERTIES DEPENDS dg_ui_tests)

add_test(NAME dg_ui_title_golden_match
    COMMAND ${CMAKE_COMMAND} -E compare_files
        ${DG_UI_TEST_OUTPUT_DIR}/r06_title_golden.ppm
        ${DG_UI_REPO_ROOT}/docs/artifacts/r06_title_golden.ppm)
set_tests_properties(dg_ui_title_golden_match PROPERTIES DEPENDS dg_ui_tests)

if(DG_UI_D04_AVAILABLE)
    add_test(NAME dg_ui_render_sample_d04
        COMMAND dg_ui_text_demo --backend d04
                --out ${DG_UI_TEST_OUTPUT_DIR}/d05_sample_text_d04.ppm)
    set_tests_properties(dg_ui_render_sample_d04 PROPERTIES DEPENDS dg_ui_tests)

    add_test(NAME dg_ui_sample_d04_ppm_check
        COMMAND ${CMAKE_COMMAND}
            -DPPM=${DG_UI_TEST_OUTPUT_DIR}/d05_sample_text_d04.ppm
            -DEXPECT_W=960 -DEXPECT_H=540
            -P ${CMAKE_CURRENT_SOURCE_DIR}/check_ppm.cmake)
    set_tests_properties(dg_ui_sample_d04_ppm_check PROPERTIES DEPENDS dg_ui_render_sample_d04)
endif()
