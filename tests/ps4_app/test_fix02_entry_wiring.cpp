// fix02 host tests: shared asset registry (single mount / no double resident
// bytes), engine->facade startup order + INIT telemetry, and the recovered
// boot language selection flow.
//
// No PS4 SDK headers are included. The PS4-only ps4_runtime_ports.cpp adopts
// the engine's registry through the same dg::ps4app::adoptSharedAssetRegistry()
// helper exercised here; the PS4 translation unit itself is syntax-checked with
// clang++ for DG_TARGET_PS4.
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include "assets/asset_registry.h"
#include "core/app_telemetry.h"
#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_startup.h"
#include "ps4_app/shared_assets.h"

#ifndef DG_FIX02_REPO_ROOT
#define DG_FIX02_REPO_ROOT "."
#endif
#ifndef DG_FIX02_ASSET_FIXTURE_DIR
#define DG_FIX02_ASSET_FIXTURE_DIR "asset_registry_fixture"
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

std::filesystem::path make_temp_root(const std::string& tag) {
  const auto stamp =
      std::chrono::steady_clock::now().time_since_epoch().count();
  const std::filesystem::path root =
      std::filesystem::temp_directory_path() /
      ("dg_fix02_" + tag + "_" + std::to_string(stamp));
  std::error_code ec;
  std::filesystem::create_directories(root, ec);
  return root;
}

using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeFlowState;

// Number of distinct registry objects holding pack bytes (by registry pointer).
std::size_t distinct_registries(
    const std::vector<std::shared_ptr<dg::assets::AssetRegistry>>& registries) {
  std::vector<const dg::assets::AssetRegistry*> seen;
  for (const auto& registry : registries) {
    if (!registry) {
      continue;
    }
    bool found = false;
    for (const auto* existing : seen) {
      if (existing == registry.get()) {
        found = true;
        break;
      }
    }
    if (!found) {
      seen.push_back(registry.get());
    }
  }
  return seen.size();
}

// Sum of pack bytes over each distinct registry exactly once: the resident
// dgpack byte allocation when the listed owners share or duplicate registries.
std::uint64_t unique_resident_pack_bytes(
    const std::vector<std::shared_ptr<dg::assets::AssetRegistry>>& registries) {
  std::vector<const dg::assets::AssetRegistry*> seen;
  std::uint64_t total = 0;
  for (const auto& registry : registries) {
    if (!registry) {
      continue;
    }
    bool found = false;
    for (const auto* existing : seen) {
      if (existing == registry.get()) {
        found = true;
        break;
      }
    }
    if (!found) {
      seen.push_back(registry.get());
      total += dg::ps4app::assetPackBytes(registry.get());
    }
  }
  return total;
}

RuntimeEngineConfig make_engine_config(const std::string& save_root) {
  RuntimeEngineConfig config;
  config.repo_root = DG_FIX02_REPO_ROOT;
  config.save_root = save_root;
  config.language = "en";
  config.system_language.clear();
  config.select_language.clear();
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  auto fake_clock = std::make_shared<std::uint64_t>(1000000000ULL);
  config.state_clock = [fake_clock]() -> std::uint64_t {
    *fake_clock += 1000000ULL;
    return *fake_clock;
  };
  config.overlay_callback = [](double, RuntimeFlowState) {};
  return config;
}

