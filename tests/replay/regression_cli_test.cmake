# End-to-end CLI contract test for dg_regression_runner (r24).
if(NOT DEFINED DG_REGRESSION_BIN OR NOT DEFINED GOLDEN_DIR OR NOT DEFINED WORK_DIR)
  message(FATAL_ERROR "DG_REGRESSION_BIN, GOLDEN_DIR and WORK_DIR are required")
endif()

file(MAKE_DIRECTORY "${WORK_DIR}")
set(manifest "${GOLDEN_DIR}/manifest.json")
set(golden_replay "${GOLDEN_DIR}/placeholder_demo.replay.json")
set(work_manifest "${WORK_DIR}/manifest.json")
set(work_replay "${WORK_DIR}/placeholder_demo.replay.json")
set(emitted_replay "${WORK_DIR}/emitted.replay.json")
set(trace_out "${WORK_DIR}/demo.trace")
set(report_out "${WORK_DIR}/avsync.report")
set(bad_manifest "${WORK_DIR}/bad_manifest.json")

function(run_cmd out_var err_var rc_var)
  execute_process(COMMAND ${ARGN}
                  RESULT_VARIABLE rc
                  OUTPUT_VARIABLE out
                  ERROR_VARIABLE err)
  set(${out_var} "${out}" PARENT_SCOPE)
  set(${err_var} "${err}" PARENT_SCOPE)
  set(${rc_var} "${rc}" PARENT_SCOPE)
endfunction()

function(require_ok rc err label)
  if(NOT "${rc}" STREQUAL "0")
    message(FATAL_ERROR "${label}: expected exit 0, got '${rc}'; stderr: ${err}")
  endif()
endfunction()

function(require_rc expected rc err label)
  if(NOT "${rc}" STREQUAL "${expected}")
    message(FATAL_ERROR "${label}: expected exit ${expected}, got '${rc}'; stderr: ${err}")
  endif()
endfunction()

function(require_contains haystack needle label)
  string(FIND "${haystack}" "${needle}" idx)
  if(idx EQUAL -1)
    message(FATAL_ERROR "${label}: missing substring '${needle}' in output:\n${haystack}")
  endif()
endfunction()

# --- help ------------------------------------------------------------------
run_cmd(out err rc "${DG_REGRESSION_BIN}" --help)
require_ok("${rc}" "${err}" "--help")
require_contains("${out}" "usage:" "--help")

# --- verify committed golden corpus (text + JSON + filters) ----------------
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}")
require_ok("${rc}" "${err}" "verify text")
require_contains("${out}" "PASS placeholder_demo kind=replay" "verify text")
require_contains("${out}" "PASS avsync_manual_scheduler kind=avsync" "verify text")
require_contains("${out}" "summary: manifest=" "verify text")
require_contains("${out}" "entries=2 checked=2 passed=2 failed=0 ok=yes" "verify text")

run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}" --json)
require_ok("${rc}" "${err}" "verify json")
require_contains("${out}" "\"ok\": true" "verify json")
require_contains("${out}" "\"entries_total\": 2" "verify json")
require_contains("${out}" "\"entries_checked\": 2" "verify json")
require_contains("${out}" "\"passed\": 2" "verify json")
require_contains("${out}" "\"failed\": 0" "verify json")
require_contains("${out}" "\"codec_ok\": true" "verify json")
require_contains("${out}" "\"live_record_ok\": true" "verify json")

run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}"
        --only placeholder_demo --kind replay --verbose --json)
require_ok("${rc}" "${err}" "verify replay verbose")
require_contains("${out}" "\"entries_checked\": 1" "verify replay verbose")
require_contains("${out}" "\"trace_text\":" "verify replay verbose")
require_contains("${out}" "HDR trace=1" "verify replay verbose")
require_contains("${out}" "\"binary_bytes\": 2114" "verify replay verbose")

run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}"
        --kind avsync --verbose --json)
