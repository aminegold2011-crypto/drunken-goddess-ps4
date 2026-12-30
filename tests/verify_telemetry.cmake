# End-to-end verification for the s07 telemetry module (CTest executable.telemetry_verify).
#
# Checks:
#   1. dg_telemetry_demo emits the canonical telemetry stream on stdout and
#      writes the same records to --out as newline-terminated, CR-free lines.
#   2. dg_telemetry_demo --fatal exercises the platform fatal handler: the run
#      fails, stderr has "[FATAL] ...", and the FATAL record is flushed to the file.
#   3. drunken_goddess --telemetry-file writes startup milestones + dg_core log
#      records into the chosen file.
#   4. drunken_goddess --no-telemetry creates no telemetry.log under its cache dir.
#
# Required -D variables: DEMO_EXE, APP_EXE, WORK_DIR.

foreach(required DEMO_EXE APP_EXE WORK_DIR)
  if(NOT DEFINED ${required} OR "${${required}}" STREQUAL "")
    message(FATAL_ERROR "verify_telemetry.cmake: missing -D${required}=...")
  endif()
endforeach()

function(assert_contains haystack needle label)
  string(FIND "${haystack}" "${needle}" pos)
  if(pos EQUAL -1)
    message(FATAL_ERROR "${label}: expected to find '${needle}'")
  endif()
endfunction()

function(count_newlines text out_var)
  string(REGEX REPLACE "[^\n]" "" only_newlines "${text}")
  string(LENGTH "${only_newlines}" count)
  set(${out_var} "${count}" PARENT_SCOPE)
endfunction()

file(REMOVE_RECURSE "${WORK_DIR}")
file(MAKE_DIRECTORY "${WORK_DIR}")

# ---- 1. Demo stream + --out file ------------------------------------------
set(demo_log "${WORK_DIR}/demo.log")
execute_process(
  COMMAND "${DEMO_EXE}" --out "${demo_log}"
  RESULT_VARIABLE demo_result
  OUTPUT_VARIABLE demo_stdout
  ERROR_VARIABLE demo_stderr)
if(NOT demo_result EQUAL 0)
  message(FATAL_ERROR "dg_telemetry_demo failed (${demo_result}): ${demo_stderr}")
endif()

if(NOT EXISTS "${demo_log}")
  message(FATAL_ERROR "demo telemetry log was not created: ${demo_log}")
endif()

file(READ "${demo_log}" demo_file)
string(REPLACE "\r\n" "\n" demo_stdout_norm "${demo_stdout}")
string(REPLACE "\r\n" "\n" demo_file_norm "${demo_file}")

count_newlines("${demo_file_norm}" demo_lines)
if(NOT demo_lines EQUAL 15)
  message(FATAL_ERROR "expected 15 demo telemetry lines, got ${demo_lines}")
endif()

string(FIND "${demo_file_norm}" "\r" cr_pos)
if(NOT cr_pos EQUAL -1)
  message(FATAL_ERROR "demo telemetry file contains CR bytes")
endif()
string(FIND "${demo_file_norm}" "\n\n" blank_pos)
if(NOT blank_pos EQUAL -1)
  message(FATAL_ERROR "demo telemetry file contains blank lines")
endif()

# Every record must be newline-terminated (last byte of raw file is '\n').
string(LENGTH "${demo_file}" demo_file_len)
if(demo_file_len EQUAL 0)
  message(FATAL_ERROR "demo telemetry file is empty")
endif()
math(EXPR demo_last_index "${demo_file_len} - 1")
string(SUBSTRING "${demo_file}" ${demo_last_index} 1 demo_last_char)
if(NOT demo_last_char STREQUAL "\n")
  message(FATAL_ERROR "demo telemetry file does not end with a newline")
endif()

if(NOT demo_stdout_norm STREQUAL demo_file_norm)
  message(FATAL_ERROR "demo stdout does not match --out file contents")
endif()

foreach(marker
    "telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0"
    "telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42"
    "telemetry: MILESTONE name=package_ready seq=3 t_ms=103 delta_ms=61"
    "telemetry: MILESTONE name=title_ready seq=4 t_ms=615 delta_ms=512"
    "telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.678 min_ms=16.000 p50_ms=16.667 p95_ms=16.667 p99_ms=16.667 max_ms=22.000 fps=59.96 over_budget=1 budget_ms=16.667"
    "telemetry: MILESTONE name=interactive_ready seq=5 t_ms=895 delta_ms=280 frames=120"
    "telemetry: MILESTONE name=startup_complete seq=6 t_ms=955 delta_ms=60 frames=120"
    "telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984"
    "telemetry: MEMORY category=textures current_bytes=50331648 peak_bytes=67108864")
  assert_contains("${demo_file_norm}" "${marker}" "demo file")
