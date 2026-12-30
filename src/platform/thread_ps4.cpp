#include "platform/thread.h"

#if DG_PLATFORM_PS4

#include "platform/ps4_sdk.h"

#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <exception>
#include <functional>
#include <memory>
#include <stdexcept>
#include <string>
#include <system_error>
#include <utility>

#if DG_PLATFORM_PS4_SDK

#include <cerrno>

#include <orbis/libkernel.h>
#include <thread>

namespace dg::platform {
namespace {

bool kernelErrorIs(int32_t code, std::uint32_t expected) {
  return code < 0 && static_cast<std::uint32_t>(code) == expected;
}

bool kernelErrorIsBusy(int32_t code) {
  return kernelErrorIs(code, ORBIS_KERNEL_ERROR_EBUSY) || code == EBUSY;
}

bool kernelErrorIsTimedOut(int32_t code) {
  return kernelErrorIs(code, ORBIS_KERNEL_ERROR_ETIMEDOUT) ||
         code == ETIMEDOUT;
}

[[noreturn]] void throwKernelError(int32_t code, const char* what) {
  throw std::system_error(static_cast<int>(code), std::generic_category(),
                          what);
}

}  // namespace

// ---- Mutex -----------------------------------------------------------------

struct Mutex::Impl {
  OrbisPthreadMutex mutex{};
};

Mutex::Mutex() : impl_(new Impl()) {
  const int32_t rc = scePthreadMutexInit(&impl_->mutex, nullptr, "dg_mutex");
  if (rc != 0) {
    delete impl_;
    impl_ = nullptr;
    throwKernelError(rc, "dg::platform::Mutex: scePthreadMutexInit failed");
  }
}

Mutex::~Mutex() {
  if (impl_ != nullptr) {
    (void)scePthreadMutexDestroy(&impl_->mutex);
    delete impl_;
  }
}

void Mutex::lock() {
  const int32_t rc = scePthreadMutexLock(&impl_->mutex);
  if (rc != 0) {
    throwKernelError(rc, "dg::platform::Mutex::lock failed");
  }
}

bool Mutex::tryLock() {
  const int32_t rc = scePthreadMutexTrylock(&impl_->mutex);
  if (rc == 0) return true;
  if (kernelErrorIsBusy(rc)) return false;
  throwKernelError(rc, "dg::platform::Mutex::tryLock failed");
}

void Mutex::unlock() {
  const int32_t rc = scePthreadMutexUnlock(&impl_->mutex);
  if (rc != 0) {
    throwKernelError(rc, "dg::platform::Mutex::unlock failed");
  }
}

// ---- ConditionVariable -----------------------------------------------------

struct ConditionVariable::Impl {
  OrbisPthreadCond cond{};
};

ConditionVariable::ConditionVariable() : impl_(new Impl()) {
  const int32_t rc = scePthreadCondInit(&impl_->cond, nullptr, "dg_cond");
  if (rc != 0) {
    delete impl_;
    impl_ = nullptr;
    throwKernelError(
        rc, "dg::platform::ConditionVariable: scePthreadCondInit failed");
  }
}

ConditionVariable::~ConditionVariable() {
  if (impl_ != nullptr) {
    (void)scePthreadCondDestroy(&impl_->cond);
    delete impl_;
  }
}

void ConditionVariable::wait(Mutex& mutex) {
  const int32_t rc = scePthreadCondWait(&impl_->cond, &mutex.impl_->mutex);
  if (rc != 0) {
    throwKernelError(rc,
                     "dg::platform::ConditionVariable::wait failed");
  }
}

bool ConditionVariable::waitFor(Mutex& mutex,
                                std::chrono::nanoseconds timeout) {
  std::int64_t count = timeout.count();
  if (count < 0) count = 0;
  const std::uint64_t nanos = static_cast<std::uint64_t>(count);
  // scePthreadCondTimedwait() takes a relative timeout in microseconds
  // (OrbisKernelUseconds, libkernel.h:547), not an absolute timespec.  Round
  // positive sub-microsecond requests up to 1 us and split timeouts longer
  // than UINT32_MAX us (about 71.6 minutes) into consecutive waits.
  std::uint64_t remainingUs = nanos / 1000ULL + (nanos % 1000ULL != 0 ? 1 : 0);

  for (;;) {
    const OrbisKernelUseconds chunk =
        remainingUs > 0xFFFFFFFFULL
            ? static_cast<OrbisKernelUseconds>(0xFFFFFFFFULL)
            : static_cast<OrbisKernelUseconds>(remainingUs);
    const int32_t rc =
        scePthreadCondTimedwait(&impl_->cond, &mutex.impl_->mutex, chunk);
    if (rc == 0) return true;
    if (kernelErrorIsTimedOut(rc)) {
      if (remainingUs > 0xFFFFFFFFULL) {
        remainingUs -= 0xFFFFFFFFULL;
        continue;
      }
      return false;
    }
    if (kernelErrorIs(rc, ORBIS_KERNEL_ERROR_EINTR)) continue;
    throwKernelError(
        rc, "dg::platform::ConditionVariable::waitFor failed");
  }
}

void ConditionVariable::notifyOne() {
  (void)scePthreadCondSignal(&impl_->cond);
}

void ConditionVariable::notifyAll() {
  (void)scePthreadCondBroadcast(&impl_->cond);
}

// ---- Thread ----------------------------------------------------------------

namespace {

struct ThreadStartData {
  std::function<void()> fn;
  std::string name;
  std::atomic<ThreadId> id{kInvalidThreadId};
};

void* threadTrampoline(void* argument) {
  // Hand the shared start state from the creator to the new thread.  The
  // trampoline owns its own reference so detached threads stay valid even if
  // the Thread wrapper is destroyed first.
  std::unique_ptr<std::shared_ptr<ThreadStartData>> holder(
      static_cast<std::shared_ptr<ThreadStartData>*>(argument));
  std::shared_ptr<ThreadStartData> data = *holder;
  holder.reset();
  if (!data->name.empty()) Thread::setCurrentName(data->name);
  data->id.store(Thread::currentId(), std::memory_order_release);
  try {
    if (data->fn) data->fn();
  } catch (...) {
    std::terminate();
  }
  return nullptr;
}

}  // namespace

struct Thread::Impl {
  OrbisPthread handle{};
  std::shared_ptr<ThreadStartData> start;
  ThreadId cachedId = kInvalidThreadId;
  bool joinable = false;
};

Thread::Thread() noexcept : impl_(nullptr) {}

Thread::Thread(std::function<void()> fn, std::string name,
               std::size_t stackSizeBytes)
    : impl_(nullptr) {
  if (!fn) {
    throw std::invalid_argument(
        "dg::platform::Thread: function must not be empty");
  }

  auto data = std::make_shared<ThreadStartData>();
  data->fn = std::move(fn);
  data->name = std::move(name);
  auto* holder = new std::shared_ptr<ThreadStartData>(data);

  OrbisPthreadAttr attributes{};
  int32_t rc = scePthreadAttrInit(&attributes);
  if (rc != 0) {
    delete holder;
    throwKernelError(rc, "dg::platform::Thread: scePthreadAttrInit failed");
  }
  if (stackSizeBytes > 0) {
    rc = scePthreadAttrSetstacksize(&attributes, stackSizeBytes);
    if (rc != 0) {
      (void)scePthreadAttrDestroy(&attributes);
      delete holder;
      throwKernelError(
          rc, "dg::platform::Thread: scePthreadAttrSetstacksize failed");
    }
  }

  const char* createName = data->name.empty() ? "dg_thread" : data->name.c_str();
  OrbisPthread handle{};
  rc = scePthreadCreate(&handle, &attributes, &threadTrampoline, holder,
                        createName);
  (void)scePthreadAttrDestroy(&attributes);
  if (rc != 0) {
    delete holder;
    throwKernelError(rc, "dg::platform::Thread: scePthreadCreate failed");
  }

  auto* impl = new Impl();
  impl->handle = handle;
  impl->start = data;
  impl->joinable = true;
  impl_ = impl;
}

Thread::~Thread() {
  if (impl_ == nullptr) return;
  if (joinable()) {
    try {
      join();
    } catch (...) {
    }
  }
  delete impl_;
  impl_ = nullptr;
}

Thread::Thread(Thread&& other) noexcept : impl_(other.impl_) {
  other.impl_ = nullptr;
}

Thread& Thread::operator=(Thread&& other) noexcept {
  if (this == &other) return *this;
  if (impl_ != nullptr) {
    if (joinable()) {
      try {
        join();
      } catch (...) {
      }
    }
    delete impl_;
  }
  impl_ = other.impl_;
  other.impl_ = nullptr;
  return *this;
}

bool Thread::joinable() const noexcept {
  return impl_ != nullptr && impl_->joinable;
}

void Thread::join() {
  if (!joinable()) {
    throw std::logic_error(
        "dg::platform::Thread::join: thread is not joinable");
  }
  const int32_t rc = scePthreadJoin(impl_->handle, nullptr);
  if (rc != 0) {
    throwKernelError(rc, "dg::platform::Thread: scePthreadJoin failed");
  }
  if (impl_->start != nullptr) {
    impl_->cachedId = impl_->start->id.load(std::memory_order_acquire);
    impl_->start.reset();
  }
  impl_->joinable = false;
}

void Thread::detach() {
  if (!joinable()) {
    throw std::logic_error(
        "dg::platform::Thread::detach: thread is not joinable");
  }
  const int32_t rc = scePthreadDetach(impl_->handle);
  if (rc != 0) {
    throwKernelError(rc, "dg::platform::Thread: scePthreadDetach failed");
  }
  // Keep impl_->start alive so id() can observe the thread id after detaching;
  // the trampoline holds its own shared_ptr copy.
  impl_->joinable = false;
}

ThreadId Thread::id() const noexcept {
  if (impl_ == nullptr) return kInvalidThreadId;
  if (impl_->start != nullptr) {
    return impl_->start->id.load(std::memory_order_acquire);
  }
  return impl_->cachedId;
}

ThreadId Thread::currentId() noexcept {
  const OrbisPthread self = scePthreadSelf();
  ThreadId id = kInvalidThreadId;
  static_assert(sizeof(self) <= sizeof(id),
                "OrbisPthread does not fit into ThreadId");
  std::memcpy(&id, &self, sizeof(self));
  return id;
}

std::uint32_t Thread::hardwareConcurrency() noexcept {
  // libc++ queries the OS affinity/sysconf count; if it cannot report one
  // (returns 0), fall back to the PS4's 8 Jaguar cores (typically 7 available
  // to applications).  Verify the returned value on hardware.
  const unsigned count = std::thread::hardware_concurrency();
  return count > 0 ? count : 8u;
}

void Thread::setCurrentName(const std::string& name) {
  const std::string truncated = name.substr(0, 15);
  (void)scePthreadRename(scePthreadSelf(), truncated.c_str());
}

}  // namespace dg::platform

