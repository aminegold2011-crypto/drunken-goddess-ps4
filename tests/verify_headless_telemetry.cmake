# End-to-end verification for s13 app telemetry integration in dg_headless_loop
# (CTest executable.headless_telemetry_verify).
#
# Checks:
#   1. A headless run with --telemetry-file emits all six startup milestones
#      (process_start, platform_ready, package_ready, title_ready,
#      interactive_ready, startup_complete), FRAME_STATS and app log records,
#      with LF-only single-line framing and stderr echo.
#   2. Optional Python telemetry_check.py --full-startup validates that log.
#   3. --no-telemetry creates no telemetry.log under its cache dir.
#   4. Without --telemetry-file the default path resolves to
#      <DG_CACHE_DIR>/logs/telemetry.log.
#   5. --simulate-fatal exercises the installed platform fatal handler:
#      non-zero exit, "[FATAL] ..." on stderr and a flushed crash record as the
#      last line of telemetry.log.
#
# Required -D variables: HEADLESS_EXE, WORK_DIR. Optional: PYTHON_EXE,
# TELEMETRY_CHECK.

foreach(required HEADLESS_EXE WORK_DIR)
  if(NOT DEFINED ${required} OR "${${required}}" STREQUAL "")
    message(FATAL_ERROR "verify_headless_telemetry.cmake: missing -D${required}=...")
  endif()
endforeach()

function(assert_contains haystack needle label)
  string(FIND "${haystack}" "${needle}" pos)
  if(pos EQUAL -1)
    message(FATAL_ERROR "${label}: expected to find '${needle}'")
  endif()
endfunction()

function(assert_lf_terminated_file raw_text label)
  string(FIND "${raw_text}" "\r" cr_pos)
  if(NOT cr_pos EQUAL -1)
    message(FATAL_ERROR "${label}: contains CR bytes")
  endif()
  string(FIND "${raw_text}" "\n\n" blank_pos)
  if(NOT blank_pos EQUAL -1)
    message(FATAL_ERROR "${label}: contains blank lines")
  endif()
  string(LENGTH "${raw_text}" text_len)
  if(text_len EQUAL 0)
    message(FATAL_ERROR "${label}: file is empty")
  endif()
  math(EXPR last_index "${text_len} - 1")
  string(SUBSTRING "${raw_text}" ${last_index} 1 last_char)
  if(NOT last_char STREQUAL "\n")
    message(FATAL_ERROR "${label}: does not end with a newline")
  endif()
endfunction()

file(REMOVE_RECURSE "${WORK_DIR}")
file(MAKE_DIRECTORY "${WORK_DIR}")

# ---- 1. Full startup milestones in headless run ----------------------------
set(full_log "${WORK_DIR}/headless-full.log")
set(full_cache "${WORK_DIR}/full-cache")
execute_process(
  COMMAND "${CMAKE_COMMAND}" -E env "DG_CACHE_DIR=${full_cache}"
          "${HEADLESS_EXE}" --ticks 45 --boot-duration 0.1
          --telemetry-file "${full_log}"
  RESULT_VARIABLE full_result
  OUTPUT_VARIABLE full_stdout
  ERROR_VARIABLE full_stderr)
if(NOT full_result EQUAL 0)
  message(FATAL_ERROR "dg_headless_loop full telemetry run failed (${full_result}): ${full_stderr}")
endif()
if(NOT EXISTS "${full_log}")
  message(FATAL_ERROR "headless telemetry log was not created: ${full_log}")
endif()
file(READ "${full_log}" full_file)
assert_lf_terminated_file("${full_file}" "headless full telemetry file")

set(previous_pos -1)
foreach(stage process_start platform_ready package_ready title_ready interactive_ready startup_complete)
  string(FIND "${full_file}" "telemetry: MILESTONE name=${stage} " stage_pos)
  if(stage_pos EQUAL -1)
    message(FATAL_ERROR "headless full telemetry file: missing milestone ${stage}: ${full_file}")
  endif()
  if(stage_pos LESS previous_pos)
    message(FATAL_ERROR "headless full telemetry file: milestone ${stage} out of order")
  endif()
  set(previous_pos ${stage_pos})
endforeach()
foreach(marker
    "telemetry: MILESTONE name=process_start seq=1 "
    "telemetry: MILESTONE name=platform_ready seq=2 "
    "telemetry: MILESTONE name=package_ready seq=3 "
    "telemetry: MILESTONE name=title_ready seq=4 "
    "telemetry: MILESTONE name=interactive_ready seq=5 "
    "telemetry: MILESTONE name=startup_complete seq=6 "
    "telemetry: FRAME_STATS frames=45 "
    "budget_ms=16.667"
    "headless: deterministic loop starting ticks=45"
    "headless: run complete ticks_run=45")
  assert_contains("${full_file}" "${marker}" "headless full telemetry file")
endforeach()
assert_contains("${full_stderr}" "telemetry: MILESTONE name=startup_complete seq=6"
                "headless stderr echo")
string(FIND "${full_file}" "over_budget=1" over_pos)
if(NOT over_pos EQUAL -1)
  message(FATAL_ERROR "headless full telemetry file: unexpected over_budget=1")
endif()