void test_shared_asset_registry(const std::filesystem::path& tmp_root) {
  std::printf("[test] shared_asset_registry_single_mount\n");
  const std::filesystem::path fixture_dir = DG_FIX02_ASSET_FIXTURE_DIR;
  CHECK(std::filesystem::exists(fixture_dir / "manifest.json"));

  // Mount the synthetic multi-pack fixture directly once.
  dg::assets::AssetRegistry::MountOptions options;
  options.asset_root = fixture_dir.string();
  options.verify_pack_sha256 = true;
  dg::assets::AssetRegistry direct;
  const dg::assets::Status mount_status =
      dg::assets::AssetRegistry::mount(options, direct);
  if (!mount_status.ok()) {
    std::printf("fixture mount failed: %s\n", mount_status.message.c_str());
  }
  CHECK(mount_status.ok());
  CHECK(direct.mounted());
  CHECK(direct.packs().size() == 9);
  CHECK(direct.entries().size() == 22);
  const std::uint64_t fixture_bytes = dg::ps4app::assetPackBytes(&direct);
  CHECK(fixture_bytes == 58030);
  CHECK(dg::ps4app::assetPackCount(&direct) == 9);
  std::printf("fixture packs=%zu entries=%zu pack_bytes=%llu\n",
              direct.packs().size(), direct.entries().size(),
              static_cast<unsigned long long>(fixture_bytes));

  // Null / unmounted helpers.
  std::shared_ptr<dg::assets::AssetRegistry> target;
  CHECK(!dg::ps4app::adoptSharedAssetRegistry(nullptr, target));
  CHECK(target == nullptr);
  std::shared_ptr<dg::assets::AssetRegistry> unmounted =
      std::make_shared<dg::assets::AssetRegistry>();
  CHECK(!dg::ps4app::adoptSharedAssetRegistry(unmounted, target));
  CHECK(target == nullptr);
  CHECK(dg::ps4app::assetPackBytes(nullptr) == 0);
  CHECK(dg::ps4app::assetPackCount(nullptr) == 0);

  // 1. Engine adopts a pre-mounted shared registry: zero mount calls.
  {
    RuntimeEngineConfig config =
        make_engine_config((tmp_root / "save_adopt").string());
    config.shared_assets = std::make_shared<dg::assets::AssetRegistry>(
        std::move(direct));
    config.enable_assets = true;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    if (!engine.initialized()) {
      std::printf("adopt initialize error: %s\n", error.c_str());
    }
    const auto& status = engine.status();
    CHECK(status.assets_mounted);
    CHECK(status.asset_mount_count == 0u);
    CHECK(status.asset_registry_shared);
    CHECK(status.asset_pack_count == 9);
    CHECK(status.asset_pack_bytes == fixture_bytes);
    CHECK(engine.assetRegistry() != nullptr);
    CHECK(engine.assetRegistry()->mounted());
    // Ps4RuntimePorts adopts the engine's registry with the same helper.
    std::shared_ptr<dg::assets::AssetRegistry> ports_assets;
    CHECK(dg::ps4app::adoptSharedAssetRegistry(engine.assetRegistry(),
                                               ports_assets));
    CHECK(ports_assets.get() == engine.assetRegistry().get());
    CHECK(dg::ps4app::assetPackBytes(ports_assets.get()) == fixture_bytes);
    const std::vector<std::shared_ptr<dg::assets::AssetRegistry>> owners = {
        engine.assetRegistry(), ports_assets};
    CHECK(distinct_registries(owners) == 1);
    CHECK(unique_resident_pack_bytes(owners) == fixture_bytes);
    std::printf(
        "adopted engine+ports distinct_registries=%zu pack_bytes=%llu "
        "engine_mounts=%u\n",
        distinct_registries(owners),
        static_cast<unsigned long long>(unique_resident_pack_bytes(owners)),
        status.asset_mount_count);
    engine.shutdown();
    CHECK(engine.assetRegistry() == nullptr);
  }

  // 2. Engine self-mount path performs exactly one mount; a second engine
  //    adopting its registry performs none and shares the same pointer.
  std::shared_ptr<dg::assets::AssetRegistry> self_registry;
  {
    RuntimeEngineConfig config =
        make_engine_config((tmp_root / "save_self").string());
    config.shared_assets.reset();
    config.asset_root = fixture_dir.string();
    config.enable_assets = true;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    if (!engine.initialized()) {
      std::printf("self initialize error: %s\n", error.c_str());
    }
    const auto& status = engine.status();
    CHECK(status.assets_mounted);
    CHECK(status.asset_mount_count == 1u);
    CHECK(!status.asset_registry_shared);
    CHECK(status.asset_pack_count == 9);
    CHECK(status.asset_pack_bytes == fixture_bytes);
    self_registry = engine.assetRegistry();
    CHECK(self_registry != nullptr);
    CHECK(self_registry->mounted());
    engine.shutdown();
  }
  std::printf("self-mount engine_mounts=1 pack_bytes=%llu\n",
              static_cast<unsigned long long>(fixture_bytes));

  // 3. Second engine adopts the first engine's registry (the PS4 entry's
  //    before/after pattern is engine.initialize -> ports adopt).
  std::shared_ptr<dg::assets::AssetRegistry> adopted_registry;
  {
    RuntimeEngineConfig config =
        make_engine_config((tmp_root / "save_adopt2").string());
    config.shared_assets = self_registry;
    config.enable_assets = true;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    const auto& status = engine.status();
    CHECK(status.assets_mounted);
    CHECK(status.asset_mount_count == 0u);
    CHECK(status.asset_registry_shared);
    CHECK(status.asset_pack_count == 9);
    CHECK(status.asset_pack_bytes == fixture_bytes);
    adopted_registry = engine.assetRegistry();
    CHECK(adopted_registry.get() == self_registry.get());
    std::shared_ptr<dg::assets::AssetRegistry> ports_assets;
    CHECK(dg::ps4app::adoptSharedAssetRegistry(engine.assetRegistry(),
                                               ports_assets));
    const std::vector<std::shared_ptr<dg::assets::AssetRegistry>> owners = {
        self_registry, adopted_registry, ports_assets};
    CHECK(distinct_registries(owners) == 1);
    const std::uint64_t fixed_bytes = unique_resident_pack_bytes(owners);
    CHECK(fixed_bytes == fixture_bytes);
    std::printf(
        "shared fix02: distinct_registries=%zu resident_pack_bytes=%llu "
        "(engine.mounts=1, adopted.mounts=0, ports.mounts=0)\n",
        distinct_registries(owners),
        static_cast<unsigned long long>(fixed_bytes));
    engine.shutdown();
  }

  // 4. Baseline (pre-fix p95 pattern): two independent mounts hold two full
  //    copies of the pack bytes.
  {
    RuntimeEngineConfig config =
        make_engine_config((tmp_root / "save_dup").string());
    config.shared_assets.reset();
    config.asset_root = fixture_dir.string();
    config.enable_assets = true;
    RuntimeEngine duplicate(std::move(config));
    std::string error;
    CHECK(duplicate.initialize(&error));
    const auto& status = duplicate.status();
    CHECK(status.asset_mount_count == 1u);
    CHECK(!status.asset_registry_shared);
    CHECK(duplicate.assetRegistry().get() != self_registry.get());
    const std::vector<std::shared_ptr<dg::assets::AssetRegistry>> owners = {
        self_registry, duplicate.assetRegistry()};
    CHECK(distinct_registries(owners) == 2);
    const std::uint64_t baseline_bytes = unique_resident_pack_bytes(owners);
    CHECK(baseline_bytes == fixture_bytes * 2);
    CHECK(unique_resident_pack_bytes({self_registry, adopted_registry}) ==
          baseline_bytes / 2);
    std::printf(
        "baseline double mount: distinct_registries=%zu "
        "resident_pack_bytes=%llu\n",
        distinct_registries(owners),
        static_cast<unsigned long long>(baseline_bytes));
    duplicate.shutdown();
  }
}

