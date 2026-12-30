#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif

#include "platform/thread.h"

#if DG_PLATFORM_LINUX

#include <pthread.h>
#include <time.h>
#include <unistd.h>

#include <atomic>
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <exception>
#include <memory>
#include <stdexcept>
#include <system_error>
#include <utility>

namespace dg::platform {

// ---- Mutex -----------------------------------------------------------------

struct Mutex::Impl {
  pthread_mutex_t mutex;
};

Mutex::Mutex() : impl_(new Impl()) {
  const int rc = pthread_mutex_init(&impl_->mutex, nullptr);
  if (rc != 0) {
    delete impl_;
    impl_ = nullptr;
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Mutex: pthread_mutex_init failed");
  }
}

Mutex::~Mutex() {
  if (impl_ != nullptr) {
    pthread_mutex_destroy(&impl_->mutex);
    delete impl_;
  }
}

void Mutex::lock() {
  const int rc = pthread_mutex_lock(&impl_->mutex);
  if (rc != 0) {
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Mutex::lock failed");
  }
}

bool Mutex::tryLock() {
  const int rc = pthread_mutex_trylock(&impl_->mutex);
  if (rc == 0) return true;
  if (rc == EBUSY) return false;
  throw std::system_error(rc, std::generic_category(),
                          "dg::platform::Mutex::tryLock failed");
}

void Mutex::unlock() {
  const int rc = pthread_mutex_unlock(&impl_->mutex);
  if (rc != 0) {
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Mutex::unlock failed");
  }
}

// ---- ConditionVariable -----------------------------------------------------

struct ConditionVariable::Impl {
  pthread_cond_t cond;
};

ConditionVariable::ConditionVariable() : impl_(new Impl()) {
  const int rc = pthread_cond_init(&impl_->cond, nullptr);
  if (rc != 0) {
    delete impl_;
    impl_ = nullptr;
    throw std::system_error(
        rc, std::generic_category(),
        "dg::platform::ConditionVariable: pthread_cond_init failed");
  }
}

ConditionVariable::~ConditionVariable() {
  if (impl_ != nullptr) {
    pthread_cond_destroy(&impl_->cond);
    delete impl_;
  }
}

void ConditionVariable::wait(Mutex& mutex) {
  const int rc = pthread_cond_wait(&impl_->cond, &mutex.impl_->mutex);
  if (rc != 0) {
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::ConditionVariable::wait failed");
  }
}

bool ConditionVariable::waitFor(Mutex& mutex,
                                std::chrono::nanoseconds timeout) {
  std::int64_t count = timeout.count();
  if (count < 0) count = 0;

  struct timespec deadline;
  clock_gettime(CLOCK_REALTIME, &deadline);
  deadline.tv_sec += static_cast<time_t>(count / 1000000000LL);
  deadline.tv_nsec += static_cast<long>(count % 1000000000LL);
  if (deadline.tv_nsec >= 1000000000L) {
    deadline.tv_sec += 1;
    deadline.tv_nsec -= 1000000000L;
  }

  const int rc =
      pthread_cond_timedwait(&impl_->cond, &mutex.impl_->mutex, &deadline);
  if (rc == 0) return true;
  if (rc == ETIMEDOUT) return false;
  throw std::system_error(
      rc, std::generic_category(),
      "dg::platform::ConditionVariable::waitFor failed");
}

void ConditionVariable::notifyOne() { pthread_cond_signal(&impl_->cond); }
void ConditionVariable::notifyAll() { pthread_cond_broadcast(&impl_->cond); }

// ---- Thread ----------------------------------------------------------------

namespace {

struct ThreadStartData {
  std::function<void()> fn;
  std::string name;
  std::atomic<ThreadId> id{kInvalidThreadId};
};

void* threadTrampoline(void* argument) {
  // pthread_create receives a heap-allocated shared_ptr copy so the state
  // stays alive even if the Thread wrapper is destroyed/detached first.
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
  pthread_t handle{};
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

  pthread_attr_t attributes;
  int rc = pthread_attr_init(&attributes);
  if (rc != 0) {
    delete holder;
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Thread: pthread_attr_init failed");
  }
  if (stackSizeBytes > 0) {
    rc = pthread_attr_setstacksize(&attributes, stackSizeBytes);
    if (rc != 0) {
      pthread_attr_destroy(&attributes);
      delete holder;
      throw std::system_error(
          rc, std::generic_category(),
          "dg::platform::Thread: pthread_attr_setstacksize failed");
    }
  }

  pthread_t handle;
  rc = pthread_create(&handle, &attributes, &threadTrampoline, holder);
  pthread_attr_destroy(&attributes);
  if (rc != 0) {
    delete holder;
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Thread: pthread_create failed");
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
  const int rc = pthread_join(impl_->handle, nullptr);
  if (rc != 0) {
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Thread: pthread_join failed");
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
  const int rc = pthread_detach(impl_->handle);
  if (rc != 0) {
    throw std::system_error(rc, std::generic_category(),
                            "dg::platform::Thread: pthread_detach failed");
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
  const pthread_t self = pthread_self();
  ThreadId id = kInvalidThreadId;
  static_assert(sizeof(self) <= sizeof(id),
                "pthread_t does not fit into ThreadId");
  std::memcpy(&id, &self, sizeof(self));
  return id;
}

std::uint32_t Thread::hardwareConcurrency() noexcept {
  const long count = sysconf(_SC_NPROCESSORS_ONLN);
  return count > 0 ? static_cast<std::uint32_t>(count) : 1u;
}

void Thread::setCurrentName(const std::string& name) {
  const std::string truncated = name.substr(0, 15);
  (void)pthread_setname_np(pthread_self(), truncated.c_str());
}

}  // namespace dg::platform

#endif  // DG_PLATFORM_LINUX
