// Drunken Goddess Reflux PS4 port - deterministic FIFO event queue.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>

#include "core/event.h"

namespace dg::core {

// Single-producer/single-consumer-safe-by-usage FIFO with monotonic sequence
// numbers. Not thread safe: the intended usage is that the host/platform layer
// funnels platform events into the queue on the main thread (or under an
// external lock, added by d02/d07) before StateMachine::step() drains it.
class EventQueue {
public:
    // capacity == 0 means unbounded (not recommended for runtime loops).
    explicit EventQueue(std::size_t capacity = kDefaultCapacity);

    // Assigns the next monotonic sequence number (starting at 1) and appends.
    // Returns false and increments dropped_count() if the queue is full; a
    // rejected push does not consume a sequence number.
    bool push(Event event);
    bool push(EventType type);

    // Removes the oldest event into `out`. Returns false when empty.
    bool pop(Event& out);

    // Pointer to the oldest event, or nullptr when empty. Valid until the next
    // push/pop/clear on this queue.
    const Event* peek() const;

    std::size_t size() const { return queue_.size(); }
    bool empty() const { return queue_.empty(); }
    std::size_t capacity() const { return capacity_; }

    // Discards all queued events. Sequence numbering is NOT reset so ordering
    // stays globally monotonic for the lifetime of the queue.
    void clear();

    std::uint64_t pushed_count() const { return pushed_count_; }
    std::uint64_t popped_count() const { return popped_count_; }
    std::uint64_t dropped_count() const { return dropped_count_; }
    std::uint64_t next_sequence() const { return next_sequence_; }

    static constexpr std::size_t kDefaultCapacity = 4096;

private:
    std::deque<Event> queue_;
    std::size_t capacity_ = kDefaultCapacity;
    std::uint64_t next_sequence_ = 1;
    std::uint64_t pushed_count_ = 0;
    std::uint64_t popped_count_ = 0;
    std::uint64_t dropped_count_ = 0;
};

} // namespace dg::core
