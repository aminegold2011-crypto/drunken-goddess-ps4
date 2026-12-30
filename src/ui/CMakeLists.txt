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
    bitmap_fallback_font.cpp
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
    runtime/ui_native_overkill_bonus.cpp
    runtime/ui_layout_engine.cpp
    runtime/ui_screen_runtime.cpp
    runtime/ui_screen_renderer.cpp
    flow/ui_animation.cpp
    flow/ui_navigation.cpp
    flow/ui_flow_runtime.cpp
    flow/ui_title_state_agent12.cpp
    flow/ui_runtime_content.cpp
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

# Wave-5 real-asset renderer: dgpack texture library, prebaked font atlas
# runtime and real ScreenRuntime traversal. Requires dg_render's texture
# decoders (DG_UI_D04_AVAILABLE) and the dgpack reader target.
set(DG_UI_REAL_ASSETS_AVAILABLE OFF)
if(DG_UI_D04_AVAILABLE)
    if(TARGET dgpack)
        set(DG_UI_REAL_ASSETS_AVAILABLE ON)
    elseif(DG_UI_STANDALONE_BUILD AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../assets/dgpack.h")
        add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/../assets"
                         "${CMAKE_CURRENT_BINARY_DIR}/dgpack")
        if(TARGET dgpack)
            set(DG_UI_REAL_ASSETS_AVAILABLE ON)
        endif()
    endif()
endif()
if(DG_UI_REAL_ASSETS_AVAILABLE)
    list(APPEND DG_UI_SOURCES
        real/ui_texture_index.cpp
        real/dg_texture_library.cpp
        real/font_atlas_manifest.cpp
        real/font_atlas_runtime.cpp
        real/real_screen_renderer.cpp
    )
endif()

add_library(dg_ui STATIC ${DG_UI_SOURCES})

target_include_directories(dg_ui
    PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/..
    PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/../../third_party/stb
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

if(DG_UI_REAL_ASSETS_AVAILABLE)
    target_link_libraries(dg_ui PRIVATE dgpack)
    target_compile_definitions(dg_ui PUBLIC DG_UI_HAVE_REAL_ASSETS=1)
    message(STATUS "dg_ui: wave-5 real-asset renderer enabled (dgpack + font atlas)")
else()
    message(STATUS "dg_ui: wave-5 real-asset renderer disabled (needs dg_render + dgpack)")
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
