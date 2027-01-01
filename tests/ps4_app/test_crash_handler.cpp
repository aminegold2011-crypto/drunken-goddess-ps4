// fix02 host tests for the PS4 crash/exception handler and crash-report path.
//
// Covers:
//   * deterministic report formatting + sanitization (schema
//     dg.ps4-crash-report/1), report file naming/uniqueness, crash.log append,
//     and error handling when the directory cannot be created;
//   * CrashHandler install/restore/idempotence and invalid-directory failure;
//   * real subprocess crash paths: uncaught C++ exception (std::terminate),
//     SIGABRT and SIGSEGV fatal signals, and handleFatal() with primary report
//     directory failure falling back to the fallback directory. Each child must
//     exit with code 3, write a crash report + crash.log row, and append a
//     [FATAL] crash record to telemetry.log when telemetry is bound.
#include <chrono>
#include <csignal>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "core/app_telemetry.h"
#include "core/telemetry.h"
#include "ps4_app/crash_handler.h"

#if defined(_WIN32)
#include <process.h>
#else
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace {

int g_failures = 0;

#define CHECK(cond)                                                       \
  do {                                                                    \
    if (!(cond)) {                                                        \
      std::fprintf(stderr, "CHECK failed %s:%d: %s\n", __FILE__, __LINE__, \
                   #cond);                                                \
      ++g_failures;                                                       \
    }                                                                     \
  } while (false)

std::string g_exe_path;

std::string read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream out;
  out << in.rdbuf();
  return out.str();
}

bool contains(const std::string& text, const std::string& needle) {
  return text.find(needle) != std::string::npos;
}

std::size_t count_substr(const std::string& text, const std::string& needle) {
  std::size_t count = 0;
  std::size_t pos = 0;
  while ((pos = text.find(needle, pos)) != std::string::npos) {
    ++count;
    pos += needle.size();
  }
  return count;
}

std::filesystem::path make_temp_root() {
  const auto stamp =
      std::chrono::steady_clock::now().time_since_epoch().count();
  const std::filesystem::path root =
      std::filesystem::temp_directory_path() /
      ("dg_fix02_crash_" + std::to_string(stamp));
  std::error_code ec;
  std::filesystem::create_directories(root, ec);
  return root;
}

std::vector<std::string> list_reports(const std::filesystem::path& dir) {
  std::vector<std::string> out;
  std::error_code ec;
  if (!std::filesystem::is_directory(dir, ec)) {
    return out;
  }
  for (const auto& entry :
       std::filesystem::directory_iterator(dir, ec)) {
    if (!entry.is_regular_file()) {
      continue;
    }
    const std::string name = entry.path().filename().string();
    if (name.rfind("crash-", 0) == 0 &&
        name.size() >= 4 && name.substr(name.size() - 4) == ".txt") {
      out.push_back(entry.path().string());
    }
  }
  return out;
}

int run_child(const std::vector<std::string>& args) {
#if defined(_WIN32)
  std::vector<const char*> argv;
  argv.reserve(args.size() + 1);
  for (const std::string& arg : args) {
    argv.push_back(arg.c_str());
  }
  argv.push_back(nullptr);
  return static_cast<int>(
      _spawnv(_P_WAIT, argv[0], argv.data()));
#else
  std::vector<std::string> copy = args;
  std::vector<char*> argv;
  argv.reserve(copy.size() + 1);
  for (std::string& arg : copy) {
    argv.push_back(arg.data());
  }
  argv.push_back(nullptr);
  const pid_t pid = fork();
  if (pid == 0) {
    execv(argv[0], argv.data());
    _exit(127);
  }
  if (pid < 0) {
    return -1;
  }
  int status = 0;
  if (waitpid(pid, &status, 0) < 0) {
    return -1;
  }
  if (WIFEXITED(status)) {
    return WEXITSTATUS(status);
  }
  return -1;
#endif
}

int child_main(int argc, char** argv) {
  if (argc < 3) {
    return 90;
  }
  const std::string mode = argv[1];
  const std::string report_dir = argv[2];
  const std::string fallback_dir = argc >= 4 ? argv[3] : "";
  const std::string telemetry_path = argc >= 5 ? argv[4] : "-";

  // Heap-allocated so an uncaught exception does not unwind/destroy the
  // installed handler before std::terminate runs. The process exits via
  // _Exit() in the handler, so nothing is leaked beyond process lifetime.
  dg::core::AppTelemetry* telemetry = nullptr;
  if (telemetry_path != "-" && !telemetry_path.empty()) {
    dg::core::AppTelemetryOptions telemetry_options;
    telemetry_options.enabled = true;
    telemetry_options.log_file_path = telemetry_path;
    telemetry_options.echo_to_stderr = false;
    telemetry_options.install_fatal_handler = false;
    telemetry_options.attach_logger = false;
    telemetry = new dg::core::AppTelemetry();
    std::string telemetry_error;
    if (!telemetry->initialize(telemetry_options, nullptr, &telemetry_error)) {
      std::fprintf(stderr, "child: telemetry init failed: %s\n",
                   telemetry_error.c_str());
      std::_Exit(8);
    }
  }
  dg::ps4app::CrashHandler* handler = new dg::ps4app::CrashHandler();
  dg::ps4app::CrashHandlerOptions options;
  options.report_dir = report_dir;
  options.fallback_report_dir = fallback_dir;
  options.telemetry = telemetry != nullptr ? telemetry->telemetry() : nullptr;
  options.version = "fix02-test-1.0";
  options.log_file = "test.log";
  options.telemetry_file =
      telemetry_path != "-" ? telemetry_path : std::string();
  std::string error;
  if (!handler->install(options, &error)) {
    std::fprintf(stderr, "child: install failed: %s\n", error.c_str());
    std::_Exit(9);
  }
  if (mode == "--child-terminate") {
    handler->setCheckpoint("frame-loop");
    throw std::runtime_error("fix02 uncaught");
  }
  if (mode == "--child-abort") {
    handler->setCheckpoint("frame-loop");
    std::raise(SIGABRT);
    std::_Exit(10);
  }
  if (mode == "--child-segv") {
    handler->setCheckpoint("frame-loop");
    std::raise(SIGSEGV);
    std::_Exit(11);
  }
  if (mode == "--child-fatal-fallback") {
    handler->setCheckpoint("engine.start");
    dg::ps4app::CrashReport report;
    report.kind = "fatal";
    report.detail = "explicit fatal";
    handler->handleFatal(report, 3);
  }
  std::_Exit(12);
}

void test_format_and_writer(const std::filesystem::path& tmp_root) {
  std::printf("[test] crash_report_format_and_writer\n");
  dg::ps4app::CrashReport report;
  report.kind = "signal";
  report.detail = "SIGSEGV (11)";
  report.version = "v1";
  report.log_file = "l.log";
  report.telemetry_file = "t.log";
  report.checkpoint = "frame-loop";
  report.timestamp_utc = "2023-11-14T22:13:20Z";
  report.timestamp_unix = 1700000000ULL;

  const std::string expected =
      "Drunken Goddess Reflux PS4 crash report\n"
      "schema: dg.ps4-crash-report/1\n"
      "kind: signal\n"
      "detail: SIGSEGV (11)\n"
      "timestamp_utc: 2023-11-14T22:13:20Z\n"
      "timestamp_unix: 1700000000\n"
      "version: v1\n"
      "log_file: l.log\n"
      "telemetry_file: t.log\n"
      "checkpoint: frame-loop\n";
  CHECK(dg::ps4app::formatCrashReport(report) == expected);

  dg::ps4app::CrashReport dirty;
  dirty.kind = "bad\nkind";
  dirty.detail = std::string("bad\nline\there") + '\x01';
  dirty.timestamp_utc = "2023-11-14T22:13:20Z";
  dirty.timestamp_unix = 1700000000ULL;
  const std::string dirty_text = dg::ps4app::formatCrashReport(dirty);
  CHECK(contains(dirty_text, "kind: bad kind\n"));
  CHECK(contains(dirty_text, "detail: bad line here?\n"));

  dg::ps4app::CrashReport clocked;
  const std::string clocked_text = dg::ps4app::formatCrashReport(clocked);
  CHECK(!contains(clocked_text, "timestamp_unix: 0\n"));
  CHECK(contains(clocked_text, "timestamp_utc: "));
  CHECK(contains(clocked_text, "Z\n"));

  const std::filesystem::path dir = tmp_root / "writer" / "nested";
  dg::ps4app::CrashReportPaths paths;
  std::string error = "stale";
  CHECK(dg::ps4app::writeCrashReport(dir.string(), report, &paths, &error));
  CHECK(error.empty());
  CHECK(paths.directory == dir.string());
  CHECK(std::filesystem::path(paths.index_file) == (dir / "crash.log"));
  const std::string report_name =
      std::filesystem::path(paths.report_file).filename().string();
  CHECK(report_name.rfind("crash-1700000000-", 0) == 0);
  CHECK(report_name.size() > 4 &&
        report_name.substr(report_name.size() - 4) == ".txt");
  CHECK(std::filesystem::exists(paths.report_file));
  CHECK(read_file(paths.report_file) == expected);
  const std::string index_row =
      "2023-11-14T22:13:20Z [CRASH] kind=signal detail=SIGSEGV (11) report=" +
      paths.report_file + "\n";
  CHECK(read_file(paths.index_file) == index_row);

  dg::ps4app::CrashReportPaths paths2;
  CHECK(dg::ps4app::writeCrashReport(dir.string(), report, &paths2, &error));
  CHECK(paths2.report_file != paths.report_file);
  const std::string report_name2 =
      std::filesystem::path(paths2.report_file).filename().string();
  CHECK(report_name2.rfind("crash-1700000000-", 0) == 0);
  CHECK(report_name2.size() > 4 &&
        report_name2.substr(report_name2.size() - 6) == "-1.txt");
  const std::string index_text = read_file(paths.index_file);
  CHECK(count_substr(index_text, "[CRASH]") == 2);
  CHECK(count_substr(index_text, "\n") == 2);

  dg::ps4app::CrashReportPaths untouched;
  untouched.directory = "untouched";
  error.clear();
  CHECK(!dg::ps4app::writeCrashReport("", report, &untouched, &error));
  CHECK(!error.empty());
  CHECK(untouched.directory == "untouched");

  const std::filesystem::path blocker = tmp_root / "writer_blocker";
  {
    std::ofstream out(blocker.string(), std::ios::binary);
    out << "not a directory";
  }
  error.clear();
  CHECK(!dg::ps4app::writeCrashReport(blocker.string(), report, &untouched,
                                      &error));
  CHECK(error.find("cannot create crash report directory") !=
        std::string::npos);
  CHECK(untouched.directory == "untouched");

  const std::filesystem::path single = tmp_root / "writer_single";
  dg::ps4app::CrashReport one_line;
  one_line.kind = "fatal";
  one_line.detail = "line1\nline2";
  one_line.timestamp_utc = "2023-11-14T22:13:20Z";
  one_line.timestamp_unix = 1700000000ULL;
  dg::ps4app::CrashReportPaths one_paths;
  CHECK(dg::ps4app::writeCrashReport(single.string(), one_line, &one_paths,
                                     nullptr));
  CHECK(read_file(one_paths.index_file).find(
            "detail=line1 line2 report=") != std::string::npos);
}

void test_signal_names() {
  std::printf("[test] crash_signal_names\n");
  CHECK(std::string(dg::ps4app::crashSignalName(SIGABRT)) == "SIGABRT");
  CHECK(std::string(dg::ps4app::crashSignalName(SIGSEGV)) == "SIGSEGV");
  CHECK(std::string(dg::ps4app::crashSignalName(SIGFPE)) == "SIGFPE");
  CHECK(std::string(dg::ps4app::crashSignalName(SIGILL)) == "SIGILL");
#ifdef SIGBUS
  CHECK(std::string(dg::ps4app::crashSignalName(SIGBUS)) == "SIGBUS");
#endif
  CHECK(std::string(dg::ps4app::crashSignalName(SIGTERM)) == "SIGTERM");
  CHECK(std::string(dg::ps4app::crashSignalName(SIGINT)) == "SIGINT");
  CHECK(std::string(dg::ps4app::crashSignalName(12345)) == "SIG?");
}

void test_handler_install_restore(const std::filesystem::path& tmp_root) {
  std::printf("[test] crash_handler_install_restore\n");
  dg::ps4app::CrashHandler handler;
  dg::ps4app::CrashHandlerOptions options;
  options.report_dir = (tmp_root / "handler_primary").string();
  options.fallback_report_dir = (tmp_root / "handler_fallback").string();
  options.version = "unit-v1";
  options.log_file = "unit.log";
  options.telemetry_file = "unit_tel.log";
  std::string error = "stale";
  CHECK(handler.install(options, &error));
  CHECK(error.empty());
  CHECK(handler.installed());
  CHECK(std::filesystem::is_directory(options.report_dir));
  CHECK(std::filesystem::is_directory(options.fallback_report_dir));
  handler.setCheckpoint("engine.initialize");
  // Idempotent re-install while installed.
  error.clear();
  CHECK(handler.install(options, &error));
  CHECK(handler.installed());
  handler.restore();
  CHECK(!handler.installed());
  handler.restore();
  CHECK(!handler.installed());

  // Primary directory unusable, but fallback valid: install succeeds.
  const std::filesystem::path blocker = tmp_root / "handler_blocker";
  {
    std::ofstream out(blocker.string(), std::ios::binary);
    out << "not a directory";
  }
  dg::ps4app::CrashHandler fallback_handler;
  dg::ps4app::CrashHandlerOptions fallback_options;
  fallback_options.report_dir = blocker.string();
  fallback_options.fallback_report_dir =
      (tmp_root / "handler_fb_ok").string();
  fallback_options.version = "unit-v1";
  CHECK(fallback_handler.install(fallback_options, &error));
  CHECK(fallback_handler.installed());
  fallback_handler.restore();
  CHECK(!fallback_handler.installed());

  // Both directories unusable: install fails and installs no handler.
  const std::filesystem::path blocker2 = tmp_root / "handler_blocker2";
  {
    std::ofstream out(blocker2.string(), std::ios::binary);
    out << "not a directory";
  }
  dg::ps4app::CrashHandler bad_handler;
  dg::ps4app::CrashHandlerOptions bad_options;
  bad_options.report_dir = blocker.string();
  bad_options.fallback_report_dir = blocker2.string();
  error.clear();
  CHECK(!bad_handler.install(bad_options, &error));
  CHECK(!bad_handler.installed());
  CHECK(contains(error, "cannot create crash report directories"));
}

void test_child_crash_paths(const std::filesystem::path& tmp_root) {
  std::printf("[test] crash_handler_subprocess_paths\n");
  CHECK(!g_exe_path.empty());

  // Uncaught C++ exception -> std::terminate handler.
  {
    const std::filesystem::path dir = tmp_root / "child_terminate";
    const std::filesystem::path fb = tmp_root / "child_terminate_fb";
    const std::filesystem::path tel = tmp_root / "child_terminate_tel.log";
    const int code = run_child({g_exe_path, "--child-terminate", dir.string(),
                                fb.string(), tel.string()});
    CHECK(code == 3);
    const std::vector<std::string> reports = list_reports(dir);
    CHECK(reports.size() == 1);
    if (!reports.empty()) {
      const std::string body = read_file(reports[0]);
      CHECK(contains(body, "schema: dg.ps4-crash-report/1\n"));
      CHECK(contains(body, "kind: uncaught-exception\n"));
      CHECK(contains(body, "detail: "));
      CHECK(contains(body, "runtime_error"));
      CHECK(contains(body, "fix02 uncaught"));
      CHECK(contains(body, "version: fix02-test-1.0\n"));
      CHECK(contains(body, "log_file: test.log\n"));
      CHECK(contains(body, "telemetry_file: " + tel.string() + "\n"));
      CHECK(contains(body, "checkpoint: frame-loop\n"));
    }
    const std::string index = read_file((dir / "crash.log").string());
    CHECK(contains(index, "[CRASH] kind=uncaught-exception detail="));
    CHECK(contains(index, " report=" + dir.string() + "/"));
    const std::string tel_text = read_file(tel.string());
    CHECK(contains(tel_text, "[FATAL] crash: FATAL message=crash report="));
    CHECK(contains(tel_text, "kind=uncaught-exception"));
    std::printf("terminate: exit=%d reports=%zu\n", code, reports.size());
  }

  // SIGABRT fatal signal.
  {
    const std::filesystem::path dir = tmp_root / "child_abort";
    const std::filesystem::path fb = tmp_root / "child_abort_fb";
    const int code = run_child({g_exe_path, "--child-abort", dir.string(),
                                fb.string()});
    CHECK(code == 3);
    const std::vector<std::string> reports = list_reports(dir);
    CHECK(reports.size() == 1);
    if (!reports.empty()) {
      const std::string body = read_file(reports[0]);
      CHECK(contains(body, "kind: signal\n"));
      CHECK(contains(body, "detail: SIGABRT ("));
      CHECK(contains(body, "checkpoint: frame-loop\n"));
      CHECK(contains(body, "version: fix02-test-1.0\n"));
    }
    CHECK(contains(read_file((dir / "crash.log").string()),
                   "[CRASH] kind=signal detail=SIGABRT ("));
    std::printf("abort: exit=%d reports=%zu\n", code, reports.size());
  }

  // SIGSEGV fatal signal.
  {
    const std::filesystem::path dir = tmp_root / "child_segv";
    const std::filesystem::path fb = tmp_root / "child_segv_fb";
    const int code = run_child({g_exe_path, "--child-segv", dir.string(),
                                fb.string()});
    CHECK(code == 3);
    const std::vector<std::string> reports = list_reports(dir);
    CHECK(reports.size() == 1);
    if (!reports.empty()) {
      const std::string body = read_file(reports[0]);
      CHECK(contains(body, "kind: signal\n"));
      CHECK(contains(body, "detail: SIGSEGV ("));
      CHECK(contains(body, "checkpoint: frame-loop\n"));
    }
    std::printf("segv: exit=%d reports=%zu\n", code, reports.size());
  }

  // handleFatal() when the primary report directory is unusable: the fallback
  // directory receives the report and telemetry records the fatal message.
  {
    const std::filesystem::path blocker = tmp_root / "child_fatal_blocker";
    {
      std::ofstream out(blocker.string(), std::ios::binary);
      out << "not a directory";
    }
    const std::filesystem::path fb = tmp_root / "child_fatal_fb";
    const std::filesystem::path tel = tmp_root / "child_fatal_tel.log";
    const int code = run_child({g_exe_path, "--child-fatal-fallback",
                                blocker.string(), fb.string(), tel.string()});
    CHECK(code == 3);
    const std::vector<std::string> reports = list_reports(fb);
    CHECK(reports.size() == 1);
    if (!reports.empty()) {
      const std::string body = read_file(reports[0]);
      CHECK(contains(body, "kind: fatal\n"));
      CHECK(contains(body, "detail: explicit fatal\n"));
      CHECK(contains(body, "checkpoint: engine.start\n"));
      CHECK(contains(body, "version: fix02-test-1.0\n"));
      CHECK(contains(body, "schema: dg.ps4-crash-report/1\n"));
      CHECK(contains(body, "timestamp_utc: "));
    }
    const std::string index = read_file((fb / "crash.log").string());
    CHECK(contains(index, "[CRASH] kind=fatal detail=explicit fatal report="));
    const std::string tel_text = read_file(tel.string());
    CHECK(contains(tel_text, "[FATAL] crash: FATAL message=crash report="));
    CHECK(contains(tel_text, "kind=fatal"));
    std::printf("fatal-fallback: exit=%d reports=%zu\n", code,
                reports.size());
  }
}

}  // namespace

int main(int argc, char** argv) {
  if (argc >= 2 && std::string(argv[1]).rfind("--child-", 0) == 0) {
    return child_main(argc, argv);
  }
  g_exe_path = std::filesystem::absolute(argv[0]).string();
  const std::filesystem::path tmp_root = make_temp_root();
  std::error_code ec;
  std::filesystem::create_directories(tmp_root, ec);
  CHECK(!ec);

  test_format_and_writer(tmp_root);
  test_signal_names();
  test_handler_install_restore(tmp_root);
  test_child_crash_paths(tmp_root);

  std::filesystem::remove_all(tmp_root, ec);
  if (g_failures == 0) {
    std::printf("dg_ps4_crash_handler_tests: PASS\n");
    return 0;
  }
  std::printf("dg_ps4_crash_handler_tests: FAIL (%d checks)\n", g_failures);
  return 1;
}
