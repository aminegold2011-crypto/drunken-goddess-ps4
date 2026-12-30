// ScriptVm runtime integration adapter (task r14, clean-room).
#include "dg/event_runtime/runtime_adapter.hpp"

#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace dg::event_runtime {

ScriptRunReport drive_vm_to_completion(story::ScriptVm& vm,
                                       const ScriptRunPolicy& policy) {
  ScriptRunReport report;
  const double dt = policy.step_seconds > 0.0 ? policy.step_seconds : 1.0;
  std::size_t external_cursor = 0;
  int choices_used = 0;

  while (report.steps < policy.max_steps) {
    const story::VmStatus status = vm.status();
    if (status == story::VmStatus::Idle ||
        status == story::VmStatus::Finished ||
        status == story::VmStatus::Fault) {
      break;
    }
    if (status == story::VmStatus::WaitingAdvance && !policy.auto_advance) {
      break;
    }
    if (status == story::VmStatus::WaitingChoice &&
        (policy.default_choice < 1 ||
         choices_used >= policy.max_choices_per_script ||
         vm.choice_count() < 1)) {
      break;
    }
    if (status == story::VmStatus::WaitingExternal) {
      const bool has_matching_tag =
          external_cursor < policy.external_tags.size() &&
          (vm.waiting_tag().empty() ||
           vm.waiting_tag() == policy.external_tags[external_cursor]);
      if (!has_matching_tag && !policy.auto_resume_external) {
        break;
      }
    }

    ++report.steps;
    switch (status) {
      case story::VmStatus::Running:
        vm.step(0.0);
        break;
      case story::VmStatus::WaitingTimer:
        ++report.timer_steps;
        vm.step(dt);
        break;
      case story::VmStatus::WaitingAdvance:
        ++report.advances;
        vm.advance();
        break;
      case story::VmStatus::WaitingChoice: {
        int pick = policy.default_choice;
        if (pick > vm.choice_count()) {
          pick = vm.choice_count();
        }
        ++choices_used;
        ++report.choices;
        vm.choose(pick);
        break;
      }
      case story::VmStatus::WaitingExternal: {
        bool delivered = false;
        if (external_cursor < policy.external_tags.size()) {
          const std::string& tag = policy.external_tags[external_cursor];
          if (vm.waiting_tag().empty() || vm.waiting_tag() == tag) {
            ++external_cursor;
            ++report.externals;
            vm.deliver_event(tag);
            delivered = true;
          }
        }
        if (!delivered && policy.auto_resume_external) {
          ++report.externals;
          vm.resume_external();
        }
        break;
      }
      case story::VmStatus::Idle:
      case story::VmStatus::Finished:
      case story::VmStatus::Fault:
        break;
    }
  }

  report.final_status = vm.status();
  report.faulted = vm.faulted();
  report.last_error = vm.last_error();
  return report;
}

RuntimeAdapter::RuntimeAdapter(story::ScriptVm& vm, RuntimeState& state,
                               ConditionEvaluator& conditions,
                               EventRouter& router)
    : vm_(vm), state_(state), conditions_(conditions), router_(router) {}

RuntimeAdapter::~RuntimeAdapter() {
  if (attached_) {
    detach();
  }
}

void RuntimeAdapter::attach() {
  if (attached_) {
    return;
  }
  vm_.conditions().evaluator = conditions_.callback();
  vm_.set_event_sink([this](const story::OutputEvent& event) {
    ++events_seen_;
    state_.active_script = event.script_path;
    router_.dispatch(event);
  });
  attached_ = true;
}

void RuntimeAdapter::detach() {
  if (!attached_) {
    return;
  }
  vm_.set_event_sink(nullptr);
  vm_.conditions().evaluator = nullptr;
  attached_ = false;
}

ScriptRunReport RuntimeAdapter::run_script(std::string_view script_path,
                                           const ScriptRunPolicy& policy) {
  if (!attached_) {
    attach();
  }
  ScriptRunReport report;
  const int routed_before = router_.stats().total_events;
  if (!vm_.start(script_path)) {
    report.scripts = 1;
    report.final_status = vm_.status();
    report.faulted = vm_.faulted();
    report.last_error = vm_.last_error();
    return report;
  }
  report = drive_vm_to_completion(vm_, policy);
  report.scripts = 1;
  report.finished = vm_.finished() ? 1 : 0;
  report.events_emitted = static_cast<int>(vm_.events().size());
  report.events_routed = router_.stats().total_events - routed_before;
  report.commands_executed =
      static_cast<int>(vm_.executed_command_count());
  return report;
}

ScriptRunReport RuntimeAdapter::run_library(
    const story::ScriptLibrary& library, const ScriptRunPolicy& policy,
    std::vector<std::string>* non_finished) {
  if (!attached_) {
    attach();
  }
  ScriptRunReport total;
  for (const story::Script& script : library.scripts()) {
    const ScriptRunReport one = run_script(script.asset_path, policy);
    total.scripts += one.scripts;
    total.finished += one.finished;
    total.steps += one.steps;
    total.advances += one.advances;
    total.choices += one.choices;
    total.timer_steps += one.timer_steps;
    total.externals += one.externals;
    total.events_emitted += one.events_emitted;
    total.events_routed += one.events_routed;
    total.commands_executed += one.commands_executed;
    total.faulted = total.faulted || one.faulted;
    if (one.finished == 0 && non_finished != nullptr) {
      non_finished->push_back(script.asset_path);
    }
  }
  total.final_status =
      total.faulted
          ? story::VmStatus::Fault
          : (total.scripts > 0 && total.finished == total.scripts
                 ? story::VmStatus::Finished
                 : vm_.status());
  total.last_error = vm_.last_error();
  return total;
}

}  // namespace dg::event_runtime
