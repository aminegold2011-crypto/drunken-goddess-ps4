#include <atomic>
#include <chrono>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "platform/platform.h"
#include "test_harness.h"

using namespace dg::platform;

namespace {

void testMutexMutualExclusion() {
  Mutex mutex;
  int counter = 0;
  constexpr int kThreads = 4;
  constexpr int kIterations = 20000;

  std::vector<Thread> workers;
  workers.reserve(kThreads);
  for (int t = 0; t < kThreads; ++t) {
    workers.emplace_back(
        [&counter, &mutex]() {
          for (int i = 0; i < kIterations; ++i) {
            LockGuard<Mutex> guard(mutex);
            ++counter;
          }
        },
        "dg-counter-" + std::to_string(t));
  }
  for (Thread& worker : workers) {
    DG_EXPECT(worker.joinable());
    worker.join();
    DG_EXPECT(!worker.joinable());
  }
  DG_EXPECT_EQ(counter, kThreads * kIterations);

  // tryLock behaviour.
  DG_EXPECT(mutex.tryLock());
  DG_EXPECT(!mutex.tryLock());
  mutex.unlock();
  DG_EXPECT(mutex.tryLock());
  mutex.unlock();
}

void testConditionVariable() {
  Mutex mutex;
  ConditionVariable condition;
  bool ready = false;
  int observed = 0;

  Thread producer([&]() {
    {
      LockGuard<Mutex> guard(mutex);
      observed = 42;
      ready = true;
    }
    condition.notifyOne();
  });
  producer.join();
  DG_EXPECT(ready);
  DG_EXPECT_EQ(observed, 42);

  // Timed wait returns false when nobody notifies.
  Mutex timeoutMutex;
  ConditionVariable timeoutCondition;
  const std::uint64_t start = monotonicNanos();
  timeoutMutex.lock();
  const bool notified =
      timeoutCondition.waitFor(timeoutMutex, std::chrono::milliseconds(25));
  timeoutMutex.unlock();
  const std::uint64_t elapsed = monotonicNanos() - start;
  DG_EXPECT(!notified);
  DG_EXPECT(elapsed >= 15000000ULL);

  // Blocking wait is woken by another thread.
  Mutex waitMutex;
  ConditionVariable waitCondition;
  bool flag = false;
  int completions = 0;

  Thread consumer([&]() {
    LockGuard<Mutex> guard(waitMutex);
    while (!flag) waitCondition.wait(waitMutex);
    ++completions;
  });
  sleepForMs(15);
  {
    LockGuard<Mutex> guard(waitMutex);
    flag = true;
  }
  waitCondition.notifyAll();
  consumer.join();
  DG_EXPECT_EQ(completions, 1);
}

void testThreadUtilities() {
  DG_EXPECT(Thread::currentId() != kInvalidThreadId);
  DG_EXPECT(Thread::hardwareConcurrency() >= 1);
  Thread::setCurrentName("dg-test-main");  // Must not crash.

  // Default-constructed thread is not joinable; join/detach throw.
  Thread empty;
  DG_EXPECT(!empty.joinable());
  DG_EXPECT_EQ(empty.id(), kInvalidThreadId);
  bool threw = false;
  try {
    empty.join();
  } catch (const std::logic_error&) {
    threw = true;
  }
  DG_EXPECT(threw);
  threw = false;
  try {
    empty.detach();
  } catch (const std::logic_error&) {
    threw = true;
  }
  DG_EXPECT(threw);

  // Empty function is rejected.
  threw = false;
  try {
    Thread bad{std::function<void()>()};
    (void)bad;
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  DG_EXPECT(threw);

  std::atomic<bool> ran{false};
  Thread worker([&ran]() {
    DG_EXPECT(Thread::currentId() != kInvalidThreadId);
    ran.store(true);
  }, "dg-worker");
  DG_EXPECT(worker.joinable());
  worker.join();
  DG_EXPECT(!worker.joinable());
  DG_EXPECT(ran.load());
  DG_EXPECT(worker.id() != kInvalidThreadId);

  // Joining twice throws.
  threw = false;
  try {
    worker.join();
  } catch (const std::logic_error&) {
    threw = true;
  }
  DG_EXPECT(threw);

  // Move construction transfers ownership.
  std::atomic<bool> movedRan{false};
  Thread owner([&movedRan]() { movedRan.store(true); }, "dg-moved");
  Thread moved(std::move(owner));
  DG_EXPECT(!owner.joinable());
  DG_EXPECT(moved.joinable());
  moved.join();
  DG_EXPECT(movedRan.load());

  // Move assignment joins/closes the previous target and transfers the source.
  std::atomic<bool> assignedRan{false};
  Thread assignedTarget;
  Thread assignedSource([&assignedRan]() { assignedRan.store(true); });
  assignedTarget = std::move(assignedSource);
  DG_EXPECT(!assignedSource.joinable());
  DG_EXPECT(assignedTarget.joinable());
  assignedTarget.join();
  DG_EXPECT(assignedRan.load());

  // Non-zero stack size request.
  std::atomic<bool> stackRan{false};
  Thread stackThread([&stackRan]() { stackRan.store(true); }, "dg-stack",
                     512 * 1024);
  stackThread.join();
  DG_EXPECT(stackRan.load());

  // Destructor joins a still-joinable thread.
  std::atomic<bool> dtorRan{false};
  {
    Thread scoped([&dtorRan]() {
      sleepForMs(10);
      dtorRan.store(true);
    });
  }
  DG_EXPECT(dtorRan.load());

  // Detach lets the thread run independently; wait for completion.
  std::atomic<bool> detachedStarted{false};
  std::atomic<bool> detachedDone{false};
  Thread detached([&detachedStarted, &detachedDone]() {
    detachedStarted.store(true);
    sleepForMs(10);
    detachedDone.store(true);
  });
  detached.detach();
  DG_EXPECT(!detached.joinable());
  const std::uint64_t deadline = monotonicNanos() + 5000000000ULL;
  while (!detachedDone.load() && monotonicNanos() < deadline) {
    sleepForMs(2);
  }
  DG_EXPECT(detachedStarted.load());
  DG_EXPECT(detachedDone.load());
}

}  // namespace

int main() {
  testMutexMutualExclusion();
  testConditionVariable();
  testThreadUtilities();
  return dg::test::finish("dg_test_thread");
}
