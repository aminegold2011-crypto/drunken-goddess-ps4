#include "platform/thread.h"

#if DG_PLATFORM_WINDOWS

#include <process.h>

#include <atomic>
#include <cerrno>
#include <cstdint>
#include <cstring>
#include <exception>
#include <memory>
#include <new>
#include <stdexcept>
#include <system_error>
#include <utility>

#include "platform/win32_util.h"

namespace dg::platform {

// ---- Mutex -----------------------------------------------------------------

struct Mutex::Impl {
  SRWLOCK lock = SRWLOCK_INIT;
};

Mutex::Mutex() : impl_(new Impl()) {}
Mutex::~Mutex() { delete impl_; }
void Mutex::lock() { AcquireSRWLockExclusive(&impl_->lock); }
bool Mutex::tryLock() { return TryAcquireSRWLockExclusive(&impl_->lock) != 0; }
void Mutex::unlock() { ReleaseSRWLockExclusive(&impl_->lock); }

// ---- ConditionVariable -----------------------------------------------------

struct ConditionVariable::Impl {
  CONDITION_VARIABLE cv = CONDITION_VARIABLE_INIT;
};

ConditionVariable::ConditionVariable() : impl_(new Impl()) {}
ConditionVariable::~ConditionVariable() { delete impl_; }

void ConditionVariable::wait(Mutex& mutex) {
  SleepConditionVariableSRW(&impl_->cv, &mutex.impl_->lock, INFINITE, 0);
}

bool ConditionVariable::waitFor(Mutex& mutex,
                                std::chrono::nanoseconds timeout) {
  const std::int64_t count = timeout.count();
  std::uint64_t milliseconds = 0;
  if (count > 0) {
    const std::uint64_t nanos = static_cast<std::uint64_t>(count);
    milliseconds = nanos / 1000000ULL + (nanos % 1000000ULL != 0 ? 1ULL : 0ULL);
    if (milliseconds > 0xFFFFFFFEULL) milliseconds = 0xFFFFFFFEULL;
  }
  const BOOL ok = SleepConditionVariableSRW(
      &impl_->cv, &mutex.impl_->lock,
      static_cast<DWORD>(milliseconds), 0);
  return ok != 0;
}

void ConditionVariable::notifyOne() { WakeConditionVariable(&impl_->cv); }
void ConditionVariable::notifyAll() { WakeAllConditionVariable(&impl_->cv); }

// ---- Thread ----------------------------------------------------------------

namespace {

struct ThreadStartData {
  std::function<void()> fn;
  std::string name;
};

unsigned __stdcall threadTrampoline(void* argument) {
  std::unique_ptr<ThreadStartData> data(
      static_cast<ThreadStartData*>(argument));
  if (!data->name.empty()) Thread::setCurrentName(data->name);
  try {
    if (data->fn) data->fn();
  } catch (...) {
    std::terminate();
  }
  return 0;
}

}  // namespace

struct Thread::Impl {
  HANDLE handle = nullptr;
  ThreadId id = kInvalidThreadId;
};

Thread::Thread() noexcept : impl_(nullptr) {}

Thread::Thread(std::function<void()> fn, std::string name,
               std::size_t stackSizeBytes)
    : impl_(nullptr) {
  if (!fn) {
    throw std::invalid_argument(
        "dg::platform::Thread: function must not be empty");
  }

  auto* data = new ThreadStartData{std::move(fn), std::move(name)};
  unsigned stackSize = 0;
  if (stackSizeBytes > 0) {
    stackSize = stackSizeBytes > 0xFFFFFFFFu
                    ? 0xFFFFFFFFu
                    : static_cast<unsigned>(stackSizeBytes);
  }

  unsigned threadId = 0;
  const uintptr_t rawHandle =
      _beginthreadex(nullptr, stackSize, &threadTrampoline, data, 0,
                     &threadId);
  if (rawHandle == 0) {
    delete data;
    throw std::system_error(errno, std::generic_category(),
                            "dg::platform::Thread: _beginthreadex failed");
  }

  auto* impl = new Impl();
  impl->handle = reinterpret_cast<HANDLE>(rawHandle);
  impl->id = static_cast<ThreadId>(threadId);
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

Thread::Thread(Thread&& other) noexcept
    : impl_(other.impl_) {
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
  return impl_ != nullptr && impl_->handle != nullptr;
}

void Thread::join() {
  if (!joinable()) {
    throw std::logic_error(
        "dg::platform::Thread::join: thread is not joinable");
  }
  const DWORD result = WaitForSingleObject(impl_->handle, INFINITE);
  if (result != WAIT_OBJECT_0) {
    const DWORD code = GetLastError();
    throw std::system_error(
        static_cast<int>(code), std::system_category(),
        "dg::platform::Thread::join: WaitForSingleObject failed");
  }
  CloseHandle(impl_->handle);
  impl_->handle = nullptr;
}

void Thread::detach() {
  if (!joinable()) {
    throw std::logic_error(
        "dg::platform::Thread::detach: thread is not joinable");
  }
  CloseHandle(impl_->handle);
  impl_->handle = nullptr;
}

ThreadId Thread::id() const noexcept {
  return impl_ != nullptr ? impl_->id : kInvalidThreadId;
}

ThreadId Thread::currentId() noexcept {
  return static_cast<ThreadId>(GetCurrentThreadId());
}

std::uint32_t Thread::hardwareConcurrency() noexcept {
  SYSTEM_INFO info;
  GetNativeSystemInfo(&info);
  return info.dwNumberOfProcessors > 0 ? info.dwNumberOfProcessors : 1u;
}

void Thread::setCurrentName(const std::string& name) {
  using SetThreadDescriptionFn = HRESULT(WINAPI*)(HANDLE, PCWSTR);
  const HMODULE kernel32 = GetModuleHandleW(L"kernel32.dll");
  if (kernel32 == nullptr) return;
  const FARPROC proc = GetProcAddress(kernel32, "SetThreadDescription");
  if (proc == nullptr) return;  // Pre-Windows 10 1607.
  SetThreadDescriptionFn setThreadDescription = nullptr;
  static_assert(sizeof(proc) == sizeof(setThreadDescription),
                "FARPROC and function pointer size mismatch");
  std::memcpy(&setThreadDescription, &proc, sizeof(setThreadDescription));
  const std::wstring wideName = detail::utf8ToWide(name);
  setThreadDescription(GetCurrentThread(), wideName.c_str());
}

}  // namespace dg::platform

#endif  // DG_PLATFORM_WINDOWS
