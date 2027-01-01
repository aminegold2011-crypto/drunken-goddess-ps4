#include "core/event_queue.h"

namespace dg::core {

EventQueue::EventQueue(std::size_t capacity) : capacity_(capacity) {}

bool EventQueue::push(Event event) {
    if (capacity_ != 0 && queue_.size() >= capacity_) {
        ++dropped_count_;
        return false;
    }
    event.sequence = next_sequence_++;
    queue_.push_back(event);
    ++pushed_count_;
    return true;
}

bool EventQueue::push(EventType type) {
    Event event;
    event.type = type;
    return push(event);
}

bool EventQueue::pop(Event& out) {
    if (queue_.empty()) {
        return false;
    }
    out = queue_.front();
    queue_.pop_front();
    ++popped_count_;
    return true;
}

const Event* EventQueue::peek() const {
    if (queue_.empty()) {
        return nullptr;
    }
    return &queue_.front();
}

void EventQueue::clear() { queue_.clear(); }

} // namespace dg::core
