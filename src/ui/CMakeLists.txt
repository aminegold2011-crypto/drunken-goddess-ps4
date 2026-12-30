cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
    project(dg_ui LANGUAGES CXX)
    set(DG_UI_STANDALONE_BUILD ON)
else()
    set(DG_UI_STANDALONE_BUILD OFF)
endif()

if(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR DG_TARGET_PS4)
    set(DG_UI_TARGET_PS4 ON)
    set(_dg_ui_tests_default OFF)
elseif(DG_UI_STANDALONE_BUILD)
    set(DG_UI_TARGET_PS4 OFF)
    set(_dg_ui_tests_default ON)
else()
    set(DG_UI_TARGET_PS4 OFF)
    # Inside the root project, follow DG_BUILD_TESTS (root CMakeLists.txt).
    if(DEFINED DG_BUILD_TESTS)
        set(_dg_ui_tests_default ${DG_BUILD_TESTS})
    else()
        set(_dg_ui_tests_default ON)
    endif()
endif()

option(DG_UI_BUILD_TESTS "Build d05 UI font atlas/text renderer tests (host only)" ${_dg_ui_tests_default})
option(DG_UI_WITH_D04_RENDERER "Build the d04 RenderSink adapter when the d04 renderer is available" ON)
if(DG_UI_TARGET_PS4 AND DG_UI_BUILD_TESTS)
    message(STATUS "dg_ui: host tests/demo are disabled for PS4 targets")
    set(DG_UI_BUILD_TESTS OFF)
endif()

# Standalone builds can pull in the d04 renderer sources from another path
# (for example a merged integration tree or an extracted peer branch):
#   cmake -S src/ui -B build/ui -DDG_UI_D04_SOURCE_DIR=C:/path/to/src/render
# In a parent project, add_subdirectory(render) before add_subdirectory(ui) and
# the existing dg_render target is used automatically.
set(DG_UI_D04_SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../render" CACHE PATH
    "Path to the d04 render directory (contains renderer.h)")

set(DG_UI_D04_AVAILABLE OFF)
if(DG_UI_WITH_D04_RENDERER)
    if(TARGET dg_render)
        set(DG_UI_D04_AVAILABLE ON)
    elseif(DG_UI_STANDALONE_BUILD AND EXISTS "${DG_UI_D04_SOURCE_DIR}/renderer.h")
        add_subdirectory("${DG_UI_D04_SOURCE_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/d04_render")
        set(DG_UI_D04_AVAILABLE ON)
    endif()
endif()

set(DG_UI_SOURCES
    utf8.cpp
    font_face.cpp
    font_stack.cpp
    glyph_atlas.cpp
    text_renderer.cpp
    software_quad_sink.cpp
    runtime/ui_json.cpp
    runtime/ui_parse.cpp
    runtime/ui_model.cpp
    runtime/ui_catalog.cpp
    runtime/ui_extracted.cpp
    runtime/fit_text_block.cpp
    runtime/ui_layout_engine.cpp
    runtime/ui_screen_runtime.cpp
    runtime/ui_screen_renderer.cpp
    screens/x07_bundle.cpp
    screens/ui_bindings.cpp
    screens/screen_manager.cpp
)
if(NOT DG_UI_TARGET_PS4)
    # Host-only system font discovery (uses std::filesystem). PS4 builds load
    # shipped font files from the asset pipeline via FontFace::from_memory/file.
    list(APPEND DG_UI_SOURCES system_fonts.cpp)
endif()
if(DG_UI_D04_AVAILABLE)
    list(APPEND DG_UI_SOURCES d04_render_sink.cpp ui2d_scene.cpp)
endif()

add_library(dg_ui STATIC ${DG_UI_SOURCES})

if(DG_UI_STANDALONE_BUILD)
    get_filename_component(_dg_ui_repo_root "${CMAKE_CURRENT_SOURCE_DIR}/../.." ABSOLUTE)
else()
    get_filename_component(_dg_ui_repo_root "${CMAKE_SOURCE_DIR}" ABSOLUTE)
