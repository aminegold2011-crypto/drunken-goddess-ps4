// Bit-exact tests for the recovered UINavPCComponent chain-repeat timer.
//
// Fixtures come from p46 analysis/rev/input_vectors.json repeat_fixtures (via
// tests/input/fixtures/uinav_repeat_vectors.json and the generated table in
// uinav_repeat_fixtures_generated.hpp). Every tick and f32 remainder is checked
// bit-for-bit, and the canonical fire list hash must equal p46's fires_sha256.
#include "input/uinav_repeat.hpp"
#include "test_framework.hpp"
#include "uinav_repeat_fixtures_generated.hpp"

#include <array>
#include <cstdint>
#include <cstdio>
#include <string>
#include <vector>

using namespace dg::input;

namespace {

constexpr std::uint32_t kSha256K[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u,
    0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
    0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u, 0xe49b69c1u, 0xefbe4786u,
    0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
    0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
    0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u, 0xa2bfe8a1u, 0xa81a664bu,
    0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au,
    0x5b9cca4fu, 0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};

std::uint32_t rotr(std::uint32_t x, unsigned n) {
  return (x >> n) | (x << (32u - n));
}

std::string sha256_hex(const std::string& data) {
  std::uint32_t h[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
                        0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};
  std::vector<std::uint8_t> msg(data.begin(), data.end());
  const std::uint64_t bit_len = static_cast<std::uint64_t>(msg.size()) * 8u;
  msg.push_back(0x80u);
  while (msg.size() % 64u != 56u) {
    msg.push_back(0x00u);
  }
  for (int shift = 56; shift >= 0; shift -= 8) {
    msg.push_back(static_cast<std::uint8_t>((bit_len >> shift) & 0xffu));
  }
  for (std::size_t chunk = 0; chunk < msg.size(); chunk += 64u) {
    std::uint32_t w[64] = {};
    for (std::size_t i = 0; i < 16u; ++i) {
      const std::size_t p = chunk + i * 4u;
      w[i] = (static_cast<std::uint32_t>(msg[p]) << 24) |
             (static_cast<std::uint32_t>(msg[p + 1]) << 16) |
             (static_cast<std::uint32_t>(msg[p + 2]) << 8) |
             static_cast<std::uint32_t>(msg[p + 3]);
    }
    for (std::size_t i = 16u; i < 64u; ++i) {
      const std::uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const std::uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    std::uint32_t a = h[0], b = h[1], c = h[2], d = h[3];
    std::uint32_t e = h[4], f = h[5], g = h[6], hh = h[7];
    for (std::size_t i = 0; i < 64u; ++i) {
      const std::uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const std::uint32_t ch = (e & f) ^ (~e & g);
      const std::uint32_t temp1 = hh + s1 + ch + kSha256K[i] + w[i];
      const std::uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const std::uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const std::uint32_t temp2 = s0 + maj;
      hh = g;
      g = f;
      f = e;
      e = d + temp1;
      d = c;
      c = b;
      b = a;
      a = temp1 + temp2;
    }
    h[0] += a;
    h[1] += b;
    h[2] += c;
    h[3] += d;
    h[4] += e;
    h[5] += f;
    h[6] += g;
    h[7] += hh;
  }
  char out[65];
  for (std::size_t i = 0; i < 8u; ++i) {
    std::snprintf(out + i * 8u, 9u, "%08x", static_cast<unsigned>(h[i]));
  }
  out[64] = '\0';
  return std::string(out);
}

std::string hex32(std::uint32_t bits) {
  char buf[16];
  std::snprintf(buf, sizeof(buf), "0x%08x", static_cast<unsigned>(bits));
  return std::string(buf);
}

struct TimedFire {
  std::uint32_t tick;
  UinavRepeatFire fire;
};

// Matches p46 tools/rev/verify_input_dossier.py:
//   sha256(json.dumps(fires, separators=(",", ":"), sort_keys=True).encode())
std::string canonical_timed_fires_json(const std::vector<TimedFire>& fires) {
  std::string out = "[";
  for (std::size_t i = 0; i < fires.size(); ++i) {
    if (i != 0u) {
      out += ",";
    }
    const TimedFire& tf = fires[i];
    out += "{\"phase\":";
    out += std::to_string(static_cast<unsigned>(tf.fire.phase));
    out += ",\"tick\":";
    out += std::to_string(tf.tick);
    out += ",\"timer_after_hex\":\"";
    out += hex32(tf.fire.timer_after_bits);
    out += "\",\"timer_before_hex\":\"";
    out += hex32(tf.fire.timer_before_bits);
    out += "\"}";
  }
  out += "]";
  return out;
}

}  // namespace

TEST(UinavRepeat, Sha256HelperSelfCheck) {
  CHECK_STREQ(sha256_hex("abc").c_str(),
              "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  CHECK_STREQ(sha256_hex("").c_str(),
              "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  TimedFire tf;
  tf.tick = 0u;
  tf.fire.phase = UinavRepeatPhase::InitialHold;
  tf.fire.timer_before_bits = 0x3f000003u;
  tf.fire.timer_after_bits = 0x34400000u;
  CHECK_STREQ(canonical_timed_fires_json({tf}).c_str(),
              "[{\"phase\":1,\"tick\":0,\"timer_after_hex\":\"0x34400000\","
              "\"timer_before_hex\":\"0x3f000003\"}]");
}

TEST(UinavRepeat, DefaultsMatchRecoveredCdo) {
  // UINavPCComponent ctor 0x144ca7090 immediates.
  CHECK_EQ(uinav_float_bits(kUinavInputHeldWaitTime), 0x3f000000u);
  CHECK_EQ(uinav_float_bits(kUinavNavigationChainFrequency), 0x3e19999au);
  CHECK_EQ(static_cast<double>(kUinavInputHeldWaitTime), 0.5);
  CHECK_EQ(uinav_bits_float(0x3f000000u), 0.5f);
  CHECK_EQ(uinav_bits_float(0x3e19999au), kUinavNavigationChainFrequency);

  const UinavRepeat repeat;
  CHECK(repeat.chain_navigation);  // +0x37a = 1
  CHECK_EQ(uinav_float_bits(repeat.input_held_wait_time), 0x3f000000u);          // +0x37c
  CHECK_EQ(uinav_float_bits(repeat.navigation_chain_frequency), 0x3e19999au);    // +0x380
  CHECK(repeat.state == UinavRepeatPhase::Idle);                                 // +0x110
  CHECK_EQ(static_cast<unsigned>(repeat.direction), 0u);                         // +0x120
  CHECK_EQ(uinav_float_bits(repeat.timer), 0u);                                  // +0x124
  CHECK(repeat.idle());
}

TEST(UinavRepeat, GateIdleAndResetBehavior) {
  UinavRepeat repeat;

  // State 0 (idle): tick is a no-op, timer stays 0.
  CHECK(!repeat.tick(1.0f).has_value());
  CHECK_EQ(uinav_float_bits(repeat.timer), 0u);
  CHECK(repeat.state == UinavRepeatPhase::Idle);

  // bChainNavigation == 0 gates the whole chain block: no timer mutation,
  // no state change, no fire even with a very large dt.
  repeat.chain_navigation = false;
  repeat.begin_hold(0x03u);
  CHECK(repeat.state == UinavRepeatPhase::InitialHold);
  CHECK(!repeat.tick(10.0f).has_value());
  CHECK_EQ(uinav_float_bits(repeat.timer), 0u);
  CHECK(repeat.state == UinavRepeatPhase::InitialHold);

  // Re-enabling resumes the existing state/timer (gate exits without reset).
  repeat.chain_navigation = true;
  const auto fire = repeat.tick(0.5f);
  CHECK(fire.has_value());
  if (fire.has_value()) {
    CHECK(fire->phase == UinavRepeatPhase::InitialHold);
    CHECK_EQ(static_cast<unsigned>(fire->direction), 3u);
    CHECK_EQ(fire->timer_before_bits, 0x3f000000u);
    CHECK_EQ(fire->timer_after_bits, 0x00000000u);
  }
  CHECK(repeat.state == UinavRepeatPhase::ChainRepeat);

  // Mid-chain gate off preserves the partial timer; gate back on resumes it.
  CHECK(!repeat.tick(0.10f).has_value());  // timer = 0.10f
  const std::uint32_t saved_timer = uinav_float_bits(repeat.timer);
  CHECK(saved_timer != 0u);
  repeat.chain_navigation = false;
  CHECK(!repeat.tick(1.0f).has_value());
  CHECK_EQ(uinav_float_bits(repeat.timer), saved_timer);
  repeat.chain_navigation = true;
  const auto chain_fire = repeat.tick(0.05f);  // 0.10f + 0.05f >= 0.15f
  CHECK(chain_fire.has_value());
  if (chain_fire.has_value()) {
    CHECK(chain_fire->phase == UinavRepeatPhase::ChainRepeat);
  }

  repeat.reset();
  CHECK(repeat.idle());
  CHECK_EQ(static_cast<unsigned>(repeat.direction), 0u);
  CHECK_EQ(uinav_float_bits(repeat.timer), 0u);
  CHECK(!repeat.tick(1.0f).has_value());
}

TEST(UinavRepeat, DirectionBytePassedThroughEveryFire) {
  UinavRepeat repeat;
  repeat.begin_hold(0x2bu);
  std::uint32_t fires = 0;
  for (int i = 0; i < 120; ++i) {
    const auto fire = repeat.tick(uinav_bits_float(0x3c888889u));  // 1/60 s float32
    if (fire.has_value()) {
      ++fires;
      CHECK_EQ(static_cast<unsigned>(fire->direction), 0x2bu);
      CHECK(fire->phase == UinavRepeatPhase::InitialHold ||
            fire->phase == UinavRepeatPhase::ChainRepeat);
    }
  }
  CHECK_EQ(fires, 11u);  // same schedule as fixture dt=1/60

  // Starting a new hold resets timer/state but keeps the configured gate and
  // threshold fields.
  repeat.begin_hold(0x07u);
  CHECK(repeat.state == UinavRepeatPhase::InitialHold);
  CHECK_EQ(uinav_float_bits(repeat.timer), 0u);
  const auto first = repeat.tick(0.5f);
  CHECK(first.has_value());
  if (first.has_value()) {
    CHECK_EQ(static_cast<unsigned>(first->direction), 7u);
  }
}

TEST(UinavRepeat, AllP46Float32FixturesBitExact) {
  CHECK_EQ(uinav_fixtures::kCaseCount, 7u);
  CHECK_EQ(uinav_fixtures::kFireCount, 103u);

  for (std::size_t case_index = 0; case_index < uinav_fixtures::kCaseCount; ++case_index) {
    const auto& c = uinav_fixtures::kCases[case_index];
    const float dt = uinav_bits_float(c.dt_bits);
    CHECK_EQ(uinav_float_bits(dt), c.dt_bits);

    UinavRepeat repeat;
    repeat.begin_hold(0u);
    std::vector<TimedFire> got;
    for (std::uint32_t tick = 0; tick < c.ticks; ++tick) {
      const auto fire = repeat.tick(dt);
      if (fire.has_value()) {
        got.push_back(TimedFire{tick, *fire});
      }
    }

    CHECK_EQ(got.size(), static_cast<std::size_t>(c.fire_count));
    CHECK_EQ(static_cast<unsigned>(repeat.state), static_cast<unsigned>(c.final_state));
    CHECK_EQ(uinav_float_bits(repeat.timer), c.final_timer_bits);

    const std::size_t limit =
        got.size() < static_cast<std::size_t>(c.fire_count) ? got.size()
                                                            : static_cast<std::size_t>(c.fire_count);
    for (std::size_t i = 0; i < limit; ++i) {
      const auto& expected = uinav_fixtures::kFires[c.fire_offset + i];
      CHECK_EQ(got[i].tick, expected.tick);
      CHECK_EQ(static_cast<unsigned>(got[i].fire.phase),
               static_cast<unsigned>(expected.phase));
      CHECK_EQ(got[i].fire.timer_before_bits, expected.timer_before_bits);
      CHECK_EQ(got[i].fire.timer_after_bits, expected.timer_after_bits);
      CHECK_EQ(uinav_float_bits(got[i].fire.timer_before), expected.timer_before_bits);
      CHECK_EQ(uinav_float_bits(got[i].fire.timer_after), expected.timer_after_bits);
    }

    const std::string digest = sha256_hex(canonical_timed_fires_json(got));
    CHECK_STREQ(digest.c_str(), c.fires_sha256);
  }
}