void test_startup_order_telemetry(const std::filesystem::path& tmp_root) {
  std::printf("[test] startup_order_and_init_telemetry\n");
  const std::string log_path = (tmp_root / "init_telemetry.log").string();
  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = true;
  telemetry_options.log_file_path = log_path;
  telemetry_options.echo_to_stderr = false;
  telemetry_options.install_fatal_handler = false;
  telemetry_options.attach_logger = false;
  dg::core::AppTelemetry telemetry;
  std::string telemetry_error;
  CHECK(telemetry.initialize(telemetry_options, nullptr, &telemetry_error));
  CHECK(telemetry.enabled());

  // Correct order.
  dg::ps4app::StartupOrderRecorder recorder;
  std::vector<std::string> ran;
  const bool ok = dg::ps4app::runStartupSequence(
      recorder,
      [&ran](std::string* detail) {
        ran.push_back("engine.initialize");
        if (detail != nullptr) detail->clear();
        return true;
      },
      [&ran](std::string* detail) {
        ran.push_back("engine.start");
        if (detail != nullptr) detail->clear();
        return true;
      },
      [&ran](std::string* detail) {
        ran.push_back("facade.start");
        if (detail != nullptr) detail->clear();
        return true;
      },
      telemetry.telemetry(), nullptr);
  CHECK(ok);
  CHECK(ran.size() == 3);
  CHECK(ran.size() == 3 && ran[0] == "engine.initialize" &&
        ran[1] == "engine.start" && ran[2] == "facade.start");
  CHECK(recorder.events().size() == 3);
  CHECK(recorder.recorded(dg::ps4app::StartupStep::EngineInitialize));
  CHECK(recorder.recorded(dg::ps4app::StartupStep::EngineStart));
  CHECK(recorder.recorded(dg::ps4app::StartupStep::FacadeStart));
  CHECK(recorder.sequenceOf(dg::ps4app::StartupStep::EngineInitialize) == 1);
  CHECK(recorder.sequenceOf(dg::ps4app::StartupStep::EngineStart) == 2);
  CHECK(recorder.sequenceOf(dg::ps4app::StartupStep::FacadeStart) == 3);
  CHECK(recorder.engineBeforeFacade());
  CHECK(recorder.engineStartAfterInitialize());
  CHECK(recorder.orderLine() ==
        "engine.initialize=1,engine.start=2,facade.start=3");
  CHECK(recorder.verdict() == "ok");
  const std::string expected_message =
      "order=engine.initialize=1,engine.start=2,facade.start=3 "
      "engine_before_facade=1 engine_start_after_initialize=1 verdict=ok";
  CHECK(recorder.telemetryMessage() == expected_message);

  // Simulated pre-fix order (facade.start first): verdict must flag it.
  dg::ps4app::StartupOrderRecorder wrong;
  wrong.record(dg::ps4app::StartupStep::FacadeStart);
  wrong.record(dg::ps4app::StartupStep::EngineInitialize);
  wrong.record(dg::ps4app::StartupStep::EngineStart);
  CHECK(!wrong.engineBeforeFacade());
  CHECK(wrong.engineStartAfterInitialize());
  CHECK(contains(wrong.verdict(),
                 "facade.start recorded before engine.initialize"));
  CHECK(contains(wrong.verdict(), "facade.start recorded before engine.start"));
  CHECK(wrong.orderLine() ==
        "engine.initialize=2,engine.start=3,facade.start=1");
  CHECK(contains(wrong.telemetryMessage(), "engine_before_facade=0"));
  CHECK(!contains(wrong.telemetryMessage(), "verdict=ok"));
  const std::string wrong_message =
      dg::ps4app::emitStartupOrderTelemetry(wrong, telemetry.telemetry());
  CHECK(wrong_message == wrong.telemetryMessage());

  // Missing steps are reported too.
  dg::ps4app::StartupOrderRecorder partial;
  partial.record(dg::ps4app::StartupStep::EngineInitialize);
  CHECK(contains(partial.verdict(), "missing engine.start"));
  CHECK(contains(partial.verdict(), "missing facade.start"));
  CHECK(partial.telemetryMessage().find("order=engine.initialize=1,"
                                        "engine.start=0,facade.start=0") == 0);
  partial.clear();
  CHECK(partial.empty());
  CHECK(!partial.recorded(dg::ps4app::StartupStep::EngineInitialize));

  // Failure in engine.initialize stops before engine.start/facade.start.
  {
    dg::ps4app::StartupOrderRecorder failed;
    std::vector<std::string> failure_ran;
    std::string error = "stale";
    const bool failed_ok = dg::ps4app::runStartupSequence(
        failed,
        [&failure_ran](std::string* detail) {
          failure_ran.push_back("engine.initialize");
          if (detail != nullptr) *detail = "missing bundle";
          return false;
        },
        [&failure_ran](std::string*) {
          failure_ran.push_back("engine.start");
          return true;
        },
        [&failure_ran](std::string*) {
          failure_ran.push_back("facade.start");
          return true;
        },
        telemetry.telemetry(), &error);
    CHECK(!failed_ok);
    CHECK(error == "engine.initialize: missing bundle");
    CHECK(failure_ran.size() == 1 &&
          failure_ran[0] == "engine.initialize");
    CHECK(failed.events().size() == 1);
    CHECK(failed.orderLine() ==
          "engine.initialize=1,engine.start=0,facade.start=0");
    CHECK(contains(failed.telemetryMessage(), "verdict=missing engine.start"));
  }

  // Failure in engine.start stops before facade.start.
  {
    dg::ps4app::StartupOrderRecorder failed;
    std::string error;
    const bool failed_ok = dg::ps4app::runStartupSequence(
        failed,
        [](std::string*) { return true; },
        [](std::string* detail) {
          if (detail != nullptr) *detail = "boot slice failed: nope";
          return false;
        },
        [](std::string*) { return true; }, telemetry.telemetry(), &error);
    CHECK(!failed_ok);
    CHECK(error == "engine.start: boot slice failed: nope");
    CHECK(failed.events().size() == 2);
    CHECK(!failed.recorded(dg::ps4app::StartupStep::FacadeStart));
    CHECK(failed.orderLine() ==
          "engine.initialize=1,engine.start=2,facade.start=0");
  }

  // Name parsing round-trip.
  dg::ps4app::StartupStep parsed = dg::ps4app::StartupStep::Count;
  CHECK(dg::ps4app::parseStartupStep("engine.initialize", &parsed));
  CHECK(parsed == dg::ps4app::StartupStep::EngineInitialize);
  CHECK(dg::ps4app::parseStartupStep("engine.start", &parsed));
  CHECK(parsed == dg::ps4app::StartupStep::EngineStart);
  CHECK(dg::ps4app::parseStartupStep("facade.start", &parsed));
  CHECK(parsed == dg::ps4app::StartupStep::FacadeStart);
  CHECK(!dg::ps4app::parseStartupStep("bogus", &parsed));
  CHECK(!dg::ps4app::parseStartupStep("engine.start", nullptr));
  CHECK(std::string(dg::ps4app::startupStepName(
            dg::ps4app::StartupStep::Count)) == "unknown");

  telemetry.flush();
  const std::string log_text = read_file(log_path);
  CHECK(contains(log_text, " INIT: " + expected_message));
  CHECK(contains(log_text, " INIT: " + wrong_message));
  CHECK(count_substr(log_text, " INIT: ") == 4);
  CHECK(contains(log_text,
                 "order=engine.initialize=1,engine.start=0,facade.start=0"));
  CHECK(contains(log_text,
                 "order=engine.initialize=1,engine.start=2,facade.start=0"));
  std::printf("INIT telemetry records=%zu (1 ok + 1 wrong-order + 2 "
              "failure records)\n",
              count_substr(log_text, " INIT: "));
  telemetry.shutdown();
}

