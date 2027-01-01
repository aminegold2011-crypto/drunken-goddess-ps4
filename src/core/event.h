// Drunken Goddess Reflux PS4 port - core event value type.
//
// Events are small, trivially copyable, deterministic messages carried by
// dg::core::EventQueue and dispatched to the StateMachine stack.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <type_traits>

namespace dg::core {

using EventType = std::uint32_t;

inline constexpr std::size_t kMaxEventPayloadBytes = 32;

// Reserved event-type ranges. Only the values below are defined by the d08
// core; later integrations (input d07, gameplay b05/b15) assign their own ids
// inside the documented ranges.
namespace event_type {

// 1..99: core / runtime events.
inline constexpr EventType kNone = 0;
inline constexpr EventType kAppQuit = 1;

// 10..99: placeholder menu events driven by scripted input in d08.
// Real input mapping (d07) translates logical actions into these or replaces
// the placeholder states entirely.
inline constexpr EventType kMenuConfirm = 10;
inline constexpr EventType kMenuCancel = 11;
inline constexpr EventType kMenuPause = 12;

// 1000..: gameplay events (reserved for reconstructed states).
inline constexpr EventType kGameplayFirst = 1000;

} // namespace event_type

// Fixed-layout event. `sequence` is assigned by EventQueue on successful push;
// `timestamp_ns` is an optional producer-supplied timestamp (0 = unset).
struct Event {
    EventType type = event_type::kNone;
    std::uint64_t sequence = 0;
    std::uint64_t timestamp_ns = 0;
    std::uint32_t payload_size = 0;
    std::array<std::uint8_t, kMaxEventPayloadBytes> payload{};

    // Build an event carrying a trivially copyable payload of <= 32 bytes.
    template <typename T>
    static Event make(EventType event_type, const T& value) {
        static_assert(std::is_trivially_copyable<T>::value,
                      "Event payload must be trivially copyable");
        static_assert(sizeof(T) <= kMaxEventPayloadBytes,
                      "Event payload exceeds kMaxEventPayloadBytes");
        Event ev;
        ev.type = event_type;
        ev.payload_size = static_cast<std::uint32_t>(sizeof(T));
        std::memcpy(ev.payload.data(), &value, sizeof(T));
        return ev;
    }

    // Read the payload as T. Missing bytes are zero-filled; callers should
    // verify holds<T>() when payload size matters.
    template <typename T>
    T as() const {
        static_assert(std::is_trivially_copyable<T>::value,
                      "Event payload must be trivially copyable");
        static_assert(sizeof(T) <= kMaxEventPayloadBytes,
                      "Event payload exceeds kMaxEventPayloadBytes");
        T value{};
        const std::size_t n = payload_size < sizeof(T) ? payload_size : sizeof(T);
        std::memcpy(&value, payload.data(), n);
        return value;
    }

    template <typename T>
    bool holds() const {
        return payload_size == sizeof(T);
    }
};

inline bool same_event(const Event& a, const Event& b) {
    return a.type == b.type && a.payload_size == b.payload_size &&
           a.payload == b.payload;
}

} // namespace dg::core
