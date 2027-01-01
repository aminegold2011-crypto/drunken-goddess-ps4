// fix05 helper agent-29: policy contrast for non-movie external waits.
// Runs the same recovered scripts through ScriptVm + RuntimeAdapter with the
// pre-a39 default policy (auto_resume_external = true) versus the a39
// RuntimeEngine policy (auto_resume_external = false).
#include <cstdio>
#include <string>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/search_runtime.h"

int main() {
  using dg::story::status_name;
  const std::vector<std::string> scripts = {
      "/Game/Bacchus/EventScript/Event/EVENT_110/CS_EVENT_110_00",
      "/Game/Bacchus/EventScript/Event/EVENT_GoddessFragment/"
      "CS_EVENT_GoddessFragment_00",
      "/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Wait_Select",
      "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_01",
      "/Game/Bacchus/EventScript/Event/EVENT_230/CS_EVENT_230_00",
      "/Game/Bacchus/EventScript/Search/CS_Search_BarDrink",
      "/Game/Bacchus/EventScript/Event/EVENT_040/CS_EVENT_040_01",
      "/Game/Bacchus/EventScript/Event/EVENT_070/CS_EVENT_070_01",
      "/Game/Bacchus/EventScript/Event/EVENT_220/CS_EVENT_220_01",
      "/Game/Bacchus/EventScript/Event/EVENT_000/CS_EVENT_000_00",
  };
  auto loaded = dg::story::ScriptLibrary::load_from_file(
      "C:/dgps4-a29/repo/analysis/gameplay/story_bundle.json");
  if (!loaded.ok()) {
    std::printf("story library load failed: %s\n",
                loaded.error().message.c_str());
    return 2;
  }
  auto library = loaded.take();
  const auto* catalog = &dg::gameplay::search::default_catalog();

  dg::event_runtime::ScriptRunPolicy default_policy;
  dg::event_runtime::ScriptRunPolicy engine_policy;
  engine_policy.auto_resume_external = false;

  int default_finished = 0;
  int engine_finished = 0;
  for (const std::string& script : scripts) {
    // Fresh VM/adapter per policy per script.
    auto run = [&](const dg::event_runtime::ScriptRunPolicy& policy,
                   std::string* wait_reason) -> dg::event_runtime::ScriptRunReport {
      dg::story::ScriptVm vm(library, dg::story::VmConfig{});
      dg::event_runtime::RuntimeState state =
          dg::event_runtime::make_runtime_state(catalog);
      dg::event_runtime::ConditionEvaluator evaluator;
      evaluator.set_state(state);
      dg::event_runtime::EventRouter router;
      router.bind_runtime_services(state, catalog);
      dg::event_runtime::RuntimeAdapter adapter(vm, state, evaluator, router);
      adapter.attach();
      auto report = adapter.run_script(script, policy);
      *wait_reason = vm.wait_reason();
      return report;
    };
    std::string default_reason;
    std::string engine_reason;
    const auto d = run(default_policy, &default_reason);
    const auto e = run(engine_policy, &engine_reason);
    default_finished += d.finished;
    engine_finished += e.finished;
    std::printf(
        "script=%s default_policy[finished=%d status=%s reason=%s] "
        "engine_policy[finished=%d status=%s reason=%s]\n",
        script.c_str(), d.finished, status_name(d.final_status),
        default_reason.c_str(), e.finished, status_name(e.final_status),
        engine_reason.c_str());
  }
  std::printf("summary: default_auto_resume_finished=%d/%zu "
              "engine_policy_finished=%d/%zu\n",
              default_finished, scripts.size(), engine_finished, scripts.size());
  return 0;
}