require_ok("${rc}" "${err}" "verify avsync verbose")
require_contains("${out}" "\"entries_checked\": 1" "verify avsync verbose")
require_contains("${out}" "\"report_text\":" "verify avsync verbose")
require_contains("${out}" "PresentationScheduler report" "verify avsync verbose")

# --- list ------------------------------------------------------------------
run_cmd(out err rc "${DG_REGRESSION_BIN}" list --manifest "${manifest}")
require_ok("${rc}" "${err}" "list text")
require_contains("${out}" "placeholder_demo kind=replay" "list text")
require_contains("${out}" "regenerate=placeholder_demo" "list text")
require_contains("${out}" "avsync_manual_scheduler kind=avsync" "list text")

run_cmd(out err rc "${DG_REGRESSION_BIN}" list --manifest "${manifest}" --kind replay --json)
require_ok("${rc}" "${err}" "list json")
require_contains("${out}" "\"contract\": \"dg-replay-golden\"" "list json")
require_contains("${out}" "\"version\": 1" "list json")
require_contains("${out}" "\"id\": \"placeholder_demo\"" "list json")

# --- run single entry with output artifacts --------------------------------
run_cmd(out err rc "${DG_REGRESSION_BIN}" run --manifest "${manifest}"
        --only placeholder_demo --trace-out "${trace_out}" --json)
require_ok("${rc}" "${err}" "run replay")
require_contains("${out}" "\"ok\": true" "run replay")
require_contains("${out}" "\"id\": \"placeholder_demo\"" "run replay")
if(NOT EXISTS "${trace_out}")
  message(FATAL_ERROR "run replay: trace output missing")
endif()
file(READ "${trace_out}" trace_text)
require_contains("${trace_text}" "HDR trace=1 format=1 scenario=placeholder_demo" "run replay trace")
require_contains("${trace_text}" "END frames=33" "run replay trace")

run_cmd(out err rc "${DG_REGRESSION_BIN}" run --manifest "${manifest}"
        --only avsync_manual_scheduler --report-out "${report_out}")
require_ok("${rc}" "${err}" "run avsync")
require_contains("${out}" "PASS avsync_manual_scheduler" "run avsync")
if(NOT EXISTS "${report_out}")
  message(FATAL_ERROR "run avsync: report output missing")
endif()
file(READ "${report_out}" report_text)
require_contains("${report_text}" "PresentationScheduler report" "run avsync report")
require_contains("${report_text}" "ticks=90" "run avsync report")

# --- emit-replay matches the committed golden input ------------------------
run_cmd(out err rc "${DG_REGRESSION_BIN}" emit-replay --out "${emitted_replay}")
require_ok("${rc}" "${err}" "emit-replay")
require_contains("${out}" "recorded scenario=placeholder_demo" "emit-replay")
if(NOT EXISTS "${emitted_replay}")
  message(FATAL_ERROR "emit-replay: output file missing")
endif()
file(READ "${emitted_replay}" emitted_text)
file(READ "${golden_replay}" golden_text)
if(NOT "${emitted_text}" STREQUAL "${golden_text}")
  message(FATAL_ERROR "emit-replay: emitted JSON differs from committed golden input")
endif()

# --- update/tamper round-trip on a work copy -------------------------------
file(COPY "${manifest}" DESTINATION "${WORK_DIR}")
file(COPY "${golden_replay}" DESTINATION "${WORK_DIR}")
file(READ "${work_manifest}" manifest_text)
string(REPLACE "\"frames\": 33," "\"frames\": 34," tampered_manifest "${manifest_text}")
if(tampered_manifest STREQUAL manifest_text)
  message(FATAL_ERROR "could not construct tampered manifest")
endif()
file(WRITE "${work_manifest}" "${tampered_manifest}")

