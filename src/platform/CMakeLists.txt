cmake_minimum_required(VERSION 3.16)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(dg_platform_standalone LANGUAGES CXX)
  set(DG_PLATFORM_STANDALONE ON)
else()
  set(DG_PLATFORM_STANDALONE OFF)
endif()

set(DG_PLATFORM_TARGET "auto" CACHE STRING "Target platform: auto, windows, linux, ps4")
set_property(CACHE DG_PLATFORM_TARGET PROPERTY STRINGS auto windows linux ps4)
option(DG_PLATFORM_BUILD_TESTS "Build dg::platform host unit tests" ${DG_PLATFORM_STANDALONE})
option(DG_PLATFORM_ENABLE_X11 "Enable the X11 window backend on Linux when X11 is found" ON)

if(DG_PLATFORM_TARGET STREQUAL "auto")
  if(CMAKE_SYSTEM_NAME STREQUAL "Windows")
    set(_dg_platform "windows")
  elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    set(_dg_platform "linux")
  elseif(CMAKE_SYSTEM_NAME STREQUAL "Orbis" OR CMAKE_SYSTEM_NAME STREQUAL "PS4")
    set(_dg_platform "ps4")
  else()
    message(FATAL_ERROR "dg::platform: unsupported CMAKE_SYSTEM_NAME '${CMAKE_SYSTEM_NAME}'; pass -DDG_PLATFORM_TARGET=windows|linux|ps4")
  endif()
else()
  string(TOLOWER "${DG_PLATFORM_TARGET}" _dg_platform)
endif()

if(NOT _dg_platform MATCHES "^(windows|linux|ps4)$")
  message(FATAL_ERROR "dg::platform: invalid DG_PLATFORM_TARGET '${DG_PLATFORM_TARGET}' (expected auto, windows, linux or ps4)")
endif()

set(_dg_platform_sources
  platform.cpp
  timer.cpp
  paths.cpp
  library.cpp
  fatal.cpp
  window.cpp
)

if(_dg_platform STREQUAL "windows")
  list(APPEND _dg_platform_sources
    platform_win32.cpp
    timer_win32.cpp
    paths_win32.cpp
    thread_win32.cpp
    library_win32.cpp
    fatal_win32.cpp
    window_win32.cpp
  )
elseif(_dg_platform STREQUAL "linux")
  list(APPEND _dg_platform_sources
    platform_linux.cpp
    timer_linux.cpp
    paths_linux.cpp
    thread_linux.cpp
    library_linux.cpp
    fatal_linux.cpp
    window_linux.cpp
  )
else()
  list(APPEND _dg_platform_sources
    platform_ps4.cpp
    timer_ps4.cpp
    paths_ps4.cpp
    thread_ps4.cpp
    library_ps4.cpp
    fatal_ps4.cpp
    window_ps4.cpp
  )
endif()

add_library(dg_platform STATIC ${_dg_platform_sources})
add_library(dg::platform ALIAS dg_platform)
target_compile_features(dg_platform PUBLIC cxx_std_17)
set_target_properties(dg_platform PROPERTIES CXX_EXTENSIONS OFF)
# Consumers include headers as "platform/platform.h" (src/ is the include root).
target_include_directories(dg_platform PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")

if(MSVC)
  target_compile_options(dg_platform PRIVATE /W4 /permissive- /utf-8)
else()
  target_compile_options(dg_platform PRIVATE -Wall -Wextra)
endif()

if(_dg_platform STREQUAL "windows")
  target_compile_definitions(dg_platform PUBLIC
    DG_PLATFORM_WINDOWS=1 DG_PLATFORM_LINUX=0 DG_PLATFORM_PS4=0)
  target_link_libraries(dg_platform PRIVATE winmm user32)
elseif(_dg_platform STREQUAL "linux")
  find_package(Threads REQUIRED)
  target_compile_definitions(dg_platform PUBLIC
    DG_PLATFORM_WINDOWS=0 DG_PLATFORM_LINUX=1 DG_PLATFORM_PS4=0)
  target_link_libraries(dg_platform PUBLIC Threads::Threads PRIVATE ${CMAKE_DL_LIBS})
  if(DG_PLATFORM_ENABLE_X11)
    find_package(X11 QUIET)
  endif()
  if(DG_PLATFORM_ENABLE_X11 AND X11_FOUND)
    message(STATUS "dg::platform: X11 window backend enabled (${X11_LIBRARIES})")
    target_compile_definitions(dg_platform PRIVATE DG_PLATFORM_HAVE_X11=1)
    target_include_directories(dg_platform PRIVATE ${X11_INCLUDE_DIR})
    target_link_libraries(dg_platform PRIVATE ${X11_LIBRARIES})
  else()
    message(STATUS "dg::platform: X11 not found; Linux native window mode will report an error and Headless remains available")
    target_compile_definitions(dg_platform PRIVATE DG_PLATFORM_HAVE_X11=0)
  endif()
else()
  # PS4 stub configuration.  This can be selected on a host (for compile
  # checking) with -DDG_PLATFORM_TARGET=ps4.
  target_compile_definitions(dg_platform PUBLIC
    DG_PLATFORM_WINDOWS=0 DG_PLATFORM_LINUX=0 DG_PLATFORM_PS4=1)
endif()

if(DG_PLATFORM_BUILD_TESTS)
  if(_dg_platform STREQUAL "ps4")
    message(STATUS "dg::platform: PS4 stub selected; host unit tests are not built")
  elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../../tests/platform/CMakeLists.txt")
    if(DG_PLATFORM_STANDALONE)
      enable_testing()
    endif()
    add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/../../tests/platform"
                     "${CMAKE_BINARY_DIR}/tests/platform")
  endif()
endif()
