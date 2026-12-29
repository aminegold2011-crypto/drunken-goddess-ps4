#include "platform/thread.h"

#if DG_PLATFORM_PS4

#include <atomic>
#include <chrono>
#include <condition_variable>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <system_error>
#include <thread>
#include <utility>

namespace dg::platform {

// PS4 STUB: the implementation below uses the C++ standard library so the
// platform layer compiles before the Orbis SDK is wired in.  Each primitive
// carries a TODO describing the intended ScePthread/sceKernel replacement.
// See docs/architecture/platform.md ("PS4 stub boundaries").

// ---- Mutex -----------------------------------------------------------------

struct Mutex::Impl {
  // TODO(d02/PS4): replace std::mutex with ScePthreadMutex
  // (scePthreadMutexInit / scePthreadMutexLock / scePthreadMutexUnlock) or
  // pthread_mutex_t if OpenOrbis/libc++ provides one on the target.
  std::mutex mutex;
};

Mutex::Mutex() : impl_(new Impl()) {}
Mutex::~Mutex() { delete impl_; }
void Mutex::lock() { impl_->mutex.lock(); }
bool Mutex::tryLock() { return impl_->mutex.try_lock(); }
void Mutex::unlock() { impl_->mutex.unlock(); }

// ---- ConditionVariable -----------------------------------------------------

struct ConditionVariable::Impl {
  // TODO(d02/PS4): replace with ScePthreadCond / pthread_cond_t and verify
  // timed-wait clock source on the target.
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
  // TODO(d02/PS4): std::thread ignores stackSizeBytes; when the PS4 toolchain
  // is verified, create the thread via ScePthreadCreate (or pthread_create)
  // with an explicit stack size and optional CPU affinity/core assignment.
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
  // TODO(d02/PS4): map to ScePthreadSelf()/GetCurrentThreadId equivalent.
  const std::thread::id id = std::this_thread::get_id();
  return static_cast<ThreadId>(std::hash<std::thread::id>{}(id));
}

std::uint32_t Thread::hardwareConcurrency() noexcept {
  // TODO(d02/PS4): query the actual available CPU count/affinity mask.
  const unsigned count = std::thread::hardware_concurrency();
  return count > 0 ? count : 8u;
}

void Thread::setCurrentName(const std::string& name) {
  // TODO(d02/PS4): set the debugger-visible thread name via the Orbis
  // threading API; no-op stub for now.
  (void)name;
}

}  // namespace dg::platform

#endif  // DG_PLATFORM_PS4