if(DEFINED PYTHON_EXE AND NOT "${PYTHON_EXE}" STREQUAL ""
   AND NOT "${PYTHON_EXE}" MATCHES "NOTFOUND"
   AND DEFINED TELEMETRY_CHECK AND EXISTS "${TELEMETRY_CHECK}")
  execute_process(
    COMMAND "${PYTHON_EXE}" "${TELEMETRY_CHECK}" "${full_log}" --full-startup --json
    RESULT_VARIABLE check_result
    OUTPUT_VARIABLE check_out
    ERROR_VARIABLE check_err)
  if(NOT check_result EQUAL 0)
    message(FATAL_ERROR "telemetry_check.py --full-startup failed (${check_result}): ${check_out} ${check_err}")
  endif()
  assert_contains("${check_out}" "\"profile\": \"full-startup\"" "telemetry_check profile")
  assert_contains("${check_out}" "\"ok\": true" "telemetry_check ok")
  assert_contains("${check_out}" "\"order_ok\": true" "telemetry_check order")
  assert_contains("${check_out}" "\"seq_ok\": true" "telemetry_check seq")
  assert_contains("${check_out}" "\"delta_consistent\": true" "telemetry_check delta")
  assert_contains("${check_out}" "\"fatal_count\": 0" "telemetry_check fatal")
else()
  message(STATUS "verify_headless_telemetry: Python telemetry_check.py not provided; skipping")
endif()

# ---- 2. --no-telemetry creates no file ------------------------------------
set(no_cache "${WORK_DIR}/no-telemetry-cache")
execute_process(
  COMMAND "${CMAKE_COMMAND}" -E env "DG_CACHE_DIR=${no_cache}"
          "${HEADLESS_EXE}" --ticks 8 --no-telemetry
  RESULT_VARIABLE no_result
  OUTPUT_VARIABLE no_stdout
  ERROR_VARIABLE no_stderr)
if(NOT no_result EQUAL 0)
  message(FATAL_ERROR "dg_headless_loop --no-telemetry failed (${no_result}): ${no_stderr}")
endif()
if(EXISTS "${no_cache}/logs/telemetry.log")
  message(FATAL_ERROR "--no-telemetry still created ${no_cache}/logs/telemetry.log")
endif()
assert_contains("${no_stdout}" "result ticks_run=8 " "no-telemetry stdout")

# ---- 3. Default path under DG_CACHE_DIR -----------------------------------
set(default_cache "${WORK_DIR}/default-cache")
execute_process(
  COMMAND "${CMAKE_COMMAND}" -E env "DG_CACHE_DIR=${default_cache}"
          "${HEADLESS_EXE}" --ticks 12 --boot-duration 0.05
  RESULT_VARIABLE default_result
  OUTPUT_VARIABLE default_stdout
  ERROR_VARIABLE default_stderr)
if(NOT default_result EQUAL 0)
  message(FATAL_ERROR "dg_headless_loop default telemetry run failed (${default_result}): ${default_stderr}")
endif()
set(default_log "${default_cache}/logs/telemetry.log")
if(NOT EXISTS "${default_log}")
  message(FATAL_ERROR "default telemetry log was not created: ${default_log}")
endif()
file(READ "${default_log}" default_file)
assert_lf_terminated_file("${default_file}" "headless default telemetry file")
foreach(marker
    "telemetry: MILESTONE name=process_start seq=1 "
    "telemetry: MILESTONE name=platform_ready seq=2 "
    "telemetry: MILESTONE name=package_ready seq=3 "
    "telemetry: FRAME_STATS frames=12 ")
  assert_contains("${default_file}" "${marker}" "headless default telemetry file")
endforeach()

# ---- 4. Fatal handler subprocess ------------------------------------------
set(fatal_log "${WORK_DIR}/headless-fatal.log")
set(fatal_cache "${WORK_DIR}/fatal-cache")
execute_process(
  COMMAND "${CMAKE_COMMAND}" -E env "DG_CACHE_DIR=${fatal_cache}"
          "${HEADLESS_EXE}" --ticks 10 --boot-duration 0.05
          --telemetry-file "${fatal_log}" --simulate-fatal
  RESULT_VARIABLE fatal_result
  OUTPUT_VARIABLE fatal_stdout
  ERROR_VARIABLE fatal_stderr)
if("${fatal_result}" STREQUAL "0")
  message(FATAL_ERROR "dg_headless_loop --simulate-fatal unexpectedly succeeded")
endif()
assert_contains("${fatal_stderr}" "[FATAL] simulated fatal: headless telemetry fatal handler test"
                "fatal stderr")
if(NOT EXISTS "${fatal_log}")
  message(FATAL_ERROR "fatal telemetry log was not created: ${fatal_log}")
endif()
file(READ "${fatal_log}" fatal_file)
assert_lf_terminated_file("${fatal_file}" "headless fatal telemetry file")
assert_contains("${fatal_file}" "telemetry: MILESTONE name=process_start seq=1 "
                "fatal telemetry file milestones")
assert_contains("${fatal_file}" "[FATAL] crash: FATAL message=simulated fatal: headless telemetry fatal handler test"
                "fatal telemetry file crash record")
file(STRINGS "${fatal_log}" fatal_lines)
list(GET fatal_lines -1 fatal_last_line)
assert_contains("${fatal_last_line}" "[FATAL] crash: FATAL message=simulated fatal: headless telemetry fatal handler test"
                "fatal telemetry last line")

message(STATUS "headless telemetry verification passed: full milestones=6, fatal exit=${fatal_result}")