endif()
target_include_directories(dg_ui
    PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..
    PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../../third_party/stb
)
# Synthetic test-only TrueType fixtures (never original game fonts).  The
# .ttf bytes are generated from scratch at build time by
# tools/text/gen_test_fixture_font.py into the build tree, so no font binaries
# are committed or distributed; tests find them through
# DG_UI_FIXTURE_FONT_DIR.  tests/fixtures/fonts/manifest.json records the
# committed hashes/cmap/replacement policy of those generated fixtures.
set(DG_UI_FIXTURE_FONT_DIR "${CMAKE_CURRENT_BINARY_DIR}/dg_fixture_fonts")
if(NOT DG_UI_TARGET_PS4)
    find_package(Python3 COMPONENTS Interpreter QUIET)
    if(Python3_Interpreter_FOUND)
        set(DG_UI_FIXTURE_FONT_SCRIPT
            "${_dg_ui_repo_root}/tools/text/gen_test_fixture_font.py")
        add_custom_command(
            OUTPUT
                "${DG_UI_FIXTURE_FONT_DIR}/dg_fixture_primary.ttf"
                "${DG_UI_FIXTURE_FONT_DIR}/dg_fixture_question.ttf"
                "${DG_UI_FIXTURE_FONT_DIR}/dg_fixture_notdef.ttf"
                "${DG_UI_FIXTURE_FONT_DIR}/manifest.json"
            COMMAND "${CMAKE_COMMAND}" -E make_directory "${DG_UI_FIXTURE_FONT_DIR}"
            COMMAND "${Python3_EXECUTABLE}" "${DG_UI_FIXTURE_FONT_SCRIPT}"
                    --write --out "${DG_UI_FIXTURE_FONT_DIR}"
            DEPENDS "${DG_UI_FIXTURE_FONT_SCRIPT}"
            COMMENT "Generating synthetic UI test fixture fonts"
            VERBATIM
        )
        add_custom_target(dg_ui_fixture_fonts ALL
            DEPENDS
                "${DG_UI_FIXTURE_FONT_DIR}/dg_fixture_primary.ttf"
                "${DG_UI_FIXTURE_FONT_DIR}/dg_fixture_question.ttf"
                "${DG_UI_FIXTURE_FONT_DIR}/dg_fixture_notdef.ttf"
                "${DG_UI_FIXTURE_FONT_DIR}/manifest.json"
        )
        add_dependencies(dg_ui dg_ui_fixture_fonts)
    elseif(DG_UI_BUILD_TESTS)
        message(FATAL_ERROR
            "dg_ui host tests need Python 3 to generate synthetic fixture fonts")
    else()
        message(WARNING
            "dg_ui: Python 3 not found; synthetic fixture fonts are not generated")
    endif()
endif()
target_compile_definitions(dg_ui PUBLIC
    DG_UI_FIXTURE_FONT_DIR="${DG_UI_FIXTURE_FONT_DIR}"
)
target_compile_features(dg_ui PUBLIC cxx_std_17)

if(TARGET dg_warnings)
    target_link_libraries(dg_ui PRIVATE dg_warnings)
elseif(MSVC)
    target_compile_options(dg_ui PRIVATE /W4 /permissive- /utf-8)
else()
    target_compile_options(dg_ui PRIVATE -Wall -Wextra -Wpedantic)
endif()

if(DG_UI_D04_AVAILABLE)
    target_link_libraries(dg_ui PUBLIC dg_render)
    target_compile_definitions(dg_ui PUBLIC DG_UI_HAVE_D04_RENDERER=1)
    message(STATUS "dg_ui: d04 renderer adapter enabled (${DG_UI_D04_SOURCE_DIR})")
else()
    message(STATUS "dg_ui: d04 renderer adapter disabled (dg_render target / renderer.h not found)")
endif()

# PS4 UI 2D smoke test: built only when the PS4 GNM backend executable target
# exists (src/render was added first and built the real device). It shares the
# host-tested Ui2dScene with dg_ui and links dg_render through dg_ui.
if(DG_UI_TARGET_PS4 AND DG_UI_D04_AVAILABLE AND TARGET dg_ps4_firstlight)
    add_executable(dg_ps4_ui2d ps4/ps4_ui2d_main.cpp)
    target_link_libraries(dg_ps4_ui2d PRIVATE dg_ui)
    if(DEFINED PS4_LINKER_SCRIPT AND PS4_LINKER_SCRIPT)
        target_link_options(dg_ps4_ui2d PRIVATE "-Wl,-T,${PS4_LINKER_SCRIPT}")
    endif()
    if(DEFINED PS4_EXTRA_LINK_LIBRARIES AND PS4_EXTRA_LINK_LIBRARIES)
        target_link_libraries(dg_ps4_ui2d PRIVATE ${PS4_EXTRA_LINK_LIBRARIES})
    endif()
endif()

if(DG_UI_STANDALONE_BUILD)
    set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
    if(DG_UI_BUILD_TESTS)
        enable_testing()
    endif()
endif()

if(DG_UI_BUILD_TESTS)
    if(DG_UI_STANDALONE_BUILD)
        set(DG_UI_TEST_OUTPUT_DIR ${CMAKE_BINARY_DIR}/test_output)
    else()
        # Keep d05 artifacts out of the root build's own test_output dir.
        set(DG_UI_TEST_OUTPUT_DIR ${CMAKE_BINARY_DIR}/ui_test_output)
    endif()
    add_subdirectory(tests)
endif()
