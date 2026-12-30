// Probe-local host fakes for the offline self-test (task s15).
//
// Only compiled into host builds. The fakes deliberately live in src/probe
// instead of reusing test-only headers so the probe executable can run its
// offline diagnostics without building tests.
#pragma once

#if defined(__ORBIS__)
#error "ps4_probe_host_fakes.hpp is host-only"
#endif

#include <cstdint>
#include <deque>
#include <string>
#include <vector>

#include "input/ps4_input_core.hpp"
#include "input/ps4_user_service.hpp"
#include "probe/ps4_probe_core.hpp"
#include "video/ps4_videoout.h"

namespace dg::probe::host {

struct HostComponentResult {
  bool passed = false;
  bool cleanupOk = true;
  std::string detail;
  std::vector<ProbeMetric> metrics;
};

class FakePadSource final : public input::Ps4PadSource {
 public:
  std::int32_t init_rc = 0;
  std::int32_t open_rc = 0;
  std::int32_t read_rc = 0;
  std::int32_t close_rc = 0;
  std::int32_t handle = 41;

  std::uint64_t init_calls = 0;
  std::uint64_t open_calls = 0;
  std::uint64_t read_calls = 0;
  std::uint64_t close_calls = 0;
  std::uint64_t info_calls = 0;
  std::uint64_t last_open_user = 0;
  std::uint64_t last_closed_handle = 0;

  void enqueue(const input::Ps4PadSample& sample) { samples_.push_back(sample); }
  void clear() { samples_.clear(); }

  std::int32_t init() override;
  std::int32_t open(std::int32_t user_id, std::int32_t port_type,
                    std::int32_t index) override;
  std::int32_t read(std::int32_t handle_value, input::Ps4PadReadApi api,
                    input::Ps4PadSample& out) override;
  std::int32_t close(std::int32_t handle_value) override;
  std::int32_t get_controller_info(std::int32_t handle_value,
                                   input::Ps4ControllerInfo& out) override;

 private:
  std::deque<input::Ps4PadSample> samples_;
};

class FakeUserServiceSource final : public input::Ps4UserServiceSource {
 public:
  std::int32_t init_rc = 0;
  std::int32_t initial_rc = 0;
  std::int32_t foreground_rc = 0;
  std::int32_t terminate_rc = 0;
  std::int32_t initial_user = 2;
  std::int32_t foreground_user = 3;

  std::uint64_t init_calls = 0;
  std::uint64_t initial_calls = 0;
  std::uint64_t foreground_calls = 0;
  std::uint64_t terminate_calls = 0;

  std::int32_t initialize(std::uint32_t priority) override;
  std::int32_t get_initial_user(std::int32_t& user_id) override;
  std::int32_t get_foreground_user(std::int32_t& user_id) override;
  std::int32_t terminate() override;
};

class FakeVideoClock final : public video::Ps4VideoClock {
 public:
  std::uint64_t now = 1000;
  std::uint64_t sleep_calls = 0;

  std::uint64_t nowMicros() override { return now; }
  void sleepMicros(std::uint32_t microseconds) override {
    ++sleep_calls;
    now += microseconds;
  }
};

class FakeVideoOutDevice final : public video::Ps4VideoOutDevice {
 public:
  struct SubmittedFlip {
    std::int64_t arg = 0;
    std::int32_t slot = 0;
  };

  std::int32_t next_handle = 7;
  bool auto_complete_on_status = true;

  std::uint64_t open_calls = 0;
  std::uint64_t close_calls = 0;
  std::uint64_t set_attribute_calls = 0;
  std::uint64_t register_calls = 0;
  std::uint64_t unregister_calls = 0;
  std::uint64_t submit_flip_calls = 0;
  std::uint64_t submit_done_calls = 0;
  std::uint64_t set_flip_rate_calls = 0;
  std::uint64_t get_status_calls = 0;

  std::vector<void*> registered_buffers;
  std::vector<SubmittedFlip> in_flight;
  std::uint64_t completed_status_num = 0;
  std::int64_t completed_flip_arg = 0;
  std::int32_t current_buffer = -1;

  std::int32_t open(std::int32_t userId, std::int32_t busId, std::int32_t mode,
                    const void* param) override;
  std::int32_t close(std::int32_t handle) override;
  std::int32_t setBufferAttribute(
      const video::Ps4VideoOutBufferAttribute& attr) override;
  std::int32_t registerBuffers(
      std::int32_t handle, std::int32_t index, void* const* buffers,
      std::int32_t count,
      const video::Ps4VideoOutBufferAttribute& attr) override;
  std::int32_t unregisterBuffers(std::int32_t handle,
                                 std::int32_t index) override;
  std::int32_t submitFlip(std::int32_t handle, std::int32_t bufferIndex,
                          std::uint32_t flipType, std::int64_t flipArg) override;
  std::int32_t setFlipRate(std::int32_t handle, std::int32_t flipRate) override;
  std::int32_t getFlipStatus(std::int32_t handle,
                             video::Ps4FlipStatus* status) override;
  std::int32_t isFlipPending(std::int32_t handle) override;
  std::int32_t submitDone() override;
};

HostComponentResult runHostAudioCheck();
HostComponentResult runHostPadCheck();
HostComponentResult runHostVideoCheck();

}  // namespace dg::probe::host