run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${work_manifest}")
require_rc("1" "${rc}" "${err}" "verify tampered metrics")
require_contains("${out}" "FAIL placeholder_demo" "verify tampered metrics")
require_contains("${out}" "metrics mismatch" "verify tampered metrics")
require_contains("${out}" "ok=no" "verify tampered metrics")

# Corrupt the golden JSON too; update must regenerate it.
file(WRITE "${work_replay}" "{}\n")
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${work_manifest}")
require_rc("1" "${rc}" "${err}" "verify corrupt replay json")
require_contains("${out}" "malformed replay JSON" "verify corrupt replay json")

run_cmd(out err rc "${DG_REGRESSION_BIN}" update --manifest "${work_manifest}")
require_ok("${rc}" "${err}" "update work copy")
require_contains("${out}" "updated=2" "update work copy")

run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${work_manifest}")
require_ok("${rc}" "${err}" "verify after update")

file(READ "${work_manifest}" updated_manifest)
if(NOT "${updated_manifest}" STREQUAL "${manifest_text}")
  message(FATAL_ERROR "update: manifest is not byte-identical to committed golden manifest")
endif()
file(READ "${work_replay}" updated_replay)
file(READ "${golden_replay}" committed_replay)
if(NOT "${updated_replay}" STREQUAL "${committed_replay}")
  message(FATAL_ERROR "update: regenerated replay JSON differs from committed golden input")
endif()

# Corrupt manifest JSON -> exit 1 (manifest/verification error).
file(WRITE "${bad_manifest}" "{\n")
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${bad_manifest}")
require_rc("1" "${rc}" "${err}" "verify malformed manifest")
require_contains("${out}" "FAIL manifest=" "verify malformed manifest")
run_cmd(out err rc "${DG_REGRESSION_BIN}" list --manifest "${bad_manifest}")
require_rc("1" "${rc}" "${err}" "list malformed manifest")
require_contains("${err}" "error:" "list malformed manifest")
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}" --only missing_entry)
require_rc("1" "${rc}" "${err}" "verify missing entry")
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}" --kind avsync --only placeholder_demo)
require_rc("1" "${rc}" "${err}" "verify kind mismatch")

# --- usage errors exit 2 ---------------------------------------------------
run_cmd(out err rc "${DG_REGRESSION_BIN}")
require_rc("2" "${rc}" "${err}" "no arguments")
run_cmd(out err rc "${DG_REGRESSION_BIN}" bogus-command)
require_rc("2" "${rc}" "${err}" "unknown command")
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify)
require_rc("2" "${rc}" "${err}" "verify without manifest")
run_cmd(out err rc "${DG_REGRESSION_BIN}" verify --manifest "${manifest}" --kind video)
require_rc("2" "${rc}" "${err}" "verify bad kind")
run_cmd(out err rc "${DG_REGRESSION_BIN}" list --manifest "${manifest}" --only placeholder_demo)
require_rc("2" "${rc}" "${err}" "list with unexpected option")
run_cmd(out err rc "${DG_REGRESSION_BIN}" run --manifest "${manifest}")
require_rc("2" "${rc}" "${err}" "run without --only")
run_cmd(out err rc "${DG_REGRESSION_BIN}" run --manifest "${manifest}"
        --only avsync_manual_scheduler --trace-out "${WORK_DIR}/bad_trace")
require_rc("2" "${rc}" "${err}" "run avsync with --trace-out")
run_cmd(out err rc "${DG_REGRESSION_BIN}" run --manifest "${manifest}"
        --only placeholder_demo --report-out "${WORK_DIR}/bad_report")
require_rc("2" "${rc}" "${err}" "run replay with --report-out")
run_cmd(out err rc "${DG_REGRESSION_BIN}" update --manifest "${manifest}" --json)
require_rc("2" "${rc}" "${err}" "update with --json")
run_cmd(out err rc "${DG_REGRESSION_BIN}" emit-replay)
require_rc("2" "${rc}" "${err}" "emit-replay without --out")

message(STATUS "dg_regression_runner CLI e2e passed")