void test_language_flow(const std::filesystem::path& tmp_root) {
  std::printf("[test] boot_language_selection_flow\n");
  struct Case {
    const char* select_language;
    const char* expected_boot_language;
    const char* expected_ui_language;
    bool expect_start_ok;
  };
  const Case cases[] = {
      {"", "en", "en", true},
      {"ja", "ja", "ja", true},
      {"es-ES", "es-ES", "es", true},
      {"de", "de", "de", true},
      {"zz", "", "", false},
  };
  int index = 0;
  for (const Case& item : cases) {
    ++index;
    RuntimeEngineConfig config =
        make_engine_config((tmp_root / ("save_lang_" + std::to_string(index)))
                               .string());
    config.select_language = item.select_language;
    config.system_language.clear();
    config.enable_assets = false;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    if (!engine.initialized()) {
      std::printf("language case %d initialize error: %s\n", index,
                  error.c_str());
      continue;
    }
    const bool started = engine.start(&error);
    const auto& status = engine.status();
    if (item.expect_start_ok) {
      CHECK(started);
      if (!started) {
        std::printf("language case %d start error: %s\n", index,
                    error.c_str());
      }
      CHECK(status.boot_slice_ok);
      CHECK(status.boot_reached_title);
      CHECK(status.boot_language == item.expected_boot_language);
      CHECK(status.ui_language == item.expected_ui_language);
      std::printf("select='%s' -> boot_language=%s ui_language=%s ticks=%d\n",
                  item.select_language, status.boot_language.c_str(),
                  status.ui_language.c_str(), status.boot_ticks);
    } else {
      CHECK(!started);
      CHECK(!status.boot_slice_ok);
      CHECK(contains(error, "unsupported select_language: zz"));
      CHECK(contains(status.boot_error, "unsupported select_language: zz"));
      CHECK(status.ui_language == "en");  // fallback before any boot select
      std::printf("select='%s' -> rejected: %s\n", item.select_language,
                  error.c_str());
    }
    engine.shutdown();
  }
}

}  // namespace

int main() {
  const std::filesystem::path tmp_root = make_temp_root("entry_wiring");
  std::error_code ec;
  std::filesystem::create_directories(tmp_root, ec);
  CHECK(!ec);
  std::printf("fixture_dir=%s repo_root=%s\n", DG_FIX02_ASSET_FIXTURE_DIR,
              DG_FIX02_REPO_ROOT);

  test_shared_asset_registry(tmp_root);
  test_startup_order_telemetry(tmp_root);
  test_language_flow(tmp_root);

  std::filesystem::remove_all(tmp_root, ec);
  if (g_failures == 0) {
    std::printf("dg_ps4_fix02_entry_wiring_tests: PASS\n");
    return 0;
  }
  std::printf("dg_ps4_fix02_entry_wiring_tests: FAIL (%d checks)\n",
              g_failures);
  return 1;
}
