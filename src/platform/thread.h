// Thread, mutex and condition-variable primitives.
//
// Windows uses SRWLOCK / CONDITION_VARIABLE / _beginthreadex, Linux uses
// pthreads, and PS4 uses the OpenOrbis libkernel scePthread* API when
// <orbis/libkernel.h> is available (host compile-check builds without the SDK
// fall back to the C++ standard library).
#pragma once

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>

#include "platform/platform_config.h"

namespace dg::platform {

using ThreadId = std::uint64_t;
inline constexpr ThreadId kInvalidThreadId = 0;

class Mutex {
 public:
  Mutex();
  ~Mutex();

  Mutex(const Mutex&) = delete;
  Mutex& operator=(const Mutex&) = delete;

  void lock();
  bool tryLock();
  void unlock();

 private:
  struct Impl;
  Impl* impl_;
  friend class ConditionVariable;
};

class ConditionVariable {
 public:
  ConditionVariable();
  ~ConditionVariable();

  ConditionVariable(const ConditionVariable&) = delete;
  ConditionVariable& operator=(const ConditionVariable&) = delete;

  // Blocks until notified.  May return spuriously; callers must re-check their
  // predicate in a loop.
  void wait(Mutex& mutex);

  // Waits up to timeout.  Returns false when the timeout expired, true when
  // notified (possibly spuriously).
  bool waitFor(Mutex& mutex, std::chrono::nanoseconds timeout);

  void notifyOne();
  void notifyAll();

 private:
  struct Impl;
  Impl* impl_;
};

// Minimal RAII lock guard (compatible with any lock()/unlock() type).
template <typename MutexT>
class LockGuard {
 public:
  explicit LockGuard(MutexT& mutex) : mutex_(mutex) { mutex_.lock(); }
  ~LockGuard() { mutex_.unlock(); }

  LockGuard(const LockGuard&) = delete;
  LockGuard& operator=(const LockGuard&) = delete;

 private:
  MutexT& mutex_;
};

// Represents one joinable or detached OS thread.  Default-constructed Thread is
// not joinable.  The destructor joins a still-joinable thread before returning.
class Thread {
 public:
  Thread() noexcept;

  // Starts a new thread executing fn.  name is a best-effort debugger thread
  // name (truncated to 15 chars on Linux); stackSizeBytes == 0 selects the OS
  // default stack size.  Throws std::system_error on failure.
  explicit Thread(std::function<void()> fn, std::string name = {},
                  std::size_t stackSizeBytes = 0);
  ~Thread();

  Thread(Thread&& other) noexcept;
  Thread& operator=(Thread&& other) noexcept;
  Thread(const Thread&) = delete;
  Thread& operator=(const Thread&) = delete;

  bool joinable() const noexcept;

  // Waits for the thread to finish (throws std::logic_error if not joinable).
  void join();

  // Detaches the thread (throws std::logic_error if not joinable).
  void detach();

  // OS thread id, or kInvalidThreadId if no thread was started.  For detached
  // threads the id is only guaranteed while the thread is still starting.
  ThreadId id() const noexcept;

  static ThreadId currentId() noexcept;
  static std::uint32_t hardwareConcurrency() noexcept;

  // Best-effort debugger name for the calling thread.
  static void setCurrentName(const std::string& name);

 private:
  struct Impl;
  Impl* impl_;
};

}  // namespace dg::platform
