// PS4 input/save smoke core (task p65).
//
// SDK-free, host-testable checks shared between the PS4 smoke executable
// (dg_ps4_input_save_smoke, built only for DG_TARGET_PS4) and host unit tests
// (tests/ps4_smoke, which links the real OpenOrbis glue translation units
// against tests/input/fake_orbis + fake scePad/sceUserService sources):
//
//   1. run_ds4_mapping_self_test(): deterministic DS4 -> recovered action
//      mapping through the real src/input pipeline
//      (Ps4PadSample -> ps4_pad_sample_to_gamepad -> InputManager) for both
//      action sets, covering buttons, D-pad, sticks (digital + analog),
//      deadzones, triggers, auto-repeat, action-set edge suppression and
//      disconnect release. No SCE calls are made.
//   2. run_live_input_probe(): drives a real Ps4RuntimeInput (OpenOrbis
//      sceUserService + scePad on PS4; fake SCE glue in host tests), logs
//      mapped action transitions (GameControls) and reports whether a fresh
//      hardware pad sample was observed. No pad -> PENDING unless
//      require_fresh is set (hardware check is console-PENDING in CI).
//   3. run_persistence_smoke(): drives the real dg::persistence::
//      PersistenceService over real files under a dedicated smoke root:
//      typed round-trips, atomic save + .bak rotation, corrupt-primary
//      recovery from backup, double-corruption quarantine to defaults,
//      newer-schema refusal without overwrite, slot lifecycle/recovery,
//      language sync, load_all snapshot and artifact SHA-256 listing.
//
// Exit codes for run_smoke_cli(): 0 = all checks passed; 1 = usage error;
// 2 = input check failure; 3 = persistence check failure.
#pragma once

#include <cstdint>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

#include "input/ps4_runtime_input_sce.hpp"

namespace dg::ps4smoke {

// Collects smoke checks. Check lines are printed as "[ OK ] p65:<group> <name>"
// or "[FAIL] p65:<group> <name> -- <detail>" and info lines as "p65: <text>"
// so CI/console logs are greppable. `stream == nullptr` suppresses output
// (used by host unit tests).
class SmokeSink {
 public:
  explicit SmokeSink(std::FILE* stream = stdout);

  void info(const std::string& text);
  // Records one check; prints "[ OK ] p65:<group> <name>" or
  // "[FAIL] p65:<group> <name> -- <detail>". Returns `ok`.
  bool check(const char* group, const std::string& name, bool ok,
             const std::string& detail = {});
  int checks() const { return checks_; }
  int failures() const { return failures_; }
  int failures_in(const std::string& group) const;
  bool ok() const { return failures_ == 0; }

 private:
  std::FILE* stream_;
  int checks_ = 0;
  int failures_ = 0;
  std::vector<std::pair<std::string, int>> group_failures_;
};

// Deterministic DS4 mapping self-test (group "input"). Returns true when no
// input check failed.
bool run_ds4_mapping_self_test(SmokeSink& sink);

struct LiveInputOptions {
  int max_frames = 600;     // 10 s at 60 fps
  int frame_delay_ms = 16;  // pacing between polls; 0 = tight loop (tests)
  // When true, not observing a fresh pad sample is a hard input failure.
  // Default false: on a console without a controller the run reports PENDING
  // and still exercises the persistence phase.
  bool require_fresh = false;
};

struct LiveInputSummary {
  bool started = false;
  bool connected = false;
  bool fresh_observed = false;
  std::uint64_t polls = 0;
  std::uint64_t fresh_frames = 0;
  std::uint64_t action_transitions = 0;
  // "observed" (fresh pad sample seen), "pending" (none seen within the
  // window), or "disabled" (not run by the caller).
  std::string result = "pending";
  // Chronological action transitions, formatted "<ActionSet>:<Action>+/-",
  // e.g. "GameControls:Confirm+".
  std::vector<std::string> transitions;
};

// Drives `input` for options.max_frames polls. `before_poll(frame_index)` is
// invoked before each input.poll() (host tests use it to script fake scePad
// state per frame). Always stops the input before returning.
bool run_live_input_probe(
    dg::input::Ps4RuntimeInput& input, const LiveInputOptions& options,
    SmokeSink& sink, LiveInputSummary* summary = nullptr,
    const std::function<void(std::uint64_t)>& before_poll = {});

struct ArtifactDigest {
  std::string relative_path;
  std::uint64_t bytes = 0;
  std::string sha256_hex;
};

struct PersistenceSmokeSummary {
  bool ok = false;
  std::string root;
  std::vector<ArtifactDigest> artifacts;
};

// Removes only the known smoke files (primary/backup/quarantine/temp/lock for
// the five stores and 16 slots under `root` plus the `newer` sub-root). Never
// touches any file outside that layout; safe to call repeatedly.
void clean_smoke_root(const std::string& root);

// Runs the deterministic persistence smoke (group "save") under `root`, which
// is dedicated to this smoke run and wiped of known smoke files first. Prints
// "<root>/..." artifact sizes and SHA-256 digests via sink.info().
bool run_persistence_smoke(const std::string& root, SmokeSink& sink,
                           PersistenceSmokeSummary* summary = nullptr);

struct SmokeCliOptions {
  // Base save root for the smoke run. Empty selects the platform-resolved
  // root (dg::persistence::resolve_persistence_paths with app_name
  // "DrunkenGoddessReflux"); the smoke always writes under
  // "<base>/p65-smoke" so destructive corruption checks never touch real
  // player saves.
  std::string save_root;
  // Live scePad probe window in seconds; 0 disables the live phase.
  int input_seconds = 10;
  bool require_live = false;
  bool help = false;
};

bool parse_smoke_cli(int argc, char** argv, SmokeCliOptions& options,
                     std::string& error);
std::string smoke_usage(const char* argv0);

// Full PS4 smoke pass (mapping self-test, live pad probe unless disabled,
// persistence smoke). `out == nullptr` suppresses output.
int run_smoke_cli(int argc, char** argv, std::FILE* out = stdout);

}  // namespace dg::ps4smoke
