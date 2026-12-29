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
)
if(DG_UI_D04_AVAILABLE)
    list(APPEND DG_UI_TEST_SOURCES test_d04_render_sink.cpp test_ui2d_scene.cpp)
endif()

add_executable(dg_ui_tests ${DG_UI_TEST_SOURCES})
target_link_libraries(dg_ui_tests PRIVATE dg_ui)
target_include_directories(dg_ui_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
if(MSVC)
    target_compile_options(dg_ui_tests PRIVATE /utf-8)
endif()

add_executable(dg_ui_text_demo ${CMAKE_CURRENT_SOURCE_DIR}/../demo/text_demo.cpp)
target_link_libraries(dg_ui_text_demo PRIVATE dg_ui)
if(MSVC)
    target_compile_options(dg_ui_text_demo PRIVATE /utf-8)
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