endforeach()

assert_contains("${demo_stderr}" "TELEMETRY_SUMMARY records=15" "demo stderr summary")

# ---- 2. Fatal handler subprocess ------------------------------------------
set(fatal_log "${WORK_DIR}/fatal.log")
execute_process(
  COMMAND "${DEMO_EXE}" --out "${fatal_log}" --fatal
  RESULT_VARIABLE fatal_result
  OUTPUT_VARIABLE fatal_stdout
  ERROR_VARIABLE fatal_stderr)
if("${fatal_result}" STREQUAL "0")
  message(FATAL_ERROR "dg_telemetry_demo --fatal unexpectedly succeeded")
endif()
assert_contains("${fatal_stderr}" "[FATAL] simulated fatal: demo crash path"
                "fatal stderr")
if(NOT EXISTS "${fatal_log}")
  message(FATAL_ERROR "fatal telemetry log was not created: ${fatal_log}")
endif()
file(READ "${fatal_log}" fatal_file)
count_newlines("${fatal_file}" fatal_lines)
if(NOT fatal_lines EQUAL 16)
  message(FATAL_ERROR "expected 16 fatal telemetry lines, got ${fatal_lines}")
endif()
assert_contains("${fatal_file}"
                "telemetry: MEMORY category=file_cache current_bytes=2097152 peak_bytes=2097152"
                "fatal file")
assert_contains("${fatal_file}"
                "[FATAL] crash: FATAL message=simulated fatal: demo crash path"
                "fatal file")
string(LENGTH "${fatal_file}" fatal_len)
math(EXPR fatal_last_index "${fatal_len} - 1")
string(SUBSTRING "${fatal_file}" ${fatal_last_index} 1 fatal_last_char)
if(NOT fatal_last_char STREQUAL "\n")
  message(FATAL_ERROR "fatal telemetry file does not end with a newline")
endif()

# ---- 3. Main executable --telemetry-file ----------------------------------
set(cli_log "${WORK_DIR}/cli-telemetry.log")
set(cli_cache "${WORK_DIR}/app-cache")
execute_process(
  COMMAND "${CMAKE_COMMAND}" -E env "DG_CACHE_DIR=${cli_cache}"
          "${APP_EXE}" --telemetry-file "${cli_log}"
  RESULT_VARIABLE cli_result
  OUTPUT_VARIABLE cli_stdout
  ERROR_VARIABLE cli_stderr)
if(NOT cli_result EQUAL 0)
  message(FATAL_ERROR "drunken_goddess --telemetry-file failed (${cli_result}): ${cli_stderr}")
endif()
if(NOT EXISTS "${cli_log}")
  message(FATAL_ERROR "cli telemetry log was not created: ${cli_log}")
endif()
file(READ "${cli_log}" cli_file)
count_newlines("${cli_file}" cli_lines)
if(NOT cli_lines EQUAL 6)
  message(FATAL_ERROR "expected 6 cli telemetry lines, got ${cli_lines}: ${cli_file}")
endif()
foreach(marker
    "telemetry: MILESTONE name=process_start seq=1"
    "telemetry: MILESTONE name=platform_ready seq=2"
    "app: drunken_goddess 0.1.0 starting"
    "app: runtime skeleton ready (no game content loaded)"
    "app: startup complete"
    "telemetry: MILESTONE name=startup_complete seq=3")
  assert_contains("${cli_file}" "${marker}" "cli telemetry file")
endforeach()

# ---- 4. Main executable --no-telemetry ------------------------------------
set(no_cache "${WORK_DIR}/no-telemetry-cache")
execute_process(
  COMMAND "${CMAKE_COMMAND}" -E env "DG_CACHE_DIR=${no_cache}"
          "${APP_EXE}" --no-telemetry
  RESULT_VARIABLE no_result
  OUTPUT_VARIABLE no_stdout
  ERROR_VARIABLE no_stderr)
if(NOT no_result EQUAL 0)
  message(FATAL_ERROR "drunken_goddess --no-telemetry failed (${no_result}): ${no_stderr}")
endif()
if(EXISTS "${no_cache}/logs/telemetry.log")
  message(FATAL_ERROR "--no-telemetry still created ${no_cache}/logs/telemetry.log")
endif()
assert_contains("${no_stderr}" "app: startup complete" "no-telemetry stderr")

message(STATUS "telemetry verification passed: demo=${demo_lines} lines, fatal=${fatal_lines} lines, cli=${cli_lines} lines")