#else  // !DG_PLATFORM_PS4_SDK: host compile-check fallback

#include <condition_variable>
#include <mutex>
#include <thread>

namespace dg::platform {

// Host compile-check fallback: the PS4 sources are compiled with
// -DDG_PLATFORM_TARGET=ps4 on a development machine without OpenOrbis headers
// (DG_PLATFORM_PS4_SDK=0).  These standard-library primitives keep that build
// linkable; real PS4 builds use the scePthread* branch above.

// ---- Mutex -----------------------------------------------------------------

struct Mutex::Impl {
  std::mutex mutex;
};

Mutex::Mutex() : impl_(new Impl()) {}
Mutex::~Mutex() { delete impl_; }
void Mutex::lock() { impl_->mutex.lock(); }
bool Mutex::tryLock() { return impl_->mutex.try_lock(); }
void Mutex::unlock() { impl_->mutex.unlock(); }

// ---- ConditionVariable -----------------------------------------------------

struct ConditionVariable::Impl {
  std::condition_variable cv;
};

ConditionVariable::ConditionVariable() : impl_(new Impl()) {}
ConditionVariable::~ConditionVariable() { delete impl_; }

void ConditionVariable::wait(Mutex& mutex) {
  std::unique_lock<std::mutex> lock(mutex.impl_->mutex);
  impl_->cv.wait(lock);
}

bool ConditionVariable::waitFor(Mutex& mutex,
                                std::chrono::nanoseconds timeout) {
  std::unique_lock<std::mutex> lock(mutex.impl_->mutex);
  if (timeout.count() <= 0) {
    return impl_->cv.wait_for(lock, std::chrono::nanoseconds(0)) !=
           std::cv_status::timeout;
  }
  return impl_->cv.wait_for(lock, timeout) != std::cv_status::timeout;
}

void ConditionVariable::notifyOne() { impl_->cv.notify_one(); }
void ConditionVariable::notifyAll() { impl_->cv.notify_all(); }

// ---- Thread ----------------------------------------------------------------

namespace {

struct ThreadStartData {
  std::function<void()> fn;
  std::string name;
  std::atomic<ThreadId> id{kInvalidThreadId};
};

}  // namespace

struct Thread::Impl {
  std::thread thread;
  std::shared_ptr<ThreadStartData> start;
  ThreadId cachedId = kInvalidThreadId;
  bool joinable = false;
};

Thread::Thread() noexcept : impl_(nullptr) {}

Thread::Thread(std::function<void()> fn, std::string name,
               std::size_t stackSizeBytes)
    : impl_(nullptr) {
  if (!fn) {
    throw std::invalid_argument(
        "dg::platform::Thread: function must not be empty");
  }
  (void)stackSizeBytes;

  auto data = std::make_shared<ThreadStartData>();
  data->fn = std::move(fn);
  data->name = std::move(name);

  auto impl = std::make_unique<Impl>();
  impl->start = data;
  impl->thread = std::thread([data]() {
    if (!data->name.empty()) Thread::setCurrentName(data->name);
    data->id.store(Thread::currentId(), std::memory_order_release);
    try {
      if (data->fn) data->fn();
    } catch (...) {
      std::terminate();
    }
  });
  impl->joinable = true;
  impl_ = impl.release();
}

Thread::~Thread() {
  if (impl_ == nullptr) return;
  if (joinable()) {
    try {
      join();
    } catch (...) {
    }
  }
  delete impl_;
  impl_ = nullptr;
}

Thread::Thread(Thread&& other) noexcept : impl_(other.impl_) {
  other.impl_ = nullptr;
}

Thread& Thread::operator=(Thread&& other) noexcept {
  if (this == &other) return *this;
  if (impl_ != nullptr) {
    if (joinable()) {
      try {
        join();
      } catch (...) {
      }
    }
    delete impl_;
  }
  impl_ = other.impl_;
  other.impl_ = nullptr;
  return *this;
}

bool Thread::joinable() const noexcept {
  return impl_ != nullptr && impl_->joinable;
}

void Thread::join() {
  if (!joinable()) {
    throw std::logic_error(
        "dg::platform::Thread::join: thread is not joinable");
  }
  impl_->thread.join();
  if (impl_->start) {
    impl_->cachedId = impl_->start->id.load(std::memory_order_acquire);
    impl_->start.reset();
  }
  impl_->joinable = false;
}

void Thread::detach() {
  if (!joinable()) {
    throw std::logic_error(
        "dg::platform::Thread::detach: thread is not joinable");
  }
  impl_->thread.detach();
  if (impl_->start) {
    impl_->cachedId = impl_->start->id.load(std::memory_order_acquire);
    impl_->start.reset();
  }
  impl_->joinable = false;
}

ThreadId Thread::id() const noexcept {
  if (impl_ == nullptr) return kInvalidThreadId;
  if (impl_->start) return impl_->start->id.load(std::memory_order_acquire);
  return impl_->cachedId;
}

ThreadId Thread::currentId() noexcept {
  const std::thread::id id = std::this_thread::get_id();
  return static_cast<ThreadId>(std::hash<std::thread::id>{}(id));
}

std::uint32_t Thread::hardwareConcurrency() noexcept {
  const unsigned count = std::thread::hardware_concurrency();
  return count > 0 ? count : 8u;
}

void Thread::setCurrentName(const std::string& name) {
  (void)name;
}

}  // namespace dg::platform

#endif  // DG_PLATFORM_PS4_SDK

#endif  // DG_PLATFORM_PS4
